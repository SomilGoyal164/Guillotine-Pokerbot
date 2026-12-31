'''
pkbot: PokerState from the contract's example views, action encoding,
argument parsing, the runner against a scripted engine, and pkbot bots
through the real engine.
'''
import json
import socket
import threading
from pathlib import Path

import numpy as np
import pytest

import pkbot
from engine.engine import run_match
from engine.rules import Game
from pkbot import (ActionCall, ActionCheck, ActionFold, ActionKeep, ActionRaise, ActionSacrifice,
                   BaseBot, PokerState)
from pkbot.runner import Runner, encode, parse_args

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
EXAMPLES = {(m['type'], m['seq']): m for m in
            json.loads((HERE / 'golden' / 'bot-view-examples.json').read_text())['messages']}


# --- PokerState -------------------------------------------------------------------


def test_preflop_decision():
    s = PokerState(EXAMPLES['act', 2]['view'])
    assert (s.street, s.phase, s.is_terminal) == ('pre-flop', 'bet', False)
    assert s.my_hand == ['As', 'Kd'] and s.board == []
    assert s.legal_actions == {ActionFold, ActionCall, ActionRaise}
    assert s.raise_bounds == (40, 5000)
    assert (s.my_chips, s.opp_chips, s.my_wager, s.opp_wager, s.pot, s.cost_to_call) == (4990, 4980, 10, 20, 30, 10)
    assert s.is_bb is False and s.payoff == 0 and s.opp_revealed_cards == []
    assert s.can_act(ActionCall) and not s.can_act(ActionCheck)


def test_guillotine_phase():
    s = PokerState(EXAMPLES['act', 5]['view'])
    assert (s.street, s.street_cards, s.phase) == ('guillotine', 5, 'guillotine')
    assert s.legal_actions == {ActionKeep, ActionSacrifice}
    assert s.doomed_card == 'Ks' and s.cut_card is None and len(s.board) == 5
    assert s.raise_bounds == (0, 0) and s.cost_to_call == 0


def test_river_after_a_cut_and_after_a_save():
    cut = PokerState(EXAMPLES['act', 6]['view'])
    assert (cut.street, cut.phase, cut.cut_card) == ('river', 'bet', 'Ks') and cut.board == ['2c', '7d', '9h', '3s']
    saved = PokerState(EXAMPLES['act', 23]['view'])
    assert saved.street == 'river' and saved.cut_card is None and saved.doomed_card == 'Qd'
    assert saved.my_sacrificed_card == 'Jc' and saved.my_hand == ['Qs'] and len(saved.board) == 5
    assert saved.history[-3:-1] == [
        {'street': 'river', 'street_cards': 5, 'by': 'me', 'action': 'sacrifice', 'card': 'Jc'},
        {'street': 'river', 'street_cards': 5, 'by': 'opp', 'action': 'keep'}]


def test_showdown_end():
    m = EXAMPLES['hand_end', 7]
    s = PokerState(m['view'], m['result'])
    assert s.is_terminal and s.payoff == -180 and s.opp_revealed_cards == ['8h', '7c']
    assert s.opp_sacrificed_card is None and s.cut_card == 'Ks'
    assert s.history[-1] == {'street': 'river', 'street_cards': 5, 'by': 'me', 'action': 'check'}


def test_fold_end_reveals_nothing():
    m = EXAMPLES['hand_end', 14]
    s = PokerState(m['view'], m['result'])
    assert s.payoff == -180 and s.opp_revealed_cards == [] and not s.is_bb


def test_no_argument_actions_are_not_equal():
    assert ActionFold() != ActionCheck() and ActionKeep() != ActionCall()
    assert ActionFold() == ActionFold() and ActionRaise(60) == ActionRaise(60) != ActionRaise(80)
    assert len({ActionFold(), ActionCall(), ActionCheck(), ActionKeep()}) == 4
    assert ActionSacrifice('Kd') != ('Kd',)


def test_engine_rules_is_pkbot_rules():
    from engine import rules as engine_rules
    from pkbot import rules
    assert engine_rules is rules


# --- encoding and arguments ----------------------------------------------------------


@pytest.mark.parametrize('action, fields', [
    (ActionFold(), {'action': 'fold'}),
    (ActionCheck(), {'action': 'check'}),
    (ActionCall(), {'action': 'call'}),
    (ActionRaise(240), {'action': 'raise', 'to': 240}),
    (ActionRaise(np.int64(240)), {'action': 'raise', 'to': 240}),
    (ActionRaise(240.0), {'action': 'raise', 'to': 240}),
    (ActionRaise(240.5), {'action': 'raise', 'to': 240.5}),   # the engine rejects it
    (ActionRaise(True), {'action': 'raise', 'to': True}),     # and this
    (type('MyRaise', (ActionRaise,), {})(80), {'action': 'raise', 'to': 80}),
    (ActionKeep(), {'action': 'keep'}),
    (ActionSacrifice('Kd'), {'action': 'sacrifice', 'card': 'Kd'}),
    (None, None),
    ('call', None),
    (ActionCall, None),
])
def test_encode(action, fields):
    assert encode(action) == fields
    if fields:
        json.dumps(fields)


def test_parse_args():
    assert parse_args(['--tcp', '4567']).tcp == 4567
    assert parse_args(['--fd', '5']).fd == 5
    for bad in ([], ['--tcp', '1', '--fd', '2'], ['4567']):
        with pytest.raises(SystemExit):
            parse_args(bad)


# --- the runner against a scripted engine ----------------------------------------------


def scripted(bot, messages):
    '''
    Feeds `messages` to a Runner over a socket pair; returns its replies.
    '''
    engine, mine = socket.socketpair()
    engine.sendall(b''.join(json.dumps(m).encode() + b'\n' for m in messages))
    engine.shutdown(socket.SHUT_WR)   # then end of file, as when the engine closes
    done = threading.Event()

    def run():
        try:
            Runner(bot, mine).run()
        finally:
            mine.close()
            done.set()
    t = threading.Thread(target=run, daemon=True)
    t.start()
    done.wait(5)
    engine.settimeout(1)
    replies = engine.makefile('rb').read()
    engine.close()
    return [json.loads(line) for line in replies.splitlines()], t


def hello(engine=pkbot.__version__):
    return {'type': 'hello', 'seq': 0, 'protocol': 2, 'engine': engine, 'seat': 'A',
            'game': {'hands': 5, 'stack': 5000, 'sb': 10, 'bb': 20},
            'limits': {'per_action_ms': 2000, 'bank_ms': 30000, 'startup_ms': 10000}}


def renumber(msg, seq):
    return {**msg, 'seq': seq}


class Broken(BaseBot):
    def on_hand_start(self, info, state):
        raise ValueError('nope')

    def get_move(self, info, state):
        raise RuntimeError('nope')


def test_runner_replies_and_survives_exceptions(capsys):
    msgs = [hello(), renumber(EXAMPLES['hand_start', 1], 1), renumber(EXAMPLES['act', 2], 2),
            renumber(EXAMPLES['hand_end', 7], 3), {'type': 'bye', 'seq': 4, 'bankroll': 180}]
    replies, _ = scripted(Broken(), msgs)
    assert replies == [{'seq': 0, 'protocol': 2, 'pkbot': pkbot.__version__},
                       {'seq': 1, 'ok': True},
                       {'seq': 2, 'action': 'none'},
                       {'seq': 3, 'ok': True}]
    err = capsys.readouterr().err
    assert 'ValueError: nope' in err and 'RuntimeError: nope' in err


def test_runner_passes_states_and_info():
    seen = []

    class Recorder(BaseBot):
        def on_hand_end(self, info, state):
            seen.append((info, state.payoff))

        def get_move(self, info, state):
            seen.append((info, state.legal_actions))
            return ActionRaise(60)

    msgs = [hello(), renumber(EXAMPLES['act', 2], 1), renumber(EXAMPLES['hand_end', 7], 2)]
    replies, _ = scripted(Recorder(), msgs)
    assert replies[1] == {'seq': 1, 'action': 'raise', 'to': 60}
    assert seen[0] == (pkbot.GameInfo(0, 30.0, 1), {ActionFold, ActionCall, ActionRaise})
    assert seen[1] == (pkbot.GameInfo(-180, 29.986, 1), -180)


def test_unreadable_view_is_answered_not_fatal(capsys):
    act = renumber(EXAMPLES['act', 2], 1)
    act['view'] = {k: v for k, v in act['view'].items() if k != 'doomed_card'}
    replies, _ = scripted(Broken(), [hello(), act, {'type': 'hand_start', 'seq': 2, 'view': {}}])
    assert replies[1:] == [{'seq': 1, 'action': 'none'}, {'seq': 2, 'ok': True}]
    assert 'KeyError' in capsys.readouterr().err


def test_runner_exits_when_the_engine_closes():
    # No bye: the socket just closes (2026's runner crashed here, AUDIT 15).
    replies, t = scripted(Broken(), [hello()])
    t.join(2)
    assert not t.is_alive() and len(replies) == 1


def test_version_mismatch_stops_with_a_message():
    engine, mine = socket.socketpair()
    engine.sendall(json.dumps(hello('0.0.1')).encode() + b'\n')
    with pytest.raises(SystemExit, match='pkbot .* cannot play engine 0.0.1'):
        Runner(Broken(), mine).run()
    engine.close()
    mine.close()


# --- pkbot bots through the engine ---------------------------------------------------------


def test_example_and_template_play_cleanly():
    res = run_match(str(KIT / 'bots' / 'example.py'), str(KIT / 'bots' / 'my_bot.py'), seed=8, game=Game(hands=60))
    stats = res.stats()
    assert stats['illegal'] == {'a': 0, 'b': 0} and stats['timeouts'] == {'a': 0, 'b': 0}
    assert all(o.category == 'ok' for o in res.outcome.values())
    assert res.pkbot == {'a': pkbot.__version__, 'b': pkbot.__version__}
    assert res.output == {'a': b'', 'b': b''}


def test_faulty_bot_keeps_playing():
    res = run_match(str(HERE / 'bots' / 'pk_faulty.py'), str(HERE / 'bots' / 'caller.py'), seed=2,
                    game=Game(hands=40))
    assert res.outcome['a'].category == 'ok'
    letters = [e.get('forced') for h in res.hands for e in h.history if e['seat'] == 'a' and e['action'] != 'blind']
    # Every 3rd call raises, every 5th returns None (15th: raises first): both illegal.
    expected = ['i' if (k % 3 == 0 or k % 5 == 0) else None for k in range(1, len(letters) + 1)]
    assert letters == expected
    out = res.output['a']
    assert b'RuntimeError: get_move broke' in out and b'ValueError: on_hand_start broke' in out
    assert b'not an action' in out
    # The numpy raise on the flop was legal.
    assert any(e['action'] == 'raise' and e['street'] == 3 and e['seat'] == 'a' for h in res.hands for e in h.history)

'''
Engine tests: views against contracts/bot-view.md's examples, the message
stream a bot sees, limits and forced actions, startup failures, transports.
Bots are the raw-protocol ones in dev/tests/bots/.
'''
import json
import sys
from pathlib import Path

import pytest

from engine import rules
from engine.engine import run_match
from engine.limits import Limits
from engine.rules import Action, Game
from engine.view import result, view

HERE = Path(__file__).resolve().parent
BOTS = HERE / 'bots'
EXAMPLES = json.loads((HERE / 'golden' / 'bot-view-examples.json').read_text())['messages']


def bot(name):
    return str(BOTS / f'{name}.py')


def play(a, b, hands=10, seed=1, **kw):
    return run_match(bot(a), bot(b), seed=seed, game=Game(hands=hands), **kw)


def forced(result, seat):
    return [e.get('forced') for h in result.hands for e in h.history
            if e['seat'] == seat and e['action'] != 'blind']


# --- views: the contract's examples -------------------------------------------

# The deals behind the examples (A's holes, B's holes, board): the golden
# TELL files they were made from (dev/tests/golden/make_view_examples.py).
GOLDEN_DIR = HERE / 'golden'


def golden_deal(v):
    from pkbot import tell
    name = 'guillotine' if v['seat'] == 'B' else 'tell-example'
    h = tell.load(GOLDEN_DIR / f'{name}.tell').hands[v['hand'] - 1]
    return h.holes['a'], h.holes['b'], h.board


def example_hand(v):
    '''
    Replays an example view's history from its deal; returns the hand.
    '''
    a, b, board = golden_deal(v)
    head = a + b + board
    deck = head + [c for c in rules.DECK if c not in head]
    game = Game(hands=v['hands'])
    hand = rules.new_hand(game, rules.button_for(v['hand']), deck)
    me = v['seat'].lower()
    seat_of = {'me': me, 'opp': rules.other(me)}
    pending = {}
    for e in v['history'][2:]:
        seat = seat_of[e['by']]
        if e['action'] in ('keep', 'sacrifice'):
            pending[seat] = Action(e['action'], card=e.get('card'))
            if len(pending) == 2:
                hand, pending = rules.apply_guillotine(hand, pending), {}
        else:
            hand = rules.apply_bet(hand, Action(e['action'], to=e['to'] if e['action'] == 'raise' else None))
    return hand


@pytest.mark.parametrize('msg', EXAMPLES, ids=[f"{m['type']}-{m['seq']}" for m in EXAMPLES])
def test_view_matches_contract_example(msg):
    v = msg['view']
    hand = example_hand(v)
    seat = v['seat'].lower()
    assert view(hand, seat, v['hand'], v['bankroll'], v['time_bank_ms'], asking=msg['type'] == 'act') == v
    if msg['type'] == 'hand_end':
        assert result(hand, seat) == msg['result']


def test_opponents_forced_letter_is_never_shown():
    hand = rules.new_hand(Game(), 'a', rules.shuffled_deck(3, 1))
    hand = rules.play_bet(hand, None, 't')    # A times out pre-flop and folds
    assert view(hand, 'a', 1, 0, 0)['history'][-1]['forced'] == 't'
    assert 'forced' not in view(hand, 'b', 1, 0, 0)['history'][-1]


# --- what a bot receives --------------------------------------------------------


def test_message_stream(tmp_path, monkeypatch):
    for seat in 'AB':
        monkeypatch.setenv(f'PKB_TEST_RECORD_{seat}', str(tmp_path / seat))
    res = play('recorder', 'recorder', hands=40, seed=11)
    assert res.stats()['cuts'] > 0   # seed with guillotine phases in it
    for seat in 'AB':
        msgs = json.loads((tmp_path / seat).read_text())
        assert [m['seq'] for m in msgs] == list(range(len(msgs)))
        assert msgs[0]['type'] == 'hello' and msgs[0]['seat'] == seat and msgs[0]['protocol'] == 2
        assert msgs[-1] == {'type': 'bye', 'seq': len(msgs) - 1, 'bankroll': res.net[seat.lower()]}
        hand_no, bank = 0, 30000
        for m in msgs[1:-1]:
            v = m['view']
            assert v['seat'] == seat and v['time_bank_ms'] <= bank
            bank = v['time_bank_ms']
            if m['type'] == 'hand_start':
                hand_no += 1
                assert v['hand'] == hand_no and v['phase'] == 'bet' and v['legal_actions'] == []
            elif m['type'] == 'act':
                assert v['hand'] == hand_no and v['legal_actions']
                if v['phase'] == 'guillotine':
                    # Nothing from the guillotine phase is visible yet.
                    assert v['street'] == 5 and v['doomed_card'] and v['cut_card'] is None
                    assert not any(e['action'] in ('keep', 'sacrifice') for e in v['history'])
                    assert v['legal_actions'] == ['keep', 'sacrifice']
            else:
                assert m['type'] == 'hand_end' and v['phase'] == 'over'
                h = res.hands[hand_no - 1]
                assert m['result']['delta'] == h.net[seat.lower()]
        assert hand_no == 40


def test_nothing_of_the_opponents_choice_reaches_a_bot_before_the_reveal(tmp_path, monkeypatch):
    # Seat A records; seat B keeps in one match and sacrifices in the other,
    # same seed, both check/call. Until A's guillotine reply each hand, A must
    # get the same messages, whatever B chose (thinking time aside).
    runs = {}
    for b in ('caller', 'sacrificer'):
        monkeypatch.setenv('PKB_TEST_RECORD_A', str(tmp_path / b))
        play('recorder', b, hands=20, seed=4)
        runs[b] = json.loads((tmp_path / b).read_text())

    def before_reveal(msgs):
        out, done, hand = {}, set(), None
        for m in msgs:
            if m['type'] == 'hand_start':
                hand = m['view']['hand']
                out[hand] = []
            if hand is None or hand in done:
                continue
            v = {k: x for k, x in m['view'].items() if k not in ('time_bank_ms', 'bankroll')}
            out[hand].append((m['type'], v))
            if m['type'] == 'act' and v['phase'] == 'guillotine':
                done.add(hand)
        return {h: out[h] for h in done}

    keep, sac = before_reveal(runs['caller']), before_reveal(runs['sacrificer'])
    assert keep.keys() == sac.keys() and len(keep) == 20
    assert keep == sac


def test_same_seed_same_match():
    one, two = play('caller', 'caller', hands=30, seed=9), play('caller', 'caller', hands=30, seed=9)
    assert [h.history for h in one.hands] == [h.history for h in two.hands]
    assert [h.board for h in one.hands] == [h.board for h in two.hands]


@pytest.mark.parametrize('transport', [
    'tcp',
    pytest.param('fd', marks=pytest.mark.skipif(sys.platform == 'win32', reason='no fd passing')),
])
def test_transports(transport):
    res = play('caller', 'randbot', hands=50, transport=transport)
    assert len(res.hands) == 50
    assert res.net['a'] + res.net['b'] == 0
    assert all(o.category == 'ok' for o in res.outcome.values())
    assert res.pkbot == {'a': 'test', 'b': 'test'}
    assert forced(res, 'a').count(None) == len(forced(res, 'a'))


# --- illegal replies, timeouts, crashes -------------------------------------------


def test_random_and_illegal_actions_keep_chips_summing_to_zero(monkeypatch):
    monkeypatch.setenv('PKB_TEST_ILLEGAL', '0.3')
    res = play('randbot', 'randbot', hands=200, seed=4)
    assert all(sum(h.net.values()) == 0 for h in res.hands)
    stats = res.stats()
    assert stats['illegal']['a'] > 0 and stats['illegal']['b'] > 0
    assert stats['sacrifices']['a'] + stats['sacrifices']['b'] > 0


def test_bad_replies_are_illegal_and_stale_ones_skipped():
    # garbage.py cycles through six replies: bad JSON, a line over 4096 bytes
    # and a JSON array are illegal; stale seqs before the real reply, a
    # reply split across writes, and a plain reply are not.
    res = play('garbage', 'caller', hands=30)
    letters = forced(res, 'a')
    assert letters == ['i' if k % 6 < 3 else None for k in range(len(letters))]
    assert res.outcome['a'].category == 'ok'


def test_per_action_timeout_then_time_bank(monkeypatch):
    monkeypatch.setenv('PKB_TEST_SLEEP', '0.3')
    res = play('slow', 'caller', hands=20, limits=Limits(per_action_ms=100, bank_ms=1000))
    letters = forced(res, 'a')
    assert set(letters) == {'t'}
    # Ten timeouts of 100 ms (hand_start and hand_end replies, late while the
    # bot sleeps on an earlier act, time out too).
    assert res.stats()['time_ms']['a'] == 1000
    out = res.outcome['a']
    assert out.category == 'time_bank'
    spent = 0
    for hand_no, t in enumerate(res.time_ms, 1):
        spent += t['a']
        if spent == 1000:
            break
    assert out.hand == hand_no


def test_late_reply_is_a_timeout(monkeypatch):
    # Replies arrive just after the per-action limit: never played.
    monkeypatch.setenv('PKB_TEST_SLEEP', '0.12')
    res = play('slow', 'caller', hands=2, limits=Limits(per_action_ms=100))
    assert set(forced(res, 'a')) == {'t'}


def test_replies_count_until_the_bank_runs_out(monkeypatch):
    # 50 ms replies against a 300 ms bank: the first few are played, then
    # the bank runs out and every later decision is forced.
    monkeypatch.setenv('PKB_TEST_SLEEP', '0.05')
    res = play('slow', 'caller', hands=6, limits=Limits(per_action_ms=1000, bank_ms=300))
    letters = forced(res, 'a')
    played = letters.index('t')
    assert played >= 2 and letters[:played] == [None] * played and set(letters[played:]) == {'t'}
    assert res.outcome['a'].category == 'time_bank'
    assert res.stats()['time_ms']['a'] == 300


def test_child_processes_do_not_hang_the_engine():
    res = play('caller', 'spawner', hands=3)
    assert res.outcome['b'].category == 'crash'
    assert len(res.hands) == 3


def test_reply_time_is_charged(monkeypatch):
    monkeypatch.setenv('PKB_TEST_SLEEP', '0.05')
    res = play('slow', 'caller', hands=4, limits=Limits(per_action_ms=1000))
    decisions = len(forced(res, 'a'))
    assert set(forced(res, 'a')) == {None}
    # Each reply's time is charged in whole ms, rounded down: up to 1 ms less each.
    assert res.stats()['time_ms']['a'] >= 49 * decisions
    assert res.outcome['a'].category == 'ok'


def test_crash_mid_match():
    res = play('caller', 'crash_at_3', hands=6, limits=Limits(output_bytes=10000))
    assert res.outcome['b'].category == 'crash' and res.outcome['b'].hand == 3
    by_hand = [[e.get('forced') for e in h.history if e['seat'] == 'b' and e['action'] != 'blind']
               for h in res.hands]
    assert all(f is None for hand in by_hand[:2] for f in hand)
    assert all(f == 'x' for hand in by_hand[2:] for f in hand)
    assert b'RuntimeError: boom' in res.output['b']


def test_output_is_capped():
    res = play('caller', 'crash_at_3', hands=3, limits=Limits(output_bytes=40))
    assert len(res.output['b']) == 40


@pytest.mark.parametrize('name, category, letter', [
    ('exits', 'crash_startup', 'x'),
    ('wrong_protocol', 'crash_startup', 'x'),
    ('protocol_true', 'crash_startup', 'x'),
    ('hello_wrong_seq', 'crash_startup', 'x'),
    ('silent', 'startup_timeout', 't'),
])
def test_startup_failures_fold_every_hand(name, category, letter):
    res = play(name, 'caller', hands=4, limits=Limits(startup_ms=500))
    assert res.outcome['a'].category == category and res.outcome['a'].hand is None
    assert set(forced(res, 'a')) == {letter}
    assert res.outcome['b'].category == 'ok'
    assert len(res.hands) == 4


def test_cancelled_sacrifices_hide_the_opponents_card():
    from test_rules import check_down, deal
    hand = check_down(deal('Qs Jc', 'Tc Th', 'Qd 8s 8c 4h 3d'))
    both = rules.apply_guillotine(hand, {'a': Action('sacrifice', card='Jc'), 'b': Action('sacrifice', card='Th')})
    v = view(both, 'a', 1, 0, 30000)
    mine, theirs = [e for e in v['history'] if e['action'] == 'sacrifice']
    assert mine == {'street': 5, 'by': 'me', 'action': 'sacrifice', 'card': 'Jc'}
    assert theirs == {'street': 5, 'by': 'opp', 'action': 'sacrifice'}
    assert v['cut_card'] == 'Qd' and v['my_sacrificed_card'] is None and v['opp_sacrificed_card'] is None
    one = rules.apply_guillotine(hand, {'a': Action('keep'), 'b': Action('sacrifice', card='Th')})
    assert [e for e in view(one, 'a', 1, 0, 30000)['history'] if e['action'] == 'sacrifice'] == \
        [{'street': 5, 'by': 'opp', 'action': 'sacrifice', 'card': 'Th'}]

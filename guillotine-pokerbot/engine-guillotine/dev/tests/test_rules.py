'''
Rules tests: the acceptance tests in VARIANT.md (Guillotine Hold'em; scoring
against brute force is in test_hands.py), the betting rules in
contracts/bot-view.md, and a replay of the golden TELL hands.
'''
import json
import random
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from engine import rules
from engine.rules import Action, Game

GAME = Game()
PINNED_DECK = ('Qd', '2s', '9s', '6d', 'Qs', '6s', 'Ks', '5c', '8d')
GOLDEN = Path(__file__).resolve().parent / 'golden'

KEEP = Action('keep')
CHECK = Action('check')
CALL = Action('call')
FOLD = Action('fold')
BOTH_KEEP = {'a': KEEP, 'b': KEEP}


def deck(a, b, board):
    '''
    A's holes, B's holes, the given board, then every other card.
    '''
    head = a.split() + b.split() + board.split()
    return tuple(head) + tuple(c for c in rules.DECK if c not in head)


def deal(a, b, board, button='a', game=GAME):
    return rules.new_hand(game, button, deck(a, b, board))


def check_down(hand):
    '''
    Both players check or call until the hand needs something else.
    '''
    while hand.phase == 'bet':
        hand = rules.apply_bet(hand, CHECK if rules.cost_to_call(hand, hand.to_act) == 0 else CALL)
    return hand


def to_showdown(hand, choices=BOTH_KEEP):
    hand = check_down(hand)
    if hand.phase == 'guillotine':
        hand = check_down(rules.apply_guillotine(hand, choices))
    return hand


def sac(card):
    return Action('sacrifice', card=card)


def kinds(hand, street=None):
    return [(e['seat'], e['action']) for e in hand.history if street is None or e['street'] == street]


# --- VARIANT.md acceptance tests ----------------------------------------------

WORKED = ('Qs Jc', 'Tc Th', 'Qd 8s 8c 4h 3d')   # Alice is A, Bob is B


@pytest.mark.parametrize('a, b, board_len, holes', [
    (KEEP, KEEP, 4, (2, 2)),
    (sac('Qs'), KEEP, 5, (1, 2)),
    (KEEP, sac('Tc'), 5, (2, 1)),
    (sac('Jc'), sac('Th'), 4, (2, 2)),   # the sacrifices cancel: as if both kept
])
def test_choices_give_the_guillotine_table(a, b, board_len, holes):
    hand = rules.apply_guillotine(check_down(deal(*WORKED)), {'a': a, 'b': b})
    assert len(hand.board) == board_len and hand.street == 5
    assert (len(hand.holes['a']), len(hand.holes['b'])) == holes
    assert hand.cut == ('Qd' if board_len == 4 else None)


@pytest.mark.parametrize('a, b, net_a', [
    (KEEP, KEEP, -20),                  # pair of eights vs tens and eights: Bob
    (sac('Jc'), KEEP, 20),              # queens and eights vs tens and eights: Alice
    (KEEP, sac('Th'), 20),              # queens and eights vs a pair of eights: Alice
    (sac('Jc'), sac('Th'), -20),        # the sacrifices cancel and Qd is cut: Bob, as when both keep
])
def test_worked_example_winners(a, b, net_a):
    hand = to_showdown(deal(*WORKED), {'a': a, 'b': b})
    assert hand.showdown and hand.net == {'a': net_a, 'b': -net_a}


def test_both_keep_cuts_the_first_dealt_highest_card():
    hand = rules.apply_guillotine(check_down(deal('Ad 3c', 'Qc Jd', 'Kh 9h 5c 2h Ks')), BOTH_KEEP)
    assert hand.doomed == 'Kh' and hand.cut == 'Kh'
    assert hand.board == ('9h', '5c', '2h', 'Ks')
    assert hand.dealt_board == ('Kh', '9h', '5c', '2h', 'Ks')


@pytest.mark.parametrize('board, doomed', [
    ('9c 9d 4s 9h 2c', '9c'),           # three tied
    ('Qh Qc 4s Qd Qs', 'Qh'),           # four tied
    ('2c 5d 7h 3s Ah', 'Ah'),           # the river doomed, ace high
    ('4c Kd 7h Ks 2s', 'Kd'),           # a flop card beats the turn on a tie
])
def test_ties_doom_only_the_first_dealt(board, doomed):
    hand = check_down(deal('Td 6c', 'Tc 6d', board))
    assert hand.phase == 'guillotine' and hand.doomed == doomed
    hand = rules.apply_guillotine(hand, BOTH_KEEP)
    assert hand.cut == doomed and len(hand.board) == 4 and doomed not in hand.board
    assert sum(c[0] == doomed[0] for c in hand.board) == sum(c[0] == doomed[0] for c in board.split()) - 1


def test_cut_and_sacrificed_cards_never_count_at_showdown():
    # Both keep: the doomed Kh is cut, so A's Ks makes no pair with it and B's ace wins.
    hand = to_showdown(deal('Ks 2d', 'Ad Jd', 'Kh 9h 5c 3h 8s'))
    assert hand.cut == 'Kh' and hand.net == {'a': -20, 'b': 20}
    # A sacrifices Ks: the king is saved, but A no longer holds its pair.
    hand = to_showdown(deal('Ks 2d', 'Ad Jd', 'Kh 9h 5c 3h 8s'), {'a': sac('Ks'), 'b': KEEP})
    assert hand.board == ('Kh', '9h', '5c', '3h', '8s') and hand.holes['a'] == ('2d',)
    assert 'Ks' not in hand.board and hand.net == {'a': -20, 'b': 20}


def test_river_is_dealt_with_no_betting_before_the_guillotine():
    hand = check_down(deal('As Kd', '8h 7c', '2c 7d 9h Ks 3s'))
    assert hand.phase == 'guillotine' and hand.street == 5 and hand.to_act is None
    assert not [e for e in hand.history if e['street'] == 5]
    assert rules.legal_actions(hand, 'a') == ['keep', 'sacrifice']
    assert rules.sacrificable(hand, 'a') == ('As', 'Kd')
    assert rules.cost_to_call(hand, 'a') == 0 and rules.raise_bounds(hand, 'a') is None
    hand = rules.apply_guillotine(hand, BOTH_KEEP)
    # Then the river's betting round, the big blind (no button) first.
    assert hand.phase == 'bet' and hand.to_act == 'b'
    hand = check_down(hand)
    assert hand.phase == 'over' and kinds(hand, 5) == [('a', 'keep'), ('b', 'keep'), ('b', 'check'), ('a', 'check')]


def test_a_fold_before_the_river_skips_the_guillotine():
    hand = deal('As Kd', '8h 7c', '2c 7d 9h Ks 3s')
    hand = rules.apply_bet(rules.apply_bet(hand, CALL), CHECK)       # pre-flop
    hand = rules.apply_bet(rules.apply_bet(hand, CHECK), CHECK)      # flop
    hand = rules.apply_bet(rules.apply_bet(hand, Action('raise', to=40)), FOLD)   # turn
    assert hand.phase == 'over' and hand.street == 4 and hand.doomed is None
    assert not any(e['action'] in ('keep', 'sacrifice') for e in hand.history)


def test_all_in_before_the_river_still_runs_the_guillotine():
    hand = deal('Ah Kd', 'Qh Qc', '2c 7s 9c 4s Qs', button='a')
    hand = rules.apply_bet(hand, Action('raise', to=5000))
    hand = rules.apply_bet(hand, CALL)
    # Flop and turn betting are skipped; the river stops for the choice.
    assert hand.phase == 'guillotine' and hand.street == 5 and hand.doomed == 'Qs'
    hand = rules.apply_guillotine(hand, {'a': KEEP, 'b': sac('Qc')})
    # No betting after it: straight to showdown. B saved its third queen.
    assert hand.phase == 'over' and hand.net == {'a': -5000, 'b': 5000}
    assert kinds(hand, 5) == [('a', 'keep'), ('b', 'sacrifice')]


def test_both_all_in_from_the_blinds_still_runs_the_guillotine():
    game = Game(stack=20, sb=20, bb=20)
    hand = rules.new_hand(game, 'a', deck('As Kd', '8h 7c', '2c 7d 9h Ks 3h'))
    assert hand.phase == 'guillotine' and hand.street == 5
    hand = rules.apply_guillotine(hand, BOTH_KEEP)
    assert hand.phase == 'over' and hand.showdown and hand.cut == 'Ks'


@pytest.mark.parametrize('card', ['9h', 'Qh', 'Xx', None, 'As ', 'as', 7])
def test_malformed_missing_or_unowned_sacrifice_is_keep(card):
    hand = check_down(deal('As Ks', '8h 7c', '2c 7d 9h Kc 3s'))
    played, forced = rules.coerce(hand, 'a', sac(card))
    assert played == KEEP and forced == 'i'


def test_timeout_and_crash_in_the_guillotine_are_keep():
    hand = check_down(deal(*WORKED))
    hand = rules.play_guillotine(hand, {'a': sac('Jc'), 'b': sac('Th')}, {'a': 't', 'b': 'x'})
    assert hand.cut == 'Qd' and hand.sacrificed == {'a': None, 'b': None}
    assert [dict(e) for e in hand.history[-2:]] == [
        {'street': 5, 'seat': 'a', 'action': 'keep', 'forced': 't'},
        {'street': 5, 'seat': 'b', 'action': 'keep', 'forced': 'x'}]


class RandomBot:
    def __init__(self, rng, illegal=0.0, choice=None):
        self.rng, self.illegal, self.choice = rng, illegal, choice

    def bet(self, hand, seat):
        if self.rng.random() < self.illegal:
            return Action(self.rng.choice(['raise', 'keep', 'fold', 'zap']), to=self.rng.randint(-5, 9999))
        kind = self.rng.choice(rules.legal_actions(hand, seat))
        if kind == 'raise':
            lo, hi = rules.raise_bounds(hand, seat)
            return Action('raise', to=self.rng.choice([lo, hi, self.rng.randint(lo, hi)]))
        return Action(kind)

    def choose(self, hand, seat):
        if self.rng.random() < self.illegal:
            return sac(self.rng.choice(rules.DECK))
        options = [KEEP] + [sac(c) for c in rules.sacrificable(hand, seat)]
        return self.rng.choice(options)


def play(hand, bots):
    while hand.phase != 'over':
        if hand.phase == 'bet':
            hand = rules.play_bet(hand, bots[hand.to_act].bet(hand, hand.to_act))
        else:
            hand = rules.play_guillotine(hand, {s: bots[s].choose(hand, s) for s in rules.SEATS})
    return hand


@pytest.mark.parametrize('illegal', [0.0, 0.3])
def test_chip_changes_sum_to_zero_every_hand(illegal):
    rng = random.Random(7)
    bots = {'a': RandomBot(rng, illegal), 'b': RandomBot(rng, illegal)}
    for i in range(1, 1001):
        hand = play(rules.new_hand(GAME, rules.button_for(i), rules.shuffled_deck(42, i)), bots)
        assert hand.net['a'] + hand.net['b'] == 0
        assert abs(hand.net['a']) <= GAME.stack
        assert 1 <= len(hand.holes['a']) <= 2 and 1 <= len(hand.holes['b']) <= 2
        if hand.cut:
            assert hand.cut not in hand.board and len(hand.board) == 4


def test_check_call_keep_bots_cut_where_the_spec_says(monkeypatch):
    monkeypatch.setattr(rules, '_score', lambda cards: 0)  # only boards matter here
    n, where, ties = 20000, Counter(), 0
    for i in range(n):
        hand = to_showdown(rules.new_hand(GAME, 'a', rules.shuffled_deck(1, i)))
        assert hand.showdown and len(hand.board) == 4 and hand.cut
        where[('flop', 'flop', 'flop', 'turn', 'river')[hand.dealt_board.index(hand.cut)]] += 1
        top = max(rules.rank(c) for c in hand.dealt_board)
        ties += sum(rules.rank(c) == top for c in hand.dealt_board) > 1
    for street, p in {'flop': 0.645, 'turn': 0.185, 'river': 0.171}.items():
        assert abs(where[street] / n - p) < 0.015, (street, where[street] / n)
    assert abs(ties / n - 0.146) < 0.015


def test_check_call_sacrifice_bots_cancel_out(monkeypatch):
    monkeypatch.setattr(rules, '_score', lambda cards: 0)
    for i in range(2000):
        hand = rules.new_hand(GAME, 'a', rules.shuffled_deck(2, i))
        hand = check_down(hand)
        hand = check_down(rules.apply_guillotine(
            hand, {s: sac(hand.holes[s][0]) for s in rules.SEATS}))
        assert hand.showdown and len(hand.board) == 4 and hand.cut == hand.doomed
        assert len(hand.holes['a']) == 2 and len(hand.holes['b']) == 2
        assert hand.sacrificed == {'a': None, 'b': None}


def test_one_sacrifice_saves_the_doomed_card(monkeypatch):
    monkeypatch.setattr(rules, '_score', lambda cards: 0)
    for i in range(500):
        hand = check_down(rules.new_hand(GAME, 'a', rules.shuffled_deck(2, i)))
        card = hand.holes['b'][1]
        hand = check_down(rules.apply_guillotine(hand, {'a': KEEP, 'b': sac(card)}))
        assert hand.showdown and len(hand.board) == 5 and hand.cut is None
        assert hand.holes['b'] == (hand.dealt['b'][0],) and hand.sacrificed == {'a': None, 'b': card}


# --- betting rules (contracts/bot-view.md) --------------------------------------


def test_preflop_button_acts_first_and_big_blind_gets_the_option():
    hand = deal('As Kd', '8h 7c', '2c 7d 9h Ks 3h', button='b')
    assert hand.to_act == 'b' and hand.put == {'a': 20, 'b': 10}
    assert rules.legal_actions(hand, 'b') == ['fold', 'call', 'raise']
    assert rules.raise_bounds(hand, 'b') == (40, 5000)
    hand = rules.apply_bet(hand, CALL)
    assert hand.to_act == 'a' and hand.street == 0
    assert rules.legal_actions(hand, 'a') == ['check', 'raise']
    hand = rules.apply_bet(hand, CHECK)
    assert hand.street == 3 and hand.to_act == 'a'  # the seat without the button acts first after the flop


def test_min_raise_is_the_last_raise_size():
    hand = deal('As Kd', '8h 7c', '2c 7d 9h Ks 3h')
    hand = rules.apply_bet(hand, Action('raise', to=60))
    # B faces 40 more: min raise-to is 60 + 40.
    assert rules.cost_to_call(hand, 'b') == 40
    assert rules.raise_bounds(hand, 'b') == (100, 5000)


def test_illegal_bets_become_check_else_fold():
    hand = deal('As Kd', '8h 7c', '2c 7d 9h Ks 3h')
    assert rules.coerce(hand, 'a', Action('raise', to=39)) == (FOLD, 'i')
    assert rules.coerce(hand, 'a', Action('check')) == (FOLD, 'i')
    assert rules.coerce(hand, 'a', Action('raise', to=True)) == (FOLD, 'i')
    assert rules.coerce(hand, 'a', 'call') == (FOLD, 'i')
    assert rules.coerce(hand, 'a', CALL, forced='t') == (FOLD, 't')
    hand = rules.apply_bet(hand, CALL)
    assert rules.coerce(hand, 'b', FOLD) == (CHECK, 'i')
    with pytest.raises(ValueError):
        rules.apply_bet(hand, FOLD)


def test_play_functions_record_forced_defaults():
    hand = deal('As Kd', '8h 7c', '2c 7d 9h Ks 3s')
    hand = rules.play_bet(hand, Action('raise', to=1))
    assert hand.phase == 'over' and dict(hand.history[-1]) == {'street': 0, 'seat': 'a', 'action': 'fold', 'forced': 'i'}
    hand = check_down(deal('As Kd', '8h 7c', '2c 7d 9h Ks 3s'))
    hand = rules.play_guillotine(hand, {'a': Action('sacrifice', card='Kd'), 'b': Action('sacrifice', card='8h')},
                                 {'b': 't'})
    assert [dict(e) for e in hand.history[-2:]] == [
        {'street': 5, 'seat': 'a', 'action': 'sacrifice', 'card': 'Kd'},
        {'street': 5, 'seat': 'b', 'action': 'keep', 'forced': 't'}]
    with pytest.raises(ValueError):
        rules.play_bet(replace(hand, phase='guillotine'), CHECK)


def test_states_are_never_changed_in_place():
    hand = deal('As Kd', '8h 7c', '2c 7d 9h Ks 3s')
    before = (dict(hand.put), dict(hand.wager), hand.history, hand.board)
    rules.apply_bet(hand, Action('raise', to=100))
    later = check_down(hand)
    rules.apply_guillotine(later, {'a': Action('sacrifice', card='Kd'), 'b': KEEP})
    assert (hand.put, hand.wager, hand.history, hand.board) == before
    assert later.holes['a'] == ('As', 'Kd') and later.sacrificed == {'a': None, 'b': None}


def test_short_or_repeated_decks_are_refused():
    with pytest.raises(ValueError):
        rules.new_hand(GAME, 'a', rules.DECK[:51])
    with pytest.raises(ValueError):
        rules.new_hand(GAME, 'a', ('As',) + rules.DECK[1:51] + ('As',))


def test_states_are_read_only():
    hand = rules.apply_bet(deal('As Kd', '8h 7c', '2c 7d 9h Ks 3s'), CALL)
    with pytest.raises(TypeError):
        hand.put['a'] = 0
    with pytest.raises(TypeError):
        hand.history[-1]['to'] = 0


def test_seeded_decks_are_deterministic_and_differ_per_hand():
    assert rules.shuffled_deck(123, 1) == rules.shuffled_deck(123, 1)
    assert rules.shuffled_deck(123, 1) != rules.shuffled_deck(123, 2)
    assert rules.shuffled_deck(123, 1) != rules.shuffled_deck(124, 1)
    assert sorted(rules.shuffled_deck(9, 9)) == sorted(rules.DECK)
    # Pinned, so a change to the shuffle (which would break replaying old seeds) fails here.
    assert rules.shuffled_deck(2026, 1)[:9] == PINNED_DECK
    assert [rules.button_for(i) for i in (1, 2, 3)] == ['a', 'b', 'a']


# --- golden TELL hands, replayed through rules.py -------------------------------


def golden_hands():
    params = []
    for path in sorted(GOLDEN.glob('*.expected.json')):
        doc = json.loads(path.read_text())
        for h in doc['hands']:
            if '??' not in h['holes']['a'] + h['holes']['b']:
                params.append(pytest.param(doc['header'], h, id=f"{path.name.split('.')[0]}-{h['hand']}"))
    return params


@pytest.mark.parametrize('header, h', golden_hands())
def test_golden_hand_replays_to_the_same_net(header, h):
    game = Game(hands=header['hands'], stack=header['stack'], sb=header['sb'], bb=header['bb'])
    assert h['button'].lower() == rules.button_for(h['hand'])
    hand = rules.new_hand(game, h['button'].lower(),
                          deck(' '.join(h['holes']['a']), ' '.join(h['holes']['b']), ' '.join(h['board'])))
    for seg in h['segments']:
        if seg['kind'] == 'guillotine':
            assert hand.phase == 'guillotine' and hand.doomed == seg['doomed']
            choice = {s: KEEP if seg[s] == 'k' else Action('sacrifice', card=seg[s]) for s in rules.SEATS}
            hand = rules.apply_guillotine(hand, choice, {s: seg['forced'][s] for s in rules.SEATS})
            assert (hand.cut is not None) == seg['cut']
            continue
        for tok in seg['actions']:
            assert hand.to_act == tok['by']
            action = Action(tok['action'], to=tok.get('to'))
            hand = rules.apply_bet(hand, action, tok.get('forced'))
    assert hand.phase == 'over'
    assert list(hand.dealt_board) == h['board']
    assert hand.net['a'] == h['net']



def test_vendored_golden_checker_passes():
    # The golden files and check.py travel together; the copies must still pass.
    from conftest import golden_check
    for path in sorted(GOLDEN.glob('*.tell')):
        golden_check.check_file(path)

'''
pkbot.hands against brute force on 6 to 33 card hands: `score` (whichever
scorer SCORER names) by order and ties, `eval7_score` (eval7 + fix) exactly;
eval52 and eval7 + fix against each other (S1.12's switch); eval7 + fix
equals eval7 below 10 cards.

Brute force is the best of every 5-card subset, each scored by eval7 at
exactly 5 cards (fast, and not where its bug is); that 5-card ordering is
itself checked against the golden checker's independent score5.
PKBOT_HANDS_SCALE=50 runs 50 times as many random hands.
'''
import itertools
import os
import random

import eval7
import pytest
from conftest import E7, brute_force_score, score5
from conftest import eval7_brute_force as brute_force

from engine import rules
from pkbot import hands
from pkbot.hands import eval7_score, handtype, score

SCALE = int(os.environ.get('PKBOT_HANDS_SCALE', '1'))


def raw_eval7(cards):
    return eval7.evaluate([E7[c] for c in cards])


def random_hands(seed, sizes, per_size, deck=rules.DECK):
    rng = random.Random(seed)
    return [rng.sample(deck, n) for n in sizes for _ in range(per_size * SCALE)]


def wrong(scorer, hands):
    '''
    Hands `scorer` gets wrong. eval7-scale scorers must equal brute force;
    any other scorer must order and tie hands as brute force does, checked
    by sorting on one and walking the other.
    '''
    if scorer in (eval7_score, raw_eval7):
        return [h for h in hands if scorer(h) != brute_force(h)]
    return disagreements(scorer, brute_force, hands)


def disagreements(one, other, hands):
    rows = sorted((one(h), other(h), tuple(h)) for h in hands)
    return [(h1, h2) for (a1, b1, h1), (a2, b2, h2) in zip(rows, rows[1:]) if (a1 == a2) != (b1 == b2) or b1 > b2]


def rare_5_card_hands():
    '''
    Every straight flush and every quads hand: random sampling almost never
    deals them, and they are what the fix is about.
    '''
    ranks = rules.RANKS
    for suit in 'cdhs':
        for top in range(3, 13):
            run = [ranks[top - i] for i in range(5)] if top > 3 else list('A2345')
            yield [r + suit for r in run]
    for quad in ranks:
        for kicker in (c for c in rules.DECK if c[0] != quad):
            yield [quad + s for s in 'cdhs'] + [kicker]


def test_eval7_at_5_cards_orders_like_score5():
    # Equal scores mean equal hands and higher means better, so sorting by
    # one scorer must leave the other in order too.
    hands = random_hands(0, [5], 20000) + list(rare_5_card_hands())
    rows = sorted((raw_eval7(h), score5(h)) for h in hands)
    for (e1, s1), (e2, s2) in zip(rows, rows[1:]):
        assert (e1 == e2) == (s1 == s2) and s1 <= s2


def test_brute_force_matches_score5_brute_force():
    # The two brute forces pick the same best hand.
    for h in random_hands(5, range(6, 14), 20):
        best = max(itertools.combinations(h, 5), key=raw_eval7)
        assert score5(best) == brute_force_score(h)


@pytest.mark.parametrize('scorer', [score, eval7_score], ids=['score', 'eval7_score'])
def test_random_hands_6_to_13_cards_match_brute_force(scorer):
    assert wrong(scorer, random_hands(1, range(6, 14), 500)) == []


@pytest.mark.parametrize('scorer', [score, eval7_score], ids=['score', 'eval7_score'])
def test_random_hands_14_to_33_cards_match_brute_force(scorer):
    assert wrong(scorer, random_hands(2, range(14, 34), 10)) == []


def test_two_suit_hands_where_eval7_fails_match_brute_force():
    # Only spades and hearts: two 5+ card suits from 10 cards, the case
    # eval7 gets wrong (VARIANT.md). Raw eval7 must fail here, or this
    # test would not be testing the fix.
    two_suits = [c for c in rules.DECK if c[1] in 'sh']
    hands = random_hands(3, range(10, 21), 100, two_suits)
    assert wrong(raw_eval7, hands)
    assert wrong(score, hands) == []
    assert wrong(eval7_score, hands) == []


@pytest.mark.parametrize('cards, kind', [
    # Straight flush in one suit, a better plain flush in the other.
    ('2h 3h 4h 5h 6h As Ks Qs Js 9s', 'Straight Flush'),
    # Wheel straight flush next to a broadway flush.
    ('Ad 2d 3d 4d 5d Kc Qc Jc 9c 8c', 'Straight Flush'),
    # Quads, a straight flush in clubs and a spade flush: eval7 says quads.
    ('7c 8c 9c Tc Jc 2c 2s 2h 2d As Ks Qs 9s 3s', 'Straight Flush'),
    # Two straight flushes: eval7 picks the lower one.
    ('7c 8c 9c Tc Jc 2c 2s 2h 2d 3s 4s 5s 6s Ks', 'Straight Flush'),
])
def test_known_hands_eval7_gets_wrong(cards, kind):
    cards = cards.split()
    assert raw_eval7(cards) != brute_force(cards)
    assert handtype(score(cards)) == kind
    assert eval7_score(cards) == brute_force(cards)
    # The shipped scorer gives the whole hand the score of its best five.
    best5 = max(itertools.combinations(cards, 5), key=raw_eval7)
    assert score(cards) == score(best5)


def test_below_10_cards_eval7_score_is_eval7_exactly():
    for h in random_hands(4, range(0, 10), 200):
        assert eval7_score(h) == raw_eval7(h)


def test_eval52_agrees_with_eval7_and_fix():
    # The swap (S1.12): same order, same ties and same hand names as the
    # scorer it replaced, on random and two-suit hands of 1 to 33 cards.
    import eval52
    two_suits = [c for c in rules.DECK if c[1] in 'sh']
    sample = (random_hands(6, range(1, 34), 150) + random_hands(7, range(10, 21), 100, two_suits)
              + [list(h) for h in rare_5_card_hands()])
    # Compared within each hand size: showdowns compare hands of one size
    # (same board, two hole cards each), and below 5 cards the two scorers
    # rank a lone card against two cards differently, which no game does.
    for n in {len(h) for h in sample}:
        assert disagreements(eval52.score, eval7_score, [h for h in sample if len(h) == n]) == [], n
    # From 5 cards on, sizes do meet: after a sacrifice a showdown is 1 hole
    # card + board against 2 + board.
    assert disagreements(eval52.score, eval7_score, [h for h in sample if len(h) >= 5]) == []
    for h in sample:
        assert eval52.handtype(eval52.score(h)) == eval7.handtype(eval7_score(h))
    # Same errors, so the switch changes nothing for bots.
    for bad in (['Kd', 'Kd', 'Qd'], ['Kd', 'Xx'], ['Kd', None]):
        with pytest.raises(ValueError):
            eval52.score(bad)
        with pytest.raises(ValueError):
            eval7_score(bad)


def test_scorer_in_use():
    # Fixed in the code, never by what happens to be installed.
    import eval52
    assert hands.SCORER == 'eval52'
    assert score is eval52.score


def test_repeated_card_is_a_value_error():
    with pytest.raises(ValueError, match='card twice'):
        score(['As', 'As', 'Kd', 'Qd', 'Jd'])


def test_takes_any_iterable_and_the_whole_deck():
    h = ['As', 'Ks', 'Qs', 'Js', 'Ts', '2c', '2d']
    assert score(h) == score(tuple(h)) == score(iter(h))
    assert handtype(score(rules.DECK)) == 'Straight Flush'


@pytest.mark.parametrize('scorer', [score, eval7_score], ids=['score', 'eval7_score'])
@pytest.mark.parametrize('bad', ['Xx', 'as', 'A', None, ['As']])
def test_bad_card_is_a_value_error(scorer, bad):
    with pytest.raises(ValueError, match='not a card'):
        scorer(['Kd', 'Qd', 'Jd', 'Td', bad])


def test_rules_scores_showdowns_with_pkbot_hands():
    assert rules._score(['As', 'Ks', 'Qs', 'Js', 'Ts']) == score(['As', 'Ks', 'Qs', 'Js', 'Ts'])

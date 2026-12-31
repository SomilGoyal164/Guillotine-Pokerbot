'''
Hand scoring for any number of cards: the engine and bots use the same
function.

    from pkbot.hands import score, handtype
    score(['As', 'Ks', 'Qs', 'Js', 'Ts', '2c', '2d'])   # higher is better
    handtype(score(...))                                 # 'Straight Flush'

score(cards): the strength of the best 5-card hand in `cards` (strings like
'As', 'Td', any iterable), as an int: higher is better, equal means a split.
Fewer than 5 cards score the cards there are. ValueError on a bad or
repeated card.

handtype(value): the name of a score's hand class: 'High Card', 'Pair',
'Two Pair', 'Trips', 'Straight', 'Flush', 'Full House', 'Quads',
'Straight Flush'.

Scores compare only with other scores from this function. The scorer is
fixed by SCORER, the same on every install, so a bot's numbers mean the
same locally and on the server.
'''
import eval7

# 'eval52' (S5's evaluator, pinned in requirements.txt and pyproject.toml)
# since S1.12; 'eval7' is eval7 with the fix below, kept as the cross-check.
# The two order and tie hands identically (dev/tests/test_hands.py); their
# numbers differ.
SCORER = 'eval52'

__all__ = ['score', 'handtype', 'SCORER']

_SUITS = 'cdhs'
_CARDS = {r + s: eval7.Card(r + s) for r in '23456789TJQKA' for s in _SUITS}

# eval7 can pick the wrong flush, or miss a straight flush, once two suits
# have 5+ cards each, which needs 10+ cards (VARIANT.md, hand scoring).
_FIX_FROM = 10


def eval7_score(cards):
    '''
    score() by eval7 with the max-over-suits fix: the scorer before eval52,
    now the independent cross-check.
    '''
    cards = list(cards)
    try:
        hand = [_CARDS[c] for c in cards]
    except (KeyError, TypeError):
        bad = next(c for c in cards if not isinstance(c, str) or c not in _CARDS)
        raise ValueError(f'not a card: {bad!r}') from None
    if len(set(cards)) != len(cards):
        # As eval52 does, so swapping scorers changes nothing for bots.
        raise ValueError(f'card twice: {next(c for c in cards if cards.count(c) > 1)!r}')
    best = eval7.evaluate(hand)
    if len(hand) >= _FIX_FROM:
        suits = {s: [] for s in _SUITS}
        for c, e in zip(cards, hand):
            suits[c[1]].append(e)
        flushes = [same for same in suits.values() if len(same) >= 5]
        if len(flushes) >= 2:
            # Each suit on its own has no second flush to confuse eval7.
            best = max(best, *map(eval7.evaluate, flushes))
    return best


if SCORER == 'eval52':
    import eval52
    score, handtype = eval52.score, eval52.handtype
else:
    score, handtype = eval7_score, eval7.handtype

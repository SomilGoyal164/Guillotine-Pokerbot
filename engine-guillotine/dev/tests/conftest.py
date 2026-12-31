import importlib.util
import itertools
from pathlib import Path

import eval7

from engine import rules

# S0's reference checker, vendored with the golden files: its 5-card scorer is
# the independent one every showdown here is checked against.
_spec = importlib.util.spec_from_file_location('golden_check', Path(__file__).parent / 'golden' / 'check.py')
golden_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(golden_check)
score5 = golden_check.score5


def brute_force_score(cards):
    '''
    The best 5-card subset, as score5's tuple: slow, but nothing to get wrong.
    '''
    return max(score5(h) for h in itertools.combinations(cards, 5))


E7 = {c: eval7.Card(c) for c in rules.DECK}


def eval7_brute_force(cards):
    '''
    The same, scored by eval7 at exactly 5 cards (fast, and not where its
    bug is; test_hands checks it orders like score5). An eval7 value.
    '''
    return max(map(eval7.evaluate, itertools.combinations([E7[c] for c in cards], 5)))

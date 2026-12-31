'''
Tests at scale (S1.8): fuzzed matches with random legal and random illegal
bots, determinism, seat fairness, chips summing to zero.

PKB_FUZZ_MATCHES sets the number of fuzzed matches (default 300; the
release check runs 10,000).
'''
import io
import os
import random
import statistics
import sys

from conftest import golden_check
from fuzz_support import ThreadLauncher, fuzz_bot

from engine import rules, tell
from engine.engine import run_match
from engine.limits import Limits
from engine.rules import Action, Game

FUZZ = int(os.environ.get('PKB_FUZZ_MATCHES', '300'))
TRANSPORT = 'tcp' if sys.platform == 'win32' else 'fd'


def replay_strictly(hand):
    '''
    Plays a finished hand's history again with the non-coercing apply_*:
    every recorded action, forced ones included, must be legal where it was
    played, and the result must come out the same.
    '''
    deck = list(hand.dealt['a']) + list(hand.dealt['b']) + list(hand.dealt_board)
    deck += [c for c in rules.DECK if c not in deck]
    h = rules.new_hand(hand.game, hand.button, tuple(deck))
    pending, forced = {}, {}
    for e in hand.history[2:]:
        if e['action'] in ('keep', 'sacrifice'):
            pending[e['seat']] = Action(e['action'], card=e.get('card'))
            forced[e['seat']] = e.get('forced')
            if len(pending) == 2:
                h = rules.apply_guillotine(h, pending, forced)
                pending, forced = {}, {}
        else:
            assert h.to_act == e['seat']
            h = rules.apply_bet(h, Action(e['action'], to=e.get('to') if e['action'] == 'raise' else None),
                                e.get('forced'))
    assert h.phase == 'over'
    assert dict(h.net) == dict(hand.net) and h.board == hand.board and h.history == hand.history


def random_match(i):
    rng = random.Random(i)
    stack = rng.choice([5000, 5000, 400, 100, 45])
    bb = rng.choice([20, 20, 2, stack // 2])
    game = Game(hands=rng.randint(1, 25), stack=stack, sb=rng.randint(1, bb), bb=bb)
    kinds = [
        {},                                                     # random legal
        {'illegal': 0.3},                                       # random illegal
        {'illegal': 0.1, 'stale': 0.2},
        {'illegal': 0.05, 'slow': 0.05, 'slow_s': 0.03},        # occasional timeouts
        {'crash': 0.03},                                        # may crash mid-match
    ]
    bots = {s: fuzz_bot(rng.random(), **rng.choice(kinds)) for s in 'ab'}
    limits = Limits(per_action_ms=20, bank_ms=rng.choice([150, 2000]), startup_ms=2000)
    return game, bots, limits, rng.randrange(2 ** 32)


def test_fuzzed_matches(tmp_path):
    forced = {'i': 0, 't': 0, 'x': 0}
    for i in range(FUZZ):
        game, bots, limits, seed = random_match(i)
        out = io.StringIO()
        log = tell.TellWriter(out, match=f'm_fuzz_{i}', game=game, names=('fuzz a', 'fuzz b'))
        launcher = ThreadLauncher(bots)
        res = run_match('a.py', 'b.py', seed=seed, game=game, limits=limits,
                        launcher=launcher, transport=TRANSPORT, on_hand=log.hand)
        log.finish(res.stats())
        assert launcher.errors == [], (i, launcher.errors)
        assert len(res.hands) == game.hands, i
        for hand in res.hands:
            assert hand.net['a'] + hand.net['b'] == 0
            assert abs(hand.net['a']) <= game.stack
            replay_strictly(hand)
            for e in hand.history:
                if e.get('forced'):
                    forced[e['forced']] += 1
        assert sum(res.net.values()) == 0
        assert res.stats()['hands'] == game.hands
        if i % 25 == 0:
            # The golden checker re-derives every pot from the log (slow: brute-force showdowns).
            path = tmp_path / f'm_fuzz_{i}.tell'
            path.write_text(out.getvalue(), encoding='utf-8', newline='\n')
            golden_check.check_file(path)
    if FUZZ >= 100:
        # The fuzz reached every kind of forced action (small runs may not).
        assert all(n > 0 for n in forced.values()), forced


def test_same_seed_same_log():
    def lines(seed):
        game = Game(hands=40)
        out = io.StringIO()
        log = tell.TellWriter(out, match='m', game=game, names=('a', 'b'))
        res = run_match('a.py', 'b.py', seed=seed, game=game, transport=TRANSPORT, on_hand=log.hand,
                        launcher=ThreadLauncher({'a': fuzz_bot(1), 'b': fuzz_bot(2, illegal=0.2)}))
        log.finish(res.stats())
        # Everything but the thinking times.
        return [line.rsplit('\t', 1)[0] if '\t' in line else
                ' '.join(f for f in line.split(' ') if not f.startswith('time_ms='))
                for line in out.getvalue().splitlines()]
    assert lines(77) == lines(77)
    assert lines(77) != lines(78)


def test_seat_fairness():
    # Two copies of one strategy (random legal play), played through rules.py
    # directly over many hands: neither seat gains.
    game = Game()
    rng = random.Random(5)
    net = []
    for n in range(20000):
        hand = rules.new_hand(game, rules.button_for(n + 1), rules.shuffled_deck(11, n + 1))
        while hand.phase != 'over':
            if hand.phase == 'bet':
                acts = rules.legal_actions(hand, hand.to_act)
                kind = rng.choice([a for a in acts if a != 'raise'] * 3 + (['raise'] if 'raise' in acts else []))
                to = rules.raise_bounds(hand, hand.to_act)[0] if kind == 'raise' else None
                hand = rules.apply_bet(hand, Action(kind, to=to))
            else:
                hand = rules.apply_guillotine(hand, {s: Action('keep') if not rules.sacrificable(hand, s) or rng.random() < .7
                                                    else Action('sacrifice', card=rules.sacrificable(hand, s)[0])
                                                    for s in rules.SEATS})
        net.append(hand.net['a'])
    mean, se = statistics.mean(net), statistics.stdev(net) / len(net) ** 0.5
    assert abs(mean) < 4 * se, (mean, se)

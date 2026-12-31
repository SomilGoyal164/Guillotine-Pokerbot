'''
Writes a batch of engine-made TELL logs for cross-checks (G1: S5's rule
checker, S4's parser): real engine and TellWriter, bots in threads with
random legal play, junk replies, stale replies, timeouts and crashes.

    python dev/tests/make_tell_batch.py <out folder> [matches=1000] [hands=200]
'''
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parents[1] / 'bots')]

from fuzz_support import ThreadLauncher, fuzz_bot  # noqa: E402

from engine import tell  # noqa: E402
from engine.engine import run_match  # noqa: E402
from engine.limits import Limits  # noqa: E402
from engine.rules import Game  # noqa: E402

KINDS = {
    'legal': {},
    'illegal': {'illegal': 0.1},
    'stale': {'illegal': 0.02, 'stale': 0.2},
    'slow': {'slow': 0.03, 'slow_s': 0.03},       # timeouts at a 20 ms limit
    'crash': {'crash': 0.002},
}


def main(out, matches=1000, hands=200):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    totals = {'i': 0, 't': 0, 'x': 0, 'hands': 0}
    for i in range(matches):
        rng = random.Random(i)
        kinds = [rng.choice(list(KINDS)) for _ in 'ab']
        bots = {s: fuzz_bot(rng.random(), **KINDS[k]) for s, k in zip('ab', kinds)}
        game = Game(hands=hands)
        with open(out / f'm_g1_{i:04d}.tell', 'w', encoding='utf-8', newline='\n') as f:
            log = tell.TellWriter(f, match=f'm_g1_{i:04d}', game=game, names=tuple(f'fuzz {k}' for k in kinds),
                                  phase='local', seed=i)
            res = run_match('a.py', 'b.py', seed=i, game=game, limits=Limits(per_action_ms=20, bank_ms=4000),
                            launcher=ThreadLauncher(bots), transport='fd', on_hand=log.hand)
            log.finish(res.stats())
        stats = res.stats()
        totals['hands'] += stats['hands']
        totals['i'] += sum(stats['illegal'].values())
        totals['t'] += sum(stats['timeouts'].values())
        totals['x'] += sum(1 for h in res.hands for e in h.history if e.get('forced') == 'x')
        if (i + 1) % 100 == 0:
            print(f'{i + 1} matches', totals, flush=True)


if __name__ == '__main__':
    main(sys.argv[1], *map(int, sys.argv[2:]))

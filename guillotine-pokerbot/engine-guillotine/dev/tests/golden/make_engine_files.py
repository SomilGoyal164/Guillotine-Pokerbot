'''
Makes the engine-made TELL golden files (contracts/tell-golden/engine-*.tell)
by playing real matches with the test bots. Timing is real, so a rerun gives
different times and the same everything else for the seeded bots.

    python dev/tests/golden/make_engine_files.py <out folder> [file names...]

Then run the contract's check.py --write there for the .expected.json files.
'''
import os
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(KIT), str(KIT / 'bots')]

from engine import tell  # noqa: E402
from engine.engine import run_match  # noqa: E402
from engine.limits import Limits  # noqa: E402
from engine.rules import Game  # noqa: E402

BOTS = KIT / 'dev' / 'tests' / 'bots'

FILES = [
    # name, A, B, hands, seed, env, limits, what it covers
    ('engine-keep', 'caller', 'caller', 40, 19, {}, Limits(),
     'two check/call bots that always keep: every showdown on a 4-card board'),
    ('engine-sacrifice', 'sacrificer', 'sacrificer', 40, 23, {}, Limits(),
     'two check/call bots that always sacrifice: the sacrifices cancel, 4-card boards, 2 hole cards each'),
    ('engine-random', 'randbot', 'randbot', 40, 8, {'PKB_TEST_SEED': '8'}, Limits(),
     'random legal play: raises, all-ins, sacrifices by one seat and by both'),
    ('engine-faults', 'garbage', 'slow', 12, 3, {'PKB_TEST_SLEEP': '0.15'}, Limits(per_action_ms=100, bank_ms=1500),
     'A sends bad JSON, an over-long line, a JSON array (!i); B times out (!t), then runs out of bank'),
    ('engine-crash', 'crash_at_3', 'randbot', 6, 11, {'PKB_TEST_SEED': '11'}, Limits(),
     'A crashes in hand 3: every later action !x'),
]


def main(out):
    out = Path(out)
    only = set(sys.argv[2:])
    clean = {k: v for k, v in os.environ.items() if not k.startswith('PKB_TEST_')}
    for name, a, b, hands, seed, env, limits, _ in FILES:
        if only and name not in only:
            continue
        saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(clean, **env)   # only this file's test settings reach the bots
        try:
            game = Game(hands=hands)
            with open(out / f'{name}.tell', 'w', encoding='utf-8', newline='\n') as f:
                log = tell.TellWriter(f, match=f'm_{name.replace("-", "_")}', game=game,
                                      names=(f'Engine {a}', f'Engine {b}'), phase='local')
                result = run_match(str(BOTS / f'{a}.py'), str(BOTS / f'{b}.py'), seed=seed, game=game,
                                   limits=limits, on_hand=log.hand)
                log.finish(result.stats())
        finally:
            os.environ.clear()
            os.environ.update(saved)
        print(name, result.stats())


if __name__ == '__main__':
    main(sys.argv[1])

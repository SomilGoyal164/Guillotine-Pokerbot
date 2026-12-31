'''
The `dealer` command: what ./dealer, dealer.cmd and the pip entry point run.
'''
import argparse
import datetime
import os
import random
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
VENV = KIT_ROOT / '.venv'
PYTHON = (3, 12)
CLONE_DEALER = '.\\dealer' if os.name == 'nt' else './dealer'   # how a clone runs it (PowerShell needs .\)

# The wrappers run this file as a script; the pip entry point imports it.
RUN_AS_SCRIPT = __name__ == '__main__'


# --- setup: runs on any Python 3, before the kit's imports need 3.12 -----------


def venv_python():
    return VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def find_python():
    '''
    A command that runs Python 3.12 or later: this one, else one on the PATH.
    '''
    candidates = [[sys.executable]] if sys.version_info >= PYTHON else []
    if os.name == 'nt':
        candidates += [['py', '-3.12'], ['py', '-3.13'], ['py', '-3']]
    else:
        candidates += [[name] for name in ('python3.12', 'python3.13', 'python3')]
    check = 'import sys; sys.exit(sys.version_info < (3, 12))'
    for cmd in candidates:
        if shutil.which(cmd[0]) and subprocess.run([*cmd, '-c', check], capture_output=True).returncode == 0:
            return cmd
    return None


def install_requirements():
    return subprocess.run([str(venv_python()), '-m', 'pip', 'install', '-q', '--disable-pip-version-check', '-r',
                           str(KIT_ROOT / 'requirements.txt')]).returncode


def cmd_setup(args=None):
    '''
    Makes the kit's own Python environment, .venv, and installs the kit's
    packages into it. The wrappers use .venv from then on: nothing to activate.
    '''
    if not RUN_AS_SCRIPT:
        print('A pip install needs no setup: run  dealer new my-bot')
        return 0
    if not venv_python().exists():
        python = find_python()
        if python is None:
            print('dealer setup needs Python 3.12. Install it from https://www.python.org/downloads/ '
                  '(Windows: tick "Add python.exe to PATH"), open a new terminal and run setup again.')
            return 1
        print(f'Making {VENV.name}/ (the kit\'s own Python environment) ...', flush=True)
        if subprocess.run([*python, '-m', 'venv', str(VENV)]).returncode != 0:
            return 1
    print('Installing the kit\'s packages (a minute or two the first time) ...', flush=True)
    if install_requirements() != 0:
        print('Installing failed: check your internet connection and run setup again '
              f'(if it keeps failing, delete the {VENV.name} folder first).')
        return 1
    print(f'Ready. Try:  {CLONE_DEALER} play bots/my_bot.py house:caller')
    return 0


if RUN_AS_SCRIPT:
    if sys.argv[1:2] == ['setup']:
        sys.exit(cmd_setup())
    if sys.version_info < PYTHON:
        sys.exit(f'dealer needs Python 3.12 or later, and this is {sys.version.split()[0]}.\n'
                 f'Run  {CLONE_DEALER} setup  once: it makes the kit\'s own environment, which dealer then uses.')
    # Run from a clone: make `engine` and `pkbot` importable as in a pip install.
    # Python put this file's folder, engine/, first on the path: drop it, so
    # `engine` is the package and not engine/engine.py.
    here = Path(__file__).resolve().parent
    sys.path[:] = [p for p in sys.path if not p or Path(p).resolve() != here]
    for path in (KIT_ROOT, KIT_ROOT / 'bots'):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))

import pkbot  # noqa: E402
from pkbot import house  # noqa: E402

TEMPLATES = Path(__file__).resolve().parent / 'templates'   # the pip install's copies of the starter files


def install_kind():
    '''
    'clone' when run through ./dealer or dealer.cmd, 'pip' through the installed command.
    '''
    return 'clone' if RUN_AS_SCRIPT else 'pip'


def dealer_command():
    '''
    How the user runs dealer here: ./dealer (.\\dealer on Windows) in a clone, dealer after pip.
    '''
    return CLONE_DEALER if install_kind() == 'clone' else 'dealer'


def pip_update_command():
    '''
    The pip line for the latest release; pre-releases live on TestPyPI.
    '''
    if any(tag in pkbot.__version__ for tag in ('rc', 'a', 'b', 'dev')):
        return ('python -m pip install -U --pre -i https://test.pypi.org/simple/ '
                '--extra-index-url https://pypi.org/simple/ istc-pkbots-guillotine')
    return 'python -m pip install -U istc-pkbots-guillotine'


def load_config():
    '''
    The kit's config.py: the current folder's if it is a kit folder (has
    bots/), else the clone's. Plain names; defaults below.
    '''
    conf = {'HANDS': 1000, 'LOG_FOLDER': './logs', 'SEED': None, 'MY_NAMES': ['my_bot']}
    candidates = [Path.cwd() / 'config.py'] if (Path.cwd() / 'bots').is_dir() else []
    if install_kind() == 'clone':
        # In a pip install KIT_ROOT is site-packages: never run a config.py from there.
        candidates.append(KIT_ROOT / 'config.py')
    for path in candidates:
        if path.is_file():
            values = {}
            exec(compile(path.read_text(encoding='utf-8'), str(path), 'exec'), values)
            conf.update({k: v for k, v in values.items() if k in conf})
            break
    return conf


def bot_file(spec):
    '''
    A bot argument as (path, name): a file, or house:<name>.
    '''
    if spec.startswith('house:'):
        path = house.path(spec[6:])
        if path is None:
            raise SystemExit(f'dealer: no house bot {spec[6:]!r}; there are {", ".join(house.BOTS)}')
        return path, spec
    path = Path(spec)
    if not path.is_file():
        raise SystemExit(f'dealer: no bot file {spec}')
    return path, path.stem


def _echo(names):
    def echo(seat, chunk):
        for line in chunk.decode('utf-8', 'replace').splitlines():
            print(f'[{names[seat]}] {line}', file=sys.stderr)
    return echo


def play_one(a, b, hands, seed, log_dir, quiet=False, limits=None):
    '''
    One match with server limits, logged to `log_dir`. Returns (result, log path, names).
    '''
    from engine import tell
    from engine.engine import SubprocessLauncher, run_match
    from engine.rules import Game

    (path_a, name_a), (path_b, name_b) = bot_file(a), bot_file(b)
    names = {'a': name_a, 'b': name_b}
    game = Game(hands=hands)
    now = datetime.datetime.now()
    stamp = now.strftime('%Y%m%d-%H%M%S')
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    safe = [n.replace(':', '-') for n in (name_a, name_b)]
    log = log_dir / f'{stamp}_{safe[0]}_vs_{safe[1]}_{seed}.tell'
    with open(log, 'w', encoding='utf-8', newline='\n') as f:
        writer = tell.TellWriter(f, match=f'm_local_{stamp}', game=game, names=(name_a, name_b), phase='local',
                                 started=now.astimezone().isoformat(timespec='seconds'), seed=seed)
        result = run_match(str(path_a), str(path_b), seed=seed, game=game, limits=limits,
                           launcher=SubprocessLauncher(echo=None if quiet else _echo(names)), on_hand=writer.hand)
        writer.finish(result.stats())
    return result, log, (name_a, name_b)


def describe(outcome):
    text = {'crash_startup': 'crashed at startup', 'startup_timeout': 'startup timeout',
            'crash': f'crashed at hand {outcome.hand}', 'time_bank': f'out of time at hand {outcome.hand}'}
    return text.get(outcome.category, 'ok')


def cmd_play(args):
    conf = load_config()
    hands = args.hands or conf['HANDS']
    seed = args.seed if args.seed is not None else conf['SEED']
    seed = seed if seed is not None else random.randrange(2 ** 32)
    print(f'{args.a} (A) vs {args.b} (B), {hands} hands, seed {seed}')
    result, log, names = play_one(args.a, args.b, hands, seed, args.logs or conf['LOG_FOLDER'], args.quiet)
    stats = result.stats()
    for seat, name in zip('ab', names):
        print(f'  {name:<20} {stats["net"][seat]:>+8}   {describe(result.outcome[seat])}'
              f'   illegal {stats["illegal"][seat]}, timeouts {stats["timeouts"][seat]}, {stats["time_ms"][seat]} ms')
    print(f'log: {log}   ({dealer_command()} read {log})')
    return 0


def cmd_bench(args):
    conf = load_config()
    hands = args.hands or conf['HANDS']
    seed = args.seed if args.seed is not None else conf['SEED']
    seed = seed if seed is not None else random.randrange(2 ** 32)
    nets = []
    print(f'{args.a} vs {args.b}: {args.n} matches of {hands} hands from seed {seed}, seats swapped each match')
    for i in range(args.n):
        swap = i % 2 == 1
        a, b = (args.b, args.a) if swap else (args.a, args.b)
        result, _, _ = play_one(a, b, hands, seed + i, Path(args.logs or conf['LOG_FOLDER']) / 'bench', quiet=True)
        net = result.net['b' if swap else 'a']
        nets.append(net)
        print(f'  match {i + 1:>3}  seed {seed + i}  {args.a} {"B" if swap else "A"}  {net:>+8}')
    mean = statistics.mean(nets)
    spread = statistics.stdev(nets) if len(nets) > 1 else 0
    print(f'{args.a}: total {sum(nets):+d}, mean {mean:+.0f} per match ({100 * mean / hands:+.1f} per 100 hands), '
          f'spread {spread:.0f}')
    return 0


def cmd_check(args):
    from engine import validate
    from engine.engine import run_match
    from engine.limits import Limits
    from engine.rules import Game

    path = Path(args.file)
    if not path.is_file():
        raise SystemExit(f'dealer: no file {path}')
    data = path.read_bytes()
    problem = validate.upload_check(data) or validate.static_check(data)
    if problem:
        where = f" (line {problem['line']}" + (f", column {problem['col']}" if problem.get('col') else '') + ')' \
            if problem.get('line') else ''
        detail = problem.get('message') or (f"imports {problem['module']}, which isn't allowed"
                                           if problem.get('module') else 'it does not compile')
        print(f'FAIL  {problem["category"]}{where}: {detail}')
        if problem['category'] == 'disallowed_import':
            print(f'      allowed: the standard library and {", ".join(validate.ALLOWED_PACKAGES)}')
        return 1
    print('ok    one file, size, UTF-8, compiles, imports')
    print('      100 hands against house:caller with server limits ...')
    result = run_match(str(path), str(house.path('caller')), seed=random.randrange(2 ** 32), game=Game(hands=100),
                       limits=Limits())
    outcome = result.outcome['a']
    if outcome.category != 'ok':
        print(f'FAIL  {outcome.category}: {describe(outcome)}')
        out = result.output['a'].decode('utf-8', 'replace').strip()
        if out:
            print('      your bot printed (the server never shows this):')
            for line in out.splitlines()[-15:]:
                print(f'      | {line}')
        return 1
    stats = result.stats()
    print(f'ok    played 100 hands: illegal {stats["illegal"]["a"]}, timeouts {stats["timeouts"]["a"]}, '
          f'{stats["time_ms"]["a"]} ms thinking')
    print('PASS  locally. The server runs these checks too, and also enforces memory and process')
    print('      limits on its own deal, so a bot can still fail there (a huge table, a rare crash).')
    return 0


def cmd_read(args):
    from engine import reader
    return reader.read(args, load_config()['MY_NAMES'])


def cmd_stats(args):
    from engine import reader
    return reader.stats(args, load_config()['MY_NAMES'])


def cmd_version(args):
    print(f'istc-pkbots-guillotine {pkbot.__version__} ({install_kind()})')
    return 0


def cmd_update(args):
    if install_kind() == 'pip':
        print(f'Update with:  {pip_update_command()}')
        return 0
    git = shutil.which('git')
    if git is None or not (KIT_ROOT / '.git').exists():
        print('This kit folder is not a git clone: download the latest release, or clone the repo.')
        return 1
    before = subprocess.run([git, '-C', str(KIT_ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    pulled = subprocess.run([git, '-C', str(KIT_ROOT), 'pull', '--ff-only'])
    if pulled.returncode != 0:
        print('git pull failed: commit or stash your changes to kit files (your bots/ are yours), then retry.')
        return 1
    subprocess.run([git, '-C', str(KIT_ROOT), 'log', '--oneline', '--no-decorate', f'{before}..HEAD'])
    changed = subprocess.run([git, '-C', str(KIT_ROOT), 'diff', '--name-only', before, 'HEAD'],
                             capture_output=True, text=True).stdout.split()
    if 'requirements.txt' in changed and venv_python().exists():
        print('The kit\'s packages changed: installing ...', flush=True)
        return 1 if install_requirements() != 0 else 0
    return 0


def cmd_new(args):
    dest = Path(args.name)
    if dest.exists():
        raise SystemExit(f'dealer: {dest} already exists')
    source = KIT_ROOT / 'bots' if (KIT_ROOT / 'bots' / 'my_bot.py').is_file() else TEMPLATES
    (dest / 'bots').mkdir(parents=True)
    (dest / 'logs').mkdir()
    for name in ('my_bot.py', 'example.py'):
        shutil.copy(source / name, dest / 'bots' / name)
    config = KIT_ROOT / 'config.py' if (KIT_ROOT / 'config.py').is_file() else TEMPLATES / 'config.py'
    shutil.copy(config, dest / 'config.py')
    print(f'Made {dest}/: bots/my_bot.py (yours), bots/example.py, config.py, logs/')
    print(f'Next:  cd {dest} && dealer play bots/my_bot.py house:caller')
    return 0


def positive(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError('must be 1 or more')
    return n


def build_parser():
    parser = argparse.ArgumentParser(prog='dealer', description="ISTC Pokerbots kit: Guillotine Hold'em")
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('play', help='one match with server limits, logged as TELL')
    p.add_argument('a', help='seat A: a bot file or house:caller, house:random, house:tight')
    p.add_argument('b', help='seat B')
    p.add_argument('--hands', type=int)
    p.add_argument('--seed', type=int)
    p.add_argument('--logs', help='log folder (config LOG_FOLDER)')
    p.add_argument('--quiet', action='store_true', help="don't show the bots' printed output")
    p.set_defaults(func=cmd_play)

    p = sub.add_parser('bench', help='several matches, seats swapped, summary of net chips')
    p.add_argument('a')
    p.add_argument('b')
    p.add_argument('-n', type=positive, default=10, help='matches (default 10)')
    p.add_argument('--hands', type=int)
    p.add_argument('--seed', type=int)
    p.add_argument('--logs')
    p.set_defaults(func=cmd_bench)

    p = sub.add_parser('check', help="the server's upload checks, locally")
    p.add_argument('file')
    p.set_defaults(func=cmd_check)

    p = sub.add_parser('read', help='a match log, readable')
    p.add_argument('file')
    p.add_argument('--hand', type=int, action='append', help='this hand (repeat for more)')
    p.add_argument('--from', dest='from_', type=int)
    p.add_argument('--to', type=int)
    p.add_argument('--step', action='store_true', help='one hand at a time')
    p.add_argument('--biggest', type=int, metavar='N', help='the N largest pots')
    p.add_argument('--worst', type=int, metavar='N', help='the N hands you lost most on')
    p.add_argument('--as', dest='as_seat', choices=['A', 'B', 'a', 'b'], help='which seat is yours')
    for flag in ('showdowns', 'folds', 'cuts', 'sacrifices', 'forced', 'compact', 'graph'):
        p.add_argument(f'--{flag}', action='store_true')
    p.add_argument('--board', metavar='N or N+', help='boards of N cards (N+: at least N)')
    p.add_argument('--no-color', action='store_true')
    p.add_argument('--ascii', action='store_true', help='s h d c instead of suit symbols')
    p.set_defaults(func=cmd_read)

    p = sub.add_parser('stats', help='the match summary')
    p.add_argument('file')
    p.add_argument('--as', dest='as_seat', choices=['A', 'B', 'a', 'b'])
    p.add_argument('--by-street', action='store_true')
    p.set_defaults(func=cmd_stats)

    sub.add_parser('setup', help="once, after cloning: the kit's own Python environment").set_defaults(func=cmd_setup)
    sub.add_parser('version', help='kit version and which copy is running').set_defaults(func=cmd_version)
    sub.add_parser('update', help='get the latest kit release').set_defaults(func=cmd_update)
    p = sub.add_parser('new', help='a new bot folder (for pip installs)')
    p.add_argument('name')
    p.set_defaults(func=cmd_new)
    return parser


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        # Suit symbols on Windows consoles; --ascii avoids them entirely.
        sys.stdout.reconfigure(errors='replace')
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())

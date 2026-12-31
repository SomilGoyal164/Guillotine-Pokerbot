'''
The dealer commands (KIT.md, CLI) and the upload validation they share
with the server, plus the house bots.
'''
from pathlib import Path

import pytest
from conftest import golden_check

from engine import validate
from engine.engine import run_match
from engine.rules import Game
from pkbot import house
from pkbot import tell as reader
from engine import cli

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
GOLDEN = HERE / 'golden'
EXAMPLE = GOLDEN / 'tell-example.tell'


def dealer(capsys, *argv):
    code = cli.main([str(a) for a in argv])
    return code, capsys.readouterr().out


# --- validation ---------------------------------------------------------------------------


@pytest.mark.parametrize('source, category', [
    (b'def f(:\n', 'syntax_error'),
    (b'return 1\n', 'syntax_error'),
    (b'x = ' + b'-' * 200000 + b'1\n', 'compile_error'),
    (b'import requests\n', 'disallowed_import'),
    (b'import os, numpy.linalg, eval52\nfrom eval7 import Card\nfrom . import x\n', 'disallowed_import'),
    (b'from __future__ import annotations\nimport os, json, numpy.linalg\nfrom pkbot.hands import score\n', None),
])
def test_static_check(source, category):
    problem = validate.static_check(source)
    assert (problem or {}).get('category') == category


def test_static_check_details():
    assert validate.static_check(b'import os\nimport torch.nn\n') == \
        {'category': 'disallowed_import', 'line': 2, 'module': 'torch.nn'}
    problem = validate.static_check(b'x = (\n')
    assert problem['category'] == 'syntax_error' and problem['line'] == 1


def test_upload_check():
    assert validate.upload_check(b'')['category'] == 'size'
    assert validate.upload_check(b'#' * (validate.MAX_BYTES + 1))['category'] == 'size'
    assert validate.upload_check(b'#' * validate.MAX_BYTES) is None
    assert validate.upload_check(b'\xff\xfe')['category'] == 'not_utf8'


def test_check_passes_the_example(capsys):
    code, out = dealer(capsys, 'check', KIT / 'bots' / 'example.py')
    assert code == 0 and 'PASS' in out


@pytest.mark.parametrize('source, says', [
    ('import requests\n', 'disallowed_import (line 1): imports requests'),
    ('def f(:\n', 'syntax_error (line 1'),
    ('raise SystemExit(3)\n', 'crash_startup'),
])
def test_check_failures(capsys, tmp_path, source, says):
    bot = tmp_path / 'bot.py'
    bot.write_text(source)
    code, out = dealer(capsys, 'check', bot)
    assert code == 1 and says in out


# --- play and bench ---------------------------------------------------------------------------


def test_play_writes_a_checked_log(capsys, tmp_path):
    code, out = dealer(capsys, 'play', KIT / 'bots' / 'example.py', 'house:random', '--hands', 30, '--seed', 3,
                       '--logs', tmp_path, '--quiet')
    assert code == 0 and 'seed 3' in out
    log, = tmp_path.glob('*.tell')
    match = reader.load(log)
    assert match.header['a'] == 'example' and match.header['b'] == 'house:random' and match.header['seed'] == 3
    assert match.footer['hands'] == 30
    golden_check.check_file(log)


def test_play_rejects_unknown_bots(tmp_path):
    with pytest.raises(SystemExit, match='no house bot'):
        cli.main(['play', 'house:nobody', 'house:caller', '--logs', str(tmp_path)])
    with pytest.raises(SystemExit, match='no bot file'):
        cli.main(['play', str(tmp_path / 'missing.py'), 'house:caller', '--logs', str(tmp_path)])


def test_bench_swaps_seats(capsys, tmp_path):
    code, out = dealer(capsys, 'bench', 'house:caller', 'house:tight', '-n', 2, '--hands', 20, '--seed', 1,
                       '--logs', tmp_path)
    assert code == 0 and 'house:caller A' in out and 'house:caller B' in out and 'total' in out
    assert len(list((tmp_path / 'bench').glob('*.tell'))) == 2


@pytest.mark.parametrize('name', sorted(house.BOTS))
def test_house_bots_play_legally(name):
    res = run_match(str(house.path(name)), str(house.path('random')), seed=5, game=Game(hands=60))
    stats = res.stats()
    assert stats['illegal']['a'] == 0 and stats['timeouts']['a'] == 0
    assert res.outcome['a'].category == 'ok' and res.output['a'] == b''


# --- read and stats ---------------------------------------------------------------------------


def test_read_matches_the_kit_mockup(capsys):
    code, out = dealer(capsys, 'read', EXAMPLE, '--hand', 1, '--as', 'A', '--no-color')
    assert code == 0
    lines = [line.strip() for line in out.splitlines()]
    for want in ['Button: Notato (you)',
                 'Notato (you)     raises to 60                        80        4940        4980',
                 'Fold Club        calls 40                           120        4940        4940',
                 'Fold Club        bets 120                           240        4940        4820',
                 'Fold Club        keeps                              cut',
                 'Notato (you)     A♠ K♦       ace high',
                 'Fold Club        8♥ 7♣       pair of sevens         wins 360',
                 'Thinking time   Notato (you) 14 ms   Fold Club 31 ms']:
        assert want in lines
    assert 'RIVER  3♠   doomed K♠' in out and 'SHOWDOWN    board 2♣ 7♦ 9♥ 3♠' in out


@pytest.mark.parametrize('flags, hands', [
    (['--showdowns'], [1, 5]),
    (['--folds'], [2, 3, 4]),
    (['--forced'], [4]),
    (['--cuts'], [1]),
    (['--sacrifices'], [5]),
    (['--board', '5'], [1, 5]),
    (['--biggest', 1], [3]),
    (['--worst', 1, '--as', 'A'], [1]),   # -180 in hands 1 and 3: the first
    (['--worst', 1, '--as', 'B'], [5]),
    (['--from', 2, '--to', 3], [2, 3]),
])
def test_read_filters(capsys, flags, hands):
    code, out = dealer(capsys, 'read', EXAMPLE, *flags, '--no-color')
    assert code == 0
    shown = [int(line.split()[1]) for line in out.splitlines() if line.startswith(' Hand ')]
    assert shown == hands


def test_read_marks_your_bot_by_config_name(capsys, tmp_path):
    log = tmp_path / 'm.tell'
    log.write_text(EXAMPLE.read_text().replace('#b Fold Club', '#b my_bot'))
    code, out = dealer(capsys, 'read', log, '--hand', 2, '--no-color')
    assert 'my_bot (you)' in out and 'Notato (you)' not in out


def test_read_compact_graph_and_ascii(capsys):
    code, out = dealer(capsys, 'read', GOLDEN / 'engine-keep.tell', '--no-color', '--ascii')
    assert code == 0 and '40 hands: one line each' in out and '♠' not in out
    code, out = dealer(capsys, 'read', GOLDEN / 'engine-keep.tell', '--graph', '--no-color')
    assert code == 0 and 'running total over 40 hands' in out


def test_read_hidden_holes_that_sacrificed(capsys, tmp_path):
    # A's holes hidden; A sacrificed Jc, so the replay must give A that card.
    log = tmp_path / 'm.tell'
    log.write_text(EXAMPLE.read_text().replace('QsJc TcTh', '???? TcTh'))
    code, out = dealer(capsys, 'read', log, '--hand', 5, '--no-color')
    assert code == 0
    assert 'sacrifices J♣' in out and 'wins 40' in out and 'saved' in out
    showdown = out[out.index('SHOWDOWN'):]
    assert 'Notato     ??' in showdown and 'Q♠' not in showdown


def test_bench_needs_a_match(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(['bench', 'house:caller', 'house:tight', '-n', '0'])


def test_stats(capsys):
    code, out = dealer(capsys, 'stats', GOLDEN / 'engine-faults.tell', '--by-street')
    assert code == 0
    assert 'forced: illegal                    8               0' in out
    assert 'forced: out of time                0              16' in out
    assert 'pre-flop' in out


# --- new ----------------------------------------------------------------------------------------


def test_new_makes_a_bot_folder(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, out = dealer(capsys, 'new', 'team')
    assert code == 0
    for f in ('bots/my_bot.py', 'bots/example.py', 'config.py'):
        assert (tmp_path / 'team' / f).is_file()
    assert (tmp_path / 'team' / 'logs').is_dir()
    with pytest.raises(SystemExit, match='already exists'):
        cli.main(['new', 'team'])

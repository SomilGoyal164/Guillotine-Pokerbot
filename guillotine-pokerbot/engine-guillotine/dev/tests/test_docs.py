'''
The bot guide (dev/docs/bot-guide.typ): every Python block runs, every bot in
it plays, every ./dealer line parses, and the guide compiles with Typst
when the typst package is installed.
'''
import json
import re
import shlex
import shutil
from pathlib import Path

import pytest

import pkbot
from engine.engine import run_match
from engine.rules import Game
from pkbot import house
from engine import cli

HERE = Path(__file__).resolve().parent
GUIDE = HERE.parent / 'docs' / 'bot-guide.typ'
BLOCKS = re.findall(r'```(\w*)\n(.*?)```', GUIDE.read_text(encoding='utf-8'), re.S)
PYTHON = [code for lang, code in BLOCKS if lang == 'python']
BOTS = [code for code in PYTHON if 'run_bot(' in code]
SNIPPETS = [code for code in PYTHON if 'run_bot(' not in code]
DEALER = [line for lang, code in BLOCKS if lang == 'sh' for line in code.splitlines()
          if line.startswith(('./dealer ', 'dealer ')) and '<' not in line]


@pytest.fixture
def guillotine_view():
    messages = json.loads((HERE / 'golden' / 'bot-view-examples.json').read_text())['messages']
    view = next((m['view'] for m in messages if m['view']['phase'] == 'guillotine'), None)
    assert view is not None, 'bot-view-examples.json has no guillotine-phase view'
    return view


def test_the_guide_has_code():
    assert BOTS and len(SNIPPETS) >= 5 and len(DEALER) >= 5


@pytest.mark.parametrize('code', BOTS, ids=lambda c: f'bot-{len(c)}')
def test_bot_blocks_play(code, tmp_path):
    bot = tmp_path / 'bot.py'
    bot.write_text(code)
    res = run_match(str(bot), str(house.path('random')), seed=3, game=Game(hands=40))
    stats = res.stats()
    assert res.outcome['a'].category == 'ok', res.output['a']
    assert stats['illegal']['a'] == 0 and stats['timeouts']['a'] == 0


@pytest.mark.parametrize('code', SNIPPETS, ids=lambda c: c.strip().splitlines()[0][:40])
def test_snippets_run(code, tmp_path, monkeypatch, guillotine_view):
    # Run where logs/m.tell exists, with a guillotine-phase state as `current_state`.
    (tmp_path / 'logs').mkdir()
    shutil.copy(HERE / 'golden' / 'tell-example.tell', tmp_path / 'logs' / 'm.tell')
    monkeypatch.chdir(tmp_path)
    ns = {name: getattr(pkbot, name) for name in dir(pkbot) if not name.startswith('_')}
    v = guillotine_view
    ns.update(current_state=pkbot.PokerState(v), game_info=pkbot.GameInfo(v['bankroll'], v['time_bank_ms'] / 1000, v['hand']))
    exec(compile(code, str(GUIDE), 'exec'), ns)


def test_snippet_outputs(capsys):
    # The comments that state an output are right.
    hands_block = next(c for c in SNIPPETS if 'print(handtype(mine))' in c)
    exec(hands_block, {})
    out = capsys.readouterr().out.split()
    assert out[:2] == ['Two', 'Pair'] and out[2] == 'True'


@pytest.mark.parametrize('line', DEALER)
def test_dealer_lines_parse(line):
    cli.build_parser().parse_args(shlex.split(line)[1:])


def test_ci_installs_the_test_extra():
    # The typst pin lives only in pyproject's test extra.
    for workflow in ('ci.yml', 'release.yml'):
        assert '".[test]"' in (HERE.parents[1] / '.github' / 'workflows' / workflow).read_text()


def test_guide_compiles(tmp_path):
    typst = pytest.importorskip('typst')
    out = tmp_path / 'guide.pdf'
    typst.compile(str(GUIDE), output=str(out))
    assert out.stat().st_size > 10000


def test_the_kit_ships_the_pdfs():
    # Participants read these, not the Typst sources (dev/docs/RELEASING.md, step 2).
    for name in ('bot-guide.pdf', 'variant.pdf'):
        assert (HERE.parents[1] / 'docs' / name).read_bytes().startswith(b'%PDF')

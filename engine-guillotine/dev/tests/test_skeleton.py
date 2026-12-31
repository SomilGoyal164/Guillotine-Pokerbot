import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import pkbot
from engine import cli

KIT_ROOT = Path(__file__).resolve().parents[2]


def test_version_matches_file():
    assert pkbot.__version__ == (KIT_ROOT / 'VERSION').read_text().strip()


def test_version_command(capsys):
    assert cli.main(['version']) == 0
    assert pkbot.__version__ in capsys.readouterr().out


def test_cli_runs_as_script():
    # What ./dealer and dealer.cmd do: run engine/cli.py directly, no install.
    out = subprocess.run([sys.executable, str(KIT_ROOT / 'engine' / 'cli.py'), 'version'],
                         capture_output=True, text=True, check=True).stdout
    assert f'{pkbot.__version__} (clone)' in out


def test_unknown_flag_is_an_error():
    with pytest.raises(SystemExit) as exit_info:
        cli.main(['version', '--bogus'])
    assert exit_info.value.code == 2


def test_requirements_match_pyproject():
    # Clone users install requirements.txt, pip users get pyproject's list: keep them identical.
    pyproject = tomllib.loads((KIT_ROOT / 'pyproject.toml').read_text())
    lines = (KIT_ROOT / 'requirements.txt').read_text().split('\n')
    assert sorted(line.strip() for line in lines if line.strip()) == sorted(pyproject['project']['dependencies'])


@pytest.mark.skipif(sys.platform == 'win32', reason='shell wrapper')
def test_dealer_works_through_a_symlink(tmp_path):
    link = tmp_path / 'dealer'
    link.symlink_to(KIT_ROOT / 'dealer')
    out = subprocess.run([str(link), 'version'], capture_output=True, text=True, check=True).stdout
    assert '(clone)' in out

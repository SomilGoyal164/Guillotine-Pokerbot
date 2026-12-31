'''
The bot-side package: runner, PokerState and actions.
'''
from pathlib import Path


def _read_version():
    '''
    VERSION sits next to this file in a pip install and at the kit root in a clone.
    '''
    here = Path(__file__).resolve().parent
    for candidate in (here / 'VERSION', here.parent.parent / 'VERSION'):
        if candidate.is_file():
            return candidate.read_text(encoding='utf-8').strip()
    raise RuntimeError('pkbot: VERSION file not found')


__version__ = _read_version()

# After __version__: the runner reads it.
from .actions import (ActionCall, ActionCheck, ActionFold, ActionKeep, ActionRaise,  # noqa: E402
                      ActionSacrifice)
from .base import BaseBot  # noqa: E402
from .runner import parse_args, run_bot  # noqa: E402
from .states import GameInfo, PokerState  # noqa: E402

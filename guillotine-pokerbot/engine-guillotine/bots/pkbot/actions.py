'''
The actions a bot can return from get_move.
'''
from collections import namedtuple


def _action(name, fields):
    base = namedtuple(name, fields)

    class Action(base):
        __slots__ = ()

        # Plain namedtuples with no fields are all equal to (): ActionFold()
        # would equal ActionCheck(). An action equals only its own kind.
        def __eq__(self, other):
            return type(self) is type(other) and tuple.__eq__(self, other)

        def __ne__(self, other):
            return not self == other

        def __hash__(self):
            return hash((name, tuple(self)))

    Action.__name__ = Action.__qualname__ = name
    return Action


ActionFold = _action('ActionFold', [])
ActionCall = _action('ActionCall', [])
ActionCheck = _action('ActionCheck', [])
ActionRaise = _action('ActionRaise', ['amount'])          # bet or raise to `amount`: your total wager this round
ActionKeep = _action('ActionKeep', [])                     # guillotine phase: keep both hole cards
ActionSacrifice = _action('ActionSacrifice', ['card'])     # guillotine phase: give up this hole card to save the doomed card

# The engine's name for each action (contracts/bot-view.md), and back.
NAMES = {ActionFold: 'fold', ActionCall: 'call', ActionCheck: 'check', ActionRaise: 'raise',
         ActionKeep: 'keep', ActionSacrifice: 'sacrifice'}
BY_NAME = {name: cls for cls, name in NAMES.items()}

'''
The game's rules live in pkbot/rules.py, so bots can import them without the
engine. This makes `engine.rules` that same module, not a copy.
'''
import sys

from pkbot import rules

sys.modules[__name__] = rules

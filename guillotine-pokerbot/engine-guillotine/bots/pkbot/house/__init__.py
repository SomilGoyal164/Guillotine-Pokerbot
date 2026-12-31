'''
House bots: `./dealer play bots/my_bot.py house:caller`. Each is an ordinary
bot file; read them for examples.
'''
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOTS = {'caller': 'caller.py', 'random': 'random_bot.py', 'tight': 'tight.py'}


def path(name):
    '''
    The file of house bot `name`, or None.
    '''
    return HERE / BOTS[name] if name in BOTS else None

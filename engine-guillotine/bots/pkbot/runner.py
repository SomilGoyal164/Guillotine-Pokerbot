'''
Talks to the engine for your bot (contracts/bot-view.md): end your bot file
with

    if __name__ == '__main__':
        run_bot(MyBot(), parse_args())
'''
import argparse
import json
import numbers
import socket
import sys
import traceback

from . import __version__
from .actions import NAMES
from .states import GameInfo, PokerState

PROTOCOL = 2   # contracts/bot-view.md; the same as engine/limits.py


def parse_args(argv=None):
    '''
    The connection the engine gives on the command line: `--tcp <port>`
    (local play) or `--fd <n>` (the server).
    '''
    parser = argparse.ArgumentParser(prog='python3 my_bot.py')
    how = parser.add_mutually_exclusive_group(required=True)
    how.add_argument('--tcp', type=int, metavar='PORT', help='engine port on 127.0.0.1')
    how.add_argument('--fd', type=int, metavar='N', help='inherited socket')
    return parser.parse_args(argv)


def connect(args):
    if args.fd is not None:
        return socket.socket(fileno=args.fd)
    return socket.create_connection(('127.0.0.1', args.tcp))


def encode(action):
    '''
    An action object as the engine's JSON fields, or None if it isn't one.
    Subclasses of the action classes count as those actions.
    '''
    name = next((NAMES[c] for c in type(action).__mro__ if c in NAMES), None)
    if name is None:
        return None
    out = {'action': name}
    if name == 'raise':
        out['to'] = _amount(action.amount)
    elif name == 'sacrifice':
        out['card'] = action.card
    return out


def _amount(amount):
    '''
    A raise amount as the int the engine wants: numpy ints and whole floats
    (pot / 2 == 120.0) are converted; anything else is sent as is, so the
    engine treats it as illegal, with a warning here.
    '''
    if isinstance(amount, numbers.Integral) and not isinstance(amount, bool):
        return int(amount)
    if isinstance(amount, numbers.Real) and not isinstance(amount, bool) and float(amount).is_integer():
        return int(amount)
    print(f'pkbot: ActionRaise({amount!r}) needs a whole number of chips; the engine will '
          'play check, else fold', file=sys.stderr)
    return amount


class Runner:
    def __init__(self, pokerbot, sock):
        self.pokerbot = pokerbot
        self.sock = sock

    def send(self, obj):
        try:
            self.sock.sendall((json.dumps(obj, separators=(',', ':'), default=str) + '\n').encode())
        except OSError:
            pass   # the engine has gone; the read loop ends next

    def _call(self, name, *args):
        '''
        Calls one of the bot's methods. An exception is printed (you see it
        locally) and the bot carries on with the next message.
        '''
        try:
            return getattr(self.pokerbot, name)(*args), True
        except Exception:
            traceback.print_exc()
            return None, False

    def run(self):
        for line in self.sock.makefile('rb'):
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get('type') == 'bye':
                return
            self.handle(msg)
        # Otherwise the engine closed the connection: nothing more to do.

    def handle(self, msg):
        kind, seq = msg.get('type'), msg.get('seq')
        if kind == 'hello':
            if msg.get('engine') != __version__:
                sys.exit(f'pkbot {__version__} cannot play engine {msg.get("engine")}: '
                         'update the kit (./dealer update) so both are the same version')
            self.send({'seq': seq, 'protocol': PROTOCOL, 'pkbot': __version__})
            return
        try:
            view = msg['view']
            info = GameInfo(view['bankroll'], view['time_bank_ms'] / 1000, view['hand'])
            state = PokerState(view, msg.get('result'))
        except Exception:
            # A view this pkbot can't read (a newer engine?): answer anyway,
            # so the bot stays in the match.
            traceback.print_exc()
            self.send({'seq': seq, **({'action': 'none'} if kind == 'act' else {'ok': True})})
            return
        if kind in ('hand_start', 'hand_end'):
            self._call('on_hand_start' if kind == 'hand_start' else 'on_hand_end', info, state)
            self.send({'seq': seq, 'ok': True})
        elif kind == 'act':
            action, ok = self._call('get_move', info, state)
            reply = encode(action)
            if ok and reply is None:
                print(f'pkbot: get_move returned {action!r}, not an action; the engine will '
                      'play check, else fold (keep in the guillotine phase)', file=sys.stderr)
            # Anything but an action is illegal: the engine plays the default and logs !i.
            self.send({'seq': seq, **(reply or {'action': 'none'})})


def run_bot(pokerbot, args):
    '''
    Connects to the engine and plays the match with `pokerbot`.
    '''
    if not callable(getattr(pokerbot, 'get_move', None)):
        raise TypeError('run_bot needs a bot with a get_move method (subclass pkbot.BaseBot)')
    sock = connect(args)
    try:
        Runner(pokerbot, sock).run()
    finally:
        sock.close()

'''
Bots that run in threads of the test process, talking to the real engine
over a real socket (inherited fd or TCP): the engine's protocol, timing and
forcing code runs as in production; only process start-up is skipped, so
thousands of matches fit in a test run.
'''
import json
import os
import random
import socket
import threading
import time

from pkbot.runner import connect, parse_args


class ThreadProcess:
    def __init__(self, target, args, sock, errors):
        self._sock = sock
        self._killed = threading.Event()
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(target, args, errors), daemon=True)
        self._thread.start()

    def _run(self, target, args, errors):
        try:
            if self._sock is None:
                self._sock = connect(args)
                if self._killed.is_set():
                    return
            target(self._sock)
        except OSError:
            pass   # the engine closed the socket (kill, crash test): just stop
        except Exception as e:   # a bug in the test bot, not a bot fault the engine should see
            errors.append(e)
        finally:
            if self._sock is not None:
                try:
                    self._sock.close()
                except OSError:
                    pass
            self._done.set()

    def poll(self):
        return 0 if self._done.is_set() else None

    def wait(self, timeout):
        return 0 if self._done.wait(timeout) else None

    def kill(self):
        self._killed.set()
        if self._sock is not None:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self._done.wait(2)

    output = b''


class ThreadLauncher:
    '''
    `bots` maps seat -> a function taking the connected socket. Exceptions
    in those functions are collected in `errors`, so tests can fail on them.
    '''

    def __init__(self, bots):
        self.bots = bots
        self.errors = []

    def launch(self, seat, bot_path, args, pass_fds, limits):
        args = parse_args(args)
        sock = None
        if args.fd is not None:
            # The engine closes its copy of the bot's fd once this returns: wrap our own now.
            args.fd = os.dup(args.fd)
            sock = connect(args)
        return ThreadProcess(self.bots[seat], args, sock, self.errors)


# --- the fuzz bots -----------------------------------------------------------------


def _lines(sock):
    buf = b''
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            return
        buf += chunk
        while b'\n' in buf:
            line, buf = buf.split(b'\n', 1)
            yield json.loads(line)


def _send(sock, obj):
    sock.sendall(json.dumps(obj).encode() + b'\n')


def legal_choice(rng, v):
    kind = rng.choice(v['legal_actions'])
    if kind == 'raise':
        lo, hi = v['raise_bounds']['min'], v['raise_bounds']['max']
        return {'action': 'raise', 'to': rng.choice([lo, hi, rng.randint(lo, hi)])}
    if kind == 'sacrifice':
        return {'action': 'sacrifice', 'card': rng.choice(v['my_cards'])}
    return {'action': kind}


def junk(rng, v, seq):
    '''
    One bad reply, as raw bytes.
    '''
    lo = (v['raise_bounds'] or {}).get('min', 20)
    hi = (v['raise_bounds'] or {}).get('max', 5000)
    options = [
        {'seq': seq, 'action': 'raise', 'to': hi + 1},
        {'seq': seq, 'action': 'raise', 'to': lo - 1},
        {'seq': seq, 'action': 'raise', 'to': float(lo)},
        {'seq': seq, 'action': 'raise', 'to': True},
        {'seq': seq, 'action': 'raise', 'to': str(lo)},
        {'seq': seq, 'action': 'raise'},
        {'seq': seq, 'action': 'sacrifice', 'card': v['board'][0] if v['board'] else 'as'},
        {'seq': seq, 'action': 'sacrifice', 'card': 'Xx'},
        {'seq': seq, 'action': 'sacrifice', 'card': None},
        {'seq': seq, 'action': 'sacrifice', 'card': ['Kd']},
        {'seq': seq, 'action': rng.choice(['fold', 'check', 'call', 'keep', 'bet', 'allin', ''])},
        {'seq': seq, 'action': None},
        {'seq': seq},
        {'seq': str(seq), 'action': 'call'},
        {'seq': None, 'action': 'call'},
        [seq, 'call'],
        'call',
    ]
    # Under MAX_LINE, so they reach the engine's JSON parser (2000 deep: a
    # RecursionError there); the 5000 bytes of x are the over-long line.
    raw = [json.dumps(rng.choice(options)).encode(), b'{"seq":', b'\xff\xfe', b'x' * 5000, b'[' * 2000 + b']' * 2000,
           json.dumps({'seq': seq, 'action': 'call', 'pad': 'y' * 3000}).encode()]
    return rng.choice(raw) + b'\n'


def fuzz_bot(seed, illegal=0.0, stale=0.0, slow=0.0, slow_s=0.0, crash=0.0):
    '''
    Random legal play; with the given probabilities per decision: a junk
    reply, stale replies first, a reply after `slow_s`, closing the socket.
    '''
    rng = random.Random(seed)

    def run(sock):
        for msg in _lines(sock):
            kind, seq = msg['type'], msg['seq']
            if kind == 'hello':
                _send(sock, {'seq': 0, 'protocol': 2, 'pkbot': 'fuzz'})
            elif kind in ('hand_start', 'hand_end'):
                _send(sock, {'seq': seq, 'ok': True})
            elif kind == 'act':
                r = rng.random()
                if r < crash:
                    return
                if r < crash + slow:
                    time.sleep(slow_s)
                if rng.random() < stale:
                    _send(sock, {'seq': seq - 1, 'action': 'fold'})
                if rng.random() < illegal:
                    sock.sendall(junk(rng, msg['view'], seq))
                else:
                    _send(sock, {'seq': seq, **legal_choice(rng, msg['view'])})
            elif kind == 'bye':
                return
    return run

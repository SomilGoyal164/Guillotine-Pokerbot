'''
Runs a match between two bot processes, using rules.py for the game and
speaking contracts/bot-view.md to the bots.

    from engine.engine import run_match
    result = run_match('bots/a.py', 'bots/b.py', seed=7)

Starting a bot goes through a launcher: locally `SubprocessLauncher`, on
the server S2's sandbox launcher, which takes the same arguments.
'''
import json
import os
import selectors
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import pkbot

from . import rules
from .limits import BYE_EXIT_S, PROTOCOL, Limits
from .transport import DEFAULT_TRANSPORT, TOO_LONG, Endpoint
from .view import result as view_result
from .view import view

ENGINE_VERSION = pkbot.__version__   # the kit's VERSION: engine and pkbot ship together
BOTS_DIR = Path(pkbot.__file__).resolve().parent.parent


# --- launching ----------------------------------------------------------------


class LocalProcess:
    '''
    A bot started by SubprocessLauncher. Keeps the first `cap` bytes of its
    stdout and stderr (the rest is read and dropped, so the bot never
    blocks on a full pipe) and passes every chunk to `echo`.
    '''

    def __init__(self, popen, cap, echo):
        self.popen = popen
        self._out = bytearray()
        self._cap = cap
        self._echo = echo
        self._killed = False
        self._reader = threading.Thread(target=self._drain, daemon=True)
        self._reader.start()

    def _drain(self):
        for chunk in iter(lambda: self.popen.stdout.read1(65536), b''):
            if len(self._out) < self._cap:
                self._out += chunk[:self._cap - len(self._out)]
            if self._echo:
                self._echo(chunk)

    def poll(self):
        return self.popen.poll()

    def wait(self, timeout):
        try:
            return self.popen.wait(timeout)
        except subprocess.TimeoutExpired:
            return None

    def kill(self):
        # The whole process group, so children the bot started go too and
        # the output pipe reaches end of file. Once only: the pid may be reused.
        if self._killed:
            return
        self._killed = True
        if hasattr(os, 'killpg'):
            try:
                os.killpg(self.popen.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        elif self.popen.poll() is None:
            self.popen.kill()
        self.popen.wait()
        self._reader.join(1)

    @property
    def output(self):
        return bytes(self._out)


class SubprocessLauncher:
    '''
    Starts `python <bot.py> <transport args>` in the bot's folder, with
    `pkbot` importable. `echo(seat, chunk)` sees the bot's output as it comes.
    '''

    def __init__(self, python=sys.executable, echo=None):
        self.python = python
        self.echo = echo

    def launch(self, seat, bot_path, args, pass_fds, limits):
        bot_path = Path(bot_path).resolve()
        env = dict(os.environ, PYTHONUNBUFFERED='1')
        env['PYTHONPATH'] = os.pathsep.join(filter(None, [str(BOTS_DIR), env.get('PYTHONPATH')]))
        popen = subprocess.Popen(
            [self.python, str(bot_path), *args], cwd=bot_path.parent, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            pass_fds=pass_fds, start_new_session=hasattr(os, 'killpg'))
        echo = (lambda chunk: self.echo(seat, chunk)) if self.echo else None
        return LocalProcess(popen, limits.output_bytes, echo)


# --- results ------------------------------------------------------------------


@dataclass
class Outcome:
    '''
    contracts/queue.md, outcome categories. `detail` is for admins only.
    '''
    category: str = 'ok'
    hand: int | None = None
    detail: str | None = None


@dataclass
class MatchResult:
    game: rules.Game
    seed: int
    hands: list = field(default_factory=list)      # each hand's final rules.Hand
    time_ms: list = field(default_factory=list)    # each hand's {seat: ms}
    outcome: dict = field(default_factory=dict)    # seat -> Outcome
    output: dict = field(default_factory=dict)     # seat -> the bot's captured output
    pkbot: dict = field(default_factory=dict)      # seat -> version from its hello reply

    @property
    def net(self):
        return {s: sum(h.net[s] for h in self.hands) for s in rules.SEATS}

    def stats(self):
        '''
        The TELL footer's numbers (TELL.md, Structure 4).
        '''
        def count(test):
            return {s: sum(1 for h in self.hands for e in h.history if e['seat'] == s and test(e))
                    for s in rules.SEATS}
        return {
            'net': self.net,
            'hands': len(self.hands),
            'showdowns': sum(h.showdown for h in self.hands),
            'time_ms': {s: sum(t[s] for t in self.time_ms) for s in rules.SEATS},
            'illegal': count(lambda e: e.get('forced') == 'i'),
            'timeouts': count(lambda e: e.get('forced') == 't'),
            # Hands whose doomed card was cut (both kept, or both sacrificed).
            'cuts': sum(h.cut is not None for h in self.hands),
            # Sacrifices taken: a card given up to save the doomed card.
            'sacrifices': {s: sum(h.sacrificed[s] is not None for h in self.hands) for s in rules.SEATS},
        }


# --- one bot during a match ---------------------------------------------------


class _Player:
    def __init__(self, seat):
        self.seat = seat
        self.process = None
        self.endpoint = None
        self.conn = None
        self.seq = 0
        self.bank_ms = 0
        self.dead = None          # forced letter for every decision once it can't play: 'x' or 't'
        self.outcome = Outcome()
        self.pkbot = None
        self.hand_ms = 0          # time charged this hand

    def stop(self, letter, category, hand, detail):
        if self.dead:
            return
        self.dead = letter
        self.outcome = Outcome(category, hand, detail)
        if self.process is not None:
            self.process.kill()


# Answers from _collect, per seat.
REPLY, ILLEGAL, TIMEOUT, CLOSED = 'reply', 'illegal', 'timeout', 'closed'


class _Match:
    def __init__(self, bots, game, seed, limits, launcher, transport, on_hand):
        self.bots = bots
        self.game = game
        self.seed = seed
        self.limits = limits
        self.launcher = launcher
        self.transport = transport
        self.on_hand = on_hand
        self.players = {s: _Player(s) for s in rules.SEATS}
        self.hand_no = 0
        self.bankroll = {s: 0 for s in rules.SEATS}
        self.result = MatchResult(game=game, seed=seed)

    # --- talking to bots

    def _send(self, p, msg, category='crash'):
        line = (json.dumps(msg, separators=(',', ':')) + '\n').encode()
        if not p.conn.send(line):
            p.stop('x', category, self.hand_no if category == 'crash' else None, 'socket closed')
            return False
        return True

    def _collect(self, waits):
        '''
        Waits for replies. `waits` maps seat -> (seq, deadline); returns
        seat -> (kind, reply dict or None, the time it arrived).
        '''
        answers = {}
        sel = selectors.DefaultSelector()
        try:
            for seat in waits:
                sel.register(self.players[seat].conn.sock, selectors.EVENT_READ, seat)
            while True:
                now = time.monotonic()
                for seat, (seq, deadline) in waits.items():
                    if seat in answers:
                        continue
                    answer = self._answer(self.players[seat].conn, seq, stale_ok=seq > 0)
                    if answer is None and self.players[seat].conn.closed:
                        answer = (CLOSED, None)
                    if now >= deadline and (answer is None or answer[0] != CLOSED):
                        answer = (TIMEOUT, None)   # read only after the deadline: late
                    if answer is not None:
                        answers[seat] = (*answer, now)
                        sel.unregister(self.players[seat].conn.sock)
                if len(answers) == len(waits):
                    return answers
                left = min(d for s, (_, d) in waits.items() if s not in answers) - now
                for key, _ in sel.select(max(left, 0)):
                    self.players[key.data].conn.read()
        finally:
            sel.close()

    @staticmethod
    def _answer(conn, seq, stale_ok):
        '''
        The first line in `conn` that answers `seq`, skipping stale ones if
        `stale_ok` (hello has nothing before it to be stale).
        '''
        for line in conn.lines():
            if line is TOO_LONG:
                return ILLEGAL, None
            try:
                reply = json.loads(line)
            except (ValueError, RecursionError):
                return ILLEGAL, None
            if not isinstance(reply, dict) or type(reply.get('seq')) is not int:
                return ILLEGAL, None
            if reply['seq'] == seq:
                return REPLY, reply
            if not stale_ok:
                return ILLEGAL, None
            # Any other seq answers a request that already timed out: discarded.
        return None

    def _ask(self, requests):
        '''
        Sends each seat its request (type, fields) at once and waits for both
        replies, each seat on its own clock. Returns seat -> (reply dict or
        None, forced letter or None). Time is charged to each bot's bank.
        '''
        out, sent = {}, []
        for seat, (kind, fields) in requests.items():
            p = self.players[seat]
            if p.dead:
                out[seat] = (None, p.dead)
                continue
            p.seq += 1
            if not self._send(p, {'type': kind, 'seq': p.seq, **fields}):
                out[seat] = (None, 'x')
                continue
            sent.append(seat)
        # Clocks start once every request is out, so a slow send to one bot
        # never eats into the other's time.
        start = time.monotonic()
        waits = {s: (self.players[s].seq, start + min(self.limits.per_action_ms, self.players[s].bank_ms) / 1000)
                 for s in sent}
        for seat, (kind, reply, at) in self._collect(waits).items():
            p = self.players[seat]
            if kind == CLOSED:
                p.stop('x', 'crash', self.hand_no, 'socket closed')
                out[seat] = (None, 'x')
                continue
            if kind == TIMEOUT:
                spent = min(self.limits.per_action_ms, p.bank_ms)
            else:
                spent = min(int((at - start) * 1000), p.bank_ms)
            p.bank_ms -= spent
            p.hand_ms += spent
            out[seat] = {TIMEOUT: (None, 't'), ILLEGAL: (None, 'i'), REPLY: (reply, None)}[kind]
            if p.bank_ms <= 0:
                # This reply still counts if it came in time; nothing after it is asked.
                p.stop('t', 'time_bank', self.hand_no, 'time bank used up')
        return out

    # --- the match

    def _start(self):
        '''
        Launches both bots and exchanges hello. A bot that fails here plays
        every decision forced (contracts/bot-view.md).
        '''
        deadline = {}
        for seat, path in zip(rules.SEATS, self.bots):
            p = self.players[seat]
            p.endpoint = Endpoint(self.transport)
            deadline[seat] = time.monotonic() + self.limits.startup_ms / 1000
            try:
                p.process = self.launcher.launch(seat, path, p.endpoint.args, p.endpoint.pass_fds, self.limits)
            except OSError as e:
                p.stop('x', 'crash_startup', None, f'launch failed: {type(e).__name__}')
            finally:
                p.endpoint.launched()
        for seat, p in self.players.items():
            if p.dead:
                continue
            p.conn = p.endpoint.accept(deadline[seat], lambda: p.process.poll() is None)
            if p.conn is None:
                self._startup_failed(p)
        hello = {seat: {'type': 'hello', 'seq': 0, 'protocol': PROTOCOL, 'engine': ENGINE_VERSION,
                        'seat': seat.upper(),
                        'game': {'hands': self.game.hands, 'stack': self.game.stack,
                                 'sb': self.game.sb, 'bb': self.game.bb},
                        'limits': self.limits.hello()}
                 for seat in rules.SEATS}
        waits = {s: (0, deadline[s]) for s, p in self.players.items()
                 if not p.dead and self._send(p, hello[s], 'crash_startup')}
        for seat, (kind, reply, _) in self._collect(waits).items():
            p = self.players[seat]
            if kind == REPLY and type(reply.get('protocol')) is int and reply['protocol'] == PROTOCOL:
                p.pkbot = reply.get('pkbot') if isinstance(reply.get('pkbot'), str) else None
                p.bank_ms = self.limits.bank_ms
            elif kind == TIMEOUT:
                self._startup_failed(p)
            else:
                p.stop('x', 'crash_startup', None, 'bad hello reply' if kind != CLOSED else 'socket closed')

    def _startup_failed(self, p):
        if p.process is not None and p.process.poll() is not None:
            p.stop('x', 'crash_startup', None, f'exited with {p.process.poll()}')
        else:
            p.stop('t', 'startup_timeout', None, 'no hello reply in time')
            if p.process is not None:
                p.process.kill()

    def _request(self, hand, kind, seats=rules.SEATS):
        return {s: (kind, {'view': view(hand, s, self.hand_no, self.bankroll[s], self.players[s].bank_ms,
                                        asking=kind == 'act')})
                for s in seats}

    def _play_hand(self):
        hand = rules.new_hand(self.game, rules.button_for(self.hand_no),
                              rules.shuffled_deck(self.seed, self.hand_no))
        for p in self.players.values():
            p.hand_ms = 0
        self._ask(self._request(hand, 'hand_start'))
        while hand.phase != 'over':
            if hand.phase == 'bet':
                (reply, forced), = self._ask(self._request(hand, 'act', [hand.to_act])).values()
                hand = rules.play_bet(hand, _action(reply), forced)
            else:
                # The guillotine: both asked at once, and neither view holds
                # the other's choice until both are in.
                answers = self._ask(self._request(hand, 'act'))
                hand = rules.play_guillotine(hand, {s: _action(r) for s, (r, _) in answers.items()},
                                            {s: f for s, (_, f) in answers.items()})
        for s in rules.SEATS:
            self.bankroll[s] += hand.net[s]
        self._ask({s: ('hand_end', {'view': view(hand, s, self.hand_no, self.bankroll[s], self.players[s].bank_ms),
                                    'result': view_result(hand, s)})
                   for s in rules.SEATS})
        return hand

    def run(self):
        try:
            self._start()
            for self.hand_no in range(1, self.game.hands + 1):
                hand = self._play_hand()
                spent = {s: self.players[s].hand_ms for s in rules.SEATS}
                self.result.hands.append(hand)
                self.result.time_ms.append(spent)
                if self.on_hand:
                    self.on_hand(self.hand_no, hand, spent)
            for seat, p in self.players.items():
                if p.conn is not None and not p.dead:
                    p.seq += 1
                    p.conn.send((json.dumps({'type': 'bye', 'seq': p.seq, 'bankroll': self.bankroll[seat]},
                                            separators=(',', ':')) + '\n').encode())
            end = time.monotonic() + BYE_EXIT_S
            for p in self.players.values():
                if p.process is not None:
                    p.process.wait(max(0, end - time.monotonic()))
        finally:
            for p in self.players.values():
                if p.process is not None:
                    p.process.kill()
                if p.conn is not None:
                    p.conn.close()
                if p.endpoint is not None:
                    p.endpoint.close()
        for seat, p in self.players.items():
            self.result.outcome[seat] = p.outcome
            self.result.output[seat] = getattr(p.process, 'output', b'')
            self.result.pkbot[seat] = p.pkbot
        return self.result


def _action(reply):
    '''
    A bot's reply as a rules.Action, unchecked (rules coerces it).
    '''
    if not isinstance(reply, dict) or not isinstance(reply.get('action'), str):
        return None
    return rules.Action(reply['action'], to=reply.get('to'), card=reply.get('card'))


def run_match(bot_a, bot_b, seed, game=None, limits=None, launcher=None, transport=None, on_hand=None):
    '''
    Plays `game.hands` hands between the bots at `bot_a` (seat A) and `bot_b`
    (seat B) and returns a MatchResult. `on_hand(hand_no, hand, time_ms)` is
    called after every hand, for logs and progress.
    '''
    return _Match((bot_a, bot_b), game or rules.Game(), seed, limits or Limits(),
                  launcher or SubprocessLauncher(), transport or DEFAULT_TRANSPORT, on_hand).run()

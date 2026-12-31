'''
How the engine and a bot are connected (contracts/bot-view.md, Transport):
newline-delimited JSON over TCP on 127.0.0.1 (`--tcp <port>`, local play,
the same on every OS) or an inherited socket (`--fd <n>`, the server
sandbox, which has no network).
'''
import socket
import time

from .limits import MAX_LINE, SEND_TIMEOUT_S

TRANSPORTS = ('tcp', 'fd')
DEFAULT_TRANSPORT = 'tcp'

TOO_LONG = object()   # a line over MAX_LINE, returned in place of its bytes


class Endpoint:
    '''
    The engine's side before the bot connects: `args` go on the bot's
    command line, `pass_fds` must be inherited by it, and `accept` waits
    for the connection.
    '''

    def __init__(self, transport):
        if transport not in TRANSPORTS:
            raise ValueError(f'unknown transport {transport!r}')
        self.transport = transport
        self._listener = self._ready = None
        self.pass_fds = ()
        if transport == 'fd':
            self._ready, theirs = socket.socketpair()
            self._theirs = theirs
            self.pass_fds = (theirs.fileno(),)
            self.args = ['--fd', str(theirs.fileno())]
        else:
            self._listener = socket.create_server(('127.0.0.1', 0))
            self.args = ['--tcp', str(self._listener.getsockname()[1])]

    def launched(self):
        '''
        Call once the bot process has started: closes the engine's copy of
        the bot's end.
        '''
        if self.transport == 'fd':
            self._theirs.close()

    def accept(self, deadline, alive):
        '''
        The Connection, or None if `deadline` (time.monotonic) passes or
        `alive()` turns false first.
        '''
        if self._ready is not None:
            sock, self._ready = self._ready, None
            return Connection(sock)
        while True:
            left = deadline - time.monotonic()
            if left <= 0 or not alive():
                return None
            self._listener.settimeout(min(left, 0.05))
            try:
                sock, _ = self._listener.accept()
            except (TimeoutError, socket.timeout):
                continue
            return Connection(sock)

    def close(self):
        for s in (self._listener, self._ready, getattr(self, '_theirs', None)):
            if s is not None:
                s.close()


class Connection:
    '''
    One bot's socket: whole JSON lines out, lines in, with lines over
    MAX_LINE cut off and reported as TOO_LONG.
    '''

    def __init__(self, sock):
        # Room for many views, so a bot that reads slowly rarely blocks a send.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 20)
        sock.setblocking(False)
        self.sock = sock
        self.closed = False      # the bot's side has gone (EOF or an error)
        self._buf = bytearray()
        self._skipping = False   # inside a line already reported TOO_LONG

    def fileno(self):
        return self.sock.fileno()

    def send(self, data):
        '''
        Writes all of `data`. False if the bot has gone, or has stopped
        reading for SEND_TIMEOUT_S (its socket buffer full): it is then
        treated as disconnected.
        '''
        try:
            self.sock.settimeout(SEND_TIMEOUT_S)
            self.sock.sendall(data)
            return True
        except OSError:
            self.closed = True
            return False
        finally:
            try:
                self.sock.setblocking(False)
            except OSError:
                pass

    def read(self):
        '''
        Reads what has arrived (call when the socket is readable). Sets
        `closed` at end of file.
        '''
        try:
            chunk = self.sock.recv(65536)
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            chunk = b''
        if not chunk:
            self.closed = True
            return
        self._buf += chunk

    def lines(self):
        '''
        Complete lines received so far, as bytes or TOO_LONG.
        '''
        out = []
        while True:
            end = self._buf.find(b'\n')
            if end < 0:
                if len(self._buf) > MAX_LINE and not self._skipping:
                    self._skipping = True
                    out.append(TOO_LONG)
                if self._skipping:
                    self._buf.clear()
                return out
            line = bytes(self._buf[:end])
            del self._buf[:end + 1]
            if self._skipping:
                self._skipping = False
            elif len(line) > MAX_LINE:
                out.append(TOO_LONG)
            else:
                out.append(line)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

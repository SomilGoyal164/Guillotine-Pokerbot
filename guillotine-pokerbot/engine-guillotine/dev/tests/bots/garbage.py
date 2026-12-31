'''
Each act gets a different kind of bad reply, then (except for the first
three kinds) the right one.
'''
import itertools

import _proto

count = itertools.count()


def answer(msg):
    sock = _proto.SOCK
    n = next(count) % 6
    seq = msg['seq']
    if n == 0:
        sock.sendall(b'{not json\n')
    elif n == 1:
        sock.sendall(b'{"seq":%d,"action":"call","pad":"%s"}\n' % (seq, b'x' * 5000))
    elif n == 2:
        sock.sendall(b'[1,2,3]\n')
    elif n == 3:
        # Stale replies are skipped; the real one follows.
        sock.sendall(b'{"seq":%d,"action":"fold"}\n{"seq":%d,"action":"fold"}\n' % (seq - 1, seq + 5))
        return _proto.passive(msg)
    elif n == 4:
        # Split across writes.
        line = b'{"seq":%d,"action":"%s"}\n' % (seq, _proto.passive(msg)['action'].encode())
        sock.sendall(line[:5])
        sock.sendall(line[5:])
    else:
        return _proto.passive(msg)


_real_connect = _proto.connect


def _connect(argv):
    _proto.SOCK = _real_connect(argv)
    return _proto.SOCK


_proto.connect = _connect
_proto.run(answer)

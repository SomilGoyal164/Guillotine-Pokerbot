'''
A bare client for contracts/bot-view.md, for engine tests (pkbot's runner is
the real one). `run(answer)` connects as the engine's arguments say and
replies to each act with answer(msg); hello, hand_start and hand_end get the
standard replies.
'''
import json
import socket
import sys


def connect(argv):
    flag, value = argv[1], argv[2]
    if flag == '--fd':
        return socket.socket(fileno=int(value))
    return socket.create_connection(('127.0.0.1', int(value)))


def send(sock, obj):
    sock.sendall((json.dumps(obj) + '\n').encode())


def run(answer, on_message=None):
    sock = connect(sys.argv)
    for line in sock.makefile('rb'):
        msg = json.loads(line)
        if on_message:
            on_message(msg)
        kind = msg['type']
        if kind == 'hello':
            send(sock, {'seq': 0, 'protocol': 2, 'pkbot': 'test'})
        elif kind in ('hand_start', 'hand_end'):
            send(sock, {'seq': msg['seq'], 'ok': True})
        elif kind == 'act':
            reply = answer(msg)
            if reply is not None:
                send(sock, {'seq': msg['seq'], **reply})
        elif kind == 'bye':
            return


def passive(msg):
    '''
    Check, else call; keep.
    '''
    legal = msg['view']['legal_actions']
    if 'keep' in legal:
        return {'action': 'keep'}
    return {'action': 'check' if 'check' in legal else 'call'}

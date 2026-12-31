import sys

import _proto

sock = _proto.connect(sys.argv)
sock.makefile('rb').readline()
_proto.send(sock, {'seq': 0, 'protocol': True})
sock.makefile('rb').readline()

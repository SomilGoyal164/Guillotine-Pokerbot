import sys
import time

import _proto

sock = _proto.connect(sys.argv)
sock.makefile('rb').readline()
_proto.send(sock, {'seq': 1, 'protocol': 2})
time.sleep(30)

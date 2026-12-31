'''
Connects and never says anything.
'''
import sys
import time

import _proto

sock = _proto.connect(sys.argv)
time.sleep(60)

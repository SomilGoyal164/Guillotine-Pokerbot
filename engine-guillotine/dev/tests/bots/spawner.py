'''
Starts a child that holds the output pipe open and outlives it, then crashes.
'''
import subprocess
import sys

import _proto


def answer(msg):
    subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    raise SystemExit(1)


_proto.run(answer)

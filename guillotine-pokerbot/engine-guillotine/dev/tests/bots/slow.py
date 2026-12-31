'''
Sleeps PKB_TEST_SLEEP seconds before every act reply.
'''
import os
import time

import _proto


def answer(msg):
    time.sleep(float(os.environ.get('PKB_TEST_SLEEP', '1')))
    return _proto.passive(msg)


_proto.run(answer)

'''
The passive bot, writing every message it gets to PKB_TEST_RECORD_<seat>.
'''
import json
import os

import _proto

out = []


def record(msg):
    out.append(msg)
    if msg['type'] == 'bye':
        seat = out[0]['seat']
        with open(os.environ['PKB_TEST_RECORD_' + seat], 'w') as f:
            json.dump(out, f)


_proto.run(_proto.passive, record)

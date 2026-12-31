'''
Raises on its first decision of hand 3.
'''
import _proto


def answer(msg):
    if msg['view']['hand'] == 3:
        raise RuntimeError('boom')
    return _proto.passive(msg)


_proto.run(answer)

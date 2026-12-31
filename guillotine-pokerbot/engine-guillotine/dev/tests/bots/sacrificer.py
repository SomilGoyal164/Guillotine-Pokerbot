'''
Checks, else calls; in the guillotine phase always sacrifices its first hole card.
'''
import _proto


def answer(msg):
    v = msg['view']
    if v['phase'] == 'guillotine':
        return {'action': 'sacrifice', 'card': v['my_cards'][0]}
    return _proto.passive(msg)


_proto.run(answer)

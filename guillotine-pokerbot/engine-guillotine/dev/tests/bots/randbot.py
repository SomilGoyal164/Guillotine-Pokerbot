'''
Random legal actions, raises and sacrifices included; with a fraction in
PKB_TEST_ILLEGAL, sometimes something illegal instead. PKB_TEST_SEED seeds it.
'''
import os
import random

import _proto

rng = random.Random()
ILLEGAL = float(os.environ.get('PKB_TEST_ILLEGAL', '0'))
JUNK = [{'action': 'raise', 'to': 10 ** 9}, {'action': 'raise', 'to': '60'}, {'action': 'fold'},
        {'action': 'sacrifice', 'card': 'as'}, {'action': 'sacrifice', 'card': None}, {'action': 'sacrifice', 'card': ['Kd']},
        {'action': 'dance'}, {'action': None}, {}]


def answer(msg):
    v = msg['view']
    if rng.random() < ILLEGAL:
        return rng.choice(JUNK)
    kind = rng.choice(v['legal_actions'])
    if kind == 'raise':
        return {'action': 'raise', 'to': rng.randint(v['raise_bounds']['min'], v['raise_bounds']['max'])}
    if kind == 'sacrifice':
        return {'action': 'sacrifice', 'card': rng.choice(v['my_cards'])}
    return {'action': kind}


def on_message(msg):
    if msg['type'] == 'hello' and os.environ.get('PKB_TEST_SEED'):
        # Seeded per seat, for repeatable logs where the two seats differ.
        rng.seed(f"{os.environ['PKB_TEST_SEED']}:{msg['seat']}")


_proto.run(answer, on_message)

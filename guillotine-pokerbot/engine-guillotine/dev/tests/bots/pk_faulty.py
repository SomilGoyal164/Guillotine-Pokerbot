'''
A pkbot bot that misbehaves on purpose: get_move raises on every 3rd call
and returns None on every 5th; on_hand_start raises on hand 2. Raises with a
numpy int and checks pkbot.rules is importable.
'''
import numpy as np

from pkbot import ActionCall, ActionCheck, ActionKeep, ActionRaise, BaseBot, parse_args, run_bot
from pkbot import rules


class Faulty(BaseBot):
    def __init__(self):
        self.calls = 0
        assert rules.other('a') == 'b'

    def on_hand_start(self, game_info, state):
        if game_info.round_num == 2:
            raise ValueError('on_hand_start broke')

    def get_move(self, game_info, state):
        self.calls += 1
        if self.calls % 3 == 0:
            raise RuntimeError('get_move broke')
        if self.calls % 5 == 0:
            return None
        if state.phase == 'guillotine':
            return ActionKeep()
        if state.can_act(ActionRaise) and state.street == 'flop':
            return ActionRaise(np.int64(state.raise_bounds[0]))
        return ActionCheck() if state.can_act(ActionCheck) else ActionCall()


if __name__ == '__main__':
    run_bot(Faulty(), parse_args())

'''
House bot "caller": checks or calls everything and always keeps both cards.
'''
from pkbot import ActionCall, ActionCheck, ActionKeep, BaseBot, parse_args, run_bot


class Caller(BaseBot):
    def get_move(self, game_info, state):
        if state.phase == 'guillotine':
            return ActionKeep()
        return ActionCheck() if state.can_act(ActionCheck) else ActionCall()


if __name__ == '__main__':
    run_bot(Caller(), parse_args())

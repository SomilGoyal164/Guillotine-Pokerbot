'''
The example bot: calls or checks every bet and always keeps both cards.
Copy it to my_bot.py to start, or read the bot guide in docs/.
'''
from pkbot import (ActionCall, ActionCheck, ActionKeep, BaseBot, GameInfo, PokerState,
                   parse_args, run_bot)


class ExampleBot(BaseBot):
    def get_move(self, game_info: GameInfo, current_state: PokerState):
        if current_state.phase == 'guillotine':
            return ActionKeep()
        if current_state.can_act(ActionCheck):
            return ActionCheck()
        return ActionCall()


if __name__ == '__main__':
    run_bot(ExampleBot(), parse_args())

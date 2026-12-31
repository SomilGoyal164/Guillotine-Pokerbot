'''
Your bot. This is the only file you upload.

Run a match:   ./dealer play bots/my_bot.py house:caller
Check it:      ./dealer check bots/my_bot.py   (the server's upload checks)
'''
import random

from pkbot import (ActionCall, ActionCheck, ActionFold, ActionKeep, ActionRaise, ActionSacrifice,
                   BaseBot, GameInfo, PokerState, parse_args, run_bot)
from pkbot.hands import score

PAIR = score(['2c', '2d', '3h', '4s', '5c'])   # the weakest pair: any score at least this is a pair or better


class MyBot(BaseBot):
    def __init__(self):
        # Called once, before the match. Set up anything you keep between hands here.
        self.rng = random.Random()

    def on_hand_start(self, game_info: GameInfo, current_state: PokerState):
        # game_info.bankroll, game_info.time_bank (seconds left), game_info.round_num
        pass

    def on_hand_end(self, game_info: GameInfo, current_state: PokerState):
        # current_state.payoff: chips won or lost this hand
        # current_state.opp_revealed_cards: the opponent's cards at a showdown
        pass

    def get_move(self, game_info: GameInfo, current_state: PokerState):
        s = current_state
        if s.phase == 'guillotine':
            # s.doomed_card is cut from the board unless exactly one player
            # sacrifices a hole card (two sacrifices cancel). Save it if that
            # makes your hand better than the cut does.
            cut_board = [c for c in s.board if c != s.doomed_card]
            for card in s.my_hand:
                rest = [c for c in s.my_hand if c != card]
                if score(rest + s.board) > score(s.my_hand + cut_board):
                    return ActionSacrifice(card)
            return ActionKeep()
        if s.street != 'pre-flop' and s.can_act(ActionRaise):
            # Bet half the pot with a pair or better.
            if score(s.my_hand + s.board) >= PAIR:
                lo, hi = s.raise_bounds
                return ActionRaise(min(hi, max(lo, s.my_wager + s.pot // 2)))
        if s.can_act(ActionCheck):
            return ActionCheck()
        if s.cost_to_call > s.pot // 2 and self.rng.random() < 0.5:
            return ActionFold()
        return ActionCall()


if __name__ == '__main__':
    run_bot(MyBot(), parse_args())

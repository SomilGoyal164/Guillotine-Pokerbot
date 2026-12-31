'''
House bot "tight": plays only strong starting hands, bets its made hands,
and sacrifices a hole card when saving the doomed card helps it more than the
cut does.
'''
from pkbot import (ActionCall, ActionCheck, ActionFold, ActionKeep, ActionRaise, ActionSacrifice,
                   BaseBot, parse_args, run_bot)
from pkbot.hands import handtype, score
from pkbot.rules import RANKS

TYPES = ['High Card', 'Pair', 'Two Pair', 'Trips', 'Straight', 'Flush', 'Full House', 'Quads', 'Straight Flush']
STRONG = set(TYPES[1:])


def handtype_rank(value):
    return TYPES.index(handtype(value))


def preflop_strength(cards):
    '''
    0 to 1: pairs and two high cards score high.
    '''
    hi, lo = sorted((RANKS.index(c[0]) for c in cards), reverse=True)
    if hi == lo:
        return 0.6 + hi / 30
    return (hi + lo) / 24 + (0.05 if cards[0][1] == cards[1][1] else 0)


class Tight(BaseBot):
    def get_move(self, game_info, s):
        if s.phase == 'guillotine':
            # Sacrifice the card whose loss costs least, if one card plus the full
            # board makes a better hand type than both cards on the cut board.
            cut_board = [c for c in s.board if c != s.doomed_card]
            keep = handtype_rank(score(s.my_hand + cut_board))
            best = max(s.my_hand, key=lambda card: score([c for c in s.my_hand if c != card] + s.board))
            if handtype_rank(score([c for c in s.my_hand if c != best] + s.board)) > keep:
                return ActionSacrifice(best)
            return ActionKeep()
        if s.street == 'pre-flop':
            strength = preflop_strength(s.my_hand)
            if strength > 0.85 and s.can_act(ActionRaise):
                lo, hi = s.raise_bounds
                return ActionRaise(min(hi, max(lo, 3 * s.opp_wager)))
            if strength > 0.6 or s.cost_to_call == 0:
                return ActionCall() if s.cost_to_call else ActionCheck()
            return ActionFold()
        made = handtype(score(s.my_hand + s.board))
        board_only = handtype(score(s.board)) if len(s.board) >= 5 else 'High Card'
        if made in STRONG and made != board_only:
            if s.can_act(ActionRaise):
                lo, hi = s.raise_bounds
                return ActionRaise(min(hi, max(lo, s.my_wager + s.pot * 2 // 3)))
            return ActionCall() if s.cost_to_call else ActionCheck()
        if s.can_act(ActionCheck):
            return ActionCheck()
        return ActionCall() if s.cost_to_call <= s.pot // 4 else ActionFold()


if __name__ == '__main__':
    run_bot(Tight(), parse_args())

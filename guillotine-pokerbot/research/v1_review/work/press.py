from pkbot import *
class Press(BaseBot):
    def get_move(self,game_info,s):
        if s.phase=='guillotine':
            return ActionKeep()
        if s.can_act(ActionRaise):
            lo,hi=s.raise_bounds
            return ActionRaise(min(hi,max(lo,s.opp_wager+s.pot+s.cost_to_call)))
        return ActionCall() if s.cost_to_call else ActionCheck()
if __name__=='__main__':
    run_bot(Press(),parse_args())

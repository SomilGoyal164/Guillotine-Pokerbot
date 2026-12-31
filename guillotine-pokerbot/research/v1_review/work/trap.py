"""Independent stress opponent. Loose early calls, selective at the river."""
from itertools import combinations
from eval7 import Card,evaluate
from pkbot import ActionKeep, ActionSacrifice, ActionCheck, ActionRaise, ActionCall, ActionFold, BaseBot, run_bot, parse_args
D={r+t:Card(r+t) for r in "23456789TJQKA" for t in "shcd"}
class Trap(BaseBot):
    def get_move(self,info,s):
        h=[D[c] for c in s.my_hand]
        b=[D[c] for c in s.board]
        if s.phase=="guillotine":
            r=[c for c in s.board if c!=s.doomed_card]
            cut=evaluate(h+[D[c] for c in r])
            save=max((evaluate(b+[h[i]]),s.my_hand[1-i]) for i in (0,1))
            return ActionSacrifice(save[1]) if (save[0]>>16)>(cut>>16) else ActionKeep()
        if s.street_cards<5:
            if s.cost_to_call>max(420,s.pot//4):
                if s.street_cards==0:
                    if s.my_hand[0][0]!=s.my_hand[1][0]: return ActionFold()
                elif evaluate(h+b)>>24<2:return ActionFold()
            return ActionCall() if s.cost_to_call else ActionCheck()
        left=[c for k,c in D.items() if k not in s.board+s.my_hand+[s.my_sacrificed_card,s.opp_sacrificed_card,s.cut_card]]
        v=evaluate(b+h)
        others=[evaluate(b+list(x)) for x in combinations(left,1 if s.opp_sacrificed_card else 2)]
        q=(sum(v>a for a in others)+.5*others.count(v))/len(others)
        if q>.946 and s.can_act(ActionRaise):return ActionRaise(s.raise_bounds[1])
        if s.cost_to_call:
            return ActionCall() if q>min(.82,s.cost_to_call/(s.pot+s.cost_to_call)+.31) else ActionFold()
        return ActionCheck()
if __name__=='__main__':run_bot(Trap(),parse_args())

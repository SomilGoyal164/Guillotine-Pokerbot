"""Local challenge rival. Re-raises frequently and bluffs most of its weak river hands.
Reproducible random choices for each hand, no read of any rival's code or files.
"""
from itertools import combinations
from random import Random
from eval7 import Card,evaluate
from pkbot import (BaseBot,ActionCall,ActionCheck,ActionFold,ActionKeep,
                   ActionRaise,ActionSacrifice,parse_args,run_bot)

RANKS="23456789TJQKA"
C={a+b:Card(a+b) for a in RANKS for b in 'hdcs'}

class Bluffer(BaseBot):
    def on_hand_start(self, info, s):
        self.rng=Random(info.round_num*33911 + (4583 if s.is_bb else 0))

    def get_move(self, info, s):
        def bet(target):
            lo,hi=s.raise_bounds
            return ActionRaise(max(lo,min(hi,int(target)))) if hi else stay()
        def stay():
            return ActionCall() if s.cost_to_call else ActionCheck()
        rng=self.rng
        if s.street_cards==0:
            x,y=sorted(RANKS.index(z[0]) for z in s.my_hand)
            strength=16+x if x==y else y*1.42+x*.65+(s.my_hand[0][1]==s.my_hand[1][1])
            if s.opp_wager==20:
                return bet(50 if not s.is_bb else 78) if strength>11 else stay()
            if s.opp_wager<90:
                if strength>18 or rng.random()<.14:
                    return bet(s.opp_wager*3.3)
                return stay() if strength>8 else ActionFold()
            if strength>25:
                return bet(5000)
            if s.opp_wager>=700:
                return stay() if strength>23 else ActionFold()
            return stay() if strength>15 else ActionFold()
        hand=[C[c] for c in s.my_hand]
        board=[C[c] for c in s.board]
        if s.phase=='guillotine':
            cut=evaluate(hand+[C[c] for c in s.board if c!=s.doomed_card])
            saved,discard=max((evaluate(board+[hand[i]]),s.my_hand[1-i]) for i in (0,1))
            return ActionSacrifice(discard) if saved>>16>cut>>16 else ActionKeep()
        if s.street_cards<5:
            rank=evaluate(hand+board)>>24
            if s.cost_to_call:
                if rank>=3 and s.opp_wager<480:return bet(s.opp_wager+int(.95*(s.pot+s.cost_to_call)))
                if rank>=2 or s.cost_to_call<.24*s.pot or (rank and s.cost_to_call<.52*s.pot):
                    return stay()
                return ActionFold()
            if rank>=2 or rng.random()<(.48 if rank else .18):
                return bet((1.45 if s.street_cards==4 else .55)*s.pot)
            return stay()
        dead=set(s.board+s.my_hand+[s.cut_card,s.my_sacrificed_card,s.opp_sacrificed_card])
        left=[c for k,c in C.items() if k not in dead]
        values=[evaluate(board+list(pair)) for pair in combinations(left,1 if s.opp_sacrificed_card else 2)]
        h=evaluate(hand+board)
        q=(sum(v<h for v in values)+.5*values.count(h))/len(values)
        price=s.cost_to_call/(s.pot+s.cost_to_call)
        if s.cost_to_call:
            if q>.965:return bet(5000)
            if q>price+(.33 if s.my_wager else .23):return stay()
            return ActionFold()
        if q>.90 or (q<.46 and rng.random()<.91):
            return bet(2.85*s.pot)
        if q>.68:return bet(.68*s.pot)
        return stay()

if __name__=='__main__':run_bot(Bluffer(),parse_args())

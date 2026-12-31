"""Practice rival: raise broadway hands, then bet using random-hand equity.
It has no memory and models the cut as automatic at the flop and turn.
"""
import random
from eval7 import Card, evaluate
from pkbot import (ActionCall,ActionCheck,ActionRaise,ActionSacrifice,ActionKeep,ActionFold,
                   BaseBot,parse_args,run_bot)
R='23456789TJQKA'
cards={r+s:Card(r+s) for r in R for s in 'cdhs'}
class Rival(BaseBot):
    def __init__(self):
        self.rng=random.Random(8431)
    def get_move(self,info,s):
        a,b=s.raise_bounds
        def bet(n):
            if b:return ActionRaise(min(b,max(a,int(n))))
            return ActionCall() if s.cost_to_call else ActionCheck()
        def play():
            return ActionCall() if s.cost_to_call else ActionCheck()
        if s.street_cards==0:
            x,y=sorted(R.index(c[0]) for c in s.my_hand)
            strength=(x+1.5*y)/30+.06*(s.my_hand[0][1]==s.my_hand[1][1])
            if x==y:strength=.68+x*.045
            if strength>.98:return bet(3.1*max(20,s.opp_wager))
            if s.opp_wager>500:return play() if strength>.87 else ActionFold()
            if s.opp_wager>100:return play() if strength>.69 or x==y else ActionFold()
            if strength>.83:return bet(3.1*max(20,s.opp_wager))
            if strength>.48 and not s.is_bb and s.opp_wager==20:return bet(52)
            if s.opp_wager>20:return play() if strength>.44 else ActionFold()
            return play() if s.is_bb or strength>.31 else ActionFold()
        hand=[cards[c] for c in s.my_hand]
        board=[cards[c] for c in s.board]
        if s.phase=='guillotine':
            cut=evaluate(hand+[cards[c] for c in s.board if c!=s.doomed_card])
            saved,i=max((evaluate(board+[hand[1-i]]),i) for i in (0,1))
            return ActionSacrifice(s.my_hand[i]) if (saved>>16)>(cut>>16) else ActionKeep()
        dead=set(s.my_hand+s.board+[s.my_sacrificed_card,s.opp_sacrificed_card,s.cut_card])
        unseen=[k for k in cards if k not in dead]
        q=0.
        for _ in range(94):
            n=1 if s.opp_sacrificed_card else 2
            sample=self.rng.sample(unseen,n+5-s.street_cards)
            pool=s.board+sample[n:]
            if s.street_cards!=5:
                pool.remove(max(pool,key=lambda c:R.index(c[0])))
            v=[cards[c] for c in pool]
            m=evaluate(hand+v)
            o=evaluate(v+[cards[c] for c in sample[:n]])
            q+=(m>o)+.5*(m==o)
        q/=94
        cost=s.cost_to_call
        if cost and q < cost/(cost+s.pot)+(.30 if s.my_wager else .15):
            return ActionFold()
        if q > (.91 if cost else .645) or (not cost and q<.30 and self.rng.random()<.21):
            return bet(s.opp_wager+.74*(cost+s.pot))
        return play()
if __name__=='__main__':run_bot(Rival(),parse_args())

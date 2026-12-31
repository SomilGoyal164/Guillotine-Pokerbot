"""Direct paired policy regression, no full games."""
from itertools import combinations
from collections import Counter
from random import Random
from types import SimpleNamespace as S
import arena_a_g8 as orig, arena_a12_nofold as c

def hist(me,price):
    seq=[dict(action='blind',by='me',street_cards=0,to=10),dict(action='blind',by='opp',street_cards=0,to=20)]
    if price>20:
        seq += [dict(action='call',by='me',street_cards=0,to=me),dict(action='raise',by='opp',street_cards=0,to=price)]
    return seq

for price,my,stack,oppchips,label in [(20,10,4990,4980,'initial SB'),(80,20,4980,4920,'ordinary isolation'),(900,20,4980,4100,'900'),(1000,20,4980,4000,'1000'),(5000,20,4980,0,'opponent all-in'),(80,20,60,4920,'closed to our short stack'),(80,20,4980,0,'synthetic opp all-in below 1000')]:
    d=Counter();p=c.Profile()
    for pair in combinations(c.DECK,2):
        for i in range(2):
            cost=price-my
            s=S(my_hand=list(pair),history=hist(my,price),cost_to_call=cost,my_wager=my,opp_wager=price,my_chips=stack,opp_chips=oppchips,pot=price+my,is_bb=False,
                can_act=lambda cls:cls in (c.ActionFold,c.ActionCall,c.ActionRaise),
                raise_bounds=(price*2-my,5000))
            old=orig.preflop(s,p,Random(i));new=c.preflop(s,p,Random(i))
            if str(old)!=str(new):
                assert price<1000 and oppchips>0 and cost<stack
                assert isinstance(old,c.ActionFold) and isinstance(new,c.ActionCall)
                d['changed']+=1
            if isinstance(old,c.ActionFold):d['old_folds']+=1
            if isinstance(new,c.ActionFold):d['new_folds']+=1
    expected=price<1000 and oppchips>0 and price-my<stack
    assert d['changed']==(d['old_folds'] if expected else 0)
    print(label,dict(d))

# Wrapper's no-cost fallback must only produce legal check; A8 normally
# has no fold when it has no cost, so test this synthetic edge directly.
parent=c.preflop_a8_original
c.preflop_a8_original=lambda *a,**k:c.ActionFold()
s=S(opp_wager=20,opp_chips=4980,my_chips=4980,cost_to_call=0,can_act=lambda cls:cls==c.ActionCheck)
assert isinstance(c.preflop(s,None,None),c.ActionCheck)
s.can_act=lambda cls:False
assert isinstance(c.preflop(s,None,None),c.ActionFold)
c.preflop_a8_original=parent
print('forced synthetic no-cost and illegal-call/check guards pass')

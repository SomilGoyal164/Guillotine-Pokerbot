"""Paired direct decision regression, no full games."""
from itertools import combinations
from collections import Counter
from types import SimpleNamespace as S
from random import Random
import arena_a_g8 as parent, arena_a12_nofold as a12, arena_a13_cap250 as cap250, arena_a13_cap500 as cap500

def hist(my,price):
    h=[dict(action='blind',by='me',street_cards=0,to=10),dict(action='blind',by='opp',street_cards=0,to=20)]
    if price>20:
        h.extend([dict(action='call',by='me',street_cards=0,to=my),dict(action='raise',by='opp',street_cards=0,to=price)])
    return h

for price,short in [(20,None),(80,None),(249,None),(250,None),(499,None),(500,None),(900,None),(1000,None),(5000,None),(80,60)]:
    my=10 if price==20 else 20
    stack=5000-my if short is None else short
    cost=price-my
    p=parent.Profile();counts=Counter()
    for pair in combinations(parent.DECK,2):
        for seed in range(2):
            s=S(my_hand=list(pair),history=hist(my,price),cost_to_call=cost,my_wager=my,opp_wager=price,my_chips=stack,opp_chips=5000-price,pot=my+price,is_bb=False,can_act=lambda cls:cls in (parent.ActionFold,parent.ActionCall,parent.ActionRaise),raise_bounds=(2*price-my,5000))
            old=parent.preflop(s,p,Random(seed))
            counts['A8_fold']+=isinstance(old,parent.ActionFold)
            for mod,cap in [(a12,1000),(cap250,250),(cap500,500)]:
                new=mod.preflop(s,p,Random(seed))
                counts[f'{cap}_fold']+=isinstance(new,parent.ActionFold)
                expect=parent.ActionCall() if isinstance(old,parent.ActionFold) and price<cap and 5000-price>0 and cost<stack else old
                assert new==expect,(price,cap,old,new,expect)
                if new!=old: counts[f'{cap}_converted']+=1
    print(price,'closed' if short else 'open',dict(counts),flush=True)

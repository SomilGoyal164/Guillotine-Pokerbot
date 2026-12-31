"""Paired D1/G6 observable-state pricing/containment tests; not match results."""
from random import Random
from types import SimpleNamespace
from arena_d_v7 import betting as incumbent
from arena_d_g6 import betting as new, river_value_price, Profile, clip
from pkbot import ActionRaise, ActionCheck
from math import sqrt
from collections import Counter

def state(street=5, cost=0):
    return SimpleNamespace(is_bb=False, pot=400, cost_to_call=cost, opp_wager=cost,
                          my_wager=0, my_chips=4600, opp_chips=4600-cost,
                          street_cards=street, raise_bounds=(max(20,2*cost),4600),
                          can_act=lambda action: True)

# Closed-form first-order condition and local peak under the stated model.
for q in [.64,.76,.85,.93]:
    for k in [.5,1.,2.]:
        x=(1/sqrt(2*(1-q))-1)/k
        def objective(b): return b*(1/(1+k*b)-2*(1-q))
        assert objective(x)>objective(x+.001) and objective(x)>objective(x-.001)

def profile(kind):
    p=Profile()
    if kind=='calling':
        rows=[(2,24),(3,24),(6,24)]
    elif kind=='folding':
        rows=[(12,24),(17,24),(19,24)]
    else:
        rows=[(0,0)]*3
    for i,counts in enumerate(rows):
        p.counts[('first_bet',5,True,i)]=list(counts)
    return p

changes=Counter()
for j in range(6):
    for kind in ('calling','neutral','folding'):
        p=profile(kind)
        for eq in (.63,.68,.74,.79,.86,.93):
            a,b = Random(j),Random(j)
            d1 = incumbent(state(),p,a,eq)
            g6 = new(state(),p,b,eq)
            assert isinstance(g6,ActionRaise) and isinstance(d1,ActionRaise)
            assert a.getstate()==b.getstate()
            assert 20<=g6.amount<=4600
            if g6.amount!=d1.amount:
                changes['increased' if g6.amount>d1.amount else 'decreased']+=1
# No new RNG, bets, or changes outside scope.
for q in (.01,.25,.46,.59,.96,.99):
    for j in range(8):
        p=profile('neutral')
        s=state()
        a,b=Random(j),Random(j)
        assert incumbent(s,p,a,q)==new(s,p,b,q)
        assert a.getstate()==b.getstate()
for q in (.65,.76,.85):
    for cost in (100,300):
        p=profile('folding')
        a,b=Random(11),Random(11)
        assert incumbent(state(cost=cost),p,a,q)==new(state(cost=cost),p,b,q)
        assert a.getstate()==b.getstate()
p=profile('calling'); s=state()
for act in (ActionCheck(),ActionRaise(20),ActionRaise(4600)):
    assert river_value_price(s,p,.78,.72,act) is act
print("theory, scope, legal bounds and RNG checks passed; 108 synthetic paired value opportunities:",dict(changes))

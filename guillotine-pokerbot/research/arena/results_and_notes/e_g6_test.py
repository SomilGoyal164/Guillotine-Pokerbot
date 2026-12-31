"""Focused E6 test; from engine root set PYTHONPATH to deps, engine, bots."""
from types import SimpleNamespace as NS
from math import isclose
import arena_e_g6 as e
from random import Random

for mass in [0,.19,.4,.73,1.]:
    for k in [1.,1.8,4.,10.]:
        fn=lambda u,t=0: e.e6_share(u,t,k,.2,mass)
        prev=fn(0)
        assert abs(prev)<1e-12 and abs(fn(1)-1)<1e-12
        for i in range(1,1001):
            new=fn(i/1000)
            assert new>=prev-1e-12
            if mass: assert (new-prev)*1000 <= 1/mass+1e-8
            prev=new
        assert isclose(fn(.44,.18),(fn(.35)+fn(.53))*.5)
assert e.e6_share(.5,1.,4.,.1,.4)==.5
# Effective density cap is a probability-compatibility correction, not
# an arbitrary score multiplier. No cap / ties must match parent expression.
assert isclose(e.e6_share(.6,0,4.,.25,.05), .25*.6+.75*.6**4)
prof=e.Profile()
for bb,amount in [(True,50),(False,0)]:
    ent=lambda seat,st,a,**kw: dict(by=seat,street_cards=st,action=a,**kw)
    # 25/25 matched preflop => 50 chips river entry pot.
    hist=[ent("me",0,"blind",to=10),ent("opp",0,"blind",to=25),
          ent("me",0,"call",to=25),ent("opp",0,"check"),
          ent("opp",3,"check"),ent("me",3,"check"),
          ent("opp",4,"check"),ent("me",4,"check"),
          ent("opp",5,"keep"),ent("me",5,"keep")]
    if bb:
        hist.extend([ent("me",5,"check"),ent("opp",5,"raise",to=amount),ent("me",5,"fold")])
    else:
        hist.extend([ent("opp",5,"check"),ent("me",5,"check")])
    s=NS(history=hist, is_bb=bb, pot=50+amount,my_wager=0,opp_wager=amount,
         opp_revealed_cards=[],opp_sacrificed_card=None)
    prof.update(s,{})
assert list(prof.open_prices[True])==[1.] and list(prof.open_prices[False])==[0.]
assert e.e6_price_frequencies(prof,True,1,.38) is None
prof.open_prices[True].clear()
prof.open_prices[True].extend([.6]*80+[0.]*20)
prof.open_prices[False].clear()
prof.open_prices[False].extend([.6]*8+[0.]*92)
pool=prof.rate(('lead',5),.38,16)
r1=e.e6_price_frequencies(prof,True,.6,pool)
r2=e.e6_price_frequencies(prof,False,.6,pool)
assert r1[0]>r2[0] and .70<r1[1]<.8 and 0<r2[1]<.08
assert e.e6_price_frequencies(prof,True,1.2,pool)[1]<1e-8
q=.62;price=.6;cost=200
old=e.facing_river(prof,q,price,cost,False)
deltas=[]
for bb,action,expected in [(True,e.ActionFold,e.ActionCall),(False,e.ActionCall,e.ActionFold)]:
    rates=r1 if bb else r2
    new=e.facing_river(prof,q,price,cost,False,(*rates,0.))
    revised=old+e.clip(new-old,-.08,.08);deltas.append(revised-old)
    hurdle=(revised+old)*.5
    prof.e6_boundary=(q,price,cost,hurdle,old)
    assert isinstance(e.e6_actual_action(NS(is_bb=bb),prof,0.,action()),expected)
    ref=e.ActionRaise(200)
    assert e.e6_actual_action(NS(is_bb=bb),prof,0.,ref) is ref
    ref=action()
    assert e.e6_actual_action(NS(is_bb=bb),prof,None,ref) is ref
print("PASS: monotone/normalized conditional CDF and density ceiling; ties, no-cap identity, opening observations incl checks, small-n gate, price and position specificity, fold->call / call->fold, unchanged raises and emergency fallback; synthetic holdout delta",deltas)

"""Focused synthetic regression; use project's engine/bots/deps PYTHONPATH."""
import arena_e_g7 as e
from types import SimpleNamespace as NS
from random import Random
from math import isclose

opp=lambda act,**kw: dict(street_cards=5,by="opp",action=act,**kw)
me=lambda act,**kw: dict(street_cards=5,by="me",action=act,**kw)
p=e.Profile()
for act in ('fold','call','raise'):
    h=[opp("sacrifice"),me("keep"),opp("check"),me("raise",to=40),
       opp(act,to=100 if act=='raise' else 40)]
    e.e7_observe(p,NS(history=h,is_bb=False,opp_sacrificed_card="2h",
                     my_sacrificed_card=None,pot=240,my_wager=40,opp_wager=100))
assert list(p.e7_first)==[(1,False)]*3
assert list(p.e7_response)==[(1,.4,k) for k in ("fold","call","raise")]
for stack_role in (True,False):
    e.e7_observe(p,NS(history=[opp("raise",to=20)],is_bb=stack_role,
                     opp_sacrificed_card=None,my_sacrificed_card=None,
                     pot=220,my_wager=0,opp_wager=20))
assert list(p.e7_first)[-1]==(0,True)
assert len(p.e7_first)==4 and len(p.e7_response)==3
# A shallow-stack bet cannot calibrate deep-stack raising risk.
e.e7_observe(p,NS(history=[opp("check"),me("raise",to=1500),opp("call",to=1500)],
                 is_bb=False,opp_sacrificed_card=None,my_sacrificed_card=None,
                 pot=10000,my_wager=1500,opp_wager=1500))
assert len(p.e7_response)==3
for q,t in ((.5,1.),(.5,0.),(.64,.15),(.85,.3)):
    w,tt=e.e7_share_after_check(q,t,.3)
    assert 0<=w<=1 and 0<=tt<=1 and w+tt<=1+1e-12
    assert w+tt*.5>=q-1e-12
    if t==1: assert w==0 and tt==1
s=NS(is_bb=False,cost_to_call=0,my_wager=0,opp_wager=0,my_chips=4900,opp_chips=4900,
     pot=100,history=[opp("check")],opp_sacrificed_card="2h",
     my_sacrificed_card=None,raise_bounds=(20,4900),can_act=lambda c:c==e.ActionRaise)
i=NS(bankroll=0,round_num=500)
rng=Random(441)
assert e.e7_rates(p,s,.42) is None
assert e.e7_thin_value(s,p,rng,i,(.63,False,False),0.,e.ActionRaise(40))==e.ActionRaise(40)
p.e7_first.clear();p.e7_first.extend([(1,False)]*130+[(1,True)]*18)
p.e7_response.clear();p.e7_response.extend([(1,.42,'call')]*94+[(1,.42,'fold')]*5+[(1,.42,'raise')])
before=rng.getstate()
new=e.e7_thin_value(s,p,rng,i,(.6,False,False),0.,e.ActionCheck())
assert isinstance(new,e.ActionRaise) and rng.getstate()!=before
forecast=e.e7_rates(p,s,.42)
assert forecast[0]<.13 and forecast[1]<.04
assert e.e7_utility_bounds(.60,0,42,100,i,forecast)[0]>.025
p.e7_response.clear();p.e7_response.extend([(1,.42,'call')]*22+[(1,.42,'fold')]*60+[(1,.42,'raise')]*18)
# Strong evidence of bad thin-value response; action actually changes.
forecast=e.e7_rates(p,s,.42)
assert e.e7_utility_bounds(.64,0,42,100,i,forecast)[1]<-.025
before=rng.getstate()
assert isinstance(e.e7_thin_value(s,p,rng,i,(.64,False,False),0.,e.ActionRaise(42)),e.ActionCheck)
assert e.e7_thin_value(s,p,rng,i,(.64,True,False),0.,e.ActionRaise(42))==e.ActionRaise(42)
assert e.e7_thin_value(s,p,rng,i,(.2,False,False),0.,e.ActionCheck())==e.ActionCheck()
assert e.e7_thin_value(s,p,rng,i,(.64,False,False),None,e.ActionRaise(42))==e.ActionRaise(42)
assert e.e7_thin_value(s,p,rng,i,(.64,False,False),0.,e.ActionCheck())==e.ActionCheck()
assert rng.getstate()==before
# Saturated match score is a fallback, not a made-up probability.
assert e.e7_utility_bounds(.65,0,42,100,NS(bankroll=1e7,round_num=1000),forecast) is None
print("PASS: observed three-way reactions/context/depth; conditional ties; both actual action changes; unchanged RNG on rejected probe; strength, eligibility, estimator and saturation guards")

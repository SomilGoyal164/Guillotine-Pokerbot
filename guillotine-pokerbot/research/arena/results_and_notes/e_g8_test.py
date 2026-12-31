"""E8 focused regression; run from engine root with deps:root:bots PYTHONPATH."""
from types import SimpleNamespace as N
from random import Random
from math import isclose
import arena_e_g8 as e

opp=lambda act,**kw: dict(street_cards=5,by="opp",action=act,**kw)
me=lambda act,**kw: dict(street_cards=5,by="me",action=act,**kw)
p=e.Profile()
for is_bb in (False,True):
    for act,to in (("fold",40),("call",40),("raise",120)):
        hist=([opp("check")] if not is_bb else [])+[me("raise",to=40),opp(act,to=to)]
        e.e8_observe(p,N(history=hist,is_bb=is_bb,opp_sacrificed_card="2h",
                         my_sacrificed_card=None,pot=100+40+to,my_wager=40,opp_wager=to))
assert len(p.e8_first)==3 and len(p.e8_response)==6
assert list(p.e8_response)==[(1,pos,.4,a,3. if a=="raise" else 0.) for pos in (False,True)
                             for a in ("fold","call","raise")]
# No-opponent-first-bet, tiny stack, and later own re-raise aren't response samples.
for hist,base in (([opp("raise",to=40),me("raise",to=120),opp("call",to=120)],100),
                  ([me("raise",to=40),opp("call",to=40)],6000)):
    e.e8_observe(p,N(history=hist,is_bb=True,opp_sacrificed_card=None,my_sacrificed_card=None,
                     pot=base+80,my_wager=40,opp_wager=40))
assert len(p.e8_response)==6
s=N(is_bb=False,cost_to_call=0,my_wager=0,opp_wager=0,my_chips=4900,opp_chips=4900,
     pot=100,history=[opp("check")],opp_sacrificed_card="2h",
     my_sacrificed_card=None,raise_bounds=(20,4900),can_act=lambda c:c==e.ActionRaise)
i=N(bankroll=0,round_num=500)
p=e.Profile();rng=Random(441);before=rng.getstate()
assert e.e8_rates(p,s,.42) is None
assert e.e8_thin_value(s,p,rng,i,(.60,False,False),0.,e.ActionCheck())==e.ActionCheck()
assert rng.getstate()==before
# All observations from other role/context and different price: pooled
# evidence becomes usable where E7 had NONE (zero local price matches).
p.e8_response.extend([(0,True,1.0,'call',0.)]*12)
assert e.e8_rates(p,s,.42) is not None
assert e.e8_rates(p,s,.42)[-1]>=3

def profile(counts):
    p=e.Profile()
    # Mixed response histories across realistic sizes, contexts, positions.
    for mode,n in zip(('call','fold','raise'),counts):
        for j in range(n):
            p.e8_response.append((j%3,bool(j%2),(.4,.52,.75,1.1)[j%4],mode,3. if mode=='raise' else 0.))
    p.e8_first.extend([(j%3,j%6==0) for j in range(40)])
    return p
sticky=profile((32,3,1));hostile=profile((6,22,12))
for p,eq,baseline,expected in [(sticky,.60,e.ActionCheck(),e.ActionRaise),
                              (hostile,.62,e.ActionRaise(55),e.ActionCheck)]:
    a=e.e8_thin_value(s,p,Random(441),i,(eq,False,False),0.,baseline)
    assert isinstance(a,expected),(p,eq,baseline,a)
    forecast=e.e8_rates(p,s,.55)
    assert forecast[-1]>12
    lo,hi=e.e8_utility_bounds(p,eq,0,55,100,4900,i,forecast)
    assert lo<=hi
    if expected==e.ActionRaise:assert lo>.018
    else:assert hi<-.018
# Guard no virtual hand / no calls; upper/lower tied outcome accurate.
for q,t in ((.5,1.),(.63,.20),(.58,0.)):
    w,tt=e.e8_share_after_check(q,t,.38)
    assert 0<=w<=1 and 0<=tt<=1 and w+tt<=1+1e-12
    if t==1:assert w==0 and tt==1
f=e.e8_rates(hostile,s,.55)
assert e.e8_utility_bounds(hostile,.64,0.,55,100,4900,N(bankroll=1e7,round_num=1000),f) is None
for q,top,bottom,t,action in ((.64,True,False,0.,e.ActionRaise(50)),
                             (.65,False,False,None,e.ActionRaise(50)),
                             (.2,False,False,0.,e.ActionCheck()),
                             (.64,False,False,0.,e.ActionCall())):
    rng=Random(441);before=rng.getstate()
    assert e.e8_thin_value(s,hostile,rng,i,(q,top,bottom),t,action)==action
    assert rng.getstate()==before
# Rejected check-to-bet probe preserves parent RNG.
rng=Random(441);before=rng.getstate()
assert e.e8_thin_value(s,hostile,rng,i,(.60,False,False),0.,e.ActionCheck())==e.ActionCheck()
assert rng.getstate()==before
print("PASS: positional pooled observations, nonlocal usable coverage, all-consecutive response extraction, shallow-stack exclusion, actual check→bet and bet→check in moderate mixed histories, sparse fallback, tie/utility/strength/RNG guards")

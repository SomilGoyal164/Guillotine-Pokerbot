"""Regression: same D1 rollout and thresholds except unsupported turn option bonus."""
from types import SimpleNamespace as S
from random import Random
import arena_d_v7 as old
import arena_d_g7 as new
from pkbot import ActionCall, ActionFold

def test_state(street=4,cost=718,board=None):
    return S(street_cards=street, pot=1039, cost_to_call=cost,
             my_chips=4000, opp_chips=4000, is_bb=False, my_wager=0,
             opp_wager=cost, raise_bounds=(max(20,2*cost),4000),
             can_act=lambda a: True, history=[], my_hand=['Ah','Tc'],
             board=board or ['5s','Jh','7d','Td'][:street])

p=new.Profile()
p.prices[5,False].extend([1.265]*10)
p.counts['lead',5]=[66.4,100]
p.counts['weak','lead']=[31.9,100]
p.counts['aggression']=[15.25,100]
s=test_state()
split=[(.86,3.,.99,3.)]*13+[(.05,3.,.12,3.)]*11+[(.12,3.,.86,3.)]*16
whole=[((x+y)/2,6.) for x,_,y,_ in split]
eq=sum(v for v,_ in whole)/len(whole)
d=S(future_profile=whole,split_profile=split,exposed=False,made=2,useful_draw=lambda:False)
rng1,rng2=Random(0),Random(0)
assert old.betting(s,p,rng1,eq,draws=d)==ActionCall()
assert new.betting(s,p,rng2,eq,draws=d)==ActionFold()
assert rng1.getstate()==rng2.getstate()
adj=old.turn_adjustment(s,p,d,eq)
assert new.turn_adjustment(s,p,d,eq)==adj
assert 0<d.option_bonus_bias<=adj
# Low noise or no positive option bonus cannot tighten.
d.split_profile=[(v,w/2,v,w/2) for v,w in whole]
assert new.turn_adjustment(s,p,d,eq)==adj and d.option_bonus_bias<1e-12
assert new.betting(s,p,Random(0),eq,draws=d)==ActionCall()
assert new.split_option_bias(-.1,10,1,-.03,1)==0
assert new.split_option_bias(.02,.01,1,.013,1)==0
assert new.split_option_bias(.02,.10,1,.013,1)==.013
# Compare original numerical rollout and RNG consumption for varied states and effort.
n=0
for i in range(8):
    for street in (3,4):
        for effort in (.2,.65,1.2):
            s=test_state(street)
            p=old.Profile()
            a,b=Random(9000+i),Random(9000+i)
            da,db=old.Draws(s),new.Draws(s)
            aeq=old.runout_equity(s,p,a,effort,da)
            beq=new.runout_equity(s,p,b,effort,db)
            assert aeq==beq,(aeq,beq)
            assert da.strong_finish==db.strong_finish
            assert da.future_profile==db.future_profile
            assert a.getstate()==b.getstate()
            if street==4:
                assert len(db.split_profile)==len(db.future_profile)
                for (v,w),(v1,w1,v2,w2) in zip(db.future_profile,db.split_profile):
                    assert abs(w-(w1+w2))<1e-12
                    assert abs(v*w-v1*w1-v2*w2)<1e-12
            x=old.betting(s,p,a,aeq,draws=da)
            y=new.betting(s,p,b,beq,draws=db)
            if x!=y:
                assert street==4 and y==ActionFold() and x!=ActionFold()
            n+=1
print("D7 regression passed: exact 48 original rollout/strong-finish/RNG/profile matches, noisy marginal turn call became fold, identical-split control unchanged.")

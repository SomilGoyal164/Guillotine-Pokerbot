"""Focused actual-card CDF/decision regression. Run from engine root."""
from types import SimpleNamespace as N
from random import Random
from time import monotonic
from math import isclose
import arena_e_g9 as e
import guillotine_v9 as v

board=['As','Kh','7d','7c','2s']; hand=['Ad','4s']
s=N(my_hand=hand,board=board,doomed_card='As',my_chips=4800,opp_chips=4800,history=[])
event=lambda a:dict(action=a,by='opp',street_cards=5)
for given,ours,both in [(None,None,False),(None,None,True),(None,'4s',False),('Qh',None,False)]:
    r=e.River();base=v.River()
    a=r.decide(s,e.Profile(),Random(102),1.,monotonic()+5)
    b=base.decide(s,v.Profile(),Random(102),1.,monotonic()+5)
    assert repr(a)==repr(b)
    public=N(opp_sacrificed_card=given,my_sacrificed_card=ours,
             history=[event("sacrifice")] if both else [event("keep")],
             board=board if given or ours else board[1:])
    x,y=r.outcome(public),base.outcome(public)
    assert x==y,(x,y)
    mine=r.hero[1] if given else r.hero[2] if ours else r.hero[0]
    lo,hi=r.rank_interval(mine)
    assert isclose(x[0],(lo+hi)/2.,abs_tol=1e-11)
    assert isclose(r.tie_mass,hi-lo,abs_tol=1e-11)
    assert (r.soft_weight>0)==bool(given)
    assert r.rank_interval(-1)==(0.,0.)
    lo,hi=r.rank_interval(1<<32)
    assert isclose(lo,1.,abs_tol=1e-11) and isclose(hi,1.,abs_tol=1e-11)
# Last public state is opponent-only sacrifice, using V9 model.
bot=e.MyBot();bot.river=r
bot.profile.update=lambda *args: None  # assert observation before other learning
bot.e9_call=(1,True,False,.5,80,.62)
public.opp_revealed_cards=['Jd']
bot.on_hand_end(None,public)
assert len(bot.profile.e9_calibration)==1
obs=bot.profile.e9_calibration[0]
lo,hi=r.rank_interval(e.evaluate([e.CARD[c] for c in public.board+public.opp_revealed_cards]))
assert obs[-3]==e.facing_river(bot.profile,lo,.5,80,False)
assert obs[-2]==e.facing_river(bot.profile,hi,.5,80,False)
public.opp_revealed_cards=[]
bot.on_hand_end(None,public)
assert len(bot.profile.e9_calibration)==1 # fold never labels hidden rank
# Actual baseline betting and changed decisions under opposite observed
# calibration shifts, not manually manufactured decision thresholds.
s=N(street_cards=5,is_bb=True,pot=180,cost_to_call=80,my_wager=0,opp_wager=80,
     my_chips=4900,opp_chips=4820,history=[event("raise")],my_sacrificed_card=None,
     opp_sacrificed_card=None,can_act=lambda c:False)
i=N(bankroll=0,round_num=500)
for direction,interval in (("weak",(.10,.16)),("strong",(.78,.85))):
    p=e.Profile()
    p.e9_calibration.extend([(0,True,False,.65,.60,*interval,1.)]*10)
    cal=e.e9_calibration(p,0,True,False,.8,.6)
    assert cal is not None
    cs=[cal(j/1000.) for j in range(1001)]
    assert cs[0]==0 and cs[-1]==1 and all(b>=a-1e-12 for a,b in zip(cs,cs[1:]))
    count=0;examples=[]
    for k in range(30,90):
        q=k/100.
        p.e9_boundary=None
        parent=e.betting(s,p,Random(11),q,info=i)
        actual=e.e9_actual_call(s,p,i,0.,parent)
        if actual!=parent:
            assert isinstance(actual,e.ActionCall if direction=='weak' else e.ActionFold)
            count+=1;examples.append(q)
    assert count>=3,(direction,count)
    print(direction,'actual action changes',count,'at equities',examples)
# Sparse calibration exactly retains untied V9. Tie credit reflects direction
# of sigmoid curvature with large call, and uses .5 for chip-EV price.
p=e.Profile();assert e.e9_calibration(p,0,True,False,.8,.6) is None
for k in range(1,100):
    q=k/100.
    parent=e.betting(s,p,Random(11),q,info=i)
    assert e.e9_actual_call(s,p,i,0.,parent)==parent
assert e.e9_tie_credit(s,i)==.5
big=N(cost_to_call=2000,pot=8000,my_chips=2000)
assert e.e9_tie_credit(big,N(bankroll=12000,round_num=980))>.5
assert e.e9_tie_credit(big,N(bankroll=-12000,round_num=980))<.5
# Actual raises are never intercepted, no estimator never acts.
assert e.e9_actual_call(s,p,i,0.,e.ActionRaise(200))==e.ActionRaise(200)
assert e.e9_actual_call(s,p,i,None,e.ActionFold())==e.ActionFold()
print('PASS: all four guillotine outcomes preserve exact V9 prior and tie masses, softmax calibration, honest observed-call learning, monotone normalized CDF, opposite actual action flips, sparse and raise fallback, sigmoid tie utility')

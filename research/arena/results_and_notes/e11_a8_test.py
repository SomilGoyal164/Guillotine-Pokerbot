from types import SimpleNamespace as N
from random import Random
from math import isclose
import arena_e11_a8 as e
import arena_a_g8 as parent
p=e.Profile();q=parent.Profile()
E=lambda by,st,act,**kw:dict(by=by,street_cards=st,action=act,**kw)
def prior(bet,bb=False):
    hist=[E('me',0,'blind',to=10),E('opp',0,'blind',to=20),
          E('me',0,'call',to=20),E('opp',0,'check'),
          E('me',5,'keep'),E('opp',5,'keep')]
    if bb:hist.append(E('me',5,'check'))
    if bet:hist.extend([E('opp',5,'raise',to=bet),E('me',5,'fold')])
    else:hist.append(E('opp',5,'check'))
    s=N(history=hist,is_bb=bb,pot=40+bet,my_wager=0,opp_wager=bet,
         opp_revealed_cards=[],opp_sacrificed_card=None,my_sacrificed_card=None)
    p.update(s,{});q.update(s,{})
    assert isclose(p.counts['e11_medium_lead'][1],p.counts['lead',5][1],abs_tol=1e-9)
for j in range(60):
    prior((60 if j%3==0 else 20 if j%3==1 else 0),j%2==0)
assert p.counts['e11_medium_lead'][0]>10
assert 0<e.e11_relief(p,0.)<=.060 and e.e11_relief(p,.19)<e.e11_relief(p,0.)
assert e.e11_relief(e.Profile(),0.)==0.
s=N(street_cards=5,is_bb=True,pot=250,cost_to_call=150,my_wager=0,opp_wager=150,
     my_chips=4900,opp_chips=4750,cut_card='As',my_sacrificed_card=None,opp_sacrificed_card=None,
     can_act=lambda c:True,raise_bounds=(300,4900))
info=N(bankroll=0,round_num=500)
flips=[]
for j in range(125,451):
    equity=j/500.
    a=parent.betting(s,q,Random(399),equity,info=info)
    p.e11_boundary=None
    b=e.betting(s,p,Random(399),equity,info=info)
    assert repr(a)==repr(b),("parent changed",equity,a,b)
    if not isinstance(b,e.ActionFold):
        assert e.e11_actual_call(p,True,b)==b
    new=e.e11_actual_call(p,True,b)
    if new!=b:
        assert isinstance(b,e.ActionFold) and isinstance(new,e.ActionCall)
        flips.append(equity)
    assert e.e11_actual_call(p,False,b)==b
assert len(flips)>=3,flips
for patch in (dict(cut_card=None,my_sacrificed_card="2h"),
              dict(cut_card=None,opp_sacrificed_card="2h"),
              dict(my_wager=100,opp_wager=250),
              dict(opp_chips=0),dict(cost_to_call=400,my_chips=500,pot=675),
              dict(cost_to_call=40,pot=300)):
    z=dict(vars(s));z.update(patch);t=N(**z)
    for equity in (.35,.55,.65,.8):
        p.e11_boundary=None
        a=e.betting(t,p,Random(399),equity,info=info)
        assert p.e11_boundary is None and e.e11_actual_call(p,True,a)==a
# Same visible height of evidence but too little sample cannot produce calls.
small=e.Profile();small.counts['e11_medium_lead']=[3.,10.]
assert e.e11_relief(small,0.)==0
print("PASS: public first-opportunity count parity and bounded relief; exact A8 baseline across 326 ordinary equity values; actual folds changed into calls",len(flips),flips[:5],"; existing raises/calls, exposed cards, reraises, closed or large stack exposure, emergency and sparse cases unchanged")

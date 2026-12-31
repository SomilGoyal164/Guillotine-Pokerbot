"""Synthetic fixed-state tests for public likelihood and update. No full games."""
from types import SimpleNamespace as S
from random import Random
from time import process_time
from statistics import median
from math import fsum
import arena_d_v7 as D, arena_b_g8 as B
rng=Random(8340872)
def event(offered):
 return {'street_cards':5,'by':'opp','action':'sacrifice' if offered else 'keep'}
checked=partial=updates=counter_eq=counter_pred=counter_act=0
cost_none=[];cost_given=[]
for i in range(64):
 c=rng.sample(B.DECK,9); board=c[:5]; s=S(board=board,my_hand=c[5:7],doomed_card=max(board,key=B.RANK.get),history=[],my_chips=4900,opp_chips=4900)
 p=B.Profile(); d=D.Profile()
 p.counts['offer']=[4.,13.];d.counts['offer']=[4.,13.]
 if i%3==0:
  p.policies=d.policies=[.16,.03,.08,.12,.12,.09,.40]
 br,dr=B.River(),D.River(); seed=rng.randrange(1<<30)
 a=br.decide(s,p,Random(seed),1.,float('inf')); b=dr.decide(s,d,Random(seed),1.,float('inf'))
 assert a==b and br.rows==dr.rows and br.predictions==dr.predictions
 given=c[7]
 for xgiven in (None,given):
  t=process_time()
  q=br.public_policy_guesses(xgiven)
  (cost_given if xgiven else cost_none).append((process_time()-t)*1000)
  # Explicit Bayes formula for the real, observable evidence.
  def m(k,offered):
   num=0.
   for x,y,w,pr,drop_x,oc,of,sx,sy in br.rows:
    if xgiven:
     if x==xgiven:w*=drop_x
     elif y==xgiven:w*=1-drop_x
     else:continue
    a=br.predictions[x,y][k]
    num+=w*(.07+.86*(a if offered else 1-a))
   return num
  for offered in ([False,True] if not xgiven else [True]):
   direct=[w*m(j,offered) for j,w in enumerate(p.policies)]
   direct=[.965*w/sum(direct)+.005 for w in direct]
   tmp=B.Profile();tmp.policies=p.policies.copy();tmp.learn_policy(q,offered)
   assert all(abs(a-b)<1e-14 for a,b in zip(direct,tmp.policies))
   checked+=1
  if xgiven: assert len([row for row in br.rows if xgiven in row[:2]])==44
 # No opponent cards revealed at hand_end; publicly observed event still learns.
 mode=i%3;offered=mode!=0;g=given if mode==2 else None
 end=S(is_bb=False,pot=80,my_wager=0,opp_wager=0,history=[event(offered)],opp_revealed_cards=[],opp_sacrificed_card=g)
 old=p.policies.copy()
 p.update(end,br.predictions,river=br)
 d.update(end,dr.predictions)
 assert d.policies==old
 updates+=p.policies!=old
 assert p.counts['offer']==d.counts['offer']
 # Cancel/no-observation branches should have no retained-card dependence.
 # A future real-card state, not the same hand, shows the changed policy.
 c2=rng.sample(B.DECK,9);s2=S(board=c2[:5],my_hand=c2[5:7],doomed_card=max(c2[:5],key=B.RANK.get),history=[],my_chips=4000,opp_chips=4000)
 a2,b2=B.River(),D.River(); ma=a2.decide(s2,p,Random(seed),1,float('inf')); mb=b2.decide(s2,d,Random(seed),1,float('inf'))
 counter_act+=ma!=mb
 counter_pred+=a2.rows!=b2.rows
 eq_state=S(opp_sacrificed_card=c2[7],my_sacrificed_card=None,history=[event(True)])
 counter_eq+=a2.outcome(eq_state)!=b2.outcome(eq_state)
 if i<12:
  rr=B.River();rr.decide(s,p,Random(seed),.35,float('inf'))
  assert rr.public_policy_guesses(None) is None and rr.public_policy_guesses(given) is None
  pa=B.Profile();pd=D.Profile()
  pa.update(end,rr.predictions,river=rr);pd.update(end,rr.predictions)
  assert pa.policies==pd.policies and pa.counts==pd.counts
  partial+=1
print('exact posterior direct sum checks:',checked,'partial fallback:',partial)
print('public updates versus unchanged D1 in no-showdown fixtures:',updates,'/64')
print('subsequent board counterfactual rows, given-card equity, sacrifice action differences:',counter_pred,counter_eq,counter_act)
print('median CPU ms public update without/with exposed discard:',round(median(cost_none),3),round(median(cost_given),3))

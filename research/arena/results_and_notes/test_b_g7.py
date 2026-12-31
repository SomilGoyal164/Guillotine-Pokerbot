"""Run from engine root with deps and bots on PYTHONPATH (not full matches)."""
from types import SimpleNamespace as S
from random import Random
from time import process_time, perf_counter
from statistics import median
import arena_b_g6 as A, arena_b_g7 as B, arena_d_v7 as D
rng=Random(711013)
t={m:[] for m in (A,B,D)}
wall={m:[] for m in (A,B,D)}
histories=[[],
 [{'street_cards':0,'action':'raise','by':'me','to':50},{'street_cards':0,'action':'call','by':'opp','to':50},{'street_cards':3,'action':'raise','by':'opp','to':30},{'street_cards':3,'action':'call','by':'me','to':30},{'street_cards':4,'action':'check','by':'me'},{'street_cards':4,'action':'raise','by':'opp','to':80},{'street_cards':4,'action':'call','by':'me','to':80}]]
counter_pred=counter_eq_keep=counter_eq_given=counter_choices=0
for i in range(128):
 h=rng.sample(A.DECK,9);board=h[:5]; s=S(board=board,my_hand=h[5:7],doomed_card=max(board,key=A.RANK.get),history=histories[i%2],my_chips=4000,opp_chips=4000)
 budget=1 if i%4!=3 else .45
 p=A.Profile()
 if i%3==0:p.policies=[.16,.03,.08,.12,.12,.09,.40]
 versions={}
 order=[A,B,D];rng.shuffle(order)
 for m in order:
  r=m.River();seed=34567+i; rgen=Random(seed);w0=perf_counter();t0=process_time();a=r.decide(s,p,rgen,budget,float("inf"));cpu=(process_time()-t0)*1000; wt=(perf_counter()-w0)*1000
  versions[m]=(r,str(a),rgen.getstate());
  if budget==1:t[m].append(cpu);wall[m].append(wt)
 a,ac,ar=versions[A];b,bc,br=versions[B];d,dc,dr=versions[D]
 assert (ac,ar,a.rows,a.predictions,a.offer_rate,a.full)==(bc,br,b.rows,b.predictions,b.offer_rate,b.full)
 counter_pred += b.predictions!=d.predictions
 counter_choices += bc!=dc
 for given,ours,hist in [(None,None,[]),(None,None,[{'action':'sacrifice'}]),(h[7],None,[]),(None,h[5],[])]:
  a.result=b.result=d.result=None
  st=S(opp_sacrificed_card=given,my_sacrificed_card=ours,history=hist)
  assert a.outcome(st)==b.outcome(st)
  if budget==1:
   ob,od=b.outcome(st),d.outcome(st)
   if given:
    counter_eq_given += ob!=od
   elif not hist and not ours:
    counter_eq_keep += ob!=od
print('B7 vs D1 changed predictions, sacrifice choices, both-keep outcomes, given-card outcomes:',counter_pred,counter_choices,counter_eq_keep,counter_eq_given)
print('128 paired real positions exact all rows/predictions/actions/RNG/4 branch outcomes; 96 full 32 partial')
for m in (D,A,B):
 print(m.__name__, 'median cpu ms',round(median(t[m]),4),'median wall',round(median(wall[m]),4),'sum cpu',round(sum(t[m]),2))
print('median paired cpu ms difference B6 to B7 ',round(median([x-y for x,y in zip(t[A],t[B])]),4))

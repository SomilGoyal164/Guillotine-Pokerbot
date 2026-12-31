"""Synthetic focused regression; no full matches."""
from random import Random
from types import SimpleNamespace as S
from statistics import median
from time import process_time
import arena_a_g8 as A, arena_b10_a8 as B
rng=Random(281073)
# Only actual public decisions are recorded. No showdown cards needed.
p=B.Profile()
board=['As','Ad','3c','5c','Qc']
st=S(is_bb=False,pot=80,my_wager=0,opp_wager=0,history=[{'street_cards':5,'by':'opp','action':'sacrifice'}],opp_revealed_cards=[],opp_sacrificed_card=None)
p.update(st,{},board)
assert p.counts['offer']==[1.,1.]
assert p.counts['b10_offer_shape',B.b10_shape(board,'As')]==[1.,1.]
assert sum(n for k,(yes,n) in p.counts.items() if isinstance(k,tuple) and k[0]=='b10_offer_shape')==1
for base in (.02,.22,.35,.7,.95):
 for b in (['As','Ad','3c','5c','Qc'],['As','7s','8s','9s','2h'],['As','7s','8s','9h','2h']):
  observed=p.b10_offer_rate(b,b[0],base)
  assert .012<=observed<=.988 and abs(observed-base)<=.20000001
changed_act=changed_rows=changed_eq=unchanged=total=0
deltas=[];overhead=[]
for i in range(96):
 h=rng.sample(B.DECK,9);board=h[:5];doomed=max(board,key=B.RANK.get)
 s=S(board=board,my_hand=h[5:7],doomed_card=doomed,history=[],my_chips=4000,opp_chips=4000)
 p=B.Profile();q=A.Profile()
 if i>=12:
  for k in range(64):p.observe("offer",k%3==0);q.observe("offer",k%3==0)
  for k in range(i%18):p.observe(('b10_offer_shape',B.b10_shape(board,doomed)),k%2==0)
 t=process_time();gl=p.rate('offer',.22,10);off=p.b10_offer_rate(board,doomed,gl);overhead.append((process_time()-t)*1000)
 ra,rb=A.River(),B.River();seed=rng.randrange(2**30)
 aa=ra.decide(s,q,Random(seed),1.,float('inf'));bb=rb.decide(s,p,Random(seed),1.,float('inf'))
 assert ra.predictions==rb.predictions and ra.observed==rb.observed and ra.hero==rb.hero
 trust=min(.29,p.counts['offer'][1]/125)
 for a,b in zip(ra.rows,rb.rows):
  # Only offer probability (element 3) can differ.
  assert a[:3]==b[:3] and a[4:]==b[4:]
  x,y=a[:2];pred=ra.predictions[x,y];policy=p.policies
  g=policy[1]+.5*policy[2]+policy[3]*pred[3]+policy[4]*pred[4]+policy[5]*pred[5]+policy[6]*pred[6]
  assert b[3]==B.clip((1-trust)*g+trust*off,.012,.988)
  assert abs(b[3]-a[3])<=.2*.29+1e-14
 nohist=S(board=board,opp_sacrificed_card=h[7],my_sacrificed_card=None,history=[])
 eq_a,eq_b=ra.outcome(nohist),rb.outcome(nohist)
 assert eq_a[1:]==eq_b[1:]
 if i<12:
  assert aa==bb and ra.rows==rb.rows and eq_a==eq_b
  unchanged+=1
 else:
  changed_act+=aa!=bb;changed_rows+=ra.rows!=rb.rows;changed_eq+=eq_a!=eq_b
  deltas.append(abs(off-gl))
 total+=1
print("public update + bounds passed;",unchanged,"unlearned contexts exact")
print("same chance weights/predictions except bounded offer mixture",total,"; learned actual sacrifice changes",changed_act,"; posterior rows",changed_rows,"; exposed eq",changed_eq)
print("mean absolute context fallback correction",sum(deltas)/len(deltas),"median extra contextual rate CPU ms",median(overhead))

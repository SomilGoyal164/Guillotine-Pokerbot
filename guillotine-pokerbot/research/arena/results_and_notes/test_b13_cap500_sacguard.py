"""Focused source, mature-profile and early-policy regression. No matches."""
from random import Random
from types import SimpleNamespace as S
from pathlib import Path
from copy import deepcopy
import ast
import arena_a13_cap500 as A,arena_b13_cap500_sacguard as B
def definitions(path):
 t=ast.parse(Path(path).read_text())
 nodes={}
 for n in t.body:
  if isinstance(n,ast.FunctionDef):nodes[n.name]=ast.dump(n)
  if isinstance(n,ast.ClassDef):
   for f in n.body:
    if isinstance(f,ast.FunctionDef):nodes[n.name+'.'+f.name]=ast.dump(f)
 return nodes
a,b=definitions(A.__file__),definitions(B.__file__)
changed={k for k in a if a[k]!=b[k]}
assert changed=={'Profile.__init__','Profile.learn_policy','River.decide'},changed
assert set(b)-set(a)=={'Profile.guillotine_policy'}
print('All other source functions identical, including preflop/cap500, betting, rollouts, Profile.update.')
rng=Random(813090)
active=early_changed=early_keeps=controls=0
prior=B.SACRIFICE_POLICY_PRIOR
for n in (0,1,3,7,8,20):
 for i in range(12):
  p=B.Profile();q=A.Profile()
  for j in range(n):
   guesses=(0,1,.5,False,True,False,.035) if j%2==0 else (0,1,.5,True,True,True,.8)
   observed=(j+i)%4!=1
   p.learn_policy(guesses,observed);q.learn_policy(guesses,observed)
   p.observe('offer',observed);q.observe('offer',observed)
  assert q.policies==p.policies and p.sacrifice_policy_reveals==n
  expected=q.policies if not n or n>=8 else [(1-n/8)*x+n/8*y for x,y in zip(prior,q.policies)]
  assert p.guillotine_policy()==expected and abs(sum(expected)-1)<1e-12
  h=rng.sample(A.DECK,9);board=h[:5];s=S(board=board,my_hand=h[5:7],doomed_card=max(board,key=A.RANK.get),history=[],my_chips=4000,opp_chips=4000)
  rr,rs=A.River(),B.River();seed=rng.randrange(2**30)
  budget=.35 if i%3==0 else 1.
  ar,br=Random(seed),Random(seed)
  x=rr.decide(s,q,ar,budget,float('inf'));y=rs.decide(s,p,br,budget,float('inf'))
  assert rr.predictions==rs.predictions
  for r,t in zip(rr.rows,rs.rows):
   assert r[:3]==t[:3] and r[5:]==t[5:]
  if n==0 or n>=8:
   assert x==y and rr.rows==rs.rows and rr.offer_rate==rs.offer_rate and ar.getstate()==br.getstate()
   for given,ours,hist in ((None,None,[]),(None,None,[{'action':'sacrifice'}]),(h[7],None,[]),(None,h[5],[])):
    rr.result=rs.result=None;st=S(board=board,opp_sacrificed_card=given,my_sacrificed_card=ours,history=hist)
    assert rr.outcome(st)==rs.outcome(st)
   controls+=1
  else:
   active+=rr.rows!=rs.rows;early_changed+=x!=y;early_keeps+=str(y)=='ActionKeep()'
print('Mature/cold exact contexts',controls,'early posterior modifications',active,'early action changes',early_changed,'early keep choices',early_keeps)

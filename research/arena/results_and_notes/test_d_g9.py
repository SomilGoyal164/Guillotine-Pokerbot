"""Static rank-conditioned value pricing fixtures, no actual matches."""
from pathlib import Path
from types import SimpleNamespace as S
from collections import Counter
from random import Random
from pkbot import tell,ActionRaise
from zipfile import ZipFile
import gzip
import arena_d_g9 as child
import guillotine_v9 as parent

curve=child.prefix_value_curve([(0,2,1.8),(0,1,.8),(1,1,.1)])
assert abs(child.curve_share(curve,.50)-(.5/.75)*.65)<1e-12
assert abs(child.curve_share(curve,1)-.675)<1e-12
assert child.monotone_rates([(.7,10),(.3,10),(.8,5)])==[.5,.5,.8]

def clone_profile(p):
    out=parent.Profile()
    for key,v in p.counts.items():out.counts[key]=list(v)
    for key,v in p.recent.items():out.recent[key]=list(v)
    return out

def state(street,pot,bb,cards,board,history):
    hi=5000-pot//2
    return S(street_cards=street,board=board,my_hand=cards,my_wager=0,opp_wager=0,
             cost_to_call=0,is_bb=bb,pot=pot,my_chips=hi,opp_chips=hi,
             history=history,raise_bounds=(min(20,hi),hi),can_act=lambda _:hi>0)

# Strong response-pattern fixtures: test actual parent original amount,
# identical calculation/RNG, no new raise or check decisions.
fixture_counts=Counter()
for street in (3,4):
 for profile_rows in (((2,30),(3,30),(5,30)),((9,30),(19,30),(24,30)),
                      ((15,30),(22,30),(28,30)),((7,30),(8,30),(9,30))):
  p=parent.Profile()
  spot=('first_bet',street,True)
  p.counts[spot]=[sum(x for x,_ in profile_rows),90]
  for i,(f,n) in enumerate(profile_rows):
   p.counts[spot+(i,)]=[f,n]
   p.counts[spot+(i,'raise')]=[2,n]
  for q in (.63,.72,.8,.9,.96):
   # Low opponent made ranks offer a larger predicted hero winning share,
   # but not a certainty because there are draws/sacrifice.
   v1=min(.99,q+.16); v2=2*q-v1
   curve=child.prefix_value_curve([(j,1.,v1 if j<100 else v2) for j in range(200)])
   for seed in range(6):
    s=state(street,500,False,['Ah','Tc'],['5s','Jh','7d','Td'][:street],[])
    d=S(value_curve=curve,monotone=False,made=2,matches=0,strong_finish=.5,
        exposed=False,useful_draw=lambda:False)
    a,b=Random(seed),Random(seed)
    old=parent.betting(s,p,a,q,draws=d)
    new=child.betting(s,p,b,q,draws=d)
    assert a.getstate()==b.getstate()
    assert type(old) is type(new)
    if old!=new:
     assert isinstance(old,ActionRaise)
     fixture_counts['up' if new.amount>old.amount else 'down']+=1
assert fixture_counts['up']>0 and fixture_counts['down']>0
print('240 constructed first value-bet decisions:',dict(fixture_counts),flush=True)

# Static sample from actual historical D1-visible early street situations.
# Learn only prior-hand public first-bet replies, no opponent holes or held-out
# final hand outcomes. This is not historical replay: only partial response
# profile reconstruction, plus a fixed shared model/random seed.
logs=Path(__file__).resolve().parent/'ladder_inputs'/'pokerbots_v7_logs.zip'
pool=[]; n=0; sampler=Random(902188); limit=600
with ZipFile(logs) as z:
 for fn in sorted(z.namelist()):
  if not fn.endswith('.tell.gz'):continue
  data=gzip.decompress(z.read(fn)).decode().splitlines()
  head=tell._header(iter(data[:3]))
  me=next(k for k in ('a','b') if head[k].strip().casefold()=='your player name')
  opp='a' if me=='b' else 'b'; p=parent.Profile()
  for line in data[3:-1]:
   if not line or line.startswith('#'):continue
   h=tell.parse_hand(line)
   if len(h.board)<3:continue
   btn=h.button.lower(); big='a' if btn=='b' else 'b'
   sb=head['sb'];bb=head['bb'];stack=head['stack']
   invested={btn:sb,big:bb}; w=invested.copy()
   hist=[dict(action='blind',street_cards=0,by='me' if btn==me else 'opp',to=sb),
         dict(action='blind',street_cards=0,by='me' if big==me else 'opp',to=bb)]
   updates=[]
   for i,seg in enumerate(h.segments[:3]):
    if i:w={'a':0,'b':0}
    street=(0,3,4)[i]; raises=0; start_pot=sum(invested.values()); pending=None
    spot=('first_bet',street,me==btn)
    for action in seg.actions:
     actor=action.by; other=opp if actor==me else me
     cost=max(0,w[other]-w[actor])
     if i and actor==me and not cost and raises==0 and all(c in child.CARD for c in h.holes[me]) and stack>invested[me] and p.counts[spot][1]>=6:
      s=state(street,sum(invested.values()),big==me,h.holes[me][:],h.board[:street],hist[:])
      n+=1
      if len(pool)<limit:
       pool.append((s,clone_profile(p)))
      else:
       j=sampler.randrange(n)
       if j<limit:pool[j]=(s,clone_profile(p))
     if i and actor==opp and pending is not None:
      b=pending; pending=None
      if .30<=b<=1.35:
       bucket=0 if b<.61 else 1 if b<.94 else 2
       updates.extend([(spot,action.action=='fold'),(spot+(bucket,),action.action=='fold'),
                       (spot+(bucket,'raise'),action.action=='raise'),(('fold',street),action.action=='fold'),
                       (('counter',street),action.action=='raise')])
     e=dict(action=action.action,street_cards=street,by='me' if actor==me else 'opp')
     if action.action=='raise':
      if i and actor==me and raises==0 and start_pot>0:
       pending=(action.to-w[other])/start_pot
      invested[actor]+=action.to-w[actor];w[actor]=action.to;e['to']=action.to;raises+=1
     elif action.action=='call':invested[actor]+=cost;w[actor]+=cost;e['to']=w[actor]
     hist.append(e)
   # At hand end only, exactly as a real policy updates.
   for k,v in updates:p.observe(k,v)

counts=Counter()
for i,(s,p) in enumerate(pool):
 a,b=Random(321507+i),Random(321507+i)
 da,db=parent.Draws(s),child.Draws(s)
 qa=parent.runout_equity(s,p,a,1.,da)
 qb=child.runout_equity(s,p,b,1.,db)
 assert qa==qb and da.strong_finish==db.strong_finish and da.future_profile==db.future_profile
 assert a.getstate()==b.getstate()
 old=parent.betting(s,p,a,qa,draws=da)
 new=child.betting(s,p,b,qb,draws=db)
 assert a.getstate()==b.getstate()
 assert type(old) is type(new)
 if db.value_curve is not None: counts['value_curve']+=1
 if old!=new:
  assert isinstance(new,ActionRaise) and s.raise_bounds[0]<=new.amount<=s.raise_bounds[1]
  counts['changed']+=1;counts['up' if new.amount>old.amount else 'down']+=1
  counts['flop' if s.street_cards==3 else 'turn']+=1
  counts['absolute_chip_difference']+=abs(new.amount-old.amount)
print(f'{len(pool)} uniformly sampled eligible contexts from {n} historical public-action states:',dict(counts),flush=True)

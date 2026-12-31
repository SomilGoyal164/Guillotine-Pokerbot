"""Static D1 ladder-context regression, not replay, training or new matches."""
from types import SimpleNamespace as S
from pathlib import Path
from random import Random
from collections import Counter
from math import exp
from zipfile import ZipFile
import gzip
import arena_d_v7 as d1
import arena_d_g8 as d8
from pkbot import ActionFold
from pkbot import tell

def state(pot, cost, bb=False, mine=4000, theirs=4000, wager=0):
    return S(street_cards=4,pot=pot,cost_to_call=cost,is_bb=bb,
             my_chips=mine,opp_chips=theirs,my_wager=wager,
             opp_wager=wager+cost,raise_bounds=(2*(wager+cost),mine+wager),
             can_act=lambda _:True, history=[], my_hand=['Ah','Tc'],
             board=['5s','Jh','7d','Td'])

# Exact normalized score hurdle vs direct double precision logistic arithmetic.
for cost,pot in [(20,80),(140,500),(718,1039),(2000,5000)]:
  s=state(pot,cost)
  for num in (1,500,999,1000):
    for bankroll in (-40000,-10000,0,10000,40000):
      info=S(bankroll=bankroll,round_num=num)
      u,l,w,z=d8.turn_score_context(s,info)
      scale=(7000**2+300**2*(1000-num))**.5
      b=bankroll-(5000-s.my_chips)
      score=lambda d:1/(1+exp(-(b+d)/scale))
      exact=(score(0)-score(-cost))/(score(pot)-score(-cost))
      assert abs(exact+l/z)<1e-9
      if cost>=400:
        assert abs(d1.price_to_call(s,info)-d1.clip(exact,cost/(cost+pot)-.045,cost/(cost+pot)+.085))<1e-9

# Nearly marginal common turn leads distributed across stakes and bankrolls.
changed=Counter()
for cost,pot in [(50,180),(140,440),(350,900),(750,1800),(1400,3000)]:
  s=state(pot,cost,mine=4000,theirs=4000)
  p=d1.Profile()
  for num in (250,750,1000):
    for bank in (-15000,15000):
      info=S(round_num=num,bankroll=bank)
      # Conditional board profiles centered on the same equity, both lively draws and weak improvements.
      for i in range(21):
        eq=cost/(pot+cost)+.03+(i-10)*.006
        rows=[(d1.clip(eq-.28),1.)]*18+[(d1.clip(eq+.28),1.)]*18
        d=S(made=2,exposed=False,useful_draw=lambda:False,future_profile=rows)
        a,b=Random(4567),Random(4567)
        base=d1.betting(s,p,a,eq,info=info,draws=d)
        new=d8.betting(s,p,b,eq,info=info,draws=d)
        if (base==ActionFold())!=(new==ActionFold()):
          changed[(bank>0,'new_fold' if new==ActionFold() else 'new_continue')]+=1
        elif base!=new:
          raise AssertionError("unintended action type")
assert changed[(True,'new_fold')]>0 and changed[(False,'new_continue')]>0
assert changed[(True,'new_continue')]==0 and changed[(False,'new_fold')]==0
print('630 constructed near-boundary states:',dict(changed))

# Uniform reservoir of actual D1 observable turn-facing-price contexts.
# Use no opponent cards, payoff from current hand, or post-context decisions
# as inputs. Prior-hand net reconstructs the actual score at that time.
# Intentionally neutral profile: this is a static sensitivity fixture, not
# a reproduced historical bot move or causal evaluation of D1 ladder outcomes.
logdir=Path(__file__).resolve().parent/'ladder_inputs'
pool=[]; n=0; sampler=Random(739201); capacity=768
with ZipFile(logdir/'pokerbots_v7_logs.zip') as z:
 for fn in sorted(z.namelist()):
  if not fn.endswith('.tell.gz'): continue
  data=gzip.decompress(z.read(fn)).decode().splitlines()
  head=tell._header(iter(data[:3]))
  own=[k for k in ('a','b') if head[k].strip().casefold()=='your player name']
  assert len(own)==1
  me=own[0]; opp='a' if me=='b' else 'b'; bank=0
  for line in data[3:-1]:
   if not line or line.startswith('#'): continue
   h=tell.parse_hand(line)
   if len(h.board)>=4 and all(c in d1.CARD for c in h.holes[me]):
    btn=h.button.lower(); big='a' if btn=='b' else 'b'
    stack=head['stack']; sb=head['sb']; bb=head['bb']
    invested={btn:sb,big:bb}; w=invested.copy()
    history=[dict(street_cards=0,by='me' if btn==me else 'opp',action='blind',to=sb),
             dict(street_cards=0,by='me' if big==me else 'opp',action='blind',to=bb)]
    # Only preflop, flop and turn action prefixes.
    for i,seg in enumerate(h.segments[:3]):
     if i: w={'a':0,'b':0}
     street=(0,3,4)[i]
     for action in seg.actions:
      actor=action.by; other=opp if actor==me else me
      cost=max(0,w[other]-w[actor])
      if street==4 and actor==me and cost and invested[opp]<stack and cost<stack-invested[me]:
       s=state(sum(invested.values()),cost,big==me,stack-invested[me],stack-invested[opp],w[me])
       s.my_hand=h.holes[me][:]; s.board=h.board[:4]; s.history=history[:]
       hi=s.my_wager+s.my_chips
       lo=min(hi,max(s.opp_wager+cost,s.opp_wager+20))
       s.raise_bounds=(lo,hi)
       item=(s,S(bankroll=bank,round_num=h.hand))
       n+=1
       if len(pool)<capacity:pool.append(item)
       else:
        j=sampler.randrange(n)
        if j<capacity:pool[j]=item
      event=dict(street_cards=street,by='me' if actor==me else 'opp',action=action.action)
      if action.action=='raise':
       inc=action.to-w[actor]
       invested[actor]+=inc; w[actor]=action.to;event['to']=action.to
      elif action.action=='call':
       invested[actor]+=cost;w[actor]+=cost;event['to']=w[actor]
      history.append(event)
   # Only after producing inputs from this hand, update for the next hand.
   bank += h.net if me=='a' else -h.net
counts=Counter()
for i,(s,info) in enumerate(pool):
 p=d1.Profile()
 # Shared neutral model and exact same random runout/decision state.
 # No learned per-match profile or hidden outcomes.
 a=Random(i+49201); draws=d1.Draws(s)
 eq=d1.runout_equity(s,p,a,1.,draws)
 b=Random();b.setstate(a.getstate())
 old=d1.betting(s,p,a,eq,info=info,draws=draws)
 new=d8.betting(s,p,b,eq,info=info,draws=draws)
 if old!=new:
  assert (old==ActionFold())!=(new==ActionFold())
  category='new_fold' if new==ActionFold() else 'new_continue'
  counts[category]+=1
  counts[category+('_ahead' if info.bankroll-(5000-s.my_chips)>0 else '_behind')]+=1
  counts['changed_cost_sum']+=s.cost_to_call
print(f'{len(pool)} uniformly sampled static contexts from {n} eligible observed D1 turn price states:',dict(counts))

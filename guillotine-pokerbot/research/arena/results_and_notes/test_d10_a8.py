"""Targeted A8 preservation and checked-to posterior fixtures."""
import arena_a_g8 as a8
import arena_d10_a8 as d10
from types import SimpleNamespace as S
from random import Random
from time import monotonic
from collections import Counter
from pkbot import ActionCheck,ActionRaise
from math import isclose

def profile(kind):
    p=d10.Profile()
    # Three representative polarized, value-led and trap-heavy opponent
    # histories in legal prior rank space; not fitted to any contest ID.
    c,l={
        "polar":([5,32,8],[12,7,18]),
        "value":([28,18,6],[2,8,22]),
        "trap":([4,15,27],[18,8,4])
    }[kind]
    p.d10_check_lead_ranks=[c[:],l[:]]
    p.counts['d10_first_lead']=[40,100]
    return p

def state(our,board,cost=0):
    return S(street_cards=5,is_bb=False,my_hand=our[:],board=board[:],
             my_chips=4600,opp_chips=4600-cost,pot=800+cost,cost_to_call=cost,
             my_wager=0,opp_wager=cost,raise_bounds=(20 if cost==0 else 2*cost,4600),
             history=[],doomed_card=max(board,key=d10.RANK.get),
             my_sacrificed_card=None,opp_sacrificed_card=None,cut_card=None,
             can_act=lambda _:True)

def event(action,by="opp"):
    return dict(street_cards=5,by=by,action=action)

# Conditional CDF endpoints and calibrated marginal check probability.
s=state(['Ah','Tc'],['2s','5h','7d','Td','Kc'])
for k in ("polar","value","trap"):
    p=profile(k)
    w=d10.d10_check_likelihood(p,s)
    f=p.rate(("d10_first_lead","cut"),p.rate("d10_first_lead",.36,14),14)
    assert abs(sum(w)/3-(1-f))<.00005
    seq=[d10.d10_check_cdf(i/100,w) for i in range(101)]
    assert isclose(seq[0],0) and isclose(seq[-1],1)
    assert all(a<=b for a,b in zip(seq,seq[1:]))
assert d10.d10_check_likelihood(d10.Profile(),s) is None

# Exact rank-band and A8 output across original prior + offer outcomes.
rng=Random(489123)
counts=Counter()
for i in range(56):
    dealt=rng.sample(list(d10.DECK),8)
    our,board,given=dealt[:2],dealt[2:7],dealt[7]
    s=state(our,board)
    parent=a8.River();child=d10.River();p=d10.Profile()
    a,b=Random(10000+i),Random(10000+i)
    mode=i%4
    budget=1. if i%7 else .6
    deadline=monotonic()+10
    assert parent.decide(s,p,a,budget,deadline)==child.decide(s,p,b,budget,deadline)
    assert a.getstate()==b.getstate()
    if mode==0:
        s.board.remove(s.doomed_card);s.cut_card=s.doomed_card
    elif mode==1:
        s.opp_sacrificed_card=given
    elif mode==2:
        s.my_sacrificed_card=s.my_hand.pop()
    else:
        s.board.remove(s.doomed_card);s.cut_card=s.doomed_card
        s.history=[event('sacrifice'),event('sacrifice','me')]
    s.history.append(event('check'))
    pa=parent.outcome(s);ch=child.outcome(s)
    assert pa==ch,(pa,ch)
    if ch is None:continue
    if child.d10_hero_band is not None:
        lo,hi=child.d10_hero_band
        assert abs((lo+hi)/2-ch[0])<1e-10
        counts['prior_bands']+=1
    # New action only in exact target; unknown prior is no-op.
    for k in ("polar","value","trap"):
        p=profile(k);info=S(round_num=800,bankroll=0)
        a,b=Random(i+771),Random(i+771)
        old=a8.betting(s,p,a,*pa,info=info)
        new=d10.d10_checked_value(s,p,b,ch,child,info)
        if old==new:
            assert a.getstate()==b.getstate()
        else:
            assert ch[0]>=.45 and not ch[1] and not ch[2]
            counts['changed']+=1
            counts[(k,type(old).__name__+'->'+type(new).__name__)]+=1
        # Opponent's first bet unaffected even with nonneutral histories.
        s.history[-1]=event('raise');s.cost_to_call=160;s.opp_wager=160;s.pot+=160
        a,b=Random(i+771),Random(i+771)
        assert a8.betting(s,p,a,*pa,info=info)==d10.d10_checked_value(s,p,b,ch,child,info)
        assert a.getstate()==b.getstate()
        s.history[-1]=event('check');s.cost_to_call=s.opp_wager=0;s.pot-=160
assert counts['changed']>0
print('56 direct full/partial prior fixtures preserve A8 sacrifice/equity; checked-to exact action changes:',dict(counts))

# Observe only first action, no rank when folded cards hidden.
p=d10.Profile();s=state(['As','Ad'],['2s','5h','7d','Td','Kc'])
s.history=[event('check')];s.opp_revealed_cards=[]
river=d10.River()
d10.d10_observe(p,s,river)
assert p.counts['d10_first_lead']==[0,1]
assert p.d10_check_lead_ranks==[[0,0,0],[0,0,0]]

"""C10 focused deterministic tests. Run from engine-guillotine."""
from itertools import combinations
from math import isclose
from types import SimpleNamespace
import arena_a_g8 as old
import arena_c10_a8 as c

# Independent high-precision check that the odds calibration meets target
# means and changes likelihood ratios in the expected direction.
cont={1:.22,2:.47,3:.97}
scores=[1,2,1,3,2]
weights=[.7,.3,.4,.1,.8]
def fit(q):
    lo,hi=1.e-12,1.e12
    for _ in range(150):
        z=(lo+hi)/2
        avg=sum(w*z*cont[h]/(1-cont[h]+z*cont[h]) for h,w in zip(scores,weights))/sum(weights)
        if avg<q:lo=z
        else:hi=z
    z=(lo+hi)/2
    return {h:z*p/(1-p+z*p) for h,p in cont.items()}
for q0,q1 in [(.6,.42),(.6,.78),(.97,.80),(.07,.24)]:
    x,y=fit(q0),fit(q1)
    ratio=c.continuation_ratio(cont,scores,weights,q0,q1)
    assert all(isclose(ratio[h],y[h]/x[h],rel_tol=.0004) for h in ratio)
    assert (ratio[1]<ratio[2]<ratio[3]) == (q1<q0)

def event(street,by,act,to=0):
    return dict(street_cards=street,by=by,action=act,to=to)
pre=[event(0,'opp','blind',10),event(0,'me','blind',20),
     event(0,'opp','call',20),event(0,'me','check',20),
     event(3,'opp','check'),event(3,'me','check')]
board=['5c','6d','Jh','Ts']
pairs=list(combinations([x for x in c.DECK if x not in board+['Ah','4d']],2))
def state(hist,bd=board):
    return SimpleNamespace(board=bd,history=pre+hist,pot=40,is_bb=True,
                           my_wager=0,opp_wager=0,opp_revealed_cards=[])
def call(bet,action='call',amount=None):
    return [event(4,'me','raise',bet),event(4,'opp',action,bet if amount is None else amount)]
def tv(a,b):
    sa,sb=sum(a),sum(b)
    return .5*sum(abs(x/sa-y/sb) for x,y in zip(a,b))

p=c.Profile()
for bet in (20,36,60):
    s=state(call(bet))
    assert isclose(c.first_turn_bet_fraction(s.history),bet/40)
    assert c.action_weights(s,p,pairs)==old.action_weights(s,p,pairs)
assert p.c10_price_adjusted==0
# 40 completed visible histories: expensive bet folds, cheap bet calls.
for i in range(20):
    p.update(state(call(60,'fold',0)),{})
    p.update(state(call(20)),{})
assert p.counts['turn_price',0][0]==0
assert p.counts['turn_price',2][0]==p.counts['turn_price',2][1]
q=p.rate(('fold',4),.38)
print('learned pooled/cheap/large folds:',q,p.rate(('turn_price',0),q,18),p.rate(('turn_price',2),q,18))
# Compare normalized posterior direction at actual turn calls.
ranks=sorted((c.evaluate([c.CARD[x] for x in board+list(pair)]),i) for i,pair in enumerate(pairs))
weak=[j for r,j in ranks[:len(ranks)//2]]
for bet in (20,60):
    s=state(call(bet))
    a=old.action_weights(s,p,pairs)
    b=c.action_weights(s,p,pairs)
    ma=sum(a[j] for j in weak)/sum(a)
    mb=sum(b[j] for j in weak)/sum(b)
    assert tv(a,b)>1e-4
    assert (mb>ma)==(bet==20)
    print('bet, TV, weak mass baseline->new:',bet,tv(a,b),ma,mb)
# Unseen middle bucket, all other turn sequences, and flop calls exact parity.
for s in (state(call(36)),state([event(4,'opp','raise',20)]),
          state([event(4,'opp','check')]),state(call(60,'raise',120))):
    assert c.action_weights(s,p,pairs)==old.action_weights(s,p,pairs)
flop=SimpleNamespace(board=board[:3],history=pre[:4]+[event(3,'me','raise',60),event(3,'opp','call',60)])
assert c.action_weights(flop,p,pairs)==old.action_weights(flop,p,pairs)
snapshot=tuple(tuple(p.counts['turn_price',i]) for i in (0,1,2))
assert c.action_weights(state(call(60)),p,pairs)==c.action_weights(state(call(60),board+['2h']),p,pairs)
assert snapshot==tuple(tuple(p.counts['turn_price',i]) for i in (0,1,2))
assert p.c10_price_adjusted>=4
print('PASS: price recovery, weighted calibration, causal counts, fallback and unrelated paths exact',
      p.c10_turn_calls_seen,p.c10_price_adjusted,p.c10_rows,p.c10_delta)

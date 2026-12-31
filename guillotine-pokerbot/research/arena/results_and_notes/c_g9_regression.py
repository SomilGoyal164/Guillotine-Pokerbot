"""C9 deterministic likelihood tests: run from engine-guillotine."""
from itertools import combinations
from math import isclose, isfinite
from types import SimpleNamespace
import guillotine_v9 as old
import arena_c_g9 as c

# Unequal incoming mass and tied rank scores; both contraction directions.
ranks={1:.08,2:.43,3:.84}
scores=[1,2,1,3,2,3]
mass=[.09,.63,.15,.27,.88,.12]
for f in (.03,.34,.82,.97):
    neutral,pred=c.calibrated_lead(ranks,scores,mass,f)
    avg=sum(w*pred[h] for h,w in zip(scores,mass))/sum(mass)
    assert isclose(avg,f,rel_tol=1e-13)
    assert 0<pred[1]<pred[2]<pred[3]<1
    assert all(pred[h]>=.15*f-1.e-14 and 1-pred[h]>=.15*(1-f)-1.e-14 for h in pred)
    _,again=c.calibrated_lead(ranks,scores,[x*4 for x in mass],f)
    assert all(isclose(pred[h],again[h],rel_tol=1.e-13) for h in pred)

def event(street,by,act,to=0):
    return dict(street_cards=street,by=by,action=act,to=to)
pre=[event(0,'opp','blind',10),event(0,'me','blind',20),
     event(0,'opp','call',20),event(0,'me','check',20)]
board=['5c','6d','Jh','Ts']
pairs=list(combinations([x for x in c.DECK if x not in board+['Ah','4d']],2))
def state(hist,bd=board):
    return SimpleNamespace(board=bd,history=pre+hist,pot=40,is_bb=True,
                           my_wager=0,opp_wager=0,opp_revealed_cards=[])
def tv(a,b):
    sa,sb=sum(a),sum(b)
    return .5*sum(abs(x/sa-y/sb) for x,y in zip(a,b))
def both_predict(street,profile,prev):
    # Actual alternatives in the same public decision state. With neutral
    # size-read (no shown examples), old size modifier is exactly one.
    s=state(prev)
    prior=c.action_weights(s,profile,pairs)
    ch=c.action_weights(state(prev+[event(street,'opp','check')]),profile,pairs)
    ra=c.action_weights(state(prev+[event(street,'opp','raise',32)]),profile,pairs)
    assert all(isclose(x+y,z,rel_tol=1.e-12) for x,y,z in zip(ch,ra,prior))
    f=profile.rate(('lead',street),.34,18)
    actual=sum(ra)/sum(prior)
    assert isclose(actual,f,rel_tol=1.e-12)
    assert all(isfinite(x) and x>0 for x in ra+ch)
    d0=old.action_weights(state(prev+[event(street,'opp','check')]),profile,pairs)
    print(f'street={street}, f={f:.6f}, mean predicted raise={actual:.6f}, check-posterior TV vs V9={tv(ch,d0):.6f}')
    assert tv(ch,d0)>1e-5
p=c.Profile()
both_predict(3,p,[])
both_predict(4,p,[event(3,'opp','check'),event(3,'me','check')])
# Learn aggressive history only from completed visible actions, no showdown.
for i in range(160):
    p.update(state([event(3,'opp','raise',32),event(3,'me','fold')]),{})
# Prior histories append size records; choose same inexpensive lead so
# no unusual-price premium contaminates this neutral check.
both_predict(3,p,[])
# Isolated actions facing a bet (no-wager alternative doesn't exist) preserve
# exact V9 behavior. Current-card-only ranking ignores later public cards.
for st in (3,4):
    for act,to in [('call',32),('raise',96)]:
        s=state([event(st,'me','raise',32),event(st,'opp',act,to)])
        assert c.action_weights(s,p,pairs)==old.action_weights(s,p,pairs)
hist=[event(3,'opp','check'),event(3,'me','check'),event(4,'opp','raise',32)]
snapshot=tuple(tuple(p.counts['lead',st]) for st in (3,4))
assert (c.action_weights(state(hist),p,pairs)==
        c.action_weights(state(hist,board+['2h']),p,pairs))
assert snapshot==tuple(tuple(p.counts['lead',st]) for st in (3,4))
# Non-neutral size evidence changes the same relative likelihood ratio
# as the parent, not a second independent strength observation.
s=state([event(3,'opp','raise',32)])
p0,p1=c.Profile(),c.Profile()
p0.size_read=lambda *arg:0.
p1.size_read=lambda *arg:.12
a,b=c.action_weights(s,p0,pairs),c.action_weights(s,p1,pairs)
x,y=old.action_weights(s,p0,pairs),old.action_weights(s,p1,pairs)
ratio=[(v/u)/(j/i) for u,v,i,j in zip(a,b,x,y)]
assert max(ratio)-min(ratio)<1e-11
assert p.c9_checks>0 and p.c9_leads>0 and p.c9_shape_changes>0 and p.c9_rows>0
print('PASS: paired complement calibration, tie and mass invariance, causal observations, exact isolated calls/counters, size ratio parity.',
      'activation',p.c9_checks,p.c9_leads,p.c9_shape_changes,p.c9_rows)

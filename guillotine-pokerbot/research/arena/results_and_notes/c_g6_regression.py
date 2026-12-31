"""C6 focused deterministics. Run from engine-guillotine with deps:.:bots on PYTHONPATH."""
from itertools import combinations
from math import isclose, isfinite
from types import SimpleNamespace
import arena_d_v7 as d
import arena_c_g6 as c

def event(street, by, action, to):
    return dict(street_cards=street, by=by, action=action, to=to)
pre=[event(0,'opp','raise',20),event(0,'me','call',20)]
flop=[event(3,'me','check',0),event(3,'opp','raise',32),event(3,'me','call',32)]
raised=[event(4,'me','check',0),event(4,'opp','raise',80)]
called=[event(4,'me','raise',30),event(4,'opp','call',30)]
flat=[event(4,'opp','check',0)]
board=['5c','6d','Jh','Ts']
dead=set(board+['Ah','4d'])
pairs=list(combinations([x for x in d.DECK if x not in dead],2))
def both(b,h,pairs=pairs):
    s=SimpleNamespace(board=b, history=h)
    p=c.Profile()
    return d.action_weights(s,d.Profile(),pairs), c.action_weights(s,p,pairs), p

# Half credit on ties; invariant to total unnormalized mass and order.
q=[3,1,3,2]
w=[3,3,1,1]
r,b=c.prior_midrank(q,w,sorted(q))
assert r=={1:1.5/8,2:3.5/8,3:6/8}
r2,b2=c.prior_midrank(q[::-1],[x*10 for x in w[::-1]],sorted(q))
assert r==r2 and isclose(b,b2) and 0<b<.6
ru,bu=c.prior_midrank(q,[4]*len(q),sorted(q))
assert all(ru[h]==d.rank_in(sorted(q),h) for h in ru)
for bd,h in [(board[:3],pre+flop), (board,pre+raised), (board,pre+flop+flat),(board,pre+flop+called)]:
    a,z,p=both(bd,h)
    assert a==z and p.c6_range_changed==p.c6_range_streets==0
a,z,p=both(board,pre+flop+raised)
assert all(isfinite(x) and 0<x<=1 for x in z)
assert p.c6_range_streets==1 and p.c6_range_rows==len(pairs)
assert p.c6_range_changed>0 and p.c6_range_abs>0 and a!=z
_, reverse,_=both(board,pre+flop+raised,pairs[::-1])
assert all(isclose(x,y,rel_tol=1.e-10) for x,y in zip(z, reversed(reverse)))
# Use same candidate rows in both calls to isolate history likelihood from blockers:
# action_weights must ignore any fifth card for this no-river-action history.
_,other,_=both(board+['2h'],pre+flop+raised,pairs)
assert z==other
sa,sz=sum(a),sum(z)
l1=sum(abs(x/sa-y/sz) for x,y in zip(a,z))
assert l1>1.e-4 and isfinite(l1)
print(f"PASS unit checks: {len(pairs)} legal current-board pairs, mass normalized TV={l1/2:.6f}, changed={p.c6_range_changed}/{p.c6_range_rows}, mean abs rank delta={p.c6_range_abs/p.c6_range_rows:.5f}")

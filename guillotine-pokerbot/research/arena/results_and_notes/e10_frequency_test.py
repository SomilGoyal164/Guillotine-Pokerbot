from types import SimpleNamespace as N
from random import Random
from math import isclose
import guillotine_v10_strict as old
import arena_e10_v10 as new

a=new.Profile();b=old.Profile()
E=lambda by,st,act,**kw:dict(by=by,street_cards=st,action=act,**kw)
def record(bet,bb=False):
    base=40
    hist=[E('me',0,'blind',to=10),E('opp',0,'blind',to=20),
          E('me',0,'call',to=20),E('opp',0,'check'),
          E('me',5,'keep'),E('opp',5,'keep')]
    if bb:hist.append(E('me',5,'check'))
    if bet:hist.extend([E('opp',5,'raise',to=bet),E('me',5,'fold')])
    else:hist.append(E('opp',5,'check'))
    s=N(history=hist,is_bb=bb,pot=base+bet,my_wager=0,opp_wager=bet,
         opp_revealed_cards=[],opp_sacrificed_card=None,my_sacrificed_card=None)
    a.update(s,{});b.update(s,{})
    assert isclose(a.river_size_total,a.counts['lead',5][1],abs_tol=1e-9)
    assert sum(a.river_size_frequency(k)[0] for k in a.river_size_hits)<=a.river_size_total+1e-9
sig=new.signature(1.5)
for j in range(20):record(60,j%2==0)
# When this is the only action size, both implementations agree.
assert isclose(a.river_size_frequency(sig)[0],b.counts['seen_size',sig][0],abs_tol=1e-9)
for j in range(200):record(20 if j%4==0 else 0,j%2==0)
assert b.counts['seen_size',sig][0]>17
assert a.river_size_frequency(sig)[0]<4
for j in range(12):
    for p in (a,b):p.observe(('show_size',sig),j%2==0)
orig=old.response_shift(b,.65,1.5,False)
legacy=new.response_shift(a,.65,1.5,False,legacy_frequency=True)
corrected=new.response_shift(a,.65,1.5,False)
assert isclose(orig,legacy,abs_tol=1e-12)
assert orig>corrected+.02,(orig,corrected)
# Ordinary first-bet call threshold actually differs after the regime change.
s=N(street_cards=5,is_bb=True,pot=100,cost_to_call=60,my_wager=0,opp_wager=60,
     my_chips=1000,opp_chips=940,my_sacrificed_card=None,opp_sacrificed_card=None,
     can_act=lambda c:True,raise_bounds=(120,1000))
info=N(bankroll=0,round_num=500)
flips=0;rows=[]
for k in range(100,451):
    q=k/500
    x=old.betting(s,b,Random(991),q,info=info)
    y=new.betting(s,a,Random(991),q,info=info)
    if repr(x)!=repr(y):
        flips+=1;rows.append((q,repr(x),repr(y)))
        assert isinstance(x,old.ActionCall)
assert flips>=3,rows
# All unrelated sizes keep identical shift, even in the adversarial regime.
for sz in (.33,.5,.75,1.,1.19,2.1,5.):
    for q in (.3,.55,.75):
        assert isclose(old.response_shift(b,q,sz,False),new.response_shift(a,q,sz,False),abs_tol=1e-12)
print("PASS: synchronized opportunity clock, identical old behavior for stationary size and unrelated shifts, stale signature age, exact legacy parity, actual V10→corrected decisions",flips,rows[:4],"; old/corrected adjustment",orig,corrected)

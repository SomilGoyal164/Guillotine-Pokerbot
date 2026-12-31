"""Replay past D1 actual preflop + first flop actions, never opponent holes.
Paired direct decisions, not matches; verify exactly selective call/fold changes.
"""
from pathlib import Path
from zipfile import ZipFile
from pkbot import tell
from types import SimpleNamespace as S
from collections import Counter
from itertools import combinations
from random import Random
import csv,gzip
import arena_a_g8 as parent, arena_a_g9 as child
root=Path(__file__).resolve().parent
rows=[r for r in csv.DictReader(open(root/'ladder_analysis/match_summary.csv')) if r['bot']=='D1' and int(r['sb_call'])>=24]
targets={min(rows,key=lambda r:abs(int(r['limp_raise_faced'])/int(r['sb_call'])-q))['match'] for q in (.33,.41,.56,.80)}
def tick(by,a,n=0,z=None):
    return dict(by=by,action=a,street_cards=n,**({'to':z} if z is not None else {}))
def patch_history(p,history,bb=False):
    p.update(S(history=history,is_bb=bb,pot=0,my_wager=0,opp_wager=0,opp_revealed_cards=[],opp_sacrificed_card=None),{})
hist=[tick('me','blind',z=10),tick('opp','blind',z=20),tick('me','raise',z=50),tick('opp','raise',z=150)]
p=child.Profile();patch_history(p,hist+[tick('me','call'),tick('opp','check',3)])
patch_history(p,hist+[tick('me','call'),tick('opp','raise',3,150)])
# no update for open/reraise/fold, four-bet pot, or BB seat
patch_history(p,hist+[tick('me','fold')])
patch_history(p,hist+[tick('me','raise',z=300),tick('opp','call'),tick('opp','check',3)])
patch_history(p,hist+[tick('me','call'),tick('opp','check',3)],bb=True)
assert list(p.a9_3bet_flop)==[0.,.25]
def run(p,price):
    changes=Counter();parentcalls=0;rng=Random(512)
    for pair in combinations(child.DECK,2):
        h=[tick('me','blind',z=10),tick('opp','blind',z=20),tick('me','raise',z=50),tick('opp','raise',z=price)]
        s=S(my_hand=list(pair),history=h,cost_to_call=price-50,my_wager=50,opp_wager=price,
            my_chips=4950,opp_chips=5000-price,pot=50+price,is_bb=False,can_act=lambda _:True,raise_bounds=(2*price-50,5000))
        for _ in range(4):
            seed=rng.randrange(2**31)
            old=parent.preflop(s,p,Random(seed));new=child.preflop(s,p,Random(seed))
            a,b=type(old).__name__,type(new).__name__
            parentcalls+=a=='ActionCall'
            if str(old)!=str(new):
                assert (a,b) in [('ActionCall','ActionFold'),('ActionFold','ActionCall')]
                changes[a+'→'+b]+=1
    return parentcalls,dict(changes)
assert not run(child.Profile(),160)[1]
# deterministic synthetic passive and high-pressure checks for both directions
for stress in (0.,.42):
    c=child.Profile();c.a9_3bet_flop.extend([stress]*16)
    base,d=run(c,160)
    assert d and all(('Fold→ActionCall' in k) == (stress==0) for k in d)
    print('synthetic',stress,base,d,flush=True)
z=ZipFile(root/'ladder_inputs/pokerbots_v7_logs.zip');actualchanges=0
for name in z.namelist():
    if not name.endswith('.tell.gz'):continue
    lines=gzip.decompress(z.read(name)).decode().splitlines();hd=tell._header(iter(lines[:3]))
    if hd['match'] not in targets:continue
    own=[s for s in ('a','b') if hd[s].strip().casefold()=='your player name'][0]
    p=child.Profile()
    for i,line in enumerate(lines[3:-1]):
        if not line or line.startswith('#'):continue
        h=tell.parse_hand(line);btn=h.button.lower();bb='a' if btn=='b' else 'b'
        seq=[tick('me' if x==own else 'opp','blind',z=v) for x,v in ((btn,10),(bb,20))]
        for a in h.segments[0].actions:seq.append(tick('me' if a.by==own else 'opp',a.action,z=a.to))
        if len(h.segments)>1 and h.segments[1].kind=='bet':
            for a in h.segments[1].actions[:1]:seq.append(tick('me' if a.by==own else 'opp',a.action,3,a.to))
        patch_history(p,seq,bb==own)
        if i>=499:break
    pri=[price for a,price in p.a8_open if a=='raise' and price<=260]
    price=Counter(pri).most_common(1)[0][0] if pri else 160
    base,d=run(p,price);actualchanges+=sum(d.values())
    print(hd['match'],'flop_stress',list(p.a9_3bet_flop),'tested_price',price,'parent_calls',base,'changes',d,flush=True)
assert actualchanges

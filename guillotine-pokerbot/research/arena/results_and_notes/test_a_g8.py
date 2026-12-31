"""Counterfactual starting-hand diagnostics using observed match action profiles.
Unlike a game result, this only tests actual activation at representative profiles.
Only action histories are replayed; no opponent holes used.
"""
from pathlib import Path
from zipfile import ZipFile
from types import SimpleNamespace as S
from itertools import combinations
from collections import Counter
from random import Random
import csv,gzip
from pkbot import tell
import guillotine_v9 as parent, arena_a_g8 as child
root=Path(__file__).resolve().parent
rows=[r for r in csv.DictReader(open(root/'ladder_analysis/match_summary.csv')) if r['bot']=='D1' and int(r['sb_call'])>=24]
target=[min(rows,key=lambda r:abs(int(r['limp_raise_faced'])/int(r['sb_call'])-q)) for q in (.33,.41,.56,.80)]
targets={r['match']:r for r in target}

def run(p):
    changed=Counter();limps=0;other=0;pr=Random(1130)
    for pair in combinations(child.DECK,2):
        s=S(my_hand=list(pair),history=[],cost_to_call=10,is_bb=False,can_act=lambda _:True,raise_bounds=(40,5000))
        for k in range(4):
            seed=pr.randrange(2**31)
            old=parent.preflop(s,p,Random(seed));new=child.preflop(s,p,Random(seed))
            limps+=type(old).__name__=='ActionCall'
            if str(old)!=str(new):
                assert type(old).__name__ in ('ActionCall','ActionRaise') and child.start(*pair)[0]>=140
                assert (type(old).__name__,type(new).__name__) in (("ActionCall","ActionFold"),("ActionCall","ActionRaise"),("ActionRaise","ActionCall"))
                changed[type(old).__name__+"→"+type(new).__name__]+=1
    return limps,dict(changed)

assert not run(child.Profile())[1]
num=0
with ZipFile(root/'ladder_inputs/pokerbots_v7_logs.zip') as z:
    for filename in z.namelist():
        if not filename.endswith('.tell.gz'):continue
        lines=gzip.decompress(z.read(filename)).decode().splitlines()
        header=tell._header(iter(lines[:3]))
        if header['match'] not in targets:continue
        r=targets[header['match']];seat=r['seat'];opp='a' if seat=='b' else 'b'
        p=child.Profile()
        for i,line in enumerate(lines[3:-1]):
            if not line or line.startswith('#'):continue
            h=tell.parse_hand(line)
            btn=h.button.lower();bb='a' if btn=='b' else 'b'
            seq=[dict(by='me' if x==seat else 'opp',action='blind',street_cards=0,to=v) for x,v in ((btn,10),(bb,20))]
            for a in h.segments[0].actions:
                seq.append(dict(by='me' if a.by==seat else 'opp',action=a.action,street_cards=0,**({'to':a.to} if a.to is not None else {})))
            p.update(S(history=seq,is_bb=bb==seat,pot=0,my_wager=0,opp_wager=0,opp_revealed_cards=[],opp_sacrificed_card=None),{})
            if i>=499:break
        limps,changes=run(p);num+=sum(changes.values())
        print(r['match'],'iso',len(p.a8_iso),Counter(p.a8_iso),'open',Counter(p.a8_open),'limps',limps,'changed',changes,flush=True)
assert num>0

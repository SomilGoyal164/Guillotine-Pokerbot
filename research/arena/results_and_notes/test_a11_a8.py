"""Prequential replay on actual A8 parent action histories, no hidden cards.
Test only new empirical rare-cheap-threebet opening allocation."""
from pathlib import Path
from zipfile import ZipFile
from pkbot import tell
from types import SimpleNamespace as S
from random import Random
from collections import Counter
from itertools import combinations
import gzip
import arena_a_g8 as b, arena_a11_a8 as c
root=Path(__file__).resolve().parent
def event(by,action,to=None):
    return dict(by=by,action=action,street_cards=0,**({"to":to} if to is not None else {}))
def observed(p,history,bb=False):
    p.update(S(history=history,is_bb=bb,pot=0,my_wager=0,opp_wager=0,opp_revealed_cards=[],opp_sacrificed_card=None),{})
def choose(mod,p,pair,size,u):
    s=S(my_hand=pair,can_act=lambda _:True,raise_bounds=(40,5000))
    return mod.priced_limp_a8(s,mod.start(*pair),p,S(random=lambda:u),size,True)
def sweep(p,size):
    changed=Counter()
    for pair in combinations(c.DECK,2):
        for u in (.04,.13,.23,.31):
            old=choose(b,p,pair,size,u);new=choose(c,p,pair,size,u)
            if str(old)!=str(new):
                assert isinstance(old,b.ActionRaise) and isinstance(new,c.ActionCall)
                changed['open_to_limp']+=1
    return changed
z=ZipFile(root/'ladder_inputs/pokerbots_v10_logs.zip');results=[]
for name in z.namelist():
    if not name.endswith('.tell.gz'):continue
    lines=gzip.decompress(z.read(name)).decode().splitlines();hd=tell._header(iter(lines[:3]))
    me=[a for a in 'ab' if hd[a].strip().casefold()=='your player name'][0]
    p=c.Profile();stat=Counter()
    for i,line in enumerate(lines[3:-1]):
        if not line or line.startswith('#'):continue
        h=tell.parse_hand(line);btn=h.button.lower();bb='b' if btn=='a' else 'a';pf=h.segments[0].actions
        if btn==me and pf and pf[0].action=='raise':
            pair=h.holes[me];size=pf[0].to
            old=choose(b,p,pair,size,0.);new=choose(c,p,pair,size,0.)
            if str(old)!=str(new):
                assert isinstance(old,b.ActionRaise) and isinstance(new,c.ActionCall)
                stat['eligible_actual_open']+=1
                stat['opponent_threebet']+=len(pf)>1 and pf[1].action=='raise'
                # Probability from deterministic quantiles, not inferred
                # historical RNG: should not claim exact changed past actions.
                stat['expected_conversion']+=sum(isinstance(choose(c,p,pair,size,(i+.5)/64),c.ActionCall) for i in range(64))/64
        seq=[event('me' if x==me else 'opp','blind',v) for x,v in ((btn,10),(bb,20))]
        for a in pf:seq.append(event('me' if a.by==me else 'opp',a.action,a.to))
        observed(p,seq,bb==me)
        if i==699 and p.a8_iso.count(80)>=8:
            v=sweep(p,44 if p.rate('defend',.64)<.46 else 52-round(12*c.clip((p.rate('bb_three',.145,23)-.14)/.2)))
            stat.update(v)
    results.append((hd['match'],stat))
    if stat['eligible_actual_open'] or stat['open_to_limp']:print(hd['match'],dict(stat),flush=True)
total=Counter()
for _,t in results:total.update(t)
print('all',total,flush=True)

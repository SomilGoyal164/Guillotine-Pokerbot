"""Prequential diagnostic on actual A8 parent ladder histories.
Uses only our own rank, prior public actions and realized own chip results.
Not a simulated challenger match: changing decisions could change future play.
"""
from pathlib import Path
from zipfile import ZipFile
from pkbot import tell
from types import SimpleNamespace as S
from random import Random
from collections import defaultdict,Counter
import gzip,statistics as st
import arena_a11_payoff_rejected as c
root=Path(__file__).resolve().parent
# Verify helper and profile history filter with own terminal hand only.
def event(by,action,to=None):
    return dict(by=by,action=action,street_cards=0,**({"to":to} if to is not None else {}))
def observed(p,history,hand,payoff,bb=False,my_sac=None):
    p.update(S(history=history,is_bb=bb,pot=0,my_wager=0,opp_wager=0,opp_revealed_cards=[],opp_sacrificed_card=None,my_hand=hand,my_sacrificed_card=my_sac,payoff=payoff),{})
p=c.Profile();history=[event('me','blind',10),event('opp','blind',20),event('me','call',20),event('opp','raise',80),event('me','fold')]
observed(p,history,['2h','3c'],-20)
observed(p,history,['2h'],-100,my_sac='3c')
observed(p,history,['Ah','Ac'],-20)
observed(p,history,['2h','3c'],-20,bb=True)
assert list(p.a11_weak_results)==[-10,-90]
assert not c.weak_limp_probability_a11(c.start('2h','3c'),p)
p.a11_weak_results.extend([-10]*40);p.a8_iso.extend([80,0,0]*16)
prob=c.weak_limp_probability_a11(c.start('2h','3c'),p)
assert prob>0 and c.weak_limp_probability_a11(c.start('Ah','Ac'),p)==0
changes=0
for k in range(1000):
    action=c.maybe_skip_weak_limp_a11(c.start('2h','3c'),p,Random(k),c.ActionCall())
    changes+=isinstance(action,c.ActionFold)
    assert isinstance(c.maybe_skip_weak_limp_a11(c.start('2h','3c'),p,Random(k),c.ActionRaise(44)),c.ActionRaise)
print('synthetic negative history, probability',prob,'changed',changes)
p.a11_weak_results.clear();p.a11_weak_results.extend([5]*40)
assert not c.weak_limp_probability_a11(c.start('2h','3c'),p)
z=ZipFile(root/'ladder_inputs/pokerbots_v10_logs.zip')
results=[]
for fn in z.namelist():
    if not fn.endswith('.tell.gz'):continue
    lines=gzip.decompress(z.read(fn)).decode().splitlines();hd=tell._header(iter(lines[:3]))
    me=[a for a in 'ab' if hd[a].strip().casefold()=='your player name'][0]
    sign=1 if me=='a' else -1;p=c.Profile();stat=Counter();gates=[]
    for i,line in enumerate(lines[3:-1]):
        if not line or line.startswith('#'):continue
        h=tell.parse_hand(line);btn=h.button.lower();bb='b' if btn=='a' else 'a';pf=h.segments[0].actions
        # Grade before assimilating this hand. Actual weak A8 parent limp
        # can only come from the unprotected tail branch (A8 converts
        # ordinary opens to limps only for percentile <60).
        if btn==me and len(pf)>=2 and pf[0].action=='call':
            row=c.start(*h.holes[me]);gain=h.net*sign+10
            prob=c.weak_limp_probability_a11(row,p)
            if prob>0:
                gates.append(i)
                stat['eligible']+=1
                stat['expected_folds']+=prob
                stat['expected_raw_gain']-=prob*gain
                stat['expected_clip_gain']-=prob*c.clip(gain,-150,150)
                stat['were_80_fold']+=pf[1].action=='raise' and pf[1].to==80 and pf[2].action=='fold'
        seq=[event('me' if x==me else 'opp','blind',v) for x,v in ((btn,10),(bb,20))]
        for a in pf:seq.append(event('me' if a.by==me else 'opp',a.action,a.to))
        observed(p,seq,list(h.holes[me]),h.net*sign,bb=bb==me)
    results.append((hd['started'],hd['match'],stat))
    if stat['eligible']:print(hd['match'],dict(stat),'first',min(gates),flush=True)
results.sort()
for lab,rs in [('older25',results[:25]),('newer25',results[25:]),('all',results)]:
    s=Counter()
    for _,_,t in rs:s.update(t)
    print(lab,'activated_matches',sum(t['eligible']>0 for _,_,t in rs),dict(s),flush=True)

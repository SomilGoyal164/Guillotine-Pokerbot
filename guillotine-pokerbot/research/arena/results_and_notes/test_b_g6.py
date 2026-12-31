"""Paired synthetic real-card positions; direct exhaustive blocker-aware oracle."""
from itertools import combinations
from types import SimpleNamespace as S
from random import Random
from time import perf_counter
from statistics import median
import arena_b_g6 as B, arena_d_v7 as D
rng=Random(600804)
n=80
case_rows=case_actions=outcome_diff=partial=oracle=invariant=0
timings=[[],[]]; eg=None
for i in range(n):
    h=rng.sample(B.DECK,9); board=h[:5]
    s=S(board=board,my_hand=h[5:7],doomed_card=max(board,key=B.RANK.get),history=[],my_chips=4000,opp_chips=4000)
    p=B.Profile()
    if i%3==1: p.policies=[.16,.03,.08,.12,.12,.09,.40]
    seed=34567+i; versions={}
    for j in ([0,1] if i%2==0 else [1,0]):
        m=[D,B][j]; r=m.River(); t=perf_counter()
        a=r.decide(s,p,Random(seed),1.,float("inf"))
        timings[j].append((perf_counter()-t)*1000); versions[j]=(r,str(a))
    d,ad=versions[0]; b,ab=versions[1]
    case_rows+= d.predictions!=b.predictions
    case_actions+= (ad!=ab)
    ds=b.outcome(S(opp_sacrificed_card=None,my_sacrificed_card=None,history=[]))[0]-d.outcome(S(opp_sacrificed_card=None,my_sacrificed_card=None,history=[]))[0]
    outcome_diff+=abs(ds)>1e-9
    if i<12:
        for hero in (h[5:7],h[7:9]):
            s.my_hand=hero; r=B.River();r.decide(s,p,Random(seed),1.,float("inf"))
            orig=[B.CARD[v] for v in board]; cut=[B.CARD[v] for v in board if v!=s.doomed_card]
            candidates=[q for q in B.DECK if q not in h]
            for _ in range(2):
                if hero==h[5:7]:
                    continue
                pair=tuple(sorted(rng.sample(candidates,2),key=B.INDEX.get)); x,y=pair
                obs=r.predictions[pair][6]; assert b.predictions[pair][6]==obs; invariant+=1
                c=B.evaluate(cut+[B.CARD[x],B.CARD[y]])
                best=max(B.evaluate(orig+[B.CARD[x]]),B.evaluate(orig+[B.CARD[y]]))
                refs=[B.CARD[v] for v in B.DECK if v not in set(board)|set(pair)]
                ck=sorted(B.evaluate(cut+[a,z]) for a,z in combinations(refs,2))
                sv=sorted(B.evaluate(orig+[a,z]) for a,z in combinations(refs,2))
                assert len(ck)==990
                want=B.clip(.15+3.1*(B.rank_in(sv,best)-B.rank_in(ck,c)),.035,.93)
                assert abs(obs-want)<1e-15,(obs,want); oracle+=1
        s.my_hand=h[5:7]; rb,rd=B.River(),D.River()
        ab=rb.decide(s,p,Random(seed),.35,float("inf"));ad=rd.decide(s,p,Random(seed),.35,float("inf"))
        assert str(ab)==str(ad) and rb.rows==rd.rows and rb.predictions==rd.predictions; partial+=1
print('full contexts, changed opponent predictions, hero choices, both-keep equities:',n,case_rows,case_actions,outcome_diff)
print('oracle exact; private-hand-swap invariant; partial exact:',oracle,invariant,partial)
print('median actual decision ms, D1 and B6:',*(round(median(v),3) for v in timings))

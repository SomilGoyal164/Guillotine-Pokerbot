import csv,sys,statistics as st
from collections import defaultdict,Counter
from pathlib import Path
rr=list(csv.DictReader(open(sys.argv[1])))
def calc(rows):
    data=defaultdict(list)
    for r in rows:
        for seat,other,sign in [('a','b',1),('b','a',-1)]:
            data[r[seat]].append(dict(bot=r[seat],opp=r[other],seed=r['seed'],score=float(r['score_a']) if seat=='a' else 1-float(r['score_a']),net=sign*int(r['net_a']),time=float(r[f'time_{seat}_ms'])/1000,illegal=int(r[f'illegal_{seat}']),timeouts=int(r[f'timeouts_{seat}']),outcome=r[f'outcome_{seat}'],face=int(r[f'{seat}_face_raise']),fold=int(r[f'{seat}_fold_raise']),limp=int(r[f'{seat}_face_raise_after_limp']),limpfold=int(r[f'{seat}_fold_raise_after_limp'])))
    return data
def describe(rows):
    n=len(rows);sc=st.mean(x['score'] for x in rows);net=sum(x['net'] for x in rows)
    won=sum(x['net']>0 for x in rows);tim=st.mean(x['time'] for x in rows);mx=max(x['time'] for x in rows)
    opps=defaultdict(list)
    for x in rows:opps[x['opp']].append(x['score'])
    worst=min(st.mean(v) for v in opps.values())
    errors=sum(x['illegal']+x['timeouts']+(x['outcome']!='ok') for x in rows)
    face=sum(x['face'] for x in rows);fold=sum(x['fold'] for x in rows);limp=sum(x['limp'] for x in rows);lf=sum(x['limpfold'] for x in rows)
    return (n,sc,net,won,tim,mx,worst,errors,fold,face,lf,limp)
def row(name,v):
    n,sc,net,won,t,mx,worst,err,f,face,lf,limp=describe(v)
    return f'| {name} | {n} | {sc:.4f} | {net:+,} | {won}/{n} | {t:.2f} | {mx:.2f} | {worst:.4f} | {err} | {f}/{face} | {lf}/{limp} |'
data=calc(rr)
print(f'{len(rr)} matches ({sum(int(r["hands"]) for r in rr):,} hands).')
print('| Bot | Matches | Mean score | Net chips | Wins | Mean sec | Max sec | Worst opp. | Errors | Fold to raise | Fold to raise after limp |')
print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for name,v in sorted(data.items(),key=lambda kv:describe(kv[1])[1],reverse=True):print(row(name,v))
print('\nMatched opponent panels:')
for name,v in sorted(data.items()):
    print('\n'+name)
    for o in sorted({x['opp'] for x in v}):
        print(row(o,[x for x in v if x['opp']==o]))

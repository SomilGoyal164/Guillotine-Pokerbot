import csv, math, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from engine.engine import run_match
from engine.rules import Game
root=Path(__file__).resolve().parent
bots=root/'bots'
# CLI: output.csv comma-separated-seeds comma-separated-candidates comma-separated-opponents
output, seedarg, candarg, opparg=sys.argv[1:5]
seeds=[int(s) for s in seedarg.split(',')]
cands=candarg.split(',');opps=opparg.split(',')
paths={}
for seed in seeds:
    folder=root/'v6_deterministic_copies'/str(seed);folder.mkdir(parents=True,exist_ok=True)
    for s in set(cands+opps):
        src=(bots/(s+'.py')).read_text()
        assert src.count('self.rng = Random()')==1,s
        p=folder/(s+'.py')
        p.write_text(src.replace('self.rng = Random()',f'self.rng = Random({seed+440109})'))
        paths[s,seed]=p
def play(j):
    c,o,seed,swap=j
    a,b=(o,c) if swap else (c,o)
    r=run_match(paths[a,seed],paths[b,seed],seed,game=Game(hands=1000))
    st=r.stats();seat='b' if swap else 'a';other='a' if swap else 'b'
    net=st['net'][seat]
    return dict(candidate=c,opponent=o,seed=seed,seat=seat,hands=st['hands'],net=net,payoff=1/(1+math.exp(-net/7000)),illegal=st['illegal'][seat],timeouts=st['timeouts'][seat],time_ms=st['time_ms'][seat],opp_time_ms=st['time_ms'][other],outcome=r.outcome[seat].category,opp_outcome=r.outcome[other].category)
jobs=[(c,o,seed,sw) for o in opps for seed in seeds for sw in (False,True) for c in cands]
with open(output,'w',newline='') as f,ThreadPoolExecutor(max_workers=3) as ex:
    writer=None
    for fu in as_completed([ex.submit(play,j) for j in jobs]):
        row=fu.result()
        if writer is None:
            writer=csv.DictWriter(f,fieldnames=row.keys());writer.writeheader()
        writer.writerow(row);f.flush();print(row,flush=True)

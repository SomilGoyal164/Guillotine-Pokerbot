import csv, math, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from engine.engine import run_match
from engine.rules import Game
root=Path(__file__).resolve().parent
bots=root/'bots'
out,mode,seedarg,candarg,opparg=sys.argv[1:6]
seeds=[int(s) for s in seedarg.split(',')]
cands=candarg.split(',');opps=opparg.split(',')
paths={}
for seed in seeds:
    folder=root/'night1_test_copies'/mode/str(seed);folder.mkdir(parents=True,exist_ok=True)
    for s in set(cands+opps):
        src=(bots/(s+'.py')).read_text()
        assert src.count('self.rng = Random()')==1
        src=src.replace('self.rng = Random()',f'self.rng = Random({seed+151607})')
        if mode=='fixed':
            assert src.count('ms = 1000*max(0., game_info.time_bank-2.)/left')==1
            src=src.replace('ms = 1000*max(0., game_info.time_bank-2.)/left','ms = 20.5 # fixed effort for causal screening only')
        if 'guard_protected=False' in src:
            src=src.replace('self.guard_protected=False','self.guard_protected=False\n        self.guard_considered=guard')
            src=src.replace('    def on_hand_end(self, game_info, current_state):','    def on_hand_end(self, game_info, current_state):\n        if getattr(self.river,"guard_considered",False):\n            print("GUARD_CASE",int(self.river.guard_protected),flush=True)')
        p=folder/(s+'.py');p.write_text(src);paths[s,seed]=p
def play(j):
    c,o,seed,swap=j
    a,b=(o,c) if swap else (c,o)
    r=run_match(paths[a,seed],paths[b,seed],seed,game=Game(hands=1000))
    st=r.stats();seat='b' if swap else 'a';other='a' if swap else 'b'
    net=st['net'][seat]
    output=r.output[seat]
    if not isinstance(output,bytes):output=str(output).encode()
    return dict(candidate=c,opponent=o,seed=seed,seat=seat,hands=st['hands'],net=net,payoff=1/(1+math.exp(-net/7000)),illegal=st['illegal'][seat],timeouts=st['timeouts'][seat],time_ms=st['time_ms'][seat],opp_time_ms=st['time_ms'][other],outcome=r.outcome[seat].category,opp_outcome=r.outcome[other].category,guard_cases=output.count(b'GUARD_CASE'),guard_protected=output.count(b'GUARD_CASE 1'),mode=mode)
jobs=[(c,o,seed,sw) for o in opps for seed in seeds for sw in (False,True) for c in cands]
with open(out,'w',newline='') as f,ThreadPoolExecutor(max_workers=3) as ex:
    writer=None
    for fu in as_completed([ex.submit(play,j) for j in jobs]):
        row=fu.result()
        if writer is None:
            writer=csv.DictWriter(f,fieldnames=row.keys());writer.writeheader()
        writer.writerow(row);f.flush();print(row,flush=True)

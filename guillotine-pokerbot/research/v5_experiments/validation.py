import csv,sys,math,time,statistics
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from engine.engine import run_match
from engine.rules import Game
# Hold-out seats and seeds, with equal reproducible bot RNG per deal.
root=Path(__file__).resolve().parent
bots=root/'bots'
seeds=[9837121,5718269]
opponents=['guillotine_v4','holdout_overbet','holdout_re_raise']
candidates=sys.argv[1:]
rng_tag=101012
def prepare(s,seed):
    src=(bots/(s+'.py')).read_text()
    assert src.count('self.rng = Random()')==1
    folder=root/'deterministic_test_copies'/str(seed)
    folder.mkdir(parents=True,exist_ok=True)
    p=folder/(s+'.py')
    p.write_text(src.replace('self.rng = Random()',f'self.rng = Random({seed+rng_tag})'))
    return p
paths={(s,seed):prepare(s,seed) for seed in seeds for s in set(candidates+opponents)}
def run(job):
    c,o,seed,swap=job
    a,b=(o,c) if swap else (c,o)
    r=run_match(paths[a,seed],paths[b,seed],seed,game=Game(hands=1000))
    st=r.stats();seat='b' if swap else 'a';other='a' if swap else 'b'
    n=st['net'][seat]
    return dict(candidate=c,opponent=o,seed=seed,seat=seat,hands=st['hands'],net=n,payoff=1/(1+math.exp(-n/7000)),illegal=st['illegal'][seat],timeouts=st['timeouts'][seat],time_ms=st['time_ms'][seat],opp_time_ms=st['time_ms'][other],outcome=r.outcome[seat].category,opp_outcome=r.outcome[other].category)
def main():
    jobs=[(c,o,seed,sw) for o in opponents for seed in seeds for sw in (False,True) for c in candidates]
    with open('holdout_results.csv','w',newline='') as f,ThreadPoolExecutor(max_workers=3) as ex:
        writer=None
        for fu in as_completed([ex.submit(run,j) for j in jobs]):
            row=fu.result()
            if writer is None:
                writer=csv.DictWriter(f,fieldnames=row.keys());writer.writeheader()
            writer.writerow(row);f.flush();print(row,flush=True)
if __name__=='__main__':main()

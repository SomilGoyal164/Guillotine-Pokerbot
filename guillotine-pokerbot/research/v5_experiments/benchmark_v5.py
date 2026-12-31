import os, csv, math, time, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from engine.engine import run_match
from engine.rules import Game
from pkbot import house
root=Path(__file__).parent
bots=root/'bots'
def path(s):
    return house.path(s[6:]) if s.startswith('house:') else bots/(s+'.py')
def test(job):
    candidate,opponent,seed,swapped=job
    a,b=(opponent,candidate) if swapped else (candidate,opponent)
    t=time.monotonic()
    r=run_match(path(a),path(b),seed=seed,game=Game(hands=1000))
    st=r.stats(); seat='b' if swapped else 'a'; oth='a' if swapped else 'b'
    net=st['net'][seat]
    return dict(candidate=candidate,opponent=opponent,seed=seed,seat=seat,hands=st['hands'],
                net=net,payoff=1/(1+math.exp(-net/7000)),illegal=st['illegal'][seat],timeouts=st['timeouts'][seat],time_ms=st['time_ms'][seat],opp_time_ms=st['time_ms'][oth],outcome=r.outcome[seat].category,opp_outcome=r.outcome[oth].category,elapsed_s=round(time.monotonic()-t,3))
def main():
    # One seed, with both seats for each contender. This is screening, not a superiority proof.
    opponents=['guillotine_v4','guillotine_v3_trial','house:caller','house:tight','house:random']
    seed=804271
    candidates=['guillotine_v5_candidate','guillotine_v4']
    jobs=[(c,o,seed,sw) for o in opponents for sw in (False,True) for c in candidates]
    with open('benchmark_v5_screen.csv','w',newline='') as f,ThreadPoolExecutor(max_workers=2) as ex:
        futures=[ex.submit(test,j) for j in jobs]
        writer=None
        for fu in as_completed(futures):
            row=fu.result()
            if writer is None:
                writer=csv.DictWriter(f,fieldnames=row.keys());writer.writeheader()
            writer.writerow(row);f.flush()
            print(row,flush=True)
if __name__=='__main__':main()

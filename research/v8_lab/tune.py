"""Bounded evolutionary search. Training deals are shared within a generation.
The archive is reranked on new deals. Reserve HOLDOUT for independent evaluation.
"""
import json
from statistics import mean,pstdev
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from random import Random
from arena import jobs,play,save
from pool import TRAIN

DEFAULT = dict(premium=.12, represent=.56, continue_rate=.69, edge=.024,
               defend=.034, cap=.56, cfr=.14, adjust=1.)
BOUNDS = dict(premium=(.045,.23),represent=(.25,.93),continue_rate=(.36,.91),
              edge=(.005,.08),defend=(.009,.055),cap=(.38,.60),cfr=(.04,.24))


def objective(rows):
    # Average the seats before measuring the downside across opponents.
    vals=[mean(x['result'] for x in rows if x['opponent']==opp) for opp in TRAIN]
    return mean(vals)-.16*pstdev(vals)-.20*max(.50-min(vals),0.)


def evolve(args):
    rng=Random(args.seed)
    archive={'default':DEFAULT}
    all_rows=[]
    def grade(pool,population,seeds):
        tasks=jobs(population,TRAIN,seeds,args.hands)
        if args.initial:
            tasks=[(label,dict(cfg,initial=True),*rest) for label,cfg,*rest in tasks]
        rows=list(pool.map(play,tasks))
        all_rows.extend(rows)
        order=sorted(((objective([r for r in rows if r['label']==k]),k)
                      for k in population),reverse=True)
        for score,name in order:
            print(seeds,name,round(score,6),population[name],flush=True)
        return order
    parents=[DEFAULT]
    with ProcessPoolExecutor(args.workers) as pool:
        for g in range(args.generations):
            group={f'g{g}_elite':parents[0]}
            for j in range(1,args.population):
                a,b=rng.choice(parents),rng.choice(parents)
                child=dict(a)
                for key,(lo,hi) in BOUNDS.items():
                    old=rng.choice([a[key],b[key]])
                    child[key]=round(min(hi,max(lo,old+rng.gauss(0,(hi-lo)*.26*(.83**g)))),4)
                group[f'g{g}_{j}']=child
            order=grade(pool,group,[rng.randint(1000000,9999999) for _ in range(args.blocks)])
            parents=[group[k] for score,k in order[:max(2,len(group)//3)]]
            if parents[0] not in archive.values():
                archive[order[0][1]]=parents[0]
        order=grade(pool,archive,[rng.randint(1000000,9999999) for _ in range(args.blocks+1)])
        winner=archive[order[0][1]]
    save(all_rows,args.out+'.csv')
    with open(args.out+'.json','w') as f:
        json.dump({'settings':vars(args),'finalists':archive,'ranking':order,'winner':winner},f,indent=2)
    print('Selected',winner)


if __name__=='__main__':
    p=ArgumentParser()
    for k,n in dict(seed=52837,workers=4,population=5,generations=2,blocks=1,hands=160).items():
        p.add_argument('--'+k,type=int,default=n)
    p.add_argument('--out',default='search')
    p.add_argument('--initial',action='store_true',help='Reproduce the search before adding the sizing adjustment.')
    opts=p.parse_args()
    if not 1<=opts.hands<=1000 or min(opts.workers,opts.blocks,opts.generations)<1 or opts.population<2:
        p.error('Use 1-1000 hands, at least two candidates and positive counts.')
    evolve(opts)

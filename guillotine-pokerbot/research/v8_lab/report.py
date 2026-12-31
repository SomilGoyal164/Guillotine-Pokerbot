"""Validate run completeness and summarize local match results."""
from pathlib import Path
from hashlib import sha256
from statistics import mean
import csv
import json

root = Path(__file__).resolve().parent


def read(name, count, length=1000):
    with (root/(name+'.csv')).open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==count
    keys=set()
    for r in rows:
        key=(r.get('label'),r['opponent'],r['seed'],r['seat'])
        assert key not in keys
        keys.add(key)
        assert int(r['hands'])==length
    for k,v,n,s in keys:
        assert (k,v,n,'a' if s=='b' else 'b') in keys
    return rows


def stats(rows, title):
    chips = [int(r['chips']) for r in rows]
    w = sum(v>0 for v in chips)
    l = sum(v<0 for v in chips)
    print(f'{title:28s} {len(rows):4}  {w:3}-{l:<3}  {sum(chips):+9,d}  {mean(float(r["result"]) for r in rows):.5f}')


if __name__=='__main__':
    search=read('search',364,240)
    from guillotine_v8 import PARAMETERS
    assert PARAMETERS==json.loads((root/'search.json').read_text())['winner']
    print(f'Tuning — {len(search)} short matches, {len(search)*240:,} hands')
    direct=read('engine',18)+read('engine_extra',12)
    digest=sha256((root/'guillotine_v8.py').read_bytes()).hexdigest()
    assert all(r['sha256']==digest and int(r['timeouts'])==int(r['illegal'])==0 for r in direct)
    assert len({(r['seed'],r['opponent'],r['seat']) for r in direct})==len(direct)
    print('Release SHA-256',digest)
    print('Longest engine time bank use in ms',max(int(r['time_ms']) for r in direct))
    print('Opponent / version            Runs  Wins-Loss  Chips       Mean result')
    for opp in ['v7','aggressive','frequent_sacrificer']:
        stats([r for r in direct if r['opponent']==opp],'Engine vs '+opp)
    print('Controlled comparison on three common seeds')
    group=read('comparisons',90)
    for key in ['v7','no_virtual','no_premium','no_board','v8']:
        candidates=[r for r in group if r['label']==key]
        stats(candidates,key)
        if key=='v8':
            print('Actions with a plan, preflop / premium postflop / board postflop',
                  *(sum(int(r[k]) for r in candidates) for k in ('premium_entries','premium_bets','board_bets')))
    print('Price response test and independent follow-up against first build')
    for filename in ['pricing','pricing_followup']:
        batch=read(filename,36)
        for key in ['previous','v8']:
            stats([r for r in batch if r['label']==key],filename+' '+key)
    print('Archived early build only, prior to price response adjustment')
    more=read('development/followup',36)
    old=read('development/comparisons',90)
    for key in ['v8','no_board','no_virtual']:
        stats([r for r in old+more if r['opponent']=='v7' and r['label']==key],key+' early vs V7')
    pool=read('development/heldout',40)
    for key in ['v7','v8']:
        stats([r for r in pool if r['label']==key],key+' early vs simple rivals')

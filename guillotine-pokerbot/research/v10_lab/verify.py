"""Use the actual single-file entry point, native clocks and engine logs."""
import csv
from concurrent.futures import ThreadPoolExecutor
from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
from math import exp
from engine.cli import play_one
from engine.validate import static_check,upload_check
from pkbot import tell

HERE = Path(__file__).resolve().parent
BOT = HERE/'guillotine_v10.py'
OPP = {name: HERE/(module+'.py') for name,module in [('v9','guillotine_v9'),('v7','guillotine_v7'),('v8','guillotine_v8'),('d1','d1'),('reraiser','holdout_re_raise'),('sac','guillotine_v6_robust_sac')]}
def trial(job):
    out,name,n,s,sha=job
    a,b=BOT,OPP[name]
    if s=='b':a,b=b,a
    assert sha256(BOT.read_bytes()).hexdigest()==sha
    result,path,_=play_one(str(a),str(b),1000,n,out/name,quiet=True)
    st=result.stats()
    for who in 'ab':
        assert result.outcome[who].category=='ok' and not result.output[who], (result.outcome,result.output[who][:500])
        assert not st['illegal'][who] and not st['timeouts'][who] and st['time_ms'][who]<30000
    log=tell.load(path)
    assert log.footer==st and len(log.hands)==st['hands']==1000
    assert log.header[s]==BOT.stem and log.header['seed']==n
    assert st['net']['a']==sum(h.net for h in log.hands)==-st['net']['b']
    assert sha256(BOT.read_bytes()).hexdigest()==sha
    chips=st['net'][s]
    return dict(opponent=name,seed=n,seat=s,hands=1000,chips=chips,
        result=1/(1+exp(-chips/7000)),time_ms=st['time_ms'][s],showdowns=st['showdowns'],
        illegal=st['illegal'][s],timeouts=st['timeouts'][s],sha256=sha)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--pool',default=','.join(OPP))
    p.add_argument('--seeds',default='3716285,7253891')
    p.add_argument('--folder',type=Path,default=Path('liveclock'))
    args=p.parse_args()
    data=BOT.read_bytes()
    assert not static_check(data) and not upload_check(data)
    sha=sha256(data).hexdigest()
    todo=[(args.folder,r,int(n),s,sha) for n in args.seeds.split(',') for r in args.pool.split(',') for s in 'ab']
    args.folder.mkdir(parents=True,exist_ok=True)
    with (args.folder/'engine.csv').open('w',newline='') as f, ThreadPoolExecutor(args.workers) as pool:
        for i,row in enumerate(pool.map(trial,todo)):
            print(*row.values(),flush=True)
            if not i:
                writer=csv.DictWriter(f,fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            f.flush()

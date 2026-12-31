"""Compare sequential observable check/raise predictions in D1 archive.
Run from engine-guillotine with deps:.:bots in PYTHONPATH. No hidden cards,
match outcomes, participant names, or source IDs used for model estimation.
Archive header identifies which seat is ours; report only aggregate metrics.
"""
from pathlib import Path
from zipfile import ZipFile
import gzip, math
from collections import defaultdict
from pkbot import tell
from arena_c_g7 import Profile

stats=defaultdict(lambda:[0,0,0.,0.,0.,0.])
total_matches=0
path=Path(__file__).resolve().parent/'ladder_inputs'/'pokerbots_v7_logs.zip'
with ZipFile(path) as z:
    for name in z.namelist():
        if not name.endswith('.tell.gz'):
            continue
        lines=gzip.decompress(z.read(name)).decode().splitlines()
        header=tell._header(iter(lines[:3]))
        ours=next(k for k in ('a','b') if header[k].strip().casefold()=='your player name')
        opp='b' if ours=='a' else 'a'
        p=Profile()
        total_matches+=1
        for line in lines[3:-1]:
            if not line or line.startswith('#'):
                continue
            h=tell.parse_hand(line)
            pending=[]
            for st,i in [(3,1),(4,2)]:
                if i>=len(h.segments):
                    continue
                seg=h.segments[i]
                if seg.kind!='bet':
                    continue
                previous=None
                raises=0
                for a in seg.actions:
                    if a.by==opp and raises==0 and a.action in ('raise','check') and previous in (None,'check'):
                        context=int(previous=='check')
                        y=int(a.action=='raise')
                        baseline=p.rate(('lead',st),.34,18)
                        model=p.position_lead(st,context,baseline)
                        for key in [(st,context),(st,'all'),('all','all')]:
                            n,pos,bl,ml,bb,mb=stats[key]
                            stats[key]=[n+1,pos+y,bl-math.log(baseline if y else 1-baseline),
                                         ml-math.log(model if y else 1-model),
                                         bb+(baseline-y)**2,mb+(model-y)**2]
                        pending.append((st,context,y))
                    if a.action=='raise':
                        raises+=1
                    previous=a.action
            # Predict all current-hand choices before learning that hand,
            # matching the actual candidate's on_hand_end update timing.
            for st,context,y in pending:
                p.observe(('lead',st),y)
                p.observe(('position_lead',st,context),y)

print("Matches",total_matches,"opportunities, raises, rate, logloss baseline/model, brier baseline/model")
for k,(n,y,ll0,ll1,b0,b1) in stats.items():
    print(k,n,y,round(y/n,4),round(ll0/n,6),round(ll1/n,6),
          round(b0/n,6),round(b1/n,6))

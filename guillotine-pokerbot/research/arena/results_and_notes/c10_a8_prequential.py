"""Previous-hands-only turn-fold frequency prediction in the D1 ladder logs.
Only betting histories and owner seat (header) used. No hidden card or
outcome information used. Run from engine-guillotine with deps:.:bots.
"""
from pkbot import tell
from zipfile import ZipFile
from pathlib import Path
import gzip
from collections import defaultdict
from arena_c10_a8 import Profile,turn_price_bucket
stats=defaultdict(lambda:[0,0,0.,0.])
path=Path(__file__).resolve().parent/'ladder_inputs'/'pokerbots_v7_logs.zip'
with ZipFile(path) as z:
    for fn in z.namelist():
        if not fn.endswith('.tell.gz'):continue
        lines=gzip.decompress(z.read(fn)).decode().splitlines()
        header=tell._header(iter(lines[:3]))
        me=next(k for k in ('a','b') if header[k].strip().casefold()=='your player name')
        opp='b' if me=='a' else 'a'
        p=Profile()
        for line in lines[3:-1]:
            if not line or line.startswith('#'):continue
            h=tell.parse_hand(line)
            if len(h.segments)<3 or h.segments[2].kind!='bet':continue
            # Both completed rounds contributed twice max matched wager.
            pot=sum(max([getattr(a,'to',0) or 0 for a in s.actions]+[20 if i==0 else 0])
                    for i,s in enumerate(h.segments[:2]))*2
            raises=0;price=None;pending=[]
            for a in h.segments[2].actions:
                if a.by==opp and raises:
                    y=int(a.action=='fold')
                    pooled=p.rate(('fold',4),.38)
                    if raises==1 and price is not None:
                        bucket=turn_price_bucket(price)
                        key=('turn_price',bucket)
                        pred=p.rate(key,pooled,18) if p.counts[key][1] else pooled
                        for j in (bucket,'all'):
                            q=stats[j]
                            q[0]+=1;q[1]+=y;q[2]+=(pooled-y)**2;q[3]+=(pred-y)**2
                        pending.append((key,y))
                    pending.append((('fold',4),y))
                if a.action=='raise':
                    if raises==0 and a.by==me:price=a.to/pot
                    raises+=1
            for key,y in pending:p.observe(key,y)
for k,(n,y,e0,e1) in stats.items():
    print(k,n,y,round(y/n,4),round(e0/n,6),round(e1/n,6))

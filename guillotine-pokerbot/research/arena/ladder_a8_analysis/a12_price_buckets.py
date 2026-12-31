from pkbot import tell
from zipfile import ZipFile
from collections import Counter
from pathlib import Path
import gzip
p=Path(__file__).resolve().parents[1]
cnt=Counter();costs=Counter();nets=Counter();faced=Counter()
with ZipFile(p/'ladder_inputs/pokerbots_v10_logs.zip') as z:
 for name in z.namelist():
  if not name.endswith('.tell.gz'):continue
  lines=gzip.decompress(z.read(name)).decode().splitlines();head=tell._header(iter(lines[:3]))
  seat=next(k for k in 'ab' if head[k].casefold().strip()=='your player name')
  opp='b' if seat=='a' else 'a';stack=head['stack']
  for line in lines[3:-1]:
   if not line or line.startswith('#'):continue
   h=tell.parse_hand(line);btn=h.button.lower();w={btn:head['sb'],'b' if btn=='a' else 'a':head['bb']}
   for a in h.segments[0].actions:
    if a.by==seat:
     owed=max(w[opp]-w[seat],0);price=w[opp]
     closed=price>=stack or owed>=stack-w[seat]
     b='closed' if closed else '1000+' if price>=1000 else '500-999' if price>=500 else '250-499' if price>=250 else '80-249' if price>=80 else '<80'
     faced[b]+=1
     if a.action=='fold':
      cnt[b]+=1;costs[b]+=owed;nets[b]+=h.net*(1 if seat=='a' else -1)
    if a.action=='raise':w[a.by]=a.to
    elif a.action=='call':w[a.by]=max(w.values())
print('bucket,actions,folds,incremental_call_cost,total_realized_net_of_folds')
for k in ('<80','80-249','250-499','500-999','1000+','closed'):
 print(k,faced[k],cnt[k],costs[k],nets[k],sep=',')

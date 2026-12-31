import gzip,csv,statistics as st
from collections import defaultdict,Counter
from zipfile import ZipFile
from pathlib import Path
from pkbot import tell
root=Path('../five_agent_arena')
ms={}
for tag,version in [('A12','v11'),('A13','v12')]:
 for r in csv.DictReader(open(root/f'ladder_analysis_{tag.lower()}/match_summary.csv')):
  ms[tag,r['match']]=(r['opp_id'],r['opp_version'],int(r['net']))
rows=[];counts=defaultdict(Counter);bygroup=defaultdict(Counter)
for tag,ver in [('A12','v11'),('A13','v12')]:
 z=ZipFile(root/f'ladder_inputs/pokerbots_{ver}_logs.zip')
 for fn in z.namelist():
  if not fn.endswith('.tell.gz'):continue
  l=gzip.decompress(z.read(fn)).decode().splitlines();hd=tell._header(iter(l[:3]))
  own=[a for a in 'ab' if hd[a].strip().casefold()=='your player name'][0];opp='a' if own=='b' else 'b';sgn=1 if own=='a' else -1
  group=ms[tag,hd['match']][:2]
  for line in l[3:-1]:
   if not line or line.startswith('#'):continue
   h=tell.parse_hand(line);w={h.button.lower():hd['sb'],('a' if h.button.lower()=='b' else 'b'):hd['bb']};seen=set()
   for a in h.segments[0].actions:
    if a.by==own and w[opp]>w[own]:
     price=w[opp];cost=price-w[own]; closed=(price>=hd['stack'] or cost>=hd['stack']-w[own])
     bucket='20-249' if price<250 else '250-499' if price<500 else '500-999' if price<1000 else '1000+'
     if a.action in ('fold','raise','call'):
      incr=sgn*h.net+w[own]
      # Report one decision per hand per band, plus all opportunities.
      for kind in ('all','first') if bucket not in seen else ('all',):
       k=(tag,bucket,kind);g=counts[k];g['n']+=1;g[a.action]+=1
       g[a.action+'_inc']+=incr;g[a.action+'_clip']+=max(-500,min(500,incr));g[a.action+'_cost']+=cost
       g['sb_n']+=h.button.lower()==own
       if a.action=='call':
        g['call_wininc']+=incr>0;g['call_lossinc']+=incr<0
       if kind=='first' and bucket=='500-999':
        gg=bygroup[tag,group];gg['n']+=1;gg[a.action]+=1;gg[a.action+'_inc']+=incr;gg[a.action+'_cost']+=cost
        rows.append((tag,hd['match'],group[0],group[1],h.hand,price,w[own],cost,a.action,incr,sgn*h.net))
      seen.add(bucket)
    if a.action in ('raise','call'):
     w[a.by]=a.to if a.to is not None else w['a' if a.by=='b' else 'b']
for k,g in sorted(counts.items()):
 print(k,dict(g),flush=True)
same=set(g for (t,g) in bygroup if t=='A12') & set(g for t,g in bygroup if t=='A13')
sameall=set(g[:2] for (t,m),g in ms.items() if t=='A12')&set(g[:2] for (t,m),g in ms.items() if t=='A13')
print('same version groups all',len(sameall),'both had >=500<1000',len(same))
for gr in sorted(sameall):
 print(gr,'A12',dict(bygroup['A12',gr]),'A13',dict(bygroup['A13',gr]),flush=True)
for tag in ('A12','A13'):
 s=Counter()
 for g in sameall:s.update(bygroup[tag,g])
 print('COMMON EXACT ALL',tag,dict(s),flush=True)
with open(root/'a13_500_999_decisions.csv','w') as f:
 w=csv.writer(f);w.writerow(['bot','match','opp_group','opp_version','hand','opp_wager','own_wager','cost','action','increment_vs_fold','net']);w.writerows(rows)

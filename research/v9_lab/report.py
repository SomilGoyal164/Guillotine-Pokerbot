"""Check paired runs, verify file identities and show opponent-level results."""
from pathlib import Path
import csv,statistics,hashlib
from collections import Counter,defaultdict
def read(file):
 with open(file+'.csv') as f:return list(csv.DictReader(f))
def tally(group):
 net=[int(x['chips']) for x in group]
 score=statistics.mean(float(x['result']) for x in group)
 wins=sum(c>0 for c in net)
 losses=sum(c<0 for c in net)
 return f'{wins:>3}W {losses:>2}L {sum(net):>+8,} chips {score:.4f} mean'
def slices(data,k):
 d=defaultdict(list)
 for r in data:d[r[k]].append(r)
 return d
def controlled(data):
 for label,group in slices(data,'label').items():
  print(f'{label:>14}',tally(group))
  def num(key):return sum(int(x[key]) for x in group)
  print('  limps',num('limps'),'faced raise',num('iso'),'fold',num('gave'),'reraise',num('trap'),'fold share',round(num('gave')/num('iso'),4))
 for opponent,group in slices(data,'opponent').items():
  print(opponent)
  for code,g in slices(group,'label').items():print(' ',code,tally(g))
 for k in ('chips','result'):
  by=defaultdict(float)
  for r in data:
   sign=1 if r['label']=='guillotine_v9' else -1
   by[r['seed'],r['opponent']]+=sign*float(r[k])/2
  print(' paired seed/opponent blocks where V9 improves',k,sum(x>0 for x in by.values()),'of',len(by),'mean change per match',round(statistics.mean(by.values()),5))
  for seed in sorted({r['seed'] for r in data}):
   print(' ',seed,'mean change',round(statistics.mean(x for (s,_),x in by.items() if s==seed),4))
if __name__=='__main__':
 release=hashlib.sha256(Path('guillotine_v9.py').read_bytes()).hexdigest()
 assert release=='fd7244e92366678c3f97d3444c816fa40528196995378d0dc462ed2ce61080af'
 print('Release',release)
 seeds=set()
 for file,count,hands in [('screenA',48,480),('screenB',32,480),('next',32,1000),('predict',32,1000),('confirm',48,1000),('outside',32,1000),('liveclock/engine',20,1000),('vsd1/engine',12,1000),('v78/engine',8,1000)]:
  data=read(file)
  assert len(data)==count and all(int(r['hands'])==hands for r in data)
  keys={(r.get('label'),r['opponent'],r['seed'],r['seat']) for r in data}
  assert len(keys)==len(data)
  assert all((l,o,s,'b' if p=='a' else 'a') in keys for l,o,s,p in keys)
  if file in ['confirm','outside']:
   assert all(('d1',o,s,p) in keys and ('guillotine_v9',o,s,p) in keys for l,o,s,p in keys)
  current={r['seed'] for r in data}
  if file not in ['screenB','predict']:assert current.isdisjoint(seeds)
  seeds.update(current)
  print(file,count*hands,'hands')
 print('Fresh paired tests')
 controlled(read('confirm')+read('outside'))
 print('Dealer clock, V9 only')
 direct=read('liveclock/engine')+read('vsd1/engine')+read('v78/engine')
 assert all(r['sha256']==release and r['illegal']==r['timeouts']=='0' and int(r['time_ms'])<30000 for r in direct)
 for k,g in slices(direct,'opponent').items():print(k,tally(g))
 print('Combined',tally(direct),'max ms',max(int(e['time_ms']) for e in direct))

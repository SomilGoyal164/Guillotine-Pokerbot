"""Verify the completed trial ledger, including both seats for every seed."""
from pathlib import Path
from hashlib import sha256
import csv,statistics
from math import exp
from collections import Counter,defaultdict
from pkbot import tell, rules

def load(file):
 with open(file+'.csv') as f: rows=list(csv.DictReader(f))
 for r in rows:
  assert abs(float(r['result'])-1/(1+exp(-int(r['chips'])/7000)))<1e-8
 return rows
def tally(group):
 chip=[int(r['chips']) for r in group]
 return (sum(x>0 for x in chip),sum(x<0 for x in chip),sum(chip),round(statistics.mean(float(r['result']) for r in group),5))
def matches(r):return r['opponent'],r['seed'],r['seat']
def show(file,count):
 data=load(file)
 assert len(data)==count
 if file in ['compare','stress']:
  extra=load('tighter' if file=='compare' else 'focused')
  assert len(extra)==count//(4 if file=='compare' else 2)
  data+=extra
 groups=defaultdict(list)
 for r in data:
  assert r['hands']=='600'
  groups[r['label']].append(r)
 base={matches(r):int(r['chips']) for r in groups['guillotine_v9']}
 print(file,'W L chips mean_score')
 for label,g in groups.items():
  assert len(g)==len(base) and {matches(r) for r in g}==set(base)
  assert all((o,s,'a' if t=='b' else 'b') in base for o,s,t in base)
  print(label,*tally(g))
  diff=Counter()
  for r in g:diff[r['opponent']]+=int(r['chips'])-base[matches(r)]
  print('  change vs V9 by rival',dict(diff))
def check(folder='direct',bot='guillotine_v10'):
 digest=sha256(Path(bot+'.py').read_bytes()).hexdigest()
 print(bot,digest)
 rows=load(folder+'/engine')
 print('Full-clock matches',len(rows),tally(rows))
 count=0
 files=list(Path(folder).glob('*/*.tell'))
 assert len(rows)==len(files)>0
 for path in files:
  match=tell.load(path)
  seat=next(k for k in 'ab' if match.header[k]==bot)
  row=next(r for r in rows if r['seat']==seat and int(r['seed'])==match.header['seed'] and r['opponent']==path.parent.name)
  assert row['sha256']==digest and int(row['time_ms'])<30000
  assert int(row['chips'])==match.footer['net'][seat] and len(match.hands)==1000
  assert row['illegal']==row['timeouts']=='0'
  for h in match.hands:
   hand=rules.new_hand(rules.Game(),rules.button_for(h.hand),rules.shuffled_deck(match.header['seed'],h.hand))
   assert all(tuple(h.holes[w])==hand.holes[w] for w in 'ab')
   for seg in h.segments:
    if seg.kind=='guillotine':
     assert not any(seg.forced.values())
     hand=rules.apply_guillotine(hand,{w:rules.Action('keep') if getattr(seg,w)=='k' else rules.Action('sacrifice',card=getattr(seg,w)) for w in 'ab'})
    else:
     for a in seg.actions:
      assert hand.to_act==a.by and not a.forced
      hand=rules.apply_bet(hand,rules.Action(a.action,to=a.to))
   assert hand.phase=='over' and hand.net['a']==h.net and list(hand.dealt_board)==h.board
   count+=1
 print('Hands independently replayed',count)
if __name__=='__main__':
 show('compare',64)
 show('stress',8)
 check()
 if Path('strictrun/engine.csv').exists():check('strictrun','strict')

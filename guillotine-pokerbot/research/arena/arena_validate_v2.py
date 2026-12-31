import csv, statistics as st, random, sys
from collections import defaultdict
path,base,*candidates=sys.argv[1:]
rows=list(csv.DictReader(open(path)))
d=defaultdict(list);errors=defaultdict(int);times=defaultdict(list)
for r in rows:
 for seat,other,sign in [('a','b',1),('b','a',-1)]:
  score=float(r['score_a']) if sign==1 else 1-float(r['score_a'])
  name,opp=r[seat],r[other]
  d[name,opp,int(r['seed'])].append(score)
  errors[name]+=int(r[f'illegal_{seat}'])+int(r[f'timeouts_{seat}'])+(r[f'outcome_{seat}']!='ok')
  times[name].append(int(r[f'time_{seat}_ms'])/1000)
for c in candidates:
 delta=[];peropp=defaultdict(list);bases=[];scores=[]
 for (name,opp,seed),v in d.items():
  if name!=c or len(v)!=2:continue
  ref=d.get((base,opp,seed))
  if ref is None or len(ref)!=2:continue
  x=st.mean(v)-st.mean(ref);peropp[opp].append(x);delta.append(x);bases.extend(ref);scores.extend(v)
 if not delta:continue
 rng=random.Random(4281);boot=sorted(st.mean(rng.choices(delta,k=len(delta))) for _ in range(10000))
 lo,hi=boot[250],boot[9749]
 print(f'{c}: {len(delta)} paired blocks; candidate = {st.mean(scores):.4f}; {base} = {st.mean(bases):.4f}; mean delta {st.mean(delta):+.4f}; descriptive 95% bootstrap [{lo:+.4f},{hi:+.4f}]; {sum(x>0 for x in delta)}/{len(delta)} blocks improved; errors {errors[c]}; max clock {max(times[c]):.2f}s; by opponent '+', '.join(f'{o}: {st.mean(v):+.4f}' for o,v in sorted(peropp.items())))

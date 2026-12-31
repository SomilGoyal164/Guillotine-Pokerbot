"""Matched validation excluding blocks containing any failed bot or opponent match."""
import csv,statistics as st,random,sys
from collections import defaultdict,Counter
path,base,*cand=sys.argv[1:];r=list(csv.DictReader(open(path)))
d=defaultdict(list);fail=Counter()
for x in r:
 err=sum(int(x[k]) for k in ('illegal_a','illegal_b','timeouts_a','timeouts_b'))+(x['outcome_a']!='ok')+(x['outcome_b']!='ok')
 for seat,other in [('a','b'),('b','a')]:
  n,o=x[seat],x[other];score=float(x['score_a']) if seat=='a' else 1-float(x['score_a'])
  key=(n,o,int(x['seed']))
  d[key].append(score);fail[key]+=err
for c in cand:
 dif=[];scores=[];bases=[];exclude=[];byopp=defaultdict(list)
 for (n,o,s),v in d.items():
  if n!=c or len(v)!=2:continue
  ref=d.get((base,o,s))
  if ref is None or len(ref)!=2:continue
  if fail[(c,o,s)] or fail[(base,o,s)]:
   exclude.append((o,s));continue
  delta=st.mean(v)-st.mean(ref);scores+=v;bases+=ref;dif.append(delta);byopp[o].append(delta)
 if not dif:print(f'{c}: no clean matched blocks; excluded {exclude}');continue
 rng=random.Random(71062);boot=sorted(st.mean(rng.choices(dif,k=len(dif))) for _ in range(10000))
 print(f'{c}: {len(dif)} clean paired blocks, candidate {st.mean(scores):.4f}, baseline {base} {st.mean(bases):.4f}, delta {st.mean(dif):+.4f}, descriptive 95% [{boot[250]:+.4f},{boot[9749]:+.4f}], improved {sum(x>0 for x in dif)}/{len(dif)}; excluded {exclude}; by opponent '+', '.join(f'{o}: {st.mean(v):+.4f}' for o,v in sorted(byopp.items())))

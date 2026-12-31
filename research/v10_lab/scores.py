import csv,sys
from statistics import mean,median
from collections import defaultdict
def groups(a,k):
 d=defaultdict(list)
 for r in a:d[r[k]].append(r)
 return d
def info(a):
 n=lambda k:sum(int(r[k]) for r in a)
 return f"{len(a):>2} {sum(int(r['chips'])>0 for r in a):>2} {n('chips'):>8} {mean(float(r['result']) for r in a):.4f} {n('gave'):>3}/{n('iso'):<3} {n('trap'):>3} {n('stack_net'):>7}"
for file in sys.argv[1:]:
 a=list(csv.DictReader(open(file)))
 print(file,len(a))
 for label,y in groups(a,'label').items():
  print(label,info(y),'  '+' '.join(k+' '+str(sum(int(x['chips']) for x in z)) for k,z in groups(y,'opponent').items()))

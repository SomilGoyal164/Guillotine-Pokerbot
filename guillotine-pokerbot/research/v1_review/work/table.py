import numpy as np
r='23456789TJQKA'
a=sum(np.loadtxt(f'work/m{i}').reshape(169,169,2) for i in range(1,5))
print(a[:,:,1].sum()/4)
s,n=a[:,:,0],a[:,:,1];p=s.sum(1)/n.sum(1)
order=(-p).argsort()
w=n.sum(0)/n.sum()
print(p.reshape(13,13).round(3))
def name(i):
 x,y=divmod(i,13)
 return r[max(x,y)]+r[min(x,y)]+('' if x==y else ('s' if x<y else 'o'))
q=np.zeros(169);q[order]=np.cumsum(w[order])-w[order]/2
widths=[.02,.05,.1,.15,.25,.4,.6,.8,1]
with open('work/eq.txt','w') as f:
 print('WIDTHS = '+str(tuple(widths)),file=f)
 print('# (percentile from strongest, showdown equity versus the top fraction of starts). Units of 0.001.',file=f)
 print('PREFLOP = (',file=f)
 for i in range(169):
  row=[round(q[i]*1000)]
  for x in widths:
   frac=np.clip((x-q+w/2)/w,0,1)
   equity=s[i]@frac/(n[i]@frac)
   row.append(round(equity*1000))
  print('    '+str(tuple(row))+',  # '+name(i),file=f)
 print(')',file=f)
for i in order[:40]:print(name(i),round(p[i],3),round(q[i],3))

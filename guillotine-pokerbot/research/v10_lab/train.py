"""CFR+ in six river abstractions. Each player has an independent uniform
private percentile. First player checks to showdown or bets a fixed size.
Second player folds or calls. Payoffs are in units of the pot before betting.
The table is a prior, not a full Guillotine equilibrium.
"""
import numpy as np
from pathlib import Path
N=48
sizes=(.33,.5,.75,1.,1.5,2.)
# Payoff to first player, relative to splitting the dead pot.
rank=np.arange(N)
check=.5*np.sign(rank[:,None]-rank[None,:])
def strategy(r):
 t=r.sum(axis=-1)
 return np.divide(r[...,1],t,out=np.full_like(t,.5),where=t>0)
def update(regrets,p,d):
 regrets[...,0]-=p*d
 regrets[...,1]+=(1-p)*d
 np.maximum(regrets,0,out=regrets)
def train(b):
 call=check*(1+2*b)
 br=np.zeros((N,2));cr=br.copy()
 avg=np.zeros(N);defense=avg.copy()
 for it in range(1,6001):
  a,c=strategy(br),strategy(cr)
  gain=(.5+(call-.5)*c-check).mean(axis=1)
  defend=((.5-call)*a[:,None]).mean(axis=0)
  update(br,a,gain);update(cr,c,defend)
  avg+=a*it;defense+=c*it
 avg/=6000*6001/2;defense/=6000*6001/2
 # gap between both best responses to average policies
 hi=np.maximum(check.mean(1),(.5+(call-.5)*defense).mean(1)).mean()
 lo=((1-avg[:,None])*check).mean()+np.minimum(.5*avg.mean(),(avg[:,None]*call).mean(0)).mean()
 print(b,'gap',hi-lo,'bet',avg.mean(),'call',defense.mean())
 assert hi-lo < .003
 return tuple(float(x) for x in defense.round(5))
if __name__=='__main__':
 data=tuple(train(b) for b in sizes)
 Path('table.inc').write_text('BET_GRID = '+repr(sizes)+'\nCALL_CFR = '+repr(data)+'\n')

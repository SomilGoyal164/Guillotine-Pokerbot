import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax
A,B=[np.load(x+'.npz') for x in ('baseline7','ladder8')]
def learn(data):
 X,y=data['X'],data['y'];idx=np.arange(len(y))
 def obj(w):
  pred=softmax(X@w,axis=1)
  loss=-np.log(pred[idx,y]).sum()+2*w@w
  pred[idx,y]-=1
  return loss,np.einsum('ij,ijk->k',pred,X)+4*w
 return minimize(obj,np.zeros(X.shape[2]),jac=True,method='L-BFGS-B').x.round(6)
def check(data,coef):
 X,y,o,raw=(data[k] for k in ('X','y','out','orig'))
 idx=np.arange(len(y)); prior=raw/raw.sum(axis=1,keepdims=True)
 new=softmax(X@coef,axis=1)
 actual=o[idx,y]
 for n,q in [('original',prior),('fitted',new),('blend70',.3*prior+.7*new)]:
  eq=np.sum(q*o,axis=1)
  print(n,len(q), 'logloss', -np.log(q[idx,y]).mean(), 'equity MSE', np.mean((eq-actual)**2),'bias',np.mean(eq-actual))
  print('bands',[(int(m.sum()),round(eq[m].mean(),3),round(actual[m].mean(),3)) for lo,hi in [(0,.3),(.3,.65),(.65,.85),(.85,1.01)] for m in [(eq>=lo)&(eq<hi)]])
w=learn(A);check(B,w);print(w)
w2=learn(B);check(A,w2)
w3=learn({k:np.concatenate([A[k],B[k]]) for k in ('X','y')})
print(w3)
open('params.inc','w').write('CARD_MODEL = '+str(tuple(w3.tolist()))+'\n')

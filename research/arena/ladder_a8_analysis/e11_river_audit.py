import collections,gzip,math,csv
from zipfile import ZipFile
from pkbot import tell
from eval7 import Card,evaluate
C=collections.Counter
total=collections.defaultdict(C);matches=[]
def add(d,k,delta=0.):
 d[k+'_n']+=1;d[k+'_delta']+=delta
def sshare(h,seat,opp):
 g=h.guillotine
 if not g:return None
 a=list(h.holes[seat]);b=list(h.holes[opp])
 if '??' in a+b:return None
 if not g.cut:
  if getattr(g,seat)!='k':a.remove(getattr(g,seat))
  if getattr(g,opp)!='k':b.remove(getattr(g,opp))
 score=lambda z:evaluate([Card(c) for c in h.final_board+z])
 x,y=score(a),score(b)
 return 1. if x>y else 0. if x<y else .5
for ver,name in [('v10','A8'),('v7','D1')]:
 with ZipFile(f'../five_agent_arena/ladder_inputs/pokerbots_{ver}_logs.zip') as z:
  for fn in z.namelist():
   if not fn.endswith('.tell.gz'):continue
   ls=gzip.decompress(z.read(fn)).decode().splitlines()
   head=tell._header(iter(ls[:3]));footer=tell.parse_fields(ls[-1][3:])
   seat='a' if head['a'].strip().casefold()=='your player name' else 'b';opp='b' if seat=='a' else 'a'
   sign=1 if seat=='a' else -1;final=footer['net'][seat]
   col=C()
   for line in ls[3:-1]:
    if not line or line.startswith('#'):continue
    h=tell.parse_hand(line);net=h.net*sign
    btn=h.button.lower();w={btn:head['sb'],('b' if btn=='a' else 'a'):head['bb']};inv=w.copy()
    if net<=-5000: col['lost_5000']+=1
    if net>=5000:col['won_5000']+=1
    sh=sshare(h,seat,opp)
    terminal=None;allin_first=None
    offer=h.guillotine and not h.guillotine.cut and getattr(h.guillotine,opp)!='k'
    context='exposed' if offer else 'unexposed'
    for idx,seg in enumerate(h.segments):
     if seg.kind!='bet':continue
     street=0 if idx==0 else 3 if idx==1 else 4 if idx==2 else 5
     if idx:w={'a':0,'b':0}
     prev=None;raises=0
     for ac in seg.actions:
      m=ac.by;o='a' if m=='b' else 'b';cost=max(0,w[o]-w[m]);pot=sum(inv.values())
      if m==seat and cost:
       frac=cost/max(1,pot-cost)
       if street==4 and frac>=1.08 and ac.action=='call':add(col,'turn_over_call',net+inv[seat])
       if street==5:
        closed=inv[opp]==head['stack'] or inv[seat]+cost>=head['stack']
        bucket='allin' if closed else 'small' if frac<.55 else 'medium' if frac<1.2 else 'overbet' if frac<=2 else 'giant'
        role='first' if w[seat]==0 else 'counter'
        oldinv=inv[seat]
        if ac.action=='call':
         delta=net+oldinv
         add(col,'river_call',delta);add(col,'river_call_'+bucket,delta);add(col,'river_call_'+role,delta)
         if delta<0:col['river_call_bad_'+bucket+'_n']+=1;col['river_call_bad_'+bucket+'_delta']+=delta
        elif ac.action=='fold':
         add(col,'river_fold_'+bucket,0)
         if sh is not None:
          calldelta=sh*(pot+cost)-cost
          if calldelta>0:add(col,'river_fold_positive_'+bucket,calldelta)
          add(col,'river_fold_oracle_'+bucket,calldelta)
        elif ac.action=='raise' and sh is not None:
         # Immediate call closes river, so this is exact retrospective delta.
         callnet=sh*(pot+cost)-(oldinv+cost)
         delta=net-callnet
         rr=(ac.to-w[opp])/(pot+cost)
         lab='river_raise_'+role+'_'+context
         add(col,lab,delta)
         if role=='first' and .95<=rr<=2.15:
          add(col,'river_1p55_raise_'+context,delta)
          if sh==0:
           add(col,'river_1p55_loser_raise_'+context,delta)
           if net>0:col['river_1p55_loser_raise_success']+=1
           else:col['river_1p55_loser_raise_failure']+=1
      if street==5 and m==seat and not cost and ac.action=='raise' and prev and prev.by==opp and prev.action=='check' and sh is not None:
       delta=net-(sh*pot-inv[seat])
       size=ac.to/pot;bucket='small' if .23<=size<=.62 else 'other'
       add(col,'checked_to_value_'+context+'_'+bucket,delta)
       if sh==0:add(col,'checked_to_loser_'+context+'_'+bucket,delta)
      if ac.action=='raise':
       inv[m]+=ac.to-w[m];w[m]=ac.to;raises+=1
      elif ac.action=='call':
       inv[m]+=cost;w[m]+=cost
      if allin_first is None and inv['a']==inv['b']==head['stack']:allin_first=street
      if ac.action=='fold':terminal=(street,'ours' if m==seat else 'theirs')
      prev=ac
    if terminal is None:terminal=('showdown','allin_'+str(allin_first) if allin_first is not None else 'ordinary')
    add(col,'terminal_'+str(terminal[0])+'_'+terminal[1],net)
   group='all';total[(name,group)].update(col)
   if final< -15000:total[(name,'deep')].update(col)
   else:total[(name,'other')].update(col)
   matches.append((name,final,col))
for k,d in total.items():
 print('\n',k,'nmatch',sum(n==k[0] and (k[1]=='all' or (net<-15000)==(k[1]=='deep')) for n,net,c in matches))
 keys=['lost_5000','won_5000']+[s for s in sorted(d) if s.endswith('_n') and ('terminal_' in s or 'river_call' in s or 'river_1p55' in s or 'checked_to_value' in s or 'river_raise' in s or 'turn_over_call' in s or 'river_fold_oracle' in s)]
 print('; '.join(f'{s[:-2] if s.endswith("_n") else s}:{d[s]},{d.get(s[:-2]+"_delta",0):+.0f}' for s in keys))
for name,net,d in sorted(matches,key=lambda x:x[1]):
 if name=='A8' and net<-15000:
  print('A8 deep',net,'5000 loss/win',d['lost_5000'],d['won_5000'],'term',{k:round(v) for k,v in d.items() if 'terminal_' in k and k.endswith('_delta')},'turn over call delta',d['turn_over_call_delta'],'river call delta',d['river_call_delta'],'river raises facing delta',sum(v for k,v in d.items() if k.startswith('river_raise_') and k.endswith('_delta')),'1p55 loser raise delta',sum(v for k,v in d.items() if k.startswith('river_1p55_loser_raise_') and k.endswith('_delta')))

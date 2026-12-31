import collections,gzip,math
from zipfile import ZipFile
from pkbot import tell
from eval7 import Card,evaluate
C=collections.Counter
def share(h,seat,opp):
 g=h.guillotine
 if not g:return None
 a=list(h.holes[seat]);b=list(h.holes[opp])
 if '??' in a+b:return None
 if not g.cut:
  if getattr(g,seat)!='k':a.remove(getattr(g,seat))
  if getattr(g,opp)!='k':b.remove(getattr(g,opp))
 sc=lambda x:evaluate([Card(c) for c in h.final_board+x])
 x,y=sc(a),sc(b);return 1. if x>y else 0. if x<y else .5
tot=collections.defaultdict(C)
match_deltas={}
for ver,name in [('v10','A8'),('v7','D1')]:
 with ZipFile(f'../five_agent_arena/ladder_inputs/pokerbots_{ver}_logs.zip') as z:
  for fn in z.namelist():
   if not fn.endswith('.tell.gz'):continue
   ls=gzip.decompress(z.read(fn)).decode().splitlines();head=tell._header(iter(ls[:3]))
   seat='a' if head['a'].strip().casefold()=='your player name' else 'b';opp='b' if seat=='a' else 'a'
   total=hits=0.;permatch=C();byrole=collections.defaultdict(lambda:[0.,0.])
   for line in ls[3:-1]:
    if not line or line.startswith('#'):continue
    h=tell.parse_hand(line)
    if not h.guillotine or len(h.segments)<5 or h.segments[-1].kind!='bet':continue
    seg=h.segments[-1];btn=h.button.lower()
    base=0
    for j,pr in enumerate(h.segments[:-1]):
     if pr.kind!='bet':continue
     target=head['bb'] if j==0 else 0
     for a in pr.actions:
      if a.action=='raise':target=a.to
     base+=2*target
    w={s:0 for s in ('a','b')};inv={s:base/2 for s in ('a','b')}
    has_raise=False;obs=None;sh=None
    for a in seg.actions:
     m=a.by;o=seat if m==opp else opp;cost=max(0,w[o]-w[m]);pot=sum(inv.values())
     if not has_raise and m==opp and a.action in ('raise','check'):
      obs=a.to/base if a.action=='raise' else 0.
     if m==seat and cost:
      frac=cost/(pot-cost)
      closed=inv[opp]==head['stack'] or inv[seat]+cost>=head['stack']
      if 1.2<=frac<=2 and not closed:
       if sh is None:sh=share(h,seat,opp)
       if sh is not None:
        d=sh*(pot+cost)-cost
        r=(hits+1.2)/(total+12.)
        role='first' if w[seat]==0 else 'counter'
        group='high' if r>=.16 else 'medium' if r>=.09 else 'low'
        exp='exposed' if not h.guillotine.cut and getattr(h.guillotine,opp)!='k' else 'ownoff' if not h.guillotine.cut and getattr(h.guillotine,seat)!='k' else 'cut'
        size='1.20-1.50' if frac<1.5 else '1.50-1.75' if frac<1.75 else '1.75-2.0'
        keys=[(name,role),(name,role,group),(name,role,exp),(name,role,size),
              (name,role,group,exp)]
        for k in keys:
         c=tot[k];c[a.action]+=1;c[a.action+'_oracle']+=d
         if a.action=='fold':c['fold_pos']+=d>0
        if role=='first' and a.action=='fold':
         permatch['fold']+=1;permatch['delta']+=d
         if exp=='cut' and total>=12 and hits>=3 and r>=.09:
          key=(name,'eligible')
          tot[key]['fold']+=1;tot[key]['delta']+=d;tot[key]['positive']+=d>0
          if cost<=.55*(head['stack']-inv[seat]):
           tot[(name,'eligible_55')]['fold']+=1;tot[(name,'eligible_55')]['delta']+=d;tot[(name,'eligible_55')]['positive']+=d>0
     if a.action=='raise':
      inv[m]+=a.to-w[m];w[m]=a.to;has_raise=True
     elif a.action=='call':
      inv[m]+=cost;w[m]+=cost
    if obs is not None:
     total=.992*total+1;hits=.992*hits+int(1.2<=obs<=2)
   match_deltas[name,fn]=dict(permatch)
for k,c in sorted(tot.items()):
 print(k,dict(c))
for name in ('A8','D1'):
 vals=[v for k,v in match_deltas.items() if k[0]==name and v.get('fold',0)]
 print(name,'matches with folds',len(vals),'positive/negative',sum(v['delta']>0 for v in vals),sum(v['delta']<0 for v in vals),'top3 delta',sorted([v['delta'] for v in vals],reverse=True)[:3])

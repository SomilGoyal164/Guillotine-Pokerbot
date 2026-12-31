import gzip,collections,math
from pathlib import Path
from zipfile import ZipFile
from pkbot import tell
from eval7 import Card,evaluate
tot=collections.defaultdict(collections.Counter)
with ZipFile('../five_agent_arena/ladder_inputs/pokerbots_v7_logs.zip') as z:
 for fn in z.namelist():
  if not fn.endswith('.tell.gz'):continue
  lines=gzip.decompress(z.read(fn)).decode().splitlines()
  head=tell._header(iter(lines[:3]))
  me='a' if head['a'].strip().casefold()=='your player name' else 'b'
  op='b' if me=='a' else 'a';sgn=1 if me=='a' else -1
  bk=0
  for line in lines[3:-1]:
   if not line or line.startswith('#'):continue
   h=tell.parse_hand(line);net=h.net*sgn
   g=h.guillotine
   if not g or len(h.segments)<5:
    bk+=net;continue
   seg=h.segments[-1]
   if seg.kind!='bet' or len(seg.actions)<2 or seg.actions[0].by!=op or seg.actions[0].action!='check' or seg.actions[1].by!=me:
    bk+=net;continue
   if h.button.lower()!=me:raise AssertionError
   invest={s:0 for s in ('a','b')}
   for earlier in h.segments[:-1]:
    if earlier.kind!='bet':continue
    w={s:0 for s in ('a','b')}
    if earlier==h.segments[0]:
     w[me]=head['sb'];w[op]=head['bb']
    for a in earlier.actions:
     if a.action=='raise':w[a.by]=a.to
     if a.action=='call':w[a.by]=max(w.values())
    for s in invest:invest[s]+=w[s]
   assert invest[me]==invest[op]
   pot=sum(invest.values())
   hand=[list(h.holes[s]) for s in (me,op)]
   share=None
   if '??' not in hand[0]+hand[1]:
    if not g.cut:
     for i,s in enumerate((me,op)):
      drop=getattr(g,s)
      if drop!='k':hand[i].remove(drop)
    score=lambda x:evaluate([Card(c) for c in h.final_board+x])
    x,y=map(score,hand);share=1 if x>y else .5 if x==y else 0
   a=seg.actions[1]
   if a.action=='check':
    keys=['check']
   elif a.action=='raise':
    r=a.to/pot
    keys=['bet','bet_'+('small' if .23<=r<=.62 else 'other')]
   else:raise AssertionError
   for key0 in keys:
    for key in (key0,key0+'_opp_exposed') if not g.cut and getattr(g,op)!='k' else (key0,):
     c=tot[key];c['n']+=1
     if share is not None:
      c['known']+=1;c['share']+=share;c['ties']+=share==.5
      delta=net-(share*pot-invest[me])
      c['delta']+=delta
      c['pot_delta']+=delta/pot
     if a.action=='raise':
      assert len(seg.actions)>=3
      c[seg.actions[2].action]+=1
   bk+=net
print(dict(tot))

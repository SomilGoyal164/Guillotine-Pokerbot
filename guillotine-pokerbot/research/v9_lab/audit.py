from report import *
from pkbot import rules as r,tell
def offer(x):return r.Action('keep') if x=='k' else r.Action('sacrifice',card=x)
total=0; counts=defaultdict(Counter)
for folder in ['liveclock','vsd1','v78']:
 results=read(folder+'/engine')
 logs=list(Path(folder).glob('*/*.tell'))
 assert len(results)==len(logs)
 for path in logs:
  m=tell.load(path)
  s=next(k for k in 'ab' if m.header[k]=='guillotine_v9')
  key=path.parent.name
  row=next(e for e in results if e['opponent']==key and int(e['seed'])==m.header['seed'] and e['seat']==s)
  assert m.footer['net'][s]==int(row['chips']) and len(m.hands)==1000
  for h in m.hands:
   hand=r.new_hand(r.Game(),r.button_for(h.hand),r.shuffled_deck(m.header['seed'],h.hand))
   assert all(tuple(h.holes[w])==hand.holes[w] for w in 'ab')
   for seg in h.segments:
    if seg.kind=='guillotine':
     assert not any(seg.forced.values())
     hand=r.apply_guillotine(hand,{w:offer(getattr(seg,w)) for w in 'ab'})
    else:
     for a in seg.actions:
      assert hand.to_act==a.by and not a.forced
      hand=r.apply_bet(hand,r.Action(a.action,to=a.to))
   assert hand.phase=='over' and hand.net['a']==h.net and list(hand.dealt_board)==h.board
   acts=h.segments[0].actions
   if len(acts)>=3 and acts[0].by==s and acts[0].action=='call' and acts[1].action=='raise':
    tag='80' if acts[1].to==80 else 'other'
    counts[tag][acts[2].action]+=1
   total+=1
print('Verified hands',total)
assert total==40000
for tag,c in counts.items():print('After limp and raise to',tag,'chips',dict(c))

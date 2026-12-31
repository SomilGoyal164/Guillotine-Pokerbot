"""Exact public-engine replay of user-supplied hand 4; no live decisions."""
from pkbot import tell,rules
from pkbot.states import PokerState
from engine.view import view,result
from random import Random
from copy import deepcopy
import arena_b13_cap500_sacguard as A

def explain(r):
 hc,hf,hs=r.hero; b=k=g=mass=offer=0.
 for x,y,w,prob,drop_x,oc,of,sx,sy in r.rows:
  base=A.share(hc,oc)
  b+=w*base;k+=w*prob*(drop_x*A.share(hf,sy)+(1-drop_x)*A.share(hf,sx)-base)
  g+=w*(1-prob)*(A.share(hs,of)-base);mass+=w;offer+=w*prob
 return dict(rows=len(r.rows),hero=r.hero,base=b/mass,keep=(b+k)/mass,offer=(b+g)/mass,gain=(g-k)/mass,opponent_offer=offer/mass)

m=tell.load('../five_agent_arena/ladder_inputs/team (1).tell.gz')
game=rules.Game(hands=m.header['hands'],stack=m.header['stack'],sb=m.header['sb'],bb=m.header['bb'])
bank=30000;score=0;p=A.Profile();p_initial=deepcopy(p)
states=[]
for h in m.hands[:4]:
 cards=h.holes['a']+h.holes['b']+h.board
 hand=rules.new_hand(game,h.button.lower(),tuple(cards+[x for x in rules.DECK if x not in cards]))
 river=A.River();original=None
 for seg in h.segments:
  if seg.kind=='guillotine':
   assert hand.phase=='guillotine'
   s=PokerState(view(hand,'a',h.hand,score,bank));original=list(s.board)
   print(f"hand {h.hand} pre-guillotine policy",p.policies,'public offer count',p.counts['offer'])
   choice=river.decide(s,p,Random(13),1.,float('inf'))
   print('choice',choice,'actual',seg.a,'info',s,'estimates',explain(river))
   if h.hand==4:
    for name,prof in [('cold',A.Profile()),('learned',p),('learned action but prior policy',deepcopy(p))]:
     if name.endswith('prior policy'):prof.policies=p_initial.policies.copy()
     rr=A.River();a=rr.decide(s,prof,Random(13),1.,float('inf'));print(name,a,explain(rr))
    states.append((s,deepcopy(p)))
   choices={x:rules.Action('keep') if getattr(seg,x)=='k' else rules.Action('sacrifice',card=getattr(seg,x)) for x in ('a','b')}
   hand=rules.apply_guillotine(hand,choices,seg.forced)
  else:
   for a in seg.actions:
    assert hand.to_act==a.by
    hand=rules.apply_bet(hand,rules.Action(a.action,to=a.to))
    if hand.street<5:original=list(hand.board)
 assert hand.phase=='over' and hand.net['a']==h.net
 final=PokerState(view(hand,'a',h.hand,score+h.net,bank,False),result(hand,'a'))
 pair=list(final.opp_revealed_cards)+([final.opp_sacrificed_card]if final.opp_sacrificed_card else [])
 if len(pair)==2:
  pred=river.predictions.get(tuple(sorted(pair,key=A.INDEX.get)))
  print('showdown revealed',pair,'available policy likelihood',pred)
 else:print('no showdown; no hidden pair passed to profile')
 p.update(final,river.predictions,original)
 print('after hand',h.hand,'policy',p.policies,'counts offer',p.counts['offer'])
 score+=h.net;bank-=h.time_ms['a']

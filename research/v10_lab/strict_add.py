import unittest,random,math
from strict_check import as_action,state,deal,b,reach,offered,offer,KEEP,rules,monotonic
from itertools import combinations
from collections import Counter
def study(mod,attack):
 p=mod.Profile()
 for i in range(100):
  p.observe('isolate', (i%10)<attack)
 rng=random.Random(178042)
 t=Counter()
 for x,y in combinations(mod.DECK,2):
  h=rules.new_hand(rules.Game(),'a',deal(x+' '+y))
  opening=as_action(mod.preflop(state(h),p,rng))
  assert rules.is_legal(h,'a',opening)
  if opening.kind=='call':
   t['limp']+=1
   t['top']+=int(mod.start(x,y)[0]<100)
   h=rules.apply_bet(h,opening)
   h=rules.apply_bet(h,rules.Action('raise',to=80))
   response=as_action(mod.preflop(state(h),p,rng))
   assert rules.is_legal(h,'a',response)
   t[response.kind]+=1
 return t
class New(unittest.TestCase):
 def test_avoid_automatic_limp_fold(self):
  t=study(b,9)
  self.assertGreater(t['top'],0)
  self.assertLess(t['fold'],.57*t['limp'])
  self.assertGreater(t['raise'],0)
 def test_card_model(self):
  for n in range(1,51):
   h=reach(rules.shuffled_deck(918529,n))
   bot=b.River();p=b.Profile()
   bot.decide(state(h),p,random.Random(4821),1,monotonic()+10)
   for c in h.holes['b']:
    bot.result=None
    final=state(offered(h,KEEP,offer(c)))
    candidates=list(b.possible(bot.rows,c))
    self.assertEqual(len(set(e[0] for e in candidates)),44)
    self.assertNotIn(c,[e[0] for e in candidates])
    values=list(b.remaining_features(final.board,c,candidates,.28))
    self.assertTrue(all(len(row)==len(b.CARD_MODEL) for row in values))
    eq,*_=bot.outcome(final)
    self.assertTrue(math.isfinite(eq) and 0<=eq<=1)
 def test_hidden_card(self):
  def equity(text):
   h=reach(deal(text))
   bot=b.River()
   bot.decide(state(h),b.Profile(),random.Random(3),1,monotonic()+10)
   return bot.outcome(state(offered(h,KEEP,offer('Td'))))
  self.assertEqual(equity('Ac 7c 8s Td 7d 8d 3s 6s 4h'),equity('Ac 7c 2s Td 7d 8d 3s 6s 4h'))
 def test_offer_record(self):
  h=reach(deal('Ac 7c 8s Td 7d 8d 3s 6s 4h'))
  h=offered(h,KEEP,offer('Td'))
  for k,val in [('check',None),('raise',40),('fold',None)]:h=rules.apply_bet(h,rules.Action(k,to=val))
  p=b.Profile();p.update(state(h),{})
  self.assertEqual(p.counts['saved_fold'],[1.,1.])
if __name__=='__main__':
 import d1,guillotine_v8 as v8
 for mod in [d1,b]:
  for x in (3,6,9):
   t=study(mod,x);print(mod.__name__,x,t,round(t['fold']/max(1,t['limp']),4))

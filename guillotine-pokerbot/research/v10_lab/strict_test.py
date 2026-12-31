from strict_check import b,deal,state,offered,KEEP,reach,rules,as_action
from random import Random
from unittest import TestCase

def move(h,a,to=None):
 return rules.apply_bet(h,rules.Action(a,to=to))
def spot():
 return move(offered(reach(deal('Ah Kd 3s 2c 7h 8h 9s Td Qc')),KEEP,KEEP),'raise',60)

class V10(TestCase):
 def test_buckets(self):
  for i,x in enumerate(b.BET_GRID):
   for k,v in enumerate(b.CALL_CFR[i]):
    self.assertEqual(b.river_mix((k+.5)/48,x),v)
    self.assertTrue(0<=v<=1)
  a,c=b.river_mix(.6,1.),b.river_mix(.6,1.5)
  self.assertAlmostEqual(b.river_mix(.6,1.2),a*6/11+c*5/11)
 def test_folds_are_unlabelled(self):
  p=b.Profile()
  h=move(spot(),'fold')
  for _ in range(12):p.update(state(h),{})
  self.assertGreater(p.counts['seen_size',b.signature(1.5)][0],10)
  self.assertEqual(p.counts['show_size',b.signature(1.5)][1],0)
  self.assertNotEqual(b.signature(1.5),b.signature(1.48))
  p.update(state(move(spot(),'call')),{})
  self.assertEqual(p.counts['show_size',b.signature(1.5)][1],1)
 def test_exploit(self):
  p=b.Profile();q=b.Profile()
  for k in range(14):
   for profile in (p,q):
    profile.observe(('lead',5), True)
    profile.observe(('seen_size',b.signature(1.5)),True)
    profile.observe(('show_size',b.signature(1.5)),profile is p)
  self.assertGreater(b.response_shift(p,.53,1.5,False),b.response_shift(q,.53,1.5,False))
  self.assertEqual(b.response_shift(p,.53,5.,False),0)
  self.assertEqual(b.response_shift(p,.53,1.,False),b.response_shift(q,.53,1.,False))
  self.assertEqual(b.MyBot().profile.counts['lead',5][1],0)
 def test_trap(self):
  p=b.Profile()
  h=rules.new_hand(rules.Game(),'a',deal('9h Jd 7c 6s'))
  h=move(h,'call')
  end=move(move(move(h,'raise',80),'raise',240),'fold')
  for _ in range(12):p.update(state(end,'b'),{})
  self.assertGreater(p.rate('backraise',.08,6),.5)
  self.assertEqual(p.counts['bb_three'][1],0)
 def test_live(self):
  from guillotine_v9 import betting as old,Profile
  s=state(spot());p=b.Profile()
  for _ in range(15):p.update(state(move(spot(),'call')),{})
  diff=0
  for j in range(20,90):
   a=as_action(b.betting(s,p,Random(11),j/100))
   self.assertTrue(rules.is_legal(spot(),'a',a))
   oldshift=b.USE_CFR,b.USE_READS
   try:
    b.USE_CFR=b.USE_READS=False
    z=as_action(b.betting(s,p,Random(11),j/100))
   finally:b.USE_CFR,b.USE_READS=oldshift
   diff+=a.kind!=z.kind
  self.assertGreater(diff,0)
 def test_one_showdown_cannot_change_strategy(self):
  p=b.Profile()
  before=b.response_shift(p,.56,1.5,False)
  p.update(state(move(spot(),'call')),{})
  self.assertEqual(b.response_shift(p,.56,1.5,False),before)

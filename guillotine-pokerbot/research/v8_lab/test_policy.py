"""Local V7 regression checks using the actual engine for state transitions."""
from test_legacy import (b, rules as r, state, GameInfo, Random, deal, reach, as_action,
                     offer, KEEP, offered)
from collections import Counter
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import unittest


def act(h, kind, target=None):
    return r.apply_bet(h, r.Action(kind, to=target))

def pre():
    return r.new_hand(r.Game(), 'a', deal('Ah Kh Tc 9d 7h 5h 2h 8d Qs'))

def flop():
    return act(act(pre(),'raise',52),'call')

def turn():
    return act(act(flop(),'raise',52),'call')

class V7Tests(TestCase):
    def test_groups(self):
        rng = Random(510)
        for h in [flop(),turn()]:
            s=state(h)
            unseen=[x for x in b.DECK if x not in s.my_hand+s.board]
            n=len(unseen)
            boards,pairs=b.future_groups(unseen,5-len(h.board),n*2,6,rng)
            self.assertEqual(Counter(q[0] for q in boards),Counter({x:2 for x in unseen}))
            for i,pair in enumerate(pairs):
                cards=list(pair)+s.my_hand+s.board+boards[i//6]
                self.assertEqual(len(set(cards)),9)
                self.assertIn(pair,b.PERCENTILE)
    def test_turn_lookahead(self):
        h=act(turn(),'raise',104)
        s=state(h)
        p=b.Profile()
        d=b.Draws(s)
        eq=b.runout_equity(s,p,Random(77),1.,d)
        self.assertEqual(len(d.future_profile),46)
        self.assertAlmostEqual(eq,sum(v*w for v,w in d.future_profile)/sum(w for v,w in d.future_profile))
        self.assertTrue(0<=d.strong_finish<=1)
        v=b.turn_adjustment(s,p,d,eq)
        self.assertTrue(0<abs(v)<=.045)
        s.opp_chips=0
        self.assertEqual(b.turn_adjustment(s,p,d,eq),0)
        s.opp_chips=300
        s.cost_to_call=0
        self.assertEqual(b.turn_adjustment(s,p,d,eq),0)
    def test_draw_simulation(self):
        rng=Random(7)
        for i in range(1,36):
            h=r.new_hand(r.Game(),'a',r.shuffled_deck(689230,i))
            h=act(act(h,'raise',44),'call')
            for j in range(2):
                s=state(h,'b');d=b.Draws(s)
                value=b.runout_equity(s,b.Profile(),rng,rng.choice([.06,.3,1.,2.2]),d)
                self.assertTrue(0<=value<=1 and 0<=d.strong_finish<=1)
                h=act(act(h,'check'),'check')
    def test_robust_offer_rules(self):
        f=b.offer_probability
        self.assertEqual(f(0.,0.,[],1.,True,False,0),0.)
        self.assertEqual(f(-.012,0.,[],1.,True,False,0),0.)
        self.assertEqual(f(-.012,0.,[],1.,True,True,0),1.)
        self.assertEqual(f(-.08,-.01,[],1.,True,False,0),1.)
        self.assertEqual(f(.12,.14,[],1.,False,False,0),1.)
        self.assertEqual(f(-.08,-.12,[],1.,True,False,0),0.)
        self.assertEqual(f(-.1,-.06,[(-.3,0.),(0.,-.3)],1.,True,False,0),.5)
    def test_defensive_block(self):
        # Same board as V4 vs V6-U hand 4. Opponent offers Qh in this replay.
        h=reach(deal('5c Th 6s Qh 4h 4c 5d 2h 6d'),True)
        self.assertLess(offered(h,KEEP,offer('Qh')).net['a'],0)
        self.assertGreater(offered(h,offer('Th'),offer('Qh')).net['a'],0)
        for yes in (False,True):
            p=b.Profile()
            p.policies=[.005]*7;p.policies[int(yes)]=.97
            for _ in range(100):p.observe('offer',yes)
            rr=b.River()
            picked=as_action(rr.decide(state(h),p,Random(9),1.,float('inf')))
            self.assertEqual(rr.hero[0],rr.hero[1])
            self.assertEqual(picked,offer('Th') if yes else KEEP)
    def test_neutral_keep(self):
        h=reach(deal('5h 6h Js Jc 2h 3h 4h Qs As'))
        rr=b.River()
        self.assertEqual(rr.decide(state(h),b.Profile(),Random(7),1.,float('inf')),b.ActionKeep())
        self.assertEqual(rr.hero[0],rr.hero[1])
    def test_price_on_early_all_in(self):
        for h in [pre(),flop(),turn()]:
            actor=h.to_act
            h=act(h,'raise',h.wager[actor]+h.behind(actor))
            s=state(h,h.to_act)
            price=[b.price_to_call(s,GameInfo(lead,10,999)) for lead in [-20000,0,20000]]
            self.assertLess(price[0],price[1])
            self.assertLess(price[1],price[2])
            with patch.object(b,'price_to_call',wraps=b.price_to_call) as observed:
                for k in range(8):
                    m=b.MyBot();m.rng.seed(k)
                    picked=as_action(m.get_move(GameInfo(4000,20,770),s))
                    self.assertTrue(r.is_legal(h,h.to_act,picked))
                self.assertEqual(observed.call_count,8)
    def test_huge_shown_only(self):
        p=b.Profile()
        h=act(pre(),'raise',5000)
        for i in range(12):
            p.update(state(act(h,'fold'),'b'),{})
        self.assertEqual(sum(p.big_starts['pool']),0)
        for row in b.PREFLOP:
            for width in [.02,.10,.2,.56,1.]:
                self.assertEqual(b.huge_equity(row,width,p,1,5000),b.pre_equity(row,width))
        end=offered(act(h,'call'),offer('Kh'),KEEP)
        for i in range(20):p.update(state(end,'b'),{})
        self.assertGreater(p.big_starts[True,False][0],10)
        self.assertEqual(p.big_starts[True,False][1:], [0.,0.])
        for row in b.PREFLOP:
            self.assertTrue(0<=b.huge_equity(row,.2,p,1,5000)<=1)
    def test_shift(self):
        p=b.Profile()
        for x in [False]*90+[True]*14:
            p.observe('open',x)
        self.assertGreater(p.rate('open',.4),(p.counts['open'][0]+4.8)/(p.counts['open'][1]+12)+.20)
    def test_four_bet_learning(self):
        p=b.Profile()
        h=act(act(act(pre(),'raise',52),'raise',169),'raise',369)
        p.update(state(act(h,'fold')),{})
        self.assertEqual(p.counts['fold_to_four'],[1.,1.])
        h=act(act(act(pre(),'call'),'raise',80),'fold')
        p.update(state(h,'b'),{})
        self.assertEqual(p.counts['limp_fold'],[1.,1.])
    def test_pressure_adapts(self):
        s=SimpleNamespace(pot=210,street_cards=5,is_bb=False,my_chips=4895)
        profiles=[]
        for x in (False,True):
            p=b.Profile()
            for i in range(24):
                p.observe(('first_bet',5,True),True)
                p.observe(('pressure',5),x)
            profiles.append(p)
        for i,p in enumerate(profiles):
            total=sum(b.pressure_bet(s,p,Random(j),.12,None,.22,.69)[1]>1.35 for j in range(100))
            self.assertTrue(total>=70 if i else total==0)
    def test_no_bluff_shoves(self):
        p=b.Profile()
        for i in range(50):
            p.observe(('fold',5),True)
            p.observe(('pressure',5),True)
        for bet in [50,250,530,920,1450,1950,2250]:
            h=r.new_hand(r.Game(),'a',deal('2h 7c As Kh 3c 8s Js 4d Qh'))
            h=act(act(h,'raise',bet),'call')
            for i in range(4):h=act(h,'check')
            h=act(offered(h,KEEP,KEEP),'check')
            s=state(h)
            for i in range(100):
                picked=as_action(b.betting(s,p,Random(i),.03))
                self.assertTrue(r.is_legal(h,'a',picked))
                if picked.kind=='raise':self.assertLess(picked.to,s.my_chips)
    def test_mono_flop(self):
        s=state(act(flop(),'check'),'a')
        p=b.Profile();rng=Random(1)
        d=b.Draws(s);d.strong_finish=.8
        actions=[b.betting(s,p,rng,.86,draws=d) for _ in range(500)]
        v=[a.amount/s.pot for a in actions if isinstance(a,b.ActionRaise)]
        self.assertGreater(len(v),445)
        self.assertLess(sum(v)/len(v),.6)
        h=act(act(flop(),'check'),'raise',147)
        s=state(h,'b')
        self.assertIsInstance(b.betting(s,p,Random(1),.15),b.ActionFold)
        s=state(flop(),'b')
        self.assertTrue(all(not isinstance(b.betting(s,p,Random(i),.10),b.ActionFold) for i in range(50)))

if __name__=='__main__':
    unittest.main(verbosity=2)

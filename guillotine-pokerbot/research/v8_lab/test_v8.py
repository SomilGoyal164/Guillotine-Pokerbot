"""V8 changes. Run with python -m unittest discover -v."""
import unittest
from unittest.mock import patch
from random import Random
from itertools import combinations
from pathlib import Path
from collections import Counter
from engine.validate import static_check, upload_check
from pkbot import rules as r, GameInfo, ActionFold, ActionRaise, ActionCall, ActionCheck
from test_legacy import state, deal, offered, offer, KEEP, as_action, reach
import guillotine_v8 as b
from river_cfr import train

INFO = GameInfo(0,30,1)
CARDS = '2c 4d As Ks 7s 8h 9c Kd 3h'


def step(h,kind,n=None):
    return r.apply_bet(h,r.Action(kind,to=n))


def betting_flop(cards=CARDS):
    h = r.new_hand(r.Game(),'a',deal(cards))
    return step(step(step(h,'raise',52),'call'),'check')


def folds(p):
    for i in range(55):
        for st in (3,4,5):
            p.observe(('first_bet',st,True),i%5>0)
            p.observe(('fold',st),i%5>0)
        p.observe('postfold',i%5>0)


class Plans(unittest.TestCase):
    def test_straight_candidates(self):
        s = state(betting_flop())
        pairs = b.represented_pairs(s)
        wanted = {'56','6T','TJ'}
        self.assertEqual(len(pairs),48)
        self.assertEqual({a[0]+c[0] for (a,c),_ in pairs},wanted)
        self.assertTrue(all(score>>24==4 for pair,score in pairs))
        for i in range(50):
            pair=b.choose_representation(s,Random(i))
            self.assertIn(''.join(c[0] for c in pair),wanted)
            self.assertFalse(set(pair)&set(s.board))

    def test_flush_and_full_house(self):
        for cards,want in [('2c 4d As Ks 7h 8h Jh Kd 3h',5),('2c 4d As Ks 7s 7h 9c Kd 3h',6)]:
            s=state(betting_flop(cards))
            self.assertTrue(any(score>>24==want for _,score in b.represented_pairs(s)))
        s=state(betting_flop('2c 4d As Ks 2s 8h Qc Kd 3h'))
        self.assertIsNone(b.choose_representation(s,Random(5)))

    def test_context_rejects_six_five_after_four_bet(self):
        s=state(betting_flop())
        pair=('5c','6s')
        self.assertGreater(b.line_weight(s,pair,4),0.)
        s.history.extend([dict(action='raise',street_cards=0,by='opp'),
                          dict(action='raise',street_cards=0,by='me')])
        self.assertEqual(b.line_weight(s,pair,4),0.)

    def test_preflop_represent_and_refuse_shove(self):
        h=r.new_hand(r.Game(),'a',deal(CARDS))
        count=0
        for i in range(100):
            m=b.MyBot()
            m.rng.seed(i)
            m.plan_rng.seed(i+900)
            choice=m.get_move(INFO,state(h))
            if m.plan.last!='entry':
                continue
            count+=1
            self.assertEqual(choice,ActionRaise(52))
            self.assertIn(m.plan.pair[0][0],('A','K'))
            self.assertEqual(m.plan.pair[0][0],m.plan.pair[1][0])
            facing=step(step(h,'raise',choice.amount),'raise',5000)
            self.assertEqual(m.get_move(INFO,state(facing)),ActionFold())
        self.assertGreater(count,0)

    def test_real_equity_controls_facing_bet_and_offer(self):
        h=step(step(betting_flop(),'check'),'raise',800)
        for h0 in [h,reach(deal(CARDS)),reach(deal(CARDS),True)]:
            a,c=b.MyBot(),b.MyBot()
            for m in (a,c):
                m.rng.seed(50)
            a.plan.kind='premium'
            a.plan.pair=('Ad','Ah')
            self.assertEqual(a.get_move(INFO,state(h0)),c.get_move(INFO,state(h0)))

    def test_keep_or_retire(self):
        p=b.BluffPlan(Random(23))
        p.pair=('Ts','Jh')
        p.kind='board'
        p.category=4
        self.assertTrue(p.valid(state(betting_flop())))
        self.assertTrue(p.valid(state(offered(reach(deal(CARDS)),KEEP,KEEP))))
        low=reach(deal('2c 4d As Ks 7s 8h 9c 5d 3h'))
        self.assertFalse(p.valid(state(offered(low,KEEP,KEEP))))
        self.assertFalse(p.valid(state(offered(low,offer('2c'),KEEP))))
        exposed=reach(deal('2c 4d Ts Ks 7s 8h 9c 5d 3h'))
        self.assertFalse(p.valid(state(offered(exposed,KEEP,offer('Ts')))))
        same=reach(deal('2c 4d As Ks 7s 8h 9c Ts 3h'))
        self.assertFalse(p.valid(state(offered(same,KEEP,KEEP))))

    def test_real_distribution_and_guardrails(self):
        s=state(betting_flop())
        p=b.Profile()
        folds(p)
        d=b.Draws(s)
        d.strong_finish=.02
        count=0
        with patch.object(b,'value_size',wraps=b.value_size) as sizes:
            for n in range(50):
                plan=b.BluffPlan(Random(n))
                out=plan.propose(s,p,.13,d,.75,False)
                if out:
                    self.assertEqual(plan.last,'board')
                    self.assertLess(out.amount,min(s.my_chips,s.opp_chips))
                    self.assertTrue(r.is_legal(betting_flop(),'a',as_action(out)))
                    count+=1
            self.assertGreaterEqual(sizes.call_count,count)
        self.assertGreater(count,0)
        self.assertEqual(s.my_hand,['2c','4d'])
        self.assertEqual(s.view['my_cards'],s.my_hand)
        p=b.Profile()
        for _ in range(70):
            p.observe('postfold',False)
            p.observe('aggression',False)
        self.assertTrue(p.station())
        for n in range(20):
            self.assertEqual(b.betting(s,p,Random(n),.14,draws=d,plan=b.BluffPlan(Random(n))),ActionCheck())

    def test_no_ghost_carryover(self):
        m=b.MyBot()
        m.plan.pair=('As','Ac')
        m.profile.observe('postfold',True)
        m.on_hand_start(INFO,None)
        self.assertIsNone(m.plan.pair)
        self.assertEqual(m.profile.counts['postfold'],[1.,1.])
        self.assertIsNot(m.plan.rng,m.rng)

    def test_turn_over_read(self):
        p=b.Profile()
        h=step(step(betting_flop(),'check'),'raise',150)
        s=state(h)
        self.assertEqual(p.turn_discount(s,1.44,False,False),0.)
        done=state(step(h,'fold'))
        for i in range(40):
            p.update(done,{},s.board)
        self.assertGreater(p.turn_discount(s,1.44,False,False),0.)
        self.assertEqual(p.turn_discount(s,1.44,True,False),0.)
        self.assertEqual(p.turn_discount(s,.90,False,False),0.)
        self.assertEqual(p.counts['turn_air',False],[0.,0.])

    def test_dynamic_sacrifice(self):
        p=b.Profile()
        self.assertLessEqual(p.offer_weight(20,.87),.29)
        self.assertAlmostEqual(p.offer_weight(92,.25),.29)
        self.assertGreater(p.offer_weight(93,.70),.29)
        self.assertLessEqual(p.offer_weight(100,.96),.60)

    def test_river_evidence(self):
        h=step(offered(reach(deal(CARDS)),KEEP,KEEP),'raise',30)
        s=state(h)
        p=b.Profile()
        key=b.river_line(s,False,.75)
        self.assertEqual(p.river_shift(s,.75,False,.6),0.)
        for _ in range(25):
            p.observe(('weak_line',key),True)
            p.observe(('missed',key),True)
        self.assertTrue(0<p.river_shift(s,.75,False,.6)<=.065)
        self.assertEqual(p.river_shift(s,2.,False,.6),0.)
        self.assertEqual(p.river_shift(s,.75,True,.6),0.)

    def test_extra_simulations(self):
        h=step(step(betting_flop(),'check'),'raise',300)
        s=state(h)
        def simulate(s,p,rng,budget,d):
            d.future_profile=[(.46,1.)]*46
            d.strong_finish=.4
            return .46
        for t,calls in [(29.,2),(9.,1),(6.,0),(.1,0)]:
            m=b.MyBot()
            with patch.object(b,'runout_equity',side_effect=simulate) as fn:
                action=m.get_move(GameInfo(0,t,100),s)
                self.assertEqual(fn.call_count,calls)
                self.assertTrue(r.is_legal(h,'a',as_action(action)))

    def test_abstract_cfr(self):
        for i,amount in enumerate((.69,1.65)):
            bets,gap=train(amount)
            self.assertLess(gap,.0001)
            self.assertEqual(bets,b.RIVER_CFR[i])

    def test_file_constraints(self):
        data=Path(b.__file__).read_bytes()
        self.assertIsNone(static_check(data))
        self.assertIsNone(upload_check(data))

if __name__=='__main__':
    unittest.main()

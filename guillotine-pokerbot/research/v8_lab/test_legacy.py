"""Run from the engine-guillotine root as described in README.md."""
from itertools import combinations
from math import exp
from random import Random
import unittest
from time import monotonic

import guillotine_v8 as b
from engine.view import view, result
from pkbot import GameInfo, PokerState, rules
from pkbot.runner import encode

KEEP = rules.Action("keep")
def offer(card):
    return rules.Action("sacrifice", card=card)

def deal(text):
    first = text.split()
    return tuple(first + [c for c in rules.DECK if c not in first])

def reach(deck, all_in=False):
    hand = rules.new_hand(rules.Game(), 'a', deck)
    if all_in:
        hand = rules.apply_bet(hand, rules.Action("raise", to=5000))
    while hand.phase == 'bet':
        action = "call" if rules.cost_to_call(hand,hand.to_act) else "check"
        hand = rules.apply_bet(hand, rules.Action(action))
    return hand

def state(h, seat="a"):
    return PokerState(view(h,seat,1,0,30000,asking=h.phase!="over"),
                      result(h,seat) if h.phase=="over" else None)

def offered(h, a, c):
    return rules.apply_guillotine(h, {'a':a, 'b':c})

def as_action(obj):
    d = encode(obj)
    return rules.Action(d.pop("action"), **d)

def six_scores(h, player):
    board = [b.CARD[c] for c in h.board]
    cut = [b.CARD[c] for c in h.board if c!=h.doomed]
    pair = [b.CARD[c] for c in h.holes[player]]
    saved, discard = b.better_single(h.holes[player],board)
    return (b.evaluate(cut+pair), b.evaluate(board+pair), saved, discard)

class TestV2(unittest.TestCase):
    def test_all_nine(self):
        # Independent oracle: the supplied rules engine resolves the hand
        # with pkbot.hands.score. The bot uses eval7 and its own payoffs.
        for i in range(1,501):
            h = reach(rules.shuffled_deck(3519,i),True)
            self.assertEqual(h.phase,"guillotine")
            mc,mf,ms,md = six_scores(h,"a")
            oc,of,os,od = six_scores(h,"b")
            truth = {}
            for a in [KEEP]+list(map(offer,h.holes['a'])):
                for c in [KEEP]+list(map(offer,h.holes['b'])):
                    end = offered(h,a,c)
                    self.assertEqual(end.phase,"over")
                    true = truth[a,c] = .5 + end.net["a"]/10000
                    if a.kind == c.kind:
                        estimate = b.share(mc,oc)
                    elif a.kind == "sacrifice":
                        saved = b.evaluate([b.CARD[x] for x in h.board+h.holes["a"] if x!=a.card])
                        estimate = b.share(saved,of)
                    else:
                        saved = b.evaluate([b.CARD[x] for x in h.board+h.holes["b"] if x!=c.card])
                        estimate = b.share(mf,saved)
                    self.assertEqual(estimate,true)
            for prob in [0., .24, .5, .97, 1.]:
                k,g = b.compare_choices(mc,mf,ms,oc,of,os,prob)
                self.assertAlmostEqual(k, (1-prob)*truth[KEEP,KEEP] + prob*truth[KEEP,offer(od)])
                self.assertAlmostEqual(g, (1-prob)*truth[offer(md),KEEP] + prob*truth[offer(md),offer(od)])

    def test_example_full_range(self):
        h = reach(deal("Qs Jc Tc Th Qd 8s 8c 4h 3d"))
        s = state(h)
        p = b.Profile()
        r = b.River()
        pick = r.decide(s,p,Random(29),1,monotonic()+10)
        self.assertEqual(pick, b.ActionSacrifice("Jc"))
        self.assertTrue(r.full)
        possible = [c for c in b.DECK if c not in s.my_hand+s.board]
        self.assertEqual(set(r.predictions),set(combinations(possible,2)))
        self.assertEqual(len(r.rows),990)
        for a,c in [(KEEP,KEEP),(offer('Jc'),KEEP),(KEEP,offer('Tc')),(offer('Jc'),offer('Tc'))]:
            r.result = None
            post = state(offered(h,a,c))
            eq, best, dead = r.outcome(post)
            self.assertTrue(0 <= eq <= 1)
            self.assertFalse(best and dead)
            # Only 44 original opponent pairs could have exposed Tc.
            if post.opp_sacrificed_card:
                self.assertEqual(sum('Tc' in pair for pair in r.predictions),44)

    def test_cancellation_hidden_but_learned(self):
        h = reach(deal("Qs Jc Tc Th Qd 8s 8c 4h 3d"),True)
        final = state(offered(h,offer("Jc"),offer("Tc")))
        self.assertEqual(final.cut_card,"Qd")
        self.assertIsNone(final.opp_sacrificed_card)
        self.assertNotIn("card",next(e for e in final.history
                                    if e["by"]=="opp" and e["action"]=="sacrifice"))
        m = b.MyBot()
        m.on_hand_end(None,final)
        self.assertEqual(m.profile.counts["offer"],[1.,1.])
        m.on_hand_start(None,None)
        self.assertEqual(m.profile.counts["offer"],[1.,1.])
        self.assertEqual(b.MyBot().profile.counts["offer"],[0.,0.])

    def test_exposed_card_reconstructs_opponent(self):
        h = reach(deal("Qs Jc Tc Th Qd 8s 8c 4h 3d"),True)
        m = b.MyBot()
        m.river.decide(state(h),m.profile,Random(4),1,monotonic()+10)
        before = m.profile.policies[:]
        m.on_hand_end(None,state(offered(h,KEEP,offer("Th"))))
        self.assertGreater(m.profile.policies[1],before[1])

    def test_tie_doomed_and_split(self):
        h = reach(deal("Qs Jc Tc Th Kh 9h 5c 2h Ks"))
        self.assertEqual(h.doomed,"Kh")
        self.assertIn("Ks",offered(h,KEEP,KEEP).board)
        h = reach(deal("2d 3h 4c 5s Ah Kh Qh Jh Th"))
        self.assertEqual(h.doomed,"Ah")
        r = b.River()
        r.decide(state(h),b.Profile(),Random(28),1,monotonic()+10)
        s = state(offered(h,KEEP,offer("4c")))
        self.assertEqual(r.outcome(s),(.5, True, True))
        self.assertEqual(b.betting(s,b.Profile(),Random(40),*r.outcome(s)),b.ActionCheck())

    def test_pays_big_requires_large_calls(self):
        p = b.Profile()
        for _ in range(48):
            p.observe("aggression",False)
            p.observe("postfold",False)
            p.observe(("fold",5),False)
        self.assertTrue(p.station())
        self.assertFalse(p.pays_big())
        for _ in range(12):
            p.observe("big_pay",True)
            p.observe("deep_pay",True)
        self.assertTrue(p.pays_big())
        for _ in range(7): p.observe("deep_pay",False)
        self.assertFalse(p.pays_big())

    def test_opening_table(self):
        self.assertEqual(len(b.PREFLOP),169)
        self.assertEqual(len(b.PERCENTILE),1326)
        self.assertGreater(b.start("As","Ad")[-1],b.start("7s","2c")[-1])
        avg = 0
        for a,c in combinations(b.DECK,2):
            x = b.start(a,c)
            self.assertEqual(x,b.start(c,a))
            self.assertTrue(all(0 <= n <= 1000 for n in x))
            avg += b.pre_equity(x,1)
        self.assertAlmostEqual(avg/1326,.5,places=3)

    def test_fallback_and_limits(self):
        for bank in (.1,6.,30.):
            m = b.MyBot()
            m.rng.seed(97)
            for i in range(1,24):
                h = reach(rules.shuffled_deck(769,i))
                info = GameInfo(0,bank,i)
                m.on_hand_start(info,None)
                a = as_action(m.get_move(info,state(h)))
                self.assertTrue(rules.is_legal(h,"a",a))
                c = offer(h.holes['b'][0]) if i%2 else KEEP
                h = offered(h,a,c)
                h = rules.apply_bet(h,rules.Action("raise",to=4980 if i%3 else 20))
                a = as_action(m.get_move(info,state(h)))
                self.assertTrue(rules.is_legal(h,"a",a))

    def test_legal_random_walks(self):
        rng = Random(71)
        m = b.MyBot()
        m.rng.seed(1); m.plan_rng.seed(441)
        for i in range(1,91):
            seat = 'a' if rng.random()<.5 else 'b'
            info = GameInfo(0,rng.choice([30.,7.,.1]),i)
            h = rules.new_hand(rules.Game(),rules.button_for(i),rules.shuffled_deck(123,i))
            m.on_hand_start(info,state(h,seat))
            while h.phase!='over':
                if h.phase=='guillotine':
                    act = as_action(m.get_move(info,state(h,seat)))
                    self.assertTrue(rules.is_legal(h,seat,act))
                    other = rules.other(seat)
                    h=rules.apply_guillotine(h,{seat:act,other:rng.choice([KEEP,offer(h.holes[other][0])])})
                elif h.to_act==seat:
                    act=as_action(m.get_move(info,state(h,seat)))
                    self.assertTrue(rules.is_legal(h,seat,act))
                    h=rules.apply_bet(h,act)
                else:
                    kind=rng.choice(rules.legal_actions(h,h.to_act))
                    amount=None
                    if kind=='raise':
                        low, high=rules.raise_bounds(h,h.to_act)
                        amount=rng.choice([low, high, rng.randint(low,high)])
                    h=rules.apply_bet(h,rules.Action(kind,to=amount))
            m.on_hand_end(info,state(h,seat))

class TestStrategy(unittest.TestCase):
    @staticmethod
    def river_with_bet(bet, text="6h As Jc 7c 2c 3c 8h Jh 6c"):
        h=rules.new_hand(rules.Game(),'a',deal(text))
        h=rules.apply_bet(h,rules.Action('raise',to=52))
        h=rules.apply_bet(h,rules.Action('call'))
        for _ in range(4):
            h=rules.apply_bet(h,rules.Action('check'))
        h=offered(h,KEEP,KEEP)
        return rules.apply_bet(h,rules.Action("raise",to=bet))

    def test_overbet_price_and_opponent(self):
        s=state(self.river_with_bet(4948))
        self.assertEqual((s.pot,s.cost_to_call),(5052,4948))
        self.assertFalse(s.opp_revealed_cards)
        # A pair on a three-club board faces a shove into 104 chips.
        p=b.Profile()
        self.assertIsInstance(b.betting(s,p,Random(2),.79),b.ActionFold)
        self.assertIsInstance(b.betting(s,p,Random(2),1.,True),b.ActionCall)
        self.assertIsInstance(b.betting(s,p,Random(2),.5,True,True),b.ActionCall)
        for _ in range(70):
            for key in ("over","giant","weak","weak_over"):
                p.observe((key,"lead"),True)
            p.observe(("lead",5),True)
            p.observe("aggression",True)
        self.assertIsInstance(b.betting(s,p,Random(2),.79),b.ActionCall)

    def test_adjacent_and_extreme_sizes(self):
        p=b.Profile()
        for q in (.2,.5,.8,.95):
            estimates=[b.facing_river(p,q,x,1000,False)
                       for x in (.5,1,1.5,2,2.1,2.5,4,9,40)]
            self.assertTrue(0 < min(estimates) < max(estimates) < 1)
            self.assertEqual(estimates,sorted(estimates,reverse=True))
            self.assertLess(estimates[-1],estimates[-2])
            self.assertLess(b.facing_river(p,q,1,1250,True),
                            b.facing_river(p,q,1,1250,False))
        h=self.river_with_bet(20)
        self.assertIsInstance(b.betting(state(h),p,Random(2),.65),b.ActionCall)

    def test_hidden_hands_never_labelled_weak(self):
        p=b.Profile()
        h=self.river_with_bet(260)
        folded=state(rules.apply_bet(h,rules.Action('fold')))
        p.update(folded,{})
        self.assertEqual(p.counts['over','lead'],[1.,1.])
        self.assertEqual(p.counts['giant','lead'],[0.,1.])
        self.assertEqual(p.counts['weak_over','lead'],[0.,0.])
        shown=state(rules.apply_bet(h,rules.Action('call')))
        p.update(shown,{})
        self.assertEqual(p.counts['weak_over','lead'],[0.,1.])
        h=self.river_with_bet(450, "6h As 4d 9h 2c 3c 8h Jh 6c")
        weak=state(rules.apply_bet(h,rules.Action('call')))
        p.update(weak,{})
        self.assertEqual(p.counts['weak_over','lead'],[1.,1.992])
        self.assertEqual(p.counts['giant','lead'][0],1.)

    def test_measure_raise_over_matched_pot(self):
        # After matching 20 the pot is 144. 236 is 20 plus 1.5 times 144.
        for amount,over in [(235,False),(236,True)]:
            p=b.Profile()
            test=rules.apply_bet(self.river_with_bet(20),rules.Action('raise',to=amount))
            test=rules.apply_bet(test,rules.Action('fold'))
            p.update(state(test,'b'),{})
            self.assertEqual(p.counts['over','counter'],[float(over),1.])
        # A further re-raise is measured above 50 into 204.
        h=rules.apply_bet(self.river_with_bet(20),rules.Action('raise',to=50))
        for size,expected in [(355,False),(356,True)]:
            end=rules.apply_bet(h,rules.Action('raise',to=size))
            end=rules.apply_bet(end,rules.Action('fold'))
            other=b.Profile()
            other.update(state(end),{})
            self.assertEqual(other.counts['over','counter'],[float(expected),1.])

    def test_account_for_ladder_and_sunk_chips(self):
        s=state(self.river_with_bet(1800))
        def score(x):
            return 1/(1+exp(-x/7000))
        for bank in (-4000,0,4000):
            expected=(score(bank-52)-score(bank-1852))/(score(bank+1852)-score(bank-1852))
            self.assertAlmostEqual(b.price_to_call(s,GameInfo(bank,10,1000)),expected)
        cheap=state(self.river_with_bet(26))
        self.assertEqual(b.price_to_call(cheap,GameInfo(99999,20,1000)),26/156)
        for bank in (-2000000,2000000):
            value=b.price_to_call(s,GameInfo(bank,1,1000))
            self.assertTrue(0 < value < 1)

    def test_preflop_changes_with_3bet_rate(self):
        p=b.Profile()
        for i in range(90):
            p.observe('bb_three',i%2==0)
            p.observe('three',i%2==0)
        d=deal('As Ks 4c 4h 6s 7s 8s 9s 2c')
        s=state(rules.new_hand(rules.Game(),'a',d))
        self.assertLess(b.preflop(s,p,Random(11)).amount,
                        b.preflop(s,b.Profile(),Random(11)).amount)
        moves=[]
        for profile in (b.Profile(),p):
            defended=0
            for cards in combinations(b.DECK,2):
                h=rules.new_hand(rules.Game(),'a',deal(" ".join(cards)))
                h=rules.apply_bet(h,rules.Action('raise',to=52))
                h=rules.apply_bet(h,rules.Action('raise',to=180))
                a=as_action(b.preflop(state(h),profile,Random(31)))
                self.assertTrue(rules.is_legal(h,'a',a))
                defended+=int(a.kind!='fold')
            moves.append(defended)
        self.assertTrue(moves[0]<moves[1]<1326)

from types import SimpleNamespace
class Trial(unittest.TestCase):
    def test_profile_by_street(self):
        h=rules.new_hand(rules.Game(),'a',deal('As 5h Ks Qs 2s 7s Tc Qc 4d'))
        for kind,amount in [('raise',52),('call',None),('check',None),('raise',51),('call',None),('raise',148),('call',None)]:
            h=rules.apply_bet(h,rules.Action(kind,to=amount))
        h=offered(h,KEEP,KEEP)
        for kind,amount in [('check',None),('raise',557),('fold',None)]:
            h=rules.apply_bet(h,rules.Action(kind,to=amount))
        p=b.Profile()
        p.update(state(h),{})
        self.assertEqual(p.counts[('first_bet',3,True,0)],[0,1])
        self.assertEqual(p.counts[('first_bet',4,True,1)],[0,0])
        self.assertEqual(p.counts[('first_bet',5,True,2)],[1,1])
        p=b.Profile()
        p.update(state(h,'b'),{})
        self.assertEqual(p.counts[('first_bet',4,False,1)],[0,1])
    def test_pressure_when_profitable(self):
        for st in (3,4,5):
            p=b.Profile()
            s=SimpleNamespace(street_cards=st,is_bb=False,pot=200,my_chips=4900)
            baseline=.69 if st==5 else .49
            self.assertEqual(b.bluff_plan(s,p,.14,.3),(.3,baseline))
            key=('first_bet',st,True)
            for i in range(40):
                p.observe(key,i%2==1)
                p.observe(key+(int(st==5),),i%2==1)
                p.observe(key+(1+int(st==5),),True)
            freq,size=b.bluff_plan(s,p,.14,.3)
            self.assertGreater(size,baseline)
            self.assertGreater(freq,.3)
            s.pot=800
            self.assertEqual(b.bluff_plan(s,p,.14,.3)[1],baseline)
            s.pot=200
            s.is_bb=True
            self.assertEqual(b.bluff_plan(s,p,.14,.3),(.3,baseline))
            s.is_bb=False
            for _ in range(180):
                p.observe(key,False)
                p.observe(key+(int(st==5),),False)
                p.observe(key+(1+int(st==5),),False)
            freq,size=b.bluff_plan(s,p,.14,.3)
            self.assertLess(freq,.3)
            self.assertEqual(size,baseline)

class TestV4(unittest.TestCase):
    def board(self, text):
        cards=text.split()
        return SimpleNamespace(my_hand=cards[:2],board=cards[2:])

    def test_three_hearts(self):
        empty=b.Draws(self.board("Kd Qc 9h 6h 2h"))
        self.assertTrue(empty.exposed)
        self.assertEqual((empty.matches,empty.flush),(0,2))
        one=b.Draws(self.board("Ah Kd 9h 6h 2h"))
        self.assertEqual((one.matches,one.flush,len(one.flush_cards)),(1,1,9))
        made=b.Draws(self.board("Ah Kh 9h 6h 2h"))
        self.assertEqual((made.matches,made.flush,made.made),(2,0,5))

    def test_wheel_straight_and_overlap(self):
        wheel=b.Draws(self.board("Ah 2s 3c 4d Ts"))
        self.assertEqual(wheel.straight_cards,{'5h','5s','5d','5c'})
        both=b.Draws(self.board("8h 7h 9h 6h 2d"))
        self.assertEqual((both.straight,both.flush,both.straight_flush),(1,1,1))
        self.assertEqual((len(both.straight_cards),len(both.flush_cards),len(both.next_cards)),(8,9,15))
        self.assertEqual(both.flush_cards & both.straight_cards,{'Th','5h'})
        self.assertEqual(b.Draws(self.board("Th Jh Qh Kh Ah")).straight_flush,0)

    def test_boats_and_quads(self):
        d=b.Draws(self.board("6d 6c 9h 6h 2h"))
        self.assertEqual((d.full_house,d.quads),(1,1))
        d=b.Draws(self.board("6d 6c 9h 6h 2h 9d"))
        self.assertEqual((d.full_house,d.quads),(0,1))
        d=b.Draws(self.board("6d 6c 9h 6h 2h 6s"))
        self.assertEqual((d.full_house,d.quads),(1,0))

    def test_made_patterns_random(self):
        rng=Random(23)
        for n in (5,6):
            for _ in range(2000):
                cards=rng.sample(b.DECK,n)
                d=b.Draws(self.board(" ".join(cards)))
                self.assertEqual(d.missing==0,d.made>=4)
                for h in d.next_cards:
                    self.assertNotIn(h,cards)
                    self.assertGreaterEqual(b.evaluate([b.CARD[t] for t in cards+[h]])>>24,4)

    def test_normal_sizes_and_bounds(self):
        from statistics import mean,pstdev
        s=state(offered(reach(rules.shuffled_deck(475,5)),KEEP,KEEP),'b')
        s.pot=200
        rng=Random(20)
        for mu in [.42,.49,.72,.88]:
            v=[b.mixed_bet(s,rng,mu).amount/200 for _ in range(4000)]
            self.assertAlmostEqual(mean(v),mu,delta=.026)
            self.assertTrue(.09 < pstdev(v)<.14)
            self.assertGreater(len(set(v)),70)
        h=rules.apply_bet(offered(reach(rules.shuffled_deck(475,5)),KEEP,KEEP),rules.Action('raise',to=4900))
        for i in range(30):
            self.assertTrue(rules.is_legal(h,'a',as_action(b.mixed_bet(state(h),rng,.79))))

    def test_size_learned_only_on_showdown(self):
        h=rules.new_hand(rules.Game(),'a',deal('As Kd 6h 6c Ah 6d 2h 7d 8h'))
        for kind,amount in [('raise',100),('call',None),('raise',84)]:
            h=rules.apply_bet(h,rules.Action(kind,to=amount))
        p=b.Profile()
        p.update(state(rules.apply_bet(h,rules.Action('fold'))),{},list(h.board))
        self.assertFalse(p.sizes)
        h=rules.apply_bet(h,rules.Action('call'))
        for _ in range(2):h=rules.apply_bet(h,rules.Action('check'))
        board=list(h.board)
        h=offered(h,KEEP,KEEP)
        self.assertNotIn('Ah',h.board)
        for _ in range(2):h=rules.apply_bet(h,rules.Action('check'))
        p.update(state(h),{},board)
        size,rank=p.sizes[3,False][0]
        self.assertEqual(size,.42)
        self.assertEqual(rank,b.early_strength(['Ah','6d','2h'],['As','Kd'],['6h','6c']))
        self.assertEqual(p.size_read(3,False,.42),0)

    def test_opposing_size_response(self):
        p=b.Profile()
        for st in (3,4,5):
            p.sizes[st,False].extend([(.42,.93),(.72,.25)]*10)
            self.assertGreater(p.size_read(st,False,.42),0)
            self.assertLess(p.size_read(st,False,.72),0)
            self.assertEqual(p.size_read(st,True,.42),0)
        weak=b.facing_river(p,.64,.72,200,False)
        strong=b.facing_river(p,.64,.42,200,False)
        self.assertGreater(weak,strong)
        h=rules.new_hand(rules.Game(),'a',deal('As Kd 6h 6c Ah 6d 2h 7d 8h'))
        for kind,amount in [('raise',100),('call',None),('raise',84),('raise',268)]:
            h=rules.apply_bet(h,rules.Action(kind,to=amount))
        self.assertEqual(b.opposing_bets(state(h,'b').history)[3],(True,.5))

    def test_ordinary_call_randomization(self):
        s=state(TestStrategy.river_with_bet(100))
        rng=Random(58)
        p=b.Profile()
        l,r=0.,1.
        for i in range(40):
            q=(l+r)/2
            if b.facing_river(p,q,100/104,100,False)<100/304:l=q
            else:r=q
        self.assertEqual({type(b.betting(s,p,rng,q)) for _ in range(90)},{b.ActionCall,b.ActionFold})
        self.assertEqual({type(b.betting(s,p,rng,.01)) for _ in range(90)},{b.ActionFold})

if __name__=='__main__':unittest.main(verbosity=2)

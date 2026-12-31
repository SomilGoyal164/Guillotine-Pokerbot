"""Run from the engine-guillotine root as described in README.md."""
from itertools import combinations
from random import Random
import unittest
from time import monotonic

import guillotine_v1 as b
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

class TestV1(unittest.TestCase):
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
        m.rng.seed(1)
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

if __name__=='__main__':unittest.main(verbosity=2)

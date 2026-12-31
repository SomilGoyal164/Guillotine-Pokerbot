import unittest
from demo import trace


class FullHands(unittest.TestCase):
    def test_premium_line(self):
        rows=trace('premium','Kd',31)
        self.assertEqual(rows[0]['amount'],52)
        self.assertEqual(rows[0]['plan'],'entry')
        self.assertEqual(rows[0]['represented'],('As','Ac'))
        self.assertEqual(rows[-1]['plan'],'premium')

    def test_board_line_survives_or_stops(self):
        kept=trace('board','Kd',3)
        lost=trace('board','5d',3)
        self.assertEqual(kept[1],lost[1])
        for rows in [kept,lost]:
            self.assertEqual(len(rows),5)
            self.assertEqual(rows[1]['represented'],('Td','Jc'))
            self.assertEqual(rows[2]['represented'],rows[1]['represented'])
            self.assertEqual(rows[3]['action'],'keep')
        self.assertEqual(kept[-1]['plan'],'board')
        self.assertEqual(kept[-1]['cut'],'Kd')
        self.assertEqual(lost[-1]['cut'],'9c')
        self.assertEqual(lost[-1]['action'],'check')
        self.assertIsNone(lost[-1]['plan'])


class SizeResponse(unittest.TestCase):
    def test_selective_pressure(self):
        from guillotine_v8 import Profile
        profile=Profile()
        self.assertEqual(profile.pressure_read(3),0.)
        for _ in range(75):
            for size in (False,True):
                for stage in (0,3):
                    profile.observe(('sizing',stage,size),size)
        self.assertGreater(profile.pressure_read(3),.90)
        self.assertEqual(profile.pressure_read(4),0.)
        for _ in range(80):
            for size in (False,True):
                for stage in (0,3):
                    profile.observe(('sizing',stage,size),not size)
        self.assertEqual(profile.pressure_read(3),0.)

    def test_measure_first_bet(self):
        from test_v8 import betting_flop,step,state,b
        p=b.Profile()
        for amount,large in [(93,False),(94,True)]:
            h=step(step(betting_flop(),'raise',amount),'fold')
            p.update(state(h),{},list(h.board))
            self.assertEqual(p.counts['sizing',3,large],[1.,1.])
            self.assertEqual(p.counts['sizing',0,large],[1.,1.])

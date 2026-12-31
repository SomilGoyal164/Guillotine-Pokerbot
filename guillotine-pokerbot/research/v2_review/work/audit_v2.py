"""Verify and summarize *local* 1,000-hand match files from the test kit."""
import csv
import sys
from pathlib import Path
from pkbot import rules as r, tell

def audit(path):
    m=tell.load(path)
    seat='a' if m.header['a']=='guillotine_v2' else 'b'
    opp=r.other(seat)
    assert m.header[seat]=='guillotine_v2'
    assert m.footer and len(m.hands)==1000
    assert m.footer['net'][seat]==sum(h.net for h in m.hands)*(1 if seat=='a' else -1)
    assert m.footer['time_ms'][seat]==sum(h.time_ms[seat] for h in m.hands)
    assert m.footer['hands']==1000
    assert m.footer['time_ms'][seat]<30000
    assert not m.footer['timeouts'][seat] and not m.footer['illegal'][seat]
    checks=dict(opponent=m.header[opp],seed=m.header['seed'],seat=seat,
                hands=len(m.hands),net=m.footer['net'][seat],
                time_ms=m.footer['time_ms'][seat],illegal=m.footer['illegal'][seat],
                timeouts=m.footer['timeouts'][seat],phases=0,preflop_net=0,
                over_fold=0,over_call=0,over_raise=0,over_call_net_vs_fold=0)
    def action(a):
        return r.Action('keep') if a=='k' else r.Action('sacrifice',card=a)
    for i,h in enumerate(m.hands,1):
        assert h.hand==i
        hand=r.new_hand(r.Game(),r.button_for(i),r.shuffled_deck(m.header['seed'],i))
        assert hand.button==h.button.lower()
        assert all(list(hand.holes[x])==h.holes[x] for x in 'ab')
        for seg in h.segments:
            if seg.kind=='guillotine':
                checks['phases']+=1
                assert not any(seg.forced.values())
                hand=r.apply_guillotine(hand,{x:action(getattr(seg,x)) for x in 'ab'})
                assert seg.cut==bool(hand.cut)
            else:
                for a in seg.actions:
                    assert not a.forced and hand.to_act==a.by
                    cost=r.cost_to_call(hand,a.by)
                    if a.by==seat and hand.street==5 and cost>2*(hand.pot-cost):
                        checks['over_'+a.action]+=1
                        if a.action=='call':
                            checks['over_call_net_vs_fold']+=(h.net if seat=='a' else -h.net)+hand.put[seat]
                    hand=r.apply_bet(hand,r.Action(a.action,to=a.to))
        assert hand.phase=='over' and hand.net['a']==h.net
        assert list(hand.dealt_board)==h.board
        if hand.street==0:
            checks['preflop_net']+=hand.net[seat]
    return checks

if __name__=='__main__':
    folders=[Path(d) for d in sys.argv[1:]] or [Path('evidence')]
    paths=sorted(p for d in folders for p in d.glob('*.tell'))
    if not paths:
        raise SystemExit('Provide a folder containing local .tell matches.')
    rows=[audit(p) for p in paths]
    rows.sort(key=lambda x:(x['opponent'],x['seed'],x['seat']))
    output=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator='\n')
    output.writeheader()
    output.writerows(rows)

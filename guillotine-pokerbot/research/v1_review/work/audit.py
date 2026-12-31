"""Summarize local logs after play. Hidden cards here are for offline review only.
For each resolved guillotine, hold the rival action fixed and compare
showdown pot shares for the bot's action vs the two constant alternatives.
"""
from pathlib import Path
import sys
import csv
from pkbot import tell
from pkbot.hands import score

def compare(h, side, me, them):
    board = h.board
    own = h.holes[side]
    other = h.holes['b' if side=='a' else 'a']
    if (me=='k') == (them=='k'):
        board = [x for x in board if x != h.guillotine.doomed]
    elif me!='k':
        own = [x for x in own if x!=me]
    else:
        other = [x for x in other if x!=them]
    a,b = score(board+own),score(board+other)
    return float(a>b) + .5*(a==b)

def audit(path):
    d=tell.load(path)
    if d.footer is None:
        raise ValueError(f"Unfinished match: {path}")
    side='a' if d.header['a']=='guillotine_v1' else 'b'
    other='a' if side=='b' else 'b'
    assert d.header[side]=='guillotine_v1'
    sign=1 if side=='a' else -1
    assert len(d.hands)==1000
    assert d.footer['net'][side]==sum(h.net*sign for h in d.hands)
    assert d.footer['time_ms'][side]==sum(h.time_ms[side] for h in d.hands)
    made=op_offers=phases=both=0
    actual=keep=give=0.
    for h in d.hands:
        g=h.guillotine
        if g is None:continue
        phases+=1
        me,them=getattr(g,side),getattr(g,other)
        assert g.cut==((me=='k')==(them=='k'))
        made+=me!='k'
        op_offers+=them!='k'
        both+=me!='k' and them!='k'
        actual+=compare(h,side,me,them)
        keep+=compare(h,side,'k',them)
        give+=max(compare(h,side,c,them) for c in h.holes[side])
    return dict(opponent=d.header[other],seed=d.header['seed'],seat=side,hands=len(d.hands),
                net=d.footer['net'][side],ms=d.footer['time_ms'][side],
                illegal=d.footer['illegal'][side],timeouts=d.footer['timeouts'][side],
                phases=phases,our_offers=made,opp_offers=op_offers,cancelled=both,
                actual_share_sum=actual,keep_share_sum=keep,offer_share_sum=give)
if __name__=="__main__":
    paths=sorted(Path(sys.argv[1] if len(sys.argv)>1 else 'evidence').glob('*.tell'))
    rows=[audit(f) for f in paths]
    rows.sort(key=lambda r:(r["opponent"],r["seat"]))
    writer=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)

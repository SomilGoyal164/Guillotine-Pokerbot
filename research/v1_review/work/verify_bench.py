"""Run local 1,000-hand tests alternating seats. Run from the kit root."""
import sys
from pathlib import Path
from engine.cli import play_one
BOT = 'bots/guillotine_v1.py'
def play(spec, seed, swap):
    a,b = (spec,BOT) if swap else (BOT,spec)
    seat = 'b' if swap else 'a'
    result,path,names=play_one(a,b,1000,seed,Path("logs")/"verified",quiet=True)
    stats = result.stats()
    assert stats['hands']==1000 and all(r.category=='ok' for r in result.outcome.values()), result.outcome
    assert not result.output[seat], result.output[seat][:500]
    print(spec,seed,seat,stats['net'][seat],stats['time_ms'][seat],stats['illegal'][seat],stats['timeouts'][seat],flush=True)
    assert not stats['illegal'][seat] and not stats['timeouts'][seat]
if __name__=='__main__':
    for spec in sys.argv[1:]:
        for i,seed in enumerate([36241, 90487]):
            play(spec,seed,bool(i))

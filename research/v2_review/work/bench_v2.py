"""Run 1,000 hands from each seat for each supplied seed and opponent."""
from engine.cli import play_one
from pathlib import Path
from argparse import ArgumentParser
import hashlib

BOT = 'bots/guillotine_v2.py'

def play(spec, seed, swap, folder):
    a,b = (spec,BOT) if swap else (BOT,spec)
    seat = 'b' if swap else 'a'
    result,path,names=play_one(a,b,1000,seed,Path("logs")/folder,quiet=True)
    stats = result.stats()
    print(spec,seed,seat,stats['net'][seat],stats['time_ms'][seat],stats['illegal'][seat],stats['timeouts'][seat],
          result.outcome[seat].category,result.outcome['a' if swap else 'b'].category,flush=True)
    assert stats['hands']==1000 and all(r.category=='ok' for r in result.outcome.values()), result.outcome
    assert not result.output[seat], result.output[seat][:500]
    assert not stats['illegal'][seat] and not stats['timeouts'][seat]
if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('rivals',nargs='+')
    parser.add_argument('--seeds',default="208933")
    parser.add_argument('--folder',default="v2_review")
    args=parser.parse_args()
    print("bot_sha256",hashlib.sha256(Path(BOT).read_bytes()).hexdigest(),flush=True)
    print("opponent seed seat net bank_used_ms illegal timeouts status rival_status",flush=True)
    for seed in map(int,args.seeds.split(',')):
        for spec in args.rivals:
            for swap in (False,True):
                play(spec,seed,swap,args.folder)

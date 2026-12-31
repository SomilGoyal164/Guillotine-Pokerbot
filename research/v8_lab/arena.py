"""Paired, local strategy experiments using the supplied rules and view code.
Run from an extracted lab with the game kit on PYTHONPATH (see README).
Use dealer check separately to exercise actual engine limits.
"""
import csv
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import exp
from random import Random
from pathlib import Path
from argparse import ArgumentParser
from pkbot import rules, GameInfo, PokerState
from pkbot.runner import encode
from engine.view import view, result
import guillotine_v7 as v7
import guillotine_v8 as v8
from pool import rival_for, TRAIN, HOLDOUT


def play(job):
    label, config, opponent, seed, seat, length = job
    rival = rules.other(seat)
    if label=='previous' or config.get('initial'):
        from development import first_v8 as previous
        me = previous.MyBot()
    else:
        me = v8.MyBot() if label != 'v7' else v7.MyBot()
    if label != 'v7':
        me.profile.params.update(config)
    bots = {seat:me, rival:rival_for(opponent)}
    balance = {'a':0,'b':0}
    metrics = Counter()
    game = rules.Game(hands=length)
    for i in range(1,length+1):
        # Control the compute schedule at 8 ms/hand for comparisons.
        bank = 30000-8*i
        hand = rules.new_hand(game,rules.button_for(i),rules.shuffled_deck(seed,i))
        def inputs(who, asking):
            return (GameInfo(balance[who],bank/1000,i),
                    PokerState(view(hand,who,i,balance[who],bank,asking=asking),
                               result(hand,who) if hand.phase=='over' else None))
        for w, bot in bots.items():
            bot.on_hand_start(*inputs(w,False))
        def choose(w):
            # Isolate random draws by seat, deal, street and action.
            bot = bots[w]
            key = (((seed*1001+i)*2+(w=='b'))*8+hand.street)*256+len(hand.history)
            bot.rng.seed(key)
            if hasattr(bot,'plan_rng'):
                bot.plan_rng.seed(key^78917)
            d = encode(bot.get_move(*inputs(w,True)))
            move = rules.Action(d.pop('action'),**d)
            assert rules.is_legal(hand,w,move), (hand,move)
            if w==seat and hasattr(me,'plan') and me.plan.last:
                metrics[me.plan.last]+=1
            return move
        while hand.phase!='over':
            if hand.phase=='guillotine':
                hand=rules.apply_guillotine(hand,{w:choose(w) for w in 'ab'})
            else:
                hand=rules.apply_bet(hand,choose(hand.to_act))
        assert hand.net['a']==-hand.net['b']
        for w,bot in bots.items():
            balance[w]+=hand.net[w]
            bot.on_hand_end(*inputs(w,False))
        metrics['showdowns']+=int(hand.showdown)
        metrics['stack_net']+=hand.net[seat] if abs(hand.net[seat])==5000 else 0
    net=balance[seat]
    return dict(label=label,opponent=opponent,seed=seed,seat=seat,hands=length,
                chips=net,result=1/(1+exp(-net/7000)),showdowns=metrics['showdowns'],
                stack_net=metrics['stack_net'],premium_entries=metrics['entry'],
                premium_bets=metrics['premium'],board_bets=metrics['board'])


def jobs(variants,opponents,seeds,length):
    return [(label,cfg,opp,n,s,length) for n in seeds for opp in opponents
            for label,cfg in variants.items() for s in 'ab']


def save(rows, path):
    with Path(path).open('w',newline='') as f:
        dw=csv.DictWriter(f,fieldnames=list(rows[0]))
        dw.writeheader()
        dw.writerows(rows)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--seeds',default='490843,705239')
    p.add_argument('--hands',type=int,default=1000)
    p.add_argument('--pool',default=','.join(HOLDOUT+TRAIN))
    p.add_argument('--modes',default='v7,v8')
    p.add_argument('--out',default='paired.csv')
    args=p.parse_args()
    modes={'v7':{},'v8':{},'previous':{},'no_virtual':{'premium':0.,'represent':0.},
           'no_premium':{'premium':0.},'no_board':{'represent':0.},
           'no_adjustments':{'adjust':0.}, 'no_cfr':{'cfr':0.}}
    todo=jobs({k:modes[k] for k in args.modes.split(',')},args.pool.split(','),
              list(map(int,args.seeds.split(','))),args.hands)
    rows=[]
    with ProcessPoolExecutor(args.workers) as pool:
        for row in pool.map(play,todo):
            print(*row.values(),flush=True)
            rows.append(row)
    save(rows,args.out)

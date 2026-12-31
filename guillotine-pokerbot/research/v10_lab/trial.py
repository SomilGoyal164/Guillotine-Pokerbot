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
    m = get(label)
    me = m.MyBot()
    bots = {seat:me, rival:opposing(opponent)}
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
        actions=hand.history[2:]
        if seat==hand.button and actions[0]['action']=='call':
            metrics['limps']+=1
            if actions[1]['action']=='raise':
                metrics['iso']+=1
                metrics['gave']+=actions[2]['action']=='fold'
                metrics['trap']+=actions[2]['action']=='raise'
        assert hand.net['a']==-hand.net['b']
        for w,bot in bots.items():
            balance[w]+=hand.net[w]
            bot.on_hand_end(*inputs(w,False))
        metrics['showdowns']+=int(hand.showdown)
        metrics['stack_net']+=hand.net[seat] if abs(hand.net[seat])==5000 else 0
    net=balance[seat]
    return dict(limps=metrics['limps'],iso=metrics['iso'],gave=metrics['gave'],trap=metrics['trap'],label=label,opponent=opponent,seed=seed,seat=seat,hands=length,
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


import importlib,sys
def get(name):
 m=importlib.import_module({'v7':'guillotine_v7','v8':'guillotine_v8'}.get(name,name))
 m.monotonic=lambda:0.
 return m
class Attacker(v7.MyBot):
 def get_move(self,g,s):
  if s.street_cards==0 and s.is_bb and not s.cost_to_call:
   return v7.ActionRaise(80)
  return super().get_move(g,s)
class Stress(v7.MyBot):
 def __init__(self,kind):
  super().__init__()
  self.kind=kind
 def get_move(self,g,s):
  if self.kind=='limptrap' and s.street_cards==0 and not s.is_bb:
   if not s.my_wager or s.my_wager==10:return v7.ActionCall()
   if s.my_wager==20 and s.opp_wager<=180 and self.rng.random()<.72:
    return v7.raise_to(s,3*s.opp_wager)
  a=super().get_move(g,s)
  if self.kind=='polar150' and s.street=='river' and not s.cost_to_call and s.can_act(v7.ActionRaise):
   if isinstance(a,v7.ActionCheck) and self.rng.random()<.6:
    return v7.raise_to(s,round(1.5*s.pot))
   if isinstance(a,v7.ActionRaise):return v7.raise_to(s,round(.67*s.pot))
  return a

def opposing(name):
 get('v7')
 if name in ('polar150','limptrap'):return Stress(name)
 if name=='attack':return Attacker()
 if name in ('active_offer','pressure','overbet','trap','balanced','tight','aggressive','catcher','passive','switch'):return rival_for(name)
 return get(name).MyBot()
if __name__=='__main__':
 out,ours,opps,seeds,N=sys.argv[1:6]
 todo=jobs(dict.fromkeys(ours.split(','),{}),opps.split(','),[int(i) for i in seeds.split(',')],int(N))
 with ProcessPoolExecutor(int(sys.argv[6]) if len(sys.argv)>6 else 8) as ex,open(out+'.csv','w') as f:
  for i,row in enumerate(ex.map(play,todo)):
   if i==0:w=csv.DictWriter(f,fieldnames=list(row));w.writeheader()
   w.writerow(row);f.flush()

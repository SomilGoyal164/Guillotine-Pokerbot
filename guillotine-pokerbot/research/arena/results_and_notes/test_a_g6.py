"""Run from engine root with engine deps and bots on PYTHONPATH. Not competition matches."""
from itertools import combinations
from random import Random
from types import SimpleNamespace as S
import arena_d_v7 as parent, arena_a_g6 as child
def example(bb, hero, opp, actions):
    return S(is_bb=bb,my_wager=hero,opp_wager=opp,pot=hero+opp,board=[],history=actions,
             opp_revealed_cards=[],opp_sacrificed_card=None)
def event(a,b,to=None):
    return {"action":a,"by":b,"street_cards":0,**({"to":to} if to is not None else {})}
def outcome(bot, cards, profile, i):
    s=S(my_hand=list(cards),history=[],cost_to_call=10,is_bb=False,can_act=lambda _:True,raise_bounds=(40,5000))
    move=bot.preflop(s,profile,Random(i))
    return str(move)
p=child.Profile()
p.update(example(False,20,80,[event("blind","me",10),event("blind","opp",20),event("call","me",20),event("raise","opp",80),event("fold","me")]),{})
p.update(example(False,50,150,[event("blind","me",10),event("blind","opp",20),event("raise","me",50),event("raise","opp",150),event("fold","me")]),{})
p.update(example(True,80,20,[event("blind","opp",10),event("blind","me",20),event("call","opp",20),event("raise","me",80),event("fold","opp")]),{})
assert list(p.iso_prices_a6)==[80]
for n_iso,n_total,prices in [(0,0,[]),(8,12,[80]*8),(65,100,[80]*32),(82,100,[80]*32),(95,100,[80]*32),(95,100,[80]*31+[40]),(95,100,[300]*32)]:
    c=child.Profile(); c.iso_prices_a6.extend(prices)
    c.counts["isolate"]=[n_iso,n_total]
    c.recent["isolate"]=[n_iso/10,n_total/10]
    c.counts["defend"]=[75,100]; c.recent["defend"]=[7.5,10]
    actions={}; changed=0; total_calls=0; rng=Random(66921)
    for pair in combinations(child.DECK,2):
        for k in range(3):
            seed=rng.randrange(2**24)
            old=outcome(parent,pair,c,seed); new=outcome(child,pair,c,seed)
            total_calls+=old=='ActionCall()'
            if new!=old:
                key=old,new; actions[key]=actions.get(key,0)+1;changed+=1
                assert key==('ActionCall()', 'ActionFold()') and child.start(*pair)[0]>=500
    print(n_iso,n_total,prices[-1:] or '-',actions,'old limps =',total_calls)
    if n_iso in (0,8) or prices[-1] == 300: assert changed==0
    if n_iso==95 and prices==[80]*32: assert changed>0

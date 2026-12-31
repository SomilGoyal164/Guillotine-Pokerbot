"""Run from engine root, with bots and deps on PYTHONPATH; no matches."""
from itertools import combinations
from random import Random
import arena_d_v7 as parent, arena_a_g7 as child
from types import SimpleNamespace as S
def example(bb, hero, opp, actions):
    return S(is_bb=bb,my_wager=hero,opp_wager=opp,pot=hero+opp,board=[],history=actions,
             opp_revealed_cards=[],opp_sacrificed_card=None)
def event(a,b,to=None):
    return {"action":a,"by":b,"street_cards":0,**({"to":to} if to is not None else {})}
p=child.Profile()
p.update(example(False,20,80,[event("blind","me",10),event("blind","opp",20),event("call","me",20),event("raise","opp",80),event("fold","me")]),{})
p.update(example(False,50,150,[event("blind","me",10),event("blind","opp",20),event("raise","me",50),event("raise","opp",150),event("fold","me")]),{})
p.update(example(False,50,20,[event("blind","me",10),event("blind","opp",20),event("raise","me",50),event("fold","opp")]),{})
p.update(example(False,20,20,[event("blind","me",10),event("blind","opp",20),event("call","me",20),event("check","opp")]),{})
p.update(example(True,80,20,[event("blind","opp",10),event("blind","me",20),event("call","opp",20),event("raise","me",80),event("fold","opp")]),{})
assert list(p.a7_iso)==[80,0] and list(p.a7_opens)==[("raise",150),("fold",0)]
def run(num_iso,iso_price,num_fold,num_reraise):
    c=child.Profile(); c.a7_iso.extend([iso_price]*num_iso+[0]*(40-num_iso))
    c.a7_opens.extend([('fold',0)]*num_fold+[('raise',150)]*num_reraise+
                      [('call',44)]*(80-num_fold-num_reraise))
    for k,n,d in [("isolate",num_iso,40),("defend",80-num_fold,80),("bb_three",num_reraise,80)]:
        c.counts[k]=[n,d]; c.recent[k]=[n/4,d/4]
    changes=0; changed=set()
    for pair in combinations(child.DECK,2):
        s=S(my_hand=list(pair),history=[],cost_to_call=10,is_bb=False,can_act=lambda _:True,raise_bounds=(40,5000))
        for i in range(8):
            old=parent.preflop(s,c,Random(i)); new=child.preflop(s,c,Random(i))
            if str(old)!=str(new):
                assert type(old).__name__=='ActionRaise' and type(new).__name__=='ActionCall'
                assert child.start(*pair)[0]<160
                changes+=1
                changed.add(''.join(sorted(x[0] for x in pair)) + ('s' if pair[0][1]==pair[1][1] else 'o'))
    print(num_iso,iso_price,num_fold,num_reraise,changes,sorted(changed))
    return changes
assert run(12,80,56,0)==0
assert run(38,80,56,0)>0
assert run(38,80,56,16)==0
assert run(38,300,56,0)==0
run(38,80,10,0)
run(38,60,56,0)

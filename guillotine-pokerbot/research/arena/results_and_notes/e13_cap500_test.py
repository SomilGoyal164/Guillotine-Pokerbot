"""Exact AST/diff transplant and actual-policy regression, no full matches."""
from pathlib import Path
from itertools import combinations
from types import SimpleNamespace as N
from random import Random
import ast, difflib
import arena_a13_cap500 as cap500
import arena_e13_cap500 as e13

def nodes(filename):
    tree=ast.parse(Path(filename).read_text())
    named={}
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)):
            named[node.name]=ast.dump(node,include_attributes=False)
    other=[ast.dump(node,include_attributes=False) for node in tree.body
           if not isinstance(node,(ast.FunctionDef,ast.ClassDef))]
    return named,other
A,ao=nodes('bots/arena_a13_cap500.py')
E,eo=nodes('bots/arena_e11_a8.py')
C,co=nodes('bots/arena_e13_cap500.py')
changed={'Profile','betting','MyBot'}
assert set(C)==set(A)|{'e11_relief','e11_actual_call'}
assert co==ao
for name in C:
    source=E if name in changed|{'e11_relief','e11_actual_call'} else A
    assert C[name]==source[name],name

# The exact patch is the entire E11 implementation diff, no altered constants,
# renames, threshold tweaks, or hidden logic; hunk offsets naturally differ.
def patch_lines(a,b):
    delta=difflib.unified_diff(Path(a).read_text().splitlines(),
                               Path(b).read_text().splitlines(),n=0)
    return [line for line in delta if line[:1] in ('+','-') and not line.startswith(('+++','---'))]
assert patch_lines('bots/arena_a_g8.py','bots/arena_e11_a8.py')==patch_lines('bots/arena_a13_cap500.py','bots/arena_e13_cap500.py')
tested=0
def history(me,price):
    h=[dict(action='blind',by='me',street_cards=0,to=10),
       dict(action='blind',by='opp',street_cards=0,to=20)]
    if price>20:h += [dict(action='call',by='me',street_cards=0,to=me),
                      dict(action='raise',by='opp',street_cards=0,to=price)]
    return h
for price,my,stack,ochips in ((20,10,4990,4980),(80,20,4980,4920),(499,20,4980,4501),
                            (500,20,4980,4500),(5000,20,4980,0),
                            (80,20,60,4920),(80,20,4980,0)):
    p1=cap500.Profile();p2=e13.Profile()
    # Same observed public preflop profile; a large new river-only count must
    # have zero influence on this exact preflop wrapper or its original A8.
    p2.counts['e11_medium_lead']=[25.,55.]
    for pair in combinations(e13.DECK,2):
        for seed in (0,1):
            s=N(my_hand=list(pair),history=history(my,price),cost_to_call=price-my,
                my_wager=my,opp_wager=price,my_chips=stack,opp_chips=ochips,pot=price+my,is_bb=False,
                can_act=lambda c:c in (e13.ActionFold,e13.ActionCall,e13.ActionRaise),
                raise_bounds=(price*2-my,5000))
            assert cap500.preflop(s,p1,Random(seed))==e13.preflop(s,p2,Random(seed))
            tested+=1
print('PASS: exact E11 patch translation, all unaffected cap500 ASTs (including both preflop funcs), all E11 postflop ASTs, actual cap500 parity at',tested,'preflop decisions')
# Reuse exact focused E11 regression against cap500 and combined bot.
test=Path('../five_agent_arena/e11_a8_test.py').read_text()
test=test.replace('import arena_e11_a8 as e','import arena_e13_cap500 as e').replace('import arena_a_g8 as parent','import arena_a13_cap500 as parent')
exec(compile(test,'e11 regression on cap500','exec'),{})

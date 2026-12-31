"""No matches: paired real-card checks and empirical prior arithmetic."""
from types import SimpleNamespace as S
from random import Random
from math import exp,log
import guillotine_v9 as V, arena_b_g9 as B
rng=Random(8417093)
p=B.Profile(); old=V.Profile()
prior=59.5/20097
err=p.exposed_error_b9()
assert abs(err-(.90*prior+.10*(.025+.43*.08)))<1e-16
def logloss(q,k,n):
 return -(k*log(q)+(n-k)*log(1-q))/n
print("V7+V8 aggregate prior",prior,"initial robust error",err)
print("later D1 binary discard-type holdout logloss, minimum old prior/default old/robust:",*(round(logloss(q,6,4640),6) for q in (.025,.0594,err)))
# In unusual opponent fixture, previously observed wrong throws increase the
# likelihood substantially; no zero-probability and no extreme >.45 error.
for i in range(12):
 before=p.exposed_error_b9();p.observe("wrong_drop_b9",True);after=p.exposed_error_b9()
 assert .003<=before<=after<=.45
assert after>.25
print("robust error after 12 wrong throws",round(after,6))
# Actual reveal handling, not guessed; tie and fold should not be counted.
p=B.Profile()
common=dict(is_bb=False,pot=80,my_wager=0,opp_wager=0,history=[],my_hand=['3c','4d'],my_sacrificed_card=None)
board=['As','Ad','7h','2c','5c']
def end(given,shown):
 return S(board=board,opp_sacrificed_card=given,opp_revealed_cards=shown,**common)
p.update(end('Ks',['2d']),{})
assert p.counts['wrong_drop_b9']==[0.,1.]  # 2d makes two pair, Ks weaker
p.update(end('2d',['Ks']),{})
assert p.counts['wrong_drop_b9']==[1.,1.992]
before=p.counts['wrong_drop_b9'].copy()
p.update(end('Qs',['Qh']),{});p.update(end('Ks',[]),{})
assert p.counts['wrong_drop_b9']==before
print("actual reveal/tie/no-showdown guards passed")
full=partial=changed=actions=controls=0
for i in range(96):
    h=rng.sample(B.DECK,9);board=h[:5]
    s=S(board=board,my_hand=h[5:7],doomed_card=max(board,key=B.RANK.get),history=[],my_chips=4000,opp_chips=4000)
    p=B.Profile();q=V.Profile()
    if i%3==0:
        for _ in range(4):p.observe("wrong_drop_b9",True)
    if i%3==1:
        for _ in range(40):p.observe("wrong_drop_b9",False)
    seed=rng.randrange(1<<30); rv,rb=V.River(),B.River()
    rv_rng=Random(seed);rb_rng=Random(seed)
    budget=1. if i%8<6 else .65 if i%8==6 else .35
    av=rv.decide(s,q,rv_rng,budget,float('inf'));ab=rb.decide(s,p,rb_rng,budget,float('inf'))
    assert av==ab and rv_rng.getstate()==rb_rng.getstate() and rv.rows==rb.rows and rv.predictions==rb.predictions
    # No exposed opposing card: bitwise equality across the three branches.
    for own,hist in ((None,[]),(None,[{'action':'sacrifice'}]),(h[5],[])):
         rv.result=rb.result=None
         st=S(opp_sacrificed_card=None,my_sacrificed_card=own,history=hist)
         assert rv.outcome(st)==rb.outcome(st,p)
         controls+=1
    rv.result=rb.result=None
    given=h[7];st=S(board=board,opp_sacrificed_card=given,my_sacrificed_card=None,history=[])
    prev=rv.outcome(st);result=rb.outcome(st,p)
    if len(rb.rows)<550:
        assert prev is result is None
        partial+=1;continue
    assert prev[1:]==result[1:]
    mine=rb.hero[1];err=p.exposed_error_b9()
    cases=list(V.possible(rv.rows,given))
    if not cases:
        assert result is None;continue
    ds=B.evaluate([B.CARD[c] for c in board]+[B.CARD[given]])
    mass=[w*save*(1-err if ss>ds else err if ss<ds else .5) for _,ss,_,w,save,drop in cases]
    want=sum(m*B.share(mine,row[1]) for m,row in zip(mass,cases))/sum(mass)
    if rb.full:
        assert len(cases)==44
        feat=V.remaining_features(board,given,cases,rv.observed)
        weights=[exp(sum(a*b for a,b in zip(V.CARD_MODEL,f))) for f in feat]
        want=.30*want+.70*sum(w*B.share(mine,c[1]) for w,c in zip(weights,cases))/sum(weights)
        full+=1
    assert abs(want-result[0])<1e-14
    assert rb.outcome(st,p)==result
    changed+=abs(prev[0]-result[0])>1e-12
    # Actual decision replay at two legal river prices using same seed.
    for cost in (0,160):
        bet=S(street_cards=5,pot=480+cost,cost_to_call=cost,my_chips=4000,opp_chips=4000-cost,
              is_bb=False,my_wager=0,opp_wager=cost,raise_bounds=(max(20,cost*2),4000),
              can_act=lambda a: True,history=[],board=board,my_hand=s.my_hand,opp_sacrificed_card=given)
        aa=V.betting(bet,q,Random(seed),*prev);bb=B.betting(bet,p,Random(seed),*result)
        actions+=aa!=bb
print("96 paired sacrifice decisions and chance rows unchanged; controls",controls)
print("full mixture oracle",full,"partial fallback",partial,"exposed equities changed",changed,"actual bet actions changed",actions)

"""C8 tests. Run from engine-guillotine with deps:.:bots in PYTHONPATH."""
from itertools import combinations
from types import SimpleNamespace
import arena_d_v7 as old
import arena_c_g8 as new

def event(street, by, action, to=0):
    return dict(street_cards=street, by=by, action=action, to=to)
pre=[event(0,'opp','blind',10),event(0,'me','blind',20),
     event(0,'opp','call',20),event(0,'me','check',20)]
board=['5c','6d','Jh','Ts']
pairs=list(combinations([c for c in new.DECK if c not in board+['Ah','4d']],2))
def state(hist,bd=board):
    return SimpleNamespace(board=bd, history=pre+hist,
        pot=40, is_bb=True,my_wager=0,opp_wager=0,opp_revealed_cards=[])
def actions(st,ctx,raised):
    opp=event(st,'opp','raise',32) if raised else event(st,'opp','check')
    if ctx==0:
        return [opp,event(st,'me','fold' if raised else 'check')]
    return [event(st,'me','check'),opp]+([event(st,'me','fold')] if raised else [])
def bet_path(st,ctx):
    return actions(st,ctx,True)[:-1]
def check_path(st,ctx):
    return actions(st,ctx,False)
def weights(hist,p0,p1,bd=board):
    s=state(hist,bd)
    return old.action_weights(s,p0,pairs),new.action_weights(s,p1,pairs)

p0,p1=old.Profile(),new.Profile()
for st in (3,4):
    for context in (0,1):
        for raises in (False,True):
            a,b=weights(actions(st,context,raises),p0,p1)
            assert a==b
# Use public, completed histories only. Equal noncontext counts in both bots.
for st in (3,4):
    for i in range(40):
        for ctx in (0,1):
            raised=(i%10==0 if ctx==0 else i%5!=0)
            hist=actions(st,ctx,raised)
            if st==4:
                hist=check_path(3,ctx)+hist
            s=state(hist)
            p0.update(s,{});p1.update(s,{})
    generic=p1.rate(('lead',st),.34,18)
    low=p1.position_lead(st,0,generic);high=p1.position_lead(st,1,generic)
    assert low < generic < high,(low,generic,high)
    assert p1.counts[('position_lead',st,0)][1]>0
    assert p1.counts[('position_lead',st,1)][1]>0
print('learned rates (first, pooled, checked-to):', low, generic, high)
# No context frequency changes for call/counterraise; neither profile should
# see a lead opportunity where a wager already exists.
for st in (3,4):
    prev=check_path(3,1) if st==4 else []
    for act,to in [('call',32),('raise',96)]:
        history=prev+[event(st,'me','raise',32),event(st,'opp',act,to)]
        # A prior flop check is still legitimately reweighted; exact parity
        # for isolated single-street call/counterraise only.
        a,b=weights(history[-2:],p0,p1)
        assert a==b
        snap=[tuple(p1.counts['position_lead',st,i]) for i in (0,1)]
        s=state(history)
        p0.update(s,{});p1.update(s,{})
        assert snap==[tuple(p1.counts['position_lead',st,i]) for i in (0,1)]

# After identical learning, increase lead likelihood strength to match rarity.
# Compare normalized mass assigned to the weakest half of holdings.
scores=sorted((new.evaluate([new.CARD[c] for c in board[:3]+list(pair)]),j)
              for j,pair in enumerate(pairs))
weak=[j for _,j in scores[:len(scores)//2]]
for ctx in (0,1):
    for st in (3,4):
        a,b=weights(bet_path(st,ctx),p0,p1)
        ma=sum(a[j] for j in weak)/sum(a);mb=sum(b[j] for j in weak)/sum(b)
        if st==3:
            assert mb<ma if ctx==0 else mb>ma,(ctx,ma,mb)
        tv=.5*sum(abs(x/sum(a)-y/sum(b)) for x,y in zip(a,b))
        assert tv>0
        print(f'street {st} ctx {ctx} normalized TV {tv:.6f}, weak mass {ma:.6f}->{mb:.6f}')
assert p1.c8_lead_calls>0 and p1.c8_lead_changed>0 and p1.c8_lead_abs>0
print('PASS: fresh parity, exact counter/call parity, public history updates, conditional lead likelihood activation',
      p1.c8_lead_calls,p1.c8_lead_changed,p1.c8_lead_abs)
# Current actions are not training data until hand end; repeated likelihood
# evaluation cannot learn from an action under inference. Fixed candidate
# rows also isolate action rank from changes in future public dead cards.
learned=[(tuple(p1.counts['position_lead',st,i]),tuple(p1.recent['position_lead',st,i]))
         for st in (3,4) for i in (0,1)]
hist=check_path(3,1)+bet_path(4,1)
a=new.action_weights(state(hist),p1,pairs)
b=new.action_weights(state(hist),p1,pairs)
later=new.action_weights(state(hist,board+['2h']),p1,pairs)
assert a==b==later
assert learned==[(tuple(p1.counts['position_lead',st,i]),tuple(p1.recent['position_lead',st,i]))
                 for st in (3,4) for i in (0,1)]
print('PASS: repeated current-action queries do not update learned position counts; no fifth-card rank leakage')

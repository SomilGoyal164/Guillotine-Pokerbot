"""Replay personal ladder TELL histories against two river policies.
Run in kit root with work and bots on PYTHONPATH, after supplying competition logs.
Never include any logs in the submission.
"""
from pathlib import Path
from random import Random
from collections import Counter, defaultdict
from argparse import ArgumentParser

from pkbot import rules, tell, PokerState, GameInfo
from pkbot.hands import score
from pkbot.runner import encode
from engine.view import view, result
import guillotine_v1 as v1
import guillotine_v2 as v2


def move(action):
    args=encode(action)
    return rules.Action(args.pop("action"),**args)


def replay(path, name):
    m = tell.load(path)
    seats = [x for x in "ab" if name in m.header[x]]
    assert len(seats)==1
    seat=seats[0]
    other=rules.other(seat)
    mid=m.header['match']
    p, p1 = v2.Profile(), v1.Profile()
    rng = Random(441)
    bank = 0
    counts=Counter()
    def act(which):
        return rules.Action('keep') if which=='k' else rules.Action('sacrifice',card=which)
    for h in m.hands:
        first=h.holes['a']+h.holes['b']+h.board
        deck=tuple(first+[c for c in rules.DECK if c not in first])
        hand=rules.new_hand(rules.Game(), h.button.lower(),deck)
        river=v2.River()
        info=GameInfo(bank,30,h.hand)
        for seg in h.segments:
            if seg.kind=='guillotine':
                s=PokerState(view(hand,seat,h.hand,bank,30000))
                ac=move(river.decide(s,p,rng,1,float('inf')))
                assert rules.is_legal(hand,seat,ac)
                assert ac == act(getattr(seg,seat))
                counts["sacrifice_phase"]+=1
                hand=rules.apply_guillotine(hand,{u:act(getattr(seg,u)) for u in "ab"})
                continue
            for x in seg.actions:
                if hand.street in (0,5) and x.by==seat:
                    s=PokerState(view(hand,seat,h.hand,bank,30000))
                    if hand.street==0 and not s.is_bb and sum(e['action']=='raise' for e in s.history)==2:
                        now=move(v2.preflop(s,p,rng))
                        assert rules.is_legal(hand,seat,now)
                        counts['3bet']+=1
                        counts['old3fold']+=int(x.action=='fold')
                        counts['new3fold']+=int(now.kind=='fold')
                    if hand.street==5 and s.cost_to_call:
                        eq = river.outcome(s)
                        was=move(v1.betting(s,p1,rng,*eq))
                        assert was.kind==x.action
                        now=move(v2.betting(s,p,rng,*eq,info=info))
                        assert rules.is_legal(hand,seat,now)
                        counts['responses']+=1
                        if x.action=='call':
                            counts['old_calls']+=1
                        if 'raise' in (x.action,now.kind):
                            counts['involving_raises']+=1
                            counts['raise_changes']+=int(x.action!=now.kind)
                        else:
                            # Use the hidden cards only after both bot decisions.
                            # Calling here ends all betting. The payoff vs folding is exact.
                            mine=score(hand.holes[seat]+hand.board)
                            theirs=score(hand.holes[other]+hand.board)
                            actual=(mine>theirs)+.5*(mine==theirs)
                            delta=int(actual*(s.pot+s.cost_to_call)-s.cost_to_call)
                            diff=delta*((now.kind=='call')-(x.action=='call'))
                            if x.action!=now.kind:
                                counts[x.action+'_to_'+now.kind]+=1
                                counts['diff']+=diff
                                counts['saved' if diff>0 else 'missed']+=diff
                            if s.cost_to_call > 2*(s.pot-s.cost_to_call):
                                counts['over_diff']+=diff
                                for k,choice in [('old',x.action),('new',now.kind)]:
                                    if choice=='call':
                                        counts[k+'_over_call']+=1
                                        counts[k+'_over_net']+=delta
                                        counts[k+'_over_win']+=int(actual==1)
                hand=rules.apply_bet(hand,rules.Action(x.action,to=x.to))
        assert hand.phase=='over'
        bank+=hand.net[seat]
        final=PokerState(view(hand,seat,h.hand,bank,30000,asking=False),result(hand,seat))
        p.update(final,river.predictions)
        p1.update(final,river.predictions)
        assert p.policies==p1.policies
        counts['hands']+=1
    assert bank==m.footer['net'][seat]
    print(mid,bank,counts['responses'],counts['call_to_fold'],counts['fold_to_call'],counts['diff'],counts['over_diff'],flush=True)
    return counts,bank

if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('player',help='Part of your own name as it appears in TELL headers')
    args=parser.parse_args()
    total=Counter()
    group=defaultdict(Counter)
    print('match v1_net responses call_to_fold fold_to_call delta over_delta')
    for path in sorted(args.folder.glob('*.gz')):
        counts,net=replay(path,args.player)
        total.update(counts)
        group['winning' if net>0 else 'losing'].update(counts)
        group['improves' if counts['diff']>0 else 'worse' if counts['diff']<0 else 'same'].update(matches=1)
    for k,stats in group.items():print(k,dict(stats))
    print('total',dict(total))

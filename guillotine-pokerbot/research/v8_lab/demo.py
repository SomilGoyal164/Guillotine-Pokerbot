"""Three reproducible, illustrative hands. These are NOT performance tests.

Each example starts with a synthetic history of 44 folds in 55 opportunities.
The opponent limps or calls preflop, checks when first and calls early bets.
The scripted line stops at the river decision. V8 sees only its PokerState.
"""
from test_v8 import b, r, step, deal, state, offered, as_action, KEEP, INFO, folds


def trace(kind, turn, seed):
    m = b.MyBot()
    m.rng.seed(seed)
    m.plan_rng.seed(seed+900)
    button = 'b' if kind=='board' else 'a'
    cards = f'2c 4d Qs Qh 7s 8h 9c {turn} 3h'
    h = r.new_hand(r.Game(),button,deal(cards))
    m.on_hand_start(INFO,state(h))
    folds(m.profile)
    rows=[]
    while h.phase!='over':
        if h.phase=='guillotine' or h.to_act=='a':
            a=as_action(m.get_move(INFO,state(h)))
            assert r.is_legal(h,'a',a)
            rows.append(dict(street=state(h).street, board=' '.join(h.board), pot=h.pot,
                             action=a.kind, amount=a.to, plan=m.plan.last,
                             represented=m.plan.pair, cut=h.cut))
            if h.phase=='guillotine':
                h=offered(h,a,KEEP)
                continue
            if h.street==5:
                break
            h=r.apply_bet(h,a)
        else:
            h=step(h,'call' if r.cost_to_call(h,'b') else 'check')
    return rows


if __name__=='__main__':
    for mode,turn,seed in [('premium','Kd',31),('board','Kd',3),('board','5d',3)]:
        print('Real hand 2c 4d, turn',turn,'mode',mode)
        for row in trace(mode,turn,seed):
            print(row)

'''
What one bot sees: the `view` object of contracts/bot-view.md, built from a
rules.Hand for one seat. Nothing the opponent chose in the guillotine phase is
in rules.Hand's history until both have chosen, so it can't leak here.
'''
from . import rules

SEAT_LETTER = {'a': 'A', 'b': 'B'}


def view(hand, seat, hand_no, bankroll, bank_ms, asking=True):
    '''
    The view for `seat`. `bankroll` is this seat's net chips over completed
    hands (in hand_end, counting this one); `bank_ms` its time left.
    `asking` is false for hand_start, which shows no legal actions.
    '''
    opp = rules.other(seat)
    bounds = rules.raise_bounds(hand, seat) if asking else None
    return {
        'hand': hand_no,
        'hands': hand.game.hands,
        'seat': SEAT_LETTER[seat],
        'button': hand.button == seat,
        'street': hand.street,
        'phase': hand.phase,
        'board': list(hand.board),
        'doomed_card': hand.doomed,
        'cut_card': hand.cut,
        'my_cards': list(hand.holes[seat]),
        'my_sacrificed_card': hand.sacrificed[seat],
        'opp_sacrificed_card': hand.sacrificed[opp],
        'my_stack': hand.behind(seat),
        'opp_stack': hand.behind(opp),
        'my_wager': hand.wager[seat],
        'opp_wager': hand.wager[opp],
        'pot': hand.pot,
        'cost_to_call': rules.cost_to_call(hand, seat),
        'legal_actions': rules.legal_actions(hand, seat) if asking else [],
        'raise_bounds': {'min': bounds[0], 'max': bounds[1]} if bounds else None,
        'history': [_entry(e, seat, hand) for e in hand.history],
        'bankroll': bankroll,
        'time_bank_ms': bank_ms,
    }


def _entry(e, seat, hand):
    out = {'street': e['street'], 'by': 'me' if e['seat'] == seat else 'opp', 'action': e['action']}
    if 'to' in e:
        out['to'] = e['to']
    # When both sacrifice, the sacrifices cancel and the cards stay in the
    # hand, so a bot never learns which card the opponent offered.
    if 'card' in e and (e['seat'] == seat or hand.sacrificed[e['seat']]):
        out['card'] = e['card']
    # A bot never learns why the opponent's action was forced.
    if e.get('forced') and e['seat'] == seat:
        out['forced'] = e['forced']
    return out


def result(hand, seat):
    '''
    hand_end's `result` for `seat`, once the hand is over.
    '''
    opp = rules.other(seat)
    return {
        'delta': hand.net[seat],
        'ended_by': 'showdown' if hand.showdown else 'fold',
        'opp_cards': list(hand.holes[opp]) if hand.showdown else None,
    }

'''
What a bot is given: GameInfo (the match so far) and PokerState (this hand
right now), both built from the engine's view (contracts/bot-view.md).
'''
from collections import namedtuple

from .actions import BY_NAME

GameInfo = namedtuple('GameInfo', ['bankroll', 'time_bank', 'round_num'])
GameInfo.__doc__ = '''
bankroll: your net chips over the hands before this one (in on_hand_end, counting it)
time_bank: seconds of thinking time you have left for the match
round_num: this hand's number, 1 to the match's hand count
'''

STREET_NAMES = {0: 'pre-flop', 3: 'flop', 4: 'turn', 5: 'river'}


def street_name(cards, phase=None):
    return 'guillotine' if phase == 'guillotine' else STREET_NAMES[cards]


class PokerState:
    '''
    One hand as your bot sees it. Cards are strings like 'As' or 'Td'.

    street            'pre-flop', 'flop', 'turn', 'guillotine' (the river is dealt and both
                      choose keep or sacrifice), then 'river' (the last betting round)
    street_cards      board cards dealt so far: 0, 3, 4 or 5 (a cut card still counts)
    phase             'bet', 'guillotine' (keep, or give up a hole card to save the doomed
                      card) or 'over'
    is_terminal       True in on_hand_end
    my_hand           your hole cards: 2, or 1 after you sacrificed
    board             the board in play, in deal order: 5 cards in the guillotine phase,
                      4 after the doomed card is cut, 5 if it was saved
    doomed_card       the river's doomed card (the highest board card, the first dealt on
                      a tie), from the guillotine phase on; else None
    cut_card          the doomed card once cut (both kept, or both sacrificed), else None
    my_sacrificed_card, opp_sacrificed_card
                      the card each player gave up this hand, or None (the opponent's
                      shows only after both have chosen; when both sacrifice, the
                      sacrifices cancel, both stay None and the doomed card is cut)
    opp_revealed_cards
                      the opponent's hole cards at a showdown, in on_hand_end (else empty)
    my_chips, opp_chips   chips behind (not yet in the pot)
    my_wager, opp_wager   chips put in this betting round
    pot               all chips in the pot this hand
    cost_to_call      chips you need to put in to call
    is_bb             True when you are the big blind (the opponent has the button)
    legal_actions     set of action classes you may return now
    raise_bounds      (min, max) amounts for ActionRaise; (0, 0) when you can't raise
    payoff            chips you won (+) or lost (-) this hand, in on_hand_end (else 0)
    history           this hand's actions so far: dicts with street (a name, as above),
                      street_cards, by ('me' or 'opp'), action, and to (blind, call,
                      raise) or card (sacrifice); keep and sacrifice entries are on the
                      river (street_cards 5) and appear only once both have chosen
    view              the engine's message as sent, for anything not above
    '''

    def __init__(self, view, result=None):
        self.view = view
        self.street_cards = view['street']
        self.street = street_name(self.street_cards, view['phase'])
        self.phase = view['phase']
        self.is_terminal = view['phase'] == 'over'
        self.my_hand = list(view['my_cards'])
        self.board = list(view['board'])
        self.doomed_card = view['doomed_card']
        self.cut_card = view['cut_card']
        self.my_sacrificed_card = view['my_sacrificed_card']
        self.opp_sacrificed_card = view['opp_sacrificed_card']
        self.opp_revealed_cards = list((result or {}).get('opp_cards') or [])
        self.my_chips = view['my_stack']
        self.opp_chips = view['opp_stack']
        self.my_wager = view['my_wager']
        self.opp_wager = view['opp_wager']
        self.pot = view['pot']
        self.cost_to_call = view['cost_to_call']
        self.is_bb = not view['button']
        self.legal_actions = {BY_NAME[a] for a in view['legal_actions'] if a in BY_NAME}
        bounds = view['raise_bounds']
        self.raise_bounds = (bounds['min'], bounds['max']) if bounds else (0, 0)
        self.payoff = (result or {}).get('delta', 0)
        self.history = [{**e, 'street': street_name(e['street']), 'street_cards': e['street']}
                        for e in view['history']]

    def can_act(self, action_cls):
        '''
        True if `action_cls` (ActionRaise, ActionKeep, ...) is legal now.
        '''
        return action_cls in self.legal_actions

    def __repr__(self):
        return (f'PokerState(street={self.street!r}, phase={self.phase!r}, my_hand={self.my_hand}, '
                f'board={self.board}, pot={self.pot}, cost_to_call={self.cost_to_call})')

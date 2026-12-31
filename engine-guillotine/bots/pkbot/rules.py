'''
Guillotine Hold'em: the only implementation of the game (VARIANT.md).
The engine runs it (as engine.rules, the same module) and bots can import
it to simulate: `from pkbot import rules`.

Everything here is a pure function of immutable values. A hand is a `Hand`;
`apply_bet` and `apply_guillotine` return a new `Hand` and never change the
one they were given, so bots can simulate from any state safely.

Seats are 'a' and 'b'. Cards are two characters, rank `23456789TJQKA` then
suit `cdhs`. A hand waits on one of three things, given by `hand.phase`:
  'bet'         `hand.to_act` must bet (apply_bet)
  'guillotine'  both seats choose at once: keep, or sacrifice a hole card
                (apply_guillotine)
  'over'        chips have moved; `hand.net` holds the result

The river is dealt with no betting before the guillotine phase. Its doomed
card (the highest board card, the first dealt on a tie) is cut from the
board unless a player sacrifices a hole card, which saves it for both.
The river's betting round, the last, comes after.
'''
import hashlib
from dataclasses import dataclass, replace
from types import MappingProxyType

RANKS = '23456789TJQKA'
SUITS = 'cdhs'
DECK = tuple(r + s for r in RANKS for s in SUITS)
DECK_SET = frozenset(DECK)
SEATS = ('a', 'b')
RIVER = 5   # board cards once the river is dealt

FOLD, CHECK, CALL, RAISE, KEEP, SACRIFICE = 'fold', 'check', 'call', 'raise', 'keep', 'sacrifice'


def other(seat):
    return 'b' if seat == 'a' else 'a'


def rank(card):
    return RANKS.index(card[0])


def doomed_card(board):
    '''
    The highest-ranked card of `board` (ace high), the first dealt on a tie.
    `board` is in deal order, flop cards as dealt.
    '''
    best = board[0]
    for card in board[1:]:
        if rank(card) > rank(best):   # strictly higher, so a tie keeps the earlier card
            best = card
    return best


@dataclass(frozen=True)
class Game:
    hands: int = 1000
    stack: int = 5000
    sb: int = 10
    bb: int = 20

    def __post_init__(self):
        if not 0 < self.sb <= self.bb <= self.stack:
            raise ValueError('need 0 < sb <= bb <= stack')


@dataclass(frozen=True)
class Action:
    kind: str
    to: int | None = None      # raise: total wager for the round
    card: str | None = None    # sacrifice: the hole card given up


@dataclass(frozen=True)
class Hand:
    game: Game
    button: str                # seat with the button: posts the small blind, acts first pre-flop
    holes: dict                # seat -> tuple of remaining hole cards (all dicts here are read-only)
    deck: tuple                # board cards still to come, in deal order
    board: tuple = ()          # the board in play, in deal order: 4 cards once the doomed card is cut
    dealt_board: tuple = ()    # every board card dealt, in deal order, a cut card included
    phase: str = 'bet'
    to_act: str | None = None
    put: dict = None           # seat -> chips in the pot this hand
    wager: dict = None         # seat -> chips put in this betting round
    acted: int = 0             # actions so far this betting round
    sacrificed: dict = None    # seat -> card given up (taken), or None
    doomed: str | None = None  # the river's doomed card, from the guillotine phase on
    cut: str | None = None     # the doomed card if it was cut (nobody's sacrifice taken), else None
    history: tuple = ()        # dicts: street, seat, action, and to / card / forced
    net: dict | None = None    # seat -> chips won (+) or lost (-), once over
    showdown: bool = False
    dealt: dict | None = None  # seat -> the two hole cards as dealt (for logs)

    def __post_init__(self):
        # Read-only views, so a bot simulating from this state can't change it
        # or the states it shares dicts with.
        for name in ('holes', 'put', 'wager', 'sacrificed', 'net', 'dealt'):
            value = getattr(self, name)
            if value is not None and type(value) is not MappingProxyType:
                object.__setattr__(self, name, MappingProxyType(dict(value)))
        if not all(type(e) is MappingProxyType for e in self.history):
            object.__setattr__(self, 'history', tuple(
                e if type(e) is MappingProxyType else MappingProxyType(dict(e)) for e in self.history))

    @property
    def street(self):
        '''
        Board cards dealt so far: 0, 3, 4 or 5 (a cut card still counts).
        '''
        return len(self.dealt_board)

    @property
    def pot(self):
        return self.put['a'] + self.put['b']

    def behind(self, seat):
        return self.game.stack - self.put[seat]


# --- dealing ------------------------------------------------------------------


def shuffled_deck(match_seed, hand_no):
    '''
    Hand `hand_no`'s deck, from an RNG seeded by (match_seed, hand_no) only.
    '''
    # Fisher-Yates over a SHAKE-256 byte stream, not random.shuffle, whose
    # output Python doesn't promise to keep the same across versions.
    shake = hashlib.shake_256(f'{match_seed}:{hand_no}'.encode())
    stream, pos = shake.digest(128), 0
    deck = list(DECK)
    for i in range(len(deck) - 1, 0, -1):
        shift = 8 - (i + 1).bit_length()
        while True:  # rejection sampling: j uniform in 0..i, one byte per try
            if pos == len(stream):
                stream = shake.digest(2 * len(stream))  # the same bytes, extended
            j = stream[pos] >> shift
            pos += 1
            if j <= i:
                break
        deck[i], deck[j] = deck[j], deck[i]
    return tuple(deck)


def button_for(hand_no):
    '''
    Seats alternate the button every hand: A on odd hands, B on even.
    '''
    return 'a' if hand_no % 2 == 1 else 'b'


def new_hand(game, button, deck):
    '''
    Deals from `deck` (A's two hole cards, B's two, then the board in order)
    and posts the blinds. The button acts first pre-flop.
    '''
    if len(deck) != len(DECK) or set(deck) != DECK_SET:
        raise ValueError('deck must hold all 52 cards once each')
    if button not in SEATS:
        raise ValueError(f'bad button {button!r}')
    big = other(button)
    hand = Hand(
        game=game, button=button,
        holes={'a': tuple(deck[0:2]), 'b': tuple(deck[2:4])},
        dealt={'a': tuple(deck[0:2]), 'b': tuple(deck[2:4])},
        deck=tuple(deck[4:]),
        to_act=button,
        put={button: game.sb, big: game.bb},
        wager={button: game.sb, big: game.bb},
        sacrificed={'a': None, 'b': None},
        history=({'street': 0, 'seat': button, 'action': 'blind', 'to': game.sb},
                 {'street': 0, 'seat': big, 'action': 'blind', 'to': game.bb}),
    )
    if hand.behind('a') == 0 and hand.behind('b') == 0:
        return _after_round(hand)  # both all in from the blinds: nobody can act
    return hand


# --- what is legal ------------------------------------------------------------


def cost_to_call(hand, seat):
    if hand.phase != 'bet':
        return 0
    return max(0, min(hand.wager[other(seat)] - hand.wager[seat], hand.behind(seat)))


def raise_bounds(hand, seat):
    '''
    (min, max) legal `to` for a raise, or None when raising isn't legal.
    '''
    if hand.phase != 'bet' or hand.to_act != seat:
        return None
    cost = cost_to_call(hand, seat)
    opp = other(seat)
    if hand.behind(opp) == 0 or hand.behind(seat) <= cost:
        return None
    hi = hand.wager[seat] + min(hand.behind(seat), hand.behind(opp) + cost)
    lo = min(hi, hand.wager[seat] + cost + max(cost, hand.game.bb))
    return lo, hi


def sacrificable(hand, seat):
    '''
    The cards `seat` may sacrifice: either hole card, in a guillotine phase.
    '''
    if hand.phase != 'guillotine':
        return ()
    return tuple(hand.holes[seat])


def legal_actions(hand, seat):
    if hand.phase == 'guillotine':
        return [KEEP, SACRIFICE]
    if hand.phase != 'bet' or hand.to_act != seat:
        return []
    acts = [FOLD, CALL] if cost_to_call(hand, seat) > 0 else [CHECK]
    if raise_bounds(hand, seat):
        acts.append(RAISE)
    return acts


def is_legal(hand, seat, action):
    # Derived from legal_actions, so bots are never told one thing and held to another.
    if not isinstance(action, Action) or action.kind not in legal_actions(hand, seat):
        return False
    if action.kind == RAISE:
        lo, hi = raise_bounds(hand, seat)
        return type(action.to) is int and lo <= action.to <= hi
    if action.kind == SACRIFICE:
        return type(action.card) is str and action.card in sacrificable(hand, seat)
    return True


def default_action(hand, seat):
    '''
    What the engine plays for an illegal, late or missing reply: keep in a
    guillotine phase, else check if legal, else fold.
    '''
    if hand.phase == 'guillotine':
        return Action(KEEP)
    return Action(CHECK) if cost_to_call(hand, seat) == 0 else Action(FOLD)


def coerce(hand, seat, action, forced=None):
    '''
    The action the engine plays and its forced letter: the bot's own action if
    legal, else the default with 'i' (or the `forced` letter given, for 't'/'x').
    '''
    if forced is None and is_legal(hand, seat, action):
        return action, None
    return default_action(hand, seat), forced or 'i'


# --- playing ------------------------------------------------------------------


def _entry(hand, seat, action, forced, **extra):
    entry = {'street': hand.street, 'seat': seat, 'action': action, **extra}
    if forced:
        entry['forced'] = forced
    return entry


def play_bet(hand, action, forced=None):
    '''
    What the engine calls with a bot's reply: the seat to act plays `action`
    if it is legal and not `forced`, else the default (see `coerce`).
    '''
    if hand.phase != 'bet':
        raise ValueError('not a betting round')
    return _bet(hand, *coerce(hand, hand.to_act, action, forced))


def play_guillotine(hand, choices, forced=None):
    '''
    `apply_guillotine` for bots' replies: each choice is coerced first.
    '''
    if hand.phase != 'guillotine':
        raise ValueError('not a guillotine phase')
    forced = forced or {}
    played = {s: coerce(hand, s, choices.get(s), forced.get(s)) for s in SEATS}
    return _guillotine(hand, {s: p[0] for s, p in played.items()}, {s: p[1] for s, p in played.items()})


def apply_bet(hand, action, forced=None):
    '''
    The seat to act plays `action`, which must be legal: for simulations and
    replays. Raises ValueError otherwise.
    '''
    if hand.phase != 'bet' or not is_legal(hand, hand.to_act, action):
        raise ValueError(f'illegal action {action} for seat {hand.to_act}')
    return _bet(hand, action, forced)


def _bet(hand, action, forced):
    seat = hand.to_act
    opp = other(seat)
    put, wager = dict(hand.put), dict(hand.wager)
    extra = {}
    if action.kind == FOLD:
        hand = replace(hand, history=hand.history + (_entry(hand, seat, FOLD, forced),))
        return _end(hand, winner=opp)
    if action.kind == CALL:
        add = cost_to_call(hand, seat)
        put[seat] += add
        wager[seat] += add
        extra = {'to': wager[seat]}
    elif action.kind == RAISE:
        put[seat] += action.to - wager[seat]
        wager[seat] = action.to
        extra = {'to': action.to}
    hand = replace(hand, put=put, wager=wager, acted=hand.acted + 1, to_act=opp,
                   history=hand.history + (_entry(hand, seat, action.kind, forced, **extra),))
    closed = hand.acted >= 2 and wager['a'] == wager['b']
    if action.kind == CALL and (hand.behind('a') == 0 or hand.behind('b') == 0):
        closed = True
    return _after_round(hand) if closed else hand


def apply_guillotine(hand, choices, forced=None):
    '''
    Both seats' choices at once: `choices` maps seat -> Action (keep or
    sacrifice), which must be legal. `forced` maps seat -> letter.
    '''
    if hand.phase != 'guillotine':
        raise ValueError('not a guillotine phase')
    for seat in SEATS:
        if not is_legal(hand, seat, choices.get(seat)):
            raise ValueError(f'illegal choice {choices.get(seat)} for seat {seat}')
    return _guillotine(hand, choices, forced or {})


def _guillotine(hand, choices, forced):
    holes, sacrificed, entries = dict(hand.holes), dict(hand.sacrificed), []
    for seat in SEATS:
        action = choices[seat]
        if action.kind == SACRIFICE:
            entries.append(_entry(hand, seat, SACRIFICE, forced.get(seat), card=action.card))
        else:
            entries.append(_entry(hand, seat, KEEP, forced.get(seat)))
    givers = [s for s in SEATS if choices[s].kind == SACRIFICE]
    board, cut = hand.board, None
    if len(givers) == 1:
        # One sacrifice saves the doomed card. The sacrificed card leaves the
        # hand: not onto the board, not back in the deck.
        seat, card = givers[0], choices[givers[0]].card
        holes[seat] = tuple(c for c in holes[seat] if c != card)
        sacrificed[seat] = card
    else:
        # Both kept, or both sacrificed (the sacrifices cancel and both keep
        # their cards): the doomed card is cut, for good.
        board, cut = tuple(c for c in board if c != hand.doomed), hand.doomed
    hand = replace(hand, holes=holes, sacrificed=sacrificed, board=board, cut=cut,
                   history=hand.history + tuple(entries))
    return _start_round(hand)


def _start_round(hand):
    '''
    Opens a post-flop betting round (the seat without the button acts first),
    or skips it when someone is all in.
    '''
    hand = replace(hand, phase='bet', wager={'a': 0, 'b': 0}, acted=0,
                   to_act=other(hand.button))
    if hand.behind('a') == 0 or hand.behind('b') == 0:
        return _after_round(hand)
    return hand


def _after_round(hand):
    '''
    A betting round has closed (or was skipped): deal on, open the
    guillotine phase, or show down after the river's round.
    '''
    if hand.street == 0:
        return _start_round(_deal(hand, 3))
    if hand.street == 3:
        return _start_round(_deal(hand, 1))
    if hand.street == 4:
        # The river: no betting until both have chosen, all in or not.
        hand = _deal(hand, 1)
        return replace(hand, phase='guillotine', to_act=None, wager={'a': 0, 'b': 0}, acted=0,
                       doomed=doomed_card(hand.board))
    return _end(hand, winner=None)


def _deal(hand, n):
    cards = hand.deck[:n]
    return replace(hand, board=hand.board + cards, dealt_board=hand.dealt_board + cards, deck=hand.deck[n:])


def _end(hand, winner):
    '''
    Moves the chips. `winner` is the seat that didn't fold, or None for a
    showdown, scored with pkbot.hands.score (higher is better) on each
    player's remaining hole cards plus the board in play.
    '''
    showdown = winner is None
    if showdown:
        sa = _score(list(hand.holes['a']) + list(hand.board))
        sb = _score(list(hand.holes['b']) + list(hand.board))
        winner = None if sa == sb else ('a' if sa > sb else 'b')
    if winner is None:
        # Both put in the same amount at a showdown, so a split has no odd chip.
        net = {'a': 0, 'b': 0}
    else:
        net = {winner: hand.put[other(winner)], other(winner): -hand.put[other(winner)]}
    return replace(hand, phase='over', to_act=None, net=net, showdown=showdown)


def _score(cards):
    # Imported here so rules loads without eval7.
    from .hands import score
    return score(cards)

'''
Writes TELL v2 (TELL.md; the rules pinned in contracts/tell-golden/README.md):
one header line, two name lines, one line per hand, a footer.

    with open(path, 'w', encoding='utf-8', newline='\\n') as f:
        log = TellWriter(f, match='m_81234', game=game, names=('A name', 'B name'))
        result = run_match(..., on_hand=log.hand)
        log.finish(result.stats())

Lines are written as hands finish, so a match cut short leaves a file with
no footer, which readers take as unfinished.
'''
from . import rules

VERSION = 2
SEAT_LETTER = {'a': 'A', 'b': 'B'}
BET_TOKEN = {rules.FOLD: 'f', rules.CHECK: 'k', rules.CALL: 'c'}


def fields(pairs):
    '''
    `key=value` fields: ints as they are, {a, b} dicts as `A,B`, text as is.
    '''
    out = []
    for key, value in pairs:
        if value is None:
            continue
        if isinstance(value, dict):
            value = f"{value['a']},{value['b']}"
        value = str(value)
        if not value or any(c.isspace() for c in value):
            raise ValueError(f'TELL field {key}={value!r}: values have no spaces')
        out.append(f'{key}={value}')
    return ' '.join(out)


def _forced(entry):
    return f"!{entry['forced']}" if entry.get('forced') else ''


def _bet_token(entry):
    if entry['action'] == rules.RAISE:
        return f"r{entry['to']}{_forced(entry)}"
    return BET_TOKEN[entry['action']] + _forced(entry)


def actions(hand):
    '''
    The actions field: one segment per street, the guillotine segment between
    the turn's and the river's betting segments, empty segments for skipped
    betting rounds.
    '''
    by_street = {}
    for e in hand.history:
        if e['action'] != 'blind':
            by_street.setdefault(e['street'], []).append(e)
    segments = []
    for street in [0, *range(3, hand.street + 1)]:
        entries = by_street.get(street, [])
        choice = {e['seat']: e for e in entries if e['action'] in (rules.KEEP, rules.SACRIFICE)}
        if choice:
            segments.append(guillotine(hand, choice))
        segments.append(''.join(_bet_token(e) for e in entries if e['action'] in BET_TOKEN or e['action'] == rules.RAISE))
    return '/'.join(segments)


def guillotine(hand, choice):
    '''
    `x<A>,<B>` then `-<card>` (the doomed card, cut) or `+<card>` (saved):
    `xk,k-Kh`, `xk,9h+Kh`.
    '''
    picks = ','.join((choice[s]['card'] if choice[s]['action'] == rules.SACRIFICE else 'k') + _forced(choice[s])
                     for s in rules.SEATS)
    return f"x{picks}{'-' if hand.cut else '+'}{hand.doomed}"


def board(cards):
    '''
    Flop as one group, then each later card on its own: `2c7d9h Ks 3s`.
    '''
    cards = list(cards)
    return ' '.join(([''.join(cards[:3])] if cards else []) + cards[3:])


def hand_line(hand_no, hand, time_ms):
    holes = ' '.join(''.join(hand.dealt[s]) for s in rules.SEATS)
    return '\t'.join([str(hand_no), SEAT_LETTER[hand.button], holes, actions(hand), board(hand.dealt_board),
                      f"{hand.net['a']:+d}", f"{time_ms['a']},{time_ms['b']}"])


def clean_name(name):
    # A name never holds a tab or newline (TELL.md, Structure 2).
    return ' '.join(str(name).split()) or '?'


class TellWriter:
    '''
    Writes to the text file `out` as the match goes. Optional header keys:
    phase, started, versions ({a, b}), seed (admin copies only).
    '''

    def __init__(self, out, match, game, names, engine=None, phase=None, started=None, versions=None, seed=None):
        from .engine import ENGINE_VERSION
        if len(names) != 2:
            raise ValueError('TellWriter needs two names, A then B')
        self.out = out
        head = fields([('match', match), ('engine', engine or ENGINE_VERSION), ('hands', game.hands),
                       ('stack', game.stack), ('sb', game.sb), ('bb', game.bb), ('phase', phase),
                       ('started', started), ('versions', versions), ('seed', seed)])
        self._write(f'#!tell {VERSION} {head}')
        for seat, name in zip(rules.SEATS, names):
            self._write(f'#{seat} {clean_name(name)}')

    def _write(self, line):
        self.out.write(line + '\n')
        self.out.flush()

    def hand(self, hand_no, hand, time_ms):
        '''
        One finished hand: matches run_match's `on_hand`.
        '''
        self._write(hand_line(hand_no, hand, time_ms))

    def finish(self, stats):
        '''
        The footer, from MatchResult.stats().
        '''
        self._write('#= ' + fields([(k, stats[k]) for k in ('net', 'hands', 'showdowns', 'time_ms', 'illegal',
                                                            'timeouts', 'cuts', 'sacrifices')]))

'''
Reads TELL match logs (`.tell`, or `.tell.gz` as downloaded from the site).

    from pkbot import tell
    match = tell.load('logs/m_81234.tell')
    for hand in match.hands:
        for seg in hand.segments:
            for a in seg.actions:              # betting segments
                print(hand.hand, a.by, a.action, a.to)
    tell.summary('logs/m_81234.tell')          # the footer: {'net': {'a': .., 'b': ..}, ...}

Seats are 'a' and 'b' (A and B in the file); every betting action has its
actor in `by`, filled in here, since the file leaves it out.
'''
import gzip
import re
from dataclasses import asdict, dataclass, field

from .rules import DECK_SET, doomed_card, other

VERSION = 2
BET_TOKEN = re.compile(r'(f|k|c|r\d+)(?:!([itx]))?')
GUILLOTINE = re.compile(r'^x(k|[2-9TJQKA][cdhs])(?:!([itx]))?,(k|[2-9TJQKA][cdhs])(?:!([itx]))?([-+])([2-9TJQKA][cdhs])$')
BET_NAMES = {'f': 'fold', 'k': 'check', 'c': 'call'}


class TellError(ValueError):
    pass


@dataclass
class Action:
    action: str                  # 'fold', 'check', 'call' or 'raise'
    by: str                      # 'a' or 'b'
    to: int | None = None        # raise: the total wager for the street
    forced: str | None = None    # 'i' illegal, 't' out of time, 'x' crashed: the engine acted


@dataclass
class Segment:
    kind: str                                      # 'bet' or 'guillotine'
    actions: list = field(default_factory=list)    # bet: Actions in order
    a: str | None = None                           # guillotine: 'k' (keep) or the card A sacrificed
    b: str | None = None
    forced: dict = field(default_factory=dict)     # guillotine: seat -> forced letter or None
    doomed: str | None = None                      # guillotine: the doomed card
    cut: bool | None = None                        # guillotine: True if it was cut (both kept, or both sacrificed)


@dataclass
class Hand:
    hand: int
    button: str                  # 'A' or 'B'
    holes: dict                  # seat -> two cards as dealt ('??' where hidden)
    segments: list
    board: list                  # every board card dealt, in deal order (a cut card included)
    net: int                     # chips A won (B's is -net)
    time_ms: dict                # seat -> thinking time this hand

    def as_dict(self):
        '''
        The canonical form of contracts/tell-golden/*.expected.json.
        '''
        segs = []
        for s in self.segments:
            if s.kind == 'guillotine':
                segs.append({'kind': 'guillotine', 'a': s.a, 'b': s.b, 'forced': dict(s.forced),
                             'doomed': s.doomed, 'cut': s.cut})
            else:
                segs.append({'kind': 'bet', 'actions': [
                    {k: v for k, v in asdict(a).items() if v is not None} for a in s.actions]})
        return {'hand': self.hand, 'button': self.button, 'holes': self.holes, 'segments': segs,
                'board': self.board, 'net': self.net, 'time_ms': self.time_ms}

    @property
    def guillotine(self):
        '''
        The guillotine segment, or None if the hand ended before the river.
        '''
        return next((s for s in self.segments if s.kind == 'guillotine'), None)

    @property
    def final_board(self):
        '''
        The board the hand was scored on: without the cut card, if one was cut.
        '''
        g = self.guillotine
        return [c for c in self.board if not (g and g.cut and c == g.doomed)]


@dataclass
class Match:
    header: dict                 # header fields, plus 'a' and 'b': the names
    hands: list
    footer: dict | None          # None: the match didn't finish


def parse_fields(text):
    '''
    `key=value` fields: integers, A,B pairs as {'a', 'b'}, anything else text.
    '''
    out = {}
    for item in text.split(' '):
        m = re.match(r'^([a-z_]+)=(\S+)$', item)
        if not m:
            raise TellError(f'bad field {item!r}')
        key, value = m.groups()
        if re.match(r'^[+-]?\d+$', value):
            out[key] = int(value)
        elif re.match(r'^[+-]?\d+,[+-]?\d+$', value):
            a, b = value.split(',')
            out[key] = {'a': int(a), 'b': int(b)}
        else:
            out[key] = value
    return out


def _cards(text):
    cards = [text[i:i + 2] for i in range(0, len(text), 2)]
    if not all(c in DECK_SET or c == '??' for c in cards):
        raise TellError(f'bad cards {text!r}')
    return cards


def _segment(text, actor):
    if text.startswith('x'):
        m = GUILLOTINE.match(text)
        if not m:
            raise TellError(f'bad guillotine segment {text!r}')
        a, fa, b, fb, mark, doomed = m.groups()
        cut = mark == '-'
        if cut != ((a == 'k') == (b == 'k')):
            raise TellError(f'guillotine segment {text!r}: the doomed card is cut unless exactly one sacrifices')
        return Segment('guillotine', a=a, b=b, forced={'a': fa, 'b': fb}, doomed=doomed, cut=cut)
    seg, pos = Segment('bet'), 0
    while pos < len(text):
        m = BET_TOKEN.match(text, pos)
        if not m:
            raise TellError(f'bad action at {text[pos:]!r}')
        token, forced = m.groups()
        if token.startswith('r'):
            seg.actions.append(Action('raise', actor, to=int(token[1:]), forced=forced))
        else:
            seg.actions.append(Action(BET_NAMES[token], actor, forced=forced))
        actor = other(actor)
        pos = m.end()
    return seg


def parse_hand(line):
    '''
    One hand line.
    '''
    f = line.split('\t')
    if len(f) != 7:
        raise TellError(f'hand line has {len(f)} fields, not 7')
    number, button, holes, actions, board, net, time_ms = f
    if button not in ('A', 'B'):
        raise TellError(f'bad button {button!r}')
    holes = holes.split(' ')
    if len(holes) != 2:
        raise TellError(f'bad holes {f[2]!r}')
    btn = button.lower()
    # The button acts first pre-flop, the other seat first on every later street.
    segments = [_segment(s, btn if i == 0 else other(btn)) for i, s in enumerate(actions.split('/'))]
    a_ms, _, b_ms = time_ms.partition(',')
    holes = {'a': _cards(holes[0]), 'b': _cards(holes[1])}
    if len(holes['a']) != 2 or len(holes['b']) != 2:
        raise TellError(f'bad holes {f[2]!r}: two cards a seat')
    try:
        hand = Hand(hand=int(number), button=button, holes=holes, segments=segments,
                    board=[c for street in board.split(' ') if street for c in _cards(street)],
                    net=int(net), time_ms={'a': int(a_ms), 'b': int(b_ms)})
    except ValueError as e:
        raise TellError(f'bad hand line: {e}') from None
    g = hand.guillotine
    if g and (len(hand.board) != 5 or g.doomed != doomed_card(hand.board)):
        raise TellError(f'hand {hand.hand}: {g.doomed} is not the doomed card of the board')
    return hand


def _lines(path):
    '''
    The file's lines, gzipped or not (decided by its first bytes, not its name).
    '''
    with open(path, 'rb') as f:
        zipped = f.read(2) == b'\x1f\x8b'
    opener = gzip.open if zipped else open
    try:
        with opener(path, 'rt', encoding='utf-8', newline='') as f:
            for line in f:
                yield line.rstrip('\r\n')
    except (UnicodeDecodeError, gzip.BadGzipFile, EOFError) as e:
        raise TellError(f'not a readable TELL file: {e}') from None


def _header(lines):
    first = next(lines, '')
    m = re.match(r'^#!tell (\d+) (.+)$', first)
    if not m:
        raise TellError('not a TELL file')
    if int(m.group(1)) != VERSION:
        raise TellError(f'TELL version {m.group(1)}; this pkbot reads version {VERSION}: update the kit')
    header = parse_fields(m.group(2))
    for seat in ('a', 'b'):
        line = next(lines, '')
        if not line.startswith(f'#{seat} '):
            raise TellError(f"line {2 if seat == 'a' else 3} must be '#{seat} <name>'")
        header[seat] = line[3:]
    return header


def read(path):
    '''
    The hands in the file, one at a time.
    '''
    lines = _lines(path)
    _header(lines)
    for line in lines:
        if line and not line.startswith('#'):
            yield parse_hand(line)


def load(path):
    '''
    The whole file: header, hands and footer.
    '''
    lines = _lines(path)
    header = _header(lines)
    hands, footer = [], None
    for line in lines:
        if line.startswith('#= '):
            if footer is not None:
                raise TellError('two footers')
            footer = parse_fields(line[3:])
        elif line and not line.startswith('#'):
            if footer is not None:
                raise TellError('a hand line after the footer')
            hands.append(parse_hand(line))
    return Match(header, hands, footer)


def summary(path):
    '''
    The footer as a dict, or None if the match didn't finish.
    '''
    lines = _lines(path)
    _header(lines)
    footer = None
    for line in lines:
        if line.startswith('#= '):
            footer = parse_fields(line[3:])
    return footer

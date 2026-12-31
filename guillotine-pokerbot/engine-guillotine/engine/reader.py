'''
`./dealer read` and `./dealer stats`: TELL logs for people (KIT.md).
Each hand is replayed through rules.py, so pots and stacks are the game's
own numbers.
'''
import math
import os
import sys

from pkbot import rules
from pkbot import tell as reader
from pkbot.hands import handtype, score

SUITS = {'s': '♠', 'h': '♥', 'd': '♦', 'c': '♣'}
STREETS = {0: 'PRE-FLOP', 3: 'FLOP', 4: 'TURN', 5: 'RIVER'}
WHY = {'i': 'illegal reply', 't': 'out of time', 'x': 'crashed'}
RANK_NAMES = dict(zip(rules.RANKS, ('two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
                                        'jack', 'queen', 'king', 'ace')))
PLURAL = {'six': 'sixes'}


def plural(rank):
    name = RANK_NAMES[rank]
    return PLURAL.get(name, name + 's')


def describe(cards):
    '''
    The best hand in words: 'pair of kings', 'kings full of sevens', ...
    '''
    kind = handtype(score(cards))
    counts = {}
    for c in cards:
        counts[c[0]] = counts.get(c[0], 0) + 1
    by_rank = sorted(counts, key=rules.RANKS.index, reverse=True)
    at_least = lambda n: [r for r in by_rank if counts[r] >= n]  # noqa: E731
    if kind == 'Pair':
        return f'pair of {plural(at_least(2)[0])}'
    if kind == 'Two Pair':
        hi, lo = at_least(2)[:2]
        return f'two pair, {plural(hi)} and {plural(lo)}'
    if kind == 'Trips':
        return f'three {plural(at_least(3)[0])}'
    if kind == 'Full House':
        trips = at_least(3)[0]
        pair = next(r for r in at_least(2) if r != trips)
        return f'{plural(trips)} full of {plural(pair)}'
    if kind == 'Quads':
        return f'four {plural(at_least(4)[0])}'
    if kind == 'High Card':
        return f'{RANK_NAMES[by_rank[0]]} high'
    return kind.lower()
RED, BOLD, DIM, RESET = '\033[31m', '\033[1m', '\033[2m', '\033[0m'


class Style:
    def __init__(self, color=True, ascii=False):
        self.color = color
        self.ascii = ascii

    def card(self, c):
        if c == '??':
            return '??'
        text = c if self.ascii else c[0] + SUITS[c[1]]
        return f'{RED}{text}{RESET}' if self.color and c[1] in 'hd' else text

    def cards(self, cs):
        return ' '.join(self.card(c) for c in cs)

    def bold(self, text):
        return f'{BOLD}{text}{RESET}' if self.color else text

    def dim(self, text):
        return f'{DIM}{text}{RESET}' if self.color else text


# --- replay ---------------------------------------------------------------------


class Step:
    '''
    One thing that happened, with the pot and stacks after it.
    '''

    def __init__(self, street, seat, verb, amount=None, card=None, forced=None, note=None):
        self.street, self.seat, self.verb = street, seat, verb
        self.amount, self.card, self.forced, self.note = amount, card, forced, note
        self.pot = self.stacks = None


def replay(h, game):
    '''
    The parsed hand `h` (pkbot.tell.Hand) as Steps, and the final rules.Hand.
    Hidden holes ('??') are filled with the cards that seat sacrificed, then
    unused cards: betting doesn't depend on them, and such a hand's result
    comes from the file.
    '''
    sacrificed = {s: [getattr(seg, s) for seg in h.segments if seg.kind == 'guillotine' and getattr(seg, s) != 'k']
                  for s in 'ab'}
    used = set(h.holes['a'] + h.holes['b'] + h.board + sacrificed['a'] + sacrificed['b']) - {'??'}
    spare = iter(c for c in rules.DECK if c not in used)
    holes = {}
    for s in 'ab':
        known = [c for c in h.holes[s] if c != '??']
        fill = iter([c for c in sacrificed[s] if c not in known] + [next(spare) for _ in range(2)])
        holes[s] = [c if c != '??' else next(fill) for c in h.holes[s]]
    head = holes['a'] + holes['b'] + h.board
    hand = rules.new_hand(game, h.button.lower(), tuple(head) + tuple(c for c in rules.DECK if c not in head))
    steps = []

    def snap(step):
        step.pot = hand.pot
        step.stacks = {s: hand.behind(s) for s in 'ab'}
        steps.append(step)

    btn = h.button.lower()
    hand_steps = [Step(0, btn, 'posts', game.sb), Step(0, rules.other(btn), 'posts', game.bb)]
    hand_steps[0].pot, hand_steps[0].stacks = game.sb, {btn: game.stack - game.sb, rules.other(btn): game.stack}
    hand_steps[1].pot, hand_steps[1].stacks = hand.pot, {s: hand.behind(s) for s in 'ab'}
    steps.extend(hand_steps)
    for seg in h.segments:
        street = hand.street
        if seg.kind == 'guillotine':
            choice = {s: rules.Action('keep') if getattr(seg, s) == 'k' else rules.Action('sacrifice', card=getattr(seg, s))
                      for s in 'ab'}
            hand = rules.play_guillotine(hand, choice, seg.forced)
            for s in 'ab':
                card = getattr(seg, s)
                step = Step(street, s, 'keeps' if card == 'k' else 'sacrifices', card=None if card == 'k' else card,
                            forced=seg.forced.get(s))
                snap(step)
            steps[-1].note = ('both sacrificed: cut' if seg.a != 'k' and seg.b != 'k' else 'cut') if hand.cut else 'saved'
            continue
        for a in seg.actions:
            before = hand.wager[a.by]
            facing = max(hand.wager.values())
            hand = rules.play_bet(hand, rules.Action(a.action, to=a.to), a.forced)
            verb = {'fold': 'folds', 'check': 'checks', 'call': 'calls'}.get(a.action)
            amount = None
            if a.action == 'call':
                amount = _added(steps, a.by, hand)
            elif a.action == 'raise':
                verb = 'bets' if facing == 0 else 'raises to'
                amount = a.to if facing else a.to - before
            snap(Step(street, a.by, verb, amount, forced=a.forced))
    return steps, hand


def _added(steps, seat, hand):
    # Chips this call put in: the seat's stack before minus after.
    before = next((s.stacks[seat] for s in reversed(steps) if s.stacks), None)
    return before - hand.behind(seat) if before is not None else None


# --- rendering -------------------------------------------------------------------


class Reader:
    def __init__(self, match, me=None, style=None, out=None):
        self.match = match
        self.head = match.header
        self.game = rules.Game(hands=self.head['hands'], stack=self.head['stack'], sb=self.head['sb'], bb=self.head['bb'])
        self.me = me
        self.style = style or Style()
        self.out = out or sys.stdout
        self._replays = {}

    def name(self, seat, width=0):
        text = self.head[seat] + (' (you)' if seat == self.me else '')
        text = text.ljust(width)
        return self.style.bold(text) if seat == self.me else text

    def replay(self, h):
        if h.hand not in self._replays:
            self._replays[h.hand] = replay(h, self.game)
        return self._replays[h.hand]

    def totals(self):
        total, out = 0, {}
        for h in self.match.hands:
            total += h.net
            out[h.hand] = total
        return out

    def p(self, line=''):
        print(line.rstrip(), file=self.out)

    def hand(self, h, total_a):
        st = self.style
        w = max(len(self.head['a']), len(self.head['b'])) + (6 if self.me else 0) + 2
        steps, final = self.replay(h)
        seat = self.me or 'a'
        net = h.net if seat == 'a' else -h.net
        total = total_a if seat == 'a' else -total_a
        self.p(f" Hand {h.hand} of {self.head['hands']}".ljust(50)
               + f"{self.name(seat)}  {net:+d}   (total {total:+d})")
        self.p(f" Button: {self.name(h.button.lower())}")
        self.p()
        for s in 'ab':
            self.p(f'  {self.name(s, w)}{st.cards(h.holes[s])}')
        self.p()
        street = None
        cols = f"{'pot':>8}  {self.head['a'][:10]:>10}  {self.head['b'][:10]:>10}"
        for step in steps:
            if step.street != street:
                street = step.street
                title = STREETS[street]
                if street == 0:
                    self.p(f' {title}'.ljust(w + 30) + cols)
                else:
                    new = h.board[:3] if street == 3 else [h.board[street - 1]]
                    doomed = h.guillotine.doomed if street == 5 and h.guillotine else None
                    self.p(f' {title}  {st.cards(new)}' + (st.dim('   doomed ') + st.card(doomed) if doomed else ''))
            what = step.verb
            if step.card:
                what += ' ' + st.card(step.card)
            if step.amount is not None:
                what += f' {step.amount}'
            if step.forced:
                what += f' ({WHY[step.forced]})'
            right = ''
            if step.verb in ('posts', 'calls', 'bets', 'raises to'):
                right = f'{step.pot:>8}  {step.stacks["a"]:>10}  {step.stacks["b"]:>10}'
            elif step.note:
                right = f'{step.note:>8}'
            line = f'   {self.name(step.seat, w)}{what}'
            pad = w + 33 - len(_plain(line))
            self.p(line + ' ' * max(1, pad) + right)
        hidden = '??' in h.holes['a'] + h.holes['b']
        if final.showdown:
            self.p(f' SHOWDOWN    board {st.cards(h.final_board)}')
            for s in 'ab':
                kept = list(final.holes[s]) if '??' not in h.holes[s] else ['??'] * len(final.holes[s])
                kind = '' if hidden else describe(kept + h.final_board)
                won = (h.net if s == 'a' else -h.net)
                result = 'split' if h.net == 0 else (f'wins {final.pot}' if won > 0 else '')
                self.p(f'   {self.name(s, w)}{st.cards(kept):<12}{kind:<22} {result}'.rstrip())
        else:
            winner = 'a' if h.net > 0 else 'b'
            self.p(f' {self.name(winner)} wins {final.pot}')
        self.p()
        self.p(f" Thinking time   {self.name('a')} {h.time_ms['a']} ms   {self.name('b')} {h.time_ms['b']} ms")
        self.p()

    def compact(self, h, total_a):
        st = self.style
        seat = self.me or 'a'
        net = h.net if seat == 'a' else -h.net
        _, final = self.replay(h)
        forced = '!' if forced_any(h) else ' '
        self.p(f'{h.hand:>5} {h.button} {st.cards(h.holes["a"])}  {st.cards(h.holes["b"])}  '
               f'{net:>+7} {final.pot:>6} {forced} {st.cards(h.board)}')

    def graph(self, height=10, width=60):
        '''
        The reader's running total across the match, in text.
        '''
        seat = self.me or 'a'
        sign = 1 if seat == 'a' else -1
        points = [sign * t for t in self.totals().values()]
        if not points:
            return
        step = math.ceil(len(points) / width)
        cols = [points[min(i + step - 1, len(points) - 1)] for i in range(0, len(points), step)]
        lo, hi = min(cols + [0]), max(cols + [0])
        span = (hi - lo) or 1
        rows = []
        for r in range(height, -1, -1):
            level = lo + span * r / height
            rows.append(f'{level:>9.0f} |' + ''.join('*' if abs(v - level) <= span / height / 2 else
                                                      ('-' if abs(level) <= span / height / 2 else ' ')
                                                      for v in cols))
        self.p(f' {self.name(seat)}: running total over {len(points)} hands')
        for row in rows:
            self.p(row)
        leads = sum(1 for x, y in zip(points, points[1:]) if (x > 0) != (y > 0) and x != 0 and y != 0)
        self.p(f' lead changes: {leads}   final {points[-1]:+d}')


def _plain(text):
    out, skip = [], False
    for ch in text:
        if ch == '\033':
            skip = True
        elif skip and ch == 'm':
            skip = False
        elif not skip:
            out.append(ch)
    return ''.join(out)


# --- choosing hands -------------------------------------------------------------------


def forced_any(h):
    return any(a.forced for seg in h.segments for a in seg.actions) or \
        any(v for seg in h.segments if seg.kind == 'guillotine' for v in seg.forced.values())


def select(rd, args):
    hands = rd.match.hands
    if args.hand:
        hands = [h for h in hands if h.hand in args.hand]
    if args.from_ or args.to:
        hands = [h for h in hands if (args.from_ or 1) <= h.hand <= (args.to or 10 ** 9)]
    if args.showdowns:
        hands = [h for h in hands if rd.replay(h)[1].showdown]
    if args.folds:
        hands = [h for h in hands if not rd.replay(h)[1].showdown]
    if args.cuts:
        hands = [h for h in hands if h.guillotine and h.guillotine.cut]
    if args.sacrifices:
        hands = [h for h in hands if h.guillotine and not h.guillotine.cut]
    if args.board:
        n = int(args.board.rstrip('+'))
        hands = [h for h in hands if (len(h.board) >= n if args.board.endswith('+') else len(h.board) == n)]
    if args.forced:
        hands = [h for h in hands if forced_any(h)]
    if args.biggest:
        hands = sorted(hands, key=lambda h: -rd.replay(h)[1].pot)[:args.biggest]
    if args.worst:
        seat = rd.me or 'a'
        hands = sorted(hands, key=lambda h: h.net if seat == 'a' else -h.net)[:args.worst]
    return hands


def my_seat(header, as_seat, names):
    '''
    The reader's seat: --as, else the seat whose name is one of `names`
    (config.MY_NAMES: your bot file's name for local logs, your site name).
    '''
    if as_seat:
        return as_seat.lower()
    wanted = {n.lower() for n in names}
    for s in 'ab':
        if header[s].lower() in wanted:
            return s
    return None


def read(args, names):
    match = reader.load(args.file)
    color = not args.no_color and sys.stdout.isatty() and os.environ.get('NO_COLOR') is None
    rd = Reader(match, my_seat(match.header, args.as_seat, names), Style(color, args.ascii))
    if args.graph:
        rd.graph()
        return 0
    hands = select(rd, args)
    totals = rd.totals()
    if args.compact:
        for h in hands:
            rd.compact(h, totals[h.hand])
        return 0
    if args.step:
        i = 0
        while 0 <= i < len(hands):
            rd.hand(hands[i], totals[hands[i].hand])
            try:
                key = input(' Enter: next   b: back   q: quit > ').strip().lower()
            except EOFError:
                break
            if key == 'q':
                break
            i += -1 if key == 'b' else 1
        return 0
    narrowed = any([args.hand, args.from_, args.to, args.showdowns, args.folds, args.cuts, args.sacrifices,
                    args.board, args.forced, args.biggest, args.worst])
    if not narrowed and len(hands) > 20:
        for h in hands:
            rd.compact(h, totals[h.hand])
        print(f'\n {len(hands)} hands: one line each. --hand N shows one in full; --help lists the filters.')
        return 0
    for h in hands:
        rd.hand(h, totals[h.hand])
    if not hands:
        print(' no hands match')
    return 0


# --- stats ---------------------------------------------------------------------------


def stats(args, names):
    match = reader.load(args.file)
    rd = Reader(match, my_seat(match.header, args.as_seat, names), Style(False, True))
    head, foot = match.header, match.footer
    hands = match.hands
    n = len(hands)
    print(f" {head['match']}: {head['a']} (A) vs {head['b']} (B), {n} of {head['hands']} hands"
          + ('' if foot else '   (unfinished: no footer)'))
    if not n:
        return 0
    net = {'a': sum(h.net for h in hands)}
    net['b'] = -net['a']
    shows = [h for h in hands if rd.replay(h)[1].showdown]
    rows = [('net', net['a'], net['b']),
            ('net per 100 hands', round(100 * net['a'] / n, 1), round(100 * net['b'] / n, 1)),
            ('showdowns won', sum(h.net > 0 for h in shows), sum(h.net < 0 for h in shows))]
    sac = {s: [h for h in hands if any(seg.kind == 'guillotine' and getattr(seg, s) != 'k' and not seg.cut for seg in h.segments)]
           for s in 'ab'}
    rows.append(('hands sacrificed in', len(sac['a']), len(sac['b'])))
    rows.append(('net in those hands', sum(h.net for h in sac['a']), -sum(h.net for h in sac['b'])))
    time = {s: sum(h.time_ms[s] for h in hands) for s in 'ab'}
    rows.append(('thinking time (ms)', time['a'], time['b']))
    for letter, label in (('i', 'illegal'), ('t', 'out of time'), ('x', 'crashed')):
        count = {s: sum(1 for h in hands for seg in h.segments for a in seg.actions if a.by == s and a.forced == letter)
                 + sum(1 for h in hands for seg in h.segments if seg.kind == 'guillotine' and seg.forced.get(s) == letter)
                 for s in 'ab'}
        rows.append((f'forced: {label}', count['a'], count['b']))
    w = max(len(head['a']), len(head['b']), 10)
    print(f"\n {'':<22}{rd.name('a').strip():>{w}}  {rd.name('b').strip():>{w}}")
    for label, a, b in rows:
        print(f' {label:<22}{a:>{w}}  {b:>{w}}')
    cuts = [h for h in hands if h.guillotine and h.guillotine.cut]
    saves = [h for h in hands if h.guillotine and not h.guillotine.cut]
    print(f'\n showdowns {len(shows)}   doomed card cut {len(cuts)}   saved {len(saves)}')
    if args.by_street:
        print(f"\n net by the street the hand ended on ({rd.name('a').strip()}):")
        ended = {}
        for h in hands:
            name = STREETS[len(h.board)].lower()
            ended.setdefault(name, []).append(h.net)
        for name in ('pre-flop', 'flop', 'turn', 'river'):
            if name in ended:
                print(f'   {name:<10}{len(ended[name]):>6} hands  {sum(ended[name]):>+9}')
    return 0

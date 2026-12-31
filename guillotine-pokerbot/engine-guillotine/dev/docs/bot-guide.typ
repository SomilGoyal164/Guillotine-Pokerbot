// The bot guide. Every ```python block here runs in the kit's tests
// (dev/tests/test_docs.py): blocks with run_bot(...) play hands against a house
// bot, the rest run as snippets with `state` and `game_info` defined. Every
// ./dealer line in a ```sh block must parse.

#set document(title: "ISTC Pokerbots: Bot Guide")
#set page(paper: "a4", margin: 2cm, numbering: "1")
#set text(size: 10.5pt)
#set heading(numbering: "1.1")
#show raw.where(block: true): block.with(fill: luma(245), inset: 8pt, radius: 3pt, width: 100%)
#show link: underline

#align(center)[
  #text(size: 20pt, weight: "bold")[Guillotine Hold'em]
  #v(-6pt)
  #text(size: 13pt)[ISTC Pokerbots Mock: the bot guide]
]

#outline(depth: 2)

= Start in five minutes

You write one Python file, `bots/my_bot.py`, and upload only that file.
The kit plays it against other bots on your computer with the server's
engine and time limits. (Memory and process limits are only enforced on
the server.)

```sh
git clone <the kit repo> engine-guillotine && cd engine-guillotine
./dealer setup
./dealer play bots/my_bot.py house:caller --hands 200
./dealer read logs/<the log it names>
./dealer check bots/my_bot.py
```

You need Python 3.12 (#link("https://www.python.org/downloads/")[python.org]).
`./dealer setup` runs once: it makes the kit's own Python environment
(`.venv`) and installs what the kit needs, and `dealer` uses it from then
on. On Windows type `.\dealer` instead of `./dealer`.
With pip instead of a clone:

```sh
pip install istc-pkbots-guillotine
dealer new my-team
```

= The game

Heads-up no-limit hold'em with one twist. A match is 1000 hands. Both
players start every hand with 5000 chips (stacks reset each hand), blinds
are 10 and 20, and the button moves every hand: seat A has it on odd
hands, seat B on even hands. The button posts the small blind, acts first
pre-flop and second on every later street.

== The guillotine

Pre-flop, flop and turn are played as usual. Then the river is dealt, with
no betting yet, and the *guillotine phase* runs.

The *doomed card* is the highest-ranked of the five board cards, ace high.
If several tie for highest, the one dealt first is doomed (flop cards count
in the order they were dealt): on `Kh 9h 5c 2h Ks`, `Kh` is doomed.

Both players see the river and the doomed card, then choose at the same
time, without seeing each other's choice: *keep* both hole cards, or
*sacrifice* one hole card, of any rank or suit, to save the doomed card.
Only a lone sacrifice saves it: if both sacrifice, the sacrifices cancel.

#table(columns: (auto, auto, auto, auto), stroke: 0.5pt + luma(200), inset: 5pt,
  [*Choices*], [*Doomed card*], [*Board*], [*Hole cards left*],
  [both keep], [cut], [4 cards], [2 each],
  [one sacrifices], [saved for both], [5 cards], [1 for the sacrificer, 2 for the other],
  [both sacrifice], [cut: the sacrifices cancel], [4 cards], [2 each],
)

A sacrificed card is shown to both players and leaves the hand; so does a
cut card. When both sacrifice, both keep their cards, and neither learns
which card the other offered. Neither ever counts again. Then comes the river's betting round,
the last, with the big blind acting first as on every street after the
flop. There is no folding, checking or betting in the guillotine phase.

A fold before the river ends the hand, so the guillotine phase never
runs. If a player is all in, betting rounds are skipped but the guillotine
phase still runs.

== Showdown

Each player makes the best five-card hand from their remaining hole cards
(one or two) and the final board (four or five cards): six or seven cards
in all. Ties split the pot. Both players have put in the same amount at a
showdown, so there is never an odd chip.

An example: the board is `Qd 8s 8c 4h 3d`, so `Qd` is doomed. A holds
`Qs Jc`, B holds `Tc Th`. If both keep, `Qd` is cut and B's tens and eights
beat A's pair of eights. If A sacrifices `Jc`, the queen is saved and A's
queens and eights win. If B sacrifices a ten to save it, A wins too. If
both sacrifice, the sacrifices cancel, `Qd` is cut and B wins.

= Your bot

A bot is a class with three methods. Only `get_move` is required.

```python
from pkbot import (ActionCall, ActionCheck, ActionKeep, BaseBot, GameInfo, PokerState,
                   parse_args, run_bot)


class MyBot(BaseBot):
    def __init__(self):
        self.hands_seen = 0          # set up anything you keep between hands

    def on_hand_start(self, game_info: GameInfo, current_state: PokerState):
        self.hands_seen += 1

    def on_hand_end(self, game_info: GameInfo, current_state: PokerState):
        pass                         # current_state.payoff: chips won or lost this hand

    def get_move(self, game_info: GameInfo, current_state: PokerState):
        if current_state.phase == 'guillotine':
            return ActionKeep()
        if current_state.can_act(ActionCheck):
            return ActionCheck()
        return ActionCall()


if __name__ == '__main__':
    run_bot(MyBot(), parse_args())
```

The last two lines start your bot: the engine runs your file and
`run_bot` connects to it. Your file may hold several bot classes; the one
you pass to `run_bot` plays.

If one of your methods raises an exception, the kit prints it (you see it
when playing locally) and the match goes on. In `get_move` the engine then
plays for you as for an illegal action (below).

== What your bot sees

`game_info` holds the match so far:

#table(columns: (auto, 1fr), stroke: 0.5pt + luma(200), inset: 5pt,
  [`bankroll`], [your net chips over the hands before this one (in `on_hand_end`, counting it)],
  [`time_bank`], [seconds of thinking time left for the whole match],
  [`round_num`], [this hand's number, 1 to 1000],
)

`current_state` is this hand, right now:

#table(columns: (auto, 1fr), stroke: 0.5pt + luma(200), inset: 5pt,
  [`street`], [`'pre-flop'`, `'flop'`, `'turn'`, `'guillotine'` (the river is dealt; keep or sacrifice), then `'river'` (the last betting round)],
  [`street_cards`], [board cards dealt so far: 0, 3, 4 or 5 (a cut card still counts)],
  [`phase`], [`'bet'`, `'guillotine'`, or `'over'` in `on_hand_end`],
  [`my_hand`], [your hole cards, like `['As', 'Kd']`: two, or one after you sacrificed],
  [`board`], [the board in play, in deal order: five cards in the guillotine phase, then four if the doomed card was cut],
  [`doomed_card`], [the doomed card, from the guillotine phase on; else `None`],
  [`cut_card`], [the doomed card once it was cut, else `None`],
  [`my_sacrificed_card`, \ `opp_sacrificed_card`], [the card each player gave up this hand, or `None`],
  [`my_chips`, `opp_chips`], [chips behind (not in the pot)],
  [`my_wager`, `opp_wager`], [chips put in during this betting round],
  [`pot`], [all chips in the pot this hand],
  [`cost_to_call`], [chips you must add to call],
  [`is_bb`], [you are the big blind (the opponent has the button)],
  [`legal_actions`], [the set of action classes you may return now],
  [`raise_bounds`], [`(min, max)` for `ActionRaise`, or `(0, 0)` when you can't raise],
  [`payoff`], [in `on_hand_end`: chips you won or lost],
  [`opp_revealed_cards`], [in `on_hand_end` after a showdown: the opponent's hole cards],
  [`history`], [this hand's actions: dicts with `street` (a name, as above), `street_cards`, `by` (`'me'` or `'opp'`), `action`, and `to` or `card`],
)

Cards are two characters: rank `23456789TJQKA`, then suit `s h d c`.

```python
legal = current_state.legal_actions
if ActionRaise in legal:
    low, high = current_state.raise_bounds
to_call = current_state.cost_to_call
my_cards = current_state.my_hand
doomed = current_state.doomed_card            # None before the river
# street_cards, not street: 'guillotine' and 'river' are both street_cards 5.
bets_this_street = [e for e in current_state.history
                    if e['street_cards'] == current_state.street_cards and e['action'] in ('raise', 'call')]
```

== Actions

#table(columns: (auto, 1fr), stroke: 0.5pt + luma(200), inset: 5pt,
  [`ActionFold()`], [give up the hand (only when there is something to call)],
  [`ActionCheck()`], [when `cost_to_call` is 0],
  [`ActionCall()`], [match the opponent's wager],
  [`ActionRaise(amount)`], [bet or raise *to* `amount`: your total wager this round, within `raise_bounds`],
  [`ActionKeep()`], [guillotine phase: keep both cards (the doomed card is cut unless the opponent alone sacrifices)],
  [`ActionSacrifice(card)`], [guillotine phase: give up this hole card to save the doomed card (cancelled if the opponent sacrifices too)],
)

An illegal action (not in `legal_actions`, a raise outside the bounds, a
card you don't hold or a malformed one) is replaced by *check* if that is
legal, else *fold*, and by *keep* in the guillotine phase. The same happens when your bot
runs out of time or crashes. The log marks each of these with `!`.

= Playing the guillotine

The question each time: is the doomed card worth more to you on the board
than your weaker hole card is in your hand? Saving it costs you a card,
and it helps the opponent too. Keeping cuts it, unless the opponent pays to
save it. And if you both try to save it, neither pays and it is cut anyway:
a sacrifice only works when the opponent keeps.

```python
from pkbot import ActionKeep, ActionSacrifice
from pkbot.hands import score


def choose(state):
    '''
    Sacrifice if one hole card plus the full board beats both cards on the
    cut board; otherwise keep.
    '''
    cut_board = [c for c in state.board if c != state.doomed_card]
    if_cut = score(state.my_hand + cut_board)
    for card in state.my_hand:
        rest = [c for c in state.my_hand if c != card]
        if score(rest + state.board) > if_cut:
            return ActionSacrifice(card)
    return ActionKeep()


move = choose(current_state)
```

You learn what the opponent chose once the phase is over:
`opp_sacrificed_card` and `cut_card` are set, and both choices are in
`history`. After two cancelled sacrifices, both `*_sacrificed_card` are
`None` and the opponent's `history` entry has no card.

= Hand strength

`pkbot.hands.score(cards)` scores the best five-card hand in any number of
cards (higher is better, equal means a split), and `handtype` names it.
The engine scores showdowns with the same function.
For scoring thousands of hands at once (Monte Carlo), your bot can also
`import eval52`, the evaluator behind it, and use its numpy batch scorer,
`eval52.batch.score_batch`.

```python
from pkbot.hands import handtype, score

mine = score(['As', 'Kd'] + ['Ah', '7c', '2d', 'Ks', '9s'])
print(handtype(mine))                         # Two Pair
board = ['2c', '7d', '9h', 'Ks', '3s']
print(score(['As', 'Kh'] + board) > score(['Qd', 'Jd'] + board))   # True
```

== Simulating with the rules

The engine's rules are in `pkbot.rules`: pure functions on hands that never
change, so you can play a hand forward from any position. This estimates
how often a hand wins a check-down when both players keep, cut included:

```python
import random

from pkbot import rules
from pkbot.hands import score


def check_down_equity(my_cards, board, gone=(), trials=200, rng=None, decided=False):
    '''
    `gone`: cards out of the game, such as sacrificed or cut ones.
    `decided`: the guillotine phase is over and `board` is final.
    '''
    rng = rng or random.Random()
    unseen = [c for c in rules.DECK if c not in my_cards and c not in board and c not in gone]
    wins = 0
    for _ in range(trials):
        rest = unseen[:]
        rng.shuffle(rest)
        opp, deck = rest[:2], rest[2:]
        cards = list(board)
        if not decided:
            while len(cards) < 5:
                cards.append(deck.pop())
            cards.remove(rules.doomed_card(cards))    # both keep: the doomed card is cut
        mine, theirs = score(my_cards + cards), score(opp + cards)
        wins += 1 if mine > theirs else 0.5 if mine == theirs else 0
    return wins / trials


print(check_down_equity(['As', 'Ad'], ['2c', '7d', '9h']))
gone = [c for c in (current_state.my_sacrificed_card, current_state.opp_sacrificed_card,
                    current_state.cut_card) if c]
print(check_down_equity(current_state.my_hand, current_state.board, gone,
                        decided=current_state.street == 'river'))
```

A whole hand can be simulated too, from the deal on:

```python
from pkbot import rules

game = rules.Game()
hand = rules.new_hand(game, 'a', rules.shuffled_deck(7, 1))    # match seed 7, hand 1
while hand.phase != 'over':
    if hand.phase == 'bet':
        hand = rules.apply_bet(hand, rules.Action('check' if 'check' in rules.legal_actions(hand, hand.to_act)
                                                  else 'call'))
    else:
        hand = rules.apply_guillotine(hand, {'a': rules.Action('keep'), 'b': rules.Action('keep')})
print(hand.board, hand.cut, dict(hand.net))
```

= Time

#table(columns: (auto, 1fr), stroke: 0.5pt + luma(200), inset: 5pt,
  [per action], [2 seconds for one reply; over that is a timeout, which costs 2 seconds of bank],
  [time bank], [30 seconds of thinking for the whole match; each reply's time comes off it],
  [startup], [10 seconds from start until your bot answers the engine],
)

When the bank runs out, the engine plays check, else fold (keep in the
guillotine phase) for every decision left in the match. A bot that crashes
does the same for the rest of the match. Your bot may read the clock:
`game_info.time_bank` is the time left.

```python
budget = game_info.time_bank / max(1, 1001 - game_info.round_num)   # seconds a hand
quick = budget < 0.005
```

Only your own replies count. During a match your bot never learns how
long the opponent took (the logs show both players' times afterwards).

= Testing locally

```sh
./dealer play bots/my_bot.py house:tight
./dealer play bots/my_bot.py bots/example.py --hands 500 --seed 42
./dealer bench bots/my_bot.py house:random -n 20 --hands 300
./dealer check bots/my_bot.py
./dealer read logs/m.tell --worst 10
./dealer read logs/m.tell --hand 37
./dealer read logs/m.tell --sacrifices --as A
./dealer stats logs/m.tell --by-street
```

The house bots are `house:caller` (checks and calls, always keeps),
`house:random` (any legal action) and `house:tight` (strong hands only).
The same seed deals the same cards, so you can replay a match after a
change. What your bot prints is shown locally (prefixed with its name),
never on the server.

`./dealer check` runs the server's upload checks: one file of at most
2 MB, it compiles, it imports only the standard library, `numpy`,
`eval7`, `eval52` and `pkbot`, and it plays 100 hands against `house:caller` with the
full limits without crashing or running out of time. The server runs the
same checks, with its memory and process limits on top and its own deal.

= Match logs

Every match is logged in TELL, one line per hand:

```
1	A	AsKd 8h7c	r60c/kk/r120c/xk,k-Ks/kk	2c7d9h Ks 3s	-180	14,31
```

Seven fields separated by tabs (the board and holes have spaces inside):
hand number, who had the button, both players' hole cards (A then B), the
actions, the board as dealt (a cut card included), A's net, and both
players' thinking time in ms. Actions are one segment per street, split by
`/`: `f` fold, `k` check, `c` call, `r60` raise to 60, and the guillotine
phase between the turn and the river: `xk,k-Ks` (both kept, `Ks` was cut), `xJc,Th-Qd` (both
sacrificed, the sacrifices cancelled, `Qd` was cut)
or `xJc,k+Qd` (A gave up `Jc`, B kept, `Qd` was saved).
`!i`, `!t` or `!x` after an action means the engine made it (illegal reply,
out of time, crashed). Read logs in Python with `pkbot.tell`:

```python
from pkbot import tell

match = tell.load('logs/m.tell')
print(match.header['a'], 'vs', match.header['b'], match.footer['net'])
for hand in match.hands:
    for seg in hand.segments:
        if seg.kind == 'guillotine' and seg.cut:
            print('hand', hand.hand, 'cut', seg.doomed, 'final board', hand.final_board)
        for action in seg.actions:
            if action.forced:
                print(hand.hand, action.by, action.action, 'forced:', action.forced)
```

Logs you download from the site are gzipped (`.tell.gz`); `pkbot.tell`
reads them as they are.

= Uploading

Upload `bots/my_bot.py` on the site. It must end with its own
`run_bot(...)` line, read no other files, and import only the standard
library, `numpy`, `eval7`, `eval52` and `pkbot`. Precomputed tables can go in the file
as literals (up to 2 MB). The server runs the checks above, then your bot
joins the ladder. If your bot crashes or runs out of time in a match, the
site shows only that ("crashed at hand 412"), never your output.

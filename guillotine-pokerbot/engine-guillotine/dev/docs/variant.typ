// Guillotine Hold'em: the game, for the kit (docs/variant.pdf).
// Build: typst compile --root dev/docs dev/docs/variant.typ docs/variant.pdf
// Sources: VARIANT.md, contracts/bot-view.md. The competition rules and the
// ratings explainer are web pages (rules.md, ratings.md).

#import "@preview/cetz:0.4.2": canvas, draw
#import "style.typ": *

#show: doc.with(title: "Guillotine Hold'em")

#block(below: 1em)[
  #text(9pt, fill: muted)[ISTC Pokerbots Mock: All-Nighter Edition]\
  #text(24pt, weight: "bold")[Guillotine Hold'em]\
  #v(0.15em)
  #text(11pt, fill: muted)[The game your bot plays]
]

Heads-up No-Limit Texas Hold'em with one twist: *after the river is dealt,
the highest board card is cut,* unless exactly one player sacrifices a
hole card to save it. Then comes the final betting round.

#grid(columns: (1fr, 1fr, 1fr), gutter: 10pt,
  note[#key[Same as Hold'em]\ two hole cards, flop, turn, river, no-limit betting, best five cards wins],
  note[#key[New: the guillotine]\ the river's highest board card is doomed: cut from the board],
  note[#key[New: the sacrifice]\ give up a hole card to save the doomed card, for both players; two sacrifices cancel],
)

The competition itself (schedule, limits, uploads, ladder, results) is on
the event site. How to write the bot is in the kit's bot guide.

= A match

#table(columns: (auto, 1fr),
  [What], [How],
  [Players], [two bots, heads-up],
  [Hands], [1,000 per match],
  [Stack], [5,000 chips each, reset at the start of every hand],
  [Blinds], [10 and 20; the button posts the small blind],
  [Button], [seat A on odd hands, seat B on even hands],
  [Deal], [a fresh shuffle every hand; nothing repeated or mirrored],
  [Score], [your net chips over the match],
)

= How a hand goes

#figure(
  canvas(length: 1cm, {
    import draw: *
    let node(x, y, body, fill: soft, txt: ink) = {
      rect((x - 3.1, y - 0.42), (x + 3.1, y + 0.42), fill: fill, stroke: 0.6pt + line-col, radius: 0.12)
      content((x, y), text(8.5pt, fill: txt)[#body])
    }
    let arr(..pts) = line(..pts, mark: (end: ">", fill: ink, size: 0.2), stroke: 0.7pt + ink)
    node(0, 4.6, [Pre-flop, flop, turn: as in Hold'em])
    node(0, 3.3, [*River* dealt, no betting yet], fill: accent-soft)
    node(0, 2.0, [*Guillotine phase*: both choose at once])
    node(0, 0.7, [*Final betting round*, then showdown], fill: ink, txt: white)
    arr((0, 4.18), (0, 3.72))
    arr((0, 2.88), (0, 2.42))
    arr((0, 1.58), (0, 1.12))
  }),
)

+ #key[Pre-flop, flop, turn:] dealt and bet exactly as in Hold'em
+ #key[River dealt,] with no betting before the guillotine phase
+ #key[Guillotine phase:] each bot keeps, or sacrifices a hole card
+ #key[Final betting round,] the big blind acting first as on every street after the flop
+ #key[Showdown]
- #key[A fold] before the river ends the hand at once: no guillotine phase
- #key[All in?] Betting rounds are skipped, but the guillotine phase still runs

= The guillotine

- #key[The doomed card] is the highest-ranked of the five board cards, ace high
- #key[A tie] for highest: the one dealt first is doomed. Flop cards count in the order they were dealt
- #key[Both see] the river and the doomed card, then secretly choose *Keep* or *Sacrifice*
- #key[A sacrifice] is exactly one hole card, of any rank or suit
- #key[Both sacrifice?] The sacrifices cancel: both keep their cards and the doomed card is cut

#table(columns: (auto, auto, auto, auto),
  [Choices], [Doomed card], [Board], [Hole cards left],
  [Both keep], [cut], [4 cards], [2 each],
  [One sacrifices], [saved for both], [5 cards], [1 for the sacrificer, 2 for the other],
  [Both sacrifice], [cut: the sacrifices cancel], [4 cards], [2 each],
)

#note[
  *Example: a tie.* The board is #cards("Kh 9h 5c 2h Ks"). Two kings tie for highest, and #card("Kh") was dealt first, so it is doomed. If both keep, the board becomes #cards("9h 5c 2h Ks").
]

#grid(columns: (1fr, 1.1fr), gutter: 14pt,
  [
    *Where the cut card comes from*

    Two bots that always keep, 200,000 hands:
    - the flop, about two hands in three
    - the turn or the river, a little under one in five each
    - the top rank is tied on about one board in seven
  ],
  canvas(length: 1cm, {
    import draw: *
    let data = (("flop", 64.5), ("turn", 18.5), ("river", 17.1))
    for (i, (label, v)) in data.enumerate() {
      let y = -i * 0.5
      content((-0.15, y), anchor: "east", text(8pt)[#label])
      rect((0, y - 0.17), (v / 10, y + 0.17), fill: if i == 0 { accent } else { accent-soft }, stroke: none)
      content((v / 10 + 0.1, y), anchor: "west", text(8pt, fill: muted)[#v%])
    }
  }),
)

= The guillotine phase

- #key[Simultaneous:] both bots choose at once, and neither learns that the other has chosen
- #key[Revealed together,] only after both choices are in
- #key[A sacrificed card is shown to both bots] and leaves the hand: not on the board, not back in the deck
- #key[Cancelled sacrifices] stay hidden: neither bot learns which card the other offered
- #key[A cut card] also leaves the hand for good
- #key[No folding, checking or betting] in this phase
- #key[An invalid choice,] a card you don't hold, or a timeout counts as Keep

= Betting

- #key[Order:] the button acts first pre-flop; the other bot acts first on every later round, the final one included
- #key[Check] when there's nothing to call. #key[Fold or call] when there is. No folding when you could check
- #key[Raise to] a total wager for the round:
  - at least your wager + the cost to call + the larger of (cost to call, big blind), or all in if that's less
  - at most all in, or what the opponent can match
- #key[All in:] every remaining betting round is skipped. Stacks start equal, so a called all-in leaves both bots all in

#note[
  *Example: the smallest raise.* Pre-flop the button has 10 in and faces the big blind's 20. Cost to call: 10. Smallest raise: to 10 + 10 + 20 = *40*. Biggest: all in, *5,000*.
]

= Showdown

- #key[Best five cards] from your remaining hole cards (1 or 2) plus the final board (4 or 5 cards)
- #key[Hand ranks] as in Hold'em; ace high or low in a straight
- #key[Equal hands split the pot;] both bots have put in the same chips by then, so there's never an odd chip
- #key[Scoring:] `pkbot.hands.score(cards)` in the kit, the same function the engine uses

#note[
  *Worked example.* The board is #cards("Qd 8s 8c 4h 3d"), so #card("Qd") is doomed. A holds #cards("Qs Jc"), B holds #cards("Tc Th").
  #table(columns: (auto, auto, 1fr, 1fr, auto),
    [A], [B], [A's hand], [B's hand], [Winner],
    [Keep], [Keep], [pair of eights], [tens and eights], [B],
    [Sacrifice #card("Jc")], [Keep], [queens and eights], [tens and eights], [A],
    [Keep], [Sacrifice #card("Th")], [queens and eights], [pair of eights], [A],
    [Sacrifice #card("Jc")], [Sacrifice #card("Th")], [pair of eights], [tens and eights], [B],
  )
]

= Side by side

#table(columns: (auto, 1fr, 1fr),
  [], [Hold'em], [Guillotine],
  [Board at showdown], [5], [4 after a cut, 5 after a save],
  [Hole cards at showdown], [2], [2, or 1 after a sacrifice],
  [Betting rounds], [4], [4; none between the river deal and the guillotine],
  [Simultaneous decisions], [none], [the guillotine phase],
)

= What your bot sees

The engine sends a full view at every decision. The fields that are new
for this game:

#table(columns: (auto, 1fr),
  [Field], [Meaning],
  [`phase`], [`"bet"` or `"guillotine"` (or `"over"` when the hand ends)],
  [`street`], [board cards dealt so far: 0, 3, 4, 5 (a cut card still counts)],
  [`board`], [the board in play: 5 cards in the guillotine phase, then 4 after a cut],
  [`doomed_card`], [the doomed card, from the guillotine phase on],
  [`cut_card`], [the doomed card once cut, else none],
  [`my_sacrificed_card`, `opp_sacrificed_card`], [what each bot gave up this hand, once revealed],
  [`legal_actions`], [`keep` and `sacrifice` in the guillotine phase],
)

In `pkbot`, `PokerState.street` is `'guillotine'` during the phase and
`'river'` for the final betting round. Full protocol, `PokerState` and
examples: the bot guide in the kit.

// The problem statement for people (docs/variant.pdf): the organiser's
// partner's LaTeX version (29 Dec 2026), rebuilt in Typst in the same look
// so it can be edited here, with a hand rankings section added for people
// new to poker. variant.typ stays the source of the site's Markdown page.
// Build: typst compile --root dev/docs dev/docs/problem-statement.typ docs/variant.pdf

#set document(title: "ISTC Pokerbots Mock: All-Nighter Edition. Problem Statement")
#set page(paper: "us-letter", margin: (x: 1in, y: 1in), numbering: "1")
#set text(font: "New Computer Modern", size: 11pt)
#set par(justify: true, leading: 0.6em, spacing: 1.1em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => { v(1.2em); text(size: 14.4pt, weight: "bold", it); v(0.6em) }
#show heading.where(level: 2): it => { v(0.8em); text(size: 12pt, weight: "bold", it); v(0.4em) }
#show link: set text(fill: rgb("#0000ee"))
#show raw: set text(font: "DejaVu Sans Mono", size: 9.5pt)

#let red = rgb("#c00000")
#let suits = (s: "♠", h: text(fill: red)[♥], d: text(fill: red)[♦], c: "♣")
#let rankname = (T: "T")
// A card as the text shows it: rank and suit, red for hearts and diamonds.
#let card(c) = {
  let s = c.at(1)
  if s == "h" or s == "d" { text(fill: red)[#c.at(0)#suits.at(s)] } else [#c.at(0)#suits.at(s)]
}
#let cards(s) = s.split(" ").map(card).join(" ")

// The LaTeX look: a booktabs-like table.
#let booktabs(columns: (), align: left, header: (), ..rows) = block(breakable: false, table(
  columns: columns,
  align: align,
  stroke: none,
  inset: (x: 6pt, y: 3.2pt),
  table.hline(stroke: 0.8pt),
  ..header.map(h => text(weight: "bold", h)),
  table.hline(stroke: 0.5pt),
  ..rows,
  table.hline(stroke: 0.8pt),
))
#let boxed(body) = block(stroke: 0.6pt, inset: 8pt, width: 100%, body)

// --- title page and contents ---------------------------------------------------------

#page(numbering: "1")[
  #v(1.4in)
  #align(center, text(size: 17pt)[ISTC Pokerbots Mock: All-Nighter Edition \ Problem Statement])
  #v(1in)
  #show outline.entry.where(level: 1): it => { v(0.9em, weak: true); strong(text(fill: rgb("#0000ee"), it)) }
  #outline(title: text(size: 14.4pt)[Contents], indent: 1.4em)
]

#align(center, text(size: 14.4pt, weight: "bold")[Guillotine Hold'em])
#v(0.4em)

We strongly recommend learning the rules of Texas Hold'em before learning Guillotine Hold'em. Two helpful resources are #link("https://en.wikipedia.org/wiki/Texas_hold_%27em")[Wikipedia] and #link("https://www.youtube.com/watch?v=ep1riICX-KU")[Explanation Video]. New to poker? Section 9 lists which hands win.

= Overview

The poker variant for the ISTC Pokerbots Mock: All-Nighter Edition is "Guillotine Hold'em," which is based on heads-up No-Limit Texas Hold'em with one key modification. *After the river is dealt*, the *highest-ranked board card is doomed*: it will be cut from the board unless exactly one player saves it. Before the final betting round, both players *simultaneously and secretly* choose either to keep their hole cards or to *sacrifice one hole card to save the doomed card*. If *exactly one player sacrifices*, the doomed card stays on the board for both players. If *neither or both* sacrifice, the doomed card is cut; when both sacrifice, the sacrifices cancel and both players keep their hole cards. The final round of betting then takes place, followed by the showdown, where each player forms the best possible five-card hand from their remaining hole cards and the final board.

The differences from standard Texas Hold'em are summarized below.

#booktabs(
  columns: (auto, auto, 1fr),
  header: ([], [Texas Hold'em], [Guillotine Hold'em]),
  [Board cards at showdown], [5], [4 after a cut, 5 after a save],
  [Hole cards at showdown], [2], [2, or 1 after a sacrifice],
  [Betting rounds], [4], [4, with none between the river deal and the guillotine phase],
  [Simultaneous decisions], [None], [The guillotine phase],
)

The competition schedule, limits, uploads, ladder, and results are given on the event site. Instructions for writing a bot are given in the bot guide included in the kit.

= Glossary

- *Board*: The public cards shared by both players.
- *Hole Cards*: The two private cards dealt to each player.
- *Button*: The player who posts the small blind and acts first pre-flop.
- *Small Blind / Big Blind*: The smaller and larger forced bets posted at the start of a hand.
- *Wager*: A player's contribution to the pot in the current betting round.
- *Cost to Call*: Chips required to match the current bet and remain in the hand.
- *Flop / Turn / River*: The stages when the first three, the fourth, and the fifth board cards are dealt.
- *Doomed Card*: The highest-ranked of the five board cards once the river is dealt.
- *Guillotine Phase*: The stage after the river is dealt when both players choose Keep or Sacrifice.
- *Keep*: Retain both hole cards and make no attempt to save the doomed card.
- *Sacrifice*: Give up exactly one hole card to save the doomed card.
- *Cut*: The removal of the doomed card from the board.
- *Showdown*: The stage when the players' hands are compared to determine the winner of the pot.
- *Kicker*: A card in a five-card hand that is not part of its pair, three or four of a kind; kickers break ties between equal hands.

= Match Format

A match of Guillotine Hold'em consists of multiple hands played between two bots. *Stacks are reset at the start of every hand*, and a bot's score is its *net chips over the match*. Every hand is dealt from a *fresh shuffle*; no deal is repeated or mirrored.

*The parameters used in the match are as follows:*

- *Number of hands:* 1000
- *Chips allocated per hand:* 5000 to each bot
- *Small blind:* 10
- *Big blind:* 20

= Sequence of Play

Each hand of Guillotine Hold'em proceeds in the following order:

+ The *button* posts the small blind of 10 chips and the other bot posts the big blind of 20 chips.
+ Each bot is dealt two private hole cards.
+ One round of betting takes place (Pre-flop).
+ The *flop* (three board cards) is dealt, followed by one round of betting.
+ The *turn* (fourth board card) is dealt, followed by one round of betting.
+ The *river* (fifth and final board card) is dealt. *No betting takes place at this point.*
+ The *guillotine phase* takes place, where both bots simultaneously choose to keep, or to sacrifice a hole card.
+ The *final round of betting* takes place, with the big blind acting first.
+ If both bots remain in the hand, a *showdown* occurs.

A *fold before the river* ends the hand at once, and there is no guillotine phase. If the bots are *all in*, the remaining betting rounds are skipped, but *the guillotine phase still takes place*.

= Blinds

The button posts the *small blind* of *10* chips, and the other bot posts the *big blind* of *20* chips. The button *alternates between successive hands*: seat A has the button on odd-numbered hands and seat B on even-numbered hands.

= Betting

The *button acts first pre-flop*. In *all later rounds of betting*, including the final one, *the big blind acts first*.

A bot may *check* only when there is nothing to call. When there is a wager to call, it may *fold* or *call*. A bot may not fold when it could check. When a bot decides to *raise*, it specifies its total wager for the round (note: raise _to_, not raise _by_). The minimum raise is:

#box(stroke: 0.6pt, inset: 4pt)[Minimum Raise = Current Wager + Cost to Call + max(Big Blind, Cost to Call)]

If going all in amounts to less than this, the minimum raise is all in. The maximum raise is all in, or the most that the opponent can match, whichever is smaller.

Once the bots are *all in*, every remaining betting round is skipped. Since both stacks start equal, a called all-in always leaves both bots all in.

#boxed[*Example (smallest raise).* Pre-flop, the button has wagered 10 and faces the big blind of 20, so its cost to call is 10. The minimum raise is to 10 + 10 + max(20, 10) = *40*. The maximum raise is all in, to *5000*.]

= The Guillotine

== The Doomed Card

The doomed card is the *highest-ranked of the five board cards*, with the ace ranking high. If two or more cards tie for the highest rank, *the one dealt first is doomed*. The flop cards count in the order in which they were dealt.

#boxed[*Example (tie for highest).* The board is #cards("Kh 9h 5c 2h Ks"). The two kings tie for the highest rank, and #card("Kh") was dealt first, so it is doomed. If both bots keep, the board becomes #cards("9h 5c 2h Ks").]

== The Guillotine Phase

Both bots see the river and the doomed card, and then *simultaneously and secretly* choose one of the following:

- *Keep*: retain both hole cards.
- *Sacrifice*: give up exactly one hole card, of any rank or suit.

#block(breakable: false)[Neither bot learns that the other has chosen, and the choices are revealed together only after both have been made. The outcome is determined as follows:

#booktabs(
  columns: (auto, auto, auto, 1fr),
  header: ([Choices], [Doomed card], [Final board], [Hole cards left]),
  [Both keep], [Cut], [4 cards], [2 each],
  [Exactly one sacrifices], [Saved for both bots], [5 cards], [1 for the sacrificer, 2 for the other],
  [Both sacrifice], [Cut (the sacrifices cancel)], [4 cards], [2 each],
)]

The following rules also apply:

- A *sacrificed card* is shown to both bots and leaves the hand. It is neither added to the board nor returned to the deck.
- *Cancelled sacrifices stay hidden*: neither bot learns which card the other offered.
- A *cut card* leaves the hand for good.
- There is *no folding, checking, or betting* in this phase.

#boxed[*Note: An invalid choice, a card that the bot does not hold, or a timeout in this phase counts as Keep.*]

== Origin of the Cut Card

The table below shows where the cut card came from over 200,000 hands between two bots that always keep. The highest rank is tied on about one board in seven.

#align(center, booktabs(
  columns: (auto, auto),
  align: (left, right),
  header: ([Street on which the cut card was dealt], [Share of hands]),
  [Flop], [64.5%],
  [Turn], [18.5%],
  [River], [17.1%],
))
#align(center, text(size: 8pt)[Shares may not sum to 100% because of rounding.])

= Showdown

If both bots remain in the hand after the final betting round, the hand proceeds to showdown. *Each bot's best five-card hand* is made from its remaining hole cards (one or two) and the final board (four or five cards), using both hole cards, one, or none. After a cut each bot chooses from six cards; after a save, the bot that sacrificed chooses from six and the other from seven, as in Texas Hold'em. Hands rank by the *standard Texas Hold'em hierarchy* (Section 9), and an ace may be high or low in a straight. The *higher-ranked hand wins the pot*.

*In case of a tie, the pot is split equally.* Both bots have contributed the same number of chips by this point, so there is never an odd chip. Hands are scored with `pkbot.hands.score(cards)`, which is provided in the kit and is the same function that the engine uses.

#heading(numbering: none, level: 2)[Worked Example]

#block(breakable: false)[The board is #cards("Qd 8s 8c 4h 3d"), so #card("Qd") is doomed. Bot A holds #cards("Qs Jc") and Bot B holds #cards("Tc Th"). Four of the possible outcomes are shown below.

#align(center, booktabs(
  columns: (auto, auto, auto, auto, auto),
  align: (left, left, left, left, center),
  header: ([A's choice], [B's choice], [A's hand], [B's hand], [Winner]),
  [Keep], [Keep], [Pair of eights], [Tens and eights], [B],
  [Sacrifice #card("Jc")], [Keep], [Queens and eights], [Tens and eights], [A],
  [Keep], [Sacrifice #card("Th")], [Queens and eights], [Pair of eights], [A],
  [Sacrifice #card("Jc")], [Sacrifice #card("Th")], [Pair of eights], [Tens and eights], [B],
))]

= Hand Rankings

Every five-card hand is one of the ten kinds below, listed from best to weakest. A higher kind beats any lower kind: any flush beats any straight, and any pair beats a high card. In the examples, the cards in grey are kickers, and T stands for ten.

#let kick(c) = text(fill: luma(150), c.at(0) + (s: "♠", h: "♥", d: "♦", c: "♣").at(c.at(1)))
#let example(s, used) = s.split(" ").enumerate().map(((i, c)) => if i < used { card(c) } else { kick(c) }).join(" ")
#align(center, booktabs(
  columns: (auto, auto, auto, auto),
  align: (center, left, left, left),
  header: ([], [Hand], [What it is], [Example]),
  [1], [Royal flush], [A, K, Q, J, 10, all one suit], example("As Ks Qs Js Ts", 5),
  [2], [Straight flush], [Five in a row, all one suit], example("9h 8h 7h 6h 5h", 5),
  [3], [Four of a kind], [Four cards of one rank], example("Qc Qd Qh Qs 4d", 4),
  [4], [Full house], [Three of a kind and a pair], example("Kd Ks Kh 7c 7s", 5),
  [5], [Flush], [Any five of one suit], example("Ad Jd 9d 6d 2d", 5),
  [6], [Straight], [Five in a row, any suits], example("Tc 9d 8s 7h 6c", 5),
  [7], [Three of a kind], [Three cards of one rank], example("8s 8h 8d Kc 3s", 3),
  [8], [Two pair], [Two different pairs], example("Jh Jc 4s 4d As", 4),
  [9], [Pair], [Two cards of one rank], example("9c 9s Ad 7h 2c", 2),
  [10], [High card], [None of the above], example("Ah Qc 9s 6d 3h", 1),
))

Between two hands of the same kind:

- *Higher cards win.* A pair of kings beats a pair of nines, and a king-high flush beats a jack-high flush. Two pair compare the higher pair first, then the lower pair.
- *If still equal, the kickers decide*, highest first: a pair of nines with an ace beats a pair of nines with a king.
- *Suits never rank.* Two hands with the same five ranks split the pot.
- *The ace* is high, and low only in the straight A 2 3 4 5, the lowest straight.

= Bot Interface

#block(breakable: false)[The engine sends the bot a full view of the game at every decision. The fields that are new for this variant are listed below.

#booktabs(
  columns: (auto, 1fr),
  header: ([Field], [Meaning]),
  [`phase`], [`"bet"` or `"guillotine"` (or `"over"` when the hand ends)],
  [`street`], [Number of board cards dealt so far: 0, 3, 4, or 5 (a cut card still counts)],
  [`board`], [The board in play: 5 cards in the guillotine phase, then 4 after a cut],
  [`doomed_card`], [The doomed card, from the guillotine phase onward],
  [`cut_card`], [The doomed card once it has been cut, otherwise none],
  [`my_sacrificed_card`, \ `opp_sacrificed_card`], [What each bot gave up in this hand, once revealed],
  [`legal_actions`], [`keep` and `sacrifice` in the guillotine phase],
)]

In `pkbot`, `PokerState.street` is `'guillotine'` during the guillotine phase and `'river'` during the final betting round. The full protocol, a description of `PokerState`, and examples are given in the bot guide included in the kit.

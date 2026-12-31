// Shared look for the rulebook's Typst files (variant.typ, figures/*.typ):
// ISTC ink and accent, Inter, and the small helpers they all use.

#let ink = rgb("#1a1330")
#let accent = rgb("#6423e0")
#let accent-mid = rgb("#9d84ff")
#let accent-soft = rgb("#c4b5fd")
#let soft = rgb("#f6f5fa")
#let line-col = rgb("#d3cfde")
#let muted = rgb("#5b5470")
#let red-suit = rgb("#c8102e")

// highlight wording or a number the organiser still has to settle; set
// draft to false for the published edition (nothing may be highlighted then)
#let draft = true
#let confirm(body) = if draft { highlight(fill: rgb("#ffe9a8"), extent: 1pt)[#body] } else { body }

#let note(body) = block(fill: soft, inset: 8pt, radius: 3pt, stroke: (left: 2pt + accent), width: 100%, body)
#let key(body) = text(weight: "bold", fill: accent, body)
#let tick(v) = text(7pt, font: "Inter")[#v]

// a playing card: card("Ks"), red suits in red
#let card(c) = {
  let suit = c.at(1)
  let sym = (s: "♠", c: "♣", h: "♥", d: "♦").at(suit)
  let col = if suit in ("h", "d") { red-suit } else { ink }
  box(baseline: 25%, inset: (x: 2.5pt, y: 2pt), radius: 2pt, stroke: 0.6pt + line-col, fill: white,
    text(9pt, weight: "bold", fill: col)[#c.at(0)#sym])
}
#let cards(s) = s.split(" ").map(card).join(h(1.5pt))

#let doc(title: "", subtitle: "", body) = {
  set document(title: title, author: "ISTC")
  set page(paper: "a4", margin: (x: 2cm, top: 2cm, bottom: 2.2cm),
    footer: context [
      #set text(8pt, fill: muted)
      #title #h(1fr) #counter(page).display("1 of 1", both: true)
    ])
  set text(font: "Inter", size: 10pt, fill: ink, lang: "en", region: "gb")
  set par(justify: false, leading: 0.6em, spacing: 0.85em)
  set heading(numbering: "1.1", supplement: [section])
  show heading.where(level: 1): it => {
    v(0.9em)
    block(below: 0.6em)[#text(15pt, weight: "bold", fill: accent)[#counter(heading).display() #h(0.3em) #it.body]]
  }
  show heading.where(level: 2): it => block(above: 0.9em, below: 0.45em)[#text(10.5pt, weight: "bold")[#it.body]]
  show raw: set text(font: "JetBrains Mono", size: 8.8pt)
  set table(stroke: 0.5pt + line-col, inset: (x: 6pt, y: 4.5pt), fill: (_, y) => if y == 0 { soft })
  show table.cell.where(y: 0): set text(weight: "bold")
  set list(indent: 0.3em, body-indent: 0.45em, spacing: 0.55em)
  set enum(indent: 0.3em, body-indent: 0.45em, spacing: 0.55em)
  set figure(numbering: none)
  show figure.caption: it => it.body
  body
}

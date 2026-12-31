"""Reference check for the TELL golden files: parses each .tell file, replays
every hand under the Guillotine Hold'em rules (contracts/bot-view.md, betting
rules; VARIANT.md), scores showdowns by brute force over every 5-card
subset, and checks each hand's net and the footer. Then compares the parse
with the file's .expected.json, the canonical form both parsers (pkbot.tell,
tell.ts) are tested against.

    python3 contracts/tell-golden/check.py            # check
    python3 contracts/tell-golden/check.py --write    # (re)write .expected.json

Standard library only, Python 3.9+. A reference, not the engine: slow and
simple on purpose.
"""

import itertools
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
RANKS = "23456789TJQKA"
CARD = re.compile(r"^[2-9TJQKA][cdhs]$")
BET_TOKEN = re.compile(r"(f|k|c|r\d+)(?:!([itx]))?")
GUILLOTINE = re.compile(r"^x(k|[2-9TJQKA][cdhs])(?:!([itx]))?,(k|[2-9TJQKA][cdhs])(?:!([itx]))?([-+])([2-9TJQKA][cdhs])$")


class Bad(Exception):
    pass


# --- parsing --------------------------------------------------------------


def cards(s):
    out = [s[i:i + 2] for i in range(0, len(s), 2)]
    for c in out:
        if c != "??" and not CARD.match(c):
            raise Bad(f"bad card {c!r}")
    return out


def parse_segment(seg):
    if seg.startswith("x"):
        m = GUILLOTINE.match(seg)
        if not m:
            raise Bad(f"bad guillotine segment {seg!r}")
        a, fa, b, fb, mark, doomed = m.groups()
        return {"kind": "guillotine", "a": a, "b": b, "forced": {"a": fa, "b": fb},
                "doomed": doomed, "cut": mark == "-"}
    tokens, pos = [], 0
    while pos < len(seg):
        m = BET_TOKEN.match(seg, pos)
        if not m:
            raise Bad(f"bad action at {seg[pos:]!r}")
        act, forced = m.groups()
        tok = {"action": {"f": "fold", "k": "check", "c": "call"}.get(act, "raise")}
        if act.startswith("r"):
            tok["to"] = int(act[1:])
        if forced:
            tok["forced"] = forced
        tokens.append(tok)
        pos = m.end()
    return {"kind": "bet", "actions": tokens}


def fields(text):
    """`key=value key=value ...`: integers, A,B pairs, or text."""
    out = {}
    for item in text.split(" "):
        m = re.match(r"^([a-z_]+)=(\S+)$", item)
        if not m:
            raise Bad(f"bad field {item!r}")
        k, v = m.groups()
        if re.match(r"^[+-]?\d+$", v):
            out[k] = int(v)
        elif re.match(r"^[+-]?\d+,[+-]?\d+$", v):
            a, b = v.split(",")
            out[k] = {"a": int(a), "b": int(b)}
        else:
            out[k] = v
    return out


def add_actors(segments, button):
    """Heads-up, so actions alternate inside a betting segment: the button
    acts first pre-flop (segment 0), the other seat first on every later
    street. Guillotine segments name both seats already."""
    btn = button.lower()
    other = "b" if btn == "a" else "a"
    for i, seg in enumerate(segments):
        if seg["kind"] != "bet":
            continue
        actor = btn if i == 0 else other
        for tok in seg["actions"]:
            tok["by"] = actor
            actor = "b" if actor == "a" else "a"


def parse(path):
    lines = path.read_text().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    m = re.match(r"^#!tell (\d+) (.+)$", lines[0])
    if not m or m.group(1) != "2":
        raise Bad("header")
    header = fields(m.group(2))
    for seat, line in zip("ab", lines[1:3]):
        if not line.startswith(f"#{seat} ") or len(line) == 3 or "\t" in line:
            raise Bad(f"line {seat} must be '#{seat} <name>'")
        header[seat] = line[3:]
    for k in ("match", "engine", "a", "b", "hands", "stack", "sb", "bb"):
        if k not in header:
            raise Bad(f"header missing {k}")
    footer, hands = None, []
    for line in lines[3:]:
        if line.startswith("#= "):
            footer = fields(line[3:])
            continue
        if line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) != 7:
            raise Bad(f"hand line has {len(f)} fields")
        holes = f[2].split(" ")
        streets = f[4].split(" ") if f[4] else []
        board = [c for s in streets for c in cards(s)]
        t = f[6].split(",")
        segments = [parse_segment(s) for s in f[3].split("/")]
        add_actors(segments, f[1])
        hands.append({
            "hand": int(f[0]),
            "button": f[1],
            "holes": {"a": cards(holes[0]), "b": cards(holes[1])},
            "segments": segments,
            "board": board,
            "net": int(f[5]),
            "time_ms": {"a": int(t[0]), "b": int(t[1])},
        })
    return {"header": header, "hands": hands, "footer": footer}


# --- scoring --------------------------------------------------------------


def score5(hand):
    rs = sorted((RANKS.index(c[0]) for c in hand), reverse=True)
    flush = len({c[1] for c in hand}) == 1
    uniq = sorted(set(rs), reverse=True)
    straight = None
    if len(uniq) == 5 and uniq[0] - uniq[4] == 4:
        straight = uniq[0]
    elif uniq == [12, 3, 2, 1, 0]:
        straight = 3
    counts = sorted(((rs.count(r), r) for r in set(rs)), reverse=True)
    shape = [c for c, _ in counts]
    order = [r for _, r in counts]
    if straight is not None and flush:
        return (8, straight)
    if shape == [4, 1]:
        return (7, *order)
    if shape == [3, 2]:
        return (6, *order)
    if flush:
        return (5, *rs)
    if straight is not None:
        return (4, straight)
    if shape == [3, 1, 1]:
        return (3, *order)
    if shape == [2, 2, 1]:
        return (2, *order)
    if shape == [2, 1, 1, 1]:
        return (1, *order)
    return (0, *rs)


def best(cs):
    return max(score5(h) for h in itertools.combinations(cs, 5))


# --- replay ---------------------------------------------------------------


def replay(h, hd):
    stack, sb, bb = hd["stack"], hd["sb"], hd["bb"]
    btn = h["button"]
    other = "b" if btn == "A" else "a"
    btn = btn.lower()
    put = {btn: sb, other: bb}  # chips in the pot this hand
    holes = {s: list(h["holes"][s]) for s in "ab"}
    known = all("??" not in holes[s] for s in "ab")
    segs = list(h["segments"])
    board = h["board"]
    stats = {"showdown": False, "guillotine": False, "cut": False, "sacrifices": {"a": 0, "b": 0},
             "illegal": {"a": 0, "b": 0}, "timeouts": {"a": 0, "b": 0}}

    def count_forced(seat, letter):
        if letter == "i":
            stats["illegal"][seat] += 1
        elif letter == "t":
            stats["timeouts"][seat] += 1

    def behind(s):
        return stack - put[s]

    def bet_round(seg, first, wager):
        """Plays one betting segment; returns the folder or None."""
        if seg["kind"] != "bet":
            raise Bad("expected a betting segment")
        acts = seg["actions"]
        if behind("a") == 0 or behind("b") == 0:
            if acts:
                raise Bad("betting while someone is all in")
            return None
        if not acts:
            raise Bad("empty betting segment with chips behind")
        actor, n_acted, last_raise = first, 0, bb
        for i, tok in enumerate(acts):
            opp = "b" if actor == "a" else "a"
            cost = min(wager[opp] - wager[actor], behind(actor))
            a = tok["action"]
            if tok["by"] != actor:
                raise Bad(f"parsed actor {tok['by']} but {actor} is to act")
            if tok.get("forced"):
                want = "check" if cost == 0 else "fold"
                if a != want:
                    raise Bad(f"forced {a} where the engine plays {want}")
                count_forced(actor, tok["forced"])
            if a == "fold":
                if cost == 0:
                    raise Bad("fold when check is legal")
                if i != len(acts) - 1:
                    raise Bad("actions after a fold")
                return actor
            if a == "check":
                if cost != 0:
                    raise Bad("check facing a bet")
            elif a == "call":
                if cost == 0:
                    raise Bad("call with nothing to call")
                wager[actor] += cost
                put[actor] += cost
            else:
                hi = wager[actor] + min(behind(actor), behind(opp) + cost)
                lo = min(hi, wager[actor] + cost + max(cost, bb))
                if behind(opp) == 0 or behind(actor) <= cost:
                    raise Bad("raise not legal")
                if not lo <= tok["to"] <= hi:
                    raise Bad(f"raise to {tok['to']} outside [{lo}, {hi}]")
                add = tok["to"] - wager[actor]
                wager[actor] += add
                put[actor] += add
            n_acted += 1
            done = n_acted >= 2 and wager["a"] == wager["b"]
            if a == "call" and (behind("a") == 0 or behind("b") == 0):
                done = True
            if done and i != len(acts) - 1:
                raise Bad("actions after the round closed")
            actor = opp
        if not (wager["a"] == wager["b"] and n_acted >= 2):
            raise Bad("betting round didn't close")
        return None

    def take():
        if not segs:
            raise Bad("ran out of segments")
        return segs.pop(0)

    def finish(folder):
        if folder:
            winner = "b" if folder == "a" else "a"
            net_a = put["b"] if winner == "a" else -put["a"]
            return net_a
        stats["showdown"] = True
        if not known:
            raise Bad("showdown with hidden holes")
        sa, sb_ = best(holes["a"] + board), best(holes["b"] + board)
        if put["a"] != put["b"]:
            raise Bad("unequal pots at showdown")
        return 0 if sa == sb_ else (put["b"] if sa > sb_ else -put["a"])

    # pre-flop: button first, blinds already in
    folder = bet_round(take(), btn, {btn: sb, other: bb})
    if folder:
        if segs or board:
            raise Bad("cards or actions after the hand ended")
        return finish(folder), stats
    for street in (3, 4):
        if len(board) < street:
            raise Bad("board too short")
        folder = bet_round(take(), other, {"a": 0, "b": 0})
        if folder:
            if segs or len(board) != street:
                raise Bad("cards or actions after the hand ended")
            return finish(folder), stats
    # The river: dealt with no betting before the guillotine phase.
    if len(board) != 5:
        raise Bad("a hand past the turn needs a 5-card board")
    seg = take()
    if seg["kind"] != "guillotine":
        raise Bad("the river must be followed by the guillotine phase")
    # Highest rank, ace high; the first dealt on a tie. Worked out here from
    # scratch, not taken from the file.
    top = max(RANKS.index(c[0]) for c in board)
    doomed = next(c for c in board if RANKS.index(c[0]) == top)
    if seg["doomed"] != doomed:
        raise Bad(f"doomed card {seg['doomed']} in file, the board dooms {doomed}")
    stats["guillotine"] = True
    for s in "ab":
        choice = seg[s]
        if seg["forced"][s]:
            if choice != "k":
                raise Bad(f"forced guillotine choice {choice} (the engine plays k)")
            count_forced(s, seg["forced"][s])
        if choice != "k" and choice not in holes[s] and "??" not in holes[s]:
            raise Bad(f"{s} sacrificed {choice}, not a hole card (should have been written k)")
    # Exactly one sacrifice saves the doomed card and takes that hole card.
    # Both keeping, or both sacrificing (they cancel), cuts it.
    givers = [s for s in "ab" if seg[s] != "k"]
    cut = len(givers) != 1
    if seg["cut"] != cut:
        raise Bad("the doomed card is cut unless exactly one player sacrifices")
    if not cut:
        s = givers[0]
        holes[s].remove(seg[s] if seg[s] in holes[s] else "??")
        stats["sacrifices"][s] += 1
    else:
        stats["cut"] = True
        board = [c for c in board if c != doomed]
    folder = bet_round(take(), other, {"a": 0, "b": 0})
    if segs:
        raise Bad("actions after the river's betting round")
    return finish(folder), stats


def check_file(path):
    doc = parse(path)
    hd, hands, ft = doc["header"], doc["hands"], doc["footer"]
    totals = {"net": 0, "showdowns": 0, "cuts": 0, "sac": {"a": 0, "b": 0}, "t": {"a": 0, "b": 0},
              "illegal": {"a": 0, "b": 0}, "timeouts": {"a": 0, "b": 0}}
    if [h["hand"] for h in hands] != list(range(1, len(hands) + 1)):
        raise Bad("hand numbers not 1..n")
    if len(hands) != hd["hands"]:
        raise Bad("hand count differs from header")
    for h in hands:
        try:
            net, st = replay(h, hd)
        except Bad as e:
            raise Bad(f"hand {h['hand']}: {e}")
        if net != h["net"]:
            raise Bad(f"hand {h['hand']}: net {h['net']} in file, replay gives {net}")
        totals["net"] += net
        totals["showdowns"] += st["showdown"]
        totals["cuts"] += st["cut"]
        for s in "ab":
            totals["sac"][s] += st["sacrifices"][s]
            totals["t"][s] += h["time_ms"][s]
            totals["illegal"][s] += st["illegal"][s]
            totals["timeouts"][s] += st["timeouts"][s]
    if ft is None:
        raise Bad("no footer")
    want = {
        "net": {"a": totals["net"], "b": -totals["net"]},
        "hands": len(hands),
        "showdowns": totals["showdowns"],
        "time_ms": totals["t"],
        "cuts": totals["cuts"],
        "sacrifices": totals["sac"],
        "illegal": totals["illegal"],
        "timeouts": totals["timeouts"],
    }
    for k, v in want.items():
        if ft.get(k) != v:
            raise Bad(f"footer {k} is {ft.get(k)}, hands give {v}")
    return doc


def main():
    write = "--write" in sys.argv
    failures = 0
    for path in sorted(HERE.glob("*.tell")):
        try:
            doc = check_file(path)
        except Bad as e:
            print(f"FAIL {path.name}: {e}")
            failures += 1
            continue
        exp = path.with_suffix(".expected.json")
        text = json.dumps(doc, indent=1) + "\n"
        if write:
            exp.write_text(text)
            print(f"ok   {path.name} (wrote {exp.name})")
        elif not exp.exists() or json.loads(exp.read_text()) != doc:
            print(f"FAIL {path.name}: parse differs from {exp.name}")
            failures += 1
        else:
            print(f"ok   {path.name}")
    print("all good" if not failures else f"{failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

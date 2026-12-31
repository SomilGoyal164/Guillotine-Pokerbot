'''
Makes the Examples of contracts/bot-view.md and bot-view-examples.json by
replaying the golden TELL files through rules.py and engine/view.py from
one seat's side.

    python dev/tests/golden/make_view_examples.py <out folder>

Writes examples.md (paste it over the contract's Examples section) and
bot-view-examples.json.
'''
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(KIT), str(KIT / 'bots')]

from engine import rules  # noqa: E402
from engine.view import result, view  # noqa: E402
from pkbot import tell  # noqa: E402

GOLDEN = Path(__file__).resolve().parent


def messages(path, seat, bank=30000):
    '''
    Every message `seat` gets in the match, with the hand line it came from.
    Time is charged a hand at a time, at hand_end, from the file's times.
    '''
    match = tell.load(path)
    head = match.header
    game = rules.Game(hands=head['hands'], stack=head['stack'], sb=head['sb'], bb=head['bb'])
    out, seq, bankroll = [], 0, 0
    for h in match.hands:
        board = h.board
        top = h.holes['a'] + h.holes['b'] + board
        hand = rules.new_hand(game, h.button.lower(), tuple(top) + tuple(c for c in rules.DECK if c not in top))
        seq += 1
        out.append((h, {'type': 'hand_start', 'seq': seq, 'view': view(hand, seat, h.hand, bankroll, bank, asking=False)}))
        for seg in h.segments:
            if seg.kind == 'guillotine':
                seq += 1
                out.append((h, {'type': 'act', 'seq': seq, 'view': view(hand, seat, h.hand, bankroll, bank)}))
                choice = {s: rules.Action('keep') if getattr(seg, s) == 'k' else rules.Action('sacrifice', card=getattr(seg, s))
                          for s in 'ab'}
                hand = rules.play_guillotine(hand, choice, seg.forced)
                continue
            for a in seg.actions:
                if a.by == seat:
                    seq += 1
                    out.append((h, {'type': 'act', 'seq': seq, 'view': view(hand, seat, h.hand, bankroll, bank)}))
                hand = rules.play_bet(hand, rules.Action(a.action, to=a.to), a.forced)
        bankroll += hand.net[seat]
        bank -= h.time_ms[seat]
        seq += 1
        out.append((h, {'type': 'hand_end', 'seq': seq, 'view': view(hand, seat, h.hand, bankroll, bank),
                        'result': result(hand, seat)}))
    seq += 1
    out.append((None, {'type': 'bye', 'seq': seq, 'bankroll': bankroll}))
    return out


def fmt(msg):
    '''
    The contract's layout: a few fields a line.
    '''
    if 'view' not in msg:
        return json.dumps(msg, separators=(',', ':'))
    v = msg['view']
    d = lambda keys: ','.join(f'{json.dumps(k)}:{json.dumps(v[k], separators=(",", ":"))}' for k in keys)  # noqa: E731
    lines = [f'{{"type":"{msg["type"]}","seq":{msg["seq"]},"view":{{',
             ' ' + d(['hand', 'hands', 'seat', 'button', 'street', 'phase']) + ',',
             ' ' + d(['board', 'doomed_card', 'cut_card']) + ',',
             ' ' + d(['my_cards', 'my_sacrificed_card', 'opp_sacrificed_card']) + ',',
             ' ' + d(['my_stack', 'opp_stack', 'my_wager', 'opp_wager', 'pot']) + ',',
             ' ' + d(['cost_to_call', 'legal_actions', 'raise_bounds']) + ',',
             ' "history":[']
    hist = [json.dumps(e, separators=(',', ':')) for e in v['history']]
    lines += ['  ' + e + (',' if i < len(hist) - 1 else '],') for i, e in enumerate(hist)]
    if not hist:
        lines[-1] += '],'
    tail = ' ' + d(['bankroll', 'time_bank_ms']) + '}'
    if 'result' in msg:
        tail += ',\n "result":' + json.dumps(msg['result'], separators=(',', ':'))
    lines.append(tail + '}')
    return '\n'.join(lines)


def pick(msgs, hand, kind, n=0):
    found = [m for h, m in msgs if h is not None and h.hand == hand and m['type'] == kind]
    return found[n]


def main(out):
    out = Path(out)
    ex = messages(GOLDEN / 'tell-example.tell', 'a')
    gu = messages(GOLDEN / 'guillotine.tell', 'b')
    sections = [
        ('hand_start (hand 1, seat A)', None, pick(ex, 1, 'hand_start'), 'Reply: `{"seq":1,"ok":true}`'),
        ('Pre-flop decision', 'The button acts first pre-flop.', pick(ex, 1, 'act', 0),
         'Reply: `{"seq":2,"action":"raise","to":60}`. B calls.'),
        ('Flop decision', 'B (no button) checked first.', pick(ex, 1, 'act', 1), 'Reply: `{"seq":3,"action":"check"}`.'),
        ('Turn decision', 'B raised to 120.', pick(ex, 1, 'act', 2), 'Reply: `{"seq":4,"action":"call"}`.'),
        ('Guillotine phase', 'The river `3s` is dealt with no betting. The doomed card is `Ks`, the highest on '
         'the board. Both bots are asked at once; neither view holds anything from the other\'s choice.',
         pick(ex, 1, 'act', 3), 'Reply: `{"seq":5,"action":"keep"}`. B keeps too, so `Ks` is cut.'),
        ('River betting after a cut', 'Both kept: `cut_card` is `Ks`, the board is 4 cards, and both choices '
         'are in the history. B checked first.', pick(ex, 1, 'act', 4), 'Reply: `{"seq":6,"action":"check"}`.'),
        ('Terminal state: showdown', 'B\'s pair of sevens beats A\'s ace high: the king that would have paired '
         'A was cut.', pick(ex, 1, 'hand_end'), 'Reply: `{"seq":7,"ok":true}`'),
        ('Terminal state: fold', 'Hand 3: B folds A out on the flop. `opp_cards` is null.', pick(ex, 3, 'hand_end'), None),
        ('River betting after a save', 'Hand 5, the worked example of `VARIANT.md`: A sacrificed `Jc` and B '
         'kept, so the doomed `Qd` is saved for both. A has one hole card left.', pick(ex, 5, 'act', 4),
         'Reply: `{"seq":{seq},"action":"check"}`.'),
        ('All in before the river', 'Hand 8 of `contracts/tell-golden/guillotine.tell` from seat B: all in '
         'pre-flop, so there is no betting after the flop, but the guillotine phase still runs.',
         pick(gu, 8, 'act', 0), 'Reply: `{"seq":{seq},"action":"keep"}`. After it the hand goes straight to showdown.'),
    ]
    md = ['## Examples', '',
          'Default game (5000 stacks, blinds 10/20). Most come from the TELL example',
          '(`TELL.md`, `contracts/tell-golden/tell-example.tell`) from seat A\'s side.',
          'In hand 1 A has the button with `AsKd`, B has `8h7c`, the actions are',
          '`r60c/kk/r120c/xk,k-Ks/kk` on `2c7d9h Ks 3s`. Made by the kit\'s',
          '`tests/golden/make_view_examples.py`; the kit tests every one against',
          'the engine.', '',
          '### hello', '', '```json',
          '{"type":"hello","seq":0,"protocol":2,"engine":"1.0.0","seat":"A",',
          ' "game":{"hands":5,"stack":5000,"sb":10,"bb":20},',
          ' "limits":{"per_action_ms":2000,"bank_ms":30000,"startup_ms":10000}}', '```', '',
          'Reply: `{"seq":0,"protocol":2,"pkbot":"1.0.0"}`', '']
    chosen = []
    for title, text, msg, after in sections:
        md += [f'### {title}', '']
        if text:
            md += [text, '']
        md += ['```json', fmt(msg), '```', '']
        if after:
            md += [after.replace('{seq}', str(msg['seq'])), '']
        chosen.append(msg)
    bye = ex[-1][1]
    md += ['### bye', '', f'Seat A at the end of the 5-hand TELL example: {bye["seq"]} messages after `hello`.', '',
           '```json', fmt(bye), '```', '']
    (out / 'examples.md').write_text('\n'.join(md))
    (out / 'bot-view-examples.json').write_text(json.dumps(
        {'source': 'contracts/bot-view.md, Examples (vendored; refresh with the contract)', 'messages': chosen},
        indent=1) + '\n')


if __name__ == '__main__':
    main(sys.argv[1])

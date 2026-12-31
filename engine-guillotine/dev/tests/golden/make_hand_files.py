'''
Writes the hand-made TELL golden files (tell-example, guillotine) by scripting
hands through rules.py. check.py replays them independently.

    python dev/tests/golden/make_hand_files.py <out folder>
'''
import sys
from pathlib import Path
KIT = Path(__file__).resolve().parents[3]; OUT = Path(sys.argv[1])
sys.path[:0] = [str(KIT), str(KIT / 'bots')]
from engine import rules, tell
from engine.rules import Action

K, C, CALL, F = Action('keep'), Action('check'), Action('call'), Action('fold')
def R(n): return Action('raise', to=n)
def S(c): return Action('sacrifice', card=c)

def deck(a, b, board):
    head = a.split() + b.split() + board.split()
    return tuple(head) + tuple(c for c in rules.DECK if c not in head)

def play(button, a, b, board, script, game):
    '''script: list of bet Actions, or (choiceA, choiceB[, forced dict]) tuples for the guillotine.'''
    h = rules.new_hand(game, button, deck(a, b, board))
    forced_bets = {}
    for step in script:
        if isinstance(step, tuple):
            ca, cb, *f = step
            h = rules.play_guillotine(h, {'a': ca, 'b': cb}, f[0] if f else None)
        elif isinstance(step, list):     # [action, forced letter]
            h = rules.play_bet(h, step[0], step[1])
        else:
            h = rules.apply_bet(h, step)
    assert h.phase == 'over', (a, b, board, h.phase)
    return h

def write(name, match, names, hands, times, game):
    with open(OUT / f'{name}.tell', 'w', encoding='utf-8', newline='\n') as f:
        log = tell.TellWriter(f, match=match, game=game, names=names, engine='1.0.0')
        stats = {'net': {'a': 0, 'b': 0}, 'hands': 0, 'showdowns': 0, 'time_ms': {'a': 0, 'b': 0},
                 'illegal': {'a': 0, 'b': 0}, 'timeouts': {'a': 0, 'b': 0}, 'cuts': 0, 'sacrifices': {'a': 0, 'b': 0}}
        for i, (h, t) in enumerate(zip(hands, times), 1):
            log.hand(i, h, {'a': t[0], 'b': t[1]})
            stats['hands'] += 1
            stats['showdowns'] += h.showdown
            stats['cuts'] += h.cut is not None
            for s in 'ab':
                stats['sacrifices'][s] += h.sacrificed[s] is not None
            for s in 'ab':
                stats['net'][s] += h.net[s]
                stats['time_ms'][s] += t['ab'.index(s)]
                for e in h.history:
                    if e['seat'] == s:
                        stats['illegal'][s] += e.get('forced') == 'i'
                        stats['timeouts'][s] += e.get('forced') == 't'
        log.finish(stats)

g = rules.Game(hands=5)
# TELL.md's example: a cut, a pre-flop fold, a flop fold, a forced fold, a save.
example = [
    play('a', 'As Kd', '8h 7c', '2c 7d 9h Ks 3s', [R(60), CALL, C, C, R(120), CALL, (K, K), C, C], g),
    play('b', 'Qh 4c', '9s 9d', '', [F], g),
    play('a', 'Td 9d', 'Ah Ac', '5s 6s 7c', [R(60), R(180), CALL, R(300), F], g),
    play('b', 'Qd 3c', 'Jh 2s', '', [R(60), [None, 't']], g),
    play('a', 'Qs Jc', 'Tc Th', 'Qd 8s 8c 4h 3d', [CALL, C, C, C, C, C, (S('Jc'), K), C, C], g),
]
write('tell-example', 'm_8f2c1a', ('Notato', 'Fold Club'), example,
      [(14, 31), (2, 1), (9, 40), (2000, 2), (6, 5)], g)

g = rules.Game(hands=12)
down = [CALL, C, C, C, C, C]        # button calls, then check to the river
wx = ('Qs Jc', 'Tc Th', 'Qd 8s 8c 4h 3d')
guil = [
    # VARIANT.md's worked example, all four choices (A is Alice, B is Bob);
    # both sacrificing cancels out, so Qd is cut as when both keep
    play('a', *wx, down + [(K, K), C, C], g),
    play('b', *wx, down + [(S('Jc'), K), C, C], g),
    play('a', *wx, down + [(K, S('Th')), C, C], g),
    play('b', *wx, down + [(S('Jc'), S('Th')), C, C], g),
    # Kh 9h 5c 2h Ks: Kh (dealt first) is doomed and cut
    play('a', 'Ad 3c', 'Qc Jd', 'Kh 9h 5c 2h Ks', down + [(K, K), C, C], g),
    # three cards tied for highest: only the first dealt is cut
    play('b', 'Ad 3c', 'Qc Jd', '9c 9d 4s 9h 2c', down + [(K, K), C, C], g),
    # four tied (all four queens on the board, the flop's first one doomed)
    play('a', 'Ad 3c', 'Kc Jd', 'Qh Qc 4s Qd Qs', down + [(K, K), C, C], g),
    # all in pre-flop: the guillotine phase still runs, no betting after it
    play('b', 'As Ah', 'Kc Kd', 'Ks 7h 2c 5d 9s', [R(5000), CALL, (K, K)], g),
    play('a', 'As Ah', 'Kc Kd', 'Ks 7h 2c 5d 9s', [R(5000), CALL, (K, S('Kc'))], g),
    # forced choices: A timed out (keep), B's illegal choice turned into keep
    play('b', 'Ad 3c', 'Qc Jd', 'Kh 9h 5c 2h Ks', down + [(K, K, {'a': 't', 'b': 'i'}), C, C], g),
    # betting on the river after a save, and a fold there
    play('a', '7s 7d', 'Ac Kc', 'Ah 7c 2d 3h Jd', down + [(S('7d'), K), R(40), F], g),
    # a sacrifice that throws the hand away: B's king would have won after the cut
    play('b', 'Qs Qd', 'Kd 4c', 'Ac 9d 6h 2s Kh', down + [(K, S('Kd')), C, C], g),
]
write('guillotine', 'm_golden_guillotine', ('Alice', 'Bob'), guil, [(3, 4)] * 12, g)
for h in guil[:4]:
    print('worked example net A', h.net['a'], 'board', h.board, 'holes', dict(h.holes))

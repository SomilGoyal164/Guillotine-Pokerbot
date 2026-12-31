from pathlib import Path
root=Path(__file__).resolve().parents[1]/'engine-guillotine'
src=(root/'bots/guillotine_v5_grouped.py').read_text()
src=src.replace('from itertools import combinations','from itertools import combinations\nfrom functools import lru_cache',1)
needle='def action_weights(s, p, pairs):'
assert src.count(needle)==1
src=src.replace(needle,'''@lru_cache(maxsize=4)
def action_reference(board_names, hero_names):
    """Exact public-board hand-rank reference conditional on known blockers.
    Cache across decisions on the same board, independent of Monte Carlo draws.
    """
    board=[CARD[x] for x in board_names]
    unseen=[x for x in DECK if x not in board_names and x not in hero_names]
    scores={(a,b):evaluate(board+[CARD[a],CARD[b]]) for a,b in combinations(unseen,2)}
    ordered=sorted(scores.values())
    ranks={h:rank_in(ordered,h) for h in set(ordered)}
    return scores,ranks


def action_weights(s, p, pairs):''')
needle='''        board = [CARD[x] for x in s.board[:street]]
        scores = [evaluate(board + [CARD[a], CARD[b]]) for a, b in pairs]
        ordered = sorted(scores)
        # Relative made strength on this board, equal scores kept together.
        probs = {}
        for h in ordered:
            if h not in probs:
                r = rank_in(ordered, h)'''
assert src.count(needle)==1
src=src.replace(needle,'''        ref, ranks=action_reference(tuple(s.board[:street]),tuple(sorted(s.my_hand)))
        scores=[ref[pair] for pair in pairs]
        # Same likelihood curve as V5, with a fixed exact percentile.
        probs={}
        for h in set(scores):
            if h not in probs:
                r=ranks[h]''')
src=src.replace('Guillotine V5','Guillotine N3 fixed-reference ranking',1)
(root/'bots/guillotine_n3_exactrank.py').write_text(src)
# A different stress opponent: weak and strong hands bet; medium hands check.
src=(root/'bots/guillotine_v4.py').read_text()
needle='    if cost:\n        if cannot_win and eq == 0:'
assert src.count(needle)==1
src=src.replace(needle,'''    if not final and not cost and (eq>.76 or (eq<.35 and rng.random()<.65)):
        return mixed_bet(s,rng,1.15)
    if not final and not cost and .35<=eq<=.76 and rng.random()<.86:
        return ActionCheck()
    if cost:
        if cannot_win and eq == 0:''')
(root/'bots/n3_polar_check.py').write_text(src)

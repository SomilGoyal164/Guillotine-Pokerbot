"""Arena E generation 3 / V8 | ISTC Pokerbots | Python 3.12.

Built on V8, with cautious actual-card risk gating for virtual bluffs and river value. All statistics reset each match.
Preflop uses the embedded starting-hand table. Later streets model betting,
board changes and simultaneous offers. Only visible information is used.
"""
from copy import copy
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, deque
from itertools import combinations
from math import exp, expm1, log1p, sqrt
from random import Random
from time import monotonic

from eval7 import Card, evaluate
from pkbot import (ActionCall, ActionCheck, ActionFold, ActionKeep, ActionRaise,
                   ActionSacrifice, BaseBot, parse_args, run_bot)

RANKS = "23456789TJQKA"
DECK = tuple(r + s for r in RANKS for s in "cdhs")
RANK = {c: i // 4 for i, c in enumerate(DECK)}
CARD = {c: Card(c) for c in DECK}

# 96M independent simulated deals with no betting. Both sides offer the
# least costly card if the category or its main rank improves. Ties split.
# Row index = 13*low+high when suited, 13*high+low otherwise, deuce = 0.
# Opponent widths include suit multiplicity and account for our blockers.
WIDTHS = (0.02, 0.05, 0.1, 0.15, 0.25, 0.4, 0.6, 0.8, 1)
# (percentile from strongest, showdown equity versus the top fraction of starts). Units of 0.001.
PREFLOP = (
    (370, 198, 258, 388, 442, 477, 499, 514, 521, 530),  # 22
    (980, 151, 185, 263, 295, 312, 319, 322, 321, 317),  # 32s
    (977, 157, 188, 267, 297, 314, 324, 328, 327, 331),  # 42s
    (947, 161, 196, 274, 303, 320, 330, 333, 332, 347),  # 52s
    (923, 157, 190, 274, 304, 323, 331, 333, 334, 359),  # 62s
    (920, 136, 185, 264, 289, 310, 319, 322, 328, 363),  # 72s
    (860, 142, 203, 273, 293, 315, 325, 329, 342, 386),  # 82s
    (802, 137, 214, 276, 297, 320, 327, 332, 356, 407),  # 92s
    (730, 128, 224, 272, 302, 321, 330, 340, 380, 431),  # T2s
    (627, 134, 242, 286, 305, 326, 331, 360, 413, 457),  # J2s
    (531, 171, 247, 289, 310, 325, 344, 397, 450, 486),  # Q2s
    (422, 212, 260, 302, 307, 331, 380, 453, 490, 519),  # K2s
    (270, 271, 281, 293, 354, 409, 475, 524, 544, 563),  # A2s
    (995, 139, 172, 245, 276, 294, 302, 306, 306, 303),  # 32o
    (266, 206, 263, 392, 447, 483, 518, 536, 544, 563),  # 33
    (944, 170, 204, 281, 311, 325, 339, 346, 344, 350),  # 43s
    (908, 179, 209, 287, 317, 334, 348, 352, 349, 366),  # 53s
    (869, 175, 204, 291, 318, 336, 348, 351, 351, 379),  # 63s
    (866, 162, 206, 281, 304, 323, 337, 340, 346, 384),  # 73s
    (839, 138, 205, 276, 294, 315, 328, 333, 346, 393),  # 83s
    (769, 145, 225, 283, 304, 323, 333, 339, 363, 416),  # 93s
    (697, 129, 231, 278, 305, 323, 335, 346, 389, 441),  # T3s
    (609, 143, 244, 288, 307, 326, 336, 367, 421, 467),  # J3s
    (516, 169, 248, 292, 313, 329, 350, 404, 457, 494),  # Q3s
    (386, 210, 260, 301, 309, 334, 387, 461, 498, 528),  # K3s
    (232, 268, 284, 299, 357, 413, 482, 531, 552, 573),  # A3s
    (986, 146, 177, 250, 280, 295, 306, 312, 311, 316),  # 42o
    (962, 163, 191, 265, 296, 310, 324, 330, 329, 336),  # 43o
    (162, 209, 264, 395, 450, 496, 538, 556, 568, 597),  # 44
    (863, 194, 224, 300, 330, 344, 361, 366, 362, 385),  # 54s
    (817, 194, 222, 305, 334, 349, 364, 369, 368, 401),  # 64s
    (805, 174, 219, 296, 319, 334, 350, 356, 361, 405),  # 74s
    (781, 159, 218, 287, 306, 324, 341, 348, 361, 413),  # 84s
    (745, 138, 220, 281, 303, 318, 333, 341, 369, 425),  # 94s
    (661, 138, 235, 282, 309, 325, 339, 350, 398, 451),  # T4s
    (576, 141, 245, 293, 310, 326, 339, 373, 433, 478),  # J4s
    (468, 175, 252, 299, 318, 327, 353, 415, 469, 507),  # Q4s
    (351, 223, 268, 307, 315, 335, 395, 471, 509, 539),  # K4s
    (199, 275, 292, 304, 360, 423, 498, 542, 563, 584),  # A4s
    (971, 144, 179, 255, 286, 304, 314, 318, 316, 332),  # 52o
    (929, 168, 196, 270, 299, 316, 330, 335, 334, 352),  # 53o
    (893, 188, 212, 284, 313, 327, 344, 351, 348, 372),  # 54o
    (91, 218, 268, 410, 463, 521, 558, 576, 594, 627),  # 55
    (757, 205, 231, 315, 344, 364, 377, 380, 382, 420),  # 65s
    (742, 193, 235, 311, 334, 354, 369, 373, 380, 426),  # 75s
    (709, 184, 235, 301, 321, 344, 358, 364, 382, 435),  # 85s
    (673, 155, 231, 292, 313, 334, 347, 354, 391, 446),  # 95s
    (624, 136, 238, 284, 309, 328, 344, 354, 411, 462),  # T5s
    (519, 143, 251, 296, 315, 333, 345, 381, 447, 490),  # J5s
    (419, 176, 254, 302, 322, 336, 359, 428, 483, 519),  # Q5s
    (327, 225, 272, 311, 318, 342, 408, 483, 524, 550),  # K5s
    (166, 285, 293, 304, 361, 439, 512, 555, 579, 596),  # A5s
    (953, 144, 175, 258, 286, 305, 314, 317, 319, 345),  # 62o
    (914, 161, 192, 273, 300, 318, 332, 336, 337, 366),  # 63o
    (854, 181, 208, 290, 317, 332, 347, 353, 353, 387),  # 64o
    (796, 198, 219, 300, 328, 346, 362, 366, 368, 407),  # 65o
    (45, 212, 277, 441, 485, 541, 577, 597, 620, 656),  # 66
    (676, 203, 240, 327, 349, 368, 382, 385, 399, 445),  # 76s
    (658, 190, 242, 320, 336, 357, 371, 375, 402, 454),  # 86s
    (621, 165, 236, 310, 329, 350, 363, 367, 411, 465),  # 96s
    (561, 147, 241, 301, 327, 347, 358, 372, 433, 482),  # T6s
    (498, 142, 238, 297, 316, 337, 347, 391, 456, 498),  # J6s
    (367, 172, 250, 308, 325, 340, 365, 443, 496, 530),  # Q6s
    (273, 223, 270, 319, 323, 346, 426, 501, 538, 563),  # K6s
    (158, 266, 279, 298, 353, 448, 518, 560, 581, 597),  # A6s
    (938, 128, 173, 248, 272, 294, 304, 307, 314, 350),  # 72o
    (902, 148, 189, 264, 286, 306, 319, 325, 331, 371),  # 73o
    (845, 161, 204, 277, 299, 317, 334, 341, 347, 392),  # 74o
    (775, 182, 219, 291, 315, 336, 351, 357, 366, 414),  # 75o
    (724, 188, 225, 309, 330, 351, 366, 369, 385, 433),  # 76o
    (34, 206, 338, 470, 505, 561, 596, 621, 647, 682),  # 77
    (606, 185, 255, 328, 341, 366, 381, 385, 418, 469),  # 87s
    (564, 168, 256, 321, 335, 358, 372, 379, 428, 480),  # 97s
    (501, 149, 257, 312, 329, 353, 367, 390, 451, 497),  # T7s
    (443, 149, 261, 309, 322, 345, 356, 411, 475, 515),  # J7s
    (364, 167, 262, 308, 319, 338, 370, 455, 505, 538),  # Q7s
    (220, 212, 278, 323, 323, 354, 442, 515, 550, 574),  # K7s
    (116, 276, 301, 314, 371, 478, 541, 579, 597, 611),  # A7s
    (884, 129, 190, 256, 275, 298, 308, 313, 327, 372),  # 82o
    (875, 127, 189, 257, 275, 296, 309, 316, 330, 378),  # 83o
    (823, 147, 204, 270, 289, 308, 324, 332, 347, 400),  # 84o
    (751, 164, 217, 285, 302, 325, 341, 348, 367, 422),  # 85o
    (691, 171, 224, 302, 319, 342, 357, 362, 389, 442),  # 86o
    (633, 175, 244, 315, 326, 350, 365, 370, 404, 457),  # 87o
    (29, 200, 398, 501, 536, 587, 619, 646, 674, 708),  # 88
    (504, 173, 273, 335, 344, 368, 381, 397, 445, 496),  # 98s
    (456, 156, 279, 326, 338, 360, 374, 408, 466, 509),  # T8s
    (383, 155, 283, 323, 330, 354, 367, 430, 490, 528),  # J8s
    (312, 185, 286, 326, 331, 349, 390, 476, 522, 552),  # Q8s
    (214, 216, 290, 327, 319, 364, 457, 527, 559, 581),  # K8s
    (101, 264, 306, 312, 390, 502, 559, 591, 607, 619),  # A8s
    (833, 124, 202, 259, 280, 301, 310, 315, 342, 395),  # 92o
    (811, 130, 204, 262, 282, 302, 314, 321, 347, 403),  # 93o
    (787, 130, 206, 263, 284, 300, 315, 324, 353, 412),  # 94o
    (715, 145, 218, 276, 296, 317, 333, 339, 377, 434),  # 95o
    (642, 155, 224, 294, 313, 335, 348, 353, 399, 455),  # 96o
    (600, 156, 243, 306, 320, 344, 357, 365, 415, 469),  # 97o
    (555, 165, 266, 320, 328, 350, 363, 381, 431, 484),  # 98o
    (25, 187, 453, 527, 564, 612, 644, 671, 701, 734),  # 99
    (407, 159, 293, 329, 345, 367, 380, 423, 478, 521),  # T9s
    (348, 153, 300, 330, 341, 362, 382, 446, 504, 540),  # J9s
    (262, 184, 306, 335, 344, 359, 413, 493, 537, 565),  # Q9s
    (178, 209, 304, 331, 327, 389, 482, 544, 572, 592),  # K9s
    (95, 266, 321, 323, 431, 531, 578, 603, 616, 627),  # A9s
    (763, 114, 214, 259, 285, 305, 314, 324, 367, 419),  # T2o
    (736, 118, 219, 262, 288, 307, 319, 330, 374, 428),  # T3o
    (703, 124, 223, 267, 293, 307, 323, 336, 385, 440),  # T4o
    (667, 122, 221, 266, 292, 312, 326, 338, 397, 449),  # T5o
    (591, 131, 224, 281, 307, 327, 341, 356, 419, 470),  # T6o
    (537, 137, 247, 296, 315, 337, 350, 374, 437, 485),  # T7o
    (492, 141, 264, 309, 321, 343, 358, 394, 453, 499),  # T8o
    (449, 137, 282, 316, 329, 352, 363, 408, 467, 511),  # T9o
    (20, 173, 507, 565, 597, 640, 672, 701, 734, 759),  # TT
    (324, 141, 312, 328, 345, 367, 400, 461, 518, 550),  # JTs
    (217, 171, 313, 329, 347, 367, 431, 507, 550, 574),  # QTs
    (137, 214, 327, 336, 347, 421, 502, 562, 589, 604),  # KTs
    (69, 271, 345, 369, 482, 565, 603, 625, 635, 640),  # ATs
    (682, 120, 225, 266, 285, 305, 312, 343, 399, 444),  # J2o
    (652, 122, 230, 272, 290, 309, 318, 350, 407, 455),  # J3o
    (615, 127, 233, 275, 293, 309, 322, 357, 419, 466),  # J4o
    (570, 131, 235, 277, 295, 315, 327, 365, 433, 478),  # J5o
    (525, 130, 232, 284, 299, 320, 331, 378, 445, 489),  # J6o
    (483, 133, 248, 296, 306, 330, 341, 397, 463, 504),  # J7o
    (428, 139, 270, 309, 312, 336, 350, 417, 479, 518),  # J8o
    (377, 141, 286, 315, 322, 344, 364, 432, 493, 530),  # J9o
    (342, 126, 301, 314, 329, 351, 385, 449, 508, 540),  # JTo
    (16, 239, 564, 613, 638, 671, 698, 733, 764, 783),  # JJ
    (202, 179, 328, 339, 348, 385, 447, 521, 562, 584),  # QJs
    (113, 225, 340, 343, 369, 446, 519, 575, 599, 611),  # KJs
    (57, 281, 354, 430, 530, 595, 621, 638, 645, 648),  # AJs
    (582, 151, 230, 272, 292, 307, 326, 382, 436, 474),  # Q2o
    (546, 156, 233, 275, 295, 309, 332, 389, 444, 484),  # Q3o
    (510, 161, 238, 279, 299, 309, 335, 400, 456, 495),  # Q4o
    (462, 164, 240, 283, 303, 317, 342, 414, 471, 507),  # Q5o
    (413, 167, 241, 293, 310, 325, 350, 431, 485, 521),  # Q6o
    (401, 158, 249, 293, 304, 322, 353, 441, 493, 527),  # Q7o
    (333, 165, 268, 307, 312, 330, 373, 462, 509, 541),  # Q8o
    (297, 166, 286, 315, 323, 340, 396, 480, 525, 554),  # Q9o
    (256, 160, 305, 314, 330, 350, 417, 497, 540, 565),  # QTo
    (226, 171, 317, 322, 330, 366, 432, 509, 551, 573),  # QJo
    (11, 427, 630, 668, 685, 705, 736, 776, 797, 808),  # QQ
    (98, 260, 345, 359, 411, 472, 541, 594, 612, 621),  # KQs
    (41, 321, 377, 493, 572, 620, 641, 657, 658, 657),  # AQs
    (474, 194, 243, 281, 288, 313, 364, 438, 477, 506),  # K2o
    (437, 197, 246, 282, 290, 314, 368, 444, 485, 516),  # K3o
    (392, 199, 249, 288, 295, 315, 378, 455, 496, 527),  # K4o
    (357, 204, 251, 290, 296, 320, 390, 468, 511, 539),  # K5o
    (306, 202, 251, 300, 304, 329, 410, 487, 526, 553),  # K6o
    (279, 202, 266, 306, 304, 334, 426, 501, 537, 562),  # K7o
    (247, 201, 277, 307, 300, 346, 443, 513, 547, 570),  # K8o
    (208, 203, 294, 315, 311, 374, 467, 532, 562, 583),  # K9o
    (172, 196, 307, 315, 324, 403, 487, 549, 577, 593),  # KTo
    (143, 204, 323, 326, 352, 432, 507, 564, 589, 602),  # KJo
    (122, 250, 331, 342, 395, 455, 525, 580, 599, 610),  # KQo
    (7, 624, 721, 726, 744, 763, 799, 826, 832, 835),  # KK
    (38, 366, 434, 559, 620, 659, 669, 672, 668, 665),  # AKs
    (318, 259, 269, 275, 334, 391, 459, 510, 531, 552),  # A2o
    (288, 260, 275, 281, 338, 396, 466, 516, 539, 561),  # A3o
    (238, 260, 272, 281, 339, 402, 481, 527, 550, 573),  # A4o
    (193, 266, 279, 287, 344, 423, 498, 542, 567, 586),  # A5o
    (184, 249, 262, 278, 334, 433, 506, 549, 571, 587),  # A6o
    (152, 253, 282, 289, 348, 461, 525, 565, 584, 599),  # A7o
    (131, 250, 293, 294, 373, 488, 544, 579, 595, 609),  # A8o
    (107, 252, 306, 303, 414, 516, 565, 592, 606, 618),  # A9o
    (84, 252, 325, 348, 464, 550, 588, 610, 624, 630),  # ATo
    (75, 260, 338, 414, 514, 584, 610, 627, 636, 638),  # AJo
    (63, 307, 362, 481, 560, 608, 630, 646, 646, 646),  # AQo
    (51, 346, 417, 542, 608, 647, 659, 662, 657, 654),  # AKo
    (2, 866, 835, 864, 883, 890, 887, 881, 871, 866),  # AA
)


def start(a, b):
    x, y = RANK[a], RANK[b]
    if x < y:
        x, y = y, x
    return PREFLOP[13*y + x if a[1] == b[1] else 13*x + y]


PERCENTILE = {(a, b): start(a, b)[0] / 1000 for a, b in combinations(DECK, 2)}


def pre_equity(row, width):
    i = bisect_left(WIDTHS, width)
    if i == 0 or i == len(WIDTHS):
        return (row[1] if not i else row[-1]) / 1000
    t = (width - WIDTHS[i-1]) / (WIDTHS[i] - WIDTHS[i-1])
    return (row[i] * (1-t) + row[i+1] * t) / 1000


def clip(x, low=0., high=1.):
    return min(high, max(low, x))


def share(x, y):
    return 1. if x > y else 0. if x < y else .5


def rank_in(sorted_scores, value):
    # The average of the two insertion points gives half credit for ties.
    return (bisect_left(sorted_scores, value) + bisect_right(sorted_scores, value)) / (2*len(sorted_scores))


def shown_strength(s):
    """Rank the cards actually shown against legal holdings of the same size.

    This statistic is only available after a showdown. Low ranks are a
    proxy for bluffs. Marginal value bets can also end up in this group.
    """
    board = [CARD[c] for c in s.board]
    dead = set(s.my_hand + s.board) | {s.my_sacrificed_card, s.opp_sacrificed_card, s.cut_card}
    pool = [CARD[c] for c in DECK if c not in dead]
    shown = evaluate(board + [CARD[c] for c in s.opp_revealed_cards])
    if s.opp_sacrificed_card:
        scores = [evaluate(board + [c]) for c in pool]
    else:
        scores = [evaluate(board + [a, b]) for a, b in combinations(pool, 2)]
    return rank_in(sorted(scores), shown)


def opposing_bets(history):
    """Last opposing raise on each street, normalized to the matched pot."""
    bets = {}
    base = previous = 0
    last = None
    for e in history:
        st = e['street_cards']
        if st != last:
            base += 2*previous
            last, previous = st, 0
        if e['action'] == 'raise' and e['by'] == 'opp' and st and base:
            bets[st] = (previous > 0, (e['to']-previous)/(base+2*previous))
        previous = max(previous, e.get('to', 0))
    return bets


def early_strength(board, ours, shown):
    """Percentile at the time of the bet, before later cards were dealt."""
    community = [CARD[c] for c in board]
    score = evaluate(community + [CARD[c] for c in shown])
    dead = set(board + ours)
    pool = [CARD[c] for c in DECK if c not in dead]
    scores = sorted(evaluate(community + [x, y]) for x, y in combinations(pool, 2))
    return rank_in(scores, score)


# Runtime settings. Search and validation run offline. Only constants ship.
PARAMETERS = dict(premium=0.1407, represent=0.4186, continue_rate=0.8181, edge=0.0184,
                  defend=0.0506, cap=0.4913, cfr=0.2002, adjust=1.0)
# Average bettor strategies from river_cfr.py. Each row assumes one fixed
# size, ten uniform ranks and no further raises. Small, cold-start mix only.
RIVER_CFR = ((1., .22485, 0., 0., 0., 0., 0., .99999, 1., 1.),
             (1., .24525, 0., 0., 0., 0., 0., 0., 1., 1.))


def size_bucket(ratio):
    return 0 if ratio < .61 else 1 if ratio < .94 else 2


def river_line(s, counter, size):
    previous = {e['street_cards'] for e in s.history
                if e['by']=='opp' and e['action']=='raise' and e['street_cards'] in (3,4)}
    return (counter, size>=1.2, 4 in previous, 3 in previous)


def texture(board):
    ranks = {c[0] for c in board}
    flush = max(Counter(c[1] for c in board).values(),default=0)>=3
    straight = any(len(run-ranks)<=2 for run in RUNS)
    return (straight, flush, len(ranks)<len(board))


def had_draw(board4, pair):
    """A one-card straight or flush draw on the original turn."""
    cards = list(board4)+list(pair)
    if 4 in Counter(c[1] for c in cards).values():
        return True
    ranks = {c[0] for c in cards}
    return any(len(run-ranks)==1 for run in RUNS)


class Profile:
    """Count opportunities, not just hands. Discount old observations."""
    def __init__(self):
        self.counts = defaultdict(lambda: [0., 0.])
        self.params = PARAMETERS.copy()
        self.recent = defaultdict(lambda: [0., 0.])
        self.big_starts = defaultdict(lambda: [0., 0., 0.])
        self.sizes = defaultdict(lambda: deque(maxlen=90))
        self.prices = defaultdict(lambda: deque(maxlen=160))
        # Predictions for: keep, offer, coin flip, improve category,
        # improve any kicker, improve main rank, improve relative equity.
        self.policies = [.16, .03, .08, .20, .12, .13, .28]

    def observe(self, key, yes):
        rec = self.counts[key]
        rec[0] = .992 * rec[0] + int(yes)
        rec[1] = .992 * rec[1] + 1
        fast = self.recent[key]
        fast[0] = .925*fast[0] + int(yes)
        fast[1] = .925*fast[1] + 1

    def rate(self, key, prior, weight=12):
        # Trust a short-term change only when it exceeds ordinary sampling noise.
        yes, total = self.counts[key]
        slow = (yes + prior*weight) / (total + weight)
        if total < 17:
            return slow
        hit, n = self.recent[key]
        fast = (hit + slow*3)/(n+3)
        noise = sqrt(max(.035, slow*(1-slow))/(n+3))
        blend = .74*clip((abs(fast-slow) - 1.15*noise)/.19)
        return slow + blend*(fast-slow)

    def learn_policy(self, guesses, offered):
        # Use only shown cards for hand-dependent predictions. A small
        # floor prevents an early read from permanently excluding a policy.
        likelihood = [w*(.07 + .86*(p if offered else 1-p))
                      for w, p in zip(self.policies, guesses)]
        z = sum(likelihood)
        self.policies = [.965*w/z + .005 for w in likelihood]

    def size_read(self, street, counter, fraction):
        """Signed deviation in shown strength versus other sizes.

        Learn the direction from this opponent. Require observations both
        near and away from this size. Shrink the difference for small samples.
        """
        samples = self.sizes[street, counter]
        prices = self.prices[street, counter]
        # Two repeating sizes can be just a few chips apart. Keep the
        # window narrow and never infer hand strength from a fold.
        window = max(.014, .013*fraction)
        same = other = n = 0
        for size, strength in samples:
            if abs(size-fraction) <= window:
                n += 1
                same += strength
            else:
                other += strength
        m = len(samples)-n
        diff = 0.
        if n >= 2 and m >= 3:
            diff = (same/n-other/m) * n*m/(n*m + 2.5*(n+m))
        # A high price that this player seldom uses merits caution until
        # we see otherwise. A pattern of weak showdowns overrides this.
        if fraction >= .75 and len(prices) >= 12:
            lower = sum(x < fraction-window for x in prices)/len(prices)
            premium = .105*clip((lower-.63)/.27)*clip((fraction-.75)/.12)
            diff += premium * clip(1+diff/.085)
        return clip(diff, -.19, .23)

    def update(self, state, predictions, original_board=None):
        last = None
        offered_price = opp_paid = 0
        raises = 0
        previous = None
        our_river_bet = 0
        big_blind = state.is_bb
        river_start = state.pot - state.my_wager - state.opp_wager
        last_bet = big_action = None
        base_pot = target = 0
        for e in state.history:
            street = e["street_cards"]
            act = e["action"]
            if street != last:
                # Every completed heads-up betting round contributed twice
                # the last matched wager, including the blinds pre-flop.
                base_pot += 2*target
                target = 0
                last, raises, previous = street, 0, None
                opp_paid = offered_price = 0
            target_before = target
            if "to" in e:
                target = max(target, e["to"])
            if act in ("keep", "sacrifice"):
                if e["by"] == "opp":
                    offered = act == "sacrifice"
                    self.observe("offer", offered)
                    # A cancelled sacrifice is still an attempt. Its card
                    # stays hidden. At showdown we know the original pair.
                    pair = list(state.opp_revealed_cards)
                    if state.opp_sacrificed_card:
                        pair.append(state.opp_sacrificed_card)
                    if len(pair) == 2:
                        guesses = predictions.get(tuple(sorted(pair, key=INDEX.get)))
                        if guesses:
                            self.learn_policy(guesses, offered)
                continue
            if act == "blind":
                continue
            if e["by"] == "opp":
                if street == 0:
                    if raises == 0:
                        self.observe("isolate" if previous == "call" else "open", act == "raise")
                        self.observe("enter", act != "fold")
                    elif raises == 1:
                        self.observe("defend", act != "fold")
                        self.observe("three", act == "raise")
                        if not big_blind:
                            self.observe("bb_three", act == "raise")
                        elif any(a["action"] == "call" and a["street_cards"] == 0
                                 and a["by"] == "opp" for a in state.history[:3]):
                            self.observe("limp_fold", act == "fold")
                    else:
                        self.observe("four", act == "raise")
                        if raises == 2 and big_blind:
                            self.observe("fold_to_three", act == "fold")
                        if raises == 3 and not big_blind:
                            self.observe("fold_to_four", act == "fold")
                    huge = act == "raise" and e["to"] >= 1000
                    self.observe("huge", huge)
                    if huge:
                        big_action = (e["to"] >= 4800, raises > 0)
                else:
                    self.observe("aggression", act == "raise")
                    if raises == 1 and base_pot:
                        # Facing our first bet. Separate a check followed by
                        # a fold from folding when we were first to act.
                        size = offered_price/base_pot
                        live = state.board if street==5 else (original_board or state.board)[:street]
                        if .23<=size<=2.5:
                            self.observe(('texture',street,texture(live)),act=='fold')
                            self.observe(('sizing',street,size>=.90),act=='fold')
                            self.observe(('sizing',0,size>=.90),act=='fold')
                        if .30 <= size <= 1.35:
                            spot = ('first_bet', street, not big_blind)
                            bucket = 0 if size < .61 else 1 if size < .94 else 2
                            self.observe(spot, act == "fold")
                            self.observe(spot+(bucket,), act == "fold")
                        if 1.35 < size <= 2.5:
                            self.observe(("pressure", street), act == "fold")
                        if street == 5 and state.opp_sacrificed_card and .23 <= size <= 2.5:
                            key = ('offer_river_fold', not big_blind)
                            self.observe(key, act == 'fold')
                            self.observe(key+(3 if size>1.35 else size_bucket(size),), act == 'fold')
                    if raises == 2 and street == 5:
                        self.observe("river_reaction", act == "fold")
                        if state.opp_sacrificed_card:
                            self.observe(('offer_river_reaction', not big_blind), act == 'fold')
                    if raises == 0 and previous == "check":
                        self.observe(("stab", street), act == "raise")
                    key = "counter" if raises else "lead"
                    self.observe((key, street), act == "raise")
                    if street == 4:
                        # Opportunities where a non-all-in overbet was possible.
                        matched = base_pot+2*target_before
                        if matched>0 and 5000-matched//2>matched:
                            self.observe(('turn_over',bool(raises)),
                                         act=='raise' and e['to']-target_before>matched
                                         and base_pot//2+e['to']<5000)
                    if street == 5:
                        # The extra amount above a call is measured against
                        # the pot AFTER matching the previous wager.
                        base = river_start + 2*our_river_bet
                        room = 5000 - base//2
                        extra = e["to"]-our_river_bet if act == "raise" else 0
                        if room >= 1.5*base:
                            self.observe(("over", key), extra >= 1.5*base)
                        if room >= 4*base:
                            self.observe(("giant", key), extra >= 4*base)
                        if extra > 0:
                            last_bet = (key, extra >= 1.5*base)
                        if raises and offered_price >= 1.5*(river_start + 2*opp_paid):
                            self.observe("fold_over", act == "fold")
                    if raises:
                        self.observe(("fold", street), act == "fold")
                        self.observe("postfold", act == "fold")
                        if street == 5 and offered_price >= 400:
                            self.observe("big_pay", act == "call")
                            if offered_price >= 1500:
                                self.observe("deep_pay", act == "call")
            if act == "raise":
                if e["by"] == "me":
                    offered_price = e["to"] - opp_paid
                    if street == 5:
                        our_river_bet = e["to"]
                else:
                    opp_paid = e["to"]
                raises += 1
            previous = act
        signals = opposing_bets(state.history)
        for street, (counter, fraction) in signals.items():
            self.prices[street, counter].append(fraction)
        if not state.opp_revealed_cards:
            return
        if last_bet is not None:
            key, over = last_bet
            final_rank = shown_strength(state)
            weak = final_rank < .48
            self.observe(("weak", key), weak)
            if over:
                self.observe(("weak_over", key), weak)
        # Only the original board preserves street order if a card was cut.
        ours = state.my_hand + ([state.my_sacrificed_card] if state.my_sacrificed_card else [])
        shown = state.opp_revealed_cards + ([state.opp_sacrificed_card] if state.opp_sacrificed_card else [])
        if big_action is not None and len(shown) == 2:
            # A fold never labels a hidden hand. Reconstruct a shown original
            # pair after a successful sacrifice before bucketing its strength.
            pct = start(*shown)[0]/1000
            band = 0 if pct < .10 else 1 if pct < .40 else 2
            for key in (big_action, "pool"):
                record = self.big_starts[key]
                for j in range(3):
                    record[j] *= .982
                record[band] += 1.
        for street, (counter, fraction) in signals.items():
            if street == 5:
                rank = final_rank
            elif original_board and len(original_board) >= street and len(shown) == 2:
                rank = early_strength(original_board[:street], ours, shown)
            else:
                continue
            self.sizes[street, counter].append((fraction, rank))
            if street==4 and fraction>1.:
                self.observe(('turn_air',counter),rank<.45)
            if street==5:
                line = river_line(state,counter,fraction)
                self.observe(('weak_line',line),rank<.48)
                if original_board and len(shown)==2:
                    self.observe(('missed',line),rank<.48 and had_draw(original_board[:4],shown))

    def offer_weight(self, seen, rate):
        """Trust the global rate more when the player really is an outlier."""
        unusual = max(clip((rate-.36)/.23), clip((.115-rate)/.08))
        evidence = clip((seen-25.)/40)
        cap = .29 + (self.params['cap']-.29)*unusual*evidence*self.params['adjust']
        return min(cap, seen/125)

    def style(self):
        """Two continuous adjustments. Both are zero until evidence accumulates."""
        n = self.counts['postfold'][1]
        confidence = clip((n-12)/32)*self.params['adjust']
        f = self.rate('postfold', .38, 12)
        frequent_folds = confidence*clip((f-.46)/.23)
        sticky = confidence*clip((.33-f)/.19)
        return frequent_folds, sticky

    def turn_discount(self, s, fraction, closed, counter):
        if closed or fraction <= 1. or s.street_cards != 4:
            return 0.
        key = ('turn_over', counter)
        n = self.counts[key][1]
        pressure = self.rate(key,.08,12)
        common = clip((pressure-.10)/.23)*clip((n-9)/25)
        weak = self.rate(('turn_air',counter),.25,9)
        shown = clip((weak-.32)/.25)*clip(self.counts['turn_air',counter][1]/8)
        return self.params['adjust']*self.params['defend']*max(common,shown)

    def river_shift(self, s, size, counter, missed):
        """Update V7 using showdown evidence for this line, shrunk toward its prior.

        Revealed cards are selection biased. Constrain the correction and
        never label an opponent as bluffing just because we folded.
        """
        line = river_line(s, counter, size)
        key = ('weak_line',line)
        seen = self.counts[key][1]
        if seen < 3:
            return 0.
        prior = self.rate(('weak','counter' if counter else 'lead'),.16,15)
        posterior = self.rate(key,prior,8)
        missed_rate = self.rate(('missed',line),.12,10)
        # A missed draw gets weight only if this player has shown such bluffs.
        bonus = clip((missed_rate-.15)/.25)*clip(missed/.23)*.024
        return self.params['adjust']*clip((posterior-prior)*.29+bonus,-.035,.065)

    def pressure_read(self, street):
        """Pool positions. Shrink the street read toward the full match.
        Compare the zero-showdown net of two prices, so a high fold rate
        alone cannot justify a more expensive bluff.
        """
        forecasts = []
        for large in (False,True):
            total = ('sizing',0,large)
            key = ('sizing',street,large)
            nt, ns = self.counts[total][1], self.counts[key][1]
            if nt < 12 or ns < 3:
                return 0.
            prior = self.rate(total,.46 if large else .36,10)
            estimate = self.rate(key,prior,9)
            # One approximate standard error on the expensive option.
            if large:
                estimate -= sqrt(max(.03,estimate*(1-estimate))/(ns+9))*.68
            forecasts.append(estimate)
        small, big = forecasts
        edge = big-(1-big)*1.12
        normal = small-(1-small)*.55
        return self.params['adjust']*clip((edge-max(.01,normal))/.21)*clip((nt-10)/18)

    def fold_estimate(self, s, size, texture):
        """Condition on position, street, sizing and board when supported."""
        st = s.street_cards
        soft = self.rate(('fold',st), .36, 14)
        spot = ('first_bet',st,not s.is_bb)
        f = self.rate(spot,soft,9)
        key = ('pressure',st) if size>1.35 else spot+(size_bucket(size),)
        f = self.rate(key,f,7)
        by_board = self.rate(('texture',st,texture),f,13)
        return clip(.60*f+.40*by_board,.025,.96)

    def fold_interval(self, s, size, texture):
        """Contextual fold-rate shrinkage with a deliberately loose uncertainty band.
        A revealed opponent sacrifice changes the distribution of surviving hands.
        Neither the public card nor the virtual pair is evidence of a fold.
        """
        st = s.street_cards
        f = self.fold_estimate(s, size, texture)
        spot = ('first_bet', st, not s.is_bb)
        key = ('pressure', st) if size>1.35 else spot+(size_bucket(size),)
        n = self.counts[key][1]
        if st == 5 and s.opp_sacrificed_card:
            context = ('offer_river_fold', not s.is_bb)
            n_context = self.counts[context][1]
            prior = self.rate(context, f, 10)
            key = context+(3 if size>1.35 else size_bucket(size),)
            n = self.counts[key][1]+.35*n_context
            f = self.rate(key, prior, 8)
        radius = .90*sqrt(max(.035, f*(1-f))/(n+9.))
        return clip(f-radius, .015, .97), clip(f+radius, .025, .985)

    def station(self):
        # Need evidence of repeated post-flop calls with little aggression.
        return (self.counts["postfold"][1] >= 16 and
                self.rate("postfold", .27, 6) < .105 and
                self.rate("aggression", .28, 8) < .12)

    def pays_big(self):
        # Avoid extrapolating small calls to stack-sized bets.
        return (self.counts["big_pay"][1] > 3.5 and
                self.rate("big_pay", .50, 1.5) > .78 and
                self.counts["deep_pay"][1] > 1.5 and
                self.rate("deep_pay", .52, 1) > .72 and
                self.rate(("fold", 5), .33, 5) < .18)

    def aggression(self):
        return self.rate("aggression", .29, 22)

    def pre_width(self, bets, isolate=False, size=0):
        if bets <= 1:
            w = self.rate("isolate", .35) if isolate else self.rate("open", .57)
        elif bets == 2:
            w = self.rate("three", .135, 20)
        else:
            w = self.rate("four", .14, 16) * .26
        if size >= 1000:
            w = min(w, self.rate("huge", .055, 24)*1.45)
        elif size >= 300 and bets <= 2:
            w *= .60
        elif size >= 125 and bets == 1:
            w *= .63
        return clip(w, .012, 1.)

    def pre_range(self, history):
        raises = 0
        limp = False
        width, capped = 1., False
        for e in history:
            if e["street_cards"] != 0:
                break
            if e["action"] == "raise":
                raises += 1
                if e["by"] == "opp":
                    width, capped = self.pre_width(raises, limp, e["to"]), False
            elif e["action"] in ("call", "check"):
                if not raises:
                    limp = True
                if e["by"] == "opp":
                    if not raises:
                        width = self.rate("enter", .86) if e["action"] == "call" else 1.
                    elif raises == 1:
                        width = self.rate("defend", .64)
                    else:
                        width = min(width, .25 if raises == 2 else .095)
                    capped = True
        return width, capped


def raise_to(s, target):
    lo, hi = s.raise_bounds
    if s.can_act(ActionRaise):
        return ActionRaise(int(clip(round(target), lo, hi)))
    return ActionCall() if s.cost_to_call else ActionCheck()


def huge_equity(row, width, p, bets, wager):
    """Shrink the shown large-bet distribution toward V4’s prior range."""
    base = pre_equity(row, width)
    pool = p.big_starts["pool"]
    count = sum(pool)
    if count < 5:
        return base
    local = p.big_starts[wager >= 4800, bets > 1]
    n = sum(local)
    # Convert cumulative equities against top 10%, 40%, 100% into bins.
    a, b, c = (pre_equity(row, w) for w in (.1, .4, 1.))
    by_bin = (a, clip((.4*b-.1*a)/.3), clip((c-.4*b)/.6))
    mix = sum(val*(x+6*y/count) for val, x, y in zip(by_bin, local, pool))/(n+6)
    trust = .52 * count/(count+11) * (.45+.55*n/(n+6))
    return base + trust*(mix-base)


def preflop(s, p, rng, info=None):
    row = start(*s.my_hand)
    pct = row[0] / 1000
    bets = sum(e["action"] == "raise" for e in s.history)
    cost = s.cost_to_call
    three = p.rate("bb_three", .145, 23)
    pressure = clip((three-.14)/.20)
    if not bets:
        defend = p.rate("defend", .64)
        if s.is_bb:
            # Isolate frequent limp-folds, retaining some checks.
            give_up = p.rate("limp_fold", .44, 8)
            extra = clip((give_up-.54)/.28)
            if pct < .36 or rng.random() < .15*(pct < .68) + .80*extra:
                return raise_to(s, 80)
            return ActionCheck()
        opening = clip(.73 + 1.1*(.61-defend) - .035*pressure, .53, 1)
        isolate = p.rate("isolate", .32)
        trials = p.counts["isolate"][1]
        # Balance the actual-card limp range only when a frequent attacker
        # is supported by observed opportunities; retain the old policy
        # while the read is weak. No virtual pre-flop evaluation is used.
        lower = isolate - .95*sqrt(max(.035,isolate*(1-isolate))/(trials+12.))
        attack = clip((lower-.42)/.35)*clip((trials-6)/20)
        if pct < .055 and isolate > .56 and rng.random() < .18:
            return ActionCall()
        if pct < .155 and attack > 0 and rng.random() < (.32 if pct<.08 else .20)*attack:
            return ActionCall()
        if pct < opening or rng.random() < .075:
            return raise_to(s, 44 if defend < .46 else 52-round(12*pressure))
        if isolate < .23 or pct < .84+.09*pressure:
            # At a 10/20 opening, a completed limp costs ten incremental
            # chips for a forty-chip pot. If we surrender to an isolation,
            # only the checked-through fraction contributes showdown EV.
            # Grant the weak hand a small position/range realization bonus
            # and use a lower bound on the frequency of attacks, so this
            # gate does not remove limps from an ordinary passive opponent.
            if trials>=10 and lower>.49 and pct>.62:
                ev_checked = (1-lower)*clip(pre_equity(row,1.)+.055)*40
                if ev_checked < 9.5:
                    return ActionFold()
            return ActionCall()
        return ActionFold()

    width = p.pre_width(bets, not s.is_bb and bets == 1, s.opp_wager)
    equity = pre_equity(row, width)
    closed = s.opp_chips == 0 or cost >= s.my_chips
    odds = price_to_call(s, info) if closed else cost/(s.pot+cost)
    if cost >= 1000 or s.opp_wager >= 1800:
        equity = huge_equity(row, width, p, bets, s.opp_wager)
        if pct < .010 or equity >= max(.27, odds+.025):
            if pct < .010 or equity > .65:
                return raise_to(s, 5000)
            return ActionCall()
        return ActionFold()
    # Draw one common size for both value and light four-bets, so a
    # difference of a few chips cannot reveal which branch fired.
    if bets == 2:
        target = round(s.opp_wager*clip(rng.gauss(2.20, .08), 2.04, 2.36))
    if bets == 1:
        value = pct < clip(.23*width, .032, .21)
        surrender = p.rate("fold_to_three", .46, 16)
        attack = clip((surrender-.51)/.26) if s.is_bb and s.opp_wager < 100 else 0.
        light = (width > .40 and pct < .44+.39*attack and
                 rng.random() < .095+.57*attack)
        if value or light:
            return raise_to(s, s.opp_wager*(3.25 if s.is_bb else 2.8))
    elif pct <= .007 or (pct <= .022 and equity > .61):
        return raise_to(s, 5000 if bets > 2 else target)

    defend_three = bets == 2 and not s.is_bb and s.opp_wager <= 260
    if defend_three:
        # A small four-bet risks only the incremental chips. Initially
        # probe wide three-bettors. Require folds to sustain this play.
        give_up = p.rate("fold_to_four", .53, 6)
        seen = p.counts["fold_to_four"][1]
        risk = target - s.my_wager
        break_even = risk/(s.pot+risk)
        edge = clip((give_up-break_even+.015)/.25)
        blocker = any(c[0] in 'AK' for c in s.my_hand)
        probe = .16*clip((three-.15)/.115)*clip(1-seen/7)
        light = max(probe, .72*edge*clip((three-.10)/.14))
        if pct < .065 and equity > .52 and pressure > .32:
            light = max(light, .43)
        elif not blocker and pct > .52:
            light *= .55
        if pct < .78 and rng.random() < light:
            return raise_to(s, target)
    elif bets == 2 and equity > .58 and rng.random() < .45:
        return raise_to(s, target)
    margin = (.103 if s.is_bb else .073) + (.025 if bets > 1 else 0)
    if defend_three:
        margin -= .012 + .059*pressure
    if bets == 3 and s.is_bb and s.opp_wager < 650:
        # Resist repeated light four-bets, without treating the first one
        # from a tight opponent as air.
        active = clip((p.rate("four", .09, 14)-.13)/.21)
        equity = max(equity, pre_equity(row, min(.34, width*(1+2*active))))
        margin -= .098*active
    if cost < 300:
        margin += clip(rng.gauss(0., .008), -.016, .016)
    if equity > odds + margin or (s.opp_wager <= 190 and pct < .11):
        return ActionCall()
    return ActionFold()


def action_weights(s, p, pairs):
    """Soft prior for possible original pairs. Never rule out a bluff."""
    width, capped = p.pre_range(s.history)
    scale = .06 + .50*width
    weights = []
    for pair in pairs:
        q = PERCENTILE[pair]
        d = max(0., (q - .73*width)/scale)
        w = .018 + .982/(1 + d*d*d)
        if capped and q < .08:
            w *= .55 + 5*q
        weights.append(w)

    # A lead, call and re-raise convey different information. Use board
    # strength at the time of the action, not strength on the eventual river.
    signals = opposing_bets(s.history)
    for street in (3, 4):
        if street > len(s.board):
            break
        events = [e['action'] for e in s.history if e['street_cards'] == street
                  and e['by'] == 'opp']
        if not events:
            continue
        raises = events.count('raise')
        lead = p.rate(('lead', street), .34, 18)
        if raises:
            counter, fraction = signals[street]
            read = p.size_read(street, counter, fraction)
            freq = p.rate(('counter', street), .13, 16) if counter else lead
            floor = clip(.08 + .48*freq, .105, .65)
            power = clip(1.36/(freq+.085), 1.2, 7)
            if raises >= 2:
                floor *= .37
                power += 2
            floor = clip(floor - .85*read, .025, .78)
            power *= exp(3.2*read)
        elif 'call' in events:
            floor, power = .48 - .37*p.rate(('fold', street), .38), 1.1
        else:
            floor, power = 1., 1.
        board = [CARD[x] for x in s.board[:street]]
        scores = [evaluate(board + [CARD[a], CARD[b]]) for a, b in pairs]
        ordered = sorted(scores)
        # Relative made strength on this board, equal scores kept together.
        probs = {}
        for h in ordered:
            if h not in probs:
                r = rank_in(ordered, h)
                if not raises and 'call' not in events:
                    probs[h] = 1 - min(.68, lead*1.2)*r**3
                elif not raises:
                    probs[h] = (floor + (1-floor)*r**power)*(1-.33*r**7)
                else:
                    probs[h] = floor + (1-floor)*r**power
        for i, h in enumerate(scores):
            weights[i] *= probs[h]
    return weights


def better_single(hand, board):
    """The stronger remaining card weakly dominates at a saved showdown."""
    a, b = hand
    x = evaluate(board + [CARD[a]])
    y = evaluate(board + [CARD[b]])
    return (x, b) if x >= y else (y, a)


def compare_choices(hcut, hfull, hsolo, ocut, ofull, osolo, prob):
    """Expected pot shares for keep and offer, including cancellation."""
    c = share(hcut, ocut)
    k = c + prob*(share(hfull, osolo) - c)
    g = c + (1-prob)*(share(hsolo, ofull) - c)
    return k, g


RUNS = [frozenset("A2345")] + [frozenset(RANKS[i:i+5]) for i in range(9)]


class Draws:
    """Raw cards missing before the cut, plus simulated final strength.

    Completing a pattern is not a promise of winning. Sets of candidate
    next cards overlap and the guillotine can break a completed pattern.
    """
    def __init__(self, s):
        cards = s.my_hand + s.board
        ranks = Counter(c[0] for c in cards)
        suits = {u: {c[0] for c in cards if c[1] == u} for u in 'cdhs'}
        gaps = [run-ranks.keys() for run in RUNS]
        self.straight = min(map(len, gaps))
        self.flush = 5-max(map(len, suits.values()))
        self.straight_flush = min(len(run-seen) for run in RUNS for seen in suits.values())
        first, second = (sorted(ranks.values(), reverse=True)+[0])[:2]
        self.full_house = max(0, 3-first)+max(0, 2-second)
        self.quads = 4-first
        self.missing = min(self.straight, self.flush, self.full_house,
                           self.quads, self.straight_flush)
        one_rank = {r for gap in gaps if len(gap)==1 for r in gap}
        self.straight_cards = {r+u for r in one_rank for u in 'cdhs'} if self.straight else set()
        self.flush_cards = {r+u for u,seen in suits.items() if len(seen)==4
                            for r in RANKS if r not in seen}
        self.next_cards = self.straight_cards | self.flush_cards
        suit, n = Counter(c[1] for c in s.board).most_common(1)[0]
        self.monotone = n == len(s.board)
        self.matches = sum(c[1]==suit for c in s.my_hand)
        self.exposed = n >= 3 and self.matches == 0
        self.made = evaluate([CARD[c] for c in cards]) >> 24
        self.strong_finish = None

    def useful_draw(self):
        return (self.missing == 1 and self.strong_finish is not None
                and self.strong_finish >= .115)


def future_groups(unseen, draw, groups, size, rng):
    """Cycle through possible next cards before repeating any. Each row
    samples two distinct, still available cards for the opponent."""
    cycle = unseen[:]
    boards, pairs = [], []
    for i in range(groups):
        j = i % len(cycle)
        if j == 0:
            rng.shuffle(cycle)
        first = cycle[j]
        pool = [x for x in unseen if x != first]
        future = [first]
        if draw == 2:
            future.append(pool.pop(rng.randrange(len(pool))))
        boards.append(future)
        for _ in range(size):
            a, b = rng.sample(pool, 2)
            pairs.append((a, b) if INDEX[a] < INDEX[b] else (b, a))
    return boards, pairs


def runout_equity(s, p, rng, budget, draws=None):
    """Group possible opponent hands by future board (V5). Estimate our
    policy on the other rows before scoring each held-out hand. The same
    samples also supply turn lookahead and the chance a draw survives.
    """
    unseen = [c for c in DECK if c not in s.board and c not in s.my_hand]
    draw = 5-len(s.board)
    groups = max(5, round(len(unseen)*min(budget, 1.)))
    size = (5 if draw == 2 else 6) + round(3*max(0., budget-1))
    if budget < .6:
        size = 4
    boards, pairs = future_groups(unseen, draw, groups, size, rng)
    weights = action_weights(s, p, pairs)
    hero = [CARD[c] for c in s.my_hand]
    seen = p.counts['offer'][1]
    observed = p.rate('offer', .20, 12)
    trust = min(.30, seen/110)
    if seen >= 14 and (observed < .085 or observed > .88):
        trust = .84
    pol = p.policies
    base = pol[1]+.5*pol[2]
    strong = total = norm = 0.
    profile = []
    for g, future in enumerate(boards):
        five = s.board + future
        doomed = max(five, key=RANK.get)
        cut = [CARD[x] for x in five if x != doomed]
        board = cut + [CARD[doomed]]
        hc, hf = evaluate(cut+hero), evaluate(board+hero)
        hs = max(evaluate(board+[hero[0]]), evaluate(board+[hero[1]]))
        strong_cut, strong_save, strong_solo = (int(v >> 24 >= 4) for v in (hc, hf, hs))
        # A category or high-rank gain is a prior for a small/noisy group.
        prior = .78 if (hs >> 16) > (hc >> 16) else .12 if hc == hf else .30
        rows = []
        advantage = mass = 0.
        for i in range(g*size, (g+1)*size):
            a, b = pairs[i]
            x, y = CARD[a], CARD[b]
            oc, of = evaluate(cut+[x, y]), evaluate(board+[x, y])
            os = max(evaluate(board+[x]), evaluate(board+[y]))
            main = (os >> 16) > (oc >> 16)
            category = (os >> 24) > (oc >> 24)
            # In simulations use a cheap proxy for the relative-strength
            # policy. At the actual decision River uses rank distributions.
            relative = .80 if main else .24 if os > oc else .08
            guess = base + pol[3]*category + pol[4]*(os > oc) + pol[5]*main + pol[6]*relative
            prob = clip(guess + trust*(observed-guess), .012, .988)
            keep, give = compare_choices(hc, hf, hs, oc, of, os, prob)
            w = weights[i]
            delta = w*(give-keep)
            rows.append((w, keep, delta, prob))
            mass += w
            advantage += delta
        points = 0.
        for w, keep, delta, prob in rows:
            other = mass-w
            diff = (advantage-delta)/max(other, 1e-12)
            offer = clip(prior + 2.45*diff, .025, .975)
            points += w*keep + offer*delta
            strong += w*(strong_cut + offer*(1-prob)*(strong_solo-strong_cut)
                         + (1-offer)*prob*(strong_save-strong_cut))
        total += points
        norm += mass
        if draw == 1:
            profile.append((clip(points/mass), mass))
    if draws is not None:
        draws.strong_finish = clip(strong/norm)
        draws.future_profile = profile
    return clip(total/norm)


def turn_adjustment(s, p, draws, eq):
    """Bounded value of calling the turn when the river can still be bet.
    A river check and a bet have to average back to each board's equity.
    Against a bet we may fold. Ignore re-raises in this shallow lookahead.
    """
    rows = getattr(draws, 'future_profile', ())
    if s.street_cards != 4 or not s.cost_to_call or len(rows) < 16:
        return 0.
    stack = min(s.my_chips-s.cost_to_call, s.opp_chips)
    if stack <= 0:
        return 0.
    pot = s.pot+s.cost_to_call
    prices = sorted(p.prices[5, False])
    ratio = clip(prices[len(prices)//2], .32, 1.7) if len(prices) >= 7 else .68
    bet = min(stack, max(20, round(ratio*pot)))
    ratio = bet/pot
    q = clip(p.rate(('lead', 5), .38, 18), .08, .80)
    # Cache the opponent's betting model at eleven strengths, then
    # interpolate instead of fitting it afresh on every possible river.
    grid = [facing_river(p, i/10, ratio, bet, False) for i in range(11)]
    gain = norm = 0.
    for value, w in rows:
        v = .74*value + .26*eq
        i = min(9, int(10*v))
        called = grid[i] + (10*v-i)*(grid[i+1]-grid[i])
        called = clip(called, max(0., (v-1+q)/q), min(1., v/q))
        # Relative to checking through, folding loses the share we give up.
        # Calling earns or loses an extra bet depending on showdown share.
        gain += w*q*max(-called, ratio*(2*called-1))
        norm += w
    return clip(.65*gain/norm, -.045, .045)*min(1., len(rows)/36)


INDEX = {c: i for i, c in enumerate(DECK)}


def offer_probability(keep, give, alternatives, mass, irrelevant, all_in, observations):
    """Mix only where credible predictions disagree. Gains are relative to
    both keeping. If the card is irrelevant, only blocking can justify an
    offer. Charge for exposure when our opponent can still bet.
    """
    if mass <= 0 or give <= keep:
        return 0.
    if all_in:
        return 1.
    fee = (.016 if irrelevant else .009)*mass
    if give-keep <= fee or (irrelevant and keep >= -fee):
        return 0.
    if not alternatives:
        return 1.
    uncertainty = .27/(1+observations/80)
    def value(x):
        estimated = keep + x*(give-keep)
        worst = min(k + x*(g-k) for k, g in alternatives)
        return (1-uncertainty)*estimated + uncertainty*worst - x*fee
    return max((0., .25, .5, .75, 1.), key=value)


class River:
    """Compute the keep and sacrifice payoffs against a weighted range.
    Condition final betting on the public choices and any exposed card.
    """
    def __init__(self):
        self.predictions = {}
        self.rows = []
        self.result = None
        self.full = False
        self.offer_rate = 0.
        self.missed = 0.

    def decide(self, s, p, rng, budget, deadline):
        board = [CARD[c] for c in s.board]
        cut = [CARD[c] for c in s.board if c != s.doomed_card]
        mine = [CARD[c] for c in s.my_hand]
        hc, hf = evaluate(cut+mine), evaluate(board+mine)
        hs, discard = better_single(s.my_hand, board)
        self.hero = (hc, hf, hs)
        self.turn = s.board[:4]
        unseen = [c for c in DECK if c not in s.my_hand and c not in s.board]
        pairs = list(combinations(unseen, 2))
        cap = max(32, int(1150*budget))
        if cap < len(pairs):
            pairs = rng.sample(pairs, cap)
        else:
            rng.shuffle(pairs)
        self.full = len(pairs) == 990
        weights = action_weights(s, p, pairs)
        single = {x: evaluate(board + [CARD[x]]) for x in unseen}
        cuts = [evaluate(cut+[CARD[a], CARD[b]]) for a, b in pairs]
        saved = [evaluate(board+[CARD[a], CARD[b]]) for a, b in pairs]
        rank_c = sorted(cuts)
        rank_s = sorted(saved)
        relative = {v: rank_in(rank_c, v) for v in set(cuts)}
        relative_one = {v: rank_in(rank_s, v) for v in set(single.values())}
        observed = p.rate('offer', .22, 10)
        seen = p.counts['offer'][1]
        trust = p.offer_weight(seen,observed)
        policy = p.policies
        all_in = min(s.my_chips, s.opp_chips) == 0
        # When saving improves our best five even after discarding, use
        # the range-weighted V4 comparison. Reserve the robust mixture for
        # close defensive spots where our own best five cannot improve.
        defensive = hs <= hc and not all_in
        credible = [k for k, q in enumerate(policy) if q >= .05] if defensive else []
        by_keep, by_give = [0.]*7, [0.]*7
        keep = give = norm = 0.
        for idx, ((x, y), w, oc, of) in enumerate(zip(pairs, weights, cuts, saved)):
            if idx % 96 == 0 and idx and monotonic() > deadline:
                self.full = False
                break
            sx, sy = single[x], single[y]
            best = max(sx, sy)
            improvement = relative_one[best] - relative[oc]
            predictions = (0., 1., .5, (best >> 24) > (oc >> 24),
                           best > oc, (best >> 16) > (oc >> 16),
                           clip(.15 + 3.1*improvement, .035, .93))
            self.predictions[x, y] = predictions
            guess = (policy[1] + .5*policy[2] + policy[3]*predictions[3] +
                     policy[4]*predictions[4] + policy[5]*predictions[5] +
                     policy[6]*predictions[6])
            prob = clip((1-trust)*guess + trust*observed, .012, .988)
            error = .5 if sx == sy else .025 + .43*policy[2]
            prob_drop_x = 1-error if sy > sx else error
            # The two diagonal outcomes are identical (cut). Compute the
            # two off-diagonal differences once for all credible policies.
            base = share(hc, oc)
            their_save = share(hf, best)
            k = w*(their_save + error*(share(hf, min(sx, sy))-their_save) - base)
            g = w*(share(hs, of)-base)
            if k or g:
                keep += prob*k
                give += (1-prob)*g
                for j in credible:
                    q = predictions[j]
                    by_keep[j] += q*k
                    by_give[j] += (1-q)*g
            norm += w
            self.rows.append((x, y, w, prob, prob_drop_x, oc, of, sx, sy))
        alternatives = []
        if give-keep <= .020*norm:
            alternatives = [(by_keep[j], by_give[j]) for j in credible]
        self.offer_rate = offer_probability(keep, give, alternatives, norm,
                                            hc == hf, all_in, seen)
        if self.offer_rate >= 1. or (self.offer_rate and rng.random() < self.offer_rate):
            return ActionSacrifice(discard)
        return ActionKeep()


    def outcome(self, s):
        if self.result is not None or not self.rows:
            return self.result
        given = s.opp_sacrificed_card
        if given and len(self.rows) < 550:
            # When a card is exposed only 44 original pairs remain
            # possible. A small sample may have seen almost none of them.
            return None
        ours = s.my_sacrificed_card
        both = not (given or ours) and any(e["action"] == "sacrifice" for e in s.history)
        hc, hf, hs = self.hero
        mine = hf if given else hs if ours else hc
        points = weight = missed = 0.
        lo, hi = 1 << 32, -1
        for x, y, w, prob, drop_x, oc, of, sx, sy in self.rows:
            if given:
                if x == given:
                    opp, mass = sy, w*prob*drop_x
                elif y == given:
                    opp, mass = sx, w*prob*(1-drop_x)
                else:
                    continue
            else:
                opp = of if ours else oc
                mass = w*(prob if both else 1-prob)
            weight += mass
            points += mass * share(mine, opp)
            if mine>opp and (opp>>24)<=1 and had_draw(self.turn,(x,y)):
                missed += mass
            if opp > hi:
                hi = opp
            if opp < lo:
                lo = opp
        if weight:
            self.missed = missed/weight
            self.result = (points/weight, self.full and mine >= hi, self.full and mine <= lo)
        return self.result


def emergency_equity(s, rng):
    """Small-budget river fallback, excluding sacrificed and cut cards."""
    dead = set(s.my_hand+s.board) | {s.cut_card, s.my_sacrificed_card, s.opp_sacrificed_card}
    board = [CARD[c] for c in s.board]
    mine = evaluate(board + [CARD[c] for c in s.my_hand])
    other = [CARD[c] for c in DECK if c not in dead]
    if s.opp_sacrificed_card:
        values = [evaluate(board+[c]) for c in other]
    else:
        values = [evaluate(board+rng.sample(other, 2)) for _ in range(54)]
    return rank_in(sorted(values), mine), False, False


def price_to_call(s, info):
    """Break-even equity for a call that closes the action.

    Use the ladder's logistic match result for win/loss outcomes. Smooth
    its scale while future hands add uncertainty. Cap the adjustment for
    model error and treat ties as half wins, as in the equity estimator.
    """
    cost, pot = s.cost_to_call, s.pot
    price = cost / (cost + pot)
    if info is None or cost < 400:
        return price
    scale = sqrt(7000**2 + 300**2 * max(0, 1000-info.round_num))
    folded = info.bankroll - (5000 - s.my_chips)
    z = exp(clip(-folded/scale, -50, 50))
    # (score(fold)-score(lose)) / (score(win)-score(lose)).
    hurdle = (expm1(-cost/scale) / expm1(-(cost+pot)/scale) *
              (1 + z*exp(-pot/scale)) / (1 + z))
    return clip(hurdle, price-.045, price+.085)


def facing_river(p, eq, fraction, cost, reraise):
    """Turn pre-bet equity into a conservative estimate against a bet.

    A value bettor favours the top of their range. A power of the CDF
    approximates that selection, while a separate component allows bluffs.
    Condition on bet size: even an active bettor may rarely risk a stack.
    """
    key = 'counter' if reraise else 'lead'
    freq = p.rate((key, 5), .16 if reraise else .38, 16)
    wide = clip((freq-.10)/.60)
    aggression = p.aggression()
    deep = clip((cost-450)/1200) * clip(fraction/.70)
    over = clip((fraction-1.2)/1.0)
    big_rate = p.rate(("over", key), .035 if reraise else .085, 18)
    giant_rate = p.rate(("giant", key), .015 if reraise else .03, 25)
    tail = big_rate + (giant_rate-big_rate)*clip((fraction-3)/2)
    common = clip((tail-.045)/.32)

    # Only hands that reached showdown provide evidence of weak bets.
    # Those hands are selected, so limit how far they can shift the prior.
    weak = p.rate(("weak", key), .16, 14)
    shown = p.rate(("weak_over", key), .09+.42*weak, 7)
    read = (1-over)*weak + over*shown
    loose = clip((read-.18)/.24)
    tight = clip((.14-read)/.12)
    caution = (1-.76*loose)*(1-.42*wide)

    power = 1 + (1-wide)*(.85 + min(1.8, fraction) + 1.65*reraise)
    power += deep * (1.35 + 3.8*reraise + 1.4*tight)*caution
    if over:
        # Continue separating a three-pot bet from a forty-pot shove.
        severity = 3.8 + 2.7*log1p(max(0., fraction-1.6))
        power += over * severity * (1-common) * (1-.72*loose)
    bluff = clip(.09 + .32*aggression + .12*wide, .10, .45)
    if reraise:
        bluff *= .72
    bluff *= 1-.40*over*(1-common)
    bluff = clip(bluff + .55*(read-.16), .04, .65)
    read_size = p.size_read(5, reraise, fraction)
    power *= exp(4.2*read_size)
    bluff = clip(bluff-.65*read_size, .04, .70)
    estimate = bluff*eq + (1-bluff)*eq**max(1., power)
    # A player who repeatedly overbets cannot always hold the very top of
    # the range. Defend a wider band even before seeing many showdowns.
    evidence = clip((p.counts["over", key][1]-10)/24)
    repeated = evidence * over * clip((tail-.095)/.19)
    floor = .28*eq + .72*eq**(1.8 + .55*reraise)
    return estimate + repeated*max(0., floor-estimate)


def bluff_plan(s, p, eq, frequency):
    """Choose a size only if the observed fold rate pays for it.
    Track the first bet separately by position, street and size.
    """
    street, position = s.street_cards, not s.is_bb
    final = street == 5
    spot = ('first_bet', street, position)
    size = .69 if final else .49
    count = p.counts[spot][1]
    if count < 6 or s.my_chips < .9*s.pot:
        return frequency, size
    f = p.rate(spot, .40 if final else .34, 10)
    base = p.rate(spot+(int(final),), f, 7)
    edge = base - (1-base)*size
    if s.my_chips > 1.55*s.pot and s.pot <= 700:
        for bucket, larger in ([(2, 1.07)] if final else [(1, .77), (2, 1.04)]):
            key = spot+(bucket,)
            if p.counts[key][1] < 5:
                continue
            big_fold = p.rate(key, f, 7)
            big_edge = big_fold - (1-big_fold)*larger
            if big_edge > max(.04, edge+.025):
                size, edge = larger, big_edge
    trust = clip(count/18)
    if edge > 0:
        quality = clip((.31-eq)/.22) if final else clip((eq-.12)/.24)
        extra = (.39 if position else .20)*(.5+.5*quality)
        extra *= trust*clip(edge/.18)*(.4 if s.pot > 700 else 1.)
        frequency = max(frequency, .14+.18*position+1.65*(f-.37))
        frequency = min(.94, frequency+extra)
    elif edge < -.04:
        frequency *= 1-.85*trust*clip(-edge/.24)
    return frequency, size


def pressure_bet(s, p, rng, eq, draws, frequency, size):
    """Probe larger sizes in small pots with capped risk. Repeated calls
    or raises shut down the large bluff before they become expensive."""
    street = s.street_cards
    final = street == 5
    position = not s.is_bb
    if s.pot > 850 or s.my_chips < 2.35*s.pot:
        return frequency, size
    key = ('first_bet', street, position)
    fold = p.rate(key, p.rate(('fold', street), .38, 14), 7)
    if fold < .315:
        return frequency, size
    if final:
        # A 1.65-pot bluff needs about 62% folds with no showdown value.
        obs = ('pressure', 5)
        n = p.counts[obs][1]
        f = p.rate(obs, .55, 4)
        learn = clip((f-.61)/.18)*clip(n/5)
        probe = .45*clip(1-n/7) if position else .30*clip(1-n/7)
        if eq < .26 and rng.random() < max(probe, .85*learn):
            return max(frequency, .54+.18*position+.20*learn), 1.65
    elif not draws.exposed or draws.useful_draw():
        # Use some pot-sized bluffs to learn whether extra pressure works.
        key = key+(2,)
        n = p.counts[key][1]
        f = p.rate(key, fold, 5)
        probe = (.37 if position else .20)*clip(1-n/9)
        extra = clip((f-.53)/.18)*clip(n/6)
        if eq > .12 and rng.random() < max(probe, .72*extra):
            return max(frequency, .42+.21*position+.20*extra), 1.04
    return frequency, size


def bluff_raise(s, p, rng, eq, fraction):
    """Occasionally pressure a small, frequently repeated river lead.
    The pot and maximum extra risk are both limited. Never bluff all-in."""
    cost = s.cost_to_call
    matched = s.pot+cost
    if (eq >= .29 or fraction > .85 or matched > 920 or
            s.my_chips-cost < 2.25*matched or not s.can_act(ActionRaise)):
        return False
    lead = p.rate(('lead', 5), .38, 14)
    if lead < .31 or p.size_read(5, False, fraction) > .045:
        return False
    n = p.counts["river_reaction"][1]
    folded = p.rate("river_reaction", .55, 4)
    probe = .20*clip(1-n/6)
    earned = .65*clip((folded-.67)/.19)*clip(n/6)
    return rng.random() < max(probe, earned)*clip((lead-.25)/.16)


def mixed_bet(s, rng, center):
    """Truncated normal for ordinary postflop bets, in units of the pot.
    A raise adds the sampled amount to the wager after matching it.
    """
    pot = s.pot + s.cost_to_call
    if not s.can_act(ActionRaise):
        return ActionCall() if s.cost_to_call else ActionCheck()
    low, high = s.raise_bounds
    matched = s.opp_wager
    sigma = .14 if center <= 1.15 else .16*center
    lo = max(.23, center-2*sigma, (low-matched)/pot)
    hi = min(center+2*sigma, (high-matched)/pot)
    if lo < hi:
        for _ in range(12):
            sample = rng.gauss(center, sigma)
            if lo <= sample <= hi:
                return raise_to(s, matched+pot*sample)
    return raise_to(s, matched+pot*center)


def value_size(s, p, rng, eq, draws, local):
    """Common pot-fraction centres for genuine and represented value hands.
    None means the genuine hand would prefer a shove.
    """
    final = s.street_cards == 5
    if final and eq > .946:
        over = p.rate(('pressure', 5), .53, 6)
        if p.pays_big():
            return None
        if over > .64 or p.rate('fold_over', .55, 8) >= .74:
            return .80
        return 2.35 if over < .37 and eq > .98 else 1.65
    if eq > .917:
        size = 1.05 if final else .88
    elif eq > .765:
        size = .72
    else:
        size = .42
    if s.street_cards == 3 and draws.monotone and draws.matches == 2:
        durable = draws.strong_finish if draws.strong_finish is not None else .5
        if local >= .28:
            size = min(size, clip(.67-.55*(local-.32)-.15*durable, .40, .69))
    elif not final and eq > .72 and local < .46 and rng.random() < .23:
        size = 1.04
    return size


def line_weight(s, pair, made, original=None):
    """A reverse range heuristic. How plausible are our actions with this pair?"""
    pct = start(*pair)[0]/1000
    pre = [e for e in s.history if e['street_cards']==0 and e['action']=='raise']
    if len(pre)>=3 and pct>.20:
        return 0.
    if len(pre)>=2 and pct>.65:
        return 0.
    weight = 1. if not pre else 1-.65*clip((pct-.38)/.47)
    if not pre and pct<.055:
        weight *= .22
    if len(pre)>1 and pct>.29:
        weight *= .48
    # A previous bet with no made hand and no draw is harder to explain.
    for st in (3,4):
        if st>=s.street_cards:
            break
        past = [e['action'] for e in s.history if e['by']=='me' and e['street_cards']==st]
        if not past:
            continue
        board = (original or s.board)[:st]
        value = evaluate([CARD[c] for c in list(board)+list(pair)]) >> 24
        if 'raise' in past or 'call' in past:
            if not value and not had_draw(board,pair):
                weight *= .17
        elif value>=3:
            weight *= .47
    return weight*(1. if made>=4 else .63)


def represented_pairs(s):
    """All legal strong two-card stories on this board. No hidden information."""
    public = set(s.board) | {s.cut_card,s.my_sacrificed_card,s.opp_sacrificed_card}
    # A virtual combination may have one card in common with the actual pair.
    available = [c for c in DECK if c not in public]
    board = [CARD[c] for c in s.board]
    common = evaluate(board) >> 24 if len(board)==5 else 0
    best = 0
    choices = []
    for a,b in combinations(available,2):
        score = evaluate(board+[CARD[a],CARD[b]])
        made = score >> 24
        if made < 3 or made <= common or (a in s.my_hand and b in s.my_hand):
            continue
        # On boards with an apparent straight or flush prefer those lines
        # over a set. A paired board still supports trips and full houses.
        if made==3 and len(set(x[0] for x in s.board))==len(s.board):
            continue
        best = max(best,made)
        choices.append(((a,b),score))
    return [(pair,score) for pair,score in choices if (score>>24)>=min(best,4)]


def choose_representation(s, rng, original=None):
    if not any(texture(s.board)):
        return None
    choices = represented_pairs(s)
    if not choices:
        return None
    strongest = max(score for pair,score in choices)
    candidates,weights = [],[]
    for pair,score in choices:
        w = line_weight(s,pair,score>>24,original)
        if w<=0:
            continue
        blocker = any(c[0]==h[0] for c in pair for h in s.my_hand)
        weight = w*(1.75 if score==strongest else 1.)*(1.5 if blocker else 1.)
        candidates.append(pair)
        weights.append(weight)
    return rng.choices(candidates,weights,k=1)[0] if candidates else None


def virtual_value(s, p, pair, rng):
    """An isolated what-if evaluation used exclusively for proposing a size."""
    shadow = copy(s)
    shadow.my_hand = list(pair)
    if s.street_cards < 5:
        d = Draws(shadow)
        return runout_equity(shadow,p,rng,.58,d), d
    # Re-score the final live board only. The virtual hand cannot call,
    # choose a sacrifice or alter our real River or its predictions.
    board = [CARD[c] for c in s.board]
    h = evaluate(board+[CARD[c] for c in pair])
    dead = set(pair) | set(s.board) | {s.cut_card,s.opp_sacrificed_card}
    left = [CARD[c] for c in DECK if c not in dead]
    if s.opp_sacrificed_card:
        values = [evaluate(board+[c]) for c in left]
    else:
        values = [evaluate(board+rng.sample(left,2)) for _ in range(112)]
    return rank_in(sorted(values),h), None


class BluffPlan:
    """One private candidate per deal. 'last' is for local decision audits."""
    def __init__(self, rng):
        self.rng = rng
        self.pair = None
        self.kind = None
        self.last = None
        self.stopped = False
        self.bets = 0
        self.category = 0
        self.original = None

    def retire(self):
        self.pair = None
        self.stopped = True

    def premium(self, s, p, real):
        """Represent a value line without calling preflop() on a virtual pair.
        A true call/check cannot be upgraded. A true fold may propose one
        bounded bluff raise only when the observed fold response supports it.
        Otherwise keep the original actual-card action unchanged.
        """
        chance = p.params['premium']
        if (not chance or p.station() or self.stopped or not s.can_act(ActionRaise)
                or isinstance(real, (ActionCall, ActionCheck))):
            return real
        q = start(*s.my_hand)[0]/1000
        bets = sum(e['action']=='raise' for e in s.history)
        if (q<.54 or s.opp_wager>=240 or not s.opp_chips or
                s.cost_to_call>=s.my_chips):
            return real
        action = real
        if bets==0 and not s.is_bb:
            if isinstance(real, ActionRaise):
                if self.rng.random() >= (.65 if q>.72 else chance):
                    return real
            elif isinstance(real, ActionFold):
                key = 'defend'
                n = p.counts[key][1]
                defend = p.rate(key,.64,12)
                if n < 8 or self.rng.random()>=chance:
                    return real
                pressure = clip((p.rate('bb_three',.145,23)-.14)/.20)
                action = raise_to(s,44 if defend < .46 else 52-round(12*pressure))
                risk = action.amount-s.my_wager if isinstance(action,ActionRaise) else 0
                f = 1-defend
                lower = f-.9*sqrt(max(.035,f*(1-f))/(n+12))
                if risk<=0 or lower < risk/(risk+s.pot)+.025:
                    return real
            else:
                return real
        elif bets==1 and isinstance(real,ActionRaise) and s.opp_wager<90:
            if self.rng.random()>=.48:
                return real
        elif bets==2 and not s.is_bb and s.opp_wager<=205:
            if not isinstance(real,ActionFold) or self.pair is None:
                return real
            n = p.counts['fold_to_four'][1]
            if n<8 or self.rng.random()>.42:
                return real
            action = raise_to(s, round(s.opp_wager*clip(self.rng.gauss(2.20,.08),2.04,2.36)))
            risk = action.amount-s.my_wager if isinstance(action,ActionRaise) else 0
            f = p.rate('fold_to_four',.50,8)
            lower = f-.9*sqrt(max(.035,f*(1-f))/(n+8))
            if risk<=0 or lower < risk/(risk+s.pot)+.04:
                self.retire()
                return real
        else:
            return real
        if (not isinstance(action, ActionRaise) or
                action.amount>=min(500,s.my_chips+s.my_wager,s.opp_chips+s.opp_wager)):
            self.retire()
            return real
        if self.pair is None:
            rank = 'A' if self.rng.random()<.69 else 'K'
            self.pair = tuple(rank+u for u in self.rng.sample('cdhs',2))
        self.kind = 'premium'
        self.last = 'entry'
        return action

    def valid(self,s):
        if s.my_sacrificed_card or self.stopped:
            return False
        if not self.pair:
            return True
        if any(c in s.board or c==s.cut_card or c==s.opp_sacrificed_card for c in self.pair):
            return False
        if self.kind=='board':
            made = evaluate([CARD[c] for c in list(self.pair)+s.board])>>24
            if made<self.category:
                return False
        return True

    def propose(self, s, p, equity, draws, local, base_bluff):
        """Try a value-sized first bet. Risk is checked with the real cards."""
        if (s.cost_to_call or not s.can_act(ActionRaise) or p.station() or
                not self.valid(s) or s.pot>880 or s.my_chips<2.2*s.pot or
                equity>=(.31 if s.street_cards==5 else .45)):
            self.retire()
            return None
        texture_key = texture(s.board)
        if not self.pair and (not p.params['represent'] or not any(texture_key)):
            return None
        useful = draws is not None and draws.useful_draw()
        folds, sticky = p.style()
        rng = self.rng
        chance = p.params['continue_rate'] if self.pair else p.params['represent']
        chance *= (1-.93*sticky)*(.87+.45*folds)
        if useful:
            chance *= 1.35
        if not base_bluff:
            chance *= .25+.54*folds
        if local<.28 or rng.random()>min(.96,chance):
            if self.pair:
                self.retire()
            return None
        if self.pair is None:
            self.pair = choose_representation(s,rng,self.original)
            if not self.pair:
                return None
            self.kind = 'board'
            self.category = evaluate([CARD[c] for c in list(self.pair)+s.board])>>24
        simulated, d = virtual_value(s,p,self.pair,rng)
        threshold = (.615 if s.street_cards==5 else .565)+.042*s.is_bb
        if simulated<=threshold:
            self.retire()
            return None
        size = value_size(s,p,rng,simulated,d,local)
        if size is None:
            self.retire()
            return None
        action = mixed_bet(s,rng,size)
        if not isinstance(action,ActionRaise):
            return None
        amount = action.amount
        # Protect against a tiny min-raise becoming a stack commitment.
        if amount>=min(s.my_chips,s.opp_chips) or amount>min(1100,.32*s.my_chips):
            self.retire()
            return None
        ratio = (amount-s.my_wager)/s.pot
        fold, _ = p.fold_interval(s,ratio,texture_key)
        # A prior call selects stronger hands. Surviving draws can earn
        # some showdown value when called. Compare to a free check.
        called = equity*(.76 if useful else .56)
        bet_ev = fold+(1-fold)*(called*(1+2*ratio)-ratio)
        check_ev = equity*(.80 if s.street_cards<5 else 1.)
        edge = p.params['edge']+.032*self.bets
        # Allow a bounded first probe only inside V7's existing bluff mix.
        probe = (base_bluff and s.street_cards<5 and s.pot<=110 and
                 amount<=90 and not self.bets and local>=.34)
        if bet_ev-check_ev<(-.065 if probe else edge):
            self.retire()
            return None
        if s.street_cards==5 and not river_air_allowed(s,p,equity,action):
            self.retire()
            return None
        self.bets += 1
        self.last = self.kind
        return action


def river_air_allowed(s,p,eq,action):
    """Conservative incremental value check for a first river bluff.
    Treat the real hand as the source of showdown equity, shrink equity
    when called, and use lower-bound fold frequency. No future draw exists.
    """
    if not isinstance(action,ActionRaise):
        return False
    risk = action.amount-s.my_wager
    if risk<=0 or risk>=min(s.my_chips,s.opp_chips) or risk>min(800,.25*s.my_chips):
        return False
    ratio = risk/max(1,s.pot)
    fold,_ = p.fold_interval(s,ratio,texture(s.board))
    called = eq*.46
    ev = fold+(1-fold)*(called*(1+2*ratio)-ratio)
    # A few inexpensive experiments outside the exposed-card context
    # permit learning without making blind overbet probes.
    n = p.counts['first_bet',5,not s.is_bb][1]
    probe = not s.opp_sacrificed_card and n < 8 and s.pot<=105 and risk<=80
    return ev-eq >= (-.06 if probe else .025)


def river_raise_allowed(s,p,eq,action):
    """Admit a selected bluff raise only at a supportable chip price.
    Unlike first-bet bluffs, the alternative here is folding to a lead.
    Charge the full increment, including the matched call, not just the
    additional raise. On a called bluff use only a small pessimistic
    fraction of actual-card showdown equity.
    """
    if not isinstance(action,ActionRaise):
        return False
    risk = action.amount-s.my_wager
    if (risk<=s.cost_to_call or risk>=s.my_chips or
            action.amount>=s.opp_wager+s.opp_chips or
            risk>min(1100,.28*s.my_chips)):
        return False
    n = p.counts['river_reaction'][1]
    f = p.rate('river_reaction',.55,5)
    if s.opp_sacrificed_card:
        key = ('offer_river_reaction',not s.is_bb)
        n_context = p.counts[key][1]
        f = p.rate(key,f,9)
        n = n_context + .25*n
    lower = clip(f-.9*sqrt(max(.035,f*(1-f))/(n+8)),.015,.98)
    extra = max(0,action.amount-s.opp_wager)
    called = clip(eq*.18,0.,.07)
    ev = lower*s.pot+(1-lower)*(called*(s.pot+risk+extra)-risk)
    # Preserve a few small and otherwise well-selected early experiments
    # so the reaction statistic can acquire actual observations.
    probe = (not s.opp_sacrificed_card and n<7 and
             s.pot<=100 and risk<=110)
    return ev >= (-.09*s.pot if probe else .025*s.pot)


def offered_value_size(s,p,eq,unbeaten):
    """After a successful opponent offer and a river check, the one-card
    range is highly selected. Preserve showdown value instead of betting
    every moderately high equity estimate. Treat equity as uncertain and
    pessimistically let folds be hands we would beat.
    None means check; otherwise returns a cap on the bet ratio.
    """
    exposed_check = (s.street_cards==5 and s.opp_sacrificed_card and
                     not s.cost_to_call and
                     any(e['street_cards']==5 and e['by']=='opp' and e['action']=='check'
                         for e in s.history))
    if unbeaten or not exposed_check:
        return 100.
    _,sticky = p.style()
    lower = clip(eq-.055-.025*sticky)
    _,upper = p.fold_interval(s,.55,texture(s.board))
    caller = max(0.,(lower-upper)/max(.015,1-upper))
    if eq < .835+.025*sticky or caller<.545:
        return None
    return .57 if eq<.93 else 1.12 if eq<.975 else 100.


def betting(s, p, rng, eq, unbeaten=False, cannot_win=False, info=None,
            draws=None, plan=None, missed=0.):
    street, cost = s.street_cards, s.cost_to_call
    final = street == 5
    position = not s.is_bb
    pot = s.pot
    aggression = p.aggression()
    passive = p.station()
    if not final and draws is None:
        draws = Draws(s)
    if unbeaten:
        if cannot_win:
            return ActionCall() if cost else ActionCheck()
        if cost or p.pays_big():
            return raise_to(s, 5000)
    if cost:
        if cannot_win and eq == 0:
            return ActionFold()
        closed = s.opp_chips == 0 or cost >= s.my_chips
        odds = price_to_call(s, info) if final or closed else cost/(pot+cost)
        fraction = cost / max(1, pot-cost)
        reraise = s.my_wager > 0
        original = eq
        if final and not unbeaten:
            eq = facing_river(p, eq, fraction, cost, reraise)
            if not closed and not cannot_win:
                correction = p.river_shift(s,fraction,reraise,missed)
                eq = clip(eq+correction,0.,original)
        if reraise and cost > 800 and aggression < .14 and not unbeaten:
            eq *= .79
        if reraise and not final:
            counter = p.rate(('counter', street), .12, 12)
            rare = clip((.16-counter)/.13)
            eq -= (.08 if fraction < 1.5 else .115)*clip(1.6-2*aggression, .25, 1)
            eq -= .075*rare*clip(fraction/.6)
        if not final and cost > 700 and fraction > 2:
            eq -= .09*clip(1.4-2*aggression)
        margin = 0. if final else .055 - .025*position
        signal = p.size_read(street, reraise, fraction)
        margin += clip(signal*(.48 if final else .61), -.04, .13)*clip(fraction/.55)
        if not final:
            if draws.exposed and draws.made < 2 and not draws.useful_draw():
                margin += .045*clip(fraction)
            elif draws.useful_draw() and not reraise and fraction <= .80:
                margin -= .015
            if street == 4 and not closed and abs(eq-odds-margin) < .15:
                margin -= turn_adjustment(s, p, draws, original)
        # The price of a call is fixed. Randomize the decision threshold
        # within a narrow band around the learned price for ordinary calls.
        if cost < 500 and not closed and not unbeaten:
            margin += clip(rng.gauss(0., .014), -.028, .028)
        margin -= p.turn_discount(s,fraction,closed,reraise)
        if eq < odds + margin and not unbeaten:
            if (final and not reraise and not passive and not closed and
                    bluff_raise(s, p, rng, original, fraction)):
                action = mixed_bet(s, rng, 1.55)
                if river_raise_allowed(s,p,original,action):
                    return action
            return ActionFold()
        if (not reraise and signal < -.105 and cost+pot <= 620 and
                not final and .30 < eq < .56 and not draws.exposed and
                s.my_chips > 2*(pot+cost) and rng.random() < .32):
            return mixed_bet(s, rng, .79)
        strong = (.85 if final else .805) + (.085 if reraise else 0.)
        if eq >= strong and (not reraise or eq >= .95):
            if (final and p.pays_big()) or (eq >= .958 and (pot > 1700 or reraise)):
                return raise_to(s, 5000)
            if final and eq > .94 and p.rate("river_reaction", .60, 5) < .62:
                return mixed_bet(s, rng, 1.55)
            return mixed_bet(s, rng, .79)
        return ActionCall()

    value_cap = offered_value_size(s,p,eq,unbeaten)
    if value_cap is None and eq >= .31:
        return ActionCheck()
    if passive:
        if final and (eq > .952 or (eq > .615 and p.pays_big())):
            return raise_to(s, 5000) if value_cap==100. else mixed_bet(s,rng,value_cap)
        if final and eq > .81:
            return mixed_bet(s, rng, min(1.65,value_cap))
        if eq > .68:
            return mixed_bet(s, rng, min(.94,value_cap))
        return ActionCheck()
    fold = p.rate(('fold', street), .36, 14)
    spot = ('first_bet', street, position)
    local = p.rate(spot, fold, 9)
    threshold = (.615 if final else .565) + (0 if position else .042)
    if eq > threshold:
        # Leave some strong hands behind a check when the opponent stabs.
        if not position and not unbeaten:
            stab = p.rate(('stab', street), .40, 14)
            trap = .29*clip((stab-.38)/.29)*clip((eq-.66)/.18)
            if rng.random() < trap:
                return ActionCheck()
        size = value_size(s,p,rng,eq,draws,local)
        if size is None:
            return raise_to(s,5000) if value_cap==100. else mixed_bet(s,rng,value_cap)
        return mixed_bet(s,rng,min(size,value_cap))
    if eq < (.31 if final else .45) and s.my_chips > 1.15*pot:
        frequency = clip(.14 + .19*position + 1.70*(local-.37), .015, .87)
        frequency, size = bluff_plan(s, p, eq, frequency)
        frequency, size = pressure_bet(s, p, rng, eq, draws, frequency, size)
        if not final:
            if draws.useful_draw():
                frequency = min(.94, frequency*1.22 + .04)
            elif draws.exposed and draws.made < 2 and local < .55:
                frequency *= .19
        if final and position:
            influence = p.params['cfr']*clip(1-p.counts[spot][1]/16)
            prior = RIVER_CFR[int(size>1.2)][min(9,int(10*eq))]
            frequency += influence*(prior-frequency)
        folds, sticky = p.style()
        frequency = clip(frequency*(1-.88*sticky)+.08*folds,0.,.96)
        # Increase pressure only after observing a profitable price response.
        # Retain a mix of ordinary bets. Virtual value lines keep their own sizing.
        if (not passive and s.pot<=925 and s.my_chips>=2.15*s.pot
                and (final or not draws.exposed or draws.useful_draw())):
            read = p.pressure_read(street)
            if read>0:
                frequency += (.94-frequency)*.76*read
                if size < .95 and rng.random()<.88*read:
                    size = 1.12
        base_bluff = rng.random() < frequency
        if plan is not None:
            broken = plan.pair is not None and not plan.valid(s)
            action = plan.propose(s,p,eq,draws,local,base_bluff)
            if action is not None:
                return action
            if broken:
                return ActionCheck()
        if base_bluff:
            action = mixed_bet(s, rng, min(size, s.my_chips/pot-.32))
            if not final or river_air_allowed(s,p,eq,action):
                return action
    return ActionCheck()


class MyBot(BaseBot):
    def __init__(self):
        self.profile = Profile()
        self.rng = Random()
        self.plan_rng = Random()
        self.plan = BluffPlan(self.plan_rng)
        self.river = River()
        self.original_board = None

    def on_hand_start(self, game_info, current_state):
        self.plan = BluffPlan(self.plan_rng)
        self.river = River()
        self.original_board = None

    def on_hand_end(self, game_info, current_state):
        self.profile.update(current_state, self.river.predictions, self.original_board)

    def get_move(self, game_info, current_state):
        s, p, rng = current_state, self.profile, self.rng
        self.plan.last = None
        if s.street == "pre-flop":
            real = preflop(s,p,rng,game_info)
            return self.plan.premium(s,p,real)
        if s.phase == "guillotine" or s.street_cards < 5:
            self.original_board = list(s.board)
            self.plan.original = self.original_board
        # Leave a reserve for message processing. Under pressure, give
        # priority to the last board and large decisions.
        left = max(1, 1001-game_info.round_num)
        ms = 1000*max(0., game_info.time_bank-2.5)/left
        if ms < 4.0:
            if s.phase == "guillotine":
                solo, drop = better_single(s.my_hand, [CARD[c] for c in s.board])
                cut = evaluate([CARD[c] for c in s.my_hand+s.board if c != s.doomed_card])
                return ActionSacrifice(drop) if (solo >> 16) > (cut >> 16) else ActionKeep()
            if s.street_cards < 5:
                typ = evaluate([CARD[c] for c in s.my_hand+s.board]) >> 24
                return betting(s, p, rng, (.28, .54, .72, .85, .90, .93, .97, .99, 1.)[typ],
                               info=game_info)
        effort = clip((ms-5)/18, .07, 1.)
        if s.phase == "guillotine":
            if p.station() and p.pays_big() and s.pot < 250:
                effort = min(effort, .37)
            return self.river.decide(s, p, rng, effort, monotonic()+.095)
        if s.cost_to_call:
            self.plan.retire()
        if s.street == "river":
            eq = self.river.outcome(s) or emergency_equity(s, rng)
            return betting(s,p,rng,*eq,info=game_info,
                           plan=self.plan if ms>=12 else None,missed=self.river.missed)
        if p.station() and p.pays_big() and not s.cost_to_call:
            return ActionCheck()
        headroom = 0.
        if game_info.round_num > 40 and ms >= 24:
            spent = 1000*(30-game_info.time_bank)/game_info.round_num
            headroom = clip((17-spent)/10)
            effort *= 1 + headroom*(2.45 if s.cost_to_call >= 120 else .65)
        draws = Draws(s)
        eq = runout_equity(s, p, rng, effort, draws)
        # Refine close, expensive decisions with independent opponent/board
        # samples. Preserve pooled turn outcomes for the lookahead calculation.
        if (game_info.round_num>40 and ms>=24 and headroom>.35 and
                s.cost_to_call>=240 and abs(eq-s.cost_to_call/(s.pot+s.cost_to_call)-.04)<.075):
            more = Draws(s)
            extra = runout_equity(s,p,rng,effort,more)
            eq = .5*(eq+extra)
            draws.strong_finish = .5*(draws.strong_finish+more.strong_finish)
            draws.future_profile.extend(more.future_profile)
        if eq>.565:
            self.plan.retire()
        return betting(s,p,rng,eq,info=game_info,draws=draws,
                       plan=self.plan if ms>=16 else None)


if __name__ == "__main__":
    run_bot(MyBot(), parse_args())

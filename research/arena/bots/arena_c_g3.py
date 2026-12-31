"""Guillotine arena C generation 3-L: depth-limited turn realization. A single-file ISTC Pokerbots bot for Python 3.12.

Memory lasts one match. No data files, network calls, or opponent identifiers.
Learn size tells from showdowns. Mix postflop sizes, use explicit draw
distances and measure how often a strong hand survives the cut.
"""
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


class Profile:
    """Count opportunities, not just hands. Discount old observations."""
    def __init__(self):
        self.counts = defaultdict(lambda: [0., 0.])
        self.sizes = defaultdict(lambda: deque(maxlen=90))
        self.prices = defaultdict(lambda: deque(maxlen=160))
        # Predictions for: keep, offer, coin flip, improve category,
        # improve any kicker, improve main rank, improve relative equity.
        self.policies = [.16, .03, .08, .20, .12, .13, .28]

    def observe(self, key, yes):
        rec = self.counts[key]
        rec[0] = .992 * rec[0] + int(yes)
        rec[1] = .992 * rec[1] + 1

    def rate(self, key, prior, weight=12):
        yes, total = self.counts[key]
        return (yes + prior*weight) / (total + weight)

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
        last_bet = None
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
                    else:
                        self.observe("four", act == "raise")
                        if raises == 2 and big_blind:
                            self.observe("fold_to_three", act == "fold")
                    self.observe("huge", act == "raise" and e["to"] >= 1000)
                else:
                    self.observe("aggression", act == "raise")
                    if raises == 1 and base_pot:
                        # Facing our first bet. Separate a check followed by
                        # a fold from folding when we were first to act.
                        size = offered_price/base_pot
                        if .30 <= size <= 1.25:
                            spot = ('first_bet', street, not big_blind)
                            bucket = 0 if size < .61 else 1 if size < .94 else 2
                            self.observe(spot, act == "fold")
                            self.observe(spot+(bucket,), act == "fold")
                    key = "counter" if raises else "lead"
                    self.observe((key, street), act == "raise")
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
                    if street == 5 and raises == 1 and offered_price > 0:
                        # Facing our opening river bet, record the response,
                        # including folds; never infer cards from unrevealed hands.
                        context = ("river_open_response", bool(state.opp_sacrificed_card), not big_blind)
                        self.observe(context + ("fold",), act == "fold")
                        self.observe(context + ("raise",), act == "raise")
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
        for street, (counter, fraction) in signals.items():
            if street == 5:
                rank = final_rank
            elif original_board and len(original_board) >= street and len(shown) == 2:
                rank = early_strength(original_board[:street], ours, shown)
            else:
                continue
            self.sizes[street, counter].append((fraction, rank))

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


def preflop(s, p, rng):
    row = start(*s.my_hand)
    pct = row[0] / 1000
    bets = sum(e["action"] == "raise" for e in s.history)
    cost = s.cost_to_call
    # A re-raise by a big blind and a limp/re-raise are different reads.
    three = p.rate("bb_three", .145, 23)
    pressure = clip((three-.14)/.20)
    if not bets:
        # Steal more blinds if the big blind systematically overfolds.
        defend = p.rate("defend", .64)
        if s.is_bb:
            if pct < .36 or (pct < .68 and rng.random() < .15):
                return raise_to(s, 80)
            return ActionCheck()
        opening = clip(.73 + 1.1*(.61-defend) - .035*pressure, .53, 1)
        if pct < opening or rng.random() < .075:
            return raise_to(s, 44 if defend < .46 else 52 - round(12*pressure))
        # Marginal button hands: compare the old near-automatic limp
        # with a cheap open or an immediate fold. A limp followed by a
        # fold loses another blind; count the expected pot share only
        # when the opponent does not isolate. Do not infer hole cards.
        isolate = p.rate("isolate", .32, 14)
        iso_n = p.counts["isolate"][1]
        def_n = p.counts["defend"][1]
        if iso_n < 10 and def_n < 14:
            # Preserve initial policy until there are observations.
            if isolate < .23 or pct < .84 + .09*pressure:
                return ActionCall()
            return ActionFold()
        equity_random = pre_equity(row, 1.)
        # Discount equity for future costs/model uncertainty. Do not
        # extrapolate the full showdown value of a weak starting hand.
        iso_guard=clip(isolate+.055*(1-clip(iso_n/35)),0.,1.)
        realization=.86
        limp_gain=(1-iso_guard)*(s.pot+cost)*equity_random*realization-cost
        # Counter repeated isolation by opening marginal hands only if
        # the conservative response-weighted estimate beats both options.
        # Treat raises against our open as an immediate fold, and use the
        # historically observed defense frequency to approximate call strength.
        if s.can_act(ActionRaise):
            lo,hi=s.raise_bounds
            target=int(clip(40,lo,hi))
            outlay=target-s.my_wager
            fold=clip(1-defend-.055*(1-clip(def_n/40)),.0,.95)
            rer=clip(three+.04*(1-clip(def_n/40)),.0,1-fold)
            call=1-fold-rer
            call_eq=pre_equity(row,clip(defend,.10,1.))
            open_gain=fold*s.pot+call*(2*target*call_eq*realization-outlay)-rer*outlay
            if pct<.94 and open_gain>max(2.,limp_gain+2.) and rng.random()<.70:
                return raise_to(s,target)
        if limp_gain>1.:
            return ActionCall()
        return ActionFold()

    width = p.pre_width(bets, not s.is_bb and bets == 1, s.opp_wager)
    equity = pre_equity(row, width)
    odds = cost / (s.pot + cost)
    # Require real strength for a 250 BB all-in. Rookie opponents can
    # overbet a wide range, so update this threshold with their frequency.
    if cost >= 1000 or s.opp_wager >= 1800:
        if pct < .010 or equity >= max(.27, odds + .025):
            if pct < .010 or equity > .65:
                return raise_to(s, 5000)
            return ActionCall()
        return ActionFold()
    if bets == 1:
        value = pct < clip(.23*width, .032, .21)
        surrender = p.rate("fold_to_three", .46, 16)
        attack = clip((surrender-.51)/.26) if s.is_bb and s.opp_wager < 100 else 0.
        light = (width > .40 and pct < .44+.39*attack and
                 rng.random() < .095+.57*attack)
        if value or light:
            return raise_to(s, s.opp_wager*(3.25 if s.is_bb else 2.8))
    elif (pct <= .007 or (pct <= .022 and equity > .61) or
          (bets == 2 and equity > .58 and rng.random() < .45)):
        return raise_to(s, 5000 if bets > 2 else s.opp_wager*2.45)
    margin = (.103 if s.is_bb else .073) + (.025 if bets > 1 else 0)
    defend_three = (bets == 2 and not s.is_bb and s.opp_wager <= 260)
    if defend_three:
        # We have position on every later street. A frequent re-raiser
        # is much less likely to have a premium hand. Still respect price.
        margin -= .012 + .059*pressure
        if pct <= .048 and pressure > .45 and equity > .52 and rng.random() < .40:
            return raise_to(s, s.opp_wager*2.32)
    if equity > odds + margin or (s.opp_wager <= 190 and pct < .11):
        return ActionCall()
    return ActionFold()


def draw_rank_map(board_names):
    """Rank-only straight draw map, based on information at action time."""
    bm=0
    for card in board_names:
        bm |= 1 << RANK[card]
    runs=(0b1111 | (1<<12),)+tuple(31<<k for k in range(9))
    # Need private-card help, not an apparent draw on the board alone.
    relevant=[x for x in runs if 2 <= (bm&x).bit_count() <=3]
    out={}
    if relevant:
        for a in range(13):
            for b in range(a,13):
                cm=bm | (1<<a) | (1<<b)
                missing=0
                for mask in relevant:
                    miss=mask & ~cm
                    if miss and miss.bit_count()==1:
                        missing |= miss
                n=missing.bit_count()
                if n:
                    out[a,b]=.64 if n>=2 else .36
    return out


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
        # A draw-aware opponent can bet or call with a relatively weak
        # current made hand. Our earlier model only saw its made percentile.
        # Use cheap private-card draw flags at the time of the actual action
        # (not the eventual river) to soften this likelihood. No bonuses on
        # already made straights/flushes, or on a checked-to passive read.
        if raises or 'call' in events:
            names=s.board[:street]
            sc=Counter(x[1] for x in names)
            dr=draw_rank_map(names)
            alpha=(.29 if raises==1 else .13 if raises>=2 else .18)
            if street==4:
                alpha*=.78
            ranks={h:rank_in(ordered,h) for h in probs}
            for i,(h,(a,b)) in enumerate(zip(scores,pairs)):
                likelihood=probs[h]
                if h >> 24 <4:
                    hint=dr.get(tuple(sorted((RANK[a],RANK[b]))),0.)
                    sa,sb=a[1],b[1]
                    if ((sa==sb and sc[sa]==2) or
                        (sa!=sb and (sc[sa]==3 or sc[sb]==3))):
                        hint=max(hint,.82)
                    if hint:
                        r=ranks[h]
                        q=r+alpha*hint*(1-r)
                        # Mixture keeps speculative aggression plausible
                        # but never treats a draw as a guaranteed winner.
                        if raises:
                            likelihood=floor+(1-floor)*q**power
                        else:
                            likelihood=(floor+(1-floor)*q**power)*(1-.33*q**7)
                weights[i]*=likelihood
        else:
            for i,h in enumerate(scores):
                weights[i]*=probs[h]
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


def runout_equity(s, p, rng, budget, draws=None):
    """Grouped chance sampling: choose a simulated sacrifice policy from
    counterfactual opponent samples, not from the actual sampled cards.
    Leave-one-out makes action selection independent of the row evaluated.
    """
    unseen=[c for c in DECK if c not in s.board and c not in s.my_hand]
    draw=5-len(s.board)
    group_size=8
    groups=max(6,int(budget*(50 if draw==2 else 55)))
    samples=[]
    for _ in range(groups):
        future=rng.sample(unseen,draw)
        pool=[c for c in unseen if c not in future]
        pairs=[]
        for _ in range(group_size):
            a,b=rng.sample(pool,2)
            pairs.append((a,b) if INDEX[a]<INDEX[b] else (b,a))
        samples.append((future,pairs))
    flat=[pair for _,pairs in samples for pair in pairs]
    weights=action_weights(s,p,flat)
    hero=[CARD[c] for c in s.my_hand]
    observed=p.rate("offer",.20,12)
    trust=min(.29,p.counts["offer"][1]/125)
    policies=p.policies
    norm=total=strong=0.
    future_profile=[]
    for g,(future,pairs) in enumerate(samples):
        five=s.board+future
        doomed=max(five,key=RANK.get)
        cut=[CARD[x] for x in five if x!=doomed]
        board=cut+[CARD[doomed]]
        hc,hf=evaluate(cut+hero),evaluate(board+hero)
        hs=max(evaluate(board+[hero[0]]),evaluate(board+[hero[1]]))
        ro=[]
        for a,b in pairs:
            x,y=CARD[a],CARD[b]
            oc,of=evaluate(cut+[x,y]),evaluate(board+[x,y])
            os=max(evaluate(board+[x]),evaluate(board+[y]))
            ro.append((oc,of,os))
        cuts=sorted(x[0] for x in ro)
        saved=sorted(x[1] for x in ro)
        rows=[]
        dsum=wtotal=0.
        for i,(oc,of,os) in enumerate(ro):
            # Similar to River.decide, but smooth the small-group percentile.
            delta=rank_in(saved,os)-rank_in(cuts,oc)
            guess=policies[1]+.5*policies[2]+policies[3]*((os>>24)>(oc>>24))+policies[4]*(os>oc)+policies[5]*((os>>16)>(oc>>16))+policies[6]*clip(.15+3.1*delta,.035,.93)
            prob=clip((1-trust)*guess+trust*observed,.012,.988)
            keep,give=compare_choices(hc,hf,hs,oc,of,os,prob)
            w=weights[g*group_size+i]
            dsum+=w*(give-keep);wtotal+=w
            rows.append((keep,give,w,prob))
        board_score=board_weight=0.
        for keep,give,w,prob in rows:
            # Independent estimate of offer advantage for this sampled board.
            # A modest blend with the original category policy avoids a noisy
            # group swinging the future equity estimate too far.
            other=wtotal-w
            diff=(dsum-w*(give-keep))/max(other,1e-12)
            heuristic=(hs>>16)>(hc>>16)
            if diff>.045: offer=.85
            elif diff<-.045: offer=.15
            else: offer=.65 if heuristic else .35
            score=offer*give+(1-offer)*keep
            sgive=(1-prob)*((hs>>24)>=4)+prob*((hc>>24)>=4)
            skeep=(1-prob)*((hc>>24)>=4)+prob*((hf>>24)>=4)
            norm+=w;total+=w*score;strong+=w*(offer*sgive+(1-offer)*skeep)
            board_score+=w*score;board_weight+=w
        if board_weight:
            future_profile.append((board_score/board_weight,board_weight))
    if draws is not None:
        draws.strong_finish=strong/norm
        draws.future_profile=future_profile
    return total/norm


INDEX = {c: i for i, c in enumerate(DECK)}


class River:
    """Compute a posterior while both original hole cards are still known.
    Compute a conditional range for betting only after the choices resolve.
    """
    def __init__(self):
        self.predictions = {}
        self.rows = []
        self.result = None
        self.full = False

    def decide(self, s, p, rng, budget, deadline):
        board = [CARD[c] for c in s.board]
        cut = [CARD[c] for c in s.board if c != s.doomed_card]
        mine = [CARD[c] for c in s.my_hand]
        hc, hf = evaluate(cut+mine), evaluate(board+mine)
        hs, discard = better_single(s.my_hand, board)
        self.hero = (hc, hf, hs)
        unseen = [c for c in DECK if c not in s.my_hand and c not in s.board]
        pairs = list(combinations(unseen, 2))
        cap = max(32, int(1150*budget))
        if cap < len(pairs):
            pairs = rng.sample(pairs, cap)
        else:
            # Even a partial result at the wall-clock limit should be
            # representative rather than a prefix of rank-sorted pairs.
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
        trust = min(.29, p.counts['offer'][1]/125)
        policy = p.policies
        diff = norm = 0.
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
            # Estimate a small probability of discarding the stronger card.
            error = .5 if sx == sy else .025 + .43*policy[2]
            prob_drop_x = 1-error if sy > sx else error
            keep, give = compare_choices(hc, hf, hs, oc, of, best, prob)
            keep += prob*error*(share(hf, min(sx, sy))-share(hf, best))
            diff += w*(give-keep)
            norm += w
            # Condition the river estimate on what actually happened.
            self.rows.append((x, y, w, prob, prob_drop_x, oc, of, sx, sy))
        # A successful offer exposes a card before betting. Require a small
        # edge to pay this price, but no premium when already all-in.
        if diff > (0. if min(s.my_chips, s.opp_chips) == 0 else .009)*norm:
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
        points = weight = 0.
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
            if opp > hi:
                hi = opp
            if opp < lo:
                lo = opp
        if weight:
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
    return bluff*eq + (1-bluff)*eq**max(1., power)


def bluff_plan(s, p, eq, frequency):
    """Conditional bluff frequency and size, with V2 as the initial policy."""
    street, position = s.street_cards, not s.is_bb
    final = street == 5
    spot = ('first_bet', street, position)
    size = .69 if final else .49
    count = p.counts[spot][1]
    if count < 6 or s.my_chips < .9*s.pot:
        return frequency, size

    # Ignore big overbets and re-raises when estimating routine fold rates.
    # A zero-equity bet of x pots wins f - (1-f)*x pots in expectation.
    f = p.rate(spot, .40 if final else .34, 10)
    base = p.rate(spot + (int(final),), f, 7)
    edge = base - (1-base)*size
    larger = 1.11 if final else .72
    key = spot + (2 if final else 1,)
    # Bigger bluffs use existing value sizes. Demand evidence that the
    # extra folds could pay for the extra risk. Avoid bluffing all-in.
    if p.counts[key][1] >= 6 and s.my_chips > 1.45*s.pot and s.pot <= 700:
        big_fold = p.rate(key, f, 9)
        big_edge = big_fold - (1-big_fold)*larger
        if big_edge > max(.045, edge+.035):
            size, edge = larger, big_edge

    trust = clip(count/20)
    if edge > 0:
        # Prefer betting after a check and use hands with little showdown
        # value on the river. On earlier streets prefer hands that can improve.
        quality = clip((.31-eq)/.22) if final else clip((eq-.12)/.24)
        extra = (.36 if position else .17)*(.5+.5*quality)
        extra *= trust*clip(edge/.18)*(.4 if s.pot > 700 else 1.)
        frequency = max(frequency, .12+.16*position+1.65*(f-.37))
        frequency = min(.94, frequency+extra)
    elif edge < -.04:
        frequency *= 1 - .85*trust*clip(-edge/.24)
    return frequency, size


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


def turn_realization_adjustment(s,p,draws,eq):
    """Depth-limited model: after a turn call, evaluate a check/bet river node
    across simulated public boards. Conserve each board's total equity by
    deriving the check-conditioned value from bet-conditioned value.
    This is a bounded correction, not a full equilibrium river solve.
    """
    if s.street_cards!=4 or s.cost_to_call<=0 or draws is None:
        return 0.
    groups=getattr(draws,"future_profile",[])
    if len(groups)<14 or min(s.my_chips-s.cost_to_call,s.opp_chips)<=0:
        return 0.
    pot=s.pot+s.cost_to_call
    observed=sorted(p.prices[5,False])
    f=clip(observed[len(observed)//2],.32,1.8) if len(observed)>=6 else .68
    b=min(s.my_chips-s.cost_to_call,s.opp_chips,max(20,int(f*pot)))
    if b<=0:
        return 0.
    q=clip(p.rate(("lead",5),.38,18),.08,.80)
    total=norm=0.
    for e,w in groups:
        against=facing_river(p,e,b/pot,b,False)
        # If betting range concentrates on strength, ensure probabilities
        # are consistent for the alternate check action.
        against=clip(against,max(0.,(e-(1-q))/q),min(1.,e/q))
        checked=clip((e-q*against)/(1-q))
        # Hero can fold at the river node if continuing has negative EV.
        continuation=max(0.,against*(pot+2*b)-b)
        total+=w*((1-q)*checked*pot+q*continuation)
        norm+=w
    realized=total/(norm*pot)
    trust=clip(len(groups)/36)
    return trust*clip(.63*(realized-eq),-.055,.055)


def river_open_edge(s, p, eq, size):
    """Conservative one-ply EV relative to checking with a marginal hand.

    Learn fold and counter frequencies from actual responses, including
    unrevealed folds. Shrink context-specific evidence to a pooled prior.
    Allocate showdown share to weak folding and strong raising subranges,
    then derive the call share by conservation. A raise costs our bet
    (assume we fold), so this is deliberately cautious about thin value.
    """
    context = ("river_open_response", bool(s.opp_sacrificed_card), not s.is_bb)
    spot = ("first_bet", 5, not s.is_bb)
    pool = p.rate(spot, p.rate(("fold",5),.36,14),10)
    f = p.rate(context+("fold",),pool,14)
    r = p.rate(context+("raise",), p.rate(("counter",5),.15,16),14)
    # Size selection effect: smaller offers induce some additional calls.
    f = clip(f+.14*(size-.55),.025,.86)
    r = clip(r,.015,min(.42,.95-f))
    c = 1-f-r
    # Extra caution when posterior involves a revealed sacrifice.
    # Less reliable than a fully known distribution of policy-conditioned ranks.
    e = .5 + (.80 if s.opp_sacrificed_card else .94)*(eq-.5)
    fe = clip(e+.72*(1-e),max(0.,(e-(1-f))/f),min(1.,e/f))
    remaining = e-f*fe
    re = clip(e-.52,max(0.,(remaining-c)/r),min(1.,remaining/r))
    ce = clip((remaining-r*re)/c)
    return f+c*(ce*(1+2*size)-size)-r*size-e


def river_thin_value(s,p,eq,size):
    # Test the planned size, reduce it if the smaller bet has enough edge.
    # Near-nut bets are intentionally not routed through this approximation.
    if eq >= .917 or not s.can_act(ActionRaise):
        return size
    stack_fraction=min(s.my_chips,s.opp_chips)/max(1,s.pot)
    full=min(size,stack_fraction)
    small=min(.32,stack_fraction)
    if stack_fraction<=.20:
        return size
    choices=[(river_open_edge(s,p,eq,v),v) for v in (full,small)]
    edge,best=max(choices)
    # Require a modest risk premium for speculative value with an opponent
    # sacrifice. A positive small edge otherwise retains V6's sizing.
    hurdle=.045 if s.opp_sacrificed_card else .015
    return best if edge>=hurdle else None


def betting(s, p, rng, eq, unbeaten=False, cannot_win=False, info=None, draws=None):
    street, cost = s.street_cards, s.cost_to_call
    final = street == 5
    position = not s.is_bb
    pot = s.pot
    aggression = p.aggression()
    passive = p.station()
    if not final and draws is None:
        draws = Draws(s)
    if unbeaten:
        if cannot_win:  # everybody plays the board
            return ActionCall() if cost else ActionCheck()
        if cost or p.pays_big() or eq > .996:
            return raise_to(s, 5000)
    if cost:
        if cannot_win and eq == 0:
            return ActionFold()
        odds = price_to_call(s, info) if final else cost / (pot + cost)
        fraction = cost / max(1, pot-cost)
        reraise = s.my_wager > 0
        if final and not unbeaten:
            eq = facing_river(p, eq, fraction, cost, reraise)
        # A rare deep raise from a passive player is unusually strong.
        if reraise and cost > 800 and aggression < .14 and not unbeaten:
            eq *= .79
        if reraise and not final:
            eq -= (.08 if fraction < 1.5 else .115)*clip(1.6-2*aggression, .25, 1)
        if not final and cost > 700 and fraction > 2:
            # Action weights already incorporate the observed turn action.
            # A modest relaxation of the extra penalty only when repeated
            # large turn wagers directly support a wider opponent range.
            penalty=.09*clip(1.4-2*aggression)
            if street==4:
                prices=p.prices[4,reraise]
                n=len(prices)
                frequent=(sum(v>=1.25 for v in prices)+1.2)/(n+12)
                support=clip(n/16)*clip((frequent-.16)/.24)
                penalty*=1-.50*support
            eq -= penalty
        margin = 0. if final else .055 - .025*position
        if street==4:
            margin-=turn_realization_adjustment(s,p,draws,eq)
        signal = p.size_read(street, reraise, fraction)
        margin += clip(signal*(.48 if final else .61), -.04, .13)*clip(fraction/.55)
        if not final:
            if draws.exposed and draws.made < 2 and not draws.useful_draw():
                margin += .034*clip(fraction)
            elif draws.useful_draw() and not reraise and fraction <= .80:
                margin -= .015
        # Calling has a fixed chip cost. Mix only close decisions on ordinary
        # prices, never an unbeatable hand or a stack-sized decision.
        if cost < 500 and cost < s.my_chips and not unbeaten:
            margin += clip(rng.gauss(0., .014), -.028, .028)
        if eq < odds + margin and not unbeaten:
            return ActionFold()
        # Attack a repeatable weak sizing with occasional semi-bluff raises.
        # Keep the cost bounded and avoid turning a useful made hand into air.
        if (not reraise and signal < -.105 and cost+pot <= 620 and
                not final and .30 < eq < .56 and not draws.exposed and
                s.my_chips > 2*(pot+cost) and rng.random() < .32):
            return mixed_bet(s, rng, .72)
        strong = (.85 if final else .805) + (.085 if reraise else 0.)
        if eq >= strong and (not reraise or eq >= .95):
            if eq >= .958 or (final and p.pays_big()):
                return raise_to(s, 5000)
            return mixed_bet(s, rng, .79)
        return ActionCall()

    # First to bet or checked to us. Don't auto-fire when the opponent
    # never folds. Push a clear edge on the last street against a caller.
    if passive:
        if final and (eq > .952 or (eq > .615 and p.pays_big())):
            return raise_to(s, 5000)
        if final and eq > .81:
            size = river_thin_value(s,p,eq,1.65)
            return ActionCheck() if size is None else mixed_bet(s,rng,size)
        if eq > .68:
            size = river_thin_value(s,p,eq,.94) if final else .94
            return ActionCheck() if size is None else mixed_bet(s,rng,size)
        return ActionCheck()
    fold = p.rate(('fold', street), .36, 14)
    threshold = (.615 if final else .565) + (0 if position else .042)
    if eq > threshold:
        if not position and aggression > .40 and rng.random() < .27:
            return ActionCheck()
        if final and eq > .946 and p.rate('fold_over', .55, 8) < .76:
            # Give hands just below the absolute nuts a larger value size.
            # Reduce it when the opponent actually folds to these bets.
            size = 3.15 if eq > .978 else 1.85
        elif eq > .917:
            size = 1.11 if final else .88
        elif eq > .765:
            size = .72
        else:
            size = .42
        # On a monotone flop a high suited card might be cut. Leave room
        # for calls with a made flush, especially against frequent folders.
        if street == 3 and draws.monotone and draws.matches == 2:
            durable = draws.strong_finish if draws.strong_finish is not None else .5
            if fold >= .28:
                size = min(size, clip(.67-.55*(fold-.32)-.15*durable, .40, .69))
        if final:
            size=river_thin_value(s,p,eq,size)
            if size is None:
                return ActionCheck()
        return mixed_bet(s, rng, size)
    # Selective bluffs. Keep medium-strength hands for showdown.
    very_weak = eq < (.31 if final else .45)
    frequency = clip(.12 + .16*position + 1.65*(fold-.37), .015, .84)
    if very_weak:
        frequency, size = bluff_plan(s, p, eq, frequency)
        if final:
            # Context-specific fold rate instead of generic station alone.
            key=("river_open_response",bool(s.opp_sacrificed_card),not s.is_bb,"fold")
            n=p.counts[key][1]
            prior=p.rate(("first_bet",5,not s.is_bb),fold,10)
            f=p.rate(key,prior,12)
            # Suppress bluffs with clearly negative fold-only EV; keep
            # occasional randomized attempts when estimates are uncertain.
            trust=clip(n/18)
            edge=f-(1-f)*size
            frequency*=1-.90*trust*clip(-edge/.20)
        if not final:
            if draws.useful_draw():
                frequency = min(.92, frequency*1.20 + .035)
            elif draws.exposed and draws.made < 2 and fold < .55:
                frequency *= .23
        if rng.random() < frequency:
            return mixed_bet(s, rng, size)
    return ActionCheck()


class MyBot(BaseBot):
    def __init__(self):
        self.profile = Profile()
        self.rng = Random()
        self.river = River()
        self.original_board = None

    def on_hand_start(self, game_info, current_state):
        self.river = River()
        self.original_board = None

    def on_hand_end(self, game_info, current_state):
        self.profile.update(current_state, self.river.predictions, self.original_board)

    def get_move(self, game_info, current_state):
        s, p, rng = current_state, self.profile, self.rng
        if s.street == "pre-flop":
            return preflop(s, p, rng)
        if s.phase == "guillotine" or s.street_cards < 5:
            self.original_board = list(s.board)
        # Adapt to remaining wall time. Keep a margin for message handling.
        left = max(1, 1001-game_info.round_num)
        ms = 1000*max(0., game_info.time_bank-2.)/left
        if ms < 4.0:
            # Last reserve for unusually slow hosts. Use a cheap,
            # deterministic hand-type rule rather than losing the bank.
            if s.phase == "guillotine":
                solo, drop = better_single(s.my_hand, [CARD[c] for c in s.board])
                cut = evaluate([CARD[c] for c in s.my_hand+s.board if c != s.doomed_card])
                return ActionSacrifice(drop) if (solo >> 16) > (cut >> 16) else ActionKeep()
            if s.street_cards < 5:
                typ = evaluate([CARD[c] for c in s.my_hand+s.board]) >> 24
                return betting(s, p, rng, (.28, .54, .72, .85, .90, .93, .97, .99, 1.)[typ])
        effort = clip((ms-5)/18, .05, 1.)
        if s.phase == "guillotine":
            return self.river.decide(s, p, rng, effort, monotonic()+.095)
        if s.street == "river":
            eq = self.river.outcome(s) or emergency_equity(s, rng)
            return betting(s, p, rng, *eq, info=game_info)
        if p.station() and p.pays_big() and not s.cost_to_call:
            # Against a proven caller we can wait for the decisive board.
            return ActionCheck()
        # Use spare time on uncertain flop/turn decisions. Estimate cost
        # from the engine's own bank so this scales down on slower hosts.
        if game_info.round_num > 40 and ms >= 24:
            spent = 1000*(30-game_info.time_bank)/game_info.round_num
            headroom = clip((17-spent)/10)
            effort *= 1 + headroom * (1.65 if s.cost_to_call >= 120 else .95)
        draws = Draws(s)
        eq = runout_equity(s, p, rng, effort, draws)
        return betting(s, p, rng, eq, draws=draws)


if __name__ == "__main__":
    run_bot(MyBot(), parse_args())

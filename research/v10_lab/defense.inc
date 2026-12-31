# Offline CFR+ call frequencies for an abstract river, 48 strength bins.
# Preserve real pot odds. Only the policy prior uses interpolated sizes.
def river_mix(rank, ratio):
    j = min(47, max(0, int(48*rank)))
    i = bisect_left(BET_GRID, ratio)
    if i == 0 or i == len(BET_GRID):
        return CALL_CFR[0 if i == 0 else -1][j]
    a, b = BET_GRID[i-1], BET_GRID[i]
    left = (b-ratio)*(1+a)/((b-a)*(1+ratio))
    return left*CALL_CFR[i-1][j] + (1-left)*CALL_CFR[i][j]


def signature(fraction):
    # Preserve exact half-pot multiples, pool other sizes in 0.1-pot bins.
    half = round(2*fraction)
    if abs(2*fraction-half) < .00001:
        return ('exact', half)
    return ('near', round(10*fraction))


def response_shift(p, rank, size, saved):
    """A small positive adjustment encourages calling. Never drives raises."""
    if not .33 <= size <= 2 or rank < .18 or rank > .90:
        return 0.
    mix = river_mix(rank, size)
    # Rank is estimated equity before the bet, a proxy for private quantile.
    prior = .052*(mix-.50) if USE_CFR else 0.
    if not USE_READS:
        return prior
    sig = signature(size)
    hits, n = p.counts['show_size', sig]
    repeats = p.counts['seen_size', sig][0]
    # Beta(1.5, 4.5) prior on weak shown bets. Selection at showdown
    # makes this an imperfect proxy, so shrink and cap its influence.
    weak = (1.5+hits)/(6+n)
    evidence = clip(n/6)
    adjustment = clip(.39*(weak-.25), -.06, .115)*evidence
    # Frequency is observable even for folded hands. Only use repeated
    # large first bets, excluding raises and giant shoves.
    if size >= 1.2:
        share = (repeats+1)/(p.counts['lead',5][1]+16)
        adjustment += .065*clip((repeats-5)/9)*clip((share-.065)/.14)*clip((weak-.13)/.14)
    return (prior*(1-.70*evidence)+adjustment)*(.45 if saved else 1.)



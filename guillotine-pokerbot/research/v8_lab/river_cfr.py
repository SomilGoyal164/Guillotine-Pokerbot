"""Offline CFR+ for a deliberately small last-to-act river game.

Both ranks are independent uniform buckets. After a check, player 1 can
check back or bet a fixed fraction of the pot. Player 2 can call or fold.
No raises. Rewards are shares of the initial pot plus net bets. Only the
bettor's average mix is used by V8, as a weak prior on unobserved rivers.
"""
from argparse import ArgumentParser


def mix(a, b):
    return b/(a+b) if a+b else .5


def train(size, iterations=6000, n=10):
    # Cumulative positive regrets for (check,bet) and (fold,call).
    ra = [[0., 0.] for _ in range(n)]
    rb = [[0., 0.] for _ in range(n)]
    sa, sb = [0.]*n, [0.]*n
    for t in range(1, iterations+1):
        call = [mix(*r) for r in rb]
        # Pass 1. Player 1 counterfactual advantages, summed over rival buckets.
        for i, r in enumerate(ra):
            p = mix(*r)
            d = sum(1-c + c*((1+2*size)*((i>j)+.5*(i==j))-size)
                    for j,c in enumerate(call)) - (i+.5)
            r[:] = max(0., r[0]-p*d), max(0., r[1]+(1-p)*d)
        bet = [mix(*r) for r in ra]
        # Pass 2. Weight by the chance player 1 actually got here.
        for j, r in enumerate(rb):
            p = call[j]
            d = sum(b*(1+size-(1+2*size)*((i>j)+.5*(i==j)))
                    for i,b in enumerate(bet))
            r[:] = max(0., r[0]-p*d), max(0., r[1]+(1-p)*d)
            sa[j] += t*bet[j]
            sb[j] += t*mix(*r)
    denom = iterations*(iterations+1)/2
    a,b = [v/denom for v in sa], [v/denom for v in sb]
    # Gap between best response values for the two sides, in pot units.
    payouts = [[(1+2*size)*((i>j)+.5*(i==j))-size for j in range(n)] for i in range(n)]
    upper = sum(max(i+.5, sum(1-b[j]+b[j]*x for j,x in enumerate(row)))
                for i,row in enumerate(payouts))
    lower = sum((1-p)*(i+.5) for i,p in enumerate(a))
    lower += sum(min(sum(a),sum(a[i]*x for i,x in enumerate(col))) for col in zip(*payouts))
    return tuple(round(x,5) for x in a), (upper-lower)/(n*n)


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--iterations', type=int, default=6000)
    args = parser.parse_args()
    for amount in (.69, 1.65):
        bets, gap = train(amount, args.iterations)
        print(amount, bets, 'best-response gap', round(gap,7))

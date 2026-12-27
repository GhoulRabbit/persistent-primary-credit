from collections import Counter, defaultdict
from paths import ZERO, M, day, ds, Y1, Y2, Y3
from prices import make_groups


def residuals(P, by):
    x = [None] * len(P.slot)
    for z, mix, (l, q, g, u, f) in P.data.records:
        if z[0].ref not in P.keep:
            continue
        i = z[0].unit
        for t in l:
            if (i, t) in P.location:
                x[P.location[i, t]] = by[i][t] - l[t]
    assert None not in x and P.freeze
    return x


def check(P, x):
    assert len(P.low) == len(x)
    assert all(a <= b <= c for a, b, c in zip(P.low, x, P.high))
    assert all(x[j - 1] >= x[j] for ch in P.chains for j in ch[1:])
    slack = 10**30
    for key, (row, l, u) in P.obs.items():
        v = sum(x[j] * a for j, a in row.items())
        slack = min(slack, u - v, v - l)
    assert slack >= 0, slack
    return slack


def score(groups, x):
    return sum(
        s * n * min([top] + [p + x[j] for j, p in options])
        for (i, s, top, options), n in groups.items()
    )


def interpolate(A, B, k, N):
    return [a + (b - a) * k // N for a, b in zip(A, B)]


def move(P, x, j, k, v, single=True):
    i, t = P.slot[j]
    u, r = P.slot[k]
    assert t == r and i != u
    if single:
        assert t + 1 not in P.closed
    x = x.copy()
    x[j] += v
    x[k] -= v
    return x


def room(P, x, j):
    c = P.chains[P.index[j]]
    lo = P.low[j] if j == c[-1] else max(P.low[j], x[j + 1])
    hi = P.high[j] if j == c[0] else min(P.high[j], x[j - 1])
    assert lo <= x[j] <= hi
    return lo - x[j], hi - x[j]

"""Price a deficit in one window using an overlapping window."""

from collections import Counter, defaultdict
from prices import S


def strengthen(m):
    links = defaultdict(dict)
    for i, s, top, opts, n, y in m.assigned:
        if s >= 0:
            continue
        for j, p in opts:
            links[j].setdefault(top - p, y)
            # repeated tops indicate different windows. A single one suffices.
    q = 0
    for i, s, top, opts, count, y in m.assigned:
        if s < 0:
            continue
        X = [(j, p, p + m.low[j], p + m.high[j]) for j, p in opts if p + m.low[j] < top]
        for theta in sorted({top} | {lo for j, p, lo, hi in X}):
            if not X:
                continue
            rhs = S * (top - theta)
            R = Counter({y: S})
            new = False
            for j, p, lo, hi in X:
                if lo >= theta:
                    continue
                known = {a: k for a, k in links[j].items() if a + p >= theta}
                if known:
                    a = min(known)
                    k = known[a]
                    coeff = -(-(S * (theta - lo)) // (a + p - lo))
                    R[k] -= coeff
                    new = True
                else:
                    coeff = -(-(S * (theta - lo)) // (hi - lo))
                    R[j] += coeff
                    rhs += coeff * m.high[j]
            if new:
                m.le(list(R.items()), rhs)
                q += 1
    return q

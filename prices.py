"""Calendar experiments and independently checkable lower prices."""

from collections import Counter, defaultdict
from copy import copy
from paths import M, Y1, Y2, Y3, IDLE, ZERO, ds, day

S = 10**9


def make_groups(proj, h, direction=1):
    batches = Counter()
    for i, t, top, choices in proj.windows(h, direction):
        a = direction * (1 if t >= Y2 else -1)
        batches[i, a, top, tuple(choices)] += 1
    return batches


def restrict(P, j, cut, left):
    Q = copy(P)
    Q.low, Q.high = P.low.copy(), P.high.copy()
    assert 0 <= j < len(Q.low) and Q.low[j] < cut < Q.high[j]
    for s in P.chains[P.index[j]]:
        if left and s >= j:
            Q.high[s] = min(Q.high[s], cut)
        if not left and s <= j:
            Q.low[s] = max(Q.low[s], cut)
        assert Q.low[s] <= Q.high[s]
    return Q


class Program:
    """All variable bounds are in cents. Matrix entries have denominator S."""

    def __init__(self, projection, horizon, direction=1, room=0, groups=None):
        P = self.P = projection
        self.h = horizon
        self.direction = direction
        self.low = P.low.copy()
        self.high = P.high.copy()
        self.n = len(self.low)
        self.rows = []
        self.obj = Counter()
        self.baseline = 0
        self.assigned = []
        self.matrix = None
        self.room = room
        self.constraints()
        if groups is None:
            groups = make_groups(P, horizon, direction)
        self.groups = groups
        self.install(groups)

    def le(self, x, rhs):
        self.rows.append((x, rhs))

    def constraints(self):
        P = self.P
        for chain in P.chains:
            for j in chain[1:]:
                self.le([(j, S), (j - 1, -S)], 0)
        for (w, k), (row, a, b) in P.obs.items():
            self.le([(j, S * v) for j, v in row.items()], S * (b - k * self.room))
            self.le([(j, -S * v) for j, v in row.items()], S * (-a - k * self.room))

    def install(self, groups):
        for (i, sign, top, choices), count in groups.items():
            top = min([top] + [p + self.high[j] for j, p in choices])
            self.baseline += sign * count * top
            opts = [
                (j, p + self.low[j], p + self.high[j])
                for j, p in choices
                if p + self.low[j] < top
            ]
            if not opts:
                continue
            lower = min(a for j, a, b in opts)
            y = len(self.low)
            self.low.append(0)
            self.high.append(top - lower)
            self.obj[y] = -sign * count
            self.assigned.append((i, sign, top, choices, count, y))
            if sign < 0:
                for j, p in choices:
                    self.le([(j, -S), (y, -S)], S * (p - top))
            else:
                for theta in sorted({top} | {a for j, a, b in opts if a > lower}):
                    row = [(y, S)]
                    rhs = S * (top - theta)
                    for j, a, b in opts:
                        if a >= theta:
                            continue
                        c = -(-(S * (theta - a)) // (b - a))
                        row.append((j, c))
                        rhs += c * self.high[j]
                    self.le(row, rhs)

    def exact(self, prices):
        assert self.room == 0
        obj = Counter({j: v * S * S for j, v in self.obj.items()})
        base = self.baseline * S * S
        for k, p in prices.items():
            assert type(k) is int and type(p) is int and 0 <= k < len(self.rows) and p > 0
            row, rhs = self.rows[k]
            base -= p * rhs
            for j, a in row:
                obj[j] += p * a
        base += sum(c * (self.low[j] if c >= 0 else self.high[j]) for j, c in obj.items())
        return -(-base // (S * S))

    def assess(self, x):
        total = Counter()
        for (i, sign, top, choices), count in self.groups.items():
            v = min([top] + [p + x[j] for j, p in choices])
            total[i] += sign * count * v
        return sum(total.values()), total

    def winners(self, x):
        c = Counter()
        for i, sign, top, choices, count, y in self.assigned:
            if sign < 0:
                c[y] += count
            else:
                a, j = min([(p + x[j], j) for j, p in choices])
                if a <= top:
                    c[j] += count
        return c

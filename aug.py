"""Optional loan-level equalities in mixed spells."""

from collections import defaultdict, Counter
from prices import Program, S, make_groups
from paths import day, ds, LAST, START, M, IDLE, Y1, Y2, Y3


def anchor_mixed(m):
    P = m.P
    if P.freeze:
        return
    m.mixed_vars = {}

    def eq(row, b):
        m.le([(j, a * S) for j, a in row], S * b)
        m.le([(j, -a * S) for j, a in row], -S * b)

    for z, g, u in P.mixed:
        i = z[0].unit
        daily = defaultdict(list)
        for x in z:
            for t in range(x.start, min(LAST + 1, x.end)):
                if t not in P.closed:
                    j = len(m.low)
                    m.low.append(x.draw if x.start == t else 1)
                    m.high.append(x.draw)
                    if t != x.start:
                        m.le([(j, S), (j - 1, -S)], 0)
                m.mixed_vars[x.ref, t] = j
                daily[t].append((x, j))
        for t, L in sorted(daily.items()):
            value = next((x.total for x, j in L if x.start == t), None)
            if value is not None:
                eq([(j, 1) for x, j in L], value)
            if u[t] and t not in P.closed:
                eq([(j, 1) for x, j in L if x.kind == "P"] + [(P.location[i, t], -1)], 0)


def bound(P, h, d, mix=False, **kwargs):
    m = Program(P, h, d, **kwargs)
    if mix:
        anchor_mixed(m)
    return m

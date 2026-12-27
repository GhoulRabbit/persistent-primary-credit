"""Refine a box while keeping all the parent's deficit coordinates."""

from copy import copy
from cuts import upper


def section(m, Q, cuts=()):
    p = copy(m)
    p.low = Q.low + m.low[m.n :]
    p.high = Q.high + m.high[m.n :]
    p.P = Q
    p.rows = m.rows.copy()
    p.matrix = None
    use = set()
    for key, left in cuts:
        j, value = key
        use.update(m.use[Q.index[j]])
    for y in sorted(use):
        cap = m.limit[y]
        opts = m.positive[y]
        for j, offset in opts:
            cap = min(cap, offset + Q.high[j])
        projections = [(j, b + Q.low[j], b + Q.high[j]) for j, b in opts]
        p.low[y] = m.limit[y] - cap
        p.high[y] = m.limit[y] - min([cap] + [a for j, a, b in projections])
        p.rows.extend(upper(m, y, cap, projections))
    return p

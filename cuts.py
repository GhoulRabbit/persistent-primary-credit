"""Extra valid rows. All operations in the checker are integer operations."""

from collections import Counter, defaultdict
from prices import S


def upper(m, y, cap, options):
    opts = [(j, a, b) for j, a, b in options if a < cap]
    if not opts:
        return [([(y, S)], S * (m.limit[y] - cap))]
    rows = []
    level = min(a for j, a, b in opts)
    for theta in sorted({cap} | {a for j, a, b in opts if a > level}):
        row = [(y, S)]
        rhs = S * (m.limit[y] - theta)
        for j, a, b in opts:
            if a >= theta:
                continue
            c = -(-(S * (theta - a)) // (b - a))
            row.append((j, c))
            rhs += c * (b - m.offset[y, j])
        rows.append((row, rhs))
    return rows


def metadata(m):
    m.limit = {}
    m.offset = {}
    m.positive = {}
    m.use = defaultdict(set)
    for i, s, top, opts, n, y in m.assigned:
        if s < 0:
            continue
        m.limit[y] = top
        m.positive[y] = opts
        for j, p in opts:
            m.offset[y, j] = p
            m.use[m.P.index[j]].add(y)

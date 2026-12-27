"""Make and check cent-valued loan-level witnesses."""

from collections import Counter, defaultdict
from datetime import date
from paths import *
from ledger import read, write


def original():
    return {(ref, day(s)): int(p) for ref, s, p in read("witness.csv")}


def history(P, x):
    assert P.freeze
    for j in range(len(P.low)):
        assert P.low[j] <= x[j] <= P.high[j]
    out = original()
    for z, mixed, (l, q, g, u, f) in P.data.records:
        if z[0].ref not in P.keep:
            continue
        assert not mixed
        state = dict(P.balances(x, z, l))
        prev = max(state)
        forced = False
        anchors = {a.start for a in z}
        for s in range(prev + 1, max(l) + 1):
            if s in anchors:
                forced = True
            if forced:
                state[s] = g[s]
            else:
                assert s not in cal and s <= LAST + 92
                state[s] = l[s]
        for row in z:
            for t in range(row.start + 1, row.end):
                out.pop((row.ref, t), None)
        for ref, t, rem in lift(z, state, l):
            out[ref, t] = rem
    return out


def verify(out, blocked=()):
    changes = dict(out)
    by = defaultdict(Counter)
    anchor = Counter()
    total = Counter()
    for x in rows:
        p = x.draw
        for t in range(x.start, x.end):
            key = x.ref, t
            if key in changes:
                nxt = changes.pop(key)
                assert type(nxt) is int and 0 < nxt < p
                assert t > x.start and t not in blocked and date.fromordinal(t).weekday() < 5
                p = nxt
            anchor[x.unit, t] += p
            if x.kind == "P":
                by[x.unit][t] += p
                total[t] += p
    assert not changes
    assert all(anchor[x.unit, x.start] == x.total for x in rows)
    slack = M
    for w, (v, a) in weeks.items():
        slack = min(
            slack,
            M // 2 - abs(v - total[w]),
            7 * (M // 2) - abs(sum(total[t] for t in range(w - 6, w + 1)) - 7 * a),
        )
    assert slack >= 0, slack
    return by, total, slack


def table(by, maxh=366):
    """Sum interval minima by assigning each window to its leftmost minimum."""
    diff = [[0] * (maxh + 3) for _ in range(2)]

    def add(row, h, y):
        if h <= maxh:
            row[h] += y

    for series in by.values():
        days = sorted(t for t in series if Y1 - maxh + 1 <= t < Y3)
        if not days:
            continue
        left, right, stack = {}, {}, []
        for t in days:
            while stack and series[stack[-1]] > series[t]:
                stack.pop()
            if t - 1 not in series or t == Y1 - maxh + 1:
                opening = t
                stack.clear()
            left[t] = t - stack[-1] if stack else t - opening + 1
            stack.append(t)
        stack = []
        for t in reversed(days):
            while stack and series[stack[-1]] >= series[t]:
                stack.pop()
            if t + 1 not in series or t == Y3 - 1:
                final = t
                stack.clear()
            right[t] = stack[-1] if stack else final + 1
            stack.append(t)
        for t in days:
            for row, a, b in zip(diff, [Y1, Y2], [Y2, Y3]):
                first = max(a, t)
                last = min(b, right[t])
                if first < last:
                    k, m, n = first - t + 1, last - first, left[t]
                    v = series[t]
                    add(row, k, v)
                    add(row, k + n, -v)
                    add(row, k + m, -v)
                    add(row, k + m + n, v)
    for vec in diff:
        for _ in range(2):
            for i in range(1, maxh + 1):
                vec[i] += vec[i - 1]
        del vec[maxh + 1 :]
    return diff

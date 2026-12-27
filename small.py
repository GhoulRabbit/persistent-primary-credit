"""Compare every projected path with independent loan-level enumeration in the five-close test."""

from itertools import product
from paths import lift


def test_projection(loans, low, up, ledgers):
    anchors = {x.start for x in loans}
    exits = {x.end for x in loans}
    keys = sorted(up)
    by_date = {}
    projected = set()
    for path in product(*(range(low[t], up[t] + 1) for t in keys)):
        x = dict(zip(keys, path))
        # At an anchor low equals up. The box at the next close already
        # enforces the first comparison with the anchor's full residual.
        if any(
            x[t] - low[t] > x[t - 1] - low[t - 1]
            for t in keys
            if t not in anchors and t - 1 not in anchors
        ):
            continue
        projected.add(tuple(x.get(t, 0) for t in range(5)))
        payments = {(i, t): r for i, t, r in lift(loans, x, low)}
        rows = {z.ref: z.draw for z in loans}
        previous = None
        for t in keys:
            for i in rows:
                if (i, t) in payments:
                    v = payments.pop((i, t))
                    z = next(z for z in loans if z.ref == i)
                    assert z.start < t < z.end and 0 < v < rows[i]
                    rows[i] = v
            state = tuple(rows[z.ref] if z.start <= t < z.end else 0 for z in loans)
            assert sum(state) == x[t]
            assert by_date.setdefault((t, x[t]), state) == state
            if t not in anchors | exits and x[t] == x[t - 1]:
                assert state == previous
            previous = state
        assert not payments
    assert projected == ledgers
    for (t, v), b in by_date.items():
        if (t, v + 1) in by_date:
            assert sum(abs(z - y) for z, y in zip(by_date[t, v + 1], b)) == 1

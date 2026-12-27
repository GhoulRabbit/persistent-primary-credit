"""Bounds and same-district witnesses for the age of a balance level."""

from collections import Counter, defaultdict
from ledger import write, weeks, ds
from paths import Y1, Y2, Y3, Projection, START, LAST, ZERO, IDLE, M, contains_primary
from history import table, verify, history
from prices import Program, make_groups, restrict
from aug import anchor_mixed
from sharper import strengthen
from cuts import metadata
from section import section
from audit import read_proof, decode, DISTRICT, difference
from pairs import check, score, interpolate, move, residuals

LO1, HI1, LO2, HI2 = 272188, 272552, 1140139, 1140503
NEG, POS = HI1 * LO2 * M, LO1 * HI2 * M
LAST_AGE = 1003
BAND = range(374, 434)


def envelopes(P):
    """Totals for both annual panels at every horizon, before normalization."""
    lower, upper = defaultdict(Counter), defaultdict(Counter)
    for z, mixed, (l, q, g, u, f) in P.data.records:
        i = z[0].unit
        if mixed:
            upper[i].update(u)
        else:
            lower[i].update(dict(P.balances(P.low, z, l)))
            upper[i].update(dict(P.balances(P.high, z, l)))
    maxh = Y3 - START + 1
    a, b = table(lower, maxh)
    A, B = table(upper, maxh)
    assert maxh > LAST_AGE
    assert all(v == 0 for x in [A, B] for v in x[LAST_AGE + 1 :])
    assert all(t > START for bank in upper.values() for t in bank)
    assert b[LAST_AGE] > 0
    return a, b, A, B


def include_short(P):
    """Add short spells omitted by the long-horizon tests."""
    for z, mix, (l, q, g, u, f) in P.data.records:
        if mix or z[0].ref not in P.keep or max(u) < Y1 or min(u) >= Y3 or len(u) >= 31:
            continue
        i = z[0].unit
        path = {}
        for t in u:
            if t < START or t > LAST:
                continue
            if t in P.closed:
                path[t] = path[t - 1]
            else:
                path[t] = (l[t], P.location.get((i, t), ZERO))
        P.units[i, z[0].start] = path


def weighted(P, h, d):
    g = make_groups(P, h, d)
    for key in g:
        g[key] *= (LO2 if d == -1 else HI2) if key[1] == -d else (HI1 if d == -1 else LO1)
    m = Program(P, h, d, groups=g)
    anchor_mixed(m)
    strengthen(m)
    metadata(m)
    return m


def check_tree(m, node, Q, cuts):
    if len(node) == 4:
        j, c, left, right = node
        assert type(j) is type(c) is int
        return min(
            check_tree(m, child, restrict(Q, j, c, side), cuts + [((j, c), side)])
            for child, side in [(left, True), (right, False)]
        )
    claimed, price = node
    weights = dict(price)
    assert len(price) == len(weights) and type(claimed) is int
    value = section(m, Q, cuts).exact(weights)
    assert value == claimed
    return value


def slope(P):
    """Bound the age mass at h in the first panel from below and the second from above."""
    a, B = Counter(), Counter()
    for z, mixed, (l, q, g, u, f) in P.data.records:
        if z[0].start >= Y3 or max(u) < Y1 or not contains_primary(z, 374):
            continue
        assert not mixed
        lower, upper = (dict(P.balances(x, z, l)) for x in (P.low, P.high))
        draw = Counter()
        for x in z:
            if x.kind == "P":
                draw[x.start] += x.draw
        for t, amount in draw.items():
            if t + 373 >= Y3 or t + 432 < Y1:
                continue
            lo = hi = 10**40
            for s in range(t, min(Y3, max(upper) + 1, t + 433)):
                lo = min(lo, lower[s])
                hi = min(hi, upper[s])
                h = s - t + 1
                if s < Y1 or h not in BAND:
                    continue
                if s < Y2:
                    a[h] += max(0, lo - upper.get(t - 1, 0))
                else:
                    B[h] += max(0, min(amount, hi - lower.get(t - 1, 0)))
    return {h: a[h] * LO2 - B[h] * HI1 for h in BAND}


def check_ages(data, dest):
    for t, l, u in ((Y1, LO1, HI1), (Y2, LO2, HI2)):
        y = sum(7 * weeks[w][1] for w in range(t + 6, t + 364, 7))
        assert (l * M, u * M) == (y - 182 * M, y + 182 * M)
    P = Projection(data)
    a, b, A, B = envelopes(P)
    gap = [x * LO2 - y * HI1 for x, y in zip(a, B)]
    up = [x * LO1 - y * HI2 for x, y in zip(b, A)]
    gap[1] = up[1] = 0
    include_short(P)
    payload = read_proof("shares")
    assert set(map(int, payload)) == set(range(2, 7)) | set(range(354, 374)) | {434}
    proof = [("h", "direction", "lower_numerator", "denominator")]
    for h in sorted(map(int, payload)):
        d = 1 if h == 434 else -1
        m = weighted(P, h, d)
        value = check_tree(m, payload[str(h)], P, [])
        assert value > 0
        v = up if d > 0 else gap
        v[h] = max(v[h], value)
        proof.append((h, d, value, POS if d > 0 else NEG))
    write(dest, "share_prices.csv", proof)
    assert all(10000 * gap[h] > 11 * NEG for h in range(2, 367))
    assert min(gap[2:374]) > 0 and min(up[434 : LAST_AGE + 1]) > 0
    assert sum(gap[2:367]) > 54 * NEG and sum(gap[2:]) > 51 * NEG
    delta = slope(P)
    assert min(delta.values()) * 10000 > NEG
    result = [
        (
            "h",
            "fall_numerator",
            "rise_numerator",
            "cumulative_fall",
            "slope_numerator",
            "fall_and_slope_denominator",
            "rise_denominator",
        )
    ]
    prefix = 0
    for h in range(1, LAST_AGE + 1):
        prefix += gap[h]
        if h > 1:
            assert 10000 * prefix > 26 * (h - 1) * NEG
        result.append((h, gap[h], up[h], prefix, delta.get(h, ""), NEG, POS))
    write(dest, "age_bounds.csv", result)
    print("Verified age bounds, strict slopes, support and concave order.")


def totals(P, x):
    return [
        sum(P.fixed[t] + sum(x[j] for j in P.calendar[t]) for t in range(start, start + 364))
        for start in (Y1, Y2)
    ]


def check_ties(data, dest, full=False):
    payload = read_proof("shareties")
    P = Projection(data, blocked=IDLE, freeze=True)
    base = []
    for L in payload["base"]:
        out = decode(L)
        by, _, _ = verify(out, P.blocked)
        x = residuals(P, by)
        check(P, x)
        assert history(P, x) == out
        base.append(x)
    result = [
        (
            "h",
            "date",
            "district",
            "unit_1",
            "unit_2",
            "before_16P2_minus_67P1",
            "after_16P2_minus_67P1",
            "tie",
        )
    ]
    assert set(map(int, payload["cases"])) == set(BAND)
    for h in BAND:
        k, adjust, shifts = payload["cases"][str(h)]
        assert type(k) is int and 0 <= k <= 2**45
        x = interpolate(*base, k, 2**45)
        for j, v in adjust:
            assert type(j) is type(v) is int and 0 <= j < len(x)
            x[j] += v
        j, l, p, q, u, v, s, t = shifts
        assert all(type(n) is int for n in shifts)
        for r, w in ((j, l), (p, q)):
            assert 0 <= r < len(x) and 0 <= w < len(x)
            assert DISTRICT[P.slot[r][0]] == DISTRICT[P.slot[w][0]]
        g = make_groups(P, h)
        for key in g:
            g[key] *= 16 if key[1] > 0 else 67
        values = []
        for ratio, (a, b) in enumerate(((s, t), (s + 1, t), (u, v))):
            y = move(P, move(P, x, j, l, a), p, q, b, single=False)
            check(P, y)
            assert totals(P, y) == [272320 * M, 1140340 * M]
            val = score(g, y)
            values.append(val)
            if full:
                out = history(P, y)
                by, _, _ = verify(out, P.blocked)
                amounts = Counter()
                for unit, bank in by.items():
                    for date, volume in bank.items():
                        amounts[DISTRICT[unit], date] += volume
                if ratio == 0:
                    start, target = out, amounts
                else:
                    assert amounts == target
                    if ratio == 1:
                        assert difference(start, out)[-1] == 1
                f, z = table(by, h)
                assert f[1] == 272320 * M and z[1] == 1140340 * M
                assert 16 * z[h] - 67 * f[h] == val
        assert values[0] < 0 < values[1] and values[2] == 0
        assert max(map(abs, values)) < 16 * 1140340 * M // 10000
        i, date = P.slot[j]
        result.append((h, ds(date), DISTRICT[i], i, P.slot[l][0], *values))
        if full and h % 10 == 3:
            print("Verified share witnesses through", h, flush=True)
    write(dest, "share_triples.csv", result)
    print(
        "Verified all 60 share reversals and ties.",
        "Full replay." if full else "Projected replay.",
    )


if __name__ == "__main__":
    import sys
    from pathlib import Path
    from paths import Data

    if not __debug__:
        raise RuntimeError("Run without -O so checks are active.")
    data = Data()
    check_ages(data, Path(sys.argv[1]))
    check_ties(data, Path(sys.argv[1]), "--full" in sys.argv)

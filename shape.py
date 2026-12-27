"""Adjacent-horizon sign implications from nonoverlapping balance levels."""

from collections import Counter, defaultdict
from paths import ZERO, Y1, Y2, Y3, contains_primary, Projection
from ledger import rows, write
from audit import read_proof
from history import original, verify, table
from aug import bound
from prices import S
from sharper import strengthen
from cuts import metadata, upper

RANGE = set(range(89, 165)) | set(range(223, 338))


def add(m, row, b):
    m.le([(j, a * S) for j, a in row.items() if a], S * b)


def model(P, h, d, mix=False):
    """Price -d Delta_(h+1) under d Delta_h <= 0, retaining the multiplier."""
    assert h in RANGE and d == (1 if h < 200 else -1)
    assert not any(contains_primary(z, h) for z, g, u in P.mixed)
    m = bound(P, h, d, mix=mix)
    metadata(m)
    ids = {}
    for i, s, top, opts, n, y in m.assigned:
        ids[i, s, top, opts] = y
        if s == 1:
            for j, v in opts:
                m.le([(j, -S), (y, -S)], S * (v - top))
        else:
            m.limit[y] = top
            for j, v in opts:
                m.offset[y, j] = v
            m.rows.extend(upper(m, y, top, [(j, v + m.low[j], v + m.high[j]) for j, v in opts]))
    strengthen(m)
    m.cut_index = len(m.rows)
    add(m, m.obj, -m.baseline)
    base = m.obj.copy()
    constant = m.baseline
    m.obj = Counter()
    m.baseline = 0
    anchors = {(x.unit, x.start) for x in rows if x.kind == "P"}
    m.starts = {}
    times = defaultdict(list)
    for i, r, path in ((i, r, z) for (i, r), z in P.units.items() if len(z) >= h):
        layer = {}
        for t in path:
            u = t - h + 1
            if u not in path or t < Y1 or t >= Y3:
                continue
            # Endpoint restrictions use only windows evaluated in the score.
            layer[t] = None
        if layer:
            times[i].append((path, layer))
    # Match the same horizon groups, retaining each individual closing date.
    for i, t, top, choices in P.windows(h, d):
        sign = d * (1 if t >= Y2 else -1)
        y = ids.get((i, sign, top, tuple(choices)))
        assert not choices or y is not None
        path, layer = next((z, lay) for z, lay in times[i] if t in lay)
        u = t - h + 1
        prior, k = path.get(u - 1, (0, ZERO))
        z = None
        if (i, u) in anchors:
            lo = top - (0 if y is None else m.high[y]) - prior - (0 if k == ZERO else P.high[k])
            hi = top - prior - (0 if k == ZERO else P.low[k])
            if hi > 0:
                z = len(m.low)
                m.low.append(max(0, lo))
                m.high.append(hi)
                m.starts[z] = (i, t)
                m.obj[z] = sign
                R = Counter({z: -1})
                if y is not None:
                    R[y] -= 1
                if k != ZERO:
                    R[k] -= 1
                add(m, R, prior - top)
                if lo >= 0:
                    add(m, Counter({j: -c for j, c in R.items()}), top - prior)
                else:
                    for q, b in [(ZERO, top), *choices]:
                        e = min(
                            0,
                            b
                            + (0 if q == ZERO else P.low[q])
                            - prior
                            - (0 if k == ZERO else P.high[k]),
                        )
                        R = Counter({z: (hi - e) * S // hi})
                        if q != ZERO:
                            R[q] -= S
                        if k != ZERO:
                            R[k] += S
                        m.le(list(R.items()), S * (b - prior - e))
        layer[t] = (top, y, z)
    m.obj.subtract(base)
    m.baseline = -constant
    for i, spells in times.items():
        for path, layer in spells:
            # Every new layer must be present when the floor rises.
            for k, (top, y, z) in layer.items():
                if k - 1 in layer:
                    old, v, w = layer[k - 1]
                    R = Counter()
                    if y is not None:
                        R[y] -= 1
                    if v is not None:
                        R[v] += 1
                    if z is not None:
                        R[z] -= 1
                    if any(R.values()) or old < top:
                        add(m, R, old - top)
            # At a common close, new layers cannot overlap old survivors.
            J = [(k, z) for k, (_, _, z) in layer.items() if z is not None]
            for t, (v, j) in path.items():
                if t + h <= Y1 or t >= Y3:
                    continue
                R = Counter({z: 1 for k, z in J if t < k < t + h})
                if not R:
                    continue
                top, y, z = layer.get(t, (0, None, None))
                if y is not None:
                    R[y] -= 1
                if j != ZERO:
                    R[j] -= 1
                add(m, R, v - top)
    return m


def reference(P):
    """Read off the original exposed coordinates from a loan-level history."""
    x = [None] * len(P.slot)
    for z, mix, (l, q, g, u, f) in P.data.records:
        i = z[0].unit
        for t in g:
            j = P.location.get((i, t))
            if j is not None:
                x[j] = g[t] if mix else g[t] - l[t]
    assert None not in x
    return x


def check_point(m, point, by, delta):
    """An independent test of the rows and both signs on an actual ledger."""
    h = m.h
    x = point + [None] * (len(m.low) - len(point))
    for i, sign, top, opts, n, y in m.assigned:
        x[y] = top - min([top] + [v + x[j] for j, v in opts])
    for j, (i, t) in m.starts.items():
        b = by[i]
        x[j] = max(0, min(b[s] for s in range(t - h + 1, t + 1)) - b[t - h])
    assert all(a <= v <= b for a, v, b in zip(m.low, x, m.high))
    for k, (row, b) in enumerate(m.rows):
        z = sum(a * x[j] for j, a in row) - b
        if k == m.cut_index:
            assert z == S * m.direction * delta[h]
        else:
            assert z <= 0
    assert m.baseline + sum(v * x[j] for j, v in m.obj.items()) == -m.direction * delta[h + 1]


def check_shape(data, dest):
    certs = read_proof("shape")
    assert {int(h) for h in certs} == RANGE
    result = [
        ("h", "direction", "factor_numerator", "factor_denominator", "strict_lower_cent_days")
    ]
    P = Projection(data)
    point = reference(P)
    by, _, _ = verify(original(), P.blocked)
    a, b = table(by)
    delta = [v - u for u, v in zip(a, b)]
    for h in sorted(RANGE):
        d = 1 if h < 200 else -1
        mix, claimed, price = certs[str(h)]
        assert mix is False
        m = model(P, h, d, mix=mix)
        check_point(m, point, by, delta)
        weights = dict(price)
        assert len(price) == len(weights)
        lb = m.exact(weights)
        factor = weights[m.cut_index]
        assert lb == claimed and lb - 1 >= 600000000 and 0 < factor < 2 * S
        assert (lb - 1) * S > 366 * max(S, factor)
        result.append((h, d, factor, S, lb - 1))
    write(dest, "transitions.csv", result)
    print("Verified", len(RANGE), "adjacent-horizon inequalities.")

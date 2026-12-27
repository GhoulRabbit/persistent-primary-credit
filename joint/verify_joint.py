"""Integer check of joint strict crossing positions with common district totals.

Run with a local copy of F20 v2.0. No imports from the v2.0 programs.
For interpretation, the rounding and single-crossing results of v2.0 are required.
"""
from collections import Counter, defaultdict
from pathlib import Path
from datetime import date
from itertools import product
import csv, gzip, json, sys

ROOT = Path(__file__).resolve().parent
F20 = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent
D = 128
RANGES = [(101, 150), (221, 285), (378, 412)]
HORIZONS = {h for l, u in RANGES for h in range(l, u + 1)}
FIRST, SECOND, STOP = (
    date.fromisoformat(s).toordinal() for s in ("2020-12-31", "2021-12-30", "2022-12-29")
)


def load(name):
    with name.open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def day(s):
    return date.fromisoformat(s).toordinal()


def unpack(seq):
    out = {(r, day(t)): v for r, t, v in seq}
    assert len(out) == len(seq)
    return out


def check_inputs(omit=(), more=False):
    controls = {}
    for row in load(ROOT / "dates.csv"):
        k = int(row["control"])
        key = int(row["district"]), day(row["date"])
        assert key not in controls and 1 <= k <= 14
        controls[key] = k
    if more:
        for t in range(day("2022-07-07"), day("2022-09-08") + 1):
            assert controls.pop((2, t)) == 1
        for t in [day("2022-07-05"), day("2022-07-06"), day("2022-07-07"), day("2022-12-29")]:
            assert controls.pop((1, t)) == 5
        for t in range(day("2021-04-23"), day("2021-04-27") + 1):
            assert controls.pop((10, t)) == 12
    for key in omit:
        assert controls.pop(key) == 1
    with gzip.open(F20 / "certs" / "matching.json.gz", "rt", encoding="ascii") as f:
        one, two = map(unpack, json.load(f)["joint"])
    loans = load(F20 / "data" / "advances.csv")
    districts = load(F20 / "data" / "districts.csv")
    assert len(loans) == len(districts) == 41626
    district = {}
    groups = defaultdict(list)
    events = set()
    for x, d in zip(loans, districts):
        assert x["row"] == d["row"]
        i, l, r = int(x["unit"]), day(x["start"]), day(x["paid"])
        assert l < r and date.fromordinal(l).weekday() < 5 and date.fromordinal(r).weekday() < 5
        if x["credit"] == "P":
            v = int(d["lending_district"])
            assert 1 <= v <= 12 and district.setdefault(i, v) == v
        events.update((l, r))
        groups[i].append((l, r, x["row"], x))
    assert len(groups) == 3428
    fixed, excluded = set(), set()
    for unit, records in groups.items():
        runs = []
        end = -1
        for l, r, ref, x in sorted(records):
            if l > end:
                runs.append([])
            end = max(end, r)
            runs[-1].append((l, r, ref, x))
        for run in runs:
            late = any(x["credit"] == "P" and r > day(x["scheduled"]) for l, r, ref, x in run)
            if late or any(x["credit"] != "P" for l, r, ref, x in run):
                fixed.update(ref for l, r, ref, x in run)
            if late:
                excluded.update(range(run[0][0], max(r for l, r, ref, x in run)))

    anchor1, anchor2 = Counter(), Counter()
    aggregate = (Counter(), Counter())
    A, B = defaultdict(Counter), defaultdict(Counter)
    for x in loans:
        i, ref = int(x["unit"]), x["row"]
        l, r = day(x["start"]), day(x["paid"])
        a = b = int(x["principal_cents"])
        assert a > 0
        prev = (a, a, 0)
        for t in range(l, r):
            u = one.pop((ref, t), a)
            v = two.pop((ref, t), b)
            assert type(u) is type(v) is int
            assert 0 < u <= a and 0 < v <= b
            if u != a or v != b:
                assert t > l and t in events
            if ref in fixed:
                assert u == v
            a, b = u, v
            anchor1[i, t] += a
            anchor2[i, t] += b
            if x["credit"] != "P":
                continue
            d = district[i]
            A[i][t] += a
            B[i][t] += b
            aggregate[0][d, t] += a
            aggregate[1][d, t] += b
            k = controls.get((d, t), 0)
            current = (a, b if k else a, k)
            # Every coefficient vector preserves loan monotonicity. Distinct
            # controls at consecutive closes are varied independently.
            if prev[2] != k:
                assert min(prev[:2]) >= max(current[:2]), (ref, t, prev, current)
                if t not in events:
                    assert len(set(prev[:2] + current[:2])) == 1
            prev = current
    assert not one and not two
    assert aggregate[0] == aggregate[1]
    assert set(controls) <= set(aggregate[0])
    for x in loans:
        key = int(x["unit"]), day(x["start"])
        assert anchor1[key] == anchor2[key] == int(x["balance_cents"])
    total = Counter()
    for (d, t), amount in aggregate[0].items():
        total[t] += amount
    included = 0
    for x in load(F20 / "data" / "h41.csv"):
        t = day(x["wednesday"])
        week = range(t - 6, t + 1)
        if excluded.intersection(week):
            continue
        included += 1
        scale = 10**8
        level, mean = int(x["level_millions"]), int(x["weekly_mean_millions"])
        assert abs(total[t] - scale * level) <= scale // 2
        assert abs(sum(total[s] for s in week) - 7 * scale * mean) <= 7 * scale // 2
    assert included == 198
    annual = tuple(sum(total[t] for t in range(l, r)) for l, r in [(FIRST, SECOND), (SECOND, STOP)])
    full = dict(controls)
    full.update({key: 1 for key in omit})
    assert set(A) == set(B) and len(A) == 3377
    assert all(set(A[i]) == set(B[i]) for i in A)
    assert all(v > 0 for amounts in (A, B) for bank in amounts.values() for v in bank.values())
    assert sum(map(len, A.values())) == 111898
    hidden = {
        (i, t) for i, bank in A.items() for t, a in bank.items()
        if (district[i], t) in full and B[i][t] != a
    }
    if more:
        assert len(hidden) == 1058 and 100 * len(hidden) < 111898
        assert len(full) == 400
        assert len({i for i, t in hidden}) == 65 and len({t for i, t in hidden}) == 345
        assert max(t for i, t in hidden) < STOP
        assert sum(t < STOP for bank in A.values() for t in bank) == 53882
        assert sum(FIRST <= t < STOP for bank in A.values() for t in bank) == 27407
        assert sum(FIRST <= t < STOP for i, t in hidden) == 870
        assert 50 * len(hidden) < 53882
    else:
        assert len(hidden) == 1225 and len({i for i, t in hidden}) == 67
        assert len({t for i, t in hidden}) == 353
        assert len({district[i] for i, t in hidden}) == 7
        assert len(full) == 473
    assert len({(district[i], t) for i, t in hidden}) == len(full)
    if omit:
        active = {(i, t) for i, t in hidden if (district[i], t) in omit}
        expected = {(i, day("2022-10-06")) for i in (686, 1353, 1685)}
        expected.update((i, day("2020-12-14")) for i in (2150, 2162))
        expected.update((i, t) for i in (1395, 2013)
                        for t in range(day("2020-11-10"), day("2020-11-23")))
        assert active == expected
    print("Checked the two source histories, 41,626 loans and 198 retained weeks.")
    print(f"Common disclosure: {111898-len(hidden):,} of 111,898 positive borrower-date balances.")
    print(f"Hidden cells: {len(hidden):,}, borrowers: {len({i for i,t in hidden})}, dates: {len({t for i,t in hidden})}.")
    print("District-date controls:", len(controls), "annual denominators in cent-days:", *annual)
    return A, B, controls, district, annual


def functions(A, B, controls, district):
    # For each window keep only affine entries that can be smaller than
    # the minimum upper endpoint. All such entries must use one control.
    constant = [Counter(), Counter()]
    hinges = Counter()
    for i, seq in A.items():
        d = district[i]
        path = {}
        for s, amount in seq.items():
            k = controls.get((d, s), 0)
            path[s] = (k, amount, B[i][s] if k else amount)
        for t in seq:
            if t < FIRST or t >= STOP:
                continue
            y = int(t >= SECOND)
            top = None
            residual = set()
            for h in range(1, 413):
                s = t - h + 1
                if s not in path:
                    break
                k, a, b = path[s]
                z = max(a, b)
                if top is None or z < top:
                    top = z
                    residual = {(j, x, v) for j, x, v in residual if min(x, v) < top}
                if min(a, b) < top:
                    residual.add((k, a, b))
                if h not in HORIZONS:
                    continue
                if not residual:
                    constant[y][h] += top
                else:
                    ids = {j for j, x, v in residual}
                    assert len(ids) == 1 and 0 not in ids
                    pairs = tuple(sorted((x, v) for j, x, v in residual))
                    hinges[y, h, next(iter(ids)), top, pairs] += 1
    curves = defaultdict(lambda: [0] * (D + 1))
    for (y, h, j, top, terms), count in hinges.items():
        z = curves[y, h, j]
        for k in range(D + 1):
            value = D * top
            for x, v in terms:
                value = min(value, (D - k) * x + k * v)
            z[k] += count * value
    print("Checked separability of all relevant windows.")
    print("Variable windows:", sum(hinges.values()), "distinct grouped expressions:", len(hinges))
    return {
        (y, h): (D * constant[y][h], [(j, curves[y, h, j]) for j in range(1, 15) if (y, h, j) in curves])
        for y in (0, 1) for h in HORIZONS
    }


def main():
    if not __debug__:
        raise RuntimeError("Run without -O.")
    A, B, control, district, (p, q) = check_inputs()
    F = functions(A, B, control, district)
    # Each rounded borrower balance changes by less than one cent.
    # A rolling minimum is 1-Lipschitz in the maximum norm.
    radius = D * 3428 * 364
    limits = (2 * radius, 2 * radius, (p + q) * radius)
    seen = set()
    slack = [None] * 3
    with gzip.open(ROOT / "positions.csv.gz", "rt", encoding="ascii", newline="") as src:
        records = csv.reader(src)
        next(records)
        for line in records:
            u, v, w, *parameters = map(int, line)
            assert len(parameters) == 14 and all(0 <= a <= D for a in parameters)
            k = [0] + parameters
            def amount(y, h):
                fixed, terms = F[y, h]
                return fixed + sum(values[k[j]] for j, values in terms)
            signature = (u, v, w)
            assert signature not in seen
            seen.add(signature)
            for j, (l, r) in enumerate(RANGES):
                at = signature[j]
                assert l <= at < r
                for h in (at, at + 1):
                    a, b = amount(0, h), amount(1, h)
                    val = (b - a, a - b, q * a - p * b)[j]
                    if h > at:
                        val = -val
                    assert val > limits[j], (signature, j, h)
                    if slack[j] is None or val < slack[j]:
                        slack[j] = val
    print("Distinct strict triples:", len(seen))
    print("Smallest margins in the three integer scales:", *slack)
    print("Conservative rounding allowances:", *limits)
    print("Ranges:", [(min(c), max(c)) for c in zip(*seen)])
    box = set(product(range(121, 142), range(236, 253), range(379, 394)))
    assert len(seen) >= 33609 and len(box) == 5355 and box <= seen
    assert 2**15 < len(seen) and 64 * 117 * 61 < 2**19
    print("All 5,355 triples in [121,141] x [236,252] x [379,393] occur.")
    print("Fixed-length binary disclosure lower bound:", (len(seen) - 1).bit_length(), "bits")
    return seen


if __name__ == "__main__":
    main()


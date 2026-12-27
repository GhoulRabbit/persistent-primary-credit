"""Exact first-transition ties while the other two transitions are strict."""
from fractions import Fraction
from itertools import combinations
from collections import defaultdict, Counter
from math import gcd
import csv, gzip
from verify_joint import ROOT, F20, FIRST, SECOND, STOP, D, HORIZONS, day, load, check_inputs, functions

OCT = day("2022-10-06")
DEC = day("2020-12-14")
NOV = day("2020-11-10")
LAST = day("2020-11-22")
OMIT = {(7, OCT), (2, DEC)} | {(2, t) for t in range(NOV, LAST + 1)}
CAPS = (2599999997, 99999998, 7465632799)


def rates(h):
    return (158 - h, min(74, 181 - h), min(h - 39, 70, 192 - h))


def loans(A, B, control, district):
    # A transfer within one district has zero effect on every district total.
    active = defaultdict(dict)
    starts, events = set(), set()
    for x in load(F20 / "data" / "advances.csv"):
        i, l, r = int(x["unit"]), day(x["start"]), day(x["paid"])
        events.update((l, r))
        starts.add((i, l))
        if i not in {686, 1353, 1685, 2150, 2162, 1395, 2013}:
            continue
        for t in range(l, r):
            active[i, t][x["row"]] = int(x["principal_cents"])
    assert {OCT, OCT + 1, DEC, DEC + 1, NOV, NOV + 2, NOV + 6, NOV + 10, LAST + 1} <= events
    assert {district[i] for i in (686, 1353, 1685)} == {7}
    assert {district[i] for i in (2150, 2162, 1395, 2013)} == {2}

    def fixed(i, t):
        assert A[i][t] == B[i][t] or (district[i], t) not in control
        return A[i][t]

    def single(i, t, ref, lo, hi):
        assert (i, t) not in starts and 1 <= lo <= fixed(i, t) <= hi
        assert set(active[i, t - 1]) == set(active[i, t]) == {ref}
        assert fixed(i, t - 1) >= hi
        if ref in active[i, t + 1]:
            assert set(active[i, t + 1]) == {ref} and fixed(i, t + 1) <= lo

    single(686, OCT, "2022Q4-59", 1, 600000000)
    single(1685, OCT, "2022Q4-13", 1, 1999999999)
    single(1353, OCT, "2022Q3-113", 1, 2599999998)
    assert (A[686][OCT], A[1685][OCT], A[1353][OCT]) == (600000000, 1999999999, 1)
    assert sum(A[i][OCT] - 1 for i in (686, 1685)) == CAPS[0]
    single(2162, DEC, "2020Q3-1298", 1, 99999999)
    single(2150, DEC, "2020Q3-1482", 12973135992, 13073135990)
    assert (A[2162][DEC], A[2150][DEC]) == (99999999, 12973135992)
    assert A[2162][DEC] - 1 == CAPS[1]

    # The loan 2020Q3-1571 is forced to remain at face throughout.
    constant = "2020Q3-1571"
    for t in (NOV - 1, LAST + 1):
        assert sum(active[2013, t].values()) == fixed(2013, t)
        assert active[2013, t][constant] == 26400000000
    assert fixed(1395, NOV - 1) == 50000000000
    assert fixed(1395, LAST + 1) == 42534367201
    for t in range(NOV - 1, LAST + 2):
        assert set(active[1395, t]) == {"2020Q3-1237"}
    prev = 0
    for t in range(NOV, LAST + 1):
        assert (2013, t) not in starts and (1395, t) not in starts
        assert active[2013, t] == {constant: 26400000000, "2020Q4-312": 37740000000}
        gap = 50000000000 - fixed(1395, t)
        assert prev <= gap <= CAPS[2]
        donor = fixed(2013, t) - 26400000000
        assert donor > gap and donor <= fixed(2013, t - 1) - 26400000000
        if t not in events:
            assert gap == prev and donor == fixed(2013, t - 1) - 26400000000
        prev = gap
    assert prev == CAPS[2]
    # After shifting min(z,gap) cents the recipient holds
    # 50000000000 - max(gap-z,0). Both paths are nonincreasing.
    print("Checked integer transfer capacities:", *CAPS)


def effects(A, B, control, district):
    def test(i, a, b, change):
        # All windows ending in a reporting year that contain a changed
        # close also contain b. The value at b is the smallest changed value.
        assert a == b or b < FIRST
        l, u = sorted([A[i][b], A[i][b] + change])
        terms = Counter()
        for e in range(max(FIRST, b), min(STOP, b + 412)):
            other_lower = other_upper = 10**100
            for h in range(1, 413):
                s = e - h + 1
                if not a <= s <= b:
                    x = A[i][s]
                    y = B[i][s] if (district[i], s) in control else x
                    other_lower = min(other_lower, x, y)
                    other_upper = min(other_upper, max(x, y))
                if s > b or h not in HORIZONS:
                    continue
                if other_upper <= l:
                    continue
                assert other_lower >= u, (i, h, s, e, l, u, other_lower, other_upper)
                terms[h] += 1 if e >= SECOND else -1
        return terms

    a = test(1353, OCT, OCT, CAPS[0])
    b = test(2162, DEC, DEC, -CAPS[1])
    c = test(2013, NOV, LAST, -CAPS[2])
    for i, l, u, change in [(686, OCT, OCT, -599999999), (1685, OCT, OCT, -1999999998),
                             (2150, DEC, DEC, CAPS[1]), (1395, NOV, LAST, CAPS[2])]:
        assert not any(test(i, l, u, change).values())
    for h in HORIZONS:
        if 103 <= h <= 149:
            assert (a[h], -b[h], -c[h]) == rates(h)
        if h >= 221:
            assert a[h] == b[h] == c[h] == 0
    print("Checked linear responses and unchanged later comparisons.")


def check_lattice():
    for h in range(103, 150):
        m = rates(h)
        assert min(m) > 0 and max(m) <= 74
        assert any(gcd(i, j) == 1 for i, j in combinations(m, 2))
        total = sum(i * j for i, j in zip(m, CAPS))
        assert total <= 700000000000
        # If the target is 7 million or more away from either endpoint,
        # the proportional allocation is at least 999 cents from each wall.
        assert Fraction(7000000 * min(CAPS), total) > 998
        assert 3428 * 728 < 3000000
        assert sum(m) <= 222
    print("Checked coprime coefficients and sufficient room for integer repair.")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O.")
    A, B, control, district, (p, q) = check_inputs(OMIT)
    loans(A, B, control, district)
    effects(A, B, control, district)
    check_lattice()
    F = functions(A, B, control, district)
    seen = set()
    with gzip.open(ROOT / "ties.csv.gz", "rt", encoding="ascii", newline="") as src:
        reader = csv.reader(src)
        next(reader)
        for row in reader:
            h, b, c, *parameters = map(int, row)
            assert len(parameters) == 14 and all(0 <= v <= D for v in parameters)
            assert 103 <= h <= 149 and 221 <= b < 285 and 378 <= c < 412
            assert (h, b, c) not in seen
            seen.add((h, b, c))
            k = [0] + parameters

            def amount(y, t):
                a, terms = F[y, t]
                return a + sum(values[k[j]] for j, values in terms)

            target = amount(0, h) - amount(1, h)
            cap = sum(a * v for a, v in zip(rates(h), CAPS))
            assert D * 10000000 < target < D * (cap - 10000000)
            for u, v, factor in [(b, 1, 1), (c, p, q)]:
                margin = D * 3428 * 364 * (v + factor)
                assert factor * amount(0, u) - v * amount(1, u) > margin
                assert v * amount(1, u + 1) - factor * amount(0, u + 1) > margin
    assert len(seen) == 32419
    print("Distinct profiles with one exact amount tie:", len(seen))
    print("Together with the 33,609 strict profiles:", len(seen) + 33609)
    assert 2**16 < len(seen) + 33609


if __name__ == "__main__":
    main()


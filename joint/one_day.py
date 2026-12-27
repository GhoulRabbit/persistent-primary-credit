"""Exact sign profiles when two balances on a single date are unrevealed."""
from collections import Counter
from fractions import Fraction
import csv, gzip, io, json, sys
from verify_joint import ROOT, F20, FIRST, SECOND, STOP, day, load, unpack, check_inputs


def verify_cells(B, district):
    t = day("2020-06-30")
    assert district[2013] == district[1878] == 2
    with gzip.open(F20 / "certs" / "matching.json.gz", "rt", encoding="ascii") as f:
        out = unpack(json.load(f)["joint"][1])
    loans = load(F20 / "data" / "advances.csv")
    events = {day(x[field]) for x in loans for field in ("start", "paid")}
    assert {t, t + 1} <= events
    assert not any(int(x["unit"]) in (2013, 1878) and day(x["start"]) == t for x in loans)
    bounds = []
    for ref, uid in [("2020Q2-142", 2013), ("2020Q2-1674", 1878)]:
        x, = [x for x in loans if x["row"] == ref]
        assert int(x["unit"]) == uid and x["credit"] == "P"
        l, r = day(x["start"]), day(x["paid"])
        assert l < t < r <= day(x["scheduled"])
        path = {}
        p = int(x["principal_cents"])
        for s in range(l, r):
            p = out.get((ref, s), p)
            path[s] = p
        bounds.append((path.get(t + 1, 1), path[t], path[t - 1]))
    (lo, a, hi), (ll, b, hh) = bounds
    assert a == 4379032000 and b == 27000000000 and hi == 25000000000
    assert hh == b and ll == 23533096000 and lo == 1
    bottom = max(lo - a, b - hh)
    top = min(hi - a, b - ll)
    assert bottom == 0 and top == 3466904000
    assert max(B[1878]) < FIRST
    left, right = day("2020-04-06"), day("2021-06-22")
    assert t - left == 85 and FIRST - t == 184 and right - FIRST == 173
    x = B[2013]
    assert x[t] == a
    assert min(x[s] for s in range(left, right + 1) if s != t) >= a + top
    assert x[left - 1] <= a and x[right + 1] <= a
    print("Unreported cells: 2020Q2-142 and 2020Q2-1674 on 30 June 2020.")
    print("Exact number of integer histories:", top + 1)
    return top


def brute(B):
    # Sum each trailing minimum directly instead of using a stack.
    x, y = [0] * 1004, [0] * 1004
    for bank in B.values():
        for t, balance in bank.items():
            if not FIRST <= t < STOP:
                continue
            dest = x if t < SECOND else y
            h = 1
            while balance:
                assert h <= 1003
                dest[h] += balance
                balance = min(balance, bank[t - h])
                h += 1
    return x, y


def main():
    if not __debug__:
        raise RuntimeError("Run without -O.")
    A, B, controls, district, annual = check_inputs()
    top = verify_cells(B, district)
    x, y = brute(B)
    p, q = annual
    assert (x[1], y[1]) == (p, q)
    slope = [max(0, min(h - 184, 86, 444 - h)) for h in range(1004)]
    check = Counter(e - l + 1 for e in range(184, 358) for l in range(-85, 1))
    assert all(slope[h] == check[h] for h in range(1004))
    assert sum(slope) == 86 * 174
    cuts = {0, top + 1}
    ties = []
    for name, m, n, lower, upper in [
        ("amount", 1, 1, 224, 255),
        ("share", p, q, 380, 406),
    ]:
        change = []
        for h in range(1, 1004):
            constant = m * y[h] - n * x[h]
            coeff = n * slope[h]
            if not coeff or not 0 <= constant <= coeff * top:
                continue
            assert 0 < constant < coeff * top
            change.append(h)
            k, r = divmod(constant, coeff)
            cuts.add(k + 1)
            if r == 0:
                cuts.add(k)
                ties.append((name, h, k))
        assert change == list(range(lower, upper + 1))
        print(name, "horizons with a sign reversal:", lower, "through", upper)
    assert ties == [("amount", 244, 1851617130)]
    print("Only exact interior tie:", ties[0])

    def signature(k):
        delta = [y[h] - x[h] - k * slope[h] for h in range(1004)]
        shares = [p * y[h] - q * (x[h] + k * slope[h]) for h in range(1004)]
        assert shares[1] == 0 and all(shares[2:])
        zeros = [h for h in range(1, 1004) if delta[h] == 0]
        assert zeros == ([244] if k == 1851617130 else [])
        j = max(h for h in range(1, 200) if delta[h] > 0)
        l = max(h for h in range(200, 1004) if delta[h] < 0)
        s = max(h for h in range(2, 1004) if shares[h] < 0)
        assert j == 149
        assert all(v > 0 for v in delta[1:j + 1]) and all(v < 0 for v in delta[j + 1:l + 1])
        assert all(v > 0 for v in delta[l + 1 + len(zeros):])
        assert all(v < 0 for v in shares[2:s + 1]) and all(v > 0 for v in shares[s + 1:])
        return j, l, s, zeros[0] if zeros else ""

    cuts = sorted(cuts)
    sigs = set()
    output = io.StringIO(newline="")
    w = csv.writer(output, lineterminator="\n")
    w.writerow(["shift_low_cents", "shift_high_cents", "last_first_rise",
                "last_amount_fall", "last_share_fall", "amount_tie"])
    for l, r in zip(cuts[:-1], cuts[1:]):
        v = signature(l)
        assert v == signature(r - 1) and v not in sigs
        sigs.add(v)
        w.writerow([l, r - 1, *v])
    assert len(sigs) == 61 and sum(1 for v in sigs if not v[-1]) == 60
    assert signature(0) == (149, 223, 379, "")
    assert signature(top) == (149, 255, 406, "")
    spread = Fraction(top * sum(slope), p)
    assert Fraction(19058, 10000) < spread < Fraction(19059, 10000)
    print("Exact number of sign profiles: 60 strict and one with a tie.")
    print("Difference in mean-age declines:", spread, "days.")
    data = output.getvalue().encode("ascii")
    if len(sys.argv) == 3:
        with open(sys.argv[2], "xb") as f:
            f.write(data)
    else:
        assert (ROOT / "one_day.csv").read_bytes() == data
        print("All 61 intervals agree byte for byte with one_day.csv.")


if __name__ == "__main__":
    main()


"""Reconstruct all same-total witnesses with integer arithmetic.

The full audit expands each set of paths into individual loans and
independently computes rolling minima from the resulting account balances.
"""

from collections import Counter, deque
import gzip
import json
from ledger import ROOT, rows, day, ds, events, write, read
from paths import IDLE, Y1, Y2, Y3, Data, Projection
from pairs import residuals, check, score, interpolate, move, make_groups
from history import verify, history


def district_map():
    L = read("districts.csv")
    assert len(L) == len(rows)
    mapping = {}
    for loan, (ref, district) in zip(rows, L):
        district = int(district)
        assert loan.ref == ref and 1 <= district <= 12
        if loan.kind == "P":
            assert mapping.setdefault(loan.unit, district) == district
    return mapping


DISTRICT = district_map()


def read_proof(name):
    with gzip.open(ROOT / "certs" / (name + ".json.gz"), "rt", encoding="ascii") as f:
        return json.load(f)


def decode(L):
    out = {(ref, day(s)): amount for ref, s, amount in L}
    assert len(out) == len(L)
    return out


def direct(by, h):
    """Subtract the two years without using groups or the horizon table."""
    ans = 0
    for bank in by.values():
        q = deque()
        previous = 0
        length = 0
        for t in sorted(bank):
            if t >= Y3:
                break
            if t != previous + 1:
                q.clear()
                length = 0
            previous = t
            length += 1
            while q and q[-1][0] >= bank[t]:
                q.pop()
            q.append((bank[t], t))
            if q[0][1] <= t - h:
                q.popleft()
            if t >= Y1 and length >= h:
                ans += q[0][0] * (1 if t >= Y2 else -1)
    return ans


def difference(A, B):
    """Compare every loan close, including the day following a payment."""
    changed = {r for r, t in set(A) | set(B) if A.get((r, t)) != B.get((r, t))}
    result = []
    for x in rows:
        if x.ref not in changed:
            continue
        a = b = x.draw
        for t in range(x.start, x.end):
            a = A.get((x.ref, t), a)
            b = B.get((x.ref, t), b)
            if a != b:
                assert x.kind == "P"
                result.append((x.ref, x.unit, t, b - a))
    assert len(result) == 2
    (i, a, s, v), (j, b, t, w) = result
    assert s == t and a != b and v == -w
    return i, j, ds(t), abs(v)


def expand(out, blocked, h, excluded=(), regional=False):
    assert all(t in events or t not in blocked for r, t in out)
    by, T, slack = verify(out, blocked)
    if blocked:
        assert all(t in events or t in excluded for r, t in out)
    if regional:
        T = Counter()
        for unit, account in by.items():
            district = DISTRICT[unit]
            for t, value in account.items():
                T[district, t] += value
    return T, direct(by, h)


def triples(data, dest, full=False):
    payload = read_proof("regional")
    cases = {int(h): L for h, L in payload["cases"].items()}
    event = set(range(98, 161)) | set(range(223, 339))
    wide = set(range(89, 166)) | set(range(223, 339))
    assert cases.keys() == wide
    projections = {
        b: Projection(data, blocked=IDLE if b else (), freeze=True) for b in (False, True)
    }
    base = {}
    table = [
        (
            "h",
            "calendar",
            "date",
            "unit_1",
            "unit_2",
            "delta_cent_days",
            "delta_after_one_cent",
            "tie",
        )
    ]
    for h in sorted(cases):
        narrow = h in event
        P = projections[narrow]
        a, b, step, tie = cases[h]
        for name in (a, b):
            if (name, narrow) not in base:
                out = decode(payload["base"][name])
                by, T, slack = verify(out, P.blocked)
                if narrow:
                    assert all(t in events for r, t in out)
                v = residuals(P, by)
                check(P, v)
                assert history(P, v) == out
                base[name, narrow] = v
        k, j, l, v, slope = step
        assert tie[0] == k and 0 <= k <= 2**45
        for c, e in ((j, l), tie[1:3]):
            assert DISTRICT[P.slot[c][0]] == DISTRICT[P.slot[e][0]]
        x = interpolate(base[a, narrow], base[b, narrow], k, 2**45)
        choices = [move(P, x, j, l, v), move(P, x, j, l, v + 1), move(P, x, *tie[1:4])]
        groups = make_groups(P, h)
        values = []
        for i, u in enumerate(choices):
            check(P, u)
            val = score(groups, u)
            values.append(val)
            if full:
                y = history(P, u)
                totals, actual = expand(y, P.blocked, h, regional=True)
                assert actual == val
                if i == 0:
                    start, target = y, totals
                else:
                    assert target == totals
                    if i == 1:
                        assert difference(start, y)[-1] == 1
        a0, a1, a2 = values
        assert a0 * a1 < 0 and a1 - a0 == slope and a2 == 0 and abs(slope) <= h
        table.append(
            (
                h,
                "event" if narrow else "weekday",
                ds(P.slot[j][1]),
                P.slot[j][0],
                P.slot[l][0],
                a0,
                a1,
                a2,
            )
        )
        if full and (len(table) - 1) % 10 == 0:
            print("Verified", len(table) - 1, "of", len(cases), "triples", flush=True)
    write(dest, "triples.csv", table)
    print(
        "All",
        len(cases),
        "one-cent reversals and ties checked.",
        "Full replay." if full else "Projected replay.",
    )


if __name__ == "__main__":
    import sys
    from pathlib import Path

    if not __debug__:
        raise RuntimeError("Run without -O so checks are active.")
    triples(Data(), Path(sys.argv[1]), full="--full" in sys.argv)

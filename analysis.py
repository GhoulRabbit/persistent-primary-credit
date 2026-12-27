"""All computations in cents. No numerical optimizer is used here."""

import itertools
from collections import Counter, defaultdict, deque
from datetime import date

from ledger import Loan, M, cal, day, events, raw, read, rows, spells, weeks


def certify():
    assert len(rows) == 41626 and len({x.ref for x in rows}) == len(rows)
    assert len({x.unit for x in rows}) == 3428
    assert len(raw) == 236 and len(weeks) == 198
    assert all(date.fromordinal(t).weekday() == 2 for t in raw)
    assert all(date.fromordinal(t).weekday() < 5 for t in events)
    assert all(x.start < x.end and x.draw > 0 for x in rows)
    assert max(x.end - x.start for x in rows if x.kind == "P" and x.end <= x.due) == 92
    assert len([x for x in rows if x.end > x.due and x.kind == "P"]) == 3
    assert all(
        not (
            x.kind == "P"
            and x.end - x.start > 92
            and any(s in cal for s in range(x.start, x.end))
        )
        for x in rows
    )
    changes = {}
    for ref, d, p in read("witness.csv"):
        t = day(d)
        assert (
            date.fromordinal(t).weekday() < 5
            and t in events
            and (ref, t) not in changes
        )
        changes[ref, t] = int(p)
    count = len(changes)
    S = Counter()
    Z = Counter()
    G = Counter()
    for x in rows:
        p = x.draw
        for t in range(x.start, x.end):
            if (x.ref, t) in changes:
                nxt = changes.pop((x.ref, t))
                assert t > x.start and 0 < nxt < p
                p = nxt
            S[x.unit, t] += p
            if x.kind == "P":
                Z[t] += p
                G[x.unit, t] += p
    assert not changes
    assert all(S[x.unit, x.start] == x.total for x in rows)
    for w, (level, mean) in weeks.items():
        assert abs(Z[w] - level) * 2 < M
        assert abs(sum(Z[s] for s in range(w - 6, w + 1)) - 7 * mean) * 2 < 7 * M
    print(
        "Checked",
        len(rows),
        "draw rows and",
        len(weeks),
        "weeks,",
        count,
        "witness changes.",
    )
    return G


def bounds(L, cent=1):
    """Draw-only envelopes (Theorem 2.1). B permits reductions on every date.
    Calling weekend(B) implements the weekday calendar for the lower path.
    F is the face-value comparator. All maps have consecutive, sorted keys.
    """
    occ = Counter()
    # Upper residual principal by last payoff date. K stores protected cents.
    U = {}
    B = {}
    F = Counter()
    K = Counter()
    P = {}
    prev = L[0].start - 1
    for t, Z in itertools.groupby(L, key=lambda x: x.start):
        Z = list(Z)
        assert len({x.total for x in Z}) == 1
        T = Z[0].total
        for s in range(prev + 1, t + 1):
            K.pop(s, None)
            P.pop(s, None)
            if s < t:
                U[s] = sum(P.values()) + sum(K.values())
        old = T - sum(x.draw for x in Z) - sum(K.values())
        assert 0 <= old <= sum(P.values())
        for s in range(prev + 1, t):
            B[s] = old + occ[s]
        for e in sorted(P, reverse=True):
            P[e] = min(P[e], old)
            old -= P[e]
        for x in Z:
            assert x.draw >= cent
            K[x.end] += cent
            P[x.end] = P.get(x.end, 0) + x.draw - cent
            for s in range(x.start, x.end):
                F[s] += x.draw
                occ[s] += cent
        U[t] = B[t] = T
        prev = t
    for s in range(prev + 1, max(K)):
        K.pop(s, None)
        P.pop(s, None)
        B[s] = sum(K.values())
        U[s] = sum(P.values()) + B[s]
    assert all(0 <= B[s] <= U[s] <= F[s] for s in F)
    return B, U, dict(F)


def tightening(z, U, L, blocks, floors, look=92):
    """Intersect the starting bounds with the cuts of Proposition 3.1."""
    # A future balance can include all surviving new draws made after t.
    # Apply the positive-part test to each reporting block separately.
    q = L.copy()
    dates = sorted(U)
    if len(dates) < 31:
        return q
    following = defaultdict(list)
    for x in z:
        following[x.start].append(x)
    for t in dates:
        if L[t] == U[t]:
            continue
        new = 0
        exiting = Counter()
        values = defaultdict(list)
        for s in range(t, min(dates[-1], t + look) + 1):
            new -= exiting[s]
            if s > t:
                for x in following[s]:
                    new += x.draw
                    exiting[x.end] += x.draw
            if s in cal:
                w = cal[s]
                val = U[s] - new - floors[s]
                if val > q[t]:
                    values[w, 7].append(val)
                    values[w, 1 if s == w else 6].append(val)
        for k, v in values.items():
            cost = blocks[k]
            gap = -cost
            for j, h in enumerate(sorted(v, reverse=True), 1):
                gap += h
                q[t] = max(q[t], -(-gap // j))
    return q


def rolling(x, h):
    # h is the inclusive number of consecutive calendar closes.
    q = deque()
    for t, v in x.items():
        while q and q[-1][1] >= v:
            q.pop()
        q.append((t, v))
        if q[0][0] <= t - h:
            q.popleft()
        if t - h + 1 in x:
            yield t, q[0][1]


def intervals():
    # Full 52-week release years. 2024 starts after a full clean lookback.
    return {
        yr: [
            t
            for t in weeks
            if date.fromordinal(t).year == yr and (yr != 2024 or t >= day("2024-03-13"))
        ]
        for yr in (2021, 2022, 2024)
    }


def panels(cent, precision, witness):
    """Build mixed-spell relaxations and propagate forced aggregate shortfalls.
    Yield the starting, strengthened, feasible, upper and face-value paths.
    The feasible schedule is used only to check the inequalities.
    """
    Z = []
    cap = Counter()
    face = Counter()
    count = Counter()
    for y in spells(rows):
        B, U, F = bounds(y, cent)
        if not any(x.kind == "P" for x in y):
            continue
        mixed = any(x.kind != "P" for x in y)
        late = any(x.end > x.due and x.kind == "P" for x in y)
        if late:
            count["late"] += 1
            continue
        if mixed:
            count["mixed"] += 1
            F = Counter()
            for x in y:
                if x.kind == "P":
                    for s in range(x.start, x.end):
                        F[s] += x.draw
            F = {s: F[s] for s in range(y[0].start, max(z.end for z in y))}
            U = F.copy()
            B = {a: 0 for a in U}
        else:
            count["pure"] += 1
        cap.update(U)
        face.update(F)
        Z.append((y, mixed, B, U, F))
    drops = Counter()
    for y, mixed, B, U, F in Z:
        fresh = Counter()
        for x in y:
            if x.kind == "P":
                fresh[x.start] += x.draw
        for t in U:
            drops[t + 1] += min(
                U[t] - B[t], max(0, U[t] + fresh[t + 1] - U.get(t + 1, 0))
            )
    floors = Counter()
    for t in sorted(cal):
        floors[t] = max(0, floors[t - 1] - drops[t])
        if t in weeks:
            floors[t] = max(floors[t], cap[t] - weeks[t][0] - precision)
    blocks = {}
    for w, (lev, avg) in weeks.items():
        total = sum(cap[s] for s in range(w - 6, w + 1))
        blocks[w, 7] = (
            total - 7 * (avg - precision) - sum(floors[s] for s in range(w - 6, w + 1))
        )
        blocks[w, 1] = cap[w] - (lev - precision) - floors[w]
        blocks[w, 6] = (
            total
            - cap[w]
            - 7 * (avg - precision)
            + lev
            + precision
            - sum(floors[s] for s in range(w - 6, w))
        )
    assert min(blocks.values()) >= 0
    for y, mixed, B, U, F in Z:
        K = {t: witness[y[0].unit, t] for t in U}
        if not mixed:
            q = tightening(y, U, B, blocks, floors)
        else:
            q = B
        assert all(B[t] <= q[t] <= K[t] <= U[t] for t in U)
        yield y, mixed, [B, q, K, U, F]
    if cent == 1 and precision == M // 2:
        print("Spell counts:", dict(count))


def miniature():
    """Exhaustive five-close test of both path extrema, including tied exits."""
    from itertools import combinations_with_replacement as cmb
    from itertools import product
    from small import test_projection

    count = 0
    signatures = 0
    for starts in ((0, 0, 2), (0, 1, 2), (0, 1, 3), (0, 2, 4)):
        for ends in product(*(range(d + 1, 6) for d in starts)):
            if any(a > max(ends[:j]) for j, a in enumerate(starts) if j):
                continue
            p = (3, 2, 3)
            paths = [
                [
                    (0,) * d + (v,) + tail[::-1] + (0,) * (5 - e)
                    for tail in cmb(range(1, v + 1), e - d - 1)
                ]
                for d, e, v in zip(starts, ends, p)
            ]
            groups = defaultdict(set)
            for stream in product(*paths):
                count += 1
                b = tuple(map(sum, zip(*stream)))
                groups[tuple(b[t] for t in starts)].add(b)
            for totals, ledgers in groups.items():
                signatures += 1
                loans = [
                    Loan(j, 0, d, e, e, "P", 0, v, c)
                    for j, (d, e, v, c) in enumerate(zip(starts, ends, p, totals))
                ]
                low, up, _ = bounds(loans)
                test_projection(loans, low, up, ledgers)
                for path, op in ((low, min), (up, max)):
                    b = tuple(path.get(s, 0) for s in range(5))
                    assert b in ledgers and b == tuple(map(op, zip(*ledgers)))
    print("Five-close test:", count, "histories and", signatures, "disclosure classes.")

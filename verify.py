"""Integer verification of the persistence map. No optimization package required."""

import argparse
from collections import Counter, defaultdict
from datetime import date
from itertools import combinations
from pathlib import Path

from ledger import M, day, ds, events, rows, weeks, write
from paths import Data, Projection, IDLE, START, LAST, Y1, Y2, Y3
from prices import restrict
from sharper import strengthen
from aug import bound
from cuts import metadata
from section import section
from audit import read_proof, difference, expand, decode, triples
from replicate import report
from shape import check_shape
from age import check_ages, check_ties, envelopes, LAST_AGE
from means import check_means
from district import check_district

PERIODS = set(range(1, LAST_AGE + 1))
UP = set(range(1, 89)) | set(range(339, LAST_AGE + 1))
DOWN = set(range(166, 223))
VARIABLE = set(range(89, 98)) | set(range(161, 166))
ALWAYS_FREE = set(range(98, 161)) | set(range(223, 339))


def calendar_check():
    """Reproduce the weekday dates with no activity from holiday rules."""

    def weekday(y, m, day_of_week, index):
        return [
            date(y, m, d)
            for d in range(1, 32)
            if (m != 2 or d <= 28) and date(y, m, d).weekday() == day_of_week
        ][index]

    closed = set()
    for y in range(2019, 2024):
        for m, d in [(1, 1), (7, 4), (11, 11), (12, 25)] + ([(6, 19)] if y >= 2021 else []):
            t = date(y, m, d)
            if t.weekday() != 5:
                closed.add(t.toordinal() + int(t.weekday() == 6))
        for m, j in [(1, 2), (2, 2), (5, -1), (9, 0), (10, 1), (11, 3)]:
            if m in (9, 11):
                t = [
                    date(y, m, r)
                    for r in range(1, 31)
                    if date(y, m, r).weekday() == (3 if m == 11 else 0)
                ][j]
            else:
                t = weekday(y, m, 0, j)
            closed.add(t.toordinal())
    assert {d for d in closed if START <= d <= LAST} == IDLE
    assert len(IDLE) == 41
    assert min(x.start for x in rows) >= START
    assert Y2 - Y1 == Y3 - Y2 == 364
    assert all(t in weeks for t in range(Y1 + 6, Y3, 7))
    assert all(x.end < Y1 or x.start >= Y3 or x.end <= x.due for x in rows if x.kind == "P")


def limits_from_envelopes(P):
    a, b, A, B = envelopes(P)
    return {h: (b[h] - A[h], B[h] - a[h]) for h in PERIODS}


def prove(P, item):
    h, d = item["h"], item["d"]
    assert type(h) is int and 81 <= h <= 340 and d in (-1, 1)
    assert frozenset(map(day, item["blocked"])) == P.blocked
    root = bound(P, h, d, mix=item["mixed"])
    strengthen(root)
    metadata(root)
    leaves = 0

    def visit(node, Q, path):
        nonlocal leaves
        if len(node) == 4:
            j, c, left, right = node
            assert type(j) is type(c) is int
            key = (j, c)
            # Both branches include equality. Together they exhaust the parent.
            return min(
                visit(left, restrict(Q, j, c, True), path + [(key, True)]),
                visit(right, restrict(Q, j, c, False), path + [(key, False)]),
            )
        claimed, prices = node
        assert type(claimed) is int and len(dict(prices)) == len(prices)
        v = section(root, Q, path).exact(dict(prices))
        assert v == claimed
        leaves += 1
        return v

    return visit(item["tree"], P, []), leaves


def bound_cases(data, dest):
    certificate = read_proof("proofs")
    broad = Projection(data)
    limits = limits_from_envelopes(broad)
    closed = defaultdict(list)
    summary = [("proof", "h", "direction", "blocked", "leaves", "signed_lower_cent_days")]
    amounts = {}
    for name, item in sorted(certificate.items()):
        h, d = item["h"], item["d"]
        S = frozenset(map(day, item["blocked"]))
        P = Projection(data, blocked=S) if S else broad
        value, n = prove(P, item)
        summary.append((name, h, d, " ".join(sorted(map(ds, S))), n, value))
        if name.startswith(("open93_", "bound93_")):
            assert h == 93 and S in (frozenset(), IDLE)
            amounts[bool(S), d] = value
            continue
        assert value > 0
        if S:
            assert h in VARIABLE and d == (1 if h < 100 else -1)
            closed[h].append(S)
        else:
            assert (h in UP and d == 1) or (h in DOWN and d == -1)
            a, b = limits[h]
            limits[h] = (max(a, value), b) if d > 0 else (a, min(b, -value))
    assert all(limits[h][0] > 0 for h in UP)
    assert all(limits[h][1] < 0 for h in DOWN)
    assert len(amounts) == 4
    write(dest, "price_checks.csv", summary)
    print(len(certificate), "certificates,", sum(t[4] for t in summary[1:]), "leaves.")
    return limits, closed, amounts


def change(L, basis):
    result = dict(basis)
    for (r, t), amount in decode(L).items():
        if amount is None:
            del result[r, t]
        else:
            result[r, t] = amount
    return result


def calendar_cases(dest):
    opened = defaultdict(list)
    summary = [
        (
            "h",
            "extra_dates",
            "delta_cent_days",
            "unit_loan_1",
            "unit_loan_2",
            "change_date",
            "before_cent_days",
            "after_cent_days",
            "tie",
        )
    ]
    for case in read_proof("districtcalendar").values():
        h, d = case["h"], case["d"]
        assert h in VARIABLE and d == (1 if h < 100 else -1)
        S = frozenset(map(day, case["allow"]))
        assert S <= IDLE
        first = decode(case["first"])
        second, tie = change(case["second"], first), change(case["tie"], first)
        totals, values = [], []
        for schedule in (decode(case["witness"]), first, second, tie):
            T, v = expand(schedule, IDLE - S, h, S, regional=True)
            totals.append(T)
            values.append(v)
        assert values[0] * d < 0 and values[1] * values[2] < 0 and values[3] == 0
        assert abs(values[1] - values[2]) <= h
        assert totals[1] == totals[2] == totals[3]
        r, s, date1, amount = difference(first, second)
        assert amount == 1
        opened[h].append(S)
        summary.append((h, " ".join(sorted(map(ds, S))), values[0], r, s, date1, *values[1:]))
    write(dest, "calendar_witnesses.csv", [summary[0]] + sorted(summary[1:]))
    print(len(summary) - 1, "minimal calendars replayed from loan rows.")
    return opened


def formula(cases):
    return " | ".join(" ".join(sorted(map(ds, K))) for K in sorted(cases, key=sorted))


def cover(dest, limits, opened, closed):
    """Verify dual antichains without enumerating 2**41 full calendars."""
    assert PERIODS == UP | DOWN | VARIABLE | ALWAYS_FREE
    assert set(opened) == set(closed) == VARIABLE
    table = [
        (
            "h",
            "event",
            "weekday",
            "sufficient_open_sets",
            "sufficient_closed_sets",
            "ambiguous_calendars",
            "weekday_lower_cent_days",
            "weekday_upper_cent_days",
        )
    ]
    relevant = set()
    for h in sorted(PERIODS):
        count = 0
        narrow = broad = "+" if h in UP else "-"
        if h in ALWAYS_FREE:
            narrow = broad = "all"
            count = 2 ** len(IDLE)
        if h in VARIABLE:
            narrow = "+" if h < 100 else "-"
            broad = "all"
            X, Z = opened[h], closed[h]
            for family in (X, Z):
                assert all(family) and len(set(family)) == len(family)
                assert not any(u < v for u in family for v in family)
            core = set().union(*X, *Z)
            relevant.update(core)
            for k in range(len(core) + 1):
                for t in combinations(sorted(core), k):
                    S = set(t)
                    free = any(B <= S for B in X)
                    forced = any(not B & S for B in Z)
                    assert free != forced
                    count += int(free) * 2 ** (len(IDLE) - len(core))
        table.append(
            (h, narrow, broad, formula(opened[h]), formula(closed[h]), count, *limits[h])
        )
    assert (
        len(relevant) == 11 and len(set().union(*[x for V in opened.values() for x in V])) == 11
    )
    write(dest, "signs.csv", table)
    patterns = Counter()
    for n in range(len(relevant) + 1):
        for free in combinations(sorted(relevant), n):
            flexible = {h for h in VARIABLE if any(x <= set(free) for x in opened[h])}
            band = flexible | set(range(98, 161))
            a, b = min(band), max(band)
            assert band == set(range(a, b + 1))
            patterns[a, b] += 2 ** (len(IDLE) - len(relevant))
    assert len(patterns) == 50 and sum(patterns.values()) == 2**41
    assert {a for a, b in patterns} == set(range(89, 99))
    assert {b for a, b in patterns} == {160, 161, 162, 164, 165}
    write(
        dest,
        "maps.csv",
        [("first", "last", "calendar_count")]
        + [(a, b, n) for (a, b), n in sorted(patterns.items())],
    )
    print(
        "Verified", LAST_AGE, "horizons and the zero tail for all", 2 ** len(IDLE), "calendars."
    )
    print("Effective dates:", " ".join(sorted(map(ds, relevant))))


def examples(dest, amounts):
    examples = read_proof("examples")
    pairs = [
        (
            "h",
            "loan_1",
            "loan_2",
            "date",
            "transfer_cents",
            "first_cent_days",
            "second_cent_days",
        )
    ]
    for h in (93, 98, 160, 223, 338):
        A, B = map(decode, examples["twin" + str(h)])
        ban = () if h == 93 else IDLE
        T, a = expand(A, ban, h, regional=h == 338)
        U, b = expand(B, ban, h, regional=h == 338)
        assert T == U and a * b < 0
        pairs.append((h, *difference(A, B), a, b))
    write(dest, "same_totals.csv", pairs)
    exact = [("calendar", "lower", "low_witness", "high_witness", "upper")]
    for name, ban in [("event", IDLE), ("open", frozenset())]:
        a, b = [expand(decode(examples[name + str(d)]), ban, 93)[1] for d in (1, -1)]
        l, u = amounts[bool(ban), 1], -amounts[bool(ban), -1]
        assert l <= a < b <= u
        exact.append((name, l, a, b, u))
        total_growth_low = (
            7
            * (
                sum(weeks[t][1] for t in range(Y2 + 6, Y3, 7))
                - sum(weeks[t][1] for t in range(Y1 + 6, Y2, 7))
            )
            - 364 * M
        )
        assert total_growth_low == 867587 * M
        if ban:
            assert l * 100000 > 447 * (total_growth_low + 728 * M)
            assert u * 100000 < total_growth_low * 4245
            assert 23144 * M * 10 > 7 * (u - l)
        else:
            assert l * 10000 > -74 * total_growth_low
            assert u * 10000 < 475 * total_growth_low
    write(dest, "bounds93.csv", exact)


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so checks are active.")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dest", type=Path)
    cli.add_argument(
        "--full", action="store_true", help="replay all 759 additional loan histories"
    )
    args = cli.parse_args()
    dest = args.dest
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise SystemExit("Choose an empty or new directory.")
    calendar_check()
    report(dest)
    data = Data()
    limits, closed, amounts = bound_cases(data, dest)
    check_shape(data, dest)
    check_ages(data, dest)
    check_means(data, dest)
    check_district(dest)
    examples(dest, amounts)
    opened = calendar_cases(dest)
    triples(data, dest, args.full)
    cover(dest, limits, opened, closed)
    check_ties(data, dest, args.full)


if __name__ == "__main__":
    main()

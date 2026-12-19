"""Run from any directory with python replicate.py OUTPUT."""

import sys
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction as F
from pathlib import Path

from analysis import certify, intervals, miniature, panels, rolling
from ledger import M, cal, ds, weeks, write


def weekend(x):
    s = x.copy()
    for t in s:
        if date.fromordinal(t).weekday() >= 5:
            assert t - 1 in s
            s[t] = max(s[t - 1], s[t])
    return s


def report(out):
    if not __debug__:
        raise SystemExit("Enable assertions.")
    miniature()
    witness = certify()
    cuts = intervals()
    periods = {s: y for y, ws in cuts.items() for w in ws for s in range(w - 6, w + 1)}
    H = [1, 31, 90, 93, 121, 151, 180, 181, 182, 183, 184, 185, 186, 211, 241, 271, 366]
    target = defaultdict(Counter)
    aggregate = defaultdict(Counter)
    face_gaps = Counter()
    Hmain = [1, 31, 93, 181, 183, 366]
    for cent, slack, rounding in [
        (1, M // 2, "base"),
        (1, M, "wide"),
        (0, M // 2, "zero"),
    ]:
        for z, mixed, series in panels(cent, slack, witness):
            B, q, c, U, d = series
            if min(U) > max(periods) or max(U) < min(periods) - max(H):
                continue
            if rounding == "base":
                paths = {
                    "upper": U,
                    "lower": weekend(q),
                    "anchors": weekend(B),
                    "daily": q,
                    "witness": c,
                    "face": d,
                }
                if mixed:
                    paths["mixed"] = U
            else:
                paths = {rounding: weekend(q), rounding + "_upper": U}
            if rounding == "base" and not mixed:
                for t in {r.start for r in z}:
                    if t in periods and d[t] > U[t]:
                        face_gaps[periods[t]] += 1
            for name, b in paths.items():
                if name in ("lower", "daily", "upper", "witness", "wide"):
                    aggregate[name].update(b)
                for h in H if name in ["upper", "lower"] else Hmain:
                    if len(b) < h:
                        continue
                    for t, v in rolling(b, h):
                        if t not in periods or not v:
                            continue
                        year = periods[t]
                        if year == 2024 and h > 93:
                            continue
                        assert t in cal and (h == 366 or t - h + 1 in cal)
                        target[year, h, name][z[0].unit] += v
    totals = {k: sum(v.values()) for k, v in target.items()}
    sums = [
        [
            "year",
            "closes",
            "weeks",
            "official",
            "anchor_low",
            "all_days_low",
            "lower",
            "witness",
            "upper",
            "face",
            "mixed_upper",
            "wide_low",
            "wide_high",
            "zero_low",
            "zero_high",
        ]
    ]
    exclusions = [
        [
            "year",
            "closes",
            "unit",
            "alone_lower",
            "alone_upper",
            "witness",
            "unit_stock_lower",
            "unit_stock_upper",
        ]
    ]
    deletion = [["test", "unit", "min_gap_pp_numerator", "min_gap_pp_denominator"]]
    panel = [["year", "start", "end", "weeks", "official", "denom_low", "denom_high"]]

    def get(y, h, n):
        return totals.get((y, h, n), 0)

    den = {}
    for y, ws in cuts.items():
        mean = sum(7 * weeks[t][1] for t in ws)
        err = 7 * len(ws) * M // 2
        den[y] = mean - err, mean + err
        panel.append((y, ds(min(ws) - 6), ds(max(ws)), len(ws), mean, *den[y]))
        for h in H:
            if y == 2024 and h > 93:
                continue
            names = [
                "anchors",
                "daily",
                "lower",
                "witness",
                "upper",
                "face",
                "mixed",
                "wide",
                "wide_upper",
                "zero",
                "zero_upper",
            ]
            line = [
                get(y, h, name) if h in Hmain or name in ("lower", "upper") else ""
                for name in names
            ]
            sums.append([y, h, len(ws), mean, *line])
            if h in Hmain:
                print(
                    y,
                    h,
                    *(f"{u / 1e11:.4f}" for u in [mean, *line]),
                    "pct",
                    round(100 * line[2] / (mean + err), 4),
                    round(100 * line[4] / (mean - err), 4),
                )
                for i in sorted(target[y, h, "upper"]):
                    lo, hi, test = [
                        target[y, h, k][i] for k in ("lower", "upper", "witness")
                    ]
                    assert lo <= test <= hi
                    exclusions.append(
                        [
                            y,
                            h,
                            i,
                            lo,
                            hi,
                            test,
                            target[y, 1, "lower"][i],
                            target[y, 1, "upper"][i],
                        ]
                    )
    for h in (93, 181, 183, 366):
        a, b = 2021, 2022

        def compare(i):
            l = get(a, h, "lower") - target[a, h, "lower"][i]
            u = get(b, h, "upper") - target[b, h, "upper"][i]
            x = den[a][1] - target[a, 1, "lower"][i]
            y = den[b][0] - target[b, 1, "upper"][i]
            assert x > 0 and y > 0
            return 100 * (F(l, x) - F(u, y))

        uids = sorted(set(target[a, 1, "upper"]) | set(target[b, 1, "upper"]))
        g, i = min((compare(i), i) for i in uids)
        print("Delete-one minimum share gap", h, len(uids), i, round(float(g), 4))
        deletion.append([h, i, g.numerator, g.denominator])
        if h != 366:
            assert g > 0
    for h in (93, 181):
        assert (
            get(2021, h, "lower") * den[2022][0] > get(2022, h, "upper") * den[2021][1]
        )
    assert all(get(2021, h, "lower") > get(2022, h, "upper") for h in range(180, 187))
    for h in (31, 366):
        assert get(2021, h, "upper") < get(2022, h, "lower")
    assert get(2024, 93, "lower") * den[2022][0] > get(2022, 93, "upper") * den[2024][1]
    h = 366
    a, b = 2021, 2022
    lead = max(target[b, h, "lower"], key=target[b, h, "lower"].get)
    assert target[b, h, "lower"][lead] == target[b, h, "upper"][lead] == 2551 * 10**9
    assert target[a, h, "upper"][lead] == 0 and len(target[b, h, "upper"]) == 2
    assert get(b, h, "upper") - target[b, h, "upper"][lead] < get(a, h, "lower")
    print("366 closes: removal of unit", lead, "reverses the dollar-day comparison.")
    assert 10000 * (get(b, 93, "upper") - get(a, 93, "lower")) < 501 * (
        den[b][0] - den[a][1]
    )
    pool = [
        [
            "year",
            "closes",
            "lower",
            "upper",
            "witness",
            "daily",
            "wide",
            "anchor_face_gaps",
        ]
    ]
    for y, ws in cuts.items():
        for h in (31, 93, 181, 183):
            if y == 2024 and h > 93:
                continue
            z = []
            for key in ("lower", "upper", "witness", "daily", "wide"):
                x = {t: aggregate[key][t] for t in range(min(ws) - h - 5, max(ws) + 1)}
                assert all(t in cal for t in x)
                z.append(sum(value for t, value in rolling(x, h)))
            assert z[0] <= z[2] <= z[1]
            pool.append([y, h, *z, face_gaps[y]])
            print("Pool", y, h, *(round(x / 1e11, 4) for x in z), face_gaps[y])
    poolmap = {(r[0], r[1]): r[2:4] for r in pool[1:]}
    assert poolmap[b, 93][0] - get(b, 93, "upper") > poolmap[a, 93][1] - get(
        a, 93, "lower"
    )
    assert poolmap[b, 181][1] < poolmap[a, 181][0]
    write(out, "pooled.csv", pool)
    write(out, "periods.csv", panel)
    write(out, "persistence.csv", sums)
    write(out, "units.csv", exclusions)
    write(out, "deletions.csv", deletion)
    print("Exact ledger and interval checks passed.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python replicate.py FRESH_DIRECTORY")
    dest = Path(sys.argv[1])
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise SystemExit("Choose a fresh output directory.")
    report(dest)

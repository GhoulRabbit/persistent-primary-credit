"""Regenerate the numeric table rows and the plot coordinates in the TeX source."""

import argparse
import csv
from datetime import date
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BILLION = 10**11
FLOOR, CEIL, NEAR = ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN


def fmt(a, b=1, places=2, rounding=NEAR):
    value = (Decimal(a) / Decimal(b)).quantize(Decimal(1).scaleb(-places), rounding=rounding)
    return f"{value:,.{places}f}".replace(",", "{,}")


def short(s):
    t = date.fromisoformat(s)
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[t.month - 1]
    return f"{t.day} {month} {t.year}"


def render(src, results):
    def read(name):
        with (results / (name + ".csv")).open(encoding="ascii") as f:
            return list(csv.DictReader(f))

    def rows(label, T):
        nonlocal src
        a = src.index(r"\label{tab:" + label + "}")
        start = src.index("\n", src.index(r"\midrule", a)) + 1
        end = src.index(r"\bottomrule", start)
        src = (
            src[:start]
            + "\n".join(t if isinstance(t, str) else " & ".join(t) + r"\\" for t in T)
            + "\n"
            + src[end:]
        )

    def name(y):
        return y + (" part" if y == "2024" else "")

    def math(s):
        return "$" + s + "$"

    periods = {x["year"]: x for x in read("periods")}
    T = []
    for yr, x in periods.items():
        c = int(x["official"])
        amt = fmt(c, BILLION, 3)
        err = fmt(c - int(x["denom_low"]), BILLION, 4 if yr == "2024" else 3)
        T.append(
            (name(yr), short(x["start"]), short(x["end"]), x["weeks"], math(amt + r"\pm" + err))
        )
    rows("periods", T)
    letters = dict(
        zip(
            "2022-06-20 2022-07-04 2022-09-05 2022-10-10 2022-11-11 2022-11-24 2022-12-26 2020-10-12 2020-11-11 2020-11-26 2021-09-06".split(),
            "JILCVTDpqrs",
        )
    )
    T = []
    previous = None
    for x in read("signs"):
        h = int(x["h"])
        if not x["sufficient_open_sets"]:
            continue
        if h == 164:
            assert previous == x["sufficient_open_sets"]
            continue
        previous = x["sufficient_open_sets"]
        if h == 161:
            T.append(r"\midrule")
        terms = ["".join(letters[v] for v in z.split()) for z in previous.split(" | ")]
        terms.sort(key=len)
        denom = 128 if h < 150 else 16
        n, r = divmod(int(x["ambiguous_calendars"]) * denom, 2**41)
        assert not r
        T.append(
            (
                "163, 164" if h == 163 else str(h),
                math(r",\ ".join(terms)),
                "Rise" if x["event"] == "+" else "Fall",
                math(f"{n}/{denom}"),
            )
        )
    rows("calendar", T)
    T = []
    mean = {(x["calendar"], x["bound"]): x for x in read("mean_age")}
    for calendar in ["event", "weekday"]:
        a, b = (mean[calendar, j] for j in ["lower", "upper"])
        vals = [
            fmt(x[y + "_numerator"], x[y + "_denominator"], 3, mode)
            for x, y, mode in [
                (a, "bound", FLOOR),
                (a, "example", NEAR),
                (b, "example", NEAR),
                (b, "bound", CEIL),
            ]
        ]
        T.append((calendar.title(), *map(math, vals)))
    rows("mean", T)
    levels = {(x["year"], int(x["closes"])): x for x in read("persistence")}
    pool = {(x["year"], int(x["closes"])): x for x in read("pooled")}
    T = []
    for h in [31, 93, 181, 366]:
        if T:
            T.append(r"\addlinespace")
        for yr in periods:
            if yr == "2024" and h != 93:
                continue
            x = levels[yr, h]
            low = fmt(100 * int(x["lower"]), periods[yr]["denom_high"], 2, FLOOR)
            high = fmt(100 * int(x["upper"]), periods[yr]["denom_low"], 2, CEIL)
            T.append(
                (
                    name(yr),
                    str(h),
                    *[fmt(x[j], BILLION) for j in ["anchor_low", "lower", "witness", "upper"]],
                    math(f"[{low},{high}]"),
                )
            )
    rows("p", T)
    T = []
    for x in read("bounds93"):
        items = [
            fmt(x[k], BILLION, 4, mode)
            for k, mode in [
                ("lower", FLOOR),
                ("low_witness", NEAR),
                ("high_witness", NEAR),
                ("upper", CEIL),
            ]
        ]
        T.append(("Event" if x["calendar"] == "event" else "Weekday", *map(math, items)))
    rows("growth", T)
    coords = []
    for y, yr, h in [
        ("8.5", "2021", 93),
        ("6.5", "2022", 93),
        ("4", "2021", 181),
        ("2", "2022", 181),
    ]:
        coords.append(
            "/".join(
                [y, str(h)]
                + [
                    fmt(z[yr, h][k], BILLION, 5)
                    for z in [levels, pool]
                    for k in ("lower", "upper")
                ]
            )
        )
    a = src.index(r"\foreach \y/\h/\a/\b/\c/\d in {")
    b = src.index("{", a) + 1
    c = src.index("}", b)
    return src[:b] + ",".join(coords) + src[c:]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    p.add_argument("output", type=Path, nargs="?")
    args = p.parse_args()
    original = (ROOT / "paper.tex").read_text(encoding="utf8")
    generated = render(original, args.results)
    if args.output:
        with args.output.open("x", encoding="utf8", newline="\n") as f:
            f.write(generated)
    elif generated != original:
        raise SystemExit("The regenerated rows differ from the distributed source.")
    else:
        print("All five tables and the pooled-balance figure agree with the regenerated values.")

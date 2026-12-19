"""File conventions, inclusion rules and the analysis calendar."""

import csv
from collections import defaultdict, namedtuple
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def day(s):
    return date.fromisoformat(s).toordinal()


def ds(t):
    return date.fromordinal(t).isoformat()


def read(name):
    with (ROOT / "data" / name).open(encoding="ascii") as f:
        c = csv.reader(f)
        next(c)
        return list(c)


def write(out, name, rows):
    out.mkdir(exist_ok=True, parents=True)
    with (out / name).open("w", encoding="ascii", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


Loan = namedtuple("Loan", "ref unit start due end kind pooled draw total")
rows = [
    Loan(n, int(i), day(d), day(e), day(r), k, int(g), int(p), int(a))
    for n, i, d, e, r, k, g, p, a in read("advances.csv")
]


def spells(rows):
    banks = defaultdict(list)
    for z in rows:
        banks[z.unit].append(z)
    for k, L in banks.items():
        end = 0
        Z = []
        for z in sorted(L, key=lambda x: x.start):
            if z.start > end and Z:
                yield Z
                Z = []
            Z.append(z)
            end = max(end, z.end)
        yield Z


M = 100000000  # cents in one million dollars
raw = {day(t): (int(w) * M, int(a) * M) for t, w, a in read("h41.csv")}
excluded = {
    t
    for L in spells(rows)
    if any(x.kind == "P" and x.end > x.due for x in L)
    for t in range(L[0].start, max(x.end for x in L))
}
weeks = {t: p for t, p in raw.items() if not excluded.intersection(range(t - 6, t + 1))}
cal = {s: t for t in weeks for s in range(t - 6, t + 1)}
events = {t for x in rows for t in (x.start, x.end)}

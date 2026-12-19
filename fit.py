"""Optional feasibility search, independent of the certificate checker."""

from collections import defaultdict
from pathlib import Path
from sys import argv

import numpy as np
from ledger import M, cal, ds, events, rows, weeks, write
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

if len(argv) != 2 or (Path(argv[1]) / "witness.csv").exists():
    raise SystemExit("Usage: python fit.py FRESH_DIRECTORY")
if not __debug__:
    raise SystemExit("Enable assertions.")
step = 1000000
I = []
J = []
V = []
C = []
deltas = []
cols = []
bounds = []
eqs = []
snap = defaultdict(list)
for n, z in enumerate(rows):
    begin = len(cols)
    for t in range(z.start, z.end):
        if t in events:
            j = len(cols)
            cols.append((n, t))
            bounds.append(
                (z.draw / step, z.draw / step)
                if t == z.start
                else (min(10000, z.draw) / step, z.draw / step)
            )
            if t != z.start:
                deltas.append((j, j - 1))
        if t == z.start:
            snap[z.unit, t].append((j, z.total))
        if z.kind == "P" and t in cal:
            a = cal[t]
            I.append(2 * a)
            J.append(j)
            V.append(1.0)
            if a == t:
                I.append(2 * a + 1)
                J.append(j)
                V.append(1.0)
    for j in range(begin, len(cols)):
        n, t = cols[j]
        if t > z.start:
            snap[z.unit, t].append((j, None))


def matrix(entries, names):
    m = {k: i for i, k in enumerate(names)}
    r, v, z = zip(*[(m[k], j, c) for k, j, c in entries])
    return coo_matrix((z, (r, v)), shape=(len(names), len(cols))).tocsr()


target = {}
for t, (w, a) in weeks.items():
    target[2 * t] = (7 * a, 7)
    target[2 * t + 1] = (w, 1)


def error(ratio):
    return np.array([k * ratio * M / step for v, k in target.values()])


G = matrix(zip(I, J, V), target)
g = np.array([v / step for v, k in target.values()])
A = {
    k: ([j for j, t in Z], next(t for j, t in Z if t is not None))
    for k, Z in snap.items()
    if any(t is not None for j, t in Z)
}
E = matrix(((k, j, 1) for k, (js, v) in A.items() for j in js), A)
e = np.array([v / step for js, v in A.values()])
D = matrix(
    ((a, j, sgn) for a, (j, k) in enumerate(deltas) for j, sgn in ((j, 1), (k, -1))),
    range(len(deltas)),
)
from scipy.sparse import vstack

print("Fitting", len(cols), "coordinates,", len(weeks), "weeks", flush=True)
res = linprog(
    np.zeros(len(cols)),
    A_ub=vstack([D, G, -G]),
    b_ub=np.r_[np.zeros(D.shape[0]), g + error(0.499999), -g + error(0.499999)],
    A_eq=E,
    b_eq=e,
    bounds=bounds,
    method="highs",
    options={"primal_feasibility_tolerance": 1e-9},
)
print(res.message, flush=True)
if not res.success:
    raise SystemExit("The optimizer did not find a candidate.")
if res.success:
    z = np.rint(res.x * step).astype("int64")
    print(
        "rounding check",
        max(abs(E @ z - e * step)),
        max(D @ z),
        max(abs(G @ z - g * step) / error(1) / step),
    )
    out = [["row", "day", "remaining_cents"]]
    for j, (n, t) in enumerate(cols):
        if rows[n].start != t and z[j] != z[j - 1]:
            out.append((rows[n].ref, ds(t), z[j]))
    print(len(out) - 1)
    write(Path(argv[1]), "witness.csv", out)

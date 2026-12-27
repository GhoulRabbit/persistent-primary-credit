"""Optional price and history search using SciPy. See verify.py for the checks."""

from paths import *
from prices import *
import warnings
import numpy as np
from scipy.optimize import linprog, OptimizeWarning
from scipy.sparse import coo_matrix

warnings.filterwarnings(
    "ignore", category=OptimizeWarning, message="Unrecognized options detected.*"
)

STEP = 2**22


def optimize(program, cost=None, detailed=False):
    m = program
    if cost is None:
        cost = m.obj
    if m.matrix is None:
        I, J, V, R = [], [], [], []
        for k, (row, rhs) in enumerate(m.rows):
            for j, a in row:
                I.append(k)
                J.append(j)
                V.append(a / S)
            R.append(rhs / (S * STEP))
        A = coo_matrix((V, (I, J)), shape=(len(R), len(m.low))).tocsr()
        m.matrix = A, R, np.array([m.low, m.high], dtype=float).T / STEP
    A, rhs, bounds = m.matrix
    C = np.zeros(len(m.low))
    for j, v in cost.items():
        C[j] = v
    sol = linprog(
        C,
        A_ub=A,
        b_ub=rhs,
        bounds=bounds,
        method="highs-ds",
        options={
            "primal_feasibility_tolerance": 1e-8,
            "dual_feasibility_tolerance": 1e-8,
            "threads": 1,
        },
    )
    if not sol.success:
        raise ValueError(sol.message)
    prices = {k: round(-z * S) for k, z in enumerate(sol.ineqlin.marginals) if -z * S > 0.5}
    x = [max(lo, min(hi, round(y * STEP))) for y, lo, hi in zip(sol.x, m.low, m.high)]
    value = round(m.baseline + STEP * sol.fun)
    if detailed:
        print("Model", len(C), len(rhs), "active prices", len(prices))
    return value, prices, x


def improve(m, x, iterations=4):
    best = m.assess(x)[0]
    for i in range(iterations):
        cost = m.winners(x)
        cand = optimize(m, cost)[-1]
        new = m.assess(cand)[0]
        if new >= best:
            break
        best = new
        x = cand
    return x

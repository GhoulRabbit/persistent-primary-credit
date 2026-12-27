"""Bounds on the change in mean balance age, with nearby feasible histories."""

from collections import Counter
from fractions import Fraction
from pathlib import Path

from age import include_short, NEG, POS, LO1, LO2, HI1, HI2, LAST_AGE
from audit import read_proof, decode
from aug import anchor_mixed
from history import verify, table
from ledger import write
from paths import Projection, IDLE, Data
from prices import Program, make_groups
from sharper import strengthen


def mean_difference(by):
    a, b = table(by, LAST_AGE)
    return Fraction(sum(a), a[1]) - Fraction(sum(b), b[1])


def objective(P, d):
    g = Counter()
    for h in range(2, LAST_AGE + 1):
        g.update(make_groups(P, h, d))
    for key in g:
        g[key] *= (LO2 if d == -1 else HI2) if key[1] == -d else (HI1 if d == -1 else LO1)
    m = Program(P, 0, d, groups=g)
    anchor_mixed(m)
    strengthen(m)
    return m


def check_means(data, dest):
    source = read_proof("means")
    result = [
        (
            "calendar",
            "bound",
            "bound_numerator",
            "bound_denominator",
            "example_numerator",
            "example_denominator",
        )
    ]
    for ban, name in ((frozenset(), "weekday"), (IDLE, "event")):
        P = Projection(data, blocked=ban)
        include_short(P)
        bounds, examples = {}, {}
        for d in (-1, 1):
            f, weights, out = source[str(len(ban)) + "_" + str(d)]
            p = dict(weights)
            assert type(f) is int and len(p) == len(weights)
            m = objective(P, d)
            assert m.exact(p) == f
            b = bounds[d] = Fraction(-d * f, NEG if d < 0 else POS)
            by, _, _ = verify(decode(out), P.blocked)
            a = examples[d] = mean_difference(by)
            result.append(
                (
                    name,
                    "lower" if d < 0 else "upper",
                    b.numerator,
                    b.denominator,
                    a.numerator,
                    a.denominator,
                )
            )
        assert 54 < bounds[-1] <= examples[-1] < examples[1] <= bounds[1] < 83
        print("Verified mean age under the", name, "calendar.", flush=True)
    write(dest, "mean_age.csv", result)


if __name__ == "__main__":
    import sys

    if not __debug__:
        raise RuntimeError("Run without -O so checks are active.")
    check_means(Data(), Path(sys.argv[1]))

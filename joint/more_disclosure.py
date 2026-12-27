"""A smaller set of hidden cells, with every certificate recomputed."""
from bisect import bisect_right
import csv, gzip
from verify_joint import ROOT, D, HORIZONS, check_inputs, functions
from verify_ties import OMIT, CAPS, rates, loans, effects, check_lattice


def reduction(tie):
    A, B, control, districts, (p, q) = check_inputs(OMIT if tie else (), more=True)
    if tie:
        loans(A, B, control, districts)
        effects(A, B, control, districts)
        check_lattice()
    results = functions(A, B, control, districts)
    # For a fixed vector k_2,...,k_14 each test is a constant plus a
    # univariate function of k_1. Precompute these functions exactly.
    scores = {}
    for h in HORIZONS:
        f, left = results[0, h]
        g, right = results[1, h]
        x, y = (q, p) if h >= 378 else (1, 1)
        coeff = {}
        for direction, entries in [(-x, left), (y, right)]:
            for j, values in entries:
                v = coeff.setdefault(j, [0] * (D + 1))
                for k, a in enumerate(values):
                    v[k] += direction * a
        first = coeff.pop(1, [0] * (D + 1))
        if h >= 221:
            assert not any(first)
        else:
            assert first == sorted(first)
        scores[h] = (g * y - f * x, first, [(j, v) for j, v in coeff.items() if any(v)])
    seen = set()
    rounding = 3428 * 364 * D
    with gzip.open(ROOT / "positions.csv.gz", "rt", encoding="ascii") as f:
        reader = csv.reader(f)
        next(reader)
        for row in reader:
            a, b, c, *k = map(int, row)
            assert len(k) == 14 and all(0 <= num <= D for num in k)
            k = [0] + k

            def fixed(h):
                base, v, terms = scores[h]
                return base + sum(values[k[j]] for j, values in terms)

            for h, factor in [(b, 2), (c, p + q)]:
                assert fixed(h) < -rounding * factor and fixed(h + 1) > rounding * factor
            if tie:
                for h in range(103, 150):
                    offset = fixed(h)
                    f = scores[h][1]
                    capacity = sum(m * z for m, z in zip(rates(h), CAPS))
                    lo = D * (10000000 - capacity) - offset
                    hi = -D * 10000000 - offset
                    j = bisect_right(f, lo)
                    if j < len(f) and f[j] < hi:
                        seen.add((h, b, c))
            else:
                old = fixed(102)
                for h in range(102, 150):
                    nxt = fixed(h + 1)
                    j = bisect_right(scores[h][1], 2 * rounding - old)
                    if j <= D and nxt + scores[h + 1][1][j] < -2 * rounding:
                        seen.add((h, b, c))
                    old = nxt
    return seen


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O.")
    strict = reduction(False)
    print("Strict profiles:", len(strict))
    ties = reduction(True)
    print("Profiles with a first amount tie:", len(ties))
    total = len(strict) + len(ties)
    print("Total distinct profiles:", total)
    assert len(strict) >= 33400 and len(ties) >= 32209
    assert total >= 65609 > 2**16


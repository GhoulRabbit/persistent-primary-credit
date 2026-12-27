"""Simultaneous comparisons under exact agreement on all district totals."""

from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from ledger import rows, spells, write
from paths import IDLE, Y1, Y2, Y3, Data
from history import verify, table
from audit import read_proof, decode, DISTRICT, direct
from age import HI1, HI2, LO1, LO2, LAST_AGE, M


def check_district(dest):
    source = read_proof("matching")
    assert set(source) == {"amount93", "amount123", "mean", "joint"}
    fixed = {
        r.ref for z in spells(rows) if any(x.kind != "P" or x.end > x.due for x in z) for r in z
    }
    assert len({x.unit for x in rows}) == 3428
    bound = 3428 * (Y3 - Y1)
    assert 3 * bound < 600000000
    assert (F(bound, LO1 * M) + F(bound, LO2 * M)) * 2 < F(1, 10000)
    result = [
        (
            "pair",
            "ledger",
            "delta93_cent_days",
            "delta123_cent_days",
            "last_first_rise",
            "last_fall",
            "last_share_fall",
            "mean_fall_numerator",
            "mean_fall_denominator",
        )
    ]
    for name, L in sorted(source.items()):
        assert len(L) == 2
        T = []
        for number, items in enumerate(L):
            out = decode(items)
            by, _, _ = verify(out, IDLE)
            district = Counter()
            for i, bank in by.items():
                for t, k in bank.items():
                    district[DISTRICT[i], t] += k
            other = {k: v for k, v in out.items() if k[0] in fixed}
            if number == 0:
                ref, unchanged = district, other
            else:
                assert district == ref and other == unchanged
            p, q = table(by, LAST_AGE)
            delta = [b - a for a, b in zip(p, q)]
            shares = [b * p[1] - a * q[1] for a, b in zip(p, q)]
            assert all(delta[1:]) and all(shares[2:])
            for h in [93, 123]:
                assert direct(by, h) == delta[h]
            j, k = [h for h in range(1, LAST_AGE) if delta[h] * delta[h + 1] < 0]
            (r,) = [h for h in range(2, LAST_AGE) if shares[h] * shares[h + 1] < 0]
            age = F(sum(p), p[1]) - F(sum(q), q[1])
            T.append((delta, shares, age, j, k, r))
            result.append(
                (
                    name,
                    number + 1,
                    delta[93],
                    delta[123],
                    j,
                    k,
                    r,
                    age.numerator,
                    age.denominator,
                )
            )
        (a, s, x, *u), (b, t, y, *v) = T
        if name == "joint":
            assert u == [102, 284, 411] and v == [149, 223, 379]
            assert [h for h in range(1, LAST_AGE + 1) if a[h] * b[h] < 0] == [
                *range(103, 150),
                *range(224, 285),
            ]
            assert [h for h in range(2, LAST_AGE + 1) if s[h] * t[h] < 0] == list(
                range(380, 412)
            )
        if name == "amount93":
            assert b[93] - a[93] > 23144 * M
        if name == "amount123":
            assert a[123] < -13811 * M and b[123] > 9196 * M
        if name == "mean":
            assert x - y > F(1155, 100)
    write(dest, "district_pairs.csv", result)
    print(
        "Verified four matched pairs, including simultaneous reversals at 108 amount and 32 share horizons."
    )


if __name__ == "__main__":
    import sys

    if not __debug__:
        raise RuntimeError("Run without -O so checks are active.")
    check_district(Path(sys.argv[1]))

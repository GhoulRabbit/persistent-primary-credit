# Reproducing the primary credit calculations

## Offline calculation

Use the [v1.0 source archive](https://github.com/GhoulRabbit/persistent-primary-credit/archive/refs/tags/v1.0.zip) and Python 3.12.14. The interpreter’s standard library is sufficient. Keep assertions enabled. From the extracted root run

```sh
python -B -S replicate.py rebuilt
```

The output directory must be empty or new. The script first verifies the three-loan exhaustive test, reconstructs each balance in cents from the certificate, and checks the anchors and the two rounding conditions in every retained week. It then derives the bounds from the disclosures. It reads neither the published result tables nor any external service. To compare, run this from the same root.

```python
from pathlib import Path
expected = sorted(Path("results").glob("*.csv"))
assert len(expected) == 5
for source in expected:
    assert source.read_bytes() == (Path("rebuilt") / source.name).read_bytes()
print("Five tables agree.")
```

The [log](REPRODUCED.txt) records the files used for the published run. The printed diagnostics express amounts in billions of dollar-days. All tables store amounts in **integer cent-days** unless a column explicitly uses different units. Divide by 100,000,000,000 for billions of dollar-days. The level and mean in the input H.4.1 table are in millions of dollars.

## Inputs and conventions

* [advances.csv](data/advances.csv) comes from the first worksheet of each of 23 [Board workbooks](https://www.federalreserve.gov/regreform/discount-window.htm), 2019 Q1 to 2024 Q3 inclusive. A row such as 2019Q1-5 is Excel row 5, including headers in the row count. Unit is a sequential key for the nine-character ABA string in first appearance order. The row keys point to public records. This is a linkable extract. Credit codes P, S and D denote primary, seasonal and secondary. The pooled flag preserves the asterisk denoting grouped advances. The final two columns give principal and the all-program draw-date total in cents.
* [h41.csv](data/h41.csv) contains the Wednesday level (RESPPALDP_N.WW) and trailing seven-day mean (RESPPALDP_XAW_N.WW) from the [H.4.1 download](https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H41) for 25 March 2020 through 25 September 2024.
* [vintage.csv](data/vintage.csv) identifies each original workbook and the SDMX archive, their URLs, SHA-256 digests and extracted observation counts. The Board updates the archive over time, so a later download may have a different hash. Use the included extracts for the exact vintage.
* [witness.csv](data/witness.csv) is a constructed feasible schedule. In each row, remaining_cents replaces the outstanding amount on that date. A loan otherwise starts at face value, carries forward between changes and disappears at the recorded payment date. The checker uses this schedule for feasibility and the illustrative feasible values only.

## Rebuilding the inputs or finding another feasible schedule

In a separate fresh copy, install openpyxl 3.1.5 for extraction. For the optional linear program the tested environment also had NumPy 2.3.5 and SciPy 1.18.1. Run

```sh
python -B extract.py source_cache fresh_data
python -B fit.py fresh_fit
```

The extractor downloads missing Board files to source_cache. Cached files can also be supplied under the names in vintage.csv. Compare fresh_data/advances.csv and fresh_data/h41.csv with the distributed versions before substituting a newer vintage. Report any revisions.

The fit reads the distributed data directory. It uses HiGHS through SciPy with a zero objective, variables in units of 10,000 dollars, a lower bound of the smaller of 100 dollars and principal on each active loan, and a tolerance of 0.499999 million dollars on each reported mean and level. It allows interim reductions only on dates with a draw or repayment somewhere in the panel. These restrictions help locate a certificate. The bounds use the larger feasible set in the paper. Solvers may return different schedules. To verify an alternative, copy the three core scripts and the data directory to a fresh folder, put the alternative witness.csv in that copy's data directory and rerun replicate.py. Compare bounds separately from witness columns.

## Mapping the calculations to the paper

[ledger.py](ledger.py) groups intervals with the same identifier, including those that touch. [analysis.py](analysis.py) implements Theorem 2.1 in bounds(), Proposition 3.1 in tightening(), and the H.4.1 restrictions in panels(). [replicate.py](replicate.py) takes the minima, aggregates them, and checks the stated comparisons. The 366-close exercise uses loan records alone for early lookback dates preceding the first retained weekly release.

| File | Contents |
| --- | --- |
| [periods.csv](results/periods.csv) | Table 1. Period endpoints, total at weekly means and rounding bounds. |
| [persistence.csv](results/persistence.csv) | Table 2. The anchor floor, calendar-day relaxation, lower, witness, upper, face comparator, mixed-spell upper contribution, doubled tolerance, and zero reserved cents. Empty cells denote uncomputed diagnostics. |
| [pooled.csv](results/pooled.csv) | Figure 1. Aggregate-first bounds and diagnostics. The last column counts distinct pure primary borrower-dates at which face amounts exceed the disclosed total, independent of the horizon. |
| [units.csv](results/units.csv) | Individual contributions, keyed by period and horizon. Absent identifiers have zero contribution at that horizon. Use the one-close rows for the full stock when removing a unit. |
| [deletions.csv](results/deletions.csv) | Minimum certified share difference over single deletions, in percentage points as an exact fraction. A negative value means that this bound does not certify a decline. The 366-close comparison in Section 5 concerns amounts and uses units.csv. |

For the maximum growth contribution, subtract the 2021 lower 93-close amount from the 2022 upper amount, then divide by the 2022 lower denominator less the 2021 upper denominator. Use the integer numbers before rounding. For the pooling gap subtract the upper borrower total from the lower pooled bound for a floor, and the lower borrower total from the upper pooled bound for a ceiling.

The manuscript builds by running XeLaTeX on [paper.tex](paper.tex) twice with Times New Roman and TeX Gyre Termes Math available.

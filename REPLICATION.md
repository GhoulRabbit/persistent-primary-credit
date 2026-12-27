# Reproducing the primary credit calculations

## Offline calculation

Use the [v2.1 source archive](https://github.com/GhoulRabbit/persistent-primary-credit/archive/refs/tags/v2.1.zip) and Python 3.12.14. The interpreter’s standard library is sufficient. Keep assertions enabled. From the extracted root run

```sh
python -B -S -E verify.py rebuilt --full
python -B -S -E figures.py rebuilt
python -B -S -E joint/verify_joint.py .
python -B -S -E joint/verify_ties.py .
python -B -S -E joint/more_disclosure.py .
python -B -S -E joint/one_day.py .
```

The output directory must be empty or new. The script first verifies the three-loan exhaustive test, reconstructs each balance in cents from the certificate, and checks the anchors and the two rounding conditions in every retained week. It then derives the bounds from the disclosures. The first command reads the extracts and compressed certificates and builds 18 CSV files without reading published results or external services. The second command checks all five tables and the figure coordinates in the TeX source. An optional second argument to figures.py writes the regenerated TeX to a new file. Run XeLaTeX until references stabilize with Times New Roman and TeX Gyre Termes Math installed.

Omitting --full produces the same outputs using the exact projection for 193 amount triples and 60 share triples. Full mode additionally recovers and checks the 759 individual loan histories for these triples. Both modes replay the 42 minimal-calendar cases, the matched pairs, the 93-close examples and the mean-age examples from individual loan schedules. The five-close test compares the entire set of projected paths with an exhaustive enumeration of 10,319 histories in 829 disclosure classes.

To compare all results, run this from the same root.

```python
from pathlib import Path
expected = sorted(Path("results").glob("*.csv"))
assert len(expected) == 18 and [p.name for p in expected] == sorted(p.name for p in Path("rebuilt").glob("*.csv"))
for source in expected:
    assert source.read_bytes() == (Path("rebuilt") / source.name).read_bytes()
print("All 18 files agree.")
```

The [log](REPRODUCED.txt) records the files used for the published run. The printed diagnostics express amounts in billions of dollar-days. All tables store amounts in **integer cent-days** unless a column explicitly uses different units. Divide by 100,000,000,000 for billions of dollar-days. The level and mean in the input H.4.1 table are in millions of dollars.

## Joint sign profiles and the two missing balances

The last four commands check Section 7 independently of the original Python modules. The joint programs read the loan, district and H.4.1 extracts and the two histories in certs/matching.json.gz. They use no precomputed horizon totals. They reconstruct all relevant window minima and certify the rounding margins and exact transfers. The paper proves the projection, rounding and single-crossing results used to interpret these certificates.

The [joint replication guide](joint/README.md) describes the control tables and verification programs. [one_day.csv](joint/one_day.csv) lists 61 disjoint intervals of integer-cent transfers, including the singleton tie at 1,851,617,130 cents. The last command checks the file byte for byte. To regenerate it from the loans without reading the distributed table, give a new output path as the second argument.

```sh
python -B -S -E joint/one_day.py . alternative.csv
```

## Inputs and conventions

The source for the loan and balance-sheet records is the Board of Governors of the Federal Reserve System. Its [reuse notice](https://www.federalreserve.gov/disclaimer.htm) permits copying and distribution of Board information unless indicated otherwise and requests source attribution. The calculations and reconstructed histories are the author’s work.

* [advances.csv](data/advances.csv) comes from the first worksheet of each of 23 [Board workbooks](https://www.federalreserve.gov/regreform/discount-window.htm), 2019 Q1 to 2024 Q3 inclusive. A row such as 2019Q1-5 is Excel row 5, including headers in the row count. Unit is a sequential key for the nine-character ABA string in first appearance order. The row keys point to public records. This is a linkable extract. Credit codes P, S and D denote primary, seasonal and secondary. The pooled flag preserves the asterisk denoting grouped advances. The final two columns give principal and the all-program draw-date total in cents.
* [districts.csv](data/districts.csv) records the lending district from column five of each original worksheet. The checker verifies that the keys agree row by row and that each primary borrower belongs to one district.
* [h41.csv](data/h41.csv) contains the Wednesday level (RESPPALDP_N.WW) and trailing seven-day mean (RESPPALDP_XAW_N.WW) from the [H.4.1 download](https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H41) for 25 March 2020 through 25 September 2024.
* [vintage.csv](data/vintage.csv) identifies each original workbook and the SDMX archive, their URLs, SHA-256 digests and extracted observation counts. The Board updates the archive over time, so a later download may have a different hash. Use the included extracts for the exact vintage.
* [witness.csv](data/witness.csv) is a constructed feasible schedule. In each row, remaining_cents replaces the outstanding amount on that date. A loan otherwise starts at face value, carries forward between changes and disappears at the recorded payment date. The checker uses this schedule as a feasibility example and to fix mixed spells in some further constructions.

## Rebuilding the inputs or finding another feasible schedule

In a separate fresh copy, install openpyxl 3.1.5 for extraction. For the optional linear program the tested environment also had NumPy 2.3.5 and SciPy 1.18.1. Run

```sh
python -B extract.py source_cache fresh_data
python -B fit.py fresh_fit
```

The extractor downloads missing Board files to source_cache. Cached files can also be supplied under the names in vintage.csv. Compare all four files in fresh_data with the distributed versions before substituting a newer vintage. To run the fit on rebuilt data, put the rebuilt extracts in the data directory of a clean copy.

The fit reads the distributed data directory. It uses HiGHS through SciPy with a zero objective, variables in units of 10,000 dollars, a lower bound of the smaller of 100 dollars and principal on each active loan, and a tolerance of 0.499999 million dollars on each reported mean and level. It allows interim reductions only on dates with a draw or repayment somewhere in the panel. These restrictions help locate a certificate. The bounds use the larger feasible set in the paper. Solvers may return different schedules. To test an alternative, copy the scripts and data directory to a fresh folder, replace witness.csv in that copy and rerun replicate.py. Retain the original witness when checking archived certificates.

## Verification programs

[ledger.py](ledger.py) defines records, spells and retained weeks. [analysis.py](analysis.py) derives balance bounds. [replicate.py](replicate.py) builds the original five tables. [small.py](small.py) tests every projected path in the five-close example. [paths.py](paths.py) computes the pure-spell chains and the lift back to individual loans. [history.py](history.py) replays the loans and sums rolling minima by horizon.

[prices.py](prices.py), [cuts.py](cuts.py), [section.py](section.py), [aug.py](aug.py) and [sharper.py](sharper.py) rebuild the linear inequalities. [verify.py](verify.py) evaluates the price vectors, verifies the calendar logic and orchestrates all checks. [shape.py](shape.py) checks 191 adjacent-horizon inequalities. [age.py](age.py) and [means.py](means.py) verify the shares, slopes, concave order and mean bounds. [pairs.py](pairs.py), [audit.py](audit.py) and [district.py](district.py) reconstruct and compare matched schedules. [solve.py](solve.py) contains optional numerical search routines. The archived proof consists of the checked schedules and inequalities. It can be verified independently of the search.

The nine files in [certs](certs) are gzip-compressed JSON. Loan histories use the same replacement convention as witness.csv. A price leaf supplies a signed lower bound and pairs of zero-based row number and positive integer weight. Internal nodes supply a coordinate, cut and both children. Coefficients and prices use denominator 10⁹. Interpolated witnesses store two histories, an integer numerator over 2⁴⁵ and adjustments applied after flooring. Calendar cases include changed entries relative to a base history, with null removing an interim adjustment.

## Result files

| File | Interpretation |
| --- | --- |
| [periods.csv](results/periods.csv) | Table 1. Dates, weeks, total exposure at reported means and rounding intervals. |
| [signs.csv](results/signs.csv) | Theorem 5.1 and Table 2. Spaces require all listed dates in a group. A vertical bar separates alternative groups. The final columns bound the amount change on the weekday calendar. |
| [maps.csv](results/maps.csv) | The 50 first ambiguity bands and the numbers of calendars producing them. The counts sum to 2⁴¹. |
| [price_checks.csv](results/price_checks.csv) | 89 amount certificates, 832 leaves, direction, blocked dates and lower bounds on the signed changes. |
| [calendar_witnesses.csv](results/calendar_witnesses.csv) | The 42 inclusion-minimal opening sets, a direct opposite-sign witness and each same-total triple. |
| [triples.csv](results/triples.csv) | The 193 one-cent amount reversals and exact ties. Dates and unit codes identify the one-cent transfer. |
| [same_totals.csv](results/same_totals.csv) | Larger transfers preserving national totals at five horizons. At 338 the checker also requires equal daily district totals. |
| [transitions.csv](results/transitions.csv) | Numerators and denominators of the 191 positive multipliers and strict lower margins, in cent-days, from Theorem 5.3. |
| [share_prices.csv](results/share_prices.csv) | 26 signed share comparisons with integer numerators and positive denominators. |
| [age_bounds.csv](results/age_bounds.csv) | Lower bounds on the fall and rise in shares. Cumulative fall bounds the mean-age decrease capped at each horizon. Slopes cover 374 through 433. |
| [share_triples.csv](results/share_triples.csv) | The 60 share reversals and ties. Divide each score by 16 × 1,140,340 × 10⁸ to obtain the share change. |
| [mean_age.csv](results/mean_age.csv) | Table 3. Lower and upper bounds and feasible values of the fall in mean age, as rational numbers of closes. |
| [district_pairs.csv](results/district_pairs.csv) | Four pairs with identical daily district totals within each pair. The two rows labeled joint give the simultaneous reversals in Theorem 7.1. |
| [persistence.csv](results/persistence.csv) | Table 4. Draw-only floor, daily relaxation, lower, feasible and upper amounts, face comparator and sensitivity checks. Empty cells denote uncomputed diagnostics. |
| [bounds93.csv](results/bounds93.csv) | Table 5. Joint bounds and feasible changes in 93-close amounts per calendar. The open row uses the weekday calendar. |
| [pooled.csv](results/pooled.csv) | Figure 1. Facility-level bounds, diagnostics and counts of borrower-dates with a face-value overstatement. |
| [units.csv](results/units.csv) | Contributions by identifier, year and horizon. A missing unit at a given horizon contributes zero. |
| [deletions.csv](results/deletions.csv) | Minimum certified share gap after any one deletion. A negative lower bound leaves the comparison open. |

[Version 1.0](https://github.com/GhoulRabbit/persistent-primary-credit/tree/v1.0) remains available with its original calculations. [Version 2.0](https://github.com/GhoulRabbit/persistent-primary-credit/tree/v2.0) adds the full horizon and calendar classifications, paired histories, age results, projection, complexity and certificate checks. [Version 2.1](https://github.com/GhoulRabbit/persistent-primary-credit/tree/v2.1) adds joint crossing positions, exact integer transfers, partial disclosure of borrower balances and the two-cell calculation.

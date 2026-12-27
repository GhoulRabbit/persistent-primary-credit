# Joint positions of the three crossings

This supplement to Section 7 of [Persistent funding at the Federal Reserve discount window](https://github.com/GhoulRabbit/persistent-primary-credit/tree/v2.1) uses the two histories labeled joint in version 2.0. It gives a lower bound on the number of triples of strict crossing positions that remain possible even after disclosing every district's daily totals. The construction need not exhaust the identified set.

The first and second coordinates record the last horizon before the two changes in the sign of the amount difference. The third records the last horizon before the change in the sign of the share difference. Holding the district totals fixed, the certificate gives **33,609 distinct strict triples**, including all **5,355** integer points of [121,141] × [236,252] × [379,393]. The three positions can vary independently throughout that box.

Another **32,419 profiles** have a tie at the first transition and strict crossings at the other two. The same district totals thus admit at least **66,028 sign profiles**. Any fixed-length binary disclosure sufficient to distinguish every profile must supply at least 17 further bits.

All 66,028 profiles agree on 110,673 of the 111,898 positive borrower-date balances and on all zero balances. A second construction hides **1,058 specified cells belonging to 65 borrowers** and still leaves at least **65,609 profiles**. It discloses 52,824 of 53,882 positive balances through 28 December 2022, including 26,537 of 27,407 positive balances within the two reporting periods. It also discloses every later balance, bringing the total to 110,840 of 111,898 over the full panel.

Holding all but two loan balances on one day fixed leaves an exactly calculable set of 3,466,904,001 histories. Those histories give 61 sign profiles. The two missing cells are the balances of loans 2020Q2-142 and 2020Q2-1674 on 30 June 2020.

## Verification

Use the Python standard library with assertions enabled. From this directory run

```sh
python -B -E -S verify_joint.py ..
python -B -E -S verify_ties.py ..
python -B -E -S more_disclosure.py ..
python -B -E -S one_day.py ..
```

The argument can point to a local copy of version 2.0 or 2.1. The checker reads four files from that directory. The inputs are data/advances.csv, data/districts.csv, data/h41.csv and certs/matching.json.gz. The raw public data are from the Board of Governors of the Federal Reserve System. The corresponding vintage, source URLs and extraction details are in the main replication package.

[dates.csv](dates.csv) assigns a control to each relevant district-date pair. Other dates take the first source history. Each row of [positions.csv.gz](positions.csv.gz) supplies three positions followed by the fourteen integer numerators, all with denominator 128. [verify_joint.py](verify_joint.py) checks the source histories and the entire interpolation family directly from the loan rows. It does not import the programs in the main package. It verifies the unrounded strict inequalities with enough slack to apply the integral rounding result of Section 2. The proof in [joint.tex](joint.tex) uses the crossing theorems in Sections 5 and 6 and the fixed totals in Section 7.

The certificate gives real interpolations with rigorous cent-rounding allowances. The existence of integer loan histories follows from the rounding theorem. The files store control parameters rather than all the rounded histories.

[ties.csv.gz](ties.csv.gz) lists the horizon of an exact amount tie and two strict crossing positions, followed by fourteen initial numerators. The computation leaves fifteen of the 473 district-date assignments at the first history and reserves three integer transfers. [verify_ties.py](verify_ties.py) checks the transfer intervals against the loans, counts the affected minima, verifies the integer coefficients and certifies the remaining room in each of the 32,419 cases. The coprime-coefficient argument is in [integer_repair.tex](integer_repair.tex).

[more_disclosure.py](more_disclosure.py) repeats both tests with 73 fewer district-date controls. It fixes balances at the first history in District 2 from 7 July through 8 September 2022, in District 1 on 5–7 July and 29 December 2022, and in District 10 on 23–27 April 2021. For each vector of the original strict certificate it searches the entire set of values of the first parameter and keeps distinct triples. It verifies 33,400 strict triples and 32,209 further profiles with an exact tie. The proof is in [more_disclosure.tex](more_disclosure.tex).

[one_day.py](one_day.py) reconstructs the second source history, computes all the minima directly and checks every interval of [one_day.csv](one_day.csv). The shift in cents is added to loan 2020Q2-142 and subtracted from loan 2020Q2-1674 on 30 June 2020. The exact formula is in [two_cells.tex](two_cells.tex). An optional second argument to one_day.py writes the regenerated CSV to a new file.

[Verified output](REPRODUCED.txt) records the run. These checks extend the main replication package. The four TeX fragments are included verbatim in the manuscript in the order joint.tex, integer_repair.tex, more_disclosure.tex and two_cells.tex.


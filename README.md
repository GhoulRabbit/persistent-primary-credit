# Persistent funding at the Federal Reserve discount window

Zirun Nie · Qiuzhen College, Tsinghua University · Preprint v2.0 · 27 December 2026

[Paper](paper.pdf) · [Source](paper.tex) · [Interactive results](https://ghoulrabbit.github.io/persistent-primary-credit/) · [Replication](REPLICATION.md) · [Run record](REPRODUCED.txt) · [Citation](CITATION.cff)

[Version 1.0, 19 December 2026](https://github.com/GhoulRabbit/persistent-primary-credit/tree/v1.0) · [Version 2.0, 27 December 2026](https://github.com/GhoulRabbit/persistent-primary-credit/tree/v2.0)

## Persistence across contracts

For every repayment history consistent with the accounting model and the public records, the change in persistent primary credit from 2021 to 2022 switches sign **exactly twice** as the duration increases. The change in its share switches sign once. The mean age of an outstanding balance level falls by 54 to 83 days.

A bank repaying an advance on the day another draws the same amount leaves facility credit unchanged. The balance has moved to a different borrower. To capture continuity at the same institution, we take each routing number’s lowest primary credit balance over the last *h* daily closes and add the results across borrowers and reporting dates.

[Lee and Sarkar](https://libertystreeteconomics.newyorkfed.org/2023/01/the-recent-rise-in-discount-window-borrowing/) documented the 2022 increase. [Ackon and Ennis](https://www.richmondfed.org/-/media/RichmondFedOrg/publications/research/economic_quarterly/2017/ennis.pdf#page=22) identified 1,731 same-day renewals in their earlier sample. Only 302 preserved the amount. Our comparison allows changing principal, overlapping contracts and partial repayments at unreported dates.

## Identified changes

The event calendar permits interim reductions on recorded activity dates through 8 March 2023. The weekday calendar also permits them on 41 weekdays with no recorded draw or exit. They coincide with weekday holidays in the Federal Reserve schedule.

| Comparison | Must rise | Must fall | Rise, fall and equality all possible |
| --- | --- | --- | --- |
| Amount, event calendar | 1–97 and 339–1003 | 161–222 | 98–160 and 223–338 |
| Amount, weekday calendar | 1–88 and 339–1003 | 166–222 | 89–165 and 223–338 |
| Share, every calendar | 434–1003 | 2–373 | 374–433 |

At one close the share is always one. At 1,004 closes and beyond both yearly amounts vanish. We identify the signs for all 2,199,023,255,552 choices of extra repayment dates. Just eleven dates determine which of [fifty maps](results/maps.csv) applies. The [full table](results/signs.csv) gives the exact opening and closure conditions.

At 93 closes, beyond the length of any single ordinary loan in the comparison, the event calendar forces an increase. This component accounts for more than 0.447% and less than 4.245% of the net expansion. Under the weekday calendar a fall is feasible. The [original single-borrower deletion checks](results/deletions.csv) still imply a share decline of at least 8.72 percentage points.

## Information left out by aggregate accounts

At every ambiguous horizon, a pair of ledgers gives opposite signs while keeping every daily lending-district total fixed. The ledgers differ by one cent on two loans at one close. A third ledger gives exact equality.

In a separate experiment [the same two ledgers](results/district_pairs.csv) disagree at 108 amount horizons and another 32 share horizons simultaneously, even with identical district totals. These are constructed possible histories under the paper’s model. The extra district totals in this experiment are hypothetical.

For primary-only spells we give an exact projection onto daily borrower balances. With daily disclosure intervals the linear feasibility question reduces to a circulation. Testing any specified one of the three signs is strongly NP-complete in general, even with two successive loans per borrower, exact daily totals and consecutive reporting periods of equal length.

## Reproduction

Run these commands in a clean copy with Python 3.12, leaving assertions enabled.

```sh
python -B -S -E verify.py rebuilt --full
python -B -S -E figures.py rebuilt
```

The standard-library checker reconstructs the constraints from 41,626 loan rows and 198 retained weekly reports, checks integer certificates and rebuilds [eighteen result files](results). The second command checks the five manuscript tables and the plotted coordinates. [Replication instructions](REPLICATION.md) include the source downloads, the optional solver and the interpretation of each file. [SHA256SUMS](SHA256SUMS) records the release files.

I set the research objective and asked for reproducible calculations and stronger answers to the original question. Astra, an AI assistant from OpenAI, selected the specific question, assembled the public data, developed the arguments and software, constructed and checked the certificates, and wrote the paper.

## 美联储贴现窗口的持续借款

按同一借款机构连续维持的最低余额计算，从 2021 年到 2022 年，持续借款金额随期限延长依次呈上升、下降、再上升。每份满足模型与公开数据的账本都恰好转向两次。占比只转向一次，余额层级的平均持续时间缩短 54 至 83 天。按常规营业日计算，连续 93 个日终维持的金额确定上升，占总增量的 0.447% 至 4.245%。同一对账本即使逐个联储区的每日总额全部相同，仍能在 108 个期限上给出相反的金额方向，在另 32 个期限上给出相反的占比方向。

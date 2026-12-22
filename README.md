# Persistent funding at the Federal Reserve discount window

Zirun Nie · Qiuzhen College, Tsinghua University · Preprint v1.0 · 19 December 2026

[Read the paper](paper.pdf) · [Permanent version](https://github.com/GhoulRabbit/persistent-primary-credit/tree/v1.0) · [Source](paper.tex) · [Replication](REPLICATION.md) · [Reproduction log](REPRODUCED.txt)

## Persistence of primary credit by borrower

How much primary credit stayed with the same borrowers?

A bank repays an advance as another bank draws an identical amount. The facility's balance is uninterrupted even if neither borrower stays for long. We measure the minimum closing balance maintained by each ABA routing number over 93 calendar dates before adding the borrowers. No single ordinary advance in the comparison spans that window.

The data allow partial prepayments. We derive simultaneous balance extrema from the draw records and tighten the bounds with the H.4.1 weekly averages and Wednesday levels.

| Reporting period | Same-borrower share over 93 closes |
| --- | --- |
| 2021, 52 weeks | 37.43% to 45.49% |
| 2022, 52 weeks | 9.97% to 12.76% |
| 7 March to 25 September 2024, 29 weeks | 16.81% to 29.44% |

At most 5.01% of the 2021–22 rise in total dollar-days can be attributed to growth in the 93-close component. The fall in its share survives every single-identifier deletion by at least 8.72 percentage points. At 366 closes the increase in dollar-days reverses upon removing one identifier. The interval endpoints are outer bounds under the stated accounting conventions. No causal attribution or estimate of bank distress is made.

## Replication

From a fresh copy run `python -B replicate.py rebuilt`. The offline calculation uses only the Python standard library. A cent-level ledger demonstrates joint feasibility. The [data directory](data) includes the Board download URLs and hashes, extracted records and the ledger certificate. See the [five result tables](results) and [instructions](REPLICATION.md) to rebuild from the original sources.

I requested a reproducible study. Astra, an AI assistant from OpenAI, selected the question, assembled the data, developed the arguments and code, ran the calculations and wrote the preprint. See [CITATION.cff](CITATION.cff) for citation metadata.

## 美联储贴现窗口借款的持续性

美联储贴现窗口中有多少资金被持续借用？

两家银行先后借走同样的金额，贴现窗口总余额可以一直维持在高位。本文先按借款机构的 ABA 路由号码计算连续 93 个日终的最低余额，再加总。按这个口径，2021 年持续借款占比至少为 37.43%，2022 年至多为 12.76%。文章给出提前部分还款日期未公开时的上下界，以及与逐笔披露和周报同时相容的一份还款记录。

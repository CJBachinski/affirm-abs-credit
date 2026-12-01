# Affirm 2026-X2: an independent credit analysis

[![tests](https://github.com/CJBachinski/affirm-abs-credit/actions/workflows/tests.yml/badge.svg)](https://github.com/CJBachinski/affirm-abs-credit/actions/workflows/tests.yml)

*A portfolio project, written as the memo I would hand a credit committee: the deal, the model, how much loss each class can take, and what I would watch.*

**To:** Structured credit committee (hypothetical)<br>
**From:** Chris Bachinski<br>
**Subject:** How much loss can each class of Affirm Asset Securitization Trust 2026-X2 absorb?

> This is an independent student analysis built from public documents: rating-agency presales and press releases, and Affirm's SEC filings. It is not a credit rating and it is not investment advice. I have no connection to Affirm or to any rating agency. The deal is a private (Rule 144A) offering, so I have not seen the offering memorandum, the loan tape or a servicer report. Every number below is generated from the files in `outputs/` by `scripts/build_docs.py`, and every input is listed with its source in [WALKTHROUGH.md](WALKTHROUGH.md). I built this with Claude Code.

## 1. Bottom line

In my model all four classes are repaid in full in the base case, and each one survives the stress S&P applies to its rating. Class A does not lose a dollar until 47.7% of the pool has defaulted, 6.2 times S&P's expected loss. Class D is the thin one. It breaks at 22.4%, 2.9 times expected, and that margin depends on losses being recognised promptly.

| Class | Size | S&P / Fitch / DBRS | Hard credit enhancement | Break-even gross loss | Multiple of S&P base | S&P stress for the rating | Repaid under that stress | Simulated chance of a loss |
|---|---|---|---:|---:|---:|---:|---:|---:|
| A | $356.92 million | AAA (sf) / AAAsf / AAA (sf) | 32.05% | 47.7% | 6.2x | 29.74% (3.86x) | Yes | 0 of 1,000,000 |
| B | $42.02 million | AA (sf) / AAsf / AA (high) (sf) | 24.05% | 40.0% | 5.2x | 24.77% (3.22x) | Yes | 0 of 1,000,000 |
| C | $38.87 million | A (sf) / Asf / A (high) (sf) | 16.65% | 32.7% | 4.2x | 20.63% (2.68x) | Yes | 1 of 1,000,000 |
| D | $55.95 million | BBB (sf) / NRsf / BBB (high) (sf) | 6.00% | 22.4% | 2.9x | 15.77% (2.05x) | Yes | 0.026% (261 of 1,000,000) |

Hard credit enhancement is subordination plus overcollateralization, as a share of the pool. The break-even changes only the default rate; prepayment, recovery and timing stay at the base case. The last column is from the Monte Carlo at the correlation bank regulators use for consumer loans (3.9%). Section 4.6 shows how far it moves.

![Class A breaks at 47.7% gross loss, 6.2 times the base case, against an S&P stress of 29.74%; Class B breaks at 40.0% gross loss, 5.2 times the base case, against an S&P stress of 24.77%; Class C breaks at 32.7% gross loss, 4.2 times the base case, against an S&P stress of 20.63%; Class D breaks at 22.4% gross loss, 2.9 times the base case, against an S&P stress of 15.77%](docs/img/breakeven.svg)

Three things to know before reading further:

1. **These multiples are not the agencies' multiples.** S&P's stress for Class A is 29.74% defaults (3.86 times its base case) together with lower recoveries and merchant returns that Affirm fails to cover. My 6.2 times changes the default rate and nothing else. With S&P's full assumptions run through my model, the four classes break at 1.24 to 1.40 times S&P's own stress default rates. Section 4.3.
2. **Excess spread does most of the work for Class D, and it can leave the deal.** The loans yield 28.55%. After note interest and fees, about 21.4% a year is left over. In any month the overcollateralization target is met, that cash is released to Affirm and cannot come back. Delay the recognition of losses by four months and Class D's break-even falls from 2.9 to 1.9 times. Section 4.5.
3. **The simulated probabilities rest on one thing I cannot test:** that S&P's base case is right on average. Sections 4.6 and 6.

## 2. The deal

Affirm lends to shoppers at checkout and funds those loans through warehouse lines, loan sales and securitizations. Affirm Asset Securitization Trust 2026-X2 closed on 17 November 2026. A pool of $525,271,918 of loans backs $493,760,000 of notes in four classes. The pool is fixed at closing; nothing is added later.

| | |
|---|---|
| Loans | 561,797, average balance $935, largest $23,172 |
| Weighted-average interest rate | 28.55% |
| Weighted-average FICO | 678 |
| Original term | 18, 24, 36 and 48 months; weighted average 23.4 |
| Remaining term, seasoning | 19 months remaining, 4 months old on average |
| Largest merchant | Amazon, 26.9% of the pool |
| S&P base-case cumulative gross loss | 7.70% (Fitch: 7.67%) |

Source: S&P presale, 2 November 2026; Fitch release, 17 November 2026.

The notes are protected in four ways, in the order losses reach them:

- **Excess spread.** The loans earn 28.55%; the notes cost 5.13% of the pool a year and fees 2.04%. The difference, 21.4% a year, absorbs losses first.
- **Overcollateralization.** The pool is $31.5 million larger than the notes (6.00% of the pool). The deal keeps it at 6.0% of the current pool, with a floor of $2,468,800.
- **A reserve account** of $1,234,400, funded at closing.
- **Subordination.** Principal is paid to Class A until it is gone, then B, then C, then D. Losses reach the classes in the opposite order.

### Does my starting point match the presale?

Before running anything I recomputed what the presale states from the inputs I took from it.

| Item | Recomputed from the inputs | As published |
|---|---:|---:|
| Subordination, Class A / B / C / D | 26.05% / 18.05% / 10.65% / 0.00% | 26.05% / 18.05% / 10.65% / 0.00% |
| Hard credit enhancement, A / B / C / D | 32.05% / 24.05% / 16.65% / 6.00% | 32.05% / 24.05% / 16.65% / 6.00% |
| Share of total notes, A / B / C / D | 72.3% / 8.5% / 7.9% / 11.3% | 72.3% / 8.5% / 7.9% / 11.3% |
| Overcollateralization, % of pool | 6.00% | 6.00% |
| Reserve account, % of pool | 0.24% | 0.24% |
| Overcollateralization floor, % of pool | 0.47% | 0.47% |
| Weighted-average original term, months | 23.4 | 23.4 |
| Weighted-average remaining term, months | 19.4 | 19 |
| Fitch's credit enhancement (includes the reserve), A / B / C / D | 32.29% / 24.29% / 16.89% / 6.23% | 32.29% / 24.29% / 16.89% / 6.23% |

Everything ties at the precision the agencies publish. Three small gaps are worth naming:

- The presale's two tables give the pool balance $1 apart. I use the figure in the credit enhancement table.
- S&P's default rates by loan term, weighted by pool share, come to 7.66%; the presale states a base case of "approximately 7.70%". I scale each term bucket by the same 0.6% so the pool reaches 7.70% exactly.
- The presale's balances imply the pool is at 81.9% of its original size. Scheduled payments alone would leave 85.0%. The difference is early repayment (and loans older than the average), which is one reason a prepayment assumption of zero would be wrong.

### The order of payments

Each month's collections are paid out in the order of Table 3 of the presale. The model and the workbook follow it line by line.

| Priority | Payment | In the model |
|---|---|---|
| 1, 2 | Senior fees; servicing and backup servicing | $175,000 a year (the cap); 2.00% of the pool; $2,500 a month |
| 3, 6, 9, 12 | Interest on Class A, B, C, D | Coupons of 5.25%, 5.57%, 5.81% and 6.44% |
| 4, 7, 10, 13 | Each class's balance on the final payment date | 15 October 2031 |
| 5, 8, 11, 14 | Priority principal | If the pool falls below the balance of a class and those senior to it, principal is paid until they are level |
| 15 | Refill the reserve account | Back to $1,234,400 |
| 16 | Regular principal | Pays the notes down to the pool less target overcollateralization, Class A first |
| 17 to 19 | Everything left | Released to Affirm as holder of the residual |

The reserve can be drawn for priorities 1 to 14.

## 3. What was built

| Part | What it is | Where |
|---|---|---|
| Cash-flow model | The pool in four term buckets, month by month, then the payment waterfall. One function runs the base case, a break-even search and a million simulated paths. | `absmodel/engine.py` |
| Workbook | The same model as Excel formulas: 69,826 of them across 11 scenario tabs, with no typed number on a scenario tab. | `workbook/` |
| Monte Carlo | 1,000,000 simulated loss paths through the same waterfall. | `absmodel/montecarlo.py` |
| Filing monitor | An agent that reads Affirm's latest 10-Q, with a separate program that rejects any figure it cannot find in the filing. | `monitor/` |
| Credit memo | Two pages, ending in a view. | [docs/MEMO.md](docs/MEMO.md), [PDF](docs/Affirm_2026-X2_credit_memo.pdf) |
| Walkthrough | Every input with its source, every assumption with its reason, and the ten questions I would expect in an interview. | [WALKTHROUGH.md](WALKTHROUGH.md) |

**Python and Excel agree to the cent.** The workbook is calculated by LibreOffice, not by Python. A test then compares every monthly line on every scenario tab (pool cash flows, each payment priority, each class balance, the reserve) with the Python engine. The largest difference allowed is half a cent, on balances of hundreds of millions of dollars.

## 4. Results

### 4.1 Base case

The base case is S&P's: 7.70% of the pool defaults over its life and 12.0% of each default is recovered over 48 months.

| Class | Balance | Coupon | Repaid in month | Average life, years | Interest received | Unpaid at legal final |
|---|---:|---:|---:|---:|---:|---:|
| A | $356,920,000 | 5.25% | 12 | 0.50 | $9,350,535 | $0 |
| B | $42,020,000 | 5.57% | 14 | 1.08 | $2,538,950 | $0 |
| C | $38,870,000 | 5.81% | 17 | 1.26 | $2,846,794 | $0 |
| D | $55,950,000 | 6.44% | 33 | 1.85 | $6,667,804 | $0 |

![Base case. Class A is repaid in month 12; Class B is repaid in month 14; Class C is repaid in month 17; Class D is repaid in month 33.](docs/img/paydown.svg)

Over the life of the deal the pool collects $114.2 million of interest. After $8.6 million of fees and $21.4 million of note interest, $88.9 million of excess spread is left, 16.9% of the pool, against $40.4 million of defaults. The reserve is never drawn. $81.2 million is released to Affirm, which includes the return of the overcollateralization.

Class D's balance runs to month 33 only because I assume the 10% clean-up call is never used. The pool falls below 10% of its starting size in month 18, and a call then would retire what is left of the notes.

### 4.2 Break-evens

I raise every bucket's default rate by the same multiple until a class is left with unpaid principal or interest at the legal final, and report the last multiple at which it is still whole.

|  | Multiple applied to each bucket's default rate | Break-even gross loss | Multiple of S&P base case | Net of recoveries received |
|---|---:|---:|---:|---:|
| Class A | 8.74x | 47.7% | 6.20x | 42.1% |
| Class B | 6.74x | 40.0% | 5.19x | 35.2% |
| Class C | 5.14x | 32.7% | 4.24x | 28.8% |
| Class D | 3.23x | 22.4% | 2.91x | 19.8% |

Requiring interest to be paid on time every month, as the agencies do, gives the same four break-evens in this model.

### 4.3 S&P's stress scenarios, run through my model

S&P publishes the assumptions behind each rating (Table 5 of the presale) and says every class is paid in full under its own stress. This is the main check on the model: the same inputs should give the same answer.

|  | S&P scenario | Defaults | Recovery | Dilution | Repaid in full in my model | Break-even on S&P's assumptions | Multiple of S&P's stress |
|---|---|---:|---:|---:|---:|---:|---:|
| Class A | 'AAA' | 29.74% | 5.4% | 3.6% | Yes | 41.2% | 1.38x |
| Class B | 'AA' | 24.77% | 6.0% | 3.0% | Yes | 34.6% | 1.40x |
| Class C | 'A' | 20.63% | 6.6% | 2.4% | Yes | 28.5% | 1.38x |
| Class D | 'BBB' | 15.77% | 7.2% | 1.8% | Yes | 19.5% | 1.24x |

All four classes are repaid, with interest on time. S&P also says Class A is repaid in under 12 months in its 'BBB' scenario; in my model it is repaid in month 11.

Two parts of S&P's stress are not in my model. S&P defers payments on 1.0% of the pool for three months, and it runs fast and slow default curves that it does not publish. My own back-loaded sensitivity (section 4.4) suggests a slow curve would be harder on Class D than the flat rate I use. So the cushions in the last column are best read as upper bounds.

### 4.4 Sensitivities

Each row re-solves the base case to the same 7.70% and then finds the break-evens again. The figures are multiples of the base-case loss.

| Case | Class A | Class B | Class C | Class D |
|---|---:|---:|---:|---:|
| Base case | 6.20x | 5.19x | 4.24x | 2.91x |
| Prepayment 10% a year | 6.31x | 5.31x | 4.37x | 3.04x |
| Prepayment 30% a year | 6.08x | 5.07x | 4.11x | 2.78x |
| No recoveries | 5.50x | 4.59x | 3.68x | 2.65x |
| Returns of 1.2% of the pool, not covered by Affirm | 6.02x | 5.01x | 4.06x | 2.73x |
| Front-loaded defaults | 6.15x | 5.16x | 4.21x | 2.87x |
| Back-loaded defaults | 6.25x | 5.24x | 4.30x | 2.62x |
| 120-day charge-off lag from a fully current pool | 5.26x | 4.22x | 3.26x | 1.93x |

The senior classes barely move. Class D is sensitive to anything that changes when cash arrives relative to losses: faster prepayment, later defaults and, most of all, later recognition of losses.

### 4.5 What did not reconcile at first

My first version did not agree with the presale, and working out why taught me more about the deal than anything else here.

Affirm charges a loan off when it is 120 days past due. So I had each defaulting loan stop paying, sit in the pool for four months, and only then be written off. In that version Class D lost $12.7 million under S&P's 'BBB' stress, a scenario S&P says it survives.

The cash accounting tied to the cent, so it was not an arithmetic error. The cause was timing. While a delinquent loan still counts in the pool balance, the overcollateralization test is met and excess spread is released. In those first four months $29.6 million left the deal before a single loss was recognised. Using the same delayed cash flows but recognising each loss when the loan stops paying, Class D lost nothing.

An agency default curve charges a loan off in the month it defaults, and that reading reproduces S&P's results, so it is my base case. I kept the 120-day version as the last row of the sensitivity table and as the `Lag_BBB` tab of the workbook, because I cannot tell from public documents how much of that leak the deal's definitions prevent. It is the first thing I would look for in a servicer report: how many loans are delinquent but not yet charged off, and whether excess spread is still being released.

### 4.6 Monte Carlo

The break-evens say how much loss each class can take. The simulation asks how likely that much loss is.

Each of 1,000,000 paths draws one number for the state of the economy. That number moves every term bucket's lifetime default rate together, through the one-factor model that bank capital rules are built on, and the resulting defaults go through the same waterfall as the base case. With 561,797 loans the luck of individual borrowers averages out to about 0.04% of the pool, against 2.9% from the common factor, so only the common factor is simulated.

The assumption that matters is the correlation: how strongly borrowers default together. I have no data on Affirm's loans through a recession, so I show four values.

| Correlation | Where it comes from | Loss in the worst 1 in 100 | Worst 1 in 1,000 | Class D impaired | Class C | Class B | Class A |
|---|---|---:|---:|---:|---:|---:|---:|
| 3.9% | Basel 'other retail' formula | 16.2% | 20.2% | 0.026% (261 of 1,000,000) | 1 of 1,000,000 | 0 of 1,000,000 | 0 of 1,000,000 |
| 2.9% | Fitted to bank consumer-loan charge-offs, 1985 to 2026 | 14.9% | 18.2% | 0.004% (43 of 1,000,000) | 0 of 1,000,000 | 0 of 1,000,000 | 0 of 1,000,000 |
| 7.8% | Twice the Basel figure | 20.9% | 27.8% | 0.613% (6,133 of 1,000,000) | 0.018% (177 of 1,000,000) | 0.002% (15 of 1,000,000) | 1 of 1,000,000 |
| 15.0% | Basel residential-mortgage correlation | 28.4% | 40.2% | 3.009% (30,090 of 1,000,000) | 0.455% (4,552 of 1,000,000) | 0.103% (1,030 of 1,000,000) | 0.019% (195 of 1,000,000) |

![Histogram of 1,000,000 simulated lifetime gross loss rates, mean 7.70%, 99th percentile 16.2%. Class D breaks at 22.4%; 261 paths lie beyond it.](docs/img/loss_distribution.svg)

The simulation agrees with the break-evens. In the first row, the worst simulated path that left Class D whole had pool losses of 22.41% and the mildest path that impaired it had 22.41%. The break-even from section 4.2 is 22.41%.

It also agrees with a formula. A class is impaired when the economy number falls below a threshold, so the probability can be worked out without simulating anything. For Class D in the first row the formula gives 0.026% and the simulation 0.026%.

What neither check covers is a base case that is simply too low. Fitch's own sensitivity analysis raises its base case by 10%, 25% and 50%, so I did the same. These figures come from the formula, not from new simulations, which is why the first row differs slightly from the table above.

| True expected loss | Lifetime defaults | Class D impaired, correlation 3.9% | Class D, correlation 7.8% | Class C, correlation 3.9% | Class C, correlation 7.8% |
|---|---:|---:|---:|---:|---:|
| As published | 7.70% | 0.026% | 0.608% | under 1 in a million | 0.018% |
| 10% higher | 8.47% | 0.067% | 1.01% | 0.0001% | 0.035% |
| 25% higher | 9.62% | 0.224% | 1.93% | 0.0006% | 0.087% |
| 50% higher | 11.55% | 1.05% | 4.58% | 0.0058% | 0.291% |

I would not read 0.026% as a measurement. If S&P's base case is right on average and consumer defaults are about as correlated as regulators assume, Class D is well protected. The table shows how fast that changes when either one is off.

## 5. Filing monitor

A pool like this is a sample of Affirm's lending, and the notes depend on Affirm as servicer, so Affirm's own numbers are worth watching. The monitor reads the latest 10-Q or 10-K and pulls out 21 funding and credit figures.

The model does the reading. It has two tools, both read-only: search the filing, and read lines of it. It hands in each figure with the exact text that states it. A separate program then checks every figure: the quote must appear in the filing word for word, the number must be printed inside the quote, and so must the unit. A figure that fails is rejected and never reaches the comparison.

Run on the 10-Q for 30 September 2026 and the 10-K for 30 June 2026 with Claude Opus 5.5:

| | |
|---|---|
| Figures requested | 39 |
| Proposed by the model | 39 |
| Accepted by the quote check | 39 |
| Rejected | 0 |
| Accepted figures that also pass against the copies fetched directly from the SEC | 39 of 39 |
| Prior-quarter figures from the 10-K that are also printed in the 10-Q | 9 of 11 |
| Model turns | 18 |
| API cost | $0.37 |

The model made no mistake the check could catch on this run, so the tests supply the mistakes: stand-in models that invent a quote, cite a real quote with a different number, transpose two digits, reword the text, change the unit, or obey an instruction planted in the filing. Each is rejected.

What changed in the quarter, for the figures that bear on this deal:

| Figure | Now | Before | Change | Compared | Flagged |
|---|---:|---:|---:|---:|---:|
| Borrowing capacity: warehouse facilities, variable funding notes, repurchase agreements and securitization notes | $15.09 billion | $14.01 billion | +7.7% | quarter over quarter |  |
| Principal outstanding on those facilities and notes | $9.18 billion | $8.71 billion | +5.4% | quarter over quarter |  |
| Available funding debt capacity | $5.90 billion | $5.30 billion | +11.3% | quarter over quarter | Yes |
| Notes issued by securitization trusts (balance sheet) | $6.22 billion | $5.33 billion | +16.7% | quarter over quarter | Yes |
| Funding debt (balance sheet) | $2.90 billion | $3.33 billion | -12.9% | quarter over quarter | Yes |
| Securitization notes as a share of securitization notes plus funding debt | 68.17% | 61.53% | +6.64 pts | quarter over quarter | Yes |
| Loans held by third-party investors and off-balance-sheet securitizations | $10.80 billion | $10.00 billion | +8.0% | quarter over quarter |  |
| Loans held for investment, excluding accrued interest | $10.01 billion | $9.47 billion | +5.8% | quarter over quarter |  |
| Loans 30 or more days past due, % of loans held for investment | 2.95% | 2.51% | +0.44 pts | quarter over quarter | Yes |
| Allowance for credit losses, % of loans held for investment | 6.35% | 5.95% | +0.40 pts | quarter over quarter | Yes |
| Net charge-offs for the quarter | $178.8 million | n/a | n/a |  |  |
| Provision for credit losses for the quarter | $259.4 million | $162.8 million | +59.4% | year over year | Yes |
| Volume of loan modifications in the quarter | 0.17% | 0.12% | +0.05 pts | year over year | Yes |

The full report with every quote is in [outputs/monitor/2026-09-30/report.md](outputs/monitor/2026-09-30/report.md).

On credit, loans 30 or more days past due rose from 2.51% to 2.95% of loans held for investment in one quarter, and the allowance from 5.95% to 6.35%. Affirm says its delinquencies are seasonally lowest in the quarters ending in March and June, so part of that rise is the calendar. The same quarter a year earlier would be the fair comparison, and it is not in these two filings.

On funding, securitization notes rose to $6.22 billion, which is 68% of securitization notes plus funding debt, up from 62%. Affirm relied more on this market at the end of the quarter than at the start.

The monitor flagged 17 of 24 comparisons, which is too many to be useful. I set the thresholds before the run, and they suit a lender that is not growing. Affirm's loans grew 5.8% in the quarter and several funding balances moved by more than the 10% threshold. The next version should flag rates and shares instead of dollar balances.

## 6. What this cannot show

- I have no loan tape, no offering memorandum and no servicer reports. The pool here is four term buckets at one interest rate. A real pool has a spread of rates, ages and credit grades, and the documents may contain triggers the presale does not describe.
- The base case is S&P's. I did not estimate 7.70%; I took it and asked what follows. Fitch's release for this deal says defaults rose in the 2025 vintages and that early 2026 vintages show a similar trend.
- A break-even moves one thing at a time. Real stress moves defaults, recoveries, prepayment and timing together. Section 4.3 is the closest this gets to a joint stress, and the assumptions there are S&P's.
- Timing is the weak point. The gap between the base case and the 120-day version in section 4.5 is larger than every other sensitivity, and public documents do not settle which is closer to the deal.
- The tail of the simulation is an assumption. The shape of the loss distribution comes from one formula and one correlation, and neither has been tested on Affirm's loans through a downturn. That data does not exist yet.
- One earlier deal is not a track record. A Morningstar DBRS release shows Affirm's 2024-X1 trust paid down to 1.81% of its pool with cumulative net losses of 6.00%, against DBRS's initial expectation of 7.10%. That is one pool in a mild economy.
- The quote check proves a number is in the filing where the model says it is. It cannot prove the model chose the right row or column, so I checked all 39 accepted figures against the filings by hand for this run.

## 7. Run it

```bash
uv sync
uv run pytest -q                                  # no API key and no LibreOffice needed
uv run python scripts/build_all.py                # rebuild every output, the workbook, the charts and these documents
uv run python scripts/build_docs.py --check       # fail if any document or chart is out of date
uv run python scripts/run_monitor.py --recheck 2026-09-30   # re-check the saved monitor run's quotes
```

`build_all.py` needs LibreOffice (`soffice`) to calculate the workbook. It does not call a model: the monitor's saved run is re-checked, not re-run.

The model read a markdown copy of each filing. The same filings were later fetched straight from EDGAR with `--fetch`, and every accepted quote is re-checked against those copies too.

A fresh monitor run needs an Anthropic API key in the environment, and a live fetch from EDGAR needs `SEC_USER_AGENT` set to your name and email, which the SEC asks of automated clients. I keep the key in a secrets manager and inject it per command:

```bash
doppler run --only-secrets ANTHROPIC_API_KEY -- uv run python scripts/run_monitor.py \
    --name my-run --current afrm-10q-2026-09-30.md --previous afrm-10k-2026-06-30.md
```

| Where | What |
|---|---|
| `data/` | Sourced inputs (`deal.json`), assumptions (`assumptions.json`), the source list, Fed charge-off history, and the two filings |
| `absmodel/` | Engine, calibration and break-evens, Monte Carlo, workbook builder, charts |
| `monitor/` | Filing reader, agent, quote check, comparison, EDGAR fetch |
| `outputs/` | Every saved result the documents are built from |
| `workbook/` | The Excel model |
| `docs/` | Credit memo, charts, and the templates these documents are generated from |
| `tests/` | Tests for every part; the workbook and monitor tests read saved results, so they run anywhere |

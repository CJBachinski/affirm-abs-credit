# Affirm 2026-X2: an independent credit analysis

[![tests](https://github.com/CJBachinski/affirm-abs-credit/actions/workflows/tests.yml/badge.svg)](https://github.com/CJBachinski/affirm-abs-credit/actions/workflows/tests.yml)

*A portfolio project, written as the memo I would hand a credit committee: the deal, the model, how much loss each class can take, and what I would watch.*

**To:** Structured credit committee (hypothetical)<br>
**From:** Chris Bachinski<br>
**Subject:** How much loss can each class of {{deal.name}} absorb?

> This is an independent student analysis built from public documents: rating-agency presales and press releases, and Affirm's SEC filings. It is not a credit rating and it is not investment advice. I have no connection to Affirm or to any rating agency. The deal is a private (Rule 144A) offering, so I have not seen the offering memorandum, the loan tape or a servicer report. Every number below is generated from the files in `outputs/` by `scripts/build_docs.py`, and every input is listed with its source in [WALKTHROUGH.md](WALKTHROUGH.md). I built this with Claude Code.

## 1. Bottom line

In my model all four classes are repaid in full in the base case, and each one survives the stress S&P applies to its rating. Class A does not lose a dollar until {{be.A.cgl}} of the pool has defaulted, {{be.A.mult}} times S&P's expected loss. Class D is the thin one. It breaks at {{be.D.cgl}}, {{be.D.mult}} times expected, and that margin depends on losses being recognised promptly.

{{table.bottom_line}}

Hard credit enhancement is subordination plus overcollateralization, as a share of the pool. The break-even changes only the default rate; prepayment, recovery and timing stay at the base case. The last column is from the Monte Carlo at the correlation bank regulators use for consumer loans ({{mc.rho_basel}}). Section 4.6 shows how far it moves.

![{{chart.breakeven_alt}}](docs/img/breakeven.svg)

Three things to know before reading further:

1. **These multiples are not the agencies' multiples.** S&P's stress for Class A is {{sp.A.cdr}} defaults ({{sp.A.mult}} times its base case) together with lower recoveries and merchant returns that Affirm fails to cover. My {{be.A.mult}} times changes the default rate and nothing else. With S&P's full assumptions run through my model, the four classes break at {{sp.cushion_range}} times S&P's own stress default rates. Section 4.3.
2. **Excess spread does most of the work for Class D, and it can leave the deal.** The loans yield {{pool.rate}}. After note interest and fees, about {{xs.annual}} a year is left over. In any month the overcollateralization target is met, that cash is released to Affirm and cannot come back. Delay the recognition of losses by {{lag.months_word}} months and Class D's break-even falls from {{be.D.mult}} to {{sens.chargeoff_lag.D}} times. Section 4.5.
3. **The simulated probabilities rest on one thing I cannot test:** that S&P's base case is right on average. Sections 4.6 and 6.

## 2. The deal

Affirm lends to shoppers at checkout and funds those loans through warehouse lines, loan sales and securitizations. {{deal.name}} closed on {{deal.closing}}. A pool of {{pool.balance}} of loans backs {{notes.total}} of notes in four classes. The pool is fixed at closing; nothing is added later.

| | |
|---|---|
| Loans | {{pool.loans}}, average balance {{pool.avg}}, largest {{pool.max}} |
| Weighted-average interest rate | {{pool.rate}} |
| Weighted-average FICO | {{pool.fico}} |
| Original term | {{pool.terms}} months; weighted average {{pool.orig_term}} |
| Remaining term, seasoning | {{pool.rem}} months remaining, {{pool.seasoning}} months old on average |
| Largest merchant | Amazon, {{pool.amazon}} of the pool |
| S&P base-case cumulative gross loss | {{base.loss}} (Fitch: {{fitch.base}}) |

Source: S&P presale, {{src.presale_date}}; Fitch release, {{src.fitch_date}}.

The notes are protected in four ways, in the order losses reach them:

- **Excess spread.** The loans earn {{pool.rate}}; the notes cost {{xs.note_cost}} of the pool a year and fees {{xs.fees}}. The difference, {{xs.annual}} a year, absorbs losses first.
- **Overcollateralization.** The pool is {{oc.amount}} larger than the notes ({{oc.pct}} of the pool). The deal keeps it at {{oc.target}} of the current pool, with a floor of {{oc.floor}}.
- **A reserve account** of {{reserve.amount}}, funded at closing.
- **Subordination.** Principal is paid to Class A until it is gone, then B, then C, then D. Losses reach the classes in the opposite order.

### Does my starting point match the presale?

Before running anything I recomputed what the presale states from the inputs I took from it.

{{table.recon}}

Everything ties at the precision the agencies publish. Three small gaps are worth naming:

- The presale's two tables give the pool balance {{recon.pool_gap}} apart. I use the figure in the credit enhancement table.
- S&P's default rates by loan term, weighted by pool share, come to {{recon.weighted_cedr}}; the presale states a base case of "approximately {{base.loss}}". I scale each term bucket by the same {{recon.cedr_scale}} so the pool reaches {{base.loss}} exactly.
- The presale's balances imply the pool is at {{recon.factor_stated}} of its original size. Scheduled payments alone would leave {{recon.factor_sched}}. The difference is early repayment (and loans older than the average), which is one reason a prepayment assumption of zero would be wrong.

### The order of payments

Each month's collections are paid out in the order of Table 3 of the presale. The model and the workbook follow it line by line.

| Priority | Payment | In the model |
|---|---|---|
| 1, 2 | Senior fees; servicing and backup servicing | {{fee.senior}} a year (the cap); {{fee.servicing}} of the pool; {{fee.backup}} a month |
| 3, 6, 9, 12 | Interest on Class A, B, C, D | Coupons of {{notes.coupons}} |
| 4, 7, 10, 13 | Each class's balance on the final payment date | {{deal.final}} |
| 5, 8, 11, 14 | Priority principal | If the pool falls below the balance of a class and those senior to it, principal is paid until they are level |
| 15 | Refill the reserve account | Back to {{reserve.amount}} |
| 16 | Regular principal | Pays the notes down to the pool less target overcollateralization, Class A first |
| 17 to 19 | Everything left | Released to Affirm as holder of the residual |

The reserve can be drawn for priorities 1 to 14.

## 3. What was built

| Part | What it is | Where |
|---|---|---|
| Cash-flow model | The pool in four term buckets, month by month, then the payment waterfall. One function runs the base case, a break-even search and a million simulated paths. | `absmodel/engine.py` |
| Workbook | The same model as Excel formulas: {{wb.formulas}} of them across {{wb.scenarios}} scenario tabs, with no typed number on a scenario tab. | `workbook/` |
| Monte Carlo | {{mc.paths}} simulated loss paths through the same waterfall. | `absmodel/montecarlo.py` |
| Filing monitor | An agent that reads Affirm's latest 10-Q, with a separate program that rejects any figure it cannot find in the filing. | `monitor/` |
| Credit memo | Two pages, ending in a view. | [docs/MEMO.md](docs/MEMO.md), [PDF](docs/Affirm_2026-X2_credit_memo.pdf) |
| Walkthrough | Every input with its source, every assumption with its reason, and the ten questions I would expect in an interview. | [WALKTHROUGH.md](WALKTHROUGH.md) |

**Python and Excel agree to the cent.** The workbook is calculated by LibreOffice, not by Python. A test then compares every monthly line on every scenario tab (pool cash flows, each payment priority, each class balance, the reserve) with the Python engine. The largest difference allowed is half a cent, on balances of hundreds of millions of dollars.

## 4. Results

### 4.1 Base case

The base case is S&P's: {{base.loss}} of the pool defaults over its life and {{base.recovery}} of each default is recovered over {{base.recovery_months}} months.

{{table.base}}

![{{chart.paydown_alt}}](docs/img/paydown.svg)

Over the life of the deal the pool collects {{base.interest}} of interest. After {{base.fees}} of fees and {{base.note_interest}} of note interest, {{base.excess}} of excess spread is left, {{base.excess_pct}} of the pool, against {{base.gross_loss}} of defaults. The reserve is never drawn. {{base.residual}} is released to Affirm, which includes the return of the overcollateralization.

Class D's balance runs to month {{base.D.payoff}} only because I assume the {{deal.call_pct}} clean-up call is never used. The pool falls below {{deal.call_pct}} of its starting size in month {{base.call_month}}, and a call then would retire what is left of the notes.

### 4.2 Break-evens

I raise every bucket's default rate by the same multiple until a class is left with unpaid principal or interest at the legal final, and report the last multiple at which it is still whole.

{{table.breakeven}}

Requiring interest to be paid on time every month, as the agencies do, gives the same four break-evens in this model.

### 4.3 S&P's stress scenarios, run through my model

S&P publishes the assumptions behind each rating (Table 5 of the presale) and says every class is paid in full under its own stress. This is the main check on the model: the same inputs should give the same answer.

{{table.sp_stress}}

All four classes are repaid, with interest on time. S&P also says Class A is repaid in under {{sp.a_months}} months in its 'BBB' scenario; in my model it is repaid in month {{sp.D.a_payoff}}.

Two parts of S&P's stress are not in my model. S&P defers payments on {{sp.mod_pct}} of the pool for {{sp.mod_months}} months, and it runs fast and slow default curves that it does not publish. My own back-loaded sensitivity (section 4.4) suggests a slow curve would be harder on Class D than the flat rate I use. So the cushions in the last column are best read as upper bounds.

### 4.4 Sensitivities

Each row re-solves the base case to the same {{base.loss}} and then finds the break-evens again. The figures are multiples of the base-case loss.

{{table.sensitivity}}

The senior classes barely move. Class D is sensitive to anything that changes when cash arrives relative to losses: faster prepayment, later defaults and, most of all, later recognition of losses.

### 4.5 What did not reconcile at first

My first version did not agree with the presale, and working out why taught me more about the deal than anything else here.

Affirm charges a loan off when it is {{lag.days}} days past due. So I had each defaulting loan stop paying, sit in the pool for {{lag.months_word}} months, and only then be written off. In that version Class D lost {{lag.d_loss}} under S&P's 'BBB' stress, a scenario S&P says it survives.

The cash accounting tied to the cent, so it was not an arithmetic error. The cause was timing. While a delinquent loan still counts in the pool balance, the overcollateralization test is met and excess spread is released. In those first {{lag.months_word}} months {{lag.released}} left the deal before a single loss was recognised. Using the same delayed cash flows but recognising each loss when the loan stops paying, Class D lost nothing.

An agency default curve charges a loan off in the month it defaults, and that reading reproduces S&P's results, so it is my base case. I kept the {{lag.days}}-day version as the last row of the sensitivity table and as the `Lag_BBB` tab of the workbook, because I cannot tell from public documents how much of that leak the deal's definitions prevent. It is the first thing I would look for in a servicer report: how many loans are delinquent but not yet charged off, and whether excess spread is still being released.

### 4.6 Monte Carlo

The break-evens say how much loss each class can take. The simulation asks how likely that much loss is.

Each of {{mc.paths}} paths draws one number for the state of the economy. That number moves every term bucket's lifetime default rate together, through the one-factor model that bank capital rules are built on, and the resulting defaults go through the same waterfall as the base case. With {{pool.loans}} loans the luck of individual borrowers averages out to about {{mc.idio_sd}} of the pool, against {{mc.sys_sd}} from the common factor, so only the common factor is simulated.

The assumption that matters is the correlation: how strongly borrowers default together. I have no data on Affirm's loans through a recession, so I show four values.

{{table.montecarlo}}

![{{chart.distribution_alt}}](docs/img/loss_distribution.svg)

The simulation agrees with the break-evens. In the first row, the worst simulated path that left Class D whole had pool losses of {{mc.d_highest_clean}} and the mildest path that impaired it had {{mc.d_lowest_hit}}. The break-even from section 4.2 is {{be.D.cgl2}}.

It also agrees with a formula. A class is impaired when the economy number falls below a threshold, so the probability can be worked out without simulating anything. For Class D in the first row the formula gives {{mc.d_analytic}} and the simulation {{mc.d_prob}}.

What neither check covers is a base case that is simply too low. Fitch's own sensitivity analysis raises its base case by {{mc.fitch_steps}}, so I did the same. These figures come from the formula, not from new simulations, which is why the first row differs slightly from the table above.

{{table.base_error}}

I would not read {{mc.d_prob}} as a measurement. If S&P's base case is right on average and consumer defaults are about as correlated as regulators assume, Class D is well protected. The table shows how fast that changes when either one is off.

## 5. Filing monitor

A pool like this is a sample of Affirm's lending, and the notes depend on Affirm as servicer, so Affirm's own numbers are worth watching. The monitor reads the latest 10-Q or 10-K and pulls out {{mon.metric_count}} funding and credit figures.

The model does the reading. It has two tools, both read-only: search the filing, and read lines of it. It hands in each figure with the exact text that states it. A separate program then checks every figure: the quote must appear in the filing word for word, the number must be printed inside the quote, and so must the unit. A figure that fails is rejected and never reaches the comparison.

Run on the 10-Q for {{mon.current_period}} and the 10-K for {{mon.previous_period}} with {{mon.model}}:

| | |
|---|---|
| Figures requested | {{mon.requested}} |
| Proposed by the model | {{mon.proposed}} |
| Accepted by the quote check | {{mon.accepted}} |
| Rejected | {{mon.rejected}} |
| Accepted figures that also pass against the copies fetched directly from the SEC | {{mon.sec_found}} of {{mon.sec_checked}} |
| Prior-quarter figures from the 10-K that are also printed in the 10-Q | {{mon.cross_found}} of {{mon.cross_tried}} |
| Model turns | {{mon.turns}} |
| API cost | {{mon.cost}} |

The model made no mistake the check could catch on this run, so the tests supply the mistakes: stand-in models that invent a quote, cite a real quote with a different number, transpose two digits, reword the text, change the unit, or obey an instruction planted in the filing. Each is rejected.

What changed in the quarter, for the figures that bear on this deal:

{{table.monitor}}

The full report with every quote is in [outputs/monitor/{{mon.name}}/report.md](outputs/monitor/{{mon.name}}/report.md).

On credit, loans {{mon.dq_days}} or more days past due rose from {{mon.dq_prev}} to {{mon.dq_now}} of loans held for investment in one quarter, and the allowance from {{mon.allow_prev}} to {{mon.allow_now}}. Affirm says its delinquencies are seasonally lowest in the quarters ending in March and June, so part of that rise is the calendar. The same quarter a year earlier would be the fair comparison, and it is not in these two filings.

On funding, securitization notes rose to {{mon.sec_now}}, which is {{mon.sec_share_now}} of securitization notes plus funding debt, up from {{mon.sec_share_prev}}. Affirm relied more on this market at the end of the quarter than at the start.

The monitor flagged {{mon.flags}} of {{mon.compared}} comparisons, which is too many to be useful. I set the thresholds before the run, and they suit a lender that is not growing. Affirm's loans grew {{mon.loan_growth}} in the quarter and several funding balances moved by more than the {{mon.amount_rule}} threshold. The next version should flag rates and shares instead of dollar balances.

## 6. What this cannot show

- I have no loan tape, no offering memorandum and no servicer reports. The pool here is four term buckets at one interest rate. A real pool has a spread of rates, ages and credit grades, and the documents may contain triggers the presale does not describe.
- The base case is S&P's. I did not estimate {{base.loss}}; I took it and asked what follows. Fitch's release for this deal says defaults rose in the {{ctx.vintage_up}} vintages and that early {{ctx.vintage_next}} vintages show a similar trend.
- A break-even moves one thing at a time. Real stress moves defaults, recoveries, prepayment and timing together. Section 4.3 is the closest this gets to a joint stress, and the assumptions there are S&P's.
- Timing is the weak point. The gap between the base case and the {{lag.days}}-day version in section 4.5 is larger than every other sensitivity, and public documents do not settle which is closer to the deal.
- The tail of the simulation is an assumption. The shape of the loss distribution comes from one formula and one correlation, and neither has been tested on Affirm's loans through a downturn. That data does not exist yet.
- One earlier deal is not a track record. A Morningstar DBRS release shows Affirm's 2024-X1 trust paid down to {{ctx.x1_factor}} of its pool with cumulative net losses of {{ctx.x1_cnl}}, against DBRS's initial expectation of {{ctx.x1_base}}. That is one pool in a mild economy.
- The quote check proves a number is in the filing where the model says it is. It cannot prove the model chose the right row or column, so I checked all {{mon.accepted}} accepted figures against the filings by hand for this run.

## 7. Run it

```bash
uv sync
uv run pytest -q                                  # no API key and no LibreOffice needed
uv run python scripts/build_all.py                # rebuild every output, the workbook, the charts and these documents
uv run python scripts/build_docs.py --check       # fail if any document or chart is out of date
uv run python scripts/run_monitor.py --recheck {{mon.name}}   # re-check the saved monitor run's quotes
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

# Walkthrough

This file is for walking someone through the analysis: where every input came from, what I assumed and why, how to trace any number back to its source, and the ten questions I would expect from someone at a rating agency or at Affirm. Like the README, it is generated from the saved outputs by `scripts/build_docs.py`.

This is an independent student analysis. It is not a credit rating.

## Part 1. Sources

Public pages only. Where a fuller document sits behind a login, I used the open page and say so.

{{table.sources}}

Not used, because they need a login or a paid plan: Fitch's and Morningstar DBRS's full presale reports for this deal, and Finsight's pricing pages. Nothing was registered for and no terms were accepted.

## Part 2. Inputs taken from those sources

Every figure in `data/deal.json`, with where it appears. The model reads this file and nothing else for sourced inputs.

{{table.inputs}}

## Part 3. Assumptions

Everything the public documents do not state. Each is in `data/assumptions.json`; the text below is that file.

{{list.assumptions}}

The other reading of the reserve account (it cannot pay the fourth-priority principal) moves the break-even of every class by less than {{recon.reserve_gap}} of the pool.

## Part 4. Tracing a number

Every figure in the README and the memo takes the same path:

1. `data/deal.json` and `data/assumptions.json` hold the inputs.
2. `scripts/run_model.py` runs the engine and saves `outputs/model.json`, `outputs/base_cashflows.csv` and `outputs/montecarlo.json`.
3. `scripts/build_workbook.py` writes the same model as Excel formulas, and LibreOffice calculates it.
4. `scripts/build_docs.py` fills the templates in `docs/templates/` from the saved outputs. It has no numbers of its own, and a test fails if a template contains a typed figure.

Some worked examples:

{{table.trace}}

## Part 5. Ten questions

### 1. Walk me through the waterfall.

Each month the pool's collections (interest, principal and recoveries) are paid out in a fixed order. Fees come first: up to {{fee.senior}} a year of trustee-type fees, then servicing at {{fee.servicing}} of the pool and {{fee.backup}} a month for the backup servicer. Then Class A interest. Then a test: if the pool has fallen below the Class A balance, principal is paid to Class A until they are level. The same pair of steps repeats for B, C and D: interest, then principal if the pool has fallen below that class and everything senior to it. Those are priorities 1 to 14, and the {{reserve.amount}} reserve account can be drawn to pay any of them.

After that the reserve is refilled, and then comes the step that matters most in normal times: principal is paid, Class A first, until the notes equal the pool less the target overcollateralization, which is {{oc.target}} of the current pool with a floor of {{oc.floor}}. Whatever is left goes to Affirm. In the base case that residual is {{base.residual}} over the life of the deal.

### 2. What is your base case, and where does it come from?

It is S&P's, not mine: {{base.loss}} of the cutoff pool balance defaults over the life of the deal, and {{base.recovery}} of each default is recovered over {{base.recovery_months}} months. Fitch's base case for the same pool is {{fitch.base}}. S&P publishes its expected default rate for each loan term, and I calibrate each term bucket to its own rate: {{calib.targets}} for the {{pool.terms}}-month loans. Those rates weight to {{recon.weighted_cedr}}, so I scale them by {{recon.cedr_scale}} to reach the stated {{base.loss}}. That gives monthly default rates equivalent to {{calib.annual}} a year.

### 3. How much loss can each class take, and how did you find it?

I multiply every bucket's default rate by the same factor and raise it until the class has unpaid principal or interest on {{deal.final}}. The search narrows the factor until it cannot be narrowed further, and a test confirms the class is whole at the reported multiple and impaired one ten-thousandth above it.

{{table.breakeven}}

### 4. Fitch stresses its base case {{fitch.aaa_mult}} times for a AAA and S&P {{sp.A.mult}} times. Why are yours higher?

They measure different things. An agency multiple is a stress the class must survive with room to spare, and it comes with other stresses applied at once. S&P's AAA scenario is {{sp.A.cdr}} defaults with recoveries cut to {{sp.A.rec}} and {{sp.A.dil}} of the pool lost to merchant returns. My break-even is the point of failure when only defaults move. When I run S&P's full AAA assumptions, Class A breaks at {{sp.A.be}}, which is {{sp.A.cushion}} times S&P's stress, not {{be.A.mult}} times the base. The like-for-like figures are in the last column of this table:

{{table.sp_stress}}

### 5. What is excess spread worth here, and why can't you rely on it?

At closing the loans yield {{pool.rate}}, the notes cost {{xs.note_cost}} of the pool, and fees cost {{xs.fees}}, which leaves {{xs.annual}} a year. Over the base case that adds up to {{base.excess}}, {{base.excess_pct}} of the pool, about {{base.excess_x}} times the expected defaults.

I would not rely on all of it. It shrinks as loans default or prepay, since a loan that is gone pays no interest, and the pool is short, so there are few months to earn it. It is also "use it or lose it": in any month the overcollateralization target is met, the surplus is released to Affirm. Section 4.5 of the README is what happens when that release runs ahead of the losses.

### 6. What did not reconcile, and what did you do about it?

My first version had Class D losing {{lag.d_loss}} under S&P's 'BBB' stress, which S&P says it survives. I checked the arithmetic first: cash in equals cash out to the cent at every stress level, so it was not a leak. Then I looked at which classes failed (only D) and when the cash left. I had delayed every charge-off by {{lag.months_word}} months, because Affirm writes loans off at {{lag.days}} days past due. In those months no loss was recognised, the overcollateralization test passed, and {{lag.released}} of excess spread was released. With losses recognised in the month of default, Class D loses nothing and Class A is repaid in month {{sp.D.a_payoff}}, in line with S&P's statement that it takes under {{sp.a_months}} months.

So I changed the base case to match how an agency curve works, kept the delayed version as a sensitivity, and wrote a test that fails if the delayed version ever starts reconciling, so the finding cannot quietly disappear.

### 7. How did you time defaults and prepayments, and how much does it matter?

Defaults: a constant monthly rate on the loans still paying, by term bucket. S&P used fast and slow curves but does not publish them. Prepayment: {{base.cpr}} a year, the only figure S&P publishes, which it describes as deliberately high.

{{table.sensitivity}}

Timing barely moves the senior classes. For Class D, back-loading defaults costs {{sens.back_loaded.D_drop}} of a multiple and the {{lag.days}}-day lag costs {{sens.chargeoff_lag.D_drop}}.

### 8. How does the Monte Carlo work, and why should I believe the answer?

One random number per path stands for the economy. It shifts every bucket's lifetime default rate through the Vasicek formula, with S&P's rate as the average and an asset correlation of {{mc.rho_basel}}, which is what the Basel formula for unsecured consumer loans gives at this default rate. The defaults then run through the same waterfall as everything else. I ran {{mc.paths}} paths.

The mechanics check out. The simulation's mean loss is {{mc.mean}} against a base case of {{base.loss}}, the paths that impair Class D are the ones with losses above its break-even, and a closed-form calculation gives {{mc.d_analytic}} against the simulated {{mc.d_prob}}.

The number itself is another matter. {{mc.d_prob}} depends on the correlation, which I cannot measure for Affirm. Fitting the same model to {{mc.fred_years}} years of bank consumer-loan charge-offs gives {{mc.rho_fred}}; at {{mc.rho_double}} the chance of a Class D loss is {{mc.double.d_prob}}, and at the mortgage figure of {{mc.rho_mortgage}} it is {{mc.mortgage.d_prob}}. It also assumes the base case is right, and a base case {{mc.error_big}} too low takes it to {{mc.error_big_d}}.

### 9. What is the biggest risk to Class D, and what would you watch?

Timing of loss recognition, for the reason in question 6. I would want the servicer report's count of loans delinquent but not charged off, next to the cash released to the residual each month.

After that, the base case. Affirm's latest 10-Q shows loans {{mon.dq_days}} or more days past due at {{mon.dq_now}} of loans held for investment, up from {{mon.dq_prev}} a quarter earlier, and an allowance of {{mon.allow_now}}. Some of the rise is seasonal, by Affirm's own description. Fitch says recent vintages are defaulting more than the ones before them.

Then there is concentration and legal structure. Amazon purchases are {{pool.amazon}} of the pool, and the loans are originated by partner banks, which carries the true-lender risk both S&P and Fitch describe.

### 10. What are the limits of this, and what would you do with more data?

I modeled four term buckets at one interest rate, because that is what the presale gives. With the loan tape I would model by credit grade and term, with each grade's own default curve. With the offering memorandum I would replace my reading of the overcollateralization and reserve mechanics with the defined terms, and settle how delinquent loans are treated. With servicer reports I would compare actual losses with the base-case path each month and re-run the break-evens on the remaining pool. And the default rate is S&P's; a view of my own would need Affirm's static-pool history by vintage, which the agencies see and I do not.

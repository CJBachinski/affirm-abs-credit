# Walkthrough

This file is for walking someone through the analysis: where every input came from, what I assumed and why, how to trace any number back to its source, and the ten questions I would expect from someone at a rating agency or at Affirm. Like the README, it is generated from the saved outputs by `scripts/build_docs.py`.

This is an independent student analysis. It is not a credit rating.

## Part 1. Sources

Public pages only. Where a fuller document sits behind a login, I used the open page and say so.

| ID | Source | Date | Access |
|---|---|---|---|
| `SP-PRESALE` | S&P Global Ratings, [Presale: Affirm Asset Securitization Trust 2026-X2](https://www.spglobal.com/ratings/en/regulatory/article/-/view/type/HTML/id/3653149) | 2026-11-02 | open |
| `SP-FINAL` | S&P Global Ratings, [Affirm Asset Securitization Trust 2026-X2 Notes Assigned Ratings](https://www.spglobal.com/ratings/en/regulatory/article/-/view/type/HTML/id/3662169) | 2026-11-17 | open |
| `FITCH-FINAL` | Fitch Ratings, [Fitch Rates Affirm Asset Securitization Trust 2026-X2](https://www.fitchratings.com/research/structured-finance/fitch-rates-affirm-asset-securitization-trust-2026-x2-17-11-2026) | 2026-11-17 | open (the full presale report behind it needs a Fitch login and was not used) |
| `FITCH-ENTITY` | Fitch Ratings, [Affirm Asset Securitization Trust 2026-X2, entity page, 'Securities and Obligations'](https://www.fitchratings.com/entity/affirm-asset-securitization-trust-2026-x2-97978659) | 2026-11-17 | open |
| `DBRS-FINAL` | Morningstar DBRS, [Morningstar DBRS Finalizes Provisional Credit Ratings on Affirm Asset Securitization Trust 2026-X2](https://dbrs.morningstar.com/research/493814/morningstar-dbrs-finalizes-provisional-credit-ratings-on-affirm-asset-securitization-trust-2026-x2) | 2026-11-17 | open (the presale report needs a free account and was not used) |
| `AFRM-10Q` | Affirm Holdings, Inc. (SEC EDGAR, CIK 1820953), [Form 10-Q for the quarter ended September 30, 2026](https://www.sec.gov/Archives/edgar/data/1820953/000162828026071153/afrm-20260930.htm) | 2026-11-05 | open |
| `AFRM-10K` | Affirm Holdings, Inc. (SEC EDGAR, CIK 1820953), [Form 10-K for the fiscal year ended June 30, 2026](https://www.sec.gov/Archives/edgar/data/1820953/000162828026059279/afrm-20260630.htm) | 2026-08-27 | open |
| `BIS-IRB-NOTE` | Basel Committee on Banking Supervision, [An Explanatory Note on the Basel II IRB Risk Weight Functions](https://www.bis.org/publications/explanatory-note-basel-ii-irb-risk-weight-functions.pdf) | 2005-07 | open |
| `BIS-CRE31` | Basel Committee on Banking Supervision, [Basel Framework, CRE31: IRB approach: risk weight functions (paragraphs 31.15 and 31.16)](https://www.bis.org/basel_framework/chapter/CRE/31.htm) | 2023-01-01 | open |
| `FRED-CORCACBS` | Board of Governors of the Federal Reserve System, via FRED (Federal Reserve Bank of St. Louis), [Charge-Off Rate on Consumer Loans, All Commercial Banks (CORCACBS), quarterly, seasonally adjusted, annualized](https://fred.stlouisfed.org/series/CORCACBS) | 2026-11-17 | open |
| `FRED-COROCLACBS` | Board of Governors of the Federal Reserve System, via FRED (Federal Reserve Bank of St. Louis), [Charge-Off Rate on Other Consumer Loans, All Commercial Banks (COROCLACBS), quarterly, seasonally adjusted, annualized](https://fred.stlouisfed.org/series/COROCLACBS) | 2026-11-22 | open |
| `DBRS-2024X1` | Morningstar DBRS, [Morningstar DBRS Takes Credit Rating Action on Affirm Asset Securitization Trust 2024-X1](https://dbrs.morningstar.com/research/493127) | 2026-11 | open |

Not used, because they need a login or a paid plan: Fitch's and Morningstar DBRS's full presale reports for this deal, and Finsight's pricing pages. Nothing was registered for and no terms were accepted.

## Part 2. Inputs taken from those sources

Every figure in `data/deal.json`, with where it appears. The model reads this file and nothing else for sourced inputs.

| Input | Value | Source | Where in the source |
|---|---|---|---|
| Closing date | 17 November 2026 | `SP-PRESALE` | Profile table, 'Expected closing date'; S&P, Fitch and DBRS all assigned final ratings on this date |
| Legal final maturity | 15 October 2031 | `SP-PRESALE` | Preliminary ratings table, 'Expected legal final maturity date' |
| Pool balance at cutoff | $525,271,918 | `SP-PRESALE` | Credit enhancement summary table, 'Initial pool balance ($)' |
| Original balance of the loans | $641,157,277 | `SP-PRESALE` | Table 1, 'Total original principal balance ($)' |
| Number of loans | 561,797 | `SP-PRESALE` | Table 1, 'Number of Affirm loans' |
| Weighted-average loan rate | 28.55% | `SP-PRESALE` | Table 1, 'WA interest-bearing contract rate (%)' |
| Weighted-average original term | 23.4 months | `SP-PRESALE` | Table 1, 'WA original term (mos.)' |
| Weighted-average remaining term | 19 months | `SP-PRESALE` | Table 1, 'WA remaining term (mos.)' |
| Weighted-average seasoning | 4 months | `SP-PRESALE` | Table 1, 'WA seasoning (mos.)' |
| 18-month loans: share of pool, S&P expected default rate | 49.8%, 7.2% | `SP-PRESALE` | Table 4, 'Segment CEDRs' (all interest-bearing) |
| 24-month loans: share of pool, S&P expected default rate | 32.9%, 8.4% | `SP-PRESALE` | Table 4, 'Segment CEDRs' (all interest-bearing) |
| 36-month loans: share of pool, S&P expected default rate | 14.6%, 7.9% | `SP-PRESALE` | Table 4, 'Segment CEDRs' (all interest-bearing) |
| 48-month loans: share of pool, S&P expected default rate | 2.7%, 5.7% | `SP-PRESALE` | Table 4, 'Segment CEDRs' (all interest-bearing) |
| Class A balance | $356,920,000 | `SP-PRESALE` | Preliminary ratings table, 'Preliminary amount (mil. $)'; unchanged in SP-FINAL and matched to the dollar on FITCH-ENTITY |
| Class B balance | $42,020,000 | `SP-PRESALE` | Preliminary ratings table, 'Preliminary amount (mil. $)'; unchanged in SP-FINAL and matched to the dollar on FITCH-ENTITY |
| Class C balance | $38,870,000 | `SP-PRESALE` | Preliminary ratings table, 'Preliminary amount (mil. $)'; unchanged in SP-FINAL and matched to the dollar on FITCH-ENTITY |
| Class D balance | $55,950,000 | `SP-PRESALE` | Preliminary ratings table, 'Preliminary amount (mil. $)'; unchanged in SP-FINAL and matched to the dollar on FITCH-ENTITY |
| Class A coupon | 5.25% | `FITCH-ENTITY` | 'Securities and Obligations', 'Coupon Rate' for each class |
| Class B coupon | 5.57% | `FITCH-ENTITY` | 'Securities and Obligations', 'Coupon Rate' for each class |
| Class C coupon | 5.81% | `FITCH-ENTITY` | 'Securities and Obligations', 'Coupon Rate' for each class |
| Class D coupon | 6.44% | `FITCH-ENTITY` | 'Securities and Obligations', 'Coupon Rate' for each class |
| Target overcollateralization | 6.0% of current pool | `SP-PRESALE` | Transaction Overview, structural features, second bullet |
| Overcollateralization floor | $2,468,800 | `SP-PRESALE` | Transaction Overview, structural features, second bullet |
| Reserve account | 0.25% of initial notes | `SP-PRESALE` | Transaction Overview, structural features, third bullet (non-amortizing, fully funded) |
| Senior fees, annual cap | $175,000 | `SP-PRESALE` | Table 3, priority 1 |
| Servicing fee | 2.00% a year | `SP-PRESALE` | Table 3, priority 2 |
| Backup servicing fee | $2,500 a month | `SP-PRESALE` | Table 3, priority 2 |
| Order of payments | Priorities 1 to 19 | `SP-PRESALE` | Table 3, 'Payment waterfall', priorities 1 to 19 |
| S&P base-case gross loss | 7.70% | `SP-PRESALE` | Rationale, third bullet ('approximately 7.70%'); repeated in SP-FINAL |
| S&P base-case recovery | 12.0% over 48 months | `SP-PRESALE` | S&P Global Ratings' Expected Gross Loss Rate, last paragraph |
| S&P base-case dilution | 1.2% | `SP-PRESALE` | Cash Flow Modeling Assumptions And Results, second paragraph |
| S&P 'AAA' stress (Class A): defaults, recovery, dilution, prepayment | 29.74%, 5.4%, 3.6%, 20.0% | `SP-PRESALE` | Table 5, 'Stress cash flow analysis assumptions' |
| S&P 'AA' stress (Class B): defaults, recovery, dilution, prepayment | 24.77%, 6.0%, 3.0%, 20.0% | `SP-PRESALE` | Table 5, 'Stress cash flow analysis assumptions' |
| S&P 'A' stress (Class C): defaults, recovery, dilution, prepayment | 20.63%, 6.6%, 2.4%, 20.0% | `SP-PRESALE` | Table 5, 'Stress cash flow analysis assumptions' |
| S&P 'BBB' stress (Class D): defaults, recovery, dilution, prepayment | 15.77%, 7.2%, 1.8%, 20.0% | `SP-PRESALE` | Table 5, 'Stress cash flow analysis assumptions' |
| Fitch base-case default rate | 7.67% | `FITCH-FINAL` | Key Rating Drivers, 'Stable but Limited Performance Trends' |
| Fitch 'AAAsf' stress multiple | 4.75x | `FITCH-FINAL` | Key Rating Drivers, 'Credit Enhancement Mitigates Stressed Losses' |
| Affirm's charge-off point | 120 days past due | `AFRM-10Q` | Note 3. Revenue, 'Interest Income' |
| 2024-X1 trust: pool factor, net loss to date, DBRS initial expectation | 1.81%, 6.00%, 7.10% | `DBRS-2024X1` | First bullet of the release: pool factor, cumulative net loss to date, and DBRS's initial base-case loss expectation |
| Bank consumer-loan charge-off rate: mean, standard deviation | 2.37%, 0.99% (166 quarters, 1985 to 2026) | `FRED-CORCACBS` | Computed from the series in data/fred/ |
| Asset correlation for unsecured consumer loans | 3.88% at the base-case default rate | `BIS-CRE31` | Paragraph 31.16; the formula is written out in BIS-IRB-NOTE, section 5.3 |

## Part 3. Assumptions

Everything the public documents do not state. Each is in `data/assumptions.json`; the text below is that file.

**First payment date and number of payments.** Monthly payments on the 15th, the first on 15 December 2026, so 59 payments to the 15 October 2031 legal final.

*Why:* The presale gives the closing date (17 November 2026) and the legal final (15 October 2031) and describes monthly payment dates, but not the first one. The month after closing is the usual first date.

**Interest periods.** Every period is one-twelfth of a year for note interest and fees, including the first.

*Why:* The presale does not give the day count. The first period is really 28 days (17 November to 15 December), so this overstates the first month's note interest by about two days. It is a small error on the cautious side.

**Seasoning of each term bucket.** Every loan is 4 months old at the cutoff date, so the 18-, 24-, 36- and 48-month buckets have 14, 20, 32 and 44 payments left.

*Why:* The presale gives only the pool's weighted-average seasoning (4 months) and a range (0 to 42). Applying 4 months to every bucket reproduces the stated weighted-average remaining term to within rounding, which is the check that it is reasonable.

**Loan interest rate.** Every loan carries the pool's weighted-average contract rate.

*Why:* The presale gives the weighted average (28.55%) and the range (1.99% to 35.99%) but not the rate by term bucket.

**Voluntary prepayment.** 20% a year (constant prepayment rate), in the base case and in every stress.

*Why:* 20% is the only prepayment figure S&P publishes for this deal: the speed it applies to interest-bearing loans in every stress scenario. S&P says it assumed 'a higher prepayment level' for these loans so that less excess spread is available, which makes it a cautious base case. I read it as an annual rate; the presale does not say. Sensitivities at 10% and 30% are reported.

**Timing of defaults.** In each term bucket a constant share of the loans still paying stops paying each month. The share is solved so that lifetime charge-offs equal S&P's expected rate for that bucket.

*Why:* S&P says it used fast and slow default curves but does not publish them. A flat monthly rate is the standard convention when no curve is available. Front-loaded and back-loaded curves are reported as sensitivities.

**What the expected default rates are a percentage of.** S&P's cumulative expected default rates are read as a percentage of each bucket's balance at the cutoff date.

*Why:* The presale does not say whether the denominator is the original or the cutoff balance. The cutoff balance is the larger loss in dollars for a pool that has already amortized, so it is the cautious reading.

**Scaling the bucket rates to the pool rate.** The four bucket rates are scaled up by the same factor so that the pool's lifetime charge-offs are exactly 7.70%.

*Why:* The bucket rates in Table 4, weighted by pool share, give 7.66%, while the presale states a base case of 'approximately 7.70%'. The bucket rates are published to one decimal place, which is enough to explain a gap of 0.04 points.

**When a default becomes a loss.** A loan that defaults stops paying and is charged off in the same month. The pool balance, and so the overcollateralization tests, see the loss at once.

*Why:* This is how a rating agency's default curve is applied, and it is the reading under which the model reproduces S&P's published stress results (every class repaid under its own stress; Class A repaid in under 12 months under the BBB stress). My first version delayed every charge-off by four months, because Affirm charges off at 120 days past due. That version failed to reconcile: Class D lost money under S&P's BBB stress. The cause was timing: for four months no loss was recognised, so excess spread left the deal before the losses arrived. The public documents do not say how much of that the deal's definitions already prevent, so the 120-day lag is reported as a sensitivity and not used in the base case.

**120-day charge-off lag (sensitivity).** Every loan is current at the cutoff date. A loan that stops paying stays in the pool balance for four months, paying nothing, and is then charged off.

*Why:* Affirm charges a loan off at 120 days past due (10-Q, Note 3): a payment missed in month t is 120 days late in month t+4. Until then the loan still counts toward the pool balance the overcollateralization tests use. Starting from a pool with no delinquent loans is the harshest version of this, because the first charge-off cannot arrive before month 5.

**Timing of recoveries.** 12% of each month's charge-offs is collected in equal instalments over the following 48 months.

*Why:* S&P's base case is 12.0% of the defaulted balance 'collected over 48 months'. Equal instalments is my reading of that phrase. Recoveries due after the legal final are not counted.

**Dilution (merchant returns) in the base case.** No loss from returns in the base case.

*Why:* The documents require Affirm to pay the trust for refunded purchases. S&P's stress assumes Affirm fails to, and estimates base-case returns at 1.2% of the pool. My base case assumes Affirm performs; a sensitivity removes 1.2% of the pool on day one, and the S&P stress replication uses S&P's own figures.

**Senior transaction fees.** The full $175,000 annual cap is paid, one-twelfth each month, while any note is outstanding.

*Why:* The presale gives the cap, not the expected fees. The cap is the most the notes can lose to this line.

**What the reserve account can pay.** The reserve can be drawn for anything in priorities 1 to 14, including the fourth-priority principal payment.

*Why:* The presale says this in the Payment Structure section, but its structural-features bullet lists only fees, interest and the first three priority principal payments. I follow the waterfall section and test the other reading. It makes almost no difference, because under either reading the reserve is still there to repay Class D at the legal final.

**10% clean-up call.** The call is not exercised; the deal runs to its legal final.

*Why:* The call is the administrator's option. It can only be exercised at a price that repays the notes, so ignoring it cannot hide a loss.

**Unpaid note interest.** Note interest that cannot be paid is added to the next month's interest due, with no interest on the shortfall.

*Why:* The presale does not describe the treatment. It affects only scenarios severe enough to interrupt interest.

**Subordinate fees and expenses (priorities 17 and 18).** Zero.

*Why:* They rank below all note payments, so they cannot affect the notes.

**Pool at closing.** The pool at closing is the statistical pool as of 6 October 2026, and collections start the month before the first payment date.

*Why:* The presale describes the statistical pool and says loans added before closing 'are not expected to be materially different'.

**Target overcollateralization.** Each month the notes are paid down to the pool balance less the larger of 6.0% of the current pool balance and the $2,468,800 floor.

*Why:* This is how I read 'a target level of 6.0% of the outstanding pool balance ... subject to a floor of $2,468,800' together with priority 16.

**Monte Carlo loss distribution.** Lifetime defaults follow a one-factor Gaussian (Vasicek) model. Each term bucket's expected default rate is S&P's; the asset correlation comes from the Basel 'other retail' formula evaluated at the pool's base-case default rate. Prepayment, recovery and timing are held at the base case.

*Why:* A securitization of 561,797 small loans has almost no single-borrower risk; what moves the pool's loss rate is the economy, which is what the single factor stands for. The Basel formula is a published, regulator-set correlation for unsecured consumer loans. It was built for a one-year horizon and bank portfolios, so the results are reported at several correlations, including one fitted to 41 years of bank charge-off data.

**Front- and back-loaded default curves.** The monthly default rate is multiplied by 1.5, 1.0 and 0.5 (front-loaded) or 0.5, 1.0 and 1.5 (back-loaded) in months 1 to 6, 7 to 12 and after, then re-solved to the same 7.70% lifetime rate.

*Why:* These are illustrative shapes of my own, used only to show which direction timing moves the results.

The other reading of the reserve account (it cannot pay the fourth-priority principal) moves the break-even of every class by less than 0.06% of the pool.

## Part 4. Tracing a number

Every figure in the README and the memo takes the same path:

1. `data/deal.json` and `data/assumptions.json` hold the inputs.
2. `scripts/run_model.py` runs the engine and saves `outputs/model.json`, `outputs/base_cashflows.csv` and `outputs/montecarlo.json`.
3. `scripts/build_workbook.py` writes the same model as Excel formulas, and LibreOffice calculates it.
4. `scripts/build_docs.py` fills the templates in `docs/templates/` from the saved outputs. It has no numbers of its own, and a test fails if a template contains a typed figure.

Some worked examples:

| Figure | Value | Saved output | Workbook |
|---|---|---|---|
| Base-case gross loss | 7.70% | `model.json`: `base.cgl` | `Summary!J18` |
| Class D break-even gross loss | 22.4% | `model.json`: `breakeven[3].cgl` | `Summary!J22` |
| Class A repaid, base case | month 12 | `model.json`: `base.classes[0].payoff_month` | `Base`, row 108 |
| Class D loss, 'BBB' stress with the charge-off lag | $12,696,403 | `model.json`: `chargeoff_lag_record.class_d_loss_bbb_stress` | `Summary!O27` |
| Simulated chance Class D is impaired | 0.026% | `montecarlo.json`: `runs[0].classes[3].probability` | Python only |
| Loans past due, % of loans held for investment | 2.95% | `monitor/2026-09-30/report.json`: `comparison.rows` | Python only |

## Part 5. Ten questions

### 1. Walk me through the waterfall.

Each month the pool's collections (interest, principal and recoveries) are paid out in a fixed order. Fees come first: up to $175,000 a year of trustee-type fees, then servicing at 2.00% of the pool and $2,500 a month for the backup servicer. Then Class A interest. Then a test: if the pool has fallen below the Class A balance, principal is paid to Class A until they are level. The same pair of steps repeats for B, C and D: interest, then principal if the pool has fallen below that class and everything senior to it. Those are priorities 1 to 14, and the $1,234,400 reserve account can be drawn to pay any of them.

After that the reserve is refilled, and then comes the step that matters most in normal times: principal is paid, Class A first, until the notes equal the pool less the target overcollateralization, which is 6.0% of the current pool with a floor of $2,468,800. Whatever is left goes to Affirm. In the base case that residual is $81.2 million over the life of the deal.

### 2. What is your base case, and where does it come from?

It is S&P's, not mine: 7.70% of the cutoff pool balance defaults over the life of the deal, and 12.0% of each default is recovered over 48 months. Fitch's base case for the same pool is 7.67%. S&P publishes its expected default rate for each loan term, and I calibrate each term bucket to its own rate: 7.24%, 8.45%, 7.94% and 5.73% for the 18, 24, 36 and 48-month loans. Those rates weight to 7.66%, so I scale them by 0.6% to reach the stated 7.70%. That gives monthly default rates equivalent to 11.8%, 10.2%, 6.4% and 3.5% a year.

### 3. How much loss can each class take, and how did you find it?

I multiply every bucket's default rate by the same factor and raise it until the class has unpaid principal or interest on 15 October 2031. The search narrows the factor until it cannot be narrowed further, and a test confirms the class is whole at the reported multiple and impaired one ten-thousandth above it.

|  | Multiple applied to each bucket's default rate | Break-even gross loss | Multiple of S&P base case | Net of recoveries received |
|---|---:|---:|---:|---:|
| Class A | 8.74x | 47.7% | 6.20x | 42.1% |
| Class B | 6.74x | 40.0% | 5.19x | 35.2% |
| Class C | 5.14x | 32.7% | 4.24x | 28.8% |
| Class D | 3.23x | 22.4% | 2.91x | 19.8% |

### 4. Fitch stresses its base case 4.75 times for a AAA and S&P 3.86 times. Why are yours higher?

They measure different things. An agency multiple is a stress the class must survive with room to spare, and it comes with other stresses applied at once. S&P's AAA scenario is 29.74% defaults with recoveries cut to 5.4% and 3.6% of the pool lost to merchant returns. My break-even is the point of failure when only defaults move. When I run S&P's full AAA assumptions, Class A breaks at 41.2%, which is 1.38 times S&P's stress, not 6.2 times the base. The like-for-like figures are in the last column of this table:

|  | S&P scenario | Defaults | Recovery | Dilution | Repaid in full in my model | Break-even on S&P's assumptions | Multiple of S&P's stress |
|---|---|---:|---:|---:|---:|---:|---:|
| Class A | 'AAA' | 29.74% | 5.4% | 3.6% | Yes | 41.2% | 1.38x |
| Class B | 'AA' | 24.77% | 6.0% | 3.0% | Yes | 34.6% | 1.40x |
| Class C | 'A' | 20.63% | 6.6% | 2.4% | Yes | 28.5% | 1.38x |
| Class D | 'BBB' | 15.77% | 7.2% | 1.8% | Yes | 19.5% | 1.24x |

### 5. What is excess spread worth here, and why can't you rely on it?

At closing the loans yield 28.55%, the notes cost 5.13% of the pool, and fees cost 2.04%, which leaves 21.4% a year. Over the base case that adds up to $88.9 million, 16.9% of the pool, about 2.2 times the expected defaults.

I would not rely on all of it. It shrinks as loans default or prepay, since a loan that is gone pays no interest, and the pool is short, so there are few months to earn it. It is also "use it or lose it": in any month the overcollateralization target is met, the surplus is released to Affirm. Section 4.5 of the README is what happens when that release runs ahead of the losses.

### 6. What did not reconcile, and what did you do about it?

My first version had Class D losing $12.7 million under S&P's 'BBB' stress, which S&P says it survives. I checked the arithmetic first: cash in equals cash out to the cent at every stress level, so it was not a leak. Then I looked at which classes failed (only D) and when the cash left. I had delayed every charge-off by four months, because Affirm writes loans off at 120 days past due. In those months no loss was recognised, the overcollateralization test passed, and $29.6 million of excess spread was released. With losses recognised in the month of default, Class D loses nothing and Class A is repaid in month 11, in line with S&P's statement that it takes under 12 months.

So I changed the base case to match how an agency curve works, kept the delayed version as a sensitivity, and wrote a test that fails if the delayed version ever starts reconciling, so the finding cannot quietly disappear.

### 7. How did you time defaults and prepayments, and how much does it matter?

Defaults: a constant monthly rate on the loans still paying, by term bucket. S&P used fast and slow curves but does not publish them. Prepayment: 20% a year, the only figure S&P publishes, which it describes as deliberately high.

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

Timing barely moves the senior classes. For Class D, back-loading defaults costs 0.29 of a multiple and the 120-day lag costs 0.98.

### 8. How does the Monte Carlo work, and why should I believe the answer?

One random number per path stands for the economy. It shifts every bucket's lifetime default rate through the Vasicek formula, with S&P's rate as the average and an asset correlation of 3.9%, which is what the Basel formula for unsecured consumer loans gives at this default rate. The defaults then run through the same waterfall as everything else. I ran 1,000,000 paths.

The mechanics check out. The simulation's mean loss is 7.70% against a base case of 7.70%, the paths that impair Class D are the ones with losses above its break-even, and a closed-form calculation gives 0.026% against the simulated 0.026%.

The number itself is another matter. 0.026% depends on the correlation, which I cannot measure for Affirm. Fitting the same model to 41 years of bank consumer-loan charge-offs gives 2.9%; at 7.8% the chance of a Class D loss is 0.61%, and at the mortgage figure of 15% it is 3.0%. It also assumes the base case is right, and a base case 50% too low takes it to 1.05%.

### 9. What is the biggest risk to Class D, and what would you watch?

Timing of loss recognition, for the reason in question 6. I would want the servicer report's count of loans delinquent but not charged off, next to the cash released to the residual each month.

After that, the base case. Affirm's latest 10-Q shows loans 30 or more days past due at 2.95% of loans held for investment, up from 2.51% a quarter earlier, and an allowance of 6.35%. Some of the rise is seasonal, by Affirm's own description. Fitch says recent vintages are defaulting more than the ones before them.

Then there is concentration and legal structure. Amazon purchases are 26.9% of the pool, and the loans are originated by partner banks, which carries the true-lender risk both S&P and Fitch describe.

### 10. What are the limits of this, and what would you do with more data?

I modeled four term buckets at one interest rate, because that is what the presale gives. With the loan tape I would model by credit grade and term, with each grade's own default curve. With the offering memorandum I would replace my reading of the overcollateralization and reserve mechanics with the defined terms, and settle how delinquent loans are treated. With servicer reports I would compare actual losses with the base-case path each month and re-run the break-evens on the remaining pool. And the default rate is S&P's; a view of my own would need Affirm's static-pool history by vintage, which the agencies see and I do not.

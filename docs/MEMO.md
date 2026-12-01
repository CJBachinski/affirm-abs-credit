# Memorandum

**To:** Structured credit committee (hypothetical)<br>
**From:** Chris Bachinski<br>
**Date:** 30 November 2026<br>
**Re:** Affirm Asset Securitization Trust 2026-X2: credit view on the Class A to D notes

*Independent student analysis from public documents. Not a credit rating and not investment advice. Sources and assumptions are in WALKTHROUGH.md in the same repository.*

## View

Classes A, B and C are strongly protected against credit loss. Class D is adequately protected, with less margin than its headline number suggests. In my cash-flow model every class is repaid in the base case and under the stress S&P applies to its rating. Class A first loses money when 47.7% of the pool has defaulted, 6.2 times S&P's expected 7.70%. Class D breaks at 22.4% (2.9 times), and at 14.8% (1.9 times) if losses are recognised only when a loan is 120 days past due.

## The transaction

Affirm sold $525.3 million of point-of-sale installment loans to a trust that issued $493.8 million of notes on 17 November 2026. The pool is fixed: 561,797 loans averaging $935, a weighted-average rate of 28.55%, FICO 678, 19 months remaining. Amazon purchases are 26.9% of the pool. Principal is paid to the classes in order of seniority. Affirm services the loans, with Nelnet Servicing LLC as backup servicer.

## Credit enhancement and what it withstands

| Class | Size, $m | Coupon | S&P rating | Hard credit enhancement | Break-even gross loss | Multiple of base case | On S&P's assumptions |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 356.92 | 5.25% | AAA (sf) | 32.05% | 47.7% | 6.2x | 1.38x |
| B | 42.02 | 5.57% | AA (sf) | 24.05% | 40.0% | 5.2x | 1.40x |
| C | 38.87 | 5.81% | A (sf) | 16.65% | 32.7% | 4.2x | 1.38x |
| D | 55.95 | 6.44% | BBB (sf) | 6.00% | 22.4% | 2.9x | 1.24x |

Break-even is the cumulative gross loss at which the class first loses a dollar, with prepayment at 20% a year and recoveries of 12.0%. The last column runs S&P's full stress assumptions for the class's rating (higher defaults, lower recoveries, merchant returns Affirm does not cover) and shows the break-even as a multiple of S&P's stress default rate.

Three layers stand in front of the notes. The loans earn 28.55% against a note cost of 5.13% of the pool and fees of 2.04%, leaving about 21.4% a year of excess spread. Overcollateralization is 6.00% of the pool and is held at 6.0% of the current balance. The reserve account is $1,234,400. In the base case, lifetime excess spread is $88.9 million, about 2.2 times the $40.4 million of expected defaults, and the reserve is never used.

## Loss analysis

In the base case, with 7.70% defaults, Class A is repaid in month 12, B in month 14, C in month 17 and D by month 33.

S&P publishes the stress it applies to each rating. Run through my model, each class is repaid under its own scenario, and Class A is repaid in month 11 of the 'BBB' scenario, where S&P reports under 12 months.

I also simulated 1,000,000 loss paths at the asset correlation bank regulators assign to consumer loans (3.9%). Class D is impaired in 261 of them (0.026%) and Classes A and B in none. At twice that correlation Class D is impaired in 0.61% of paths. If the base case itself is 50% too low, the figure at the regulators' correlation is 1.05%.

## What could go wrong

1. **Losses recognised late.** Excess spread is released to Affirm in any month the overcollateralization target is met. A delinquent loan still counts toward that target until it is charged off. In my 120-day version, $29.6 million left the deal in the first four months of S&P's 'BBB' scenario and Class D then lost $12.7 million. Public documents do not say how the deal treats delinquent loans, so I cannot rule this out.
2. **A base case that is too low.** Fitch's release notes that defaults rose in the 2025 vintages and that early 2026 vintages show a similar trend. Fitch's own sensitivity analysis raises its base case by up to 50%. Against a base case that much higher, Class D's break-even would be 1.9 times expected loss, not 2.9.
3. **The sponsor.** Affirm's 10-Q for 30 September 2026 shows loans 30 or more days past due at 2.95% of loans held for investment, up from 2.51% a quarter earlier (partly seasonal), and an allowance of 6.35%, up from 5.95%. Securitization notes are 68% of its securitization and funding debt. S&P and Fitch both flag the legal risk that a court treats Affirm, not its partner banks, as the true lender.

## What I would watch

Each month: the balance of loans delinquent but not yet charged off, against the excess spread released; and cumulative gross loss against the 7.70% path. Each quarter: Affirm's delinquency and allowance rates, which the filing monitor in this repository extracts and checks against the filing text.

## Conclusion

On public information, I regard the credit protection of Classes A, B and C as strong: in none of my sensitivities does any of them break below 3.2 times the expected loss. I regard Class D's protection as adequate. It is sound if losses are recognised as they occur and thin if they are recognised only at 120 days. The deal documents and the first few servicer reports would settle which, and I would ask for those before anything else.

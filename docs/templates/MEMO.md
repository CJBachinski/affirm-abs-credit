# Memorandum

**To:** Structured credit committee (hypothetical)<br>
**From:** Chris Bachinski<br>
**Date:** {{deal.as_of}}<br>
**Re:** {{deal.name}}: credit view on the Class A to D notes

*Independent student analysis from public documents. Not a credit rating and not investment advice. Sources and assumptions are in WALKTHROUGH.md in the same repository.*

## View

Classes A, B and C are strongly protected against credit loss. Class D is adequately protected, with less margin than its headline number suggests. In my cash-flow model every class is repaid in the base case and under the stress S&P applies to its rating. Class A first loses money when {{be.A.cgl}} of the pool has defaulted, {{be.A.mult}} times S&P's expected {{base.loss}}. Class D breaks at {{be.D.cgl}} ({{be.D.mult}} times), and at {{sens.chargeoff_lag.D_cgl}} ({{sens.chargeoff_lag.D}} times) if losses are recognised only when a loan is {{lag.days}} days past due.

## The transaction

Affirm sold {{pool.balance_m}} of point-of-sale installment loans to a trust that issued {{notes.total_m}} of notes on {{deal.closing}}. The pool is fixed: {{pool.loans}} loans averaging {{pool.avg}}, a weighted-average rate of {{pool.rate}}, FICO {{pool.fico}}, {{pool.rem}} months remaining. Amazon purchases are {{pool.amazon}} of the pool. Principal is paid to the classes in order of seniority. Affirm services the loans, with {{ctx.backup}} as backup servicer.

## Credit enhancement and what it withstands

{{table.memo}}

Break-even is the cumulative gross loss at which the class first loses a dollar, with prepayment at {{base.cpr}} a year and recoveries of {{base.recovery}}. The last column runs S&P's full stress assumptions for the class's rating (higher defaults, lower recoveries, merchant returns Affirm does not cover) and shows the break-even as a multiple of S&P's stress default rate.

Three layers stand in front of the notes. The loans earn {{pool.rate}} against a note cost of {{xs.note_cost}} of the pool and fees of {{xs.fees}}, leaving about {{xs.annual}} a year of excess spread. Overcollateralization is {{oc.pct}} of the pool and is held at {{oc.target}} of the current balance. The reserve account is {{reserve.amount}}. In the base case, lifetime excess spread is {{base.excess}}, about {{base.excess_x}} times the {{base.gross_loss}} of expected defaults, and the reserve is never used.

## Loss analysis

In the base case, with {{base.loss}} defaults, Class A is repaid in month {{base.A.payoff}}, B in month {{base.B.payoff}}, C in month {{base.C.payoff}} and D by month {{base.D.payoff}}.

S&P publishes the stress it applies to each rating. Run through my model, each class is repaid under its own scenario, and Class A is repaid in month {{sp.D.a_payoff}} of the 'BBB' scenario, where S&P reports under {{sp.a_months}} months.

I also simulated {{mc.paths}} loss paths at the asset correlation bank regulators assign to consumer loans ({{mc.rho_basel}}). Class D is impaired in {{mc.d_count}} of them ({{mc.d_prob}}) and Classes A and B in none. At twice that correlation Class D is impaired in {{mc.double.d_prob}} of paths. If the base case itself is {{mc.error_big}} too low, the figure at the regulators' correlation is {{mc.error_big_d}}.

## What could go wrong

1. **Losses recognised late.** Excess spread is released to Affirm in any month the overcollateralization target is met. A delinquent loan still counts toward that target until it is charged off. In my {{lag.days}}-day version, {{lag.released}} left the deal in the first {{lag.months_word}} months of S&P's 'BBB' scenario and Class D then lost {{lag.d_loss}}. Public documents do not say how the deal treats delinquent loans, so I cannot rule this out.
2. **A base case that is too low.** Fitch's release notes that defaults rose in the {{ctx.vintage_up}} vintages and that early {{ctx.vintage_next}} vintages show a similar trend. Fitch's own sensitivity analysis raises its base case by up to {{mc.error_big}}. Against a base case that much higher, Class D's break-even would be {{be.D.mult_stressed_base}} times expected loss, not {{be.D.mult}}.
3. **The sponsor.** Affirm's {{mon.form}} for {{mon.current_period}} shows loans {{mon.dq_days}} or more days past due at {{mon.dq_now}} of loans held for investment, up from {{mon.dq_prev}} a quarter earlier (partly seasonal), and an allowance of {{mon.allow_now}}, up from {{mon.allow_prev}}. Securitization notes are {{mon.sec_share_now}} of its securitization and funding debt. S&P and Fitch both flag the legal risk that a court treats Affirm, not its partner banks, as the true lender.

## What I would watch

Each month: the balance of loans delinquent but not yet charged off, against the excess spread released; and cumulative gross loss against the {{base.loss}} path. Each quarter: Affirm's delinquency and allowance rates, which the filing monitor in this repository extracts and checks against the filing text.

## Conclusion

On public information, I regard the credit protection of Classes A, B and C as strong: in none of my sensitivities does any of them break below {{be.C.min_mult}} times the expected loss. I regard Class D's protection as adequate. It is sound if losses are recognised as they occur and thin if they are recognised only at {{lag.days}} days. The deal documents and the first few servicer reports would settle which, and I would ask for those before anything else.

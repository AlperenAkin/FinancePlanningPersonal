# Combined optimizer: one worked case

The main entry point is `python optimize_combined.py`. It reads a JSON case,
calculates baseline tax, creates initial plans (including optional proposals
from the older investment optimizer), and runs the combined NSGA-II over six
decisions: RRSP, FHSA, TFSA, and non-registered contributions, prior-year
capital losses used, and the share of the non-registered investment sold at
year-end. An RESP contribution becomes a seventh decision when the case
supplies enough RESP room and cash for at least one contribution step. Use
`--fixed-sale-fraction` on a case without RESP room to
replay the original five-gene search with the sale fraction from the case file.
Contributions are restricted by cash, any optional
minimum uncommitted cash reserve, and account room.
Each feasible plan goes through one year of investment simulation, then the
tax engine. NSGA-II ranks plans on two objectives—lower current-year tax and
higher projected one-year gain—and uses
crossover, mutation, non-dominated ranking, and crowding distance to explore
more plans. The final winners are selected from every distinct plan evaluated.
They are not proven global optima.

After the combined contribution search, the script now runs a separate ETF
allocation NSGA-II for each funded RRSP, FHSA, TFSA, or RESP. The selected combined
plan and the account-specific risk ceilings feed that stage. Both searches are
written to the summary JSON; the evaluation log also includes the detailed ETF
Pareto options. Use `--risk-score` for a shared ceiling or override accounts
with `--rrsp-risk-score`, `--fhsa-risk-score`, `--tfsa-risk-score`, or
`--resp-risk-score`. The RESP amount invested includes the modeled grant. ETF
simulation settings can be changed with `--lookback-months`, `--simulations`,
`--portfolio-population`, and `--portfolio-generations`.

## Example: synthetic case 008

This example uses the original five-gene search. The complete input and output are in
[`experiments/synthetic_100/cases.json`](../experiments/synthetic_100/cases.json)
and [`results.json`](../experiments/synthetic_100/results.json) under
`case_008`. This is a synthetic 2026 Ontario case with $216,000 ordinary income,
$2,000 interest, $40,000 realized gains, $38,000 available cash, $29,000 RRSP
room, $2,500 TFSA room, and $7,500 prior-year losses usable as taxable dollars.
FHSA eligibility is false. The search uses $500 increments, population 24,
12 generations, and seed 20261027. Its baseline tax is $83,493.31.

The investment-seeded run accepted 11 initial investment proposals and
evaluated 244 distinct combined plans. The reported Pareto set contains 16
plans. Its two objective winners are:

| Objective | RRSP | TFSA | Non-registered | Losses used | Tax | Projected gain | Uncommitted cash |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lowest tax | $29,000 | $2,500 | $0 | $7,500 | $65,595.95 | $15,917.36 | $6,500 |
| Highest projected gain | $29,000 | $0 | $9,000 | $7,500 | $65,965.17 | $16,668.14 | $0 |

For the highest-gain plan, contributions total $38,000, so no cash stays
uncommitted. The assumed RRSP return is **−7%**, leaving $26,970. The $9,000
non-registered investment gains $810 in price and $360 in interest. This case
sells all of it at year-end, so its ending cash is $10,170. The $810 realized
gain and $360 interest enter tax. The $29,000 RRSP deduction and $7,500 loss
deduction bring modeled tax to $65,965.17, or $17,528.14 below baseline.

```text
projected value = $0 uncommitted cash + $26,970 RRSP
                + $10,170 non-registered + $17,528.14 tax difference
                = $54,668.14
projected gain = $54,668.14 − $38,000 original cash = $16,668.14
estimated liquid cash (reported only) = $10,170 + $17,528.14 = $27,698.14
```

Compared with the lowest-tax plan, the highest-gain plan moves $2,500 out of
TFSA and invests $9,000 in the non-registered asset. It increases modeled tax
by $369.22 but raises projected gain by $750.78.
This is why the program reports separate winners instead of one universally
best plan. The $17,528.14 tax difference is a modelled cash benefit, **not**
necessarily money already received. The result excludes later RRSP withdrawal
tax and investment risk; assumed returns are synthetic, not forecasts.

This saved 100-case experiment uses the default **$0 minimum cash reserve**.
For a nonzero reserve, set `investment.minimum_cash_reserve` in the input JSON
or pass `--minimum-cash-reserve` to `optimize_combined.py`. The optimizer then
rejects any plan whose uncommitted cash falls below that amount. Estimated
liquid cash remains a diagnostic output and does not affect Pareto ranking.

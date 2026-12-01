# CSI-4900 Finance Planning

This is a one-year research prototype for Ontario tax-aware investment planning. The combined NSGA-II searches contributions to RRSP, FHSA, TFSA, and non-registered accounts, plus prior-year capital-loss use and the fraction of the non-registered investment sold at year-end. Cases with RESP room also search an education savings contribution. A persona layer adds 2025 Ontario student, employee, and business-owner tax decisions; the business engine has sole-proprietor and Ontario CCPC modes. A second NSGA-II then searches ETF and illustrative GIC allocations for each funded registered account. ETF scenarios use historical bootstrap returns; the risk-1 GIC is a deterministic example-rate scenario. The summary JSON includes both stages. The broader course proposal describes a dual-horizon system; retirement projections and several tax items are still outside this implementation.

## Open the team planner

After cloning or pulling the repository, install Python 3.10 or newer if needed. The local browser interface uses the Python standard library and the bundled datasets.

- **macOS:** double-click **Finance Planner.command** in Finder.
- **Windows:** double-click **Finance Planner.bat** in Explorer. Install Python with the Python launcher or add Python to PATH if the launcher reports a missing interpreter.
- **Linux:** open **Finance Planner.command** as an executable script (choose “Run in Terminal” if prompted), or run `python3 planner_ui/app.py` from the repository root.

Keep the launcher window open while using the planner. It prints the local URL if your browser does not open automatically. Close the launcher or press Ctrl+C to stop the server.

Choose one of the five example cases, edit its inputs (returns are decimals), choose which objective supplies the holdings search, and click **Run optimizer**. The results let you inspect both contribution plans and download the summary and evaluation log. Each run stores its case and reports locally under the Git-ignored `outputs/planner/` directory.

## Quick start

From the repository root in PowerShell:

```powershell
python .\optimize_combined.py
```

The program uses [data/combined_optimization_example.json](data/combined_optimization_example.json) by default. It prints a summary and writes two files:

| File | Contents |
|---|---|
| `outputs/combined_results.json` | Baseline tax, best tax and projected-gain plans, chosen sale fractions, RESP grant and ending balance, and ETF/GIC allocation options. |
| `outputs/combined_evaluation_log.json` | Case inputs, settings, full tax breakdowns, evaluated plans, and the full account ETF/GIC allocation search results. |

`outputs/` is ignored by Git because these files can be regenerated and may contain private financial inputs. You may supply another case path and output paths:

```powershell
python .\optimize_combined.py .\data\combined_optimization_example.json --show-pareto
python .\optimize_combined.py .\my_case.json --summary-file .\outputs\my_results.json --log-file .\outputs\my_log.json
python .\optimize_combined.py .\data\combined_optimization_example.json --minimum-cash-reserve 5000
python .\optimize_combined.py --fixed-sale-fraction
```

Use `py` in place of `python` if that is the Python launcher on your system. The tax, investment, optimizer, and test code use the Python standard library. The optional Yahoo price downloader requires `yfinance`; install it with `python -m pip install -r requirements.txt` when using that workflow. Run the tests with:

```powershell
python -m unittest discover -s test -v
```

The combined CLI integration test checks that both sale modes write consistent
summary and log JSON and that a funded RESP passes the contribution plus its
grant to the portfolio search.

To try one persona without running the batch, use a file in
[data/persona_examples/](data/persona_examples/), for example:

```powershell
python .\optimize_combined.py .\data\persona_examples\student.json --population 48 --generations 24
```

The separate [persona guide](docs/persona_engines.md) explains the added
tax inputs and scope.

To see the tax, account, risk-score, and ETF/stock catalog demonstrations, run:

```powershell
python .\main.py
```

The ETF/stock demo reads [data/investment_universe_example.json](data/investment_universe_example.json), which contains fictional symbols and scenario assumptions. A separate [common-instrument catalog](data/investment_universe_common.json) lists real ETF and stock symbols, an illustrative GIC, and sourced or explicitly heuristic risk metadata. The combined optimizer scores contributions using its case-file return assumptions. Its seeded run now uses historical ETF/GIC allocation scenarios to inform RRSP and TFSA contribution seeds; the staged command below also chooses final ETF/GIC allocations. See [docs/investment_engine_interface.md](docs/investment_engine_interface.md) for model boundaries.

### Experimental one-year portfolio forecast

The forecast command uses saved monthly price history to bootstrap a range of hypothetical one-year outcomes for an explicitly allocated portfolio:

```powershell
python .\scripts\forecast_tfsa.py --opening-balance 20000 --contribution 5000 --risk-score 3 --allocations VFV=0.5,XEQT=0.5
```

The selected risk score is a maximum instrument risk grade; it does not select a portfolio or set the weights. The command reports mean, 5th percentile, median and 95th percentile ending balances, plus the fraction of simulated paths ending below the starting invested amount. This is a historical bootstrap scenario tool, not a predictive forecast or recommendation. It requires monthly history for the selected symbols and currently requires all holdings to use the same currency.

To let NSGA-II choose ETF/GIC weights for a known account amount, run:

```powershell
python .\scripts\optimize_tfsa_allocation.py --investment-amount 15000 --risk-score 3 --currency CAD
```

This allocation search prints non-dominated ETF and GIC allocations as percentages and dollar amounts. ETF returns use aligned historical adjusted prices; the illustrative GIC uses the fixed annual scenario in the catalog. To run both stages in sequence, use the combined optimizer's selected contribution plan as the amount for each funded registered account:

```powershell
python .\scripts\optimize_combined_portfolios.py --risk-score 3 --currency CAD
```

By default, the script selects the combined search's `best_projected_gain` plan, then searches ETF/GIC weights separately for each RRSP, FHSA, TFSA, and RESP account with a positive contribution. Use `--plan best_tax` to use its lowest-tax plan. Results are saved to `outputs/combined_portfolio_results.json`. Each account allocation has a Pareto set; review the growth/downside trade-offs because the optimizer does not select one uniquely best mix. Before the combined search, small historical ETF/GIC searches provide median and downside return scenarios for RRSP and TFSA seed proposals. Every proposal is scored with the combined model's fixed case-file returns. The default combined example sets RRSP/TFSA risk ceilings to 2 and FHSA to 1.

Risk ceilings can differ by account. For example, allow risk grades up to 5 in the RRSP and 3 in the TFSA and FHSA:

```powershell
python .\scripts\optimize_combined_portfolios.py --rrsp-risk-score 5 --tfsa-risk-score 3 --fhsa-risk-score 3 --currency CAD
```

The common universe now includes risk-1 illustrative one-year GIC and risk-2 Canadian bond ETFs VSB and XBB. Their risk levels are project screening grades. The 3% GIC rate is a demonstration assumption, not a current product quote; GIC issuer eligibility, deposit insurance limits, early redemption, and liquidity terms are not modeled. ETF returns are based on monthly adjusted-price history and can include losses.

To download real monthly adjusted prices from Yahoo Finance, install `yfinance` with `python -m pip install -r requirements.txt`, then run `python .\scripts\download_monthly_history.py --symbols QQQ,VFV,TEC,XEQT,AAPL,MSFT,NVDA,AMZN,VSB,XBB --symbol-map VFV=VFV.TO --symbol-map TEC=TEC.TO --symbol-map XEQT=XEQT.TO --symbol-map VSB=VSB.TO --symbol-map XBB=XBB.TO`. Next run `python .\scripts\calculate_historical_metrics.py .\data\monthly_total_return_history.csv --source-name "Yahoo Finance via yfinance" --source-url "https://finance.yahoo.com/"`. The workflow writes a separate catalog and does not overwrite the common catalog. Yahoo data access and use are subject to Yahoo's terms; see [the yfinance project notes](https://github.com/ranaroussi/yfinance).

## Synthetic batch validation

### New 1,000-case persona experiment

The 1,000-case experiment uses synthetic 2025 Ontario inputs with 250 students,
250 employees, 250 sole proprietors, and 250 Ontario CCPC owners. All personas
use the same NSGA-II search with persona-specific decisions and tax calculations.
The search uses a population of **48**, **24** generations, and seed **20261020**.
The exact inputs are versioned in
[experiments/synthetic_personas_1000/cases.json](experiments/synthetic_personas_1000/cases.json).

From the repository root, use Python 3.10 or later to replay the saved cases.
Use `python3` in place of `python` if that's how you invoke that interpreter.

```sh
python -m pip install matplotlib
python scripts/validate_synthetic_batch.py --cases-file experiments/synthetic_personas_1000/cases.json --seed 20261020 --population 48 --generations 24 --output-dir outputs/synthetic_personas_1000_48x24
python scripts/analyze_persona_batch.py outputs/synthetic_personas_1000_48x24
python scripts/plot_synthetic_summary.py --source-dir outputs/synthetic_personas_1000_48x24 --output-dir outputs/persona_figures_48x24
python scripts/plot_synthetic_evolution.py --source-dir outputs/synthetic_personas_1000_48x24 --output-dir outputs/persona_evolution_replay_48x24
```

The validator copies the inputs into the local run folder alongside the seeded
and unseeded results and validation report. The plotting scripts write three
aggregate figures and two images per case. Open
`outputs/persona_evolution_replay_48x24/index.html` to browse the 2,000 case
images. Append `--case-id case_0001` to plot only the first student case.
The generated files under `outputs/` are Git-ignored. See the
[persona experiment guide](docs/persona_engines.md#reproduce-the-experiment) for
the file layout and grouped gallery locations.

The earlier 32/16 run completed all 1,000 cases and checked 792,490 distinct
combined plans with zero internal issues or warnings. Its
[result summary](docs/persona_1000_results.md) reports those historical outcomes.
The [48/24 result summary](docs/persona_48x24_results.md) reports the current
run, including per-persona results and seeded/unseeded comparisons.
The [gene status matrix](docs/gene_status.md) identifies which requested
decisions are active and which require additional one-year or multiyear models.
The [investment integration handoff](docs/daniel_investment_integration_handoff.md)
lists the work needed to make historical market outcomes part of the combined
objective and to rerun the synthetic experiment with market-informed seeds.
The batch validator replays these experiments with fixed-return contribution
seeds. The standalone combined CLI uses market-informed contribution seeds.

### Historical 100-case experiment

Run 100 reproducible synthetic Ontario cases through the combined optimizer:

```powershell
python .\scripts\validate_synthetic_batch.py
```

The script writes `outputs/synthetic_validation/cases.json` (all 100 inputs),
`results.json` (best tax and projected-gain plans for each case, with and without
investment-optimizer seeds, plus full account-level ETF/GIC allocation
outcomes), and `report.json` (coverage, counts, failed checks, and warnings).
It uses 20 cases in each of five scenario groups and covers tax years 2023-2026.
Each of the 200 combined-search runs uses population 24 and 12 generations.
The script checks contribution limits, tax-event flow, accounting identities,
finite tax results, and reported objective extrema. It checks sale proceeds
and realized gains or losses against the chosen sale fraction. For RESP cases
it also checks the grant, ending balance, and projected gain excluding the
RESP. The validator checks instrument
filtering at risk scores 1 to 5. The full pipeline applies independent RRSP, FHSA,
and TFSA risk ceilings, plus an RESP ceiling when supplied. It runs allocations for funded accounts, using historical
ETF returns and the illustrative GIC scenario. Risk 1 includes the GIC; risk 2
also includes VSB and XBB. These are internal consistency checks, not tax-law,
market forecast, or global-optimality validation. A warning identifies any plan
that uses prior-year losses without a modeled current-year tax benefit.

A fixed snapshot of the 100 synthetic inputs, per-case results, and report is
committed under [experiments/synthetic_100/](experiments/synthetic_100/) so team
members can inspect this run without executing it. A numerical walkthrough of
one case is in [docs/combined_optimizer_walkthrough.md](docs/combined_optimizer_walkthrough.md).
For a professor presentation, the [pipeline and method calls document](docs/Finance_Planning_Program_Pipeline_and_Methods.docx)
explains the historical combined call chain, NSGA-II selection, worked example,
and validation. The [persona guide](docs/persona_engines.md) and
[1,000-case results](docs/persona_1000_results.md) document the newer paths.

The committed five-gene snapshot completed all 100 cases and checked
36,187 distinct combined-optimizer plans with zero constraint or arithmetic
failures and zero recommendation warnings. It also ran 156 funded-account
ETF/GIC allocation searches with zero issues. These checks do not verify
tax-law accuracy, realistic returns, or global optimality. See the committed
report for the original five-gene results.

To compare the six-gene search with the original five-gene search on the exact
saved cases, run both modes with the same search settings and separate output
directories:

```powershell
python .\scripts\validate_synthetic_batch.py --cases-file .\experiments\synthetic_100\cases.json --output-dir .\outputs\six_genes
python .\scripts\validate_synthetic_batch.py --cases-file .\experiments\synthetic_100\cases.json --output-dir .\outputs\five_genes --fixed-sale-fraction
```

### Compare with the RESP enabled

Copy the saved case list. For each case in the copy, set
`investment.resp_room` to `2500` and `investment.resp_basic_grant_room` to
`500`. Copy `investment.tfsa_return` into `investment.resp_return` and
`account_risk_scores.TFSA` into `account_risk_scores.RESP`. This synthetic
scenario gives every case one beneficiary with available grant room. Save the
copy as `outputs/cases_with_resp.json` and run:

```powershell
python .\scripts\validate_synthetic_batch.py --cases-file .\outputs\cases_with_resp.json --output-dir .\outputs\seven_genes
```

In the paired experiment, the sum of the highest projected gains found across
the 100 seeded cases was $542,564.36 with five genes, $544,202.55 with six, and
$574,630.58 with the RESP scenario. The RESP run improved projected gain in
74 cases, tied in 23, and found a lower gain in 3. Estimated liquid cash for
the highest-gain plan fell in 59 cases. The gain objective includes the
education balance, and the search can explore different plans when a gene
is added.

### Visualize the evolution of all 100 cases

Install the plotting dependency and generate two PNG visuals per committed
synthetic case: contribution-search evolution and the complete contribution-to-ETF/GIC pipeline.

```powershell
python -m pip install matplotlib
python .\scripts\plot_synthetic_evolution.py
```

Open `outputs/synthetic_evolution/index.html` to browse both visuals for each
of the 100 cases. The companion image `case_001_full_pipeline.png` shows the
selected account contributions and the ETF/GIC Pareto options. To regenerate one
case while inspecting both images, run:

```powershell
python .\scripts\plot_synthetic_evolution.py --case-id case_001
```

The script reruns the **seeded combined NSGA-II** using the saved case inputs,
population, generation count, and random seed. It checks each final outcome
against the committed `results.json` before drawing the evolution image. The
full-pipeline companion uses the ETF/GIC Pareto results saved for that case. Generation 0 is the
initial selected population, including any proposals from the earlier
investment optimizer. Generations 1–12 show the selected population after
each round of crossover, mutation, ranking, and survival selection. A distinct
colour represents each generation and its Pareto frontier. The right-hand
plots trace the best tax and projected gain in each selected population.

The black frontier is the final non-dominated **two-objective** set across all
plans evaluated during the run, including plans no longer in the population.
The search is approximate, so these plots show how the best *found* results
evolved, not proof of a global optimum. The committed batch uses a zero cash
reserve; the reserve constraint is tested separately.
Graphs are generated under the Git-ignored `outputs/` directory.
For one aggregate figure across the 100 cases, run
`python .\scripts\plot_synthetic_summary.py`; it writes PNG and SVG files in
`outputs/figures/`, including a chart showing the independently assigned RRSP,
FHSA, and TFSA risk-score coverage and a full-pipeline outcome chart. The
batch runs the ETF/GIC allocation search for registered accounts funded by each
case's selected contribution plan when eligible CAD funds exist. Synthetic
cases cover account risk ceilings 1 through 5; risk 1 can select the illustrative
GIC and risk 2 can select the GIC and Canadian bond ETFs.
Searches use reduced settings for practical reruns and the same saved price
history for every synthetic client.

## Input data

The combined input JSON has a `tax` object and an `investment` object. All dollar amounts are in CAD. The supplied file contains **synthetic assumptions**, including its return percentages and FHSA eligibility flag.

| Input | Meaning |
|---|---|
| `tax.year`, `tax.province` | Tax data year and residence. The combined optimizer currently accepts Ontario; the underlying tax engine also has Quebec data. |
| `ordinary_income`, `interest_income`, `realized_capital_gains` | Fixed income and **gross** gains before a new investment decision. The tax engine applies the year-specific inclusion rate. |
| `rrsp_room`, `fhsa_room`, `tfsa_room` | Maximum new contributions. Enter verified remaining room rather than annual headline limits. |
| `fhsa_eligible` | Must be explicitly true before the search can contribute to an FHSA. |
| `prior_loss_balance` | Prior-year net capital losses already adjusted to **taxable dollars for the selected year**. Historical conversion is outside this prototype. |
| `available_cash` | Shared budget for contributions; money not contributed remains cash. |
| `resp_room`, `resp_basic_grant_room`, `resp_return` | Optional RESP inputs under `investment`. Supply the allowable personal contribution for one beneficiary, the verified basic CESG dollars available for that beneficiary this year, and a fixed annual return. Each defaults to zero. |
| `investment.minimum_cash_reserve` | Optional minimum uncommitted cash left after contributions; defaults to `$0`. It is a hard constraint, not an objective. It cannot exceed `available_cash`. You can also override it with `--minimum-cash-reserve`. |
| `step` | Size of each search increment, such as `$500`. |
| `rrsp_return`, `fhsa_return`, `tfsa_return`, `non_registered_price_return` | Fixed one-year scenario returns; these are assumptions, not forecasts. |
| `non_registered_limit` | Maximum part of the budget permitted in non-registered investments. |
| `non_registered_interest_rate`, `non_registered_sale_fraction` | Interest rate and reference share sold at year-end. The search can use the case's fraction or 0%, 25%, 50%, 75%, or 100%. With `--fixed-sale-fraction`, all candidates use the case's fraction. |
| `investment.persona` | Optional 2025 Ontario persona object. `kind` is `student`, `employee`, `business_sole`, or `business_ccpc`. Its other fields and the added active gene are specified in [the persona guide](docs/persona_engines.md). |

The [tax-only example](data/tax_optimization_example.json) uses the same tax fields without TFSA or non-registered decisions. The broader [sample client](data/sample_client.json) and [original synthetic feature set](data/original/) are preserved as project data. They contain dividends, medical and employment expenses, and other fields that the current tax calculator does not support. The persona layer supports only the specific verified donation-receipt claim described above. Neither optimizer loads those full records as a complete tax return.

### Model an RESP

To try a synthetic education savings case, copy the combined example to
`my_resp_case.json` and merge these fields into its `investment` object:

```json
{
  "resp_room": 2500,
  "resp_basic_grant_room": 500,
  "resp_return": 0.07
}
```

```powershell
python .\optimize_combined.py .\my_resp_case.json --resp-risk-score 1
```

The optimizer uses personal cash for the contribution and adds the basic CESG
to the RESP at the start of the simulated year. The grant is 20% of the personal
contribution up to the supplied grant room. The contribution generates no
deduction. The model takes eligibility and room from the caller and covers one
beneficiary, basic CESG, and one year of growth. Withdrawal taxation, additional
CESG, and the Canada Learning Bond are outside this model.
[CRA RESP guide](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/rc4092/registered-education-savings-plans-resps.html)

The gain objective includes the RESP education balance. The summary also shows
the grant, the RESP ending balance, projected gain excluding the RESP balance,
and estimated liquid cash. Stage 2 invests the personal contribution and
grant together. Set an optional RESP risk ceiling in `account_risk_scores.RESP`
or via `--resp-risk-score`.

The general-case search uses six genes when the case has no spendable RESP room
and seven when it can contribute at least one step to the RESP. A persona case
adds its supported persona-specific genes. The
`--fixed-sale-fraction` option removes the sale-fraction decision in either
case. It uses the supplied fraction even when the RESP is enabled.

## What the combined program does

1. **Validate the case and establish a baseline.** `CombinedCase` and `TaxActionCase` check numeric ranges and eligibility. The tax engine calculates federal and Ontario tax on the fixed income and gains before any new contributions or loss deduction.
2. **Build an investment search seed.** The CLI runs the historical ETF/GIC allocation engine for RRSP and TFSA at a reference $1,000, using each account's risk ceiling. The strongest median and fifth-percentile outcomes become one-year return scenarios for the contribution seed generator in `optimizer/planning.py`. Its proposed TFSA/RRSP/non-registered allocations are rounded to `step`, repaired to room and cash limits, and re-evaluated under the combined model. If no market context is supplied through the Python API, the older fixed-return seed path remains available. The seed searches use up to 200 bootstrap paths, population 8, and 4 generations; final funded-account searches retain their separately configured settings. This allocation engine currently screens ETFs and GICs, not individual stocks.
3. **Search account and tax decisions together.** Each chromosome has RRSP, FHSA, TFSA, and non-registered contributions, prior losses used, and a non-registered sale fraction. An RESP contribution gene is added when there is room for at least one step within the budget. Persona cases add supported tuition transfer, student-loan interest claim, recipient choice, donation claim, workplace RRSP match, CCA claim, or CCPC owner salary genes as applicable. The remainder of `available_cash` stays uncommitted. NSGA-II uses boundary, investment-seeded, and random candidates, then ranks, crosses, and mutates them. Repeated candidates are evaluated once and cached.
4. **Enforce hard limits.** Every candidate must fit the shared cash budget minus any minimum cash reserve, supplied account room, FHSA eligibility, available losses, and the amount of taxable gains that losses can offset. RRSP and FHSA deductions cannot exceed the modelled non-capital income. The reserve is checked against uncommitted cash before assumed investment returns or tax savings.
5. **Simulate a year.** `investment_engine/simulation.py` applies contributions at the start of the year and fixed returns to RRSP, FHSA, TFSA, and funded RESP accounts. Its non-registered holding model calculates interest, year-end sale proceeds, average adjusted cost base, realized gains/losses, remaining holding value, and cash.
6. **Calculate candidate tax.** The coordinator passes fixed and newly simulated income events, RRSP and FHSA deductions, and prior-loss use to `tax_engine/tax_calculator.py`. The optional `optimizer/persona_tax.py` layer calculates its specific 2025 tuition, donation, sole-proprietor CCA, or CCPC salary and corporation-tax effect. The core tax engine applies the configured gains inclusion rate, progressive federal/Ontario brackets, basic personal amount credits, Ontario surtax, tax reduction, and Health Premium. TFSA internal growth is not added as annual taxable income. The tax result contains a detailed breakdown.
7. **Score two objectives.** It minimizes current-year tax and maximizes projected one-year gain. For one case, maximizing gain is equivalent to maximizing projected year-end value because `available_cash` is fixed. The formulas are:

   ```text
   tax_savings = baseline_tax - candidate_tax
   cash_remaining = available_cash - total_contributions
   projected_value = cash_remaining + registered_account_values
                     + non_registered_ending_value + tax_savings
   projected_gain = projected_value - available_cash
   ```

   `estimated_liquid_cash = cash_remaining + non_registered_ending_cash + tax_savings` is still reported for context but does not affect selection or Pareto dominance.

8. **Report and compare.** The summary names the best *evaluated* plan for each objective, the size of the combined Pareto set, and the ETF Pareto alternatives for each funded registered account. By default it runs once with market-informed investment seeds and once without them, using the same combined population, generations and random seed. It reports the difference in the best outcomes, seed source, and market seed evaluation count. The seeded run spends extra evaluations, so this is a descriptive comparison rather than a controlled speed benchmark. Use `--skip-comparison` for a seeded-only run; `--show-pareto` includes the combined non-dominated plans in the summary.

The evolutionary search is approximate: “best” means best among candidates it evaluated, with no global-optimum guarantee. Use `--population`, `--generations`, and `--seed` to control the search. A fixed seed makes a given run reproducible.

## Reading the outputs

- `best_tax` has the lowest estimated current-year tax found; `best_projected_gain` has the highest projected one-year gain. They may be different plans.
- `investment_events.non_registered_sale_fraction` is the effective fraction applied to the taxable holding. It also records the case's fraction in fixed-sale mode.
- `resp_basic_grant` and `resp_ending_balance` report the grant and the projected education balance. `projected_gain_excluding_resp` subtracts the entire RESP ending balance from the gain objective, while the starting cash basis still includes the full original budget.
- `pareto_count` counts found plans for which no other evaluated plan has tax at least as low and gain at least as high, with a strict improvement in one. The full list is available with `--show-pareto` and in the evaluation log.
- `seeded_tax_improvement` and `seeded_gain_improvement` compare the seeded run to the run without investment seeds. Zero means the best outcome was the same in this run; a negative number means the seeded run did worse.
- `estimated_liquid_cash` includes the modelled tax difference from baseline. It is **not** a bank balance or an immediate refund. `projected_gain` combines assumed growth and current-year tax savings; it is **not** realized investment profit.

In the supplied example, both searches find the same plan for lowest tax and highest projected gain. Different valid input assumptions or reserve amounts can produce a different Pareto set.

## Other entry points and code map

| Path | Purpose |
|---|---|
| [optimize_combined.py](optimize_combined.py), [optimizer/combined.py](optimizer/combined.py) | Main integrated search and its command-line interface. |
| [optimize_tax.py](optimize_tax.py), [optimizer/tax_actions.py](optimizer/tax_actions.py) | Earlier tax-action-only NSGA-II, without TFSA/non-registered allocation. Writes `outputs/tax_results.json` and `outputs/tax_evaluation_log.json`. |
| [main.py](main.py), [optimizer/planning.py](optimizer/planning.py) | Original TFSA/RRSP/non-registered experiment and demonstrations. This optimizer supplies optional seeds to the integrated search. |
| [investment_engine/](investment_engine/), [tax_engine/](tax_engine/) | Deterministic annual investment simulation, user-maintained ETF/stock/GIC scenarios, and tax rules. Neither engine calls the other; the optimizer coordinates them. |
| [test/](test/) | Tax, investment, integration, constraint, and optimizer checks. |
| [scripts/validate_synthetic_batch.py](scripts/validate_synthetic_batch.py), [100-case snapshot](experiments/synthetic_100/), [1,000 persona inputs](experiments/synthetic_personas_1000/cases.json) | Reproducible synthetic batch validation and saved scenarios. |
| [scripts/plot_synthetic_evolution.py](scripts/plot_synthetic_evolution.py), [scripts/plot_synthetic_summary.py](scripts/plot_synthetic_summary.py) | Generation-by-generation plots for each case and the aggregate result figure; require matplotlib. |
| [optimizer/persona_tax.py](optimizer/persona_tax.py), [docs/persona_engines.md](docs/persona_engines.md), [data/persona_examples/](data/persona_examples/) | 2025 student, employee, and two business-owner paths, their model boundaries, and standalone example inputs. |
| [docs/project_workflow.md](docs/project_workflow.md) | Workflow diagram covering inputs, engines, both optimization stages, validation, and visual outputs. |
| [docs/tax_engine_scope.md](docs/tax_engine_scope.md), [docs/tax_engine_rationale.md](docs/tax_engine_rationale.md), [docs/investment_engine_interface.md](docs/investment_engine_interface.md), [docs/sources.md](docs/sources.md) | Detailed model boundaries, tax-engine rationale, investment risk and instrument interfaces, and tax-data sources. |

## Model boundaries

This is a synthetic, one-year decision-support prototype. Future registered-account withdrawal tax, tax on unsold non-registered gains, dividends, contribution-room verification, fees, inflation, multi-year retirement income, household tax, and full tax-return preparation are outside scope. The contribution search scores plans with fixed returns; its seed generator and the separate holdings search use historical-bootstrap scenarios. Results carry `professional_review_required: true`.

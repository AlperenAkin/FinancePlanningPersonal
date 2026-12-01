# One-Year Investment Engine Interface

This interface keeps the investment engine small enough to validate and gives the tax engine itemized annual events to calculate. The investment and tax engines remain separate modules. The `optimizer` package coordinates them: it generates/evaluates a candidate strategy, runs the investment simulation, maps supported outputs into tax events, calls the tax engine, and uses both results to score the candidate. Neither engine calls the other.

## Account treatment

- **Non-registered account:** taxable interest and realized gains/losses are reported to the tax engine. Track adjusted cost base (ACB) for assets that can produce capital gains or losses. Dividend rules remain outside the implemented tax scope.
- **TFSA:** track contributions, withdrawals, and ending value, but do not report internal investment income or TFSA withdrawals as taxable income.
- **RRSP:** track contributions, withdrawals, and ending value. Report the contribution amount separately from the deduction the user elects to claim; report withdrawals as taxable income. Investment income inside the RRSP is not reported annually as taxable income.

- **FHSA:** the combined coordinator supplies the confirmed contribution deduction to the tax engine. The model covers contributions and one-year balances.
- **RESP:** the combined coordinator deducts the personal contribution from the shared cash budget and adds the modeled basic grant to the RESP before simulating growth. The ending balance counts toward projected gain and is reported separately from estimated liquid cash. [RESP case inputs](../README.md#model-an-resp)

The caller supplies verified eligibility and room. Corporate and spousal accounts and FHSA or RESP withdrawals are outside this model.

## Annual input

- Tax year and province of residence.
- Starting balance and asset allocation for each supported account.
- One-year return assumptions by asset class, supplied as fixed inputs or explicit scenarios.
- Contributions, withdrawals, purchases, sales, and any elected RRSP deduction.
- For non-registered assets, starting ACB and transaction details needed to calculate realized gains or losses.
- For a combined plan, the sale fraction can vary by candidate. With `--fixed-sale-fraction`, the case's fraction applies to every candidate.

Keep return assumptions separate from tax rules. A deterministic return scenario is easier to validate than adding a return forecast model at this stage.

## Planner risk and goal inputs

The numeric risk score is applied as an eligibility ceiling in the separate account-level allocation search. It filters ETF and GIC choices after the combined NSGA-II selects account contributions; it does not change that contribution search's tax and gain objectives. Risk grades are prototype catalog labels, not a personal suitability assessment.

### Risk score scale

| Score | Working definition |
|---|---|
| 1 | Permits grade 1 only; currently the illustrative one-year GIC. |
| 2 | Permits grades 1-2; adds VSB and XBB Canadian bond ETFs. |
| 3 | Permits grades 1-3, including the risk-2 holdings. |
| 4 | Permits grades 1-4. |
| 5 | Permits grades 1-5. |

The older `conservative`, `balanced`, and `growth` labels remain accepted and map to scores 1, 3, and 5 if no numeric score is supplied. Instrument risk grades are ordinal, user-maintained labels; they are not measured volatility, a suitability standard, or a guarantee against loss. The score filters holdings in the separate account-allocation NSGA-II; it does not affect the combined contribution search.

### Investment universe

`InvestmentInstrument` stores a symbol, name, type (`ETF`, `stock`, or `GIC`), asset class, risk grade (1-5), the grade label and basis/source/date, exchange, currency, and an optional one-year return scenario. `load_instrument_universe(path)` loads a JSON list, while `eligible_instruments(universe, risk_score)` returns items within the selected grade ceiling. `simulate_instrument_portfolio(...)` projects the ending value from user-specified allocation fractions and return assumptions. Market-priced entries need a supplied scenario or price history depending on the workflow; a GIC uses its explicit fixed-rate scenario.

The small demonstration catalog at [data/investment_universe_example.json](../data/investment_universe_example.json) deliberately uses fictional symbols and illustrative returns. The common catalog at [data/investment_universe_common.json](../data/investment_universe_common.json) includes QQQ, VFV, TEC, XEQT, AAPL, MSFT, NVDA, AMZN, VSB, XBB, and `GIC-1Y-ILLUSTRATIVE`. Its ETF and stock entries have no catalog return assumption; the account-level search uses saved historical prices for eligible ETFs, while the illustrative GIC uses its stated 3% fixed scenario. This is not a live GIC quote. The engine does not connect to a brokerage or fetch live prices. The combined contribution search remains separate from security allocation and does not route individual ETF/GIC investment income into current-year tax events.

### Risk-grade method for the starter catalog

The project's 1–5 scale maps to Low, Low-to-medium, Medium, Medium-to-high, and High. For VFV, XEQT, and TEC, the starter records map the issuer's published category onto this project scale. For QQQ, the rating is a project judgment based on the issuer's disclosed concentration and sector risks because the issuer page does not offer a directly comparable category. The stock entries use a High project heuristic because one company creates material single-company concentration; this is not an issuer rating or a measured volatility ranking. Each record carries its basis, source where available, and date.

This is suitable for a transparent prototype catalog, but issuer methodologies and dates may differ. A stronger research comparison would calculate the same annualized volatility and maximum drawdown for every instrument from a consistent total-return history and window, then refresh the measures on a documented schedule. Do not interpret the starter grades as personalized suitability ratings.

The 100-case synthetic validation checks the fictional demonstration catalog and common catalog at risk scores 1 to 5. Its common-catalog projection checks use generated per-case returns for ETFs and stocks and the fixed 3% scenario for the illustrative GIC. Separately, the full pipeline allocation stage uses saved historical ETF price data and the GIC scenario. Every account risk score 1 to 5 is represented in 20 cases per account; scores 1 and 2 therefore exercise the GIC and Canadian bond ETFs. These checks validate filtering and internal arithmetic, not market forecasts or tax-law accuracy.

Example usage:

```python
from investment_engine import (
    eligible_instruments,
    load_instrument_universe,
    simulate_instrument_portfolio,
)

universe = load_instrument_universe("data/investment_universe_example.json")
eligible = eligible_instruments(universe, risk_score=3)
projection = simulate_instrument_portfolio(
    instruments=list(universe),
    allocations={"ETF-DEMO": 1.0},
    investment_amount=5_000,
    risk_score=3,
)
```

For real catalog entries whose return assumption is blank, pass a scenario explicitly, for example `annual_return_scenarios={"VFV": 0.0}`. The zero here would mean a flat-return test case only; it is not a forecast. Record the source and rationale for any scenario used in research results.

### Historical price metrics

Historical metrics are separate from `annual_return_scenario`. The project can download monthly adjusted close history with `yfinance`, then calculate metrics from its CSV. `yfinance` is an independent open-source library that uses Yahoo Finance's public interfaces; it is not affiliated with or endorsed by Yahoo, and its documentation says the Yahoo Finance API is intended for personal use. Check the applicable Yahoo terms before using or sharing downloaded data ([yfinance project notes](https://github.com/ranaroussi/yfinance)).

Install the optional data dependency from the repository root:

```powershell
python -m pip install -r requirements.txt
```

The downloader uses Yahoo symbols. US symbols in this catalog usually match directly; Canadian listings commonly need `.TO` (for example, VFV.TO). Provide explicit overrides where needed:

```powershell
python .\scripts\download_monthly_history.py --symbols QQQ,VFV,TEC,XEQT,AAPL,MSFT,NVDA,AMZN `
  --symbol-map VFV=VFV.TO --symbol-map TEC=TEC.TO --symbol-map XEQT=XEQT.TO
```

The downloader writes `data/monthly_total_return_history.csv`. It requests monthly bars with `auto_adjust=False` and uses Yahoo's `Adj Close` column; the yfinance docs say `auto_adjust` adjusts OHLC values and that it defaults to true ([download API reference](https://ranaroussi.github.io/yfinance/reference/api/yfinance.download.html)). Yahoo describes adjusted close as accounting for splits and dividend distributions ([Yahoo adjusted-close explanation](https://help.yahoo.com/kb/SLN28256.html)). The current, incomplete month is excluded. Provider symbols may vary and Yahoo may not return data for every listing, so inspect the output and check each mapping if a ticker fails.

Then calculate the historical metrics and create the separate metrics catalog:

```powershell
python .\scripts\calculate_historical_metrics.py .\data\monthly_total_return_history.csv `
  --source-name "Yahoo Finance via yfinance" `
  --source-url "https://finance.yahoo.com/"
```

The default output is `data/investment_universe_with_historical_metrics.json`; the original common catalog is left untouched. The output embeds a `historical_metrics` object per matched symbol, including provenance and period bounds. The application loader returns it as a `HistoricalMetrics` value. The fields are trailing 1-year adjusted return, 3- and 5-year CAGR, 5-year annualized volatility from monthly returns (`sample standard deviation × sqrt(12)`), and 5-year maximum drawdown. Thirteen, 37, and 61 consecutive monthly observations are needed for the 1-, 3-, and 5-year measures, respectively; unavailable measures remain `null`. Missing months and duplicate ticker-month rows are rejected.

Historical measurements describe the selected past window; the optimizer's one-year scenario still requires a separately chosen `annual_return_scenario`. Do not copy a historical CAGR into that scenario without explicitly documenting the modeling assumption. For manual or other-provider input, use [the CSV template](../data/monthly_total_return_history_template.csv) and the existing calculator command above.

Run `python .\\main.py` from the repository root to see this example alongside the existing tax and account demonstrations. Run `python -m unittest discover -s test -v` to run the project checks, including instrument filtering and projection cases.

### Selectable goals

| Goal | Working meaning | Extra input |
|---|---|---|
| Preserve capital | Maintain the starting nominal portfolio value over the selected horizon. | Horizon |
| Grow wealth | Prefer higher gross ending portfolio value while minimizing current-year tax in the prototype. | Horizon |
| Generate income | Meet an annual income target. | Target amount in CAD and horizon |
| Reach target balance | Reach a desired portfolio balance. | Target amount in CAD and horizon |
| Minimize tax | Reduce annual tax while respecting the other selected goals. | Horizon |

Each goal has a priority from 1 (highest) to 5 (lowest). The current model requires a positive target for income and target-balance goals and allows each goal type at most once. Targets and priorities are stored only; they do not yet change the simulation or calculate goal progress. Neither the original nor the combined NSGA-II search reads these selected goals or priorities.

Example:

```python
from investment_engine import (
    GoalType,
    InvestmentGoal,
    PlannerPreferences,
    RiskTolerance,
)

preferences = PlannerPreferences(
    risk_tolerance=RiskTolerance.BALANCED,
    goals=(
        InvestmentGoal(
            goal_type=GoalType.REACH_TARGET_BALANCE,
            target_amount=100_000,
            horizon_years=5,
            priority=1,
        ),
        InvestmentGoal(
            goal_type=GoalType.MINIMIZE_TAX,
            horizon_years=1,
            priority=2,
        ),
    ),
)
```

## Annual output to the tax coordinator

Return taxable events as separate fields rather than one combined income number:

```text
employment_or_other_ordinary_income
interest_income
realized_capital_gains
realized_capital_losses
rrsp_deduction_claimed
rrsp_withdrawals
```

Also report ending balances by account and an explanation of each event. The tax engine applies supported year-specific inclusion and deduction rules. Do not silently net or transform event fields in the investment engine. The current tax interface supports ordinary income, interest, RRSP withdrawals, the RRSP deduction, and current-year gains/losses; dividend fields are future work.

### Tax-event interface

```python
from tax_engine import TaxableEvents, calculate_tax_from_events

# `investment_result` represents supported annual investment events.
events = TaxableEvents(
    ordinary_income=user_ordinary_income,
    interest_income=investment_result.interest_income,
    realized_capital_gains=investment_result.realized_capital_gains,
    realized_capital_losses=investment_result.realized_capital_losses,
    rrsp_withdrawals=investment_result.rrsp_withdrawals,
    rrsp_deduction=investment_result.rrsp_deduction_claimed,
)
tax_result = calculate_tax_from_events(events, province="ON", year=2026)
# The optimizer evaluates investment and tax results for this candidate.
```

The integration tests in `test/test_investment_engine.py` and `test/test_combined_optimizer.py` exercise candidate allocation through both simulations and tax calculation. `optimizer.planning.evaluate_plan` coordinates the original experiment; `optimizer.combined.evaluate_combined_plan` coordinates the combined search described in the README.

## First NSGA-II experiment

This section documents the original portfolio-allocation experiment in `optimizer.planning`. The current combined optimizer adds FHSA, contribution-room and optional minimum-cash-reserve constraints, and prior-loss use. It minimizes estimated current-year tax and maximizes projected one-year gain; its complete process is in the README.

The initial genome has three values: the share of a fixed contribution budget assigned to TFSA, the share assigned to RRSP (the remainder goes to non-registered), and the share of RRSP contributions deducted this year. The candidate is evaluated by running the account and non-registered simulations, constructing `TaxableEvents`, and calculating tax.

The two objectives are **minimize current-year tax payable** and **maximize gross year-end portfolio value**. These can conflict because account allocations receive different deterministic returns and non-registered sales can realize taxable gains. After-tax year-end value is also reported, but it is not a separate objective because subtracting the tax objective from gross value would make it largely redundant in this one-year model.

This is a first algorithm prototype, not a complete financial recommendation system. It assumes one fixed annual return scenario, no contribution-room constraints, no withdrawals, and one specified non-registered sale fraction. It reports RRSP value before future withdrawal tax. Risk tolerance and goal priorities are stored by the existing preference model but are not yet translated into optimizer constraints or objective weights. Results therefore should be interpreted as a demonstration of NSGA-II coordination, not as personalized advice.

## Suggested build order

1. Add the account ledger and deterministic one-year balance changes without taxes. **Implemented.**
2. Add TFSA and RRSP treatment, with explicit contribution and withdrawal reporting. **Basic cash-flow reporting and RRSP tax-event support implemented. The combined optimizer checks supplied TFSA/RRSP/FHSA room, but the account ledger itself does not verify room.**
3. Add non-registered interest and realized gains/losses with ACB tracking. **First simplified holding-level calculation implemented.**
4. Pass supported investment events through a coordinator into the tax engine and validate each rule against official annual materials. **Basic event-based interface and integration test implemented.**
5. Implement candidate encoding, objective evaluation, and NSGA-II selection. **Initial one-year deterministic prototype implemented in the `optimizer` package; the assumptions and limitations are described above.**
6. Add dividends after their gross-up and credit calculations are separately specified and tested.

## Open model design decisions

- The current return is a fixed user-supplied percentage. Scenario or stochastic returns would need a separate, validated risk model.
- The current portfolio supports registered-account contributions, non-registered purchases, interest and a year-end proportional sale. Broader asset classes and transactions need explicit rules.
- Dividends remain excluded until federal/provincial gross-up and credit calculations are specified and tested.
- RRSP withdrawal withholding is not modeled; the current combined search makes no withdrawals.
- Transfers, foreign income, superficial losses and other complex cases remain excluded.

## Current boundary

The account ledger accepts one or more accounts with an opening balance, contribution, withdrawal, and fixed annual return. Cash flows are assumed to occur at the start of the year; the return is applied to the remaining balance. It reports account-level and total closing balances, growth, and RRSP contributions, claimed deductions, and withdrawals. The current optimizer candidate does not yet make withdrawal decisions.

For example:

```python
from investment_engine import AccountType, AccountYearInput, simulate_year

result = simulate_year([
    AccountYearInput(
        account_id="tfsa-1",
        account_type=AccountType.TFSA,
        opening_balance=20_000,
        contribution=5_000,
        annual_return=0.05,
    ),
    AccountYearInput(
        account_id="rrsp-1",
        account_type=AccountType.RRSP,
        opening_balance=30_000,
        contribution=4_000,
        annual_return=0.04,
        rrsp_deduction_claimed=4_000,
    ),
])
```

For a non-registered holding, `NonRegisteredAssetYearInput` accepts opening market value and ACB, purchases, a fixed price return, a fraction sold, and an explicit interest amount. Purchases occur at the start of the year, price growth is applied for the year, and sales occur at year-end. The sold portion receives a proportional share of the pooled ACB. The output keeps interest, sale proceeds, realized gains, realized losses, remaining market value, ACB, and cash separate. For example:

```python
from investment_engine import (
    NonRegisteredAssetYearInput,
    simulate_non_registered_assets,
)

result = simulate_non_registered_assets([
    NonRegisteredAssetYearInput(
        asset_id="fund-a",
        opening_market_value=10_000,
        opening_acb=8_000,
        purchase_amount=1_000,
        annual_price_return=0.08,
        sale_fraction=0.25,
        interest_income=120,
    ),
])
```

This first holding model assumes each asset ID represents a pool of identical property for average-ACB purposes. It does not apply superficial-loss rules, fees, foreign exchange, or dividends. Returns inside TFSA and RRSP accounts are not itemized by income type. Contribution room is not validated. The tax engine supports event-based tax calculation for ordinary income, interest, RRSP withdrawals, claimed deduction, and current-year capital gains/losses. The initial NSGA-II coordinator is available in `optimizer.planning`; it only explores contribution allocation and RRSP deduction choices for a single year.

## Experimental TFSA historical bootstrap

`forecast_tfsa_from_history` in `investment_engine/tfsa_forecast.py` estimates a distribution of one-year ending balances from aligned monthly adjusted prices. It samples observed joint monthly returns with replacement, which preserves the sampled month-to-month co-movement between selected instruments, and rebalances to the user-supplied weights each month. A fixed seed makes a run reproducible.

The caller supplies an explicit allocation whose weights sum to 1.0. `risk_score` (1–5) is an eligibility ceiling: every selected instrument's catalog risk grade must be at or below it. It does not infer the investor's risk tolerance, choose assets, or create weights. The current common catalog's risk grades are screening labels and may be heuristic, not calibrated risk forecasts.

Run the sample from the repository root:

```powershell
python .\scripts\forecast_tfsa.py --opening-balance 20000 --contribution 5000 --risk-score 3 --allocations VFV=0.5,XEQT=0.5
```

By default, the script reads `data/investment_universe_common.json` and `data/monthly_total_return_history.csv`, uses the latest 60 monthly return observations, runs 10,000 paths, and uses seed 42. The contribution is assumed invested at the start of the forecast year. Output includes mean, 5th percentile, median, and 95th percentile ending balances and the proportion of paths below the total opening balance plus contribution. Percentiles summarize this simulation's historical resampling assumptions; they are not confidence bounds or promises about future returns. Past performance cannot predict future results ([Investor.gov](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-47)). Fund risk ratings are also not guarantees and can change ([Canadian Securities Administrators](https://www.securities-administrators.ca/investor-tools/understanding-your-investments/etf-facts/)).

The implementation requires enough consecutive monthly observations for every chosen market-priced symbol and requires the holdings to share a currency because FX history is not modeled. It does not model fees, inflation, deposits during the year, withdrawals, market regime changes, or tax events. `optimize_combined.py` runs the combined contribution search followed by a separate ETF/GIC allocation search for each funded registered account, and includes both stages in its summary and log JSON outputs.

## NSGA-II registered-account ETF and GIC allocation search

`optimizer/tfsa_allocation.py` provides an NSGA-II search that chooses ETF/GIC weights in 1-percentage-point increments for a specified registered-account investment amount. It filters the common catalog to CAD ETFs and GICs with risk grades at or below the requested score. ETFs use shared bootstrap paths built from aligned monthly adjusted prices; the illustrative GIC uses its catalog fixed-rate scenario and does not require price history. The two objectives are to maximize median ending balance and 5th-percentile ending balance. The resulting Pareto set reports each holding's weight and dollar amount, plus estimated loss probability for context. A GIC scenario is deterministic and omits issuer, insurance, and liquidity terms.

Example:

```powershell
python .\scripts\optimize_tfsa_allocation.py --investment-amount 15000 --risk-score 3 --currency CAD
```

The default run uses 60 monthly returns for market-priced assets, 2,000 simulations, a population of 32, 30 generations, and seed 42. The search is reproducible for the same inputs and data. Its risk score is a catalog grade ceiling; it is not a validated investor risk model. The user must still choose among the Pareto alternatives based on their acceptable downside and goals. A score-1 GIC-only search returns its single fixed-rate scenario without requiring price history.

Both the main summary writer and the dedicated staged runner link account contributions to separate RRSP, FHSA, TFSA, and RESP ETF/GIC searches:

```powershell
python .\scripts\optimize_combined_portfolios.py --risk-score 3 --currency CAD
```

It uses the combined NSGA-II to select a contribution plan (`best_projected_gain` by default, or `--plan best_tax`), then runs a separate ETF/GIC allocation NSGA-II for each registered account receiving a positive contribution. `optimize_combined.py` writes both stages into its regular summary and log; the dedicated staged runner writes `outputs/combined_portfolio_results.json`. Before the combined search, each CLI now runs the ETF/GIC engine at a reference $1,000 for eligible RRSP and TFSA assets. Its strongest median and fifth-percentile outcomes inform contribution seed scenarios. The combined search still scores every plan using fixed case-file returns, including every market-informed seed; market history therefore influences the search path but does not replace the objective model. The final investment stage evaluates each account's funded amount separately and does not model future RRSP/FHSA withdrawal tax. The output is a research scenario, not individualized investment advice.

The RESP holdings search invests the personal contribution plus its modeled basic grant. The staged runner supports account-specific risk ceilings. A shared `--risk-score` is the default. Use `--rrsp-risk-score`, `--fhsa-risk-score`, `--tfsa-risk-score`, and `--resp-risk-score` to override ceilings independently.

```powershell
python .\scripts\optimize_combined_portfolios.py --rrsp-risk-score 5 --tfsa-risk-score 3 --fhsa-risk-score 3 --currency CAD
```

Each ceiling filters eligible ETF and GIC grades for that account. It does not estimate user risk capacity from a questionnaire or ensure that the resulting allocation is suitable.

# Project Workflow

This diagram shows the current data flow from client inputs through the tax and investment models, both optimization stages, validation, and visual outputs.

```mermaid
flowchart TD
    subgraph Inputs[Inputs and reference data]
        CASE[Client case JSON<br/>income, contribution room, cash,<br/>account-level return assumptions]
        PREF[Account risk ceilings<br/>RRSP / FHSA / TFSA / RESP: 1–5]
        CATALOG[Investment catalog JSON<br/>ETFs, stocks, GIC, risk grades]
        TAXDATA[Annual tax tables<br/>brackets, credits, tax parameters]
        YAHOO[Yahoo Finance via yfinance]
        DOWNLOAD[Monthly adjusted price history CSV]
        METRICS[Historical metrics catalog<br/>optional summary statistics]
        YAHOO --> DOWNLOAD
        DOWNLOAD --> METRICS
    end

    subgraph MainWorkflow[Sequential account and investment workflow]
        LOAD[Load and validate client case]
        COMBINED[Combined NSGA-II<br/>genes: RRSP, FHSA, TFSA,<br/>non-registered, prior losses,<br/>year-end taxable sale fraction,<br/>optional RESP contribution]
        SIM[Investment simulator<br/>fixed account returns and<br/>non-registered asset events]
        TAX[Tax engine<br/>annual brackets, credits,<br/>deductions and taxable events]
        OBJECTIVES[Score each candidate<br/>minimize current-year tax<br/>maximize projected one-year gain]
        PARETO[Combined Pareto plans<br/>best tax / best projected gain]
        SELECT[Select plan<br/>best_projected_gain by default<br/>or best_tax]
        ACCOUNTS[Read funded RRSP, FHSA,<br/>TFSA and RESP investment amounts]
        FILTER[Per-account eligible holding filter<br/>risk ceiling and currency]
        BOOTSTRAP[Build aligned monthly returns<br/>and shared bootstrap paths]
        ETFNSGA[ETF/GIC allocation NSGA-II<br/>genes: whole-percent weights]
        ETFOBJECTIVES[Compare allocations<br/>maximize median ending balance<br/>maximize 5th-percentile balance]
        ETFFRONT[Per-account Pareto allocations<br/>ETF/GIC weights, dollar amounts,<br/>loss probability]
        OUTPUT[combined_portfolio_results.json]

        LOAD --> COMBINED
        COMBINED --> SIM
        SIM --> TAX
        TAX --> OBJECTIVES
        OBJECTIVES --> COMBINED
        OBJECTIVES --> PARETO
        PARETO --> SELECT
        SELECT --> ACCOUNTS
        ACCOUNTS --> FILTER
        FILTER --> ETFNSGA
        BOOTSTRAP --> ETFNSGA
        ETFNSGA --> ETFOBJECTIVES
        ETFOBJECTIVES --> ETFNSGA
        ETFOBJECTIVES --> ETFFRONT
        ETFFRONT --> OUTPUT
    end

    CASE --> LOAD
    TAXDATA --> TAX
    PREF --> FILTER
    CATALOG --> FILTER
    DOWNLOAD --> BOOTSTRAP

    subgraph Validation[Validation and visuals]
        TESTS[Unit and integration tests]
        SYNTH[Generate 100 synthetic client cases]
        BATCH[Run seeded and unseeded<br/>combined contribution NSGA-II,<br/>then ETF history + GIC scenario<br/>allocation NSGA-II for funded accounts]
        SNAPSHOT[experiments/synthetic_100<br/>cases.json, results.json, report.json]
        GRAPHS[Plot contribution-search history,<br/>aggregate outcomes, risk coverage,<br/>and ETF/GIC allocation outcomes]
        PLOTS[outputs/figures and<br/>outputs/synthetic_evolution]
        SYNTH --> BATCH
        BATCH --> SNAPSHOT
        SNAPSHOT --> GRAPHS
        GRAPHS --> PLOTS
    end

    TAX --> TESTS
    SIM --> TESTS
    COMBINED --> TESTS
    ETFNSGA --> TESTS
```

## Run the main workflow

From the repository root in PowerShell:

```powershell
python .\scripts\optimize_combined_portfolios.py --risk-score 3 --currency CAD
```

The combined optimizer chooses an account contribution plan. The second stage then searches ETF/GIC allocations for each registered account receiving a contribution. To set different risk ceilings by account, for example risk 5 for the RRSP and risk 3 for the TFSA and FHSA:

```powershell
python .\scripts\optimize_combined_portfolios.py --rrsp-risk-score 5 --tfsa-risk-score 3 --fhsa-risk-score 3 --currency CAD
```

The risk score is a ceiling on each holding's catalog grade. It filters eligible assets; it does not measure a person's risk capacity or select a uniquely suitable portfolio. Risk 1 currently admits the illustrative GIC; risk 2 also admits VSB and XBB. The allocation stage returns Pareto alternatives for review.

Cases with RESP room can fund an education account. The funded amount passed to
Stage 2 includes the modeled basic grant. Use `--resp-risk-score` to set a
separate ceiling. Use `--fixed-sale-fraction` to apply the same case-supplied
sale fraction to every contribution plan. [RESP setup and validation](../README.md#model-an-resp)

## Run validation and make the visuals

```powershell
python -m unittest discover -s test -v
python .\scripts\validate_synthetic_batch.py
python .\scripts\plot_synthetic_summary.py
python .\scripts\plot_synthetic_evolution.py
```

The 100-case validator runs the combined contribution search twice per case (seeded and unseeded), checks contribution constraints and arithmetic, and then runs the ETF/GIC allocation NSGA-II for each account funded by the seeded `best_projected_gain` plan when that account has eligible CAD funds. The synthetic accounts exercise independent risk ceilings 1 through 5; risk 1 includes the illustrative GIC and risk 2 includes the GIC plus Canadian bond ETFs. This is a repeatable integration stress check, not a market forecast or personalized recommendation. The summary graph shows aggregate contribution results, risk-score coverage, and allocation-stage outcomes. The per-case evolution page links to both the combined NSGA-II generation history and a full-pipeline visual showing selected contributions and second-stage ETF/GIC Pareto options. Plots are generated locally under `outputs/`; saved inputs, results, and report are stored in `experiments/synthetic_100/`.

The separate 1,000-case experiment uses the
[saved persona inputs](../experiments/synthetic_personas_1000/cases.json).
The [persona experiment guide](persona_engines.md#reproduce-the-experiment)
describes how to replay them and browse the resulting plots.

## Current model boundary

The contribution search and ETF/GIC-weight search run sequentially. The contribution stage uses fixed return assumptions in the client case; historical ETF returns and the illustrative GIC rate are used in the later allocation stage and do not feed back into the contribution decision. The GIC rate is an explicit example assumption rather than a live rate quote; issuer, insurance eligibility, and liquidity conditions are omitted. The tax model is a research prototype and does not include every tax item or future registered-account withdrawal tax. Historical bootstrap results are scenarios based on past observations, not reliable predictions of future returns.

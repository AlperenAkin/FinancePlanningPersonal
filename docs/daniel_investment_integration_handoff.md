# Daniel: complete investment-engine integration

## Current behavior

The one-year combined NSGA-II in `optimizer/combined.py:evolve_combined` optimizes
contribution amounts, tax decisions, and a non-registered sale fraction. Its
objectives are current-year estimated tax and projected gain. The latter still
uses the fixed account return assumptions in each input case.

The two main entry points, `optimize_combined.py` and
`scripts/optimize_combined_portfolios.py`, now pass `MarketSeedInputs` into that
search. At a reference $1,000 per eligible RRSP and TFSA, the ETF/GIC engine in
`optimizer/tfsa_allocation.py:optimize_etf_allocations` searches weights using
historical monthly returns and an illustrative GIC rate. The strongest median
and fifth-percentile outcomes become return scenarios for the older
`optimizer/planning.py:nsga2` contribution seed generator. All proposals are
repaired and scored by the combined evaluator. After the combined search, a
separate ETF/GIC search chooses weight alternatives for each *funded* RRSP,
FHSA, TFSA, or RESP.

The output reports `investment_seed_source` and `market_seed_evaluations`.
`historical_etf_gic` means the market stage contributed a return scenario;
`legacy_fixed_returns` means the Python API ran without market inputs. The
market engine currently considers ETF and GIC instruments, not individual
stocks. Market-informed seeds change the search path, but **do not change the
combined objective values** for a given contribution plan.

## Integration work remaining

1. **Make market outcomes part of candidate evaluation.** Design a joint
   chromosome or a documented nested evaluation that includes account funding
   and ETF/GIC weights. For each candidate, calculate one-year portfolio
   outcomes from the chosen eligible instruments, account risk ceilings,
   contributions, and shared historical-bootstrap paths. Pass resulting
   interest, dividends, realized gains/losses, and account balances into the
   tax/coordinator model as applicable. Avoid treating market median as a
   guaranteed return. Preserve a comparison mode using the current fixed
   return evaluator so the impact is measurable.
2. **Cover every account and investment type deliberately.** The seed stage
   currently derives scenarios only for RRSP and TFSA. Add FHSA and RESP where
   eligible, including RESP grant dollars. Decide how non-registered holdings
   and individual stocks enter the search; they require cost basis, sale,
   income, and capital-gain tax events. The current ETF/GIC allocation search
   filters out stocks. Document any instrument type that remains unsupported.
3. **Keep objectives and constraints consistent.** The combined search
   minimizes current-year tax and maximizes one-year projected gain; cash
   reserve is only an optional constraint. Market-risk criteria (for example
   fifth-percentile value or loss probability) need an explicit role: hard
   constraint, extra objective, or reported Pareto diagnostic. Do not silently
   replace the user's two-objective definition. Enforce account room, cash,
   risk-grade ceilings, currency, and valid contribution timing after every
   mutation/crossover.
4. **Use reproducible, efficient market evaluation.** Load and align market
   history once per case, share bootstrap paths across candidate portfolios,
   cache repeated allocation/evaluation results, and record data vintage,
   symbols, seed, simulations, and search budgets. Define behavior for missing
   history, no eligible instruments, or a GIC-only account. The current seed
   stage uses up to 200 paths, population 8, and 4 generations; the final
   allocation stage has separate settings.
5. **Wire the batch experiment.** `scripts/validate_synthetic_batch.py` still
   calls `evolve_combined` without `MarketSeedInputs`. The saved 1,000-case
   outputs and graphs therefore reflect the earlier fixed-return seeds. Add
   the market catalog, price history, per-account risk ceilings, seed mode,
   and market settings to each seeded case and its report. Leave the unseeded
   control unchanged. Update `scripts/plot_synthetic_evolution.py` to rerun
   each case using its recorded seed mode before checking saved endpoints.
6. **Validate and rerun.** Add targeted tests showing that changing history or
   eligible assets can change the evaluated portfolio result; matching inputs
   and seed reproduce the same results; cash/room/tax identities still hold;
   and seeded versus unseeded comparisons use equal combined-search budgets.
   Run `python -m unittest discover -s test -q`, then regenerate the 1,000
   synthetic cases at population 48 and 24 generations, the analysis report,
   three aggregate figures, and 2,000 case figures. Version the output
   directory separately so the old experiment remains inspectable. Check
   `issue_count`, `warning_count`, and all figure counts before updating the
   result summary.

## Other project work still pending

- The requested persona decisions listed in `docs/gene_status.md` are not all
  active. Many need verified loan, employer-plan, holdings, business asset,
  debt, or corporate-tax inputs. Bonus, option, and capital-purchase timing
  across years need a multiyear model; the current scope remains one year.
- The student, employee, sole-proprietor, and Ontario CCPC tax evaluators are
  narrow research scenarios. Payroll CPP/EI, dividend integration, corporate
  passive income/refundable tax, CCA recapture/UCC continuation, benefits,
  future registered-account withdrawals, and professional tax validation
  remain outside the current model.
- The 1,000-case checks establish internal arithmetic and constraints, not
  forecast skill, tax-return accuracy, or a global optimum. Repeat the
  seeded/unseeded comparison after market integration and document search
  costs as well as outcome differences.

The commands and current pipeline are in `README.md` and
`docs/investment_engine_interface.md`; the older 48/24 results are recorded in
`docs/persona_48x24_results.md`.

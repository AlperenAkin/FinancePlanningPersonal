# 1,000-case persona experiment: observed results

This reproducible run used 2025 Ontario synthetic inputs: 250 students, 250
employees, 250 sole proprietors, and 250 Ontario CCPC owners. The combined
NSGA-II used population 32, 16 generations, and random seed 20261020. Each
case was run with and without legacy investment-optimizer seeds. The
registered-account ETF/GIC stage used its separate 8/4 search settings.

All 1,000 cases completed. The validator checked **792,490 distinct combined
plans** and completed **1,622** funded-account ETF/GIC searches, with **zero
internal issues and zero warnings**. This establishes that the implemented
constraints, arithmetic identities, event flow, and reported extrema were
consistent in this experiment. It does not establish tax-return accuracy or a
global optimum.

| Case type | Cases with lower estimated tax | Cases with positive projected gain | Both | Median tax saving at lowest-tax plan | Median gain at highest-gain plan |
|---|---:|---:|---:|---:|---:|
| Student | 249 / 250 | 249 / 250 | 248 / 250 | $977.50 | $2,001.05 |
| Employee | 250 / 250 | 250 / 250 | 250 / 250 | $5,239.68 | $5,805.94 |
| Sole proprietor | 250 / 250 | 250 / 250 | 250 / 250 | $6,395.75 | $6,970.46 |
| Ontario CCPC owner | 248 / 250 | 249 / 250 | 248 / 250 | $2,117.41 | $2,683.25 |
| **Total** | **997 / 1,000** | **998 / 1,000** | **996 / 1,000** | — | — |

The best-tax and best-gain plans can differ. “Positive projected gain” includes
modeled **tax savings** as well as assumed one-year account growth. It is not
realized investment profit. The zero-action plan is always evaluated and has
zero incremental gain, so the reported best-gain value cannot be negative in
this model. For a student, the objective includes the
recipient's tax credit; for a CCPC, corporate assets and owner cash have
different liquidity. See [the model guide](persona_engines.md).

Four cases did not meet both conditions: `case_0212` tied the baseline tax and
zero gain; `case_0284` tied baseline tax but found $600 gain; `case_0757`
reduced tax by $48.87 while its highest-gain plan tied zero; and `case_0777`
tied baseline tax but found $935 gain. This is why the two totals above are
not interchangeable.

The additional persona decision was nonzero in the seeded best-tax plan for
176 student cases, 236 employee cases, 240 sole-proprietor cases, and 66 CCPC
cases. A zero value can be the best found choice, for example when tuition
cannot be transferred or salary would raise total owner-plus-corporation tax.

Seeding was not uniformly beneficial. Relative to the unseeded run, it found
lower tax in 71 cases, the same lowest tax in 850, and higher lowest tax in 79.
It found higher projected gain in 130 cases, the same in 772, and lower in 98.
The seeded run performs additional legacy-optimizer evaluations; these counts
describe outcomes at the recorded settings and are not a controlled speed
comparison.

The generated artifacts are in Git-ignored `outputs/`:

| Path | Contents |
|---|---|
| `outputs/synthetic_personas_1000/cases.json` | All synthetic inputs. |
| `outputs/synthetic_personas_1000/results.json` | Per-case seeded/unseeded endpoints and full account-allocation outcomes. |
| `outputs/synthetic_personas_1000/report.json` | Search settings, coverage, checks, warnings, and comparison counts. |
| `outputs/synthetic_personas_1000/analysis.json` | Counts and medians by persona type. |
| `outputs/persona_figures/` | Three aggregate graphs, each in PNG and SVG. |
| `outputs/persona_evolution/index.html` | Browser for 1,000 colored-generation/Pareto graphs and 1,000 full-pipeline graphs. |

Reproduce the files with the commands in [README.md](../README.md#new-1000-case-persona-experiment).

# 1,000-case persona experiment at population 48, 24 generations

This reproducible run used synthetic 2025 Ontario cases: 250 students, 250
employees, 250 sole proprietors, and 250 Ontario CCPC owners. The combined
NSGA-II used population **48**, **24** generations, and random seed 20261020.
Each case ran with and without investment-optimizer seeds. The separate
registered-account ETF/GIC allocation search used population 8 and 4
generations for funded accounts. The exact input snapshot is versioned in
[experiments/synthetic_personas_1000/cases.json](../experiments/synthetic_personas_1000/cases.json).

All **1,000** cases completed. The validator checked **1,590,034 distinct
combined plans** and completed **1,612** funded-account allocation searches,
with **zero internal issues and zero warnings**.

| Case type | Lower estimated tax | Positive projected gain | Both | Median tax saving at lowest-tax plan | Median gain at highest-gain plan |
|---|---:|---:|---:|---:|---:|
| Student | 250 / 250 | 250 / 250 | 250 / 250 | $1,225.25 | $2,190.00 |
| Employee | 250 / 250 | 250 / 250 | 250 / 250 | $5,182.34 | $6,677.18 |
| Sole proprietor | 250 / 250 | 250 / 250 | 250 / 250 | $6,518.09 | $7,435.31 |
| Ontario CCPC owner | 247 / 250 | 248 / 250 | 247 / 250 | $1,955.60 | $2,837.45 |
| **Total** | **997 / 1,000** | **998 / 1,000** | **997 / 1,000** | — | — |

The added student-loan-interest claim was nonzero in 191 student best-tax
plans; the alternate tuition recipient was selected in 49. The workplace
group RRSP contribution was nonzero in 99 employee best-tax plans and 205
employee best-gain plans. These are use counts, not causal estimates: zero can
be the best found choice or reflect a nonbinding input.

Compared with the unseeded run, the seeded run found lower tax in **58** cases,
the same in **896**, and higher tax in **46**. It found higher projected gain in
**85** cases, the same in **847**, and lower gain in **68**. Seeds do not
guarantee improvement at a fixed search budget; they also require extra
legacy-optimizer evaluations.

“Projected gain” includes modeled tax savings and assumed one-year investment
growth, so it is **not realized investment profit**. The two optimization
endpoints can be different plans. The zero-action plan is evaluated, which
gives zero incremental gain. The checks verify the implementation's arithmetic,
constraints, and extrema among evaluated candidates. They do **not** verify
tax-return accuracy, forecast investment returns, or prove a global optimum.
See the [persona model guide](persona_engines.md) and [gene status](gene_status.md)
for scope and remaining decisions.

The replay commands generate these files under Git-ignored `outputs/`.

| Path | Contents |
|---|---|
| `outputs/synthetic_personas_1000_48x24/cases.json` | Run-local copy of the versioned input snapshot. |
| `outputs/synthetic_personas_1000_48x24/results.json` | Seeded and unseeded endpoints, plus account allocation outcomes. |
| `outputs/synthetic_personas_1000_48x24/report.json` | Search settings, coverage, checks, warnings, and seed comparisons. |
| `outputs/synthetic_personas_1000_48x24/analysis.json` | Counts, medians, and added-gene use by persona. |
| `outputs/persona_figures_48x24/` | Three aggregate figures, each in PNG and SVG. |
| `outputs/persona_evolution_replay_48x24/index.html` | Gallery for 1,000 generation/Pareto plots and 1,000 full-pipeline plots. |

Reproduce the run with the commands in [README.md](../README.md#new-1000-case-persona-experiment).

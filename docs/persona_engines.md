# One-year persona engines and 1,000-case experiment

The combined NSGA-II now accepts four case types in three engines: student,
employee, and business owner (sole proprietor or Ontario CCPC). The original
`general` path and its saved 100-case dataset remain available. Persona paths
currently use **2025 Ontario** rules. All amounts and return rates in the
synthetic experiment are invented; they are test inputs, not client advice.

## Decisions and tax flow

| Engine | Required verified inputs | Added active gene | Tax calculation |
|---|---|---|---|
| Student | Current-year eligible tuition; one or two eligible recipients' incomes; verified student-loan interest already paid | Federal tuition transfer requested ($0–$5,000); recipient choice when a second recipient exists; student-loan interest credit claimed | The student first uses tuition needed to reduce their own federal tax after the modeled interest credit. The remaining current-year tuition can be transferred, up to $5,000. The objective includes **student plus all supplied eligible recipients** current-year tax. No 2025 Ontario tuition credit is assumed. |
| Employee | Eligible unclaimed donation receipts, already paid and still claimable; verified workplace group RRSP contribution/match terms | Donation receipt amount claimed; workplace contribution | The donation credits reduce tax. Employee workplace cash and employer match fund the RRSP; both use verified RRSP room. The employer match is included as taxable employment benefit and deductible group RRSP contribution. |
| Business owner: sole proprietor | Business profit already included in `ordinary_income`; verified current-year maximum CCA claim | CCA amount claimed | The claimed CCA reduces ordinary business income before personal tax. The supplied maximum must come from an asset-class/UCC calculation outside this optimizer. |
| Business owner: Ontario CCPC | Eligible active business profit of at most $500,000; owner's outside personal income | Owner salary paid from the corporation | Salary reduces corporate taxable profit and increases owner ordinary income. Remaining eligible profit is taxed at the **2025** assumed 9% federal plus 3.2% Ontario small-business rates. The tax objective combines owner and corporation tax. Dividends are not yet available. |

In a student action, `tuition_recipient_choice: 0` selects
`tuition_recipient_income`; `1` selects
`tuition_alternate_recipient_income`. The second choice is present only when an
alternate eligible recipient's income is supplied. The case owner must verify
that either person is legally eligible to receive the transfer. The loan
interest gene uses `student_loan_interest_available` in the same dollar `step`
as the contribution genes. In an employee action,
`workplace_contribution` uses `workplace_contribution_limit`,
`workplace_match_rate`, and `workplace_match_limit`; `rrsp_room` must cover both
employee and employer contributions.

Each persona gene is searched jointly with the shared RRSP, FHSA, TFSA,
non-registered contribution, prior-loss, and sale-fraction genes. The optional
RESP contribution gene appears when there is spendable room. The chromosome
therefore has **up to 9 active genes** in student cases with two recipients
and eligible paid loan interest, or **up to 8** in employee cases with a
workplace match. An enabled RESP adds one more. Zero-cap genes remain fixed
coordinates.
`optimizer/combined.py:evolve_combined` creates caps, repairs candidates,
runs non-dominated sorting, crowding, tournament selection, crossover and
mutation. `evaluate_combined_plan` simulates investments and calls
`optimizer/persona_tax.py:persona_tax` for the persona tax calculation.
The three persona engines use the **same NSGA-II search algorithm** with
different gene bounds and tax evaluators. They are not three different
evolutionary algorithms.

The objectives remain lowest current-year combined tax and highest projected
one-year gain. For a CCPC, the balance sheet includes after-tax corporate
profit retained in the company. `projected_gain` measures the **incremental
change from the zero-action case**, including the tax difference and assumed
investment returns. Salary moved from company to owner is a transfer, not new
wealth. `estimated_liquid_cash` includes owner salary and the change in
**personal** tax for the CCPC case; corporate tax savings stay inside the
company. The optimizer cannot use that year-end salary to fund start-of-year
investments. For students, tax savings and projected gain are household totals:
they assume the recipient's credit benefits the same planning household.
Synthetic student-loan interest represents eligible interest already paid,
such as a qualifying provincial loan or older accrued balance. Canada Student
Loans do not accrue new interest under current federal rules.

The 2025 rates and limits above are based on CRA's
[tuition transfer guidance](https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/about-your-tax-return/tax-return/completing-a-tax-return/deductions-credits-expenses/line-32300-your-tuition-education-textbook-amounts/transferring-carrying-forward-amounts.html),
[Ontario tuition information](https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/archived-general-income-tax-benefit-package-2017/ontario/5006-pc/information-residents-ontario.html),
[donation credit rates and limits](https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/about-your-tax-return/tax-return/completing-a-tax-return/deductions-credits-expenses/line-34900-donations-gifts/how-much-claim.html),
[CCA guidance](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/sole-proprietorships-partnerships/report-business-income-expenses/claiming-capital-cost-allowance.html),
[student-loan interest guidance](https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/about-your-tax-return/tax-return/completing-a-tax-return/deductions-credits-expenses/line-31900-interest-paid-on-your-student-loans.html),
[CRA group RRSP employer-benefit guidance](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/t4130/employers-guide-taxable-benefits-allowances.html),
[federal corporation rates](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/corporations/corporation-tax-rates.html), and
[Ontario's small-business deduction](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/corporations/provincial-territorial-corporation-tax/ontario-provincial-corporation-tax/ontario-small-business-deduction.html).

## Reproduce the experiment

Replay the [versioned inputs](../experiments/synthetic_personas_1000/cases.json)
with `--cases-file` using the [README commands](../README.md#new-1000-case-persona-experiment).
The input JSON contains 250 cases for each persona and preserves case order.
To generate the inputs again, replace `--cases-file` and its path with
`--persona-batch --count 1000` and keep the same seed. The generator varies
income, cash, capital gains, investment room, assumed returns, and
persona-specific amounts.

The validator runs seeded and unseeded combined searches for every case at
population **48** and **24** generations. The ETF/GIC allocation stage uses a
population of 8 and 4 generations for funded registered accounts. The run
folder under `outputs/` contains a copy of `cases.json`, per-case plans and
allocations in `results.json`, and search settings and validation counts in
`report.json`. The analysis script adds `analysis.json` with counts and medians
by persona.

### View the plots

The summary script writes three figures in PNG and SVG. The evolution script
writes a generation/Pareto plot and a full-pipeline plot for every case.
The generation colors show the selected populations, and the black curve
shows the final non-dominated set across all evaluated plans. The script
reruns each seeded case and checks its endpoints against `results.json`
before plotting.

The README commands build a single gallery at
`outputs/persona_evolution_replay_48x24/index.html`. The separately prepared
local gallery at `outputs/persona_evolution_48x24/index.html` groups the same
cases under `students/`, `employees/`, `sole_proprietors/`, and
`corporation_owners/`. Each group has 250 case pairs and its own summary
figures.

To render only the first student, append `--case-id case_0001` to the
evolution command. It writes `case_0001.png` for the contribution search and
`case_0001_full_pipeline.png` for the selected contributions and ETF/GIC options.

## Interpretation and limits

The validator checks accounting identities, cash/room constraints, tax-event
flow, and objective extrema among evaluated plans. It cannot prove a global
optimum or independently validate a tax return. The model excludes many
material rules, including benefits and means-tested credits, payroll CPP/EI,
business expense substantiation, CCA recapture and future UCC value, capital
dividends, non-eligible dividend gross-up and credits, corporate passive
income, small-business-limit reductions, other shareholder distributions,
and future registered-account withdrawal tax. The CCPC rate requires the
supplied profit to qualify for both small-business deductions. The student
model excludes other student/recipient credits and tuition carryforwards.
Donation receipts must be valid and remain within the income-based claim
limit; the synthetic cases are constructed below that limit.

These are the first **meaningful persona genes**, not 25–50 fabricated
coordinates. More genes require explicit verified inputs and corresponding
tax or investment models. Results are research demonstrations and need
professional review before any real-world decision.

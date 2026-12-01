# Requested gene inventory and current status

The optimizer uses one-year 2025 Ontario scenarios for persona cases. A gene
is active only when its required input is supplied and the candidate changes
tax, projected gain, or a hard constraint. A fixed fact, a legal eligibility
flag, and a tax claim without a modeled effect are not counted as genes. All
persona paths use the same NSGA-II procedure.

The six shared genes are RRSP, FHSA, TFSA, and non-registered contributions,
prior-year capital-loss use, and the non-registered sale fraction. An RESP
contribution is an optional seventh shared gene.

## Student

| Requested decision | Status | Model or missing requirement |
|---|---|---|
| Current-year tuition transfer | Active | Federal transfer after the student's required own claim. |
| Eligible tuition recipient | Active when two incomes supplied | Chooses which eligible recipient receives the federal transfer; both recipients' baseline tax stays in the objective. Eligibility itself must be verified. |
| Student-loan interest credit claimed | Active when verified paid interest supplied | Claims all or part of interest paid on an eligible loan; unclaimed amount is not given future-year value. |
| Student-loan repayment | Not implemented | Needs loan balance, rate, repayment schedule, and debt-adjusted end value; federal student loans have been interest-free since 2023. |
| Part-time work hours | Not implemented | Needs genuine employer-approved hour/pay scenarios and effects on benefits. |
| Co-op or internship participation | Not implemented | Needs real alternatives with known income, fees, travel costs and eligibility. |
| RESP educational-assistance withdrawal | Not implemented | Needs beneficiary eligibility, contribution/EAP balance split, and withdrawal tax model. |
| First-home saving amount and timing | Partly active | FHSA contribution is active. Intra-year or future timing needs a multiyear model. |

## Salaried employee

| Requested decision | Status | Model or missing requirement |
|---|---|---|
| Workplace savings-plan contribution | Active for group RRSP match | Verified employee contribution cap, match rate and match cap; both contribution and employer match use RRSP room. Other plan types need separate rules. |
| Employer share-purchase contribution | Not implemented | Needs actual offer, discount/taxable-benefit rules, security price, sale and concentration model. |
| Spousal RRSP contribution | Not implemented | Shares contributor's RRSP room; needs spouse information and future withdrawal attribution to distinguish it from own RRSP. |
| Bonus payment timing | Not implemented | Requires a genuine employer option and a second tax year. |
| Stock-option exercise quantity | Not implemented | Needs option grant terms, FMV, exercise price, eligibility and security sale model. |
| Stock-option exercise timing | Not implemented | Requires future prices and tax years. |
| HBP repayment above minimum | Not implemented | Needs verified HBP balance and schedule; extra repayment has no deduction and needs future balance value. |
| LLP repayment above minimum | Not implemented | Needs verified LLP balance and schedule. |
| Charitable donation amount and timing | Partly active | Claim of already-paid eligible receipts is active; paying new donations and timing them needs an explicit spending and future-credit model. |
| Portfolio sale by holding | Partly active | One aggregate sale fraction is active. Holding-level genes need actual holdings, ACBs and transaction rules. |

## Business owner

| Requested decision | Status | Model or missing requirement |
|---|---|---|
| Owner salary | Active for Ontario CCPC | Moves salary from eligible corporate active profit to owner income. Payroll CPP/EI is not modeled. |
| Owner dividend | Not implemented | Needs non-eligible dividend gross-up, federal/Ontario credits, corporate tax pools and available distribution balance. |
| Earnings retained in corporation | Derived, not independent | Eligible profit minus salary remains in the corporation after modeled corporate tax; an independent retention gene would duplicate the balance equation. |
| Owner bonus amount and timing | Not implemented | Needs accrual/payment rules and additional tax year; same-year paid bonus otherwise duplicates salary. |
| Corporate versus personal investment allocation | Not implemented | Needs corporate passive-income tax and refundable-tax integration. |
| Corporate debt repayment | Not implemented | Needs corporate debt balance, interest and balance-sheet model. |
| Business capital purchase amount and timing | Not implemented | Needs actual asset classes, cash cost, UCC additions and future asset value. |
| CCA by asset class | Partly active | A verified aggregate maximum CCA claim is active for sole proprietors; asset-class-specific UCC schedules are not. |
| Business cash reserve | Partly active | Shared personal minimum cash reserve exists; a separate business reserve needs a business cash-flow model. |
| Business debt repayment | Not implemented | Needs debt balance, rate and business cash flows. |
| Discretionary operating investment/spending | Not implemented | Needs a real business purpose and expected operating return; tax relief alone does not justify spending. |
| Owner retirement contribution | Partly active | Personal RRSP contribution exists; an employer pension or other owner plan needs payroll and plan rules. |

The 48/24 synthetic experiment tests the **active** genes with supplied
scenario inputs. It does not silently treat the remaining rows as zero-valued
or optimized decisions. Adding them requires the specified data and evaluator
work, especially for future-year timing and corporate integration.

CRA sources: [tuition transfer](https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/about-your-tax-return/tax-return/completing-a-tax-return/deductions-credits-expenses/line-32300-your-tuition-education-textbook-amounts/transferring-carrying-forward-amounts.html),
[student-loan interest](https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/about-your-tax-return/tax-return/completing-a-tax-return/deductions-credits-expenses/line-31900-interest-paid-on-your-student-loans.html),
[federal student-loan interest](https://www.canada.ca/en/services/benefits/education/student-aid/grants-loans/repay/update-payment.html),
and [CCA](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/sole-proprietorships-partnerships/report-business-income-expenses/claiming-capital-cost-allowance.html).

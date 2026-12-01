# One-Year Tax Engine Scope

## Purpose

The tax engine estimates an individual's Canadian federal and provincial personal income tax for one tax year. It is called directly by the optimizer's coordinator after a candidate investment plan has been simulated. Results should be explainable through a breakdown of income, deductions, credits, and tax.

## Initial milestone

For each supported tax year and province, calculate estimated federal and provincial income tax from explicit annual income events, after an RRSP deduction and the Basic Personal Amount (BPA) credit. Keep tax rules and input assumptions explicit, and validate results against hand-checkable cases and authoritative tax references.

## Initial supported scope

- One individual and one calendar tax year per calculation.
- Federal tax plus one supported province (currently Ontario or Quebec, subject to available data).
- Ordinary income, interest income, RRSP withdrawals, and taxable capital gains from current-year realized gains and losses.
- Capital gains inclusion rate loaded from year-specific federal data. The prototype currently sets it to 50% for 2022–2026.
- An RRSP deduction, limited to the income available in the calculation. The tax engine does not verify contribution room; the combined optimizer checks the supplied room.
- An elected FHSA deduction and an already adjusted prior-year net capital loss deduction, limited to current-year taxable capital gains. Eligibility, contribution/deduction room, and historical loss conversion are validated by the caller, not inferred by the tax engine.
- Federal and provincial progressive brackets and BPA credits, using year-specific data files.
- A transparent result containing taxable income, tax before credits, BPA credits, and tax after credits, by jurisdiction and combined.

## Explicit exclusions for the first milestone

- Payroll deductions and contributions such as CPP/QPP and EI.
- Dividend gross-up and credits, foreign income, capital-loss carrybacks and conversion of historical loss balances, superficial-loss rules, and other complex investment-tax cases.
- Other deductions, credits, benefits, and special tax situations not listed as supported below.
- Household or spousal calculations, corporate taxation, and tax-return filing.
- Investment growth, account balances, and multi-year projections.

These exclusions describe the initial milestone, not permanent limits on the project. Any tax items not implemented should be documented so users do not mistake the estimate for a complete tax return.

### Ontario items now included

For Ontario, the current calculator also applies the provincial surtax, the basic Ontario tax reduction (basic personal amount only), and the Ontario Health Premium using year-specific data. It does not include additional dependant amounts for the tax reduction. Ontario calculations remain incomplete for other credits, deductions, benefits, and special situations.

## Investment and optimizer integration

The investment engine models a starting portfolio and a set of actions over one year, then reports ending balances and tax-relevant events. Account-level records remain distinct so tax treatment can depend on account type. The engines remain independent: `optimizer.planning.evaluate_plan` coordinates the original account-allocation experiment, while `optimizer.combined.evaluate_combined_plan` coordinates the current investment-and-tax search. Both construct `TaxableEvents`, call `calculate_tax_from_events`, and score the result.

Supported event fields currently include:

- ordinary income and interest income;
- realized capital gains and losses (current-year netting only);
- RRSP and FHSA deductions (the combined optimizer checks supplied room and FHSA eligibility);
- an already adjusted prior-year net capital loss deduction, capped at remaining taxable gains;
- RRSP withdrawals as ordinary income;
- contributions and withdrawals by account;
- ending balances by account.

The event entry point returns event amounts, net realized gain/loss, inclusion rate, taxable capital gains, unused net capital loss, income before deductions, taxable income, and a federal/provincial tax breakdown. The optimizer should consume documented outputs, not infer tax consequences from portfolio balances. The legacy `calculate_tax(annual_income, ...)` function remains available for ordinary-income-only callers.

See [the investment and optimizer interface](investment_engine_interface.md) for the candidate-plan representation, annual event fields, objectives, and current limitations.

## Assumptions and data policy

- Tax parameters are specific to a jurisdiction and year and are stored separately from calculation logic.
- Each parameter set should record its source and verification status. Unverified or incomplete values must be clearly identified and should not be presented as authoritative results.
- Initial evaluation should use synthetic investor profiles and published tax rules; personal income records are not required for this milestone.
- Monetary rounding and the treatment of invalid or unsupported inputs should be consistent and documented.

## Completion criteria

1. The supported years, provinces, inputs, outputs, and exclusions are documented.
2. Valid inputs produce a traceable federal, provincial, and combined breakdown.
3. Invalid inputs and unavailable jurisdiction-year data produce clear errors.
4. Hand-calculated examples and tests cover bracket boundaries, RRSP deductions, BPA credits, and zero or low taxable income.
5. The source and verification status of each supported data set are recorded.

## Current implementation snapshot

The event API supports ordinary income, interest, RRSP withdrawals, current-year realized capital gains and losses, RRSP/FHSA deductions, and a caller-adjusted prior-year net capital loss deduction. Federal and Ontario/Quebec brackets and BPA credits come from year-specific JSON; Ontario calculations also include surtax, basic tax reduction, and Health Premium. The combined optimizer passes non-registered investment interest and realized gains/losses into this API and checks supplied contribution-room limits before calling it. It does not generate withdrawals. This is not a complete tax return or evidence that every year-specific rule has been independently validated. Historical loss conversion, carrybacks, dividend rules, and payroll contributions are not part of the income-tax result.

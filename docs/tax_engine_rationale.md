# Why This Project Has Its Own Tax Engine

## Purpose

This document explains why the project currently uses a small, project-specific tax engine instead of calling an existing package such as [Canatax](https://github.com/firstflush/canatax). The choice is about fitting the research model and keeping its assumptions visible; it is not a claim that a custom calculator is automatically more accurate than an established library.

## What Canatax provides

Canatax is an open-source Canadian tax estimator. Its documented interface calculates an estimate from annual income and a province, and its documented features include federal and provincial or territorial income tax, CPP/QPP, and EI. The README describes 2025 tax rates and notes that the estimate omits deductions and credits beyond the Basic Personal Amount, including RRSP deductions. See the [Canatax README](https://github.com/firstflush/canatax) and [package page](https://pypi.org/project/canatax/).

That is useful functionality for a general take-home-pay estimate. It does not directly represent all the separate investment events and tax actions that this project's optimizer evaluates.

## Why the optimizer needs a project-specific interface

The combined optimizer compares one-year plans that can change contributions and investment events. It passes structured `TaxableEvents` to `tax_engine/tax_calculator.py`, including:

- ordinary and interest income;
- RRSP withdrawals;
- realized capital gains and losses;
- RRSP and FHSA deductions;
- an already tax-adjusted prior-year net capital loss deduction.

The calculator returns an itemized result that the optimizer uses to compare estimated tax and projected portfolio value. This event-level interface keeps each modeled decision explicit and makes it possible to inspect how the tax result was produced. A single annual-income argument cannot express these actions by itself.

The project also stores tax parameters by year and jurisdiction in data files. This lets the prototype select the tax-year data required by a scenario and document its supported scope. Canatax's published README describes 2025 rates, so its documented scope would need to be checked for later tax years before relying on it for those scenarios.

## Tradeoffs and limits

Maintaining our own engine gives the research prototype control over its event interface, supported scenarios, and visible calculation steps. It also means the team is responsible for maintaining tax data, validating formulas, documenting exclusions, and correcting errors. Custom code is not evidence of tax-law accuracy.

The current engine is intentionally incomplete. It supports selected federal and Ontario/Quebec income-tax calculations, with the combined optimizer currently using Ontario. It is not a complete tax return, does not model every credit or deduction, and does not include payroll contributions such as CPP/QPP and EI in its tax result. Review [the tax engine scope](tax_engine_scope.md) for its current supported rules and exclusions.

## How to use an existing package in this project

Canatax can still be useful as a reference implementation for overlapping cases, such as ordinary-income estimates in a supported year and province. Before using it as a validation oracle, compare its inputs, tax year, included credits, payroll items, rounding, and outputs with the project's calculation. A disagreement should trigger investigation; it does not by itself establish which result is correct.

If the project later needs broader tax-return coverage, the team can reassess whether to wrap or adopt an external library. That choice should be based on verified coverage of the optimizer's event inputs and tax years, and whether the library can expose the breakdown needed for analysis. Until then, retaining the small event-based interface avoids forcing investment decisions into a simpler income-only input.

## References

- [Canatax GitHub repository and README](https://github.com/firstflush/canatax)
- [Canatax on PyPI](https://pypi.org/project/canatax/)
- [Project tax engine scope](tax_engine_scope.md)
- [Project combined optimizer walkthrough](combined_optimizer_walkthrough.md)

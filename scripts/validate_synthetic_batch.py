"""Run reproducible synthetic cases through the combined one-year optimizer.

The checks test internal constraints and arithmetic, not tax-law accuracy or
whether an evolutionary search has found the global optimum.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import asdict, replace
from math import isfinite
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from optimizer import (  # noqa: E402
    CombinedCase,
    PersonaInputs,
    TaxActionCase,
    evaluate_combined_plan,
    evolve_combined,
    optimize_combined_account_portfolios,
)
from investment_engine import (  # noqa: E402
    InstrumentType,
    eligible_instruments,
    load_instrument_universe,
    simulate_instrument_portfolio,
)


def generate_cases(count: int, seed: int) -> list[dict]:
    """Make deterministic, synthetic Ontario scenarios with five case types."""
    rng = random.Random(seed)
    cases = []
    for index in range(count):
        kind = ("ordinary", "low_income", "high_income", "no_gains", "limited_room")[index % 5]
        if kind == "ordinary":
            income, cash, gains = rng.randrange(50, 161) * 1000, rng.randrange(10, 81) * 500, rng.randrange(0, 41) * 500
        elif kind == "low_income":
            income, cash, gains = rng.randrange(0, 41) * 1000, rng.randrange(0, 31) * 500, rng.randrange(0, 11) * 500
        elif kind == "high_income":
            income, cash, gains = rng.randrange(160, 301) * 1000, rng.randrange(20, 101) * 500, rng.randrange(0, 81) * 500
        elif kind == "no_gains":
            income, cash, gains = rng.randrange(30, 181) * 1000, rng.randrange(5, 81) * 500, 0
        else:
            income, cash, gains = rng.randrange(40, 181) * 1000, rng.randrange(10, 81) * 500, rng.randrange(0, 51) * 500
        limited = kind == "limited_room"
        eligible = bool(rng.randrange(2))
        tax = {
            "year": (2023, 2024, 2025, 2026)[index % 4],
            "province": "ON",
            "ordinary_income": income,
            "interest_income": rng.randrange(0, 21) * 250,
            "realized_capital_gains": gains,
            "rrsp_room": rng.randrange(0, 7 if limited else 61) * 500,
            "fhsa_room": rng.randrange(0, 5 if limited else 17) * 500,
            "prior_loss_balance": rng.randrange(0, 17) * 500,
            "available_cash": cash,
            "fhsa_eligible": eligible,
            "step": 500,
            "rrsp_return": rng.randrange(-10, 16) / 100,
            "fhsa_return": rng.randrange(-10, 16) / 100,
        }
        investment = {
            "tfsa_room": rng.randrange(0, 7 if limited else 61) * 500,
            "tfsa_return": rng.randrange(-10, 16) / 100,
            "non_registered_limit": rng.randrange(0, 21 if limited else 101) * 500,
            "non_registered_price_return": rng.randrange(-15, 21) / 100,
            "non_registered_interest_rate": rng.randrange(0, 5) / 100,
            "non_registered_sale_fraction": rng.choice((0, 0.25, 0.5, 1)),
        }
        instrument_rng = random.Random(seed + 1_000_000 + index)
        common_symbols = (
            "GIC-1Y-ILLUSTRATIVE", "VSB", "XBB", "QQQ", "VFV", "TEC",
            "XEQT", "AAPL", "MSFT", "NVDA", "AMZN"
        )
        cases.append({
            "id": f"case_{index + 1:03d}",
            "type": kind,
            "tax": tax,
            "investment": investment,
            "instrument_scenario": {
                "risk_score": index % 5 + 1,
                "investment_amount": 10_000,
                "common_return_scenarios": {
                    symbol: (0.03 if symbol == "GIC-1Y-ILLUSTRATIVE"
                             else instrument_rng.randrange(-25, 36) / 100)
                    for symbol in common_symbols
                },
            },
            "account_risk_scores": {
                "RRSP": index % 5 + 1,
                "FHSA": (index + 2) % 5 + 1,
                "TFSA": (index + 4) % 5 + 1,
            },
        })
    return cases


def generate_persona_cases(count: int, seed: int) -> list[dict]:
    """Generate 2025 Ontario cases for three engines and two business forms."""
    rng = random.Random(seed + 17)
    cases = generate_cases(count, seed)
    kinds = ("student", "employee", "business_sole", "business_ccpc")
    for index, case in enumerate(cases):
        kind = kinds[index % len(kinds)]
        tax, investment = case["tax"], case["investment"]
        case["type"] = kind
        case["id"] = f"case_{index + 1:04d}"
        tax["year"] = 2025
        if kind == "student":
            tax["ordinary_income"] = rng.randrange(0, 46) * 1000
            tax["rrsp_room"] = rng.randrange(0, 13) * 500
            investment["persona"] = {
                "kind": kind,
                "tuition_current_year": rng.randrange(4, 31) * 500,
                "tuition_recipient_income": rng.randrange(35, 171) * 1000,
                "tuition_alternate_recipient_income": (
                    rng.randrange(35, 171) * 1000 if index % 8 == 0 else 0),
                "student_loan_interest_available": rng.randrange(0, 7) * 500,
            }
        elif kind == "employee":
            tax["ordinary_income"] = rng.randrange(45, 181) * 1000
            investment["persona"] = {
                "kind": kind,
                "donation_receipts_available": rng.randrange(0, 17) * 500,
                "workplace_contribution_limit": rng.randrange(0, 17) * 500,
                "workplace_match_rate": rng.choice((0.25, 0.5, 1.0)),
                "workplace_match_limit": rng.randrange(1, 9) * 500,
            }
        elif kind == "business_sole":
            profit = rng.randrange(20, 161) * 1000
            tax["ordinary_income"] = profit + rng.randrange(0, 61) * 1000
            investment["persona"] = {
                "kind": kind,
                "business_profit": profit,
                "cca_claim_limit": min(profit, rng.randrange(0, 31) * 500),
            }
        else:
            tax["ordinary_income"] = rng.randrange(0, 81) * 1000
            investment["persona"] = {
                "kind": kind,
                "corporate_profit": rng.randrange(20, 181) * 1000,
            }
    return cases


def close(actual: float, expected: float, tolerance: float = 0.03) -> bool:
    return abs(actual - expected) <= tolerance


def check_run(case: CombinedCase, result, label: str) -> list[str]:
    issues = []
    tax_case = case.tax
    baseline = result.baseline_tax["combined_tax_payable"]
    if not result.evaluations:
        return [f"{label}: no evaluated plans"]
    if not result.pareto:
        issues.append(f"{label}: empty Pareto set")
    actions = {item.action for item in result.evaluations}
    if len(actions) != len(result.evaluations):
        issues.append(f"{label}: repeated actions in evaluations")
    zero = next((item for item in result.evaluations if not any(
        value for name, value in asdict(item.action).items()
        if name != "non_registered_sale_fraction"
    )), None)
    if zero is None or not close(zero.tax["combined_tax_payable"], baseline, 0.001):
        issues.append(f"{label}: zero-action tax differs from baseline")
    if result.best_tax not in result.evaluations or result.best_value not in result.evaluations:
        issues.append(f"{label}: reported best plan is absent from evaluated plans")
    if not close(result.best_tax.tax["combined_tax_payable"], min(item.tax["combined_tax_payable"] for item in result.evaluations), 0.001):
        issues.append(f"{label}: best tax is not the evaluated minimum")
    if not close(result.best_value.projected_year_end_value_before_withdrawal_tax, max(item.projected_year_end_value_before_withdrawal_tax for item in result.evaluations), 0.001):
        issues.append(f"{label}: best value is not the evaluated maximum")
    for item in result.evaluations:
        action = item.action
        parts = (action.rrsp_contribution, action.fhsa_contribution, action.tfsa_contribution,
                 action.non_registered_contribution, action.resp_contribution,
                 action.prior_losses_used, action.workplace_contribution)
        if not all(isfinite(value) and value >= 0 and close(value / tax_case.step, round(value / tax_case.step), 1e-8) for value in parts):
            issues.append(f"{label}: invalid action increments: {action}")
        contribution = sum(parts[:5]) + action.workplace_contribution
        if (contribution > tax_case.available_cash - case.minimum_cash_reserve + 0.001
                or item.cash_remaining + 0.001 < case.minimum_cash_reserve
                or not close(item.cash_remaining, tax_case.available_cash - contribution)):
            issues.append(f"{label}: cash budget mismatch: {action}")
        if (action.rrsp_contribution > tax_case.rrsp_room or action.fhsa_contribution > tax_case.fhsa_room
                or action.tfsa_contribution > case.tfsa_room or action.non_registered_contribution > case.non_registered_limit
                or action.resp_contribution > case.resp_room
                or (action.fhsa_contribution > 0 and not tax_case.fhsa_eligible)):
            issues.append(f"{label}: contribution room/eligibility violated: {action}")
        cca = action.persona_decision if case.persona.kind == "business_sole" else 0
        if (action.rrsp_contribution + action.fhsa_contribution + action.workplace_contribution
                > tax_case.ordinary_income + tax_case.interest_income - cca + 0.001):
            issues.append(f"{label}: deduction exceeds modeled non-capital income: {action}")
        events, tax = item.investment_events, item.tax
        grant = round(min(0.20 * action.resp_contribution, case.resp_basic_grant_room), 2)
        resp_balance = (action.resp_contribution + grant) * (1 + case.resp_return)
        if (not close(events["resp_basic_grant"], grant)
                or not close(events["resp_ending_balance"], resp_balance)
                or not close(events["account_closing_values"].get("RESP", 0.0), resp_balance)):
            issues.append(f"{label}: RESP grant or balance mismatch: {action}")
        fraction = action.non_registered_sale_fraction
        if fraction is None:
            fraction = case.non_registered_sale_fraction
        nonreg = action.non_registered_contribution
        realized = nonreg * case.non_registered_price_return * fraction
        ending_cash = nonreg * ((1 + case.non_registered_price_return) * fraction
                                + case.non_registered_interest_rate)
        if (not 0 <= fraction <= 1
                or not close(events["non_registered_sale_fraction"], fraction)
                or not close(events["non_registered_realized_gains"], max(0, realized))
                or not close(events["non_registered_realized_losses"], max(0, -realized))
                or not close(events["non_registered_ending_cash"], ending_cash)):
            issues.append(f"{label}: non-registered sale mismatch: {action}")
        gain_cap = max(0, tax_case.realized_capital_gains + events["non_registered_realized_gains"]
                       - events["non_registered_realized_losses"]) * tax["capital_gains_inclusion_rate"]
        if action.prior_losses_used > tax_case.prior_loss_balance + 0.001 or action.prior_losses_used > gain_cap + 0.011:
            issues.append(f"{label}: prior loss limit violated: {action}")
        employer_match = events.get("workplace_employer_match", 0)
        rrsp_total = action.rrsp_contribution + action.workplace_contribution + employer_match
        if not close(tax["rrsp_deduction"], rrsp_total) or not close(tax["fhsa_deduction"], action.fhsa_contribution):
            issues.append(f"{label}: deduction did not reach tax engine: {action}")
        owner_salary = action.persona_decision if case.persona.kind == "business_ccpc" else 0
        if not close(tax["ordinary_income"], tax_case.ordinary_income + employer_match - cca + owner_salary):
            issues.append(f"{label}: workplace benefit or CCA did not reach tax engine: {action}")
        if not close(tax["prior_year_net_capital_loss_deduction"], action.prior_losses_used):
            issues.append(f"{label}: loss deduction did not reach tax engine: {action}")
        if not close(tax["interest_income"], tax_case.interest_income + events["non_registered_interest"]):
            issues.append(f"{label}: interest did not reach tax engine: {action}")
        if not close(tax["realized_capital_gains"], tax_case.realized_capital_gains + events["non_registered_realized_gains"]):
            issues.append(f"{label}: gain did not reach tax engine: {action}")
        if not close(tax["realized_capital_losses"], events["non_registered_realized_losses"]):
            issues.append(f"{label}: realized loss did not reach tax engine: {action}")
        for account, amount, rate in (("RRSP", rrsp_total, tax_case.rrsp_return),
                                      ("FHSA", action.fhsa_contribution, tax_case.fhsa_return),
                                      ("TFSA", action.tfsa_contribution, case.tfsa_return)):
            if not close(events["account_closing_values"][account], amount * (1 + rate)):
                issues.append(f"{label}: {account} closing balance mismatch: {action}")
        if not close(events["non_registered_ending_value"], action.non_registered_contribution *
                     (1 + case.non_registered_price_return + case.non_registered_interest_rate)):
            issues.append(f"{label}: non-registered ending value mismatch: {action}")
        if not close(item.tax_savings, baseline - tax["combined_tax_payable"]):
            issues.append(f"{label}: tax savings mismatch: {action}")
        personal_savings = (result.baseline_tax["owner_personal_tax_payable"]
                            - tax["owner_personal_tax_payable"]
                            if case.persona.kind == "business_ccpc" else item.tax_savings)
        if not close(item.estimated_liquid_cash, item.cash_remaining + events["non_registered_ending_cash"] + personal_savings + owner_salary):
            issues.append(f"{label}: liquidity arithmetic mismatch: {action}")
        corporate_base = (case.persona.corporate_profit - result.baseline_tax["corporation_tax_payable"]
                          if case.persona.kind == "business_ccpc" else 0)
        expected_value = item.cash_remaining + sum(events["account_closing_values"].values()) + events["non_registered_ending_value"] + item.tax_savings + corporate_base
        if not close(item.projected_year_end_value_before_withdrawal_tax, expected_value):
            issues.append(f"{label}: projected value arithmetic mismatch: {action}")
        if not close(item.projected_gain_before_withdrawal_tax, expected_value - tax_case.available_cash - corporate_base):
            issues.append(f"{label}: projected gain arithmetic mismatch: {action}")
        if not close(item.projected_gain_excluding_resp, expected_value - tax_case.available_cash - corporate_base - resp_balance):
            issues.append(f"{label}: projected gain excluding RESP mismatch: {action}")
        if not isfinite(tax["combined_tax_payable"]) or tax["combined_tax_payable"] < 0:
            issues.append(f"{label}: invalid payable tax: {action}")
    return issues


def short_plan(item) -> dict:
    return {
        "action": asdict(item.action),
        "tax": item.tax["combined_tax_payable"],
        "tax_savings": item.tax_savings,
        "projected_value": item.projected_year_end_value_before_withdrawal_tax,
        "projected_gain": item.projected_gain_before_withdrawal_tax,
        "estimated_liquid_cash": item.estimated_liquid_cash,
        "non_registered_sale_fraction": item.investment_events["non_registered_sale_fraction"],
        "resp_basic_grant": item.investment_events["resp_basic_grant"],
        "resp_ending_balance": item.investment_events["resp_ending_balance"],
        "workplace_employer_match": item.investment_events.get("workplace_employer_match", 0.0),
        "projected_gain_excluding_resp": item.projected_gain_excluding_resp,
    }


def check_instrument_scenario(data: dict, universe) -> tuple[dict, list[str]]:
    """Exercise risk filtering and ETF/stock projection for one synthetic case."""
    scenario = data["instrument_scenario"]
    risk_score = scenario["risk_score"]
    amount = scenario["investment_amount"]
    eligible = eligible_instruments(list(universe), risk_score)
    issues = []
    if not eligible:
        return {}, ["instrument scenario has no eligible securities"]
    allocation = 1.0 / len(eligible)
    allocations = {item.symbol: allocation for item in eligible}
    # Make the final fraction absorb floating-point division remainder.
    allocations[eligible[-1].symbol] = 1.0 - sum(
        allocations[item.symbol] for item in eligible[:-1]
    )
    result = simulate_instrument_portfolio(
        list(universe), allocations, amount, risk_score
    )
    if any(item.risk_score > risk_score for item in result.holdings):
        issues.append("instrument scenario exceeded selected risk score")
    if not close(result.invested_amount, amount):
        issues.append("instrument scenario invested amount mismatch")
    if not close(result.projected_ending_value, result.invested_amount + result.projected_gain):
        issues.append("instrument scenario projected-value arithmetic mismatch")
    if not close(sum(item.allocation for item in result.holdings), 1.0, 1e-9):
        issues.append("instrument scenario allocations do not sum to one")
    return {
        "risk_score": risk_score,
        "investment_amount": amount,
        "eligible_symbols": [item.symbol for item in eligible],
        "allocations": allocations,
        "projected_gain": result.projected_gain,
        "projected_ending_value": result.projected_ending_value,
    }, issues


def check_common_catalog_scenario(data: dict, universe) -> tuple[dict, list[str]]:
    """Validate common-symbol risk filtering with explicitly synthetic returns."""
    scenario = data["instrument_scenario"]
    risk_score = scenario["risk_score"]
    eligible = eligible_instruments(list(universe), risk_score)
    if not eligible:
        return {
            "risk_score": risk_score,
            "eligible_symbols": [],
            "projection": None,
            "empty_eligible_set_is_valid": True,
        }, []

    allocation = 1.0 / len(eligible)
    allocations = {item.symbol: allocation for item in eligible}
    allocations[eligible[-1].symbol] = 1.0 - sum(
        allocations[item.symbol] for item in eligible[:-1]
    )
    return_scenarios = scenario["common_return_scenarios"]
    result = simulate_instrument_portfolio(
        list(universe), allocations, scenario["investment_amount"], risk_score,
        annual_return_scenarios=return_scenarios,
    )
    issues = []
    if any(item.risk_score > risk_score for item in result.holdings):
        issues.append("common catalog selected an instrument above the risk limit")
    if not close(result.invested_amount, scenario["investment_amount"]):
        issues.append("common catalog invested amount mismatch")
    if not close(result.projected_ending_value,
                 result.invested_amount + result.projected_gain):
        issues.append("common catalog projected-value arithmetic mismatch")
    return {
        "risk_score": risk_score,
        "eligible_symbols": [item.symbol for item in eligible],
        "allocations": allocations,
        "synthetic_return_scenarios": {
            item.symbol: return_scenarios[item.symbol] for item in eligible
        },
        "projection": {
            "invested_amount": result.invested_amount,
            "projected_gain": result.projected_gain,
            "projected_ending_value": result.projected_ending_value,
        },
    }, issues


def check_account_risk_profiles(data: dict, universe) -> tuple[dict, list[str]]:
    """Check account-specific risk ceilings and eligible CAD holdings."""
    amount = data["instrument_scenario"]["investment_amount"]
    return_scenarios = data["instrument_scenario"]["common_return_scenarios"]
    results, issues = {}, []
    for account, risk_score in data["account_risk_scores"].items():
        eligible = [item for item in eligible_instruments(list(universe), risk_score)
                    if item.instrument_type in {InstrumentType.ETF, InstrumentType.GIC}
                    and item.currency == "CAD"]
        if not eligible:
            results[account] = {
                "risk_score": risk_score,
                "eligible_symbols": [],
                "valid_empty_set": True,
            }
            continue
        allocation = 1.0 / len(eligible)
        allocations = {item.symbol: allocation for item in eligible}
        allocations[eligible[-1].symbol] = 1.0 - sum(
            allocations[item.symbol] for item in eligible[:-1]
        )
        projection = simulate_instrument_portfolio(
            list(universe), allocations, amount, risk_score,
            annual_return_scenarios=return_scenarios,
        )
        if any(item.risk_score > risk_score for item in projection.holdings):
            issues.append(f"{account}: holding exceeded its account risk ceiling")
        if not close(projection.invested_amount, amount):
            issues.append(f"{account}: holding allocation amount mismatch")
        results[account] = {
            "risk_score": risk_score,
            "eligible_symbols": [item.symbol for item in eligible],
            "allocation_count": len(projection.holdings),
            "projected_ending_value": projection.projected_ending_value,
        }
    return results, issues


def run_full_account_pipeline(data: dict, case: CombinedCase, combined_result,
                              universe) -> tuple[dict, list[str]]:
    """Run account contribution choice followed by ETF/GIC allocation NSGA-II."""
    output = optimize_combined_account_portfolios(
        case,
        universe,
        price_history_csv=ROOT / "data" / "monthly_total_return_history.csv",
        combined_search_result=combined_result,
        selected_plan="best_projected_gain",
        risk_score=3,
        account_risk_scores=data["account_risk_scores"],
        currency="CAD",
        lookback_months=60,
        simulations=200,
        portfolio_population_size=8,
        portfolio_generations=4,
        seed=int(data["id"].split("_")[-1]) + 91_000,
    )
    issues = []
    account_records = []
    for account in output.account_portfolios:
        portfolio = account.portfolio
        grant = (output.selected_plan.investment_events["resp_basic_grant"]
                 if account.account_type == "RESP" else 0.0)
        amount_invested = account.contribution + grant
        if not close(portfolio.investment_amount, amount_invested, 0.001):
            issues.append(f"{account.account_type}: funded amount not passed to asset search")
        if portfolio.skipped_reason:
            if portfolio.symbols or portfolio.pareto or portfolio.evaluations:
                issues.append(f"{account.account_type}: skipped account unexpectedly has allocation results")
            account_records.append({
                "account_type": account.account_type,
                "contribution": account.contribution,
                "amount_invested": portfolio.investment_amount,
                "risk_score": portfolio.risk_score,
                "status": "no_eligible_assets",
                "reason": portfolio.skipped_reason,
            })
            continue
        eligible = {
            item.symbol.upper() for item in eligible_instruments(
                list(universe), portfolio.risk_score
            ) if item.instrument_type in {InstrumentType.ETF, InstrumentType.GIC}
            and item.currency == "CAD"
        }
        if not portfolio.pareto:
            issues.append(f"{account.account_type}: asset allocation NSGA-II returned no Pareto plans")
        if any(symbol.upper() not in eligible for symbol in portfolio.symbols):
            issues.append(f"{account.account_type}: risk or currency filter violated")
        for option in portfolio.pareto:
            if not close(sum(weight for _, weight in option.weights), 1.0, 1e-9):
                issues.append(f"{account.account_type}: portfolio weights do not sum to one")
            if not close(sum(amount for _, amount in option.dollars), amount_invested, 0.02):
                issues.append(f"{account.account_type}: portfolio dollars do not match funded amount")
            if option.p5_ending_balance > option.median_ending_balance + 0.01:
                issues.append(f"{account.account_type}: 5th percentile exceeds median")
            if not 0 <= option.probability_of_loss <= 1:
                issues.append(f"{account.account_type}: invalid loss probability")
        account_records.append({
            "account_type": account.account_type,
            "contribution": account.contribution,
            "amount_invested": portfolio.investment_amount,
            "risk_score": portfolio.risk_score,
            "status": "optimized",
            "eligible_symbols": list(portfolio.symbols),
            "evaluations": portfolio.evaluations,
            "pareto_count": len(portfolio.pareto),
            "pareto_options": [asdict(option) for option in portfolio.pareto],
            "best_median_ending_balance": max(
                (item.median_ending_balance for item in portfolio.pareto), default=None
            ),
            "best_p5_ending_balance": max(
                (item.p5_ending_balance for item in portfolio.pareto), default=None
            ),
            "maximum_probability_of_loss": max(
                (item.probability_of_loss for item in portfolio.pareto), default=None
            ),
        })
    return {
        "selected_contribution_plan": "best_projected_gain",
        "contributions": {
            "RRSP": (output.selected_plan.action.rrsp_contribution
                     + output.selected_plan.action.workplace_contribution
                     + output.selected_plan.investment_events.get("workplace_employer_match", 0)),
            "FHSA": output.selected_plan.action.fhsa_contribution,
            "TFSA": output.selected_plan.action.tfsa_contribution,
            "RESP": output.selected_plan.action.resp_contribution,
        },
        "account_portfolios": account_records,
    }, issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--persona-batch", action="store_true",
                        help="Generate 2025 student, employee, sole-proprietor and CCPC cases")
    parser.add_argument("--cases-file", type=Path, help="Run a saved JSON list of synthetic cases")
    parser.add_argument("--seed", type=int, default=20261020)
    parser.add_argument("--population", type=int,
                        help="Combined population (default: 48 for persona cases, 24 otherwise)")
    parser.add_argument("--generations", type=int,
                        help="Combined generations (default: 24 for persona cases, 12 otherwise)")
    parser.add_argument("--fixed-sale-fraction", action="store_true",
                        help="Use each case's sale fraction for every candidate")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs" / "synthetic_validation")
    args = parser.parse_args()
    cases = (json.loads(args.cases_file.read_text(encoding="utf-8")) if args.cases_file
             else generate_persona_cases(args.count, args.seed) if args.persona_batch
             else generate_cases(args.count, args.seed))
    has_personas = any(c.get("investment", {}).get("persona", {}).get("kind", "general")
                       != "general" for c in cases)
    if args.population is None:
        args.population = 48 if has_personas else 24
    if args.generations is None:
        args.generations = 24 if has_personas else 12
    if not cases:
        parser.error("At least one synthetic case is required")
    universe = load_instrument_universe(ROOT / "data" / "investment_universe_example.json")
    common_universe = load_instrument_universe(ROOT / "data" / "investment_universe_common.json")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "cases.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
    results, problems, warnings, total_evaluations = [], [], [], 0
    started = perf_counter()
    for index, data in enumerate(cases):
        investment = dict(data["investment"])
        investment["persona"] = PersonaInputs(**investment.get("persona", {}))
        case = CombinedCase(TaxActionCase(**data["tax"]), **investment)
        settings = dict(population_size=args.population, generations=args.generations,
                        seed=args.seed + index, investment_seed_population=12,
                        investment_seed_generations=5,
                        optimize_sale_fraction=not args.fixed_sale_fraction)
        record = {"id": data["id"], "type": data["type"]}
        try:
            instrument_result, instrument_issues = check_instrument_scenario(data, universe)
            problems.extend(
                f"{data['id']}: instrument scenario: {issue}"
                for issue in instrument_issues
            )
            record["instrument_scenario"] = instrument_result
            common_result, common_issues = check_common_catalog_scenario(
                data, common_universe
            )
            problems.extend(
                f"{data['id']}: common catalog scenario: {issue}"
                for issue in common_issues
            )
            record["common_catalog_scenario"] = common_result
            account_risk_result, account_risk_issues = check_account_risk_profiles(
                data, common_universe
            )
            problems.extend(
                f"{data['id']}: account risk scenario: {issue}"
                for issue in account_risk_issues
            )
            record["account_risk_scenarios"] = account_risk_result
            seeded_result = None
            for name, use_seeds in (("seeded", True), ("unseeded", False)):
                result = evolve_combined(case, use_investment_seeds=use_seeds, **settings)
                if use_seeds:
                    seeded_result = result
                problems.extend(f"{data['id']}: {issue}" for issue in check_run(case, result, name))
                total_evaluations += len(result.evaluations)
                for action in {item.action for item in (result.best_tax, result.best_value)}:
                    if action.prior_losses_used:
                        without_loss = evaluate_combined_plan(
                            case, replace(action, prior_losses_used=0), result.baseline_tax)
                        with_loss = next(item for item in result.evaluations if item.action == action)
                        if close(without_loss.tax["combined_tax_payable"],
                                 with_loss.tax["combined_tax_payable"], 0.001):
                            warnings.append({
                                "id": data["id"], "run": name,
                                "warning": "A recommended plan uses prior losses with no modeled current-year tax benefit.",
                                "action": asdict(action),
                            })
                record[name] = {
                    "baseline_tax": result.baseline_tax["combined_tax_payable"],
                    "evaluated_count": len(result.evaluations),
                    "pareto_count": len(result.pareto),
                    "investment_seed_count": result.investment_seed_count,
                    "legacy_optimizer_evaluations": result.legacy_optimizer_evaluations,
                    "best_tax": short_plan(result.best_tax),
                    "best_value": short_plan(result.best_value),
                }
            full_pipeline_result, pipeline_issues = run_full_account_pipeline(
                data, case, seeded_result, common_universe
            )
            problems.extend(
                f"{data['id']}: full pipeline: {issue}"
                for issue in pipeline_issues
            )
            record["full_pipeline"] = full_pipeline_result
            record["seeded_minus_unseeded"] = {
                "tax_improvement": round(record["unseeded"]["best_tax"]["tax"] - record["seeded"]["best_tax"]["tax"], 2),
                "gain_improvement": round(record["seeded"]["best_value"]["projected_gain"] - record["unseeded"]["best_value"]["projected_gain"], 2),
            }
        except Exception as exc:
            problems.append(f"{data['id']}: optimizer raised {type(exc).__name__}: {exc}")
            record["error"] = f"{type(exc).__name__}: {exc}"
        results.append(record)
        if (index + 1) % 10 == 0 or index + 1 == len(cases):
            print(f"Completed {index + 1}/{len(cases)} cases; issues so far: {len(problems)}", flush=True)
    elapsed = round(perf_counter() - started, 2)
    (args.output_dir / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    completed = [item for item in results if "error" not in item]
    report = {
        "case_count": len(cases), "completed_cases": len(completed),
        "resp_configured_cases": sum(c["investment"].get("resp_room", 0) > 0 for c in cases),
        "case_types": {kind: sum(c["type"] == kind for c in cases) for kind in sorted({c["type"] for c in cases})},
        "tax_years": {str(year): sum(c["tax"]["year"] == year for c in cases) for year in (2023, 2024, 2025, 2026)},
        "search_settings": {"population": args.population, "generations": args.generations,
                            "investment_seed_population": 12, "investment_seed_generations": 5,
                            "seed": args.seed, "two_runs_per_case": True,
                            "optimize_sale_fraction": not args.fixed_sale_fraction,
                            "objectives": ["minimize_current_year_tax", "maximize_projected_gain"],
                            "minimum_cash_reserve": 0},
        "total_distinct_evaluations_checked": total_evaluations,
        "instrument_scenarios_checked": sum(
            "instrument_scenario" in item and "error" not in item for item in results
        ),
        "instrument_risk_score_coverage": {
            str(score): sum(c["instrument_scenario"]["risk_score"] == score for c in cases)
            for score in range(1, 6)
        },
        "common_catalog_filter_cases_checked": sum(
            "common_catalog_scenario" in item and "error" not in item for item in results
        ),
        "common_catalog_projection_cases_checked": sum(
            bool(item.get("common_catalog_scenario", {}).get("projection"))
            for item in results
        ),
        "common_catalog_no_eligible_cases": sum(
            item.get("common_catalog_scenario", {}).get("empty_eligible_set_is_valid", False)
            for item in results
        ),
        "account_risk_profile_cases_checked": sum(
            "account_risk_scenarios" in item and "error" not in item for item in results
        ),
        "account_risk_profile_coverage": {
            account: {
                str(score): sum(c["account_risk_scores"].get(account) == score for c in cases)
                for score in range(1, 6)
            }
            for account in sorted({account for c in cases for account in c["account_risk_scores"]})
        },
        "account_risk_empty_eligible_sets": {
            account: sum(
                bool(item.get("account_risk_scenarios", {}).get(account, {}).get("valid_empty_set"))
                for item in results
            )
            for account in sorted({account for c in cases for account in c["account_risk_scores"]})
        },
        "full_pipeline_cases_checked": sum(
            "full_pipeline" in item and "error" not in item for item in results
        ),
        "historical_asset_allocation_searches": sum(
            len(item.get("full_pipeline", {}).get("account_portfolios", []))
            for item in results
        ),
        "historical_asset_searches_completed": sum(
            account.get("status") == "optimized"
            for item in results
            for account in item.get("full_pipeline", {}).get("account_portfolios", [])
        ),
        "historical_asset_searches_skipped_no_eligible_funds": sum(
            account.get("status") == "no_eligible_assets"
            for item in results
            for account in item.get("full_pipeline", {}).get("account_portfolios", [])
        ),
        "historical_asset_allocation_evaluations": sum(
            account.get("evaluations", 0)
            for item in results
            for account in item.get("full_pipeline", {}).get("account_portfolios", [])
        ),
        "historical_asset_pipeline_settings": {
            "lookback_months": 60,
            "simulations": 200,
            "population": 8,
            "generations": 4,
            "currency": "CAD",
            "plan": "best_projected_gain",
        },
        "instrument_model_scope": "Each case screens the fictional example catalog and common real-symbol catalog. Common-catalog projections use synthetic, per-case return assumptions (including an illustrative fixed-rate GIC assumption); these checks are separate from combined NSGA-II and are not market forecasts.",
        "account_risk_model_scope": "Each case uses account-specific risk-grade ceilings where supplied and validates eligible CAD ETF/GIC sets. The full pipeline runs the portfolio allocation NSGA-II for each funded registered account with eligible assets. The amount invested in a funded RESP includes its modeled grant. ETFs use historical-bootstrap returns and the illustrative GIC uses its fixed-rate scenario.",
        "elapsed_seconds": elapsed,
        "seeded_better_tax_cases": sum(x["seeded_minus_unseeded"]["tax_improvement"] > 0 for x in completed),
        "seeded_worse_tax_cases": sum(x["seeded_minus_unseeded"]["tax_improvement"] < 0 for x in completed),
        "seeded_better_gain_cases": sum(x["seeded_minus_unseeded"]["gain_improvement"] > 0 for x in completed),
        "seeded_worse_gain_cases": sum(x["seeded_minus_unseeded"]["gain_improvement"] < 0 for x in completed),
        "issue_count": len(problems), "issues": problems[:100],
        "warning_count": len(warnings), "warning_case_count": len({item["id"] for item in warnings}),
        "warnings": warnings,
        "interpretation": "Checks internal arithmetic and constraints only. Warnings flag loss use with no modeled current-year tax benefit. No external tax-law validation, market forecast validation, or proof of global optimality.",
    }
    (args.output_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

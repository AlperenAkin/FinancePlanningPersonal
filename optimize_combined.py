"""Compare joint tax/investment NSGA-II runs with and without investment seeds."""

import argparse
import json
from dataclasses import asdict, replace
from pathlib import Path

from investment_engine import load_instrument_universe
from optimizer import (
    CombinedCase,
    MarketSeedInputs,
    PersonaInputs,
    TaxActionCase,
    evolve_combined,
    optimize_combined_account_portfolios,
)


def summarize(item):
    return {
        "action": asdict(item.action),
        "tax": item.tax["combined_tax_payable"],
        "tax_savings": item.tax_savings,
        "cash_remaining": item.cash_remaining,
        "estimated_liquid_cash": item.estimated_liquid_cash,
        "projected_year_end_value_before_withdrawal_tax": item.projected_year_end_value_before_withdrawal_tax,
        "projected_gain_before_withdrawal_tax": item.projected_gain_before_withdrawal_tax,
        "projected_gain_excluding_resp": item.projected_gain_excluding_resp,
        "investment_events": item.investment_events,
    }


def summarize_run(result):
    return {
        "best_tax": summarize(result.best_tax),
        "best_projected_gain": summarize(result.best_value),
        "pareto_count": len(result.pareto),
        "evaluated_count": len(result.evaluations),
        "investment_seed_count": result.investment_seed_count,
        "legacy_optimizer_evaluations": result.legacy_optimizer_evaluations,
        "investment_seed_source": result.investment_seed_source,
        "market_seed_evaluations": result.market_seed_evaluations,
    }


def summarize_account_portfolios(result, settings):
    """Create a compact, JSON-safe summary of both optimization stages."""
    action = result.selected_plan.action
    accounts = []
    for plan in result.account_portfolios:
        portfolio = plan.portfolio
        accounts.append({
            "account_type": plan.account_type,
            "contribution": plan.contribution,
            "amount_invested": portfolio.investment_amount,
            "risk_score_ceiling": portfolio.risk_score,
            "currency": portfolio.currency,
            "status": "skipped" if portfolio.skipped_reason else "optimized",
            "skip_reason": portfolio.skipped_reason,
            "eligible_assets": list(portfolio.symbols),
            "historical_window": {
                "start": portfolio.lookback_start,
                "end": portfolio.lookback_end,
                "simulated_paths": portfolio.simulations,
            },
            "candidate_allocations_evaluated": portfolio.evaluations,
            "pareto_option_count": len(portfolio.pareto),
            "pareto_options": [
                {
                    "weights": [[symbol, weight] for symbol, weight in option.weights],
                    "dollars": [[symbol, amount] for symbol, amount in option.dollars],
                    "median_ending_balance": option.median_ending_balance,
                    "p5_ending_balance": option.p5_ending_balance,
                    "probability_of_loss": option.probability_of_loss,
                }
                for option in portfolio.pareto
            ],
        })
    return {
        "selected_plan": result.selected_plan_name,
        "account_contributions": {
            "RRSP": action.rrsp_contribution + action.workplace_contribution
                    + result.selected_plan.investment_events.get("workplace_employer_match", 0),
            "FHSA": action.fhsa_contribution,
            "TFSA": action.tfsa_contribution,
            "RESP": action.resp_contribution,
            "non_registered": action.non_registered_contribution,
        },
        "modeled_tax_payable": result.selected_plan.tax["combined_tax_payable"],
        "projected_gain_before_withdrawal_tax": result.selected_plan.projected_gain_before_withdrawal_tax,
        "projected_gain_excluding_resp": result.selected_plan.projected_gain_excluding_resp,
        "resp_basic_grant": result.selected_plan.investment_events["resp_basic_grant"],
        "resp_ending_balance": result.selected_plan.investment_events["resp_ending_balance"],
        "combined_plans_evaluated": len(result.combined_search.evaluations),
        "account_asset_searches": accounts,
        "run_settings": settings,
        "scope_note": (
            "ETF/GIC allocation searches are run for funded RRSP, FHSA, TFSA, and RESP accounts. "
            "Non-registered allocation remains outside this stage; historical bootstrap "
            "results and the illustrative GIC rate are scenarios, not forecasts or live offers."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", type=Path,
                        default=Path(__file__).parent / "data" / "combined_optimization_example.json")
    parser.add_argument("--population", type=int, default=48)
    parser.add_argument("--generations", type=int, default=24)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--investment-seed-population", type=int, default=20)
    parser.add_argument("--investment-seed-generations", type=int, default=10)
    parser.add_argument("--skip-comparison", action="store_true",
                        help="Run only the investment-seeded search")
    parser.add_argument("--show-pareto", action="store_true")
    parser.add_argument("--fixed-sale-fraction", action="store_true",
                        help="Use the case's sale fraction for every candidate")
    parser.add_argument("--minimum-cash-reserve", type=float,
                        help="Override the input case's minimum uncommitted cash reserve")
    parser.add_argument("--plan", choices=("best_tax", "best_projected_gain"),
                        default="best_projected_gain",
                        help="Combined plan whose account contributions feed ETF allocation")
    parser.add_argument("--risk-score", type=int, default=3,
                        help="Default ETF risk-grade ceiling for registered accounts")
    parser.add_argument("--rrsp-risk-score", type=int)
    parser.add_argument("--fhsa-risk-score", type=int)
    parser.add_argument("--tfsa-risk-score", type=int)
    parser.add_argument("--resp-risk-score", type=int)
    parser.add_argument("--currency", default="CAD")
    parser.add_argument("--catalog", type=Path,
                        default=Path(__file__).parent / "data" / "investment_universe_common.json")
    parser.add_argument("--history", type=Path,
                        default=Path(__file__).parent / "data" / "monthly_total_return_history.csv")
    parser.add_argument("--lookback-months", type=int, default=60)
    parser.add_argument("--simulations", type=int, default=2_000)
    parser.add_argument("--portfolio-population", type=int, default=32)
    parser.add_argument("--portfolio-generations", type=int, default=30)
    parser.add_argument("--log-file", type=Path, default=Path("outputs/combined_evaluation_log.json"))
    parser.add_argument("--summary-file", type=Path, default=Path("outputs/combined_results.json"))
    args = parser.parse_args()
    if len({args.case.resolve(), args.log_file.resolve(), args.summary_file.resolve()}) != 3:
        parser.error("Input, log and summary files must have different paths.")
    inputs = json.loads(args.case.read_text(encoding="utf-8"))
    investment = dict(inputs["investment"])
    investment["persona"] = PersonaInputs(**investment.get("persona", {}))
    case = CombinedCase(TaxActionCase(**inputs["tax"]), **investment)
    if args.minimum_cash_reserve is not None:
        case = replace(case, minimum_cash_reserve=args.minimum_cash_reserve)
    settings = dict(population_size=args.population, generations=args.generations, seed=args.seed,
                    investment_seed_population=args.investment_seed_population,
                    investment_seed_generations=args.investment_seed_generations,
                    optimize_sale_fraction=not args.fixed_sale_fraction)
    account_risk_scores = dict(inputs.get("account_risk_scores", {}))
    account_risk_scores.update({
        account: score for account, score in (
            ("RRSP", args.rrsp_risk_score),
            ("FHSA", args.fhsa_risk_score),
            ("TFSA", args.tfsa_risk_score),
            ("RESP", args.resp_risk_score),
        ) if score is not None
    })
    instruments = load_instrument_universe(args.catalog)
    seeded = evolve_combined(
        case, use_investment_seeds=True,
        market_seed_inputs=MarketSeedInputs(
            tuple(instruments), args.history, args.currency, args.risk_score,
            account_risk_scores, args.lookback_months,
            min(args.simulations, 200), 8, 4,
        ), **settings)
    unseeded = None if args.skip_comparison else evolve_combined(
        case, use_investment_seeds=False, **settings)
    portfolio_settings = {
        "currency": args.currency.upper(),
        "lookback_months": args.lookback_months,
        "simulations": args.simulations,
        "population": args.portfolio_population,
        "generations": args.portfolio_generations,
        "risk_score_default": args.risk_score,
        "risk_score_overrides": account_risk_scores,
        "seed": args.seed + 1,
    }
    full_pipeline = optimize_combined_account_portfolios(
        case,
        instruments,
        price_history_csv=args.history,
        combined_search_result=seeded,
        risk_score=args.risk_score,
        account_risk_scores=account_risk_scores,
        currency=args.currency,
        selected_plan=args.plan,
        lookback_months=args.lookback_months,
        simulations=args.simulations,
        portfolio_population_size=args.portfolio_population,
        portfolio_generations=args.portfolio_generations,
        seed=args.seed,
    )
    full_pipeline_summary = summarize_account_portfolios(full_pipeline, portfolio_settings)
    payload = {
        "baseline_tax": seeded.baseline_tax["combined_tax_payable"],
        "optimize_sale_fraction": not args.fixed_sale_fraction,
        "minimum_cash_reserve": case.minimum_cash_reserve,
        "with_investment_seeds": summarize_run(seeded),
        "full_pipeline": full_pipeline_summary,
        "comparison": None if unseeded is None else {
            "without_investment_seeds": summarize_run(unseeded),
            "seeded_tax_improvement": round(
                unseeded.best_tax.tax["combined_tax_payable"]
                - seeded.best_tax.tax["combined_tax_payable"], 2),
            "seeded_gain_improvement": round(
                seeded.best_value.projected_gain_before_withdrawal_tax
                - unseeded.best_value.projected_gain_before_withdrawal_tax, 2),
        },
        "log_file": str(args.log_file.resolve()),
        "summary_file": str(args.summary_file.resolve()),
        "search_scope": "Best means best among the evaluated candidates; the evolutionary search does not prove a global optimum.",
        "model_scope": "One-year prototype. The combined search selects contributions and any supported persona decision; a second NSGA-II searches ETF/GIC weights for funded registered accounts. Persona paths currently support 2025 Ontario only and have additional limits documented in docs/persona_engines.md. ETFs use historical-bootstrap scenarios; the illustrative GIC uses its fixed catalog rate. Projected gains exclude future RRSP/FHSA withdrawal tax, fees, inflation, FX, and unsupported tax items. Investment seeds add extra evaluations, so seeded/unseeded comparison is descriptive rather than a controlled speed test.",
        "professional_review_required": True,
    }
    if args.show_pareto:
        payload["pareto"] = [summarize(item) for item in seeded.pareto]
    log = {
        "input_case_file": str(args.case.resolve()),
        "input_case": asdict(case),
        "run_settings": {**settings, "skip_comparison": args.skip_comparison},
        "summary": payload,
        "full_pipeline": full_pipeline_summary,
        "with_investment_seeds": {
            "baseline_tax": seeded.baseline_tax,
            "pareto_actions": [asdict(item.action) for item in seeded.pareto],
            "evaluations": [{**summarize(item), "tax_breakdown": item.tax}
                            for item in seeded.evaluations],
        },
        "without_investment_seeds": None if unseeded is None else {
            "baseline_tax": unseeded.baseline_tax,
            "pareto_actions": [asdict(item.action) for item in unseeded.pareto],
            "evaluations": [{**summarize(item), "tax_breakdown": item.tax}
                            for item in unseeded.evaluations],
        },
    }
    args.log_file.parent.mkdir(parents=True, exist_ok=True)
    args.log_file.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    args.summary_file.parent.mkdir(parents=True, exist_ok=True)
    args.summary_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()

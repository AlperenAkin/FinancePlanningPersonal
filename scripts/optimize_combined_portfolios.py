"""Run the combined tax/account search, then optimize ETFs in funded accounts."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from investment_engine import load_instrument_universe  # noqa: E402
from optimizer import CombinedCase, PersonaInputs, TaxActionCase, optimize_combined_account_portfolios  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", type=Path,
                        default=ROOT / "data" / "combined_optimization_example.json")
    parser.add_argument("--plan", choices=("best_tax", "best_projected_gain"),
                        default="best_projected_gain",
                        help="Which combined NSGA-II plan supplies account contribution amounts")
    parser.add_argument("--risk-score", type=int, default=3,
                        help="Default maximum permitted ETF risk grade (overridden per account below)")
    parser.add_argument("--rrsp-risk-score", type=int,
                        help="RRSP ETF risk-grade ceiling; defaults to --risk-score")
    parser.add_argument("--fhsa-risk-score", type=int,
                        help="FHSA ETF risk-grade ceiling; defaults to --risk-score")
    parser.add_argument("--tfsa-risk-score", type=int,
                        help="TFSA ETF risk-grade ceiling; defaults to --risk-score")
    parser.add_argument("--resp-risk-score", type=int,
                        help="RESP ETF risk-grade ceiling; defaults to --risk-score")
    parser.add_argument("--currency", default="CAD")
    parser.add_argument("--catalog", type=Path, default=ROOT / "data" / "investment_universe_common.json")
    parser.add_argument("--history", type=Path, default=ROOT / "data" / "monthly_total_return_history.csv")
    parser.add_argument("--combined-population", type=int, default=48)
    parser.add_argument("--combined-generations", type=int, default=24)
    parser.add_argument("--fixed-sale-fraction", action="store_true",
                        help="Use the case's sale fraction in the contribution search")
    parser.add_argument("--portfolio-population", type=int, default=32)
    parser.add_argument("--portfolio-generations", type=int, default=30)
    parser.add_argument("--simulations", type=int, default=2_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "outputs" / "combined_portfolio_results.json")
    args = parser.parse_args()

    try:
        raw = json.loads(args.case.read_text(encoding="utf-8"))
        investment = dict(raw["investment"])
        investment["persona"] = PersonaInputs(**investment.get("persona", {}))
        case = CombinedCase(TaxActionCase(**raw["tax"]), **investment)
        account_risk_scores = dict(raw.get("account_risk_scores", {}))
        account_risk_scores.update({
            account: score for account, score in (
                ("RRSP", args.rrsp_risk_score),
                ("FHSA", args.fhsa_risk_score),
                ("TFSA", args.tfsa_risk_score),
                ("RESP", args.resp_risk_score),
            ) if score is not None
        })
        result = optimize_combined_account_portfolios(
            case,
            load_instrument_universe(args.catalog),
            price_history_csv=args.history,
            risk_score=args.risk_score,
            account_risk_scores=account_risk_scores,
            currency=args.currency,
            selected_plan=args.plan,
            population_size=args.combined_population,
            generations=args.combined_generations,
            optimize_sale_fraction=not args.fixed_sale_fraction,
            seed=args.seed,
            simulations=args.simulations,
            portfolio_population_size=args.portfolio_population,
            portfolio_generations=args.portfolio_generations,
        )
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))

    action = result.selected_plan.action
    risk_overrides = account_risk_scores
    payload = {
        "input_case": str(args.case.resolve()),
        "selected_combined_plan": args.plan,
        "account_risk_score_ceilings": {
            account: risk_overrides.get(account, args.risk_score)
            for account in ("RRSP", "FHSA", "TFSA", "RESP")
        },
        "account_contributions": {
            "RRSP": action.rrsp_contribution,
            "FHSA": action.fhsa_contribution,
            "TFSA": action.tfsa_contribution,
            "RESP": action.resp_contribution,
            "non_registered": action.non_registered_contribution,
        },
        "combined_plan_tax": result.selected_plan.tax["combined_tax_payable"],
        "non_registered_sale_fraction": result.selected_plan.investment_events["non_registered_sale_fraction"],
        "combined_plan_projected_gain_before_withdrawal_tax": result.selected_plan.projected_gain_before_withdrawal_tax,
        "projected_gain_excluding_resp": result.selected_plan.projected_gain_excluding_resp,
        "resp_basic_grant": result.selected_plan.investment_events["resp_basic_grant"],
        "resp_ending_balance": result.selected_plan.investment_events["resp_ending_balance"],
        "account_etf_allocations": [
            {
                "account_type": item.account_type,
                "contribution_amount": item.contribution,
                "risk_score": item.portfolio.risk_score,
                "search": asdict(item.portfolio),
            }
            for item in result.account_portfolios
        ],
        "combined_search_evaluations": len(result.combined_search.evaluations),
        "investment_seed_source": result.combined_search.investment_seed_source,
        "market_seed_evaluations": result.combined_search.market_seed_evaluations,
        "model_boundary": (
            "Sequential one-year prototype. Account NSGA-II chooses contribution amounts; "
            "separate ETF/GIC NSGA-II chooses weights for each funded RRSP/FHSA/TFSA/RESP account. "
            "Future RRSP/FHSA withdrawal tax, fees, inflation and FX are not modeled."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    print(f"\nSaved results to {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

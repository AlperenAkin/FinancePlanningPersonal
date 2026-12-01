"""Run the supported current-year tax-action search from a JSON case file."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from optimizer import TaxActionCase, evolve_tax_actions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, nargs="?", default=Path(__file__).parent / "data" / "tax_optimization_example.json")
    parser.add_argument("--population", type=int, default=64)
    parser.add_argument("--generations", type=int, default=80)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--show-pareto", action="store_true", help="Include all found non-dominated plans")
    parser.add_argument("--log-file", type=Path, default=Path("outputs/tax_evaluation_log.json"),
                        help="JSON file for all unique evaluated plans (default: outputs/tax_evaluation_log.json)")
    parser.add_argument("--summary-file", type=Path, default=Path("outputs/tax_results.json"),
                        help="JSON summary file (default: outputs/tax_results.json)")
    args = parser.parse_args()
    if len({args.case.resolve(), args.log_file.resolve(), args.summary_file.resolve()}) != 3:
        parser.error("Input, log and summary files must have different paths.")
    case = TaxActionCase(**json.loads(args.case.read_text(encoding="utf-8")))
    result = evolve_tax_actions(case, args.population, args.generations, args.seed)
    def summarize(item):
        return {
            "action": asdict(item.action),
            "tax": item.tax["combined_tax_payable"],
            "tax_savings": item.tax_savings,
            "cash_remaining": item.cash_remaining,
            "projected_year_end_value_before_withdrawal_tax": item.projected_year_end_value_before_withdrawal_tax,
            "projected_gain_before_withdrawal_tax": item.projected_gain_before_withdrawal_tax,
        }

    payload = {
        "baseline_tax": result.baseline_tax["combined_tax_payable"],
        "best_tax": summarize(result.best),
        "best_projected_value": summarize(result.best_projected_value),
        "pareto_count": len(result.pareto),
        "evaluated_count": len(result.evaluations),
        "log_file": str(args.log_file.resolve()),
        "summary_file": str(args.summary_file.resolve()),
        "model_scope": "Tax-action-only search with assumed one-year RRSP/FHSA returns. Run optimize_combined.py for the integrated investment and tax search. Projected value excludes future withdrawal tax, market risk, and unsupported tax items.",
        "professional_review_required": True,
    }
    if args.show_pareto:
        payload["pareto"] = [summarize(item) for item in result.pareto]
    log = {
        "input_case_file": str(args.case.resolve()),
        "input_case": asdict(case),
        "run_settings": {
            "population": args.population,
            "generations": args.generations,
            "seed": args.seed,
        },
        "baseline_tax": result.baseline_tax,
        "best_tax_action": asdict(result.best.action),
        "best_projected_value_action": asdict(result.best_projected_value.action),
        "pareto_actions": [asdict(item.action) for item in result.pareto],
        "evaluated_count": len(result.evaluations),
        "evaluations": [
            {**summarize(item), "tax_breakdown": item.tax}
            for item in result.evaluations
        ],
        "note": "Each distinct feasible plan is recorded once; repeated candidates are cached. Values are model estimates, not a complete tax return.",
        "professional_review_required": True,
    }
    args.log_file.parent.mkdir(parents=True, exist_ok=True)
    args.log_file.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    args.summary_file.parent.mkdir(parents=True, exist_ok=True)
    args.summary_file.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()

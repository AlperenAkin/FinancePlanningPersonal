"""Use NSGA-II to search ETF/GIC weights for a one-year TFSA scenario."""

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
from optimizer import optimize_tfsa_allocations  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--investment-amount", type=float, required=True,
                        help="TFSA dollars the optimizer may allocate")
    parser.add_argument("--risk-score", type=int, required=True,
                        help="Maximum allowed catalog risk grade, 1 (low) to 5 (high)")
    parser.add_argument("--currency", default="CAD", help="Limit candidate ETFs to this currency")
    parser.add_argument("--catalog", type=Path,
                        default=ROOT / "data" / "investment_universe_common.json")
    parser.add_argument("--history", type=Path,
                        default=ROOT / "data" / "monthly_total_return_history.csv")
    parser.add_argument("--lookback-months", type=int, default=60)
    parser.add_argument("--simulations", type=int, default=2_000)
    parser.add_argument("--population", type=int, default=32)
    parser.add_argument("--generations", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        result = optimize_tfsa_allocations(
            load_instrument_universe(args.catalog),
            investment_amount=args.investment_amount,
            risk_score=args.risk_score,
            currency=args.currency,
            price_history_csv=args.history,
            lookback_months=args.lookback_months,
            simulations=args.simulations,
            population_size=args.population,
            generations=args.generations,
            seed=args.seed,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(json.dumps(asdict(result), indent=2))
    print(
        "\nEach Pareto allocation balances median growth against its 5th-percentile "
        "historical-bootstrap outcome. The optimizer searched ETF/GIC weights, not "
        "personal suitability; results are scenarios, not investment advice."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

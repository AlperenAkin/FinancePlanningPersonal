"""Print an experimental one-year TFSA outcome range from historical prices."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from investment_engine import (  # noqa: E402
    forecast_tfsa_from_history,
    load_instrument_universe,
)


def parse_allocations(value: str) -> dict[str, float]:
    allocations = {}
    try:
        for part in value.split(","):
            symbol, weight = part.split("=", 1)
            symbol = symbol.strip().upper()
            if not symbol or symbol in allocations:
                raise ValueError
            allocations[symbol] = float(weight)
    except (ValueError, TypeError):
        raise argparse.ArgumentTypeError(
            "Use comma-separated SYMBOL=WEIGHT pairs, such as VFV=0.6,XEQT=0.4."
        ) from None
    return allocations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opening-balance", type=float, required=True,
                        help="Current TFSA balance in the holdings' currency")
    parser.add_argument("--contribution", type=float, default=0.0,
                        help="Contribution invested at the start of the forecast year")
    parser.add_argument("--risk-score", type=int, required=True,
                        help="Maximum permitted instrument risk grade, 1 (low) to 5 (high)")
    parser.add_argument("--allocations", type=parse_allocations, required=True,
                        help="Explicit weights, e.g. VFV=0.6,XEQT=0.4")
    parser.add_argument("--catalog", type=Path,
                        default=ROOT / "data" / "investment_universe_common.json")
    parser.add_argument("--history", type=Path,
                        default=ROOT / "data" / "monthly_total_return_history.csv")
    parser.add_argument("--lookback-months", type=int, default=60)
    parser.add_argument("--simulations", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        instruments = load_instrument_universe(args.catalog)
        result = forecast_tfsa_from_history(
            instruments,
            args.allocations,
            opening_balance=args.opening_balance,
            contribution=args.contribution,
            risk_score=args.risk_score,
            price_history_csv=args.history,
            lookback_months=args.lookback_months,
            simulations=args.simulations,
            seed=args.seed,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(json.dumps(asdict(result), indent=2))
    print(
        "\nInterpretation: a historical bootstrap range for one hypothetical year, "
        "not a forecast guarantee or investment recommendation."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

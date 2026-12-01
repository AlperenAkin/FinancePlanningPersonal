"""Calculate historical instrument metrics from monthly adjusted total-return levels.

CSV columns: date,symbol,adjusted_close,currency
One observation per calendar month and symbol is required.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from dataclasses import asdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from investment_engine import (  # noqa: E402
    MonthlyPrice,
    calculate_historical_metrics,
    load_instrument_universe,
)


def read_price_history(path: Path) -> dict[str, list[MonthlyPrice]]:
    grouped: dict[str, list[MonthlyPrice]] = defaultdict(list)
    with path.open("r", newline="", encoding="utf-8-sig") as input_file:
        reader = csv.DictReader(input_file)
        required = {"date", "symbol", "adjusted_close", "currency"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(
                "CSV must have columns: date,symbol,adjusted_close,currency."
            )
        for line_number, row in enumerate(reader, start=2):
            try:
                symbol = row["symbol"].strip().upper()
                if not symbol:
                    raise ValueError("symbol is empty")
                observation = MonthlyPrice(
                    date=date.fromisoformat(row["date"].strip()),
                    adjusted_close=float(row["adjusted_close"]),
                    currency=row["currency"].strip().upper(),
                )
            except (AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"Invalid CSV data on line {line_number}: {error}") from error
            grouped[symbol].append(observation)
    if not grouped:
        raise ValueError("CSV contains no price observations.")
    return dict(grouped)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("price_csv", type=Path,
                        help="Monthly adjusted total-return price levels CSV")
    parser.add_argument("--catalog", type=Path,
                        default=ROOT / "data" / "investment_universe_common.json")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "data" / "investment_universe_with_historical_metrics.json")
    parser.add_argument("--source-name", required=True,
                        help="Name of the data provider or dataset")
    parser.add_argument("--source-url", help="URL documenting the source or export")
    parser.add_argument("--retrieved-at", default=date.today().isoformat(),
                        help="Retrieval date in YYYY-MM-DD format")
    args = parser.parse_args()
    if args.catalog.resolve() == args.output.resolve():
        parser.error("Output must be a separate file; the source catalog is not overwritten.")

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    if not isinstance(catalog, list):
        parser.error("Catalog JSON must contain a list of instruments.")
    # Reuse the application loader for schema and duplicate-symbol validation.
    load_instrument_universe(args.catalog)
    prices = read_price_history(args.price_csv)
    metrics = {
        symbol: asdict(calculate_historical_metrics(
            symbol,
            observations,
            source_name=args.source_name,
            source_url=args.source_url,
            retrieved_at=args.retrieved_at,
        ))
        for symbol, observations in prices.items()
    }

    catalog_symbols = {item["symbol"].upper() for item in catalog}
    unknown = sorted(set(metrics) - catalog_symbols)
    if unknown:
        parser.error(
            "Price CSV has symbols missing from the catalog: " + ", ".join(unknown)
        )
    updated = []
    matched = []
    for raw in catalog:
        item = dict(raw)
        history = metrics.get(item["symbol"].upper())
        if history is not None:
            item["historical_metrics"] = history
            matched.append(item["symbol"])
        updated.append(item)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
    missing = sorted(catalog_symbols - set(metrics))
    print(json.dumps({
        "output": str(args.output.resolve()),
        "updated_symbols": matched,
        "catalog_symbols_without_history": missing,
        "metrics": {
            symbol: {key: value for key, value in item.items()
                     if key not in {"symbol", "currency", "source_name", "source_url",
                                    "retrieved_at", "history_start", "history_end",
                                    "monthly_observations", "price_basis"}}
            for symbol, item in metrics.items()
        },
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

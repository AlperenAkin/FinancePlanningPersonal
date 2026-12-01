"""Download Yahoo Finance monthly adjusted close history using yfinance.

Yahoo ticker symbols can differ from the symbols in the local catalog. Map
those explicitly with repeated --symbol-map options, e.g. --symbol-map VFV=VFV.TO.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from investment_engine import load_instrument_universe  # noqa: E402


def parse_symbol_map(values: list[str]) -> dict[str, str]:
    mapping = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"Invalid symbol mapping {value!r}; expected CATALOG=YAHOO.")
        catalog_symbol, yahoo_symbol = (part.strip() for part in value.split("=", 1))
        if not catalog_symbol or not yahoo_symbol:
            raise ValueError(f"Invalid symbol mapping {value!r}; both symbols are required.")
        mapping[catalog_symbol.upper()] = yahoo_symbol.upper()
    return mapping


def download_monthly_adjusted(yahoo_symbol: str):
    """Return date and adjusted-close pairs from Yahoo Finance via yfinance."""
    try:
        import yfinance as yf
    except ImportError as error:
        raise RuntimeError(
            "yfinance is not installed. Install the project data dependency with: "
            "python -m pip install -r requirements.txt"
        ) from error

    try:
        history = yf.Ticker(yahoo_symbol).history(
            # Explicit start avoids a yfinance version incompatibility where
            # period="max" is parsed as a pandas duration.
            start="1900-01-01",
            interval="1mo",
            auto_adjust=False,
            actions=False,
            repair=False,
        )
    except Exception as error:  # yfinance can raise provider/network-specific errors
        raise RuntimeError(f"Yahoo Finance download failed for {yahoo_symbol}: {error}") from error

    if history is None or history.empty or "Adj Close" not in history.columns:
        raise RuntimeError(
            f"Yahoo Finance returned no adjusted monthly history for {yahoo_symbol}. "
            "Check the Yahoo ticker symbol and try again."
        )

    observations = []
    current_month = date.today().strftime("%Y-%m")
    for timestamp, value in history["Adj Close"].items():
        # The latest bar is incomplete until the calendar month has ended.
        if timestamp.strftime("%Y-%m") >= current_month:
            continue
        if value is None:
            continue
        try:
            adjusted_close = float(value)
        except (TypeError, ValueError):
            continue
        if adjusted_close != adjusted_close:  # skip NaN
            continue
        observations.append((timestamp.strftime("%Y-%m-%d"), adjusted_close))
    if not observations:
        raise RuntimeError(f"Yahoo Finance returned no valid adjusted prices for {yahoo_symbol}.")
    return observations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbols", required=True,
                        help="Comma-separated catalog symbols, e.g. QQQ,AAPL,MSFT")
    parser.add_argument("--catalog", type=Path,
                        default=ROOT / "data" / "investment_universe_common.json")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "data" / "monthly_total_return_history.csv")
    parser.add_argument("--symbol-map", action="append", default=[], metavar="CATALOG=YAHOO",
                        help="Yahoo ticker override; repeat for multiple symbols")
    args = parser.parse_args()

    try:
        symbol_map = parse_symbol_map(args.symbol_map)
        instruments = load_instrument_universe(args.catalog)
    except (ValueError, OSError) as error:
        parser.error(str(error))

    catalog = {item.symbol.upper(): item for item in instruments}
    requested = [item.strip().upper() for item in args.symbols.split(",") if item.strip()]
    if not requested:
        parser.error("Provide at least one symbol.")
    unknown = sorted(set(requested) - set(catalog))
    if unknown:
        parser.error("Symbols missing from catalog: " + ", ".join(unknown))
    if len(requested) != len(set(requested)):
        parser.error("Each catalog symbol may be requested only once.")

    rows = []
    resolved_symbols = {}
    for catalog_symbol in requested:
        instrument = catalog[catalog_symbol]
        if not instrument.currency:
            parser.error(f"Catalog currency is missing for {catalog_symbol}.")
        yahoo_symbol = symbol_map.get(catalog_symbol, catalog_symbol)
        resolved_symbols[catalog_symbol] = yahoo_symbol
        try:
            observations = download_monthly_adjusted(yahoo_symbol)
        except RuntimeError as error:
            parser.error(str(error))
        for observation_date, adjusted_close in observations:
            rows.append((observation_date, catalog_symbol, adjusted_close, instrument.currency.upper()))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(("date", "symbol", "adjusted_close", "currency"))
        writer.writerows(sorted(rows))

    print(json.dumps({
        "output": str(args.output.resolve()),
        "source": "Yahoo Finance via yfinance",
        "retrieved_at": date.today().isoformat(),
        "symbols": requested,
        "yahoo_symbols": resolved_symbols,
        "monthly_rows": len(rows),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

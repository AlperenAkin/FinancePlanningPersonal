"""One-year TFSA scenario ranges from historical monthly adjusted prices.

This is a historical bootstrap simulation, not a predictive model. It resamples
observed joint monthly returns and rebalances the chosen weights monthly.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from math import isfinite
from pathlib import Path
from random import Random

from investment_engine.instruments import (
    InvestmentInstrument,
    eligible_instruments,
    validate_risk_score,
)


@dataclass(frozen=True)
class TFSAForecast:
    risk_score: int
    currency: str
    opening_balance: float
    contribution: float
    invested_amount: float
    allocations: tuple[tuple[str, float], ...]
    lookback_start: str
    lookback_end: str
    monthly_observations: int
    simulation_count: int
    seed: int
    mean_ending_balance: float
    p5_ending_balance: float
    median_ending_balance: float
    p95_ending_balance: float
    mean_return: float
    probability_of_loss: float
    rebalance_frequency: str
    source_name: str


def forecast_tfsa_from_history(
    instruments: list[InvestmentInstrument] | tuple[InvestmentInstrument, ...],
    allocations: dict[str, float],
    *,
    opening_balance: float,
    contribution: float,
    risk_score: int,
    price_history_csv: str | Path,
    simulations: int = 10_000,
    lookback_months: int = 60,
    seed: int = 42,
    source_name: str = "Yahoo Finance via yfinance",
) -> TFSAForecast:
    """Bootstrap one-year TFSA outcomes from aligned monthly adjusted closes.

    The risk score is a maximum allowed instrument risk grade. The caller
    provides explicit allocations; this function does not invent a portfolio.
    All selected holdings must use the same currency because FX history is not
    included. Contributions are invested at the start of the forecast year.
    """
    validate_risk_score(risk_score)
    if not allocations:
        raise ValueError("Select at least one instrument allocation.")
    for name, value in (("opening_balance", opening_balance), ("contribution", contribution)):
        if not isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative.")
    if opening_balance + contribution <= 0:
        raise ValueError("Opening balance plus contribution must be greater than zero.")
    if isinstance(simulations, bool) or not isinstance(simulations, int) or simulations < 1:
        raise ValueError("simulations must be a positive integer.")
    if isinstance(lookback_months, bool) or not isinstance(lookback_months, int) or lookback_months < 1:
        raise ValueError("lookback_months must be a positive integer.")
    if not source_name.strip():
        raise ValueError("source_name must not be empty.")

    universe = tuple(instruments)
    eligible = eligible_instruments(list(universe), risk_score)
    by_symbol = {item.symbol.upper(): item for item in universe}
    normalized: dict[str, float] = {}
    for symbol, weight in allocations.items():
        key = symbol.strip().upper()
        if key not in by_symbol:
            raise ValueError(f"Unknown instrument symbol: {symbol}.")
        if key in normalized:
            raise ValueError("An instrument may only be allocated once.")
        if not isfinite(weight) or weight <= 0:
            raise ValueError("Each allocation must be a finite positive fraction.")
        if by_symbol[key] not in eligible:
            raise ValueError(
                f"{by_symbol[key].symbol} risk grade {by_symbol[key].risk_score} "
                f"exceeds the selected risk score {risk_score}."
            )
        normalized[key] = weight
    if abs(sum(normalized.values()) - 1.0) > 1e-9:
        raise ValueError("Allocations must sum to 1.0.")

    currencies = {by_symbol[symbol].currency.upper() for symbol in normalized
                  if by_symbol[symbol].currency}
    if any(not by_symbol[symbol].currency for symbol in normalized):
        raise ValueError("Every selected instrument must have a catalog currency.")
    if len(currencies) != 1:
        raise ValueError("Selected holdings must use one currency; FX effects are not modeled.")
    currency = currencies.pop()

    price_levels = _load_monthly_levels(Path(price_history_csv), set(normalized))
    shared_dates = set.intersection(*(set(price_levels[symbol]) for symbol in normalized))
    ordered_dates = sorted(shared_dates)
    if len(ordered_dates) < lookback_months + 1:
        raise ValueError(
            f"Need at least {lookback_months + 1} consecutive shared monthly prices "
            f"for {lookback_months} return observations; found {len(ordered_dates)}."
        )
    ordered_dates = ordered_dates[-(lookback_months + 1):]
    month_numbers = [item.year * 12 + item.month for item in ordered_dates]
    if any(right - left != 1 for left, right in zip(month_numbers, month_numbers[1:])):
        raise ValueError("Shared price history has missing calendar months in the lookback window.")

    return_rows: list[dict[str, float]] = []
    for previous, current in zip(ordered_dates, ordered_dates[1:]):
        return_rows.append({
            symbol: price_levels[symbol][current] / price_levels[symbol][previous] - 1
            for symbol in normalized
        })

    rng = Random(seed)
    invested_amount = opening_balance + contribution
    ending_balances = []
    for _ in range(simulations):
        balance = invested_amount
        for _month in range(12):
            observed = rng.choice(return_rows)
            portfolio_return = sum(normalized[symbol] * observed[symbol]
                                   for symbol in normalized)
            balance *= 1 + portfolio_return
        ending_balances.append(balance)

    ordered_balances = sorted(ending_balances)
    mean_ending = sum(ordered_balances) / simulations
    loss_count = sum(balance < invested_amount for balance in ordered_balances)
    return TFSAForecast(
        risk_score=risk_score,
        currency=currency,
        opening_balance=round(opening_balance, 2),
        contribution=round(contribution, 2),
        invested_amount=round(invested_amount, 2),
        allocations=tuple((by_symbol[symbol].symbol, normalized[symbol])
                          for symbol in normalized),
        lookback_start=ordered_dates[0].isoformat(),
        lookback_end=ordered_dates[-1].isoformat(),
        monthly_observations=len(return_rows),
        simulation_count=simulations,
        seed=seed,
        mean_ending_balance=round(mean_ending, 2),
        p5_ending_balance=round(_percentile(ordered_balances, 0.05), 2),
        median_ending_balance=round(_percentile(ordered_balances, 0.50), 2),
        p95_ending_balance=round(_percentile(ordered_balances, 0.95), 2),
        mean_return=round(mean_ending / invested_amount - 1, 8),
        probability_of_loss=round(loss_count / simulations, 6),
        rebalance_frequency="monthly_to_input_weights",
        source_name=source_name,
    )


def _load_monthly_levels(path: Path, symbols: set[str]) -> dict[str, dict[date, float]]:
    levels: dict[str, dict[date, float]] = {symbol: {} for symbol in symbols}
    with path.open("r", newline="", encoding="utf-8-sig") as input_file:
        reader = csv.DictReader(input_file)
        required = {"date", "symbol", "adjusted_close", "currency"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("Price CSV must have columns date,symbol,adjusted_close,currency.")
        for line_number, row in enumerate(reader, start=2):
            symbol = (row.get("symbol") or "").strip().upper()
            if symbol not in symbols:
                continue
            try:
                observation_date = date.fromisoformat(row["date"].strip())
                level = float(row["adjusted_close"])
            except (AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"Invalid price CSV data on line {line_number}: {error}") from error
            if not isfinite(level) or level <= 0:
                raise ValueError(f"Adjusted price on line {line_number} must be finite and positive.")
            if observation_date in levels[symbol]:
                raise ValueError(f"Duplicate {symbol} price for {observation_date.isoformat()}.")
            levels[symbol][observation_date] = level
    missing = sorted(symbol for symbol, history in levels.items() if not history)
    if missing:
        raise ValueError("No price history found for selected symbol(s): " + ", ".join(missing))
    return levels


def _percentile(sorted_values: list[float], percentile: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = position - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[upper] * fraction

"""Historical return and risk metrics from monthly total-return price levels."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import isfinite, sqrt
from statistics import stdev


@dataclass(frozen=True)
class MonthlyPrice:
    date: date
    adjusted_close: float
    currency: str


@dataclass(frozen=True)
class HistoricalMetrics:
    symbol: str
    currency: str
    source_name: str
    source_url: str | None
    retrieved_at: str
    history_start: str
    history_end: str
    monthly_observations: int
    price_basis: str
    total_return_1y: float | None
    cagr_3y: float | None
    cagr_5y: float | None
    annualized_volatility_5y: float | None
    max_drawdown_5y: float | None


def calculate_historical_metrics(
    symbol: str,
    monthly_prices: list[MonthlyPrice],
    *,
    source_name: str,
    source_url: str | None,
    retrieved_at: str,
) -> HistoricalMetrics:
    """Calculate trailing metrics from monthly adjusted total-return levels.

    At least 13 consecutive monthly prices are required for 1-year return,
    37 for 3-year CAGR, and 61 for 5-year CAGR, volatility, and drawdown.
    Missing months and duplicate months are rejected instead of silently
    changing the measurement window.
    """
    if not symbol.strip() or not source_name.strip():
        raise ValueError("symbol and source_name must not be empty.")
    if not monthly_prices:
        raise ValueError("At least one monthly price is required.")
    try:
        date.fromisoformat(retrieved_at)
    except ValueError as error:
        raise ValueError("retrieved_at must be an ISO date (YYYY-MM-DD).") from error

    ordered = sorted(monthly_prices, key=lambda item: item.date)
    currencies = {item.currency.upper() for item in ordered}
    if len(currencies) != 1:
        raise ValueError("All monthly prices for a symbol must use one currency.")
    currency = currencies.pop()
    if len(currency) != 3 or not currency.isalpha():
        raise ValueError("currency must be a three-letter code such as CAD or USD.")

    month_numbers = [item.date.year * 12 + item.date.month for item in ordered]
    if len(month_numbers) != len(set(month_numbers)):
        raise ValueError("Provide at most one adjusted price per calendar month.")
    if any(right - left != 1 for left, right in zip(month_numbers, month_numbers[1:])):
        raise ValueError("Monthly price history must not have missing calendar months.")
    if any(not isfinite(item.adjusted_close) or item.adjusted_close <= 0 for item in ordered):
        raise ValueError("adjusted_close values must be finite and positive.")

    levels = [item.adjusted_close for item in ordered]

    def annualized_return(months: int) -> float | None:
        intervals = months
        if len(levels) < intervals + 1:
            return None
        return (levels[-1] / levels[-(intervals + 1)]) ** (12 / intervals) - 1

    total_return_1y = annualized_return(12)
    cagr_3y = annualized_return(36)
    cagr_5y = annualized_return(60)

    annualized_volatility_5y = None
    max_drawdown_5y = None
    if len(levels) >= 61:
        trailing_levels = levels[-61:]
        monthly_returns = [
            trailing_levels[index] / trailing_levels[index - 1] - 1
            for index in range(1, len(trailing_levels))
        ]
        annualized_volatility_5y = stdev(monthly_returns) * sqrt(12)
        peak = trailing_levels[0]
        drawdowns = []
        for level in trailing_levels:
            peak = max(peak, level)
            drawdowns.append(level / peak - 1)
        max_drawdown_5y = min(drawdowns)

    return HistoricalMetrics(
        symbol=symbol.upper(),
        currency=currency,
        source_name=source_name,
        source_url=source_url,
        retrieved_at=retrieved_at,
        history_start=ordered[0].date.isoformat(),
        history_end=ordered[-1].date.isoformat(),
        monthly_observations=len(ordered),
        price_basis="monthly_adjusted_total_return_level",
        total_return_1y=_rounded(total_return_1y),
        cagr_3y=_rounded(cagr_3y),
        cagr_5y=_rounded(cagr_5y),
        annualized_volatility_5y=_rounded(annualized_volatility_5y),
        max_drawdown_5y=_rounded(max_drawdown_5y),
    )


def _rounded(value: float | None) -> float | None:
    return None if value is None else round(value, 8)

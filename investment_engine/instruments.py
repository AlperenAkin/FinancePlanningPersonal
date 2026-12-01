"""User-maintained ETF and stock catalog with transparent one-year scenarios.

The return fields are scenario assumptions, not live market data or forecasts.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from pathlib import Path

from investment_engine.market_history import HistoricalMetrics


class InstrumentType(str, Enum):
    ETF = "ETF"
    STOCK = "stock"
    GIC = "GIC"


@dataclass(frozen=True)
class InvestmentInstrument:
    """One security available to a user's local investment universe."""

    symbol: str
    name: str
    instrument_type: InstrumentType
    risk_score: int
    annual_return_scenario: float | None = None
    risk_label: str | None = None
    risk_rating_basis: str = "user_assigned"
    risk_rating_source: str | None = None
    risk_rating_as_of: str | None = None
    exchange: str | None = None
    currency: str | None = None
    asset_class: str | None = None
    historical_metrics: HistoricalMetrics | None = None

    def __post_init__(self) -> None:
        if not self.symbol.strip():
            raise ValueError("symbol must not be empty.")
        if not self.name.strip():
            raise ValueError("name must not be empty.")
        try:
            instrument_type = InstrumentType(self.instrument_type)
        except ValueError as error:
            raise ValueError("instrument_type must be ETF, stock, or GIC.") from error
        object.__setattr__(self, "instrument_type", instrument_type)
        if isinstance(self.risk_score, bool) or not isinstance(self.risk_score, int) or not 1 <= self.risk_score <= 5:
            raise ValueError("instrument risk_score must be an integer from 1 to 5.")
        if self.annual_return_scenario is not None and (
            not isfinite(self.annual_return_scenario)
            or self.annual_return_scenario <= -1
        ):
            raise ValueError(
                "annual_return_scenario must be finite and greater than -1.0 when supplied."
            )
        if not self.risk_rating_basis.strip():
            raise ValueError("risk_rating_basis must not be empty.")


@dataclass(frozen=True)
class InstrumentHoldingResult:
    symbol: str
    name: str
    instrument_type: InstrumentType
    risk_score: int
    allocation: float
    invested_amount: float
    annual_return_scenario: float
    projected_gain: float
    projected_ending_value: float
    asset_class: str | None = None


@dataclass(frozen=True)
class InstrumentPortfolioResult:
    investor_risk_score: int
    invested_amount: float
    projected_gain: float
    projected_ending_value: float
    weighted_return_scenario: float
    holdings: tuple[InstrumentHoldingResult, ...]


def validate_risk_score(risk_score: int) -> None:
    if isinstance(risk_score, bool) or not isinstance(risk_score, int) or not 1 <= risk_score <= 5:
        raise ValueError("risk_score must be an integer from 1 (lowest) to 5 (highest).")


def eligible_instruments(
    instruments: list[InvestmentInstrument], risk_score: int
) -> tuple[InvestmentInstrument, ...]:
    """Return instruments whose user-assigned risk grade is within the limit."""
    validate_risk_score(risk_score)
    _validate_universe(instruments)
    return tuple(item for item in instruments if item.risk_score <= risk_score)


def load_instrument_universe(path: str | Path) -> tuple[InvestmentInstrument, ...]:
    """Load a JSON list of user-curated ETF and stock assumptions."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Instrument universe JSON must contain a list of instruments.")
    instrument_records = []
    for item in raw:
        record = dict(item)
        metrics = record.get("historical_metrics")
        if metrics is not None:
            record["historical_metrics"] = HistoricalMetrics(**metrics)
        instrument_records.append(InvestmentInstrument(**record))
    instruments = tuple(instrument_records)
    _validate_universe(list(instruments))
    return instruments


def _validate_universe(instruments: list[InvestmentInstrument]) -> None:
    if not instruments:
        raise ValueError("At least one instrument is required.")
    if not all(isinstance(item, InvestmentInstrument) for item in instruments):
        raise TypeError("instruments must contain InvestmentInstrument values.")
    symbols = [item.symbol.upper() for item in instruments]
    if len(symbols) != len(set(symbols)):
        raise ValueError("Instrument symbols must be unique, ignoring case.")


def simulate_instrument_portfolio(
    instruments: list[InvestmentInstrument],
    allocations: dict[str, float],
    investment_amount: float,
    risk_score: int,
    annual_return_scenarios: dict[str, float] | None = None,
) -> InstrumentPortfolioResult:
    """Project a one-year portfolio using selected securities and fixed returns.

    Allocations are fractions that must sum to 1.0. Each selected instrument's
    ordinal risk grade must be no greater than the investor's selected score.
    """
    validate_risk_score(risk_score)
    _validate_universe(instruments)
    if not isfinite(investment_amount) or investment_amount <= 0:
        raise ValueError("investment_amount must be a finite positive number.")
    if not allocations:
        raise ValueError("Select at least one instrument allocation.")

    by_symbol = {item.symbol.upper(): item for item in instruments}
    normalized: dict[str, float] = {}
    for symbol, allocation in allocations.items():
        key = symbol.upper()
        if key not in by_symbol:
            raise ValueError(f"Unknown instrument symbol: {symbol}.")
        if key in normalized:
            raise ValueError("An instrument may only be allocated once.")
        if not isfinite(allocation) or allocation <= 0:
            raise ValueError("Each allocation must be a finite positive fraction.")
        instrument = by_symbol[key]
        if instrument.risk_score > risk_score:
            raise ValueError(
                f"{instrument.symbol} risk grade {instrument.risk_score} exceeds "
                f"the selected risk score {risk_score}."
            )
        normalized[key] = allocation
    if abs(sum(normalized.values()) - 1.0) > 1e-9:
        raise ValueError("Allocations must sum to 1.0.")

    overrides: dict[str, float] = {}
    for symbol, rate in (annual_return_scenarios or {}).items():
        key = symbol.upper()
        if key not in by_symbol:
            raise ValueError(f"Return assumption references unknown symbol: {symbol}.")
        if key in overrides:
            raise ValueError("Return assumptions may only specify each symbol once.")
        if not isfinite(rate) or rate <= -1:
            raise ValueError(
                "Return assumptions must be finite and greater than -1.0."
            )
        overrides[key] = rate

    holdings = []
    for key, allocation in normalized.items():
        item = by_symbol[key]
        return_scenario = overrides.get(key, item.annual_return_scenario)
        if return_scenario is None:
            raise ValueError(
                f"No one-year return scenario supplied for {item.symbol}. "
                "Pass annual_return_scenarios or set it in the catalog."
            )
        amount = investment_amount * allocation
        gain = amount * return_scenario
        holdings.append(InstrumentHoldingResult(
            symbol=item.symbol,
            name=item.name,
            instrument_type=item.instrument_type,
            risk_score=item.risk_score,
            allocation=allocation,
            invested_amount=round(amount, 2),
            annual_return_scenario=return_scenario,
            projected_gain=round(gain, 2),
            projected_ending_value=round(amount + gain, 2),
            asset_class=item.asset_class,
        ))
    invested = round(sum(item.invested_amount for item in holdings), 2)
    gain = round(sum(item.projected_gain for item in holdings), 2)
    ending = round(invested + gain, 2)
    return InstrumentPortfolioResult(
        investor_risk_score=risk_score,
        invested_amount=invested,
        projected_gain=gain,
        projected_ending_value=ending,
        weighted_return_scenario=round(gain / invested, 6),
        holdings=tuple(holdings),
    )

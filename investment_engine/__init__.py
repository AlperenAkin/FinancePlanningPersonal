"""One-year investment account simulation package."""

from investment_engine.models import (
    AccountType,
    AccountYearInput,
    NonRegisteredAssetYearInput,
)
from investment_engine.planner_inputs import (
    GoalType,
    InvestmentGoal,
    PlannerPreferences,
    RISK_PROFILE_DESCRIPTIONS,
    RiskTolerance,
)
from investment_engine.instruments import (
    InstrumentHoldingResult,
    InstrumentPortfolioResult,
    InstrumentType,
    InvestmentInstrument,
    eligible_instruments,
    load_instrument_universe,
    simulate_instrument_portfolio,
)
from investment_engine.market_history import (
    HistoricalMetrics,
    MonthlyPrice,
    calculate_historical_metrics,
)
from investment_engine.simulation import (
    AccountYearResult,
    AnnualPortfolioResult,
    NonRegisteredAssetYearResult,
    NonRegisteredYearResult,
    simulate_non_registered_assets,
    simulate_year,
)
from investment_engine.tfsa_forecast import (
    TFSAForecast,
    forecast_tfsa_from_history,
)

__all__ = [
    "AccountType",
    "AccountYearInput",
    "NonRegisteredAssetYearInput",
    "RiskTolerance",
    "RISK_PROFILE_DESCRIPTIONS",
    "GoalType",
    "InvestmentGoal",
    "PlannerPreferences",
    "InstrumentType",
    "InvestmentInstrument",
    "InstrumentHoldingResult",
    "InstrumentPortfolioResult",
    "eligible_instruments",
    "load_instrument_universe",
    "simulate_instrument_portfolio",
    "MonthlyPrice",
    "HistoricalMetrics",
    "calculate_historical_metrics",
    "AccountYearResult",
    "AnnualPortfolioResult",
    "NonRegisteredAssetYearResult",
    "NonRegisteredYearResult",
    "simulate_non_registered_assets",
    "simulate_year",
    "TFSAForecast",
    "forecast_tfsa_from_history",
]

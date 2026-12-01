"""Sequential combined contribution planning and account ETF allocation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from investment_engine import InvestmentInstrument
from investment_engine.instruments import validate_risk_score
from optimizer.combined import CombinedCase, CombinedEvaluation, CombinedSearchResult, MarketSeedInputs, evolve_combined
from optimizer.tfsa_allocation import ETFAllocationSearchResult, optimize_etf_allocations


@dataclass(frozen=True)
class AccountPortfolioPlan:
    account_type: str
    contribution: float
    portfolio: ETFAllocationSearchResult


@dataclass(frozen=True)
class CombinedAccountPortfolioResult:
    selected_plan_name: str
    selected_plan: CombinedEvaluation
    combined_search: CombinedSearchResult
    account_portfolios: tuple[AccountPortfolioPlan, ...]


def optimize_combined_account_portfolios(
    case: CombinedCase,
    instruments: list[InvestmentInstrument] | tuple[InvestmentInstrument, ...],
    *,
    price_history_csv: str | Path,
    combined_search_result: CombinedSearchResult | None = None,
    risk_score: int,
    account_risk_scores: dict[str, int] | None = None,
    currency: str,
    selected_plan: str = "best_projected_gain",
    population_size: int = 48,
    generations: int = 24,
    seed: int = 42,
    investment_seed_population: int = 20,
    investment_seed_generations: int = 10,
    lookback_months: int = 60,
    simulations: int = 2_000,
    portfolio_population_size: int = 32,
    portfolio_generations: int = 30,
    optimize_sale_fraction: bool = True,
) -> CombinedAccountPortfolioResult:
    """Choose account contributions, then optimize ETFs within each funded account.

    The account-level NSGA-II chooses contribution dollars. A separate ETF
    NSGA-II then explores security weights for each funded registered account.
    An RESP search invests the personal contribution plus its modeled grant.
    """
    if selected_plan not in {"best_tax", "best_projected_gain"}:
        raise ValueError("selected_plan must be 'best_tax' or 'best_projected_gain'.")
    account_risk_scores = account_risk_scores or {}
    unknown_accounts = set(account_risk_scores) - {"RRSP", "FHSA", "TFSA", "RESP"}
    if unknown_accounts:
        raise ValueError("Unknown account risk score key(s): " + ", ".join(sorted(unknown_accounts)))
    validate_risk_score(risk_score)
    for account_score in account_risk_scores.values():
        validate_risk_score(account_score)
    combined = combined_search_result or evolve_combined(
        case,
        population_size=population_size,
        generations=generations,
        seed=seed,
        investment_seed_population=investment_seed_population,
        investment_seed_generations=investment_seed_generations,
        optimize_sale_fraction=optimize_sale_fraction,
        market_seed_inputs=MarketSeedInputs(
            tuple(instruments), price_history_csv, currency, risk_score,
            account_risk_scores, lookback_months,
            min(simulations, 200), 8, 4,
        ),
    )
    plan = combined.best_tax if selected_plan == "best_tax" else combined.best_value
    account_amounts = (
        ("RRSP", plan.action.rrsp_contribution + plan.action.workplace_contribution
         + plan.investment_events.get("workplace_employer_match", 0.0)),
        ("FHSA", plan.action.fhsa_contribution),
        ("TFSA", plan.action.tfsa_contribution),
        ("RESP", plan.action.resp_contribution),
    )
    portfolios = []
    for account_type, amount in account_amounts:
        if amount <= 0:
            continue
        grant = plan.investment_events["resp_basic_grant"] if account_type == "RESP" else 0.0
        portfolio = optimize_etf_allocations(
            instruments,
            investment_amount=amount + grant,
            risk_score=account_risk_scores.get(account_type, risk_score),
            currency=currency,
            price_history_csv=price_history_csv,
            lookback_months=lookback_months,
            simulations=simulations,
            population_size=portfolio_population_size,
            generations=portfolio_generations,
            # Use the same sampled paths across wrappers so account comparisons
            # aren't confounded by different bootstrap draws.
            seed=seed + 1,
        )
        portfolios.append(AccountPortfolioPlan(account_type, amount, portfolio))
    return CombinedAccountPortfolioResult(selected_plan, plan, combined, tuple(portfolios))

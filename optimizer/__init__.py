"""Multi-objective plan search and investment/tax coordination."""

from optimizer.planning import (
    OneYearPlanningCase,
    PlanDecision,
    PlanEvaluation,
    evaluate_plan,
    nsga2,
)
from optimizer.tax_actions import (
    TaxAction, TaxActionCase, TaxActionResult, TaxSearchResult,
    evaluate_tax_action, evolve_tax_actions,
)
from optimizer.combined import (
    CombinedAction, CombinedCase, CombinedEvaluation, CombinedSearchResult, MarketSeedInputs,
    evaluate_combined_plan, evolve_combined,
)
from optimizer.persona_tax import PersonaInputs
from optimizer.tfsa_allocation import (
    ETFAllocation, ETFAllocationSearchResult, optimize_etf_allocations,
    TFSAAllocation, TFSAAllocationSearchResult, optimize_tfsa_allocations,
)
from optimizer.account_portfolios import (
    AccountPortfolioPlan, CombinedAccountPortfolioResult,
    optimize_combined_account_portfolios,
)

__all__ = [
    "OneYearPlanningCase",
    "PlanDecision",
    "PlanEvaluation",
    "evaluate_plan",
    "nsga2",
    "TaxAction", "TaxActionCase", "TaxActionResult", "TaxSearchResult",
    "evaluate_tax_action", "evolve_tax_actions",
    "CombinedAction", "CombinedCase", "CombinedEvaluation", "CombinedSearchResult", "MarketSeedInputs",
    "evaluate_combined_plan", "evolve_combined",
    "PersonaInputs",
    "TFSAAllocation", "TFSAAllocationSearchResult", "optimize_tfsa_allocations",
    "ETFAllocation", "ETFAllocationSearchResult", "optimize_etf_allocations",
    "AccountPortfolioPlan", "CombinedAccountPortfolioResult",
    "optimize_combined_account_portfolios",
]

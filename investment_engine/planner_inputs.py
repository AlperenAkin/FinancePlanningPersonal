"""User preference models for a later financial-planning optimizer.

These inputs describe priorities. They do not alter the investment simulation
or imply that a risk profile is suitable for any particular person.
"""

from dataclasses import dataclass
from enum import Enum
from math import isfinite


class RiskTolerance(str, Enum):
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    GROWTH = "growth"


RISK_PROFILE_DESCRIPTIONS = {
    RiskTolerance.CONSERVATIVE: "Prioritize capital preservation and lower portfolio fluctuation.",
    RiskTolerance.BALANCED: "Balance capital preservation, income, and portfolio growth.",
    RiskTolerance.GROWTH: "Prioritize portfolio growth while accepting larger fluctuations.",
}


class GoalType(str, Enum):
    PRESERVE_CAPITAL = "preserve_capital"
    GROW_WEALTH = "grow_wealth"
    GENERATE_INCOME = "generate_income"
    REACH_TARGET_BALANCE = "reach_target_balance"
    MINIMIZE_TAX = "minimize_tax"


@dataclass(frozen=True)
class InvestmentGoal:
    """One selected goal, optionally with a target and planning horizon.

    Priority is an ordinal from 1 (highest) to 5 (lowest). Target amounts are
    required for income and balance goals and are expressed in currency units.
    """

    goal_type: GoalType
    priority: int = 3
    target_amount: float | None = None
    horizon_years: int = 1

    def __post_init__(self) -> None:
        try:
            goal_type = GoalType(self.goal_type)
        except ValueError as error:
            raise ValueError(
                "Unsupported goal type. Choose from the GoalType options."
            ) from error
        object.__setattr__(self, "goal_type", goal_type)

        if not isinstance(self.priority, int) or not 1 <= self.priority <= 5:
            raise ValueError("priority must be an integer from 1 (highest) to 5 (lowest).")
        if not isinstance(self.horizon_years, int) or self.horizon_years < 1:
            raise ValueError("horizon_years must be a positive integer.")

        target_required = goal_type in {
            GoalType.GENERATE_INCOME,
            GoalType.REACH_TARGET_BALANCE,
        }
        if target_required and self.target_amount is None:
            raise ValueError(f"{goal_type.value} requires a target_amount.")
        if not target_required and self.target_amount is not None:
            raise ValueError(f"{goal_type.value} does not use target_amount.")
        if self.target_amount is not None and (
            not isfinite(self.target_amount) or self.target_amount <= 0
        ):
            raise ValueError("target_amount must be a finite positive number.")


@dataclass(frozen=True)
class PlannerPreferences:
    """User-selected preferences for plan generation and evaluation.

    ``risk_score`` is an ordinal preference from 1 (lowest) to 5 (highest).
    When omitted, it is derived from the legacy qualitative risk tolerance.
    """

    risk_tolerance: RiskTolerance
    goals: tuple[InvestmentGoal, ...]
    risk_score: int | None = None

    def __post_init__(self) -> None:
        try:
            risk_tolerance = RiskTolerance(self.risk_tolerance)
        except ValueError as error:
            raise ValueError(
                "risk_tolerance must be conservative, balanced, or growth."
            ) from error
        object.__setattr__(self, "risk_tolerance", risk_tolerance)

        if self.risk_score is None:
            risk_score = {
                RiskTolerance.CONSERVATIVE: 1,
                RiskTolerance.BALANCED: 3,
                RiskTolerance.GROWTH: 5,
            }[risk_tolerance]
        else:
            risk_score = self.risk_score
        if isinstance(risk_score, bool) or not isinstance(risk_score, int) or not 1 <= risk_score <= 5:
            raise ValueError("risk_score must be an integer from 1 (lowest) to 5 (highest).")
        object.__setattr__(self, "risk_score", risk_score)

        goals = tuple(self.goals)
        if not goals:
            raise ValueError("Select at least one investment goal.")
        if not all(isinstance(goal, InvestmentGoal) for goal in goals):
            raise TypeError("goals must contain InvestmentGoal values.")
        goal_types = [goal.goal_type for goal in goals]
        if len(goal_types) != len(set(goal_types)):
            raise ValueError("Each goal type may be selected only once.")
        object.__setattr__(self, "goals", goals)

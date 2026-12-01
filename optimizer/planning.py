"""Coordinator and NSGA-II optimizer for a one-year contribution allocation.

This is a research prototype. It optimizes current-year tax and year-end
portfolio value under one deterministic return scenario; it does not model
multi-year risk, account contribution room, or the tax liability deferred in
registered accounts.
"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

from investment_engine.models import AccountType, AccountYearInput, NonRegisteredAssetYearInput
from investment_engine.simulation import simulate_non_registered_assets, simulate_year
from tax_engine import TaxableEvents, calculate_tax_from_events
from tax_engine.data_loader import load_tax_data


@dataclass(frozen=True)
class OneYearPlanningCase:
    tax_year: int
    province: str
    ordinary_income: float
    contribution_budget: float
    tfsa_opening_balance: float
    rrsp_opening_balance: float
    non_registered_opening_value: float
    non_registered_opening_acb: float
    tfsa_return: float
    rrsp_return: float
    non_registered_price_return: float
    non_registered_interest_rate: float = 0.0
    non_registered_sale_fraction: float = 0.25

    def __post_init__(self) -> None:
        for name in (
            "ordinary_income", "contribution_budget", "tfsa_opening_balance",
            "rrsp_opening_balance", "non_registered_opening_value",
            "non_registered_opening_acb", "non_registered_interest_rate",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be non-negative.")
        for name in ("tfsa_return", "rrsp_return", "non_registered_price_return"):
            if getattr(self, name) <= -1:
                raise ValueError(f"{name} must be greater than -1.0.")
        if not 0 <= self.non_registered_sale_fraction <= 1:
            raise ValueError("non_registered_sale_fraction must be between 0 and 1.")
        if self.province not in ("ON", "QC"):
            raise ValueError("Supported provinces: ON, QC")


@dataclass(frozen=True)
class PlanDecision:
    """Genome: TFSA and RRSP budget shares; remainder goes non-registered."""

    tfsa_share: float
    rrsp_share: float
    rrsp_deduction_share: float

    def __post_init__(self) -> None:
        if any(not 0 <= value <= 1 for value in (
            self.tfsa_share, self.rrsp_share, self.rrsp_deduction_share
        )):
            raise ValueError("Decision shares must be between 0 and 1.")
        if self.tfsa_share + self.rrsp_share > 1:
            raise ValueError("TFSA and RRSP shares cannot exceed the budget.")


@dataclass(frozen=True)
class PlanEvaluation:
    decision: PlanDecision
    tfsa_contribution: float
    rrsp_contribution: float
    non_registered_contribution: float
    rrsp_deduction_claimed: float
    ending_portfolio_value: float
    tax_payable: float
    after_tax_value: float
    tax_result: dict

    @property
    def objectives(self) -> tuple[float, float]:
        """Minimize current tax and maximize gross year-end portfolio value."""
        return self.tax_payable, -self.ending_portfolio_value


def evaluate_plan(case: OneYearPlanningCase, decision: PlanDecision) -> PlanEvaluation:
    """Run investment and tax engines for one candidate plan."""
    budget = case.contribution_budget
    tfsa = round(budget * decision.tfsa_share, 2)
    rrsp = round(budget * decision.rrsp_share, 2)
    non_registered = round(budget - tfsa - rrsp, 2)
    nonreg = simulate_non_registered_assets([
        NonRegisteredAssetYearInput(
            "plan-nonreg", case.non_registered_opening_value,
            case.non_registered_opening_acb,
            purchase_amount=non_registered,
            annual_price_return=case.non_registered_price_return,
            sale_fraction=case.non_registered_sale_fraction,
            interest_income=(case.non_registered_opening_value + non_registered)
            * case.non_registered_interest_rate,
        )
    ])
    inclusion_rate = load_tax_data("federal", case.tax_year)["capital_gains_inclusion_rate"]
    taxable_gains = round(max(0.0, nonreg.realized_capital_gains - nonreg.realized_capital_losses)
                          * inclusion_rate, 2)
    income_before_deduction = case.ordinary_income + nonreg.interest_income + taxable_gains
    # A proposed contribution may exceed income; only the claim needs this cap.
    deduction = min(round(rrsp * decision.rrsp_deduction_share, 2), income_before_deduction)
    portfolio = simulate_year([
        AccountYearInput("plan-tfsa", AccountType.TFSA,
                         case.tfsa_opening_balance, contribution=tfsa,
                         annual_return=case.tfsa_return),
        AccountYearInput("plan-rrsp", AccountType.RRSP,
                         case.rrsp_opening_balance, contribution=rrsp,
                         annual_return=case.rrsp_return,
                         rrsp_deduction_claimed=deduction),
    ])
    tax = calculate_tax_from_events(
        TaxableEvents(
            ordinary_income=case.ordinary_income,
            interest_income=nonreg.interest_income,
            realized_capital_gains=nonreg.realized_capital_gains,
            realized_capital_losses=nonreg.realized_capital_losses,
            rrsp_deduction=deduction,
        ),
        province=case.province,
        year=case.tax_year,
    )
    ending = round(portfolio.closing_total + nonreg.ending_value, 2)
    tax_payable = tax["combined_tax_payable"]
    return PlanEvaluation(
        decision, tfsa, rrsp, non_registered, deduction,
        ending, tax_payable, round(ending - tax_payable, 2), tax,
    )


def _dominates(left: PlanEvaluation, right: PlanEvaluation) -> bool:
    a, b = left.objectives, right.objectives
    return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))


def _fronts(population: list[PlanEvaluation]) -> list[list[PlanEvaluation]]:
    dominates: dict[int, list[int]] = {i: [] for i in range(len(population))}
    count = [0] * len(population)
    first: list[int] = []
    for i, candidate in enumerate(population):
        for j, other in enumerate(population):
            if i == j:
                continue
            if _dominates(candidate, other):
                dominates[i].append(j)
            elif _dominates(other, candidate):
                count[i] += 1
        if count[i] == 0:
            first.append(i)
    fronts: list[list[PlanEvaluation]] = []
    current = first
    while current:
        fronts.append([population[i] for i in current])
        next_front: list[int] = []
        for i in current:
            for j in dominates[i]:
                count[j] -= 1
                if count[j] == 0:
                    next_front.append(j)
        current = next_front
    return fronts


def _crowding(front: list[PlanEvaluation]) -> dict[int, float]:
    distances = {i: 0.0 for i in range(len(front))}
    if len(front) <= 2:
        return {i: float("inf") for i in range(len(front))}
    for objective in range(2):
        ordered = sorted(range(len(front)), key=lambda i: front[i].objectives[objective])
        distances[ordered[0]] = distances[ordered[-1]] = float("inf")
        low = front[ordered[0]].objectives[objective]
        high = front[ordered[-1]].objectives[objective]
        if high == low:
            continue
        for position in range(1, len(ordered) - 1):
            idx = ordered[position]
            if distances[idx] != float("inf"):
                distances[idx] += (
                    front[ordered[position + 1]].objectives[objective]
                    - front[ordered[position - 1]].objectives[objective]
                ) / (high - low)
    return distances


def nsga2(
    case: OneYearPlanningCase,
    population_size: int = 40,
    generations: int = 50,
    seed: int = 42,
) -> list[PlanEvaluation]:
    """Return the final non-dominated set for the two current-year objectives."""
    if population_size < 4 or generations < 1:
        raise ValueError("population_size must be >= 4 and generations >= 1.")
    rng = Random(seed)

    def random_decision() -> PlanDecision:
        tfsa_share = rng.random()
        rrsp_share = rng.random() * (1.0 - tfsa_share)
        return PlanDecision(tfsa_share, rrsp_share, rng.random())

    def evaluate(decisions: list[PlanDecision]) -> list[PlanEvaluation]:
        return [evaluate_plan(case, decision) for decision in decisions]

    def select(population: list[PlanEvaluation]) -> list[PlanEvaluation]:
        selected: list[PlanEvaluation] = []
        for front in _fronts(population):
            if len(selected) + len(front) <= population_size:
                selected.extend(front)
            else:
                crowd = _crowding(front)
                selected.extend(
                    item for _, item in sorted(
                        enumerate(front), key=lambda pair: crowd[pair[0]], reverse=True
                    )[:population_size - len(selected)]
                )
                break
        return selected

    def tournament(population: list[PlanEvaluation]) -> PlanEvaluation:
        choices = rng.sample(population, 2)
        if _dominates(choices[0], choices[1]):
            return choices[0]
        if _dominates(choices[1], choices[0]):
            return choices[1]
        return rng.choice(choices)

    population = evaluate([random_decision() for _ in range(population_size)])
    for _ in range(generations):
        children: list[PlanDecision] = []
        while len(children) < population_size:
            first = tournament(population).decision
            second = tournament(population).decision
            genes_a = [first.tfsa_share, first.rrsp_share, first.rrsp_deduction_share]
            genes_b = [second.tfsa_share, second.rrsp_share, second.rrsp_deduction_share]
            child_genes = []
            for a, b in zip(genes_a, genes_b):
                if rng.random() < 0.9:
                    alpha = rng.random()
                    value = alpha * a + (1 - alpha) * b
                else:
                    value = a
                if rng.random() < 0.15:
                    value += rng.gauss(0, 0.12)
                child_genes.append(min(1.0, max(0.0, value)))
            tfsa_share, rrsp_share, deduction_share = child_genes
            if tfsa_share + rrsp_share > 1:
                tfsa_share = tfsa_share / (tfsa_share + rrsp_share)
                rrsp_share = 1.0 - tfsa_share
            children.append(PlanDecision(tfsa_share, rrsp_share, deduction_share))
        population = select(population + evaluate(children))
    return _fronts(population)[0]

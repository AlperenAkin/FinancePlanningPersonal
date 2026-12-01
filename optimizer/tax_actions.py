"""Constrained evolutionary search for supported current-year Ontario tax actions.

Loss balances are already adjusted to *taxable* dollars for the selected year.
Contributions are transfers into assets, not expenses or investment profit.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from random import Random

from tax_engine import TaxableEvents, calculate_tax_from_events


@dataclass(frozen=True)
class TaxActionCase:
    year: int
    province: str
    ordinary_income: float
    interest_income: float
    realized_capital_gains: float
    rrsp_room: float
    fhsa_room: float
    prior_loss_balance: float
    available_cash: float
    fhsa_eligible: bool = False
    step: float = 500.0
    rrsp_return: float = 0.0
    fhsa_return: float = 0.0

    def __post_init__(self) -> None:
        if self.province != "ON":
            raise ValueError("This tax-action search currently supports Ontario only.")
        for name in ("ordinary_income", "interest_income", "realized_capital_gains",
                     "rrsp_room", "fhsa_room", "prior_loss_balance", "available_cash", "step"):
            value = getattr(self, name)
            if not isfinite(value) or value < 0 or (name == "step" and value == 0):
                raise ValueError(f"{name} must be a finite positive amount (zero allowed except step).")
        if not isinstance(self.fhsa_eligible, bool):
            raise ValueError("fhsa_eligible must be explicitly true or false.")
        for name in ("rrsp_return", "fhsa_return"):
            value = getattr(self, name)
            if not isfinite(value) or value <= -1:
                raise ValueError(f"{name} must be finite and greater than -1.")


@dataclass(frozen=True, order=True)
class TaxAction:
    rrsp_contribution: float
    fhsa_contribution: float
    prior_losses_used: float


@dataclass(frozen=True)
class TaxActionResult:
    action: TaxAction
    tax: dict
    tax_savings: float
    cash_remaining: float
    projected_year_end_value_before_withdrawal_tax: float
    projected_gain_before_withdrawal_tax: float


@dataclass(frozen=True)
class TaxSearchResult:
    baseline_tax: dict
    best: TaxActionResult
    best_projected_value: TaxActionResult
    pareto: tuple[TaxActionResult, ...]
    evaluations: tuple[TaxActionResult, ...]


def _baseline_events(case: TaxActionCase, action: TaxAction) -> TaxableEvents:
    return TaxableEvents(
        ordinary_income=case.ordinary_income,
        interest_income=case.interest_income,
        realized_capital_gains=case.realized_capital_gains,
        rrsp_deduction=action.rrsp_contribution,
        fhsa_deduction=action.fhsa_contribution,
        prior_year_net_capital_loss_deduction=action.prior_losses_used,
    )


def evaluate_tax_action(case: TaxActionCase, action: TaxAction, baseline_tax: dict | None = None) -> TaxActionResult:
    """Reject infeasible actions and return their tax and liquidity outcomes."""
    amounts = (action.rrsp_contribution, action.fhsa_contribution, action.prior_losses_used)
    if any(not isfinite(x) or x < 0 for x in amounts):
        raise ValueError("Action amounts must be finite and non-negative.")
    if action.rrsp_contribution > case.rrsp_room or action.fhsa_contribution > case.fhsa_room:
        raise ValueError("Contribution exceeds available account room.")
    if action.fhsa_contribution and not case.fhsa_eligible:
        raise ValueError("FHSA contribution requires confirmed eligibility.")
    if action.rrsp_contribution + action.fhsa_contribution > case.available_cash + 1e-8:
        raise ValueError("Contributions exceed available cash.")
    if action.prior_losses_used > case.prior_loss_balance:
        raise ValueError("Loss use exceeds adjusted prior-year loss balance.")
    if action.rrsp_contribution + action.fhsa_contribution > case.ordinary_income + case.interest_income:
        raise ValueError("Deductions exceed non-capital income in this model.")
    if baseline_tax is None:
        baseline_tax = calculate_tax_from_events(_baseline_events(case, TaxAction(0, 0, 0)), case.province, case.year)
    # The tax engine validates that loss use does not exceed taxable gains.
    tax = calculate_tax_from_events(_baseline_events(case, action), case.province, case.year)
    savings = round(baseline_tax["combined_tax_payable"] - tax["combined_tax_payable"], 2)
    cash = round(case.available_cash - action.rrsp_contribution - action.fhsa_contribution, 2)
    value = round(
        cash + savings
        + action.rrsp_contribution * (1 + case.rrsp_return)
        + action.fhsa_contribution * (1 + case.fhsa_return), 2,
    )
    return TaxActionResult(
        action, tax, savings, cash, value, round(value - case.available_cash, 2),
    )


def evolve_tax_actions(case: TaxActionCase, population_size: int = 64, generations: int = 80,
                       seed: int = 42) -> TaxSearchResult:
    """Seeded integer NSGA-II search with tax, value and liquidity objectives.

    Best means lowest current-year tax. Best projected value uses the supplied
    one-year return assumptions. Pareto plans trade off both with cash left.
    """
    if population_size < 4 or generations < 1:
        raise ValueError("population_size must be at least 4 and generations at least 1.")
    rng = Random(seed)
    baseline = calculate_tax_from_events(_baseline_events(case, TaxAction(0, 0, 0)), case.province, case.year)
    inclusion = baseline["capital_gains_inclusion_rate"]
    gain_limit = round(case.realized_capital_gains * inclusion, 2)
    caps = (
        int(case.rrsp_room // case.step),
        int((case.fhsa_room if case.fhsa_eligible else 0) // case.step),
        int(min(case.prior_loss_balance, gain_limit) // case.step),
    )
    cash_units = int(case.available_cash // case.step)
    income_units = int((case.ordinary_income + case.interest_income) // case.step)

    def repair(genes: tuple[int, int, int]) -> tuple[int, int, int]:
        values = [min(max(0, int(x)), cap) for x, cap in zip(genes, caps)]
        while values[0] + values[1] > min(cash_units, income_units):
            index = 0 if values[0] >= values[1] else 1
            values[index] -= 1
        return tuple(values)

    def score(genes: tuple[int, int, int]) -> TaxActionResult:
        action = TaxAction(*(round(g * case.step, 2) for g in genes))
        return evaluate_tax_action(case, action, baseline)

    def key(item: TaxActionResult) -> tuple[float, float, float]:
        return (item.tax["combined_tax_payable"],
                -item.projected_year_end_value_before_withdrawal_tax,
                -item.cash_remaining)

    def dominates(a: tuple[int, int, int], b: tuple[int, int, int]) -> bool:
        left, right = key(cache[a]), key(cache[b])
        return all(x <= y for x, y in zip(left, right)) and any(x < y for x, y in zip(left, right))

    def fronts(genes: list[tuple[int, int, int]]) -> list[list[tuple[int, int, int]]]:
        lower = {g: [] for g in genes}
        counts = {g: 0 for g in genes}
        for i, a in enumerate(genes):
            for b in genes[i + 1:]:
                if dominates(a, b):
                    lower[a].append(b)
                    counts[b] += 1
                elif dominates(b, a):
                    lower[b].append(a)
                    counts[a] += 1
        layers = []
        current = [g for g in genes if counts[g] == 0]
        while current:
            layers.append(current)
            following = []
            for a in current:
                for b in lower[a]:
                    counts[b] -= 1
                    if counts[b] == 0:
                        following.append(b)
            current = following
        return layers

    def crowding(layer: list[tuple[int, int, int]]) -> dict[tuple[int, int, int], float]:
        distance = {g: 0.0 for g in layer}
        if len(layer) <= 2:
            return {g: float("inf") for g in layer}
        for dimension in range(3):
            ordered = sorted(layer, key=lambda g: key(cache[g])[dimension])
            low, high = key(cache[ordered[0]])[dimension], key(cache[ordered[-1]])[dimension]
            distance[ordered[0]] = distance[ordered[-1]] = float("inf")
            if high > low:
                for i in range(1, len(ordered) - 1):
                    distance[ordered[i]] += (
                        key(cache[ordered[i + 1]])[dimension]
                        - key(cache[ordered[i - 1]])[dimension]
                    ) / (high - low)
        return distance

    def ranking(genes: list[tuple[int, int, int]]) -> dict[tuple[int, int, int], tuple[int, float]]:
        return {g: (rank, -distance) for rank, layer in enumerate(fronts(genes))
                for g, distance in crowding(layer).items()}

    # Boundaries ensure that doing nothing and using the available loss are explored.
    seeds = {(0, 0, 0), repair((caps[0], 0, caps[2])),
             repair((0, caps[1], caps[2])), repair((caps[0], caps[1], caps[2]))}
    attempts = 0
    while len(seeds) < population_size and attempts < population_size * 30:
        attempts += 1
        seeds.add(repair(tuple(rng.randint(0, cap) for cap in caps)))
    population = list(seeds)
    seen = set(population)
    cache = {genes: score(genes) for genes in population}

    for _ in range(generations):
        ranks = ranking(population)

        def tournament() -> tuple[int, int, int]:
            a, b = rng.sample(population, 2)
            return min((a, b), key=lambda g: (ranks[g], key(cache[g])))

        children: set[tuple[int, int, int]] = set()
        attempts = 0
        while len(children) < population_size and attempts < population_size * 20:
            attempts += 1
            a, b = tournament(), tournament()
            child = [rng.choice((x, y)) for x, y in zip(a, b)]
            for i in range(3):
                if rng.random() < 0.35:
                    child[i] += rng.choice((-3, -1, 1, 3))
            children.add(repair(tuple(child)))
        for genes in children:
            if genes not in cache:
                cache[genes] = score(genes)
                seen.add(genes)
        combined = list(set(population) | children)
        population = []
        for layer in fronts(combined):
            remaining = population_size - len(population)
            if remaining <= 0:
                break
            if len(layer) <= remaining:
                population.extend(layer)
            else:
                distances = crowding(layer)
                population.extend(sorted(layer, key=lambda g: (-distances[g], key(cache[g])))[:remaining])
                break

    all_results = [cache[genes] for genes in seen]
    best = min(all_results, key=lambda item: (item.tax["combined_tax_payable"],
                                              -item.projected_year_end_value_before_withdrawal_tax,
                                              -item.cash_remaining))
    best_value = min(all_results, key=lambda item: (
        -item.projected_year_end_value_before_withdrawal_tax,
        item.tax["combined_tax_payable"], -item.cash_remaining))
    pareto = tuple(sorted((cache[genes] for genes in fronts(list(seen))[0]), key=key))
    evaluations = tuple(sorted(all_results, key=lambda item: item.action))
    return TaxSearchResult(baseline, best, best_value, pareto, evaluations)

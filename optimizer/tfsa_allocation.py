"""NSGA-II search for risk-filtered one-year registered-account holdings."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from math import isfinite
from pathlib import Path
from random import Random

from investment_engine import InstrumentType, InvestmentInstrument, eligible_instruments


@dataclass(frozen=True)
class ETFAllocation:
    weights: tuple[tuple[str, float], ...]
    dollars: tuple[tuple[str, float], ...]
    median_ending_balance: float
    p5_ending_balance: float
    probability_of_loss: float

    @property
    def objectives(self) -> tuple[float, float]:
        # NSGA-II minimizes both objectives, so negate the balances to maximize.
        return (-self.median_ending_balance, -self.p5_ending_balance)


@dataclass(frozen=True)
class ETFAllocationSearchResult:
    risk_score: int
    currency: str
    investment_amount: float
    symbols: tuple[str, ...]
    lookback_start: str | None
    lookback_end: str | None
    simulations: int
    seed: int
    evaluations: int
    pareto: tuple[ETFAllocation, ...]
    skipped_reason: str | None = None


def optimize_etf_allocations(
    instruments: list[InvestmentInstrument] | tuple[InvestmentInstrument, ...],
    *,
    investment_amount: float,
    risk_score: int,
    currency: str,
    price_history_csv: str | Path,
    lookback_months: int = 60,
    simulations: int = 2_000,
    population_size: int = 32,
    generations: int = 30,
    seed: int = 42,
) -> ETFAllocationSearchResult:
    """Find non-dominated integer-percent ETF/GIC allocations for an account.

    The search maximizes median ending balance and 5th-percentile ending
    balance across shared historical bootstrap paths. Risk is controlled by
    limiting eligible instrument grades, not by assuming a risk score predicts
    the investor's behavior or risk capacity.
    """
    if not isfinite(investment_amount) or investment_amount <= 0:
        raise ValueError("investment_amount must be finite and positive.")
    if isinstance(lookback_months, bool) or not isinstance(lookback_months, int) or lookback_months < 1:
        raise ValueError("lookback_months must be a positive integer.")
    if isinstance(simulations, bool) or not isinstance(simulations, int) or simulations < 100:
        raise ValueError("simulations must be an integer of at least 100.")
    if isinstance(population_size, bool) or not isinstance(population_size, int) or population_size < 4:
        raise ValueError("population_size must be an integer of at least 4.")
    if isinstance(generations, bool) or not isinstance(generations, int) or generations < 1:
        raise ValueError("generations must be a positive integer.")
    target_currency = currency.strip().upper()
    if not target_currency:
        raise ValueError("currency must not be empty.")

    allowed = [item for item in eligible_instruments(list(instruments), risk_score)
               if item.instrument_type in {InstrumentType.ETF, InstrumentType.GIC}
               and item.currency and item.currency.upper() == target_currency]
    if not allowed:
        return ETFAllocationSearchResult(
            risk_score=risk_score, currency=target_currency,
            investment_amount=round(investment_amount, 2), symbols=(),
            lookback_start="", lookback_end="", simulations=simulations,
            seed=seed, evaluations=0, pareto=(),
            skipped_reason=f"No risk-eligible funds found for risk score {risk_score} in {target_currency}.",
        )
    symbols = tuple(sorted(item.symbol.upper() for item in allowed))
    by_symbol = {item.symbol.upper(): item for item in allowed}
    history_symbols = tuple(symbol for symbol in symbols
                            if by_symbol[symbol].instrument_type != InstrumentType.GIC)
    if history_symbols:
        dates, history_returns = _load_joint_returns(
            Path(price_history_csv), set(history_symbols), lookback_months
        )
    else:
        # A GIC uses its explicitly supplied fixed annual scenario and does
        # not require market-price history.
        dates, history_returns = [], [[]]
    history_index = {symbol: index for index, symbol in enumerate(history_symbols)}
    monthly_returns = []
    for history_row in history_returns:
        combined_row = []
        for symbol in symbols:
            instrument = by_symbol[symbol]
            if instrument.instrument_type == InstrumentType.GIC:
                rate = instrument.annual_return_scenario
                if rate is None:
                    raise ValueError(f"No fixed annual return scenario supplied for GIC {symbol}.")
                combined_row.append((1 + rate) ** (1 / 12) - 1)
            else:
                combined_row.append(history_row[history_index[symbol]])
        monthly_returns.append(combined_row)
    rng = Random(seed)
    # Shared return paths let the algorithm compare allocations on the same
    # random historical months, reducing noise in pairwise comparisons.
    paths = [[rng.randrange(len(monthly_returns)) for _ in range(12)] for _ in range(simulations)]

    def repair(genes: tuple[int, ...] | list[int]) -> tuple[int, ...]:
        values = [max(0, int(value)) for value in genes]
        total = sum(values)
        if total == 0:
            values[0] = 100
            return tuple(values)
        scaled = [value * 100 / total for value in values]
        rounded = [int(value) for value in scaled]
        remainder = 100 - sum(rounded)
        order = sorted(range(len(values)), key=lambda i: scaled[i] - rounded[i], reverse=True)
        for index in order[:remainder]:
            rounded[index] += 1
        return tuple(rounded)

    def evaluate(genes: tuple[int, ...]) -> ETFAllocation:
        ending = []
        for path in paths:
            balance = investment_amount
            for month_index in path:
                row = monthly_returns[month_index]
                monthly = sum(weight * row[index] for index, weight in enumerate(genes)) / 100
                balance *= 1 + monthly
            ending.append(balance)
        ordered = sorted(ending)
        return ETFAllocation(
            weights=tuple((symbol, genes[index] / 100) for index, symbol in enumerate(symbols)),
            dollars=tuple((symbol, round(investment_amount * genes[index] / 100, 2))
                          for index, symbol in enumerate(symbols)),
            median_ending_balance=round(_percentile(ordered, 0.50), 2),
            p5_ending_balance=round(_percentile(ordered, 0.05), 2),
            probability_of_loss=round(sum(value < investment_amount for value in ending) / len(ending), 6),
        )

    def dominates(left: tuple[int, ...], right: tuple[int, ...]) -> bool:
        a, b = evaluated[left].objectives, evaluated[right].objectives
        return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))

    def fronts(population: list[tuple[int, ...]]) -> list[list[tuple[int, ...]]]:
        beaten_by = {candidate: 0 for candidate in population}
        beats = {candidate: [] for candidate in population}
        for index, left in enumerate(population):
            for right in population[index + 1:]:
                if dominates(left, right):
                    beats[left].append(right)
                    beaten_by[right] += 1
                elif dominates(right, left):
                    beats[right].append(left)
                    beaten_by[left] += 1
        current = [candidate for candidate in population if beaten_by[candidate] == 0]
        result = []
        while current:
            result.append(current)
            following = []
            for candidate in current:
                for other in beats[candidate]:
                    beaten_by[other] -= 1
                    if beaten_by[other] == 0:
                        following.append(other)
            current = following
        return result

    def crowding(front: list[tuple[int, ...]]) -> dict[tuple[int, ...], float]:
        distances = {candidate: 0.0 for candidate in front}
        if len(front) <= 2:
            return {candidate: float("inf") for candidate in front}
        for objective in range(2):
            ordered = sorted(front, key=lambda candidate: evaluated[candidate].objectives[objective])
            low = evaluated[ordered[0]].objectives[objective]
            high = evaluated[ordered[-1]].objectives[objective]
            distances[ordered[0]] = distances[ordered[-1]] = float("inf")
            if high > low:
                for index in range(1, len(ordered) - 1):
                    distances[ordered[index]] += (
                        evaluated[ordered[index + 1]].objectives[objective]
                        - evaluated[ordered[index - 1]].objectives[objective]
                    ) / (high - low)
        return distances

    def select(candidates: list[tuple[int, ...]]) -> list[tuple[int, ...]]:
        selected = []
        for layer in fronts(candidates):
            slots = population_size - len(selected)
            if len(layer) <= slots:
                selected.extend(layer)
            else:
                distances = crowding(layer)
                selected.extend(sorted(layer, key=lambda item: (-distances[item], evaluated[item].objectives))[:slots])
                break
        return selected

    def random_composition() -> tuple[int, ...]:
        cuts = sorted(rng.sample(range(1, 100), len(symbols) - 1)) if len(symbols) > 1 else []
        points = [0, *cuts, 100]
        return tuple(points[i + 1] - points[i] for i in range(len(symbols)))

    population = ([(100,)] if len(symbols) == 1
                  else list({random_composition() for _ in range(population_size)}))
    while len(population) < population_size:
        population.append(tuple([100] + [0] * (len(symbols) - 1)))
    evaluated = {genes: evaluate(genes) for genes in population}
    seen = set(population)
    for _ in range(generations if len(symbols) > 1 else 0):
        ranked = {candidate: (rank, -distance)
                  for rank, layer in enumerate(fronts(population))
                  for candidate, distance in crowding(layer).items()}

        def tournament() -> tuple[int, ...]:
            left, right = rng.sample(population, 2)
            return min((left, right), key=lambda candidate: (ranked[candidate], evaluated[candidate].objectives))

        children = set()
        attempts = 0
        while len(children) < population_size and attempts < population_size * 30:
            attempts += 1
            first, second = tournament(), tournament()
            child = [rng.choice((a, b)) for a, b in zip(first, second)]
            if len(child) > 1 and rng.random() < 0.8:
                donor, receiver = rng.sample(range(len(child)), 2)
                shift = rng.randint(1, max(1, child[donor]))
                child[donor] -= shift
                child[receiver] += shift
            if len(child) > 1 and rng.random() < 0.25:
                donor, receiver = rng.sample(range(len(child)), 2)
                if child[donor] > 0:
                    child[donor] -= 1
                    child[receiver] += 1
            children.add(repair(child))
        for genes in children:
            if genes not in evaluated:
                evaluated[genes] = evaluate(genes)
        seen.update(children)
        population = select(list(set(population) | children))

    pareto_genes = fronts(list(seen))[0]
    pareto = tuple(sorted((evaluated[genes] for genes in pareto_genes),
                          key=lambda item: (item.median_ending_balance, item.p5_ending_balance)))
    return ETFAllocationSearchResult(
        risk_score=risk_score, currency=target_currency, investment_amount=round(investment_amount, 2),
        symbols=symbols,
        lookback_start=dates[0].isoformat() if dates else None,
        lookback_end=dates[-1].isoformat() if dates else None,
        simulations=simulations, seed=seed, evaluations=len(evaluated), pareto=pareto,
    )


def _load_joint_returns(path: Path, symbols: set[str], lookback_months: int):
    prices = {symbol: {} for symbol in symbols}
    with path.open("r", newline="", encoding="utf-8-sig") as input_file:
        reader = csv.DictReader(input_file)
        required = {"date", "symbol", "adjusted_close", "currency"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("Price CSV must have columns date,symbol,adjusted_close,currency.")
        for line, row in enumerate(reader, start=2):
            symbol = (row.get("symbol") or "").strip().upper()
            if symbol not in symbols:
                continue
            try:
                observed_date = date.fromisoformat(row["date"].strip())
                price = float(row["adjusted_close"])
            except (AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"Invalid price CSV data on line {line}: {error}") from error
            if not isfinite(price) or price <= 0:
                raise ValueError(f"Adjusted price on line {line} must be finite and positive.")
            if observed_date in prices[symbol]:
                raise ValueError(f"Duplicate {symbol} price for {observed_date.isoformat()}.")
            prices[symbol][observed_date] = price
    missing = sorted(symbol for symbol, levels in prices.items() if not levels)
    if missing:
        raise ValueError("No price history found for eligible market-priced holding(s): " + ", ".join(missing))
    shared = sorted(set.intersection(*(set(levels) for levels in prices.values())))
    if len(shared) < lookback_months + 1:
        raise ValueError(f"Need at least {lookback_months + 1} shared monthly prices; found {len(shared)}.")
    dates = shared[-(lookback_months + 1):]
    month_numbers = [value.year * 12 + value.month for value in dates]
    if any(right - left != 1 for left, right in zip(month_numbers, month_numbers[1:])):
        raise ValueError("Shared price history has missing calendar months in the lookback window.")
    rows = [[prices[symbol][dates[index + 1]] / prices[symbol][dates[index]] - 1
             for symbol in sorted(symbols)] for index in range(len(dates) - 1)]
    return dates, rows


def _percentile(sorted_values: list[float], percentile: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = position - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[upper] * fraction


# Backwards-compatible names from the initial TFSA-only prototype.
TFSAAllocation = ETFAllocation
TFSAAllocationSearchResult = ETFAllocationSearchResult
optimize_tfsa_allocations = optimize_etf_allocations

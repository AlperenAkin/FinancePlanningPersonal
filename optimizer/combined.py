"""Joint investment and current-year tax search using the existing engines.

The legacy investment NSGA-II can supply initial allocation candidates. Every
candidate, seeded or new, is re-evaluated by the same constrained coordinator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from random import Random
from pathlib import Path

from investment_engine import (
    AccountType, AccountYearInput, NonRegisteredAssetYearInput,
    simulate_non_registered_assets, simulate_year,
)
from optimizer.planning import OneYearPlanningCase, nsga2
from optimizer.tax_actions import TaxActionCase
from optimizer.persona_tax import PersonaInputs, persona_tax
from optimizer.tfsa_allocation import optimize_etf_allocations
from investment_engine import InvestmentInstrument
from tax_engine import TaxableEvents, calculate_tax_from_events


@dataclass(frozen=True)
class CombinedCase:
    tax: TaxActionCase
    tfsa_room: float
    tfsa_return: float
    non_registered_limit: float
    non_registered_price_return: float
    non_registered_interest_rate: float = 0.0
    non_registered_sale_fraction: float = 0.25
    minimum_cash_reserve: float = 0.0
    resp_room: float = 0.0
    resp_basic_grant_room: float = 0.0
    resp_return: float = 0.0
    persona: PersonaInputs = field(default_factory=PersonaInputs)

    def __post_init__(self) -> None:
        if not isinstance(self.tax, TaxActionCase):
            raise TypeError("tax must be a TaxActionCase.")
        for name in ("tfsa_room", "non_registered_limit", "non_registered_interest_rate",
                     "minimum_cash_reserve", "resp_room", "resp_basic_grant_room"):
            value = getattr(self, name)
            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative.")
        for name in ("tfsa_return", "non_registered_price_return", "resp_return"):
            value = getattr(self, name)
            if not isfinite(value) or value <= -1:
                raise ValueError(f"{name} must be finite and greater than -1.")
        if not 0 <= self.non_registered_sale_fraction <= 1:
            raise ValueError("non_registered_sale_fraction must be between 0 and 1.")
        if self.minimum_cash_reserve > self.tax.available_cash:
            raise ValueError("minimum_cash_reserve cannot exceed available_cash.")
        if self.resp_basic_grant_room > 1000:
            raise ValueError("resp_basic_grant_room cannot exceed $1,000 for one beneficiary.")
        if not isinstance(self.persona, PersonaInputs):
            raise TypeError("persona must be a PersonaInputs instance")
        if self.persona.kind != "general" and self.tax.year != 2025:
            raise ValueError("Persona engines currently require tax year 2025")
        if (self.persona.kind == "business_sole"
                and self.tax.ordinary_income < self.persona.business_profit):
            raise ValueError("ordinary_income must include the supplied sole-proprietor profit")


@dataclass(frozen=True, order=True)
class CombinedAction:
    rrsp_contribution: float
    fhsa_contribution: float
    tfsa_contribution: float
    non_registered_contribution: float
    prior_losses_used: float
    non_registered_sale_fraction: float | None = None
    resp_contribution: float = 0.0
    persona_decision: float = 0.0
    student_loan_interest_claim: float = 0.0
    tuition_recipient_choice: int = 0
    workplace_contribution: float = 0.0


@dataclass(frozen=True)
class CombinedEvaluation:
    action: CombinedAction
    tax: dict
    investment_events: dict
    tax_savings: float
    cash_remaining: float
    estimated_liquid_cash: float
    projected_year_end_value_before_withdrawal_tax: float
    projected_gain_before_withdrawal_tax: float

    @property
    def projected_gain_excluding_resp(self) -> float:
        return round(self.projected_gain_before_withdrawal_tax
                     - self.investment_events["resp_ending_balance"], 2)

    @property
    def objectives(self) -> tuple[float, float]:
        return (
            self.tax["combined_tax_payable"],
            -self.projected_gain_before_withdrawal_tax,
        )


@dataclass(frozen=True)
class CombinedGeneration:
    """Selected population at one point in the combined NSGA-II search."""

    number: int
    population: tuple[CombinedEvaluation, ...]


@dataclass(frozen=True)
class CombinedSearchResult:
    baseline_tax: dict
    best_tax: CombinedEvaluation
    best_value: CombinedEvaluation
    pareto: tuple[CombinedEvaluation, ...]
    evaluations: tuple[CombinedEvaluation, ...]
    investment_seed_count: int
    legacy_optimizer_evaluations: int
    generation_history: tuple[CombinedGeneration, ...] = ()
    investment_seed_source: str = "legacy_fixed_returns"
    market_seed_evaluations: int = 0


@dataclass(frozen=True)
class MarketSeedInputs:
    """Historical ETF/GIC scenarios used to inform contribution seeds."""

    instruments: tuple[InvestmentInstrument, ...]
    price_history_csv: str | Path
    currency: str
    risk_score: int
    account_risk_scores: dict[str, int] = field(default_factory=dict)
    lookback_months: int = 60
    simulations: int = 200
    population_size: int = 8
    generations: int = 4


def _baseline_tax(case: CombinedCase) -> dict:
    tax = case.tax
    return persona_tax(TaxableEvents(
        ordinary_income=tax.ordinary_income,
        interest_income=tax.interest_income,
        realized_capital_gains=tax.realized_capital_gains,
    ), tax.year, case.persona)


def evaluate_combined_plan(
    case: CombinedCase, action: CombinedAction, baseline_tax: dict | None = None,
) -> CombinedEvaluation:
    """Simulate accounts, send non-registered events to tax, then score a plan."""
    tax_case = case.tax
    match = (round(min(action.workplace_contribution * case.persona.workplace_match_rate,
                       case.persona.workplace_match_limit), 2)
             if case.persona.kind == "employee" else 0.0)
    amounts = (
        action.rrsp_contribution, action.fhsa_contribution,
        action.tfsa_contribution, action.non_registered_contribution,
        action.prior_losses_used, action.resp_contribution,
        action.workplace_contribution,
    )
    if any(not isfinite(x) or x < 0 for x in amounts):
        raise ValueError("Action amounts must be finite and non-negative.")
    if not isfinite(action.persona_decision) or action.persona_decision < 0:
        raise ValueError("Persona decision must be finite and non-negative.")
    if (not isfinite(action.student_loan_interest_claim)
            or action.student_loan_interest_claim < 0):
        raise ValueError("Student-loan interest claim must be finite and non-negative.")
    if action.rrsp_contribution > tax_case.rrsp_room:
        raise ValueError("RRSP contribution exceeds room.")
    if action.workplace_contribution > case.persona.workplace_contribution_limit:
        raise ValueError("Workplace contribution exceeds verified plan limit")
    if action.workplace_contribution and case.persona.kind != "employee":
        raise ValueError("Workplace contribution requires employee engine")
    if action.rrsp_contribution + action.workplace_contribution + match > tax_case.rrsp_room:
        raise ValueError("Combined RRSP and workplace contributions exceed room")
    if action.fhsa_contribution > tax_case.fhsa_room or (action.fhsa_contribution and not tax_case.fhsa_eligible):
        raise ValueError("FHSA contribution exceeds room or requires confirmed eligibility.")
    if action.tfsa_contribution > case.tfsa_room:
        raise ValueError("TFSA contribution exceeds room.")
    if action.non_registered_contribution > case.non_registered_limit:
        raise ValueError("Non-registered contribution exceeds the supplied limit.")
    if action.resp_contribution > case.resp_room:
        raise ValueError("RESP contribution exceeds the supplied room.")
    contribution_total = sum(amounts[:4]) + action.resp_contribution + action.workplace_contribution
    if contribution_total > tax_case.available_cash - case.minimum_cash_reserve + 1e-8:
        raise ValueError("Contributions would leave less than minimum_cash_reserve.")
    cca = action.persona_decision if case.persona.kind == "business_sole" else 0.0
    if (action.rrsp_contribution + action.fhsa_contribution
            + action.workplace_contribution > tax_case.ordinary_income + tax_case.interest_income - cca):
        raise ValueError("Registered deductions exceed non-capital income in this model.")
    if action.prior_losses_used > tax_case.prior_loss_balance:
        raise ValueError("Loss use exceeds adjusted prior-year loss balance.")

    sale_fraction = action.non_registered_sale_fraction
    if sale_fraction is None:
        sale_fraction = case.non_registered_sale_fraction
    if not 0 <= sale_fraction <= 1:
        raise ValueError("non_registered_sale_fraction must be between 0 and 1.")

    resp_grant = round(min(action.resp_contribution * 0.20, case.resp_basic_grant_room), 2)
    account_inputs = [
        AccountYearInput("combined-rrsp", AccountType.RRSP, 0,
                         contribution=action.rrsp_contribution + action.workplace_contribution + match,
                         annual_return=tax_case.rrsp_return,
                         rrsp_deduction_claimed=action.rrsp_contribution + action.workplace_contribution + match),
        AccountYearInput("combined-fhsa", AccountType.FHSA, 0,
                         contribution=action.fhsa_contribution,
                         annual_return=tax_case.fhsa_return),
        AccountYearInput("combined-tfsa", AccountType.TFSA, 0,
                         contribution=action.tfsa_contribution,
                         annual_return=case.tfsa_return),
    ]
    if action.resp_contribution > 0:
        account_inputs.append(AccountYearInput(
            "combined-resp", AccountType.RESP, 0,
            contribution=action.resp_contribution + resp_grant,
            annual_return=case.resp_return,
        ))
    accounts = simulate_year(account_inputs)
    nonreg = simulate_non_registered_assets([
        NonRegisteredAssetYearInput(
            "combined-nonreg", 0, 0,
            purchase_amount=action.non_registered_contribution,
            annual_price_return=case.non_registered_price_return,
            sale_fraction=sale_fraction,
            interest_income=action.non_registered_contribution * case.non_registered_interest_rate,
        ),
    ])
    if baseline_tax is None:
        baseline_tax = _baseline_tax(case)
    taxable_gain = round(max(0.0,
        tax_case.realized_capital_gains + nonreg.realized_capital_gains
        - nonreg.realized_capital_losses) * baseline_tax["capital_gains_inclusion_rate"], 2)
    if action.prior_losses_used > taxable_gain + 1e-8:
        raise ValueError("Prior-year loss use exceeds this plan's taxable capital gains.")
    tax = persona_tax(TaxableEvents(
        ordinary_income=tax_case.ordinary_income + match,
        interest_income=tax_case.interest_income + nonreg.interest_income,
        realized_capital_gains=tax_case.realized_capital_gains + nonreg.realized_capital_gains,
        realized_capital_losses=nonreg.realized_capital_losses,
        rrsp_deduction=accounts.rrsp_deduction_claimed,
        fhsa_deduction=action.fhsa_contribution,
        prior_year_net_capital_loss_deduction=action.prior_losses_used,
    ), tax_case.year, case.persona, action.persona_decision,
        action.student_loan_interest_claim, action.tuition_recipient_choice)
    savings = round(baseline_tax["combined_tax_payable"] - tax["combined_tax_payable"], 2)
    cash = round(tax_case.available_cash - contribution_total, 2)
    nonreg_cash = nonreg.assets[0].ending_cash
    owner_salary = action.persona_decision if case.persona.kind == "business_ccpc" else 0.0
    personal_savings = (round(baseline_tax["owner_personal_tax_payable"]
                              - tax["owner_personal_tax_payable"], 2)
                        if case.persona.kind == "business_ccpc" else savings)
    liquid = round(cash + nonreg_cash + personal_savings + owner_salary, 2)
    corporate_base = (case.persona.corporate_profit
                      - baseline_tax["corporation_tax_payable"]
                      if case.persona.kind == "business_ccpc" else 0.0)
    end_value = round(cash + accounts.closing_total + nonreg.ending_value
                      + savings + corporate_base, 2)
    closing_values = {account.account_type.value: account.closing_balance for account in accounts.accounts}
    return CombinedEvaluation(
        action, tax,
        {
            "account_closing_values": closing_values,
            "account_growth": accounts.investment_growth_total,
            "workplace_employer_match": match,
            "resp_basic_grant": resp_grant,
            "resp_ending_balance": closing_values.get("RESP", 0.0),
            "non_registered_ending_value": nonreg.ending_value,
            "non_registered_ending_cash": nonreg_cash,
            "non_registered_sale_fraction": sale_fraction,
            "non_registered_interest": nonreg.interest_income,
            "non_registered_realized_gains": nonreg.realized_capital_gains,
            "non_registered_realized_losses": nonreg.realized_capital_losses,
        },
        savings, cash, liquid, end_value,
        round(end_value - tax_case.available_cash - corporate_base, 2),
    )


def evolve_combined(
    case: CombinedCase, population_size: int = 48, generations: int = 24,
    seed: int = 42, use_investment_seeds: bool = True,
    investment_seed_population: int = 20,
    investment_seed_generations: int = 10,
    capture_history: bool = False,
    optimize_sale_fraction: bool = True,
    market_seed_inputs: MarketSeedInputs | None = None,
) -> CombinedSearchResult:
    """Search joint plans; optionally seed them from the legacy investment NSGA-II."""
    if population_size < 4 or generations < 1:
        raise ValueError("population_size must be >= 4 and generations >= 1.")
    if use_investment_seeds and (investment_seed_population < 4 or investment_seed_generations < 1):
        raise ValueError("Investment seed population must be >= 4 and generations >= 1.")
    rng = Random(seed)
    baseline = _baseline_tax(case)
    tax_case = case.tax
    step = tax_case.step
    cash_units = int((tax_case.available_cash - case.minimum_cash_reserve + 1e-8) // step)
    income_units = int((tax_case.ordinary_income + tax_case.interest_income) // step)
    inclusion = baseline["capital_gains_inclusion_rate"]
    caps = (
        int(tax_case.rrsp_room // step),
        int((tax_case.fhsa_room if tax_case.fhsa_eligible else 0) // step),
        int(case.tfsa_room // step),
        int(case.non_registered_limit // step),
        int(tax_case.prior_loss_balance // step),
    )
    sale_fractions = tuple(sorted({0.0, 0.25, 0.5, 0.75, 1.0,
                                   case.non_registered_sale_fraction}))
    initial_extra_genes = ()
    if optimize_sale_fraction:
        caps += (len(sale_fractions) - 1,)
        initial_extra_genes = (sale_fractions.index(case.non_registered_sale_fraction),)
    resp_cap = min(cash_units, int(case.resp_room // step))
    resp_index = None
    contribution_indices = (0, 1, 2, 3)
    if resp_cap > 0:
        resp_index = len(caps)
        contribution_indices += (len(caps),)
        caps += (resp_cap,)
        initial_extra_genes += (0,)
    persona_kind = case.persona.kind
    persona_cap_amount = {
        "general": 0.0,
        "student": min(5000.0, case.persona.tuition_current_year),
        "employee": case.persona.donation_receipts_available,
        "business_sole": case.persona.cca_claim_limit,
        "business_ccpc": case.persona.corporate_profit,
    }[persona_kind]
    persona_index = None
    if persona_kind != "general":
        persona_index = len(caps)
        caps += (int(persona_cap_amount // step),)
        initial_extra_genes += (0,)
    interest_index = recipient_index = None
    if persona_kind == "student":
        interest_index = len(caps)
        caps += (int(case.persona.student_loan_interest_available // step),)
        initial_extra_genes += (0,)
        if case.persona.tuition_alternate_recipient_income > 0:
            recipient_index = len(caps)
            caps += (1,)
            initial_extra_genes += (0,)
    workplace_index = None
    if persona_kind == "employee" and case.persona.workplace_match_rate > 0 and case.persona.workplace_match_limit > 0:
        workplace_index = len(caps)
        caps += (int(case.persona.workplace_contribution_limit // step),)
        initial_extra_genes += (0,)
        contribution_indices += (workplace_index,)

    def repair(genes: tuple[int, ...]) -> tuple[int, ...]:
        values = [min(max(int(g), 0), cap) for g, cap in zip(genes, caps)]
        over_budget = sum(values[i] for i in contribution_indices) - cash_units
        for _ in range(over_budget):
            index = max(contribution_indices, key=lambda i: values[i])
            values[index] -= 1
        adjusted_income_units = income_units - (values[persona_index] if persona_kind == "business_sole" else 0)
        while values[0] + values[1] + (values[workplace_index] if workplace_index is not None else 0) > adjusted_income_units:
            index = max((0, 1) + ((workplace_index,) if workplace_index is not None else ()),
                        key=lambda i: values[i])
            values[index] -= 1
        if workplace_index is not None:
            def matched_amount() -> float:
                amount = values[workplace_index] * step
                return round(min(amount * case.persona.workplace_match_rate,
                                 case.persona.workplace_match_limit), 2)
            while ((values[0] + values[workplace_index]) * step
                   + matched_amount() > tax_case.rrsp_room + 1e-8):
                if values[workplace_index] >= values[0] and values[workplace_index] > 0:
                    values[workplace_index] -= 1
                else:
                    values[0] -= 1
        sale_fraction = case.non_registered_sale_fraction
        if optimize_sale_fraction:
            # With no taxable holding, all sale choices describe the same plan.
            if values[3] == 0:
                values[5] = 0
            sale_fraction = sale_fractions[values[5]]
        purchase = round(values[3] * step, 2)
        sale_proceeds = purchase * (1 + case.non_registered_price_return) * sale_fraction
        realized_gain = round(sale_proceeds - purchase * sale_fraction, 2)
        gross_gain = max(0.0, tax_case.realized_capital_gains + realized_gain)
        loss_cap = int(round(gross_gain * inclusion, 2) // step)
        values[4] = min(values[4], loss_cap)
        if persona_kind == "employee":
            conservative_income = max(0.0, tax_case.ordinary_income
                + tax_case.interest_income - (values[0] + values[1] + values[4]
                + (values[workplace_index] if workplace_index is not None else 0)) * step)
            values[persona_index] = min(
                values[persona_index], int(0.75 * conservative_income // step))
        if recipient_index is not None and values[persona_index] == 0:
            values[recipient_index] = 0
        return tuple(values)

    def evaluate(genes: tuple[int, ...]) -> CombinedEvaluation:
        action = CombinedAction(
            *(round(g * step, 2) for g in genes[:5]),
            non_registered_sale_fraction=sale_fractions[genes[5]] if optimize_sale_fraction else None,
            resp_contribution=round(genes[resp_index] * step, 2) if resp_index is not None else 0.0,
            persona_decision=round(genes[persona_index] * step, 2) if persona_index is not None else 0.0,
            student_loan_interest_claim=round(genes[interest_index] * step, 2) if interest_index is not None else 0.0,
            tuition_recipient_choice=genes[recipient_index] if recipient_index is not None else 0,
            workplace_contribution=round(genes[workplace_index] * step, 2) if workplace_index is not None else 0.0,
        )
        return evaluate_combined_plan(case, action, baseline)

    def dominates(a: tuple[int, ...], b: tuple[int, ...]) -> bool:
        left, right = cache[a].objectives, cache[b].objectives
        return all(x <= y for x, y in zip(left, right)) and any(x < y for x, y in zip(left, right))

    def fronts(genes: list[tuple[int, ...]]) -> list[list[tuple[int, ...]]]:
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

    def crowding(layer: list[tuple[int, ...]]) -> dict[tuple[int, ...], float]:
        distances = {g: 0.0 for g in layer}
        if len(layer) <= 2:
            return {g: float("inf") for g in layer}
        for dimension in range(2):
            ordered = sorted(layer, key=lambda g: cache[g].objectives[dimension])
            low = cache[ordered[0]].objectives[dimension]
            high = cache[ordered[-1]].objectives[dimension]
            distances[ordered[0]] = distances[ordered[-1]] = float("inf")
            if high > low:
                for i in range(1, len(ordered) - 1):
                    distances[ordered[i]] += (
                        cache[ordered[i + 1]].objectives[dimension]
                        - cache[ordered[i - 1]].objectives[dimension]
                    ) / (high - low)
        return distances

    seeds = {
        repair((0, 0, 0, 0, 0) + initial_extra_genes),
        repair((caps[0], caps[1], 0, 0, caps[4]) + initial_extra_genes),
        repair((0, 0, caps[2], 0, caps[4]) + initial_extra_genes),
        repair((0, 0, 0, caps[3], caps[4]) + initial_extra_genes),
    }
    if resp_index is not None and len(seeds) < population_size:
        extra = list(initial_extra_genes)
        extra[resp_index - 5] = resp_cap
        seeds.add(repair((0, 0, 0, 0, caps[4]) + tuple(extra)))
    if persona_index is not None and caps[persona_index] and len(seeds) < population_size:
        extra = list(initial_extra_genes)
        extra[persona_index - 5] = caps[persona_index]
        seeds.add(repair((0, 0, 0, 0, 0) + tuple(extra)))
    if interest_index is not None and caps[interest_index] and len(seeds) < population_size:
        extra = list(initial_extra_genes)
        extra[interest_index - 5] = caps[interest_index]
        seeds.add(repair((0, 0, 0, 0, 0) + tuple(extra)))
    legacy_evaluations = 0
    market_seed_evaluations = 0
    seed_source = "none"
    investment_seed_count = 0
    if use_investment_seeds and (caps[0] > 0 or caps[2] > 0 or caps[3] > 0):
        return_scenarios = [(case.tfsa_return, tax_case.rrsp_return)]
        if market_seed_inputs is not None:
            account_fronts = {}
            for account, room in (("TFSA", case.tfsa_room), ("RRSP", tax_case.rrsp_room)):
                if room <= 0:
                    continue
                result = optimize_etf_allocations(
                    market_seed_inputs.instruments, investment_amount=1000,
                    risk_score=market_seed_inputs.account_risk_scores.get(
                        account, market_seed_inputs.risk_score),
                    currency=market_seed_inputs.currency,
                    price_history_csv=market_seed_inputs.price_history_csv,
                    lookback_months=market_seed_inputs.lookback_months,
                    simulations=market_seed_inputs.simulations,
                    population_size=market_seed_inputs.population_size,
                    generations=market_seed_inputs.generations, seed=seed + 100,
                )
                market_seed_evaluations += result.evaluations
                if result.pareto:
                    account_fronts[account] = result.pareto
            if account_fronts:
                return_scenarios = []
                for objective in ("median_ending_balance", "p5_ending_balance"):
                    returns = {}
                    for account, front in account_fronts.items():
                        winner = max(front, key=lambda item: getattr(item, objective))
                        returns[account] = getattr(winner, objective) / 1000 - 1
                    return_scenarios.append((returns.get("TFSA", case.tfsa_return),
                                             returns.get("RRSP", tax_case.rrsp_return)))
                seed_source = "historical_etf_gic"
            else:
                seed_source = "legacy_fixed_returns_no_eligible_funds"
        else:
            seed_source = "legacy_fixed_returns"
        for scenario_index, (tfsa_return, rrsp_return) in enumerate(return_scenarios):
            legacy_case = OneYearPlanningCase(
            tax_year=tax_case.year, province=tax_case.province,
            ordinary_income=tax_case.ordinary_income,
            contribution_budget=tax_case.available_cash - case.minimum_cash_reserve,
            tfsa_opening_balance=0, rrsp_opening_balance=0,
            non_registered_opening_value=0, non_registered_opening_acb=0,
            tfsa_return=tfsa_return, rrsp_return=rrsp_return,
            non_registered_price_return=case.non_registered_price_return,
            non_registered_interest_rate=case.non_registered_interest_rate,
            non_registered_sale_fraction=case.non_registered_sale_fraction,
            )
            proposals = nsga2(legacy_case, investment_seed_population,
                              investment_seed_generations, seed + scenario_index)
            legacy_evaluations += investment_seed_population * (investment_seed_generations + 1)
            for proposal in proposals:
                genes = repair((
                round(proposal.rrsp_contribution / step), 0,
                round(proposal.tfsa_contribution / step),
                round(proposal.non_registered_contribution / step), caps[4],
                ) + initial_extra_genes)
                if genes not in seeds and len(seeds) < population_size:
                    seeds.add(genes)
                    investment_seed_count += 1

    attempts = 0
    while len(seeds) < population_size and attempts < population_size * 40:
        attempts += 1
        seeds.add(repair(tuple(rng.randint(0, cap) for cap in caps)))
    population = list(seeds)
    cache = {genes: evaluate(genes) for genes in population}
    seen = set(population)
    history = []
    if capture_history:
        history.append(CombinedGeneration(0, tuple(cache[g] for g in sorted(population))))

    for generation in range(1, generations + 1):
        if len(population) < 2:
            break
        ranks = {g: (rank, -distance)
                 for rank, layer in enumerate(fronts(population))
                 for g, distance in crowding(layer).items()}

        def tournament() -> tuple[int, ...]:
            a, b = rng.sample(population, 2)
            return min((a, b), key=lambda g: (ranks[g], cache[g].objectives))

        children = set()
        attempts = 0
        while len(children) < population_size and attempts < population_size * 20:
            attempts += 1
            first, second = tournament(), tournament()
            child = [rng.choice((a, b)) for a, b in zip(first, second)]
            for i in range(len(caps)):
                if rng.random() < 0.35:
                    child[i] += rng.choice((-3, -1, 1, 3))
            children.add(repair(tuple(child)))
        for genes in children:
            if genes not in cache:
                cache[genes] = evaluate(genes)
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
                population.extend(sorted(layer,
                    key=lambda g: (-distances[g], cache[g].objectives))[:remaining])
                break
        if capture_history:
            history.append(CombinedGeneration(
                generation, tuple(cache[g] for g in sorted(population))))

    preliminary = (
        min(cache, key=lambda g: (*cache[g].objectives, g[4])),
        min(cache, key=lambda g: (cache[g].objectives[1], cache[g].objectives[0], g[4])),
    )
    # Preserve loss carryforwards when a smaller claim gives the same tax.
    # Evaluate these variants so all reported winners remain in the audit log.
    for winner in preliminary:
        item = cache[winner]
        for loss_units in range(winner[4]):
            genes = winner[:4] + (loss_units,) + winner[5:]
            if genes not in cache:
                cache[genes] = evaluate(genes)
                seen.add(genes)
            if cache[genes].tax["combined_tax_payable"] == item.tax["combined_tax_payable"]:
                break
    results = list(cache.values())
    best_tax = min(results, key=lambda r: (*r.objectives, r.action.prior_losses_used))
    best_value = min(results, key=lambda r: (r.objectives[1], r.objectives[0],
                                             r.action.prior_losses_used))
    pareto = tuple(sorted((cache[g] for g in fronts(list(seen))[0]), key=lambda r: r.objectives))
    evaluations = tuple(sorted(results, key=lambda r: r.action))
    return CombinedSearchResult(
        baseline, best_tax, best_value, pareto,
        evaluations, investment_seed_count, legacy_evaluations, tuple(history),
        seed_source, market_seed_evaluations,
    )

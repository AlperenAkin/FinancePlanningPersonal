
from investment_engine import (
    AccountType,
    AccountYearInput,
    GoalType,
    InvestmentGoal,
    NonRegisteredAssetYearInput,
    PlannerPreferences,
    RiskTolerance,
    RISK_PROFILE_DESCRIPTIONS,
    eligible_instruments,
    load_instrument_universe,
    simulate_non_registered_assets,
    simulate_instrument_portfolio,
    simulate_year,
)
from optimizer import OneYearPlanningCase, nsga2
from tax_engine.tax_calculator import calculate_tax, calculate_tax_from_events
from tax_engine.taxable_events import TaxableEvents
from pathlib import Path


print("=== Tax engine example ===")
tax_result = calculate_tax(
    annual_income=100000,
    province="ON",
    year=2022,
    rrsp_deduction=10000
)

for key, value in tax_result.items():
    print(f"{key}: {value}")


print("\n=== One-year account simulation ===")
portfolio = simulate_year([
    AccountYearInput(
        account_id="tfsa-1",
        account_type=AccountType.TFSA,
        opening_balance=20_000,
        contribution=5_000,
        annual_return=0.05,
    ),
    AccountYearInput(
        account_id="rrsp-1",
        account_type=AccountType.RRSP,
        opening_balance=30_000,
        contribution=4_000,
        annual_return=0.04,
        rrsp_deduction_claimed=4_000,
    ),
])

for account in portfolio.accounts:
    print(
        f"{account.account_id} ({account.account_type.value}): "
        f"opened ${account.opening_balance:,.2f}, "
        f"contributed ${account.contribution:,.2f}, "
        f"growth ${account.investment_growth:,.2f}, "
        f"closed ${account.closing_balance:,.2f}"
    )
print(f"Portfolio closing total: ${portfolio.closing_total:,.2f}")
print(f"RRSP deduction claimed: ${portfolio.rrsp_deduction_claimed:,.2f}")


print("\n=== Non-registered asset example ===")
non_registered = simulate_non_registered_assets([
    NonRegisteredAssetYearInput(
        asset_id="fund-a",
        opening_market_value=10_000,
        opening_acb=8_000,
        purchase_amount=1_000,
        annual_price_return=0.08,
        sale_fraction=0.25,
        interest_income=120,
    ),
])
asset = non_registered.assets[0]
print(f"Market value before sale: ${asset.market_value_before_sale:,.2f}")
print(f"Sale proceeds: ${asset.sale_proceeds:,.2f}")
print(f"ACB assigned to sale: ${asset.acb_disposed:,.2f}")
print(f"Realized capital gain: ${asset.realized_capital_gain:,.2f}")
print(f"Interest income: ${asset.interest_income:,.2f}")
print(f"Ending asset value including cash: ${asset.ending_value:,.2f}")


print("\n=== Coordinator tax integration example ===")
print("Combining ordinary income, RRSP deduction, and non-registered events:")
integrated_tax = calculate_tax_from_events(
    TaxableEvents(
        ordinary_income=100_000,
        interest_income=non_registered.interest_income,
        realized_capital_gains=non_registered.realized_capital_gains,
        realized_capital_losses=non_registered.realized_capital_losses,
        rrsp_withdrawals=portfolio.rrsp_withdrawals,
        rrsp_deduction=portfolio.rrsp_deduction_claimed,
    ),
    province="ON",
    year=2022,
)
for key in (
    "ordinary_income",
    "interest_income",
    "net_capital_gain_before_inclusion",
    "capital_gains_inclusion_rate",
    "taxable_capital_gains",
    "rrsp_deduction",
    "taxable_income",
    "combined_tax_payable",
):
    print(f"{key}: {integrated_tax[key]}")


print("\n=== Planner preferences example ===")
preferences = PlannerPreferences(
    risk_tolerance=RiskTolerance.BALANCED,
    goals=(
        InvestmentGoal(
            goal_type=GoalType.REACH_TARGET_BALANCE,
            target_amount=100_000,
            horizon_years=5,
            priority=1,
        ),
        InvestmentGoal(
            goal_type=GoalType.MINIMIZE_TAX,
            horizon_years=1,
            priority=2,
        ),
    ),
    risk_score=3,
)
print(
    f"Risk tolerance: {preferences.risk_tolerance.value}: "
    f"{RISK_PROFILE_DESCRIPTIONS[preferences.risk_tolerance]} "
    f"(selected scale: {preferences.risk_score}/5)"
)
for goal in preferences.goals:
    target = f", target ${goal.target_amount:,.2f}" if goal.target_amount else ""
    print(
        f"Goal: {goal.goal_type.value}, priority {goal.priority}, "
        f"horizon {goal.horizon_years} year(s){target}"
    )

print("\n=== ETF and stock selection example ===")
common_universe = load_instrument_universe(
    Path(__file__).parent / "data" / "investment_universe_common.json"
)
common_eligible = eligible_instruments(common_universe, preferences.risk_score)
print(f"Common catalog instruments eligible at risk score {preferences.risk_score}:")
for instrument in common_eligible:
    print(
        f"{instrument.symbol} ({instrument.instrument_type.value}), "
        f"risk grade {instrument.risk_score}: {instrument.risk_label}"
    )

print("Illustrative simulation using the fictional demo catalog:")
universe = load_instrument_universe(
    Path(__file__).parent / "data" / "investment_universe_example.json"
)
eligible = eligible_instruments(universe, preferences.risk_score)
print("Eligible instruments for risk score 3:")
for instrument in eligible:
    print(
        f"{instrument.symbol} ({instrument.instrument_type.value}), "
        f"risk grade {instrument.risk_score}, "
        f"scenario return {instrument.annual_return_scenario:.1%}"
    )
projection = simulate_instrument_portfolio(
    instruments=list(universe),
    allocations={"ETF-DEMO": 1.0},
    investment_amount=5_000,
    risk_score=preferences.risk_score,
)
print(
    f"$5,000 one-year ETF scenario: projected gain "
    f"${projection.projected_gain:,.2f}; ending value "
    f"${projection.projected_ending_value:,.2f}"
)
print("Demo symbols and returns are illustrative inputs, not market data or forecasts.")

print("\n=== One-year NSGA-II example ===")
planning_case = OneYearPlanningCase(
    tax_year=2022,
    province="ON",
    ordinary_income=100_000,
    contribution_budget=10_000,
    tfsa_opening_balance=20_000,
    rrsp_opening_balance=30_000,
    non_registered_opening_value=10_000,
    non_registered_opening_acb=8_000,
    tfsa_return=0.05,
    rrsp_return=0.04,
    non_registered_price_return=0.08,
    non_registered_interest_rate=0.01,
    non_registered_sale_fraction=0.25,
)
pareto_plans = nsga2(planning_case, population_size=40, generations=30, seed=42)
print(f"Non-dominated plans found: {len(pareto_plans)}")
for index, plan in enumerate(pareto_plans[:5], start=1):
    print(
        f"Plan {index}: TFSA ${plan.tfsa_contribution:,.2f}, "
        f"RRSP ${plan.rrsp_contribution:,.2f}, "
        f"non-registered ${plan.non_registered_contribution:,.2f}; "
        f"RRSP deduction ${plan.rrsp_deduction_claimed:,.2f}; "
        f"tax ${plan.tax_payable:,.2f}; "
        f"year-end portfolio ${plan.ending_portfolio_value:,.2f}"
    )
print(
    "Objectives: minimize current-year tax and maximize gross year-end value. "
    "This prototype uses one deterministic year and does not account for future "
    "RRSP withdrawal tax or market risk."
)

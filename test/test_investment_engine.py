"""Tests for one-year account simulation and planner preference inputs."""

import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

from investment_engine import (
    AccountType,
    AccountYearInput,
    HistoricalMetrics,
    GoalType,
    InvestmentInstrument,
    InvestmentGoal,
    InstrumentType,
    MonthlyPrice,
    NonRegisteredAssetYearInput,
    PlannerPreferences,
    RiskTolerance,
    eligible_instruments,
    calculate_historical_metrics,
    load_instrument_universe,
    simulate_non_registered_assets,
    simulate_instrument_portfolio,
    simulate_year,
)
from optimizer import OneYearPlanningCase, PlanDecision, evaluate_plan, nsga2


class TestAccountSimulation(unittest.TestCase):
    def test_cash_flows_are_applied_before_annual_return(self):
        result = simulate_year([
            AccountYearInput(
                account_id="tfsa-1",
                account_type=AccountType.TFSA,
                opening_balance=20_000,
                contribution=5_000,
                annual_return=0.05,
            ),
        ])

        account = result.accounts[0]
        self.assertEqual(account.balance_before_return, 25_000)
        self.assertEqual(account.investment_growth, 1_250)
        self.assertEqual(account.closing_balance, 26_250)
        self.assertEqual(result.closing_total, 26_250)

    def test_rrsp_events_are_aggregated_separately(self):
        result = simulate_year([
            AccountYearInput(
                account_id="rrsp-1",
                account_type=AccountType.RRSP,
                opening_balance=30_000,
                contribution=4_000,
                withdrawal=1_000,
                annual_return=0.04,
                rrsp_deduction_claimed=3_000,
            ),
        ])

        self.assertEqual(result.rrsp_contributions, 4_000)
        self.assertEqual(result.rrsp_deduction_claimed, 3_000)
        self.assertEqual(result.rrsp_withdrawals, 1_000)
        self.assertEqual(result.closing_total, 34_320)

    def test_rejects_empty_portfolio_and_duplicate_account_ids(self):
        with self.assertRaises(ValueError):
            simulate_year([])

        account = AccountYearInput("a", AccountType.TFSA, 100)
        with self.assertRaises(ValueError):
            simulate_year([account, account])

    def test_rejects_withdrawal_and_rrsp_deduction_over_limits(self):
        with self.assertRaises(ValueError):
            AccountYearInput("tfsa", AccountType.TFSA, 100, withdrawal=101)
        with self.assertRaises(ValueError):
            AccountYearInput(
                "rrsp", AccountType.RRSP, 100,
                contribution=50, rrsp_deduction_claimed=51,
            )


class TestNonRegisteredSimulation(unittest.TestCase):
    def test_partial_sale_calculates_gain_acb_and_ending_value(self):
        result = simulate_non_registered_assets([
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

        asset = result.assets[0]
        self.assertEqual(asset.market_value_before_sale, 11_880)
        self.assertEqual(asset.sale_proceeds, 2_970)
        self.assertEqual(asset.acb_disposed, 2_250)
        self.assertEqual(asset.realized_capital_gain, 720)
        self.assertEqual(asset.realized_capital_loss, 0)
        self.assertEqual(asset.ending_market_value, 8_910)
        self.assertEqual(asset.ending_acb, 6_750)
        self.assertEqual(asset.ending_cash, 3_090)
        self.assertEqual(asset.ending_value, 12_000)
        self.assertEqual(result.interest_income, 120)
        self.assertEqual(result.realized_capital_gains, 720)

    def test_realized_loss_is_reported_separately_from_gains(self):
        result = simulate_non_registered_assets([
            NonRegisteredAssetYearInput(
                asset_id="loss-making-asset",
                opening_market_value=8_000,
                opening_acb=10_000,
                sale_fraction=0.5,
            ),
        ])

        asset = result.assets[0]
        self.assertEqual(asset.realized_capital_gain, 0)
        self.assertEqual(asset.realized_capital_loss, 1_000)
        self.assertEqual(result.realized_capital_gains, 0)
        self.assertEqual(result.realized_capital_losses, 1_000)

    def test_unsold_asset_keeps_full_acb_and_does_not_realize_gain(self):
        result = simulate_non_registered_assets([
            NonRegisteredAssetYearInput(
                asset_id="hold-only",
                opening_market_value=5_000,
                opening_acb=4_000,
                annual_price_return=0.1,
            ),
        ])

        asset = result.assets[0]
        self.assertEqual(asset.ending_market_value, 5_500)
        self.assertEqual(asset.ending_acb, 4_000)
        self.assertEqual(asset.realized_capital_gain, 0)

    def test_rejects_invalid_fraction_empty_assets_and_duplicate_ids(self):
        with self.assertRaises(ValueError):
            NonRegisteredAssetYearInput("bad", 100, 100, sale_fraction=1.1)
        with self.assertRaises(ValueError):
            simulate_non_registered_assets([])

        asset = NonRegisteredAssetYearInput("same", 100, 100)
        with self.assertRaises(ValueError):
            simulate_non_registered_assets([asset, asset])


class TestPlannerPreferences(unittest.TestCase):
    def test_accepts_selected_risk_profile_and_prioritized_goals(self):
        preferences = PlannerPreferences(
            risk_tolerance=RiskTolerance.BALANCED,
            goals=(
                InvestmentGoal(
                    GoalType.REACH_TARGET_BALANCE,
                    target_amount=100_000,
                    horizon_years=5,
                    priority=1,
                ),
                InvestmentGoal(GoalType.MINIMIZE_TAX, priority=2),
            ),
        )

        self.assertEqual(preferences.risk_tolerance, RiskTolerance.BALANCED)
        self.assertEqual(len(preferences.goals), 2)
        self.assertEqual(preferences.goals[0].target_amount, 100_000)
        self.assertEqual(preferences.risk_score, 3)

    def test_numeric_risk_score_overrides_legacy_default_and_is_validated(self):
        preferences = PlannerPreferences(
            risk_tolerance=RiskTolerance.BALANCED,
            goals=(InvestmentGoal(GoalType.GROW_WEALTH),),
            risk_score=4,
        )
        self.assertEqual(preferences.risk_score, 4)
        with self.assertRaises(ValueError):
            PlannerPreferences(
                risk_tolerance=RiskTolerance.BALANCED,
                goals=(InvestmentGoal(GoalType.GROW_WEALTH),),
                risk_score=6,
            )

    def test_target_goals_require_amount_and_goals_cannot_repeat(self):
        with self.assertRaises(ValueError):
            InvestmentGoal(GoalType.GENERATE_INCOME)

        goal = InvestmentGoal(GoalType.GROW_WEALTH)
        with self.assertRaises(ValueError):
            PlannerPreferences(RiskTolerance.GROWTH, (goal, goal))

    def test_rejects_invalid_risk_goal_priority_and_horizon(self):
        with self.assertRaises(ValueError):
            PlannerPreferences("high", (InvestmentGoal(GoalType.GROW_WEALTH),))
        with self.assertRaises(ValueError):
            InvestmentGoal(GoalType.GROW_WEALTH, priority=0)
        with self.assertRaises(ValueError):
            InvestmentGoal(GoalType.GROW_WEALTH, horizon_years=0)


class TestInstrumentUniverse(unittest.TestCase):
    def setUp(self):
        self.instruments = [
            InvestmentInstrument("ETF-A", "Example ETF", InstrumentType.ETF, 2, 0.04),
            InvestmentInstrument("STOCK-A", "Example stock", InstrumentType.STOCK, 5, 0.09),
        ]

    def test_risk_score_filters_etfs_and_stocks_and_projection_uses_selected_mix(self):
        eligible = eligible_instruments(self.instruments, risk_score=3)
        self.assertEqual([item.symbol for item in eligible], ["ETF-A"])
        result = simulate_instrument_portfolio(
            self.instruments,
            {"ETF-A": 0.6, "STOCK-A": 0.4},
            investment_amount=10_000,
            risk_score=5,
        )
        self.assertEqual(result.invested_amount, 10_000)
        self.assertEqual(result.projected_gain, 600)
        self.assertEqual(result.projected_ending_value, 10_600)
        self.assertEqual(len(result.holdings), 2)

    def test_rejects_instrument_above_risk_limit_and_invalid_allocations(self):
        with self.assertRaises(ValueError):
            simulate_instrument_portfolio(
                self.instruments, {"STOCK-A": 1.0}, 1_000, risk_score=3
            )
        with self.assertRaises(ValueError):
            simulate_instrument_portfolio(
                self.instruments, {"ETF-A": 0.8}, 1_000, risk_score=3
            )

    def test_loads_the_documented_example_catalog(self):
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "data" / "investment_universe_example.json"
        instruments = load_instrument_universe(path)
        self.assertEqual({item.instrument_type for item in instruments}, {
            InstrumentType.ETF, InstrumentType.STOCK
        })

    def test_common_catalog_uses_risk_metadata_without_invented_returns(self):
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "data" / "investment_universe_common.json"
        instruments = load_instrument_universe(path)
        by_symbol = {item.symbol: item for item in instruments}
        self.assertEqual(by_symbol["VFV"].risk_score, 3)
        self.assertEqual(by_symbol["TEC"].risk_score, 4)
        self.assertEqual(by_symbol["MSFT"].risk_score, 5)
        self.assertIsNone(by_symbol["VFV"].annual_return_scenario)
        self.assertEqual(
            {item.symbol for item in eligible_instruments(instruments, 3)},
            {"GIC-1Y-ILLUSTRATIVE", "VSB", "XBB", "VFV", "XEQT"},
        )
        with self.assertRaisesRegex(ValueError, "No one-year return scenario"):
            simulate_instrument_portfolio(
                instruments, {"VFV": 1.0}, 1_000, risk_score=3
            )
        projected = simulate_instrument_portfolio(
            instruments,
            {"VFV": 1.0},
            1_000,
            risk_score=3,
            annual_return_scenarios={"VFV": 0.0},
        )
        self.assertEqual(projected.projected_ending_value, 1_000)


class TestHistoricalMarketMetrics(unittest.TestCase):
    def test_calculates_total_return_cagr_volatility_and_drawdown(self):
        prices = []
        for index in range(61):
            year = 2020 + index // 12
            month = index % 12 + 1
            prices.append(MonthlyPrice(
                date=date(year, month, 1),
                adjusted_close=100 * (1.01 ** index),
                currency="USD",
            ))

        metrics = calculate_historical_metrics(
            "DEMO",
            prices,
            source_name="Synthetic unit-test fixture",
            source_url=None,
            retrieved_at="2026-11-04",
        )
        self.assertAlmostEqual(metrics.total_return_1y, 1.01 ** 12 - 1, places=7)
        self.assertAlmostEqual(metrics.cagr_3y, 1.01 ** 12 - 1, places=7)
        self.assertAlmostEqual(metrics.cagr_5y, 1.01 ** 12 - 1, places=7)
        self.assertAlmostEqual(metrics.annualized_volatility_5y, 0.0, places=7)
        self.assertAlmostEqual(metrics.max_drawdown_5y, 0.0, places=7)

    def test_catalog_loader_reads_nested_historical_metrics(self):
        catalog_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "catalog_with_historical_metrics.json"
        )
        instrument = load_instrument_universe(catalog_path)[0]
        self.assertIsInstance(instrument.historical_metrics, HistoricalMetrics)
        self.assertEqual(instrument.historical_metrics.cagr_5y, 0.1)

    def test_rejects_gaps_and_duplicate_months(self):
        base = [
            MonthlyPrice(date(2025, 1, 31), 100, "USD"),
            MonthlyPrice(date(2025, 3, 31), 101, "USD"),
        ]
        with self.assertRaisesRegex(ValueError, "missing calendar months"):
            calculate_historical_metrics(
                "DEMO", base, source_name="test", source_url=None,
                retrieved_at="2026-11-04",
            )
        duplicate = [base[0], MonthlyPrice(date(2025, 1, 15), 99, "USD")]
        with self.assertRaisesRegex(ValueError, "one adjusted price per calendar month"):
            calculate_historical_metrics(
                "DEMO", duplicate, source_name="test", source_url=None,
                retrieved_at="2026-11-04",
            )


class TestSyntheticInvestorScenarios(unittest.TestCase):
    def test_growth_oriented_profile_with_target_balance_goal(self):
        # Synthetic profile only: the selected risk label does not set returns.
        preferences = PlannerPreferences(
            risk_tolerance=RiskTolerance.GROWTH,
            goals=(
                InvestmentGoal(
                    GoalType.REACH_TARGET_BALANCE,
                    target_amount=50_000,
                    horizon_years=10,
                    priority=1,
                ),
                InvestmentGoal(GoalType.MINIMIZE_TAX, priority=2),
            ),
        )
        portfolio = simulate_year([
            AccountYearInput(
                "growth-tfsa", AccountType.TFSA, 10_000,
                contribution=2_000, annual_return=0.08,
            ),
            AccountYearInput(
                "growth-rrsp", AccountType.RRSP, 15_000,
                contribution=3_000, annual_return=0.07,
                rrsp_deduction_claimed=2_500,
            ),
        ])
        non_registered = simulate_non_registered_assets([
            NonRegisteredAssetYearInput(
                "growth-fund", opening_market_value=5_000,
                opening_acb=4_000, annual_price_return=0.10,
                sale_fraction=0.20, interest_income=75,
            ),
        ])

        self.assertEqual(preferences.risk_tolerance, RiskTolerance.GROWTH)
        self.assertEqual(preferences.goals[0].priority, 1)
        self.assertEqual(portfolio.closing_total, 32_220)
        self.assertEqual(portfolio.rrsp_deduction_claimed, 2_500)
        self.assertEqual(non_registered.realized_capital_gains, 300)
        self.assertEqual(non_registered.interest_income, 75)
        self.assertEqual(non_registered.ending_value, 5_575)

    def test_conservative_profile_with_income_goal(self):
        # Returns are fixed scenario inputs, not inferred from the risk label.
        preferences = PlannerPreferences(
            risk_tolerance=RiskTolerance.CONSERVATIVE,
            goals=(
                InvestmentGoal(
                    GoalType.PRESERVE_CAPITAL,
                    horizon_years=1,
                    priority=1,
                ),
                InvestmentGoal(
                    GoalType.GENERATE_INCOME,
                    target_amount=3_000,
                    horizon_years=1,
                    priority=2,
                ),
            ),
        )
        portfolio = simulate_year([
            AccountYearInput(
                "preserve-tfsa", AccountType.TFSA, 30_000,
                contribution=1_000, annual_return=0.02,
            ),
            AccountYearInput(
                "preserve-rrsp", AccountType.RRSP, 45_000,
                withdrawal=2_000, annual_return=0.02,
            ),
        ])
        non_registered = simulate_non_registered_assets([
            NonRegisteredAssetYearInput(
                "income-fund", opening_market_value=12_000,
                opening_acb=15_000, annual_price_return=-0.10,
                sale_fraction=0.50, interest_income=200,
            ),
        ])

        self.assertEqual(preferences.risk_tolerance, RiskTolerance.CONSERVATIVE)
        self.assertEqual(preferences.goals[1].target_amount, 3_000)
        self.assertEqual(portfolio.closing_total, 75_480)
        self.assertEqual(portfolio.rrsp_withdrawals, 2_000)
        self.assertEqual(non_registered.realized_capital_losses, 2_100)
        self.assertEqual(non_registered.interest_income, 200)
        self.assertEqual(non_registered.ending_value, 11_000)


class TestInvestmentTaxCoordinator(unittest.TestCase):
    def setUp(self):
        self.case = OneYearPlanningCase(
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

    def test_candidate_flows_through_investment_and_tax_engines(self):
        result = evaluate_plan(self.case, PlanDecision(0.2, 0.4, 0.75))
        self.assertEqual(result.tfsa_contribution, 2_000)
        self.assertEqual(result.rrsp_contribution, 4_000)
        self.assertEqual(result.non_registered_contribution, 4_000)
        self.assertEqual(result.rrsp_deduction_claimed, 3_000)
        self.assertEqual(result.tax_result["interest_income"], 140)
        self.assertGreater(result.tax_result["taxable_capital_gains"], 0)
        self.assertEqual(
            result.after_tax_value,
            round(result.ending_portfolio_value - result.tax_payable, 2),
        )

    def test_decision_rejects_allocation_above_budget(self):
        with self.assertRaises(ValueError):
            PlanDecision(0.7, 0.4, 0.5)

    def test_low_income_rrsp_claim_is_capped_before_tax_calculation(self):
        case = replace(self.case, ordinary_income=4_000, contribution_budget=12_000,
                       non_registered_opening_value=0, non_registered_opening_acb=0)
        result = evaluate_plan(case, PlanDecision(0, 1, 1))
        self.assertEqual(result.rrsp_contribution, 12_000)
        self.assertEqual(result.rrsp_deduction_claimed, 4_000)
        self.assertEqual(result.tax_result["taxable_income"], 0)
        self.assertTrue(nsga2(case, population_size=8, generations=3, seed=7))

    def test_nsga2_is_seeded_and_returns_non_dominated_candidates(self):
        first = nsga2(self.case, population_size=12, generations=4, seed=7)
        second = nsga2(self.case, population_size=12, generations=4, seed=7)
        self.assertTrue(first)
        self.assertEqual(
            [item.decision for item in first], [item.decision for item in second]
        )
        for i, candidate in enumerate(first):
            for j, other in enumerate(first):
                if i != j:
                    self.assertFalse(
                        candidate.objectives[0] <= other.objectives[0]
                        and candidate.objectives[1] <= other.objectives[1]
                        and candidate.objectives != other.objectives
                    )


if __name__ == "__main__":
    unittest.main()

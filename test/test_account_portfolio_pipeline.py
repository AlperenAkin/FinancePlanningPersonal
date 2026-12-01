"""Tests for sequential tax/account allocation and within-account ETF search."""

import unittest
from pathlib import Path

from investment_engine import InstrumentType, InvestmentInstrument
from optimizer import CombinedCase, TaxActionCase, optimize_combined_account_portfolios


class TestCombinedAccountPortfolioPipeline(unittest.TestCase):
    def test_resp_search_invests_personal_contribution_plus_grant(self):
        case = CombinedCase(
            tax=TaxActionCase(2026, "ON", 0, 0, 0, 0, 0, 0, 2500),
            tfsa_room=0, tfsa_return=0, non_registered_limit=0,
            non_registered_price_return=0,
            resp_room=2500, resp_basic_grant_room=500,
        )
        gic = InvestmentInstrument(
            "GIC", "Illustrative CAD GIC", InstrumentType.GIC, 1,
            currency="CAD", annual_return_scenario=0.03,
        )
        result = optimize_combined_account_portfolios(
            case, [gic], price_history_csv="unused-for-gic.csv",
            risk_score=2, account_risk_scores={"RESP": 1}, currency="CAD",
            population_size=8, generations=2, simulations=100,
        )
        (account,) = result.account_portfolios
        self.assertEqual(account.account_type, "RESP")
        self.assertEqual(account.contribution, 2500)
        self.assertEqual(account.portfolio.investment_amount, 3000)
        self.assertEqual(account.portfolio.pareto[0].dollars, (("GIC", 3000),))

    def test_combined_plan_amounts_feed_each_funded_account_search(self):
        case = CombinedCase(
            tax=TaxActionCase(
                year=2026, province="ON", ordinary_income=90_000,
                interest_income=0, realized_capital_gains=2_000,
                rrsp_room=1_000, fhsa_room=500, prior_loss_balance=500,
                available_cash=2_000, fhsa_eligible=True, step=500,
                rrsp_return=0.04, fhsa_return=0.06,
            ),
            tfsa_room=1_000, tfsa_return=0.07,
            non_registered_limit=2_000, non_registered_price_return=0.1,
        )
        instruments = [InvestmentInstrument(
            "SAFE", "Synthetic CAD ETF", InstrumentType.ETF, 2, currency="CAD"
        )]
        history = (Path(__file__).resolve().parent / "fixtures"
                   / "synthetic_tfsa_monthly_history.csv")
        result = optimize_combined_account_portfolios(
            case, instruments, price_history_csv=history, risk_score=2,
            account_risk_scores={"RRSP": 5, "FHSA": 3, "TFSA": 3},
            currency="CAD", selected_plan="best_tax", population_size=8,
            generations=2, seed=3, investment_seed_population=4,
            investment_seed_generations=1, simulations=100,
            portfolio_population_size=4, portfolio_generations=2,
            lookback_months=3,
        )
        self.assertEqual(result.combined_search.investment_seed_source,
                         "historical_etf_gic")
        self.assertGreater(result.combined_search.market_seed_evaluations, 0)
        amounts = {
            "RRSP": result.selected_plan.action.rrsp_contribution,
            "FHSA": result.selected_plan.action.fhsa_contribution,
            "TFSA": result.selected_plan.action.tfsa_contribution,
        }
        searches = {item.account_type: item for item in result.account_portfolios}
        self.assertEqual(set(searches), {name for name, amount in amounts.items() if amount > 0})
        for name, item in searches.items():
            self.assertEqual(item.contribution, amounts[name])
            self.assertEqual(item.portfolio.risk_score,
                             {"RRSP": 5, "FHSA": 3, "TFSA": 3}[name])
            self.assertEqual(item.portfolio.pareto[0].weights, (("SAFE", 1.0),))
            self.assertEqual(item.portfolio.investment_amount, amounts[name])


if __name__ == "__main__":
    unittest.main()

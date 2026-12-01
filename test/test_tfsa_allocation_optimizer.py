"""Tests for the historical-bootstrap NSGA-II TFSA weight search."""

import unittest
from pathlib import Path

from investment_engine import InstrumentType, InvestmentInstrument
from optimizer import optimize_tfsa_allocations


class TestTFSAAllocationOptimizer(unittest.TestCase):
    def setUp(self):
        self.history = (Path(__file__).resolve().parent / "fixtures"
                        / "synthetic_tfsa_monthly_history.csv")
        self.instruments = [
            InvestmentInstrument("SAFE", "Synthetic CAD ETF", InstrumentType.ETF, 2, currency="CAD"),
            InvestmentInstrument("RISK", "Synthetic higher-risk CAD ETF", InstrumentType.ETF, 4, currency="CAD"),
            InvestmentInstrument("USD", "Synthetic USD ETF", InstrumentType.ETF, 2, currency="USD"),
        ]

    def optimize(self, **overrides):
        arguments = {
            "investment_amount": 10_000,
            "risk_score": 4,
            "currency": "CAD",
            "price_history_csv": self.history,
            "lookback_months": 3,
            "simulations": 200,
            "population_size": 8,
            "generations": 3,
            "seed": 7,
        }
        arguments.update(overrides)
        return optimize_tfsa_allocations(self.instruments, **arguments)

    def test_returns_valid_non_dominated_allocations_and_dollar_amounts(self):
        result = self.optimize()
        self.assertGreaterEqual(len(result.pareto), 1)
        self.assertEqual(result.symbols, ("RISK", "SAFE"))
        for option in result.pareto:
            self.assertAlmostEqual(sum(weight for _, weight in option.weights), 1.0)
            self.assertAlmostEqual(sum(amount for _, amount in option.dollars), 10_000)
            self.assertGreaterEqual(option.p5_ending_balance, 0)
            self.assertGreaterEqual(option.probability_of_loss, 0)
            self.assertLessEqual(option.probability_of_loss, 1)

    def test_risk_ceiling_and_currency_filter_candidate_etfs(self):
        result = self.optimize(risk_score=2)
        self.assertEqual(result.symbols, ("SAFE",))
        self.assertEqual(result.pareto[0].weights, (("SAFE", 1.0),))

    def test_seed_reproduces_search(self):
        self.assertEqual(self.optimize(), self.optimize())

    def test_records_no_eligible_fund_for_currency_without_failing(self):
        result = self.optimize(risk_score=4, currency="GBP")
        self.assertEqual(result.symbols, ())
        self.assertEqual(result.pareto, ())
        self.assertEqual(result.evaluations, 0)
        self.assertIn("No risk-eligible funds", result.skipped_reason)


if __name__ == "__main__":
    unittest.main()

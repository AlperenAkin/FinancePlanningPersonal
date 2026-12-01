"""Tests for the historical-bootstrap TFSA outcome range."""

import unittest
from pathlib import Path

from investment_engine import (
    InstrumentType,
    InvestmentInstrument,
    forecast_tfsa_from_history,
)


class TestTFSAForecast(unittest.TestCase):
    def setUp(self):
        self.history = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "synthetic_tfsa_monthly_history.csv"
        )
        self.instruments = [
            InvestmentInstrument("SAFE", "Synthetic lower-grade ETF", InstrumentType.ETF, 2, currency="CAD"),
            InvestmentInstrument("RISK", "Synthetic higher-grade ETF", InstrumentType.ETF, 4, currency="CAD"),
        ]

    def forecast(self, **overrides):
        options = {
            "opening_balance": 1_000,
            "contribution": 0,
            "risk_score": 2,
            "price_history_csv": self.history,
            "lookback_months": 3,
            "simulations": 500,
            "seed": 19,
        }
        options.update(overrides)
        return forecast_tfsa_from_history(
            self.instruments, {"SAFE": 1.0}, **options
        )

    def test_constant_monthly_history_gives_deterministic_one_year_range(self):
        result = self.forecast()
        expected = 1_000 * 1.01**12
        self.assertAlmostEqual(result.p5_ending_balance, expected, places=2)
        self.assertAlmostEqual(result.median_ending_balance, expected, places=2)
        self.assertAlmostEqual(result.p95_ending_balance, expected, places=2)
        self.assertEqual(result.probability_of_loss, 0)
        self.assertEqual(result.monthly_observations, 3)
        self.assertEqual(result.rebalance_frequency, "monthly_to_input_weights")

    def test_same_seed_repeats_the_same_forecast(self):
        options = {"allocations": {"SAFE": 0.5, "RISK": 0.5}, "risk_score": 4}
        first = forecast_tfsa_from_history(
            self.instruments, **options, opening_balance=2_000, contribution=100,
            price_history_csv=self.history, lookback_months=3, simulations=500, seed=5,
        )
        second = forecast_tfsa_from_history(
            self.instruments, **options, opening_balance=2_000, contribution=100,
            price_history_csv=self.history, lookback_months=3, simulations=500, seed=5,
        )
        self.assertEqual(first, second)
        self.assertGreater(first.p95_ending_balance, first.p5_ending_balance)

    def test_risk_score_blocks_a_holding_above_user_limit(self):
        with self.assertRaisesRegex(ValueError, "exceeds the selected risk score"):
            forecast_tfsa_from_history(
                self.instruments, {"RISK": 1.0}, opening_balance=1_000,
                contribution=0, risk_score=3, price_history_csv=self.history,
                lookback_months=3, simulations=100,
            )

    def test_mixed_currencies_are_rejected_without_fx_history(self):
        mixed = [self.instruments[0], InvestmentInstrument(
            "USD", "Synthetic USD ETF", InstrumentType.ETF, 2, currency="USD"
        )]
        with self.assertRaisesRegex(ValueError, "one currency; FX effects are not modeled"):
            forecast_tfsa_from_history(
                mixed, {"SAFE": 0.5, "USD": 0.5}, opening_balance=1_000,
                contribution=0, risk_score=2, price_history_csv=self.history,
                lookback_months=3, simulations=100,
            )


if __name__ == "__main__":
    unittest.main()

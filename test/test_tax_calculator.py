"""Baseline and year-by-year regression cases for the tax calculator.

Expected figures validate calculations against the project's year-specific
JSON parameters. They do not represent complete tax returns.
"""

import unittest

from tax_engine.tax_calculator import (
    calculate_bracket_tax,
    calculate_ontario_health_premium,
    calculate_ontario_surtax,
    calculate_tax,
    calculate_tax_from_events,
)
from tax_engine.data_loader import load_tax_data
from tax_engine.taxable_events import TaxableEvents


class TestBracketTax(unittest.TestCase):
    def test_tax_at_bracket_threshold(self):
        # Ontario's 2022 first threshold is $46,226: 46,226 * 5.05%.
        self.assertEqual(calculate_bracket_tax(46_226, [
            {"from": 0, "to": 46_226, "rate": 0.0505},
            {"from": 46_226, "to": 92_454, "rate": 0.0915},
        ]), 2334.41)

    def test_tax_just_above_bracket_threshold(self):
        # One additional dollar is taxed at 9.15%: $2,334.41 + $0.0915.
        self.assertEqual(calculate_bracket_tax(46_227, [
            {"from": 0, "to": 46_226, "rate": 0.0505},
            {"from": 46_226, "to": 92_454, "rate": 0.0915},
        ]), 2334.5)


class TestOntarioAdditions(unittest.TestCase):
    def test_surtax_at_and_above_thresholds(self):
        thresholds = load_tax_data("ON", 2022)["surtax"]
        self.assertEqual(calculate_ontario_surtax(4_991, thresholds), 0)
        self.assertEqual(calculate_ontario_surtax(4_992, thresholds), 0.2)
        self.assertEqual(calculate_ontario_surtax(6_388, thresholds), 279.76)

    def test_health_premium_at_tier_boundaries(self):
        schedule = load_tax_data("ON", 2022)["health_premium"]["schedule"]
        examples = {
            20_000: 0,
            20_001: 0.06,
            25_000: 300,
            36_000: 300,
            38_500: 450,
            48_000: 450,
            48_600: 600,
            72_000: 600,
            72_600: 750,
            200_000: 750,
            200_600: 900,
        }
        for income, expected in examples.items():
            with self.subTest(income=income):
                self.assertEqual(
                    calculate_ontario_health_premium(income, schedule), expected
                )

    def test_tax_reduction_applies_only_when_tax_is_low(self):
        result = calculate_tax(20_000, "ON", 2022)
        self.assertEqual(result["ontario_tax_reduction"], 66.62)
        self.assertEqual(result["ontario_health_premium"], 0)
        self.assertEqual(result["provincial_tax_payable"], 380.76)


class TestOntario2022Tax(unittest.TestCase):
    def test_existing_example(self):
        result = calculate_tax(100_000, "ON", 2022, rrsp_deduction=10_000)

        # Taxable income = $90,000. Federal: 50,197 * 15% + 39,803 * 20.5%.
        self.assertEqual(result["taxable_income"], 90_000)
        self.assertEqual(result["federal_bracket_tax"], 15689.16)
        # Ontario bracket tax = 46,226 * 5.05% + 46,228 * 9.15%.
        self.assertEqual(result["provincial_bracket_tax"], 6339.73)
        self.assertEqual(result["federal_bpa_credit"], 2159.7)
        self.assertEqual(result["provincial_bpa_credit"], 562.62)
        self.assertEqual(result["combined_tax_after_bpa"], 19306.57)
        self.assertEqual(result["provincial_surtax"], 157.22)
        self.assertEqual(result["ontario_tax_reduction"], 0)
        self.assertEqual(result["ontario_health_premium"], 750)
        self.assertEqual(result["provincial_tax_payable"], 6684.33)
        self.assertEqual(result["combined_tax_payable"], 20213.79)

    def test_zero_income(self):
        result = calculate_tax(0, "ON", 2022)

        self.assertEqual(result["taxable_income"], 0)
        self.assertEqual(result["federal_bracket_tax"], 0)
        self.assertEqual(result["provincial_bracket_tax"], 0)
        self.assertEqual(result["federal_tax_after_bpa"], 0)
        self.assertEqual(result["provincial_tax_after_bpa"], 0)
        self.assertEqual(result["combined_tax_after_bpa"], 0)


class TestOntarioAllSupportedYears(unittest.TestCase):
    def test_100k_income_regression_for_2022_through_2026(self):
        # Regression snapshots exercise every year file and all ON additions.
        # The underlying rates and thresholds must still be checked against
        # the official CRA annual tables listed in docs/sources.md.
        expected = {
            2022: (535.00, 750.00, 23708.26),
            2023: (249.65, 750.00, 22878.14),
            2024: (172.11, 750.00, 22408.23),
            2025: (125.59, 750.00, 21932.34),
            2026: (93.31, 750.00, 21520.57),
        }
        for year, (surtax, premium, combined_tax) in expected.items():
            with self.subTest(year=year):
                federal = load_tax_data("federal", year)
                ontario = load_tax_data("ON", year)
                self.assertEqual(federal["tax_year"], year)
                self.assertEqual(ontario["tax_year"], year)
                result = calculate_tax(100_000, "ON", year)
                self.assertEqual(result["provincial_surtax"], surtax)
                self.assertEqual(result["ontario_health_premium"], premium)
                self.assertEqual(result["combined_tax_payable"], combined_tax)

    def test_rrsp_deduction_cannot_exceed_income(self):
        with self.assertRaises(ValueError):
            calculate_tax(10_000, "ON", 2022, rrsp_deduction=10_001)

    def test_low_income_tax_is_floored_at_zero_after_credits(self):
        result = calculate_tax(10_000, "ON", 2022)

        self.assertGreater(result["federal_bpa_credit"], result["federal_bracket_tax"])
        self.assertGreater(result["provincial_bpa_credit"], result["provincial_bracket_tax"])
        self.assertEqual(result["federal_tax_after_bpa"], 0)
        self.assertEqual(result["provincial_tax_after_bpa"], 0)
        self.assertEqual(result["combined_tax_after_bpa"], 0)


class TestTaxableEvents(unittest.TestCase):
    def test_investment_events_are_included_in_annual_taxable_income(self):
        events = TaxableEvents(
            ordinary_income=100_000,
            interest_income=1_000,
            realized_capital_gains=4_000,
            realized_capital_losses=1_000,
            rrsp_deduction=10_000,
        )

        result = calculate_tax_from_events(events, "ON", 2022)

        self.assertEqual(result["net_capital_gain_before_inclusion"], 3_000)
        self.assertEqual(result["capital_gains_inclusion_rate"], 0.5)
        self.assertEqual(result["taxable_capital_gains"], 1_500)
        self.assertEqual(result["total_income_before_deductions"], 102_500)
        self.assertEqual(result["taxable_income"], 92_500)
        self.assertEqual(
            result["combined_tax_payable"],
            calculate_tax(102_500, "ON", 2022, rrsp_deduction=10_000)[
                "combined_tax_payable"
            ],
        )

    def test_inclusion_rate_is_loaded_for_each_supported_year(self):
        for year in range(2022, 2027):
            with self.subTest(year=year):
                result = calculate_tax_from_events(
                    TaxableEvents(ordinary_income=50_000, realized_capital_gains=2_000),
                    "ON",
                    year,
                )
                self.assertEqual(result["capital_gains_inclusion_rate"], 0.5)
                self.assertEqual(result["taxable_capital_gains"], 1_000)

    def test_excess_current_year_losses_do_not_reduce_ordinary_income(self):
        result = calculate_tax_from_events(
            TaxableEvents(
                ordinary_income=100_000,
                realized_capital_gains=2_000,
                realized_capital_losses=5_000,
            ),
            "ON",
            2022,
        )

        self.assertEqual(result["taxable_capital_gains"], 0)
        self.assertEqual(result["unused_net_capital_loss"], 1_500)
        self.assertEqual(result["total_income_before_deductions"], 100_000)

    def test_interest_and_rrsp_withdrawals_are_income(self):
        result = calculate_tax_from_events(
            TaxableEvents(
                ordinary_income=40_000,
                interest_income=1_000,
                rrsp_withdrawals=5_000,
            ),
            "ON",
            2022,
        )
        self.assertEqual(result["total_income_before_deductions"], 46_000)

    def test_invalid_events_are_rejected(self):
        with self.assertRaises(ValueError):
            TaxableEvents(interest_income=-1)
        with self.assertRaises(ValueError):
            TaxableEvents(ordinary_income=float("nan"))
        with self.assertRaises(ValueError):
            calculate_tax_from_events(
                TaxableEvents(ordinary_income=10_000, rrsp_deduction=10_001),
                "ON",
                2022,
            )


if __name__ == "__main__":
    unittest.main()

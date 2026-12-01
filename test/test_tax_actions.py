import unittest
from dataclasses import replace

from optimizer import TaxAction, TaxActionCase, evaluate_tax_action, evolve_tax_actions
from tax_engine import TaxableEvents, calculate_tax_from_events


class TestTaxActionSearch(unittest.TestCase):
    def setUp(self):
        self.case = TaxActionCase(
            year=2026, province="ON", ordinary_income=90000,
            interest_income=1000, realized_capital_gains=4000,
            rrsp_room=2000, fhsa_room=1000, prior_loss_balance=1000,
            available_cash=2000, fhsa_eligible=True, step=500,
        )

    def test_constraints_are_hard_rejections(self):
        for action in (TaxAction(2500, 0, 0), TaxAction(1500, 1000, 0),
                       TaxAction(0, 0, 1500)):
            with self.assertRaises(ValueError):
                evaluate_tax_action(self.case, action)
        ineligible = TaxActionCase(**{**self.case.__dict__, "fhsa_eligible": False})
        with self.assertRaises(ValueError):
            evaluate_tax_action(ineligible, TaxAction(0, 500, 0))

    def test_loss_deduction_is_capped_by_taxable_gains(self):
        with self.assertRaises(ValueError):
            calculate_tax_from_events(TaxableEvents(
                ordinary_income=90000, realized_capital_gains=1000,
                prior_year_net_capital_loss_deduction=1000,
            ), "ON", 2026)
        result = evaluate_tax_action(self.case, TaxAction(0, 0, 1000))
        self.assertEqual(result.tax["taxable_income"], 92000)

    def test_evolution_matches_exhaustive_small_case(self):
        candidates = []
        for rrsp in range(0, 2001, 500):
            for fhsa in range(0, 1001, 500):
                for loss in range(0, 1001, 500):
                    if rrsp + fhsa <= 2000:
                        candidates.append(evaluate_tax_action(self.case, TaxAction(rrsp, fhsa, loss)))
        exact = min(candidates, key=lambda x: (x.tax["combined_tax_payable"], -x.cash_remaining))
        found = evolve_tax_actions(self.case, population_size=20, generations=20, seed=7)
        self.assertEqual(found.best.tax["combined_tax_payable"], exact.tax["combined_tax_payable"])
        self.assertEqual(found.best.cash_remaining, exact.cash_remaining)
        self.assertEqual(found.baseline_tax["combined_tax_payable"],
                         evaluate_tax_action(self.case, TaxAction(0, 0, 0)).tax["combined_tax_payable"])
        self.assertEqual(len({item.action for item in found.evaluations}), len(found.evaluations))
        self.assertIn(found.best, found.evaluations)
        self.assertIn(found.best_projected_value, found.evaluations)
        self.assertIn(TaxAction(0, 0, 0), {item.action for item in found.evaluations})

    def test_projected_value_and_pareto_tradeoff(self):
        case = replace(self.case, rrsp_return=-0.5, fhsa_return=-0.5)
        candidates = []
        for rrsp in range(0, 2001, 500):
            for fhsa in range(0, 1001, 500):
                for loss in range(0, 1001, 500):
                    if rrsp + fhsa <= 2000:
                        candidates.append(evaluate_tax_action(case, TaxAction(rrsp, fhsa, loss)))
        exact_value = max(candidates, key=lambda x: x.projected_year_end_value_before_withdrawal_tax)
        found = evolve_tax_actions(case, population_size=20, generations=20, seed=7)
        self.assertEqual(found.best_projected_value.projected_year_end_value_before_withdrawal_tax,
                         exact_value.projected_year_end_value_before_withdrawal_tax)
        self.assertGreater(found.best.tax_savings, found.best_projected_value.tax_savings)
        self.assertEqual(found.best_projected_value.cash_remaining, 2000)
        for left in found.pareto:
            for right in found.pareto:
                if left is right:
                    continue
                left_objectives = (left.tax["combined_tax_payable"],
                                   -left.projected_year_end_value_before_withdrawal_tax,
                                   -left.cash_remaining)
                right_objectives = (right.tax["combined_tax_payable"],
                                    -right.projected_year_end_value_before_withdrawal_tax,
                                    -right.cash_remaining)
                self.assertFalse(all(a <= b for a, b in zip(left_objectives, right_objectives))
                                 and any(a < b for a, b in zip(left_objectives, right_objectives)))


if __name__ == "__main__":
    unittest.main()

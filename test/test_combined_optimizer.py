import unittest
from dataclasses import replace

from investment_engine import AccountType, AccountYearInput, simulate_year
from optimizer import (
    CombinedAction, CombinedCase, TaxActionCase,
    evaluate_combined_plan, evolve_combined,
)


class TestCombinedOptimizer(unittest.TestCase):
    def setUp(self):
        self.case = CombinedCase(
            tax=TaxActionCase(
                year=2026, province="ON", ordinary_income=90000,
                interest_income=0, realized_capital_gains=2000,
                rrsp_room=1000, fhsa_room=500, prior_loss_balance=500,
                available_cash=2000, fhsa_eligible=True, step=500,
                rrsp_return=0.04, fhsa_return=0.06,
            ),
            tfsa_room=1000, tfsa_return=0.07,
            non_registered_limit=2000,
            non_registered_price_return=0.10,
            non_registered_interest_rate=0.02,
            non_registered_sale_fraction=0.5,
        )

    def test_fhsa_and_tfsa_are_simulated_as_distinct_accounts(self):
        portfolio = simulate_year([
            AccountYearInput("fhsa", AccountType.FHSA, 0, contribution=500, annual_return=0.06),
            AccountYearInput("tfsa", AccountType.TFSA, 0, contribution=500, annual_return=0.07),
        ])
        self.assertEqual(portfolio.closing_total, 1065)
        self.assertEqual(portfolio.rrsp_deduction_claimed, 0)

    def test_investment_events_flow_to_tax_and_value(self):
        action = CombinedAction(500, 500, 0, 1000, 500)
        result = evaluate_combined_plan(self.case, action)
        self.assertEqual(result.investment_events["non_registered_interest"], 20)
        self.assertEqual(result.investment_events["non_registered_realized_gains"], 50)
        self.assertEqual(result.tax["interest_income"], 20)
        self.assertEqual(result.tax["realized_capital_gains"], 2050)
        self.assertEqual(result.tax["fhsa_deduction"], 500)
        self.assertEqual(result.tax["rrsp_deduction"], 500)
        self.assertEqual(result.investment_events["account_closing_values"]["TFSA"], 0)
        self.assertEqual(result.cash_remaining, 0)
        self.assertEqual(result.projected_year_end_value_before_withdrawal_tax,
                         round(520 + 530 + 1120 + result.tax_savings, 2))

    def test_room_cash_and_loss_limits(self):
        for action in (
            CombinedAction(1500, 0, 0, 0, 0),
            CombinedAction(0, 1000, 0, 0, 0),
            CombinedAction(0, 0, 1500, 0, 0),
            CombinedAction(0, 0, 0, 2500, 0),
            CombinedAction(1000, 500, 1000, 0, 0),
            CombinedAction(0, 0, 0, 0, 1000),
        ):
            with self.assertRaises(ValueError):
                evaluate_combined_plan(self.case, action)

    def test_legacy_optimizer_seeds_are_rechecked_and_comparison_runs(self):
        settings = dict(population_size=16, generations=8, seed=3,
                        investment_seed_population=8, investment_seed_generations=3)
        seeded = evolve_combined(self.case, use_investment_seeds=True, **settings)
        unseeded = evolve_combined(self.case, use_investment_seeds=False, **settings)
        self.assertGreater(seeded.legacy_optimizer_evaluations, 0)
        self.assertGreater(seeded.investment_seed_count, 0)
        self.assertEqual(unseeded.legacy_optimizer_evaluations, 0)
        self.assertEqual(unseeded.investment_seed_count, 0)
        self.assertIn(seeded.best_tax, seeded.evaluations)
        self.assertIn(seeded.best_value, seeded.evaluations)
        for item in seeded.evaluations:
            self.assertLessEqual(sum((item.action.rrsp_contribution,
                                      item.action.fhsa_contribution,
                                      item.action.tfsa_contribution,
                                      item.action.non_registered_contribution)),
                                 self.case.tax.available_cash)

    def test_generation_history_captures_selected_populations_without_changing_result(self):
        settings = dict(population_size=12, generations=5, seed=8,
                        use_investment_seeds=False)
        ordinary = evolve_combined(self.case, **settings)
        traced = evolve_combined(self.case, capture_history=True, **settings)
        self.assertEqual(ordinary.generation_history, ())
        self.assertEqual([snap.number for snap in traced.generation_history], list(range(6)))
        self.assertEqual(ordinary.best_tax, traced.best_tax)
        self.assertEqual(ordinary.best_value, traced.best_value)
        self.assertEqual(ordinary.pareto, traced.pareto)
        evaluated = {item.action for item in traced.evaluations}
        for snapshot in traced.generation_history:
            self.assertTrue(snapshot.population)
            self.assertLessEqual(len(snapshot.population), settings["population_size"])
            self.assertTrue(all(item.action in evaluated for item in snapshot.population))

    def test_cash_reserve_is_a_constraint_and_liquidity_is_not_an_objective(self):
        case = replace(self.case, minimum_cash_reserve=750)
        with self.assertRaises(ValueError):
            evaluate_combined_plan(case, CombinedAction(1000, 500, 0, 0, 0))
        found = evolve_combined(case, population_size=12, generations=5,
                                seed=4, use_investment_seeds=True,
                                investment_seed_population=8,
                                investment_seed_generations=3)
        self.assertTrue(all(item.cash_remaining >= 750 for item in found.evaluations))
        self.assertTrue(all(len(item.objectives) == 2 for item in found.evaluations))
        self.assertEqual(found.best_tax.tax["combined_tax_payable"],
                         min(item.tax["combined_tax_payable"] for item in found.evaluations))
        self.assertEqual(found.best_value.projected_gain_before_withdrawal_tax,
                         max(item.projected_gain_before_withdrawal_tax for item in found.evaluations))
        for front_item in found.pareto:
            self.assertFalse(any(
                all(left <= right for left, right in zip(other.objectives, front_item.objectives))
                and any(left < right for left, right in zip(other.objectives, front_item.objectives))
                for other in found.evaluations
            ))
        with self.assertRaises(ValueError):
            replace(case, minimum_cash_reserve=2500)

    def test_tfsa_can_win_value_when_its_return_is_high(self):
        case = CombinedCase(
            tax=TaxActionCase(2026, "ON", 0, 0, 0, 0, 0, 0, 1000, step=500),
            tfsa_room=1000, tfsa_return=0.2,
            non_registered_limit=0, non_registered_price_return=0,
        )
        found = evolve_combined(case, population_size=8, generations=5,
                                use_investment_seeds=False)
        self.assertEqual(found.best_value.action.tfsa_contribution, 1000)
        self.assertEqual(found.best_value.projected_gain_before_withdrawal_tax, 200)

    def test_recommendation_does_not_spend_losses_without_tax_benefit(self):
        case = CombinedCase(
            tax=TaxActionCase(2026, "ON", 0, 0, 1000, 0, 0, 500, 1000, step=500),
            tfsa_room=1000, tfsa_return=0.2,
            non_registered_limit=0, non_registered_price_return=0,
        )
        found = evolve_combined(case, population_size=8, generations=5,
                                use_investment_seeds=False)
        self.assertEqual(found.best_value.action.tfsa_contribution, 1000)
        self.assertEqual(found.best_value.action.prior_losses_used, 0)
        self.assertIn(found.best_value, found.evaluations)

    def test_non_registered_loss_reduces_usable_prior_loss(self):
        case = replace(self.case,
            tax=replace(self.case.tax, realized_capital_gains=1000),
            non_registered_price_return=-0.5,
            non_registered_sale_fraction=1.0,
            non_registered_interest_rate=0,
        )
        with self.assertRaises(ValueError):
            evaluate_combined_plan(case, CombinedAction(0, 0, 0, 1000, 500))
        valid = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 1000, 250))
        self.assertEqual(valid.investment_events["non_registered_realized_losses"], 500)
        self.assertEqual(valid.tax["taxable_capital_gains"], 250)
        self.assertEqual(valid.tax["prior_year_net_capital_loss_deduction"], 250)

    def test_sale_gene_changes_realized_gain_and_cash(self):
        action = CombinedAction(0, 0, 0, 1000, 0, non_registered_sale_fraction=0.25)
        partial = evaluate_combined_plan(self.case, action)
        full = evaluate_combined_plan(
            self.case, replace(action, non_registered_sale_fraction=1.0))
        self.assertEqual(partial.investment_events["non_registered_realized_gains"], 25)
        self.assertEqual(full.investment_events["non_registered_realized_gains"], 100)
        self.assertEqual(partial.investment_events["non_registered_ending_cash"], 295)
        self.assertEqual(full.investment_events["non_registered_ending_cash"], 1120)
        self.assertEqual(partial.investment_events["non_registered_ending_value"],
                         full.investment_events["non_registered_ending_value"])
        self.assertLess(partial.tax["combined_tax_payable"], full.tax["combined_tax_payable"])
        with self.assertRaises(ValueError):
            evaluate_combined_plan(self.case, replace(action, non_registered_sale_fraction=1.01))

    def test_search_can_change_sale_fraction_or_keep_the_case_value_fixed(self):
        case = replace(
            self.case,
            tax=replace(self.case.tax, rrsp_room=0, fhsa_room=0),
            tfsa_room=0,
            non_registered_sale_fraction=0.37,
        )
        settings = dict(population_size=12, generations=5, use_investment_seeds=False)
        variable = evolve_combined(case, **settings)
        fixed = evolve_combined(case, optimize_sale_fraction=False, **settings)
        fractions = {item.action.non_registered_sale_fraction for item in variable.evaluations
                     if item.action.non_registered_contribution > 0}
        self.assertIn(0.37, fractions)
        self.assertIn(0.0, fractions)
        self.assertIn(1.0, fractions)
        self.assertTrue(fractions <= {0.0, 0.25, 0.37, 0.5, 0.75, 1.0})
        self.assertTrue(all(item.action.non_registered_sale_fraction == 0.0
                            for item in variable.evaluations
                            if item.action.non_registered_contribution == 0))
        self.assertTrue(all(item.action.non_registered_sale_fraction is None
                            and item.investment_events["non_registered_sale_fraction"] == 0.37
                            for item in fixed.evaluations))
        self.assertEqual(variable.best_value.action.non_registered_sale_fraction, 0.0)
        self.assertGreater(variable.best_value.projected_gain_before_withdrawal_tax,
                           fixed.best_value.projected_gain_before_withdrawal_tax)

    def test_search_repairs_loss_claim_using_the_candidate_sale_fraction(self):
        case = replace(
            self.case,
            tax=replace(self.case.tax, realized_capital_gains=1000),
            non_registered_price_return=-0.5,
        )
        result = evolve_combined(case, population_size=24, generations=8,
                                 use_investment_seeds=False)
        sales_with_loss = [
            item for item in result.evaluations
            if item.investment_events["non_registered_realized_losses"] > 0
        ]
        self.assertTrue(sales_with_loss)
        self.assertTrue(all(item.action.prior_losses_used == 0 for item in sales_with_loss))

    def test_resp_grant_counts_toward_education_value_only(self):
        case = replace(self.case, resp_room=2000, resp_basic_grant_room=100, resp_return=0.05)
        baseline = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0))
        funded = evaluate_combined_plan(
            case, CombinedAction(0, 0, 0, 0, 0, resp_contribution=1000))
        self.assertEqual(funded.tax, baseline.tax)
        self.assertEqual(funded.cash_remaining, 1000)
        self.assertEqual(funded.estimated_liquid_cash, 1000)
        self.assertEqual(funded.investment_events["resp_basic_grant"], 100)
        self.assertEqual(funded.investment_events["resp_ending_balance"], 1155)
        self.assertEqual(funded.projected_gain_before_withdrawal_tax, 155)
        self.assertEqual(funded.projected_gain_excluding_resp, -1000)
        with self.assertRaisesRegex(ValueError, "minimum_cash_reserve"):
            evaluate_combined_plan(
                replace(case, minimum_cash_reserve=100),
                CombinedAction(1000, 0, 0, 0, 0, resp_contribution=1000),
            )
        with self.assertRaisesRegex(ValueError, "RESP contribution exceeds"):
            evaluate_combined_plan(
                self.case, CombinedAction(0, 0, 0, 0, 0, resp_contribution=500))

    def test_resp_gene_uses_shared_budget_in_either_sale_mode(self):
        case = replace(
            self.case, resp_room=2000, resp_basic_grant_room=500,
            resp_return=0.25, minimum_cash_reserve=500,
        )
        for optimize_sale_fraction in (False, True):
            with self.subTest(optimize_sale_fraction=optimize_sale_fraction):
                result = evolve_combined(
                    case, population_size=16, generations=8,
                    optimize_sale_fraction=optimize_sale_fraction,
                )
                self.assertTrue(all(item.cash_remaining >= 500 for item in result.evaluations))
                self.assertTrue(all(0 <= item.action.resp_contribution <= 1500
                                    for item in result.evaluations))
                self.assertEqual(result.best_value.action.resp_contribution, 1500)
                self.assertEqual(result.best_value.investment_events["resp_basic_grant"], 300)


if __name__ == "__main__":
    unittest.main()

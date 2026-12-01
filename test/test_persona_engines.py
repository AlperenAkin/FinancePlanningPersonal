"""Small arithmetic and search checks for the four persona paths."""

import unittest

from optimizer import (CombinedAction, CombinedCase, PersonaInputs,
                       TaxActionCase, evaluate_combined_plan, evolve_combined)


def make_case(persona: PersonaInputs, ordinary_income: float = 80_000) -> CombinedCase:
    return CombinedCase(
        tax=TaxActionCase(
            year=2025, province="ON", ordinary_income=ordinary_income,
            interest_income=0, realized_capital_gains=0,
            rrsp_room=1000, fhsa_room=0, prior_loss_balance=0,
            available_cash=2000, step=500, rrsp_return=0.04,
        ),
        tfsa_room=2000, tfsa_return=0.06,
        non_registered_limit=0, non_registered_price_return=0.0,
        persona=persona,
    )


class TestPersonaEngines(unittest.TestCase):
    def test_student_transfer_uses_remaining_tuition_and_recipient_tax(self):
        case = make_case(PersonaInputs(kind="student", tuition_current_year=10_000,
                                       tuition_recipient_income=100_000), 10_000)
        before = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0))
        after = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0,
                                                             persona_decision=5000))
        self.assertEqual(after.tax["tuition_transferred"], 5000)
        self.assertAlmostEqual(before.tax["combined_tax_payable"] -
                               after.tax["combined_tax_payable"], 725, places=2)
        self.assertEqual(after.tax["student_tax_payable"], before.tax["student_tax_payable"])

    def test_student_interest_claim_and_recipient_choice_change_household_tax(self):
        case = make_case(PersonaInputs(
            kind="student", tuition_current_year=10_000,
            tuition_recipient_income=0,
            tuition_alternate_recipient_income=100_000,
            student_loan_interest_available=1000), 20_000)
        first = evaluate_combined_plan(case, CombinedAction(
            0, 0, 0, 0, 0, persona_decision=5000))
        second = evaluate_combined_plan(case, CombinedAction(
            0, 0, 0, 0, 0, persona_decision=5000,
            student_loan_interest_claim=1000, tuition_recipient_choice=1))
        self.assertEqual(second.tax["student_loan_interest_claimed"], 1000)
        self.assertEqual(second.tax["tuition_recipient_choice"], 1)
        self.assertLess(second.tax["combined_tax_payable"],
                        first.tax["combined_tax_payable"])
        with self.assertRaises(ValueError):
            evaluate_combined_plan(case, CombinedAction(
                0, 0, 0, 0, 0, student_loan_interest_claim=1500))

    def test_employee_receipt_claim_reduces_tax_without_spending_cash_again(self):
        case = make_case(PersonaInputs(kind="employee", donation_receipts_available=1000))
        before = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0))
        after = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0,
                                                             persona_decision=1000))
        self.assertLess(after.tax["combined_tax_payable"], before.tax["combined_tax_payable"])
        self.assertEqual(after.cash_remaining, before.cash_remaining)
        with self.assertRaises(ValueError):
            evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0,
                                                        persona_decision=1500))

    def test_employee_workplace_match_funds_rrsp_and_uses_room(self):
        case = make_case(PersonaInputs(
            kind="employee", workplace_contribution_limit=500,
            workplace_match_rate=1.0, workplace_match_limit=500))
        action = CombinedAction(0, 0, 0, 0, 0, workplace_contribution=500)
        result = evaluate_combined_plan(case, action)
        self.assertEqual(result.investment_events["workplace_employer_match"], 500)
        self.assertEqual(result.investment_events["account_closing_values"]["RRSP"], 1040)
        self.assertEqual(result.tax["rrsp_deduction"], 1000)
        self.assertEqual(result.tax["ordinary_income"], 80_500)
        self.assertEqual(result.cash_remaining, 1500)
        with self.assertRaises(ValueError):
            evaluate_combined_plan(case, CombinedAction(
                500, 0, 0, 0, 0, workplace_contribution=500))

    def test_sole_proprietor_cca_reduces_taxable_income(self):
        case = make_case(PersonaInputs(kind="business_sole", business_profit=60_000,
                                       cca_claim_limit=5000))
        before = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0))
        after = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0,
                                                             persona_decision=5000))
        self.assertEqual(before.tax["taxable_income"] - after.tax["taxable_income"], 5000)
        self.assertLess(after.tax["combined_tax_payable"], before.tax["combined_tax_payable"])

    def test_ccpc_salary_reduces_corporate_profit_and_adds_personal_income(self):
        case = make_case(PersonaInputs(kind="business_ccpc", corporate_profit=50_000), 0)
        before = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0))
        after = evaluate_combined_plan(case, CombinedAction(0, 0, 0, 0, 0,
                                                             persona_decision=10_000))
        self.assertEqual(before.tax["corporation_tax_payable"], 6100)
        self.assertEqual(after.tax["corporation_tax_payable"], 4880)
        self.assertEqual(after.tax["ordinary_income"], 10_000)
        self.assertEqual(after.estimated_liquid_cash - before.estimated_liquid_cash,
                         round(10_000 + before.tax["owner_personal_tax_payable"]
                               - after.tax["owner_personal_tax_payable"], 2))

    def test_persona_gene_is_in_the_search(self):
        for kind, inputs in (
            ("student", dict(tuition_current_year=5000, tuition_recipient_income=80_000)),
            ("employee", dict(donation_receipts_available=1000)),
            ("business_sole", dict(business_profit=60_000, cca_claim_limit=1000)),
            ("business_ccpc", dict(corporate_profit=20_000)),
        ):
            with self.subTest(kind=kind):
                case = make_case(PersonaInputs(kind=kind, **inputs))
                result = evolve_combined(case, population_size=12, generations=2,
                                         use_investment_seeds=False)
                self.assertTrue(any(item.action.persona_decision > 0
                                    for item in result.evaluations))
                self.assertTrue(result.pareto)


if __name__ == "__main__":
    unittest.main()

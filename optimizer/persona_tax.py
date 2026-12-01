"""Narrow, one-year Ontario persona adjustments used by the combined search.

Inputs such as tuition, receipts, CCA maximum and corporate profit must be
verified before real use. This module intentionally models only the items
named below; it is not a tax-return preparation engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from tax_engine import TaxableEvents, calculate_tax_from_events
from tax_engine.tax_calculator import calculate_ontario_surtax
from tax_engine.data_loader import load_tax_data


PERSONAS = {"general", "student", "employee", "business_sole", "business_ccpc"}


@dataclass(frozen=True)
class PersonaInputs:
    kind: str = "general"
    tuition_current_year: float = 0.0
    tuition_recipient_income: float = 0.0
    tuition_alternate_recipient_income: float = 0.0
    student_loan_interest_available: float = 0.0
    donation_receipts_available: float = 0.0
    workplace_contribution_limit: float = 0.0
    workplace_match_rate: float = 0.0
    workplace_match_limit: float = 0.0
    business_profit: float = 0.0
    cca_claim_limit: float = 0.0
    corporate_profit: float = 0.0

    def __post_init__(self) -> None:
        if self.kind not in PERSONAS:
            raise ValueError(f"Unknown persona kind: {self.kind}")
        for name in ("tuition_current_year", "tuition_recipient_income",
                     "tuition_alternate_recipient_income", "student_loan_interest_available",
                     "donation_receipts_available", "business_profit",
                     "cca_claim_limit", "corporate_profit",
                     "workplace_contribution_limit", "workplace_match_rate",
                     "workplace_match_limit"):
            value = getattr(self, name)
            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if self.kind == "business_sole" and self.cca_claim_limit > self.business_profit:
            raise ValueError("CCA claim limit cannot exceed this model's business profit")
        if self.kind == "business_ccpc" and self.corporate_profit > 500_000:
            raise ValueError("CCPC model is limited to $500,000 of eligible active business profit")
        if self.workplace_match_rate > 1:
            raise ValueError("workplace_match_rate must be at most 1")


def _apply_nonrefundable_credit(tax: dict, federal_credit: float,
                                ontario_credit: float, year: int) -> dict:
    """Apply supported federal/Ontario credits and recalculate Ontario surtax."""
    tax = dict(tax)
    federal = max(0.0, round(tax["federal_tax_after_bpa"] - federal_credit, 2))
    provincial_base = max(0.0, round(tax["provincial_tax_after_bpa"] - ontario_credit, 2))
    rules = load_tax_data("ON", year)
    surtax = calculate_ontario_surtax(provincial_base, rules["surtax"])
    before_reduction = round(provincial_base + surtax, 2)
    reduction = min(before_reduction, max(0.0,
        round(2 * rules["tax_reduction_basic"] - before_reduction, 2)))
    provincial = max(0.0, round(before_reduction - reduction +
                                tax["ontario_health_premium"], 2))
    tax.update(federal_tax_payable=federal, provincial_tax_payable=provincial,
               provincial_surtax=surtax, ontario_tax_reduction=reduction,
               combined_tax_payable=round(federal + provincial, 2))
    return tax


def persona_tax(events: TaxableEvents, year: int, inputs: PersonaInputs,
                decision: float = 0.0, student_loan_interest_claim: float = 0.0,
                tuition_recipient_choice: int = 0) -> dict:
    """Return the supported current-year combined tax for a persona decision.

    Student objective includes the student and one eligible recipient. The
    student first uses the federal tuition amount needed to extinguish their
    own federal tax. Ontario has no current-year tuition credit. CCPC assumes
    all profit qualifies for the federal/Ontario small-business rates and
    permits salary or retention, but no dividend distribution.
    """
    if year != 2025 and inputs.kind != "general":
        raise ValueError("Persona tax adjustments currently support tax year 2025 only")
    if not isfinite(decision) or decision < 0:
        raise ValueError("Persona decision must be finite and non-negative")
    if (not isfinite(student_loan_interest_claim) or student_loan_interest_claim < 0
            or student_loan_interest_claim > inputs.student_loan_interest_available):
        raise ValueError("Student-loan interest claim exceeds verified paid interest")
    if tuition_recipient_choice not in (0, 1):
        raise ValueError("Tuition recipient choice must be 0 or 1")
    kind = inputs.kind
    if kind != "student" and (student_loan_interest_claim or tuition_recipient_choice):
        raise ValueError("Student-specific decisions require the student engine")
    if kind == "business_sole":
        if decision > inputs.cca_claim_limit + 1e-8:
            raise ValueError("CCA claim exceeds verified maximum")
        events = TaxableEvents(**{**vars(events),
                                  "ordinary_income": events.ordinary_income - decision})
    if kind == "business_ccpc":
        if decision > inputs.corporate_profit + 1e-8:
            raise ValueError("Owner salary exceeds corporate profit")
        events = TaxableEvents(**{**vars(events),
                                  "ordinary_income": events.ordinary_income + decision})
    tax = calculate_tax_from_events(events, "ON", year)
    if kind == "general":
        return tax
    tax = dict(tax)
    if kind == "student":
        recipient = calculate_tax_from_events(
            TaxableEvents(ordinary_income=inputs.tuition_recipient_income), "ON", year)
        alternate = (calculate_tax_from_events(
            TaxableEvents(ordinary_income=inputs.tuition_alternate_recipient_income), "ON", year)
            if inputs.tuition_alternate_recipient_income else None)
        if tuition_recipient_choice and alternate is None:
            raise ValueError("Alternate tuition recipient was not supplied")
        rate = load_tax_data("federal", year)["brackets"][0]["rate"]
        if student_loan_interest_claim:
            federal_interest_credit = round(student_loan_interest_claim * rate, 2)
            ontario_interest_credit = round(student_loan_interest_claim * 0.0505, 2)
            tax = _apply_nonrefundable_credit(tax, federal_interest_credit,
                                              ontario_interest_credit, year)
        student_federal_available = tax.get("federal_tax_payable", tax["federal_tax_after_bpa"])
        tuition = inputs.tuition_current_year
        required_use = min(tuition, student_federal_available / rate)
        transferable = max(0.0, min(5000.0, tuition - required_use))
        transfer = min(decision, transferable)
        student_credit = min(student_federal_available, round(required_use * rate, 2))
        selected = alternate if tuition_recipient_choice else recipient
        recipient_credit = min(selected["federal_tax_after_bpa"],
                               round(transfer * rate, 2))
        tax["student_tax_payable"] = round(tax["combined_tax_payable"] - student_credit, 2)
        recipient_total = recipient["combined_tax_payable"] + (
            alternate["combined_tax_payable"] if alternate else 0.0)
        tax["recipient_tax_payable"] = round(recipient_total - recipient_credit, 2)
        tax["tax_scope"] = "student_plus_eligible_recipients"
        tax["student_loan_interest_claimed"] = round(student_loan_interest_claim, 2)
        tax["tuition_recipient_choice"] = tuition_recipient_choice
        tax["student_federal_tuition_credit_applied"] = student_credit
        tax["recipient_federal_tuition_credit_applied"] = recipient_credit
        tax["tuition_used_by_student"] = round(required_use, 2)
        tax["tuition_transferred"] = round(transfer, 2)
        tax["combined_tax_payable"] = round(tax["student_tax_payable"] +
                                            tax["recipient_tax_payable"], 2)
    elif kind == "employee":
        if decision > inputs.donation_receipts_available + 1e-8:
            raise ValueError("Donation claim exceeds verified receipts")
        if decision > 0.75 * tax["taxable_income"] + 1e-8:
            raise ValueError("Donation claim exceeds this model's conservative 75% income limit")
        if tax["taxable_income"] > load_tax_data("federal", year)["brackets"][-1]["from"]:
            raise ValueError("Employee donation model excludes the highest federal bracket")
        # A receipt claim changes federal and Ontario non-refundable credits.
        # The Ontario surtax is recomputed on provincial tax after this credit.
        first = min(decision, 200.0)
        rest = max(0.0, decision - 200.0)
        federal_credit = round(first * 0.145 + rest * 0.29, 2)
        provincial_credit = round(first * 0.0505 + rest * 0.1116, 2)
        tax = _apply_nonrefundable_credit(tax, federal_credit, provincial_credit, year)
        tax.update(donation_claimed=round(decision, 2),
                   federal_donation_credit_applied=min(tax["federal_tax_after_bpa"], federal_credit),
                   ontario_donation_credit_nominal=provincial_credit)
    elif kind == "business_sole":
        tax["business_profit_before_cca"] = inputs.business_profit
        tax["cca_claimed"] = round(decision, 2)
    else:
        # 2025 Ontario CCPC, assumed eligible active business income below
        # both small-business limits: 9% federal + 3.2% Ontario.
        remaining_profit = inputs.corporate_profit - decision
        corporation_tax = round(remaining_profit * 0.122, 2)
        tax["owner_salary"] = round(decision, 2)
        tax["corporate_profit_before_salary"] = inputs.corporate_profit
        tax["corporation_tax_payable"] = corporation_tax
        tax["owner_personal_tax_payable"] = tax["combined_tax_payable"]
        tax["combined_tax_payable"] = round(tax["combined_tax_payable"] +
                                            corporation_tax, 2)
    return tax

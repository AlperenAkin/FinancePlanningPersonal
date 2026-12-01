"""Write four reproducible standalone 2025 Ontario persona input examples."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.validate_synthetic_batch import generate_persona_cases  # noqa: E402


def main() -> None:
    destination = ROOT / "data" / "persona_examples"
    destination.mkdir(parents=True, exist_ok=True)
    for case in generate_persona_cases(4, 20261020):
        kind = case["type"]
        tax = case["tax"]
        persona = case["investment"]["persona"]
        if kind == "student":
            tax.update(ordinary_income=25_000, interest_income=0, realized_capital_gains=0)
            persona.update(tuition_current_year=10_000, tuition_recipient_income=20_000,
                           tuition_alternate_recipient_income=100_000,
                           student_loan_interest_available=1000)
        elif kind == "employee":
            tax["ordinary_income"] = 90_000
            persona.update(donation_receipts_available=1000,
                           workplace_contribution_limit=1000,
                           workplace_match_rate=0.5,
                           workplace_match_limit=500)
        elif kind == "business_sole":
            tax["ordinary_income"] = 80_000
            persona.update(business_profit=60_000, cca_claim_limit=5000)
        else:
            tax["ordinary_income"] = 0
            persona["corporate_profit"] = 50_000
        filename = destination / f"{case['type']}.json"
        filename.write_text(json.dumps({
            "tax": case["tax"],
            "investment": case["investment"],
            "account_risk_scores": case["account_risk_scores"],
        }, indent=2) + "\n", encoding="utf-8")
        print(filename)


if __name__ == "__main__":
    main()

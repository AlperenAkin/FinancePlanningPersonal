"""Summarize saved seeded outcomes by persona without rerunning the optimizer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    results = json.loads((args.source_dir / "results.json").read_text(encoding="utf-8"))
    report = json.loads((args.source_dir / "report.json").read_text(encoding="utf-8"))
    if len(results) != report["completed_cases"] or report["issue_count"]:
        raise ValueError("Saved batch is incomplete or has validation issues")
    analysis = {
        "case_count": len(results),
        "search_settings": report["search_settings"],
        "by_type": {},
        "interpretation": (
            "Counts compare each saved seeded endpoint with its own zero-action baseline. "
            "Projected gain includes modeled tax savings and assumed one-year growth; "
            "it is not realized investment profit. These are internal consistency results."
        ),
    }
    for kind in sorted({row["type"] for row in results}):
        rows = [row for row in results if row["type"] == kind]
        tax_savings = [round(row["seeded"]["baseline_tax"]
                             - row["seeded"]["best_tax"]["tax"], 2) for row in rows]
        gains = [row["seeded"]["best_value"]["projected_gain"] for row in rows]
        analysis["by_type"][kind] = {
            "cases": len(rows),
            "lower_tax_cases": sum(value > 0 for value in tax_savings),
            "positive_projected_gain_cases": sum(value > 0 for value in gains),
            "both_cases": sum(saving > 0 and gain > 0
                              for saving, gain in zip(tax_savings, gains)),
            "persona_gene_used_in_best_tax_cases": sum(
                row["seeded"]["best_tax"]["action"]["persona_decision"] > 0
                for row in rows),
            "persona_gene_used_in_best_gain_cases": sum(
                row["seeded"]["best_value"]["action"]["persona_decision"] > 0
                for row in rows),
            "additional_gene_use_in_best_tax": {
                gene: sum(row["seeded"]["best_tax"]["action"].get(gene, 0) > 0
                          for row in rows)
                for gene in ("student_loan_interest_claim", "tuition_recipient_choice",
                             "workplace_contribution")
            },
            "additional_gene_use_in_best_gain": {
                gene: sum(row["seeded"]["best_value"]["action"].get(gene, 0) > 0
                          for row in rows)
                for gene in ("student_loan_interest_claim", "tuition_recipient_choice",
                             "workplace_contribution")
            },
            "median_best_tax_savings": round(median(tax_savings), 2),
            "median_best_projected_gain": round(median(gains), 2),
        }
    destination = args.source_dir / "analysis.json"
    destination.write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(analysis, indent=2))


if __name__ == "__main__":
    main()

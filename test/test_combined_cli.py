"""End-to-end checks of the combined optimizer's JSON interface."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestCombinedCLI(unittest.TestCase):
    def test_resp_funding_and_fixed_sale_mode_reach_summary_and_log(self):
        case = {
            "tax": {
                "year": 2026, "province": "ON", "ordinary_income": 90000,
                "interest_income": 0, "realized_capital_gains": 0,
                "rrsp_room": 0, "fhsa_room": 0, "prior_loss_balance": 0,
                "available_cash": 3500,
            },
            "investment": {
                "tfsa_room": 0, "tfsa_return": 0,
                "non_registered_limit": 1000, "non_registered_price_return": 0.10,
                "non_registered_sale_fraction": 0.37,
                "resp_room": 2500, "resp_basic_grant_room": 500, "resp_return": 0.04,
            },
        }
        with TemporaryDirectory() as directory:
            input_path = Path(directory) / "case.json"
            input_path.write_text(json.dumps(case), encoding="utf-8")
            summary_path = Path(directory) / "summary.json"
            log_path = Path(directory) / "log.json"
            command = [
                sys.executable, str(ROOT / "optimize_combined.py"), str(input_path),
                "--skip-comparison", "--population", "12", "--generations", "5",
                "--resp-risk-score", "1", "--simulations", "100",
                "--summary-file", str(summary_path), "--log-file", str(log_path),
            ]

            for fixed in (False, True):
                with self.subTest(fixed_sale_fraction=fixed):
                    flags = ["--fixed-sale-fraction"] if fixed else []
                    result = subprocess.run(command + flags, cwd=ROOT, capture_output=True,
                                            text=True, timeout=20)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    summary = json.loads(summary_path.read_text(encoding="utf-8"))
                    log = json.loads(log_path.read_text(encoding="utf-8"))
                    self.assertEqual(summary, log["summary"])
                    self.assertEqual(summary["optimize_sale_fraction"], not fixed)
                    winner = summary["with_investment_seeds"]["best_projected_gain"]
                    self.assertEqual(winner["action"]["resp_contribution"], 2500)
                    self.assertEqual(winner["action"]["non_registered_contribution"], 1000)
                    events = winner["investment_events"]
                    self.assertEqual(events["non_registered_sale_fraction"], 0.37 if fixed else 0)
                    self.assertEqual(events["non_registered_realized_gains"], 37 if fixed else 0)
                    self.assertEqual(events["resp_basic_grant"], 500)
                    self.assertEqual(events["resp_ending_balance"], 3120)
                    self.assertEqual(
                        winner["projected_gain_excluding_resp"],
                        round(winner["projected_gain_before_withdrawal_tax"] - 3120, 2),
                    )
                    (allocation,) = summary["full_pipeline"]["account_asset_searches"]
                    self.assertEqual(allocation["account_type"], "RESP")
                    self.assertEqual(allocation["contribution"], 2500)
                    self.assertEqual(allocation["amount_invested"], 3000)
                    self.assertEqual(allocation["risk_score_ceiling"], 1)

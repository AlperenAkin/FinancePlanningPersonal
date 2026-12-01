"""Offline checks for the Yahoo history downloader."""

import sys
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

from scripts.download_monthly_history import download_monthly_adjusted, parse_symbol_map


class FakeSeries:
    def items(self):
        return [
            (datetime(2025, 1, 1), 123.45),
            (datetime(2025, 2, 1), 126.10),
        ]


class FakeHistory:
    empty = False
    columns = ["Adj Close"]

    def __getitem__(self, column):
        if column != "Adj Close":
            raise KeyError(column)
        return FakeSeries()


class TestYahooHistoryDownloader(unittest.TestCase):
    def test_parses_provider_symbol_overrides(self):
        self.assertEqual(
            parse_symbol_map(["VFV=VFV.TO", "XEQT=XEQT.TO"]),
            {"VFV": "VFV.TO", "XEQT": "XEQT.TO"},
        )

    def test_rejects_invalid_symbol_override(self):
        with self.assertRaisesRegex(ValueError, "expected CATALOG=YAHOO"):
            parse_symbol_map(["VFV.TO"])

    def test_requests_monthly_adjusted_close_with_compatible_settings(self):
        calls = []

        class FakeTicker:
            def __init__(self, symbol):
                calls.append(("ticker", symbol))

            def history(self, **kwargs):
                calls.append(("history", kwargs))
                return FakeHistory()

        fake_yfinance = SimpleNamespace(Ticker=FakeTicker)
        with patch.dict(sys.modules, {"yfinance": fake_yfinance}):
            prices = download_monthly_adjusted("VFV.TO")

        self.assertEqual(calls[0], ("ticker", "VFV.TO"))
        self.assertEqual(calls[1][1], {
            "start": "1900-01-01",
            "interval": "1mo",
            "auto_adjust": False,
            "actions": False,
            "repair": False,
        })
        self.assertEqual(prices, [("2025-01-01", 123.45), ("2025-02-01", 126.10)])

    def test_rejects_missing_adjusted_close_data(self):
        class MissingAdjustedHistory:
            empty = False
            columns = ["Close"]

        fake_yfinance = SimpleNamespace(
            Ticker=lambda _symbol: SimpleNamespace(
                history=lambda **_kwargs: MissingAdjustedHistory()
            )
        )
        with patch.dict(sys.modules, {"yfinance": fake_yfinance}):
            with self.assertRaisesRegex(RuntimeError, "no adjusted monthly history"):
                download_monthly_adjusted("BAD")


if __name__ == "__main__":
    unittest.main()

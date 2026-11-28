import sys, unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as runner  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ist(y, m, d, h, mi):
    return datetime(y, m, d, h, mi, tzinfo=IST).timestamp()


class FastLane(unittest.TestCase):
    def test_session_window(self):
        self.assertTrue(runner.in_session(ist(2026, 11, 30, 9, 20)))      # Monday
        self.assertTrue(runner.in_session(ist(2026, 11, 30, 15, 31)))
        self.assertFalse(runner.in_session(ist(2026, 11, 30, 15, 40)))
        self.assertFalse(runner.in_session(ist(2026, 11, 30, 9, 5)))
        self.assertFalse(runner.in_session(ist(2026, 11, 28, 11, 0)))     # Saturday

    def test_quote_table_keeps_only_valid_prices(self):
        resp = {"quotes": {"SBIN": {"ltp": 1125.5, "change_pct": 0.4, "exchange_trade_timestamp": 1795773540.0},
                           "BAD": {"ltp": "x"}, "NIFTY": {"ltp": 26000.0}},
                "unavailable": ["TMCV"]}
        t = runner.quote_table(resp, 1795880000, True)
        self.assertEqual(t["count"], 2)
        self.assertEqual(t["rows"]["SBIN"], {"ltp": 1125.5, "chg": 0.4, "ts": 1795773540, "t": 1795880000})
        self.assertEqual(t["rows"]["NIFTY"], {"ltp": 26000.0, "t": 1795880000})
        self.assertEqual(t["unavailable"], ["TMCV"])
        self.assertTrue(t["market_open"])

    def test_delay_and_pacing_constants(self):
        self.assertEqual(runner.CYCLE_DELAY_S, 3)
        self.assertEqual(runner.QUOTE_EVERY_S, 3)
        self.assertGreaterEqual(runner.QUOTE_EVERY_S, 2)   # gateway spaces provider calls 1.05 s apart

    def test_symbol_list_fits_gateway_limit(self):
        symbols = list(runner.SYMBOLS) + list(runner.STOCK_ROSTER)
        self.assertEqual(len(symbols), len(set(symbols)))
        self.assertLessEqual(len(symbols), 73)
        self.assertLessEqual(len(runner.STOCK_ROSTER), 70)

    def test_gateway_route_and_ttl(self):
        src = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
        self.assertIn('"/clone-v2/snapshot/quotes"', src)
        self.assertIn("len(selection) >= 50 and regular_session_now()", src)
        self.assertIn("cache_ttl = min(cache_ttl, 2)", src)

    def test_quote_lane_is_read_only(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text()
        block = src[src.index("def quote_once"):src.index("def quote_loop")]
        self.assertIn("/clone-v2/market/quotes", block)
        self.assertNotIn("order", block.lower())


if __name__ == "__main__":
    unittest.main()

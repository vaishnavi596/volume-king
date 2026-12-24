import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import clone_signal_runner as r  # noqa: E402
import test_clone_signal_runner as base  # noqa: E402

NOW = base.NOW


class OldLane(unittest.TestCase):
    def test_cause_only_the_tick_time_mark_fails(self):
        resp = base.response(base.bars())
        q = {"exchange_trade_timestamp": NOW - 3, "timestamp_origin": "DHAN_QUOTE_LAST_TRADE_TIME"}
        self.assertEqual(r.evaluate("NIFTY", "1m", resp, q, NOW)["state"], "LIVE_VERIFIED")
        self.assertEqual(r.evaluate("NIFTY", "1m", resp, dict(q, timestamp_origin="DHAN_WS_TICK"), NOW)["state"], "UNQUALIFIED")

    def run_cycle(self, fail=None):
        calls = []

        def post(path, body, key, timeout=25):
            calls.append((path, body))
            if path.endswith("/quotes"):
                return {"quotes": {s: {"symbol": s, "ltp": 103.4, "exchange_trade_timestamp": NOW - 1,
                                       "timestamp_origin": "DHAN_WS_TICK"} for s in r.SYMBOLS}}
            if path.endswith("/market/candles"):
                if body["symbol"] == fail:
                    raise TimeoutError()
                return {"source": "dhan", "symbol": body["symbol"], "interval": "1m", "bars": base.bars()}
            raise TimeoutError()
        with mock.patch.object(r, "post", post), mock.patch.object(r, "oi_snapshot", lambda *a: {"bullish": 60}):
            return r.cycle("k", NOW, 0, None), calls

    def test_cycle_keeps_what_is_used_and_asks_no_5m(self):
        out, calls = self.run_cycle()
        self.assertEqual(out["symbols"], {s: {} for s in r.SYMBOLS})
        self.assertFalse([b for p, b in calls if p.endswith("/market/candles") and b["interval"] != 1])
        self.assertEqual(set(out["spot"]), set(r.SYMBOLS))
        self.assertEqual(set(out["m_lean"]), set(r.SYMBOLS))
        self.assertEqual(set(out["oi_lean"]), set(r.SYMBOLS))
        self.assertEqual(r.change_events(out, out, NOW), [])

    def test_log_line_is_plain_short_and_names_a_real_error(self):
        line = r.summary(self.run_cycle()[0])
        self.assertNotIn("UNQUALIFIED", line)
        self.assertIn("NIFTY 103.4 c10:30", line)
        self.assertIn("O3", line)
        bad = r.summary(self.run_cycle("SENSEX")[0])
        self.assertIn("SENSEX 103.4 cnone ERR TimeoutError", bad)
        self.assertLess(len(bad) + 60, 220)

    def test_switch_brings_the_old_lane_back(self):
        with mock.patch.object(r, "OLD_SIGNAL_LANE", True):
            out, calls = self.run_cycle()
            self.assertEqual(out["symbols"]["NIFTY"]["1m"]["state"], "UNQUALIFIED")
            self.assertTrue([b for p, b in calls if p.endswith("/market/candles") and b["interval"] == 5])
            self.assertIn("UNQUALIFIED", r.summary(out))


if __name__ == "__main__":
    unittest.main()

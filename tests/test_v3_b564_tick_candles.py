"""B564 (owner 14 Dec 17:55 "हाँ, लगाओ"): tick-built 1m candles, futures quiet window, chain focus, candles 429 lane."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import market_flow as mf  # noqa: E402
import clone_signal_runner as runner  # noqa: E402

M = 1_800_000_000 // 60 * 60   # a minute start


class TickBarsTest(unittest.TestCase):
    def test_minutes_built_from_ticks(self):
        with tempfile.TemporaryDirectory() as d:
            tb = mf.TickBars(Path(d) / mf.TICK_BARS_FILE)
            tb.add("SBIN", M - 5, 99, 1000)            # feed already running before the minute
            tb.add("SBIN", M + 1, 100, 1010)
            tb.add("SBIN", M + 20, 103, 1030)
            tb.add("SBIN", M + 40, 98, 1050)
            tb.add("SBIN", M + 59, 101, 1060)
            tb.add("SBIN", M + 61, 102, 1070)
            self.assertTrue(tb.flush(M + 65))
            bars = mf.read_tick_bars(Path(d) / mf.TICK_BARS_FILE, M + 66)["SBIN"]
            self.assertEqual(bars, [[M, 100, 103, 98, 101, 60.0]])   # first (half) minute dropped, volume = day-volume step

    def test_index_without_volume_and_stale_file(self):
        with tempfile.TemporaryDirectory() as d:
            tb = mf.TickBars(Path(d) / mf.TICK_BARS_FILE)
            tb.add("NIFTY", M - 1, 50)
            tb.add("NIFTY", M + 5, 51)
            tb.add("NIFTY", M + 30, 52)
            tb.flush(M + 70)
            p = Path(d) / mf.TICK_BARS_FILE
            self.assertEqual(mf.read_tick_bars(p, M + 71)["NIFTY"], [[M, 51, 52, 51, 52, 0.0]])
            self.assertEqual(mf.read_tick_bars(p, M + 200), {})   # feed stopped -> nothing

    def test_merge_needs_last_closed_minute(self):
        api = [[M - 120, 1, 1, 1, 1, 5], [M - 60, 2, 2, 2, 2, 5], [M, 3, 3, 3, 3, 1]]   # API's last bar half finished
        tick = [[M, 3, 4, 3, 4, 9]]
        self.assertEqual(mf.merge_tick_bars(api, tick, M + 70), api[:2] + tick)
        self.assertIsNone(mf.merge_tick_bars(api, tick, M + 130))   # tick bars behind -> ask the API
        self.assertIsNone(mf.merge_tick_bars(api, [], M + 70))


class RunnerUse(unittest.TestCase):
    def tearDown(self):
        runner._API_RAW.pop("SBIN", None)
        runner.BOX_STATE.get("c_t", {}).pop("SBIN", None)

    def test_api_skipped_only_when_recent(self):
        runner._API_RAW["SBIN"] = [[M - 60, 2, 2, 2, 2, 5]]
        runner.BOX_STATE.setdefault("c_t", {})["SBIN"] = M - 100
        with mock.patch.object(runner.box_table, "build_row", lambda raw, now: {"n": len(raw)}):
            self.assertTrue(runner.tick_candles_use("SBIN", [[M, 3, 4, 3, 4, 9]], M + 70))
            self.assertEqual(runner.BOX_STATE["rows"]["SBIN"], {"n": 2})
            runner.BOX_STATE["c_t"]["SBIN"] = M + 70 - runner.TICK_API_CHECK_S
            self.assertFalse(runner.tick_candles_use("SBIN", [[M, 3, 4, 3, 4, 9]], M + 70))   # 5-minute API check due
        self.assertFalse(runner.tick_candles_use("SBIN", None, M + 70))


class Source(unittest.TestCase):
    def test_gateway_and_runner_changes(self):
        g = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn('quota_guard("candles")', g)                       # item 5: futures candles in their own lane
        self.assertIn('quota_start(12, "candles")', g)
        self.assertIn("LIVE_FUT_QUIET_S if _alive else 10", g)           # item 2: quiet futures kept while the feed is alive
        self.assertIn("tick_bars_feed(f, now)", g)                        # item 3
        self.assertEqual(runner.OI_FOCUS_RUN, 3)                         # item 1: 3 of 4 chain turns for the names that matter
        self.assertEqual(runner.OI_POOL_DUE_S, 45)


if __name__ == "__main__":
    unittest.main()

import json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as runner  # noqa: E402


class OiLane(unittest.TestCase):
    def test_gap_between_expiry_and_chain_calls(self):
        calls, sleeps = [], []
        orig_post, orig_sleep = runner.post, runner.time.sleep
        try:
            runner.post = lambda path, body, key, timeout=25: (calls.append(path) or
                ({"expiries": ["2026-12-29"]} if path.endswith("expiries") else {"pcr": 1.0}))
            runner.time.sleep = lambda s: sleeps.append(s)
            runner.OI_EXPIRY_CACHE.clear()
            runner.oi_snapshot("k", "SBIN", "2026-11-30", runner.OI_EXPIRY_CACHE, gap_s=3.3)
            self.assertEqual(sleeps, [3.3])                     # expiry call then gap then chain call
            self.assertEqual([c.rsplit("/", 1)[1] for c in calls], ["expiries", "chain"])
            runner.oi_snapshot("k", "SBIN", "2026-11-30", runner.OI_EXPIRY_CACHE, gap_s=3.3)
            self.assertEqual(sleeps, [3.3])                     # cached expiry: no extra gap, no extra expiry call
        finally:
            runner.post, runner.time.sleep = orig_post, orig_sleep
            runner.OI_EXPIRY_CACHE.clear()

    def test_gap_is_above_dhan_limit(self):
        self.assertGreaterEqual(runner.OI_CALL_GAP_S, 3.25)

    def test_oi_leans_persist_across_restart(self):
        with tempfile.TemporaryDirectory() as d:
            old_file, old_oi = runner.STOCK_FILE, dict(runner.BOX_STATE["oi"])
            try:
                runner.STOCK_FILE = Path(d) / "s.json"
                runner.BOX_STATE["oi"] = {"SBIN": {"bullish": 40, "bearish": 60}, "ZZZ": {"bullish": 1}}
                runner.stock_state_save()
                runner.BOX_STATE["oi"] = {}
                runner.stock_state_load()
                self.assertEqual(list(runner.BOX_STATE["oi"]), ["SBIN"] if "ZZZ" not in runner.STOCK_ROSTER else [])
            finally:
                runner.STOCK_FILE = old_file
                runner.BOX_STATE["oi"] = old_oi

    def test_429_retries_same_share_after_backoff(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text()
        self.assertIn("if exc.code == 429:", src)
        self.assertIn("time.sleep(OI_BACKOFF_S)", src)
        self.assertGreater(runner.OI_BACKOFF_S, runner.OI_CALL_GAP_S)
        self.assertGreaterEqual(runner.OI_BACKOFF_S, 12)          # B437: gateway quota cooldown is 12 s since B421
        self.assertGreater(runner.OI_STEADY_GAP_S, runner.OI_CALL_GAP_S)

    def test_table_reports_oi_counters(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text()
        self.assertIn('{"oi_stats": dict(stats)', src)
        self.assertIn("target=oi_loop", src)


if __name__ == "__main__":
    unittest.main()

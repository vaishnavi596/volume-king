import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend")); sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
SRC = (Path(__file__).resolve().parents[1] / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
REP = (Path(__file__).resolve().parents[1] / "backend" / "server_report.py").read_text(encoding="utf-8")


class B437FreshData(unittest.TestCase):
    def test_backoff_matches_gateway_cooldown(self):
        import re
        n = int(re.search(r"^OI_BACKOFF_S = (\d+)", SRC, re.M).group(1))
        self.assertTrue(12 <= n <= 20)                      # was 31: every 429 stalled the candle sweep for 31 s

    def test_sweep_fetches_priority_names_first_and_retries_once(self):
        self.assertIn("_order = [n for n in names if n in _tier_a]", SRC)
        self.assertIn("for _try in (0, 1):", SRC)

    def test_stock_refresh_runs_beside_the_cycle(self):
        self.assertIn("stock_refresh_bg(key, now,", SRC)
        self.assertNotIn("                stock_refresh(key, now,", SRC)
        self.assertIn("th.is_alive()", SRC)

    def test_report_shows_sweep_and_m_box_rule(self):
        self.assertIn("कैंडल-सर्वे", REP)
        self.assertIn("14 * 60 + 30", REP)
        self.assertIn('"sweep_s"', SRC)


if __name__ == "__main__":
    unittest.main()

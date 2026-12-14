"""B569 (owner 14 Dec "3 अभी"): Home line with F/O data age and entries held by old data."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import auto_bot as ab  # noqa: E402


class Holds(unittest.TestCase):
    def test_count_in_window(self):
        b = ab.AutoBot.__new__(ab.AutoBot)
        b.stale_hold("SBIN", 1000)
        b.stale_hold("SBIN", 1500)
        b.stale_hold("TCS", 1800)
        self.assertEqual(b.stale_holds(1950), (2, 2))   # the 1000 one is older than 15 min
        self.assertEqual(b.stale_holds(5000), (0, 0))

    def test_wired(self):
        g = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        m = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        a = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn('_st["data_age"] = data_age_line(time.time())', g)
        self.assertIn('paper_hb_cache.get("data_age")', m)
        self.assertEqual(a.count("self.stale_hold(name, now)"), 3)


if __name__ == "__main__":
    unittest.main()

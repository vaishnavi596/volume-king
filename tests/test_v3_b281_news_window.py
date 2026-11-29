import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "src"))
SRC = (ROOT / "backend" / "clone_signal_runner.py").read_text()


class NewsWindow(unittest.TestCase):
    def test_wide_window_only_when_one_day_has_no_direction(self):
        seg = SRC[SRC.index("row = share_news_row(opener, name, \"1d\", now)"):SRC.index("STOCK_STATE[\"news\"][name] = row")]
        self.assertIn('"bullish" not in row', seg)
        self.assertIn('share_news_row(opener, name, "3d", now)', seg)
        self.assertIn('wide["window"] = "3d"', seg)

    def test_helper_is_read_only_rss(self):
        h = SRC[SRC.index("def share_news_row"):SRC.index("def oi_names")]
        self.assertIn("news.google.com/rss/search", h)
        for bad in ("post(", "orders", "paper_open"):
            self.assertNotIn(bad, h)


if __name__ == "__main__":
    unittest.main()

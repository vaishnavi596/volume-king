"""B295: O/N morning-lean boxes are gated against the market-drift baseline too (like M/T/C/F)."""
import os
import sys
import unittest
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in ("backend", "src"):
    sys.path.insert(0, os.path.join(ROOT, p))
import clone_signal_runner as r  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def at(h, m):
    return datetime(2026, 11, 23, h, m, tzinfo=IST).timestamp()


class Baseline(unittest.TestCase):
    def test_morning_step_records_direction(self):
        led = {}
        out = {"oi_lean": {"NIFTY": {"bullish": 70}}, "spot": {"NIFTY": 100.0}}
        r.oi_morning_step(led, out, at(9, 30))
        out["spot"]["NIFTY"] = 99.0
        r.oi_morning_step(led, out, at(15, 21))
        st = led["oi_stats"]["NIFTY"]
        self.assertEqual((st["n"], st["hits"], st["un"], st["up"]), (1, 0, 1, 0))

    def test_gate_rejects_box_that_only_followed_the_drift(self):
        led = {"oi_stats": {"NIFTY": {"n": 40, "hits": 24, "un": 40, "up": 36}}}      # 60% hit, but market rose 90% of days
        row = r.vote_gate(led)["O"]
        self.assertEqual(row["baseline"], 90.0)
        self.assertFalse(row["eligible"])

    def test_gate_accepts_real_edge(self):
        led = {"oi_stats": {"NIFTY": {"n": 40, "hits": 28, "un": 40, "up": 22}}}      # 70% vs 55% baseline
        self.assertTrue(r.vote_gate(led)["O"]["eligible"])

    def test_old_samples_without_direction_keep_old_behaviour(self):
        led = {"oi_stats": {"NIFTY": {"n": 40, "hits": 28}}}
        row = r.vote_gate(led)["O"]
        self.assertIsNone(row["baseline"])
        self.assertTrue(row["eligible"])


class ChainsKept(unittest.TestCase):
    def test_chains_survive_restart(self):
        import json, tempfile
        from pathlib import Path
        f = Path(tempfile.mkdtemp()) / "chains-latest.json"
        f.write_text(json.dumps({"v": 1, "at": 1, "rows": {"SBIN": {"pcr": 1.1}, "TCS": {"pcr": 0.9}}}))
        old, r.CHAINS_FILE = r.CHAINS_FILE, f
        r.BOX_STATE["chains"].clear()
        r.BOX_STATE["chains"]["TCS"] = {"pcr": 1.5}                 # a fresher reading is never overwritten
        try:
            r.chains_load()
        finally:
            r.CHAINS_FILE = old
        self.assertEqual(r.BOX_STATE["chains"]["SBIN"]["pcr"], 1.1)
        self.assertEqual(r.BOX_STATE["chains"]["TCS"]["pcr"], 1.5)
        r.BOX_STATE["chains"].clear()


if __name__ == "__main__":
    unittest.main()


class NewsNames(unittest.TestCase):
    def test_every_share_has_a_company_name(self):
        self.assertEqual(set(r.STOCK_ROSTER) - set(r.NEWS_NAMES), set())

    def test_row_carries_headlines_and_uses_company_name(self):
        rss = (b"<?xml version='1.0'?><rss><channel>"
               b"<item><title>Tata Consultancy Services wins big deal</title><link>http://x/1</link><pubDate>Sun, 29 Nov 2026 06:00:00 GMT</pubDate></item>"
               b"<item><title>TCS shares may fall</title><link>http://x/2</link><pubDate>Sun, 29 Nov 2026 07:00:00 GMT</pubDate></item>"
               b"<item><title>Third</title><link>http://x/3</link><pubDate>Sun, 29 Nov 2026 08:00:00 GMT</pubDate></item></channel></rss>")
        seen = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n): return rss

        class Opener:
            def open(self, req, timeout=0):
                seen["url"] = req.full_url
                return Resp()
        row = r.share_news_row(Opener(), "TCS", "1d", 1796000000)
        self.assertIn("Tata+Consultancy+Services", seen["url"])
        self.assertLessEqual(len(row.get("heads", [])), 2)
        self.assertTrue(row["heads"])

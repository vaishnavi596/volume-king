"""B295: Home OI-lock card text (pure) + wiring; display only."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import v3_oi_lock_ui as u  # noqa: E402

SNAP = {"day": {"day": "2026-11-30", "slots": {"0920": {
    "NIFTY": {"lean": "BULL", "px": 25000.0, "ce": -2.5, "pe": 4.0},
    "SBIN": {"lean": "BEAR", "px": 800.0, "ce": 3.0, "pe": -1.0},
    "TCS": {"lean": "NONE", "px": 4000.0, "ce": 0.1, "pe": 0.2}}}, "close": {"NIFTY": 25100.0, "SBIN": 810.0}},
    "now": {"NIFTY": 25050.0, "SBIN": 790.0}, "week": [{"day": "2026-11-27", "hits": 30, "total": 50}]}


class Card(unittest.TestCase):
    def test_names_default_and_pick(self):
        self.assertEqual(u.pick_names("", {"NIFTY", "SBIN"}), ["NIFTY"])
        self.assertEqual(u.pick_names("sbin, xyz", {"NIFTY", "SBIN"}), ["SBIN"])

    def test_presets(self):
        rows = {"NIFTY": {"b": 70}, "BANKNIFTY": {"b": 52}, "SENSEX": {"b": 30}, "A": {"b": 95}, "B": {"b": 10}, "C": {"b": 50}, "D": {"b": 60}}
        self.assertEqual(u.choose("idx", "", rows), ["NIFTY", "BANKNIFTY", "SENSEX"])
        self.assertEqual(u.choose("SENSEX", "", rows), ["SENSEX"])
        self.assertEqual(u.choose("top5", "", rows)[:2], ["A", "B"])
        self.assertEqual(len(u.choose("top5", "", rows)), 5)
        self.assertEqual(len(u.choose("all", "", rows)), 7)
        self.assertEqual(u.choose("all", "a, d", rows), ["A", "D"])          # typed names win
        self.assertEqual(u.choose("NIFTY", "zzz", rows), ["NIFTY", "BANKNIFTY", "SENSEX"])   # nothing valid typed -> indices

    def test_row_and_expectation(self):
        t, c = u.row_text("NIFTY", SNAP["day"]["slots"]["0920"]["NIFTY"], 25050.0)
        self.assertIn("तेज़ी", t); self.assertIn("+0.20%", t); self.assertEqual(c, "green")
        e = u.expect_line(SNAP["day"]["slots"]["0920"]["SBIN"], u.move_since(SNAP["day"]["slots"]["0920"]["SBIN"], 790.0))
        self.assertIn("मंदी", e); self.assertIn("गारंटी नहीं", e)
        e2 = u.expect_line(SNAP["day"]["slots"]["0920"]["NIFTY"], -0.5)
        self.assertIn("उल्टा", e2)
        self.assertIn("कोई अनुमान नहीं", u.expect_line({"lean": "NONE"}, 1.0))
        self.assertIn("नहीं बना", u.row_text("X", None, None)[0])

    def test_counts_close_week(self):
        self.assertIn("3 नाम लॉक", u.counts_line(SNAP, "0920"))
        self.assertIn("2 में से 1", u.close_line(SNAP, "0920"))
        self.assertIn("3:20 के बाद", u.close_line({"day": {"slots": {"0920": {}}}}, "0920"))
        self.assertIn("30/50", u.week_line(SNAP))

    def test_wiring_and_isolation(self):
        def rd(*a):
            with open(os.path.join(ROOT, *a), encoding="utf-8") as fh:
                return fh.read()
        m = rd("src", "main.py")
        # B320 (owner): orders/profit/loss heading first; the 9:20 card moved to the bottom, collapsed
        self.assertLess(m.index("desk_positions_card(),   # B320"), m.index("controls=[shadow_card(),oi_lock_card(),f18_card()]"))
        self.assertIn("snapshot/oi-lock", rd("src", "clone_v2_gateway.py"))
        self.assertIn("पूरा ऑडिट कॉपी करें", m)
        self.assertNotIn("v3_oi_lock_ui", rd("src", "v3_inline_advice.py"))
        self.assertNotIn("oilock", rd("src", "scanner_engine.py"))


if __name__ == "__main__":
    unittest.main()


class Wiring2(unittest.TestCase):
    def test_news_headline_and_presets_wired(self):
        m = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn('_sv.get("heads")', m)
        self.assertIn("v3_oi_lock_ui.choose(", m)
        self.assertIn("v3_server_ctl.paper_refusal(res)", m)

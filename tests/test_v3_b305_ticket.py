import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import ticket_study as ts
import v3_capital as cap


class Study(unittest.TestCase):
    ST = {"symbols": {"NIFTY": {"swings": {"days": 25, "cdf": [[25, .9], [50, .6], [75, .3], [100, .1], [200, .02]]}}}}

    def test_reach_share_monotone(self):
        c = self.ST["symbols"]["NIFTY"]["swings"]["cdf"]
        vals = [ts.reach_share(c, x) for x in (10, 25, 60, 100, 150, 500)]
        self.assertTrue(all(vals[i] >= vals[i + 1] for i in range(len(vals) - 1)))
        self.assertIsNone(ts.reach_share([], 10)); self.assertIsNone(ts.reach_share(c, "x"))

    def test_hints_far_target_is_flagged(self):
        h = ts.hint_lines(self.ST, "NIFTY", 104.7, 100.5, 297, 0.89, 95)
        self.assertIn("बहुत दूर", h["tg"][0]["text"]); self.assertEqual(h["tg"][0]["tone"], "bad")
        self.assertTrue(h["sl"] and h["wait"])

    def test_no_study_says_so(self):
        h = ts.hint_lines({}, "NIFTY", 100, 90, 120, 0.5)
        self.assertIn("जमा हो रहे", h["tg"][0]["text"])

    def test_lot_cap_and_scenarios(self):
        self.assertEqual(len(ts.lot_cap_lines(15, 6, 5)), 2)
        self.assertEqual(ts.lot_cap_lines(6, 6, 4), [])
        rows = ts.scenario_rows(100, 2, 65, [(90, 2), (80, 2)], 70, 150)
        self.assertEqual([r["lots"] for r in rows], [2, 4, 6])
        self.assertEqual(rows[0]["loss"], 3900); self.assertEqual(rows[2]["avg"], 90.0)
        self.assertEqual(len(ts.scenario_rows(100, 2, 65, [], 70, 150)), 1)   # no averages -> one row

    def test_size_cap(self):
        r = cap.size_for_risk(100000, 20, 104.7, 100.51, 65, free=102208, max_lots=6)
        self.assertEqual(r["lots"], 6); self.assertEqual(r["limited_by"], "आपकी तय सीमा")
        self.assertEqual(cap.size_for_risk(100000, 20, 104.7, 100.51, 65, free=102208)["lots"], 15)   # unchanged without the cap

    def test_source_wiring(self):
        m = (ROOT / "src/main.py").read_text()
        a, b, c, d = (m.index(x) for x in ("tk_cap_wait,\n", "ft.Row([tk_lots,tk_unit]", "ft.Row([tk_tg_price,tk_tg_pct]", "ft.Row([tk_sl_price,tk_sl_pct]"))
        self.assertTrue(a < b < c < d)                                   # waiting price -> lots -> target -> stop-loss LAST
        self.assertLess(m.index("ft.Row([tk_lv2_price,tk_lv2_lots]"), c)  # averages before the target
        self.assertIn('desk_fetch("paper_study")', m); self.assertIn("ticket_study.scenario_rows", m)
        g = (ROOT / "backend/clone_v2_gateway.py").read_text()
        self.assertIn("/clone-v2/paper/study", g)


if __name__ == "__main__":
    unittest.main()

import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v3_capital as c


class Capital(unittest.TestCase):
    def test_day_summary_resets_to_chosen_capital(self):
        orders = [{"status": "OPEN", "side": "BUY", "qty": 10, "entry": 100, "stop": 95, "floating_pnl": -20, "symbol": "A"},
                  {"status": "CLOSED", "pnl": -300}, {"status": "CLOSED", "pnl": 100}]
        s = c.day_summary(100000, orders, 1)
        self.assertEqual(s["capital"], 100000)
        self.assertAlmostEqual(s["free"], 100000 - 200 - 1000)
        self.assertEqual(s["max_loss"], 50)
        self.assertAlmostEqual(s["day_pnl"], -220)
        self.assertEqual(s["open"], 1); self.assertEqual(s["closed"], 2)
        self.assertEqual(s["worst"], ("A", -20))
        self.assertEqual(c.day_summary(100000, [], 1)["free"], 100000)   # new day, nothing yet: full capital again

    def test_warnings(self):
        self.assertIn("पूँजी Settings में डालें", c.day_summary(0, [], 1)["warnings"])
        big = [{"status": "CLOSED", "pnl": -5000}]
        self.assertTrue(any("3%" in w for w in c.day_summary(100000, big, 1)["warnings"]))

    def test_size_for_risk(self):
        r = c.size_for_risk(100000, 1, 100, 95, 50, free=100000)
        self.assertEqual(r["by_risk"], 4)            # 1000 / (5*50)
        self.assertEqual(r["lots"], 4)
        self.assertEqual(c.size_for_risk(100000, 1, 100, 100, 50), None)
        self.assertEqual(c.size_for_risk(100000, 1, 100, 95, 50, free=100)["lots"], 0)

    def test_cash_vs_option(self):
        r = c.cash_vs_option(1000, 980, 1040, 100, 20, 12, 44)
        self.assertEqual(r["pick"], "ऑप्शन")
        self.assertAlmostEqual(r["cash"]["rr"], 2.0); self.assertAlmostEqual(r["option"]["rr"], 3.0)
        self.assertIsNone(c.cash_vs_option(1000, 1010, 1040, 100, 20, 12, 44))   # stop on the wrong side
        self.assertEqual(c.cash_vs_option(1000, 990, 1010, 100, 40, 20, 50)["pick"], "कैश")

    def test_averaging_plan(self):
        p = c.averaging_plan(20, 12, 44, [{"premium": 16}, {"premium": 25}, {"premium": 10}])
        self.assertEqual(len(p), 1)
        self.assertEqual(p[0]["avg_after"], 18.0); self.assertEqual(p[0]["stop"], 12)


if __name__ == "__main__":
    unittest.main()


class Wiring(unittest.TestCase):
    MAIN = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()

    def test_settings_home_ticket_wiring(self):
        m = self.MAIN
        for t in ("content.append(capital_card())", "desk_positions_card(),", "tk_result,tk_avg_lines,tk_srv_line,tk_adv_col,",
                  "position_live_host(x[\"id\"])", "try:tk_adv_schedule()", "page.run_task(apply_edit,pid,stop=v)", "page.run_task(apply_edit,pid,target=v)"):
            self.assertIn(t, m)
        self.assertNotIn('desk_tile("advice"', m)

    def test_advice_never_places_or_changes_orders_by_itself(self):
        seg = self.MAIN[self.MAIN.index("def desk_positions_build"):self.MAIN.index("desk_refresh_busy=[False]")]
        for bad in ("paper_open(", "paper_open_option(", "paper_close(", "live_orders_enabled=True"):
            self.assertNotIn(bad, seg)
        # the only write is a stop/target edit, and only from a button the owner presses
        self.assertEqual(seg.count("clone_v2_gateway.paper_edit("), 1)

    def test_advice_hosts_are_purged_with_the_rows(self):
        self.assertIn('k.startswith("open_live_")', self.MAIN)

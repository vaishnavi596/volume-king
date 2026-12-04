"""B401: money-flow recorder (shadow)."""
import sys, pathlib, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))
import market_flow as mf


def chain(cm_lp, pm_lp, oi=1000):
    rows = [{"strike": 100 + i, "ce": {"oi": oi, "last_price": cm_lp}, "pe": {"oi": oi, "last_price": pm_lp}} for i in range(7)]
    return {"metrics": {"atm_window": {"rows": rows}}}


class Flow(unittest.TestCase):
    def rows(self, steps, bu="LONG_BUILDUP"):
        out = []
        for i, (px, c, p) in enumerate(steps):
            out.append(mf.make_row("X", 1000 + i * 300, px, {"buildup": bu, "oi_change_pct": 1}, chain(c, p)))
        return out

    def test_window_money(self):
        cm, pm, co, po = mf.window_money(chain(2, 3)["metrics"])
        self.assertEqual((cm, pm, co, po), (14000.0, 21000.0, 7000.0, 7000.0))
        self.assertIsNone(mf.window_money({"atm_window": {"rows": []}}))

    def test_side_states_follow_oi_and_premium(self):
        # OI up + premium up = buying; OI up + premium down = writing (opposite meaning); OI down + premium up = covering
        self.assertEqual(mf.side_state(1000, 1100, 2000, 2420, True), (1.0, "BUYING"))
        self.assertEqual(mf.side_state(1000, 1100, 2000, 1760, True), (-1.0, "WRITING"))
        self.assertEqual(mf.side_state(1000, 900, 2000, 1980, True), (1.0, "COVERING"))
        self.assertEqual(mf.side_state(1000, 1100, 2000, 1760, False), (1.0, "WRITING"))   # put writing = bullish
        self.assertEqual(mf.side_state(1000, 1001, 2000, 2000, True), (0.0, None))          # too small to count

    def test_futures_master_with_option_map(self):
        # futures long build-up (+2) and put writing (+1) -> net +3 ; trade view for a CE = favour, for a PE = adverse
        r = self.rows([(100, 5, 5), (100.1, 5, 5), (100.2, 5, 5)])
        r[-1].update(co=7000, cm=7000 * 4.0, po=7700, pm=7700 * 4.5)
        r[0].update(co=7000, cm=7000 * 4.0, po=7000, pm=7000 * 5.0)
        ev = mf.flow(r, now=r[-1]["t"], span=600)
        self.assertEqual(ev["net"], 3)
        self.assertEqual(mf.trade_view(ev, 1)["state"], "FAVOUR")
        self.assertEqual(mf.trade_view(ev, -1)["state"], "ADVERSE")

    def test_old_rows_give_no_verdict(self):
        r = self.rows([(100, 5, 5), (100, 5, 5), (100, 5, 5)])
        self.assertIsNone(mf.flow(r, now=r[-1]["t"] + 3600))

    def test_futures_alone_is_enough_but_stale_share_futures_is_ignored(self):
        r = self.rows([(100, 5, 5)])
        self.assertEqual(mf.flow(r, now=r[-1]["t"])["net"], 2)
        r[-1]["ft"] = r[-1]["t"] - 5000
        self.assertIsNone(mf.flow(r, now=r[-1]["t"]))

    def test_recorder_writes_and_reports(self):
        d = tempfile.mkdtemp(); p = pathlib.Path(d) / "f.jsonl"
        rec = mf.Recorder(p)
        n = rec.tick(5000, ["X"], lambda n: 100.0, lambda n: {"buildup": "LONG_BUILDUP", "oi_change_pct": 1}, lambda n: chain(2, 3))
        self.assertEqual(n, 1)
        self.assertEqual(rec.tick(5010, ["X"], lambda n: 100.0, lambda n: None, lambda n: None), 0)   # 3-min gap
        self.assertTrue(any("पैसा-कहाँ" in x for x in mf.report_lines(str(p))))


if __name__ == "__main__":
    unittest.main()

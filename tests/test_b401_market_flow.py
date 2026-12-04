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
        for x in r:
            x.pop("w", None)                 # hand-made sums below: use the stored-sum path (no per-strike window)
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


class SlidingWindow(unittest.TestCase):
    def test_window_slide_is_not_a_flow(self):
        # the price moved one strike up: the window now holds strikes 101..111 instead of 100..110, nothing was added or removed on the common strikes
        def metrics(lo):
            rows = [{"strike": lo + i, "ce": {"oi": 1000, "last_price": 3.0}, "pe": {"oi": 1000, "last_price": 3.0}} for i in range(21)]
            return {"atm_window": {"rows": rows}}
        a = mf.make_row("X", 1000, 100.0, None, {"metrics": metrics(90)})
        b = mf.make_row("X", 1600, 100.0, None, {"metrics": metrics(91)})
        b["cm"] += 40000; b["co"] += 5000       # the stored sums moved because the window slid (a new far strike came in) ...
        ev = mf.flow([a, b], now=1600)
        self.assertEqual((ev["opt"], ev["cl"], ev["pl"]), (0, None, None))   # ... but on the shared strikes nothing changed -> no option signal

    def test_real_build_on_shared_strikes_counts(self):
        def m(oi_pe, pr_pe):
            rows = [{"strike": 100 + i, "ce": {"oi": 1000, "last_price": 4.0}, "pe": {"oi": oi_pe, "last_price": pr_pe}} for i in range(21)]
            return {"atm_window": {"rows": rows}}
        a = mf.make_row("X", 1000, 100.0, None, {"metrics": m(1000, 5.0)})
        b = mf.make_row("X", 1600, 100.0, None, {"metrics": m(1200, 4.4)})     # put OI +20 % and premium -12 % = put writing = up
        ev = mf.flow([a, b], now=1600)
        self.assertEqual((ev["opt"], ev["pl"]), (1, "WRITING"))

    def test_yesterdays_row_is_not_a_baseline(self):
        a = {"n": "X", "t": 1000, "px": 100.0, "co": 7000, "po": 7000, "cm": 28000, "pm": 28000}
        b = {"n": "X", "t": 1000 + 20 * 3600, "px": 100.0, "bu": "LONG_BUILDUP", "co": 9000, "po": 7000, "cm": 40000, "pm": 28000}
        ev = mf.flow([a, b], now=b["t"])
        self.assertEqual((ev["opt"], ev["net"]), (0, 2))        # futures only; the options are not compared with yesterday's close

"""B401: money-flow recorder (shadow)."""
import sys, pathlib, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))
import market_flow as mf


def chain(cm_lp, pm_lp, oi=1000):
    rows = [{"strike": 100 + i, "ce": {"oi": oi, "last_price": cm_lp}, "pe": {"oi": oi, "last_price": pm_lp}} for i in range(7)]
    return {"metrics": {"atm_window": {"rows": rows}}}


class Flow(unittest.TestCase):
    def rows(self, steps):
        out = []
        for i, (px, c, p) in enumerate(steps):
            out.append(mf.make_row("X", 1000 + i * 300, px, {"buildup": "LONG_BUILDUP", "oi_change_pct": 1}, chain(c, p)))
        return out

    def test_window_money(self):
        cm, pm, co, po = mf.window_money(chain(2, 3)["metrics"])
        self.assertEqual((cm, pm, co, po), (14000.0, 21000.0, 7000.0, 7000.0))
        self.assertIsNone(mf.window_money({"atm_window": {"rows": []}}))

    def test_bull_when_put_money_builds(self):
        r = self.rows([(100, 5, 5), (100.1, 5, 5), (100.2, 4, 7), (100.3, 3, 9)])
        self.assertEqual(mf.flow(r)["verdict"], "BULL")

    def test_bear_when_call_money_builds(self):
        r = self.rows([(100, 5, 5), (99.9, 5, 5), (99.8, 7, 4), (99.7, 9, 3)])
        r = [dict(x, bu="SHORT_BUILDUP") for x in r]
        self.assertEqual(mf.flow(r)["verdict"], "BEAR")

    def test_not_enough_history(self):
        self.assertIsNone(mf.flow(self.rows([(100, 5, 5)])))

    def test_recorder_writes_and_reports(self):
        d = tempfile.mkdtemp(); p = pathlib.Path(d) / "f.jsonl"
        rec = mf.Recorder(p)
        n = rec.tick(5000, ["X"], lambda n: 100.0, lambda n: {"buildup": "LONG_BUILDUP", "oi_change_pct": 1}, lambda n: chain(2, 3))
        self.assertEqual(n, 1)
        self.assertEqual(rec.tick(5010, ["X"], lambda n: 100.0, lambda n: None, lambda n: None), 0)   # 3-min gap
        self.assertTrue(any("पैसा-कहाँ" in x for x in mf.report_lines(str(p))))


if __name__ == "__main__":
    unittest.main()

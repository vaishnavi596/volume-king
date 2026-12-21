# -*- coding: utf-8 -*-
import json, os, sys, tempfile, time, unittest
from pathlib import Path
_R = os.path.join(os.path.dirname(__file__), "..")
for _p in (os.path.join(_R, "src"), os.path.join(_R, "backend")):
    if _p not in sys.path:
        sys.path.append(_p)
import test_b318_auto_bot as T
import server_report as sr

ab = T.ab
T0 = 1_800_000_000


class ReportDepthTests(unittest.TestCase):
    def test_kind_stats_and_extra_lines(self):
        j = [{"name": "X", "t": T0, "entry": 100.0, "exit": {"pnl": 500}}, {"name": "Y", "t": T0 + 5, "entry": 50.0, "exit": {"pnl": -200}}]
        tw = [{"kind": "AP", "t": T0, "entry": 10.0, "qty": 50, "exit": {"pnl": -100}}]
        ks = ab.kind_stats(tw, j, T0 - 10)
        self.assertEqual(ks["AS"], [2, 1, 300])
        self.assertEqual(ks["AP"], [1, 0, -100])
        tape = [{"k": "m", "t": T0 + i, "n": "NIFTY", "s": 100.0 + i} for i in range(5)] + [
            {"k": "d", "t": T0, "n": "WIPRO", "c": "refresh"}, {"k": "d", "t": T0 + 1, "n": "WIPRO", "c": "refresh"}, {"k": "d", "t": T0 + 2, "n": "WIPRO", "c": "सौदा लिया"}]
        out = "\n".join(ab.compact_extra(j, tape, T0 - 10, {"fresh_nonew": 3, "x": ["a", "b"]}))
        self.assertIn("M|NIFTY|o100 h104 l100 c104", out)
        self.assertIn("P|bot n2|net+300|cost~100|gross~+400", out)
        self.assertIn("N|WIPRO|3|refresh:2,सौदा लिया:1|T1", out)
        self.assertIn("G|fresh_nonew:3|x:2", out)
        _old = ab.EARLY_CUT_ON
        try:
            ab.EARLY_CUT_ON = False
            self.assertTrue(ab.rules_line().startswith("Z|cut0|"))
        finally:
            ab.EARLY_CUT_ON = _old

    def test_sys_hist_and_days_table(self):
        with tempfile.TemporaryDirectory() as d:
            now = T0 + 3600
            rows = [{"t": T0 + 300 * i, "av": 300 - 20 * i, "sw": 100 + i, "gw": 190, "gp": 11 if i < 3 else 12, "rn": 90, "rp": 5} for i in range(5)]
            Path(d, "ram-hist.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            out, ex = sr._sys_hist(d, now, T0 - 10)
            self.assertIn("minAv 220MB", out[0])
            self.assertIn("restart gw1 rn0", out[0])
            self.assertEqual(ex["ramMin"], 220)
            for day, v in (("2026-12-11", [1, 0, -5]), ("2026-12-14", [2, 1, 7]), ("2026-12-15", [3, 2, 9])):
                tab = sr._days_update(d, day, {"AS": v}, {"ramMin": 200, "bank": 9000})
            self.assertEqual(len(tab), 4)
            self.assertIn("H|12-15|3/2/+9|-|-|-|-|-|-|-|-|-|-|-|-|200|9000", tab[-1])   # B646: LF column


if __name__ == "__main__":
    unittest.main()

    def test_b577_gm_gc_in_ram_line(self):
        with tempfile.TemporaryDirectory() as d:
            now = T0 + 3600
            rows = [{"t": T0 + 300 * i, "av": 200, "sw": 100, "gw": 459, "gm": 190, "gc": 459, "gp": 11, "rn": 90, "rp": 5} for i in range(4)]
            Path(d, "ram-hist.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            out, ex = sr._sys_hist(d, now, T0 - 10)
            self.assertIn("gmMax 190MB|forkMax 459MB", out[0])

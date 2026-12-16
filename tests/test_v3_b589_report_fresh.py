"""B589 (owner 16 Dec): no report older than 10 min is served while a new one builds; ws_feed check treats age 0.0 as fresh."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
SR = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")


class B589ReportFresh(unittest.TestCase):
    def test_old_report_capped(self):
        seg = GW[GW.index('@app.get("/clone-v2/server-report")'):GW.index("def guard_report_lines(")]
        self.assertIn('BOTKING_REPORT_MAX_OLD_S", "600"', seg)
        i = seg.index("नई बन रही है")
        self.assertIn('time.time() - job["at"] <=', seg[seg.rindex("if job", 0, i):i])
        self.assertIn('{"pending": True', seg[i:])

    def test_ws_age_zero_is_fresh(self):
        self.assertNotIn('(_ws.get("age") or 99)', SR)
        self.assertIn('(99 if _ws.get("age") is None else _ws.get("age")) <= 30', SR)
        age = lambda a: (99 if a is None else a) <= 30
        self.assertTrue(age(0.0))
        self.assertFalse(age(None))
        self.assertFalse(age(45))


if __name__ == "__main__":
    unittest.main()

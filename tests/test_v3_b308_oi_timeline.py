import sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import oi_timeline as ot  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ts(day, h, m):
    return datetime(2026, 11, day, h, m, tzinfo=IST).timestamp()


class Timeline(unittest.TestCase):
    def test_records_throttled_and_only_in_session(self):
        with tempfile.TemporaryDirectory() as d:
            t = ot.OiTimeline(d)
            self.assertFalse(t.record("NIFTY", 25000, 1.0, 5.0, ts(30, 9, 10)))      # before 9:15
            self.assertTrue(t.record("NIFTY", 25000, 1.0, 5.0, ts(30, 9, 20)))
            self.assertFalse(t.record("NIFTY", 25001, 1.0, 5.0, ts(30, 9, 21)))      # < 3 min later
            self.assertTrue(t.record("NIFTY", 25010, 2.0, 6.0, ts(30, 9, 24)))
            self.assertFalse(t.record("NIFTY", 25010, None, None, ts(30, 9, 40)))    # no OI change at all
            self.assertFalse(t.record("NIFTY", 25000, 1.0, 5.0, ts(28, 9, 30)))      # Saturday
            t.flush()
            self.assertTrue((Path(d) / "oi-timeline-2026-11-30.json.gz").exists())

    def test_lean_and_day_analysis(self):
        rows = [[560, 100.0, 1.0, 9.0], [660, 101.0, 2.0, 8.0], [780, 102.0, 5.0, 1.0], [932, 103.0, 1.0, 2.0]]
        a = ot.analyse(rows)
        self.assertEqual(a["lean"], "BULL")
        self.assertTrue(a["hit"])
        self.assertEqual(a["lean1100"], "BULL")
        self.assertEqual(a["lean1300"], "BEAR")      # flipped by 13:00
        self.assertGreater(a["fav_pct"], 0)
        self.assertIsNone(ot.analyse([[560, 100.0, 1.0, 9.0]]))   # no close -> not a result

    def test_study_written_once_and_report(self):
        with tempfile.TemporaryDirectory() as d:
            t = ot.OiTimeline(d)
            for i in range(6):
                n = "S%d" % i
                for mod, px, ce, pe in ((560, 100.0, 0.0, 9.0), (660, 100.5, 0.0, 8.0), (930, 101.0, 0.0, 7.0)):
                    t.record(n, px, ce, pe, ts(30, mod // 60, mod % 60))
            s = t.analyse_day("2026-11-30")
            self.assertEqual((s["hit"], s["total"]), (6, 6))
            self.assertIsNone(t.analyse_day("2026-11-30"))             # only once
            self.assertEqual(len(t.study()), 1)
            self.assertTrue(any("अध्ययन" in l for l in ot.report_lines(d)))


class Calibration(unittest.TestCase):
    def test_bucket_scoring_and_report(self):
        rows = [[560, 100.0, 1, 9, 85], [580, 100.5, 1, 9, 85], [600, 100.2, 1, 9, 30], [620, 99.9, 1, 9, 30], [900, 100.0, 1, 9, 50], [930, 100.0, 1, 9, 50]]
        c = ot.calibration(rows)
        self.assertEqual(c["80-100"], [2, 1])      # two 85% readings: price up after the first, down after the second
        self.assertEqual(c["20-40"], [1, 0])       # 30% at 10:00 -> price fell
        self.assertNotIn("40-60", c)                # flat move is not scored
        with tempfile.TemporaryDirectory() as d:
            t = ot.OiTimeline(d)
            for i in range(6):
                for mod, px, b in ((560, 100.0, 85), (580, 100.5, 85), (600, 101.0, 85)):
                    t.record("S%d" % i, px, 0.0, 9.0, ts(30, mod // 60, mod % 60), b)
                t.record("S%d" % i, 101.0, 0.0, 9.0, ts(30, 15, 20), 85)
            self.assertIsNotNone(t.analyse_day("2026-11-30"))
            self.assertTrue(any("सटीकता-तालिका" in l for l in ot.report_lines(d)))


if __name__ == "__main__":
    unittest.main()

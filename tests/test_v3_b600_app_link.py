"""B600: AP line (app <-> server reads in market hours) and the phone's stats kept across an app restart. Report only."""
import unittest
from datetime import datetime, timedelta, timezone
import v3_report_codes as rc

IST = timezone(timedelta(hours=5, minutes=30))
T = lambda h, m, d=16: datetime(2026, 12, d, h, m, tzinfo=IST).timestamp()   # 16 Dec 2026 = Wednesday


class AP(unittest.TestCase):
    def test_counts_in_market_only(self):
        s = {}
        self.assertTrue(rc.ap_note(s, "q", 3.0, True, T(10, 0)))
        self.assertFalse(rc.ap_note(s, "q", 99.0, True, T(16, 0)))
        self.assertFalse(rc.ap_note(s, "q", 99.0, True, T(10, 0, 19)))   # Saturday
        self.assertEqual(s["q"][:3], [1, 0, 3.0])

    def test_max_age_and_fail(self):
        s = {}
        rc.ap_note(s, "b", 20, True, T(10, 0))
        rc.ap_note(s, "b", 310, True, T(11, 5))
        rc.ap_note(s, "b", None, False, T(11, 6))
        self.assertEqual(s["b"][0:3], [2, 1, 310.0])
        self.assertIn("b 2/1 max 310s@11:05", rc.ap_line(s, T(19, 0)))

    def test_line_all_lanes(self):
        s = {}
        rc.ap_note(s, "q", 2, True, T(9, 20))
        l = rc.ap_line(s, T(19, 0))
        self.assertTrue(l.startswith("AP|q 1/0 max 2s@09:20|b -|d -"))

    def test_no_samples(self):
        self.assertIn("खुला नहीं", rc.ap_line({}, T(19, 0)))
        s = {}
        rc.ap_note(s, "q", 2, True, T(10, 0, 15))
        self.assertIn("खुला नहीं", rc.ap_line(s, T(19, 0)))   # yesterday's only

    def test_new_day_resets(self):
        s = {}
        rc.ap_note(s, "q", 50, True, T(10, 0, 15))
        rc.ap_note(s, "q", 1, True, T(10, 0))
        self.assertEqual(s["q"][:3], [1, 0, 1.0])

    def test_restore_today(self):
        self.assertEqual(rc.restore_today({"_day": "2026-12-16", "x": 1}, T(12, 0)), {"_day": "2026-12-16", "x": 1})
        self.assertEqual(rc.restore_today({"_day": "2026-12-15", "x": 1}, T(12, 0)), {})
        self.assertEqual(rc.restore_today(None, T(12, 0)), {})

    def test_key_has_ap(self):
        self.assertIn("AP ऐप-सर्वर", rc.KEY)


class Store(unittest.TestCase):
    def test_phone_stats_saved_and_read(self):
        import os, tempfile
        from snapshot_store import SnapshotStore
        st = SnapshotStore(os.path.join(tempfile.mkdtemp(), "c.json"), incremental=True)
        p = {"err": {"_day": "2026-12-16", "server_quotes:URLError": 2}, "ap": {"_day": "2026-12-16", "q": [5, 1, 3.2, 1797400000]}}
        self.assertTrue(st.put("phone_stats", ("latest",), p))
        self.assertEqual(st.get("phone_stats", "latest"), p)
        self.assertFalse(st.put("phone_stats", ("latest",), {"err": []}))


class Wiring(unittest.TestCase):
    def test_main_wired(self):
        src = open("src/main.py", encoding="utf-8").read()
        for s in ('ap_note("b"', 'ap_note("q"', 'ap_note("d"', "page.run_task(phone_stats_keeper)", "_rc.ap_line(ap_stat)", '"phone_stats"'):
            self.assertIn(s, src)


if __name__ == "__main__":
    unittest.main()

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import wv_engine as wv  # noqa: E402


class WVTest(unittest.TestCase):
    def test_weights_and_decide(self):
        rows = []
        for i in range(60):   # T right 45/60 on CE, C always wrong
            rows.append({"k": "d", "o15": 0.2 if i < 45 else -0.2, "bx": {"T": 1, "C": -1}, "fd": 1, "sx": {"sm": -0.3, "dm": 0.8}})
        w = wv.weights_from(wv.tally(rows))
        self.assertGreater(w["T"]["CE"], 0)
        self.assertEqual(w["C"]["PE"], 0.0)
        self.assertEqual(w["SO"]["CE"], w["T"]["CE"])
        d, share, n, up, dn = wv.decide({"T": 1, "FL": 1, "SO": 1, "C": -1}, w)
        self.assertEqual(d, 1)
        self.assertEqual(share, 100.0)
        self.assertEqual(wv.decide({"T": 1, "FL": 1}, w)[0], 0)   # fewer than 3 inputs

    def test_gates(self):
        self.assertIsNone(wv.gates(11 * 60 + 5, 0.1, "CE", {}))   # B657: the 11:00-11:59 block is off by default
        _old = wv.NOON_ON
        wv.NOON_ON = True
        try:
            self.assertIn("11 बजे", wv.gates(11 * 60 + 5, 0.1, "CE", {}))
        finally:
            wv.NOON_ON = _old
        self.assertIn("रुझान", wv.gates(600, 0.1, "CE", {"5m": {"bias": "BEARISH"}}))
        self.assertIn("पीछा", wv.gates(600, 0.95, "CE", {}))
        self.assertIn("बीच", wv.gates(600, 0.5, "PE", {}))
        self.assertIsNone(wv.gates(600, 0.9, "PE", {}))

    def test_archive_rows(self):
        d = tempfile.mkdtemp()
        tp = os.path.join(d, "x.tape.json")
        for day in ("20261216", "20261217", "20261221"):
            with open(os.path.join(d, "x.tape-%s.json" % day), "w") as fh:
                json.dump([{"k": "d", "t": 1, "day": day}], fh)
        rows = wv.archive_rows(tp, "2026-12-21")
        self.assertEqual([r["day"] for r in rows], ["20261216", "20261217"])

    def test_on(self):
        self.assertFalse(wv.on(1797568200))   # 18 Dec 2026
        self.assertTrue(wv.on(1797827400))    # 21 Dec 2026


class AppFixTest(unittest.TestCase):
    def test_derived_cache_reuses_within_minute(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
        import dhan_multi_timeframe as dm
        base = 1797568200 - 3600 + 15 * 60   # 09:15 IST 18 Dec 2026 area
        rows = [[base + 60 * i, 100, 101, 99, 100.5, 10] for i in range(30)]
        a = dm.completed_derived_bars_cached(rows, "5m", now_epoch=base + 3600)
        b = dm.completed_derived_bars_cached(rows, "5m", now_epoch=base + 3600 + 10)
        self.assertIs(a, b)
        self.assertEqual(a, dm.completed_derived_bars(rows, "5m", now_epoch=base + 3600))

    def test_main_has_fixes(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        self.assertIn("desk_disk_restore_now()", src)
        self.assertIn("page.run_task(desk_save_now,True)", src)
        self.assertIn("DS|", src)
        self.assertIn("_phone_dhan_shut()", src)
        self.assertIn("completed_derived_bars_cached as completed_derived_bars", src)
        st = open(os.path.join(os.path.dirname(__file__), "..", "src", "snapshot_store.py"), encoding="utf-8").read()
        self.assertIn('"scanner","advice"', st)


if __name__ == "__main__":
    unittest.main()

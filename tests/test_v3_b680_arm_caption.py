"""B680 (owner 24 Dec): Home always says whether the free ARM machine is being asked for. No Oracle call is made here."""
import json
import os
import tempfile
import types
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from test_v3_b671_arm_home_line import ROOT, aw, ist

SCRIPT = (ROOT / "ops" / "oci_arm_retry.py").read_text(encoding="utf-8")


class Caption(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def put(self, name, **k):
        Path(self.d, name).write_text(json.dumps(k))

    def cap(self, now):
        aw._cache.update(at=0.0, val=None)
        with mock.patch.dict(os.environ, BOTKING_ARM_HOME=self.d), mock.patch.object(aw, "_journal_last", lambda: ""):
            v = aw.cached(now)
        aw._cache.update(at=0.0, val=None)
        return v["cap"], v

    def test_running(self):
        t = ist(2026, 12, 24, 15, 34)
        self.put("arm-last.json", at=ist(2026, 12, 24, 15, 33), msg="try 1 - no capacity (1x6)", kind="cap")
        self.put("arm-stats.json", h={}, bad_since=None, day=["2026-12-24", 12])
        c, v = self.cap(t)
        self.assertEqual(c, "ARM: कोशिश चालू • आख़िरी 15:33 • आज 12 बार • जगह नहीं")
        self.assertEqual(v["home"], "")

    def test_market_pause(self):
        self.put("arm-last.json", at=ist(2026, 12, 24, 9, 9), msg="x", kind="cap")
        for hm in ((9, 10), (12, 0), (15, 29)):
            self.assertEqual(self.cap(ist(2026, 12, 24, *hm))[0], "ARM: बाज़ार में रुकी • 15:30 से फिर")

    def test_just_after_the_pause_and_over_midnight(self):
        self.put("arm-last.json", at=ist(2026, 12, 24, 9, 9), msg="x", kind="cap")
        self.put("arm-stats.json", h={}, day=["2026-12-24", 100])
        self.assertEqual(self.cap(ist(2026, 12, 24, 15, 31))[0], "ARM: अगली कोशिश का इंतज़ार • आख़िरी 09:09 • आज 100 बार • जगह नहीं")
        self.put("arm-last.json", at=ist(2026, 12, 24, 23, 58), msg="x", kind="cap")
        self.assertEqual(self.cap(ist(2026, 12, 25, 0, 1))[0], "ARM: कोशिश चालू • आख़िरी 24 Dec 23:58 • आज 0 बार • जगह नहीं")

    def test_old_script_without_a_day_count(self):
        t = ist(2026, 12, 24, 16, 0)
        hour = lambda *a: str(int(ist(*a)) // 3600)
        self.put("arm-last.json", at=t - 60, msg="x", kind="busy")
        self.put("arm-stats.json", h={hour(2026, 12, 24, 1, 30): {"cap": 5}, hour(2026, 12, 23, 20, 30): {"cap": 50}, hour(2026, 12, 24, 15, 40): {"busy": 2}}, bad_since=t - 60)
        self.assertEqual(self.cap(t)[0], "ARM: कोशिश चालू • आख़िरी 15:59 • आज 7 बार • Oracle ने रुकने को कहा")

    def test_made_stopped_and_fault_keep_their_words(self):
        self.put("arm-last.json", at=ist(2026, 12, 23, 20, 0), msg="x", kind="cap")
        c, v = self.cap(ist(2026, 12, 23, 22, 0))
        self.assertEqual((c, "रुक गया" in c), (v["home"], True))
        self.put("arm-last.json", at=ist(2026, 12, 23, 21, 59), msg="x", kind="auth")
        self.assertIn("इजाज़त नहीं", self.cap(ist(2026, 12, 23, 22, 0))[0])
        self.put("arm-created.json", ocpus=1.0, mem=6.0, at=1)
        self.assertIn("मिल गई", self.cap(ist(2026, 12, 23, 22, 0))[0])

    def test_no_file_at_all_is_said(self):
        self.assertEqual(self.cap(ist(2026, 12, 24, 18, 0))[0], "ARM: अभी कोई कोशिश नहीं दिखी")


class DayCount(unittest.TestCase):
    def test_script_counts_by_ist_day(self):
        d = tempfile.mkdtemp()
        m = types.ModuleType("retry")
        with mock.patch.dict(os.environ, HOME=d), mock.patch.dict("sys.modules", oci=types.ModuleType("oci")):
            exec(compile(SCRIPT, "retry", "exec"), m.__dict__)
        for t in (ist(2026, 12, 24, 23, 50), ist(2026, 12, 24, 23, 59), ist(2026, 12, 25, 0, 1)):
            m.count("cap", t)
        s = json.loads(Path(d, "arm-stats.json").read_text())
        self.assertEqual(s["day"], ["2026-12-25", 1])
        self.assertEqual(sum(sum(r.values()) for r in s["h"].values()), 3)
        self.assertIsNone(s["bad_since"])


class Phone(unittest.TestCase):
    def test_home_strip_uses_the_caption(self):
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        body = src[src.index("def doctor_home_strip"):src.index("def doctor_fix_run")]
        self.assertIn('arm.get("home") or arm.get("cap")', body)


if __name__ == "__main__":
    unittest.main()

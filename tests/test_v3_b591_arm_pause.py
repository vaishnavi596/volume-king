"""B591 (16 Dec): no ARM 'no attempt' alarm during the deliberate market-hours pause (B565, Mon-Fri 09:10-15:30)."""
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import arm_watch as aw  # noqa: E402


def ist(*a):
    return datetime(*a, tzinfo=aw.IST).timestamp()


class ArmPause(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()

    def test_paused_in_market_hours(self):
        r = aw.status(ist(2026, 12, 16, 9, 55), home=self.home, journal=lambda: "")
        self.assertTrue(r.get("paused"))
        self.assertNotIn("कोई कोशिश नहीं", r["line"])

    def test_alarm_outside_window_and_weekend(self):
        for t in (ist(2026, 12, 16, 16, 0), ist(2026, 12, 16, 9, 5), ist(2026, 12, 19, 11, 0)):
            r = aw.status(t, home=self.home, journal=lambda: "")
            self.assertFalse(r.get("paused"))
            self.assertIn("कोई कोशिश नहीं", r["line"])

    def test_switch_off(self):
        os.environ["BOTKING_ARM_MARKET_PAUSE"] = "0"
        try:
            self.assertFalse(aw.market_paused(ist(2026, 12, 16, 10, 0)))
        finally:
            os.environ.pop("BOTKING_ARM_MARKET_PAUSE")


if __name__ == "__main__":
    unittest.main()

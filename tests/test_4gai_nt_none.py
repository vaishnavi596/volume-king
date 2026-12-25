"""4G AI's third phone fix (25 Dec 2026): the server report's NT line printed 'dNone nNone wNone lNone'.
Real counts must stay (a trial fix hid the day count). Red on purpose until the fix lands; it goes in together with the fix."""
import json
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import server_report as sr  # noqa: E402


def nt_line(sim):
    base = tempfile.mkdtemp()
    now = time.time()
    sim = dict(sim, at=now - 3600, pnl=0)
    with open(os.path.join(base, "sim-latest.json"), "w") as f:
        json.dump(sim, f)
    return sr._nt_line(base, now)


class NtNone(unittest.TestCase):
    def test_missing_counts_show_a_dash_not_None(self):
        line = nt_line({"days": None, "trades": None, "wins": None, "losses": None})
        self.assertNotIn("None", line, "NT line still prints None: " + line[:200])
        self.assertIn("d- n- w- l-", line, line[:200])

    def test_real_counts_stay_number_of_days(self):
        self.assertIn("d5 n12 w7 l5", nt_line({"days": 5, "trades": 12, "wins": 7, "losses": 5}))

    def test_real_counts_stay_list_of_days(self):
        self.assertIn("d3 n12 w0 l12", nt_line({"days": ["a", "b", "c"], "trades": 12, "wins": 0, "losses": 12}))


if __name__ == "__main__":
    unittest.main()

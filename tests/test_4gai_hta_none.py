"""4G AI's first phone fix (25 Dec 2026): the server report's WS line printed 'hटाNone' for the option connection.
Red on purpose until the fix lands; it goes in together with the fix, never alone on the release branch."""
import json
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import server_report as sr  # noqa: E402


def ws_line(main_unsubs, opt_unsubs):
    base = tempfile.mkdtemp()
    now = time.time()
    with open(os.path.join(base, "ws-status.json"), "w") as f:
        json.dump({"at": now, "connected": False, "subs": 0, "connects": 1, "drops_n": 0, "unsubs": main_unsubs,
                   "opt": {"connected": False, "subs": 0, "connects": 1, "drops_n": 0, "unsubs": opt_unsubs},
                   "bank": {}}, f)
    return sr._ws2_line(base, now)


class HtaNone(unittest.TestCase):
    def test_option_part_without_a_count_shows_0_not_None(self):
        line = ws_line(0, None)
        self.assertNotIn("None", line, "WS line still prints None: " + line[:200])
        self.assertIn("ऑप्शन OFF subs0 re0 down0 drop0 hटा0", line, line[:200])

    def test_real_counts_stay(self):
        line = ws_line(3, 4)
        self.assertIn("hटा3", line, line[:200])
        self.assertIn("hटा4", line, line[:200])


if __name__ == "__main__":
    unittest.main()

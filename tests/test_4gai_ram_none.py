"""4G AI's second phone fix (25 Dec 2026): the server report's W3 line printed 'RAM NoneMB'.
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


def w3_line(mem):
    base = tempfile.mkdtemp()
    now = time.time()
    with open(os.path.join(base, "ws-status.json"), "w") as f:
        json.dump({"at": now, "connected": False, "subs": 0, "connects": 1, "drops_n": 0, "unsubs": 0, "bank": {},
                   "opt35": {"connected": False, "subs": 0, "ok": 0, "names": 0, "connects": 1, "packets": 0, "mem": mem}}, f)
    return sr._w3_line(base, now)


class RamNone(unittest.TestCase):
    def test_no_memory_figure_shows_a_dash_not_None(self):
        line = w3_line(None)
        self.assertNotIn("None", line, "W3 line still prints None: " + line[:200])
        self.assertIn("RAM -", line, line[:200])

    def test_real_memory_figure_stays(self):
        line = w3_line(140)
        self.assertIn("RAM 140MB", line, line[:200])


if __name__ == "__main__":
    unittest.main()

"""B722: the full report showed only the first 12 crypto lines, so the weekend tool's line and the error line fell off the end."""
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
import server_report as sr


class CryptoLines(unittest.TestCase):
    def report(self, lines):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "crypto"))
            with open(os.path.join(d, "crypto", "state.json"), "w", encoding="utf-8") as fh:
                json.dump({"at": int(time.time()), "lines": lines}, fh)
            out = sr.code_text(d, time.time(), False, {}, {}, [], [], None, None, [])
        return (out if isinstance(out, str) else "\n".join(out)).split("\n")

    def test_every_crypto_line_reaches_the_report(self):
        lines = ["CR|x", "CX|x"] + ["CT|%d" % i for i in range(6)] + ["CS|x", "CF|x", "CO|x", "CG|x", "CG+|1", "CG+|2", "CG+|3", "CW|x"] + ["CW+|%d" % i for i in range(9)] + ["CE|fault"]
        got = self.report(lines)
        self.assertEqual([l for l in got if l.split("|")[0] in ("CG", "CW", "CE")], ["CG|x", "CW|x", "CE|fault"])
        self.assertEqual(len([l for l in got if l.startswith("CW+|")]), 9)

    def test_a_runaway_list_is_cut_but_keeps_the_error_line(self):
        got = self.report(["CR|x"] + ["CW+|%d" % i for i in range(100)] + ["CE|fault"])
        crypto = [l for l in got if l.startswith(("CR|", "CW+|", "CE|"))]
        self.assertEqual(len(crypto), 30)
        self.assertEqual(crypto[-1], "CE|fault")


if __name__ == "__main__":
    unittest.main()

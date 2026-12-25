import os
import re
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
SRC = "a" * 39 + "1"
FILLER = "<p>" + "x" * 97 + "</p>\n"


class GreenFeedGateTests(unittest.TestCase):
    """B701 (26 Dec): the gate said CI_FAILED for a commit that was on ci-green, because "curl | grep -q" under pipefail counts a hit as a miss."""

    def gate(self, feed, feed_exit=0):
        text = open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8").read()
        options = re.search(r"^set -E.*$", text, re.M).group(0)
        start = text.index('GATE_JSON="$(curl')
        end = text.index("\n", text.index('[ "$GATE_STATE" = "CI_PASS" ] ||', start))
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "feed"), "w") as f:
                f.write(feed)
            curl = os.path.join(d, "curl")
            with open(curl, "w") as f:
                # the runs API says the whole run failed (a publish step was red); the feed comes in many pieces
                f.write('#!/bin/bash\ncase "$*" in\n'
                        '*api.github.com*) echo \'{"workflow_runs":[{"name":"BOT KING CLONE B3 Full Regression Gate (No APK)",'
                        '"created_at":"2026-12-26T00:00:00Z","status":"completed","conclusion":"failure"}]}\' ;;\n'
                        '*ci-green.atom*) cat "%s/feed"; rc=$?; [ $rc = 0 ] || exit 23; exit %d ;;\n'
                        '*) exit 7 ;;\nesac\n' % (d, feed_exit))
            os.chmod(curl, os.stat(curl).st_mode | stat.S_IXUSR)
            script = "%s\nSRC=%s\n%s\necho GATE_OPEN\n" % (options, SRC, text[start:end])
            r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60,
                               env=dict(os.environ, PATH=d + os.pathsep + os.environ["PATH"]))
        return r.returncode, r.stdout

    def test_commit_at_the_top_of_a_long_feed_opens_the_gate(self):
        feed = "<id>tag:github.com,2008:Grit::Commit/%s</id>\n" % SRC + FILLER * 20000
        code, out = self.gate(feed)
        self.assertEqual((code, "GATE_OPEN" in out), (0, True), out)

    def test_commit_missing_from_the_feed_stays_blocked(self):
        code, out = self.gate("<id>Commit/%s</id>\n" % ("b" * 40) + FILLER * 20000)
        self.assertEqual(code, 1)
        self.assertIn("BLOCKED: B3 regression gate state=CI_FAILED", out)
        self.assertNotIn("GATE_OPEN", out)

    def test_shortened_sha_is_not_enough(self):
        code, out = self.gate("<id>Commit/%s</id>\n" % SRC[:12])
        self.assertEqual(code, 1)
        self.assertNotIn("GATE_OPEN", out)

    def test_failed_or_empty_download_stays_blocked(self):
        for feed, rc in (("", 22), ("", 0), ("<id>Commit/%s</id>\n" % SRC, 28)):
            code, out = self.gate(feed, rc)
            self.assertEqual(code, 1, out)
            self.assertIn("state=CI_FAILED", out)
            self.assertNotIn("GATE_OPEN", out)


if __name__ == "__main__":
    unittest.main()

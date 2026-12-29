"""B716: the step that marks a green commit for the server tries a few times when GitHub refuses it. Same gate: only after every test part, only this commit, a fixed number of tries."""
import os
import re
import stat
import subprocess
import tempfile
import textwrap
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
Y = open(os.path.join(ROOT, ".github", "workflows", "clone-b3-full-regression.yml"), encoding="utf-8").read()
JOB = Y[Y.index("\n  ci-green:\n"):Y.index("\n  # B326:")]
RUN = textwrap.dedent(JOB[JOB.index("        run: |\n") + len("        run: |\n"):])


class Tries(unittest.TestCase):
    def go(self, accept_at=0, tip="abc", tip_fails=()):
        """accept_at: the try GitHub accepts (0 = never); returns (exit code, output, calls)"""
        with tempfile.TemporaryDirectory() as d:
            gh = os.path.join(d, "gh")
            with open(gh, "w") as f:
                f.write('#!/bin/bash\necho "$*" >> "%s/calls"\ncase "$*" in\n'
                        '*git/ref/heads/*) n=$(grep -c "git/ref/heads" "%s/calls"); case " %s " in *" $n "*) exit 1;; esac; echo %s ;;\n'
                        '*PATCH*) n=$(grep -c PATCH "%s/calls"); [ "$n" = %d ] || { echo "HTTP 403" >&2; exit 1; } ;;\n'
                        '*) exit 1 ;;\nesac\n' % (d, d, " ".join(map(str, tip_fails)), tip, d, accept_at))
            sleep = os.path.join(d, "sleep")
            with open(sleep, "w") as f:
                f.write('#!/bin/bash\necho "sleep $*" >> "%s/calls"\n' % d)
            for x in (gh, sleep):
                os.chmod(x, os.stat(x).st_mode | stat.S_IXUSR)
            r = subprocess.run(["bash", "-e", "-c", RUN], capture_output=True, text=True, timeout=60,
                               env=dict(os.environ, PATH=d + os.pathsep + os.environ["PATH"], GITHUB_REPOSITORY="o/r", GITHUB_SHA="abc", GITHUB_REF_NAME="rel"))
            with open(os.path.join(d, "calls")) as f:
                return r.returncode, r.stdout, f.read().splitlines()

    def moves(self, calls):
        return [c for c in calls if "PATCH" in c]

    def test_taken_at_once(self):
        code, _, calls = self.go(1)
        self.assertEqual((code, len(calls)), (0, 1))
        self.assertEqual(calls[0], "api -X PATCH repos/o/r/git/refs/heads/ci-green -f sha=abc -F force=true")

    def test_taken_at_the_third_try(self):
        code, _, calls = self.go(3)
        self.assertEqual((code, len(self.moves(calls)), calls.count("sleep 90")), (0, 3, 2))

    def test_stops_red_after_eight(self):
        code, out, calls = self.go(0)
        self.assertEqual((code, len(self.moves(calls)), calls.count("sleep 90")), (1, 8, 7))
        self.assertIn("try 8 of 8 refused", out)

    def test_never_back_behind_a_newer_commit(self):
        code, out, calls = self.go(2, tip="newer")
        self.assertEqual((code, len(self.moves(calls))), (1, 1))
        self.assertIn("newer commit", out)

    def test_branch_not_readable_is_a_lost_try_not_a_blind_one(self):
        code, _, calls = self.go(2, tip_fails=(1, 2))
        self.assertEqual((code, len(self.moves(calls)), calls.count("sleep 90")), (0, 2, 3))

    def test_the_gate_is_the_same(self):
        self.assertIn("\n    needs: clone-full-regression\n", JOB)
        self.assertIn("\n    if: github.ref == 'refs/heads/pilot/v1-pure-original-clone-phone-20261120'\n", JOB)
        for w in ("always()", "continue-on-error", "failure()", "secrets.", "live-ok"):
            self.assertNotIn(w, JOB)
        self.assertEqual(re.findall(r"^      (\w+): (\w+)$", JOB, re.M), [("contents", "write")])
        self.assertIn("timeout-minutes: 25", JOB)


if __name__ == "__main__":
    unittest.main()

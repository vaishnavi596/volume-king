import os
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")


class UpdaterGreenFallbackTests(unittest.TestCase):
    """B532 (owner 12 Dec): a docs-only head (no gate run) must never leave the updater waiting for ever."""

    def setUp(self):
        self.src = open(os.path.join(ROOT, "ops", "botking_autoupdate.sh"), encoding="utf-8").read()

    def test_falls_back_to_last_green_commit(self):
        i = self.src.index("B532")
        block = self.src[i:i + 1200]
        self.assertIn('SHA="$GREEN"; GATE_STATE="CI_PASS"', block)
        self.assertIn('status "$SHA" "UP_TO_DATE"', block)

    def test_fallback_runs_before_the_waiting_exit(self):
        self.assertLess(self.src.index('SHA="$GREEN"; GATE_STATE="CI_PASS"'),
                        self.src.index('[ "$GATE_STATE" = "CI_PASS" ] || { status'))


if __name__ == "__main__":
    unittest.main()

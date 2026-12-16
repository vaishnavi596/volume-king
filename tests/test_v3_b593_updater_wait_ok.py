"""B593 (16 Dec): the updater's B586 status WAITING_FOR_MARKET_CLOSE is a normal state, not an 'updater' failure - otherwise the
phone Doctor's auto-fix sends update_now (a forced install in market hours)."""
import pathlib
import unittest

SR = (pathlib.Path(__file__).resolve().parents[1] / "backend" / "server_report.py").read_text(encoding="utf-8")
UPD = (pathlib.Path(__file__).resolve().parents[1] / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")


class B593(unittest.TestCase):
    def test_wait_status_is_ok(self):
        self.assertIn('status "$SHA" "WAITING_FOR_MARKET_CLOSE"', UPD)
        line = next(l for l in SR.splitlines() if 'check("updater"' in l)
        self.assertIn('"WAITING_FOR_MARKET_CLOSE"', line)


if __name__ == "__main__":
    unittest.main()

"""B543 (owner 12 Dec): the 9:20 OI lock, OI timeline and 12/18-filter lock are retired by default; BOTKING_920_LOCKS=1 restores them."""
import unittest

import clone_signal_runner as rn


class LocksOff(unittest.TestCase):
    def test_default_records_nothing(self):
        self.assertFalse(rn.LOCKS_920_ON)
        self.assertIsNone(rn.OI_LOCK)
        self.assertIsNone(rn.OI_TIMELINE)
        self.assertIsNone(rn.F18)

    def test_report_skips_retired_lines_by_default(self):
        src = open("backend/server_report.py", encoding="utf-8").read()
        self.assertEqual(src.count('os.environ.get("BOTKING_920_LOCKS", "0")'), 3)

    def test_auto_bot_never_used_them(self):
        src = open("backend/auto_bot.py", encoding="utf-8").read()
        for word in ("oi_lock", "filter18", "oi_timeline"):
            self.assertNotIn(word, src)


if __name__ == "__main__":
    unittest.main()

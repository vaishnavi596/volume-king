import unittest
from pathlib import Path
import importlib.util
ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("auto_bot_b438", ROOT / "backend" / "auto_bot.py")
MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
REP = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")


class B438TimeField(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(1, str(ROOT / "backend"))
        cls.ab = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(cls.ab)

    def rule(self, start, end):
        return self.ab.clean_rule({"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": start, "end": end})

    def test_dash_dot_and_digits_are_read_as_time(self):
        self.assertEqual(self.rule("09-20", "14-20")["end"], "14:20")
        self.assertEqual(self.rule("9.20", "15.00")["end"], "15:00")
        self.assertEqual(self.rule("0920", "1500")["start"], "09:20")

    def test_outside_session_is_pulled_in_not_refused(self):
        r = self.rule("09:00", "15:50")
        self.assertEqual((r["start"], r["end"]), ("09:15", "15:15"))
        with self.assertRaises(ValueError):
            self.rule("14:00", "13:00")

    def test_app_refresh_does_not_overwrite_typing(self):
        self.assertIn("if ab_dirty[0] and not force:return", MAIN)
        self.assertIn("_f.on_change=ab_mark_dirty", MAIN)
        self.assertIn("ab_fill(ab_name.value,True)", MAIN)

    def test_report_says_why_update_failed(self):
        self.assertIn("अपडेट क्यों रुका", REP)


if __name__ == "__main__":
    unittest.main()

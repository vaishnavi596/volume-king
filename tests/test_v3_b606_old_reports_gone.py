import pathlib, unittest
R = pathlib.Path(__file__).resolve().parents[1]
SRC = (R / "src" / "main.py").read_text(encoding="utf-8")
class OldReportsGone(unittest.TestCase):
    def test_settings_and_options_no_longer_show_old_reports(self):
        self.assertNotIn('remembered_fold("set_old_reports"', SRC)
        self.assertNotIn("body.append(desk_report_body())", SRC)
        self.assertNotIn("Settings → पूरी जाँच", SRC)
    def test_full_report_carries_what_only_they_showed(self):
        for code in ('_ph.append("HP|"', '"FZ|n%d"', '"OL|n%d"'):
            self.assertIn(code, SRC)
        key = (R / "src" / "v3_report_codes.py").read_text(encoding="utf-8")
        self.assertIn("HP हफ़्ता/महीना", key)

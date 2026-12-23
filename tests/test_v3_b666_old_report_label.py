"""B666: a copied report whose server part is the last one, not a new one, says so on top."""
import calendar
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_report_codes as rc  # noqa: E402

AT = calendar.timegm((2026, 12, 23, 4, 49, 0))   # 10:19 IST


class OldLine(unittest.TestCase):
    def test_low_ram(self):
        s = rc.old_line({"text": "x", "at": AT, "note": "पुरानी रिपोर्ट (RAM कम, नई नहीं बनी)"}, AT + 6 * 60 + 5)
        self.assertEqual(s, "⚠ पुरानी रिपोर्ट|सर्वर वाला हिस्सा 10:19 का, 6 मिनट पुराना|RAM कम, नई नहीं बनी")

    def test_new_report_has_no_label(self):
        self.assertIsNone(rc.old_line({"text": "x", "at": AT}, AT + 999))
        self.assertIsNone(rc.old_line(None, AT))

    def test_no_time_and_phone_clock_behind(self):
        self.assertIn("समय पता नहीं", rc.old_line({"note": "पुरानी रिपोर्ट (नई बन रही है)"}, AT))
        self.assertIn("0 मिनट पुराना", rc.old_line({"at": AT, "note": "कुछ"}, AT - 50))

    def test_server_still_sends_these_notes(self):
        g = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r'dict\(job\["out"\], note="पुरानी रिपोर्ट \(', g)), 2)

    def test_on_top_of_the_copy(self):
        m = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        i = m.index("async def copy_full_report")
        self.assertIn("if _old_rep:parts.insert(1,_old_rep)", m[i:i + 2500])


if __name__ == "__main__":
    unittest.main()

"""Dhan CE/PE display fields must be measured and never become a trade signal."""
from pathlib import Path
import unittest

SOURCE=(Path(__file__).resolve().parents[1]/"src"/"main.py").read_text(encoding="utf-8")
class OptionWindowDisplay127(unittest.TestCase):
    def test_both_sides_show_OI_delta_only_when_available(self):
        block=SOURCE.split('    def option_chain_preview():',1)[1].split('    def options():',1)[0]
        self.assertIn('value(item["ce"],"last_price",2)',block)
        self.assertIn('value(item["pe"],"last_price",2)',block)
        self.assertIn('oi_cell(item["ce"]',block)   # B309: absolute change + % in one cell
        self.assertIn('oi_cell(item["pe"]',block)
        self.assertIn('prev=leg.get("previous_oi")',block)
        self.assertIn('"—"',block)
        self.assertIn('delta=cur-prev',block)
        self.assertIn('["CE ₹","CE OI","ΔOI","स्ट्राइक","ΔOI","PE OI","PE ₹"]',block)   # B663: the header colour says which side
        self.assertIn('ΔOI असली पैसा नहीं',block)   # B622f: Hindi

    def test_option_remains_display_only(self):
        block=SOURCE.split('    def option_chain_preview():',1)[1].split('    def options():',1)[0]
        self.assertIn('context.get("available")',block)
        self.assertIn('संकेत: रुकें',block)
        self.assertIn('असली ऑर्डर बंद',block)   # B622e: Hindi

if __name__=="__main__":
    unittest.main()

"""B568 (owner 14 Dec, item 13 "हाँ, बदलो"): index options with <=1 day to the nearest expiry use the next expiry."""
import unittest
from pathlib import Path

G = (Path(__file__).resolve().parents[1] / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")


class NextExpiry(unittest.TestCase):
    def test_rule_in_auto_strikes(self):
        body = G[G.index("def auto_strikes(name"):G.index("def auto_plan(")]   # B572 added nearest=False
        self.assertIn('name in ("NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY")', body)
        self.assertIn("(date.fromisoformat(expiry) - date.fromisoformat(today)).days <= 1", body)
        self.assertIn("expiry = exps[1]", body)
        self.assertIn('BOTKING_IDX_NEXT_EXP", "1") != "0"', G)


if __name__ == "__main__":
    unittest.main()

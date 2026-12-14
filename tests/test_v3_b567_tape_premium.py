"""B567 (owner 14 Dec, item 25): the tape's many "प्रीमियम ₹X" lines become one line."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import auto_bot as ab  # noqa: E402


class Tape(unittest.TestCase):
    def test_one_premium_line(self):
        rows = [{"k": "d", "t": i, "c": "प्रीमियम ₹%g" % p} for i, p in enumerate([5.45, 24.5, 3.2, 9.1])] + [{"k": "d", "t": 9, "c": "ext"}]
        out = ab.tape_summary(rows)
        prem = [l for l in out if "प्रीमियम" in l]
        self.assertEqual(len(prem), 1)
        self.assertIn("4 बार (सबसे कम ₹3.2, सबसे ज़्यादा ₹24.5, आख़िरी ₹9.1)", prem[0])
        self.assertTrue(any(l.strip().startswith("ext") for l in out))


if __name__ == "__main__":
    unittest.main()

"""B292: the phone's own C (candle) box shows B/S text AND the vote colour (green/red/gold) like T/F/N/O; it was left grey."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CBoxColour(unittest.TestCase):
    def test_c_branch_sets_a_colour(self):
        with open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8") as fh:
            m = fh.read()
        i = m.index('label=("C HIST B"+str(balance["bullish"])')
        seg = m[i:i + 500]
        self.assertIn('color=GREEN if balance["bullish"]>balance["bearish"] else RED if balance["bearish"]>balance["bullish"] else GOLD', seg)


if __name__ == "__main__":
    unittest.main()

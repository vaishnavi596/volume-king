"""B657 (owner 22 Dec 11:52): the 11:00-11:59 entry block is off; its trades are counted on the NN line; Z line shows noon0."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
import wv_engine as wv  # noqa: E402
from test_b318_auto_bot import ts  # noqa: E402


class NoonOff(unittest.TestCase):
    def test_off_and_lines(self):
        self.assertFalse(wv.NOON_ON)
        self.assertIsNone(wv.gates(11 * 60 + 30, 0.2, "CE", {}))
        self.assertIn("|noon0", ab.rules_line())
        js = [{"t": ts(11, 10), "exit": {"pnl": 500.0}}, {"t": ts(11, 40), "exit": {"pnl": -300.0}}, {"t": ts(12, 5), "exit": {"pnl": 100.0}}, {"t": ts(11, 50)}]
        lines = ab.compact_lines(js, [], [], ts(9, 0))
        self.assertIn("NN|11-12 सौदे3|बंद2|जीते1|+200", lines)


if __name__ == "__main__":
    unittest.main()

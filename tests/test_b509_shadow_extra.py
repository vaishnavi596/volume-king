"""B509: ADX / strength vs NIFTY / gap are only recorded on the tape (never vote) and summarised in the report."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T
from datetime import datetime, timedelta


def _bars(day0, base, step, n=60):
    t0 = int(datetime(2026, 12, day0, 9, 15, tzinfo=T.ab.IST).timestamp())
    return [[t0 + 60 * i, base + step * i, base + step * i + 0.2, base + step * i - 0.2, base + step * i + 0.1, 1000] for i in range(n)]


class ShadowExtraTests(unittest.TestCase):
    def test_gap_and_strength(self):
        ab = T.ab
        name = _bars(9, 100.0, 0.0) + _bars(10, 102.0, 0.05)      # gap up ~+2%
        idx = _bars(10, 1000.0, 0.0)
        sx = ab.shadow_extra(name, idx)
        self.assertGreater(sx["gap"], 1.5)
        self.assertGreater(sx["rs"], 0)
        self.assertEqual(ab.shadow_extra(None), {})

    def test_summary_lines(self):
        ab = T.ab
        base = int(datetime(2026, 12, 10, 10, 0, tzinfo=ab.IST).timestamp())
        rows = [{"k": "d", "t": base + i, "n": "X", "c": "taken", "bd": 1, "o15": 0.2 if i % 2 else -0.2, "sx": {"adx": 15, "rs": 0.5, "gap": 0.4}} for i in range(4)]
        text = "\n".join(ab.tape_summary(rows))
        self.assertIn("ADX के हिसाब से", text)
        self.assertIn("समय के हिसाब से", text)
        self.assertIn("इंडेक्स से आगे", text)
        self.assertIn("गैप की दिशा", text)


if __name__ == "__main__":
    unittest.main()

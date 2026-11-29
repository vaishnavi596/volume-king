import os, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class MaxPainMark(unittest.TestCase):
    def test_wired_to_dhan_value_only(self):
        with open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8") as fh:
            m = fh.read()
        self.assertIn('mp_value=dhan_option_metrics.get("max_pain")', m)
        self.assertIn('mp_value=saved.get("max_pain")', m)      # HIST chain uses its own saved value
        self.assertIn("Max Pain ", m)
        self.assertIn("Dhan की पूरी चेन से", m)                   # never computed from the 7 rows


if __name__ == "__main__":
    unittest.main()

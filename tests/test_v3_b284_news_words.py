import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import v3_news_cue as nc


def h(*t):
    return [{"title": x} for x in t]


class Words(unittest.TestCase):
    def test_new_positive_and_negative_phrases(self):
        r = nc.headline_signal(h("Reliance shares surge on strong demand", "TCS wins orders worth $1bn"))
        self.assertEqual(r["bias"], "POSITIVE")
        self.assertEqual(r["bullish"], 90)
        r = nc.headline_signal(h("Tata Motors shares fall after weak demand", "Paytm slides as RBI issues warning"))
        self.assertEqual(r["bias"], "NEGATIVE")
        self.assertEqual(r["bullish"], 10)

    def test_still_cautious(self):
        self.assertNotIn("bullish", nc.headline_signal(h("Stock may surge", "Shares could fall")))
        self.assertEqual(nc.headline_signal(h("Profit rises but loss widens"))["positive"], 0)   # both cue types -> skipped
        self.assertNotIn("bullish", nc.headline_signal(h("Company announces AGM date")))
        self.assertNotIn("bullish", nc.headline_signal(h("Shares surge on strong demand")))      # one clear headline is never enough

    def test_old_phrases_unchanged(self):
        self.assertEqual(nc.headline_signal(h("profit rises 10%", "record high for stock"))["bias"], "POSITIVE")


if __name__ == "__main__":
    unittest.main()

import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v3_news_cue as nc  # noqa: E402


def items(*titles):
    return [{"title": t} for t in titles]


class Lexicon(unittest.TestCase):
    def test_wider_phrases_give_a_direction(self):
        sig = nc.headline_signal(items("Infosys profit grows in Q2", "HDFC Bank hits 52-week high"))
        self.assertEqual(sig["bias"], "POSITIVE")
        sig = nc.headline_signal(items("SBI falls after probe", "Bank shares slips"))
        self.assertEqual(sig["bias"], "NEGATIVE")

    def test_whole_words_only(self):
        self.assertEqual(nc.headline_signal(items("Refine process", "Prefine"))["bias"], "UNCLASSIFIED")

    def test_uncertainty_words_still_skip(self):
        self.assertEqual(nc.headline_signal(items("Stock may rise", "Stock could jump"))["positive"], 0)

    def test_one_sided_direction_is_capped_90_10(self):
        sig = nc.headline_signal(items("Stock surges", "Stock rallies", "Stock gains"))
        self.assertEqual((sig["bullish"], sig["bearish"]), (90, 10))
        sig = nc.headline_signal(items("Stock plunges", "Stock crash"))
        self.assertEqual((sig["bullish"], sig["bearish"]), (10, 90))

    def test_single_hit_gives_no_direction(self):
        self.assertNotIn("bullish", nc.headline_signal(items("Stock surges", "Quarterly meeting held")))

    def test_old_phrases_kept(self):
        for phrase in ("profit rises", "downgrade", "sell-off", "record high", "fraud"):
            self.assertTrue(any(phrase == t for t in nc._POSITIVE + nc._NEGATIVE))


if __name__ == "__main__":
    unittest.main()

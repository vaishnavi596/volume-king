import unittest
import call_stats as c


class CallStats(unittest.TestCase):
    def setUp(self):
        c.EVENTS.clear()

    def test_empty(self):
        self.assertIn("अभी कोई गिनती नहीं", c.summary_lines(now=1000)[0])

    def test_counts_and_window(self):
        for i in range(5):
            c.record("/clone-v2/market/candles", 200, now=1000 + i)
        for i in range(3):
            c.record("/clone-v2/market/candles", 429, now=1010 + i)
        c.record("/clone-v2/snapshot/quotes", 200, now=1020)
        c.record("/clone-v2/market/old", 200, now=1)           # outside the window
        out = c.summary_lines(now=1100)
        self.assertIn("कुल 9", out[0])
        self.assertIn("/market/* (फ़ोन से Dhan तक) 8", out[0])
        self.assertIn("429 कुल 3", out[0])
        self.assertTrue(any("market/candles: 8 • 429: 3" in x for x in out))
        self.assertFalse(any("market/old" in x for x in out))


if __name__ == "__main__":
    unittest.main()

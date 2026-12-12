"""B542 (owner 12 Dec): no headline fetch and no N box by default; BOTKING_NEWS=1 brings it back."""
import unittest
from unittest import mock

import clone_signal_runner as rn


class NewsOff(unittest.TestCase):
    def test_default_is_off(self):
        self.assertFalse(rn.NEWS_ON)

    def test_index_news_never_fetches_when_off(self):
        class O:
            def open(s, req, timeout=0):
                raise AssertionError("no network call when news is off")
        rn.NEWS_STATE.update(at=0.0, cue={"NIFTY": {"bullish": 70}})
        with mock.patch.object(rn, "NEWS_ON", False):
            self.assertEqual(rn.news_refresh(10_000.0, O()), {})
        self.assertEqual(rn.NEWS_STATE["cue"], {})

    def test_share_news_guarded_and_table_has_no_news(self):
        src = open("backend/clone_signal_runner.py", encoding="utf-8").read()
        self.assertIn("if v3_news_cue is not None and NEWS_ON:", src)
        self.assertIn('news = _copy(STOCK_STATE["news"]) if NEWS_ON else {}', src)


if __name__ == "__main__":
    unittest.main()

"""Dhan option-chain adapter is read-only and validates inputs before network access."""
import threading
import unittest
from unittest.mock import call, patch
from backend.dhan_feed import DhanFeed, DhanFeedError, DhanRateLimitError


class OptionChainAdapterTests(unittest.TestCase):
    def setUp(self):
        self.feed = DhanFeed("client", "token")

    def test_option_chain_pacing_is_shared_across_instances(self):
        with patch("backend.dhan_feed.time.monotonic", return_value=1000.0):
            with patch.object(DhanFeed, "_option_next_allowed", 0.0):
                with patch.object(DhanFeed, "_post", return_value={"data": {}}) as post, patch("backend.dhan_feed.time.sleep") as slp:
                    waits = []
                    slp.side_effect = lambda *a: waits.append((threading.get_ident(), call(*a)))
                    self.feed.option_chain("IDX_I", 13, "2099-12-31")
                    # B553: the next slot (3 s away) is reserved and waited for instead of a local refusal
                    DhanFeed("client", "token").option_chain("IDX_I", 13, "2099-12-31")
                    mine = [c.args[0] for t, c in waits if t == threading.get_ident()]   # B713: time.sleep is one for the whole process: a background thread left by an earlier test was counted here
                    self.assertEqual(len(mine), 1); self.assertAlmostEqual(mine[0], 3.5, places=6)   # B596: 3.0 -> 3.3; B603: 3.5
                    # a slot more than 3.5 s away is still refused at once (shared across instances)
                    with self.assertRaises(DhanRateLimitError):
                        DhanFeed("client", "token").option_chain("IDX_I", 13, "2099-12-31")
                    self.assertEqual(post.call_count, 2)

    def test_valid_underlying_routes_only_to_optionchain(self):
        with patch.object(self.feed, "_post", return_value={"data": {}}) as post:
            self.feed.option_chain("IDX_I", 13, "2099-12-31")
            post.assert_called_once_with("/optionchain", {
                "UnderlyingScrip": 13, "UnderlyingSeg": "IDX_I", "Expiry": "2099-12-31"})

    def test_invalid_inputs_never_call_network(self):
        with patch.object(self.feed, "_post") as post:
            for segment, sid, expiry in [("NSE_FNO", 13, "2099-12-31"),
                                         ("IDX_I", True, "2099-12-31"),
                                         ("IDX_I", 0, "2099-12-31"),
                                         ("IDX_I", 13, "2020-01-01"),
                                         ("IDX_I", 13, "tomorrow")]:
                with self.subTest(segment=segment, sid=sid, expiry=expiry):
                    with self.assertRaises(DhanFeedError):
                        self.feed.option_chain(segment, sid, expiry)
            post.assert_not_called()

    def test_endpoint_allowlist_keeps_order_routes_blocked(self):
        with self.assertRaises(DhanFeedError):
            self.feed._post("/orders", {})


if __name__ == "__main__":
    unittest.main()

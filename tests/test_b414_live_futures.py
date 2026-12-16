import json, os, tempfile, unittest
import market_flow as mf


class LiveFutures(unittest.TestCase):
    def test_buildup_needs_a_6_to_20_minute_old_baseline(self):
        s = [(1000, 100.0, 1000.0), (1100, 100.2, 1010.0)]
        self.assertNotIn("buildup", mf.live_state(s, 1100))            # only 100 s of history
        s = [(1000, 100.0, 1000.0), (1620, 100.4, 1020.0)]            # 620 s: price +0.4%, OI +2%
        st = mf.live_state(s, 1620)
        self.assertEqual((st["buildup"], st["fo"]), ("LONG_BUILDUP", 2.0))

    def test_all_four_states_and_small_moves_ignored(self):
        def st(p1, o1):
            return mf.live_state([(0, 100.0, 1000.0), (600, p1, o1)], 600)
        self.assertEqual(st(99.0, 1100.0)["buildup"], "SHORT_BUILDUP")
        self.assertEqual(st(101.0, 900.0)["buildup"], "SHORT_COVERING")
        self.assertEqual(st(99.0, 900.0)["buildup"], "LONG_UNWINDING")
        self.assertNotIn("buildup", st(100.01, 1000.1))                 # below both thresholds

    def test_ring_publishes_and_stale_names_are_dropped(self):
        d = tempfile.mkdtemp()
        lf = mf.LiveFut(os.path.join(d, "fut-live.json"))
        lf.add("TCS", 1000, 3000.0, 50000.0)
        lf.add("TCS", 1003, 3001.0, 50010.0)                            # <10 s later: replaces the last sample
        self.assertEqual(len(lf.rings["TCS"]), 1)
        lf.add("TCS", 1650, 3012.0, 51000.0)
        self.assertTrue(lf.flush(1650))
        got = mf.read_live(os.path.join(d, "fut-live.json"), 1660)
        self.assertEqual(got["TCS"]["buildup"], "LONG_BUILDUP")
        self.assertEqual(mf.read_live(os.path.join(d, "fut-live.json"), 1650 + 120), {})   # older than 60 s: not used
        lf.add("BAD", 1700, 0, 5)                                       # bad data never enters
        self.assertNotIn("BAD", lf.rings)

    def test_wiring(self):
        root = os.path.join(os.path.dirname(__file__), "..", "backend")
        gw = open(os.path.join(root, "clone_v2_gateway.py"), encoding="utf-8").read()
        rn = open(os.path.join(root, "clone_signal_runner.py"), encoding="utf-8").read()
        self.assertIn("live_fut_take(_futs, result)", gw)
        self.assertIn("time.sleep(4 if _hot else 5)", gw)
        self.assertIn("market_flow.read_live(", rn)


if __name__ == "__main__":
    unittest.main()


class B419RateLimitKeepsLive(unittest.TestCase):
    def test_429_does_not_switch_live_futures_off(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"DhanRateLimitError", "DhanCooldownError", "DhanLocalPacingError"', src)

    def test_call_stats_splits_real_dhan_429(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        import call_stats as cs
        cs.EVENTS.clear(); cs.STAGES.clear()
        cs.record("/clone-v2/market/candles", 429, lane="server", stage="PROVIDER_QUOTA")
        cs.record("/clone-v2/market/candles", 429, lane="server", stage="PROVIDER_COOLDOWN")
        txt = "\n".join(cs.summary_lines())
        self.assertIn("असली Dhan 1", txt)
        self.assertIn("हमारी अपनी रोक (cooldown/pacing) 1", txt)


class B423FuturesWithoutOpenTrade(unittest.TestCase):
    def test_idle_poll_still_fetches_shortlist_futures(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn("_futs = fut_rest_wants(opt_inst)   # B414", src)   # B596: same targets, quiet-future rule inside
        self.assertIn("if not symbols and _futs and regular_session_now() and quota_remaining() <= 0:", src)
        self.assertIn("provider().batch_quote(list(_futs.values()))", src)

import os, sys, unittest
sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "backend")]
import market_flow as mf


def _win():
    pairs = [(float(k), ("NSE_FNO", "c%d" % k), ("NSE_FNO", "p%d" % k)) for k in range(100, 107)]
    return 103.0, pairs


class B581(unittest.TestCase):
    def test_prev_oi_from_chain_when_feed_lacks_it(self):
        rows = {("NSE_FNO", "%s%d" % (s, k)): {"oi": 1000 + k, "ltp": 5.0} for k in range(100, 107) for s in "cp"}
        why = {}
        self.assertIsNone(mf.live_oi_entry(_win(), lambda a, b: rows.get((a, b)), 1.0, why=why))
        self.assertEqual(why, {"poi": 1})
        e = mf.live_oi_entry(_win(), lambda a, b: rows.get((a, b)), 1.0, prev_oi=lambda k, side: 900)
        self.assertIsNotNone(e)
        self.assertEqual(e["rows"][0]["ce"]["previous_oi"], 900)

    def test_feed_prev_oi_wins(self):
        rows = {("NSE_FNO", "%s%d" % (s, k)): {"oi": 1000, "poi": 950, "ltp": 5.0} for k in range(100, 107) for s in "cp"}
        e = mf.live_oi_entry(_win(), lambda a, b: rows.get((a, b)), 1.0, prev_oi=lambda k, side: 1)
        self.assertEqual(e["rows"][3]["pe"]["previous_oi"], 950)

    def test_missing_oi_counted(self):
        why = {}
        self.assertIsNone(mf.live_oi_entry(_win(), lambda a, b: {"ltp": 5.0}, 1.0, prev_oi=lambda k, side: 1, why=why))
        self.assertEqual(why, {"oi": 1})

    def test_gateway_and_digest_wired(self):
        root = os.path.join(os.path.dirname(__file__), "..", "backend")
        g = open(os.path.join(root, "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn("def chain_prev_oi(", g)
        self.assertIn("prev_oi=lambda k, side", g)
        d = open(os.path.join(root, "data_digest.py"), encoding="utf-8").read()
        self.assertIn('"lw=', d)


if __name__ == "__main__":
    unittest.main()

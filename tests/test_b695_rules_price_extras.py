"""B695 extras (Delta thread): a crypto state file that stopped being written counts too, and odd ages never pass."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import delta_rules as dr  # noqa: E402
import test_b695_rules_price_age as base  # noqa: E402


class PriceAgeExtras(base.PriceAge):
    def test_price_file_not_written_for_200_seconds_is_old(self):
        with tempfile.TemporaryDirectory() as tmp:
            clock = base.Clock()
            pf = base.write_state(tmp, 0, clock.t)
            r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
            r.c = {"btc": base.Fake(px=50000.0, cv="0.001"), "gold": base.Fake(px=3600.0, cv="0.001")}
            base.dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": False, "gold": True}})
            clock.t += 200   # the crypto engine stopped: its file still says age 0, but it is 200 seconds old
            r.tick()
            self.assertEqual(r.paper, {}, "a price file 200 seconds old must not move the record table")
            self.assertIsNone(r.m["gold"]["pos"])

    def test_odd_ages(self):
        st = {"at": 1000}
        for age in ("x", float("nan"), None):
            self.assertFalse(dr.px_fresh({"px_age": age}, st, 1000))
        self.assertFalse(dr.px_fresh({"px_age": 0}, {}, 1000))
        self.assertTrue(dr.px_fresh({"px_age": 0}, st, 1000))
        self.assertTrue(dr.px_fresh({"px_age": "5"}, st, 1100))
        self.assertFalse(dr.px_fresh({"px_age": 30}, st, 1100))


if __name__ == "__main__":
    unittest.main()

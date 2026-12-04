import sys, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import server_paper_positions as sp  # noqa: E402
import trade_advisor as ta  # noqa: E402
from test_v3_b274_trade_advisor import ctx_for, BULL_BOX, UP_SCAN, FIXED_NOW  # noqa: E402


def engine():
    cls = [v for k, v in vars(sp).items() if isinstance(v, type) and hasattr(v, "open_option")][0]
    return cls(path=None, clock=lambda: FIXED_NOW)


class ProfitLockStop(unittest.TestCase):
    def setUp(self):
        self.pp = engine()
        self.p = self.pp.open_option("HERO 5350 PE", {"seg": "NSE_FNO", "sid": 1}, 150, 1, 140.0, 112.0, 161.0)

    def test_stop_above_entry_rejected_while_not_in_profit(self):
        self.pp.last_price["HERO 5350 PE"] = 138.0
        with self.assertRaises(ValueError):
            self.pp.edit_levels(self.p["id"], {"stop": 141.0})

    def test_cost_stop_allowed_in_profit_and_never_above_live_price(self):
        self.pp.last_price["HERO 5350 PE"] = 153.0
        self.pp.edit_levels(self.p["id"], {"stop": 140.0})
        self.assertEqual(self.pp.open_positions()[0]["stop"], 140.0)
        self.assertEqual(self.pp.open_positions()[0]["levels"], [])
        with self.assertRaises(ValueError):
            self.pp.edit_levels(self.p["id"], {"stop": 153.5})     # above the live price would stop out instantly


class AutoProtectHelper(unittest.TestCase):
    def test_only_improves_never_exits(self):
        pos = {"side": "BUY", "stop": 112.0, "target": 161.0}
        self.assertEqual(ta.auto_protect_changes(pos, {"action": "RAISE_STOP", "new_stop": 140.0, "px": 153.0}), {"stop": 140.0})
        self.assertEqual(ta.auto_protect_changes(pos, {"action": "RAISE_STOP", "new_stop": 100.0, "px": 153.0}), {})   # never lowers
        self.assertEqual(ta.auto_protect_changes(pos, {"action": "RAISE_STOP", "new_stop": 160.0, "px": 153.0}), {})   # not above price
        self.assertEqual(ta.auto_protect_changes(pos, {"action": "EXIT", "level": "act"}), {})                         # advice to exit is never executed
        self.assertEqual(ta.auto_protect_changes(pos, {"action": "EXTEND_TARGET", "new_target": 170.0, "px": 160.0}), {"target": 170.0})
        self.assertEqual(ta.auto_protect_changes(pos, {"action": "EXTEND_TARGET", "new_target": 150.0, "px": 160.0}), {})


class ProgressLock(unittest.TestCase):
    def pos(self, avg, stop, target, px_note=None):
        return {"id": "p", "symbol": "ABC", "kind": "EQUITY", "side": "BUY", "entry": avg, "fills": [{"price": avg, "qty": 1}],
                "stop": stop, "target": target, "opened_at": FIXED_NOW - 3600}

    def test_half_way_moves_stop_to_cost_and_three_quarters_locks_gain(self):
        ctx = ctx_for(FIXED_NOW, True, BULL_BOX, UP_SCAN, "GOOD")
        px = ctx["price"]
        half = self.pos(px - 5.0, px - 30.0, px + 5.0)          # 50% of the way
        out = ta.assess(half, ctx, FIXED_NOW, px)
        self.assertEqual(out["action"], "RAISE_STOP")
        self.assertAlmostEqual(out["new_stop"], px - 5.0, places=2)
        three = self.pos(px - 6.0, px - 30.0, px + 2.0)          # 75% of the way
        out = ta.assess(three, ctx, FIXED_NOW, px)
        self.assertEqual(out["action"], "RAISE_STOP")
        self.assertGreater(out["new_stop"], px - 6.0)
        self.assertLess(out["new_stop"], px)


if __name__ == "__main__":
    unittest.main()

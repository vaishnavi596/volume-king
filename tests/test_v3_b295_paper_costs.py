"""B295: paper costs (estimated), daily loss limit, optional 15:15 square-off. Paper only; live orders stay OFF."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import server_paper_positions as sp  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def at(h, m, day=23):
    return datetime(2026, 11, day, h, m, tzinfo=IST).timestamp()


class Clock:
    def __init__(self, t): self.t = t
    def __call__(self): return self.t


class Costs(unittest.TestCase):
    def setUp(self):
        self.clk = Clock(at(10, 0))
        self.e = sp.PaperEngine(os.path.join(tempfile.mkdtemp(), "p.json"), clock=self.clk)

    def tearDown(self):
        os.environ.pop("BOTKING_PAPER_DAILY_LOSS", None)
        os.environ.pop("BOTKING_PAPER_SQUAREOFF", None)

    def test_gross_pnl_kept_and_costs_beside_it(self):
        p = self.e.open("SBIN", "BUY", 100, 800.0, 790.0, 810.0)
        self.e.observe({"SBIN": 810.0})
        c = [x for x in self.e.positions if x["id"] == p["id"]][0]
        self.assertEqual(c["pnl"], 1000.0)                      # gross unchanged
        self.assertEqual(c["costs"], 50.0)                      # B501: flat Rs25 per order, buy + sell
        self.assertEqual(c["net_pnl"], round(c["pnl"] - c["costs"], 2))
        rep = self.e.report()
        self.assertEqual(rep["days"][0]["pnl"], 1000.0)
        self.assertLess(rep["total_net"], rep["total_pnl"])
        self.assertEqual(rep["total_costs"], c["costs"])

    def test_flat_cost_per_order_not_per_lot(self):   # B501
        for q in (75, 150):
            self.assertEqual(sp.estimate_costs({"instrument": {"x": 1}, "entry": 110, "exit": 120, "qty": q, "side": "BUY"}), 50.0)
        self.assertEqual(sp.estimate_costs({"instrument": {"x": 1}, "entry": 110, "exit": 120, "qty": 150, "side": "BUY",
                                            "fills": [{"price": 110, "qty": 75}, {"price": 100, "qty": 75}]}), 75.0)

    def test_daily_loss_limit_blocks_new_orders_only_when_set(self):
        p = self.e.open("SBIN", "BUY", 100, 800.0, 790.0, 810.0)
        self.e.observe({"SBIN": 790.0})                         # -1000 gross, more net
        self.e.open("TCS", "BUY", 1, 4000.0, 3990.0, 4010.0)    # no limit set -> allowed
        os.environ["BOTKING_PAPER_DAILY_LOSS"] = "500"
        with self.assertRaises(ValueError) as cm:
            self.e.open("ITC", "BUY", 1, 400.0, 390.0, 410.0)
        self.assertEqual(str(cm.exception), "DAILY_LOSS_LIMIT")
        self.clk.t = at(10, 0, day=24)                          # next day opens again
        self.e.open("ITC", "BUY", 1, 400.0, 390.0, 410.0)

    def test_square_off_is_opt_in_and_only_after_1515(self):
        self.e.open("SBIN", "BUY", 100, 800.0, 790.0, 830.0)
        self.clk.t = at(15, 20)
        self.assertEqual(self.e.observe({"SBIN": 801.0}), [])   # off by default
        os.environ["BOTKING_PAPER_SQUAREOFF"] = "1"
        self.clk.t = at(15, 10)
        self.assertEqual(self.e.observe({"SBIN": 801.0}), [])   # too early
        self.clk.t = at(15, 16)
        got = self.e.observe({"SBIN": 801.0})
        self.assertEqual([g["reason"] for g in got], ["SQUARE_OFF"])

    def test_live_orders_still_off(self):
        self.assertIs(sp.LIVE_ORDERS_ENABLED, False)
        self.assertFalse(self.e.heartbeat()["live_orders_enabled"])


if __name__ == "__main__":
    unittest.main()

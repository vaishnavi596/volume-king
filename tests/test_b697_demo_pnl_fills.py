"""B697: Demo profit from each trade's own fills - money put in, taken out or moved between accounts never counts as profit;
why a trade closed comes from the order that closed it; trades booked wrongly after the 25 Dec transfer get a correction record."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import delta_demo as dd  # noqa: E402
from test_b677_delta_demo import FakeDelta, Clock, cmd  # noqa: E402


class FillsDelta(FakeDelta):
    """the tiny Delta with Delta's own fills call (each fill names its order and time)"""
    def __init__(self, side, px=100.0, bal=1000.0, clock=None):
        super().__init__(side, px=px, bal=bal)
        self.__dict__.pop("fills", None)
        self.fills_, self.broken, self.clock, self.cur_oid = [], False, clock, None

    def fills(self, pid, since):
        if self.broken:
            raise dd.DeltaError("HTTP_500 ")
        return [dict(f) for f in self.fills_ if f["created_at"] >= since * 1e6]

    def _fill(self, side, size, px):
        self.fills_.append({"side": side, "size": size, "price": px, "commission": px * size * 0.0005, "order_id": self.cur_oid,
                            "created_at": int((self.clock.t if self.clock else 0) * 1e6)})
        self.__dict__["fills"] = []
        try:
            super()._fill(side, size, px)
        finally:
            self.__dict__.pop("fills", None)

    def move(self, px):   # orders that fill name themselves in the fills
        self.px = px
        for o in list(self.orders_):
            if o not in self.orders_:
                continue
            buy = o["side"] == "buy"
            if o.get("stop_order_type"):
                hit = (buy and px >= float(o["stop_price"])) or (not buy and px <= float(o["stop_price"]))
                fill_px = float(o["stop_price"])
            else:
                hit = (buy and px <= float(o["limit_price"])) or (not buy and px >= float(o["limit_price"]))
                fill_px = float(o["limit_price"])
            if hit:
                self.orders_.remove(o)
                q = min(int(o["size"]), abs(self.size)) if o["reduce_only"] else int(o["size"])
                if q:
                    self.cur_oid = o["id"]
                    self._fill(o["side"], q, fill_px)
                    self.cur_oid = None
                if o["reduce_only"] and not self.size:
                    self.orders_ = [x for x in self.orders_ if not x["reduce_only"]]


def mk(tmp, bal=1000.0, cfg=None):
    clock = Clock()
    L, S = FillsDelta("L", bal=bal, clock=clock), FillsDelta("S", bal=bal, clock=clock)
    settings = {"sides": {"L": dict(lev=10, range=15, max_avg=10), "S": dict(lev=10, range=15, max_avg=10)}, "ceiling": 600}
    settings.update(cfg or {})
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        json.dump(settings, f)
    return dd.Demo(tmp, {"L": L, "S": S}, now=clock), L, S, clock


def step(d, L, S, clock, px, dt=5):
    clock.t += dt
    L.move(px)
    S.move(px)
    d.tick()


def last(d, s):
    return [t for t in d.trades if t["side"] == s and t.get("line") != "correction"][-1]


class PnlFromFills(unittest.TestCase):
    def test_money_put_in_mid_trade_is_not_profit_and_tp_is_tp(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = mk(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            n0 = L.size
            L.bal += 300.0
            step(d, L, S, clock, 100.5, dt=70)
            self.assertLess(abs(d.state()["sides"]["L"]["open_net"]), 2.0, "the $300 put in is not open profit")
            step(d, L, S, clock, 101.7)
            t = last(d, "L")
            self.assertEqual(t["why"], "tp")
            self.assertEqual(t["src"], "fills")
            self.assertAlmostEqual(t["pnl"], round(1.6 * n0 - 100 * n0 * 0.0005 - 101.6 * n0 * 0.0005, 4), places=3)
            self.assertAlmostEqual(d.sides["L"]["pnl"], t["pnl"], places=4)

    def test_money_taken_out_mid_trade_is_not_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = mk(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            S.bal -= 400.0
            step(d, L, S, clock, 98.3)   # SHORT TP
            t = last(d, "S")
            self.assertEqual(t["why"], "tp")
            self.assertGreater(t["pnl"], 0)
            self.assertLess(t["pnl"], 5)

    def test_stop_after_a_deposit_is_a_stop_with_the_pause_and_the_day_limit_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = mk(tmp, cfg={"day_loss": 20})
            cmd(tmp, "demo_on")
            d.tick()
            L.bal += 1000.0   # bigger than any loss the stop can bring
            for px in (98.5, 97.0, 95.5, 94.0, 92.5, 91.0, 89.5, 88.0, 86.5, 85.0, 84.9):
                step(d, L, S, clock, px)
            t = last(d, "L")
            self.assertEqual(t["why"], "stop")
            self.assertLess(t["pnl"], -20)
            self.assertGreater(d.sides["L"]["pause_until"], clock.t + 1500)
            self.assertEqual(d.sides["L"]["stops"], 1)
            self.assertTrue(d.day_hit(), "a real loss still counts toward the day limit")

    def test_partial_averages_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = mk(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            step(d, L, S, clock, 98.5)   # one average fills
            self.assertEqual(d.sides["L"]["n"], 1)
            L.bal += 200.0
            size, avg = L.size, L.cost / L.size
            tp = round(avg * 1.016, 2)
            step(d, L, S, clock, tp + 0.05)
            t = last(d, "L")
            self.assertEqual(t["why"], "tp")
            buys = sum(f["price"] * f["size"] for f in L.fills_ if f["side"] == "buy")
            fees = sum(f["commission"] for f in L.fills_)
            self.assertAlmostEqual(t["pnl"], round(tp * size - buys - fees, 4), places=3)

    def test_restart_in_the_middle(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = mk(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            n0 = L.size
            L.bal += 500.0
            d2 = dd.Demo(tmp, {"L": L, "S": S}, now=clock)   # the service restarts with the trade open
            d2.tick()
            clock.t += 5
            L.move(101.7)
            S.move(101.7)
            d2.tick()
            t = last(d2, "L")
            self.assertEqual(t["src"], "fills")
            self.assertEqual(t["why"], "tp")
            self.assertLess(t["pnl"], 2 * n0)

    def test_fills_unreadable_is_an_estimate_that_ignores_the_wallet(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = mk(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            n0 = L.size
            step(d, L, S, clock, 100.2)
            L.bal += 700.0
            L.broken = True
            step(d, L, S, clock, 101.7)
            t = last(d, "L")
            self.assertEqual(t["src"], "estimate")
            self.assertEqual(t["why"], "tp")
            self.assertAlmostEqual(t["pnl"], round(1.6 * n0 - 201.6 * n0 * dd.FEE_TAKER, 4), places=3)
            self.assertIn("अनुमान", json.dumps(d.events, ensure_ascii=False))

    def test_orders_sizes_and_limits_do_not_change(self):
        out = []
        for bal in (300.0, 3000.0):
            with tempfile.TemporaryDirectory() as tmp:
                d, L, S, clock = mk(tmp, bal=bal)
                cmd(tmp, "demo_on")
                d.tick()
                out.append((L.size, sorted((str(o.get("stop_price")), str(o.get("limit_price")), o["size"]) for o in L.orders_),
                            d.settings["day_loss"], d.settings["trade_loss_cap"]))
        self.assertEqual(out[0], out[1])


class Correction(unittest.TestCase):
    def test_a_trade_booked_from_the_wallet_after_the_transfer_gets_a_correction_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = mk(tmp)
            clock.t = dd.FIX_FROM + 3600
            # the old code booked this LONG trade from the wallet: +200 moved in counted as profit
            t0 = clock.t - 600
            L.fills_ = [{"side": "buy", "size": 2, "price": 100.0, "commission": 0.1, "order_id": 1, "created_at": int(t0 * 1e6)},
                        {"side": "sell", "size": 2, "price": 98.0, "commission": 0.098, "order_id": 2, "created_at": int((t0 + 300) * 1e6)}]
            d.trades = [{"t": int(t0 - 7200), "side": "L", "why": "tp", "pnl": 1.89},
                        {"t": int(t0 + 300), "side": "L", "why": "tp", "pnl": 195.8}]
            d.sides["L"].update(pnl=197.69, tp=2, stops=0)
            d.day_reset()
            d.day["L"] = 197.69
            with open(os.path.join(tmp, "trades.jsonl"), "w") as f:
                for r in d.trades:
                    f.write(json.dumps(r) + "\n")
            d.tick()
            rows = [json.loads(x) for x in open(os.path.join(tmp, "trades.jsonl"))]
            self.assertEqual(rows[1]["pnl"], 195.8, "the wrong record stays as it is")
            fix = rows[-1]
            self.assertEqual(fix["line"], "correction")
            self.assertEqual(fix["fixes_t"], int(t0 + 300))
            right = round(-4.0 - 0.198, 4)
            self.assertAlmostEqual(fix["right"], right, places=4)
            self.assertAlmostEqual(fix["pnl"], round(right - 195.8, 4), places=4)
            self.assertAlmostEqual(d.sides["L"]["pnl"], round(1.89 + right, 4), places=3)
            self.assertAlmostEqual(d.day["L"], round(197.69 + right - 195.8, 4), places=3)
            self.assertEqual((d.sides["L"]["tp"], d.sides["L"]["stops"]), (1, 1))
            d.tick()   # runs once only
            rows2 = [json.loads(x) for x in open(os.path.join(tmp, "trades.jsonl"))]
            self.assertEqual(len([r for r in rows2 if r.get("line") == "correction"]), 1)

    def test_close_reason_from_the_order(self):
        prev = [{"id": 5, "stop_order_type": "stop_loss_order", "stop_price": "85"},
                {"id": 6, "reduce_only": True, "order_type": "limit_order", "limit_price": "101.6"}]
        self.assertEqual(dd.close_reason(prev, [], [{"order_id": 5}], 99), "stop")
        self.assertEqual(dd.close_reason(prev, [], [{"order_id": 6}], 90), "tp")
        self.assertEqual(dd.close_reason(prev, [prev[0]], None, 90), "tp")
        self.assertEqual(dd.close_reason(prev, [prev[1]], None, 101), "stop")
        self.assertEqual(dd.close_reason([], [], None, 86, {"sp": 85, "tpp": 101.6}), "stop")


if __name__ == "__main__":
    unittest.main()

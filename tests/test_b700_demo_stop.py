"""B700 (owner 25 Dec "6 सुधार बनाओ"), fix 1: an open BTC or gold Demo trade is never without its stop on Delta. The close goes first (reduce only),
leftover orders come off only when Delta shows the position flat; a failed or half-filled close is tried again every loop; every loop checks the
stop Delta really holds; the page shows that one, or says in red that there is none."""
import json
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "src"))
sys.path.append(os.path.join(ROOT, "tests"))
import delta_demo as dd  # noqa: E402
import delta_rules as dr  # noqa: E402
from test_b677_delta_demo import Clock  # noqa: E402
from test_b693_demo_rules import Fake, crypto_state  # noqa: E402


class Shaky(Fake):
    """the test exchange with faults: market closes that fail, fill in part, or whose answer is lost"""
    fail_close = False
    half_close = False
    lose_answer = False
    fail_cancel = False
    log = None

    def place(self, pid, size, side, **k):
        plain = k.get("order_type") == "market_order" and not k.get("stop_type")
        if self.log is not None:
            self.log.append("stop" if k.get("stop_type") else "close" if plain and k.get("reduce_only") else "open" if plain else "limit")
        if plain and k.get("reduce_only"):
            if self.fail_close:
                raise dd.DeltaError("HTTP_503 upstream")
            if self.half_close:
                size = max(1, size // 2)
        out = super().place(pid, size, side, **k)
        if plain and self.lose_answer:
            self.lose_answer = False
            raise TimeoutError("read timed out")
        return out

    def cancel_all(self, pid):
        if self.log is not None:
            self.log.append("cancel_all")
        if self.fail_cancel:
            raise dd.DeltaError("HTTP_503 upstream")
        return super().cancel_all(pid)

    def stops(self):
        return [o for o in self.orders_ if o.get("stop_order_type") == "stop_loss_order"]


class DemoStop(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.tmp = self.t.name
        self.clock = Clock()
        self.r = dr.Rules(os.path.join(self.tmp, "rules"), {}, now=self.clock, price_file=crypto_state(self.tmp, at=self.clock.t),
                          h4_file=os.path.join(self.tmp, "h4.json"))
        self.g, self.b = Shaky(px=3600.0, cv="0.001"), Shaky(px=50000.0, cv="0.001")
        self.r.c = {"btc": self.b, "gold": self.g}

    def on(self, **k):
        dd._write(os.path.join(self.r.dir, "settings.json"), {"on": dict({"btc": False, "gold": False}, **k)})

    def step(self, sec=10):
        self.clock.t += sec
        crypto_state(self.tmp, at=self.clock.t)
        self.r.tick()

    def btc_warm(self):
        self.on(btc=True)
        self.start = int(self.clock.t) - int(self.clock.t) % dr.H4 - 70 * dr.H4
        self.b.bars = [[self.start + i * dr.H4, 50000, 50300, 49700, 50000.0] for i in range(69)]
        self.clock.t = self.start + 70 * dr.H4 + 120
        self.step(0)
        self.b.bars = self.b.bars + [[self.start + 69 * dr.H4, 50000, 51600, 50000, 51500.0]]
        self.b.move(51500.0)

    def btc_open(self):
        self.btc_warm()
        self.step(dr.H4)
        self.assertGreaterEqual(self.b.size, 2)
        self.assertEqual(len(self.b.stops()), 1)

    def press(self, a):
        dd._write(os.path.join(self.r.dir, "cmd.json"), {"action": a})

    def test_failed_close_keeps_the_stop_and_is_tried_again(self):
        self.btc_open()
        self.b.fail_close = True
        self.press("close_btc")
        self.step()
        self.assertNotEqual(self.b.size, 0)
        self.assertEqual(len(self.b.stops()), 1)   # was 0: the stop went before the close
        self.assertTrue(self.r.state()["btc"]["closing"])
        self.assertIn("close", self.r.err["btc"])
        self.b.fail_close = False
        self.step()
        self.assertEqual(self.b.size, 0)
        self.assertEqual(self.b.orders_, [])
        self.assertIsNone(self.r.m["btc"]["pos"])
        self.assertEqual(self.r.m["btc"]["last_why"], "manual")
        self.assertEqual(self.r.m["btc"]["trades"], 1)

    def test_rule_exit_that_fails_is_tried_again(self):
        self.btc_open()
        px = self.r.m["btc"]["rule"]["stop"] - 20
        self.b.bars = self.b.bars + [[self.start + 70 * dr.H4, 51500, 51500, px - 5, px]]
        self.b.fail_close = True
        self.b.move(px)
        self.step(dr.H4)
        self.assertNotEqual(self.b.size, 0)
        self.assertEqual(len(self.b.stops()), 1)
        self.b.fail_close = False
        self.step()
        self.assertEqual(self.b.size, 0)
        self.assertEqual(self.r.m["btc"]["last_why"], "trail")

    def test_half_filled_close_goes_on_until_flat(self):
        self.btc_open()
        self.b.half_close = True
        self.press("close_btc")
        self.step()
        self.assertNotEqual(self.b.size, 0)
        self.assertEqual(len(self.b.stops()), 1)
        for _ in range(12):
            self.step()
        self.assertEqual(self.b.size, 0)
        self.assertEqual(self.r.m["btc"]["trades"], 1)   # one trade in the book, not one per part

    def test_order_of_a_close_and_only_closing_orders(self):
        self.btc_open()
        self.b.log = []
        self.press("close_btc")
        self.step()
        self.assertEqual([x for x in self.b.log if x in ("close", "cancel_all")][:2], ["close", "cancel_all"])
        self.assertTrue(all(o.get("reduce_only") for o in self.b.stops()))

    def test_stop_firing_during_the_close_never_turns_the_trade_round(self):
        self.btc_open()
        self.b.fail_close = True
        self.press("close_btc")
        self.step()
        self.b.move(self.r.m["btc"]["pos"]["stop"] - 50)   # the stop fires on Delta while our close is still pending
        self.assertEqual(self.b.size, 0)
        self.b.fail_close = False
        self.step()
        self.assertEqual(self.b.size, 0)
        self.assertEqual(self.r.m["btc"]["trades"], 1)
        self.assertEqual(self.b.stops(), [])

    def test_missing_stop_goes_back_on(self):
        self.btc_open()
        want = float(self.b.stops()[0]["stop_price"])
        self.b.orders_ = []
        self.step()
        self.assertEqual([float(o["stop_price"]) for o in self.b.stops()], [want])
        self.assertEqual(self.r.state()["btc"]["pos"]["stop"], want)
        self.step()
        self.assertEqual(len(self.b.stops()), 1)   # one, not one more every loop

    def test_gold_missing_stop_goes_back_on(self):
        self.on(gold=True)
        self.step(0)
        want = float(self.g.stops()[0]["stop_price"])
        self.g.orders_ = [o for o in self.g.orders_ if not o.get("stop_order_type")]
        self.step()
        self.assertEqual([float(o["stop_price"]) for o in self.g.stops()], [want])

    def test_price_past_a_missing_stop_closes(self):
        self.btc_open()
        want = float(self.b.stops()[0]["stop_price"])
        self.b.orders_ = []
        self.b.move(want - 100)
        self.step()
        self.assertEqual(self.b.size, 0)
        self.assertEqual(self.r.m["btc"]["last_why"], "stop")

    def test_page_shows_the_stop_delta_holds(self):
        self.btc_open()
        self.b.orders_[0]["stop_price"] = "48123.0"   # what Delta holds, not what we once sent
        self.b.fail_stop = True   # and Delta refuses to move it
        self.step()
        self.assertEqual(self.r.state()["btc"]["pos"]["stop"], 48123.0)

    def test_lost_answer_of_the_opening_order(self):
        self.btc_warm()
        self.b.lose_answer = True
        self.step(dr.H4)
        self.assertNotEqual(self.b.size, 0)
        self.step()
        self.assertIsNotNone(self.r.m["btc"]["pos"])   # was "position without a record", for ever without a stop
        self.assertEqual(len(self.b.stops()), 1)

    def test_leftover_orders_come_off_before_a_new_trade(self):
        self.btc_open()
        self.b.fail_cancel = True
        self.press("close_btc")
        self.step()
        self.assertEqual(self.b.size, 0)
        self.assertTrue(self.r.m["btc"]["sweep"])
        self.b.fail_cancel = False
        self.step()
        self.assertEqual(self.b.orders_, [])

    def test_trade_survives_a_restart_with_its_stop(self):
        self.btc_open()
        r2 = dr.Rules(self.r.dir, {}, now=self.clock, price_file=self.r.price_file, h4_file=self.r.h4_file)
        r2.c = {"btc": self.b, "gold": self.g}
        before = [dict(o) for o in self.b.orders_]
        size, self.b.log = self.b.size, []
        self.r = r2
        self.step()
        self.assertEqual(self.b.size, size)
        self.assertEqual(self.b.orders_, before)
        self.assertEqual(self.b.log, [])


class Page(unittest.TestCase):
    def rows(self, po, closing=False):
        import delta_rules_page as pg
        seen = []
        p = types.SimpleNamespace(c={k: k for k in ("WHITE", "MUTED", "GREEN", "RED", "GOLD")}, ft=types.SimpleNamespace(
            Row=lambda *a, **k: None, Container=lambda *a, **k: None, MainAxisAlignment=types.SimpleNamespace(SPACE_BETWEEN=1)),
            t=lambda txt, *a: seen.append((txt, a[1] if len(a) > 1 else None)), btn=lambda *a, **k: None, box=lambda x: None, fold=lambda *a: None)
        pg.rows(p, {"ok": True, "btc": {"pos": po, "closing": closing, "upnl": 1.0}, "gold": {"pos": po, "closing": closing}, "at": 0}, {})
        return seen

    def test_red_when_no_stop(self):
        po = {"side": 1, "size": 2, "entry": 50000.0, "stop": None}
        red = [x for x, col in self.rows(po) if col == "RED" and "स्टॉप नहीं है" in x]
        self.assertEqual(len(red), 2)
        ok = self.rows(dict(po, stop=49150.0))
        self.assertFalse([1 for x, col in ok if "स्टॉप नहीं है" in x])
        self.assertEqual(len([1 for x, col in ok if "स्टॉप (Delta) 49150.0" in x]), 2)
        self.assertTrue([1 for x, col in self.rows(po, True) if "बंद हो रहा है" in x and col == "RED"])


if __name__ == "__main__":
    unittest.main()

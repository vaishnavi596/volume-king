"""B651 (owner 21 Dec 15:25): every entry is an order Rs2 under the signal premium (signal 100 -> order 98) with its stop and target;
it fills on any tick at or under 98 (also a quick dip between two 1 s checks), waits at most 10 minutes, and an unfilled one is recorded as missed (K|MS)."""
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
import dhan_ws  # noqa: E402
import server_paper_positions as spp  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


class SigOrder(unittest.TestCase):
    def setUp(self):
        self._old = (ab.SIG_LIMIT, ab.INVERT_SIGNALS)
        ab.SIG_LIMIT, ab.INVERT_SIGNALS = True, False

    def tearDown(self):
        ab.SIG_LIMIT, ab.INVERT_SIGNALS = self._old

    def _bot(self):
        t = [ts(10, 0)]
        bot, _opened, live = make(lambda: t[0])
        got, sig = [], []

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, **kw):
            pid = "p%d" % (len(got) + 1)
            got.append({"name": name, "stop": stop, "target": target, "limit": limit})
            live.add(pid)
            return {"id": pid, "qty": 75}
        bot.deps.update({"open": do_open, "cancel_pending": lambda *a: True, "sig_px": lambda pid, px: sig.append((pid, px)),
                         "contract": lambda *a: {"seg": "NSE_FNO", "sid": "123"}, "watch_raw": lambda *a: None})
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        return bot, t, got, sig, live

    def test_order_is_rs2_under_the_signal_with_its_levels(self):
        bot, t, got, sig, _ = self._bot()
        for _ in range(3):
            bot.step(); t[0] += 20
        self.assertEqual(len(got), 1)
        o = got[0]
        self.assertEqual(o["limit"], 98.0)                     # signal premium 100 -> order 98
        self.assertTrue(o["stop"] < 98.0 < o["target"])
        tk = bot.state["taken"][0]
        self.assertEqual((tk.get("sig"), tk.get("wait"), tk.get("ref")), (1, True, 100.0))
        self.assertEqual(sig, [("p1", 100.0)])                 # Home shows "₹98 पर ऑर्डर (संकेत ₹100)"
        ms = [w for w in bot.state.get("twins") or [] if w.get("kind") == "MS"]
        self.assertEqual([w["id"] for w in ms], ["ms-p1"])     # the would-be trade at the signal moment

    def test_live_simple_mode_orders_98_with_5pct_levels(self):
        old = (ab.ALT_FROM, ab.REAL_STRAIGHT)
        ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT = True, "2026-12-01", True   # the live straight simple mode
        try:
            bot, t, got, _sig, _live = self._bot()
            bot.deps["px_raw"] = lambda *a: 100.0
            for _ in range(3):
                bot.step(); t[0] += 20
            self.assertEqual([(o["limit"], o["stop"], o["target"]) for o in got], [(98.0, 93.1, 102.9)])
            self.assertIn("MS", {w["kind"] for w in bot.state.get("twins") or []})
        finally:
            ab.ALT_FROM, ab.REAL_STRAIGHT = old

    def test_waits_ten_minutes_never_chases_then_missed(self):
        bot, t, got, _sig, live = self._bot()
        cancels = []
        bot.deps["cancel_pending"] = lambda pid, why: (cancels.append((pid, why)), True)[1]
        bot.deps["position"] = lambda pid: (None, None)       # still waiting
        bot.deps["pending"] = lambda pid: {"ltp": 99.5, "limit": 98.0}
        bot.deps["reprice"] = lambda *a: self.fail("a signal order must never move up")
        now = t[0]
        bot.state["day"] = "2026-12-02"
        bot.state["taken"] = [{"id": "p9", "name": "NIFTY", "t": int(now) - 400, "side": "CE", "strike": 24500, "wait": True, "filled": False, "sig": 1, "ref": 100.0}]
        bot.state["twins"] = [{"id": "ms-p9", "kind": "MS", "t": int(now) - 400}]
        bot._wait_orders(list(bot.state["taken"]), now)
        self.assertEqual(cancels, [])                          # 400 s: the old 5-minute rule would have dropped it
        bot._wait_orders(list(bot.state["taken"]), now + 250)
        self.assertEqual(cancels, [("p9", "BOT_WAIT_EXPIRED")])
        self.assertEqual(bot.state["fstat"].get("sig_miss"), 1)
        self.assertEqual([w["id"] for w in bot.state["twins"]], ["ms-p9"])   # kept: it is a missed trade

    def test_fill_drops_the_missed_twin(self):
        bot, t, _got, _sig, _live = self._bot()
        bot.deps["position"] = lambda pid: ({"entry": 98.0}, 98.5)
        bot.state["taken"] = [{"id": "p7", "name": "NIFTY", "t": int(t[0]) - 30, "side": "CE", "strike": 24500, "wait": True, "filled": False, "sig": 1, "ref": 100.0}]
        bot.state["twins"] = [{"id": "ms-p7", "kind": "MS", "t": int(t[0]) - 30}, {"id": "x", "kind": "PG", "t": 1}]
        bot._wait_orders(list(bot.state["taken"]), t[0])
        self.assertTrue(bot.state["taken"][0]["filled"])
        self.assertEqual([w["id"] for w in bot.state["twins"]], ["x"])

    def test_report_line_and_gate_on_signal_price(self):
        lines = ab.compact_lines([], [{"kind": "MS", "t": 100, "entry": 100.0, "qty": 75, "exit": {"pnl": -300.0}}], [], 0)
        self.assertTrue(any(l.startswith("K|MS|n1|w0|-300") for l in lines))
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn("self._entry_gate(premium_ref if sig_lim else", src)   # the Rs80 / Rs30 floor sees the signal premium
        self.assertEqual((ab.SIG_OFF_RS, ab.SIG_WAIT_S), (2.0, 600))


class TickLowFill(unittest.TestCase):
    def test_feed_low_window(self):
        class F:
            store = {}
            clock = staticmethod(lambda: 50.0)
        row = {}
        dhan_ws._set_px(row, 100.0, 10.0)
        dhan_ws._set_px(row, 97.9, 10.4)
        dhan_ws._set_px(row, 99.6, 10.8)
        F.store[("NSE_FNO", "1")] = row
        self.assertEqual(dhan_ws.LiveFeed.take_low(F, "NSE_FNO", "1"), (97.9, 10.0))
        self.assertEqual((row["lo"], row["lo_t"]), (99.6, 50.0))   # the next window starts at the last price
        self.assertIsNone(dhan_ws.LiveFeed.take_low(F, "NSE_FNO", "2"))

    def _pending(self, eng, now):
        p = {"id": "w1", "symbol": "NIFTY 24500 CE", "side": "BUY", "kind": "OPTION", "lot_size": 75, "lots": 1, "qty": 75,
             "entry": 98.0, "limit": 98.0, "stop": 93.1, "target": 102.9, "levels": [], "averaged": False, "fills": [],
             "opened_at": now - 5, "pending_expires_at": now + 3000, "status": "PENDING", "mode": "PAPER"}
        eng.positions.append(p)
        return p

    def test_quick_dip_fills_at_the_limit(self):
        now = ts(10, 5)
        eng = spp.PaperEngine(os.path.join(tempfile.mkdtemp(), "p.json"), clock=lambda: now)
        p = self._pending(eng, now)
        eng.observe({"NIFTY 24500 CE": 99.4})                 # last tick above 98, no low -> waits
        self.assertEqual(p["status"], "PENDING")
        eng.observe({"NIFTY 24500 CE": 99.4}, {"NIFTY 24500 CE": 97.95})   # a tick at 97.95 between two checks
        self.assertEqual((p["status"], p["entry"], p.get("fill_by")), ("OPEN", 98.0, "low"))

    def test_low_above_limit_does_not_fill(self):
        now = ts(10, 5)
        eng = spp.PaperEngine(os.path.join(tempfile.mkdtemp(), "p.json"), clock=lambda: now)
        p = self._pending(eng, now)
        eng.observe({"NIFTY 24500 CE": 99.4}, {"NIFTY 24500 CE": 98.05})
        self.assertEqual(p["status"], "PENDING")


class Wiring(unittest.TestCase):
    def test_gateway_and_phone(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn("def pending_lows(opt_inst)", gw)
        self.assertIn("return paper.observe(prices, lows) if (prices or lows) else []", gw)
        self.assertIn('"sig_px": paper.set_sig', gw)
        self.assertIn('got[1] >= float(p.get("opened_at") or 0) - 0.5', gw)   # ticks from before the order never fill it
        sp = (ROOT / "backend" / "server_paper_positions.py").read_text(encoding="utf-8")
        self.assertIn('"sig_px": p.get("sig_px")', sp)
        mn = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("SIG_OFF=0.0", mn)   # B653: off - BUY at once
        self.assertIn('" पर ऑर्डर (संकेत ₹%g)"', mn)
        self.assertNotIn('"रुककर लें (-%.1f%%)"', mn)                       # the deep pull-back box is gone
        self.assertNotIn('" • प्रतीक्षा ₹%s"', mn)


if __name__ == "__main__":
    unittest.main()

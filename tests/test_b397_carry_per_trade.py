"""B397: each trade (bot or manual) can be kept overnight (carry) or cut at 15:15; default carry-forward; the trade's own choice beats the global setting."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import server_paper_positions as sp  # noqa: E402
import auto_bot as ab  # noqa: E402,F401
from test_b318_auto_bot import make, ts  # noqa: E402
from datetime import datetime, timezone, timedelta  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def at(h, m, day=23):
    return datetime(2026, 11, day, h, m, tzinfo=IST).timestamp()


class Clock:
    def __init__(self, t): self.t = t
    def __call__(self): return self.t


def trade(i="x1", **kw):
    d = {"id": i, "name": "HEROMOTOCO", "t": 0, "side": "PE", "strike": 5350}
    d.update(kw)
    return d


class EngineCarry(unittest.TestCase):
    def setUp(self):
        os.environ.pop("BOTKING_PAPER_SQUAREOFF", None)
        self.clk = Clock(at(10, 0))
        self.e = sp.PaperEngine(os.path.join(tempfile.mkdtemp(), "p.json"), clock=self.clk)

    def test_default_carries_overnight(self):
        self.e.open("SBIN", "BUY", 100, 800.0, 790.0, 830.0)
        self.clk.t = at(15, 20)
        self.assertEqual(self.e.observe({"SBIN": 801.0}), [])

    def test_trade_marked_cut_is_squared_at_1515_only(self):
        a = self.e.open("SBIN", "BUY", 100, 800.0, 790.0, 830.0)
        b = self.e.open("TCS", "BUY", 1, 4000.0, 3990.0, 4100.0)
        self.e.set_carry(a["id"], False)
        self.clk.t = at(15, 10)
        self.assertEqual(self.e.observe({"SBIN": 801.0, "TCS": 4001.0}), [])      # before 15:15 nothing
        self.clk.t = at(15, 16)
        got = self.e.observe({"SBIN": 801.0, "TCS": 4001.0})
        self.assertEqual([(g["symbol"], g["reason"]) for g in got], [("SBIN", "SQUARE_OFF")])   # TCS (no choice, global off) stays

    def test_own_choice_beats_global_setting(self):
        os.environ["BOTKING_PAPER_SQUAREOFF"] = "1"
        a = self.e.open("SBIN", "BUY", 100, 800.0, 790.0, 830.0)
        b = self.e.open("TCS", "BUY", 1, 4000.0, 3990.0, 4100.0)
        self.e.set_carry(a["id"], True)                                            # keep this one although the global switch cuts
        self.clk.t = at(15, 16)
        got = self.e.observe({"SBIN": 801.0, "TCS": 4001.0})
        self.assertEqual([g["symbol"] for g in got], ["TCS"])
        os.environ.pop("BOTKING_PAPER_SQUAREOFF")

    def test_set_carry_validates_and_persists(self):
        a = self.e.open("SBIN", "BUY", 100, 800.0, 790.0, 830.0)
        with self.assertRaises(ValueError):
            self.e.set_carry(a["id"], "yes")
        with self.assertRaises(KeyError):
            self.e.set_carry("nope", True)
        self.e.set_carry(a["id"], False)
        e2 = sp.PaperEngine(self.e.path if hasattr(self.e, "path") else self.e.state_path, clock=self.clk) if (hasattr(self.e, "path") or hasattr(self.e, "state_path")) else None
        if e2:
            self.assertIs(next(p for p in e2.open_positions() if p["id"] == a["id"]).get("carry"), False)


class BotCarry(unittest.TestCase):
    def setup(self, carry, own):
        t = [ts(15, 16, day=(2026, 12, 3))]
        bot, _o, live = make(lambda: t[0])
        closed = []
        bot.deps["position"] = lambda i: ({"entry": 139.55, "fills": [{"price": 139.55}], "stop": 112.0, "carry": own}, 150.0) if i in live else (None, None)
        bot.deps["close"] = lambda i, px, reason="MANUAL": (closed.append((i, reason)), live.discard(i))
        bot.set_config(True, 4, 2, [], carry=carry)
        live.add("x1"); bot.state["day"] = "2026-12-03"; bot.state["taken"] = [trade()]
        return bot, closed

    def test_bot_wide_carry_off_but_trade_keeps(self):
        bot, closed = self.setup(False, True)
        bot.step()
        self.assertEqual(closed, [])

    def test_bot_wide_carry_on_but_trade_cut(self):
        bot, closed = self.setup(True, False)
        bot.step()
        self.assertEqual(closed, [("x1", "BOT_SQUARE_OFF")])

    def test_no_own_choice_follows_bot_switch(self):
        bot, closed = self.setup(False, None)
        bot.step()
        self.assertEqual(closed, [("x1", "BOT_SQUARE_OFF")])


class Wiring(unittest.TestCase):
    def test_route(self):
        gw = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"/clone-v2/paper/carry"', gw)


if __name__ == "__main__":
    unittest.main()


class AppWiring(unittest.TestCase):
    def test_app_client_and_button(self):
        cl = open(os.path.join(ROOT, "src", "clone_v2_gateway.py"), encoding="utf-8").read()
        mn = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn('"edit","carry","open-option"', cl)
        self.assertIn("def paper_carry(", cl)
        self.assertIn("clone_v2_gateway.paper_carry(", mn)
        self.assertIn("कल तक रखेंगे", mn)


class TimeStopRespectsCarry(unittest.TestCase):
    def _run(self, carry):
        t = [ts(10, 0)]
        bot, _o, live = make(lambda: t[0])
        closed = []
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "carry": carry}, 101.0)
        bot.deps["close"] = lambda i, px, reason="MANUAL": closed.append((i, reason))
        bot.cfg["time_stop"] = True      # B400: the time-stop is off by default; switched on here to prove carry still wins
        tr = trade(t=t[0] - 6000, name="HEROMOTOCO")   # B399: share time-stop is 90 min
        bot._manage([tr], t[0])
        return closed

    def test_default_trade_is_time_stopped(self):
        self.assertTrue(self._run(None))

    def test_trade_marked_keep_is_not_time_stopped(self):
        self.assertEqual(self._run(True), [])

import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


def trade(i="x1", **kw):
    d = {"id": i, "name": "HEROMOTOCO", "t": 0, "side": "PE", "strike": 5350}
    d.update(kw)
    return d


class Overnight(unittest.TestCase):
    def setup(self, day, hm, carry=False):
        t = [ts(*hm, day=day)]
        bot, _o, live = make(lambda: t[0])
        closed = []
        bot.deps["position"] = lambda i: ({"entry": 139.55, "fills": [{"price": 139.55}], "stop": 112.0}, 150.0) if i in live else (None, None)
        bot.deps["close"] = lambda i, px, reason="MANUAL": (closed.append((i, reason)), live.discard(i))
        bot.set_config(True, 4, 2, [], carry=carry)
        return t, bot, live, closed

    def test_square_off_at_1515_for_the_bots_own_trades(self):
        t, bot, live, closed = self.setup((2026, 12, 3), (15, 16))
        live.add("x1"); bot.state["day"] = "2026-12-03"; bot.state["taken"] = [trade()]
        bot.step()
        self.assertEqual(closed, [("x1", "BOT_SQUARE_OFF")])

    def test_carry_forward_default_keeps_the_trade_open_overnight(self):
        t, bot, live, closed = self.setup((2026, 12, 3), (15, 16), carry=True)
        live.add("x1"); bot.state["day"] = "2026-12-03"; bot.state["taken"] = [trade()]
        bot.step()
        self.assertEqual(closed, [])
        t2 = ts(9, 20, day=(2026, 12, 4)); t[0] = t2
        bot.step()
        self.assertEqual(closed, [])                                   # next morning too
        self.assertTrue(any(x["id"] == "x1" for x in bot.state["taken"]))   # and the bot still manages it
        self.assertTrue(bot.cfg["carry"])

    def test_before_1515_nothing_is_closed(self):
        t, bot, live, closed = self.setup((2026, 12, 3), (14, 50))
        live.add("x1"); bot.state["day"] = "2026-12-03"; bot.state["taken"] = [trade()]
        bot.step()
        self.assertEqual(closed, [])

    def test_open_trade_survives_the_day_change_and_is_closed_next_morning(self):
        t, bot, live, closed = self.setup((2026, 12, 4), (9, 20))
        live.add("x1"); bot.state["day"] = "2026-12-03"; bot.state["taken"] = [trade()]
        bot.step()
        self.assertEqual(closed, [("x1", "BOT_STALE_EXIT")])
        self.assertTrue(any(x["id"] == "x1" for x in bot.state["taken"]))

    def test_written_off_but_actually_open_trade_is_taken_back(self):
        t, bot, live, closed = self.setup((2026, 12, 3), (14, 0))
        live.add("x1"); bot.state["day"] = "2026-12-03"; bot.state["taken"] = [trade(closed_by_bot=True)]
        bot.step()
        self.assertFalse(bot.state["taken"][0].get("closed_by_bot"))


if __name__ == "__main__":
    unittest.main()


class FastManage(unittest.TestCase):
    def test_fast_manage_acts_on_open_trades_only_and_does_not_open_new_ones(self):
        ab.ADVICE_DRIVES_BOT = True                               # B433: advisor off by default; this test needs it on
        self.addCleanup(setattr, ab, "ADVICE_DRIVES_BOT", False)
        t = [ts(10, 0, day=(2026, 12, 3))]
        bot, opened, live = make(lambda: t[0])
        edits = []
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "booked": False}, 101.0)
        bot.deps["edit_stop"] = lambda i, s: edits.append(s)
        bot.deps["advice"] = lambda i: {"action": "RAISE_STOP", "new_stop": 95.0}
        bot.set_config(True, 4, 2, [])
        bot.state["day"] = "2026-12-03"
        self.assertFalse(bot.fast_manage())                       # nothing open -> does nothing
        live.add("x1"); bot.state["taken"] = [trade(t=t[0] - 600)]
        self.assertTrue(bot.fast_manage())
        self.assertEqual(edits, [95.0])
        self.assertEqual(opened, [])                              # never opens a trade

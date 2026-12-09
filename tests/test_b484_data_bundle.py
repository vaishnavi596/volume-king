"""B484: entry gates, early-cut exits, journal statistics, isolated report build."""
import os
import sys
import time
import unittest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import auto_bot as ab          # noqa: E402
import journal_stats as js     # noqa: E402
import server_report as sr     # noqa: E402


class EntryGate(unittest.TestCase):
    def test_cheap_premium_blocked_before_14(self):
        self.assertIn("प्रीमियम", ab.AutoBot._entry_gate(25.0, 100, 1, 10 * 60) or "")
        self.assertIsNone(ab.AutoBot._entry_gate(90.0, 100, 1, 10 * 60))

    def test_floor_is_30_from_14(self):
        self.assertIsNone(ab.AutoBot._entry_gate(35.0, 100, 1, 14 * 60 + 5))
        self.assertIn("प्रीमियम", ab.AutoBot._entry_gate(20.0, 100, 1, 14 * 60 + 5) or "")

    def test_money_cap(self):
        old = ab.CAP_PER_TRADE
        self.addCleanup(setattr, ab, "CAP_PER_TRADE", old)
        ab.CAP_PER_TRADE = 40000.0
        self.assertIn("सीमा", ab.AutoBot._entry_gate(100.0, 1000, 1, 15 * 60) or "")   # 100k
        self.assertIsNone(ab.AutoBot._entry_gate(100.0, 300, 1, 15 * 60))             # 30k
        ab.CAP_PER_TRADE = 0.0
        self.assertIsNone(ab.AutoBot._entry_gate(100.0, 1000, 1, 15 * 60))

    def test_bad_input_never_raises(self):
        self.assertIsNone(ab.AutoBot._entry_gate(None, None, 1, 900))
        self.assertIsNone(ab.AutoBot._entry_gate(100.0, None, 1, 900))


class JournalStats(unittest.TestCase):
    def _j(self, i, pnl, px_exit, path):
        t = 1765000000 + i * 4000
        return {"id": i, "name": "X", "side": "CE", "t": t, "entry": 100.0, "path": [[t + 60 * k, p] for k, p in enumerate(path)],
                "exit": {"t": t + 60 * len(path), "px": px_exit, "reason": "STOP_LOSS" if pnl < 0 else "TARGET", "pnl": pnl}}

    def test_lines(self):
        J = [self._j(i, -500.0, 95.0, [100, 99, 97, 96, 95]) for i in range(4)] + [self._j(9, 800.0, 108.0, [100, 103, 106, 108])]
        out = js.lines(J)
        self.assertTrue(out[0].startswith("सौदा-आँकड़े"))
        self.assertTrue(any("3 मिनट बाद भाव" in l for l in out))
        self.assertTrue(any("निकास के कारण" in l and "STOP_LOSS" in l for l in out))

    def test_few_trades(self):
        self.assertIn("कम", js.lines([])[0])

    def test_garbage_never_raises(self):
        js.lines([{"exit": {"px": "x"}}, None, {"path": 1}, {"t": 1, "entry": 0, "exit": {"px": 1, "pnl": 1}, "path": [[1, 1]]}])


class IsolatedBuild(unittest.TestCase):
    def test_isolated_equals_inline(self):
        orig = sr.build
        self.addCleanup(setattr, sr, "build", orig)
        sr.build = lambda *a, **k: {"text": "ok %s" % (a,), "checks": [], "kind": "x", "at": 1}
        self.assertEqual(sr.build_isolated(1, 2)["text"], "ok (1, 2)")

    def test_child_failure_falls_back(self):
        orig = sr.build
        self.addCleanup(setattr, sr, "build", orig)
        calls = {"n": 0}

        def flaky(*a, **k):
            calls["n"] += 1
            if os.getpid() != PARENT:
                raise RuntimeError("child only")
            return {"text": "inline", "checks": [], "kind": "x", "at": 1}
        PARENT = os.getpid()
        sr.build = flaky
        self.assertEqual(sr.build_isolated()["text"], "inline")


class ExitRules(unittest.TestCase):
    """The B484 exits run through the real bot loop (same harness as the B412 test)."""

    def setUp(self):
        for k, v in (("B484", True), ("BE_AT_PCT", 3.0)):
            self.addCleanup(setattr, ab, k, getattr(ab, k))
            setattr(ab, k, v)

    def _bot(self):
        import test_b318_auto_bot as tb
        t = [tb.ts(10, 0)]
        bot, opened, live = tb.make(lambda: t[0])
        state = {"p": {"id": "p1", "entry": 100.0, "fills": [{"price": 100.0}], "booked": False, "stop": 80.0}, "px": 100.0}
        calls = []
        bot.deps["position"] = lambda i: (dict(state["p"]) if i in live else None, state["px"])
        bot.deps["edit_stop"] = lambda i, v: (calls.append(("stop", i, v)), state["p"].update(stop=v))
        bot.deps["close"] = lambda i, px: (calls.append(("close", i, px)), live.discard(i))
        bot.set_config(True, 4, 2, [tb.Tests("rule").rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)
        return bot, t, state, calls

    def test_red_after_five_minutes_exits(self):
        bot, t, state, calls = self._bot()
        state["px"] = 98.0; t[0] += 120; bot.step()      # 2 min, -2%: nothing yet
        self.assertEqual([c for c in calls if c[0] == "close"], [])
        state["px"] = 96.0; t[0] += 200; bot.step()      # > 5 min, -4%: out
        self.assertEqual(calls[-1], ("close", "p1", 96.0))

    def test_red_check_is_a_window_not_forever(self):
        bot, t, state, calls = self._bot()
        state["px"] = 99.0; t[0] += 600; bot.step()      # 10 min in, -1%: no red cut, and no-progress waits for 15
        state["px"] = 96.0; t[0] += 60; bot.step()       # 11 min, -4%: past the red window -> the normal stop handles it
        self.assertEqual([c for c in calls if c[0] == "close"], [])

    def test_no_progress_after_fifteen_minutes(self):
        bot, t, state, calls = self._bot()
        state["px"] = 100.5; t[0] += 960; bot.step()     # 16 min, peak +0.5%
        self.assertEqual(calls[-1], ("close", "p1", 100.5))

    def test_progress_keeps_the_trade(self):
        bot, t, state, calls = self._bot()
        state["px"] = 102.0; t[0] += 200; bot.step()     # peak +2% in the first minutes
        state["px"] = 101.0; t[0] += 760; bot.step()     # 16 min later: not flat, kept
        self.assertEqual([c for c in calls if c[0] == "close"], [])

    def test_breakeven_at_three_percent_even_with_money_with_us(self):
        bot, t, state, calls = self._bot()
        bot._flow = lambda tr, now: {"s": 5, "state": "FAVOUR", "t": now}
        state["px"] = 103.5; t[0] += 60; bot.step()
        self.assertIn(("stop", "p1", 99.0), calls)


if __name__ == "__main__":
    unittest.main()


class B486VoteDrop(unittest.TestCase):
    def test_dropped_votes(self):
        import auto_bot as ab
        v = [["RSI 14", 1], ["SMC Structure", 1], ["MACD", -1]]
        out = ab.bot_votes(v)
        if ab.B484:
            self.assertEqual(out, [["MACD", -1]])
        else:
            self.assertEqual(out, v)

"""B485: the pool engine's night mode (same engine, no separate module): ranking, state, prior on the day rank, next-day check, report lines."""
import os
import random
import sys
import unittest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import auto_bot as ab  # noqa: E402
import test_b318_auto_bot as tb  # noqa: E402

NOW = 1765300000


def _data(n=54, days=25, seed=3):
    random.seed(seed)
    daily, minute = {}, {}
    for i in range(n):
        name = "N%d" % i
        c, d = 100.0, []
        for k in range(days):
            o = c * (1 + random.uniform(-.01, .01))
            h = o * (1 + random.uniform(0, .03) * (1 + i / 30.0))
            l = o * (1 - random.uniform(0, .03))
            c = l + (h - l) * random.random()
            d.append([NOW - 86400 * (days - k), o, h, l, c, 1000])
        daily[name] = d
        minute[name] = [[NOW - 60 * (800 - k), 1, 1, 1, 100 + random.random() * i / 10.0, 1] for k in range(800)]
    return daily, minute


class NightScores(unittest.TestCase):
    def test_lists(self):
        daily, minute = _data()
        doc = ab.night_scores(daily, minute, [], NOW)
        self.assertEqual(len(doc["A"]), ab.A_SIZE)
        self.assertEqual(len(doc["B"]), ab.B_SIZE)
        self.assertEqual(len(doc["A"]) + len(doc["B"]) + len(doc["rest"]), 54)
        sc = [doc["rows"][k]["score"] for k in doc["A"]]
        self.assertEqual(sc, sorted(sc, reverse=True))

    def test_own_trades_move_the_score(self):
        daily, minute = _data()
        base = ab.night_scores(daily, minute, [], NOW)["rows"]["N30"]["score"]
        bad = [{"name": "N30", "t": NOW, "exit": {"pnl": -900.0}} for _ in range(6)]
        self.assertLess(ab.night_scores(daily, minute, bad, NOW)["rows"]["N30"]["score"], base)

    def test_garbage_never_raises(self):
        self.assertEqual(ab.night_scores({"X": [[1, 2]], "Y": None}, {}, [None, {"exit": 5}], NOW)["A"], [])
        self.assertIn("डेटा नहीं", ab.night_lines({})[0])


class NightMode(unittest.TestCase):
    def _bot(self):
        t = [tb.ts(16, 0)]
        bot, _o, _l = tb.make(lambda: t[0])
        daily, minute = _data()
        bot.deps["night_inputs"] = lambda: (daily, minute)
        return bot, t, daily

    def test_runs_after_close_only_and_is_cached(self):
        bot, t, _d = self._bot()
        bot._night_step(t[0], 11 * 60)                      # market hours: nothing
        self.assertFalse(bot.state.get("night"))
        bot._night_step(t[0], 16 * 60)
        self.assertEqual(len(bot.state["night"]["A"]), ab.A_SIZE)
        at = bot.state["night"]["at"]
        bot._night_step(t[0] + 600, 16 * 60 + 10)           # cached
        self.assertEqual(bot.state["night"]["at"], at)

    def test_survives_the_day_change_and_checks_the_next_day(self):
        bot, t, daily = self._bot()
        bot._night_step(t[0], 16 * 60)
        first_day = bot.state["night"]["day"]
        bot.state["night"]["frozen"]["at"] = NOW            # B667: the list was made before the judged day opened
        for v in daily.values():
            v.append([NOW + 43200, 100, 103, 99, 101, 1])
        bot._night_step(t[0] + 4 * 3600, 20 * 60)           # 4 hours later: recomputed, previous list evaluated
        self.assertNotEqual(bot.state["night"]["day"], first_day)
        self.assertEqual(len(bot.state["night"]["history"]), 1)
        self.assertTrue(any("कसौटी" in l for l in ab.night_lines(bot.state["night"])))

    def test_prior_nudges_the_day_rank(self):
        bot, _t, _d = self._bot()
        names = [n for n in bot.deps["universe"]() if n not in ab.NAMES][:1] if bot.deps.get("universe") else ["RELIANCE"]
        n = names[0]
        r0 = bot._pool_rank(n, NOW)
        if r0 is None:
            self.skipTest("harness has no spot for the name")
        bot.pool_hist = {}
        bot.state["night"] = {"scores": {n: 100.0}}
        hi = bot._pool_rank(n, NOW)[0]
        bot.pool_hist = {}
        bot.state["night"] = {"scores": {n: 0.0}}
        lo = bot._pool_rank(n, NOW)[0]
        self.assertAlmostEqual(hi - lo, 2 * ab.POOL_PRIOR_W, places=0)


if __name__ == "__main__":
    unittest.main()

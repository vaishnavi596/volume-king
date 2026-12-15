"""B588 33d (owner 15 Dec "अभी बदलो"): the 30-minute trend block uses each name's OWN bars, not NIFTY's.
The old NIFTY rule is only counted (G tg_old_only / tape tn / report TG|old); too few own minutes -> NIFTY rule stays."""
import unittest
from pathlib import Path

import auto_bot as ab

AB = (Path(__file__).resolve().parents[1] / "backend" / "auto_bot.py").read_text(encoding="utf-8")
T0 = 1765856700   # 15 Dec 2026 09:15 IST


def bars(drift, n=40):
    return [[T0 + i * 60, 100 + i * drift, 100 + i * drift + 0.1, 100 + i * drift - 0.1, 100 + i * drift, 1] for i in range(n)]


class B588(unittest.TestCase):
    def test_ready_and_label(self):
        self.assertTrue(ab.trend_ready(bars(0.5)))
        self.assertFalse(ab.trend_ready(bars(0.5, 20)))
        self.assertFalse(ab.trend_ready(None))
        why = ab.trend_gate(bars(0.5), "PE", label="TCS")
        self.assertTrue(why.startswith("TCS 30 मिनट से साफ़ ऊपर"))
        self.assertEqual(ab.AutoBot._code(why), "trend")
        self.assertTrue(ab.trend_gate(bars(0.5), "PE").startswith("बाज़ार 30"))   # old wording kept for NIFTY

    def test_gate_uses_own_bars_and_counts_old(self):
        i = AB.index("B588 33d (owner 15 Dec")
        seg = AB[i:i + 1400]
        self.assertIn("trend_gate(_own, _side, label=name) if trend_ready(_own)", seg)
        self.assertIn('_tgn = trend_gate(_gb("NIFTY"), _side)', seg)
        self.assertIn('self._fstat("tg_old_only", name)', seg)
        self.assertIn('self._fstat("trend_nf", name)', seg)
        self.assertIn('st["tgn"] = int(now)', seg)

    def test_tg_line(self):
        tape = [{"k": "d", "t": 100, "n": "A", "c": "trend", "bd": 1, "o15": -0.2},
                {"k": "d", "t": 101, "n": "B", "c": "taken", "tn": 1, "bd": 1, "o15": 0.3},
                {"k": "d", "t": 102, "n": "C", "c": "low_conf", "tn": 1}]
        out = ab.compact_lines([], [], tape, 0)
        self.assertIn("TG|new|1|0%/1|T0", out)
        self.assertIn("TG|old|2|100%/1|T1", out)


if __name__ == "__main__":
    unittest.main()


from test_b318_auto_bot import make, ts   # noqa: E402


class B588Taps(unittest.TestCase):
    """B588 27 (owner 15 Dec "पूरा 27"): a board tap follows the bot's limits."""

    def _bot(self, live_prem=None, fill=None):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        got, edits = [], []
        n = [0]

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, levels=None, target_avg=None):
            n[0] += 1
            pid = "p%d" % n[0]
            got.append({"stop": stop, "target": target, "limit": limit})
            live.add(pid)
            return {"id": pid, **({"entry": fill} if fill else {})}
        bot.deps["open"] = do_open
        bot.deps["edit_levels"] = lambda pid, ch: edits.append((pid, ch))
        bot.set_config(True, 6, 5, [])
        bot.picks_refresh()
        if live_prem is not None:   # after the board is built: only the tap's live read sees this premium
            bot.deps["plan"] = lambda *a: {"ok": live_prem > 0, "premium": live_prem}
        return bot, bot.state["picks"]["rows"], got, edits

    def test_levels_from_live_premium(self):
        bot, rows, got, edits = self._bot(live_prem=92.6)
        bot.take_pick(rows[0]["n"], "now")
        self.assertEqual((got[0]["stop"], got[0]["target"]), (round(92.6 * 0.95, 2), round(92.6 * 1.05, 2)))
        self.assertEqual(edits, [])

    def test_levels_follow_the_real_fill(self):
        bot, rows, got, edits = self._bot(live_prem=90.0, fill=100.0)
        bot.take_pick(rows[0]["n"], "now")
        self.assertEqual(edits, [("p1", {"stop": 95.0, "target": 105.0})])

    def test_no_live_price_no_trade(self):
        bot, rows, got, edits = self._bot(live_prem=0)
        with self.assertRaises(ValueError):
            bot.take_pick(rows[0]["n"], "now")
        self.assertEqual(got, [])

    def test_two_per_direction_and_two_waiting(self):
        bot, rows, got, edits = self._bot(live_prem=50.0)
        same = [r for r in rows if r.get("side") == rows[0]["side"]]
        for r in same[:2]:
            r.update({"st": "NOW"})
            bot.take_pick(r["n"], "now")
        if len(same) > 2:
            with self.assertRaises(ValueError) as cm:
                bot.take_pick(same[2]["n"], "now")
            self.assertIn("एक ही दिशा", str(cm.exception))

    def test_source_limits(self):
        i = AB.index("a board tap follows the bot's own limits")
        seg = AB[i:i + 400]
        self.assertIn("_same >= SAME_DIR_MAX", seg)
        self.assertIn('>= WAIT_MAX_PENDING:', AB[i:i + 2600])

"""B539 (owner 12 Dec): weighted shadow vote F 0.8 / C 0.4 / T 0.2 on its own paper track (kind WV)."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T


class ShadowVoteTests(unittest.TestCase):
    def test_weighted_vote(self):
        wv = T.ab.weighted_vote
        row = {"F": {"b": 80, "s": 20}, "C": {"b": 60, "s": 40}, "T": {"b": 40, "s": 60}, "O": {"b": 0, "s": 100}, "N": {"b": 0, "s": 100}}
        self.assertEqual(wv(row, {"F": 0.8, "C": 0.4, "T": 0.2}), (1, round((64 + 24 + 8) / 1.4, 1)))
        self.assertEqual(wv({"F": {"b": 80, "s": 20}}, {"F": 0.8, "C": 0.4}), (0, 0.0))

    def test_track_opens_and_reports(self):
        ab = T.ab
        old = (ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SHADOW_VOTE, ab.SHADOW_W)
        try:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SHADOW_VOTE, ab.SHADOW_W = True, "2000-01-01", True, {"T": 1.0}
            t = [T.ts(10, 0)]
            bot, opened, _ = T.make(lambda: t[0], agree=80)
            bot.deps.update({"contract": lambda *a: {"seg": 2, "sid": 1, "lot": 75}, "watch_raw": lambda *a: None, "px_raw": lambda *a: None,
                             "strikes": lambda n: ("2026-12-16", [24000, 24050]), "spot": lambda n: 24010})
            bot.set_config(True, 4, 3, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
            bot.step()
            wv = [w for w in bot.state.get("twins") or [] if w.get("kind") == "WV"]
            self.assertEqual(len(wv), 1)
            self.assertEqual(wv[0]["side"], "CE")
            wv[0].update(entry=100.0, exit={"pnl": 10, "reason": "TARGET"})
            self.assertIn("शैडो वोट", "\n".join(ab.twin_lines(bot.state["twins"], [])))
        finally:
            ab.INVERT_SIGNALS, ab.ALT_FROM, ab.SHADOW_VOTE, ab.SHADOW_W = old


if __name__ == "__main__":
    unittest.main()

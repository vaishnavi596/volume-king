"""B706: with lopsided vote weights, equal weights are tried on paper beside today's weights."""
import types
import unittest

import auto_bot
import wv_engine


class Balanced(unittest.TestCase):
    W = {k: {"CE": 0.0, "PE": 0.0} for k in wv_engine.INPUTS}

    def weights(self):
        w = {k: dict(v) for k, v in self.W.items()}
        w["FL"] = {"CE": 3.79, "PE": 4.64}
        for k, p in (("M", 2.88), ("F", 3.23), ("DT", 5.8)):
            w[k]["PE"] = p
        return w

    def test_report_of_28_dec_is_lopsided(self):
        self.assertTrue(wv_engine.lopsided(self.weights()))
        self.assertFalse(wv_engine.lopsided(wv_engine.balanced()))

    def test_equal_weights_let_a_call_through(self):
        votes = {"FL": 1, "M": 1, "F": -1}
        self.assertEqual(wv_engine.decide(votes, self.weights())[0], 0)
        self.assertEqual(wv_engine.decide(votes, wv_engine.balanced())[0], 1)

    def test_both_paper_tracks_open_once_and_never_an_order(self):
        rows = []
        bot = types.SimpleNamespace(state={"twins": []}, _twin_add=rows.append, deps={
            "contract": lambda *a: {"seg": 1, "sid": 2, "lot": 75}, "watch_raw": lambda *a: None, "px_raw": lambda *a: 10.0,
            "strikes": lambda n: ("x", [100, 200]), "spot": lambda n: 101})
        for _ in range(2):
            auto_bot.AutoBot._shadow_balanced(bot, "NIFTY", 1798450000.0, 600, None, -1, 1)
        self.assertEqual([(w["kind"], w["side"]) for w in rows], [("BO", "PE"), ("BW", "CE")])


if __name__ == "__main__":
    unittest.main()

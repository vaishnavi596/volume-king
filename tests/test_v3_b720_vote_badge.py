"""B720 (owner 30 Dec 13:22 "वोट का परसेंटेज में विरोधाभास है, ऐसा क्यों?"): the board's badge says how many votes were counted, and an earlier vote never stands as today's."""
import pathlib
import sys
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "backend"), str(ROOT / "tests")]
import v3_vote_words as W   # noqa: E402
import wv_engine as we   # noqa: E402

BOT = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
WEIGHTS = {"T": {"CE": 0, "PE": 3.92}, "C": {"CE": 0, "PE": 0}, "F": {"CE": 0, "PE": 2.1}, "O": {"CE": 0, "PE": 0}, "FL": {"CE": 0, "PE": 4.9}}


class Engine(unittest.TestCase):
    def test_tell(self):
        votes = {"T": 1, "C": 1, "F": -1, "O": 0, "FL": -1}
        d, share, *_ = we.decide(votes, WEIGHTS)
        self.assertEqual((d, share), (-1, 100.0))
        self.assertEqual(we.tell(votes, WEIGHTS, d), {"c": 2, "n": 4, "x": 2, "k": ["F", "फ़िल्टर"]})
        self.assertEqual(we.tell({}, {}, 0), {"c": 0, "n": 0, "x": 0, "k": []})

    def test_decide_does_not_know_it(self):
        src = (ROOT / "backend" / "wv_engine.py").read_text(encoding="utf-8")
        self.assertNotIn("tell(", src[src.index("def decide("):src.index("def tell(")])


class Board(unittest.TestCase):
    def row(self, bd, fd, st):
        import auto_bot as ab
        now = time.time()
        boxes = {k: {"score": 70 * bd} for k in "TC"}
        with unittest.mock.patch.object(ab, "box_confidence", lambda r: (bd, 59.0, 3)), unittest.mock.patch.object(ab, "filter_confidence", lambda r: (fd, 100.0, 5)):
            b = ab.AutoBot(None, {"signals": lambda n: (boxes, {}), "spot": lambda n: 62500.7, "open_ids": lambda: []}, clock=lambda: now)
            b.state["status"]["BANKNIFTY"] = dict(st, at=int(now), **({"wv_at": int(now)} if st.pop("fresh", 0) else {"wv_at": int(now) - 40}))
            return next(r for r in b.board()["rows"] if r["n"] == "BANKNIFTY")

    def test_an_earlier_vote_is_not_shown(self):
        r = self.row(1, -1, {"wv": 100.0, "wvd": -1, "tl": "गिरता"})
        self.assertEqual(r["d"], 0)
        self.assertIn("बॉक्स ▲59% • फ़िल्टर ▼100%", r["why"])

    def test_the_newest_vote_comes_with_its_count(self):
        r = self.row(-1, -1, {"wv": 100.0, "wvd": -1, "tl": "गिरता", "wvn": {"c": 2, "n": 4, "x": 1, "k": ["F"]}, "fresh": 1})
        self.assertEqual((r["d"], r["pct"], r["vn"]["c"], r["vn"]["n"]), (-1, 100, 2, 4))

    def test_the_record_keeps_the_raw_value(self):
        self.assertIn('**({"wv": st.get("wv"), "of": st.get("of") or ""} if fresh', BOT)
        self.assertIn('_jj["wvn"] = [st["wvn"].get("c"), st["wvn"].get("n")]', BOT)


class Words(unittest.TestCase):
    def test_line(self):
        vn = {"c": 2, "n": 7, "x": 3, "k": ["F", "फ़िल्टर"]}
        self.assertEqual(W.line(vn, -1), "7 में 2 वोट गिने (F, फ़िल्टर), 5 का भार 0 • 3 उल्टी तरफ़")
        self.assertEqual(W.line(vn, 0), "")
        self.assertTrue(W.thin(vn))
        self.assertFalse(W.thin({"c": 4, "n": 5, "x": 1}))
        for bad in (None, {}, {"c": 0, "n": 3}, {"c": "2", "n": 3}, {"c": 4, "n": 3}, {"c": True, "n": 3}):
            self.assertIsNone(W.good(bad))

    def test_the_pill(self):
        from test_audit import start
        _p, v = start({"scanner_live": False})
        pill = v["side_pill"]
        self.assertEqual(pill(-1, 100, "", {"c": 2, "n": 7, "x": 3}).content.value, "▼ मंदी 2/7 वोट")
        self.assertIsNone(pill(-1, 100, "", {"c": 2, "n": 7, "x": 3}).bgcolor)
        self.assertEqual(pill(1, 80, "", {"c": 4, "n": 5, "x": 1}).content.value, "▲ तेज़ी 4/5 वोट")
        self.assertEqual(pill(1, 76).content.value, "▲ तेज़ी 76%")   # the watchlist cards and an older server: as before
        self.assertEqual(pill(0, 0, "• उलझा", {"c": 2, "n": 7}).content.value, "• उलझा")


import unittest.mock   # noqa: E402

if __name__ == "__main__":
    unittest.main()

"""B737 (owner 1 Jan 10:48, 10:49): today's names on Home right under the open trades, one row each, with a switch that hides them and stays as it was left."""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "backend"), str(ROOT / "tests")]
import names_now as nn   # noqa: E402
import test_v3_b667_phone_page as P   # noqa: E402
from screen_map_b733 import place   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
DAY = "2027-01-01"
N5 = {"five": True, "d": DAY, "names": ["NIFTY", "BANKNIFTY", "SENSEX", "BSE", "M&M"], "res": {"M&M": [1, 0, -1310.0], "SENSEX": [1, 1, 0.0]}}


def st(why, b=50.2, f=75.0, c=2):
    return {"box": b, "filter": f, "cats": c, "why": why}


BOT = {"ok": True, "enabled": True, "day": DAY, "hold": {"held": None}, "names": {
    "NIFTY": st("वोट-भार कम: 0% (चाहिए 60), 7 इनपुट (चाहिए 3)", 0.0), "BANKNIFTY": st("वोट-भार कम: 75% (चाहिए 60), 2 इनपुट (चाहिए 3)"), "SENSEX": st("इस नाम का सौदा पहले से खुला"),
    "BSE": st("बॉक्स और फ़िल्टर उल्टी दिशा में"), "M&M": st("रुझान ख़िलाफ़: 5m तेज़ी", 69.5)}}
BOOK = [{"id": 1, "bot": True, "symbol": "M&M 3450 PE 25Jan27", "status": "CLOSED", "net_pnl": -1310.0, "pnl": -1260.0},
        {"id": 2, "bot": True, "symbol": "SENSEX 84500 PE 07Jan27", "status": "OPEN", "entry": 212.0, "ltp": 216.4, "stop": 197.16, "target": 222.6, "floating_pnl": 264.0},
        {"id": 3, "bot": False, "symbol": "NIFTY 25350 CE 25Jan27", "status": "CLOSED", "net_pnl": 900.0}]


def draw(hidden=False, more=False, n5=N5, bot=BOT, book=BOOK):
    return nn.draw(P.page(), nn.rows(n5, bot, book, DAY), hidden, more, None, None).text()


class Rows(unittest.TestCase):
    def test_every_name_of_the_day_with_its_state_and_result(self):
        r = nn.rows(N5, BOT, BOOK, DAY)
        self.assertEqual([x["n"] for x in r], ["SENSEX", "M&M", "NIFTY", "BANKNIFTY", "BSE"], "the running one first, then what traded, then the list's own order")
        t = draw()
        for s in ("आज के 5 नाम", "1 चल रहा, 4 इंतज़ार", "SENSEX PUT 84500  चल रहा", "₹212 → ₹216.4 • स्टॉप 197.16 • टारगेट 222.6", "+₹264", "M&M  इंतज़ार", "5 मिनट का रुझान ऊपर, PUT रुका", "-₹1,310", "1 सौदा, 1 हार",
                  "वोट का वज़न 0%, चाहिए 60%", "सिर्फ़ 2 वोट, चाहिए 3", "बॉक्स और फ़िल्टर उल्टी दिशा में", "सौदा नहीं"):
            self.assertIn(s, t)
        self.assertNotIn("900", t, "the owner's own trade is not the bot's")
        self.assertNotIn("पहले से खुला", t)

    def test_names_come_from_the_list_never_fixed(self):
        src = (ROOT / "src" / "names_now.py").read_text(encoding="utf-8").split('"""', 2)[2]
        for n in ("NIFTY", "SENSEX", "BSE"):
            self.assertNotIn(n, src)
        t = draw(n5={"names": ["TCS", "INFY"], "res": {}})
        self.assertIn("आज के 2 नाम", t)
        self.assertIn("INFY  इंतज़ार | पहली जाँच का इंतज़ार", t)

    def test_a_name_inside_another_name(self):
        r = {x["n"]: x for x in nn.rows({"names": ["NIFTY", "BANKNIFTY"], "res": {"BANKNIFTY": [1, 1, 0]}}, BOT, [dict(BOOK[1], symbol="BANKNIFTY 62500 CE 25Jan27")], DAY)}
        self.assertEqual((len(r["NIFTY"]["live"]), len(r["BANKNIFTY"]["live"])), (0, 1))
        self.assertEqual(nn.leg(r["BANKNIFTY"]["live"][0]), "CALL 62500")

    def test_open_again_after_a_closed_trade(self):
        t = draw(n5=dict(N5, res={"SENSEX": [3, 1, -400.0]}), book=[BOOK[1], dict(BOOK[0], symbol="SENSEX 84500 PE 07Jan27", net_pnl=-900.0), dict(BOOK[0], symbol="SENSEX 84400 PE 07Jan27", net_pnl=500.0)])
        self.assertIn("+₹264 | 3 सौदे, 1 जीत, 1 हार, कटे -₹400", t)

    def test_wins_are_left_out_when_the_book_does_not_have_them_all(self):
        self.assertEqual(nn.count_words(3, 0, [5.0]), "3 सौदे")
        self.assertEqual(nn.count_words(2, 0, [5.0, -1.0]), "2 सौदे, 1 जीत, 1 हार")

    def test_no_answer_yet_off_held_and_yesterday(self):
        one = lambda b: next(x for x in nn.rows(N5, b, [], DAY) if x["n"] == "BSE")["text"]   # noqa: E731
        self.assertEqual(one(None), "हाल आ रहा है")
        self.assertEqual(one(dict(BOT, enabled=False)), "ऑटो-बोट बंद है")
        self.assertEqual(one(dict(BOT, day="2026-12-31")), "आज की जाँच अभी शुरू नहीं हुई")
        self.assertEqual(one(dict(BOT, hold={"held": {"t": 1}})), "आज के लिए रुका, नया सौदा नहीं")

    def test_reasons(self):
        r = lambda w: nn.reason({"why": w})   # noqa: E731
        self.assertEqual(r("रुझान ख़िलाफ़: 15m मंदी"), "15 मिनट का रुझान नीचे, CALL रुका")
        self.assertEqual(r("समय-सीमा के बाहर (09:30–15:14)"), "नए सौदे का समय 09:30 से 15:14")
        for w in ("एक साथ 5 सौदे खुले", "कोई नया कारण"):
            self.assertEqual((r(w), nn.full({"why": w})), (w, w), "an unknown reason stays word for word")
        w = "सुरक्षित क्षेत्र: आज NIFTY की बड़ी चाल (सबसे बड़ा स्विंग 0.81%, दिन की चाल 0.8%) — नया सौदा नहीं"
        self.assertEqual(r(w), "सुरक्षित क्षेत्र: आज NIFTY की बड़ी चाल")
        long_ = dict(BOT, names=dict(BOT["names"], BSE=st(w)))
        self.assertNotIn("0.81%", draw(bot=long_))
        self.assertIn(w + " | बॉक्स 50.2%", draw(more=True, bot=long_), "a long one is whole with the figures, and so in the copy")

    def test_the_bots_own_words_are_the_ones_read_here(self):
        """The server's sentences that reason() shortens; a changed one fails here, not silently on the phone."""
        import wv_engine as wv
        row = {"5m": {"bias": "BULLISH"}, "15m": {"bias": None}}
        self.assertEqual(nn.reason({"why": wv.gates(600, None, "PE", row)}), "5 मिनट का रुझान ऊपर, PUT रुका")
        bot = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn('"वोट-भार कम: %.0f%% (चाहिए %g), %d इनपुट (चाहिए %d)"', bot)
        self.assertIn('"समय-सीमा के बाहर (%s–%s)"', bot)

    @unittest.skipUnless(importlib.util.find_spec("flet"), "flet is not here")
    def test_with_the_real_flet_controls(self):
        import flet as ft
        import v3_morning_page as mp
        ui = {k: "#111111" for k in ("WHITE", "GOLD", "GREEN", "RED", "MUTED", "BORDER", "PANEL", "PANEL2", "BG", "CALL", "PUT", "NAME", "ORANGE", "LIVE")}
        ui.update(txt=lambda s, size=14, color=None, bold=False: ft.Text(str(s), size=size, color=color), ctxt=lambda parts, size=12, bold=False: ft.Text(spans=[ft.TextSpan(str(x)) for x, _c in parts], size=size),
                  sgn_col=lambda v: "#00ff00", fold=None)
        for hidden in (False, True):
            c = nn.draw(mp.Page(ft, ui), nn.rows(N5, BOT, BOOK, DAY), hidden, True, lambda e: None, lambda e: None)
            self.assertEqual(len(c.controls), 1 if hidden else 6)
            sw = [x for x in c.controls[0].controls if isinstance(getattr(x, "content", None), ft.Switch)]
            self.assertEqual([x.content.value for x in sw], [not hidden])


class Switch(unittest.TestCase):
    def test_hidden_keeps_one_line_with_the_switch(self):
        t = draw(hidden=True)
        self.assertIn("आज के 5 नाम | 1 चल रहा, 4 इंतज़ार", t)
        self.assertIn("छिपे", t)
        self.assertNotIn("SENSEX", t)

    def test_figures_on_asking_and_always_in_the_copy(self):
        self.assertNotIn("बॉक्स 69.5%", draw())
        self.assertIn("बॉक्स 69.5% • फ़िल्टर 75.0% • वर्ग 2/4", draw(more=True))
        self.assertIn("7 इनपुट, चाहिए 3", draw(more=True))
        self.assertIn('hid=not copying() and bool((prefs.get("fold_open") or {}).get("home_n5off"))', MAIN)
        self.assertIn("def pos_more_on():return copying() or", MAIN)
        self.assertIn('lambda e:home_flip("n5off","positions")', MAIN)   # kept with the other folds, so it stays after a restart

    def test_place_under_the_open_trades_and_no_second_list(self):
        self.assertIn("list(first)+([names_rows(n5)] if n5 else [])", MAIN)
        self.assertNotIn("names5(n5,ist_today())[1:]", MAIN)
        self.assertIn('if not any(v.startswith(str(n)+":") for n in (n5 or {}).get("names") or [])', MAIN)

    def test_drawn_again_only_when_a_reason_changes(self):
        other = dict(BOT, names=dict(BOT["names"], BSE=st("बॉक्स और फ़िल्टर उल्टी दिशा में", 61.0)))
        self.assertEqual(nn.sig(BOT), nn.sig(other))
        self.assertNotEqual(nn.sig(BOT), nn.sig(dict(BOT, names=dict(BOT["names"], BSE=st("एक साथ 5 सौदे खुले")))))
        self.assertIsInstance(nn.sig(None), str)

    def test_every_line_has_its_place_in_the_full_report(self):
        for s in ("आज के 5 नाम | 1 चल रहा, 4 इंतज़ार | दिख रहे", "M&M  इंतज़ार • 5 मिनट का रुझान ऊपर, PUT रुका | -₹1,310 1 सौदा, 1 हार", "SENSEX PUT 84500  चल रहा • ₹212 → ₹216.4"):
            self.assertTrue(place(s), s)


if __name__ == "__main__":
    unittest.main()

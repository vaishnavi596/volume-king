"""B735 (owner 31 Dec 21:18 "क्रिप्टो का एक ही सौदा 3 जगह दिख रहा है, 2 जगह, उसको हटा के एक जगह ही करें", 21:25 "प्रॉफिट एंड लॉस ... हाईलाइट होना चाहिए ना कि इसमें किस तरह से है"): one crypto
page; each running trade once on top with its profit or loss large, warnings under it, then the sums, the rule's words folded; nothing of the old pages is lost."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import test_v3_b727_crypto_one as t727   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


def busy():
    """Losing and winning hedge trades, a new-rule trade, an auto trade and a weekend trade by hand."""
    st = json.loads(json.dumps(t727.state()))
    by = {r["coin"]: r for r in st["coins"]}
    for r in st["coins"]:
        for s in ("L", "S"):
            r["mine"][s].update(open=False, upnl=0, margin=0)
    by["BTC"]["mine"]["L"].update(open=True, upnl=-25.19, margin=80, net=-20.0, avg=100.0, first=100.0, tp=101.0, liq=95.0, liq_pct=4.0)
    by["SOL"]["mine"]["S"].update(open=True, upnl=15.17, margin=60, net=30.0, avg=100.0, first=100.0, tp=99.0)
    by["SILVER"]["policy"] = {"L": {"open": True, "upnl": -0.92, "margin": 40, "net": -1.0, "n": 1, "max": 19}, "S": {}}
    by["ETH"].setdefault("tracks", {}).setdefault("filter_bot", {})["L"] = {"open": True, "upnl": 2.5, "margin": 15, "net": 2.4, "avg": 100.0, "stop": 97.0, "tp": 106.0, "why": "चारों ऊपर"}
    st["weekend"] = {"on": True, "pos": [{"kind": "hand", "coin": "SOL", "side": "L", "size": 100, "px": 99.0, "pnl": 1.11}, {"kind": "rule", "coin": "BTC", "side": "L", "size": 100, "pnl": 9.99}]}
    return st


class Page(unittest.TestCase):
    def panel(self, coin=None, demo=True):
        import flet as ft
        import crypto_one
        self.ft, self.errors = ft, []
        dc = {"demo_state": json.loads(json.dumps(t727.SOL)), "rules_state": json.loads(json.dumps(t727.RULES))} if demo else {}
        p = crypto_one.OnePanel(ft, object(), object(), dict(t727.COLS, GREEN="#00FF00", RED="#FF0000"), lambda: False, lambda *a: self.errors.append(a), {"state": busy()}, dc)
        p.pick(coin)
        self.assertFalse(self.errors)
        return p

    def flat(self, c):
        out = [c]
        for k in c._get_children():
            out += self.flat(k)
        return out

    def texts(self, c):
        return [x for x in self.flat(c) if isinstance(x, self.ft.Text)]

    def words(self, c):
        return [str(x.value) for x in self.texts(c)]

    def test_every_running_trade_once(self):
        p = self.panel()
        got = {(k, no, s): x[0] for k, no, by, _m in p.open_trades(p.state) for s, v in by.items() for x in v}
        self.assertEqual(got, {("BTC", 7, "L"): -25.19, ("ETH", 8, "L"): 2.5, ("SOL", 7, "S"): 15.17, ("SOL", 9, "L"): 1.11, ("SILVER", 12, "L"): -0.92})
        t = self.words(p.control)
        for x in ("-$25.19", "+$15.17", "+$2.50", "+$1.11", "-$0.92", "-$25.96", "+$1.50"):
            self.assertEqual(t.count(x), 1, x)
        self.assertNotIn("+$9.99", t, "the weekend tool's record line is no trade")

    def test_profit_and_loss_stand_out_and_how_is_folded(self):
        for coin in (None, "BTC", "SOL", "SILVER"):
            p = self.panel(coin)
            ts = self.texts(p.live)
            big = [x for x in ts if str(x.value) in ("-$25.19", "+$15.17", "-$0.92", "-$25.96")]
            self.assertTrue(big)
            for x in big:
                self.assertGreaterEqual(x.size, 18)
                self.assertEqual(x.color, "#FF0000" if str(x.value)[0] == "-" else "#00FF00")
            words = " ".join(str(x.value) for x in ts)
            for how in ("औसत भाव", "टारगेट ", "औसत 0/", "अगला ", "ADX", "वॉलेट $"):
                self.assertNotIn(how, words, (coin, how))

    def test_trades_then_warnings_then_sums(self):
        for coin, total in ((None, "कुल हिसाब • पेपर"), ("SOL", "SOL का कुल • पेपर")):
            t = self.words(self.panel(coin).live)
            self.assertLess(t.index("चल रहे सौदे • पेपर"), t.index("चल रहे सौदे • Demo, नकली पैसा"))
            warn = next(i for i, x in enumerate(t) if x.startswith("⚠ Demo SOL LONG"))
            self.assertLess(t.index("चल रहे सौदे • Demo, नकली पैसा"), warn)
            self.assertLess(warn, t.index(total))

    def test_demo_warnings(self):
        p = self.panel("SOL")
        p.demo.state["sides"]["L"].update(liq_pct=3.1, short=12, pol={"frozen": True})
        t = " ".join(p.demo_warnings("SOL"))
        for w in ("काट देना बेहतर", "liq सिर्फ़ 3.1% दूर", "पैसा कम", "औसत रुके हैं"):
            self.assertIn(w, t)
        self.assertIn("⚠ Demo सोना: Delta पर स्टॉप नहीं है, सर्वर फिर लगा रहा है", p.demo_warnings(None))
        self.assertEqual([x for x in p.demo_warnings("SOL") if "सोना" in x], [])
        p.demo.state["age"] = 600
        self.assertTrue([x for x in p.demo_warnings(None) if "सेवा रुकी है" in x])

    def test_a_press_on_a_demo_trade_opens_its_part(self):
        p = self.panel()
        p.pick_open("SOL", True)
        self.assertTrue(p.coin() == "SOL" and p.is_open("demo"))
        p.pick_open("BTC", False)
        self.assertTrue(p.coin() == "BTC" and not p.is_open("demo"))

    def test_nothing_runs(self):
        p = self.panel("GOLD", demo=False)
        t = self.words(p.live)
        self.assertIn("कोई खुला नहीं", t)
        self.assertNotIn("चल रहे सौदे • Demo, नकली पैसा", t)

    def test_what_stood_only_on_the_old_pages_is_here(self):
        p = self.panel()
        for k in ("pnl", "records", "general", "bot", "demo"):
            p.flip(k)
        t = "\n".join(self.words(p.control)) + "\n".join(str(getattr(c, "text", "") or "") + str(getattr(c, "label", "") or "") for c in self.flat(p.control))
        for w in ("पक्का ", "फ़ंड = शुरू के", "आपका हेज बोट (हर कॉइन अपनी सेटिंग)", "ऑटो बोट (4 वर्ग फ़िल्टर)", "आपका हेज बोट (BTC, ETH, SOL)", "सोना-चाँदी • paper", "धीमी चाल", "सबसे अच्छा", "ट्रेंड मीटर", "RAM ",
                  "वॉलेट $", "फ़ीस %", "★ ट्रैक", "तुलना वाला preset", "सेटिंग सहेजें", "पेपर START", "पेपर STOP", "पेपर सब बंद", "छोटी रिपोर्ट कॉपी", "LIVE (असली पैसा): बंद", "LONG key भेजें", "key हटाओ"):
            self.assertIn(w, t)
        p = self.panel("BTC")
        for k in ("detail", "auto", "hset", "policy"):
            p.flip(k)
        t = "\n".join(self.words(p.control))
        for w in ("पूरे ", "कटा ", "liq 4.0% दूर", "औसत भाव", "हर ऑर्डर", "संकेत का इंतज़ार"):
            self.assertIn(w, t)
        self.assertNotIn("आख़िरी 5 बंद सौदे", t, "they stand in the coin's own list")

    def test_closed_trades_of_a_coin_are_all_in_its_one_list(self):
        p = self.panel("BTC")
        tr = next(r for r in p.state["coins"] if r["coin"] == "BTC")["mine"]["track"]
        p.state["recent"] = [{"t": 1766140000 + i, "coin": "BTC", "side": "L", "why": "tp", "pnl": i, "track": tr} for i in range(30)]
        self.assertEqual(len([x for x in self.words(p.closed(p.state, "BTC")) if "BTC" in x]), 30)

    def test_the_general_settings_keep_what_is_typed(self):
        p = self.panel()
        p.flip("general")
        box = p.general
        f = next(c for c in self.flat(box) if getattr(c, "label", "") == "वॉलेट $")
        f.value = "777"
        p.paint()
        self.assertIs(p.general, box)
        self.assertEqual(f.value, "777")
        p.flip("general")
        p.flip("general")
        self.assertIsNot(p.general, box)

    def test_demo_part_shows_money_first(self):
        import delta_demo_page as d
        p = self.panel("SOL")
        p.flip("demo")
        t = self.texts(p.demo.live)
        pl = next(x for x in t if str(x.value) == "-$25.96")
        self.assertGreaterEqual(pl.size, 20)
        rows = p.demo.sol_rows(p.demo.state)
        top = [str(x.value) for r in rows for x in self.texts(r)]
        self.assertLess(top.index("-$25.96"), next(i for i, x in enumerate(top) if x.startswith("खाते में")))
        self.assertIn("⚠ LONG: पैसा मत डालें, काट देना बेहतर", top)
        fold = p.demo.folds["side_L"]
        self.assertIn("Delta पर लगे ऑर्डर: 0 • स्टॉप और TP हमेशा", self.words(fold))
        p.demo.cache["demo_fold_side_L"] = True
        p.demo.sol_rows(p.demo.state)
        self.assertTrue(p.demo.folds["side_L"].initially_expanded, "put on the screen anew, it is still open")
        self.assertIsInstance(p.demo, d.DemoPanel)

    def test_other_demo_rules_show_money_first(self):
        import delta_rules_page as rp
        p = self.panel("GOLD")
        p.flip("demo")
        t = self.texts(p.demo.live)
        self.assertGreaterEqual(next(x for x in t if str(x.value) == "+$1.50").size, 20)
        self.assertTrue([x for x in t if str(x.value).startswith("⚠ Delta पर स्टॉप नहीं है")], "a missing stop is never folded away")
        p.demo.rules["gold"]["pos"]["stop"] = 3400.0
        p.demo.paint()
        self.assertIn("LONG 4 lot @ 3500.0", " ".join(self.words(p.demo.folds["rule_gold"])), "price, size and stop are in the folded part")
        self.assertTrue(callable(rp.card))


class Main(unittest.TestCase):
    def test_the_app_opens_the_one_page_from_every_old_place(self):
        from test_joint_layout_refresh import start
        for old in (7, 8, 9, 10, 11, 12):
            _page, v = start({"last_page": old, "scanner_live": False})
            self.assertEqual(v["current"][0], 12, old)
        for old in (7, 10, 11):
            v["select"](0)
            v["navigate_to"](old)
            self.assertEqual(v["current"][0], 12, old)
        self.assertEqual({v["names"][i] for i in range(7, 13)}, {"क्रिप्टो सब"})

    def test_old_pages_are_gone_and_their_numbers_lead_to_the_one(self):
        for gone in ("def crypto_section(", "def demo_section(", '"हेज बोट")', "CRYPTO_PAGES"):
            self.assertNotIn(gone, MAIN)
        self.assertIn("CRYPTO_PAGE=12;OLD_CRYPTO=(7,8,9,10,11)", MAIN)
        self.assertIn("NAV_ORDER=(0,1,4,2,CRYPTO_PAGE)", MAIN)
        self.assertIn("if current[0] in OLD_CRYPTO:current[0]=CRYPTO_PAGE", MAIN)
        self.assertIn("nav_destination[0]=CRYPTO_PAGE if target in OLD_CRYPTO else target", MAIN)

    def test_home_says_how_many_and_their_sum_not_each_trade(self):
        import rules_home

        class P:
            NAME, MUTED, GOLD, RED, GREEN, WHITE = "n", "m", "g", "r", "gr", "w"
            txt = staticmethod(lambda t, *a: t)
            ctxt = staticmethod(lambda parts, *a: "".join(x[0] for x in parts))
            sgn_col = staticmethod(lambda x: "gr" if x > 0 else "r")
            pair = staticmethod(lambda a, b: a + " " + b)
        r = {"k": "c_hedge", "g": "CR", "cur": "$", "op": 3, "m": 150.0, "on": True, "pos": [{"s": "BTC LONG", "n": 3, "net": -25.19}, {"s": "BTC SHORT", "net": 2.5}, {"s": "SOL LONG", "net": 15.0}]}
        got = rules_home.Rules(type("Q", (P,), {"ft": None})(), {}).under(r, None)
        self.assertEqual(got, ["LONG और SHORT साथ, औसत", "3 खुले, अभी -$7.69  लगी $150"])
        got = rules_home.Rules(type("Q", (P,), {"ft": None})(), {}).under(dict(r, op=0, pos=[], m=0), None)
        self.assertEqual(got, ["LONG और SHORT साथ, औसत"])


if __name__ == "__main__":
    unittest.main()

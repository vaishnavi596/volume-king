"""B731 (owner 31 Dec 12:24): Select all and the "पूरा पेज कॉपी" button copy a page with its folded parts, in lines, from the phone's own data, without keys, fields or account ids."""
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import flet as ft   # noqa: E402
import page_copy as pc   # noqa: E402
import test_v3_b727_crypto_one as t727   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


class NoServer:
    def __getattr__(self, k):
        raise AssertionError("the server was asked: " + k)


class Words(unittest.TestCase):
    def test_folded_parts_and_rows(self):
        T = ft.Text
        root = ft.Column([
            ft.Row([T("कॉइन"), T("भाव"), T("–")]),
            ft.Container(content=T(spans=[ft.TextSpan("LONG "), ft.TextSpan("+$3")])),
            ft.ExpansionTile(title=T("बंद पट्टी"), initially_expanded=False, controls=[ft.Column([T("अंदर की बात"), T("दो\nलाइन")])]),
            ft.ExpansionTile(title=T("खाली पट्टी"), controls=[ft.TextField(label="secret", value="my-secret-value", password=True)]),
            ft.ResponsiveRow([ft.Container(content=ft.Column([T("#%d • 3490.5%d पर • $14.6" % (i, i)), T("नया औसत 3559.9"), T("liq 3339.3"), T("असली लीवरेज 1.5x")])) for i in (4, 5)]),
            ft.Container(content=T("छिपा"), visible=False),
            ft.ElevatedButton("काटें"), ft.Container(content=T("5%"), on_click=lambda e: None), ft.Checkbox(label="टिक", value=True), T("कम ▴")])
        self.assertEqual(pc.lines(root), ["कॉइन | भाव | –", "LONG +$3", "▸ बंद पट्टी", "अंदर की बात", "दो", "लाइन", "▸ खाली पट्टी", pc.EMPTY,
                                          "#4 • 3490.54 पर • $14.6 • नया औसत 3559.9 • liq 3339.3 • असली लीवरेज 1.5x", "#5 • 3490.55 पर • $14.6 • नया औसत 3559.9 • liq 3339.3 • असली लीवरेज 1.5x"])

    def test_ids_keys_and_addresses_stay_out(self):
        t = pc.clean("LONG key: Delta खाता id 91827364 ठीक\nclient id AB1234\nkey aB3dE5fG7hJ9kL1mN3pQ5r\n130.21.80.24\nनंबर 1100223344")
        for x in ("91827364", "AB1234", "aB3dE5fG7hJ9kL1mN3pQ5r", "130.21.80.24", "1100223344"):
            self.assertNotIn(x, t)
        same = "₹1,00,000 • 48061.91 • -$2,300.55 • OI 13662 • 2026-12-31 • 28 12:52 • NIFTY 25400 PE • 0.000012345678 • BANKNIFTY 63200 PE 25Jan27"
        self.assertEqual(pc.clean(same), same)

    def test_select_all_is_told_from_a_small_selection(self):
        self.assertTrue(pc.whole("BOT KINGv2.4.0+कोड1521MASTERक्रिप्टो सब○ ○ ● ○सबBTC...बंद करोकॉपी करें (6646)"))
        self.assertTrue(pc.whole("BOT KINGv2.4.0...पूरा पेज कॉपी करें\n"))
        for x in ("", None, "औसत भाव 3580.22", "BOT KINGv2.4.0+कोड1521", "सोना हेज ... कॉपी करें (12)"):
            self.assertFalse(pc.whole(x))


class Crypto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.st = t727.state()

    def make(self, st=None, only=None, demo=None):
        self.errors = []
        cache = {"state": st or self.st, "state_ok_at": time.monotonic(), "one_coin": "ETH", "one_open": ["hset"]}
        dc = demo if demo is not None else {"demo_state": t727.SOL, "rules_state": t727.RULES}
        before = json.dumps([cache, dc], sort_keys=True, default=str)
        out = pc.crypto(ft, NoServer(), dict(t727.COLS), cache, dc, lambda *a: self.errors.append(a), only)
        self.assertEqual(json.dumps([cache, dc], sort_keys=True, default=str), before, "the page on the screen keeps its coin and its open parts")
        self.assertFalse(self.errors)
        return out

    def test_five_coins_with_every_part(self):
        out = self.make()
        heads = [x for x in out if x.startswith("== ")]
        self.assertEqual(heads, ["== सब कॉइन ==", "== BTC ==", "== ETH ==", "== SOL ==", "== सोना (GOLD) ==", "== चाँदी (SILVER) =="])
        self.assertFalse([x for x in out if "नहीं बना" in x])
        for i, h in enumerate(heads[1:], 1):
            a, b = out.index(h), out.index(heads[i + 1]) if i + 1 < len(heads) else len(out)
            part = "\n".join(out[a:b])
            for w in ("▸ नया नियम", "LONG (पुराना नियम)", "SHORT (पुराना नियम)", "के औसत (उल्टा % / लक्ष्य %)", "▸ सौदे का ब्योरा", "▸ वोट, सेटिंग और रोकें", "फ़िल्टर वोट", "कटे सौदे", "DEMO"):
                self.assertIn(w, part, h)
        self.assertLess(max(len(x) for x in out), 420, "lines a person can read")
        self.assertLess(len(out), 1200)

    def test_the_average_boxes_and_the_liq_are_there(self):
        st = json.loads(json.dumps(self.st))
        r = next(x for x in st["coins"] if x["coin"] == "GOLD")
        r["mine"]["L"] = {"open": True, "on": True, "n": 3, "max": 10, "avg": 3580.22, "qty": 0.17, "first": 3647.79, "last": 3544.6, "margin": 40, "liq": 3358.33, "liq_pct": 5.8, "next": 3490.52, "tp": 3637.51, "upnl": -3.29, "wallet": 649}
        t = "\n".join(self.make(st, ("GOLD",)))
        for w in ("औसत भाव 3580.22", "टारगेट 3637.51", "liquidation 3358.33", "#4 • "):
            self.assertIn(w, t)
        self.assertNotIn("== BTC ==", t)

    def test_no_data_is_said(self):
        out = pc.crypto(ft, NoServer(), dict(t727.COLS), {}, {})
        self.assertIn("अभी फ़ोन पर नहीं है", out[0])
        self.assertIn("अभी फ़ोन पर नहीं है", pc.join("होम", [], now=0))

    def test_demo_part_has_settings_but_no_field(self):
        cache = {"state": self.st, "state_ok_at": 1.0}
        d = {"demo_state": dict(t727.SOL, settings={"sides": {"L": {"lev": 10, "range": 10, "max_avg": 8}}, "day_loss": 100}), "rules_state": t727.RULES}
        t = "\n".join(pc.crypto(ft, NoServer(), dict(t727.COLS), cache, d))
        self.assertIn("LONG की सेटिंग: 10x • रेंज 10% • 8 औसत", t)
        self.assertIn("रोज़ घाटा सीमा $100", t)
        self.assertNotIn("secret\n", t)


class OldTradeFirst(unittest.TestCase):
    """GOLD LONG on 31 Dec: the old rule's trade was open and the new rule's box said a trade opens on the next move."""
    def box(self, mine_open):
        st = json.loads(json.dumps(t727.state()))
        r = next(x for x in st["coins"] if x["coin"] == "GOLD")
        st["settings"]["policy"]["GOLD"]["L"]["on"] = True
        r["mine"]["L"] = {"open": mine_open, "on": True}
        r["policy"]["L"] = {"open": False, "line": "नया सौदा अगली चाल पर खुलेगा"}
        import crypto_page
        p = crypto_page.CryptoPanel(ft, object(), object(), dict(t727.COLS), lambda: False, None, {"state": st}, "dash")
        return "\n".join(pc.lines(p.policy_box(r, st)))

    def test_words(self):
        self.assertIn("उसके कटने के बाद अगला सौदा इस नियम से खुलेगा", self.box(True))
        self.assertNotIn("अगली चाल पर", self.box(True))
        self.assertIn("नया सौदा अगली चाल पर खुलेगा", self.box(False))


class LiqWarningOnMetals(unittest.TestCase):
    """B728's warning (liq before the stop) covers gold and silver as every other coin, on the page of all coins and on the coin's own."""
    def test_gold_and_silver(self):
        cf = {"lev": 15, "base": 15, "avg": 11, "mult": 1.1, "max_avg": 10, "steps": [0.952], "stop_pct": 10, "guard": True, "on": True}
        for coin in ("GOLD", "SILVER"):
            st = json.loads(json.dumps(t727.state()))
            for k, v in st["settings"]["coin_cfg"].items():
                v.update({s: dict(cf, lev=5, stop_pct=5) for s in ("L", "S")})
            st["settings"]["coin_cfg"][coin]["L"] = dict(cf)
            r = next(x for x in st["coins"] if x["coin"] == coin)
            r["px"] = 3564.97
            r["mine"]["L"] = {"open": True, "on": True, "n": 3, "max": 10, "avg": 3580.22, "first": 3647.79, "liq": 3358.33, "liq_pct": 5.8, "qty": 0.17}
            r["policy"] = {}
            import crypto_page
            p = crypto_page.CryptoPanel(ft, object(), object(), dict(t727.COLS), lambda: False, None, {"state": st}, "dash")
            for coins in (st["coins"], [r]):
                t = "\n".join(x for c in p.warn_box(dict(st, coins=coins), "mine") for x in pc.lines(c))
                self.assertIn("औसत रुक जाएँ तो liq स्टॉप से पहले: %s LONG 15x/10%%" % coin, t)
                self.assertIn("%s LONG liq 3358.33 (5.8%% दूर), स्टॉप 3283.01" % coin, t)


class Wiring(unittest.TestCase):
    def test_button_and_select_all(self):
        self.assertIn('ft.Text("पूरा पेज कॉपी"', MAIN)
        self.assertIn("on_click=lambda e:page.run_task(copy_whole_page)", MAIN)
        self.assertIn("text=await asyncio.to_thread(page_copy_text,current[0])", MAIN)
        self.assertIn("strip_copy.visible=i!=2", MAIN)

    def test_never_the_heavy_report(self):
        a = MAIN.index("    def page_copy_text(i):")
        part = MAIN[a:MAIN.index("    def remembered_fold(", a)]
        for w in ("copy_full_report", "copy_brief_report", "desk_fetch", "desk_keep", "server_report"):
            self.assertNotIn(w, part)

    def test_copying_changes_nothing_on_the_screen(self):
        for w in ('if copying():return ft.Container(content=factory())', "if copying():return   # B731", "and not copying():\n                ab_last", 'if not upd["auto"] and not copying():'):
            self.assertIn(w, MAIN)


if __name__ == "__main__":
    unittest.main()

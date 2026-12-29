"""B708 (owner 26 Dec "हाँ, पेपर पर बनाओ"): "शनिवार-रविवार" - a hand tool, PAPER ONLY, its own book. The owner picks hedge / LONG / SHORT,
target 1 / 1.5, stop 2 / 2.5 / 3 and the size, and presses खोलें inside Sat 00:00 - Mon 00:00 IST; stop and target are watched on the server
on the same prices as the paper hedge; Sun 23:55 closes what is open (late = at the first price after, marked). A record-only line does the
study's rule (200-hour side, Sat 09:00, target 1.5, stop 3). Nothing else in the engine may move, and there is no order code."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in ("backend", "ops", "src", "tests"):
    sys.path.append(os.path.join(ROOT, _p))
import crypto_engine as ce  # noqa: E402

S0 = int(datetime(2026, 12, 26, 0, 0, tzinfo=ce.IST).timestamp())   # a Saturday 00:00 IST
H = 3600


def recs(d):
    p = os.path.join(d, "weekend-trades.jsonl")
    return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []


def h1(t, last, first=None):
    """300 finished hours: the 200-hour average is `first` (default: 10 % under the last close)"""
    first = last * 0.9 if first is None else first
    return [[int(t) // H * H - (300 - i) * H, first, first, first, first if i < 299 else last, 1.0] for i in range(300)]


class World:
    def __init__(self, d, t=S0 + 10 * H):
        self.d, self.clock = d, [float(t)]
        self.e = self.make()

    def make(self):
        e = ce.Engine(base=self.d, now=lambda: self.clock[0], fetch=lambda *a, **k: {"result": []})
        e.settings["weekend"]["on"] = getattr(self, "on", True)
        return e

    def at(self, t, **px):
        self.clock[0] = float(t)
        for c, p in px.items():
            self.e.tick[c] = {"px": p, "t": t, "fund": self.e.tick.get(c, {}).get("fund", 0.0)}
            self.e.h1[c] = self.e.h1.get(c) or h1(t, p)
        self.e.wk_step(t)

    def press(self, coin, side, what):
        cmd = ce.clean_cmd({"action": "wk", "coin": coin, "side": side, "what": what})
        try:
            self.e.apply_one(cmd)
            return ""
        except ValueError as exc:
            return str(exc)


class Sums(unittest.TestCase):
    def test_window_and_money(self):
        hm = lambda x: datetime.fromtimestamp(x, ce.IST).strftime("%a %H:%M")
        for t in (S0 - 3 * 86400, S0, S0 + 30 * H, S0 + 2 * 86400 - 1):
            self.assertEqual([hm(x) for x in ce.wk_bounds(t)], ["Sat 00:00", "Sun 23:55", "Mon 00:00"])
        self.assertEqual(ce.wk_bounds(S0 + 2 * 86400)[0], S0 + 7 * 86400)   # Monday belongs to the next weekend
        self.assertEqual(ce.wk_money(1.5, 3, 100), (1.41, 3.15, 69))   # the study's figures
        self.assertEqual(ce.wk_money(1, 2, 100), (0.91, 2.15, 70))
        import crypto_page
        for a in ((1.5, 3, 100), (1, 2.5, 50), (1.5, 2, 500)):
            self.assertEqual(crypto_page.wk_money(*a), ce.wk_money(*a))   # the page says what the server will count

    def test_presses_are_checked(self):
        ok = ce.clean_cmd({"action": "wk", "coin": "SOL", "side": "H", "what": "open:1:2.5:50:ab12"})
        self.assertEqual((ok["what"], ok["tgt"], ok["stop"], ok["size"], ok["k"]), ("open", 1.0, 2.5, 50.0, "ab12"))
        for coin, side, what in (("GOLD", "L", "open:1.5:3:100:a"), ("BTC", "X", "open:1.5:3:100:a"), ("BTC", "L", "open:2:3:100:a"), ("BTC", "L", "open:1.5:4:100:a"),
                                 ("BTC", "L", "open:1.5:3:5000:a"), ("BTC", "L", "open:1.5:3:100:a-b"), ("BTC", "L", "open:1.5:3:100"), ("BTC", "H", "cut"), ("BTC", "L", "close")):
            with self.assertRaises(ValueError):
                ce.clean_cmd({"action": "wk", "coin": coin, "side": side, "what": what})
        self.assertEqual(ce.clean_cmd({"action": "wk", "coin": "ETH", "side": "A", "what": "cut"})["what"], "cut")

    def test_settings_switch_starts_off_and_patches_alone(self):
        s = ce.clean_settings({})
        self.assertEqual(s["weekend"], {"on": False})
        s2 = ce.patch_settings(s, "weekend.on", True)
        self.assertTrue(s2["weekend"]["on"])
        self.assertEqual({k: v for k, v in s2.items() if k != "weekend"}, {k: v for k, v in s.items() if k != "weekend"})


class Book(unittest.TestCase):
    def setUp(self):
        self.mem, ce.mem_avail_mb = ce.mem_avail_mb, lambda: 400
        self.tmp = tempfile.TemporaryDirectory()
        self.w = World(self.tmp.name, S0 + H)   # the tool came in on Saturday 01:00

    def tearDown(self):
        ce.mem_avail_mb = self.mem
        self.tmp.cleanup()

    def test_switch_window_double_press_and_one_per_side(self):
        w = self.w
        w.e.settings["weekend"]["on"] = False
        w.at(S0 + 10 * H, BTC=100000.0, ETH=3000.0, SOL=120.0)
        self.assertIn("स्विच बंद", w.press("BTC", "L", "open:1.5:3:100:k1"))
        w.e.settings["weekend"]["on"] = True
        w.at(S0 - 5 * H, BTC=100000.0)
        self.assertIn("खिड़की 26-12 को 00:00 पर खुलेगी", w.press("BTC", "L", "open:1.5:3:100:k1"))
        w.at(S0 + 48 * H - 120, BTC=100000.0)
        self.assertIn("खिड़की", w.press("BTC", "L", "open:1.5:3:100:k1"))   # after Sun 23:55 nothing new
        w.at(S0 + 10 * H, BTC=100000.0)
        self.assertEqual(w.press("BTC", "L", "open:1.5:3:100:k1"), "")
        self.assertEqual(w.press("BTC", "L", "open:1.5:3:100:k1"), "")   # the same press again: nothing more
        self.assertIn("LONG पहले से खुला", w.press("BTC", "L", "open:1:2:50:k2"))
        self.assertIn("LONG पहले से खुला", w.press("BTC", "H", "open:1:2:50:k3"))   # a hedge needs both sides free
        self.assertIn("पहले से खुला", w.e.wk_view(w.clock[0])["last"]["text"])   # the refusal goes back to the page
        self.assertEqual(w.press("ETH", "H", "open:1:2:50:k4"), "")
        opens = [r for r in recs(w.d) if r["rec"] == "open"]
        self.assertEqual(sorted((r["coin"], r["side"]) for r in opens), [("BTC", "L"), ("ETH", "L"), ("ETH", "S")])
        po = w.e.wk_pos["BTC|L"]
        self.assertEqual((po["tgt"], po["stop"], po["size"]), (101500.0, 97000.0, 100.0))
        self.assertIn("खुला सौदा नहीं", w.press("SOL", "A", "cut"))

    def test_target_stop_jump_and_hand_cut(self):
        w = self.w
        w.at(S0 + 10 * H, BTC=100000.0, ETH=3000.0, SOL=100.0)
        w.press("BTC", "L", "open:1.5:3:100:a")
        w.press("ETH", "S", "open:1:2:200:b")
        w.press("SOL", "H", "open:1.5:3:100:c")
        w.at(S0 + 11 * H, BTC=101600.0, ETH=3100.0, SOL=100.5)   # BTC past its target, ETH jumps past its stop (3.3 %)
        cl = {(r["coin"], r["side"]): r for r in recs(w.d) if r["rec"] == "close"}
        self.assertEqual((cl["BTC", "L"]["why"], cl["BTC", "L"]["exit"], cl["BTC", "L"]["pnl"]), ("tp", 101500.0, 1.41))   # the target fills at the target
        e = cl["ETH", "S"]
        self.assertEqual((e["why"], e["exit"]), ("stop", 3100.0))
        self.assertAlmostEqual(e["pnl"], -200 * (100 / 30 + 0.15) / 100, places=3)   # the whole jump counts, not just 2 %
        self.assertIn("खुला सौदा नहीं", w.press("BTC", "L", "cut"))
        self.assertEqual(w.press("SOL", "S", "cut"), "")   # one side of the hedge by hand, the other goes on
        self.assertIn("SOL|L", w.e.wk_pos)
        s = [r for r in recs(w.d) if r["rec"] == "close" and r["coin"] == "SOL"][0]
        self.assertEqual(s["why"], "hand")
        self.assertAlmostEqual(s["pnl"], 100 * (-0.5 - 0.15) / 100, places=3)
        w.at(S0 + 12 * H, SOL=101.5)
        self.assertNotIn("SOL|L", w.e.wk_pos)
        v = w.e.wk_view(w.clock[0])
        self.assertEqual((v["tot"]["n"], v["tot"]["tp"], v["tot"]["stops"], v["tot"]["wks"]), (4, 2, 1, 1))
        self.assertAlmostEqual(v["tot"]["net"], round(1.41 + e["pnl"] + s["pnl"] + 1.41, 2), places=2)

    def test_sunday_close_on_time_and_late_after_an_outage(self):
        w = self.w
        w.at(S0 + 10 * H, BTC=100000.0, ETH=3000.0, SOL=100.0)
        w.press("BTC", "L", "open:1.5:3:100:a")
        w.press("ETH", "L", "open:1.5:3:100:b")
        w.at(S0 + ce.WK_SHUT - 5, BTC=100500.0, ETH=3010.0)
        self.assertIn("BTC|L", w.e.wk_pos)
        w.e.tick["ETH"]["t"] = S0 + ce.WK_SHUT - 300   # BTC's price comes, ETH's does not (the old one is too old to use)
        w.at(S0 + ce.WK_SHUT + 5, BTC=100500.0)
        b = [r for r in recs(w.d) if r["rec"] == "close" and r["coin"] == "BTC"][0]
        self.assertEqual((b["why"], b["late"]), ("sun", False))
        self.assertIn("ETH|L", w.e.wk_pos)
        w.e = w.make()   # the server was off overnight
        w.at(S0 + 2 * 86400 + 5 * H, ETH=2990.0)
        e = [r for r in recs(w.d) if r["rec"] == "close" and r["coin"] == "ETH"][0]
        self.assertEqual((e["why"], e["late"], e["exit"]), ("sun", True, 2990.0))
        self.assertEqual(w.e.wk_view(w.clock[0])["tot"]["late"], 1)

    def test_rule_line_at_saturday_nine_restart_and_no_twice(self):
        w = self.w
        w.at(S0 + 8 * H, BTC=100000.0, ETH=3000.0, SOL=100.0)
        w.e.h1["SOL"] = h1(w.clock[0], 100.0, first=110.0)   # SOL under its 200-hour average
        w.at(S0 + 9 * H - 1)
        self.assertEqual([r for r in recs(w.d) if r.get("kind") == "rule"], [])
        w.at(S0 + 9 * H + 20, BTC=100000.0, ETH=3000.0, SOL=100.0)
        ru = {r["coin"]: r for r in recs(w.d) if r.get("kind") == "rule" and r["rec"] == "open"}
        self.assertEqual({c: r["side"] for c, r in ru.items()}, {"BTC": "L", "ETH": "L", "SOL": "S"})
        self.assertEqual((ru["BTC"]["tgt_pct"], ru["BTC"]["stop_pct"], ru["BTC"]["size"]), (1.5, 3.0, 100.0))
        os.remove(os.path.join(w.d, "weekend.json"))   # a crash after the record, before the state
        w.e = w.make()
        w.at(S0 + 9 * H + 60, BTC=100000.0, ETH=3000.0, SOL=100.0)
        self.assertEqual(len([r for r in recs(w.d) if r.get("kind") == "rule" and r["rec"] == "open"]), 3)   # never twice
        self.assertIn("खुला सौदा नहीं", w.press("BTC", "L", "cut"))   # a record trade is not the owner's to cut

    def test_rule_line_missed_when_away_and_left_out_before_it_came(self):
        w = self.w
        w.e.wk_since = S0 + 10 * H   # the tool came in at 10:00: this weekend's rule is left out
        w.at(S0 + 10 * H, BTC=100000.0, ETH=3000.0, SOL=100.0)
        self.assertEqual(recs(w.d), [])
        w.at(S0 + 7 * 86400 + 9 * H + 45 * 60, BTC=100000.0, ETH=3000.0, SOL=100.0)   # next Saturday the server was away until 09:45
        miss = [r for r in recs(w.d) if r["rec"] == "miss"]
        self.assertEqual(sorted(r["coin"] for r in miss), ["BTC", "ETH", "SOL"])
        self.assertEqual(w.e.wk_view(w.clock[0])["rule"]["miss"], 3)
        w.at(S0 + 7 * 86400 + 10 * H, BTC=100000.0)
        self.assertEqual(len(recs(w.d)), 3)   # nothing opened late

    def test_funding_like_the_paper_hedge(self):
        w = self.w
        t = (S0 + 10 * H) // 28800 * 28800 + 28800 - 600
        w.at(t, BTC=100000.0, ETH=3000.0, SOL=100.0)
        w.e.wk_fund_at = t
        w.press("SOL", "H", "open:1.5:3:100:a")
        for c in ("SOL",):
            w.e.tick[c]["fund"] = 0.01
        w.at(t + 700, SOL=100.0)
        self.assertAlmostEqual(w.e.wk_pos["SOL|L"]["fund"], -0.01, places=6)   # LONG pays, SHORT gets
        self.assertAlmostEqual(w.e.wk_pos["SOL|S"]["fund"], 0.01, places=6)
        w.at(t + 800, SOL=100.0)
        self.assertAlmostEqual(w.e.wk_pos["SOL|L"]["fund"], -0.01, places=6)   # once per 8 hours

    def test_nothing_else_moves_and_no_order_code(self):
        w = self.w
        before = json.dumps({k: v for k, v in w.e.sides.items()}, sort_keys=True)
        sett = json.dumps({k: v for k, v in w.e.settings.items() if k != "weekend"}, sort_keys=True)
        w.at(S0 + 9 * H + 10, BTC=100000.0, ETH=3000.0, SOL=100.0)
        w.press("BTC", "H", "open:1.5:3:500:a")
        w.at(S0 + 30 * H, BTC=90000.0, ETH=3500.0, SOL=80.0)
        w.at(S0 + 48 * H, BTC=90000.0, ETH=3500.0, SOL=80.0)
        self.assertEqual(before, json.dumps({k: v for k, v in w.e.sides.items()}, sort_keys=True))
        self.assertEqual(sett, json.dumps({k: v for k, v in w.e.settings.items() if k != "weekend"}, sort_keys=True))
        self.assertFalse(ce.LIVE_ORDERS_ENABLED)
        src = open(os.path.join(ROOT, "backend", "crypto_engine.py"), encoding="utf-8").read()
        part = src[src.index("# ---------------------------------------------------------------- B708"):src.index("def http_json")]
        part += src[src.index("    # -- B708: the weekend tool"):src.index("    def gold_step(self, t):")]
        code = "\n".join(ln.split("#")[0] for ln in part.split("\n") if not ln.strip().startswith('"""')).lower()
        for bad in ("http", "urllib", "fetch(", "api_key", "order", "delta_demo", "wallet", "day_loss", "self.sides"):
            self.assertNotIn(bad, code)

    def test_state_report_and_size(self):
        w = self.w
        w.at(S0 + 9 * H + 10, BTC=100000.0, ETH=3000.0, SOL=100.0)
        w.press("BTC", "L", "open:1.5:3:100:a")
        st = w.e.state()
        wk = st["weekend"]
        self.assertTrue(wk["inside"] and wk["on"])
        self.assertEqual(wk["coins"]["BTC"]["sug"], "L")
        self.assertEqual(len(wk["pos"]), 4)
        lines = [x for x in st["lines"] if x.startswith("CW")]
        self.assertTrue(lines[0].startswith("CW|चालू|खिड़की खुली|खुले 4|"))
        self.assertEqual(len(lines), 5)
        self.assertLess(len(json.dumps(wk, ensure_ascii=False)), 6000)   # the phone gets this every 5 s
        self.assertIn("weekend", ce.trim_state(st, "mine"))

    def test_backup_gets_the_record(self):
        import backup_b708_patch as bk
        import backup_b707_patch as b5
        src = "FILES = []\nPRIV = 'x'\n" + b5.ANCHOR + "    pass\n"
        src = b5.patch(src)
        ns = {}
        exec(bk.patch(src), ns)
        self.assertIn(("crypto/weekend-trades.jsonl", "x"), ns["FILES"])
        self.assertIn(("crypto/gold-trades.jsonl", "x"), ns["FILES"])
        self.assertIsNone(bk.patch(bk.patch(src)))
        sh = open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8").read()
        self.assertIn("backup_b708_patch.py", sh)
        self.assertLess(sh.index("backup_b707_patch.py"), sh.index("backup_b708_patch.py"))


class Page(unittest.TestCase):
    def panel(self, wk, kind="hedge"):
        import flet as ft
        import crypto_page
        import test_b623_crypto as t
        import test_b704_hedge_policy_page as p704
        _ft, _p, st = t.B629Tests()._panel({})
        if wk is None:
            st.pop("weekend", None)
        else:
            st["weekend"] = wk
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE", "CALL", "PUT")}
        gw = p704.Gw()
        gw.wk = []
        gw.crypto_wk_cmd = lambda coin, side, what: (gw.wk.append((coin, side, what)), {"ok": True})[1]
        p = crypto_page.CryptoPanel(ft, p704.Page(), gw, cols, lambda: False, cache={"state": st}, kind=kind)
        p.said = []
        p.confirm = lambda text, fn: (p.said.append(text), fn())
        p.snack = p.said.append
        p.paint()
        return p, gw, p704.text_of(p.live)

    def view(self, on=False, inside=True, pos=True):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            w.at(S0 + 9 * H + 10, BTC=100000.0, ETH=3000.0, SOL=100.0)
            w.e.h1["SOL"] = h1(w.clock[0], 100.0, first=110.0)
            if pos:
                w.press("BTC", "L", "open:1.5:3:100:a")
            w.e.settings["weekend"]["on"] = on
            return w.e.wk_view(w.clock[0] if inside else S0 - H)

    def test_box_on_the_hedge_page(self):
        _p, _g, txt = self.panel(self.view(on=True))
        for x in ("शनिवार-रविवार", "स्विच: चालू", "अपनी अलग किताब", "खिड़की खुली", "रविवार 23:55", "शनिवार सुबह 09:00 पर घुसना सबसे ठीक रहा", "रविवार रात बंद हुए", "हेज", "LONG", "SHORT",
                  "1.5%", "2.5%", "$100", "लक्ष्य पर +$1.41 • स्टॉप पर -$3.15", "बराबरी को लक्ष्य 69%", "परख में आया 57-58%", "सुझाव SHORT", "खोलें", "अभी काटें",
                  "BTC LONG $100 @ 100000.00", "खुले सौदे (1)", "अपना कुल", "नियम की रिकॉर्ड लाइन: खुले 0 • बंद 0"):
            self.assertIn(x, txt)

    def test_chips_hedge_line_and_press(self):
        p, gw, _t = self.panel(self.view(on=True))
        p.wk_set("SOL", "m", "H")
        p.wk_set("SOL", "t", 1.0)
        p.wk_set("SOL", "s", 2.0)
        p.wk_set("SOL", "z", 50.0)
        import test_b704_hedge_policy_page as p704
        txt = p704.text_of(p.live)
        self.assertIn("परख में हेज दोनों साल घाटे में", txt)
        self.assertIn("लक्ष्य पर +$0.45 • स्टॉप पर -$1.07 (fees कटकर) • दोनों तरफ़", txt)
        p.ask_wk_open("SOL", "H", 1.0, 2.0, 50.0, p.state["weekend"])
        self.assertEqual(gw.wk[-1][:2], ("SOL", "H"))
        self.assertTrue(gw.wk[-1][2].startswith("open:1:2:50:"))
        ce.clean_cmd({"action": "wk", "coin": "SOL", "side": "H", "what": gw.wk[-1][2]})   # the server takes what the page sends
        self.assertIn("हेज जोड़ी दोनों साल घाटे", p.said[0])
        p.ask_wk_cut(p.state["weekend"]["pos"][0])
        self.assertEqual(gw.wk[-1], ("BTC", "L", "cut"))
        p.ask_wk_switch(False)
        self.assertEqual(gw.patches[-1], ("weekend.on", False))

    def test_off_or_outside_says_why_and_sends_nothing(self):
        p, gw, txt = self.panel(self.view(on=False, pos=False))
        self.assertIn("स्विच: बंद", txt)
        self.assertIn("कोई खुला सौदा नहीं", txt)
        p.ask_wk_open("BTC", "L", 1.5, 3.0, 100.0, p.state["weekend"])
        self.assertIn("चालू करें", p.said[-1])
        p2, gw2, txt2 = self.panel(self.view(on=True, inside=False, pos=False))
        self.assertIn("खिड़की 26 Dec 00:00 को खुलेगी", txt2)
        p2.ask_wk_open("BTC", "L", 1.5, 3.0, 100.0, p2.state["weekend"])
        self.assertEqual((gw.wk, gw2.wk), ([], []))

    def test_before_the_server_update_and_on_other_pages(self):
        self.assertIn("सर्वर अपडेट के बाद", self.panel(None)[2])
        self.assertNotIn("शनिवार-रविवार", self.panel(self.view(), "metal")[2])


if __name__ == "__main__":
    unittest.main()

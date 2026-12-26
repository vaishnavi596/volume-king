"""B704 on the phone: the new hedge rule's part of the hedge page - switch OFF at first, 3 numbers, Hold with the money check,
and saves that send only what changed (the server merges it)."""
import asyncio
import unittest

import flet as ft
import crypto_page


def text_of(ctrl):
    out, todo, seen = [], [ctrl], set()
    while todo:
        x = todo.pop()
        if x is None or id(x) in seen:
            continue
        seen.add(id(x))
        for k in ("value", "text"):
            if isinstance(getattr(x, k, None), str):
                out.append(getattr(x, k))
        for k in ("controls", "content", "title", "subtitle"):
            y = getattr(x, k, None)
            todo += list(y) if isinstance(y, (list, tuple)) else [y] if y is not None and not isinstance(y, str) else []
    return " | ".join(out)


class Gw:
    def __init__(self):
        self.patches, self.cmds, self.whole = [], [], 0

    def crypto_settings_patch(self, path, value):
        self.patches.append((path, value))
        return {"ok": True}

    def crypto_pol_cmd(self, coin, side, what):
        self.cmds.append((coin, side, what))
        return {"ok": True}

    def crypto_settings_save(self, s):
        self.whole += 1
        return {"ok": True}


class Page:
    def run_task(self, fn, *a):
        return asyncio.run(fn(*a))

    def open(self, _x):
        pass

    def close(self, _x):
        pass


def panel(change=None, coin="SOL"):
    import test_b623_crypto as t
    _ft, _p, st = t.B629Tests()._panel({})
    if change:
        change(st)
    cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE", "CALL", "PUT")}
    gw = Gw()
    p = crypto_page.CryptoPanel(ft, Page(), gw, cols, lambda: False, cache={"state": st, "open_coin": coin}, kind="hedge")
    p.asked = []
    p.confirm = lambda text, fn: (p.asked.append(text), fn())
    p.snack = lambda text: p.asked.append(text)
    p.paint = lambda: None
    return p, gw, st


class PolicyPage(unittest.TestCase):
    def test_state_has_the_rule_and_it_starts_off(self):
        _p, _gw, st = panel()
        pol = st["settings"]["policy"]["SOL"]
        self.assertFalse(pol["L"]["on"] or pol["S"]["on"])
        self.assertEqual(pol["L"]["stop"], 25)
        row = next(r for r in st["coins"] if r["coin"] == "SOL")
        self.assertIn("L", row["policy"])

    def test_box_shows_switch_numbers_and_table(self):
        p, _gw, st = panel()
        row = next(r for r in st["coins"] if r["coin"] == "SOL")
        txt = text_of(p.policy_box(row, st))
        self.assertIn("नया नियम (सभी कॉइन की एक नीति) • SOL", txt)
        self.assertIn("LONG • बंद", txt)
        self.assertIn("▶ चालू करें", txt)
        self.assertIn("16 औसत", txt)
        self.assertIn("स्टॉप 25%", txt)
        self.assertIn("नए नियम की सेटिंग", txt)

    def test_open_side_shows_three_numbers_and_hold_button(self):
        def opened(st):
            row = next(r for r in st["coins"] if r["coin"] == "SOL")
            row["policy"]["L"].update(open=True, n=5, max=16, tgt_pct=1.3, tp=63.1, stop_pct=25, stop_loss=-61.2, avg=62.0, upnl=-3.1, liq=40.2,
                                      hold_need=293, wallet=311, line="अगला औसत 60.10 पर")
        p, gw, st = panel(opened)
        row = next(r for r in st["coins"] if r["coin"] == "SOL")
        txt = text_of(p.policy_box(row, st))
        self.assertIn("औसत 5/16 • लक्ष्य 1.3%", txt)
        self.assertIn("स्टॉप 25%", txt)
        self.assertIn("होल्ड (65%)", txt)
        self.assertIn("हाथ से काटें", txt)
        p.ask_pol("SOL", "L", "hold")
        self.assertIn("चाहिए $293 • है $311", p.asked[0])
        self.assertNotIn("कमी", p.asked[0])
        self.assertEqual(gw.cmds, [("SOL", "L", "hold")])
        row["policy"]["L"]["wallet"] = 150
        p.ask_pol("SOL", "L", "hold")
        self.assertIn("कमी $143", p.asked[-2])

    def test_switch_and_save_send_only_what_changed(self):
        p, gw, st = panel()
        p.ask_pol_switch("SOL", "S", True)
        self.assertEqual(gw.patches, [("policy.SOL.S.on", True)])
        row = next(r for r in st["coins"] if r["coin"] == "SOL")
        p.policy_box(row, st)
        f = p.forms[("pol", "SOL")]["fields"]
        f["L"]["stop"].value = "30"
        f["S"]["tp"].value = "1.5,1.3,1.0,0.8,0.6"
        gw.patches.clear()
        p.ask_pol_save("SOL")
        self.assertEqual(gw.patches, [("policy.SOL.L.stop", "30"), ("policy.SOL.S.tp", ["1.5", "1.3", "1.0", "0.8", "0.6"])])
        gw.patches.clear()
        p.forms.clear()
        p.policy_box(row, st)
        p.ask_pol_save("SOL")
        self.assertEqual(gw.patches, [])
        self.assertIn("कुछ नहीं बदला", p.asked[-1])

    def test_old_coin_save_sends_only_the_changed_setting(self):
        p, gw, st = panel()
        cur = dict(st["settings"]["coin_cfg"]["SOL"]["L"])
        cur["lev"] = 7
        asyncio.run(p.save_coin(("mine", "SOL"), {"L": cur}))
        self.assertEqual(gw.patches, [("coin_cfg.SOL.L.lev", 7)])
        self.assertEqual(gw.whole, 0)

    def test_phone_levels_match_the_server(self):
        import crypto_engine as ce
        for coin in ("SOL", "BTC", "ETH"):
            for stop in (15, 25, 30, 40, 60):
                d = dict(ce.pol_defaults(coin), stop=stop)
                self.assertEqual(crypto_page.pol_levels(d), ce.pol_levels(d))
                for n in range(1, 20):
                    self.assertEqual(crypto_page.pol_tgt(d, n), ce.pol_target_pct(d, n))

    def test_old_server_falls_back_to_whole_save(self):
        p, gw, st = panel()
        gw.crypto_settings_patch = lambda path, value: {"ok": False, "reason": "HTTP_404"}
        asyncio.run(p.save_coin(("mine", "SOL"), {"day_loss": 77}))
        self.assertEqual(gw.whole, 1)


if __name__ == "__main__":
    unittest.main()

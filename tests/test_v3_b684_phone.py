"""B684 on the phone: the ticket's strike goes with the name and the expiry, and an empty crypto list says how many trades were closed."""
import unittest

import flet as ft
from test_audit import event, start

BSE = {"scanner_live": False, "option_symbol": "BSE", "option_strike": "4300", "option_side": "PE", "option_strike_for": ["BSE", "Nearest", "2026-12-29"]}


def text_of(ctrl):
    out, todo, seen = [], [ctrl], set()
    while todo:
        x = todo.pop()
        if x is None or id(x) in seen:
            continue
        seen.add(id(x))
        if isinstance(getattr(x, "value", None), str):
            out.append(x.value)
        for k in ("controls", "content", "title", "subtitle"):
            y = getattr(x, k, None)
            todo += list(y) if isinstance(y, (list, tuple)) else [y] if y is not None and not isinstance(y, str) else []
    return " | ".join(out)


class Ticket(unittest.TestCase):
    def app(self, **more):
        page, v = start(dict(BSE, **more))
        v["select"](1)
        return page, v

    def prefs(self, page):
        return page.client_storage.get("bot_king_preferences")

    def test_name_change_empties_strike_price_and_levels(self):
        page, v = self.app()
        self.assertEqual(v["option_strike"].value, "4300")
        v["ticket_pick"](4300.0, "PE", 120.5)
        self.assertTrue(v["tk_sl_price"].value)
        v["chain_symbol"].value = "NIFTY"
        v["chain_symbol"].on_change(event(v["chain_symbol"]))
        self.assertEqual((v["option_strike"].value, v["tk"]["prem"], v["tk_sl_price"].value, v["tk_tg_price"].value, v["tk_limit"].value), ("", "", "", "", ""))
        self.assertIn("पुराना स्ट्राइक हटाया", v["tk_note"].value)
        self.assertEqual(self.prefs(page)["option_strike"], "")
        v["ticket_pick"](25300.0, "CE", 90.0)               # a chain tap fills it again and is remembered
        self.assertEqual((v["option_strike"].value, self.prefs(page)["option_strike"], self.prefs(page)["option_strike_for"][0]), ("25300", "25300", "NIFTY"))

    def test_expiry_change_empties_it_and_a_reload_does_not(self):
        _page, v = self.app()
        v["ticket_expiry"]("Nearest")
        self.assertEqual(v["option_strike"].value, "4300")
        v["ticket_expiry_date"]("2026-12-29")               # the same date by its chip
        self.assertEqual(v["option_strike"].value, "4300")
        v["ticket_expiry_date"]("2027-01-25")
        self.assertEqual(v["option_strike"].value, "")
        v["option_strike"].value = "4400"
        v["option_strike"].on_change(event(v["option_strike"]))
        v["ticket_expiry"]("Next")
        self.assertEqual(v["option_strike"].value, "")

    def test_app_start_does_not_bring_back_a_strike_of_another_name(self):
        for who in (["TCS", "Nearest", "2026-12-29"], None):
            page, v = self.app(option_strike_for=who)
            self.assertEqual(v["option_strike"].value or "", "", who)

    def test_same_stock_opened_again_keeps_the_strike_another_one_does_not(self):
        _page, v = self.app()
        v["pick_chain_index"]("BSE")
        self.assertEqual(v["option_strike"].value, "4300")
        v["pick_chain_index"]("SENSEX")
        self.assertEqual(v["option_strike"].value, "")


class CryptoClosed(unittest.TestCase):
    def shown(self, kind, change):
        import crypto_page
        import test_b623_crypto as t
        _ft, _p, st = t.B629Tests()._panel({})
        change(st)
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE")}
        p = crypto_page.CryptoPanel(ft, object(), object(), cols, lambda: False, cache={"state": st, "open_coin": "BTC"}, kind=kind)
        p.paint()
        return text_of(p.control)

    def test_count_when_the_short_list_has_none(self):
        def many(st):
            st["recent"] = []
            st["tracks"]["filter_bot"]["cycles"] = 104
            st["mine"]["cycles"] = 6
            for r in st["coins"]:
                r["mine"]["L"]["cycles"], r["mine"]["S"]["cycles"] = (2, 1) if r["coin"] in ("SOL", "GOLD") else (0, 0)
        self.assertIn("हाल की सूची में नहीं • कुल 104 सौदे बंद हुए", self.shown("filter", many))
        self.assertIn("हाल की सूची में नहीं • कुल 3 सौदे बंद हुए", self.shown("hedge", many))
        self.assertIn("हाल की सूची में नहीं • कुल 3 सौदे बंद हुए", self.shown("metal", many))
        self.assertIn("हाल की सूची में नहीं • कुल 110 सौदे बंद हुए", self.shown("dash", many))
        self.assertIn("अभी कोई बंद सौदा नहीं", self.shown("filter", lambda st: None))

    def test_the_auto_bots_own_trades_show(self):
        def some(st):
            st["recent"] = [{"t": 1766140000 + i, "coin": "SOL", "track": "filter_bot", "side": "L", "why": "TP", "pnl": 1.0 + i} for i in range(15)]
        self.assertEqual(self.shown("filter", some).count("SOL L •"), 15)


if __name__ == "__main__":
    unittest.main()

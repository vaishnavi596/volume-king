"""B663 (owner 23 Dec "हाँ, बारहों बनाओ"): 12 layout and colour fixes, phone only."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
CRYPTO = (ROOT / "src" / "crypto_page.py").read_text(encoding="utf-8")


def seg(a, b, src=MAIN):
    return src[src.index(a):src.index(b, src.index(a))]


def colour(name):
    return re.search(r'\b%s="(#[0-9A-Fa-f]{6})"' % name, MAIN).group(1)


def lum(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def contrast(a, b):
    a, b = sorted((lum(a), lum(b)), reverse=True)
    return (a + .05) / (b + .05)


class Colours(unittest.TestCase):
    def test_sides_have_their_own_readable_colours(self):
        for n in ("CALL", "PUT", "WHITE"):
            for bg in ("PANEL", "PANEL2", "BG"):
                self.assertGreaterEqual(contrast(colour(n), colour(bg)), 4.5, (n, bg))
        for n in ("CALL", "PUT"):   # dark text on the CE / PE chip
            self.assertGreaterEqual(contrast(colour("BG"), colour(n)), 4.5)
        self.assertEqual(len({colour(n) for n in ("CALL", "PUT", "GREEN", "RED", "GOLD", "LIVE")}), 6)

    def test_green_red_are_not_used_for_sides(self):
        self.assertIn('bgcolor=CALL if kind=="CE" else PUT', seg("def trade_title(", "def rest_of("))
        for a, b in (("def watch_box_line(sym):", "def watch_trades_line(sym):"), ("def side_pill(", "mh_full=set()"), ("def bot_box_chips(", "def five_engine_chips(")):
            self.assertNotIn("GREEN", seg(a, b))
        self.assertNotIn('c["GREEN"] if s == "L"', CRYPTO)
        self.assertNotIn('"LONG", c["GREEN"]', CRYPTO)

    def test_no_pure_white(self):
        self.assertNotIn("#F2F7FB", MAIN)
        self.assertNotIn("color=WHITE)],spacing=8,wrap=True", MAIN)


class Money(unittest.TestCase):
    def test_one_form(self):
        import crypto_page as cp
        self.assertEqual([cp._m(x) for x in (1.2, -1.2, 0, -0.001, None, "x")], ["+$1.20", "-$1.20", "$0.00", "$0.00", "—", "—"])
        self.assertNotIn("%s$", CRYPTO)   # the dollar sign never follows the number


class HedgeWarnings(unittest.TestCase):
    def panel(self, lev):
        import crypto_page as cp
        p = cp.CryptoPanel.__new__(cp.CryptoPanel)
        one = {"lev": lev, "base": 15, "avg": 11, "mult": 1.1, "max_avg": 10, "stop_pct": 35, "on": True}
        p.state = {"settings": {"coin_cfg": {c: {"L": one, "S": one, "on": True, "day_loss": 40} for c in ("BTC", "ETH")}}}
        p.c = {k: k for k in ("GOLD", "MUTED", "RED")}
        p.t = lambda text, *a, **k: text
        return p

    def test_range_warning_leaves_the_coin_row_and_carries_a_safe_stop(self):
        p = self.panel(15)
        row, info, warn = p.warn_lines({"coin": "BTC", "day": {"mine": -3}}, "mine", {})
        self.assertEqual(row, [])
        self.assertEqual(info, ["आज -$3.00 • घाटा-सीमा $40"])
        self.assertEqual([w[0] for w in warn], ["liq", "liq"])
        import crypto_page as cp
        safe = warn[0][3]
        self.assertTrue(cp.range_safe(safe, p.state["settings"]["coin_cfg"]["BTC"]["L"]))
        self.assertEqual(self.panel(2).warn_lines({"coin": "BTC"}, "mine", {})[2], [])

    def test_daily_limit_hit_stays_in_the_row(self):
        row, info, _w = self.panel(2).warn_lines({"coin": "BTC", "day": {"mine": -41, "mine_hit": True}}, "mine", {})
        self.assertTrue(row and row[0].startswith("⛔ आज घाटा-सीमा पूरी"))
        self.assertEqual(info, [])

    def test_enough_wallet_never_reads_safe_while_liquidation_comes_first(self):
        p = self.panel(15)
        d = {"levels": [1, 2], "open": True, "n": 0, "wallet": 650, "need35": 600, "need25": 200, "marks": {}}
        out = p.ladder_lines(d, True, 35)
        self.assertIn("काफ़ी • पर liq पहले", out[2])
        self.assertNotIn("liq पहले", out[1])
        self.assertNotIn("liq पहले", p.ladder_lines(d)[2])


class Texts(unittest.TestCase):
    def test_auto_card_tells_the_running_rules(self):
        card = seg("def auto_bot_card():", "def device_control_section():")
        self.assertIn("स्टॉप 7%, टारगेट 5%, बीच में निकास नहीं", card)
        for old in ("आधा मुनाफ़ा बुक", "ट्रेल", "4 में से 3 वर्ग"):
            self.assertNotIn(old, card)
        bot = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        wv = (ROOT / "backend" / "wv_engine.py").read_text(encoding="utf-8")
        for want in ('"BOTKING_SIMPLE_STOP_PCT", "7"', '"BOTKING_SIMPLE_PCT", "5"', '"BOTKING_PLAIN_EXITS", "1"', '"BOTKING_ENTRY_FROM", "09:30"'):
            self.assertIn(want, bot)   # a changed server default must change this card too
        self.assertIn('"BOTKING_WV_SHARE", "60"', wv)
        self.assertIn('label="5 बॉक्स ≥ %"', MAIN)

    def test_details_open_on_a_tap(self):
        for t in ("def watch_flip(sym):", "def pos_more_flip(", "def closed_row(o):", "def coin_facts("):
            self.assertIn(t, MAIN + CRYPTO)
        self.assertIn("[move_hist_block(sym),five_cell,assessment_cell,signal_cell,freshness_cell,watch_trades_line(sym)]", MAIN)

    def test_averaging_is_folded_when_empty(self):
        self.assertIn('initially_expanded=bool(str(tk_lv1_price.value or "").strip())', MAIN)   # str(None) = "None" kept it open

    def test_help_icon_only_on_headings(self):
        wrap = seg("def decorate_help(", "scan_shared=market_store")
        self.assertNotIn("expand=True),info],spacing=4", wrap)
        self.assertIn("show_help(title,None,help_fields(child))", MAIN)


if __name__ == "__main__":
    unittest.main()

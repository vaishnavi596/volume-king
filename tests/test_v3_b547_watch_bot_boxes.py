"""B547: the Watchlist shows the bot's own server boxes (T C F O + M/S info), checks all 54 names,
shows every stored day of the move history with sideways scroll, and the phone scan / 3m warmup / news are off."""
import time
import unittest
from pathlib import Path

import flet as ft
from test_audit import start

R = Path(__file__).resolve().parents[1]
MAIN = (R / "src" / "main.py").read_text(encoding="utf-8")


def texts(ctrl, out=None):
    out = [] if out is None else out
    if ctrl is None:
        return out
    v = getattr(ctrl, "value", None)
    if isinstance(v, str):
        out.append(v)
    for attr in ("content", "controls", "title", "subtitle"):
        c = getattr(ctrl, attr, None)
        if isinstance(c, list):
            for x in c:
                texts(x, out)
        elif c is not None and not isinstance(c, str):
            texts(c, out)
    return out


def table(rows):
    return {"at": time.time(), "market_open": True, "rows": rows,
            "vote_boxes": ["T", "C", "F", "O"], "shadow_min": 70}


class B547Tests(unittest.TestCase):
    def test_bot_box_chips_show_server_vote_and_empty_reason(self):
        _, v = start({"source": "Dhan"})
        v["server_boxes_cache"]["table"] = table({
            "TCS": {"T": {"b": 70, "s": 30}, "C": {"b": 60, "s": 40}, "M": {"h30": {"b": 55, "s": 45}},
                    "O": {"b": 80, "s": 20}, "why": {},
                    "V": {"d": 0, "p": 0.0, "n": 3, "need": 4},
                    "S": {"d": 1, "p": 72.0, "on": True}}})
        shown = " | ".join(texts(v["five_engine_chips"]("TCS")))
        self.assertIn("F", shown)
        self.assertIn("खाली", shown)          # F is empty and says so
        self.assertIn("वोट में नहीं", shown)    # M is shown but not counted
        self.assertIn("वोट हाँ", shown)         # shadow 72% >= 70 votes
        self.assertIn("बोट का बॉक्स-वोट", shown)

    def test_kill_switch_restores_legacy_chips(self):
        _, v = start({"source": "Dhan", "bot_boxes": False, "scanner_live": False})
        chips = v["five_engine_chips"]("NIFTY")
        self.assertTrue(hasattr(chips, "controls"))
        self.assertNotIn("बोट का बॉक्स-वोट", " ".join(texts(chips)))

    def test_server_lean_follows_bot_vote(self):
        _, v = start({"source": "Dhan"})
        v["server_boxes_cache"]["table"] = table({
            "TCS": {"V": {"d": 1, "p": 66.0, "n": 4, "need": 4}},
            "SBIN": {"V": {"d": 0, "p": 0.0, "n": 2, "need": 4}}})
        self.assertEqual(v["server_lean"]("TCS")[0], "BULLISH")
        self.assertEqual(v["server_lean"]("SBIN")[0], "WAIT")

    def test_undecided_share_says_tie_or_missing_data(self):
        """B672 (owner's screenshot 23 Dec): a card without a side had no bar and the same "no vote" for two different cases."""
        _, v = start({"source": "Dhan"})
        v["server_boxes_cache"]["table"] = table({
            "HDFCBANK": {"V": {"d": 0, "p": 50.0, "n": 4, "need": 4}},
            "ADANIPORTS": {"V": {"d": 0, "p": 0.0, "n": 3, "need": 4}},
            "TCS": {"V": {"d": 1, "p": 66.0, "n": 4, "need": 4}},
            "SBIN": {"V": {"d": -1, "p": 80.0, "n": 4, "need": 4}}})
        said = lambda s: " ".join(texts(v["server_badge"](s)))  # noqa: E731
        self.assertEqual([said(s) for s in ("HDFCBANK", "ADANIPORTS", "TCS", "SBIN")], ["• बराबर 50%", "• 3/4 डेटा", "▲ तेज़ी 66%", "▼ मंदी 80%"])
        parts = lambda s: [c.expand for c in v["server_bar"](s, 3).controls]  # noqa: E731
        self.assertEqual([parts(s) for s in ("HDFCBANK", "TCS", "SBIN")], [[50, 50], [66, 34], [20, 80]])
        grey = v["server_bar"]("ADANIPORTS", 3)
        self.assertIsInstance(grey, ft.Container)
        self.assertEqual((grey.height, grey.bgcolor), (3, v["side_pill"](0, 0).bgcolor))
        self.assertEqual([v["server_lean"](s)[0] for s in ("HDFCBANK", "ADANIPORTS")], ["WAIT", "WAIT"])   # sorting, filters and counts stay as they were
        self.assertIn('([server_bar(sym,3)] if _lean else [])', MAIN)

    def test_vote_coverage_names_missing_rows(self):
        _, v = start({"source": "Dhan"})
        syms = ["NIFTY", "BANKNIFTY", "SENSEX"] + [s for s in v["all_watch_symbols"]()]
        rows = {s: {"V": {"d": 1, "p": 60.0, "n": 4, "need": 4}} for s in syms[1:]}
        v["server_boxes_cache"]["table"] = table(rows)
        shown = " ".join(texts(v["watch_vote_coverage"]()))
        self.assertIn("%d/%d" % (len(syms) - 1, len(syms)), shown)
        self.assertIn(syms[0], shown)

    def test_move_history_shows_every_day_with_scroll(self):
        _, v = start({"source": "Dhan"})
        # row layout read by move_hist_block: [day, close%, _, _, up30, down30, _, dir30, high%, low%]
        days = [["2026-11-%02d" % i, 0.2, None, None, 0.6, 0.4, None, "U", 1.0, -0.5] for i in range(1, 21)]
        v["desk_cache"]["mhist"] = {"rows": {"TCS": {"days": days}}}
        block = v["move_hist_block"]("TCS")
        rows = []
        def walk(c):
            if isinstance(c, ft.Row) and c.scroll:
                rows.append(c)
            for attr in ("content", "controls"):
                x = getattr(c, attr, None)
                for y in (x if isinstance(x, list) else [x] if x is not None else []):
                    walk(y)
        walk(block)
        self.assertTrue(rows, "the day grid must scroll sideways")
        self.assertEqual(len(rows[0].controls), 6)   # B622f: newest 5 days + a "+15 पुराने" tile
        self.assertIn("5 दिन", " ".join(texts(block)))
        v["mh_full"].add("TCS")   # the tile asks for every day
        rows.clear();walk(v["move_hist_block"]("TCS"))
        self.assertEqual(len(rows[0].controls), 20)   # no day is lost

    def test_news_off_by_default(self):
        _, v = start()
        self.assertEqual(v["fetch_news"]("HDFCBANK")["source"], "off")

    def test_phone_scan_guards_and_doctor_flag(self):
        self.assertIn('prefs.get("phone_scan") is not True', MAIN)
        self.assertIn('"phone_scan_off":', MAIN)
        import v3_doctor_summary as d
        src = Path(d.__file__).read_text(encoding="utf-8")
        self.assertIn('ctx or {}).get("phone_scan_off")', src)
        self.assertIn("1048576", (R / "src" / "clone_v2_gateway.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

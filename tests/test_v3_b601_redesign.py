"""B601 (owner 16 Dec): new dense layout - one report button on Home, four tabs, one palette, four text sizes,
folds/scroll/selection remembered, no धड़कन switch (blinking always on). Display only: no vote or trade rule changes."""
import pathlib
import time
import unittest

import flet as ft
from test_audit import start

SRC = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")


def texts(controls):
    out = []
    def walk(c):
        if isinstance(c, ft.Text):
            out.append(str(c.value))
        elif isinstance(getattr(c, "text", None), str):
            out.append(c.text)
        for child in c._get_children():
            walk(child)
    for c in controls:
        walk(c)
    return out


class B601Tests(unittest.TestCase):
    def test_palette_and_text_scale(self):
        _, v = start({"scanner_live": False})
        g = v["txt"].__globals__
        self.assertEqual((g["BG"], g["PANEL"], g["GREEN"], g["GOLD"], g["RED"]), ("#0B1118", "#151D26", "#2ED47A", "#F5A04A", "#FF5C6C"))
        sizes = {s: v["txt"]("x", s).size for s in (9, 10, 11, 12, 13, 14, 15, 17, 18, 20, 22)}
        self.assertEqual(set(sizes.values()), {12, 14, 15, 19})   # B629: one more step up (B622 was 11/13/14/18)
        self.assertEqual(v["note"]("x").size, 12)   # B629
        self.assertEqual(v["heading"]("x").size, 15)   # B629

    def test_no_pulse_switch_no_quote_line_no_big_headings(self):
        _, v = start({"scanner_live": False})
        self.assertNotIn("वॉच-लिस्ट में धड़कन", SRC)
        self.assertNotIn("def pulse_panel", SRC)
        self.assertIn("if current[0]!=4 or not pulse_bars or time.monotonic()<selection_until[0]:continue", SRC)
        for i in (0, 1, 4, 2):
            v["select"](i)
            shown = " | ".join(texts(v["body"].controls))
            self.assertNotIn("LIVE quote not verified", shown)
            self.assertNotIn("HIST candles available separately", shown)
        v["select"](4)
        shown = " | ".join(texts(v["body"].controls))
        self.assertIn("सूची 1", shown)
        self.assertNotIn("List 1", shown)
        self.assertNotIn("Add symbol / Feed details", shown)

    def test_options_auto_has_auto_card_but_no_market_board(self):
        _, v = start({"scanner_live": False, "opt_mode": "auto"})
        src_auto = SRC.split("        if mode_now==\"auto\":", 1)[1].split("return content", 1)[0]
        self.assertIn("auto_bot_card()", src_auto)
        self.assertNotIn("market_board_card()", src_auto)
        settings_src = SRC.split("    def settings():", 1)[1].split("        return content", 1)[0]
        self.assertNotIn("auto_bot_card()", settings_src)

    def test_fold_memory_survives_rebuild(self):
        _, v = start({"scanner_live": False})
        fold = v["remembered_fold"]("t_key", "शीर्षक", [ft.Text("a")])
        tile = fold.content
        self.assertFalse(tile.initially_expanded)
        tile.on_change(type("E", (), {"data": "true", "control": tile})())
        self.assertTrue(v["prefs"]["fold_open"]["t_key"])
        self.assertTrue(v["remembered_fold"]("t_key", "शीर्षक", [ft.Text("a")]).content.initially_expanded)
        # any other fold in a page tree remembers too
        plain = ft.ExpansionTile(title=ft.Text("कोई हिस्सा 12"), controls=[ft.Text("b")])
        v["polish_tree"](ft.Column([plain]), "p9")
        plain.on_change(type("E", (), {"data": "true", "control": plain})())
        again = ft.ExpansionTile(title=ft.Text("कोई हिस्सा 13"), controls=[ft.Text("b")])
        v["polish_tree"](ft.Column([again]), "p9")
        self.assertTrue(again.initially_expanded)

    def test_selection_and_scroll_hold_repaint(self):
        page, v = start({"scanner_live": False})
        v["selection_changed"](type("E", (), {"data": "कुछ चुना"})())
        self.assertTrue(v["screen_hold"]())
        before = len(page.tasks)
        v["desk_hosts_refresh"]()
        self.assertTrue(v["desk_refresh_deferred"][0])
        v["selection_changed"](type("E", (), {"data": ""})())
        v["last_scroll_monotonic"][0] = time.monotonic()
        self.assertTrue(v["screen_hold"]())
        v["last_scroll_monotonic"][0] = time.monotonic() - 5
        self.assertFalse(v["screen_hold"]())
        self.assertGreaterEqual(len(page.tasks), before)

    def test_share_tap_does_not_start_phone_scan_off_scanner(self):
        self.assertIn('if current[0]==3:trigger_scan(type("ScanPick",(),{"control":scan_symbol})())', SRC)

    def test_dense_fields_and_green_main_buttons(self):
        _, v = start({"scanner_live": False})
        field = ft.TextField(label="x")
        btn = ft.ElevatedButton("y", bgcolor=v["txt"].__globals__["GOLD"])
        v["polish_tree"](ft.Column([field, btn]))
        self.assertTrue(field.dense)
        self.assertEqual(btn.bgcolor, v["txt"].__globals__["GREEN"])

    def test_report_copy_time_shows_on_home(self):
        _, v = start({"scanner_live": False})
        v["prefs"]["report_copied_at"] = "14:05"
        shown = " | ".join(texts([v["report_button_row"]()]))
        self.assertIn("पूरी रिपोर्ट कॉपी करें", shown)
        self.assertIn("आख़िरी कॉपी 14:05", shown)


if __name__ == "__main__":
    unittest.main()


def test_b602_doctor_web_research_failure_is_quiet():
    import pathlib
    s = pathlib.Path(__file__).resolve().parents[1].joinpath("src", "main.py").read_text(encoding="utf-8")
    body = s[s.index("    async def doctor_research_errors():"):s.index("    def srv_table_summary():")]
    assert 'log_error("doctor_research"' not in body
    assert "doctor_research_off[0]=True" in body and 'sig.startswith("doctor_research")' in body

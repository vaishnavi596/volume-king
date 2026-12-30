"""B548: light Home, one Reports page (all parts folded, one copy-all button), Settings without the Doctor; prefs light_layout=False restores the old layout."""
import asyncio
import unittest
from unittest.mock import patch

import flet as ft
from test_audit import start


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


class B548Tests(unittest.TestCase):
    def test_nav_is_home_options_watchlist_settings(self):   # B601 (owner 16 Dec)
        _, v = start({"scanner_live": False})
        self.assertEqual(list(v["NAV_ORDER"]), [0, 1, 4, 2, 12, 7, 8, 11, 9, 10])   # B681
        visible = [v["NAV_ORDER"][k] for k, box in enumerate(v["navbar"].controls) if box.visible is not False]
        self.assertEqual(visible, [0, 1, 4, 2, 12, 7, 8, 11, 9, 10])   # B681

    def test_old_report_folds_live_in_settings(self):   # B601: the old Reports tab folds sit in one closed Settings fold
        _, v = start({"scanner_live": False})
        shown = " | ".join(texts(v["reports"]()))
        for part in ("हिसाब", "सौदे और ऑर्डर", "मार्केट जाँच", "ट्रैक तुलना", "सर्वर", "डॉक्टर"):
            self.assertIn(part, shown)
        self.assertNotIn("पूरी रिपोर्ट कॉपी करें", shown)
        settings = v["settings"]()
        tiles = []
        def walk(c):
            if isinstance(c, ft.ExpansionTile):
                tiles.append(c)
            for child in c._get_children():
                walk(child)
        for c in settings:
            walk(c)
        old = [t for t in tiles if "पुरानी लंबी रिपोर्टें" in str(getattr(t.title, "value", ""))]
        self.assertEqual(len(old), 0)   # B606 (owner 17 Dec "अभी हटाएँ"): the old reports fold is gone from Settings

    def test_home_has_the_report_button_and_settings_is_lean(self):
        _, v = start({"scanner_live": False})
        home = " | ".join(texts(v["dashboard"]()))
        self.assertIn("पूरी रिपोर्ट कॉपी करें", home)
        self.assertNotIn("आज का पेपर जोखिम", home)
        settings = " | ".join(texts(v["settings"]()))
        self.assertNotIn("ऑटो-बोट सेटिंग", settings)   # B601: only in Options ऑटो
        self.assertNotIn("Compact view", settings)
        self.assertNotIn("Market connection and app settings", settings)

    def test_copy_full_report_collects_all_parts(self):
        page, v = start({"scanner_live": False})
        copied = []
        page.set_clipboard = lambda t: copied.append(t)
        page.open = lambda *a, **k: None
        async def fake_fetch(name, kind=None):
            return {"text": "srv-" + str(kind)}
        import types
        cl = v["copy_full_report"]
        fn = types.FunctionType(cl.__code__, dict(cl.__globals__), cl.__name__, cl.__defaults__, cl.__closure__)
        # replace desk_fetch in the closure cell
        names = cl.__code__.co_freevars
        cell = cl.__closure__[names.index("desk_fetch")]
        old = cell.cell_contents
        cell.cell_contents = fake_fetch
        try:
            asyncio.run(fn())
        finally:
            cell.cell_contents = old
        self.assertTrue(copied)
        for part in ("== हिसाब ==", "srv-health", "srv-market", "srv-orders", "== डॉक्टर", "== शैडो जाँच =="):
            self.assertIn(part, copied[0])

    def test_fresh_install_shows_mobile_pin_on_top_of_settings(self):
        src = open(__import__("pathlib").Path(__file__).resolve().parents[1] / "src" / "main.py", encoding="utf-8").read()
        self.assertIn("_pin_top=bool(not clone_v2_gateway.connected)", src)
        self.assertIn("content.insert(0,section('सर्वर से जुड़ें • मोबाइल + पिन'", src)
        self.assertIn("([] if _pin_top else [connection_status])", src)   # one control is never mounted twice

    def test_old_saved_pages_and_light_layout_open_the_new_layout(self):   # B601: Reports/Scanner/Chart pages never reopen by themselves
        for last in (3, 5, 6):
            _, v = start({"scanner_live": False, "last_page": last, "light_layout": False})
            self.assertEqual(v["current"][0], 0)
            self.assertEqual(list(v["NAV_ORDER"]), [0, 1, 4, 2, 12, 7, 8, 11, 9, 10])   # B681


if __name__ == "__main__":
    unittest.main()

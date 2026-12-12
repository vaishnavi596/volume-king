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
    def test_nav_has_reports_in_place_of_options(self):
        _, v = start({"scanner_live": False})
        self.assertEqual(list(v["NAV_ORDER"])[:2], [0, 6])
        visible = [v["NAV_ORDER"][k] for k, box in enumerate(v["navbar"].controls) if box.visible is not False]
        self.assertEqual(visible, [0, 6, 4, 2])

    def test_reports_page_parts(self):
        _, v = start({"scanner_live": False})
        shown = " | ".join(texts(v["reports"]()))
        for part in ("पूरी रिपोर्ट कॉपी करें", "हिसाब", "सौदे और ऑर्डर", "मार्केट जाँच", "ट्रैक तुलना", "सर्वर", "डॉक्टर", "शैडो जाँच"):
            self.assertIn(part, shown)
        tiles = []
        def walk(c):
            if isinstance(c, ft.ExpansionTile):
                tiles.append(c)
            for child in c._get_children():
                walk(child)
        for c in v["reports"]():
            walk(c)
        self.assertTrue(tiles and not any(t.initially_expanded for t in tiles[:7]))
        v["select"](6)
        self.assertEqual(v["current"][0], 6)

    def test_light_home_and_settings(self):
        _, v = start({"scanner_live": False})
        home = " | ".join(texts(v["dashboard"]()))
        self.assertNotIn("9:20", home)
        self.assertNotIn("आज का पेपर जोखिम", home)
        settings = " | ".join(texts(v["settings"]()))
        self.assertNotIn("PLATINUM SMART DOCTOR", settings)
        self.assertIn("ऑटो-बोट सेटिंग", settings)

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
        self.assertIn("_pin_top=bool(prefs.get(\"light_layout\",True) and not clone_v2_gateway.connected)", src)
        self.assertIn("content.insert(1,section('सर्वर से जुड़ें • मोबाइल + पिन'", src)
        self.assertIn("([] if _pin_top else [connection_status])", src)   # one control is never mounted twice

    def test_kill_switch_keeps_old_layout(self):
        _, v = start({"scanner_live": False, "light_layout": False})
        self.assertEqual(list(v["NAV_ORDER"]), [0, 1, 3, 4, 2])
        self.assertIn("आज का पेपर जोखिम", " ".join(texts(v["dashboard"]())))


if __name__ == "__main__":
    unittest.main()

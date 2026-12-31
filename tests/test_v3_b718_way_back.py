"""B718 (owner 30 Dec 10:14 "यहाँ से वापस आने का बटन नहीं है"): the report page has a way back, and the phone's back button goes to Home before it closes the app."""
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import v3_page_nav as N   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
ORDER = (0, 1, 4, 2, 12, 7, 8, 11, 9, 10)


class View:
    def __init__(self, route=None):
        self.route = route


class Steps(unittest.TestCase):
    def test_a_linked_page_goes_home_both_ways(self):
        for i in (3, 5, 6):
            self.assertTrue(N.linked(ORDER, i))
            self.assertEqual([N.step(ORDER, i, d) for d in (-1, 1)], [0, 0])

    def test_the_swipe_order_is_as_before(self):
        self.assertEqual([N.step(ORDER, i, 1) for i in ORDER], [1, 4, 2, 12, 7, 8, 11, 9, 10, 0])
        self.assertEqual([N.step(ORDER, i, -1) for i in ORDER], [10, 0, 1, 4, 2, 12, 7, 8, 11, 9])
        self.assertFalse(any(N.linked(ORDER, i) for i in ORDER))


class Back(unittest.TestCase):
    def setUp(self):
        self.app = View()
        self.page = types.SimpleNamespace(views=[self.app])

    def sync(self, i):
        return N.back_sync(self.page, i, lambda: View(N.UNDER))

    def test_one_empty_view_under_every_page_but_home(self):
        self.assertFalse(self.sync(0))
        self.assertEqual(self.page.views, [self.app])          # Home alone: Android closes the app, as before
        self.assertTrue(self.sync(6))
        self.assertFalse(self.sync(4))                         # from page to page nothing changes
        self.assertEqual([v.route for v in self.page.views], [N.UNDER, None])
        self.assertIs(self.page.views[-1], self.app)           # the app itself stays on top, the very same view
        self.assertTrue(self.sync(0))
        self.assertEqual(self.page.views, [self.app])

    def test_a_page_without_views_is_left_alone(self):
        for p in (types.SimpleNamespace(), types.SimpleNamespace(views=None), types.SimpleNamespace(views=[])):
            self.assertFalse(N.back_sync(p, 6, View))


class Screen(unittest.TestCase):
    """The app itself, as the other page tests start it."""

    def start(self):
        try:
            from test_audit import start
            return start({"scanner_live": False})
        except (ImportError, AttributeError) as exc:
            self.skipTest("the app can't be started here: %s" % exc)

    def test_report_page_shows_home_and_the_way_back_works(self):
        page, v = self.start()
        arrows, home = (v["strip_left"], v["strip_right"], v["strip_dots"]), (v["strip_home"], v["strip_gap"])
        for i in ORDER:
            v["select"](i)
            self.assertEqual([c.visible for c in arrows + home], [True] * 3 + [False] * 2, i)
        v["select"](6)
        self.assertEqual([c.visible for c in arrows + home], [False] * 3 + [True, False])   # B731: the copy button stands where the empty space was
        v["strip_home"].on_click(None)
        self.assertEqual(v["current"][0], 0)
        for i in (6, 10, 1):                                   # the phone's own button
            v["select"](i)
            v["phone_back"]()
            self.assertEqual(v["current"][0], 0)
        v["phone_back"]()
        self.assertEqual(v["current"][0], 0)
        v["select"](6)
        v["nav_step"](-1)
        self.assertEqual(v["current"][0], 0)


class Wiring(unittest.TestCase):
    def test_wired(self):
        self.assertIn("page.on_view_pop=phone_back", MAIN)
        self.assertIn("navigate_to(v3_page_nav.step(NAV_ORDER,current[0],d))", MAIN)
        i, j = MAIN.index("page.on_view_pop=phone_back"), MAIN.index("    select(current[0])\n    if scan_live.value:")
        self.assertLess(i, j)                                  # before the first page is drawn

    def test_a_link_out_of_the_swipe_order_is_only_the_report_page(self):
        import re
        links = {int(x) for x in re.findall(r"navigate_to\((\d+)\)", MAIN)}
        self.assertEqual({x for x in links if x not in ORDER}, {6})


if __name__ == "__main__":
    unittest.main()

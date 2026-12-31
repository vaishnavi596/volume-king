"""B667: the 09:31 version on the phone's Home - every text of the two approved pictures, from the server's own block."""
import importlib.util
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import v3_morning_page as mpg   # noqa: E402


class C:
    """A control that only remembers what it was given."""

    def __init__(self, *a, **k):
        self.a, self.k = a, k

    def text(self):
        out = []

        def walk(x):
            if isinstance(x, C):
                for y in list(x.a) + list(x.k.values()):
                    walk(y)
            elif isinstance(x, (list, tuple)):
                for y in x:
                    walk(y)
            elif isinstance(x, str):
                out.append(x)
        walk(self)
        return " | ".join(out)


class Names:
    """ft.Icons: every picture is its own name"""
    def __getattr__(self, k):
        return k


class FT:
    Icons = Names()

    def __getattr__(self, k):
        return C if k[:1].isupper() and k not in ("FontWeight", "MainAxisAlignment", "CrossAxisAlignment") else NS()


class NS:
    def __getattr__(self, k):
        return lambda *a, **kw: None


def page():
    ui = {k: k for k in ("WHITE", "GOLD", "GREEN", "RED", "MUTED", "BORDER", "PANEL", "PANEL2", "BG", "CALL", "PUT", "NAME", "ORANGE", "LIVE")}
    ui.update(txt=lambda s, *a: C(str(s)), ctxt=lambda parts, *a: C("".join(str(x) for x, _c in parts)), sgn_col=lambda v: "x", fold=lambda key, title, controls, default_open=False: C(title, list(controls)))
    return mpg.Page(FT(), ui)


def whole(v, today, act):
    """B712: what was one long Home is now the Reports page's records and a short Home; both together, with Home's lines opened."""
    act = dict(act, opened=lambda k: True, flip=lambda k: None)
    p = page()
    return " | ".join(x.text() for x in (p.records(v, today, act), p.home(v, today, act), p.watch_line(v, act)))


def pick(n, s, **k):
    d = {"n": n, "s": s, "x": 3.8, "mv": 0.9, "st": "open", "in": 41.0, "px": 47.6, "stop": 30.75, "net": 1930, "low": -620, "money": 12300, "lot": 300, "pct": 15.7, "id": "a", "miss": None,
         "h": {"k": 1, "in": 19.5, "px": 23.4, "net": 710, "low": -290, "money": 32000}}
    d.update(k)
    return d


V = {"v": 1, "both": {"m": {"n": 1, "open": 1, "w": 0, "l": 0, "net": 1930, "tn": 4, "tw": 1, "tnet": -480}, "o": {"n": 12, "open": 1, "w": 5, "l": 6, "net": -1210, "tn": 40, "tw": 20, "tnet": -3000},
     "r": {"n": 11, "open": 0, "w": 7, "l": 4, "net": 640, "tn": 38, "tw": 19, "tnet": 900},
     "b": {"n": 3, "open": 0, "w": 1, "l": 2, "net": -310, "tn": 9, "tw": 4, "tnet": -77}, "w": {"n": 12, "open": 4, "w": 6, "l": 2, "net": 510, "tn": 40, "tw": 30, "tnet": 88},
     "x": {"n": 12, "open": 1, "w": 3, "l": 8, "net": -222, "tn": 12, "tw": 3, "tnet": -222, "from": "2026-12-28"},
     "p": {"n": 12, "open": 2, "w": 7, "l": 3, "net": 333, "tn": 12, "tw": 7, "tnet": 334, "from": "2026-12-28"}, "q": {"n": 12, "open": 3, "w": 4, "l": 5, "net": -444, "tn": 12, "tw": 4, "tnet": -445, "from": "2026-12-28"}}, "day": "2026-12-24", "st": "picked", "vol_x": 3.0, "idx": [["NIFTY", -0.2], ["BANKNIFTY", 0.1], ["SENSEX", None]],
     "picks": [pick("BSE", "CE"), pick("INFY", "PE", id=None, miss="ख़रीद-बिक्री का फ़र्क़ बड़ा", net=-850)],
     "sum": {"m": {"n": 4, "w": 1, "avg": -120, "cost": 90, "worst": -900}, "buy": {"n": 4, "w": 1, "avg": -120, "worst": -900}, "hedge": {"n": 4, "w": 2, "avg": 40, "worst": -300}},
     "check": {"n": 4, "of": 60, "paused": False}, "card": [3, 2.6, 1.8],
     "ready": {"for": "2026-12-24", "data": "2026-12-23", "n": [36, 35, 31], "top": [{"n": "BSE", "rng": 3.1, "m15": 0.21, "cost": 20200, "spr": 0.5}], "ok": ["TCS"], "out": [["ADANIENT", "लॉट महँगा"]], "skip": ["TCS"]}}


class Phone(unittest.TestCase):
    def home(self, **k):
        self.asked = []
        act = {"go_watch": None, "ask_skip": lambda *a: self.asked.append(a), "ask_close": lambda *a: self.asked.append(a)}
        return whole(dict(V, **k), "2026-12-24", act)

    def test_home_after_0931(self):
        t = self.home()
        for s in ("NIFTY ▼0.2%", "BANKNIFTY ▲0.1%", "आज के चुने नाम: 1", "+₹1,930 (+16%)", "₹41.0 → ₹47.6", "स्टॉप -25%", "टारगेट नहीं, 15:14 पर बंद", "सुबह वॉल्यूम 3.8 गुना",
                  "सिर्फ़ रिकॉर्ड: ख़रीद-बिक्री का फ़र्क़ बड़ा", "बाकी 34 शेयर: वॉल्यूम 3 गुना से कम, सौदा नहीं", "पेपर जाँच का हाल", "4 / 60", "वॉचलिस्ट ›"):
            self.assertIn(s, t)

    def test_both_bots_side_by_side(self):
        t = self.home()
        for s in ("दोनों बोट, अलग-अलग", "पुराना बोट", "-₹1,210", "-₹3,000", "5/6", "उल्टा होता तो", "7/4", "+₹640", "+₹900", "सुबह 09:31", "-₹480", "स्टॉप 5% टारगेट 5%", "नियम ने रोके", "1/2", "-₹310", "-₹77", "स्टॉप 15 / टारगेट 5", "6/2", "+₹510", "+₹88", "-₹75", "5 मिनट पर निकलना", "3/8", "-₹222", "स्टॉप 7%, टारगेट नहीं", "स्टॉप 10 / टारगेट 5", "7/3", "+₹333", "+₹334", "स्टॉप 10 / टारगेट 7", "4/5", "-₹444", "-₹445", "कुल की गिनती 28/12 से: 10/5, 10/7, 5 मिनट"):
            self.assertIn(s, t)
        t = self.home(both={"m": {"n": 0, "net": 0}, "o": None, "r": None})
        self.assertIn("0/0", t)

    def test_second_try_has_its_own_place(self):
        t = self.home(picks=V["picks"] + [pick("BSE", "PE", id=None, two=1, miss="स्टॉप के बाद दूसरा, सिर्फ़ रिकॉर्ड")], sum=dict(V["sum"], two={"n": 2, "w": 1, "avg": 150}))
        for s in ("आज के चुने नाम: 1", "बाकी 34 शेयर", "स्टॉप के बाद दूसरा सौदा: 1, सिर्फ़ रिकॉर्ड", "स्टॉप के बाद दूसरा (सिर्फ़ रिकॉर्ड)", "+₹150"):
            self.assertIn(s, t)

    def test_hedge_card_like_the_picture(self):
        t = self.home()
        for s in ("हेज का रिकॉर्ड   ख़रीद +₹1,930   हेज +₹710", "सिर्फ़ रिकॉर्ड, सौदा नहीं", "₹19.5 → 23.4", "नेट, खर्च काटकर", "दिन का सबसे बड़ा घाटा", "-₹290", "लगने वाला पैसा, करीब", "₹32,000", "अब तक का मुक़ाबला", "सबसे बुरा दिन", "50%"):
            self.assertIn(s, t)

    def test_ready_list(self):
        t = self.home()
        for s in ("36", "35", "31", "0-5", "1. BSE", "3.1%", "0.21%", "₹20,200", "TCS ✕", "लॉट महँगा: ADANIENT", "कोई नाम हटाना हो तो उस पर दबाएँ", "सच्चा रिपोर्ट-कार्ड (3 दिन)"):
            self.assertIn(s, t)

    def test_quiet_states(self):
        self.assertIn("आज सौदा नहीं", self.home(st="none", picks=[]))
        self.assertIn("0 से 5 नाम", self.home(st="wait", picks=[]))
        self.assertIn("तैयार सूची नहीं बनी थी", self.home(st="noready", picks=[], ready=None))
        self.assertNotIn("दोनों बोट", self.home(both={}))
        self.assertIn("भाव नहीं मिला", self.home(picks=[pick("BSE", "CE", h={"no": "noquote"})]))
        self.assertIn("शुरू" if False else "भाव का इंतज़ार", self.home(picks=[pick("BSE", "CE", net=None, pct=None, px=None, h=None)]))

    def test_old_server_changes_nothing(self):
        self.assertIsNone(mpg.data({"board": {}}))
        self.assertFalse(mpg.on(None))
        self.assertTrue(mpg.on({"morning": V}))

    def test_wiring(self):
        src = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn('desk_host("morning",morning_home)', src)
        self.assertIn("watch_index_board(),", src)
        gw = open(os.path.join(ROOT, "src", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"morning/skip"', gw)


@unittest.skipUnless(importlib.util.find_spec("flet"), "flet is not installed here")
class RealFlet(unittest.TestCase):
    def test_every_state_builds_with_the_real_controls(self):
        import flet as ft
        ui = {k: "#112233" for k in ("WHITE", "GOLD", "GREEN", "RED", "MUTED", "BORDER", "PANEL", "PANEL2", "BG", "CALL", "PUT", "NAME", "ORANGE", "LIVE")}
        ui.update(txt=lambda s, size=12, color=None, bold=False: ft.Text(str(s), size=size, color=color), ctxt=lambda parts, *a: ft.Text(spans=[ft.TextSpan(str(x)) for x, _c in parts]),
                  sgn_col=lambda v: "#112233", fold=lambda key, title, controls, default_open=False: ft.ExpansionTile(title=ft.Text(title), controls=list(controls)))
        act = {"go_watch": lambda e: None, "ask_skip": lambda *a: None, "ask_close": lambda *a: None}
        for k in ({}, {"st": "wait", "picks": []}, {"both": {"m": {"n": 0}, "o": None, "r": None}}, {"ready": None}, {"picks": [pick("BSE", "CE", net=None, pct=None, px=None, h=None)]}):
            def walk(c):
                c.before_update() if hasattr(c, "before_update") else None
                for x in c._get_children() or []:
                    walk(x)
            p, v = mpg.Page(ft, ui), dict(V, **k)
            walk(p.records(v, "2026-12-24", act))
            walk(p.watch_line(v, act))
            walk(p.home(v, "2026-12-24", dict(act, opened=lambda k: True, n5={"five": True, "names": ["NIFTY", "BAJAJ-AUTO"], "res": {"NIFTY": [2, 1, 90.0]}, "next": {"for": "2026-12-28", "names": ["TCS"]}})))


if __name__ == "__main__":
    unittest.main()

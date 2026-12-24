"""B672: the "शेयर रखो" card built by the real page with real flet controls (its errors would otherwise only show as one line on Home)."""
import sys
import unittest
from pathlib import Path

from test_audit import start
from test_v3_b547_watch_bot_boxes import texts

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def snap(**k):
    rows = [{"s": "S%02d" % i, "q": 5, "b": 1000.0, "p": 1000.0 + 10 * i, "d": "2026-12-24", "r": i + 1, "g": round(9.5 - i, 1), "old": 0} for i in range(20)]
    d = {"ok": True, "at": 1798455300, "start": "2026-12-24", "cap": 100000.0, "v": 101412.0, "cash": 51.0, "pct": 1.41, "nifty": 0.6, "guard": 1.41, "guard_on": True, "rows": rows, "closed": [],
         "funnel": [2681, 2481, 1000, 860, 500, 20], "last_scan": "2026-12-23", "next": "2027-03", "look": "2026-12-23", "leave": [], "wait": [], "out": [], "on": None, "scan": None, "err": None}
    return dict(d, **k)


class HomeCard(unittest.TestCase):
    def test_shut_open_and_waiting(self):
        _, v = start({"source": "Dhan"})
        cache, build = v["desk_cache"], v["momentum_card"]
        cache["momentum"] = snap()
        shut = texts(build())
        for x in ("लगाए", "₹1,01,412", "+₹1,412", "+₹600", "सबसे ऊपर", "S00", "S19", "पूरे 20 शेयर देखें ▾"):
            self.assertIn(x, shut)
        self.assertNotIn("S08", " ".join(shut))   # only six of the 20 while shut
        build().content.controls[0].on_click(None)
        opened = texts(build())
        self.assertIn("बंद करें ▴", opened)
        self.assertEqual(sum(1 for x in opened if ". S" in x), 20)
        build().content.controls[0].on_click(None)
        self.assertNotIn("बंद करें ▴", texts(build()))
        cache["momentum"] = snap(start=None, rows=[], v=100000.0, wait=["A", "B"], on="2099-01-02")
        self.assertIn("ऐप 2 जनवरी के बंद भाव पर पेपर में ख़ुद ख़रीदेगी", " ".join(texts(build())))
        for s in (None, {"reason": "NOT_INSTALLED"}):
            cache["momentum"] = s
            self.assertIn("शेयर रखो • पेपर", texts(build()))


if __name__ == "__main__":
    unittest.main()

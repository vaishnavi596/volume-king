"""B740 (owner 2 Jan 2027): two lines that said something untrue. Home's "सब में पैसा पूरा" looked at the Demo accounts only; the report's VIX line wrote "None%"."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("src", "backend", "tests"):
    sys.path.insert(0, str(ROOT / d))
import server_report as sr   # noqa: E402
import liq_card as lc   # noqa: E402
import rules_book as rb   # noqa: E402
from test_v3_b732_liq_fund import NOW, card, full, inp, row   # noqa: E402

GOLD = dict(b="old", c="GOLD", lv=1, have=51.0, need=68.0, short=17.0, left=5.1)



class Fund(unittest.TestCase):
    def view(self, l, s, funds=()):
        return rb.collect(inp(l, s, funds), NOW)

    def test_the_line_of_2_jan(self):
        v = self.view(full(s="L"), full(), [row(**GOLD), row(b="old", c="BTC", lv=1, have=66.0, need=89.0, short=23.0, left=3.2), row(b="new", c="GOLD", lv=0, short=0)])
        t = card(v)
        self.assertNotIn("सब में पैसा पूरा", t)
        self.assertIn("क्रिप्टो खाते: Demo में पूरा, पेपर के 2 में कम", t)
        self.assertIn("सोना LONG पुराना $17 (है $51, चाहिए $68)", t)
        self.assertIn("BTC LONG पुराना $23 (है $66, चाहिए $89)", t)
        self.assertNotIn("डालें", t)
        self.assertNotIn("पेपर में कम:", card(v, True), "the opened part has its own row for each")

    def test_every_account_that_is_short_is_counted(self):
        for l, s, funds, want in ((full(s="L"), full(), [], "सब में पैसा पूरा"), (row(), full(), [], "1 में पैसा कम"), (row(), full(), [row(**GOLD)], "Demo के 1 और पेपर के 1 में पैसा कम"),
                                  (full(s="L"), full(), [row(**dict(GOLD, b="new"))], "Demo में पूरा, पेपर के 1 में कम")):
            self.assertIn("क्रिप्टो खाते: " + want, card(self.view(l, s, funds)))
        self.assertEqual(lc.title([], [], [1]), "पेपर के 1 में पैसा कम")
        self.assertEqual(lc.title([], [], []), "सिर्फ़ पेपर")

    def test_home_is_drawn_anew_when_a_paper_side_falls_short(self):
        ok, low = (self.view(full(s="L"), full(), [row(**dict(GOLD, **k))]) for k in ({"lv": 0, "short": 0}, {}))
        self.assertNotEqual(lc.sig(ok, False, None), lc.sig(low, False, None))


class Vix(unittest.TestCase):
    def line(self, **k):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "vix-latest.json").write_text(json.dumps(dict({"ltp": 13.4, "at": NOW - 5}, **k)), encoding="utf-8")
            got = sr.build(Path(tmp), NOW, False)
            got = got if isinstance(got, str) else "\n".join(str(x) for x in (got.get("lines") or got.get("text", "").split("\n")))
            return next(x for x in got.split("\n") if x.startswith("India VIX"))

    def test_no_none_in_the_line(self):
        self.assertIn("13.4 (बदलाव -%)", self.line(chg=None))
        self.assertIn("(बदलाव -%)", self.line())
        self.assertIn("(बदलाव 0.0%)", self.line(chg=0.0))
        self.assertIn("(बदलाव -1.2%)", self.line(chg=-1.2))


if __name__ == "__main__":
    unittest.main()

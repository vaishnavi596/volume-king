"""B726: Home's one button stops every NEW paper trade; open trades, records, Demo, the shares held and trades by hand are not touched. It starts off: nothing changes until the owner presses."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import brief_report as br   # noqa: E402
import crypto_engine as ce   # noqa: E402
import hold_all   # noqa: E402
import one_way_day as ow   # noqa: E402
import rules_book as rb   # noqa: E402
import rules_home as rh   # noqa: E402
import test_v3_b667_phone_page as P   # noqa: E402
import test_v3_b710_badge_and_hold as H   # noqa: E402
import test_v3_b721_one_way_day as OW   # noqa: E402
import test_v3_b723_strict as S   # noqa: E402
import v3_server_desk as desk   # noqa: E402
from test_v3_b724_rules_book import NOW, crypto, order   # noqa: E402

GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")


class TheFile(unittest.TestCase):
    def test_off_until_pressed_and_kept_over_a_restart(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1000.0]
            h = hold_all.HoldAll(d, lambda: t[0], every=0)
            self.assertEqual(h.view(), {"on": False, "at": None})
            self.assertFalse(os.listdir(d), "nothing is written before the first press")
            self.assertEqual(h.set(True), {"on": True, "at": 1000})
            t[0] = 1060.0
            self.assertEqual(h.set(True)["at"], 1000, "a second press keeps the first time")
            again = hold_all.HoldAll(d, lambda: t[0], every=0)
            self.assertTrue(again.on())
            self.assertFalse(again.set(False)["on"])
            self.assertFalse(h.on(), "another process sees it")
            self.assertEqual(json.loads(Path(d, hold_all.FILE).read_text())["log"], [[1000, 1], [1060, 0]])
            for bad in (None, 1, "on"):
                self.assertRaises(ValueError, h.set, bad)

    def test_a_broken_file_leaves_the_last_word(self):
        with tempfile.TemporaryDirectory() as d:
            h = hold_all.HoldAll(d, every=0)
            h.set(True)
            self.assertTrue(h.on())
            Path(d, hold_all.FILE).write_text("{")
            self.assertTrue(h.on())
            self.assertFalse(hold_all.HoldAll(d, every=0).on())


class MainBot(H.Hold):
    """Everything B710's own stop does must stay as it was with the new word wired in and off."""

    def setUp(self):
        super().setUp()
        self.all = {"on": False, "at": None}

    def start(self):
        super().start()
        self.bot.deps["hold_all"] = lambda: self.all

    def test_the_one_button(self):
        p = self.open("NIFTY")
        self.all = {"on": True, "at": int(self.t[0])}
        self.assertEqual(self.tries(), 0)
        self.assertIn("आपने सब नए सौदे रोके", self.bot.state["status"]["BANKNIFTY"]["why"])
        self.assertEqual([w["name"] for w in self.bot.state["twins"] if w["kind"] == "HD"], ["BANKNIFTY"], "what it would have taken is still written down")
        self.end(p, True)
        self.assertEqual(p["reason"], "TARGET")
        self.assertRaises(ValueError, self.bot.set_hold, False)
        got = desk.bot_day_lines(self.bot.hold_view())
        self.assertIn("सब नियमों के साथ रुका", got[0])
        self.assertIsNone(got[2], "the day's own button cannot free what the one button stopped")
        self.all = {"on": False, "at": None}
        self.assertEqual(self.tries("SENSEX"), 1)

    def test_it_does_not_end_with_the_day(self):
        self.all = {"on": True, "at": int(self.t[0])}
        self.t[0] = H.T.ts(10, 0, H.WED)
        self.assertEqual(self.tries(), 0)

    def test_waiting_orders_are_dropped(self):
        gone = []
        self.bot.deps["cancel_pending"] = lambda i, why: gone.append(i) or True
        self.bot.state["taken"] = [{"id": "w", "name": "NIFTY", "wait": True, "filled": False}]
        self.bot.drop_waiting()
        self.assertEqual(gone, ["w"])


class Morning(S.Strict):
    def test_no_paper_money_but_the_record_goes_on(self):
        self.move("N03", 5.0, px=100.0)
        self.m.strict.deps["held"] = lambda: True
        self.go()
        self.assertEqual(self.m.bought(), [])
        t = next(t for t in self.m.strict.s["day"]["trades"] if t["n"] == "N03")
        self.assertEqual((t["st"], t["miss"]), ("open", "held"))
        self.close()
        t = next(t for t in self.m.strict.s["day"]["trades"] if t["n"] == "N03")
        self.assertEqual(t["st"], "out")
        self.assertTrue(isinstance(t.get("net"), (int, float)))
        self.assertEqual(self.m.strict.totals()["m"]["n"], 0, "a record is never counted as the rule's trade")


class OneWay(unittest.TestCase):
    def test_no_trade_and_the_reason_is_said(self):
        with tempfile.TemporaryDirectory() as d:
            w = OW.World(d, OW.fall(), {"x": 100.0})
            w.bot.deps["held"] = lambda: True
            w.run(10, 17, 1)
            t = w.bot.s["day"]["t"]
            self.assertEqual((t["st"], t["miss"]), ("miss", "held"))
            self.assertIn("held", ow.MISS)


class Crypto(unittest.TestCase):
    def run_once(self, on):
        with tempfile.TemporaryDirectory() as d:
            base = os.path.join(d, "crypto")
            os.makedirs(base)
            if on is not None:
                hold_all.HoldAll(d).set(on)
            e = ce.Engine(base=base, now=lambda: NOW, fetch=lambda *a, **k: {})
            for s in ("L", "S"):
                e.settings["policy"]["ETH"][s]["on"] = True
            e.fsig["BTC"] = ("UP", 4, 0)
            for c in ("BTC", "ETH"):
                e.work(c, 100.0, NOW)
            return e, {k for k, sd in e.sides.items() if sd["qty"]}

    def test_hedge_and_auto_do_not_open_the_records_do(self):
        e, free = self.run_once(None)
        self.assertFalse(e.hold_all)
        self.assertEqual(self.run_once(False)[1], free)
        e, held = self.run_once(True)
        self.assertTrue(e.hold_all)
        gone = free - held
        mt = e.settings["main_track"]
        self.assertTrue({"%s|BTC|L" % mt, "%s|BTC|S" % mt, "%s|ETH|L" % ce.POLICY_TRACK, "%s|ETH|S" % ce.POLICY_TRACK} <= gone, gone)
        self.assertEqual({k.split("|")[0] for k in gone} - {mt, ce.POLICY_TRACK, ce.FILTER_TRACK}, set(), "a record line stopped too")
        self.assertTrue(held, "record lines go on")

    def test_an_open_trade_still_ends(self):
        with tempfile.TemporaryDirectory() as d:
            e = ce.Engine(base=os.path.join(d, "crypto"), now=lambda: NOW, fetch=lambda *a, **k: {})
            e.work("BTC", 100.0, NOW)
            k = "%s|BTC|L" % e.settings["main_track"]
            self.assertTrue(e.sides[k]["qty"])
            e.hold_all = True
            e.work("BTC", 130.0, NOW + 60)
            e.work("BTC", 125.0, NOW + 120)
            e.work("BTC", 125.0, NOW + 7200)
            self.assertFalse(e.sides[k]["qty"], "closed at its target and not opened again")


class HomeAndReport(unittest.TestCase):
    def cards(self, stop):
        inp = {"crypto": crypto(), "main": {"on": True, "ids": ["a"], "orders": [order("a")]}}
        if stop is not None:
            inp["stop"] = stop
        return {"rules": rb.collect(inp, NOW)}

    def ui(self):
        return rh.Rules(P.page(), {"opened": lambda k: False, "flip": None, "go": None, "halt": lambda on: None})

    def test_words(self):
        v = rh.data(self.cards({"on": False, "at": None}))
        t = self.ui().total(v).text()
        self.assertIn("सब नए सौदे रोकें", t)
        self.assertFalse([r for r in v["rows"] if r.get("halt")])
        v = rh.data(self.cards({"on": True, "at": NOW}))
        t = self.ui().total(v).text()
        self.assertIn("सब नए सौदे रुके हैं, 30 दिसं", t)
        self.assertIn("फिर चालू करें", t)
        halted = {r["k"] for r in v["rows"] if r.get("halt")}
        self.assertFalse(halted & {"hold", "weekend", "d_sol", "d_eth", "d_btc", "d_gold"})
        self.assertIn("main", halted)
        self.assertIn("रुका", self.ui().group(v, "CR", "क").text())
        self.assertNotEqual(rh.sig(v, "r_total", lambda k: False), rh.sig(rh.data(self.cards({"on": False, "at": None})), "r_total", lambda k: False))

    def test_a_server_without_the_button_shows_none(self):
        self.assertNotIn("रोकें", self.ui().total(rh.data(self.cards(None))).text())

    def test_report_says_it(self):
        for on in (True, False):
            r = self.cards({"on": on, "at": NOW})["rules"]
            self.assertEqual("HALT|" in br.text(NOW, False, "", r, []), on)

    def test_every_opener_is_wired(self):
        self.assertIn('"hold_all": hold_all.view', GW)
        self.assertIn('"duel": auto.duel, "held": hold_all.on}', GW)
        self.assertIn('oneway.OneWayBot(m9_base(), {"held": hold_all.on,', GW)
        route = GW[GW.index('@app.post("/clone-v2/rules/hold")'):GW.index("_rules_svc = {")]
        self.assertIn("authorized(x_botking_key)", route)
        self.assertIn("drop_waiting()", route)
        inst = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        self.assertGreaterEqual(inst.count("hold_all.py"), 5)


if __name__ == "__main__":
    unittest.main()

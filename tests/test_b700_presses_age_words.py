"""B700 (owner 25 Dec "6 सुधार बनाओ"), fixes 6, 7 and 8: a quick second press never replaces the first and each one gets its answer; a service that
stands still is said so on the page and in the server's health checks (nothing restarts by itself); the filter page says where the choice applies."""
import json
import os
import sys
import tempfile
import time
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("backend", "src", "tests"):
    sys.path.append(os.path.join(ROOT, d))
import crypto_engine as ce  # noqa: E402
import delta_demo as dd  # noqa: E402
import delta_rules as dr  # noqa: E402
import server_report as sr  # noqa: E402
import v3_doctor_summary as ds  # noqa: E402
from test_b677_delta_demo import Clock  # noqa: E402
from test_b693_demo_rules import Fake, crypto_state  # noqa: E402


def src(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class Presses(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name

    def test_queue_keeps_every_press_in_order(self):
        acts = ["eth_on", "btc_on", "gold_on", "btc_off", "close_gold"]
        for a in acts:
            ce.push_cmd(self.d, dr.clean_cmd({"action": a}))
        self.assertTrue(os.path.exists(os.path.join(self.d, "cmd.json")))   # a service from before B700 still finds the first one
        self.assertEqual([c["action"] for c in ce.pop_cmds(self.d)], acts)
        self.assertEqual(ce.pop_cmds(self.d), [])
        self.assertEqual(os.listdir(self.d), [])

    def test_a_broken_file_does_not_stop_the_others(self):
        with open(os.path.join(self.d, "cmd.json"), "w") as f:
            f.write("{")
        ce.push_cmd(self.d, {"action": "btc_on"})
        self.assertEqual([c["action"] for c in ce.pop_cmds(self.d)], ["btc_on"])

    def test_rules_two_quick_presses_both_done_and_answered(self):
        clock = Clock()
        r = dr.Rules(os.path.join(self.d, "rules"), {}, now=clock, price_file=crypto_state(self.d, at=clock.t), h4_file=os.path.join(self.d, "h4.json"))
        for a in ("btc_on", "gold_on", "eth_on"):
            ce.push_cmd(r.dir, dr.clean_cmd({"action": a}))
        r.tick()
        self.assertEqual(r.settings["on"], {"btc": True, "gold": True})
        self.assertTrue(r.eth.demo_on)
        self.assertEqual([(x["a"], x["ok"]) for x in r.state()["pressed"]], [("btc_on", True), ("gold_on", True), ("eth_on", True)])

    def test_rules_close_that_did_not_go_through_says_so(self):
        clock = Clock()
        r = dr.Rules(os.path.join(self.d, "rules"), {}, now=clock, price_file=crypto_state(self.d, at=clock.t), h4_file=os.path.join(self.d, "h4.json"))
        g = Fake(px=3600.0, cv="0.001")
        r.c = {"btc": Fake(px=50000.0, cv="0.001"), "gold": g}
        dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": False, "gold": True}})
        r.tick()
        self.assertIsNotNone(r.m["gold"]["pos"])

        def boom(*a, **k):
            raise dd.DeltaError("HTTP_503 upstream")
        real, g.place = g.place, boom
        ce.push_cmd(r.dir, {"action": "close_gold"})
        ce.push_cmd(r.dir, {"action": "gold_off"})
        clock.t += 5
        r.tick()
        a = r.state()["pressed"]
        self.assertEqual([(x["a"], x["ok"]) for x in a], [("close_gold", False), ("gold_off", True)])
        self.assertIn("फिर कोशिश", a[0]["why"])
        g.place = real
        clock.t += 5
        r.tick()
        self.assertEqual(g.size, 0)

    def test_demo_and_crypto_engine_take_all(self):
        d = dd.Demo(os.path.join(self.d, "demo") if not os.makedirs(os.path.join(self.d, "demo")) else "", {"L": None, "S": None}, now=Clock())
        for a in ("demo_on", "mode_auto"):
            ce.push_cmd(d.dir, dd.clean_cmd({"action": a}))
        d.take_cmd()
        self.assertTrue(d.demo_on)
        self.assertEqual(d.close_mode, "auto")
        self.assertEqual([x["a"] for x in d.pressed], ["demo_on", "mode_auto"])
        os.makedirs(os.path.join(self.d, "crypto"))
        e = ce.Engine(base=os.path.join(self.d, "crypto"), now=Clock(), fetch=lambda *a: {})
        for a in ("stop", "start", "reset"):
            ce.push_cmd(e.dir, ce.clean_cmd({"action": a}))
        e.apply_cmd()
        self.assertEqual([x["a"] for x in e.pressed], ["stop", "start", "reset"])
        self.assertTrue(e.settings["running"])

    def test_old_command_file_already_done_is_not_run_again(self):
        ce._write(os.path.join(self.d, "engine.json"), {"ver": 3, "last_cmd": "77"})
        e = ce.Engine(base=self.d, now=Clock(), fetch=lambda *a: {})
        ce._write(os.path.join(self.d, "cmd.json"), {"action": "stop", "id": "77"})   # left behind by the engine from before B700
        run = e.settings["running"]
        e.apply_cmd()
        self.assertEqual(e.settings["running"], run)
        self.assertEqual(e.pressed, [])

    def test_gateway_uses_the_queue(self):
        gw = src("backend", "clone_v2_gateway.py")
        self.assertEqual(gw.count("push_cmd("), 3)
        self.assertNotIn('"cmd.json")', gw)


class Age(unittest.TestCase):
    def page(self, rs):
        import delta_rules_page as pg
        seen = []
        p = types.SimpleNamespace(c={k: k for k in ("WHITE", "MUTED", "GREEN", "RED", "GOLD")}, ft=types.SimpleNamespace(
            Row=lambda *a, **k: None, Container=lambda *a, **k: None, MainAxisAlignment=types.SimpleNamespace(SPACE_BETWEEN=1)),
            t=lambda txt, *a: seen.append((txt, a[1] if len(a) > 1 else None)), btn=lambda *a, **k: None, box=lambda x: None, fold=lambda *a: None)
        pg.rows(p, dict({"ok": True}, **rs), {})
        return seen

    def test_page_tells_a_standing_service(self):
        self.assertFalse([1 for x, _c in self.page({"age": 6}) if "रुकी है" in x])
        old = [(x, c) for x, c in self.page({"age": 7300}) if "रुकी है" in x]
        self.assertEqual(len(old), 1)
        self.assertIn("2 घंटे", old[0][0])
        self.assertEqual(old[0][1], "RED")
        self.assertIn("rp.old_word(age)", src("src", "delta_demo_page.py"))

    def test_page_answers_presses(self):
        rows = self.page({"age": 3, "at": 1000, "pressed": [{"a": "btc_on", "t": 990, "ok": True}, {"a": "close_gold", "t": 995, "ok": False, "why": "Delta: x"},
                                                            {"a": "gold_on", "t": 100, "ok": True}]})
        got = [x for x, _c in rows if 'बटन "' in x]
        self.assertEqual(len(got), 2)   # the one from 15 minutes ago is no longer shown
        self.assertIn("BTC चालू", got[0])
        self.assertIn("Delta: x", got[1])

    def test_health_checks(self):
        with tempfile.TemporaryDirectory() as d:
            now = time.time()
            names = ("crypto", "delta-demo", "delta-rules")
            res = sr.build(d, now, False)
            self.assertFalse([c for c in res["checks"] if c["name"] in ("crypto_fresh", "demo_fresh", "rules_fresh")])   # not installed = no fault
            for i, n in enumerate(names):
                os.makedirs(os.path.join(d, n))
                with open(os.path.join(d, n, "state.json"), "w") as f:
                    json.dump({"at": now - (20 if i < 2 else 900)}, f)
            got = {c["name"]: c["ok"] for c in sr.build(d, now, False)["checks"]}
            self.assertEqual((got["crypto_fresh"], got["demo_fresh"], got["rules_fresh"]), (True, True, False))

    def test_doctor_only_tells(self):
        out, _ok = ds.server_findings([{"name": n, "ok": False, "detail": "age=900"} for n in ("crypto_fresh", "demo_fresh", "rules_fresh")])
        self.assertEqual([f["fix"] for f in out], [None] * 3)   # no restart, not even with the phone's auto-fix on
        self.assertEqual({f["level"] for f in out}, {"warn"})


class Words(unittest.TestCase):
    def test_filter_page_says_where_the_choice_applies(self):
        s = src("src", "main.py")
        self.assertNotIn("Shared by Scanner, Watchlist, Super Five", s)
        self.assertIn("यह पसंद सिर्फ़ फ़ोन के अपने विश्लेषण पर लगती है", s)


if __name__ == "__main__":
    unittest.main()

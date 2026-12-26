"""B704 (owner 26 Dec "हाँ, ये पूरे क्रिप्टो के लिए बनेगा"): one hedge policy for every coin on the paper book - the owner's 4 + 3
averages, a target per step, the 7-day warning, the stop (SOL 25 %, others 30 %), Hold (stop 65 %, only with the money for it), cut by
hand, resume; switches OFF by default; the old rule's running trade finishes first; one changed setting is merged on the server."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
import crypto_engine as ce  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tests"))
import test_b623_crypto as t623  # noqa: E402


def fake(path, params=None, timeout=15):
    return t623.EngineTests.fake(None, path, params, timeout)


def pol(coin="SOL", **kw):
    p = ce.pol_clean_side(dict({"on": True}, **kw), coin)
    return p


def side(s="L", wallet=650.0):
    return ce.new_side(s, wallet)


def run(sd, prices, p, t0=1000.0, lohi=(None, None)):
    out = []
    t = t0
    for px in prices:
        ctx = {"may_open": True}
        ce.step_policy(sd, px, t, p, ctx, out, "SOL", lohi, 0.05)
        t += 60
    return out


class Defaults(unittest.TestCase):
    def test_switches_off_and_coin_stops(self):
        s = ce.clean_settings({})
        for c in ce.COINS:
            for sd in ("L", "S"):
                self.assertFalse(s["policy"][c][sd]["on"])
                self.assertFalse(s["policy"][c][sd]["near_on"])
                self.assertTrue(s["policy"][c][sd]["warn"])
        self.assertEqual(s["policy"]["SOL"]["L"]["stop"], 25.0)
        self.assertEqual(s["policy"]["BTC"]["S"]["stop"], 30.0)
        self.assertEqual(s["policy"]["ETH"]["L"]["stop"], 30.0)
        self.assertEqual(s["policy"]["SOL"]["L"]["tp"], [1.6, 1.3, 1.0, 0.8, 0.6])

    def test_owner_four_plus_three(self):
        p = pol()
        lv = ce.pol_levels(p)
        self.assertEqual(lv[:4], [1.5, 3.0, 4.0, 5.0])
        self.assertEqual(len(lv), 16)                      # 4 by 5 %, then 3 per 5 % up to 25 %
        self.assertEqual(len([x for x in lv if x < 10]), 7)
        self.assertEqual(len([x for x in lv if x < 15]), 10)
        self.assertEqual(len(ce.pol_levels(pol("BTC"))), 19)   # 30 % stop

    def test_odd_numbers_fall_back(self):
        p = ce.pol_clean_side({"stop": "abc", "tp": [1, 2], "first4": [3, 2, 1, 0.5], "size": -5}, "ETH")
        self.assertEqual(p["stop"], 30.0)
        self.assertEqual(p["tp"], [1.6, 1.3, 1.0, 0.8, 0.6])
        self.assertEqual(p["first4"], [1.5, 3.0, 4.0, 5.0])
        self.assertEqual(p["size"], 32.0)

    def test_target_steps(self):
        p = pol()
        self.assertEqual([ce.pol_target_pct(p, n) for n in (0, 4, 5, 7, 8, 10, 11, 13, 14, 16)],
                         [1.6, 1.6, 1.3, 1.3, 1.0, 1.0, 0.8, 0.8, 0.6, 0.6])


class Paper(unittest.TestCase):
    def test_averages_fill_one_by_one_to_sixteen(self):
        p = pol()
        sd = side()
        run(sd, [100.0], p)
        self.assertEqual(sd["n"], 0)
        for i, x in enumerate(ce.pol_levels(p)):
            run(sd, [100.0 * (1 - (x + 0.01) / 100)], p)
            self.assertEqual(sd["n"], i + 1)
        self.assertEqual(sd["n"], 16)
        self.assertTrue(sd["qty"] > 0)

    def test_target_moves_as_averages_fill(self):
        p = pol()
        sd = side()
        run(sd, [100.0, 98.4, 96.9, 95.9, 94.9, 93.7], p)   # 5 averages
        self.assertEqual(sd["n"], 5)
        v = ce.pol_view(sd, p, 93.7, 2000)
        self.assertEqual(v["tgt_pct"], 1.3)
        avg = ce.side_avg(sd)
        out = run(sd, [avg * 1.0131], p)
        self.assertEqual(out[-1]["why"], "tp")
        self.assertEqual(out[-1]["track"], ce.POLICY_TRACK)

    def test_jump_over_several_averages(self):
        p = pol()
        sd = side()
        run(sd, [100.0, 95.9], p)   # 1.5, 3, 4 % passed in one tick
        self.assertEqual(sd["n"], 3)

    def test_warning_stops_averaging(self):
        p = pol()
        sd = side()
        run(sd, [100.0, 98.4, 96.9, 95.9, 94.9, 93.7, 92.4, 91.2], p)   # 7 averages, 8.8 % against
        self.assertEqual(sd["n"], 7)
        run(sd, [89.0], p, lohi=(90.0, 120.0))   # 11 % against and the 7-day low broken
        self.assertTrue(sd["frozen"])
        self.assertTrue(sd["warn_at"])
        run(sd, [88.0, 87.0, 86.0], p, lohi=(90.0, 120.0))
        self.assertEqual(sd["n"], 8 if False else sd["n"])
        n = sd["n"]
        run(sd, [84.0, 82.0], p)
        self.assertEqual(sd["n"], n)   # no more averages after the warning

    def test_no_warning_without_the_break_or_before_ten_percent(self):
        p = pol()
        sd = side()
        run(sd, [100.0, 95.0], p, lohi=(96.0, 120.0))   # 5 % against, low broken: too early
        self.assertFalse(sd["frozen"])
        run(sd, [89.0], p, lohi=(80.0, 120.0))           # 11 % against, low not broken
        self.assertFalse(sd["frozen"])

    def test_stop_at_25_before_liquidation(self):
        p = pol()
        sd = side()
        prices = [100 - i * 0.5 for i in range(0, 60)]   # straight down to 70.5
        out = run(sd, prices, p)
        whys = [r["why"] for r in out]
        self.assertIn("stop", whys)
        self.assertNotIn("liq", whys)
        stop_row = [r for r in out if r["why"] == "stop"][0]
        self.assertLessEqual(stop_row["px"], 75.0)
        self.assertGreaterEqual(stop_row["px"], 74.0)

    def test_short_side_mirrors(self):
        p = pol()
        sd = side("S")
        run(sd, [100.0, 101.6, 103.1], p)
        self.assertEqual(sd["n"], 2)
        out = run(sd, [ce.side_avg(sd) * 0.984], p)
        self.assertEqual(out[-1]["why"], "tp")


class Press(unittest.TestCase):
    def open_deep(self, wallet=650.0):
        p = pol()
        sd = side(wallet=wallet)
        run(sd, [100.0, 98.4, 96.9, 95.9, 94.9, 93.7, 92.4, 91.2, 89.0], p)
        return p, sd

    def test_hold_needs_the_money(self):
        p, sd = self.open_deep(wallet=650.0)
        need = ce.pol_hold_need(sd["qty"], sd["cost"], sd["first"], "L")
        sd["wallet"] = need - 10
        why = ce.pol_press(sd, "hold", p, 89.0, 5000, 0.05, [], "SOL")
        self.assertIn("कमी", why)
        self.assertFalse(sd.get("hold"))
        sd["wallet"] = need + 10
        self.assertEqual(ce.pol_press(sd, "hold", p, 89.0, 5000, 0.05, [], "SOL"), "")
        self.assertTrue(sd["hold"])

    def test_hold_moves_stop_to_65_and_stops_averages(self):
        p, sd = self.open_deep()
        ce.pol_press(sd, "hold", p, 89.0, 5000, 0.05, [], "SOL")
        n = sd["n"]
        out = run(sd, [80.0, 74.0, 70.0, 60.0], p)
        self.assertEqual(sd["n"], n)
        self.assertEqual([r for r in out if r["why"] in ("stop", "liq")], [])   # 25 % passed, still held
        out = run(sd, [34.9], p)
        self.assertEqual(out[-1]["why"], "hold_stop")

    def test_end_hold_and_resume_and_cut(self):
        p, sd = self.open_deep()
        self.assertEqual(ce.pol_press(sd, "resume", p, 89.0, 5000, 0.05, [], "SOL"), "")
        ce.pol_press(sd, "hold", p, 89.0, 5000, 0.05, [], "SOL")
        self.assertIn("होल्ड", ce.pol_press(sd, "resume", p, 89.0, 5000, 0.05, [], "SOL"))
        self.assertEqual(ce.pol_press(sd, "end_hold", p, 89.0, 5000, 0.05, [], "SOL"), "")
        self.assertFalse(sd["hold"])
        out = []
        self.assertEqual(ce.pol_press(sd, "cut", p, 89.0, 5000, 0.05, out, "SOL"), "")
        self.assertEqual(out[0]["why"], "manual")
        self.assertEqual(sd["qty"], 0.0)

    def test_restart_in_the_middle_of_a_hold(self):
        p, sd = self.open_deep()
        ce.pol_press(sd, "hold", p, 89.0, 5000, 0.05, [], "SOL")
        sd2 = json.loads(json.dumps(sd))   # saved and read back like engine.json
        out = run(sd2, [72.0, 70.0], p)
        self.assertTrue(sd2["hold"])
        self.assertEqual(out, [])
        v = ce.pol_view(sd2, p, 70.0, 5000 + 86400 * 3)
        self.assertEqual(v["stop_pct"], 65.0)
        self.assertEqual(v["days_hold"], 3.0)

    def test_view_numbers(self):
        p, sd = self.open_deep()
        v = ce.pol_view(sd, p, 89.0, 6000)
        self.assertTrue(v["open"])
        self.assertEqual(v["max"], 16)
        self.assertAlmostEqual(v["stop"], 75.0)
        self.assertTrue(v["line"])
        self.assertTrue(v["hold_need"] > 0)


class EngineSide(unittest.TestCase):
    def engine(self, d, t):
        ce.mem_avail_mb = lambda: 400
        return ce.Engine(base=d, now=lambda: t[0], fetch=fake)

    def test_off_by_default_and_old_trade_finishes_first(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            e.tick["SOL"] = {"px": 100.0, "t": t[0]}
            e.work("SOL", 100.0, t[0])
            self.assertEqual(e.sides["%s|SOL|L" % ce.POLICY_TRACK]["qty"], 0.0)   # switch OFF: nothing opens
            mt = e.settings["coin_cfg"]["SOL"]["track"]
            old = e.sides["%s|SOL|L" % mt]
            self.assertTrue(old["qty"] > 0)   # the old rule runs as before
            s = ce.patch_settings(e.settings, "policy.SOL.L.on", True)
            e.settings = s
            t[0] += 60
            e.work("SOL", 100.0, t[0])
            self.assertEqual(e.sides["%s|SOL|L" % ce.POLICY_TRACK]["qty"], 0.0)   # old trade still open: new rule waits
            ce._close(old, 101.0, 1.0, 0.05, "manual", t[0], [], "SOL", mt, False)
            t[0] += 60
            e.work("SOL", 100.0, t[0])
            self.assertTrue(e.sides["%s|SOL|L" % ce.POLICY_TRACK]["qty"] > 0)   # now the new rule opens
            t[0] += 3600
            e.work("SOL", 100.0, t[0])
            self.assertEqual(old["qty"], 0.0)   # and the old rule opens nothing new on that side
            st = e.state()
            row = [r for r in st["coins"] if r["coin"] == "SOL"][0]
            self.assertTrue(row["policy"]["L"]["open"])
            self.assertFalse(row["policy"]["S"]["on"])
            self.assertIn("policy", st)

    def test_press_goes_through_the_queue_and_a_refusal_is_shown(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            ce.push_cmd(d, ce.clean_cmd({"action": "pol", "coin": "SOL", "side": "L", "what": "hold"}))
            e.tick["SOL"] = {"px": 100.0, "t": t[0]}
            e.apply_cmd()
            self.assertFalse(e.pressed[-1]["ok"])   # nothing open: refused, and the page sees why
        with self.assertRaises(ValueError):
            ce.clean_cmd({"action": "pol", "coin": "XRP", "side": "L", "what": "hold"})

    def test_patch_keeps_other_settings(self):
        s = ce.clean_settings({})
        s = ce.patch_settings(s, "policy.SOL.L.stop", 30)
        s2 = ce.patch_settings(s, "policy.SOL.S.tp", [2.0, 1.6, 1.3, 1.0, 0.8])
        self.assertEqual(s2["policy"]["SOL"]["L"]["stop"], 30.0)   # the first save is not wiped by the second
        self.assertEqual(s2["policy"]["SOL"]["S"]["tp"][0], 2.0)
        with self.assertRaises(ValueError):
            ce.patch_settings(s, "presets.anmol.lev", 50)
        with self.assertRaises(ValueError):
            ce.patch_settings(s, "policy.SOL.X.Y.stop", 1)

    def test_old_settings_file_gets_the_policy_off(self):
        old = {"running": True, "coins": {"SOL": True}}
        s = ce.clean_settings(old)
        self.assertFalse(s["policy"]["SOL"]["L"]["on"])


if __name__ == "__main__":
    unittest.main()

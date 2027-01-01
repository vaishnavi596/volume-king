"""B739 (owner 1 Jan 2027 12:29, 14:13 "हाँ, नियम 19 बनाओ"): rule 19, the paper line "आज की चाल" - the written rule against the study's own loop, its money, a restart, the switch, nothing shared."""
import importlib.util
import json
import os
import pathlib
import random
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import brief_report as br   # noqa: E402
import rules_book as rb   # noqa: E402
import today_move as tm   # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-12-30"


def at(h, m, s=0, day=DAY):
    return datetime.strptime("%s %02d:%02d:%02d" % (day, h, m, s), "%Y-%m-%d %H:%M:%S").replace(tzinfo=IST).timestamp()


def kept(d, name):
    p = pathlib.Path(d) / name
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def daily(day=DAY, n=12, rng=0.01):
    """n sessions before `day`, each with a range of `rng` of its open, and a wild bar of the day itself that must not count."""
    t = at(0, 0, 0, day)
    return [[t - 86400 * k, 1000.0, 1000.0 * (1 + rng), 1000.0, 1000.0, 1] for k in range(n, 0, -1)] + [[t, 1000.0, 2000.0, 500.0, 1000.0, 1]]


def path(points):
    """[(minute, close), ..] -> 375 bars that walk straight between the points and open where the last one closed."""
    out, prev = [], points[0][1]
    for (a, x), (b, y) in zip(points, points[1:] + [(375, points[-1][1])]):
        for i in range(a, b):
            c = x + (y - x) * (i - a) / max(1, b - a)
            out.append([prev, max(prev, c), min(prev, c), c])
            prev = c
    return out


class World:
    """One day, minute by minute. bars[name] = 375 [o,h,l,c]; opt(name, side, i) = the option's last price in minute i."""

    def __init__(self, base, bars, opt=None, day=DAY, names=None, late=1):
        self.t, self.base, self.bars, self.opt, self.day, self.dead, self.gap, self.stop = at(9, 14, 0, day), base, bars, opt or (lambda n, s, i: 100.0), day, False, 0.0, False
        self.names, self.late, self.used = list(names or bars), late, daily(day)
        self.new()

    def new(self):
        self.bot = tm.TodayMoveBot(self.base, {"names": lambda: self.names, "bars": self.candles, "daily": lambda n: self.used, "stock": self.stock, "spot": lambda n: 1001.0,
                                               "chain": lambda n: {"2026-12-31": [1000.0], "2027-01-05": [990.0, 1000.0, 1010.0]}, "contract": lambda n, e, k, s: {"seg": "NSE_FNO", "sid": "%s|%s" % (n, s), "lot": 10},
                                               "quote": self.quote, "want": lambda a, b: None, "trading_day": lambda now: True, "held": lambda: self.stop}, clock=lambda: self.t)

    def i(self, ahead=0):
        return tm.minute_of(self.t + ahead) - tm.OPEN_M

    def candles(self, n):
        """The server's candles: `late` minutes behind."""
        t0 = at(9, 15, 0, self.day)
        return [[t0 + 60 * k] + list(b) + [1] for k, b in enumerate(self.bars.get(n) or []) if k < self.i() - self.late]

    def stock(self, n):
        i, b = self.i(), self.bars.get(n)
        if not b or not 0 <= i < len(b):
            return None
        o, h, l, c = b[i]
        return {"ltp": {0: o, 5: h, 10: l}.get(int(self.t) % 60, c), "t": self.t}

    def quote(self, seg, sid):
        n, s = sid.split("|")
        p = self.opt(n, s, self.i(-8))                       # just after a minute ends the price is still that minute's last one
        return None if self.dead or p is None else {"bid": p - self.gap, "ask": p, "ltp": p, "t": self.t}

    def run(self, h, m, step=5):
        end = at(h, m, 0, self.day)
        while self.t < end:
            self.t += step
            self.bot.step()
        return self.bot.s


def study(bars, r, price):
    """The study's own loop (td.py: states A, filter W, exit P, bought at the signal minute's close) in plain Python."""
    o0, x, st, ok = bars[0][0], 0, [], []
    for i, b in enumerate(bars):
        mv = b[3] - o0
        if x > 0 and not mv >= .15 * r or x < 0 and not mv <= -.15 * r:
            x = 0
        if x <= 0 and mv >= .35 * r:
            x = 1
        elif x >= 0 and mv <= -.35 * r:
            x = -1
        st.append(x)
        q = [z[3] for z in bars[max(0, i - 60):i + 1:5]]
        w = sum(abs(a - c) for a, c in zip(q, q[1:]))
        ok.append(i >= 60 and max(z[1] for z in bars[:i + 1]) - min(z[2] for z in bars[:i + 1]) >= .7 * r and w > 0 and abs(q[-1] - q[0]) / w >= .35)
    out, arm, z = [], {1: True, -1: True}, 15
    while z <= 329:
        s = st[z]
        for k in (1, -1):
            if s != k:
                arm[k] = True
        if not s or not arm[s] or not ok[z]:
            z += 1
            continue
        arm[s] = False
        P = [price("CE" if s > 0 else "PE", k) for k in range(z, 360)]
        j = next((k for k in range(1, len(P)) if st[z + k] != s), len(P) - 1)
        top = 0
        for k, p in enumerate(P[:j + 1]):
            top = max(top, p)
            if p <= top * .75:
                j = k
                break
        out.append((z, "CE" if s > 0 else "PE", z + j, round(P[j], 2)))
        for k in range(z + 1, z + j + 1):
            for d in (1, -1):
                if st[k] != d:
                    arm[d] = True
        z += j
    return out


UP = [(0, 1000), (100, 1008), (360, 1012)]


class Rule(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def kept(self, name):
        return kept(self.dir.name, name)

    def test_the_usual_day(self):
        self.assertAlmostEqual(tm.usual(daily(), DAY), 0.01)                                # today's own wild bar is out
        self.assertAlmostEqual(tm.usual([[at(0, 0) - 86400 * 40, 100.0, 190.0, 100.0, 100.0, 1]] + daily(), DAY), 0.01)      # only the last ten
        self.assertIsNone(tm.usual(daily(n=4), DAY))
        self.assertIsNone(tm.usual(None, DAY))

    def test_same_trades_as_the_study_on_random_days(self):
        r, n, both = random.Random(19), 0, set()
        for _k in range(12):
            bars, prices = {}, {}
            for name in ("A", "B", "C", "D", "E"):
                p, drift, rows = 1000.0, r.gauss(0, 0.05), []
                for i in range(375):
                    if i % 90 == 0:
                        drift = r.gauss(0, 0.09)
                    o, p = p, p + drift + r.gauss(0, 0.45)
                    rows.append([o, max(o, p) + abs(r.gauss(0, .2)), min(o, p) - abs(r.gauss(0, .2)), p])
                bars[name] = rows
                for s in ("CE", "PE"):
                    q, row = 100.0, []
                    for _i in range(376):
                        q = max(5.0, q * (1 + r.gauss(0, 0.03)))
                        row.append(q)
                    prices[(name, s)] = row
            with tempfile.TemporaryDirectory() as d:
                w = World(d, bars, lambda nm, s, i: prices[(nm, s)][min(max(i, 0), 375)])
                w.run(15, 20)
                rows = kept(d, tm.TRADES_FILE)
                self.assertEqual(w.bot.s["open"], {})
                self.assertIsNone(w.bot.err)
            for name in bars:
                want = study(bars[name], 10.0, lambda s, i: prices[(name, s)][i])
                got = [(t["i"], t["s"], tm.minute_of(t["t1"]) - tm.OPEN_M - 1, t["out"]) for t in rows if t["n"] == name]
                self.assertEqual(got, want, name)
                n += len(want)
                both |= {t["s"] for t in rows}
        self.assertGreater(n, 60)
        self.assertEqual(both, {"CE", "PE"})

    def test_one_trade_and_its_money(self):
        w = World(self.dir.name, {"NIFTY": path(UP)}, lambda n, s, i: 100.0 + 0.5 * max(0, min(i, 200) - 60))
        w.gap = 1.0
        s = w.run(10, 15)
        self.assertEqual((s["open"], s["day"]["n"]["NIFTY"]["w"]), ({}, "early"))
        s = w.run(10, 45)
        t = s["open"]["NIFTY"]
        self.assertEqual((t["st"], t["s"], t["i"], t["exp"], t["k"]), ("open", "CE", 88, "2027-01-05", 1000.0))         # the range is 0.7 of a usual day at 10:43
        s = w.run(15, 20)
        t = self.kept(tm.TRADES_FILE)[0]
        self.assertEqual((t["why"], datetime.fromtimestamp(t["t1"], IST).strftime("%H:%M"), t["in"], t["out"], t["net"]), ("TIME_1515", "15:15", 114.0, 169.0, 500))    # no target; sold at the bid, Rs 25 an order
        self.assertEqual([(x["d"], x["n"], x["net"], x["by"], x["nm"]) for x in self.kept(tm.DAYS_FILE)], [(DAY, 1, 500, {"NIFTY": [1, 500]}, ["NIFTY"])])
        m = self.kept(tm.MIN_FILE % "202612")
        self.assertEqual((len(m), m[0]["t"], m[30]["n"]["NIFTY"][5], m[120]["n"]["NIFTY"][5]), (360, DAY + " 09:15", "early", "open"))

    def test_turns_with_the_market(self):
        w = World(self.dir.name, {"BSE": path([(0, 1000), (80, 1008), (140, 1008.5), (230, 992), (374, 990)])})
        w.run(15, 20)
        t = self.kept(tm.TRADES_FILE)
        self.assertEqual([(x["s"], x["why"]) for x in t], [("CE", "MOVE_BACK"), ("PE", "TIME_1515")])
        self.assertGreaterEqual(t[1]["t0"], t[0]["t1"])

    def test_quiet_day_waits_and_says_why(self):
        w = World(self.dir.name, {"NIFTY": path([(0, 1000), (200, 1003), (374, 1001)]), "INDIGO": path([(0, 1000)] + [(k, 1004 if k % 20 else 996) for k in range(10, 370, 10)])})
        w.run(15, 20)
        self.assertEqual(self.kept(tm.TRADES_FILE), [])
        m = self.kept(tm.MIN_FILE % "202612")
        self.assertEqual({x["n"]["NIFTY"][5] for x in m}, {"early", "small", "late"})
        self.assertEqual({x["n"]["INDIGO"][5] for x in m} - {"early", "late"}, {"move", "messy"})

    def test_same_side_again_only_after_the_move_had_ended(self):
        fall = lambda n, s, i: 100.0 if i < 100 else 60.0                                # the option loses 40%, the move stays
        w = World(self.dir.name, {"NIFTY": path(UP)}, fall)
        s = w.run(15, 20)
        self.assertEqual([x["why"] for x in self.kept(tm.TRADES_FILE)], ["TRAIL_25"])
        self.assertIn("same", {x["n"]["NIFTY"][5] for x in self.kept(tm.MIN_FILE % "202612")})
        self.assertEqual(s["tot"]["n"], 1)

    def test_old_bars_no_purchase(self):
        b = path(UP)
        w = World(self.dir.name, {"NIFTY": b})
        w.bot.deps["stock"] = lambda n: None                                                # no live price and the candles stand still at 10:00
        w.bot.deps["bars"] = lambda n: [[at(9, 15) + 60 * k] + x + [1] for k, x in enumerate(b[:45])]
        s = w.run(12, 0)
        self.assertEqual((s["open"], s["day"]["n"]["NIFTY"]["w"], s["day"]["miss"]), ({}, "data", {}))
        w = World(tempfile.mkdtemp(dir=self.dir.name), {"NIFTY": b})
        w.used = None                                                                       # no daily bars: the usual day is not known
        self.assertEqual(w.run(12, 0)["open"], {})

    def test_names_are_the_days_own_and_fixed_from_ten_fifteen(self):
        w = World(self.dir.name, {n: path(UP) for n in ("NIFTY", "BSE", "INDIGO")}, names=["NIFTY"])
        w.run(9, 40)
        w.names = ["BSE", "INDIGO"]
        s = w.run(11, 0)
        self.assertEqual((s["day"]["nm"], sorted(s["open"])), (["BSE", "INDIGO"], ["BSE", "INDIGO"]))
        w.names = ["NIFTY"]
        self.assertEqual(w.run(11, 5)["day"]["nm"], ["BSE", "INDIGO"])

    def test_restart_and_a_day_the_server_slept(self):
        w = World(self.dir.name, {"NIFTY": path(UP)})
        w.run(11, 0)
        w.bot.save()
        a = json.dumps(w.bot.s, sort_keys=True)
        w.new()
        self.assertEqual(json.dumps(w.bot.s, sort_keys=True), a)
        w.run(11, 5)
        self.assertEqual((len(w.bot.s["open"]), w.bot.s["day"]["done"]), (1, []))
        w.day, w.t = "2026-12-31", at(9, 14, 0, "2026-12-31")
        w.new()
        w.bars, w.names = {}, ["BSE"]
        s = w.run(9, 40)
        self.assertEqual([(t["why"], t["d"]) for t in self.kept(tm.TRADES_FILE)], [("NEXT_DAY", DAY)])
        self.assertEqual((s["open"], [x["d"] for x in self.kept(tm.DAYS_FILE)]), ({}, [DAY]))

    def test_switch_stop_button_and_no_price(self):
        for k, (on, stop, dead) in {"off": (False, False, False), "held": (True, True, False), "noquote": (True, False, True)}.items():
            d = tempfile.mkdtemp(dir=self.dir.name)
            w = World(d, {"NIFTY": path(UP)})
            w.bot.set_on(on)
            w.stop, w.dead = stop, dead
            s = w.run(11, 30)
            self.assertEqual((s["open"], s["day"]["miss"], s["tot"]["n"]), ({}, {k: 1}, 0))
            self.assertEqual([x["miss"] for x in kept(d, tm.TRADES_FILE)], [k])
        self.assertRaises(ValueError, w.bot.set_on, 1)

    def test_view_list_and_report(self):
        w = World(self.dir.name, {"NIFTY": path(UP), "BSE": path([(0, 1000), (374, 1001)])})
        w.run(11, 30)
        v = w.bot.view()
        self.assertEqual([(r["n"], r["s"], r["need"], (r["t"] or {}).get("s"), r["w"]) for r in v["rows"]], [("NIFTY", 1, 0.35, "CE", tm.WAIT["same"]), ("BSE", 0, 0.35, None, tm.WAIT["small"])])
        self.assertLess(len(json.dumps(v)), 2500)
        got = rb.collect({"today": w.bot.s}, w.t, True)
        r = next(x for x in got["rows"] if x["no"] == 19)
        self.assertEqual((r["k"], r["nm"], r["on"], r["op"], r["m"], r["u"], r["t"], len(r["pos"])), ("today", "आज की चाल", True, 1, 1000, -50, -50, 1))
        eq = next(x for x in got["tot"] if x["g"] == "EQ")
        self.assertEqual((eq["op"], eq["m"]), (1, 1000))                                  # counted in the shares' total, like rule 18
        lines = tm.report_lines(self.dir.name)
        self.assertTrue(lines[0].startswith("TM|ON|12-30 11:28|NIFTY UP m0."))
        self.assertTrue(lines[1].startswith("TMT|from 12-30|n0 w0 +0"))
        t = br.text(w.t, True, "\n".join(lines), got, [])
        for x in ("19|ON|op1", lines[0], lines[1], "COV|rules 19/19"):
            self.assertIn(x, t)
        self.assertNotIn("NEW|TM", t)
        self.assertEqual(tm.report_lines(os.path.join(self.dir.name, "none")), ["TM|आज की चाल: अभी शुरू नहीं"])
        import v3_today_move as card
        self.assertEqual(card.data({"today": v}), v)
        self.assertIsNone(card.data({"today": {"v": 2}}))


class Apart(unittest.TestCase):
    def test_no_shared_state_and_no_vote(self):
        src = (ROOT / "backend" / "today_move.py").read_text(encoding="utf-8")
        for w in ("PaperEngine", "AutoBot", "auto_bot", "open_option", "requests", "urllib", "lots136", "wv_engine", '"votes"'):
            self.assertNotIn(w, src)
        for f in ("auto_bot.py", "server_paper_positions.py", "wv_engine.py", "side_share.py"):
            self.assertNotIn("today_move", (ROOT / "backend" / f).read_text(encoding="utf-8"))

    def test_gateway_installer_and_backup(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        for w in ('m9["tm"] = todaymove.TodayMoveBot(m9_base(), {"held": hold_all.on, "names": tm_names', 'payload["today"] = m9["tm"].view()', '("today", "tm")', 'm9["tm"].set_on(body.today)', "BOTKING_TODAY"):
            self.assertIn(w, gw)
        sh = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        for w in ("today_move.py download/compile failed", 'install -m "${_d##*:}" "$WORK/today_move.py"', "import today_move; assert", "backup_b739_patch.py"):
            self.assertIn(w, sh)
        self.assertLess(sh.index('"$WORK/side_share.py" "${_d'), sh.index('"$WORK/today_move.py" "${_d'))            # it stands on rule 18's file
        mods = []
        for k in ("b729", "b739"):
            sp = importlib.util.spec_from_file_location(k, ROOT / "ops" / ("backup_%s_patch.py" % k))
            mods.append(importlib.util.module_from_spec(sp))
            sp.loader.exec_module(mods[-1])
        with tempfile.TemporaryDirectory() as d:
            for f in ("side-share-min-202612.jsonl", "today-move-min-202701.jsonl"):
                open(os.path.join(d, f), "w").close()
            s = "FILES = []\nPRIV = %r\n" % d + mods[0].ANCHOR + "    pass\n"
            for m in mods:                                                                 # both, one after the other, as on the server
                s = m.patch(s)
            g = {}
            exec(compile(s, "x", "exec"), g)
            names = [f for f, _d in g["FILES"]]
            self.assertEqual(names[-4:], ["today-move-state.json", "today-move-trades.jsonl", "today-move-days.jsonl", "today-move-min-202701.jsonl"])
            self.assertIn("side-share-state.json", names)
            self.assertIsNone(mods[1].patch(s))


if __name__ == "__main__":
    unittest.main()

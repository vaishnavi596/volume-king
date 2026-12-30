"""B721 (owner 30 Dec 13:20 "हाँ, बनवाओ"): the separate paper line "एक तरफ़ा दिन" - the written rule, its own book, a restart, the switch, and nothing shared with the main bot."""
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
import auto_bot as ab   # noqa: E402
import one_way_day as ow   # noqa: E402
import v3_one_way as ui   # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-12-30"                        # a Wednesday; NIFTY expiries on Tuesdays


def at(h, m, s=0, day=DAY):
    return datetime.strptime("%s %02d:%02d:%02d" % (day, h, m, s), "%Y-%m-%d %H:%M:%S").replace(tzinfo=IST).timestamp()


class World:
    """One minute-by-minute day: idx[i] = NIFTY's close of bar i, opt[i] = the option's price in bar i."""

    def __init__(self, base, idx, opt=None, day=DAY, bars=True):
        self.t, self.base, self.idx, self.opt, self.day, self.give = at(9, 14, 0, day), base, idx, opt or {}, day, bars
        self.wanted, self.dead, self.start = [], False, idx[0]
        self.new()

    def new(self):
        self.bot = ow.OneWayBot(self.base, {"stock": self.stock, "bars": self.bars, "chain": lambda n: {"2026-12-29": [25000.0], "2027-01-05": [25000.0], "2027-01-12": [25000.0]},
                                            "contract": lambda n, e, k, s: {"seg": "NSE_FNO", "sid": 7, "lot": 65}, "quote": self.quote, "want": lambda a, b: self.wanted.append(b),
                                            "trading_day": lambda now: True, "regime": lambda now: {"level": 2, "dir": -1, "max_swing": 0.9, "range_pct": 1.2, "calm": False}}, clock=lambda: self.t)

    def i(self):
        return ow.minute_of(self.t) - ow.OPEN_M

    def stock(self, n):
        i = self.i()
        return {"ltp": self.idx[min(i, len(self.idx) - 1)], "open": self.start, "t": self.t} if i >= 0 and not self.dead else None

    def bars(self):
        n = max(0, self.i() - 1) if self.give else 0
        t0 = at(9, 15, 0, self.day)
        return [[t0 + 60 * k, (self.idx[k - 1] if k else self.start), max(self.idx[k], self.idx[k - 1] if k else self.start), min(self.idx[k], self.idx[k - 1] if k else self.start), self.idx[k], 0] for k in range(min(n, len(self.idx)))]

    def quote(self, seg, sid):
        p = self.opt.get(self.i(), self.opt.get("x", 100.0)) if self.opt else 100.0
        return {"bid": p - 0.5, "ask": p, "ltp": p, "t": self.t} if p else None

    def run(self, h, m, step=20):
        end = at(h, m, 0, self.day)
        while self.t < end:
            self.t += step
            self.bot.step()
        return self.bot.s["day"].get("t")


def fall(n=375, start=25400.0, per=2.6):
    return [start - per * k for k in range(n)]


def study(o0, h, l, c):
    """The study's own code (one-way-day-rule-exact), in plain Python."""
    hh, ll = [], []
    for k in range(len(c)):
        hh.append(max(h[k], hh[-1]) if hh else h[k])
        ll.append(min(l[k], ll[-1]) if ll else l[k])
    for i in range(60, 285):
        mv = (c[i] / o0 - 1) * 100
        pos = (c[i] - ll[i]) / max(hh[i] - ll[i], 1e-9) if hh[i] > ll[i] else .5
        s = 1 if mv > 0 else -1
        if abs(mv) >= .6 and (pos if s > 0 else 1 - pos) >= .8 and (c[i] - c[i - 15]) * s > 0 and (c[i] - c[i - 60]) * s > 0:
            return i, s
    return None


def study_exit(p):
    pk = 0
    for j, x in enumerate(p):
        pk = max(pk, x)
        if x <= pk * 0.75:
            return j
    return len(p) - 1


class Rule(unittest.TestCase):
    def test_same_first_signal_as_the_study_on_400_random_days(self):
        r, hits = random.Random(7), 0
        for _ in range(400):
            c, h, l, px, drift = [], [], [], 25000.0, r.choice((-1, 1)) * r.random() * 0.9
            o0 = px
            for _k in range(375):
                o = px
                px += r.gauss(drift, 5.0)
                c.append(px), h.append(max(o, px) + r.random() * 3), l.append(min(o, px) - r.random() * 3)
            rows = ow.fill([[o0 if k == 0 else c[k - 1], h[k], l[k], c[k]] for k in range(375)], 375)
            mine = next(((k, x["s"]) for k in range(60, 285) for x in [ow.look(rows, k)] if not x["need"]), None)
            self.assertEqual(mine, study(o0, h, l, c))
            hits += mine is not None
        self.assertGreater(hits, 100)

    def test_the_limits_count_as_met(self):
        rows = [[1000.0, 1000.0, 1000.0, 1000.0]] * 60 + [[1000.0, 1007.5, 1000.0, 1006.0]]      # +0.6% exactly, place 0.8 exactly
        self.assertEqual(ow.look(rows, 60)["need"], [])
        rows[-1] = [1000.0, 1007.6, 1000.0, 1006.0]
        self.assertEqual(ow.look(rows, 60)["need"], ["edge"])
        same = [[1000.0, 1000.0, 1000.0, 1000.0]] + [[1006.0] * 4] * 60
        self.assertEqual(ow.look(same, 60)["need"], ["m15"])                                      # not moved for 15 minutes is a no

    def test_expiry(self):
        e = ["2026-12-29", "2027-01-05", "2027-01-12"]
        self.assertEqual([ow.expiry_for(e, d) for d in ("2026-12-28", "2026-12-29", "2026-12-30", "2027-01-01", "2027-01-04", "2027-01-05", "2027-01-11")],
                         ["2027-01-05"] * 4 + ["2027-01-12"] * 2 + [None])


class Trade(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def kept(self, name):
        p = os.path.join(self.dir.name, name)
        return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []

    def test_one_way_down_day(self):
        opt = {k: 100.0 + max(0, k - 61) * 0.5 for k in range(376)}
        w = World(self.dir.name, fall(), opt)
        w.run(10, 15, 5)
        self.assertIsNone(w.bot.s["day"]["t"])
        w.run(10, 17, 1)
        t = w.bot.s["day"]["t"]
        self.assertEqual((t["st"], t["s"], t["i"], t["k"], t["exp"], t["left"], t["in"]), ("open", "PE", 60, 25250.0, "2027-01-05", 6, 100.0))
        self.assertLess(t["t0"] - at(10, 16), 5)          # bought right after the 10:15 bar was finished
        self.assertEqual(t["block"]["dir"], -1)
        t = w.run(15, 30, 10)
        self.assertEqual((t["st"], t["why"]), ("out", "TIME_1514"))
        self.assertEqual(t["out"], opt[359] - 0.5)        # sold at the bid of the 15:14 minute
        self.assertEqual(t["net"], round((t["out"] - 100.0) * 65 - 50))
        self.assertEqual(t["x75"]["why"], "TARGET")
        self.assertEqual([(len(self.kept(f))) for f in (ow.TRADES_FILE, ow.DAYS_FILE)], [1, 1])
        self.assertEqual(w.bot.s["tot"]["sum"], t["net"])

    def test_the_trail_is_looked_at_once_a_minute(self):
        r = random.Random(3)
        for _ in range(12):
            p, px = {}, 100.0
            for k in range(376):
                p[k] = round(px, 2)
                px = max(5.0, px * (1 + r.gauss(0, 0.04))) if k >= 61 else px
            with tempfile.TemporaryDirectory() as d:
                w = World(d, fall(), p)
                t = w.run(15, 30, 10)
                seen = [100.0] + [p[k] - 0.5 for k in range(61, 360)]
                j = study_exit(seen)
                self.assertEqual(t["out"], round(seen[j], 2))
                self.assertEqual(t["why"], "TRAIL" if seen[j] <= max(seen[:j + 1]) * 0.75 else "TIME_1514")

    def test_a_dip_inside_a_minute_does_not_sell(self):
        w = World(self.dir.name, fall(), {"x": 100.0})
        w.run(10, 17, 1)
        w.t = at(10, 30, 20)
        w.bot.step()
        w.opt = {"x": 60.0}
        w.t += 10
        w.bot.step()
        w.opt = {"x": 98.0}
        w.t += 10
        w.bot.step()
        self.assertEqual(w.run(10, 40, 5)["st"], "open")
        w.opt = {"x": 60.0}
        self.assertEqual(w.run(10, 42, 5)["why"], "TRAIL")

    def test_one_trade_a_day(self):
        w = World(self.dir.name, fall(), {"x": 100.0})
        w.run(10, 20, 5)
        w.opt = {"x": 50.0}
        w.run(15, 30, 20)
        self.assertEqual(len(self.kept(ow.TRADES_FILE)), 1)

    def test_a_restart_goes_on_with_the_open_trade(self):
        w = World(self.dir.name, fall(), {"x": 100.0})
        w.run(10, 20, 5)
        w.opt = {"x": 160.0}
        w.run(10, 40, 5)
        before = dict(w.bot.s["day"]["t"])
        w.t += 600
        w.new()
        w.opt = {"x": 130.0}
        t = w.run(10, 55, 5)
        self.assertEqual((t["st"], t["in"], t["peak"], t["stop"]), ("open", before["in"], 159.5, before["stop"]))
        w.opt = {"x": 119.0}
        self.assertEqual(w.run(11, 0, 5)["why"], "TRAIL")

    def test_off_at_the_signal_is_a_missed_day(self):
        w = World(self.dir.name, fall(), {"x": 100.0})
        w.t = at(11, 0)                                   # the server came up at 11:00: the first bar that met it was 10:15
        t = w.run(11, 5, 5)
        self.assertEqual((t["st"], t["miss"], t["i"]), ("miss", "late", 60))
        w.run(15, 30, 20)
        self.assertEqual(self.kept(ow.DAYS_FILE)[0]["t"]["miss"], "late")
        self.assertEqual(w.bot.s["tot"]["n"], 0)

    def test_the_server_was_off_at_the_close(self):
        w = World(self.dir.name, fall(), {"x": 100.0})
        w.run(10, 30, 5)
        w2 = World(self.dir.name, [25000.0] * 375, {"x": 90.0}, day="2026-12-31")
        w2.run(9, 20, 5)
        got = self.kept(ow.TRADES_FILE)[0]
        self.assertEqual((got["d"], got["why"], got["out"]), (DAY, "NEXT_DAY", 89.5))
        self.assertEqual(w2.bot.s["day"]["d"], "2026-12-31")
        self.assertIsNone(w2.bot.s["day"]["t"])
        self.assertEqual(len(self.kept(ow.DAYS_FILE)), 1)

    def test_the_switch(self):
        w = World(self.dir.name, fall(), {"x": 100.0})
        w.bot.set_on(False)
        self.assertEqual(w.run(10, 20, 5)["miss"], "off")
        w = World(self.dir.name + "/", fall(), {"x": 100.0}, day="2026-12-31")
        w.bot.set_on(True)
        w.run(10, 20, 5)
        w.bot.set_on(False)                               # off with a trade open: it goes on to its own exit
        t = w.run(11, 0, 5)
        self.assertEqual(t["st"], "open")
        self.assertEqual(w.run(15, 30, 20)["why"], "TIME_1514")
        w.new()
        self.assertFalse(w.bot.s["on"])
        with self.assertRaises(ValueError):
            w.bot.set_on("no")

    def test_no_price_and_no_bars(self):
        w = World(self.dir.name, fall(), {"x": None})
        self.assertEqual(w.run(10, 20, 5)["miss"], "noquote")
        with tempfile.TemporaryDirectory() as d:
            w = World(d, fall(), {"x": 100.0}, bars=False)
            w.dead = True
            self.assertIsNone(w.run(11, 0, 20))
            self.assertEqual(w.bot.s["day"]["c"]["need"], ["data"])
        with tempfile.TemporaryDirectory() as d:          # the live price alone is enough
            self.assertEqual(World(d, fall(), {"x": 100.0}, bars=False).run(10, 20, 5)["i"], 60)

    def test_a_quiet_day_has_its_line_too(self):
        w = World(self.dir.name, [25400.0 + (k % 7) for k in range(375)])
        w.run(15, 30, 20)
        d = self.kept(ow.DAYS_FILE)
        self.assertEqual((len(d), d[0]["t"], d[0]["d"]), (1, None, DAY))

    def test_report_lines_and_card(self):
        self.assertEqual(ow.report_lines(self.dir.name), ["OW|एक तरफ़ा दिन: अभी शुरू नहीं"])
        w = World(self.dir.name, fall(), {"x": 100.0})
        w.run(10, 20, 5)
        o = ow.report_lines(self.dir.name)
        self.assertEqual([x.split("|")[0] for x in o], ["OW", "OWT", "OWS"])
        self.assertIn("संकेत 10:15", o[1])
        v = w.bot.view()
        self.assertEqual((v["t"]["st"], v["tot"]["now"]), ("open", -82))
        self.assertLess(len(json.dumps(v)), 1500)


class Apart(unittest.TestCase):
    """The main bot does not know the line, and the line does not know the main bot."""

    def test_no_shared_state(self):
        src = (ROOT / "backend" / "one_way_day.py").read_text(encoding="utf-8")
        for word in ("PaperEngine", "AutoBot", "import auto_bot", "open_option", "requests", "urllib", "lots136"):
            self.assertNotIn(word, src)
        for f in ("auto_bot.py", "server_paper_positions.py"):
            self.assertNotIn("oneway", (ROOT / "backend" / f).read_text(encoding="utf-8").lower().replace("one-way", ""))

    def test_regime_direction_is_only_added(self):
        up = [[at(9, 15) + 60 * k, 25000 + 3 * k, 25001 + 3 * k, 24999 + 3 * k, 25000 + 3 * k, 0] for k in range(60)]
        dn = [[b[0]] + [50000 - x for x in b[1:5]] + [0] for b in up]
        dn = [[b[0], b[1], max(b[2], b[3]), min(b[2], b[3]), b[4], 0] for b in dn]
        self.assertEqual([ab.day_regime(b, at(10, 20))["dir"] for b in (up, dn)], [1, -1])
        self.assertEqual({k: v for k, v in ab.day_regime(up, at(10, 20)).items() if k in ("level", "dir")}, {"level": 1, "dir": 1} if ab.day_regime(up, at(10, 20))["level"] == 1 else
                         {"level": ab.day_regime(up, at(10, 20))["level"], "dir": 1})
        tape = [{"k": "d", "t": 1, "c": "regime", "rd": -1, "o15": -0.2}, {"k": "d", "t": 2, "c": "regime", "rd": -1, "o15": 0.2}, {"k": "d", "t": 3, "c": "regime", "o15": 0.2}]
        line = next(x for x in ab.compact_lines([], [], tape, 0) if x.startswith("R|regime"))
        self.assertEqual(line, "R|regime|3|50%/2|चाल ऊपर0 नीचे2")

    def test_backup_patch(self):
        import importlib.util
        sp = importlib.util.spec_from_file_location("b721", ROOT / "ops" / "backup_b721_patch.py")
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        s = m.patch("FILES = []\nPRIV = 1\n" + m.ANCHOR + "    pass\n")
        self.assertIn('("one-way-trades.jsonl", PRIV)', s)
        compile(s, "x", "exec")
        self.assertIsNone(m.patch(s))
        sh = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        self.assertEqual(sh.count("one_way_day.py download/compile failed"), 1)
        self.assertIn('install -m "${_d##*:}" "$WORK/one_way_day.py"', sh)


class Words(unittest.TestCase):
    def test_states(self):
        base = {"v": 1, "on": True, "live": True, "m": 700, "t": None, "c": {"mv": -0.42, "need": ["move", "m60"]}, "tot": {"n": 0}}
        self.assertEqual(ui.state(base), ("इंतज़ार", "GOLD", "कमी: चाल -0.42%, चाहिए 0.6% • पिछला 1 घंटा उसी तरफ़ नहीं"))
        self.assertEqual(ui.state(dict(base, m=600))[2], "10:16 से देखेगा • अभी चाल -0.42%")
        self.assertEqual(ui.state(dict(base, m=900))[0], "आज सौदा नहीं")
        self.assertEqual(ui.state(dict(base, on=False))[0], "बंद")
        self.assertEqual(ui.state(dict(base, t={"st": "miss", "i": 60, "miss": "बटन बंद था"}))[2], "10:16 पर संकेत आया, पर बटन बंद था")
        self.assertIsNone(ui.data({"oneway": {"v": 2}}))
        self.assertIsNone(ui.data(None))


class App(unittest.TestCase):
    """The app itself, as the page tests start it: the card, the numbers after it, and Home as before with an older server."""

    def test_card_and_numbers(self):
        from test_audit import start
        try:
            _p, v = start({"scanner_live": False})
        except (ImportError, AttributeError) as exc:
            self.skipTest("the app can't be started here: %s" % exc)

        def words(c):
            out, st = [], [c]
            while st:
                c = st.pop(0)
                if isinstance(getattr(c, "value", None), str):
                    out.append(c.value)
                st = [x for x in c._get_children() if x is not None] + st
            return " | ".join(out)
        self.assertFalse(v["one_way_on"]())
        self.assertEqual(words(v["one_way_card"]()), "")
        t = {"st": "open", "s": "PE", "k": 25250.0, "exp": "2027-01-05", "in": 131.2, "px": 152.4, "peak": 158.0, "stop": 118.5, "net": 1328, "t0": at(10, 16), "money": 8528, "lot": 65, "i": 60,
             "x75": {"st": "open"}, "block": {"level": 0}}
        v["desk_cache"]["cards"] = {"oneway": {"v": 1, "on": True, "live": True, "m": 700, "t": t, "c": None, "tot": {"n": 0, "sum": 0, "now": 1328}, "closed": []}}
        self.assertTrue(v["one_way_on"]())
        got = words(v["one_way_card"]())
        for s in ("एक तरफ़ा दिन • सौदा चालू", "+₹1,328", "NIFTY 25250 • 5 जन", "₹131.2", "₹158.0", "₹118.5", "₹8,528 लगी • पीक ₹8,528 • 10:16 से"):
            self.assertIn(s, got)
        self.assertNotIn("साबित नहीं", got)
        v["prefs"].setdefault("fold_open", {})["home_oneway"] = True
        self.assertIn("क़रीब ₹57,000 तक नीचे गया", words(v["one_way_card"]()))
        v["prefs"]["fold_open"]["home_oneway"] = False


if __name__ == "__main__":
    unittest.main()

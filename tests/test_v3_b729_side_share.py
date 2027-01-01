"""B729 (owner 31 Dec 09:19 "हाँ, तीनों बनाओ"): rule 18, the paper line "60-70% जिस तरफ़" - the written rule against the study's own loop, a restart, the switch, nothing shared with the main
bot; and the two lines of Home: the side whose votes weigh nothing today, the names the evening could not measure."""
import json
import os
import pathlib
import random
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import auto_bot as ab   # noqa: E402
import brief_report as br   # noqa: E402
import night_five as nf   # noqa: E402
import rules_book as rb   # noqa: E402
import side_share as ss   # noqa: E402
import wv_engine as wv   # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-12-30"


def at(h, m, s=0, day=DAY):
    return datetime.strptime("%s %02d:%02d:%02d" % (day, h, m, s), "%Y-%m-%d %H:%M:%S").replace(tzinfo=IST).timestamp()


def votes(up, n=9):
    """n votes with a side, `up` of them up."""
    return {k: 1 if i < up else -1 for i, k in enumerate(ss.VOTES[:n])}


class World:
    """One day, minute by minute: v[name][i] = the votes the bot sees while bar i is being closed, opt(name, side, i) = the option's price at the start of minute i."""

    def __init__(self, base, v, opt=None, day=DAY, sid=None):
        self.t, self.base, self.v, self.opt, self.day, self.dead, self.gap, self.stop = at(9, 14, 0, day), base, v, opt or (lambda n, s, i: 100.0), day, False, 0.0, False
        self.new()

    def new(self):
        self.bot = ss.SideShareBot(self.base, {"votes": self.votes, "spot": lambda n: 25010.0, "chain": lambda n: {"2026-12-31": [25000.0], "2027-01-05": [24950.0, 25000.0, 25050.0], "2027-01-12": [25000.0]},
                                               "contract": lambda n, e, k, s: {"seg": "NSE_FNO", "sid": "%s|%s" % (n, s), "lot": 10}, "quote": self.quote, "want": lambda a, b: None,
                                               "trading_day": lambda now: True, "held": lambda: self.stop}, clock=lambda: self.t)

    def i(self):
        return ss.minute_of(self.t) - ss.OPEN_M

    def votes(self, n, now):
        s = self.v.get(n)
        i = self.i() - 1
        return s[i] if s and 0 <= i < len(s) else None

    def quote(self, seg, sid):
        n, s = sid.split("|")
        p = self.opt(n, s, ss.minute_of(self.t + 10) - ss.OPEN_M)            # the price of a minute's start is there some seconds before, as the last one of the finished minute
        return None if self.dead or p is None else {"bid": p - self.gap, "ask": p, "ltp": p, "t": self.t}

    def run(self, h, m, step=5):
        end = at(h, m, 0, self.day)
        while self.t < end:
            self.t += step
            self.bot.step()
        return self.bot.s


def study(sh, price):
    """The study's loop (ms.py: run, leave with 'stay') in plain Python: sh[i] = the share up of bar i or None, price(side, i) = the option at the start of minute i."""
    last, at_, own = None, None, []
    for i, x in enumerate(sh):                       # a missing share keeps the last one for 5 minutes
        if x is not None:
            last, at_ = x, i
        own.append(last if at_ is not None and i - at_ <= 5 else None)
    out, free, armed = [], -1, {1: True, -1: True}
    for i in range(14, 331):
        if own[i] is None:
            continue
        for s in (1, -1):
            me = own[i] if s > 0 else 100 - own[i]
            if me < 70:
                armed[s] = True
                continue
            if not armed[s] or i < free or i < 15:
                continue
            armed[s] = False
            m = i + 1
            P = [price("CE" if s > 0 else "PE", k) for k in range(m, 360)]
            N = len(P)
            s25 = next((j for j, p in enumerate(P) if p <= P[0] * 0.75), N - 1)
            q = [None if x is None else x if s > 0 else 100 - x for x in own[m:m + N]]
            z = next((j for j, x in enumerate(q[1:]) if x is not None and x < 50), None)
            j = min(z + 2 if z is not None else N - 1, s25, N - 1)
            out.append((i, "CE" if s > 0 else "PE", m + j, round(P[j], 2)))
            free = m + j + 1
    return out


class Rule(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def kept(self, name):
        p = os.path.join(self.dir.name, name)
        return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []

    def test_the_share(self):
        self.assertEqual(ss.VOTES, tuple(wv.INPUTS))
        self.assertEqual([ss.share(votes(7)), ss.share(votes(2, 3)), ss.share(votes(2, 2)), ss.share({}), ss.share(None)], [(700 / 9.0, 9), (200 / 3.0, 3), (None, 2), (None, 0), (None, 0)])
        self.assertEqual(ss.share({"T": 1, "C": 1, "M": 0, "F": -1})[1], 3)           # an equal vote has no side
        self.assertEqual(ss.word({"T": 1, "C": -1, "M": 0}), "+-0......")

    def test_same_trades_as_the_study_on_random_days(self):
        r, n = random.Random(18), 0
        for _k in range(12):
            days, prices = {}, {}
            for name in ss.NAMES:
                x, v = 4.5, []
                for _i in range(376):
                    x = min(9.0, max(0.0, x + r.gauss(0, 1.1)))
                    v.append(None if r.random() < 0.06 else votes(int(round(x))))
                days[name] = v
                for s in ("CE", "PE"):
                    p, row = 100.0, []
                    for _i in range(376):
                        p = max(5.0, p * (1 + r.gauss(0, 0.03)))
                        row.append(p)
                    prices[(name, s)] = row
            with tempfile.TemporaryDirectory() as d:
                w = World(d, days, lambda nm, s, i: prices[(nm, s)][min(i, 375)])
                w.run(15, 20)
                rows = [json.loads(z) for z in open(os.path.join(d, ss.TRADES_FILE), encoding="utf-8")]
                self.assertEqual(w.bot.s["open"], {})
            for name in ss.NAMES:
                sh = [None if z is None else ss.share(z)[0] for z in days[name]]
                want = study(sh, lambda s, i: prices[(name, s)][i])
                got = [(t["i"], t["s"], ss.minute_of(t["t1"]) - ss.OPEN_M, t["out"]) for t in rows if t["n"] == name]
                self.assertEqual(got, want, name)
                n += len(want)
        self.assertGreater(n, 200)

    def test_one_trade_and_its_money(self):
        up = [votes(4)] * 30 + [votes(8)] * 60 + [votes(4)] * 300
        w = World(self.dir.name, {"NIFTY": up}, lambda n, s, i: 100.0 + 0.5 * max(0, i - 31))
        w.gap = 1.0
        s = w.run(9, 50)
        t = s["open"]["NIFTY"]
        self.assertEqual((t["st"], t["s"], t["i"], t["exp"], t["k"], t["in"], t["stop"], t["own"]), ("open", "CE", 30, "2027-01-05", 25000.0, 100.0, 75.0, 88.9))   # 2 or more days to the expiry; bought at the ask
        s = w.run(15, 20)
        self.assertEqual(s["open"], {})
        t = self.kept(ss.TRADES_FILE)[0]
        self.assertEqual((t["why"], ss.minute_of(t["t1"]) - ss.OPEN_M, t["out"], t["net"]), ("SHARE_50", 91, 129.0, 240))      # sold at the bid, Rs 25 an order
        self.assertEqual((s["tot"]["n"], s["tot"]["w"], s["tot"]["sum"], s["by"]), (1, 1, 240, {"NIFTY": [1, 1, 240]}))
        d = self.kept(ss.DAYS_FILE)
        self.assertEqual([(x["d"], x["n"], x["net"], x["by"]) for x in d], [(DAY, 1, 240, {"NIFTY": [1, 240]})])
        m = self.kept(ss.MIN_FILE % "202612")
        self.assertEqual((len(m), m[0]["t"], m[0]["v"][0], m[0]["v"][1]), (346, DAY + " 09:29", "++++-----", None))

    def test_same_side_only_after_it_was_under_70(self):
        v = [votes(8)] * 40 + [votes(4)] * 5 + [votes(8)] * 400
        w = World(self.dir.name, {"NIFTY": v}, lambda n, s, i: 100.0 if i < 60 else 60.0)       # the second trade falls by 40% and the side stays: no third one
        w.run(15, 20)
        self.assertEqual([(t["i"], t["why"]) for t in self.kept(ss.TRADES_FILE)], [(15, "SHARE_50"), (45, "STOP_25")])

    def test_ends_at_1514_and_no_purchase_after_1446(self):
        w = World(self.dir.name, {"NIFTY": [votes(5)] * 331 + [votes(9)] * 60, "BSE": [votes(5)] * 330 + [votes(9)] * 60})
        s = w.run(15, 20)
        t = self.kept(ss.TRADES_FILE)
        self.assertEqual([(x["n"], x["i"], x["why"], datetime.fromtimestamp(x["t1"], IST).strftime("%H:%M")) for x in t], [("BSE", 330, "TIME_1514", "15:14")])
        self.assertEqual(s["tot"]["n"], 1)

    def test_old_data_is_no_vote(self):
        v = [votes(8)] * 20 + [None] * 100 + [votes(3)] * 300
        w = World(self.dir.name, {"NIFTY": v})
        s = w.run(10, 30)
        self.assertEqual(s["open"]["NIFTY"]["s"], "CE")                       # nothing is read, so the trade is held; its loss limit and 15:14 still work
        self.assertNotIn("sh", s["day"]["n"]["NIFTY"])

    def test_restart_and_a_day_the_server_slept(self):
        v = {"NIFTY": [votes(8)] * 400}
        w = World(self.dir.name, v)
        w.run(10, 0)
        w.bot.save()
        a = json.dumps(w.bot.s, sort_keys=True)
        w.new()
        self.assertEqual(json.dumps(w.bot.s, sort_keys=True), a)
        w.run(10, 5)
        self.assertEqual(len(w.bot.s["open"]), 1)
        w.day, w.t = "2026-12-31", at(9, 14, 0, "2026-12-31")                 # off from 10:05 until the next morning
        w.new()
        w.v = {}
        s = w.run(9, 40)
        self.assertEqual([(t["why"], t["d"]) for t in self.kept(ss.TRADES_FILE)], [("NEXT_DAY", DAY)])
        self.assertEqual((s["open"], [x["d"] for x in self.kept(ss.DAYS_FILE)]), ({}, [DAY]))

    def test_switch_stop_button_and_no_price(self):
        v = {"NIFTY": ([votes(8)] * 3 + [votes(4)] * 7) * 40}
        w = World(self.dir.name, v)
        w.bot.set_on(False)
        w.run(9, 50)
        self.assertEqual((w.bot.s["open"], set(w.bot.s["day"]["miss"])), ({}, {"off"}))
        w.bot.set_on(True)
        w.stop = True
        w.run(10, 10)
        self.assertEqual((w.bot.s["open"], set(w.bot.s["day"]["miss"])), ({}, {"off", "held"}))
        w.stop, w.dead = False, True
        w.run(10, 30)
        self.assertEqual((w.bot.s["tot"]["n"], set(w.bot.s["day"]["miss"])), (0, {"off", "held", "noquote"}))
        self.assertTrue(all(t["st"] == "miss" for t in self.kept(ss.TRADES_FILE)))
        self.assertRaises(ValueError, w.bot.set_on, 1)

    def test_view_list_and_report(self):
        w = World(self.dir.name, {"NIFTY": [votes(8)] * 100 + [votes(2)] * 300, "BSE": [votes(1)] * 400})
        w.run(11, 0)
        v = w.bot.view()
        self.assertEqual([(r["n"], r["sh"], r["d"], (r["t"] or {}).get("s")) for r in v["rows"]],
                         [("NIFTY", 22.2, [1, 0, -50], "PE"), ("BANKNIFTY", None, [0, 0, 0], None), ("SENSEX", None, [0, 0, 0], None), ("BSE", 11.1, [0, 0, 0], "PE")])
        self.assertLess(len(json.dumps(v)), 2500)
        got = rb.collect({"side70": w.bot.s}, w.t, True)
        r = next(x for x in got["rows"] if x["no"] == 18)
        self.assertEqual((r["on"], r["op"], r["m"], r["n"], r["w"], r["d"], r["t"], len(r["pos"]), r["done"][0]["why"]), (True, 2, 2000, 1, 0, -50, -150, 2, "V"))
        self.assertEqual(rb.missing(got), [])
        lines = ss.report_lines(self.dir.name)
        self.assertEqual(lines[0], "SS|ON|12-30 10:58|NIFT P77.8 ++-------|BANK - -|SENS - -|BSE P88.9 +--------")
        self.assertTrue(lines[1].startswith("SST|from 12-30|n1 w0 -50|dd -50|run1 worst1|NIFT:1/0-50|miss -"))
        t = br.text(w.t, True, "\n".join(lines), got, [])
        for x in ("18|ON|op2", "|n1w0 d-50|", ".NIFTY 25000C 0931-1056 100>100 V -50", lines[0], lines[1], "COV|rules 19/19"):
            self.assertIn(x, t)
        self.assertEqual(ss.report_lines(os.path.join(self.dir.name, "none")), ["SS|60-70% वाला: अभी शुरू नहीं"])


class Apart(unittest.TestCase):
    """The main bot does not know the line; the line only reads the votes."""

    def test_no_shared_state(self):
        src = (ROOT / "backend" / "side_share.py").read_text(encoding="utf-8")
        for w in ("PaperEngine", "AutoBot", "auto_bot", "open_option", "requests", "urllib", "lots136", "wv_engine import"):
            self.assertNotIn(w, src)
        for f in ("auto_bot.py", "server_paper_positions.py", "wv_engine.py"):
            t = (ROOT / "backend" / f).read_text(encoding="utf-8")
            self.assertNotIn("side_share", t)
            self.assertNotIn("side70", t)

    def test_the_votes_are_the_bots_own_and_reading_them_changes_nothing(self):
        row = {"T": {"b": 3, "s": 1}, "C": {"b": 1, "s": 3}, "M": {"h30": {"b": 2, "s": 2}}, "F": {"b": 5, "s": 1}, "O": {"b": 1, "s": 4}}
        scan = {"5m": {"votes": [["VWAP", 1], ["RSI", 1], ["MACD", 1], ["ADX", 1], ["EMA", 1], ["Supertrend", 1]]}}
        t0 = at(9, 15)
        bars = [[t0 + 60 * k, 100 + k, 101 + k, 99 + k, 100 + k, 1] for k in range(60)]
        fake = types.SimpleNamespace(deps={"delta": lambda n: {"lean": -1}, "day_bars": lambda n: bars}, state={}, cfg={"enabled": True})
        for k in ("_dview", "_bx_with_d", "_wv_sx", "votes_now", "side_shut"):
            setattr(fake, k, types.MethodType(getattr(ab.AutoBot, k), fake))
        keep = json.dumps([row, scan, fake.state])
        v = fake.votes_now("NIFTY", row, scan, at(10, 15))
        self.assertEqual({k: v.get(k) for k in ("T", "C", "M", "F", "O", "D", "DT")}, {"T": 1, "C": -1, "M": 0, "F": 1, "O": -1, "D": -1, "DT": 1})
        self.assertEqual(json.dumps([row, scan, fake.state]), keep)

    def test_gateway_installer_and_backup(self):
        import importlib.util
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        for w in ('m9["ss"] = sideshare.SideShareBot(m9_base(), {"held": hold_all.on, "votes": ss_votes', 'payload["side70"] = m9["ss"].view()', '("side70", "ss")', 'm9["ss"].set_on(body.side70)', "BOTKING_SIDE70"):
            self.assertIn(w, gw)
        self.assertEqual(ab.STALE_S, 150)                                      # the limits written into ss_votes are the bot's own
        self.assertEqual(ab.LAST_BAR_MAX_S, 300)
        sh = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        for w in ("side_share.py download/compile failed", 'install -m "${_d##*:}" "$WORK/side_share.py"', "import side_share; assert", "backup_b729_patch.py"):
            self.assertIn(w, sh)
        sp = importlib.util.spec_from_file_location("b729", ROOT / "ops" / "backup_b729_patch.py")
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "side-share-min-202612.jsonl"), "w").close()
            s = m.patch("FILES = []\nPRIV = %r\n" % d + m.ANCHOR + "    pass\n")
            g = {}
            exec(compile(s, "x", "exec"), g)
            self.assertEqual([f for f, _d in g["FILES"]], ["side-share-state.json", "side-share-trades.jsonl", "side-share-days.jsonl", "hold-all.json", "side-share-min-202612.jsonl"])
            self.assertIsNone(m.patch(s))


class ShutSide(unittest.TestCase):
    """"आज CALL बंद है, वज़न शून्य": said only when decide() can truly never come out on that side."""

    def bot(self, w, now=at(10, 0)):
        f = types.SimpleNamespace(state={}, cfg={"enabled": True}, _tape_path=lambda: None)
        f._wv_weights = types.MethodType(ab.AutoBot._wv_weights, f)
        old = ab.wv_engine.weights_from
        ab.wv_engine.weights_from = lambda c: w
        try:
            got = f._wv_weights(now)
        finally:
            ab.wv_engine.weights_from = old
        return f, got

    def test_one_side_without_weight(self):
        w = {k: {"CE": 0.0, "PE": 0.5} for k in wv.INPUTS}
        f, got = self.bot(w)
        self.assertEqual(f.state["wvz"], {"d": DAY, "CE": 0, "PE": 9})
        self.assertEqual(ab.AutoBot.side_shut(f, at(10, 0)), "CE")
        r = random.Random(3)
        for _ in range(300):                                                   # whatever the votes say
            self.assertNotEqual(wv.decide({k: r.choice((1, -1, 0)) for k in wv.INPUTS}, got)[0], 1)
        self.assertIsNone(ab.AutoBot.side_shut(f, at(10, 0, day="2026-12-31")))      # yesterday's word is not today's
        f.cfg["enabled"] = False
        self.assertIsNone(ab.AutoBot.side_shut(f, at(10, 0)))

    def test_nothing_to_say(self):
        for w in ({k: {"CE": 0.1, "PE": 0.5} for k in wv.INPUTS}, {k: {"CE": 0.0, "PE": 0.0} for k in wv.INPUTS}, dict({k: {"CE": 0.0, "PE": 0.5} for k in wv.INPUTS}, T={"CE": 0.02, "PE": 0.0})):
            self.assertIsNone(ab.AutoBot.side_shut(self.bot(w)[0], at(10, 0)))        # no history on either side = every vote weighs 1
        self.assertEqual(ab.AutoBot.side_shut(self.bot({k: {"CE": 0.3, "PE": 0.0} for k in wv.INPUTS})[0], at(10, 0)), "PE")

    def test_every_trade_of_the_bot_itself_passes_the_weighted_vote(self):
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        a, b = src.index("def take_pick"), src.index("_wr = self._wv_gate(name")
        opens = [i for i in range(len(src)) if src.startswith('self.deps["open"](', i)]
        self.assertEqual(len(opens), 6)
        self.assertTrue(all(i > b or a < i < a + 9000 for i in opens))         # the board's tap is the owner's own hand, the other four stand after the vote


class Unmeasured(unittest.TestCase):
    def test_the_cause_is_kept_and_named(self):
        with tempfile.TemporaryDirectory() as d:
            g = nf.Legs(d)
            for k in range(60):
                g.missed("INFY", "hole", at(10, k))
            g.missed("INFY", "price", at(9, 30))
            g.missed("TCS", "price", at(8, 0))                                 # before the session nothing counts
            for k in range(0, 70, 5):
                g.note("NIFTY", "2027-01-05", 25000, [(25000, {"ltp": 200.0, "bid": 199.5, "ask": 200.0, "vol": 65, "t": at(10, 0) + 60 * k}, None)], 65, at(10, 0) + 60 * k)
            g.save(at(11, 30), {"NIFTY": {"buy": "2027-01-05"}})
            legs = nf.read_json(os.path.join(d, nf.LEGS_FILE))
            self.assertEqual(legs["why"], {"INFY": {"hole": 60, "price": 1}})
            doc = nf.make(at(19, 10), "2026-12-31", DAY, ["NIFTY", "INFY", "TATASTEEL"], legs, {"TATASTEEL"})
        self.assertEqual(doc["names"], ["NIFTY"])
        self.assertEqual((doc["rows"]["INFY"]["why"], doc["rows"]["INFY"]["mw"]), ("measure", "hole"))
        u = nf.unmeasured(doc, "2026-12-31")
        self.assertEqual(u, {"for": "2026-12-31", "n": [["INFY", "पास की किसी स्ट्राइक का CALL या PUT सूची में नहीं"], ["TATASTEEL", "दिन की कैंडल अधूरी"]], "all": 2, "of": 3})
        self.assertIsNone(nf.unmeasured(doc, "2027-01-01"))
        self.assertIsNone(nf.unmeasured({}, DAY))

    def test_a_list_of_before_names_no_cause(self):
        doc = {"for": "2026-12-31", "rows": {"INFY": {"exp": "2027-01-25", "why": "measure"}, "LT": {"gap": 1.0, "why": "turn"}, "NIFTY": {"gap": 0.1}}}
        self.assertEqual(nf.unmeasured(doc, "2026-12-31"), {"for": "2026-12-31", "n": [["INFY", None]], "all": 1, "of": 3})


class Words(unittest.TestCase):
    def test_home_lines(self):
        import rules_home as rh
        p = types.SimpleNamespace(GOLD="g", txt=lambda s, *a: s)
        say = lambda **r: rh.Rules.notes(types.SimpleNamespace(p=p), r)   # noqa: E731
        self.assertEqual(say(), [])
        self.assertEqual(say(shut="CE"), ["आज CALL बंद है, वज़न शून्य • सिर्फ़ मुख्य बोट में, बाकी नियम ले सकते हैं"])
        self.assertIn("आज PUT बंद है", say(shut="PE")[0])
        self.assertEqual(say(unm={"for": "2026-12-31", "n": [["INFY", None]], "all": 1, "of": 40}), ["⚠ शाम की नाप छूटी: INFY • 31 दिसं की सूची में गिनती नहीं हुई"])
        self.assertTrue(say(unm={"for": "2026-12-31", "n": [["INFY", "x y"]], "all": 1, "of": 40})[0].endswith("• कारण: x y"))
        self.assertEqual(say(unm={"for": "2026-12-31", "n": [["A", None]] * 6, "all": 40, "of": 40}), ["⚠ 31 दिसं की सूची: किसी नाम की शाम की नाप पूरी नहीं हुई"])
        self.assertIn("A, A, A, A, A, A और 3", say(unm={"for": "2026-12-31", "n": [["A", None]] * 6, "all": 9, "of": 40})[0])
        self.assertIsNone(__import__("v3_side_share").data({"side70": {"v": 2}}))
        self.assertEqual([__import__("v3_side_share").lean(x) for x in (77.8, 22.2, None)], [("CALL 78%", "CE"), ("PUT 78%", "PE"), ("–", None)])


if __name__ == "__main__":
    unittest.main()

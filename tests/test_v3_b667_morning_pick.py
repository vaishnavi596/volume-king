"""B667 (owner 23 Dec "पहले दो बनाओ"): the 09:31 morning version (paper only), its evening list, the hedge record and the record book."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import auto_bot as ab                       # noqa: E402
import morning_pick as mp                   # noqa: E402
from server_paper_positions import PaperBooks, PaperEngine   # noqa: E402

D0, D1 = "2026-12-23", "2026-12-24"        # Wednesday (data) and Thursday (trades)


def ts(day, h, m, s=0):
    return datetime.strptime(day, "%Y-%m-%d").replace(hour=h, minute=m, second=s, tzinfo=mp.IST).timestamp()


def day_bars(day, px=1000.0, vol=1000, drift=0.0, upto=375):
    out = []
    for i in range(upto):
        c = px * (1 + drift * i / 375.0)
        out.append([int(ts(day, 9, 15) + 60 * i), c, c * 1.004, c * 0.996, c, vol])
    return out


def is_day(d):
    return d.weekday() < 5 and d.date().isoformat() != "2026-12-25"


def next_day(now):
    d = mp.ist(now)
    while True:
        d += timedelta(days=1)
        if is_day(d):
            return d.date().isoformat()


def contracts(names, exps=("2026-12-29", "2027-01-28"), px=1000.0, lot=250):
    out, sid = {}, 100
    for n in names:
        for e in exps:
            for k in range(-6, 7):
                for s in ("CE", "PE"):
                    sid += 1
                    out["%s|%s|%g|%s" % (n, e, px + 20 * k, s)] = ["NSE_FNO", sid, lot]
    return out


def chain(exp="2026-12-29", prem=40.0):
    return {"expiry": exp, "metrics": {"atm_window": {"rows": [{"strike": 1000.0, "ce": {"last_price": prem}, "pe": {"last_price": prem}}]}}}


class Evening(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.base = self.dir.name
        self.names = ["N%02d" % i for i in range(12)]
        self.minute = {n: day_bars(D0, vol=1000) for n in self.names}
        self.daily = {n: [[int(ts("2026-12-%02d" % d, 0, 0)), 1000, 1000 * (1 + 0.002 * (i + 1)), 1000, 1000, 1] for d in range(1, 23)] for i, n in enumerate(self.names)}
        self.calls = []

    def job(self, **kw):
        deps = {"bars": lambda: self.minute, "daily": lambda: self.daily, "chains": lambda: {n: chain() for n in self.names}, "contracts": lambda: contracts(self.names),
                "fetch": self.fetch, "history": None, "is_day": is_day, "next_day": next_day}
        deps.update(kw)
        return mp.EveningJob(self.base, self.names, deps, sleep=lambda s: None)

    def fetch(self, name, lo, hi):
        self.calls.append((name, lo, hi))
        out = []
        d = datetime.strptime(lo, "%Y-%m-%d")
        while d.date().isoformat() <= hi:
            if d.weekday() < 5:
                out += day_bars(d.date().isoformat(), vol=1000, upto=20)
            d += timedelta(days=1)
        return out

    def test_todays_bar_comes_from_the_minutes(self):
        """The daily file ends a day behind in the evening; the list must still use today's prices."""
        d = mp.daily_with_today(self.daily["N00"], self.minute["N00"], D0)
        self.assertEqual(mp.day_of(d[-1][0]), D0)
        self.assertEqual(d[-1][5], 375 * 1000)
        self.assertEqual(mp.daily_with_today(self.daily["N00"], self.minute["N00"][:200], D0), self.daily["N00"])   # half a day is no day
        self.assertEqual(len(mp.daily_with_today(d, self.minute["N00"], D0)), len(d))

    def test_when_the_list_is_due(self):
        j = self.job()
        self.assertIsNone(j.days_for(ts(D0, 11, 0)))
        self.assertIsNone(j.days_for(ts(D0, 18, 59)))
        self.assertEqual(j.days_for(ts(D0, 19, 10)), (D0, D1))
        self.assertEqual(j.days_for(ts(D1, 1, 0)), (D0, D1))
        self.assertIsNone(j.days_for(ts(D1, 8, 58)))
        self.assertEqual(j.days_for(ts("2026-12-25", 12, 0)), (D1, "2026-12-28"))   # holiday
        self.assertEqual(j.days_for(ts("2026-12-27", 12, 0)), (D1, "2026-12-28"))

    def test_list_is_built_once_and_frozen(self):
        j = self.job()
        doc = j.turn(ts(D0, 19, 10))
        self.assertEqual((doc["for"], doc["data"], doc["n"]), (D1, D0, [12, 12, 12]))
        self.assertEqual(doc["top"], ["N11", "N10", "N09", "N08", "N07"])
        self.assertNotIn("side", json.dumps(doc))                 # no CALL / PUT in the evening
        self.assertEqual(doc["rows"]["N00"]["v16"], 16000)
        self.assertEqual(len(self.calls), 12 * 6)                 # history topped up once
        self.assertIsNone(j.turn(ts(D0, 20, 0)))
        self.assertTrue(os.path.exists(os.path.join(self.base, "morning-ready-%s.json" % D1)))
        self.assertFalse(mp.freeze_ready(self.base, dict(doc, made=1), ts(D0, 21, 0)))
        self.assertFalse(mp.freeze_ready(self.base, dict(doc, **{"for": D0}), ts(D0, 21, 0)))   # a day that is over gets no list

    def test_reasons_out(self):
        self.minute["N01"] = self.minute["N01"][:5]
        ch = {n: chain() for n in self.names}
        ch["N02"], ch["N03"] = chain(prem=400.0), chain(prem=4.0)
        with open(os.path.join(self.base, mp.SPREAD_FILE), "w") as fh:
            json.dump({"day": D0, "names": {"N04": [3.1, 50], "N05": [0.4, 50]}}, fh)
        r = self.job(chains=lambda: ch).turn(ts(D0, 19, 10))["rows"]
        self.assertIn("bars", r["N01"]["why"])
        self.assertEqual((r["N02"]["why"], r["N03"]["why"], r["N04"]["why"], r["N05"]["ok"]), (["costly"], ["cheap"], ["spread"], True))

    def test_next_month_near_expiry(self):
        e = ["2026-12-29", "2027-01-28"]
        self.assertEqual(mp.pick_expiry(e, D1), "2026-12-29")
        self.assertEqual(mp.pick_expiry(e, "2026-12-28"), "2027-01-28")
        self.assertEqual(mp.pick_expiry(["2026-12-29"], "2026-12-28"), "2026-12-29")
        c, est = mp.lot_cost(1000, mp.contracts_of(contracts(["A"]), ["A"])["A"], "2027-01-28", chain(), "2026-12-28")
        self.assertTrue(est and c > 40 * 250)

    def test_report_card_uses_the_frozen_list_only(self):
        doc = self.job().turn(ts(D0, 19, 10))
        nxt = {n: day_bars(D1) for n in self.names}
        got = mp.score_day(self.base, D1, self.daily, nxt)
        self.assertEqual(len(got), 2)
        p = os.path.join(self.base, "morning-ready-2026-12-28.json")
        with open(p, "w") as fh:
            json.dump(dict(doc, **{"for": "2026-12-28", "made": ts("2026-12-28", 9, 20)}), fh)   # made after the open: not judged
        self.assertIsNone(mp.score_day(self.base, "2026-12-28", self.daily, nxt))


class Market:
    """A tiny live feed for the morning tests."""

    def __init__(self, base, names):
        self.now, self.names, self.con = ts(D1, 9, 0), names, contracts(names)
        self.stock = {n: {"ltp": 1000.0, "vol": 0, "open": 1000.0} for n in names}
        self.q, self.wants = {}, set()
        self.paper = PaperEngine(clock=lambda: self.now)
        self.m9book = PaperEngine(clock=lambda: self.now)
        self.books = PaperBooks(self.paper, self.m9book)
        self.paper.quote_fn = self.m9book.quote_fn = self.quote
        self.bot = mp.MorningBot(base, {
            "stock": lambda n: dict(self.stock[n], t=self.now) if n in self.stock else None, "chain": lambda n: {e: sorted(k) for e, k in mp.contracts_of(self.con, [n])[n].items()},
            "contract": lambda n, e, k, s: dict(zip(("seg", "sid", "lot"), self.con["%s|%s|%g|%s" % (n, e, k, s)])) if "%s|%s|%g|%s" % (n, e, k, s) in self.con else None,
            "quote": self.quote, "want": lambda a, b: self.wants.add(b), "alive": lambda t: True, "trading_day": lambda t: True, "open": self.open,
            "position": lambda i: next((dict(p) for p in self.paper.positions if p["id"] == i), None), "close": self.paper.close, "index": lambda n: 0.25, "vix": lambda: {"ltp": 11.0},
            "duel": lambda: {"since": D1, "o": {"n": 3, "tn": 9, "tnet": -40}, "r": {"n": 2}}}, clock=lambda: self.now)

    def quote(self, seg, sid):
        q = self.q.get(sid, (40.0, 40.2))
        return {"bid": q[0], "ask": q[1], "ltp": q[2] if len(q) > 2 else q[1], "t": self.now} if q else None

    def open(self, n, exp, k, s, c, entry, stop, ba):
        pos = self.paper.open_option("%s %g %s %s" % (n, k, s, datetime.strptime(exp, "%Y-%m-%d").strftime("%d%b%y")), {"seg": c["seg"], "sid": c["sid"]}, c["lot"], 1, entry, stop, None)
        self.paper.set_carry(pos["id"], False)
        self.paper.mark(pos["id"], src=mp.SRC, at_bid=True, ba=ba)
        return pos

    def at(self, h, m, s=0):
        self.now = ts(D1, h, m, s)
        self.paper.observe({k: self.quote(*v)["ltp"] for k, v in self.paper.open_instruments().items() if self.quote(*v)})
        self.bot.step()

    def trade(self, n):
        return next(t for t in self.bot.s["day"]["trades"] if t["n"] == n)


class Morning(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.names = ["N%02d" % i for i in range(12)]
        rows = {n: {"ok": True, "why": [], "v16": 10000, "rng": 2.0} for n in self.names}
        rows["N11"] = {"ok": False, "why": ["costly"], "v16": 10000}
        mp.write_json(os.path.join(self.dir.name, mp.READY_FILE), {"v": 1, "for": D1, "data": D0, "made": ts(D0, 19, 10), "rows": rows, "top": self.names[:5], "n": [12, 12, 11], "whole": True})
        self.m = Market(self.dir.name, self.names)

    def move(self, n, x, pct):
        self.m.stock[n].update(vol=int(10000 * x), ltp=1000.0 * (1 + pct / 100.0))

    def to_0931(self):
        for h, mi in ((9, 5), (9, 10), (9, 15), (9, 21), (9, 28), (9, 30)):
            self.m.at(h, mi)
        self.assertEqual(self.m.bot.s["day"]["st"], "wait")
        self.m.at(9, 31, 1)

    def test_none_above_three_times_means_no_trade(self):
        for n in self.names:
            self.move(n, 2.9, 1.0)
        self.to_0931()
        self.assertEqual(self.m.bot.s["day"]["st"], "none")
        self.assertEqual(self.m.paper.positions, [])

    def test_pick_enter_at_ask_and_close_1514_at_bid(self):
        self.move("N03", 4.0, 1.5)
        self.move("N04", 3.5, -0.8)
        self.move("N11", 9.0, 3.0)           # not ready: only a record
        self.to_0931()
        self.m.at(9, 31, 5)
        t, u, r = self.m.trade("N03"), self.m.trade("N04"), self.m.trade("N11")
        self.assertEqual((t["s"], u["s"], r["s"]), ("CE", "PE", "CE"))
        self.assertEqual((t["in"], t["k"], t["stop"]), (40.2, 1020.0, 30.15))
        self.assertEqual(t["h"]["k"], 1060.0)                  # two strikes further out
        self.assertEqual(self.m.trade("N04")["h"]["k"], 960.0)
        self.assertTrue(t["id"] and u["id"] and not r.get("id") and r["miss"] == "costly")
        self.assertEqual(len(self.m.paper.open_positions()), 2)
        self.assertEqual(t["h"]["in"], 40.0)
        self.m.q[t["sid"]], self.m.q[t["h"]["sid"]] = (50.0, 50.4), (45.0, 45.2)
        self.m.at(12, 0)
        self.m.at(15, 13, 59)
        self.assertEqual(t["st"], "open")
        self.m.at(15, 14, 1)
        self.assertEqual((t["st"], t["out"], t["why"]), ("out", 50.0, "TIME_1514"))
        self.assertEqual(t["net"], round((50.0 - 40.2) * 250 - 50))
        self.assertEqual(t["h"]["net"], round((50.0 - 40.2) * 250 - 50 - (45.2 - 40.0) * 250 - 50))
        self.assertEqual(self.m.paper.open_positions(), [])
        self.m.at(15, 15, 5)
        self.assertEqual(self.m.bot.s["day"]["st"], "done")
        tot = self.m.bot.totals()
        self.assertEqual((tot["m"]["n"], tot["rec"]["n"], tot["buy"]["n"], tot["hedge"]["n"]), (2, 1, 2, 2))
        with open(os.path.join(self.dir.name, mp.DAYS_FILE), encoding="utf-8") as fh:
            row = json.loads(fh.readline())
        self.assertEqual(len(row["rows"]), 12)
        self.assertIn("end", row["rows"]["N00"])
        self.assertTrue(any(l.startswith("M9T|N03") for l in mp.report_lines(self.dir.name, self.m.now)))

    def test_stop_is_booked_at_the_bid_and_waiting_is_followed(self):
        self.move("N03", 4.0, 1.5)
        self.to_0931()
        t = self.m.trade("N03")
        self.m.q[t["sid"]] = (29.0, 29.6, 29.5)
        self.m.at(10, 30)
        self.assertEqual((t["st"], t["why"], t["out"]), ("out", "STOP_LOSS", 29.0))
        self.assertNotIn("hold", t)
        self.m.q[t["sid"]] = (60.0, 60.2)
        self.m.at(15, 14, 2)
        self.assertEqual(t["hold"][0], round((60.0 - 40.2) * 250 - 50))
        self.assertEqual(len(self.m.bot.s["closed"]), 1)

    def test_second_try_after_a_stop_is_only_a_record(self):
        self.move("N03", 4.0, 1.5)
        self.to_0931()
        t = self.m.trade("N03")
        self.m.q[t["sid"]] = (29.0, 29.6, 29.5)
        self.m.at(10, 30)
        self.move("N03", 5.0, -0.5)               # by then the share is under its open
        self.m.at(10, 34, 50)
        self.assertEqual(len(self.m.bot.s["day"]["trades"]), 1)
        self.m.at(10, 35, 1)
        self.m.at(10, 35, 2)
        two = self.m.bot.s["day"]["trades"][1]
        self.assertEqual((two["n"], two["s"], two["two"], two["st"], two.get("id"), two["in"], two["stop"]), ("N03", "PE", 1, "open", None, 40.2, 30.15))
        self.assertEqual(len(self.m.paper.positions), 1)                     # nothing more in the paper book
        self.m.q[two["sid"]] = (20.0, 20.2)
        self.m.at(11, 0)
        self.assertEqual(two["why"], "STOP_LOSS")
        self.m.at(11, 30)
        self.m.at(15, 14, 1)
        self.assertEqual(len(self.m.bot.s["day"]["trades"]), 2)               # never a third
        tot = self.m.bot.totals()
        self.assertEqual((tot["m"]["n"], tot["two"]["n"], tot["rec"]["n"], self.m.bot.check()["n"]), (1, 1, 0, 1))
        self.assertIn("स्टॉप के बाद दूसरा n1", mp.report_lines(self.dir.name, self.m.now)[-1])
        self.m.at(15, 15, 5)
        self.assertEqual(self.m.bot.s["day"]["st"], "done")

    def test_no_second_try_after_1430_or_after_a_record(self):
        self.move("N03", 4.0, 1.5)
        self.move("N11", 9.0, 3.0)
        self.to_0931()
        self.m.at(9, 31, 5)
        r = self.m.trade("N11")
        self.m.q[r["sid"]] = (20.0, 20.2)
        self.m.at(10, 0)
        self.m.at(10, 10)
        self.assertEqual(len(self.m.bot.s["day"]["trades"]), 2)
        t = self.m.trade("N03")
        self.m.q[t["sid"]] = (29.0, 29.6, 29.5)
        self.m.at(14, 26)
        self.m.at(14, 31, 5)
        self.m.at(14, 40)
        self.assertEqual(len(self.m.bot.s["day"]["trades"]), 2)

    def test_five_at_most_three_a_side(self):
        for i, n in enumerate(self.names[:9]):
            self.move(n, 5.0, (3.0 - i * 0.1) if i < 6 else -(1.0 + i * 0.1))
        self.to_0931()
        why = {t["n"]: t["miss"] for t in self.m.bot.s["day"]["trades"]}
        self.assertEqual([n for n in self.names[:9] if why[n] is None], ["N00", "N01", "N02", "N07", "N08"])
        self.assertEqual((why["N03"], why["N06"]), ("side", "max"))
        self.assertEqual(len(self.m.paper.open_positions()), 5)

    def test_wide_gap_is_not_traded(self):
        self.move("N03", 4.0, 1.5)
        sid = self.m.con["N03|2026-12-29|1020|CE"][1]
        self.m.q[sid] = (39.0, 40.0)
        self.to_0931()
        self.assertEqual(self.m.trade("N03")["st"], "try")
        self.m.at(9, 37)
        t = self.m.trade("N03")
        self.assertEqual((t["st"], t["miss"], t.get("id")), ("open", "spread", None))

    def test_owner_removes_a_name(self):
        self.m.now = ts(D0, 21, 0)
        self.assertEqual(self.m.bot.set_skip("N03", True), ["N03"])
        self.move("N03", 4.0, 1.5)
        self.to_0931()
        self.assertEqual(self.m.trade("N03")["miss"], "skip")
        with self.assertRaises(ValueError):
            self.m.bot.set_skip("N04", True)

    def test_late_look_scales_the_volume_and_too_late_is_no_trade(self):
        self.move("N03", 3.3, 1.5)                 # 3.3 x in 18 minutes is under 3 x in 16
        self.m.at(9, 33, 0)
        self.assertEqual(self.m.bot.s["day"]["st"], "none")
        m2 = Market(self.dir.name, self.names)
        m2.bot.s["day"] = {}
        m2.stock = {}
        m2.at(9, 33)
        self.assertEqual(m2.bot.s["day"]["st"], "wait")
        m2.at(9, 35)
        self.assertEqual(m2.bot.s["day"]["st"], "nodata")

    def test_old_list_gives_no_trade(self):
        d = mp.read_json(os.path.join(self.dir.name, mp.READY_FILE))
        mp.write_json(os.path.join(self.dir.name, mp.READY_FILE), dict(d, **{"for": D0}))
        self.move("N03", 4.0, 1.5)
        self.m.bot.ready_mt = None
        self.to_0931()
        self.assertEqual(self.m.bot.s["day"]["st"], "noready")

    def test_restart_in_the_day_keeps_the_trades(self):
        self.move("N03", 4.0, 1.5)
        self.to_0931()
        b = self.m.bot
        again = mp.MorningBot(self.dir.name, b.deps, clock=b.clock)
        self.assertEqual(again.s["day"]["st"], "picked")
        again.step()
        self.assertEqual(len(self.m.paper.open_positions()), 1)

    def test_preopen_volume_is_taken_off(self):
        self.m.stock["N03"].update(vol=4000)
        self.m.at(9, 10)
        self.move("N03", 3.3, 1.5)
        self.m.at(9, 31, 1)
        self.assertEqual(self.m.bot.s["day"]["rows"]["N03"]["x"], 2.9)

    def test_view_is_plain_json(self):
        self.move("N03", 4.0, 1.5)
        self.to_0931()
        v = self.m.bot.view()
        self.assertEqual(v["picks"][0]["n"], "N03")
        self.assertEqual(v["ready"]["n"], [12, 12, 11])
        self.assertEqual(v["idx"][0], ["NIFTY", 0.25])
        self.assertEqual((v["both"]["m"]["n"], v["both"]["m"]["open"], v["both"]["o"]["tnet"], v["both"]["r"]["n"]), (1, 1, -40, 2))
        self.assertLess(len(json.dumps(v)), 20000)

    def test_sixty_bad_trades_stop_new_ones(self):
        self.m.bot.s["closed"] = [{"d": D0, "real": True, "in": 40.0, "lot": 250, "net": -900, "cost": 90, "low": -900}] * 60
        self.assertTrue(self.m.bot.check()["paused"])
        self.assertEqual(mp.choose({"A": {"x": 5, "mv": 1.0}}, {"rows": {"A": {"ok": True}}}, (), True), [("A", "CE", "paused")])


class Books(unittest.TestCase):
    def test_two_books(self):
        a, b = PaperEngine(clock=lambda: ts(D1, 10, 0)), PaperEngine(clock=lambda: ts(D1, 10, 0))
        bk = PaperBooks(a, b)
        p = a.open_option("NIFTY 24500 CE 29Dec26", {"seg": "NSE_FNO", "sid": 1}, 65, 1, 100, 90, 110)
        q = b.open_option("BSE 2500 PE 29Dec26", {"seg": "NSE_FNO", "sid": 2}, 375, 1, 50, 45, 55)
        self.assertIs(bk.of(p["id"]), a)
        self.assertIs(bk.of(q["id"]), b)
        self.assertEqual(set(bk.open_symbols()), {"NIFTY 24500 CE 29Dec26", "BSE 2500 PE 29Dec26"})
        got = bk.observe({"NIFTY 24500 CE 29Dec26": 89, "BSE 2500 PE 29Dec26": 44})
        self.assertEqual([x["symbol"] for x in got], ["NIFTY 24500 CE 29Dec26"])   # only the paper book's closes are reported
        self.assertEqual(b.positions[0]["status"], "CLOSED")
        self.assertEqual(a.report(1)["days"][0]["trades"] if a.report(1).get("days") else 1, 1)

    def test_gap_is_recorded_on_every_option_trade(self):
        e = PaperEngine(clock=lambda: ts(D1, 10, 0))
        e.quote_fn = lambda seg, sid: {"bid": 99.0, "ask": 101.0, "ltp": 100, "t": ts(D1, 10, 0)}
        p = e.open_option("NIFTY 24500 CE 29Dec26", {"seg": "NSE_FNO", "sid": 1}, 65, 1, 100, 90, 110)
        e.close(p["id"], 105)
        o = e.orders(D1)["orders"][0]
        self.assertEqual((o["ba"], o["ba_out"], o["spread_cost"]), ([99.0, 101.0], [99.0, 101.0], 130.0))
        self.assertEqual(o["net_pnl"], 275.0)                      # the booked result itself does not change


class HonestNightCard(unittest.TestCase):
    def test_a_day_that_was_over_when_the_list_was_made_is_not_judged(self):
        daily = {n: [[ts("2026-12-21", 0, 0), 100, 102, 99, 100], [ts("2026-12-22", 0, 0), 100, 110, 99, 100]] for n in ("A", "B")}
        prev = {"day": "2026-12-21", "A": ["A"], "at": ts("2026-12-22", 21, 40)}
        self.assertIsNone(ab.night_eval(prev, daily, []))
        self.assertEqual(ab.night_eval(dict(prev, at=ts("2026-12-21", 21, 40)), daily, [])["day"], "2026-12-22")


if __name__ == "__main__":
    unittest.main()

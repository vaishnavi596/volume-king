"""B688 (owner 24 Dec 23:14 "हाँ, बनाकर भेज दो"): the five a day come from every share with clean data; the live price of the option decides, not the evening's guess.

REAL holds real closing prices of Friday 25 Sep 2026 (NSE's own closing file): the September options had two trading days left, so Monday's trades were in the
October ones - the same place in the month as 24 / 28 Dec 2026 and January."""
import json
import os
import sys
import tempfile
import unittest

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import test_v3_b667_morning_pick as M   # noqa: E402
import test_v3_b667_phone_page as P     # noqa: E402
import test_v3_b675_five_a_day as F     # noqa: E402

mp, ts = M.mp, M.ts
FRI, MON, NEAR, NEXT = "2026-09-25", "2026-09-28", "2026-09-29", "2026-10-27"
# name, share price, nearest strike, strike step, lot, October CALL, October PUT, September CALL, September PUT
REAL = (
    ("ADANIENT", 2916.47, 2900, 50, 309, 109.3, 77.85, 35.2, 16),
    ("ADANIPORTS", 1787.96, 1780, 20, 475, 49.6, 32.55, 14.6, 5.75),
    ("APOLLOHOSP", 8889, 8900, 100, 125, 188.4, 164, 37.8, 59.65),
    ("AXISBANK", 1222.39, 1220, 20, 625, 37.1, 29.85, 9.15, 10.05),
    ("BAJAJ-AUTO", 11281.2, 11300, 100, 75, 289, 215.25, 60.75, 42),
    ("BAJAJFINSV", 1770.99, 1780, 20, 300, 44.65, 42.95, 9.15, 16.8),
    ("BAJFINANCE", 996.86, 1000, 10, 750, 27.65, 27.35, 5, 10),
    ("BEL", 393.51, 395, 5, 1425, 9.7, 9.65, 1.65, 4.1),
    ("BHARTIARTL", 1785.4, 1780, 20, 475, 43.35, 21.5, 16.1, 6.55),
    ("BSE", 3191.5, 3200, 100, 200, 121.3, 132.35, 26.1, 38.75),
    ("DIVISLAB", 9619.34, 9600, 100, 100, 332.5, 259.45, 74.2, 60.95),
    ("DRREDDY", 1201, 1200, 10, 625, 31.35, 33.35, 9.55, 6.65),
    ("EICHERMOT", 7359.91, 7400, 100, 100, 173.05, 159.15, 23.65, 60.1),
    ("ETERNAL", 335, 335, 5, 2425, 12.55, 11.25, 2.25, 2.35),
    ("HCLTECH", 1258.13, 1260, 10, 400, 42.3, 48.35, 11.8, 9.15),
    ("HDFCBANK", 735.61, 740, 10, 650, 20.05, 20.25, 4.35, 8.8),
    ("HDFCLIFE", 530.99, 530, 5, 1100, 17.25, 14.2, 5.9, 5.55),
    ("HINDALCO", 977, 980, 20, 700, 27.15, 24.15, 5.2, 9.1),
    ("ICICIBANK", 1326.8, 1330, 10, 700, 33.4, 28.1, 6.55, 8.8),
    ("INDIGO", 4939.96, 4900, 100, 150, 183.5, 111.3, 61.2, 15.9),
    ("INDUSINDBK", 912.2, 910, 10, 700, 34.2, 24.35, 10.4, 6.35),
    ("INFY", 1000.29, 1000, 20, 400, 41.7, 35.2, 8.85, 8.3),
    ("JIOFIN", 227, 227.5, 2.5, 2350, 7.33, 6.22, 1.85, 1.97),
    ("KOTAKBANK", 404, 405, 5, 2000, 10.45, 10.15, 2.2, 4.3),
    ("LT", 3876.21, 3900, 50, 175, 86.1, 80.6, 21, 38.75),
    ("M&M", 3034.99, 3050, 50, 200, 83.95, 78.95, 15.65, 28.15),
    ("MARUTI", 12065.1, 12100, 100, 50, 324.6, 266.1, 58.2, 74.9),
    ("MAXHEALTH", 1014, 1010, 10, 525, 30.1, 50.35, 11.45, 7.2),
    ("RELIANCE", 1226, 1230, 10, 500, 32.15, 27.65, 5.95, 9.2),
    ("SBIN", 983, 980, 10, 750, 24.75, 16.6, 6.2, 4.4),
    ("SHRIRAMFIN", 994.15, 1000, 20, 825, 31.6, 32.7, 5.4, 12.8),
    ("TATACONSUM", 983.19, 980, 10, 550, 28.45, 18.1, 8.85, 4.45),
    ("TCS", 2082.31, 2080, 20, 225, 74.4, 70.1, 21.6, 16.2),
    ("TECHM", 1547.82, 1540, 20, 600, 55.05, 47.45, 20.8, 6.75),
    ("TITAN", 4883.98, 4900, 50, 175, 105.95, 110.35, 10.65, 38.3),
    ("TMPV", 290.45, 290, 5, 1600, 11.1, 8.7, 2.8, 2),
)
R = {r[0]: r[1:] for r in REAL}
NAMES = [r[0] for r in REAL]


def contracts():
    out, sid = {}, 1000
    for n, (_u, k, step, lot, *_p) in R.items():
        for e in (NEAR, NEXT):
            for i in range(-6, 7):
                for s in ("CE", "PE"):
                    sid += 1
                    out["%s|%s|%g|%s" % (n, e, k + step * i, s)] = ["NSE_FNO", sid, lot]
    return out


def chains():
    return {n: {"expiry": NEAR, "metrics": {"atm_window": {"rows": [{"strike": v[1], "ce": {"last_price": v[6]}, "pe": {"last_price": v[7]}}]}}} for n, v in R.items()}


def ready(gaps):
    """The evening list of 25 Sep for 28 Sep, made by the real code."""
    minute = {n: M.day_bars(FRI, px=R[n][0]) for n in NAMES}
    vols = {n: {"2026-08-%02d" % d: 10000 for d in range(1, 26)} for n in NAMES}
    daily = {n: [[int(ts("2026-09-%02d" % d, 0, 0)), R[n][0], R[n][0] * (1.01 + i / 1e4), R[n][0], R[n][0], 1] for d in range(10, 25)] for i, n in enumerate(NAMES)}
    return mp.build_ready(ts(FRI, 19, 10), MON, FRI, NAMES, daily, minute, vols, chains(), contracts(), {n: [g, 300] for n, g in gaps.items()})


class Live(F.Two):
    """Monday morning: real October prices, a gap for each option as the test sets it."""

    def __init__(self, base):
        F.Two.__init__(self, base, NAMES)
        self.con, self.gap, self.asks, self.legs = contracts(), {}, {}, {}
        for n, v in R.items():
            for s, px in (("CE", v[4]), ("PE", v[5])):
                self.legs[self.con["%s|%s|%g|%s" % (n, NEXT, v[1], s)][1]] = (n, px)
        self.stock = {n: {"ltp": R[n][0], "vol": 0, "open": R[n][0]} for n in NAMES}

    def quote(self, seg, sid):
        n, px = self.legs.get(sid, (None, 5.0))
        g = self.gap.get(n, 0.6)
        if g is None:
            return None
        ask = self.asks.get(n, px * (1 + g / 200.0))
        return {"bid": px * (1 - g / 200.0), "ask": ask, "ltp": px, "t": self.now}

    def at(self, h, m, s=0):
        self.now = ts(MON, h, m, s)
        self.books.observe({k: self.quote(*v)["ltp"] for k, v in self.books.open_instruments().items() if self.quote(*v)})
        self.bot.step()
        self.five.step()


class AllShares(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.base = self.dir.name
        self.doc = ready({n: (1.4, 2.1, 2.7, 3.4)[i % 4] for i, n in enumerate(NAMES)})      # September gaps of the Friday, as wide as those of 24 Dec
        mp.write_json(os.path.join(self.base, mp.READY_FILE), self.doc)
        self.m = Live(self.base)
        self.order = ["BSE", "TECHM", "ADANIENT", "KOTAKBANK", "BEL", "TCS", "SHRIRAMFIN", "LT", "INFY", "ETERNAL", "SBIN", "TITAN"]
        for i, n in enumerate(NAMES):
            x = 2.8 - 0.1 * self.order.index(n) if n in self.order else 0.3 + 0.01 * i
            self.m.stock[n].update(vol=int(round(10000 * x)), ltp=R[n][0] * (1.0002 if i % 2 else 0.9998))

    def upto(self, h, mi):
        """Every 10 seconds from 09:30:50."""
        for a, b in ((9, 5), (9, 10), (9, 15), (9, 21), (9, 28), (9, 30)):
            self.m.at(a, b)
        t = ts(MON, 9, 31, 1)
        while t <= ts(MON, h, mi):
            d = mp.ist(t)
            self.m.at(d.hour, d.minute, d.second)
            t += 10

    def trades(self):
        return self.m.five.s["day"]["trades"]

    def test_the_five_are_the_top_volumes_of_all_shares(self):
        self.assertEqual((self.doc["n"][0], self.doc["n"][1]), (36, 36))
        self.assertLess(self.doc["n"][2], 12)                             # the evening's marks leave a handful, as on 24 Dec
        self.upto(9, 31)
        self.upto(9, 32)
        self.assertEqual(self.m.got(), self.order[:5])
        self.assertTrue(all(t["exp"] == NEXT and t["gap0"] <= 1.0 for t in self.trades()))
        self.assertEqual([t["money"] for t in self.trades()][1], int(self.m.quote("", self.trades()[1]["sid"])["ask"] * 600))
        self.assertGreater(max(t["money"] for t in self.trades()), 25000)     # more than the 3-times rule may pay
        self.assertTrue(all(t["money"] <= 40000 for t in self.trades()))
        self.assertEqual(self.m.five.s["day"]["left"], [])

    def test_a_gap_up_to_2_percent_is_taken_only_at_the_end_of_the_wait(self):
        self.m.gap = {n: 1.7 for n in NAMES}
        self.upto(9, 32)
        self.assertEqual(self.m.got(), [])
        self.upto(9, 33)
        self.m.at(9, 33, 1)
        self.assertEqual(self.m.got(), self.order[:5])
        self.assertEqual({t["gap0"] for t in self.trades()}, {1.7})        # written down with the trade
        self.m.at(15, 14, 1)
        self.m.at(15, 15, 5)
        self.assertEqual({x["gap"] for x in self.m.five.s["closed"]}, {1.7})
        with open(os.path.join(self.base, "top5-days.jsonl"), encoding="utf-8") as fh:
            self.assertEqual({t["gap0"] for t in json.loads(fh.readline())["trades"]}, {1.7})
        self.assertIn("फ़र्क़ 1.7%", "\n".join(mp.five_lines(self.base)))

    def test_a_narrow_gap_that_comes_during_the_wait_is_taken_at_once(self):
        self.m.gap = {"BSE": 1.7}
        self.upto(9, 32)
        self.assertEqual(self.m.got(), self.order[1:5])
        self.m.gap = {}
        self.m.at(9, 32, 5)
        self.assertEqual(self.m.got(), self.order[:5])

    def test_a_lot_above_40000_makes_room_and_a_far_off_ask_is_no_price(self):
        self.m.legs = {k: (n, 210.0 if n == "BSE" else px) for k, (n, px) in self.m.legs.items()}     # BSE: 200 x 210 = 42,000
        self.m.asks = {"BEL": 40.0}                                       # nobody sells BEL yet: 1425 x 40 is no lot price
        self.m.at(9, 28)
        self.upto(9, 32)
        self.assertEqual(self.m.got(), ["TECHM", "ADANIENT", "KOTAKBANK", "TCS"])
        self.assertEqual(self.m.five.block()["miss"], [["BSE", "लॉट महँगा"]])
        self.m.asks = {}
        self.m.at(9, 32, 5)
        self.assertEqual(sorted(self.m.got()), sorted(["TECHM", "ADANIENT", "KOTAKBANK", "BEL", "TCS"]))

    def test_a_day_with_fewer_than_five(self):
        """Only three options in all have a usable gap: three trades, the reason of every other name kept, nothing bought after 09:38."""
        good = ["TECHM", "SBIN", "MARUTI"]
        self.m.gap = {n: 0.8 if n in good else None if n == "LT" else 3.5 for n in NAMES}
        self.upto(9, 45)
        self.assertEqual(self.m.got()[:2], ["TECHM", "SBIN"])
        self.assertEqual(sorted(self.m.got()), sorted(good))
        self.assertTrue(all(t["t0"] < ts(MON, 9, 40) for t in self.trades() if t.get("id")))
        self.assertFalse(any(t["st"] == "try" for t in self.trades()))
        self.assertEqual({t["miss"] for t in self.trades() if t["st"] == "miss"}, {"spread", "noquote"})
        self.assertGreater(len(self.trades()), 20)                        # many names looked at, not only the first ones
        b = self.m.five.block()
        v = dict(P.V, five=b)
        t = P.page().home(v, MON, {"go_watch": None, "ask_skip": None, "ask_close": None}).text()
        self.assertIn("आज 5 की जगह %d सौदे" % len(self.m.got()), t)
        self.assertIn("BSE नहीं लिया, अगला नाम देखा: ख़रीद-बिक्री का फ़र्क़ बड़ा", t)
        self.assertIn("नाम भी नहीं लिए", t)

    def test_the_3_times_rule_keeps_its_own_limits(self):
        self.m.stock["TECHM"]["vol"] = 41000
        self.upto(9, 32)
        t3 = self.m.trade("TECHM")
        self.assertEqual((t3.get("id"), t3["miss"] in ("costly", "spread")), (None, True))
        self.assertEqual(self.m.got()[0], "TECHM")
        self.assertEqual((self.m.bot.lot_max, self.m.bot.gap_last, self.m.five.lot_max, self.m.five.gap_last), (25000.0, 1.0, 40000.0, 2.0))

    def test_nothing_is_asked_of_dhan_only_the_live_feed_follows_more_options(self):
        """Every price comes from the feed that is open anyway; the options of the ten likeliest names (and their hedge legs) are asked for before 09:31."""
        for a, b in ((9, 10), (9, 15), (9, 28)):
            self.m.at(a, b)
        first = {t["sid"] for t in ({"n": n, "s": "CE" if self.m.stock[n]["ltp"] > self.m.stock[n]["open"] else "PE"} for n in self.order[:10]) if self.m.five._legs(t, R[t["n"]][0], MON)}
        self.m.wants.clear()
        self.m.five.want_at = 0
        self.m.at(9, 30, 0)
        self.assertTrue(first <= self.m.wants)
        self.upto(9, 31)
        self.assertFalse({"fetch", "post", "get"} & set(self.m.five.deps))
        self.assertLessEqual(len(self.m.wants), 60)                       # one feed connection may follow 5,000
        self.assertTrue({t["sid"] for t in self.trades()} <= self.m.wants)

    def test_no_clean_data_no_option_and_a_name_taken_off_stay_out(self):
        self.doc["rows"]["BSE"].update(ok=False, why=["day", "costly"])
        self.doc["rows"]["TECHM"].update(ok=False, why=["contract"])
        mp.write_json(os.path.join(self.base, mp.READY_FILE), self.doc)
        self.m.now = ts(FRI, 21, 0)
        self.m.bot.set_skip("ADANIENT", True)
        self.upto(9, 32)
        self.assertEqual(self.m.got(), ["KOTAKBANK", "BEL", "TCS", "SHRIRAMFIN", "LT"])
        self.assertEqual({n: w for n, _x, w in self.m.five.s["day"]["left"]}, {"BSE": "day", "TECHM": "contract", "ADANIENT": "skip"})
        self.assertEqual(len(self.m.bot.view()["ready"]["all"]), 34)

    def test_the_phone_says_the_five_come_from_all(self):
        self.m.now = ts(FRI, 21, 0)
        v = self.m.bot.view()
        v = dict(P.V, five=v["five"], ready=v["ready"], at=v["at"])
        t = P.page().home(v, FRI, {"go_watch": None, "ask_skip": None, "ask_close": None}).text()
        for s in ("सभी 36 शेयरों में से 5", "इनमें से चुनाव", "बाकी 31 शेयर, ये भी चुने जा सकते हैं", "1 लॉट ₹40,000 तक", "पहले 1% तक, 2 मिनट में न मिले तो 2% तक, नहीं तो अगला नाम",
                  "शाम के निशान, सिर्फ़ 3 गुना वाले नियम के लिए"):
            self.assertIn(s, t)
        for s in ("क्यों बाहर रहे", "ऑप्शन ठीक"):
            self.assertNotIn(s, t)
        old = dict(v, five={k: x for k, x in v["five"].items() if k != "all"})      # a server before B688: the page stays as it was
        t = P.page().home(old, FRI, {"go_watch": None, "ask_skip": None, "ask_close": None}).text()
        self.assertIn("क्यों बाहर रहे", t)
        self.assertNotIn("सभी 36", t)


class LotGuess(unittest.TestCase):
    def cost(self, n, data=FRI, **kw):
        return mp.lot_cost(R[n][0], mp.contracts_of(contracts(), [n])[n], NEXT, dict(chains()[n], **kw), data)

    def test_the_guess_against_the_real_october_price(self):
        off = []
        for n, v in R.items():
            got, est = self.cost(n)
            self.assertTrue(est)
            off.append(got / ((v[4] + v[5]) / 2.0 * v[3]))
        off.sort()
        self.assertTrue(0.8 < off[18] < 1.15, off[18])
        self.assertLess(off[-4], 1.35)

    def test_the_days_count_from_the_day_of_the_prices(self):
        self.assertEqual((mp.workdays(FRI, NEAR), mp.workdays(FRI, NEXT), mp.workdays("2026-12-24", "2026-12-29")), (2, 22, 3))
        got, _ = self.cost("TCS")
        self.assertAlmostEqual(got, (21.6 + 16.2) / 2 * 225 * (22 / 2.0) ** 0.5, places=3)
        self.assertEqual(self.cost("TCS", data=NEAR), (None, False))      # the last day of the chain's own option: its price says nothing about the next month
        self.assertEqual(self.cost("TCS", expiry=NEXT)[1], False)


class ListAgain(M.Evening):
    """A list made with the older reckoning is made again before its day opens - Friday's holiday is enough for Monday 28 Dec."""

    def old(self):
        doc = self.job().turn(ts(M.D0, 19, 10))
        self.assertEqual(doc["calc"], mp.CALC)
        doc = {k: v for k, v in doc.items() if k != "calc"}
        doc["top"] = ["N00"]
        for f in (mp.READY_FILE, "morning-ready-%s.json" % M.D1):
            mp.write_json(os.path.join(self.base, f), doc)
        return doc

    def test_made_again_once_and_the_old_one_is_kept(self):
        self.old()
        j = self.job()
        self.assertEqual(j.turn(ts(M.D0, 23, 0))["calc"], mp.CALC)
        now = mp.read_json(os.path.join(self.base, mp.READY_FILE))
        self.assertEqual((now["calc"], now["top"][0]), (mp.CALC, "N11"))
        self.assertEqual(mp.read_json(os.path.join(self.base, "morning-ready-%s.json" % M.D1)), now)
        with open(os.path.join(self.base, "keep", "morning-ready-replaced.jsonl"), encoding="utf-8") as fh:
            self.assertEqual([json.loads(x)["top"] for x in fh], [["N00"]])
        self.assertIsNone(j.turn(ts(M.D0, 23, 30)))
        self.assertIsNone(self.job().turn(ts(M.D0, 23, 30)))

    def test_incomplete_data_never_replaces_a_whole_list_and_it_gives_up(self):
        old = self.old()
        self.minute = {n: b[:5] for n, b in self.minute.items()}
        j, n = self.job(), 0
        for i in range(8):
            n += j.turn(ts(M.D0, 21, 0) + 900 * i) is not None
        self.assertEqual((n, mp.read_json(os.path.join(self.base, mp.READY_FILE))), (3, old))
        self.assertFalse(os.path.exists(os.path.join(self.base, "keep")))

    def test_never_once_the_day_is_about_to_open(self):
        old = self.old()
        self.assertFalse(mp.freeze_ready(self.base, dict(old, calc=mp.CALC), ts(M.D1, 8, 58)))
        self.assertIsNone(self.job().turn(ts(M.D1, 9, 5)))


for _n in [k for k in dir(M.Evening) if k.startswith("test_")]:      # only the helpers of that class are wanted here, not its tests again
    setattr(ListAgain, _n, None)


if __name__ == "__main__":
    unittest.main()

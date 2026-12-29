"""Momentum shares, paper only (owner 23 Dec "कार्ड को बनाएं"): the rule, the evening job, the server reads and the Home card."""
import json
import math
import os
import random
import re
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for d in ("backend", "src"):
    sys.path.insert(0, str(ROOT / d))
import momentum_card as mc  # noqa: E402
import momentum_paper as mp  # noqa: E402

GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
RUN = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
SH = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


def ts(day, h=9, m=15):
    return int(datetime.fromisoformat("%sT%02d:%02d:00+05:30" % (day, h, m)).timestamp())


def sessions(end, n):
    d, out = datetime.fromisoformat(end).date(), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


class World:
    """1200+ made-up shares with fixed drifts; the network side of day_job()."""

    def __init__(self, end, n=1300, seed=3):
        r = random.Random(seed)
        self.days = sessions(end, 420)
        self.px, self.vol = {}, {}
        for i in range(n):
            drift, wild, p, row = r.uniform(-.002, .004), r.uniform(.008, .03), r.uniform(50, 900), []
            for _d in self.days:
                p *= math.exp(drift + r.gauss(0, wild))
                row.append(p)
            self.px[str(1000 + i)], self.vol[str(1000 + i)] = row, 10 ** r.uniform(3, 6)
        self.idx = [20000 * 1.0004 ** k for k in range(len(self.days))]
        self.k, self.asked, self.boom, self.lag = 300, 0, None, True

    @property
    def day(self):
        return self.days[self.k]

    def now(self, h=16, m=30):
        return ts(self.day, h, m)

    def nifty(self):
        return [[ts(d), v, v, v, v, 0] for d, v in zip(self.days[:self.k + 1], self.idx)][-265:]

    def next_day(self, day):
        return self.days[self.days.index(day) + 1]

    def shares(self):
        return len(self.px) + 90, {s: "S" + s for s in self.px}

    def quotes(self, ids):
        return {s: [self.px[s][self.k], self.vol[s], self.px[s][self.k], self.px[s][self.k] * 1.01, self.px[s][self.k] * .99] for s in ids}

    def daily(self, sid):
        self.asked += 1
        if self.boom == self.asked:
            raise KeyboardInterrupt
        j = self.k + (0 if self.lag else 1)
        return [[ts(d), p, p * 1.01, p * .99, p, self.vol[sid]] for d, p in list(zip(self.days, self.px[sid]))[max(0, j - 272):j]]


class Evenings(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(tempfile.mkdtemp(), "m.json")
        self.w = World("2027-06-30")

    def step(self, **kw):
        return mp.day_job(self.w, now=self.w.now(**kw), p=self.p, sleep=lambda s: None)

    def test_list_tonight_bought_tomorrow_kept_and_changed_at_the_quarter_end(self):
        w = self.w
        self.assertEqual(self.step(), "ok")
        st = mp.load(self.p)
        self.assertEqual((len(st["pending"]["new"]), st["pos"], st["cash"], st["start"]), (20, {}, mp.CAP, None))
        self.assertEqual(st["funnel"], [1390, 1300, 1000, st["funnel"][3], 500, 20])
        self.assertEqual(self.step(m=50), "done")   # once per evening
        w.k += 1
        self.step()
        st = mp.load(self.p)
        self.assertEqual((len(st["pos"]), st["pending"], st["start"]), (20, None, w.day))
        self.assertTrue(0 <= st["cash"] < 5000)
        self.assertAlmostEqual(st["charges"], sum(p["cost"] - p["q"] * p["buy"] for p in st["pos"].values()), delta=2)
        self.assertLess(mp.value(st), mp.CAP)   # charges and the price gap are taken at once
        asked = w.asked
        while w.day[:7] == "2027-01" or w.day[:7] == "2027-02" or not (w.day[5:7] == "03" and w.next_day(w.day)[5:7] == "04"):
            w.k += 1
            self.step()
        st = mp.load(self.p)
        self.assertEqual(st["last_scan"], w.day)
        self.assertEqual((w.asked - asked) % 1000, 0)   # no history call on an ordinary evening
        self.assertEqual((w.asked - asked) // 1000, 2)   # end of February (look only) and of March; the end of January came 16 days after the first list
        held = set(st["pos"])
        self.assertTrue(set(st["pending"]["stay"]) <= held and not set(st["pending"]["new"]) & held)
        w.k += 1
        self.step()
        st = mp.load(self.p)
        self.assertEqual(len(st["closed"]), len(held) - len(set(st["pos"]) & held))
        self.assertEqual(len(st["eq"]), len({e[0] for e in st["eq"]}))

    def test_month_end_look_only_shows(self):
        w = self.w
        while w.day[5:7] != "02":
            w.k += 1
        self.step()
        w.k += 1
        self.step()
        before = mp.load(self.p)
        while w.next_day(w.day)[5:7] == "02":
            w.k += 1
            self.step()
        st = mp.load(self.p)
        self.assertEqual((st["last_scan"], st["last_look"], st["pending"], st["closed"]), (before["last_scan"], w.day, None, []))
        self.assertEqual({s: p["q"] for s, p in st["pos"].items()}, {s: p["q"] for s, p in before["pos"].items()})
        rank = {r["sid"]: r["r"] for r in st["list"]}
        self.assertEqual(sorted(mp.view(st)["leave"]), sorted(p["sym"] for s, p in st["pos"].items() if rank.get(s, 999) > 40))

    def test_a_stop_in_the_middle_carries_on(self):
        self.w.boom = 430
        with self.assertRaises(KeyboardInterrupt):
            self.step()
        self.assertEqual(mp.load(self.p)["scan"]["i"], 400)
        self.w.boom = None
        self.w.asked = 0
        self.assertEqual(self.step(m=45), "ok")
        self.assertEqual(self.w.asked, 600)
        whole = os.path.join(tempfile.mkdtemp(), "m.json")
        mp.day_job(self.w, now=self.w.now(), p=whole, sleep=lambda s: None)
        self.assertEqual(mp.load(self.p)["pending"], mp.load(whole)["pending"])

    def test_todays_missing_bar_comes_from_the_quote(self):
        self.step()
        a = mp.load(self.p)["pending"]
        self.w.lag, other = False, os.path.join(tempfile.mkdtemp(), "m.json")
        mp.day_job(self.w, now=self.w.now(), p=other, sleep=lambda s: None)
        self.assertEqual(a, mp.load(other)["pending"])

    def test_holiday_short_list_and_missing_prices_change_nothing(self):
        real = self.w.nifty
        self.w.nifty = lambda: real()[:-1]
        self.assertEqual(self.step(), "no-session")
        self.w.nifty = real
        self.w.shares = lambda: (900, {s: s for s in list(self.w.px)[:900]})
        self.assertEqual(self.step(), "small-list")
        self.assertIn("सूची नहीं बनी", mc.status(mp.view(mp.load(self.p))))
        del self.w.shares
        self.step()
        self.w.k += 1
        self.w.quotes = lambda ids: {}
        self.assertEqual(self.step(), "few-prices")
        self.assertEqual(mp.load(self.p)["pos"], {})

    def test_split_changes_the_count_not_the_value(self):
        w = self.w
        self.step()
        w.k += 1
        self.step()
        st = mp.load(self.p)
        sid, p = next(iter(st["pos"].items()))
        w.k += 1
        w.px[sid] = [x / 5 for x in w.px[sid]]   # Dhan gives the whole history adjusted
        self.step()
        q = mp.load(self.p)["pos"][sid]
        self.assertEqual(q["q"], p["q"] * 5)
        self.assertAlmostEqual(q["buy"], p["buy"] / 5, places=1)
        self.assertLess(abs(q["q"] * q["px"] / (p["q"] * p["px"]) - 1), 0.2)

    def test_real_crash_is_a_loss(self):
        self.assertEqual(mp.split_factor(100, [[ts("2027-01-04"), 0, 0, 0, 100, 1]], "2027-01-04"), 1.0)
        self.assertEqual(mp.split_factor(100, [[ts("2027-01-04"), 0, 0, 0, 20, 1]], "2027-01-04"), 5.0)

    def test_suspended_share_waits_and_does_not_hold_the_next_list(self):
        w = self.w
        self.step()
        w.k += 1
        self.step()
        st = mp.load(self.p)
        sid = next(iter(st["pos"]))
        st["pending"] = {"stay": [s for s in st["pos"] if s != sid], "new": [], "d": w.days[w.k - 1]}
        mp.fill(st, {s: q[0] for s, q in w.quotes([s for s in st["pos"] if s != sid]).items()}, w.day)
        self.assertIn(sid, st["pos"])
        self.assertTrue(st["pending"])
        self.assertTrue(mp.scan_due(dict(st, last_scan="2026-09-30"), "2026-12-31", "2027-01-01"))


class Rules(unittest.TestCase):
    def test_scan_days(self):
        st = mp.new_state(0)
        self.assertTrue(mp.scan_due(st, "2026-12-28", "2026-12-29"))
        st["last_scan"] = "2026-12-28"
        self.assertFalse(mp.scan_due(st, "2026-12-31", "2027-01-01"))   # made three days earlier
        self.assertFalse(mp.scan_due(st, "2027-02-26", "2027-03-01"))
        self.assertTrue(mp.scan_due(st, "2027-03-31", "2027-04-01"))
        self.assertTrue(mp.scan_due(st, "2027-04-05", "2027-04-06"))    # the last evening of March was missed
        self.assertEqual(mp.next_change(st), "2027-03")

    def test_who_is_left_out(self):
        days = sessions("2026-12-18", 260)
        good = [[ts(d), 100, 103, 99, 100 * 1.002 ** i * (1.01 if i % 2 else 1), 1e5] for i, d in enumerate(days)]
        self.assertGreater(mp.metrics(good, days)["m12"], 0.5)
        self.assertEqual(mp.metrics(good[-200:], days), {"no": "short"})
        self.assertEqual(mp.metrics(good[:-1], days), {"no": "today"})
        self.assertEqual(mp.metrics([[b[0]] + [x / 20 for x in b[1:5]] + [b[5]] for b in good], days), {"no": "price"})
        self.assertEqual(mp.metrics([b[:2] + [b[4], b[4]] + b[4:] if i > 245 else b for i, b in enumerate(good)], days), {"no": "circuit"})
        self.assertEqual(mp.metrics([[b[0]] + [x / 5 for x in b[1:5]] + [b[5]] if i > 200 else b for i, b in enumerate(good)], days), {"no": "jump"})
        cash = [[ts(d), 1000, 1001, 999, 1000 * 1.0002 ** i, 1e6] for i, d in enumerate(days)]
        self.assertEqual(mp.metrics(cash, days), {"no": "fund"})

    def test_rank_takes_the_most_traded_then_the_strongest(self):
        rows = [{"sid": str(i), "sym": "S%d" % i, "m6": i / 1000, "m12": i / 500, "vol": .3, "med": 1e9 - i, "px": 100} for i in range(600)]
        out = mp.rank(rows)
        self.assertEqual((len(out), out[0]["sid"]), (500, "499"))
        stay, new = mp.choose(out, ["470", "455", "3"], 5000)
        self.assertEqual((stay, len(new)), (["470"], 19))
        dear = [dict(r, px=9000) if r["sid"] == "499" else r for r in out]
        self.assertNotIn("499", mp.choose(dear, [], 5000)[1])

    def test_share_list(self):
        head = "SEM_EXM_EXCH_ID,SEM_SEGMENT,SEM_SMST_SECURITY_ID,SEM_INSTRUMENT_NAME,SEM_TRADING_SYMBOL,SEM_EXCH_INSTRUMENT_TYPE,SEM_SERIES\n"
        rows = ["NSE,E,2885,EQUITY,RELIANCE,ES,EQ", "NSE,E,11,EQUITY,JETFREIGHT,ES,EQ", "NSE,E,12,EQUITY,SLOWCO,ES,BE", "NSE,E,13,EQUITY,NIFTYBEES,ES,EQ",
                "NSE,E,14,EQUITY,SILVERX,ETF,EQ", "NSE,E,15,EQUITY,SMALLCO,ES,SM", "BSE,E,16,EQUITY,RELIANCE,ES,A", "NSE,D,17,FUTSTK,RELIANCE-FUT,FUTSTK,", "NSE,E,18,EQUITY,MOENERGY,ES,EQ"]
        seen, out = mp.shares_from_master([head] + [r + "\n" for r in rows])
        self.assertEqual((seen, out), (3, {"2885": "RELIANCE", "11": "JETFREIGHT"}))

    def test_only_evenings(self):
        self.assertFalse(mp.quiet(ts("2026-12-28", 10, 0)))
        self.assertFalse(mp.quiet(ts("2026-12-28", 16, 10)))
        self.assertTrue(mp.quiet(ts("2026-12-28", 16, 20)))
        self.assertFalse(mp.quiet(ts("2026-12-27", 17, 0)))


    def test_a_share_without_usable_history_costs_seconds_not_minutes(self):
        w, naps, asked = World("2027-06-30"), [], {}
        real = w.daily
        bad = sorted(w.px, key=lambda x: -w.px[x][w.k] * w.vol[x])[:3]   # the most traded ones, so they are asked for

        class E(Exception):
            code = 502

        def daily(sid):
            asked[sid] = asked.get(sid, 0) + 1
            if sid in bad[:2] or (sid == bad[2] and asked[sid] < 3):
                raise E()
            return real(sid)
        w.daily = daily
        p = os.path.join(tempfile.mkdtemp(), "m.json")
        self.assertEqual(mp.day_job(w, now=w.now(), p=p, sleep=lambda s: naps.append(s)), "ok")
        self.assertEqual(sorted(mp.load(p)["missed"]), sorted("S" + s for s in bad[:2]))   # the third came on the last asking
        self.assertEqual([asked[s] for s in bad], [4, 4, 3])
        self.assertLess(sum(n for n in naps if n not in (mp.GAP_S, 2)), 30)


class Server(unittest.TestCase):
    def test_restart_does_not_cost_ten_minutes(self):
        seg = RUN[RUN.index("def momentum_loop("):RUN.index("def main():")]
        self.assertIn("pause = 60 ", seg)
        self.assertIn("not isinstance(exc, urllib.error.HTTPError)", seg)
        self.assertIn("time.sleep(pause)", seg)

    def test_paper_only(self):
        self.assertIs(mp.LIVE_ORDERS_ENABLED, False)
        src = (ROOT / "backend" / "momentum_paper.py").read_text(encoding="utf-8")
        self.assertFalse(re.search(r"place_order|/orders|import dhan|access.token", src))

    def test_reads_refuse_the_market_hours(self):
        seg = GW[GW.index("def _eq_evening("):GW.index('@app.post("/clone-v2/market/futures/context")')]
        self.assertIn("8 * 60 + 45 <= n.hour * 60 + n.minute < 15 * 60 + 45", seg)
        self.assertEqual(seg.count("_eq_evening(body.ids"), 2)
        self.assertEqual(seg.count("authorized("), 2)
        self.assertEqual(seg.count("quota_guard()"), 2)

    def test_runner_and_installer(self):
        self.assertIn("threading.Thread(target=momentum_loop, args=(key,), daemon=True).start()", RUN)
        self.assertIn('echo "NOTE: momentum_paper.py skipped"', SH)   # never blocks the install
        self.assertIn('"$ROOT:640" "$SIG:600"', SH)
        self.assertIn('("momentum-paper.json", PRIV)', SH)


class Ctl(SimpleNamespace):
    pass


class FakeFt:
    padding = SimpleNamespace(symmetric=lambda **k: k)
    border = SimpleNamespace(all=lambda *a: a)

    def __getattr__(self, name):
        return lambda *a, **k: Ctl(kind=name, args=a, **k)


def words(x):
    if isinstance(x, (list, tuple)):
        return [w for y in x for w in words(y)]
    if isinstance(x, Ctl):
        return [w for y in vars(x).values() for w in words(y)]
    return [x] if isinstance(x, str) else []


class Card(unittest.TestCase):
    C = {k: k for k in ("WHITE", "MUTED", "GREEN", "RED", "GOLD", "PANEL2", "BORDER")}

    def draw(self, snap):
        return mc.build(FakeFt(), self.C, lambda s, size=14, color="WHITE", bold=False: Ctl(t=str(s), colour=color), snap,
                        lambda key, title, controls: Ctl(kind="fold", t=title, controls=controls))

    def snap(self):
        w, p = World("2027-06-30"), os.path.join(tempfile.mkdtemp(), "m.json")
        for _i in range(3):
            mp.day_job(w, now=w.now(), p=p, sleep=lambda s: None)
            w.k += 1
        return dict(mp.view(mp.load(p)), ok=True, live_orders_enabled=False)

    def test_open_card(self):
        s = self.snap()
        self.assertLess(len(json.dumps(s, ensure_ascii=False).encode()), 20000)
        out = self.draw(s)
        t = words(out)
        self.assertEqual(sum(1 for x in t if re.match(r"\d+\. S\d", x)), 20)
        for x in ("कैसे चुना", "1000", "500", "पुराने हिसाब में (खर्च काटकर)", "अगले बदलाव पर कौन निकल सकता है (%d)" % len(s["leave"])):
            self.assertIn(x, t)
        self.assertTrue(any(x.startswith("बचाव वाला ") for x in t))

    def test_before_the_first_list(self):
        self.assertIn("शाम 4:20", mc.status({"reason": "NOT_STARTED"}))
        for s in (None, {"reason": "NOT_INSTALLED"}, dict(mp.view(mp.new_state(0)))):
            self.assertTrue(self.draw(s))
            t = words(self.top(s))
            self.assertIn("शेयर रखो • पेपर", t)
            self.assertNotIn("लगाए", t)

    def test_money_and_colours(self):
        self.assertEqual([mc.inr(x) for x in (0, 999, 1000, 103240.4, -1234567, None)], ["₹0", "₹999", "₹1,000", "₹1,03,240", "-₹12,34,567", "—"])
        self.assertEqual([mc.tone(x) for x in (1, -1, 0.01, None)], ["GREEN", "RED", "MUTED", "MUTED"])

    def top(self, snap, opened=False):
        return mc.summary(FakeFt(), dict(self.C, ORANGE="ORANGE"), lambda s, size=14, color="WHITE", bold=False: Ctl(t=str(s), colour=color), snap, opened, lambda e: None)

    def test_summary_shows_money_nifty_and_both_ends_without_a_tap(self):
        s = self.snap()
        s.update(cap=100000.0, v=101240.4, pct=1.24, nifty=0.6, cash=58.0, at=ts("2026-12-28", 16, 25))
        for i, r in enumerate(s["rows"]):
            r["g"] = 10.0 - i
        t = words(self.top(s))
        for x in ("लगाए", "₹1,00,000", "अब कीमत", "₹1,01,240", "नकद ₹58", "नफ़ा-घाटा", "+₹1,240", "+1.2%", "NIFTY में होता", "+₹600", "+0.6%", "भाव: 28 दिसंबर शाम", "20 शेयर", "पूरे 20 शेयर देखें ▾"):
            self.assertIn(x, t)
        i, j = t.index("सबसे ऊपर"), t.index("सबसे नीचे")
        names = [r["s"] for r in s["rows"]]
        self.assertEqual([x for x in t[i:j] if x in names], names[:3])
        self.assertEqual([x for x in t[j:] if x in names], names[:-4:-1])   # the worst one first
        t = words(self.top(s, True))   # opened: the 20 are below, so the six are not said twice
        self.assertNotIn("सबसे ऊपर", t)
        self.assertIn("बंद करें ▴", t)
        s.update(v=98760.0, pct=-1.24, nifty=None)
        t = words(self.top(s))
        self.assertIn("-₹1,240", t)
        self.assertIn("—", t)

    def test_ends(self):
        r = lambda *g: [{"s": "N%d" % i, "g": x} for i, x in enumerate(g)]  # noqa: E731
        self.assertEqual(mc.ends(r(*[-0.3] * 20)), ([], []))   # the evening they were bought: nobody is up or down yet
        self.assertEqual([[x["s"] for x in p] for p in mc.ends(r(1, 5, -2, 3))], [["N1", "N3"], ["N2", "N0"]])
        self.assertEqual(mc.ends(r(4)), ([], []))
        self.assertEqual(mc.ends([]), ([], []))

    def test_before_the_buy_it_says_who_buys(self):
        w, p = World("2027-06-30"), os.path.join(tempfile.mkdtemp(), "m.json")
        self.assertEqual(mp.day_job(w, now=w.now(), p=p, sleep=lambda s: None), "ok")
        s = dict(mp.view(mp.load(p)), ok=True)
        self.assertEqual(s["on"], w.next_day(w.day))
        t = " ".join(words(self.top(s)))
        for x in ("अभी सिर्फ़ 20 नाम चुने गए हैं, ख़रीदे नहीं", "ऐप %s के बंद भाव पर पेपर में ख़ुद ख़रीदेगी" % mc.day_hi(s["on"]), "हर शेयर में करीब ₹5,000", "आपको हाथ से कुछ नहीं ख़रीदना"):
            self.assertIn(x, t)
        self.assertEqual([mc.buy_day({"on": "2026-12-28"}, d) for d in ("2026-12-24", "2026-12-28", "2026-12-29")], ["28 दिसंबर के", "आज (28 दिसंबर) के", "अगले कारोबारी दिन के"])
        self.assertIn("अगले कारोबारी दिन के बंद भाव पर", " ".join(words(self.top(dict(s, on=None)))))   # the list of 23 Dec has no date in it
        w.k += 1
        mp.day_job(w, now=w.now(), p=p, sleep=lambda s: None)
        s = mp.view(mp.load(p))
        t = " ".join(words(self.top(s)))
        self.assertNotIn("ख़रीदे नहीं", t)
        self.assertRegex(t, r"शुरू के ₹\d+ ख़रीद का खर्च है • ऊपर-नीचे वाले शेयर अगली शाम से दिखेंगे")
        t = " ".join(words(self.top(dict(s, wait=["A", "B"], out=["C"], on="2027-07-01"))))
        self.assertIn("1 बिकेंगे, 2 आएँगे", t)
        self.assertIn("ऐप 1 जुलाई के बंद भाव पर पेपर में ख़ुद बदलेगी", t)

    def test_home(self):
        home = MAIN[MAIN.index('return [update_bar(),desk_host("conn",conn_strip)'):][:700]
        self.assertLess(home.index('desk_positions_card()'), home.index('desk_host("momentum",momentum_card)'))
        self.assertLess(home.index('desk_host("morning",morning_home)'), home.index('desk_host("momentum",momentum_card)'))   # B712: the approved picture has it as line 5, under the bot's account
        self.assertEqual(MAIN.count('desk_host("momentum",momentum_card)'), 1)
        self.assertIn('if opened else []))', MAIN)   # a shut card builds none of the 20


if __name__ == "__main__":
    unittest.main()

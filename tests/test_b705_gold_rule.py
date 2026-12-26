"""B705 (owner 26 Dec "गोल्ड वाला भी"): gold's own rule, RECORD ONLY - 200-hour direction, 15-minute RSI coming back over 30 / under 70,
stop 1.5 %, target 3 %, 5 days, one trade at a time. The study's rule is written here a second time, on its own, and must give the same trades
on the same candles; restarts and outages must not change the record; nothing else in the engine may move."""
import asyncio
import json
import math
import os
import random
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in ("backend", "ops", "src", "tests"):
    sys.path.append(os.path.join(ROOT, _p))
import crypto_engine as ce  # noqa: E402

T0 = 1766140200 // 3600 * 3600   # a full hour


def series(n, seed=5, vol=0.0016):
    r, p, out, drift = random.Random(seed), 3600.0, [], 0.0
    for i in range(n):
        if i % 400 == 0:
            drift = r.choice((-1, 1)) * 0.00012
        o = p
        c = o * math.exp(r.gauss(drift, vol))
        out.append([T0 + i * 900, o, max(o, c) * (1 + abs(r.gauss(0, vol / 2))), min(o, c) * (1 - abs(r.gauss(0, vol / 2))), c])
        p = c
    return out


def hours(bars):
    out = []
    for i in range(0, len(bars) - 3, 4):
        b = bars[i:i + 4]
        out.append([b[0][0], b[0][1], max(x[2] for x in b), min(x[3] for x in b), b[-1][4]])
    return out


def study(bars, first, sl=1.5, tp=3.0, lo=30, hi=70):
    """the study's code path (ops/gold_rsi_study.py: wilder, ema 800, "lautne par|trend", run, book), stop and target in %"""
    c = [b[4] for b in bars]
    ema, e = [], c[0]
    for v in c:
        e = v * (2 / 801) + e * (1 - 2 / 801)
        ema.append(e)
    d = [0.0] + [b - a for a, b in zip(c[:-1], c[1:])]
    ag, al = sum(max(x, 0) for x in d[1:15]) / 14, sum(max(-x, 0) for x in d[1:15]) / 14
    rsi = [50.0] * len(c)
    for i in range(15, len(c)):
        ag, al = (ag * 13 + max(d[i], 0)) / 14, (al * 13 + max(-d[i], 0)) / 14
        rsi[i] = 100 - 100 / (1 + ag / al)
    out, busy = [], -1
    for i in range(first, len(c)):
        up = c[i] > ema[i]
        side = 1 if rsi[i - 1] < lo <= rsi[i] and up else (-1 if rsi[i - 1] > hi >= rsi[i] and not up else 0)
        if not side or i <= busy:
            continue
        px, st, tg = c[i], c[i] * (1 - side * sl / 100), c[i] * (1 + side * tp / 100)
        for j in range(i + 1, i + 481):
            if j >= len(c):
                return out
            _t, o, h, low, cl = bars[j]
            bad, fav = (low, h) if side > 0 else (h, low)
            if (bad - st) * side <= 0:
                ex, why = (o if (o - st) * side < 0 else st), "stop"
                break
            if (fav - tg) * side >= 0:
                ex, why = tg, "tp"
                break
        else:
            ex, why = bars[i + 480][4], "time"
        busy = j
        out.append(("L" if side > 0 else "S", bars[i][0] + 900, bars[j][0] + 900, why, round((ex / px - 1) * 100 * side - 0.14, 3)))
    return out


def closes(rows):
    return [(r["side"], r["t0"], r["t"], r["why"], round(r["net"], 3)) for r in rows if r["kind"] == "close"]


def recs(d):
    p = os.path.join(d, "gold-trades.jsonl")
    return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []


class Feed:
    """Delta's public candles from one series; counts what the rule asks for"""
    def __init__(self, bars, clock):
        self.bars, self.clock, self.down, self.asked = bars, clock, False, []

    def __call__(self, path, params=None, timeout=15):
        if self.down:
            raise OSError("down")
        now = self.clock[0]
        done = [b for b in self.bars if b[0] <= now]
        if path.startswith("/v2/tickers/"):
            return {"result": [{"symbol": s, "mark_price": str(done[-1][4]), "funding_rate": "0", "oi": "1", "quotes": {}} for s in ce.SYMBOL.values()]}
        src = {"15m": self.bars, "1h": hours(self.bars)}.get(params["resolution"], [])
        got = [b for b in src if params["start"] <= b[0] <= params["end"] and b[0] <= now]
        if params["resolution"] == "15m":
            self.asked.append(len(got))
        return {"result": [dict(zip(("time", "open", "high", "low", "close"), b), volume=1) for b in got]}


class GoldRule(unittest.TestCase):
    def setUp(self):
        self.mem, ce.mem_avail_mb = ce.mem_avail_mb, lambda: 400

    def tearDown(self):
        ce.mem_avail_mb = self.mem

    def seeded(self, bars, first):
        g = ce.gr_seed(hours(bars[:first - 400]), bars[first - 400:first])
        for b in bars[first - 400:first]:
            ce.gr_bar(g, b, ce.gr_clean({}), False)
        return g

    def test_same_trades_as_the_study_on_the_same_candles(self):
        total = 0
        for seed in range(1, 9):
            bars, first = series(12000, seed), 4000
            g, rows = self.seeded(bars, first), []
            for b in bars[first:]:
                rows += ce.gr_bar(g, b, ce.gr_clean({}))
            want = study(bars, first)
            self.assertEqual(closes(rows), want, "seed %d" % seed)
            total += len(want)
        self.assertGreater(total, 150)

    def test_every_way_out_happens_and_is_counted_right(self):
        why = {}
        for seed in range(1, 9):
            for r in study(series(12000, seed), 4000):
                why[r[3]] = why.get(r[3], 0) + 1
        bars = series(9000, 3, 0.0004)   # a sleepy market: trades end by time
        for r in study(bars, 4000):
            why[r[3]] = why.get(r[3], 0) + 1
        self.assertTrue(all(why.get(k) for k in ("tp", "stop", "time")), why)
        g, rows = self.seeded(bars, 4000), []
        for b in bars[4000:]:
            rows += ce.gr_bar(g, b, ce.gr_clean({}))
        self.assertEqual(closes(rows), study(bars, 4000))

    def test_live_engine_with_restarts_and_outages_gives_the_same_record(self):
        bars, first = series(7000, 2), 3000
        with tempfile.TemporaryDirectory() as d:
            clock = [bars[first][0] + 5.0]
            feed = Feed(bars, clock)

            def engine():
                e = ce.Engine(base=d, now=lambda: clock[0], fetch=feed)
                e.load_history("GOLD")
                return e
            e = engine()
            i, r = first, random.Random(1)
            before = {k: json.dumps(v) for k, v in e.sides.items()}
            while i < len(bars) - 1:
                x = r.random()
                i += r.randint(20, 300) if x < 0.01 else 1   # now and then the server is off for hours or days
                i = min(i, len(bars) - 1)
                clock[0] = bars[i][0] + 15.0
                if x < 0.02:
                    e = engine()   # a restart: only the files are left
                e.gold_step(clock[0])
            self.assertEqual(before, {k: json.dumps(v) for k, v in e.sides.items()})   # no other book moved
            got = closes(recs(d))
            g, rows = self.seeded(bars, first), []
            for b in bars[first:len(bars) - 1]:
                rows += ce.gr_bar(g, b, ce.gr_clean({}))
            self.assertEqual(got, closes(rows))
            self.assertGreater(len(got), 10)
            v = ce.gr_view(e.gr, e.gr_closed, e.settings["gold_rule"], 3600.0, clock[0], e.gr_since)
            self.assertEqual(v["tot"]["n"], len(got))
            self.assertAlmostEqual(v["tot"]["net"], sum(x[4] for x in got), delta=0.02)
            self.assertEqual(feed.asked[0], 400)   # the only bigger read, once
            self.assertGreater(sum(1 for n in feed.asked if n == 1), 0.9 * len(feed.asked))   # else one candle at a time

    def test_a_crash_between_the_record_and_the_state_writes_no_trade_twice(self):
        bars, first = series(5000, 2), 3000
        with tempfile.TemporaryDirectory() as d:
            clock = [bars[first][0] + 15.0]
            feed = Feed(bars, clock)
            e = ce.Engine(base=d, now=lambda: clock[0], fetch=feed)
            e.load_history("GOLD")
            for i in range(first, 4400):
                clock[0] = bars[i][0] + 15.0
                old = open(os.path.join(d, "gold-rule.json")).read() if i > first else None
                n = len(recs(d))
                e.gold_step(clock[0])
                if len(recs(d)) > n and old:   # the state write is lost, the service starts again
                    open(os.path.join(d, "gold-rule.json"), "w").write(old)
                    e = ce.Engine(base=d, now=lambda: clock[0], fetch=feed)
                    e.gold_step(clock[0])
            ids = [(r["kind"], r["id"]) for r in recs(d)]
            self.assertGreater(len(ids), 6)
            self.assertEqual(len(ids), len(set(ids)))

    def test_delta_down_is_shown_and_stops_nothing(self):
        bars, first = series(3400, 2), 3000
        with tempfile.TemporaryDirectory() as d:
            clock = [bars[first][0] + 15.0]
            feed = Feed(bars, clock)
            e = ce.Engine(base=d, now=lambda: clock[0], fetch=feed)
            e.once()
            self.assertTrue(e.state()["gold_rule"]["ready"])
            t = e.gr["t"]
            clock[0] += 900
            real = e.fetch
            e.fetch = lambda p, q=None, timeout=15: real(p, q) if (q or {}).get("resolution") != "15m" else (_ for _ in ()).throw(OSError("502"))
            e.once()
            st = e.state()
            self.assertIn("OSError", st["gold_rule"]["err"])
            self.assertEqual(st["err"], 0)
            self.assertEqual(e.gr["t"], t)
            e.fetch = real
            clock[0] += 31
            e.once()
            self.assertEqual(e.gr["t"], t + 900)
            self.assertEqual(e.state()["gold_rule"]["err"], "")
            n = len(feed.asked)
            e.fetch = lambda p, q=None, timeout=15: (feed.asked.append(0), {"result": []})[1] if (q or {}).get("resolution") == "15m" else real(p, q)
            for _ in range(0, 7200, 10):   # two hours without an answer: no storm of requests
                clock[0] += 10
                e.gold_step(clock[0])
            self.assertLess(len(feed.asked) - n, 32)

    def test_first_start_never_writes_past_trades(self):
        bars = series(4000, 2)
        with tempfile.TemporaryDirectory() as d:
            clock = [bars[3500][0] + 15.0]
            e = ce.Engine(base=d, now=lambda: clock[0], fetch=Feed(bars, clock))
            e.load_history("GOLD")
            e.gold_step(clock[0])
            self.assertEqual(recs(d), [])
            self.assertIsNone(e.gr["pos"])

    def test_settings_clean_and_one_change_keeps_the_rest(self):
        self.assertEqual(ce.clean_settings({})["gold_rule"], ce.GOLD_RULE)
        self.assertEqual(ce.gr_clean({"stop": -3, "lo": 80, "hi": "x"}), ce.GOLD_RULE)
        s = ce.patch_settings({"coin_cfg": {"GOLD": {"L": {"lev": 7}}}}, "gold_rule.stop", 2)
        self.assertEqual(s["gold_rule"]["stop"], 2)
        self.assertEqual(s["gold_rule"]["tgt"], 3.0)
        self.assertEqual(s["coin_cfg"]["GOLD"]["L"]["lev"], 7)

    def test_switched_off_or_changed_the_open_trade_keeps_its_own_numbers(self):
        g = {"t": T0, "c": 100.0, "ema": 90.0, "n": 200, "ag": 0.1, "al": 1.0, "rsi": 20.0, "prev": 20.0, "pos": None}
        out = ce.gr_bar(g, [T0 + 900, 100, 105, 100, 105.0], ce.gr_clean({}))
        self.assertEqual([x["kind"] for x in out], ["open"])
        self.assertEqual((g["pos"]["stop"], g["pos"]["tgt"]), (103.425, 108.15))
        off = ce.gr_clean({"on": False, "stop": 5, "tgt": 9})
        out = ce.gr_bar(g, [T0 + 1800, 105, 109, 104, 107], off)
        self.assertEqual((out[0]["why"], out[0]["net"], out[0]["pnl"]), ("tp", 2.86, 2.86))
        self.assertIsNone(g["pos"])

    def test_no_order_code_and_report_lines(self):
        self.assertFalse(ce.LIVE_ORDERS_ENABLED)
        with tempfile.TemporaryDirectory() as d:
            bars = series(6000, 2)
            clock = [bars[3000][0] + 15.0]
            e = ce.Engine(base=d, now=lambda: clock[0], fetch=Feed(bars, clock))
            e.once()
            for i in range(3001, 4600):
                clock[0] = bars[i][0] + 15.0
                e.gold_step(clock[0])
            lines = [x for x in e.state()["lines"] if x.startswith("CG")]
            self.assertTrue(lines[0].startswith("CG|चालू|"))
            self.assertEqual(len(lines), 1 + min(3, len(e.gr_closed)))
            self.assertLess(len(json.dumps(e.state()["gold_rule"])), 3000)   # the phone gets this every 5 s
            self.assertIn("gold_rule", ce.trim_state(e.state(), "mine"))

    def test_backup_gets_the_record(self):
        import backup_b705_patch as bk
        src = "FILES = []\nPRIV = 'x'\n" + bk.ANCHOR + "    pass\n"
        ns = {}
        exec(bk.patch(src), ns)
        self.assertIn(("crypto/gold-trades.jsonl", "x"), ns["FILES"])
        self.assertIsNone(bk.patch(bk.patch(src)))
        self.assertIn("backup_b705_patch.py", open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8").read())


class GoldPage(unittest.TestCase):
    def panel(self, gold, kind="metal"):
        import flet as ft
        import crypto_page
        import test_b623_crypto as t
        import test_b704_hedge_policy_page as p704
        _ft, _p, st = t.B629Tests()._panel({})
        if gold is None:
            st.pop("gold_rule", None)
        else:
            st["gold_rule"] = gold
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE", "CALL", "PUT")}
        gw = p704.Gw()
        p = crypto_page.CryptoPanel(ft, p704.Page(), gw, cols, lambda: False, cache={"state": st}, kind=kind)
        p.said = []
        p.confirm = lambda text, fn: (p.said.append(text), fn())
        p.snack = p.said.append
        p.paint()
        return p, gw, p704.text_of(p.live)

    def view(self, pos=False, closed=()):
        g = {"t": T0, "c": 3614.2, "ema": 3655.1, "n": 500, "ag": 1, "al": 1, "rsi": 64.0, "prev": 60.0, "miss": 0, "pos": None}
        if pos:
            g["pos"] = {"id": "S1", "side": "S", "bar": T0 - 900, "t": T0, "px": 3640.0, "stop": 3694.6, "tgt": 3530.8, "size": 100.0, "cost": 0.14, "best": 1.0, "worst": -0.2}
        return ce.gr_view(g, list(closed), ce.gr_clean({}), 3614.2, T0 + 1000, T0 - 86400)

    def test_waiting(self):
        _p, _g, txt = self.panel(self.view())
        for w in ("अपना सिस्टम", "सिर्फ़ रिकॉर्ड, पैसा नहीं", "नीचे", "सिर्फ़ SHORT", "64.0", "RSI 70 के ऊपर जाए, फिर वापस 70 के नीचे आए, तब SHORT", "सोना-चाँदी • paper"):
            self.assertIn(w, txt)

    def test_open_trade_and_closed_folded(self):
        cl = [{"id": "L1", "side": "L", "t0": T0 - 9000, "px": 3600.0, "t": T0 - 5000, "exit": 3708.0, "why": "tp", "net": 2.86, "pnl": 2.86}]
        p, _g, txt = self.panel(self.view(True, cl))
        for w in ("SHORT • रिकॉर्ड सौदा", "3640.00", "3694.60", "3530.80", "+$0.57", "रिकॉर्ड ", "100%", "+$2.86", "टारगेट"):
            self.assertIn(w, txt)
        way = p.gold_way(self.view(True)["pos"], 3614.2)
        self.assertAlmostEqual(way, 0.4908, places=3)
        self.assertEqual((p.gold_way({"stop": 1, "tgt": 2}, None), p.gold_way({"stop": 3694.6, "tgt": 3530.8}, 3700)), (0.0, 0.0))
        self.assertFalse(p.folds["gr_closed"].initially_expanded)

    def test_before_the_server_update_and_on_other_pages(self):
        self.assertIn("सर्वर अपडेट के बाद", self.panel(None)[2])
        self.assertNotIn("अपना सिस्टम", self.panel(self.view(), "hedge")[2])

    def test_only_changed_settings_are_sent(self):
        p, gw, _t = self.panel(self.view())
        p.forms["gold_rule"]["fields"]["stop"].value = "2"
        p.paint = lambda: None
        p.ask_gold_save()
        self.assertEqual(gw.patches, [("gold_rule.stop", 2.0)])
        p.ask_gold_switch(False)
        self.assertEqual(gw.patches[-1], ("gold_rule.on", False))


if __name__ == "__main__":
    unittest.main()

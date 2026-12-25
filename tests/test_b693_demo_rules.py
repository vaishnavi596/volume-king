"""B693: one rule per coin on the Delta TESTNET (Demo): ETH 3 + 2 hedge on the SOL hedge's own order code, BTC 4-hour trend, gold 2x line,
record-only table of every rule on every coin; testnet only, every switch off at start, records append-only."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import delta_demo as dd  # noqa: E402
import delta_rules as dr  # noqa: E402
import crypto_engine as ce  # noqa: E402
from test_b677_delta_demo import FakeDelta, Clock  # noqa: E402


class Fake(FakeDelta):
    def __init__(self, side="L", px=100.0, cv="1", bars=None):
        super().__init__(side, px=px)
        self.__dict__.pop("fills", None)   # the base keeps a list under this name; here it is Delta's fills call
        self.cv, self.bars = cv, bars or []

    def product(self):
        return {"id": 9, "contract_value": self.cv, "tick_size": "0.01"}

    def fills(self, pid, since):
        cv = float(self.cv)
        return [{"side": s, "size": q, "price": p, "commission": p * q * cv * 0.0005} for s, q, p in self.fills_]

    def _fill(self, side, size, px):
        self.__dict__.setdefault("fills_", []).append((side, size, px))
        self.__dict__["fills"] = []
        try:
            super()._fill(side, size, px)
        finally:
            self.__dict__.pop("fills", None)

    def candles4h(self, now, days=12):
        return [{"time": b[0], "open": b[1], "high": b[2], "low": b[3], "close": b[4]} for b in self.bars]


def rule3_port(bars, stake=100.0):
    """the study's rule3 loop (ops/outside_study.py), plain python, on completed 4-hour bars: list of (bar index, event)"""
    hi = [b[2] for b in bars]
    lo = [b[3] for b in bars]
    cl = [b[4] for b in bars]
    pc = [cl[0]] + cl[:-1]
    tr = [max(hi[i] - lo[i], abs(hi[i] - pc[i]), abs(lo[i] - pc[i])) for i in range(len(bars))]
    out, pos, best, stop = [], 0, 0.0, 0.0
    for i in range(42, len(bars)):
        atr, c = sum(tr[i - 13:i + 1]) / 14, cl[i]
        if pos:
            best = max(best, c) if pos == 1 else min(best, c)
            s = best - pos * 2.5 * atr
            stop = max(stop, s) if pos == 1 else min(stop, s)
            if (c < stop) if pos == 1 else (c > stop):
                pos = 0
                out.append((i, "exit"))
        if not pos:
            w = cl[i - 41:i + 1]
            pos = 1 if c >= max(w) else (-1 if c <= min(w) else 0)
            if pos:
                best, stop = c, c - pos * 2.5 * atr
                out.append((i, "enter", pos, round(min(2 * stake, stake * 0.01 / (2.5 * atr / c)), 6)))
    return out


def series(n=400, seed=3):
    import random
    rnd = random.Random(seed)
    px, out = 100.0, []
    for i in range(n):
        o = px
        px *= 1 + rnd.gauss(0.0004 if (i // 80) % 2 == 0 else -0.0006, 0.012)
        out.append([1_790_000_000 + i * dr.H4, o, max(o, px) * 1.003, min(o, px) * 0.997, px])
    return out


class TrendRule(unittest.TestCase):
    def test_same_as_the_study(self):
        bars = series()
        st, mine = {}, []
        for i in range(len(bars)):
            for e in dr.trend_bar(st, bars[:i + 1], 100.0):
                mine.append((i, "exit") if e[0] == "exit" else (i, "enter", e[1], round(e[3], 6)))
        ref = rule3_port(bars)
        self.assertGreater(len(ref), 6)
        self.assertEqual(mine, ref)

    def test_size_and_stop(self):
        bars = [[i * dr.H4, 100, 101, 99, 100.0] for i in range(60)] + [[60 * dr.H4, 100, 106, 100, 105.0]]
        st, ev = {}, []
        for i in range(len(bars)):
            ev = dr.trend_bar(st, bars[:i + 1], 500.0)
            if ev:
                break
        self.assertEqual(ev[0][0], "enter")
        self.assertEqual(ev[0][1], 1)
        atr = st["atr"]
        c = bars[i][4]
        self.assertAlmostEqual(ev[0][4], c - 2.5 * atr)
        self.assertAlmostEqual(ev[0][3], min(1000.0, 5.0 / (2.5 * atr / c)))   # 1 % of $500 at the stop, at most 2x

    def test_h4_from_rows_drops_running_bar(self):
        now = 1_800_000_000 - 1_800_000_000 % dr.H4 + 100
        rows = [{"time": now - 100, "open": 1, "high": 1, "low": 1, "close": 1}, {"time": now - 100 - dr.H4, "open": 1, "high": 2, "low": 1, "close": 2}]
        self.assertEqual(dr.h4_from_rows(rows, now), [[now - 100 - dr.H4, 1.0, 2.0, 1.0, 2.0]])

    def test_crypto_engine_h4_bars(self):
        now = 1_800_014_400 - 1_800_014_400 % dr.H4 + 10
        start = now - now % dr.H4 - dr.H4
        h1 = [[start + k * 3600, 10 + k, 20 + k, 5 - k, 11 + k, 1] for k in range(4)] + [[start + dr.H4, 1, 1, 1, 1, 1]]
        self.assertEqual(ce.h4_bars(h1, now), [[start, 10.0, 23.0, 2.0, 14.0]])


class EthStaged(unittest.TestCase):
    def make(self, tmp, day_loss=40.0):
        clock = Clock()
        s = json.loads(json.dumps(dr.ETH_SETTINGS))
        s.update(demo_on=True, day_loss=day_loss)
        with open(os.path.join(tmp, "settings.json"), "w") as f:
            json.dump(s, f)
        L, S = FakeDelta("L"), FakeDelta("S")
        d = dd.Demo(tmp, {"L": L, "S": S}, now=clock, coin="ETH", staged={"max": 9}, records=False)
        d.demo_on = True
        return d, L, S, clock

    def walk(self, d, L, S, clock, pxs):
        for p in pxs:
            clock.t += 10
            L.move(p)
            S.move(p)
            d.tick()

    def stop_of(self, fake):
        return [float(o["stop_price"]) for o in fake.orders_ if o.get("stop_order_type")]

    def test_pair_added_when_third_fills_and_stop_moves_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = self.make(tmp)
            self.walk(d, L, S, clock, [100.0, 100.0])
            first = d.sides["L"]["first"]
            self.assertAlmostEqual(self.stop_of(L)[0], round(first * 0.90, 2), places=2)
            step = 10 / 3.5
            third = first * (1 - step / 100) ** 3
            self.walk(d, L, S, clock, [first * (1 - step / 100) ** k - 0.01 for k in (1, 2)] + [third - 0.01, third - 0.01, third - 0.01])
            self.assertEqual(d.sides["L"]["stage"], 1)
            self.assertEqual(len(self.stop_of(L)), 1)   # one stop, the new one
            self.assertAlmostEqual(self.stop_of(L)[0], round(first * (1 - (10 + 2 * step) / 100), 2), places=2)
            st = d.state()["sides"]["L"]
            self.assertEqual(st["max"], 5)
            self.assertAlmostEqual(st["run_range"], round(10 + 2 * step, 4))
            lims = sorted(float(o["limit_price"]) for o in L.orders_ if not o.get("reduce_only") and not o.get("stop_order_type"))
            self.assertAlmostEqual(lims[-1], round(first * (1 - step / 100) ** 4, 2), places=2)   # the 4th average, one step on

    def test_day_limit_no_pair_stop_stays(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = self.make(tmp)
            self.walk(d, L, S, clock, [100.0, 100.0])
            d.day = {"d": d.day.get("d") or "", "L": -50.0, "S": 0.0}
            d.day_reset = lambda: None
            first = d.sides["L"]["first"]
            step = 10 / 3.5
            self.walk(d, L, S, clock, [first * (1 - step / 100) ** k - 0.01 for k in (1, 2, 3)] + [first * (1 - step / 100) ** 3 - 0.01] * 2)
            self.assertEqual(int(d.sides["L"].get("stage") or 0), 0)
            self.assertIn("सीमा", d.sides["L"]["stage_hold"])
            self.assertAlmostEqual(self.stop_of(L)[0], round(first * 0.90, 2), places=2)

    def test_loss_cap_stops_last_pair(self):
        st = dict(dr.ETH_SETTINGS["sides"]["L"])
        step = 10 / 3.5
        loss9 = dd.ladder_loss(dict(st, max_avg=9, range=10 + 6 * step))["loss"]
        self.assertLess(loss9, dr.ETH_SETTINGS["trade_loss_cap"])   # the default cap lets the owner's rule reach 9
        self.assertGreater(loss9, 150)

    def test_sol_without_stage_is_as_before(self):
        d = dd.Demo(tempfile.mkdtemp(), {})
        self.assertIsNone(d.staged)
        self.assertEqual(d.coin, "SOL")
        cf = dict(dd.SIDE_DEFAULT)
        self.assertIs(d.stage_cf({"stage": 2}, cf), cf)


def crypto_state(tmp, gold=None, at=None):
    p = os.path.join(tmp, "state.json")
    row = {"coin": "GOLD", "px": 3600.0, "px_age": 3, "adx": 25.0, "atr": 0.5, "groups": {"up": 3, "dn": 0}}
    row.update(gold or {})
    rows = [row] + [{"coin": c, "px": 100.0, "px_age": 2, "fund": 0.01} for c in ("SOL", "BTC", "ETH")]
    with open(p, "w") as f:
        json.dump({"at": at, "coins": rows, "settings": {"coin_fb": {"GOLD": {"base": 15.0, "lev": 10}}},
                   "fb_lines": {"f3_rr2": {"since": 1, "coins": {"SOL": 1.5, "GOLD": -0.5}}}}, f)
    return p


class RulesService(unittest.TestCase):
    def make(self, tmp, on=True):
        clock = Clock()
        pf = crypto_state(tmp, at=clock.t)
        r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
        g, b = Fake(px=3600.0, cv="0.001"), Fake(px=50000.0, cv="0.001")
        r.c = {"btc": b, "gold": g}
        if on:
            dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": True, "gold": True}})
        return r, g, b, clock

    def test_switches_off_at_start_and_demo_only(self):
        self.assertEqual(dr.clean_settings({})["on"], {"btc": False, "gold": False})
        self.assertFalse(dr.ETH_SETTINGS["demo_on"])
        self.assertTrue(dr.DEMO_ONLY)
        with self.assertRaises(dd.DeltaError):
            dr.Client("k", "s", base="https://api.india.delta.exchange")
        self.assertEqual(dr.Client("k", "s", sym="BTCUSD").sym, "BTCUSD")
        src = open(os.path.join(ROOT, "backend", "delta_rules.py")).read()
        self.assertNotIn("api.india.delta.exchange", src)
        with self.assertRaises(ValueError):
            dr.clean_cmd({"action": "live_on"})

    def test_gold_opens_with_stop_and_target_then_books_the_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g, b, clock = self.make(tmp)
            r.tick()
            po = r.m["gold"]["pos"]
            self.assertIsNotNone(po)
            self.assertEqual(po["side"], 1)
            d = r.m["gold"]["dist"]
            self.assertAlmostEqual(d, 0.8)   # 1.5 x ATR 0.5 = 0.75, at least 0.8
            stops = [o for o in g.orders_ if o.get("stop_order_type")]
            tps = [o for o in g.orders_ if o.get("reduce_only") and not o.get("stop_order_type")]
            self.assertEqual(len(stops), 1)
            self.assertEqual(len(tps), 1)
            self.assertAlmostEqual(float(tps[0]["limit_price"]), round(po["entry"] * (1 + 2 * d / 100), 2), places=2)
            g.move(po["entry"] * 1.02)
            clock.t += 10
            crypto_state(tmp, at=clock.t)
            r.tick()
            self.assertIsNone(r.m["gold"]["pos"])
            self.assertEqual(r.m["gold"]["trades"], 1)
            self.assertGreater(r.m["gold"]["pnl"], 0)
            self.assertEqual(g.orders_, [])   # the stop left on the flat position went too
            rows = [json.loads(x) for x in open(os.path.join(r.dir, "trades.jsonl"))]
            self.assertEqual(rows[-1]["rule"], "gold")
            self.assertFalse(rows[-1]["est"])

    def test_gold_flip_closes_and_day_limit_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g, b, clock = self.make(tmp)
            r.tick()
            self.assertIsNotNone(r.m["gold"]["pos"])
            clock.t += 10
            crypto_state(tmp, {"groups": {"up": 0, "dn": 3}}, at=clock.t)
            g.move(3590.0)
            r.tick()
            self.assertIsNone(r.m["gold"]["pos"])
            self.assertEqual(r.m["gold"]["last_why"], "flip")
            r.m["gold"]["pause"] = 0
            r.day("gold")["pnl"] = -20.0
            clock.t += 10
            r.tick()
            self.assertIsNone(r.m["gold"]["pos"])
            self.assertIn("सीमा", r.m["gold"]["note"])

    def test_gold_off_opens_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g, b, clock = self.make(tmp, on=False)
            r.tick()
            self.assertIsNone(r.m["gold"]["pos"])
            self.assertEqual(g.fills_ if hasattr(g, "fills_") else [], [])

    def test_btc_follows_the_rule_on_testnet_bars(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g, b, clock = self.make(tmp)
            r.settings["on"]["gold"] = False
            dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": True, "gold": False}})
            start = int(clock.t) - int(clock.t) % dr.H4 - 70 * dr.H4
            bars = [[start + i * dr.H4, 50000, 50300, 49700, 50000.0] for i in range(69)]
            b.bars = bars
            clock.t = start + 70 * dr.H4 + 120
            r.tick()   # first read only warms the rule up
            self.assertIsNone(r.m["btc"]["pos"])
            b.bars = bars + [[start + 69 * dr.H4, 50000, 51600, 50000, 51500.0]]
            clock.t += dr.H4
            b.move(51500.0)
            r.tick()
            po = r.m["btc"]["pos"]
            self.assertIsNotNone(po)
            self.assertEqual(po["side"], 1)
            ru = r.m["btc"]["rule"]
            want = min(1000.0, 5.0 / (2.5 * ru["atr"] / 51500.0))
            self.assertEqual(po["size"], int(want / (51500.0 * 0.001)))
            stop = [float(o["stop_price"]) for o in b.orders_ if o.get("stop_order_type")]
            self.assertEqual(len(stop), 1)
            self.assertAlmostEqual(stop[0], round(ru["stop"] - ru["atr"], 1), places=0)   # safety stop 1 ATR past the rule's stop
            sig = [json.loads(x) for x in open(os.path.join(r.dir, "signals.jsonl"))]
            self.assertEqual(sig[-1]["ev"][0][0], "enter")

    def test_btc_lot_too_big_says_so(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g, b, clock = self.make(tmp)
            dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": True, "gold": False}, "stake_btc": 100})
            start = int(clock.t) - int(clock.t) % dr.H4 - 70 * dr.H4
            bars = [[start + i * dr.H4, 50000, 52000, 48000, 50000.0] for i in range(69)]
            b.bars = bars
            clock.t = start + 70 * dr.H4 + 120
            r.tick()
            b.bars = bars + [[start + 69 * dr.H4, 50000, 52000, 50000, 51500.0]]
            clock.t += dr.H4
            b.move(51500.0)
            r.tick()
            self.assertIsNone(r.m["btc"]["pos"])
            self.assertIn("lot", r.m["btc"]["note"])

    def test_record_table_every_rule_every_coin(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g, b, clock = self.make(tmp, on=False)
            for k in range(3):
                clock.t += 10
                crypto_state(tmp, at=clock.t)
                r.tick()
            st = json.load(open(os.path.join(r.dir, "state.json")))
            rows = st["table"]["rows"]
            for coin in ("SOL", "BTC", "ETH", "GOLD"):
                self.assertIn("h8", rows[coin])
                self.assertIn("h32", rows[coin])
            self.assertEqual(rows["SOL"]["f3"], 1.5)
            self.assertEqual(rows["GOLD"]["f3"], -0.5)

    def test_paper_hedge_staged_adds_pairs(self):
        st = {}
        h = dr.PaperHedge(st, True)
        out = []
        h.step(0, 100.0, out, "ETH", "h32")
        step = 10 / 3.5
        for k in (1, 2, 3):
            h.step(k, 100 * (1 - step / 100) ** k - 0.001, out, "ETH", "h32")
        self.assertEqual(st["L"]["n"], 3)
        self.assertEqual(st["L"]["stage"], 1)
        self.assertEqual(h.cf(st["L"])["max_avg"], 5)
        h.step(9, 100 * (1 - (10 + 6 * step) / 100) - 0.01, out, "ETH", "h32")   # past the stop of the full 9
        lo = [x for x in out if x["side"] == "L"]
        self.assertEqual(lo[-1]["why"], "stop")
        self.assertEqual(lo[-1]["n"], 9)

    def test_command_routes_eth_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, g, b, clock = self.make(tmp, on=False)
            dd._write(os.path.join(r.dir, "cmd.json"), {"action": "eth_on"})
            r.take_cmd()
            self.assertEqual(json.load(open(os.path.join(r.eth.dir, "cmd.json")))["action"], "demo_on")
            dd._write(os.path.join(r.dir, "cmd.json"), {"action": "btc_on"})
            r.take_cmd()
            self.assertTrue(r.settings["on"]["btc"])
            self.assertFalse(r.settings["on"]["gold"])
            log = [json.loads(x) for x in open(os.path.join(r.dir, "settings-log.jsonl"))]
            self.assertEqual(log[-1]["changed"], {"on.btc": True})


class Ops(unittest.TestCase):
    def test_keymove_knows_the_rule_accounts(self):
        spec = importlib.util.spec_from_file_location("keymove93", os.path.join(ROOT, "ops", "delta_demo_keymove.py"))
        km = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(km)
        self.assertEqual(km.env_name("L"), "DELTA_DEMO_L")
        self.assertEqual(km.env_name("C"), "DELTA_RULES_C")
        self.assertEqual(dr.keys_from_env({"DELTA_RULES_A_KEY": "k1234567", "DELTA_RULES_A_SECRET": "s1234567"}), {"A": ("k1234567", "s1234567")})

    def test_backup_patch_records_not_keys(self):
        spec = importlib.util.spec_from_file_location("bk93", os.path.join(ROOT, "ops", "backup_b693_patch.py"))
        bk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bk)
        src = "FILES = []\nPRIV = 'x'\n" + bk.ANCHOR + "    pass\n"
        out = bk.patch(src)
        self.assertIn("delta-rules/trades.jsonl", out)
        self.assertIn("delta-rules/eth/trades.jsonl", out)
        self.assertNotIn("keys", out.replace("keys-flag", ""))
        self.assertIsNone(bk.patch(out))

    def test_away_script_installs_rules_testnet_only(self):
        s = open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh")).read()
        self.assertIn('grep -q "^DEMO_ONLY = True" "$WORK/delta_rules.py"', s)
        self.assertIn('! grep -q "api.india.delta.exchange" "$WORK/delta_rules.py"', s)
        self.assertIn("botking-delta-rules.service", s)
        self.assertIn("inbox-C.json", s)
        self.assertIn("backup_b693_patch.py", s)


class Page(unittest.TestCase):
    def full_rules(self, tmp):
        clock = Clock()
        pf = crypto_state(tmp, at=clock.t)
        r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
        r.c = {"btc": Fake(px=50000.0, cv="0.001"), "gold": Fake(px=3600.0, cv="0.001")}
        dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": False, "gold": True}})
        r.tick()
        st = json.load(open(os.path.join(r.dir, "state.json")))
        st.update(ok=True, keys={"A": True, "B": False, "C": True})
        return st

    def test_rules_part_paints_without_layout_faults(self):
        sys.path.insert(0, os.path.join(ROOT, "src"))
        import flet as ft
        import delta_demo_page as dp
        from test_b677_delta_demo import _layout_faults, B677HotfixPageStates

        class P:
            def run_task(self, *a):
                pass

            def open(self, *a):
                pass
        with tempfile.TemporaryDirectory() as tmp:
            rs = self.full_rules(tmp)
            sol = B677HotfixPageStates("test_no_key_page_reaches_the_short_card_and_key_box")._states()["no_key"]
            cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "CALL", "PUT")}
            for state in (rs, {"ok": False, "reason": "RULES_NOT_RUNNING"}):
                p = dp.DemoPanel(ft, P(), object(), cols, lambda: False, cache={"demo_state": sol, "rules_state": state})
                p.paint()
                self.assertEqual(_layout_faults(ft, p.control), [])
                text = p.page_text()
                self.assertIn("हर कॉइन पर एक नियम", text)
            text = self._text(ft, dp, P, cols, sol, rs)
            for w in ("SOL • हेज (अभी वाला)", "ETH • हेज 3 + 2", "BTC • 4 घंटे की चाल", "सोना • लक्ष्य 2 गुना", "पहले से Delta पर लगे औसत भर सकते हैं",
                      "ETH LONG (खाता A) key: सहेजी है", "BTC + सोना (खाता C) key: चल रही ✓"):   # B696: key C worked in this run
                self.assertIn(w, text)

    def _text(self, ft, dp, P, cols, sol, rs):
        p = dp.DemoPanel(ft, P(), object(), cols, lambda: False, cache={"demo_state": sol, "rules_state": rs})
        p.paint()
        return p.page_text()

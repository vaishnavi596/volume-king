import sys, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import trade_advisor as ta  # noqa: E402

IST_OFF = 19800
FIXED_NOW = 1_796_036_400.0 // 60 * 60   # a weekday afternoon IST: yesterday and today both have bars


def make(now, drift=0.04, n_prev=120, n_today=120, start=100.0):
    day0 = (int(now) + IST_OFF) // 86400 * 86400 - IST_OFF
    bars, p = [], start
    for d, n in ((-1, n_prev), (0, n_today)):
        t0 = day0 + d * 86400 + (9 * 60 + 15) * 60
        for i in range(n):
            t = t0 + i * 60
            if t + 60 > now:
                break
            o, c = p, p + drift + (0.03 if i % 2 else -0.03)
            bars.append([t, o, max(o, c) + 0.05, min(o, c) - 0.05, c, 1000.0])
            p = c
    return bars


def daily(now, n=40, rng=2.0, up=True):
    out, p = [], 80.0
    day0 = (int(now) + IST_OFF) // 86400 * 86400 - IST_OFF
    for i in range(n, 0, -1):
        o = p
        c = p + (0.3 if up else -0.3)
        out.append([day0 - i * 86400 + 4 * 3600, o, max(o, c) + rng / 2, min(o, c) - rng / 2, c, 1e6])
        p = c
    return out


def ctx_for(now, up=True, box=None, scan=None, tone="NEUTRAL"):
    bars = make(now, 0.04 if up else -0.04)
    return ta.build_context(bars, daily(now, up=up), box, scan, tone, now)


BULL_BOX = {"T": {"b": 70, "s": 30}, "C": {"b": 65, "s": 35}, "F": {"b": 60, "s": 40}, "O": {"b": 62, "s": 38}, "M": {"h60": {"lean": "BULLISH"}}}
BEAR_BOX = {"T": {"b": 30, "s": 70}, "C": {"b": 35, "s": 65}, "F": {"b": 40, "s": 60}, "O": {"b": 38, "s": 62}, "M": {"h60": {"lean": "BEARISH"}}}
UP_SCAN = {tf: {"bias": "BULLISH"} for tf in ("1m", "5m", "15m")}
DOWN_SCAN = {tf: {"bias": "BEARISH"} for tf in ("1m", "5m", "15m")}


class Suggest(unittest.TestCase):
    def setUp(self):
        self.now = FIXED_NOW

    def test_buy_suggestion_has_stop_below_target_above_and_reasons(self):
        ctx = ctx_for(self.now, True, BULL_BOX, UP_SCAN, "GOOD")
        s = ta.suggest("BUY", ctx)
        self.assertTrue(s["ok"])
        self.assertLess(s["stop"], s["price"]); self.assertGreater(s["target"], s["price"])
        self.assertGreaterEqual(s["rr"], 1.0)
        self.assertIn(s["verdict"], ("सही", "सावधान"))
        if s["day_range_left"] < 0.3 * s["avg_range"]["10d"]:
            self.assertEqual(s["verdict"], "सावधान")          # today's usual range is already used up
        self.assertIn("5d", s["avg_range"])

    def test_sell_against_the_market_is_not_recommended(self):
        ctx = ctx_for(self.now, True, BULL_BOX, UP_SCAN, "GOOD")
        s = ta.suggest("SELL", ctx)
        self.assertLess(s["agree_pct"], 45)
        self.assertEqual(s["verdict"], "न लें")
        self.assertGreater(s["stop"], s["price"]); self.assertLess(s["target"], s["price"])


class Assess(unittest.TestCase):
    def setUp(self):
        self.now = FIXED_NOW

    def pos(self, ctx, entry_shift=0.0, side="BUY", **kw):
        px = ctx["price"]
        entry = px - entry_shift
        d = 1 if side == "BUY" else -1
        base = {"id": "p1", "symbol": "X", "side": side, "qty": 10, "entry": entry, "stop": entry - d * 1.0,
                "target": entry + d * 3.0, "opened_at": self.now - 600, "status": "OPEN"}
        base.update(kw)
        return base

    def test_market_reversed_means_exit(self):
        ctx = ctx_for(self.now, False, BEAR_BOX, DOWN_SCAN, "BAD")           # market now falling
        out = ta.assess(self.pos(ctx, 0.2, "BUY"), ctx, self.now)
        self.assertEqual(out["action"], "EXIT")
        self.assertEqual(out["level"], "act")

    def test_in_profit_with_market_agreeing_raises_stop(self):
        ctx = ctx_for(self.now, True, BULL_BOX, UP_SCAN, "GOOD")
        out = ta.assess(self.pos(ctx, 1.4, "BUY"), ctx, self.now)             # +1.4 R
        self.assertEqual(out["action"], "RAISE_STOP")
        self.assertGreater(out["new_stop"], out["px"] - 1.4 - 1.0)            # above the old stop
        self.assertLess(out["new_stop"], out["px"])

    def test_healthy_trade_is_hold(self):
        ctx = ctx_for(self.now, True, BULL_BOX, UP_SCAN, "GOOD")
        out = ta.assess(self.pos(ctx, 0.2, "BUY"), ctx, self.now)
        self.assertEqual(out["action"], "HOLD")
        self.assertEqual(out["level"], "ok")

    def test_stale_flat_trade_gets_time_review(self):
        ctx = ctx_for(self.now, True, BULL_BOX, UP_SCAN, "GOOD")
        out = ta.assess(self.pos(ctx, 0.0, "BUY", opened_at=self.now - 100 * 60), ctx, self.now)
        self.assertEqual(out["action"], "REVIEW")

    def test_averaging_down_only_when_structure_holds(self):
        good = ctx_for(self.now, True, BULL_BOX, UP_SCAN, "GOOD")
        lvl = {"levels": [{"price": 1.0, "lots": 1}], "kind": "OPTION", "symbol": "X 100 CE 29Dec26", "fills": [{"price": 100.0, "qty": 10}]}
        p = self.pos(good, 0.0, "BUY", entry=good["price"] * 1.0, stop=good["price"] * 1.0 - 1.0, **{k: v for k, v in lvl.items()})
        p["entry"] = good["price"] + 0.5; p["fills"] = [{"price": good["price"] + 0.5, "qty": 10}]
        p["stop"] = p["entry"] - 1.0
        out = ta.assess(p, good, self.now)
        self.assertIn(out["action"], ("AVERAGE_OK", "HOLD"))
        weak = ctx_for(self.now, True, {"T": {"b": 30, "s": 70}, "C": {"b": 40, "s": 60}, "F": {"b": 45, "s": 55}}, {"1m": {"bias": "BEARISH"}, "5m": {"bias": "BEARISH"}}, "BAD")
        out2 = ta.assess(p, weak, self.now)
        self.assertNotEqual(out2["action"], "AVERAGE_OK")

    def test_advice_never_orders(self):
        src = (ROOT / "backend" / "trade_advisor.py").read_text()
        for bad in ("requests", "urllib", "post(", ".open(", ".close("):
            self.assertNotIn(bad, src)


class Wiring(unittest.TestCase):
    def test_routes_installer_and_runner(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
        for t in ('"/clone-v2/paper/advice"', '"/clone-v2/paper/suggest"', "advice-journal.jsonl", "paper-advice"):
            self.assertIn(t, gw)
        ins = (ROOT / "ops" / "install_server_away_20261127.sh").read_text()
        self.assertIn("trade_advisor.py", ins)
        run = (ROOT / "backend" / "clone_signal_runner.py").read_text()
        self.assertIn("target=daily_fetch_loop", run)
        self.assertIn("/clone-v2/market/daily", run)


if __name__ == "__main__":
    unittest.main()


class OptionEntry(unittest.TestCase):
    def test_black_scholes_basics(self):
        c, p = ta.bs_price(100, 100, 0.1, 0.2, True), ta.bs_price(100, 100, 0.1, 0.2, False)
        self.assertAlmostEqual(c, p, places=6)                         # zero rate, ATM: put-call parity
        iv = ta.implied_vol(c, 100, 100, 0.1, True)
        self.assertAlmostEqual(iv, 0.2, places=3)
        self.assertIsNone(ta.implied_vol(5.0, 110, 100, 0.1, True))      # premium <= intrinsic: no IV

    def _plan(self, call, ctx, strike_shift=0, premium=None):
        spot = ctx["price"]
        exp = t_now() + 3 * 86400
        K = round(spot + strike_shift)
        prem = premium or ta.bs_price(spot, K, 3 / 365.0, 0.18, call)
        return ta.option_entry(call, spot, K, exp, prem, ctx, t_now()), prem

    def test_max_pay_is_where_risk_reward_is_exactly_one_and_a_half(self):
        ctx = ctx_for(t_now(), True, BULL_BOX, UP_SCAN, "GOOD")
        out, prem = self._plan(True, ctx)
        self.assertTrue(out["ok"])
        x = out["max_pay"]
        self.assertAlmostEqual((out["target_premium"] - x) / (x - out["stop_premium"]), 1.5, places=1)
        self.assertLess(out["stop_premium"], prem)
        self.assertGreater(out["target_premium"], prem)

    def test_against_the_market_is_avoid_and_with_it_is_not(self):
        bull = ctx_for(t_now(), True, BULL_BOX, UP_SCAN, "GOOD")
        self.assertNotEqual(self._plan(True, bull)[0]["plan"], "AVOID")
        self.assertEqual(self._plan(False, bull)[0]["plan"], "AVOID")    # buying a PUT while everything points up

    def test_extended_underlying_waits_for_a_cheaper_premium(self):
        ctx = ctx_for(t_now(), True, BULL_BOX, UP_SCAN, "GOOD")
        ctx["vwap"] = ctx["price"] - 3 * ctx["atr5"]                     # price far above VWAP
        out, prem = self._plan(True, ctx)
        self.assertEqual(out["plan"], "WAIT")                              # never "buy now" on an extended chart
        if out["wait"]:
            self.assertLess(out["wait"][0]["premium"], prem)
        self.assertTrue(any("चढ़ा" in n for n in out["notes"]))

    def test_expiry_day_warning(self):
        ctx = ctx_for(t_now(), True, BULL_BOX, UP_SCAN, "GOOD")
        spot = ctx["price"]
        out = ta.option_entry(True, spot, round(spot), t_now() + 6 * 3600, ta.bs_price(spot, round(spot), 6 / 24 / 365, 0.2, True), ctx, t_now())
        self.assertTrue(any("एक्सपायरी" in n for n in out["notes"]))

    def test_route_exists(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
        self.assertIn('"/clone-v2/paper/option-entry"', gw)


def t_now():
    return FIXED_NOW


class OptionWithoutPriceB346(unittest.TestCase):
    def test_no_fake_advice_without_live_option_price(self):
        now = 1_800_000_000.0
        ctx = ctx_for(now)
        pos = {"id": "o1", "kind": "OPTION", "symbol": "NIFTY 25000 PE 29Dec26", "side": "BUY", "entry": 28.6, "stop": 22.88, "target": 32.89,
               "fills": [{"price": 28.6, "qty": 700}], "opened_at": now - 600}
        out = ta.assess(pos, ctx, now, None)
        self.assertEqual(out["action"], "HOLD"); self.assertIsNone(out["r"]); self.assertIsNone(out["new_stop"])
        out2 = ta.assess(pos, ctx, now, 30.0)       # with a real option price the normal logic runs again
        self.assertIsNotNone(out2["r"])

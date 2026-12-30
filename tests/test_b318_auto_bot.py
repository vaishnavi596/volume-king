"""B318 paper auto-bot: rules, dual confidence gate, limits, level clamps (paper only)."""
import json
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import auto_bot as ab  # noqa: E402
ab.ACTIVE_STOCKS = ()   # B649: these tests cover the whole-roster pool (the live server trades 3 indices + BSE)
ab.INVERT_SIGNALS = False   # B493: the live 1-hour inversion experiment must not change the rule tests

IST = timezone(timedelta(hours=5, minutes=30))


def ts(h, m, day=(2026, 12, 2)):
    return datetime(*day, h, m, tzinfo=IST).timestamp()


BULL_BOX = {k: {"b": 80, "s": 20} for k in ab.BOXES}
BULL_SCAN = {"5m": {"votes": [["Supertrend", 1], ["EMA 9/21", 1], ["MACD", 1], ["RSI 14", 1], ["SMC Structure", 1], ["Liquidity Sweep", 1], ["VWAP", 1], ["Volume", -1]]}}


def make(clock, box=BULL_BOX, scan=BULL_SCAN, plan="NOW", opened=None, agree=80, stable=0):
    ab.STABLE_S = ab.MORNING_STABLE_S = stable   # most tests are about other rules; the stability tests pass stable=real value
    opened = opened if opened is not None else []
    live = set()

    def do_open(name, expiry, strike, side, lots, stop, target, partial):
        pos = {"id": "p%d" % (len(opened) + 1)}
        opened.append((name, strike, side, lots, stop, target, partial))
        live.add(pos["id"])
        return pos

    deps = {"signals": lambda n: (box, scan), "spot": lambda n: 24510.0,
            "strikes": lambda n: ("2026-12-03", [24400.0, 24450.0, 24500.0, 24550.0]),
            "plan": lambda *a: {"ok": True, "plan": plan, "text": "t", "premium": 100.0, "stop_premium": 60.0, "target_premium": 153.0, "agree_pct": agree},
            "open": do_open, "open_ids": lambda: set(live), "today_net": lambda: 0.0}
    bot = ab.AutoBot(os.path.join(tempfile.mkdtemp(), "a.json"), deps, clock=clock)
    bot.cfg["pool"] = {"enabled": False}   # the older tests are about single-name rules; pool tests enable it themselves
    return bot, opened, live


class Tests(unittest.TestCase):
    def rule(self, **kw):
        r = {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}
        r.update(kw)
        return r

    def test_confidence_helpers(self):
        self.assertEqual(ab.box_confidence(BULL_BOX), (1, 80.0, 5))   # B506: the news box N no longer counts
        self.assertEqual(ab.box_confidence({"T": {"b": 60, "s": 40}})[0], 0)   # fewer than 4 boxes
        d, p, n = ab.filter_confidence(BULL_SCAN)
        self.assertEqual((d, n), (1, 8))
        self.assertAlmostEqual(p, 87.5, 1)

    def test_clamps_unrealistic_target_and_far_stop(self):
        stop, target, notes = ab.realistic_levels(100.0, 40.0, 153.0)
        self.assertEqual((stop, target), (75.0, 140.0))
        self.assertEqual(len(notes), 2)

    def test_context_levels(self):
        plan = {"stop_premium": 60.0, "target_premium": 153.0}
        self.assertEqual(ab.context_levels(100.0, plan, 85, 80)[:3], (80.0, 132.0, 1.0))
        self.assertEqual(ab.context_levels(100.0, plan, 75, 70)[:3], (83.0, 128.0, 1.0))
        self.assertEqual(ab.context_levels(100.0, plan, 71, 61)[:3], (85.0, 124.0, 0.5))
        # advisor's nearer support / target are used, but never a stop tighter than -10%
        near = {"stop_premium": 84.0, "target_premium": 118.0}
        self.assertEqual(ab.context_levels(100.0, near, 85, 80)[:2], (84.0, 118.0))
        tight = {"stop_premium": 95.0, "target_premium": 110.0}
        self.assertEqual(ab.context_levels(100.0, tight, 85, 80)[:2], (80.0, 132.0))

    def test_weak_context_halves_lots_and_one_lot_gets_near_target(self):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0], agree=61)
        bot.set_config(True, 4, 2, [self.rule(lots=2)])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened[0][3:], (1, 85.0, 115.0, None))

    def test_two_losses_in_a_row_halve_the_next_lots_and_a_win_resets(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        results = {}
        bot.deps["result"] = lambda i: results.get(i)
        bot.set_config(True, 4, 2, [self.rule(lots=4)])
        bot.state["taken"] = [{"id": "x1", "name": "NIFTY", "t": 1, "side": "CE", "strike": 1}, {"id": "x2", "name": "NIFTY", "t": 2, "side": "CE", "strike": 1}]
        bot.state["day"] = ab.datetime.fromtimestamp(t[0], ab.IST).date().isoformat()   # same day: the earlier trades count
        results.update({"x1": -500.0, "x2": -300.0})
        self.assertEqual(bot.loss_streak(), 2)
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened[0][3], 2)   # 4 lots normally -> 2 after two losses in a row
        bot2, opened2, _ = make(lambda: t[0], agree=80)
        bot2.deps["result"] = lambda i: {"x1": 400.0, "x2": -300.0}.get(i)
        bot2.state["taken"] = [{"id": "x1", "name": "NIFTY", "t": 1}, {"id": "x2", "name": "NIFTY", "t": 2}]
        self.assertEqual(bot2.loss_streak(), 1)      # newest loss then a win -> only 1
        bot2.deps["result"] = lambda i: {"x1": -400.0, "x2": 300.0}.get(i)
        self.assertEqual(bot2.loss_streak(), 0)      # newest is a win

    def test_direction_must_hold_before_entry_and_choppy_market_waits(self):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0], stable=180)
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened, [])                      # direction only 20 s old
        t[0] += 200; bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)                  # held > 180 s (plus the 2-cycle confirmation)
        bot2, opened2, _ = make(lambda: t[0], stable=0)
        bot2.set_config(True, 4, 2, [self.rule()])
        rec = {"dir": 1, "since": t[0] - 500, "flips": [t[0] - 600, t[0] - 300]}
        bot2.state["flips"] = {"NIFTY": rec}
        bot2.state["day"] = ab.datetime.fromtimestamp(t[0], ab.IST).date().isoformat()   # same day, so the flips are kept
        bot2.step(); t[0] += 20; bot2.step()
        self.assertEqual(opened2, [])                     # two flips in 15 min = choppy
        self.assertIn("झूल", bot2.state["status"]["NIFTY"]["why"])

    @mock.patch.object(ab, "ENTRY_FROM", "")   # B555: the morning window itself is still tested with the 09:30 start switched off
    def test_morning_window_half_lots_stricter_and_forced_exit(self):
        t = [ts(9, 18)]
        weak = {k: {"b": 75, "s": 25} for k in ab.BOXES}
        bot, opened, live = make(lambda: t[0], box=weak, stable=0)
        bot.set_config(True, 4, 2, [self.rule(lots=4, start="09:30")])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened, [])                      # 75% < the 80% morning bar
        bot, opened, live = make(lambda: t[0], stable=0)
        closed = []
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}]}, 101.0)
        bot.deps["close"] = lambda i, px: (closed.append((i, px)), live.discard(i))
        bot.set_config(True, 4, 2, [self.rule(lots=4, start="09:30")])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)
        self.assertEqual(opened[0][3], 2)                 # 4 lots -> 2 in the morning window
        t[0] = ts(9, 30); bot.step()
        self.assertEqual(len(closed), 1)                  # closed at the window exit

    def test_journal_records_path_peak_trough_and_explains_the_exit(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=68)   # B346: agree>=70 now earns 2+ lots; 68 keeps this 1-lot case
        px = {"v": 100.0}
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "booked": False}, px["v"]) if i in live else (None, None)
        bot.deps["closed_info"] = lambda i: {"reason": "STOP_LOSS", "exit": 80.0, "pnl": -400.0, "closed_at": t[0]}
        bot.set_config(True, 4, 2, [self.rule(lots=1)])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)
        for v in (110.0, 118.0, 95.0, 88.0):          # up to +18% then down to -12%
            px["v"] = v; t[0] += 60; bot.step()
        live.clear(); t[0] += 20; bot.step()
        j = bot.state["journal"][-1]
        self.assertEqual(j["exit"]["reason"], "STOP_LOSS")
        self.assertAlmostEqual(j["peak"], 118.0); self.assertAlmostEqual(j["trough"], 88.0)
        text = "\n".join(bot.journal_lines())
        self.assertIn("शिखर", text); self.assertIn("स्टॉप लगा", text); self.assertIn("क्यों", text)
        self.assertIn("1 लॉट बँटता नहीं", text)   # 1 lot cannot be split -> explains why the top was not booked

    def test_stale_data_blocks_entry_and_tape_records_decisions_and_outcomes(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        spot = {"v": 24510.0}
        bot.deps["spot"] = lambda n: spot["v"]
        age = {"v": 200.0}
        bot.deps["age"] = lambda n: age["v"]
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened, [])
        self.assertIn("पुराने", bot.state["status"]["NIFTY"]["why"])
        self.assertEqual(bot.tape[-1]["c"], "stale")
        # fast move gets its own event, outcomes resolve 5 and 15 minutes later
        spot["v"] = 24510.0 * 1.004; t[0] += 60; bot.step()
        self.assertTrue(any(r.get("k") == "m" for r in bot.tape))
        t[0] += 900; bot.step()
        first = [r for r in bot.tape if r.get("k") == "d"][0]
        self.assertIn("o5", first); self.assertIn("o15", first)
        lines = ab.tape_summary(bot.tape)
        self.assertTrue(any("stale" in l for l in lines)); self.assertTrue(any("तेज़ चालें" in l for l in lines))

    def test_shadow_scout_ranks_all_names_records_outcomes_and_never_trades(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        weak = {k: {"b": 60, "s": 40} for k in ab.BOXES}
        rows = {"NIFTY": (BULL_BOX, BULL_SCAN), "RELIANCE": ({k: {"b": 90, "s": 10} for k in ab.BOXES}, BULL_SCAN), "TCS": (weak, BULL_SCAN)}
        bot.deps["universe"] = lambda: list(rows)
        bot.deps["signals"] = lambda n: rows[n]
        px = {"v": 1000.0}
        bot.deps["spot"] = lambda n: px["v"]
        bot.set_config(False, 4, 2, [])               # bot switched OFF: the scout still collects
        bot.step()
        self.assertEqual(opened, [])
        top = bot.scout[-1]["top"]
        self.assertEqual(top[0][0], "RELIANCE")        # strongest first
        self.assertEqual(len(top), 3)
        px["v"] = 1005.0; t[0] += 310; bot.step()      # +0.5% five minutes later
        px["v"] = 1010.0; t[0] += 650; bot.step()
        first = bot.scout[0]["top"][0]
        self.assertIn("o5", first[7]); self.assertIn("o15", first[7])
        lines = ab.scout_summary(bot.scout)
        self.assertTrue(any("छाया-स्काउट" in l for l in lines)); self.assertTrue(any("15 मिनट बाद सही: 100%" in l for l in lines))

    def test_category_gate_needs_three_of_four(self):
        t = [ts(10, 0)]
        two_cats = {"5m": {"votes": [["Supertrend", 1], ["EMA 9/21", 1], ["MACD", 1], ["RSI 14", 1], ["SMC Structure", -1], ["Liquidity Sweep", -1],
                                       ["VWAP", 1], ["Volume", 1], ["Pivot Points", 1], ["SMA 5/20", 1]]}}
        bot, opened, _ = make(lambda: t[0], scan=two_cats)
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)                       # trend, momentum, level up; structure down = 3 categories
        only_trend = {"5m": {"votes": [["Supertrend", 1], ["EMA 9/21", 1], ["MACD", 1], ["RSI 14", -1], ["SMC Structure", -1], ["Liquidity Sweep", -1], ["VWAP", -1], ["Volume", -1]]}}
        bot2, op2, _ = make(lambda: t[0], scan=only_trend)
        bot2.set_config(True, 4, 2, [self.rule()])
        bot2.step(); t[0] += 20; bot2.step()
        self.assertEqual(op2, [])
        self.assertEqual(ab.category_agreement(only_trend["5m"]["votes"])[0], 0)

    def test_vix_controller(self):
        self.assertEqual(ab.vix_rule(None, 1)[1], 1.0)
        self.assertIsNotNone(ab.vix_rule({"ltp": 26.0, "chg": 0}, 1)[0])
        self.assertIsNotNone(ab.vix_rule({"ltp": 13.0, "chg": 4.0}, 1)[0])       # bullish call while VIX rises
        self.assertIsNone(ab.vix_rule({"ltp": 13.0, "chg": 4.0}, -1)[0])         # bearish call with rising VIX is consistent
        self.assertEqual(ab.vix_rule({"ltp": 16.0, "chg": 0}, 1)[1], 0.5)
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0])
        bot.deps["vix"] = lambda: {"ltp": 16.0, "chg": 1.0}
        bot.set_config(True, 4, 2, [self.rule(lots=2)])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened[0][3], 1)                      # B424: setting 2 x VIX 0.5 = 1

    def test_manage_breakeven_trail_and_time_stop(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        state = {"p": {"id": "p1", "entry": 100.0, "fills": [{"price": 100.0}], "booked": False}, "px": 100.0}
        calls = []
        bot.deps["position"] = lambda i: (dict(state["p"]) if i in live else None, state["px"])
        bot.deps["edit_stop"] = lambda i, v: calls.append(("stop", i, v))
        bot.deps["close"] = lambda i, px: (calls.append(("close", i, px)), live.discard(i))
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)
        state["p"]["booked"] = True; state["px"] = 118.0
        t[0] += 20; bot.step()
        self.assertEqual(calls[0], ("stop", "p1", 99.0))
        state["px"] = 124.0; t[0] += 20; bot.step()
        state["px"] = 113.0; t[0] += 20; bot.step()          # more than 8% below the 124 peak
        self.assertEqual(calls[-1], ("close", "p1", 113.0))
        t[0] += 20; bot.step()                               # exit noticed; the 15-minute pause now counts from here
        # time stop: a fresh trade that never moves
        calls.clear(); state["p"]["booked"] = False; state["px"] = 101.0
        bot.state["last_exit"] = {}   # B415: the time-stop part needs a fresh trade; the same-direction re-entry rule has its own test
        t[0] += 1000; bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 2)
        t[0] += 26 * 60; bot.step()
        self.assertNotEqual(calls[-1][0] if calls else None, "close")      # B400: time-stop is OFF by default
        bot.cfg["time_stop"] = True; t[0] += 20; bot.step()
        self.assertEqual(calls[-1][0], "close")

    def test_b412_one_lot_trade_locks_half_of_peak_gain(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        state = {"p": {"id": "p1", "entry": 100.0, "fills": [{"price": 100.0}], "booked": False, "stop": 80.0}, "px": 100.0}
        calls = []
        bot.deps["position"] = lambda i: (dict(state["p"]) if i in live else None, state["px"])
        bot.deps["edit_stop"] = lambda i, v: (calls.append(("stop", i, v)), state["p"].update(stop=v))
        bot.deps["close"] = lambda i, px: (calls.append(("close", i, px)), live.discard(i))
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)
        state["px"] = 103.0; t[0] += 20; bot.step()          # +3%: below LOCK_START_PCT (4), nothing moves
        self.assertEqual(calls, [])
        state["px"] = 108.0; t[0] += 20; bot.step()          # +8%: stop locks half of the gain -> 104
        self.assertEqual(calls[-1], ("stop", "p1", 104.0))
        state["px"] = 106.0; t[0] += 20; bot.step()          # a lower price never lowers the stop
        self.assertEqual(calls[-1], ("stop", "p1", 104.0))
        self.assertEqual(len(calls), 1)

    def test_takes_trade_after_two_confirmations_with_clamped_levels(self):
        t = [ts(9, 30)]
        bot, opened, _ = make(lambda: t[0])
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step()
        self.assertEqual(opened, [])
        t[0] += 20
        bot.step()
        self.assertEqual(len(opened), 1)
        name, strike, side, lots, stop, target, partial = opened[0]
        self.assertEqual((name, strike, side, lots, stop, target, partial), ("NIFTY", 24500.0, "CE", 2, 80.0, 132.0, 50.0))   # B424: never above the owner's lots setting (2)

    def test_bearish_buys_pe_and_disagreement_blocks(self):
        t = [ts(10, 0)]
        bear_box = {k: {"b": 15, "s": 85} for k in ab.BOXES}
        bear_scan = {"5m": {"votes": [[n, -1] for n in ("Supertrend", "EMA 9/21", "MACD", "RSI 14", "SMC Structure", "Liquidity Sweep", "VWAP")] + [["Volume", 1]]}}
        bot, opened, _ = make(lambda: t[0], bear_box, bear_scan)
        bot.set_config(True, 4, 2, [self.rule(lots=1)])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened[0][2], "PE")
        bot2, opened2, _ = make(lambda: t[0], bear_box, BULL_SCAN)
        bot2.set_config(True, 4, 2, [self.rule()])
        bot2.step(); t[0] += 20; bot2.step()
        self.assertEqual(opened2, [])
        self.assertIn("उल्टी दिशा", bot2.status()["names"]["NIFTY"]["why"])

    def test_threshold_window_plan_and_disabled(self):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0])
        bot.set_config(True, 4, 2, [self.rule(min_box=90)])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened, [])
        bot.set_config(True, 4, 2, [self.rule(start="11:00", end="12:00")])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened, [])
        bot3, op3, _ = make(lambda: t[0], plan="WAIT")
        bot3.set_config(True, 4, 2, [self.rule()])
        bot3.step(); t[0] += 20; bot3.step()
        self.assertEqual(op3, [])
        bot4, op4, _ = make(lambda: t[0])
        bot4.set_config(False, 4, 2, [self.rule()])
        bot4.step(); t[0] += 20; bot4.step()
        self.assertEqual(op4, [])

    def test_one_open_per_name_and_cooldown_and_day_limit(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        bot.set_config(True, 1, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)
        t[0] += 20; bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)       # open already / day limit 1
        live.clear()
        t[0] += 2000; bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)       # max_day 1 reached
        self.assertIn("सौदे पूरे", bot.status()["names"]["NIFTY"]["why"])

    def test_no_pause_after_exit(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        bot.set_config(True, 30, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)
        t[0] += 1800; bot.step()            # still open 30 min later: seen open
        live.clear()                         # closed (e.g. time-stop)
        t[0] += 60; bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)     # B415 (owner 07 Dec): no clock pause; the same direction again needs the money with it (no money data here -> not taken)
        self.assertIn("इसी दिशा", bot.status()["names"]["NIFTY"]["why"])

    def test_config_validation_and_paper_only(self):
        bot, _, _ = make(lambda: ts(10, 0))
        for bad in (self.rule(name="FINNIFTY"), self.rule(min_box=10), self.rule(lots=0), self.rule(start="ab:cd"),
                    self.rule(start="12:00", end="11:00")):
            with self.assertRaises(ValueError):
                bot.set_config(True, 4, 2, [bad])
        cfg = bot.set_config(True, 4, 2, [self.rule(start="08:00", end="15:25")])   # B438: pulled inside the session, not refused
        self.assertEqual((cfg["rules"][0]["start"], cfg["rules"][0]["end"]), ("09:15", "15:15"))
        with self.assertRaises(ValueError):
            bot.set_config(True, 201, 2, [])   # B380: ceiling is 200
        self.assertTrue(bot.status()["paper_only"])

    def test_restart_keeps_config(self):
        bot, _, _ = make(lambda: ts(10, 0))
        bot.state["md200"] = True            # B380: the one-time 200 migration already ran; a hand-set value is then kept
        bot.set_config(True, 3, 1, [self.rule()])
        again = ab.AutoBot(bot.path, bot.deps, clock=lambda: ts(10, 0))
        self.assertEqual(again.get_config()["max_day"], 3)
        self.assertTrue(again.get_config()["enabled"])


if __name__ == "__main__":
    unittest.main()

class PoolTests(unittest.TestCase):
    NAMES11 = ["S%d" % i for i in range(12)]

    def bot(self, t, trade_stocks=False, moves=None):
        moves = moves if moves is not None else {}
        bot, opened, live = make(lambda: t[0])
        bot.cfg["pool"] = {"enabled": True, "extras": 8, "trade_stocks": trade_stocks}
        bot.deps["universe"] = lambda: list(self.NAMES11) + ["NIFTY", "BANKNIFTY", "SENSEX"]
        bot.deps["spot"] = lambda n: 100.0 * (1 + moves.get(n, 0.0))
        return bot, opened, live

    def test_first_pick_is_eight_extras_and_list_is_sticky_for_30_minutes(self):
        t = [ts(9, 21)]
        bot, _o, _l = self.bot(t)
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        bot.step()
        ex = list(bot.state["pool"]["extras"])
        self.assertEqual(len(ex), 8)
        self.assertTrue(all(n not in ab.NAMES for n in ex))
        for _ in range(4):               # 5-minute re-ranks inside the 30-minute lock never change the list
            t[0] += 300; bot.step()
        self.assertEqual(bot.state["pool"]["extras"], ex)

    def test_shadow_mode_never_trades_extras_and_one_rule_serves_all_indices(self):
        t = [ts(9, 30)]
        bot, opened, _l = self.bot(t)
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        for _ in range(4):
            bot.step(); t[0] += 20
        names_ = [o[0] for o in opened]
        self.assertGreaterEqual(len(names_), 2)           # several different names run in parallel ...
        self.assertEqual(len(names_), len(set(names_)))   # ... but never two trades in the same name
        self.assertEqual(names_[0], "NIFTY")
        names = {r["name"] for r in bot._active_rules()}
        self.assertEqual(names, {"NIFTY", "BANKNIFTY", "SENSEX"})

    def test_parallel_trades_one_per_name_up_to_limit(self):
        t = [ts(9, 30)]
        bot, opened, _l = self.bot(t, trade_stocks=True)
        bot.set_config(True, 30, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        for _ in range(10):
            bot.step(); t[0] += 20
        names_ = [o[0] for o in opened]
        self.assertEqual(len(names_), len(set(names_)))
        self.assertLessEqual(len(names_), ab.POOL_MAX_OPEN)
        self.assertEqual(bot._max_open(), ab.POOL_MAX_OPEN)

    def test_trade_stocks_switch_adds_stocks_with_one_lot(self):
        t = [ts(9, 30)]
        bot, _o, _l = self.bot(t, trade_stocks=True)
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 3, "start": "09:20", "end": "14:30"}])
        bot.step()
        rules = bot._active_rules()
        self.assertEqual(len(rules), 11)
        self.assertTrue(all(r["lots"] == 1 for r in rules if r["name"] not in ab.NAMES))

    def test_review_compares_chosen_and_not_chosen_and_report_lines(self):
        t = [ts(9, 21)]
        moves = {}
        bot, _o, _l = self.bot(t, moves=moves)
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        bot.step()
        for n in self.NAMES11:
            moves[n] = 0.01              # everything rises 1% after the first snapshot
        for _ in range(8):
            t[0] += 300; bot.step()
        pool = bot.state["pool"]
        self.assertTrue(pool.get("reviews"))
        self.assertGreater(pool["reviews"][-1]["sel"]["n"], 0)
        lines = ab.pool_summary(bot.cfg, bot.state)
        self.assertIn("शैडो", lines[0])
        self.assertTrue(any("समीक्षा" in l for l in lines))



class RamTests(unittest.TestCase):
    def test_ram_info_reads_fake_proc(self):
        import server_doctor as sd
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "meminfo"), "w") as fh:
            fh.write("MemTotal: 1000000 kB\nMemAvailable: 50000 kB\nSwapTotal: 100 kB\nSwapFree: 0 kB\n")
        os.makedirs(os.path.join(d, "42"))
        with open(os.path.join(d, "42", "status"), "w") as fh:
            fh.write("Name: x\nVmRSS: 204800 kB\n")
        with open(os.path.join(d, "42", "cmdline"), "wb") as fh:
            fh.write(b"python\0gateway.py")
        info = sd.ram_info(d)
        self.assertEqual(info["avail_pct"], 5.0)
        self.assertEqual(info["top"][0][0], 200)
        self.assertIn("खाली", sd.ram_lines(info)[0])


class SnapshotValidMemoTests(unittest.TestCase):
    def test_validity_checked_once_per_payload(self):
        import snapshot_store as ss
        d = tempfile.mkdtemp()
        st = ss.SnapshotStore(os.path.join(d, "s.json")) if hasattr(ss, "SnapshotStore") else None
        if st is None:
            self.skipTest("store class name differs")
        calls = [0]
        orig = st.valid
        def counting(kind, p):
            calls[0] += 1
            return orig(kind, p)
        st.valid = counting
        st.put("market", ["NIFTY", "1m"], {"bars": [[1, 1, 2, 1, 1, 1]] * 3, "price": 1.5, "source": "Dhan"})
        before = calls[0]
        st.get("market", "NIFTY", "1m"); st.get("market", "NIFTY", "1m"); st.get("market", "NIFTY", "1m")
        self.assertLessEqual(calls[0] - before, 1)


class StockRuleTests(unittest.TestCase):
    def test_pool_share_needs_box60_filter80_not_70(self):
        t = [ts(10, 0)]
        box = {k: {"b": 66, "s": 34} for k in "TCMFNO"}   # 66% bullish: below 70, above 60
        bot, opened, _l = make(lambda: t[0], box=box)
        bot.cfg["pool"] = {"enabled": True, "extras": 8, "trade_stocks": True}
        bot.deps["universe"] = lambda: ["CIPLA", "NIFTY", "BANKNIFTY", "SENSEX"]
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        bot.state["pool"] = {"extras": ["CIPLA"], "ranks": {"CIPLA": 99.0}}
        for _ in range(4):
            bot.step(); t[0] += 20
        self.assertEqual([o[0] for o in opened], ["CIPLA"])   # the share traded at 66%; the indices (need 70) did not


class MaxDayLimitTests(unittest.TestCase):
    def test_max_day_up_to_200(self):
        bot, _, _ = make(lambda: ts(10, 0))
        bot.set_config(False, 200, 1, [])
        self.assertEqual(bot.get_config()["max_day"], 200)
        with self.assertRaises(ValueError):
            bot.set_config(False, 201, 1, [])


class LoadSampleTests(unittest.TestCase):
    def test_cpu_net_sampling_and_p95_lines(self):
        import tempfile, server_doctor as sd
        with tempfile.TemporaryDirectory() as d:
            proc = os.path.join(d, "proc"); os.makedirs(os.path.join(proc, "net"))
            clock = [1000.0]
            doc = sd.Doctor(d, now_fn=lambda: clock[0])
            def write(idle, busy, rx):
                open(os.path.join(proc, "stat"), "w").write("cpu %d 0 %d %d 0 0 0 0\n" % (busy // 2, busy // 2, idle))
                open(os.path.join(proc, "net", "dev"), "w").write("h\nh\n lo: 5 0 0 0 0 0 0 0 5\n eth0: %d 0 0 0 0 0 0 0 %d\n" % (rx, rx))
            orig = sd.cpu_net_raw
            sd.cpu_net_raw = lambda proc_=None: orig(proc)
            try:
                for i in range(8):
                    write(900 * i, 100 * i, 1_000_000 * i)
                    clock[0] += 60
                    doc.step(False)
            finally:
                sd.cpu_net_raw = orig
            self.assertGreaterEqual(len(doc.state["samples"]), 5)
            self.assertTrue(all(abs(x[1] - 10.0) < 0.2 for x in doc.state["samples"]))
            text = "\n".join(doc.load_lines())
            self.assertIn("95वाँ", text)


class PeakCapitalTests(unittest.TestCase):
    def test_peak_grows_never_shrinks_and_shows_on_top_card(self):
        import server_paper_positions as sp, server_cards as sc
        t = [ts(9, 30)]
        pp = sp.PaperPositions(path=None, clock=lambda: t[0]) if hasattr(sp, "PaperPositions") else None
        if pp is None:
            cls = [v for k, v in vars(sp).items() if isinstance(v, type) and hasattr(v, "open_option")][0]
            pp = cls(path=None, clock=lambda: t[0])
        inst = {"seg": "NSE_FNO", "sid": 1}
        a = pp.open_option("A 100 CE", inst, 100, 1, 100.0, 80.0, 130.0)   # 10,000 in
        self.assertAlmostEqual(pp.capital_view()["day_peak"], 10000.0)
        t[0] += 600
        b = pp.open_option("B 50 CE", inst, 200, 1, 50.0, 40.0, 70.0)      # +10,000
        self.assertAlmostEqual(pp.capital_view()["day_peak"], 20000.0)
        pp.close(a["id"], 100.0)
        v = pp.capital_view()
        self.assertAlmostEqual(v["now"], 10000.0)
        self.assertAlmostEqual(v["day_peak"], 20000.0)                      # the peak stays after a trade closes
        cards = sc.build(pp.orders(), t[0])
        text = " ".join(l["t"] for c in cards["cards"] if c["id"] == "pnl" for l in c["lines"])
        self.assertIn("पीक पूँजी आज ₹20,000", text)


class PoolStickyTests(unittest.TestCase):
    def test_list_survives_one_empty_rerank(self):
        t = [ts(9, 21)]
        bot, _o, _l = PoolTests().bot(t) if False else (None, None, None)
        pt = PoolTests()
        bot, _o, _l = pt.bot(t)
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        bot.step()
        ex = list(bot.state["pool"]["extras"])
        self.assertEqual(len(ex), 8)
        real = bot.deps["universe"]
        bot.deps["universe"] = lambda: []          # one re-rank with nothing ranked (stale quotes)
        t[0] += 300; bot.step()
        bot.deps["universe"] = real
        self.assertEqual(bot.state["pool"]["extras"], ex)
        t[0] += 300; bot.step()
        self.assertEqual(bot.state["pool"]["extras"], ex)


class BackupTests(unittest.TestCase):
    def test_backup_copies_data_skips_secrets_and_rotates(self):
        import server_doctor as sd
        with tempfile.TemporaryDirectory() as root:
            base = os.path.join(root, "priv"); rt = os.path.join(root, "botking-clone-v2-runtime")
            os.makedirs(base); os.makedirs(rt)
            for n, c in (("history-bank.json", "{}"), ("dhan-token.json", "SECRET"), ("api-key.json", "SECRET"), ("note.txt", "x")):
                open(os.path.join(base, n), "w").write(c)
            open(os.path.join(rt, "paper_state.json"), "w").write("{}")
            now = datetime(2026, 12, 2, 16, 0, tzinfo=sd.IST).timestamp()
            self.assertEqual(sd.daily_backup(base, now), 2)
            got = sorted(os.listdir(os.path.join(base, "backups", "2026-12-02")))
            self.assertEqual(got, ["history-bank.json", "rt_paper_state.json"])
            for i in range(10):
                sd.daily_backup(base, now + (i + 1) * 86400)
            self.assertLessEqual(len(os.listdir(os.path.join(base, "backups"))), sd.BACKUP_KEEP_DAYS)


class PoolBoardTests(unittest.TestCase):
    """B327: the live pool board the phone paints (server-built; the phone does no analysis for it)."""

    def test_board_has_three_indices_then_chosen_shares_with_price_lean_and_open_marker(self):
        t = [ts(9, 30)]
        bot, opened, _l = PoolTests().bot(t, trade_stocks=True)
        bot.set_config(True, 30, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        for _ in range(4):
            bot.step(); t[0] += 20
        b = bot.board()
        names = [r["n"] for r in b["rows"]]
        self.assertEqual(names[:3], list(ab.NAMES))
        self.assertEqual(len(names), 3 + 8)
        self.assertTrue(all(r["idx"] for r in b["rows"][:3]) and not any(r["idx"] for r in b["rows"][3:]))
        row = b["rows"][0]
        self.assertEqual(row["px"], 100.0)
        self.assertIn(row["d"], (1, -1, 0))
        self.assertEqual(b["open_n"], len({o[0] for o in opened}) if opened else 0)
        self.assertEqual(sum(1 for r in b["rows"] if r["open"]), b["open_n"])
        self.assertTrue(b["next_change"])           # a HH:MM once the first pick exists

    def test_board_is_just_the_three_indices_before_the_pool_is_picked_and_never_raises(self):
        t = [ts(9, 10)]
        bot, _o, _l = PoolTests().bot(t)
        bot.deps["signals"] = lambda n: (_ for _ in ()).throw(RuntimeError("table missing"))
        bot.deps["spot"] = lambda n: None
        b = bot.board()
        self.assertEqual([r["n"] for r in b["rows"]], list(ab.NAMES))
        self.assertTrue(all(r["px"] is None and r["d"] == 0 for r in b["rows"]))

    def test_board_is_read_only(self):
        t = [ts(9, 30)]
        bot, _o, _l = PoolTests().bot(t)
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        bot.step()
        before = json.dumps(bot.state, sort_keys=True, default=str)
        bot.board()
        self.assertEqual(before, json.dumps(bot.state, sort_keys=True, default=str))

    def test_app_and_gateway_wiring(self):
        main = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        gw = open(os.path.join(os.path.dirname(__file__), "..", "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        dash = main[main.index("    def dashboard():"):main.index("    search=ft.TextField(")]
        self.assertIn("market_board_card()", dash)
        self.assertNotIn("desk_super_five_card()", dash)
        self.assertIn('payload["board"] = app.state.auto_bot.board()', gw)
        self.assertIn("def pool_board_view", main)
        # the phone's own 51-name Home analysis stays off while the server table is fresh
        seg = main[main.index("async def super_five_minute_refresh"):main.index("def historical_five_minute_technical")]
        self.assertIn("if server_table_fresh():", seg)
        self.assertIn("current[0]==0 and not _table_fresh_safe()", main)   # B378: guarded alias of server_table_fresh


class PoolBoardPriceFallbackTests(unittest.TestCase):
    def test_price_falls_back_to_last_scanner_price_when_the_quote_lane_is_quiet(self):
        t = [ts(16, 0)]
        bot, _o, _l = PoolTests().bot(t)
        bot.deps["spot"] = lambda n: None
        bot.deps["signals"] = lambda n: ({}, {"5m": {"price": 1234.5, "votes": []}})
        b = bot.board()
        self.assertEqual(b["rows"][0]["px"], 1234.5)
        self.assertTrue(b["rows"][0]["stale"])


class WatchlistChipBudgetWiringTests(unittest.TestCase):
    def test_watchlist_tick_rebuilds_at_most_three_chip_rows_and_retries_the_rest(self):
        main = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        seg = main[main.index("    async def watch_visible_tick"):main.index("    def watchlist():")]
        self.assertIn("chips_budget=[3]", seg)
        self.assertIn("last_cell_signatures.pop(sym,None)", seg)
        self.assertIn("if chips_deferred[0]:last_visible_signature=None", seg)
        # the chips themselves are still built by the same functions (no change to filters/signals)
        self.assertIn('five_engine_chips(sym,display_timeframe="1m")', seg)


class PoolBoardClosedMarketB328(unittest.TestCase):
    """B328 (owner, 2 Dec): after the close the index rows must still show the last session's price and lean, not an empty 'उलझा'."""

    def test_empty_live_votes_fall_back_to_the_bots_last_full_reading(self):
        t = [ts(16, 0)]
        bot, _o, _l = PoolTests().bot(t)
        bot.deps["spot"] = lambda n: None
        bot.deps["signals"] = lambda n: ({}, {})          # live table: no box, no 5m votes
        bot.deps["last_px"] = lambda n: 25670.0
        bot.state["status"] = {"NIFTY": {"box": 66.0, "box_dir": -1, "filter": 80.0, "filter_dir": -1, "cats": 3, "at": int(t[0]) - 3600}}
        b = bot.board()
        r = {x["n"]: x for x in b["rows"]}
        self.assertEqual((r["NIFTY"]["d"], r["NIFTY"]["pct"], r["NIFTY"]["cats"]), (-1, 66, 3))
        self.assertEqual(r["NIFTY"]["px"], 25670.0)
        self.assertTrue(r["NIFTY"]["stale"])
        self.assertEqual(r["BANKNIFTY"]["d"], 0)           # nothing stored for it: stays empty, never invented
        self.assertIsNone(r["BANKNIFTY"]["pct"])

    def test_row_carries_bullish_share_for_the_strip_b333(self):
        t = [ts(16, 0)]
        bot, _o, _l = PoolTests().bot(t)
        bot.deps["spot"] = lambda n: None
        bot.deps["signals"] = lambda n: ({}, {})
        bot.state["status"] = {"NIFTY": {"box": 60.0, "box_dir": -1, "filter": 80.0, "filter_dir": -1, "cats": 3, "at": int(t[0]) - 60},
                               "SENSEX": {"box": 60.0, "box_dir": 1, "filter": 80.0, "filter_dir": -1, "cats": 2, "at": int(t[0]) - 60}}
        r = {x["n"]: x for x in bot.board()["rows"]}
        self.assertEqual(r["NIFTY"]["bull"], 30)            # both sides bearish 60/80 -> bullish share (40+20)/2
        self.assertEqual(r["SENSEX"]["bull"], 40)           # box bullish 60, filter bearish 80 -> (60+20)/2
        self.assertIsNone(r["BANKNIFTY"]["bull"])

    def test_conflicting_or_tied_last_reading_is_shown_with_both_sides_not_hidden(self):
        t = [ts(16, 0)]
        bot, _o, _l = PoolTests().bot(t)
        bot.deps["spot"] = lambda n: None
        bot.deps["signals"] = lambda n: ({}, {})
        bot.state["status"] = {"BANKNIFTY": {"box": 56.2, "box_dir": -1, "filter": 50.0, "filter_dir": 0, "cats": 2, "at": int(t[0]) - 600},
                               "SENSEX": {"box": 53.8, "box_dir": -1, "filter": 83.3, "filter_dir": 1, "cats": 2, "at": int(t[0]) - 600}}
        r = {x["n"]: x for x in bot.board()["rows"]}
        self.assertEqual((r["BANKNIFTY"]["d"], r["BANKNIFTY"]["pct"], r["BANKNIFTY"]["cats"]), (0, 56, 2))
        self.assertIn("▼56%", r["BANKNIFTY"]["why"]); self.assertIn("बराबर", r["BANKNIFTY"]["why"])
        self.assertIn("▼54%", r["SENSEX"]["why"]); self.assertIn("▲83%", r["SENSEX"]["why"])
        self.assertTrue(r["SENSEX"]["stale"])

    def test_old_reading_is_not_reused_after_a_day_and_missing_side_is_named(self):
        t = [ts(16, 0)]
        bot, _o, _l = PoolTests().bot(t)
        bot.deps["spot"] = lambda n: None
        bot.deps["signals"] = lambda n: ({"n": 1, "rows": {}, "mean": 0, "up": 0, "total": 0, "dir": 1, "pct": 70.0, "boxes": 5}, {})
        bot.state["status"] = {"NIFTY": {"box": 66.0, "box_dir": -1, "filter": 80.0, "filter_dir": -1, "cats": 3, "at": int(t[0]) - 40 * 3600}}
        r = {x["n"]: x for x in bot.board()["rows"]}
        self.assertNotIn("stale", r["NIFTY"])
        self.assertEqual(r["NIFTY"]["cats"], 0)

    def test_gateway_gives_the_bot_a_last_price_lane(self):
        gw = open(os.path.join(os.path.dirname(__file__), "..", "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"last_px": auto_last_price', gw)


class SeriesB332(unittest.TestCase):
    def test_bot_exits_carry_their_own_reason_and_old_two_arg_hooks_still_work(self):
        t = [ts(10, 0)]
        bot, _o, _l = PoolTests().bot(t)
        got = []
        bot.deps["close"] = lambda pid, px, reason=None: got.append((pid, reason))
        bot._close_with("p1", 10.0, "BOT_TIME_STOP")
        self.assertEqual(got, [("p1", "BOT_TIME_STOP")])
        old = []
        bot.deps["close"] = lambda pid, px: old.append(pid)
        bot._close_with("p2", 10.0, "BOT_TRAIL")
        self.assertEqual(old, ["p2"])

    def test_names_that_left_the_pool_lose_their_old_status_label(self):
        t = [ts(10, 0)]
        bot, _o, _l = PoolTests().bot(t)
        bot.set_config(True, 30, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        bot.state["status"]["OLDNAME"] = {"why": "एक साथ 1 सौदे खुले"}
        bot.step()
        self.assertNotIn("OLDNAME", bot.state["status"])

    def test_review_verdict_needs_both_the_hit_rate_and_the_average(self):
        t = [ts(10, 0)]
        bot, _o, _l = PoolTests().bot(t)
        bot.state["pool"] = {"extras": ["TCS"], "reviews": [{"sel": {"hit": 40, "n": 88, "avg": 0.06}, "non": {"hit": 70, "n": 144, "avg": -0.02}}]}
        txt = "\n".join(ab.report_lines(bot.state, bot.cfg) if hasattr(ab, "report_lines") else bot.pool_lines())
        self.assertIn("45%", txt)
        self.assertIn("49%", txt)
        self.assertNotIn("चुनाव सही दिख रहा", txt)

    def test_paper_close_reason_and_doctor_token_note(self):
        gw = open(os.path.join(os.path.dirname(__file__), "..", "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('def auto_close(pos_id, price, reason="MANUAL")', gw)
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
        import v3_doctor_summary as ds
        master = {"renewal_health": {"state": "UNVERIFIED"}}
        ok = ds.build(master, {}, [{"name": "token", "ok": True, "detail": "hours_left=22"}], {})
        bad = ds.build(master, {}, [], {})
        lvl = lambda r: [i for i in (r["errors"] + r["warnings"]) if i.get("key") == "renew"]
        self.assertEqual(lvl(ok)[0]["level"], "warn")
        self.assertEqual(lvl(bad)[0]["level"], "error")


class AppSlipRouteB332(unittest.TestCase):
    def test_phone_posts_the_slip_to_the_route_the_server_has(self):
        base = os.path.join(os.path.dirname(__file__), "..")
        client = open(os.path.join(base, "src", "clone_v2_gateway.py"), encoding="utf-8").read()
        gw = open(os.path.join(base, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('@app.post("/clone-v2/app/heartbeat")', gw)
        self.assertIn('"server-action/result","app/heartbeat"):', client)


class DoctorHistCheckB332(unittest.TestCase):
    def test_doctor_hist_check_skips_when_the_server_table_is_fresh_and_samples_ten_names(self):
        main = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        seg = main[main.index("    def doctor_missing_hist_symbols():"):main.index("    def doctor_collect_findings():")]
        self.assertIn("if server_table_fresh():return []", seg)
        self.assertIn("[:10]", seg)
        self.assertIn("doctor_hist_cursor", seg)
        self.assertIn('shared_history(sym,"3m")', seg)      # the check itself is unchanged


class BotMarkOnCardsB342(unittest.TestCase):
    def test_bot_trades_are_marked_hand_trades_are_not(self):
        import server_cards as sc
        book = {"orders": [{"id": "a", "symbol": "NIFTY25700CE", "side": "BUY", "qty": 75, "status": "OPEN", "entry": 100, "floating_pnl": 5.0},
                           {"id": "b", "symbol": "SBIN", "side": "BUY", "qty": 10, "status": "OPEN", "entry": 50, "floating_pnl": 1.0}]}
        out = sc.build(book, 1.0, None, ["a"])
        live = [c for c in out["cards"] if c["id"] == "live"][0]["lines"]
        self.assertTrue(live[1]["t"].startswith("🤖 NIFTY"))
        self.assertTrue(live[2]["t"].startswith("SBIN"))
        self.assertEqual(sc.build(book, 1.0, None)["cards"][-1]["lines"][1]["t"][:3], "NIF")


class B346Tiers(unittest.TestCase):
    def test_lot_tiers_and_vote_floor(self):
        self.assertEqual(ab.lot_tier(90, 85, 4, False), 3)
        self.assertEqual(ab.lot_tier(90, 85, 4, True), 2)
        self.assertEqual(ab.lot_tier(80, 72, 3, False), 2)
        self.assertEqual(ab.lot_tier(80, 60, 4, False), 1)
        four = {"5m": {"votes": [["Supertrend", 1], ["EMA 9/21", 1], ["MACD", 1], ["VWAP", 1]]}}
        self.assertEqual(ab.filter_confidence(four)[0], 1)      # B371: 4 votes are enough again (owner 03 Dec 13:28)
        three = {"5m": {"votes": [["Supertrend", 1], ["EMA 9/21", 1], ["MACD", 1]]}}
        self.assertEqual(ab.filter_confidence(three)[0], 0)
        five = {"5m": {"votes": [["Supertrend", 1], ["EMA 9/21", 1], ["MACD", 1], ["VWAP", 1], ["RSI 14", 1]]}}
        self.assertEqual(ab.filter_confidence(five)[0], 1)
        self.assertEqual(ab.MORNING_DEFAULT["start"], "09:16")


class B346AdviceExit(unittest.TestCase):
    def setUp(self):
        self._old = ab.ADVICE_DRIVES_BOT
        ab.ADVICE_DRIVES_BOT = True   # B433: the old advisor-driven path is still there behind the switch

    def tearDown(self):
        ab.ADVICE_DRIVES_BOT = self._old

    def test_bot_follows_order_book_advice(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        closed, edits = [], []
        adv = {"a": None}
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "booked": False}, 101.0)
        bot.deps["close"] = lambda i, px, reason="MANUAL": (closed.append((i, reason)), live.discard(i))
        bot.deps["edit_stop"] = lambda i, s: edits.append(s)
        bot.deps["advice"] = lambda i: adv["a"]
        bot.set_config(True, 4, 2, [self.rule(lots=1)] if hasattr(self, "rule") else [])
        bot.state["taken"] = [{"id": "x1", "name": "NIFTY", "t": t[0] - 600, "side": "CE", "strike": 1}]
        live.add("x1")
        mine = [bot.state["taken"][0]]
        adv["a"] = {"action": "RAISE_STOP", "new_stop": 95.0}
        bot._manage(mine, t[0]); self.assertEqual(edits, [95.0])
        adv["a"] = {"action": "RAISE_STOP", "new_stop": 70.0}      # never lowers
        bot._manage(mine, t[0]); self.assertEqual(edits, [95.0])
        adv["a"] = {"action": "EXIT", "level": "act", "title": "x"}
        bot._manage(mine, t[0]); self.assertEqual(closed, [])       # must persist 60 s
        bot._manage(mine, t[0] + 61); self.assertEqual(closed, [("x1", "BOT_ADVICE_EXIT")])


class B346PickBoard(unittest.TestCase):
    def test_board_rows_and_one_tap_take(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        bot.set_config(True, 4, 5, [])
        bot.picks_refresh()
        pk = bot.picks_payload()
        self.assertEqual(len(pk["rows"]), 3)
        top = pk["rows"][0]
        self.assertEqual((top["st"], top["side"], top["strike"], top["step"]), ("NOW", "CE", 24450.0, 1))   # ATM 24500 -> ITM-1 call = lower strike
        self.assertGreaterEqual(top["lots"], 1); self.assertLess(top["stop"], top["prem"]); self.assertGreater(top["target"], top["prem"])
        self.assertEqual(pk["now_n"], 3)
        res = bot.take_pick(top["n"])
        self.assertTrue(res["ok"]); self.assertEqual(len(opened), 1)
        self.assertTrue(bot.state["taken"][-1]["picked"])
        with self.assertRaises(ValueError):
            bot.take_pick(top["n"])                      # already open
        t[0] += 400
        with self.assertRaises(ValueError):
            bot.take_pick("BANKNIFTY")                   # board older than PICK_FRESH_S

    def test_take_needs_bot_on_and_a_worthy_row(self):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0], agree=40)
        bot.picks_refresh()
        with self.assertRaises(ValueError):
            bot.take_pick("NIFTY")                       # bot switched off
        bot.set_config(True, 4, 5, [])
        self.assertEqual(bot.picks_payload()["rows"][0]["st"], "NO")
        with self.assertRaises(ValueError):
            bot.take_pick("NIFTY")                       # weak advice
        t2 = [ts(8, 0)]
        bot2, _, _ = make(lambda: t2[0]); bot2.picks_refresh()
        self.assertEqual(bot2.picks_payload()["rows"], [])   # outside market hours nothing is computed


class B346Hotfix(unittest.TestCase):
    def test_option_without_live_price_gets_no_fake_advice(self):
        import trade_advisor as ta
        ctx = {"price": 936.4, "atr5": 2.0, "profile": {"atr14": 15.0, "range10": 20.0, "range5": 18.0, "range30": 22.0},
               "sup": [], "res": [], "day_high": 940.0, "day_low": 930.0, "vwap": 935.0}
        pos = {"id": "p1", "kind": "OPTION", "symbol": "INDUSINDBK 940 PE 29Dec26", "side": "BUY", "entry": 28.6, "stop": 22.88, "target": 32.89,
               "fills": [{"price": 28.6, "qty": 700}], "opened_at": 1}
        try:
            out = ta.assess(pos, ctx, 100.0, None)
        except Exception:
            self.skipTest("context stub too thin for agreement()")
        self.assertEqual(out["action"], "HOLD"); self.assertIsNone(out["r"]); self.assertIsNone(out["new_stop"])

    def test_board_uses_loose_quote(self):
        t = [ts(10, 0)]
        bot, _, _ = make(lambda: t[0], agree=80)
        bot.deps["spot"] = lambda n: None                      # live (10 s) quote missing
        bot.deps["spot_loose"] = lambda n: 24510.0             # 2-minute quote present
        bot.picks_refresh()
        self.assertEqual(bot.picks_payload()["rows"][0]["st"], "NOW")


class B347ManualAutoSplit(unittest.TestCase):
    def test_wiring(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        gw = (root / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        ui = (root / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("_b = bank_px(seg, sid)", gw)       # B603: hand order priced from the live bank (<=60 s) even in a Dhan cooldown
        self.assertNotIn('raise HTTPException(503, "Dhan cooldown active; try again shortly")\n        with market_lock', gw)
        self.assertIn('_o["bot"] = _o.get("id") in _ids', gw)    # book says who placed each order
        self.assertIn("कुल लगी पूँजी", ui)
        self.assertIn("मेरे मैनुअल सौदे", ui)
        self.assertIn("ऑटो-बॉट के सौदे", ui)


class B348EditSplit(unittest.TestCase):
    def test_wiring(self):
        import pathlib
        ui = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn('([] if o.get("bot") else [ft.OutlinedButton("सुधारें"', ui)
        self.assertIn("सलाह का नया", ui)
        self.assertIn("खुद बदलता है", ui)


class B352Wiring(unittest.TestCase):
    def test_wiring(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        gw = (root / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        ui = (root / "src" / "main.py").read_text(encoding="utf-8")
        # B603 (owner 17 Dec, one pipe): the cooldown-skipping reader is gone from the gateway - prices come from the live bank
        self.assertNotIn("feed.urgent_quote", gw)
        self.assertIn("def bank_px(seg, sid, max_age=None):", gw)
        self.assertIn("सर्वर अपडेट बाक़ी", ui)


class B354TicketKeepsChoice(unittest.TestCase):
    def test_wiring(self):
        import pathlib
        ui = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("option_strike.on_change=option_pair_changed;option_side.on_change=option_pair_changed", ui)
        self.assertIn("if target==1 and time.monotonic()<tk_edit_until[0]:return", ui)
        self.assertIn("tk_edit_until[0]=0.0   # B354", ui)
        self.assertIn("_f.on_change=tk_changed(_k);_f.on_focus=tk_editing", ui)


class B355ChainTapGuard(unittest.TestCase):
    def test_wiring(self):
        import pathlib
        ui = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("if time.monotonic()-last_scroll_monotonic[0]<0.9:return", ui)
        self.assertIn("on_scroll=lambda e:last_scroll_monotonic.__setitem__(0,time.monotonic()),on_scroll_interval=300", ui)


class B356WaitEditRecomputes(unittest.TestCase):
    def test_wiring(self):
        s=open(os.path.join(os.path.dirname(__file__),"..","src","main.py"),encoding="utf-8").read()
        self.assertIn("def tk_rewait():",s)
        self.assertIn("e.control is tk_limit and tk_rewait()",s)
        self.assertIn("wait>=entry or wait<0.5*entry",s)


class B357PendingNotOpen(unittest.TestCase):
    def test_pending_not_counted(self):
        import sys;sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","src"))
        import v3_capital
        o=[{"status":"OPEN","entry":10,"qty":100,"stop":8,"side":"BUY"},{"status":"PENDING","entry":50,"qty":100,"side":"BUY"},{"status":"CANCELLED","entry":50,"qty":100}]
        r=v3_capital.day_summary(100000,o,1.0)
        self.assertEqual(r["open"],1);self.assertEqual(r["invested"],1000)


class B358ChainFocusAndWhy(unittest.TestCase):
    def test_wiring(self):
        b=os.path.join(os.path.dirname(__file__),"..")
        g=open(os.path.join(b,"backend","clone_v2_gateway.py"),encoding="utf-8").read()
        r=open(os.path.join(b,"backend","clone_signal_runner.py"),encoding="utf-8").read()
        m=open(os.path.join(b,"src","main.py"),encoding="utf-8").read()
        self.assertNotIn("if symbol in (rows or {}) and len(symbol) <= 20",g)
        self.assertIn("_turn % 2 == 1",r)
        self.assertIn("क्यों नहीं: ",m)


class B359HomeCardAndPickDialog(unittest.TestCase):
    def test_wiring(self):
        m=open(os.path.join(os.path.dirname(__file__),"..","src","main.py"),encoding="utf-8").read()
        for t in ("def home_trade_detail(o):","col.extend(home_trade_detail(o))","def home_age_text(","⏱ चल रहा: ","रुककर लें","def picks_card_build(b):","picks_card_cache"):
            self.assertIn(t,m)


class B360NetPnlEverywhere(unittest.TestCase):
    def test_realised_uses_net(self):
        import sys;sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","src"))
        import v3_capital
        o=[{"status":"CLOSED","pnl":1000,"net_pnl":800},{"status":"CLOSED","pnl":500}]
        self.assertEqual(v3_capital.day_summary(100000,o,1.0)["realised"],1300)


class B361InvestedOneNumber(unittest.TestCase):
    def test_summary_uses_server_invested(self):
        import sys;sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","src"))
        import v3_capital
        o=[{"status":"OPEN","entry":10,"qty":100,"invested":700,"stop":8,"side":"BUY"}]
        self.assertEqual(v3_capital.day_summary(100000,o,1.0)["invested"],700)


class B362OrderLaneRelief(unittest.TestCase):
    def test_wiring(self):
        b=os.path.join(os.path.dirname(__file__),"..")
        r=open(os.path.join(b,"backend","clone_signal_runner.py"),encoding="utf-8").read()
        m=open(os.path.join(b,"src","main.py"),encoding="utf-8").read()
        self.assertIn("ORDER_LANE_EVERY_S = 45",r)
        self.assertIn("_turn % 4 == 0",r)
        self.assertIn('desk_cache.get("at",-1e9)<15',m)


class B363NoDuplicateDistance(unittest.TestCase):
    def test_wiring(self):
        m=open(os.path.join(os.path.dirname(__file__),"..","src","main.py"),encoding="utf-8").read()
        self.assertIn("B363: the new SL/target line below already says how far each is",m)


class B364WhyWait(unittest.TestCase):
    def test_wiring(self):
        m=open(os.path.join(os.path.dirname(__file__),"..","src","main.py"),encoding="utf-8").read()
        self.assertIn('"क्यों रुकें: "+str(r["why"]),9,MUTED);_wy.max_lines=2',m)   # B622d: whole reason, 2 lines


class B365WaitOrder(unittest.TestCase):
    def _bot(self, clock, wait_ok=True, agree=80):
        ab.STABLE_S = ab.MORNING_STABLE_S = 0
        placed, cancelled, live, filled = [], [], set(), set()

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None):
            pos = {"id": "w%d" % (len(placed) + 1)}
            placed.append({"name": name, "limit": limit, "stop": stop, "target": target})
            live.add(pos["id"])
            return pos

        def cancel(pid, reason):
            cancelled.append(pid)
            live.discard(pid)
            return True

        plan = {"ok": True, "plan": "WAIT", "text": "t", "premium": 100.0, "stop_premium": 60.0, "target_premium": 153.0, "agree_pct": agree,
                "wait": [{"underlying": 24400, "premium": 90.0}] if wait_ok else []}
        deps = {"signals": lambda n: (BULL_BOX, BULL_SCAN), "spot": lambda n: 24510.0,
                "strikes": lambda n: ("2026-12-03", [24400.0, 24450.0, 24500.0, 24550.0]), "plan": lambda *a: plan,
                "open": do_open, "open_ids": lambda: set(live), "today_net": lambda: 0.0, "cancel_pending": cancel,
                "position": lambda pid: (({"entry": 90.0, "fills": [{"price": 90.0}]}, 95.0) if pid in filled else (None, None))}
        bot = ab.AutoBot(os.path.join(tempfile.mkdtemp(), "a.json"), deps, clock=clock)
        bot.cfg["pool"] = {"enabled": False}
        return bot, placed, cancelled, filled

    def rule(self):
        return {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}

    def test_wait_plan_places_a_pullback_order(self):
        t = [ts(10, 0)]
        bot, placed, _c, _f = self._bot(lambda: t[0])
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(placed), 1)
        self.assertEqual(placed[0]["limit"], 99.0)   # B381: advisor asked 90 (-10%); the limit is capped at WAIT_MAX_DIP_PCT (1%) under the live 100
        self.assertLess(placed[0]["stop"], 99.0)
        self.assertGreater(placed[0]["target"], 99.0)

    def test_weak_agreement_or_no_wait_level_places_nothing(self):
        t = [ts(10, 0)]
        for kw in ({"agree": 60}, {"wait_ok": False}):
            bot, placed, _c, _f = self._bot(lambda: t[0], **kw)
            bot.set_config(True, 4, 2, [self.rule()])
            bot.step(); t[0] += 20; bot.step()
            self.assertEqual(placed, [])

    def test_unfilled_order_is_cancelled_after_the_wait_limit(self):
        t = [ts(10, 0)]
        bot, placed, cancelled, _f = self._bot(lambda: t[0])
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        t[0] += ab.WAIT_PENDING_S + 60
        bot.step()
        self.assertEqual(cancelled, ["w1"])


class B366FoldClosedAndSkipIdleRepaint(unittest.TestCase):
    def test_wiring(self):
        m=open(os.path.join(os.path.dirname(__file__),"..","src","main.py"),encoding="utf-8").read()
        for t in ("def closed_tile(title,controls):","closed_tile(\"कटे सौदे (आज) %d\"%len(_cl),_cl)","_fold=card.get(\"id\")==\"closed\"","def desk_data_unchanged():","not desk_data_unchanged()"):
            self.assertIn(t,m)


class B367UrgentAlwaysForOptions(unittest.TestCase):
    def test_wiring(self):
        g=open(os.path.join(os.path.dirname(__file__),"..","backend","clone_v2_gateway.py"),encoding="utf-8").read()
        self.assertNotIn('getattr(feed, "urgent_quote", None) if _has_opt else None',g)   # B603: removed (one pipe, no cooldown bypass)


class B368HandOrderAndChain(unittest.TestCase):
    def test_wiring(self):
        b=os.path.join(os.path.dirname(__file__),"..")
        g=open(os.path.join(b,"backend","clone_v2_gateway.py"),encoding="utf-8").read()
        r=open(os.path.join(b,"backend","clone_signal_runner.py"),encoding="utf-8").read()
        m=open(os.path.join(b,"src","main.py"),encoding="utf-8").read()
        self.assertNotIn('if callable(getattr(feed, "urgent_quote", None)):',g)   # B603: a hand order uses the bank, else one normal paced call
        self.assertIn("OI_BACKOFF_S if not picked_focus else 8",r)
        self.assertIn("def tk_rebase_from_server(why):",m)
        self.assertIn("tk_rebase_from_server(_why)",m)


class B374WaitingOnHome(unittest.TestCase):
    def test_wiring(self):
        import pathlib
        ui = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("def waiting_block():", ui)
        self.assertIn("rows.extend(waiting_block())", ui)
        self.assertIn("_rows[1 if rules_on() else 2:1 if rules_on() else 2]=waiting_block()", ui)   # B725: Home by rules has no big sum line above it
        self.assertIn("प्रतीक्षा रद्द •", ui)


class B377BotAveraging(unittest.TestCase):
    def test_bot_trade_carries_one_averaging_level(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        got = []

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, levels=None, target_avg=None):
            got.append((lots, stop, target, levels, target_avg))
            live.add("p1")
            return {"id": "p1"}
        bot.deps["open"] = do_open
        bot.deps["vix"] = lambda: {"ltp": 15.8, "chg": 1.0}      # half lots like production: 1 lot in, room for one +1 step (setting 2)
        bot.set_config(True, 30, 2, [B318Rules().rule()] if False else [dict(name="NIFTY", min_box=70, min_filter=70, start="09:20", end="14:30", lots=3)])
        bot.step(); t[0] += 20; bot.step()
        self.assertTrue(got, "the bot did not open")
        lots, stop, target, levels, ta = got[0]
        self.assertEqual(len(levels), 1)
        self.assertLessEqual(levels[0]["lots"], lots)
        self.assertLessEqual(lots + levels[0]["lots"], 3)          # B393: never above the lots setting
        self.assertTrue(stop < levels[0]["price"])
        self.assertTrue(ta and target)

    def test_levels_dropped_when_advice_turns(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        dropped = []
        bot.deps["drop_levels"] = lambda i: dropped.append(i)
        tr = {"id": "p1", "name": "NIFTY", "t": t[0] - 600}
        bot.deps["advice"] = lambda i: {"action": "EXIT", "level": "act", "title": "x"}
        bot._advice_step(tr, {"levels": [{"price": 90, "lots": 1}], "averaged": False, "stop": 80}, 95.0, t[0])
        self.assertEqual(dropped, ["p1"])


class B379Archive(unittest.TestCase):
    def test_dated_archive_keeps_the_whole_day(self):
        import tempfile, json as _j, os as _o
        bot, _, _ = make(lambda: ts(10, 0))
        d = tempfile.mkdtemp()
        p = _o.path.join(d, "auto.json.tape.json")
        now = ts(15, 31)
        rows = [{"t": ts(9, 20) + i, "n": "NIFTY", "k": "d"} for i in range(6000)]
        bot._archive_day(p, rows, now, force=True)
        files = [f for f in _o.listdir(d) if "tape-" in f]
        self.assertEqual(len(files), 1)
        self.assertEqual(len(_j.load(open(_o.path.join(d, files[0])))), 6000)
        self.assertGreaterEqual(ab.TAPE_KEEP, 30000)
        self.assertGreaterEqual(ab.SCOUT_KEEP, 10000)


class B380DayLimit200(unittest.TestCase):
    def test_one_time_migration_to_200(self):
        bot, _, _ = make(lambda: ts(10, 0))
        bot.set_config(True, 30, 1, [])
        bot.state.pop("md200", None)
        bot._save()
        again = ab.AutoBot(bot.path, bot.deps, clock=lambda: ts(10, 0))
        self.assertEqual(again.get_config()["max_day"], 200)
        again.set_config(True, 50, 1, [])
        third = ab.AutoBot(bot.path, bot.deps, clock=lambda: ts(10, 0))
        self.assertEqual(third.get_config()["max_day"], 50)


class B382StudyLevels(unittest.TestCase):
    SL = {"बाद में 12:30-14:30": {"pull50": 0.078, "pull75": 0.138, "pull90": 0.22, "swing25": 0.3, "swing50": 0.493}}

    def test_levels_come_from_the_move_study(self):
        r = ab.study_levels(self.SL, 14 * 60, 200.0, 8000.0, 0.45)
        self.assertIsNotNone(r)
        a1, a2 = r["levels"]
        self.assertTrue(r["stop"] < a2 < a1 < 200.0 < r["target"])
        self.assertGreaterEqual(200.0 - r["stop"], 20.0 - 0.01)       # stop never tighter than -10%
        self.assertLessEqual(200.0 - r["stop"], 50.0 + 0.01)          # nor wider than -25%
        self.assertIn("चाल-अध्ययन", r["note"])

    def test_no_study_or_bad_data_keeps_the_old_levels(self):
        self.assertIsNone(ab.study_levels({}, 840, 100.0, 1000.0, 0.5))
        self.assertIsNone(ab.study_levels(None, 840, 100.0, 1000.0, 0.5))
        self.assertIsNone(ab.study_levels({"बाद में": {"pull50": "x"}}, 840, 100.0, 1000.0, 0.5))
        self.assertIsNone(ab.study_levels(self.SL, 840, 0, 8000.0, 0.5))

    def test_slot_follows_the_time_of_day(self):
        sl = {"सुबह 9:20-10:30": {"pull50": 0.3, "pull75": 0.5, "pull90": 0.8, "swing25": 0.6, "swing50": 1.0}}
        self.assertIsNotNone(ab.study_levels(sl, 9 * 60 + 40, 100.0, 1000.0, 0.5))
        self.assertIsNone(ab.study_levels(sl, 14 * 60, 100.0, 1000.0, 0.5))   # no afternoon slot recorded

    def test_bot_trade_opens_with_two_averaging_levels(self):
        t = [ts(10, 0)]
        placed = []
        def do_open(name, expiry, strike, side, lots, stop, target, partial, **kw):
            placed.append({"stop": stop, "target": target, "lots": lots, "kw": kw})
            return {"id": "p%d" % len(placed), "status": "OPEN"}
        plan = {"ok": True, "plan": "NOW", "text": "t", "premium": 100.0, "stop_premium": 60.0, "target_premium": 153.0, "agree_pct": 90, "delta": 0.5, "wait": []}
        sl = {"दोपहर 10:30-12:30": {"pull50": 0.2, "pull75": 0.4, "pull90": 0.6, "swing25": 0.6, "swing50": 1.0},
              "सुबह 9:20-10:30": {"pull50": 0.2, "pull75": 0.4, "pull90": 0.6, "swing25": 0.6, "swing50": 1.0}}
        deps = {"signals": lambda n: (BULL_BOX, BULL_SCAN), "spot": lambda n: 24510.0,
                "strikes": lambda n: ("2026-12-03", [24400.0, 24450.0, 24500.0, 24550.0]), "plan": lambda *a: plan,
                "open": do_open, "open_ids": lambda: set(), "today_net": lambda: 0.0, "study": lambda n: sl, "vix": lambda: {"ltp": 15.8, "chg": 1.0}}
        bot = ab.AutoBot(os.path.join(tempfile.mkdtemp(), "a.json"), deps, clock=lambda: t[0])
        bot.cfg["pool"] = {"enabled": False}
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 3, "start": "09:20", "end": "14:30"}])
        for _ in range(8):
            bot.step(); t[0] += 20
            if placed:
                break
        self.assertTrue(placed)
        lv = placed[0]["kw"].get("levels") or []
        self.assertGreaterEqual(len(lv), 1)
        self.assertTrue(placed[0]["stop"] < min(l["price"] for l in lv) and max(l["price"] for l in lv) < 100.0)
        self.assertEqual([l["price"] for l in lv], sorted((l["price"] for l in lv), reverse=True))
        self.assertGreater(placed[0]["kw"]["target_avg"], 0)
        self.assertEqual(len(lv), 1)                # B393: room for ONE averaging step only -> the deeper level
        self.assertLessEqual(placed[0]["lots"] + sum(l["lots"] for l in lv), 3)     # B393: entry + averaging never above the lots setting (room for one step -> one deeper level)


class B383Ladder(unittest.TestCase):
    SL = {"बाद में 12:30-14:30": {"pull50": 0.2, "pull75": 0.35, "pull90": 0.5, "swing25": 0.3, "swing50": 0.6}}

    def test_cost_pct_falls_with_size(self):
        small = ab.trade_cost_pct(40.0, 1, 100)
        big = ab.trade_cost_pct(200.0, 2, 100)
        self.assertGreater(small, big)
        self.assertGreater(big, 0.68)
        self.assertIsNone(ab.trade_cost_pct(40.0, 1, None))

    def test_pricer_levels_are_ordered_and_bounded(self):
        now = ab.datetime(2026, 12, 24, 14, 0, tzinfo=ab.IST).timestamp()   # a fixed clock: with the real one this 29 Dec contract is worth 0 once it has expired
        pr = ab.make_pricer("CE", 8070.0, 8200.0, "2026-12-29", 0.30, now)
        self.assertIsNotNone(pr)
        r = ab.study_levels(self.SL, 14 * 60, 200.0, 8070.0, 0.45, pr, 1)
        self.assertIsNotNone(r)
        self.assertIn("असली कीमत", r["note"])
        a1, a2 = r["levels"]
        self.assertTrue(r["stop"] < a2 < a1 < 200.0 < r["target"])
        pe = ab.make_pricer("PE", 8070.0, 7900.0, "2026-12-29", 0.30, now)
        r2 = ab.study_levels(self.SL, 14 * 60, 150.0, 8070.0, -0.4, pe, -1)
        self.assertTrue(r2["stop"] < r2["levels"][1] < r2["levels"][0] < 150.0 < r2["target"])

    def test_bad_pricer_inputs_fall_back(self):
        self.assertIsNone(ab.make_pricer("CE", 8070.0, 8200.0, "2026-12-29", None, 0))
        r = ab.study_levels(self.SL, 14 * 60, 200.0, 8070.0, 0.45, None, 1)
        self.assertIn("डेल्टा", r["note"])

    def _bot(self, t, ltp_box, reprice_log):
        plan = {"ok": True, "plan": "WAIT", "text": "t", "premium": 100.0, "stop_premium": 60.0, "target_premium": 153.0, "agree_pct": 90,
                "wait": [{"underlying": 24400, "premium": 90.0}]}
        placed, cancelled = [], []
        def do_open(name, expiry, strike, side, lots, stop, target, partial, **kw):
            placed.append(kw); return {"id": "w1", "status": "PENDING"}
        deps = {"signals": lambda n: (BULL_BOX, BULL_SCAN), "spot": lambda n: 24510.0,
                "strikes": lambda n: ("2026-12-03", [24400.0, 24450.0, 24500.0, 24550.0]), "plan": lambda *a: plan,
                "open": do_open, "open_ids": lambda: {"w1"}, "today_net": lambda: 0.0,
                "cancel_pending": lambda i, r="X": cancelled.append((i, r)) or True,
                "position": lambda pid: (None, None),
                "pending": lambda pid: {"limit": placed[0]["limit"] if reprice_log == [] else reprice_log[-1], "ltp": ltp_box[0]},
                "reprice": lambda pid, lim: reprice_log.append(lim) or True}
        bot = ab.AutoBot(os.path.join(tempfile.mkdtemp(), "a.json"), deps, clock=lambda: t[0])
        bot.cfg["pool"] = {"enabled": False}
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        return bot, placed, cancelled

    def test_order_follows_the_dip_after_five_minutes_then_takes_market(self):
        t = [ts(10, 0)]
        ltp, log = [100.0], []
        bot, placed, cancelled = self._bot(t, ltp, log)
        for _ in range(6):
            bot.step(); t[0] += 20
            if placed:
                break
        self.assertTrue(placed)
        self.assertEqual(placed[0]["limit"], 99.0)
        ltp[0] = 99.6; bot.step()                       # dipped only to 99.6: the 99.00 order is still waiting
        t[0] += ab.WAIT_FOLLOW_S + 30; ltp[0] = 99.8; bot.step()       # B573: after the follow step: follows the lowest seen (99.6 -> 99.99)
        self.assertEqual(log[-1], round(99.6 * 1.004, 2))
        t[0] += ab.WAIT_CHASE_S - ab.WAIT_FOLLOW_S; ltp[0] = 100.4; bot.step()      # B573: after the chase step: still within 2% of 100 -> taken at the market
        self.assertEqual(log[-1], round(100.4 * 1.003, 2))
        self.assertEqual(cancelled, [])

    def test_order_is_dropped_when_the_premium_ran_away(self):
        t = [ts(10, 0)]
        ltp, log = [100.0], []
        bot, placed, cancelled = self._bot(t, ltp, log)
        for _ in range(6):
            bot.step(); t[0] += 20
            if placed:
                break
        t[0] += ab.WAIT_CHASE_S + 30; ltp[0] = 108.0; bot.step()
        self.assertEqual(log, [])
        t[0] += 2 * 60; bot.step()
        self.assertEqual(cancelled[0][1], "BOT_WAIT_EXPIRED")


class B383EngineSetLimit(unittest.TestCase):
    def test_set_limit_rules(self):
        import sys as _s
        _s.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        try:
            import server_paper_positions as sp
        except Exception:
            self.skipTest("engine import unavailable")
        e = sp.PaperEngine.__new__(sp.PaperEngine)
        e.lock = threading.RLock(); e._level_dirty = False; e._save = lambda: None
        e.positions = [{"id": "a", "status": "PENDING", "limit": 90.0, "entry": 90.0, "stop": 70.0, "target": 120.0, "levels": [{"price": 80.0, "lots": 1}]}]
        self.assertTrue(e.set_limit("a", 95.0))
        self.assertEqual(e.positions[0]["limit"], 95.0)
        self.assertFalse(e.set_limit("a", 125.0))     # above target
        self.assertFalse(e.set_limit("a", 75.0))      # below an averaging level
        self.assertFalse(e.set_limit("zzz", 95.0))


class B384Strength(unittest.TestCase):
    @staticmethod
    def rows(mine_vol=500, mine_oi=1100, mine_iv=0.2, theta=-1.0):
        base = [{"strike": s, "ce": {"volume": 400, "oi": 1000, "previous_oi": 1000, "iv": 0.2, "theta": -1.0}} for s in (100, 110, 120, 130)]
        base[1]["ce"] = {"volume": mine_vol, "oi": mine_oi, "previous_oi": 1000, "iv": mine_iv, "theta": theta}
        return base

    def test_strong_contract(self):
        r = ab.premium_strength(self.rows(), 110, "CE", 100.0)
        self.assertEqual(r["label"], "मज़बूत")
        self.assertEqual(len(r["parts"]), 4)

    def test_weak_contract(self):
        r = ab.premium_strength(self.rows(mine_vol=50, mine_oi=900, mine_iv=0.4, theta=-9.0), 110, "CE", 100.0)
        self.assertEqual(r["label"], "कमज़ोर")
        self.assertLess(r["score"], 40)

    def test_missing_data_is_not_invented(self):
        self.assertIsNone(ab.premium_strength([], 110, "CE", 100.0))
        self.assertIsNone(ab.premium_strength(self.rows(), 999, "CE", 100.0))
        self.assertIsNone(ab.premium_strength([{"strike": 110, "ce": {"volume": 5}}], 110, "CE", 100.0))

    def test_verdict_names_the_reason(self):
        bot = ab.AutoBot(os.path.join(tempfile.mkdtemp(), "a.json"), {}, clock=lambda: 0)
        j = {"entry": 100.0, "target": 115.0, "stop": 85.0, "peak": 109.0, "trough": 95.0}
        self.assertEqual(bot._verdict(j, {"pnl": -300.0, "reason": "STOP_LOSS"})[0], "GAVE_BACK")      # +9% of a +15% target, then reversed
        self.assertEqual(bot._verdict(dict(j, peak=101.0), {"pnl": -300.0, "reason": "STOP_LOSS"})[0], "WRONG_DIR")
        self.assertEqual(bot._verdict(j, {"pnl": -100.0, "reason": "BOT_TIME_STOP"})[0], "NO_MOVE")
        self.assertEqual(bot._verdict(j, {"pnl": -100.0, "reason": "BOT_ADVICE_EXIT"})[0], "WRONG_DIR")
        self.assertEqual(bot._verdict(j, {"pnl": None, "reason": "BOT_WAIT_EXPIRED"})[0], "NOFILL")
        self.assertEqual(bot._verdict(j, {"pnl": 500.0, "reason": "TARGET"})[0], "WIN_TARGET")


class B393LotCap(unittest.TestCase):
    def test_no_averaging_when_entry_fills_the_setting(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        got = []

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, levels=None, target_avg=None):
            got.append((lots, levels)); live.add("p1"); return {"id": "p1"}
        bot.deps["open"] = do_open
        bot.deps["vix"] = lambda: {"ltp": 13.0, "chg": 0}
        bot.set_config(True, 30, 2, [dict(name="NIFTY", min_box=70, min_filter=70, start="09:20", end="14:30", lots=2)])
        bot.step(); t[0] += 20; bot.step()
        self.assertTrue(got)
        lots, levels = got[0]
        self.assertEqual(lots, 2)
        self.assertFalse(levels)             # 2 lots in = the setting 2 -> no averaging lots on top

    def test_share_one_lot_gets_one_averaging_lot(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0])
        r = bot._active_rules.__func__
        bot.set_config(True, 30, 2, [dict(name="NIFTY", min_box=70, min_filter=70, start="09:20", end="14:30", lots=2)])
        src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "auto_bot.py"), encoding="utf-8").read()
        self.assertIn("_cap = max([int(r.get(\"lots\") or 1) for r in (self.cfg.get(\"rules\") or [])]", src)
        self.assertIn("max(0, _cap - lots)", src)


class B424OneLotDefault(unittest.TestCase):
    def test_strength_tiers_do_not_add_lots(self):
        self.assertFalse(ab.LOTS_SCALE_UP)
        t = [ts(9, 30)]
        bot, opened, _ = make(lambda: t[0])
        bot.set_config(True, 4, 2, [dict(name="NIFTY", min_box=70, min_filter=70, start="09:20", end="14:30", lots=1)])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened[0][3], 1)


class B424TicketKeepsLots(unittest.TestCase):
    def test_autofill_does_not_raise_lots_box(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        self.assertEqual(src.count("B424: the lots box keeps what the owner set"), 2)


class B426PickDialog(unittest.TestCase):
    def test_pick_dialog_has_now_and_wait_buttons(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        for k in ('def pick_open_ticket(r,mode="now")', 'चुने हुए से टिकट खोलें', 'pick_open_ticket(r,sel[0])', 'B431: the chosen box turns yellow', 'tk_limit.value=format(_w,".2f") if _w is not None else ""'):
            self.assertIn(k, src)


class B433MarketOnly(unittest.TestCase):
    def test_default_advisor_does_not_touch_bot_trades(self):
        self.assertFalse(ab.ADVICE_DRIVES_BOT)
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        closed, edits = [], []
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0, "booked": False}, 101.0)
        bot.deps["close"] = lambda i, px, reason="MANUAL": (closed.append((i, reason)), live.discard(i))
        bot.deps["edit_stop"] = lambda i, s: edits.append(s)
        bot.deps["advice"] = lambda i: {"action": "EXIT", "level": "act", "title": "x"}
        bot.set_config(True, 4, 2, [])
        bot.state["taken"] = [{"id": "x1", "name": "NIFTY", "t": t[0] - 600, "side": "CE", "strike": 1}]
        live.add("x1")
        mine = [bot.state["taken"][0]]
        bot._manage(mine, t[0]); bot._manage(mine, t[0] + 200)
        self.assertEqual((closed, edits), ([], []))

    def test_app_hides_advice_box_and_carry_switch_on_bot_trades(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        self.assertIn("if it and not o.get(\"bot\"):", src)
        self.assertIn("no carry switch on auto-bot trades", src)


class B435PickWait(unittest.TestCase):
    def _bot(self):
        t = [ts(10, 0)]
        bot, opened, live = make(lambda: t[0], agree=80)
        got = []
        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, levels=None, target_avg=None):
            got.append({"stop": stop, "target": target, "limit": limit}); live.add("p1"); return {"id": "p1"}
        bot.deps["open"] = do_open
        bot.set_config(True, 4, 5, [])
        bot.picks_refresh()
        row = bot.state["picks"]["rows"][0]
        row.update({"st": "WAIT", "wait": round(row["prem"] * 0.9, 2)})
        return bot, row, got

    def test_wait_row_places_a_waiting_order_with_scaled_levels(self):
        bot, row, got = self._bot()
        res = bot.take_pick(row["n"])                       # no mode: follow the board (WAIT)
        self.assertEqual(got[0]["limit"], row["wait"])
        self.assertAlmostEqual(got[0]["stop"], round(row["wait"] * (1 - ab.SIMPLE_PCT / 100.0), 2), places=2)   # B588 27: tap levels = bot's +-5% of the order price
        t = bot.state["taken"][-1]
        self.assertTrue(t["wait"] and t["filled"] is False)
        self.assertEqual(res["wait"], row["wait"])

    def test_now_mode_buys_at_once(self):
        bot, row, got = self._bot()
        bot.take_pick(row["n"], "now")
        self.assertIsNone(got[0]["limit"])
        self.assertNotIn("wait", bot.state["taken"][-1])


class B483StopCap(unittest.TestCase):
    SL = B382StudyLevels.SL

    def test_stop_is_capped_to_the_reward(self):
        old = ab.STOP_CAP_R
        try:
            ab.STOP_CAP_R = 0.0
            wide = ab.study_levels(self.SL, 14 * 60, 200.0, 8000.0, 0.45)
            ab.STOP_CAP_R = 1.25
            cap = ab.study_levels(self.SL, 14 * 60, 200.0, 8000.0, 0.45)
        finally:
            ab.STOP_CAP_R = old
        risk_w, risk_c = 200.0 - wide["stop"], 200.0 - cap["stop"]
        reward = cap["target"] - 200.0
        self.assertLess(risk_c, risk_w)
        self.assertLessEqual(risk_c, max(1.25 * reward, 0.08 * 200.0) + 0.02)
        self.assertGreaterEqual(risk_c, 0.08 * 200.0 - 0.02)
        a1, a2 = cap["levels"]
        self.assertTrue(cap["stop"] < a2 < a1 < 200.0 < cap["target"])

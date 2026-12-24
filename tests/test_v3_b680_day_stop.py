"""B680 (owner 24 Dec "हाँ, डाल दो", picture approved): the record line "₹500 पर रुकता तो" beside the old bot - its own trades, no NEW trade once the day's
closed net reaches the level, trades open at that moment with their real result; the bot itself trades on all day."""
import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import auto_bot as ab  # noqa: E402
import test_v3_b667_phone_page as ph  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ts(d, h, m):
    return datetime(2026, 12, d, h, m, tzinfo=IST).timestamp()


class Pick(unittest.TestCase):
    def test_stops_at_the_level_and_keeps_open_trades(self):
        tr = [(ts(24, 9, 20), ts(24, 9, 30), 300.0, "a"), (ts(24, 9, 25), ts(24, 9, 40), 250.0, "b"),   # 550 at 09:40 -> stop
              (ts(24, 9, 35), ts(24, 10, 30), -400.0, "c"),   # opened before the stop: stays, real result
              (ts(24, 9, 45), ts(24, 9, 50), 900.0, "d"), (ts(24, 11, 0), None, None, "e")]   # later: out
        keep, stop = ab.day_stop_pick(tr, 500)
        self.assertEqual([x[3] for x in keep], ["a", "b", "c"])
        self.assertEqual(stop, ts(24, 9, 40))

    def test_never_reached_keeps_every_trade(self):
        tr = [(1, 2, -100.0), (3, 4, 200.0), (5, None, None)]
        keep, stop = ab.day_stop_pick(tr, 500)
        self.assertEqual(len(keep), 3)
        self.assertIsNone(stop)
        self.assertEqual(ab.DAY_STOP_RS, 500.0)


def journal_row(i, d, h, m, xm, pnl, label="मज़बूत सीधा"):
    return {"id": i, "t": ts(d, h, m), "label": label, "entry": 100.0, "qty": 30,
            "exit": {"t": ts(d, h, xm), "pnl": pnl} if pnl is not None else None}


class Bot(unittest.TestCase):
    def test_today_line_from_the_bots_own_trades(self):
        js = [journal_row("a", 24, 9, 30, 34, 549.0), journal_row("b", 24, 9, 32, 50, -300.0), journal_row("c", 24, 10, 0, 20, -800.0),
              dict(journal_row("d", 24, 9, 33, 0, None), lp=110.0, fill=100.0)]
        o = types.SimpleNamespace(state={"journal": js})
        du = {"o": {"a": 549.0, "b": -300.0, "c": -800.0, "d": None}}
        run = {"s": 0.0}
        ab.AutoBot._day_stop(o, du, run)
        self.assertEqual(du["s"], {"a": 549.0, "b": -300.0, "d": None})   # b and d were open at 09:34, c came after
        self.assertEqual(du["s_at"], int(ts(24, 9, 34)))
        self.assertEqual(run["s"], (110.0 - 100.0) * 30 - 50.0)

    def test_back_days_from_the_first_day_of_the_old_bot(self):
        js = [journal_row("a", 23, 9, 30, 40, 600.0), journal_row("b", 23, 9, 50, 55, -900.0),   # 23 Dec: stops after a -> 600
              journal_row("c", 22, 9, 30, 40, -200.0),   # before since: out
              journal_row("h", 23, 9, 20, 25, 5000.0, label="हाथ से चुना (बोर्ड)"),   # hand-picked: never in the bot's line
              journal_row("t", 24, 9, 20, 25, 100.0)]   # today: the day's own page counts it
        o = types.SimpleNamespace(state={"journal": js})
        self.assertEqual(ab.AutoBot._day_stop_back(o, "2026-12-23", "2026-12-24"), [1, 1, 600.0])

    def test_duel_view_carries_level_and_time(self):
        du = {"since": "2026-12-23", "d": "2026-12-24", "tot": {k: [0, 0, 0.0] for k in ab.DUEL_KEYS}, "s_at": 123}
        for k in ab.DUEL_KEYS:
            du[k] = {}
        du["s"] = {"a": 549.0}
        v = ab.duel_view(du)
        self.assertEqual((v["s"]["n"], v["s"]["net"], v["s"]["at"], v["s"]["lvl"]), (1, 549, 123, 500.0))
        self.assertIn("s", ab.DUEL_KEYS)

    def test_old_state_without_the_line_gets_it_once(self):
        js = [journal_row("a", 23, 9, 30, 40, 600.0)]
        o = types.SimpleNamespace(state={"journal": js, "duel": {"since": "2026-12-23", "d": "2026-12-24", "o": {}, "r": {}, "tot": {"o": [1, 1, 600.0]}}})
        o._day_stop_back = lambda since, day: ab.AutoBot._day_stop_back(o, since, day)
        du = ab.AutoBot._duel_day(o, ts(24, 12, 0))
        self.assertEqual(du["tot"]["s"], [1, 1, 600.0])
        du["tot"]["s"] = [9, 9, 9.0]
        self.assertEqual(ab.AutoBot._duel_day(o, ts(24, 12, 5))["tot"]["s"], [9, 9, 9.0])   # worked out once, never again


class Phone(ph.Phone):
    def test_line_under_the_old_bot(self):
        both = dict(ph.V["both"], s={"n": 1, "open": 0, "w": 1, "l": 0, "net": 549, "tn": 30, "tw": 18, "tnet": -2754, "at": int(ts(24, 9, 34)), "lvl": 500.0})
        t = self.home(both=both)
        self.assertIn("₹500 पर रुकता तो", t)
        self.assertLess(t.index("पुराना बोट"), t.index("₹500 पर रुकता तो"))
        self.assertLess(t.index("₹500 पर रुकता तो"), t.index("उल्टा होता तो"))
        for s in ("+₹549", "-₹2,754", "1/0", "दिन का बंद फ़ायदा ₹500 होते ही आगे के नए सौदे नहीं", "आज 09:34 पर रुकता"):
            self.assertIn(s, t)
        self.assertNotIn("आज 09:34", self.home())   # an older server without the line: no note


if __name__ == "__main__":
    unittest.main()


class BlockedPremium(unittest.TestCase):
    """B680 (data-gaps item 4): a stopped signal's ATM option price now and 15 / 30 minutes later, from the stored chain window, to the deep record."""

    def bot(self):
        px = {"CE": 100.0, "PE": 80.0}
        chain = lambda n: {"rows": [{"strike": 59900, "ce": {"last_price": 120.0}, "pe": {"last_price": 60.0}},
                                    {"strike": 60000, "ce": {"last_price": px["CE"], "bid": 99.5, "ask": 100.5}, "pe": {"last_price": px["PE"]}}]}
        rows = []
        o = types.SimpleNamespace(deps={"chain_rows": chain}, deep=types.SimpleNamespace(write=lambda k, r, now=None: rows.append((k, dict(r)))))
        return o, px, rows

    def test_now_15_and_30_minutes(self):
        o, px, rows = self.bot()
        t = ts(24, 10, 0)
        ab.AutoBot._blocked_prem(o, "BANKNIFTY", {"box_dir": 1}, "chase", 59990.0, t)
        ab.AutoBot._blocked_prem(o, "BANKNIFTY", {"box_dir": 0, "filter_dir": 0}, "wv_low", 59990.0, t)   # no direction: nothing
        self.assertEqual(len(o._bp), 1)
        self.assertEqual((o._bp[0]["side"], o._bp[0]["k"], o._bp[0]["p0"], o._bp[0]["b0"]), ("CE", 60000.0, 100.0, 99.5))
        px["CE"] = 112.0
        ab.AutoBot._bp_resolve(o, t + 905)
        self.assertEqual(o._bp[0]["p15"], 112.0)
        self.assertEqual(rows, [])
        px["CE"] = 90.0
        ab.AutoBot._bp_resolve(o, t + 1805)
        self.assertEqual(rows, [("bp", {"t0": int(t), "n": "BANKNIFTY", "c": "chase", "side": "CE", "k": 60000.0, "p0": 100.0, "b0": 99.5, "a0": 100.5, "p15": 112.0, "p30": 90.0})])
        self.assertEqual(o._bp, [])

    def test_put_side_and_no_chain(self):
        o, px, rows = self.bot()
        ab.AutoBot._blocked_prem(o, "NIFTY", {"filter_dir": -1}, "mid", 60010.0, ts(24, 10, 0))
        self.assertEqual((o._bp[0]["side"], o._bp[0]["p0"]), ("PE", 80.0))
        o2 = types.SimpleNamespace(deps={}, deep=None)
        ab.AutoBot._blocked_prem(o2, "NIFTY", {"filter_dir": -1}, "mid", 60010.0, ts(24, 10, 0))
        self.assertFalse(hasattr(o2, "_bp"))
        ab.AutoBot._bp_resolve(o2, ts(24, 11, 0))   # never raises

    def test_wired_after_the_tape_row(self):
        src = open(os.path.join(ROOT, "backend", "auto_bot.py"), encoding="utf-8").read()
        self.assertIn("self._blocked_prem(name, st, code, spot, now)", src)
        self.assertIn("self._bp_resolve(now)   # B680", src)

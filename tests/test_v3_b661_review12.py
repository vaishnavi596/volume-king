"""B661 (owner 22 Dec "हाँ, 12 सुधार बनाओ"): the 12 points of the 22 Dec review."""
import datetime
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in ("src", "backend"):
    sys.path.insert(0, str(ROOT / p))
import auto_bot as ab
import crypto_engine as ce
import dhan_ws
import market_flow as mf
import server_paper_positions as sp
import v3_server_desk as desk

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
SYM = "SENSEX 82600 CE 24Dec26"


def at(*a):
    return datetime.datetime(*a, tzinfo=IST).timestamp()


class Engine(unittest.TestCase):
    def setUp(self):
        self.t = at(2026, 12, 24, 14, 41)
        self.d = tempfile.mkdtemp()
        self.path = os.path.join(self.d, "p.json")
        self.e = sp.PaperEngine(self.path, clock=lambda: self.t)
        env = mock.patch.dict(os.environ, {"BOTKING_TARGET_REVIEW": "1"})
        env.start()
        self.addCleanup(env.stop)

    def buy(self, tag=None, sym=SYM):
        p = self.e.open_option(sym, {"seg": "BSE_FNO", "sid": 1}, 20, 1, 100.0, 93.0, 105.0)
        if tag:
            self.e.set_tag(p["id"], tag)
        return next(x for x in self.e.positions if x["id"] == p["id"])

    def test_board_trade_ends_at_its_own_target(self):
        p = self.buy("सीधा")
        self.e.observe({SYM: 105.5})
        self.assertEqual((p["status"], p["reason"], p["exit"]), ("CLOSED", "TARGET", 105.0))

    def test_stop_is_booked_at_the_real_price_after_a_jump(self):
        p = self.buy("सीधा")
        self.e.observe({SYM: 80.0})
        self.assertEqual((p["reason"], p["exit"], p["pnl"], p["stop_slip"]), ("STOP_LOSS", 80.0, -400.0, 260.0))
        q = self.buy("सीधा")
        self.e.observe({SYM: 93.0})
        self.assertEqual(q["exit"], 93.0)
        self.assertNotIn("stop_slip", q)

    def test_expiry_closes_at_the_last_price_and_only_then(self):
        p, far = self.buy(), self.buy(sym="NIFTY 25500 CE 29Dec26")
        self.e.observe({SYM: 101.0, "NIFTY 25500 CE 29Dec26": 101.0})
        self.t = at(2026, 12, 24, 15, 15)
        self.assertEqual(self.e.expire_due(), [])
        self.t = at(2026, 12, 24, 15, 16)
        self.assertEqual([x["id"] for x in self.e.expire_due()], [p["id"]])
        self.assertEqual((p["status"], p["reason"], p["exit"], far["status"]), ("CLOSED", "EXPIRY", 101.0, "OPEN"))

    def test_expiry_missed_while_the_server_was_off(self):
        self.buy()
        self.e.observe({SYM: 102.0})
        self.e.expire_due()   # keeps the last seen price in the state file
        self.t = at(2026, 12, 24, 15, 20)
        e2 = sp.PaperEngine(self.path, clock=lambda: self.t)
        self.assertEqual(e2.expire_due(), [])   # same day: wait for the live price
        self.t = at(2026, 12, 28, 9, 20)
        e2.expire_due()
        q = e2.positions[0]
        self.assertEqual((q["status"], q["reason"], q["exit"], q["expiry_px"]), ("CLOSED", "EXPIRY", 102.0, "old"))

    def test_shares_never_expire(self):
        self.e.open("TCS", "BUY", 1, 100.0, 90.0, 120.0)
        self.t = at(2027, 6, 1, 11, 0)
        self.assertEqual(self.e.expire_due(), [])

    def test_win_after_costs(self):
        p = self.buy("सीधा")
        self.e.close(p["id"], 101.0)   # +20 gross, -30 after Rs 50
        d = self.e.report()["days"][0]
        self.assertEqual((d["wins"], d["losses"], d["net"]), (0, 1, -30.0))


class Bot(unittest.TestCase):
    def test_c6_does_not_flag_the_plain_rule(self):
        j = {"side": "CE", "t": 1, "entry": 683.3, "stop": round(683.3 * (1 - ab.SIMPLE_STOP_PCT / 100), 2), "target": round(683.3 * (1 + ab.SIMPLE_PCT / 100), 2)}
        self.assertFalse(ab.shadow_flags(j)["C6"])
        self.assertTrue(ab.shadow_flags(dict(j, target=round(683.3 * (1 + ab.SIMPLE_PCT / 200), 2)))["C6"])

    def test_board_row_and_tap_code(self):
        src = (ROOT / "backend/auto_bot.py").read_text(encoding="utf-8")
        row = src.split("def _pick_row")[1].split("def picks_refresh")[0]
        self.assertIn("prem * (1.0 - SIMPLE_STOP_PCT / 100.0)", row)
        self.assertIn('self.deps["tag"](pos["id"], "सीधा")', src.split("def take_pick")[1].split("def step(self)")[0])


class Flow(unittest.TestCase):
    def test_report_is_the_same_name_by_name_and_trim_keeps_the_newest(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "market-flow.jsonl"
            rows = [{"t": 1000 + 60 * i, "n": n, "px": 100 + (i % 7) * k, "bu": "LONG_BUILDUP", "cm": 10.0 * (100 + i), "pm": 900.0, "co": 100.0 + i, "po": 90.0}
                    for i in range(80) for n, k in (("NIFTY", 1), ("M&M", -1))]
            p.write_text("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\nbad\n", encoding="utf-8")
            self.assertEqual(dict(mf.by_name(p)), mf.load(p))
            self.assertIn("2 नाम • 160 लाइनें", mf.report_lines(str(p))[0])
            with mock.patch.object(mf, "KEEP_LINES", 50):
                mf.append(p, [{"t": 9999, "n": "NIFTY", "px": 1}], 3600)
            left = p.read_text(encoding="utf-8").splitlines()
            self.assertEqual((len(left), json.loads(left[-1])["t"]), (50, 9999))
            self.assertEqual(os.listdir(d), ["market-flow.jsonl"])
        self.assertIn("कोई डेटा नहीं", mf.report_lines("/no/such")[0])


class Holiday(unittest.TestCase):
    def test_server_clock_knows_christmas(self):
        self.assertFalse(dhan_ws.market_hours(at(2026, 12, 25, 11, 0)))
        self.assertFalse(dhan_ws.core_hours(at(2026, 12, 25, 11, 0)))
        self.assertTrue(dhan_ws.core_hours(at(2026, 12, 24, 11, 0)))
        self.assertTrue(dhan_ws.core_hours(at(2028, 1, 3, 11, 0)))   # an unlisted year is not called a holiday
        gw = (ROOT / "backend/clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn("known_trading_holiday(ist)", gw.split("def regular_session_now")[1].split("def option_levels_expiry")[0])
        self.assertIn('"$ROOT/v3_equity_session_calendar.py"', (ROOT / "ops/install_server_away_20261127.sh").read_text(encoding="utf-8"))


class Crypto(unittest.TestCase):
    def fetch(self, path, params=None):
        if "history" in path:
            s, e, st = int(params["start"]), int(params["end"]), 3600 if params["resolution"] == "1h" else 60
            return {"result": [{"time": t, "open": 100, "high": 101, "low": 99, "close": 100, "volume": 1} for t in range(s - s % st + st, e, st)]}
        return {"result": [{"symbol": v, "mark_price": 100, "funding_rate": 0.01, "oi": 10, "quotes": {"best_bid": 99.99, "best_ask": 100.01}} for v in ce.SYMBOL.values()]}

    def test_minutes_missed_by_a_restart_are_replayed(self):
        for off in (30, 540, 720):
            now = [1797950000.0]
            d = tempfile.mkdtemp()
            e = ce.Engine(d, lambda: now[0], self.fetch)
            e.once()
            e.save(True)
            before = e.gap_min
            now[0] += off * 60
            e2 = ce.Engine(d, lambda: now[0], self.fetch)
            e2.once()
            self.assertAlmostEqual(e2.gap_min - before, off, delta=2)
            ts = [b[0] for b in e2.m1["BTC"]]
            self.assertEqual(ts, sorted(set(ts)))

    def test_funding_time(self):
        e = ce.Engine(tempfile.mkdtemp(), lambda: at(2026, 12, 23, 5, 29), self.fetch)
        e.fund_at = at(2026, 12, 23, 5, 28)
        e.funding(at(2026, 12, 23, 5, 29))
        self.assertEqual(e.fund_at, at(2026, 12, 23, 5, 28))
        e.funding(at(2026, 12, 23, 5, 31))
        self.assertEqual(e.fund_at, at(2026, 12, 23, 5, 31))


class Phone(unittest.TestCase):
    def test_period_lines_are_net(self):
        d = {"day": "2026-12-22", "trades": 2, "wins": 1, "losses": 1, "stop": 1, "target": 0, "pnl": 100.0, "net": -20.0}
        self.assertIn("नेट -20.00 (खर्च से पहले +100.00)", desk.report_line(d))
        self.assertEqual(desk.day_net({"pnl": 5.0}), 5.0)
        self.assertIn("कुल नेट (दिखे हुए): -20.00", desk.total_line({"total_pnl": 100.0, "total_net": -20.0}))
        self.assertIn("खर्च से पहले", desk.total_line({"total_pnl": 100.0}))
        self.assertNotIn("11 में से", (ROOT / "src/main.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

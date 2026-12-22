"""B286 memory bank: records entry context, advice history, outcome and entry plans; survives restart; never touches orders."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("backend", "src"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import brain_memory as bm  # noqa: E402
import trade_advisor as adv  # noqa: E402
from server_paper_positions import PaperEngine  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def mk(path, t0=1_800_000_000):
    c = Clock(t0)
    return bm.BrainMemory(path, clock=c), c


class Memory(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "brain.sqlite3")

    def tearDown(self):
        self.dir.cleanup()

    def pos(self, **kw):
        base = {"id": "p1", "symbol": "NIFTY 25000 CE", "kind": "OPTION", "side": "BUY", "status": "OPEN", "entry": 100.0, "qty": 75, "lots": 1,
                "stop": 85.0, "target": 140.0, "opened_at": 1_800_000_000, "window": "BEST_TREND", "fills": [{"price": 100.0, "qty": 75, "lots": 1}]}
        base.update(kw)
        return base

    def test_open_snapshot_close_outcome(self):
        m, c = mk(self.path)
        snap = lambda p: {"agree": {"pct": 71, "yes": ["T", "O"], "no": ["news"]}, "price": 24990}
        self.assertEqual(m.sync([self.pos()], snap, c.t), (1, 0))
        self.assertEqual(m.sync([self.pos()], snap, c.t + 10), (0, 0))        # not duplicated
        m.record_advice({"id": "p1", "action": "HOLD", "level": "ok", "agree_pct": 71, "r": 0.6, "px": 106.0, "yes": ["T"], "no": []}, c.t + 20)
        m.record_advice({"id": "p1", "action": "HOLD", "level": "ok", "agree_pct": 72, "r": 1.4, "px": 114.0, "yes": ["T"], "no": []}, c.t + 40)   # same opinion, <5 min: no new row
        m.record_advice({"id": "p1", "action": "EXIT", "level": "act", "agree_pct": 35, "r": -0.5, "px": 92.0, "yes": [], "no": ["T"]}, c.t + 60)
        closed = self.pos(status="CLOSED", exit=85.0, reason="STOP_LOSS", pnl=-1125.0, closed_at=c.t + 3600, averaged=False)
        self.assertEqual(m.sync([closed], snap, c.t + 3600), (0, 1))
        row = m.db.execute("SELECT status,reason,pnl,r_final,hold_min,mfe_r,mae_r,ctx_missing,win FROM trades WHERE id='p1'").fetchone()
        self.assertEqual(row[:3], ("CLOSED", "STOP_LOSS", -1125.0))
        self.assertAlmostEqual(row[3], -1.0)                  # lost exactly the planned risk: -1 R
        self.assertEqual(row[4], 60.0)
        self.assertEqual((row[5], row[6]), (1.4, -0.5))      # best and worst R while it ran
        self.assertEqual((row[7], row[8]), (0, "BEST_TREND"))
        self.assertEqual(m.db.execute("SELECT COUNT(*) FROM advice").fetchone()[0], 2)   # HOLD once + EXIT
        s = m.summary()
        self.assertEqual((s["trades"], s["open"], s["closed_with_context"], s["advice_rows"]), (1, 0, 1, 2))

    def test_survives_restart_and_missing_snapshot(self):
        m, c = mk(self.path)
        def boom(p):
            raise ValueError("no candles")
        m.sync([self.pos()], boom, c.t)
        m.db.close()
        m2, _ = mk(self.path)
        self.assertEqual(m2.summary()["trades"], 1)
        self.assertEqual(m2.db.execute("SELECT ctx_missing FROM trades").fetchone()[0], 1)    # trade kept even without context
        self.assertEqual(m2.sync([self.pos()], None, c.t + 5), (0, 0))

    def test_closed_before_first_sight_is_still_stored(self):
        m, c = mk(self.path)
        done = self.pos(id="old", status="CLOSED", exit=140.0, reason="TARGET", pnl=3000.0, closed_at=c.t - 100)
        m.sync([done], None, c.t)
        r = m.db.execute("SELECT status,r_final,ctx_missing FROM trades WHERE id='old'").fetchone()
        self.assertEqual(r[0], "CLOSED")
        self.assertAlmostEqual(r[1], 2.667, places=2)
        self.assertEqual(r[2], 1)

    def test_entry_plan_dedupe(self):
        m, c = mk(self.path)
        res = {"plan": "NOW", "agree_pct": 66, "max_pay": 110.0, "stop_premium": 85.0, "target_premium": 140.0, "rr_now": 2.6, "iv": 0.18, "delta": 0.5, "yes": ["T"], "no": []}
        self.assertTrue(m.record_plan("NIFTY", "2026-12-01", 25000.0, "CE", 100.0, res))
        self.assertFalse(m.record_plan("NIFTY", "2026-12-01", 25000.0, "CE", 100.0, res))     # typing loop: same ask within a minute
        c.t += 120
        self.assertTrue(m.record_plan("NIFTY", "2026-12-01", 25000.0, "CE", 100.0, res))
        self.assertFalse(m.record_plan("NIFTY", "2026-12-01", 25000.0, "CE", 101.0, {"ok": False, "reason": "x"}))    # failed advisor answer is not a plan
        self.assertEqual(m.summary()["plans"], 2)

    def test_backup_after_close_keeps_seven(self):
        m, c = mk(self.path)
        m.sync([self.pos()], None, c.t)
        day = datetime(2026, 12, 1, 9, 0, tzinfo=IST).timestamp()
        self.assertIsNone(m.backup_daily(day))                       # morning: no backup
        made = []
        for i in range(9):
            t = datetime(2026, 12, 1 + i, 16, 30, tzinfo=IST).timestamp()
            made.append(m.backup_daily(t))
        self.assertTrue(all(made))
        self.assertIsNone(m.backup_daily(datetime(2026, 12, 9, 17, 0, tzinfo=IST).timestamp()))   # once per day
        left = [f for f in os.listdir(self.dir.name) if ".bak-" in f]
        self.assertEqual(len(left), 7)
        chk = bm.sqlite3.connect(os.path.join(self.dir.name, sorted(left)[-1]))
        self.assertEqual(chk.execute("SELECT COUNT(*) FROM trades").fetchone()[0], 1)         # the copy is a real, readable database
        chk.close()

    def test_real_paper_engine_round_trip(self):
        m, c = mk(self.path)
        eng = PaperEngine(os.path.join(self.dir.name, "paper.json"))
        p = eng.open("RELIANCE", "BUY", 10, 1000.0, 990.0, 1030.0)
        rows = [dict(x) for x in eng.positions]
        m.sync(rows, None, c.t)
        self.assertEqual(m.summary()["open"], 1)
        eng.observe({"RELIANCE": 989.0})
        m.sync([dict(x) for x in eng.positions], None, c.t + 30)
        r = m.db.execute("SELECT status,reason,r_final FROM trades").fetchone()
        self.assertEqual(r[0:2], ("CLOSED", "STOP_LOSS"))
        self.assertAlmostEqual(r[2], -1.1)   # B661: booked at the real price 989, not at the stop 990

    def test_entry_snapshot_uses_advisor_agreement(self):
        ctx = {"price": 100.0, "vwap": 99.0, "atr5": 1.0, "day_high": 101.0, "day_low": 98.0, "tone": "GOOD", "profile": None,
               "box": {"T": {"b": 80, "s": 20}, "M": {"h60": {"lean": "BULLISH"}}}, "scan": {"1m": {"bias": "BULLISH"}}, "bars": [[0, 1, 1, 1, 1, 1]] * 8}
        snap = bm.entry_snapshot(ctx, adv.agreement, 1)
        self.assertEqual(snap["m60"], "BULLISH")
        self.assertEqual(snap["boxes"]["T"], {"b": 80, "s": 20})
        self.assertIn("T", snap["agree"]["yes"])
        self.assertIsNone(bm.entry_snapshot(None, adv.agreement, 1))


class Wiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8") as fh:
            cls.gw = fh.read()
        with open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8") as fh:
            cls.inst = fh.read()
        with open(os.path.join(ROOT, "backend", "brain_memory.py"), encoding="utf-8") as fh:
            cls.mod = fh.read()

    def test_gateway_records_without_blocking_engine(self):
        g = self.gw
        self.assertIn("brain_memory", g)
        self.assertIn("brain.record_advice(item, now)", g)
        self.assertIn("brain.record_plan(", g)
        self.assertIn("brain_sync()", g[g.index("def advice_loop"):g.index("quote_cache = {")])
        self.assertIn("brain = None", g)                              # optional: the engine runs without it
        self.assertIn("memory=(brain.summary()", g)

    def test_installer_ships_the_module(self):
        self.assertIn("brain_memory.py", self.inst)
        self.assertIn("py_compile \"$WORK/brain_memory.py\"", self.inst)
        self.assertIn("server_report.py brain_memory.py pin_login.py oi_backtest.py oi_lock.py history_bank.py; do", self.inst)

    def test_module_has_no_network_or_order_code(self):
        for bad in ("urllib", "requests", "socket", "http", "place_order", "LIVE_ORDERS_ENABLED", "paper_open", ".open("):
            self.assertNotIn(bad, self.mod)


if __name__ == "__main__":
    unittest.main()

"""B652 (owner 22 Dec 09:42): simple-mode and board trades: stop 7%, target 5%, no mid-trade exits, no half booking; P5 / P8 plain twins for comparison."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


class Plain(unittest.TestCase):
    def setUp(self):
        self._old = (ab.SIG_LIMIT, ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.PLAIN_EXITS, ab.SIMPLE_STOP_PCT)
        ab.SIG_LIMIT, ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.PLAIN_EXITS, ab.SIMPLE_STOP_PCT = True, True, "2026-12-01", True, True, 7.0

    def tearDown(self):
        ab.SIG_LIMIT, ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.PLAIN_EXITS, ab.SIMPLE_STOP_PCT = self._old

    def test_levels_7_5_no_half_and_twins(self):
        t = [ts(10, 0)]
        bot, _o, live = make(lambda: t[0])
        got = []

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, **kw):
            got.append((limit, stop, target, partial))
            live.add("p1")
            return {"id": "p1", "qty": 75}
        bot.deps.update({"open": do_open, "cancel_pending": lambda *a: True, "contract": lambda *a: {"seg": "NSE_FNO", "sid": "1"},
                         "watch_raw": lambda *a: None, "px_raw": lambda *a: 100.0, "sig_px": lambda *a: None})
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        for _ in range(3):
            bot.step(); t[0] += 20
        self.assertEqual(got, [(98.0, 91.14, 102.9, None)])   # order 98, stop -7%, target +5%, no half booking
        tw = {w["kind"]: w for w in bot.state.get("twins") or []}
        self.assertEqual((tw["P5"]["spct"], tw["P5"]["tpct"], tw["P8"]["spct"], tw["P8"]["tpct"]), (5.0, 5.0, 8.0, 5.0))

    def test_b653_market_buy_levels_from_fill(self):
        ab.SIG_LIMIT = False
        t = [ts(10, 0)]
        bot, _o, live = make(lambda: t[0])
        got, edits = [], []

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, **kw):
            got.append((limit, stop, target))
            live.add("p1")
            return {"id": "p1", "qty": 75, "entry": 101.0}   # quote 100, filled at 101
        bot.deps.update({"open": do_open, "cancel_pending": lambda *a: True, "contract": lambda *a: {"seg": "NSE_FNO", "sid": "1"},
                         "watch_raw": lambda *a: None, "px_raw": lambda *a: 100.0, "edit_levels": lambda pid, ch: edits.append((pid, ch))})
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        for _ in range(3):
            bot.step(); t[0] += 20
        self.assertEqual(got, [(None, 93.0, 105.0)])                      # no order under the price
        self.assertEqual(edits, [("p1", {"stop": 93.93, "target": 106.05})])   # -7% / +5% from the 101 fill
        self.assertIn("|sig0", ab.rules_line())

    def test_no_mid_trade_exit(self):
        t = [ts(11, 0)]
        bot, _o, live = make(lambda: t[0])
        closed, stops = [], []
        live.add("x1")
        bot.deps.update({"position": lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 93.0, "booked": True}, 97.0),
                         "close": lambda *a: closed.append(a), "edit_stop": lambda *a: stops.append(a),
                         "advice": lambda i: {"action": "EXIT", "level": "act", "title": "x"}, "flow": lambda n: []})
        bot.state["day"] = "2026-12-02"
        bot.state["taken"] = [{"id": "x1", "name": "NIFTY", "t": int(t[0]) - 3000, "side": "CE", "strike": 24500, "exit_by": int(10 * 60), "exp": True, "filled": True}]
        bot._manage(list(bot.state["taken"]), t[0])
        bot._morning_exit(list(bot.state["taken"]), 11 * 60, t[0])
        self.assertEqual((closed, stops), ([], []))   # advice EXIT, trail after booking, morning exit: none acts

    def test_twin_default_levels_and_report(self):
        bot, _o, _l = make(lambda: ts(10, 0))
        self.assertIn("|sl7|plain1|sig1", ab.rules_line())
        lines = ab.compact_lines([], [{"kind": "P8", "t": 100, "entry": 100.0, "qty": 75, "exit": {"pnl": 325.0}}], [], 0)
        self.assertTrue(any(l.startswith("K|P8|n1|w1|+325") for l in lines))
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn('_tp = w.get("tpct") or (_sp if w.get("spct") else SIMPLE_PCT)', src)


if __name__ == "__main__":
    unittest.main()

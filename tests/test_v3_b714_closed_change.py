"""B714 (owner's Home of 29 Dec 2026, 21:25): "NIFTY 0.0%" on a day of -0.46%. After the close the day's change comes from the daily closes; and every share's box on the "शेयर रखो" card holds its own lines."""
import sys
import textwrap
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "backend"), str(ROOT / "tests")]
import dhan_ws  # noqa: E402
import momentum_card as mc  # noqa: E402
import morning_pick as mp  # noqa: E402

GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
ts = lambda d, h=0, m=0: datetime(2026, 12, d, h, m, tzinfo=mp.IST).timestamp()   # noqa: E731
OFF = {25, 26, 27}
open_day = lambda t: datetime.fromtimestamp(t, mp.IST).day not in OFF   # noqa: E731
BARS = [[ts(d), c, c, c, c, 0] for d, c in ((23, 25100.0), (24, 25280.4), (28, 25390.65), (29, 25274.85))]


class Change(unittest.TestCase):
    def test_which_session_the_prices_belong_to(self):
        for now, day in ((ts(29, 20, 25), "2026-12-29"), (ts(30, 8, 50), "2026-12-29"), (ts(29, 9, 14), "2026-12-28"), (ts(29, 9, 15), "2026-12-29"), (ts(27, 12), "2026-12-24"), (ts(28, 8), "2026-12-24")):
            self.assertEqual(mp.last_session(now, open_day), day)
        self.assertIsNone(mp.last_session(ts(29, 12), lambda t: False))

    def test_the_days_change_from_the_daily_closes(self):
        self.assertEqual(mp.closed_change(BARS, 25274.85, "2026-12-29"), -0.46)
        self.assertEqual(mp.closed_change(BARS[:-1], 25274.85, "2026-12-29"), -0.46)     # today's bar is not in the file yet: the feed's last price
        self.assertEqual(mp.closed_change(BARS, None, "2026-12-28"), 0.44)               # over the holiday and the weekend
        for bars, ltp in ((BARS[-1:], 25274.85), ([], 1.0), (None, 1.0), (BARS[:1], None), ([[1, 2]], 5.0)):
            self.assertIsNone(mp.closed_change(bars, ltp, "2026-12-29"))
        self.assertIsNone(mp.closed_change([[ts(15), 1, 1, 1, 100.0, 0]], 101.0, "2026-12-29"))   # a file that is two weeks behind

    def gateway(self, now, session, row, bars, chg=None, last=None):
        body = textwrap.dedent(GW[GW.index("    def m9_index(name):"):GW.index("    def m9_want(seg, sid):")])
        files = {"BOTKING_DAILY_FILE": {"bars": {"NIFTY": bars}}, "BOTKING_QUOTES_FILE": {"rows": {"NIFTY": dict({"chg": chg}, **({} if last is None else {"ltp": last}))}}}
        import datetime as dt
        env = dict(known={"NIFTY": ("IDX_I", 13)}, ws_feed={"obj": NS(row=lambda s, i: row)}, time=NS(time=lambda: now), regular_session_now=lambda: session, mpick=mp,
                   advice_file=lambda n, d, gz=False: files[n], known_trading_holiday=lambda d: d.day in OFF, datetime=dt.datetime, timezone=dt.timezone, timedelta=dt.timedelta)
        exec(body, env)
        return env["m9_index"]("NIFTY")

    def test_the_gateway_as_on_that_evening(self):
        """The stored values of 29 Dec 2026: last traded 25223.45 (candle bank 15:30; the phone at 22:23 showed it from the server's price table, with 0.0%), official
        closes 25274.85 and 25390.65 (Dhan's daily bars, already read at 16:26 by the share card)."""
        self.assertFalse(dhan_ws.market_hours(ts(29, 20, 25)))                               # the server restarted then: no live feed any more, so no row
        self.assertEqual(self.gateway(ts(29, 22, 23), False, None, BARS, chg=0.0, last=25223.45), -0.46)
        self.assertEqual(self.gateway(ts(29, 22, 23), False, None, BARS[:-1], chg=0.0, last=25223.45), -0.66)   # the day's own bar not there yet: the last traded price
        day = {"ltp": 25223.45, "pc": 25390.65, "t": ts(29, 15, 34)}                         # no restart: the day's row is still there
        self.assertEqual(self.gateway(ts(29, 18), False, day, BARS[:-1], chg=0.0), -0.66)
        self.assertEqual(self.gateway(ts(29, 11), True, dict(day, ltp=25300.0, t=ts(29, 11)), BARS), -0.36)     # in the session: the feed's own, as before
        self.assertEqual(self.gateway(ts(29, 11), True, None, BARS, chg=-0.36, last=25300.0), -0.36)            # in the session without a tick: the price table, as before
        for bars in ([], BARS[:1], BARS[:2]):                                                    # nothing sure: a dash, never the table's 0.0%
            self.assertIsNone(self.gateway(ts(29, 22, 23), False, None, bars, chg=0.0, last=25223.45))


class Shares(unittest.TestCase):
    def test_every_box_holds_its_own_four_lines(self):
        """The text the owner copied had two shares' lines the other way round; the page itself keeps each share's lines in one box."""
        import test_v3_momentum_paper as T
        card = T.Card("test_ends")
        rows = [{"s": "ATHERENERG", "q": 2, "b": 2165.2, "p": 2160.0, "g": -0.25}, {"s": "SHREEJISPG", "q": 5, "b": 940.1, "p": 760.0, "g": -19.3}]
        snap = dict(card.snap(), rows=rows)
        out = mc.build(T.FakeFt(), dict(card.C, ORANGE="ORANGE"), lambda s, size=14, color="WHITE", bold=False: T.Ctl(t=str(s), colour=color), snap, lambda k, t, c: T.Ctl(t=t))
        pair = next(x for x in out if getattr(x, "kind", "") == "Row" and "1. ATHERENERG" in T.words(x))
        boxes = [[w for w in T.words(b) if w[-1:] == "%" or "₹" in w or ". " in w] for b in pair.args[0]]
        self.assertEqual(boxes, [["1. ATHERENERG", "-0.2%", "2 × ₹2,165", "अब ₹4,320"], ["2. SHREEJISPG", "-19.3%", "5 × ₹940", "अब ₹3,800"]])


if __name__ == "__main__":
    unittest.main()

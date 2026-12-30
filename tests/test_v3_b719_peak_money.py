"""B719 (owner 30 Dec 10:46 "आज की पीक पूंजी ऑप्शन की कितनी है वो लिखा हुआ नहीं दिख रहा है"): money in use and the day's peak are always on Home, and in the five-a-day card."""
import pathlib
import re
import sys
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import test_v3_b667_phone_page as P   # noqa: E402
import v3_morning_page as mp   # noqa: E402
import v3_server_desk as desk   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
T = 1798603260   # 30 Dec 2026 09:31 IST


def trade(n, px, lot, t0=T, t1=None, **k):
    return dict({"n": n, "s": "CE", "id": "x" + n, "in": px, "lot": lot, "money": int(px * lot), "t0": t0, "st": "out" if t1 else "open", "x": 1.0, "mv": 0.5, "net": -50, "px": px}, **({"t1": t1} if t1 else {}), **k)


DAY = [trade("DIVISLAB", 381.6, 100), trade("INDIGO", 180.0, 150), trade("BAJFINANCE", 32.7, 750), trade("BAJAJFINSV", 49.9, 300), trade("JIOFIN", 6.1, 2350)]


class Five(unittest.TestCase):
    def test_all_open_together(self):
        now, peak, at = mp.money_used(DAY)
        self.assertEqual((now, peak, at), (118990, 118990, T))
        self.assertEqual(mp.money_line(DAY), "लगी ₹118,990 • आज की पीक ₹118,990 (09:31)")

    def test_peak_stays_after_the_last_sale(self):
        done = [dict(t, st="out", t1=T + 600 + i) for i, t in enumerate(DAY)]
        self.assertEqual(mp.money_used(done), (0, 118990, T))

    def test_only_money_that_was_in_use_at_the_same_time_counts(self):
        a, b = trade("A", 100, 100, t1=T + 60), trade("B", 50, 100, t0=T + 60)
        self.assertEqual(mp.money_used([b, a]), (5000, 10000, T))

    def test_records_and_names_not_bought_do_not_count(self):
        rows = [dict(DAY[0], id=None), dict(DAY[1], two=1), dict(DAY[2], st="miss"), {"n": "X", "st": "wait"}]
        self.assertEqual(mp.money_used(rows), (0, 0, None))
        self.assertEqual(mp.money_line(None), "लगी ₹0 • आज की पीक ₹0")

    def test_an_older_answer_without_money(self):
        t = dict(DAY[0]);t.pop("money")
        self.assertAlmostEqual(mp.money_used([t])[1], 38160.0)

    def test_the_line_is_in_the_card(self):
        v = dict(P.V, five=dict({"st": "picked", "of": 5, "split": [5, 0]}, picks=DAY))
        text = "\n".join(c.text() for c in P.page().fives(v))
        self.assertIn("लगी ₹118,990 • आज की पीक ₹118,990 (09:31)", text)


class Book(unittest.TestCase):
    def test_todays_peak_only(self):
        self.assertEqual(desk.day_peak({"day": "2026-12-30", "capital": {"day_peak": 0.0}}, "2026-12-30"), 0.0)
        self.assertEqual(desk.day_peak({"day": "2026-12-29", "capital": {"day_peak": 38036.0}}, "2026-12-29"), 38036.0)
        for b in (None, {}, {"capital": None}, {"capital": {"day_peak": None}}, {"day": "2026-12-29", "capital": {"day_peak": 38036.0}}):
            self.assertIsNone(desk.day_peak(b, "2026-12-30"))


class SmallThings(unittest.TestCase):
    def test_the_copy_time_of_another_day_says_its_date(self):
        self.assertEqual(desk.copy_stamp("2026-12-30 10:48", "2026-12-30"), "10:48")
        self.assertEqual(desk.copy_stamp("2026-12-29 13:47", "2026-12-30"), "29 दिसं 13:47")
        self.assertEqual([desk.copy_stamp(x, "2026-12-30") for x in (None, "", "13:47", "खराब 13:47")], ["", "", "13:47", "13:47"])

    def test_the_open_share_card_keeps_its_number(self):
        self.assertIn("no=morning_ui().no(6 if one_way_on() else 5) if morning_on() else None", MAIN)


class Home(unittest.TestCase):
    """The app's own card, as the page tests start it."""

    def card(self, orders, peak, day=None):
        try:
            from test_audit import start
            _p, v = start({"scanner_live": False})
        except (ImportError, AttributeError) as exc:
            self.skipTest("the app can't be started here: %s" % exc)
        today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
        v["desk_cache"]["book"] = {"day": day or today, "orders": orders, "capital": {"now": 0, "day_peak": peak}}
        gate = type(v["clone_v2_gateway"])
        with mock.patch.object(gate, "connected", new_callable=mock.PropertyMock, return_value=True):
            out, st = [], [v["desk_positions_build"]()]
        while st:
            c = st.pop(0)
            if isinstance(getattr(c, "value", None), str):
                out.append(c.value)
            st = [x for x in c._get_children() if x is not None] + st
        return " | ".join(out)

    def test_no_trade_and_after_the_last_one(self):
        self.assertIn("अभी लगी | ₹0 | आज की पीक | ₹0", self.card([], 0.0))
        done = {"id": "1", "symbol": "NIFTY 25300 PE 05Jan27", "side": "BUY", "status": "CLOSED", "entry": 100.0, "exit": 105.0, "qty": 65, "pnl": 325.0, "net_pnl": 275.0, "reason": "TARGET", "closed_at": time.time()}
        self.assertIn("अभी लगी | ₹0 | आज की पीक | ₹38,036", self.card([done], 38036.0))

    def test_another_days_peak_is_never_todays(self):
        self.assertIn("आज की पीक | —", self.card([], 38036.0, "2026-12-01"))

    def test_with_an_open_trade_the_four_numbers_stay(self):
        run = {"id": "1", "symbol": "NIFTY 25300 PE 05Jan27", "side": "BUY", "status": "OPEN", "entry": 100.0, "ltp": 101.0, "qty": 65, "stop": 93.0, "target": 105.0, "floating_pnl": 65.0, "invested": 6500.0, "opened_at": time.time() - 60}
        t = self.card([run], 6500.0)
        self.assertEqual(len(re.findall("पीक", t)), 1)
        self.assertRegex(t, r"लगी \| ₹6,500 \| पीक \| ₹6,500 \| स्टॉप पर \| -₹")


if __name__ == "__main__":
    unittest.main()

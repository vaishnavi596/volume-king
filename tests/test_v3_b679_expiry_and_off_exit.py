"""B679 (scan of 24 Dec): BSE takes the next expiry in its last two days like the indices, and a trade the bot had opened still ends at 15:15 when the bot is off."""
import sys
import unittest
from unittest import mock
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
import morning_pick as mp  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402

SRC = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")


def strikes_on(day, name, keys, bse=True, nearest=False):
    """Runs the real auto_strikes body with a fixed 'today' and a small contract list."""
    body = SRC[SRC.index("    def auto_strikes(name"):SRC.index("    def auto_plan(")]
    body = "\n".join(x[4:] for x in body.splitlines())

    class Fixed(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(day.year, day.month, day.day, 9, 40, tzinfo=tz)
    ns = {"option_contract": lambda *a: None, "contract_cache": {"data": {k: 1 for k in keys}}, "datetime": Fixed, "date": date,
          "timezone": timezone, "timedelta": timedelta, "IDX_NEXT_EXP": True, "BSE_NEXT_EXP": bse}
    exec(body, ns)
    return ns["auto_strikes"](name, nearest)


KEYS = ["BSE|2026-12-29|4300|CE", "BSE|2027-01-25|4300|CE", "BSE|2027-01-25|4400|CE", "TCS|2026-12-29|3000|CE", "TCS|2027-01-25|3000|CE",
        "NIFTY|2026-12-29|25000|CE", "NIFTY|2027-01-05|25000|CE"]


class BseExpiry(unittest.TestCase):
    def test_last_two_days_use_the_next_expiry(self):
        for d in (28, 29):
            self.assertEqual(strikes_on(date(2026, 12, d), "BSE", KEYS), ("2027-01-25", [4300.0, 4400.0]))
        self.assertEqual(strikes_on(date(2026, 12, 28), "NIFTY", KEYS)[0], "2027-01-05")

    def test_earlier_days_other_shares_and_the_chain_call_stay_as_they_were(self):
        self.assertEqual(strikes_on(date(2026, 12, 24), "BSE", KEYS)[0], "2026-12-29")
        self.assertEqual(strikes_on(date(2026, 12, 28), "TCS", KEYS)[0], "2027-01-25")   # B712: every share like BSE, any of them can be among the five
        self.assertEqual(strikes_on(date(2026, 12, 24), "TCS", KEYS)[0], "2026-12-29")
        self.assertEqual(strikes_on(date(2026, 12, 28), "BSE", KEYS, nearest=True)[0], "2026-12-29")
        self.assertEqual(strikes_on(date(2026, 12, 28), "BSE", KEYS, bse=False)[0], "2026-12-29")

    def test_without_a_next_expiry_the_present_one_stays(self):
        self.assertEqual(strikes_on(date(2026, 12, 28), "BSE", KEYS[:1])[0], "2026-12-29")


    def test_evening_list_was_already_on_the_next_expiry(self):
        for d in ("2026-12-28", "2026-12-29"):   # the list made on the evening of 24 / 28 Dec for the next trading day
            self.assertEqual(mp.pick_expiry(["2026-12-29", "2027-01-25"], d), "2027-01-25")

    def entry(self, prem, lot=200, ok=True):
        t = [ts(10, 0, day=(2026, 12, 28))]
        bot, opened, _ = make(lambda: t[0])
        asked = []
        bot.deps["spot"] = lambda n: 4310.0
        bot.deps["strikes"] = lambda n: strikes_on(date(2026, 12, 28), n, KEYS)

        def plan(name, expiry, strike, side):
            asked.append((expiry, strike, side))
            return {"ok": True, "plan": "NOW", "premium": prem, "stop_premium": prem * .6, "target_premium": prem * 1.5, "agree_pct": 80} if ok else \
                {"ok": False, "reason": "भाव बैंक में नहीं"}
        bot.deps["plan"] = plan
        bot.deps["contract"] = lambda n, e, k, s: {"seg": "NSE_FNO", "sid": "1", "lot": lot, "lot_size": lot}
        bot.set_config(True, 200, 10, [])
        bot.cfg["rules"] = [{"name": "BSE", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "15:15"}]   # live: BSE comes from the pool with the NIFTY rule
        with mock.patch.object(ab, "B484", True):
            bot.step(); t[0] += 20; bot.step()
        return bot, opened, asked

    def test_minimum_price_is_judged_on_the_new_contract(self):
        bot, opened, asked = self.entry(60.0)
        self.assertFalse(opened)
        self.assertEqual({a[0] for a in asked}, {"2027-01-25"})
        self.assertIn("₹60.00 < ₹80", bot.status()["names"]["BSE"]["why"])
        self.assertEqual(len(self.entry(170.0)[1]), 1)

    def test_no_price_for_the_next_expiry_means_no_trade_and_no_fall_back(self):
        bot, opened, asked = self.entry(170.0, ok=False)
        self.assertFalse(opened)
        self.assertEqual({a[0] for a in asked}, {"2027-01-25"})
        self.assertIn("प्लान नहीं मिला", bot.status()["names"]["BSE"]["why"])


class OffExit(unittest.TestCase):
    def bot(self, hm, day=(2026, 12, 28), on=False, **kw):
        bot, opened, live = make(lambda: ts(*hm, day=day))
        closed = []
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 93.0}, 101.0) if i in live else (None, None)
        bot.deps["close"] = lambda i, px, reason="MANUAL": (closed.append((i, reason)), live.discard(i))
        bot.set_config(on, 200, 10, [], carry=True)
        live.add("x1")
        bot.state["day"] = "%04d-%02d-%02d" % day
        bot.state["taken"] = [dict({"id": "x1", "name": "NIFTY", "t": 0, "side": "CE", "strike": 25000, "exp": True}, **kw)]
        bot.step()
        return bot, closed, opened

    def test_bot_trade_ends_at_1515_although_the_bot_is_off(self):
        bot, closed, opened = self.bot((15, 15))
        self.assertEqual(closed, [("x1", "BOT_SQUARE_OFF")])
        self.assertTrue(bot.state["taken"][0]["closed_by_bot"])
        self.assertFalse(opened)

    def test_nothing_happens_before_1515_after_1535_or_at_the_weekend(self):
        for hm, day in (((15, 14), (2026, 12, 28)), ((15, 35), (2026, 12, 28)), ((15, 20), (2026, 12, 27)), ((9, 20), (2026, 12, 28))):
            self.assertEqual(self.bot(hm, day)[1], [], (hm, day))

    def test_a_trade_the_owner_keeps_overnight_stays_open(self):
        self.assertEqual(self.bot((15, 16), exp=False)[1], [])

    def test_switched_off_after_1515_still_closes_what_is_left(self):
        for m in (16, 34):
            self.assertEqual(self.bot((15, m))[1], [("x1", "BOT_SQUARE_OFF")])

    def test_a_trade_with_no_price_is_tried_again(self):
        bot, closed, _ = self.bot((15, 14))
        good = bot.deps["position"]
        bot.clock = lambda: ts(15, 16, day=(2026, 12, 28))
        bot.deps["position"] = lambda i: (good(i)[0], None)
        bot.step()
        self.assertEqual(closed, [])
        bot.deps["position"] = good
        bot.step()
        self.assertEqual(closed, [("x1", "BOT_SQUARE_OFF")])

    def test_same_result_as_with_the_bot_on(self):
        self.assertEqual(self.bot((15, 15), on=True)[1], self.bot((15, 15))[1])


if __name__ == "__main__":
    unittest.main()

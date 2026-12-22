"""Official 2026 NSE/BSE equity session-gating test; no network/quotes/orders."""
import pathlib
import sys
import unittest
from datetime import datetime, timedelta, timezone

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from v3_equity_session_calendar import (
    IST,EQUITY_HOLIDAYS_2026,EQUITY_HOLIDAYS_2027,known_trading_holiday,ist_clock,regular_equity_day,
    regular_equity_hours,equity_refresh_window,equity_session_closed_detail
)

def dt(y,m,d,h=11,minute=0,tz=IST):
    return datetime(y,m,d,h,minute,tzinfo=tz)

class V3EquityHolidayCalendar(unittest.TestCase):
    def test_exchange_2026_holiday_list_and_today_holiday(self):
        self.assertEqual(len(EQUITY_HOLIDAYS_2026),16)
        for stamp in EQUITY_HOLIDAYS_2026:
            with self.subTest(day=stamp):
                date=datetime.fromisoformat(stamp).date()
                day=dt(date.year,date.month,date.day)
                self.assertFalse(regular_equity_day(day))
                self.assertFalse(regular_equity_hours(day))
                self.assertFalse(equity_refresh_window(day))
        self.assertFalse(regular_equity_hours(dt(2026,11,24,12,0)))
        self.assertFalse(equity_refresh_window(dt(2026,11,24,9,30)))

    def test_normal_weekday_and_ist_boundary_times(self):
        # Wed Nov 25 is a regular trading day following holiday Tue Nov 24.
        day=lambda hour,minute:dt(2026,11,25,hour,minute)
        self.assertTrue(regular_equity_day(day(12,0)))
        self.assertFalse(regular_equity_hours(day(9,14)))
        self.assertTrue(regular_equity_hours(day(9,15)))
        self.assertTrue(regular_equity_hours(day(15,29)))
        self.assertFalse(regular_equity_hours(day(15,30)))
        self.assertFalse(equity_refresh_window(day(9,9)))
        self.assertTrue(equity_refresh_window(day(9,10)))
        self.assertTrue(equity_refresh_window(day(15,44)))
        self.assertFalse(equity_refresh_window(day(15,45)))

    def test_weekend_special_not_inferred_as_ordinary_session(self):
        self.assertFalse(regular_equity_hours(dt(2026,11,8,14,20)))
        self.assertFalse(equity_refresh_window(dt(2026,11,8,14,20)))
        self.assertFalse(regular_equity_hours(dt(2026,11,28,12,0)))

    def test_timezone_normalization_and_naive_rejection(self):
        utc=timezone.utc
        self.assertFalse(regular_equity_hours(dt(2026,11,24,6,0,utc)))
        self.assertTrue(regular_equity_hours(dt(2026,11,25,6,0,utc)))
        self.assertEqual(ist_clock(dt(2026,11,25,6,0,utc)).hour,11)
        with self.assertRaises(ValueError):
            regular_equity_hours(datetime(2026,11,25,11,0))

    def test_2027_list_from_nse_circular_faop78112(self):
        want={"2027-01-26":1,"2027-03-10":2,"2027-03-22":0,"2027-03-26":4,"2027-04-14":2,
              "2027-04-15":3,"2027-04-19":0,"2027-05-17":0,"2027-06-16":2,"2027-10-29":4}
        self.assertEqual(set(want),set(EQUITY_HOLIDAYS_2027))
        for stamp,weekday in want.items():
            with self.subTest(day=stamp):
                date=datetime.fromisoformat(stamp).date()
                self.assertEqual(date.weekday(),weekday)   # the weekday printed in the circular
                day=dt(date.year,date.month,date.day)
                self.assertFalse(regular_equity_hours(day))
                self.assertTrue(known_trading_holiday(day))
        for value in (dt(2027,1,1,11,30),dt(2027,1,4,9,15),dt(2027,12,31,14,0)):
            self.assertTrue(regular_equity_hours(value))
            self.assertFalse(known_trading_holiday(value))
        self.assertIn("special Muhurat session not enabled",equity_session_closed_detail(dt(2027,10,29,18,30)))

    def test_unverified_future_year_cannot_claim_live_or_refresh(self):
        # An official 2028 NSE/BSE equity calendar has not been confirmed.
        # Weekday alone cannot authorize LIVE analysis or automatic Dhan polls.
        for value in (dt(2028,1,3,9,15),dt(2028,1,3,12,0)):
            with self.subTest(day=value.date().isoformat()):
                self.assertFalse(regular_equity_day(value))
                self.assertFalse(regular_equity_hours(value))
                self.assertFalse(equity_refresh_window(value))
        self.assertTrue(regular_equity_hours(dt(2026,12,31,11,30)))

    def test_phone_off_caption_explains_closed_session_without_false_live(self):
        cases=(
            (dt(2026,11,24,11,0),"NSE/BSE trading holiday"),
            (dt(2026,11,8,14,20),"special Muhurat session not enabled"),
            (dt(2026,11,28,11,0),"weekend"),
            (dt(2026,11,25,8,0),"outside regular market hours"),
            (dt(2028,1,3,11,0),"official holiday calendar unavailable"),
        )
        for instant,reason in cases:
            with self.subTest(at=instant.isoformat()):
                self.assertIn(reason,equity_session_closed_detail(instant))
                self.assertFalse(regular_equity_hours(instant))
        # Calendar can explain market hours but must not select display mode.
        source=(ROOT/"src"/"main.py").read_text(encoding="utf-8")
        self.assertIn("return regular_equity_hours(now)",source)
        self.assertIn("return equity_refresh_window(now)",source)
        self.assertIn("LIVE when exchange-verified",source)
        self.assertNotIn("LIVE ONLY • WAIT • market closed",source)

    def test_phone_market_and_refresh_production_contract(self):
        source=(ROOT/"src"/"main.py").read_text(encoding="utf-8")
        section=source.split("    def regular_hours(now=None):",1)[1].split(
            "    def session_caption():",1)[0]
        self.assertIn("return regular_equity_hours(now)",section)
        self.assertIn("return equity_refresh_window(now)",section)
        self.assertIn("    from v3_equity_session_calendar import regular_equity_hours, equity_refresh_window, equity_session_closed_detail",source)

if __name__=="__main__":
    unittest.main()

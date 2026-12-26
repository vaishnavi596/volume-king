"""NSE/BSE equity regular-session holiday gate for BOT KING V3 (offline).

2026 schedule transcribed from NSE Capital Market circular NSE/CMTR/71775
(12 Dec 2025) including 15-Jan-2026 subsequently published holiday.
This static calendar is NOT an exchange-live status service. Unscheduled
closures and special Muhurat timings must be separately authenticated.
B661: 2027 schedule transcribed from NSE circular NSE/FAOP/78112 (No. 179/2026,
22 Dec 2026): 10 weekday holidays; 29-Oct-2027 (Diwali Laxmi Pujan) has only a
Muhurat session whose hours NSE has not announced yet, so it stays closed here.
No network, broker calls or orders.
"""
from datetime import datetime, timedelta, timezone

IST=timezone(timedelta(hours=5,minutes=30))
EQUITY_HOLIDAYS_2026=frozenset((
    "2026-01-15", "2026-01-26", "2026-03-03",
    "2026-03-26", "2026-03-31", "2026-04-03",
    "2026-04-14", "2026-05-01", "2026-05-28",
    "2026-06-26", "2026-09-14", "2026-10-02",
    "2026-10-20", "2026-11-10", "2026-11-24",
    "2026-12-25",
))
EQUITY_HOLIDAYS_2027=frozenset((
    "2027-01-26", "2027-03-10", "2027-03-22",
    "2027-03-26", "2027-04-14", "2027-04-15",
    "2027-04-19", "2027-05-17", "2027-06-16",
    "2027-10-29",
))
EQUITY_HOLIDAYS={2026:EQUITY_HOLIDAYS_2026,2027:EQUITY_HOLIDAYS_2027}
MUHURAT_DAYS=frozenset(("2026-11-08","2027-10-29"))
# 08-Nov-2026 Muhurat is a separate special weekend session; regular
# hours do not infer its session window or classify it as ordinary LIVE.

def ist_clock(now=None):
    if now is None:
        return datetime.now(IST)
    if not isinstance(now,datetime):
        raise TypeError("datetime required for exchange session check")
    if now.tzinfo is None or now.utcoffset() is None:
        # Avoid silently treating a device-local wall-clock as IST.
        raise ValueError("Exchange session datetime must be timezone aware")
    return now.astimezone(IST)

def regular_equity_day(now=None):
    clock=ist_clock(now)
    if clock.weekday()>=5:
        return False
    # A year without a list cannot claim regular LIVE eligibility from weekday-only dates
    # until a separately verified, versioned NSE/BSE calendar is installed.
    # Fail closed: cached HIST analysis remains available, automatic polling
    # and LIVE eligibility are disabled for an unverified future year.
    if clock.year>=2026 and clock.year not in EQUITY_HOLIDAYS:
        return False
    if clock.date().isoformat() in EQUITY_HOLIDAYS.get(clock.year,()):
        return False
    return True

def known_trading_holiday(now=None):
    """True only for a weekday that a verified list names as closed. Unlike regular_equity_day
    an unlisted year is NOT called a holiday (the server's own clock checks use this)."""
    clock=ist_clock(now)
    return clock.date().isoformat() in EQUITY_HOLIDAYS.get(clock.year,())

def nse_day_off(now=None):
    """B702: ONE answer for the server's updater, the free-ARM ask and the paper bot: True on Saturday, Sunday and a listed NSE holiday.
    An unlisted year counts weekends only, so a missing list never makes a trading day look like a day off."""
    clock=ist_clock(now)
    return clock.weekday()>=5 or known_trading_holiday(clock)

def fno_tail(now=None):
    """B702: 15:30-15:45 IST of a trading day: shares are closed, F&O still trades (since 7 Dec 2026; an index option on its expiry day ends 15:30). For words only."""
    clock=ist_clock(now)
    return not nse_day_off(clock) and (15,30)<=(clock.hour,clock.minute)<(15,45)

def equity_session_closed_detail(now=None):
    """User-facing OFF reason, never a claim that live quotes are verified.

    Muhurat is a special session requiring separate source/timeframe proof;
    its date alone cannot activate an ordinary NSE/BSE equity LIVE vote.
    """
    clock=ist_clock(now)
    if clock.year>=2026 and clock.year not in EQUITY_HOLIDAYS:
        return " • official holiday calendar unavailable"
    if clock.date().isoformat() in MUHURAT_DAYS:
        return " • special Muhurat session not enabled"
    if clock.date().isoformat() in EQUITY_HOLIDAYS.get(clock.year,()):
        return " • NSE/BSE trading holiday"
    if clock.weekday()>=5:
        return " • weekend"
    if fno_tail(clock):
        return " • शेयर बंद, F&O 15:45 तक"
    return " • outside regular market hours"

def regular_equity_hours(now=None):
    clock=ist_clock(now)
    return regular_equity_day(clock) and (9,15)<=(clock.hour,clock.minute)<(15,30)

def equity_refresh_window(now=None):
    clock=ist_clock(now)
    return regular_equity_day(clock) and (9,10)<=(clock.hour,clock.minute)<(15,45)

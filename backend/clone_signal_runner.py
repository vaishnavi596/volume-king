#!/usr/bin/env python3
"""BOT KING Clone: server-side READ-ONLY signal runner (paper/analysis only).

Runs on Oracle next to the Clone gateway and keeps working when no phone is
connected. Every minute (regular NSE hours) it asks the LOCAL gateway for the
three index quotes and 1m/5m candles, qualifies the candles with the same
rules as the phone (v3_live_candle_bridge) and runs the same scanner filters.
Result is written atomically to a private JSON file. No orders, no broker
write endpoint, no credentials printed. Standard library only (Python 3.9).
"""
import csv
import hashlib
import io
import collections
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scanner_engine import analyze, DEFAULT_FILTERS, server_filters, rank_candidates  # noqa: E402
from v3_live_candle_bridge import completed_live_history  # noqa: E402
from v3_equity_session_calendar import regular_equity_hours  # noqa: E402
try:
    from v3_equity_session_calendar import equity_refresh_window, regular_equity_day  # B553
except ImportError:
    equity_refresh_window = regular_equity_day = None
try:
    from v3_fut_buildup import futures_buildup
    from v3_heavyweights import heavy_lean, constituents
except ImportError:   # older installs: features stay off
    futures_buildup = heavy_lean = constituents = None
from v3_m_forward import m_lean, m_leans, m_context, resolve_prediction, min_move, wilson_low, strength_band, window_of  # noqa: E402
try:
    import box_table  # B261: server box table (needs the extra phone helper modules shipped with it)
except ImportError:
    box_table = None
try:
    import v3_news_cue  # noqa: E402
except ImportError:  # older server install: server headline cue stays off
    v3_news_cue = None
try:
    from v3_option_oi_flow import window_oi_change  # noqa: E402
except ImportError:  # older server install without the OI module: OI lean simply stays off
    window_oi_change = None

IST = timezone(timedelta(hours=5, minutes=30))
GATEWAY = os.environ.get("BOTKING_SIGNAL_GATEWAY", "http://127.0.0.1:8002")
SSK_FILE = Path(os.environ.get("BOTKING_SIGNAL_SSK", "/home/opc/botking-clone-v2-private/ssk"))
OUT_FILE = Path(os.environ.get("BOTKING_SIGNAL_OUT", "/home/opc/botking-clone-v2-private/signals-latest.json"))
JOURNAL_FILE = Path(os.environ.get("BOTKING_SIGNAL_JOURNAL", str(OUT_FILE.parent / "signals-journal.jsonl")))
JOURNAL_KEEP = 300
LEDGER_FILE = Path(os.environ.get("BOTKING_SIGNAL_LEDGER", str(OUT_FILE.parent / "m-ledger.json")))
LEDGER_EVERY_S = 300
LEDGER_HORIZON_S = 1200
SYMBOLS = ("NIFTY", "BANKNIFTY", "SENSEX")
FRAMES = (("1m", 1), ("5m", 5))
# B678 (owner 24 Dec: the runner log said "UNQUALIFIED candles/quote did not meet liv..." every minute): the old three-index signal lane.
# It asks for Dhan's own last-trade time with the price; since B440 (07 Dec 17:00) prices come from live ticks, so it could never qualify again.
# No trade, box, tape or report total reads it. OFF: no verdict, no 5m candle call for it, no journal row. 1 = the old lane back.
OLD_SIGNAL_LANE = os.environ.get("BOTKING_OLD_SIGNAL_LANE", "0") == "1"
OI_EXPIRY_CACHE = {}
NEWS_STATE = {"at": 0.0, "cue": {}}
NEWS_EVERY_S = 600
NEWS_ON = os.environ.get("BOTKING_NEWS", "0") == "1"   # B542 (owner 12 Dec): news box N retired, no headline fetch at all; BOTKING_NEWS=1 brings it back
# B260: the roster shares (same list as the phone); their F and N leans are rotated through a few per cycle.
# B604 (owner 17 Dec): 51 -> 36: the top 30 by option turnover/range/trade result + the 6 current NIFTY 50 members that were missing
# (BSE, ETERNAL, JIOFIN, INDIGO, MAXHEALTH, TATACONSUM). 21 names dropped (no chain, thin options, or poor results). 3 indices + 36 = 39.
# B712 (owner 29 Dec 12:15 "टाटा स्टील भी हो सकता है"): TATASTEEL is back, 37 shares; 3 indices + 37 = 40.
STOCK_ROSTER = ('ADANIENT', 'ADANIPORTS', 'APOLLOHOSP', 'AXISBANK', 'BAJAJ-AUTO', 'BAJAJFINSV', 'BAJFINANCE', 'BEL', 'BHARTIARTL', 'BSE', 'DIVISLAB', 'DRREDDY', 'EICHERMOT', 'ETERNAL', 'HCLTECH', 'HDFCBANK', 'HDFCLIFE', 'HINDALCO', 'ICICIBANK', 'INDIGO', 'INDUSINDBK', 'INFY', 'JIOFIN', 'KOTAKBANK', 'LT', 'M&M', 'MARUTI', 'MAXHEALTH', 'RELIANCE', 'SBIN', 'SHRIRAMFIN', 'TATACONSUM', 'TATASTEEL', 'TCS', 'TECHM', 'TITAN', 'TMPV')
_CS = os.environ.get("BOTKING_ACTIVE_STOCKS", "BSE").strip()
CHAIN_STOCKS = () if _CS.upper() == "ALL" else tuple(x.strip() for x in _CS.split(",") if x.strip())   # B649: shares that still get option chains ("ALL" = every roster share)
STOCK_STATE = {"fut": {}, "news": {}, "cursor": 0}
NEWS_NAMES = {   # B295: Google News needs the company name, not the exchange ticker
    "ADANIENT": "Adani Enterprises", "ADANIPORTS": "Adani Ports", "APOLLOHOSP": "Apollo Hospitals", "AXISBANK": "Axis Bank", "BAJAJ-AUTO": "Bajaj Auto", "BAJAJFINSV": "Bajaj Finserv", "BAJFINANCE": "Bajaj Finance",
    "BEL": "Bharat Electronics", "BHARTIARTL": "Bharti Airtel", "DIVISLAB": "Divi's Laboratories", "DRREDDY": "Dr Reddy's Laboratories",
    "EICHERMOT": "Eicher Motors", "HCLTECH": "HCL Technologies", "HDFCBANK": "HDFC Bank",
    "HDFCLIFE": "HDFC Life", "HINDALCO": "Hindalco", "ICICIBANK": "ICICI Bank", "INDUSINDBK": "IndusInd Bank", "INFY": "Infosys", "KOTAKBANK": "Kotak Mahindra Bank", "LT": "Larsen & Toubro", "M&M": "Mahindra & Mahindra", "MARUTI": "Maruti Suzuki",
    "RELIANCE": "Reliance Industries",
    "SBIN": "State Bank of India", "SHRIRAMFIN": "Shriram Finance", "TCS": "Tata Consultancy Services", "TECHM": "Tech Mahindra", "TITAN": "Titan Company",
    "TMPV": "Tata Motors passenger vehicles", "BSE": "BSE Limited", "ETERNAL": "Eternal Zomato", "JIOFIN": "Jio Financial Services", "INDIGO": "IndiGo InterGlobe Aviation",
    "MAXHEALTH": "Max Healthcare", "TATACONSUM": "Tata Consumer Products", "TATASTEEL": "Tata Steel"}
STOCK_FILE = Path(os.environ.get("BOTKING_STOCK_STATE", str(OUT_FILE.parent / "stock-state.json")))


def stock_state_load():
    """B262: keep the share F/N leans across runner restarts (they refill only a few per cycle)."""
    try:
        data = json.loads(STOCK_FILE.read_text(encoding="utf-8"))
        for k in ("fut", "news"):
            if isinstance(data.get(k), dict):
                STOCK_STATE[k] = {n: v for n, v in data[k].items() if isinstance(v, dict) and n in set(STOCK_ROSTER) | set(SYMBOLS)}
        if isinstance(data.get("oi"), dict):
            BOX_STATE["oi"] = {n: v for n, v in data["oi"].items() if isinstance(v, dict) and (n in STOCK_ROSTER or n in SYMBOLS)}
    except (OSError, ValueError, AttributeError):
        pass


def stock_state_save():
    try:
        atomic_write(STOCK_FILE, json.dumps({"fut": STOCK_STATE["fut"], "news": STOCK_STATE["news"], "oi": BOX_STATE.get("oi", {})}, separators=(",", ":")))
    except Exception:
        pass
try:
    import market_flow   # B401
except ImportError:
    market_flow = None
FLOW_FILE = Path(os.environ.get("BOTKING_FLOW_OUT", str(OUT_FILE.parent / "market-flow.jsonl")))
FLOW_REC = market_flow.Recorder(FLOW_FILE) if market_flow else None
ARCHIVE_STATE = {"t": 0.0}
BOX_STATE = {"rows": {}, "cursor": 0, "oi": {}, "oi_cursor": 0, "chains": {}, "bars": {}, "last_out": {}}
CHAINS_FILE = Path(os.environ.get("BOTKING_CHAINS_OUT", str(OUT_FILE.parent / "chains-latest.json")))
LOCKS_920_ON = os.environ.get("BOTKING_920_LOCKS", "0") == "1"   # B543 (owner 12 Dec): the 9:15/9:20/9:25 OI lock, its whole-day OI timeline and the 12/18-filter 9:20 lock are display-only and retired; BOTKING_920_LOCKS=1 brings all three back
try:   # B294: OI lock (display only, never a vote); the runner keeps working without it
    import oi_lock as _oi_lock
    OI_LOCK = _oi_lock.OiLock(os.environ.get("BOTKING_OI_LOCK_OUT", str(OUT_FILE.parent / "oi-lock.json")))
except Exception:
    OI_LOCK = None
try:   # B308: whole-day OI timeline behind the 9:20 lock (study only, never a vote); the runner keeps working without it
    import oi_timeline as _oi_timeline
    OI_TIMELINE = _oi_timeline.OiTimeline(os.environ.get("BOTKING_OI_TIMELINE_DIR", str(OUT_FILE.parent)))
except Exception:
    OI_TIMELINE = None
try:   # B299: 18-filter lock for the 3 indices at 9:20 (display only, never a vote); the runner keeps working without it
    import filter18 as _filter18
    F18 = _filter18.Filter18Lock(os.environ.get("BOTKING_F18_OUT", str(OUT_FILE.parent / "filter18-lock.json")))
except Exception:
    F18 = None
if not LOCKS_920_ON:   # B543: nothing is recorded; the auto bot never read any of them
    OI_LOCK = OI_TIMELINE = F18 = None
try:
    import morning_pick   # B667: the evening list of the 09:31 version
except ImportError:
    morning_pick = None
try:
    import night_five   # B712: the evening list of five names for the main bot
except ImportError:
    night_five = None
try:   # B297: history bank (daily snapshots + full-day 1m candles); the runner keeps working without it
    import history_bank as _history_bank
    HISTORY = _history_bank.HistoryBank(os.environ.get("BOTKING_HISTORY_DIR", str(OUT_FILE.parent)))
except Exception:
    HISTORY = None
CANDLES_FILE = Path(os.environ.get("BOTKING_CANDLES_OUT", str(OUT_FILE.parent / "candles-latest.json.gz")))
CANDLE_KEEP_BARS = 800   # about two sessions of 1m candles per name
QUOTES_FILE = Path(os.environ.get("BOTKING_QUOTES_OUT", str(OUT_FILE.parent / "quotes-latest.json")))
QUOTE_EVERY_S = 3           # B263: server price lane, regular hours
QUOTE_CLOSED_EVERY_S = 300
CYCLE_DELAY_S = 3           # B263: run the signal cycle 3 s after each minute closes (was 8 s)


try:
    from v3_equity_session_calendar import known_trading_holiday   # B661
except ImportError:
    known_trading_holiday = None


def in_session(now):
    ist = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
    if known_trading_holiday is not None and known_trading_holiday(ist):
        return False
    return ist.weekday() < 5 and (9, 14) <= (ist.hour, ist.minute) < (15, 32)


# ---- B553 (owner 13 Dec): no data calls while the market is closed once a name holds the last session's final data ----
QUIET_OFF = os.environ.get("BOTKING_QUIET_OFF", "0") == "1"


def candle_from(now):
    """B700: first day of a 1-minute candle download: 4 days back as always, 5 when a holiday beside a weekend leaves fewer than two trading days
    in those 4 (Mon 28 and Tue 29 Dec 2026: only one, so no 15-minute opinion before 10:30). Dhan's limit is 5 days a call."""
    d = datetime.fromtimestamp(now, IST)
    days = 4
    if regular_equity_day is not None and sum(1 for k in range(1, 5) if regular_equity_day(d - timedelta(days=k))) < 2:
        days = 5
    return (d.date() - timedelta(days=days)).isoformat()


def last_close_end(now):
    """Epoch of the most recent trading-day 15:45 IST that is <= now (None when no trading day in the last 10 days)."""
    if regular_equity_day is None:
        return None
    d = datetime.fromtimestamp(now, IST)
    for back in range(0, 11):
        day = (d - timedelta(days=back)).replace(hour=15, minute=45, second=0, microsecond=0)
        if day.timestamp() <= now and regular_equity_day(day):
            return day.timestamp()
    return None


def data_quiet(now):
    """True outside the 09:10-15:45 refresh window of a trading day (weekends, holidays, nights)."""
    if QUIET_OFF or equity_refresh_window is None:
        return False
    try:
        return not equity_refresh_window(datetime.fromtimestamp(now, IST))
    except Exception:
        return False


def closed_sleep(now, default_s):
    """B554 (owner 13 Dec audit): a closed-market wait never runs past the next 09:15 open (a 300 s wait at 09:14 used to delay the first sweep to ~09:20)."""
    try:
        d = datetime.fromtimestamp(now, IST)
        o = d.replace(hour=9, minute=15, second=2, microsecond=0)
        if d.weekday() < 5 and now < o.timestamp() and (regular_equity_day is None or regular_equity_day(o)):
            return max(1.0, min(float(default_s), o.timestamp() - now))
    except Exception:
        pass
    return default_s


def quiet_skip(t, now):
    """True when the market is closed AND this data was fetched after the last close (it cannot change until the next open)."""
    if not data_quiet(now) or type(t) not in (int, float):
        return False
    end = last_close_end(now)
    return end is not None and t >= end


QUOTE_PREV = {}
QUOTE_LAST_ROWS = {}   # B586 S2: last good row per name - a name the gateway could not price this turn keeps its last row (its old "t" shows the age)
QUOTE_KEEP_S = 600


def quote_table(resp, now, market_open):
    """One compact table of every price the gateway returned. `t` = when that price last CHANGED (for `since`)."""
    rows = {}
    for sym, q in ((resp or {}).get("quotes") or {}).items():
        if isinstance(q, dict) and type(q.get("ltp")) in (int, float):
            row = {"ltp": q["ltp"]}
            if type(q.get("change_pct")) in (int, float):
                row["chg"] = q["change_pct"]
            if type(q.get("exchange_trade_timestamp")) in (int, float):
                row["ts"] = int(q["exchange_trade_timestamp"])
            before = QUOTE_PREV.get(sym)
            row["t"] = before[1] if before and before[0] == row["ltp"] else int(now)
            QUOTE_PREV[sym] = (row["ltp"], row["t"])
            rows[sym] = row
    for sym, row in rows.items():
        QUOTE_LAST_ROWS[sym] = (row, now)
    if rows:   # B586 S2: a name the gateway listed unavailable this turn (partial live-tick answer) keeps its last row, at most 10 min old
        for sym in list((resp or {}).get("unavailable") or []):
            last = QUOTE_LAST_ROWS.get(sym)
            if sym not in rows and last and now - last[1] <= QUOTE_KEEP_S:
                rows[sym] = dict(last[0], c=int(last[1]))   # B587 33c: "c" = when this carried row was last really priced; readers treat it as that old
    return {"v": 1, "at": int(now), "market_open": bool(market_open), "count": len(rows), "rows": rows,
            "unavailable": list((resp or {}).get("unavailable") or [])[:20]}


def quote_once(key, now):
    symbols = list(SYMBOLS) + list(STOCK_ROSTER)
    resp = post("/clone-v2/market/quotes", {"symbols": symbols}, key, timeout=10)
    table = quote_table(resp, now, in_session(now))
    if table["count"]:
        atomic_write(QUOTES_FILE, json.dumps(table, separators=(",", ":")) + "\n")
    return table["count"]


# B586 S6 (owner 15 Dec): the lanes no longer all wake at 09:15:00 - quotes first, then VIX, chains and candles a little later,
# so the first minute's burst on Dhan (and the 429 cooldowns it started) is spread out. Seconds after 09:15:00 IST, weekdays only.
STAGE_S = {"quote": 0, "vix": int(os.environ.get("BOTKING_STAGE_VIX_S", "20")), "chain": int(os.environ.get("BOTKING_STAGE_CHAIN_S", "30")),
           "candles": int(os.environ.get("BOTKING_STAGE_CANDLES_S", "45"))}


def stage_wait(now, lane):
    """B586 S6: seconds this lane still waits after the 09:15 open (0 = go now)."""
    off = STAGE_S.get(lane, 0)
    if off <= 0:
        return 0
    ist = datetime.fromtimestamp(now, IST)
    if ist.weekday() >= 5:
        return 0
    s = ist.hour * 3600 + ist.minute * 60 + ist.second - (9 * 3600 + 15 * 60)
    return off - s if 0 <= s < off else 0


def quote_loop(key):
    """B263: separate lane so prices stay a few seconds old while the signal cycle runs once a minute."""
    while True:
        now = time.time()
        live = in_session(now)
        try:
            quote_once(key, now)
        except Exception:
            pass   # the lane never stops; the phone falls back to its own quotes
        time.sleep(QUOTE_EVERY_S if live else closed_sleep(time.time(), QUOTE_CLOSED_EVERY_S))


try:
    import filter_lab
except ImportError:   # pragma: no cover
    filter_lab = None
LAB = filter_lab.Lab(str(Path(os.environ.get("BOTKING_LAB_OUT", str(OUT_FILE.parent / "filter-lab.json"))))) if filter_lab else None
try:
    import server_doctor
except ImportError:   # pragma: no cover
    server_doctor = None


def doctor_loop():
    """B318: server doctor every minute: checks, repairs through the updater's whitelist, keeps a visible log (doctor-log.json)."""
    doc = server_doctor.Doctor(str(OUT_FILE.parent)) if server_doctor else None
    while doc:
        try:
            doc.step(in_session(time.time()), rate_limited())
        except Exception:
            pass
        time.sleep(60)


VIX_FILE = Path(os.environ.get("BOTKING_VIX_OUT", str(OUT_FILE.parent / "vix-latest.json")))
VIX_EVERY_S = 60
VIX_ID_FILE = Path(os.environ.get("BOTKING_VIX_ID_OUT", str(OUT_FILE.parent / "vix-id.json")))


def vix_loop(key):
    """B318: India VIX (Dhan IDX_I) every minute in the session: a risk control for the paper auto-bot, never a vote.
    A wrong id or no data just leaves the file stale/absent and the bot runs without the VIX rule."""
    while True:
        now = time.time()
        _w = stage_wait(now, "vix")   # B586 S6
        if _w:
            time.sleep(min(_w, 30))
            continue
        try:
            if in_session(now):
                resp = post("/clone-v2/market/quotes", {"symbols": ["INDIAVIX"]}, key, timeout=10)
                q = ((resp or {}).get("quotes") or {}).get("INDIAVIX")
                if isinstance(q, dict) and type(q.get("ltp")) in (int, float) and q["ltp"] > 0:
                    atomic_write(VIX_FILE, json.dumps({"at": int(now), "ltp": q["ltp"],
                                                       "chg": q.get("change_pct") if type(q.get("change_pct")) in (int, float) else None}) + "\n")
        except Exception:
            pass
        time.sleep(VIX_EVERY_S)


def _read_vix():
    """B332: the latest India VIX reading ({"ltp","chg","at"}) for the 18-filter lock, or None."""
    try:
        d = json.loads(VIX_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and time.time() - float(d.get("at") or 0) < 900 else None
    except Exception:
        return None


SCANNER_FILE = Path(os.environ.get("BOTKING_SCANNER_OUT", str(OUT_FILE.parent / "scanner-latest.json")))
SCANNER_BARS = 300
DAILY_FILE = Path(os.environ.get("BOTKING_DAILY_OUT", str(OUT_FILE.parent / "daily-latest.json")))
DAILY_KEEP = 45
BOX_FILE = Path(os.environ.get("BOTKING_BOXES_OUT", str(OUT_FILE.parent / "boxes-latest.json")))
BOX_OPEN_PER_CYCLE = 10
BOX_CLOSED_PER_CYCLE = 18
OI_CALL_GAP_S = float(os.environ.get("BOTKING_OI_GAP_S", "4"))   # B617 (owner 18 Dec): 3.5 -> 4 s, still 429s after the close
# B603 (owner 17 Dec): was 3.3 - 54 chain 429s x 12 s cooldown cost ~11 min of chain time
OI_TIER2_MAX = 11   # B603 tier 2: 3 indices + up to 8 shares (open trades counted inside)
OI_TIER2_DUE_S = float(os.environ.get("BOTKING_TIER2_DUE_S", "40"))
OI_STALL_S = 90   # B603 item 11/16: no chain saved for this long in market hours = a stall (chain-stalls.jsonl)
OI_FOCUS_RUN = 3   # B564: 3 of every 4 chain calls go to due priority names (was every other call)
OI_POOL_DUE_S = 45   # B564: a shortlisted name's chain is due after 45 s (was 60 s)
OI_BACKOFF_S = 14           # B437: was 31 (gateway cooled 30 s). The gateway cooldown is 12 s since B421 - a 31 s sleep after every 429 stalled the whole candle sweep and the tables went stale (1483 'stale' decisions on 07 Dec)
OI_STEADY_COUNT = 40
OI_STEADY_GAP_S = 12        # once most shares have an O lean, refresh slowly and leave Dhan quota to the phones
STOCK_FUT_PER_CYCLE = 6
STOCK_NEWS_PER_CYCLE = 5


def post(path, body, key, timeout=25):
    req = urllib.request.Request(
        GATEWAY + path, data=json.dumps(body).encode(), method="POST",
        headers={"X-BotKing-Key": key, "Content-Type": "application/json", "X-BotKing-Lane": "server"})   # B378: marks the runner's own refresh so the gateway never answers it from the table it is refreshing
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as resp:
            return json.loads(resp.read(5_000_000))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:   # B411: the doctor must know the data is old because Dhan refuses, not because the runner is stuck (a restart only adds a burst)
            RATE_429.append(time.time())
        raise


RATE_429 = collections.deque(maxlen=400)


def rate_limited(now=None, window=300, need=8):
    now = now or time.time()
    return sum(1 for t in list(RATE_429) if now - t <= window) >= need


def with_integrity(response):
    """Same transport-digest check the phone client performs."""
    digest = response.get("normalized_bars_sha256")
    bars = response.get("bars")
    if digest is None or not isinstance(bars, list):
        response["normalized_transport_integrity"] = "NOT_PROVIDED"
        return response
    expected = hashlib.sha256(json.dumps(
        bars, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    response["normalized_transport_integrity"] = "SHA256_MATCH" if digest == expected else "MISMATCH"
    return response


def evaluate(symbol, frame, response, quote_item, now):
    """Pure function: one symbol/timeframe -> signal row (no I/O)."""
    row = {"state": "UNQUALIFIED", "bias": None, "bullish": None, "bearish": None,
           "directional": 0, "reason": ""}
    if not isinstance(response, dict) or not isinstance(quote_item, dict):
        row["reason"] = "missing candles or quote"
        return row
    stamp = quote_item.get("exchange_trade_timestamp")
    quote = {"source": "Dhan", "cached": False, "symbol": symbol,
             "timestamp_origin": quote_item.get("timestamp_origin"),
             "quote_timestamp": stamp}
    if isinstance(stamp, (int, float)):
        row["quote_age_s"] = round(now - stamp, 1)
    bars = response.get("bars")
    qualified = completed_live_history(response, bars, quote, symbol=symbol,
                                       timeframe=frame, now=now)
    if qualified is None:
        row["reason"] = "candles/quote did not meet live-qualification rules"
        return row
    result = analyze(qualified, selected=server_filters(), timeframe=frame)
    votes = [v for v in result.get("votes", []) if v.get("vote") in (-1, 1)]
    bulls = sum(v["vote"] == 1 for v in votes)
    bears = sum(v["vote"] == -1 for v in votes)
    total = bulls + bears
    row.update(state="LIVE_VERIFIED", directional=total,
               last_candle_ist=datetime.fromtimestamp(qualified[-1][0], IST).strftime("%H:%M"),
               reason=result.get("reason", ""))
    if total >= 3:
        pct = round(100 * bulls / total)
        row.update(bullish=pct, bearish=100 - pct,
                   bias="BULLISH" if bulls > bears else "BEARISH" if bears > bulls else "NEUTRAL")
    else:
        row["reason"] = "fewer than 3 directional votes"
    return row


SIGNAL_MAX_BYTES = 60000   # gateway cuts signals-latest.json at 65536 bytes (invalid JSON -> every server lean lost)


def cap_signal_size(out, limit=SIGNAL_MAX_BYTES):
    """JSON text of `out` guaranteed under `limit` bytes: heaviest informational parts are dropped first."""
    text = json.dumps(out)
    for key in ("replay", "autoupdate", "m_ledger", "m_horizons"):
        if len(text.encode("utf-8")) <= limit:
            break
        out = {k: v for k, v in out.items() if k != key}
        out["trimmed"] = sorted(set(out.get("trimmed", [])) | {key})
        text = json.dumps(out)
    return text


def atomic_write(path, text):
    fd, tmp = tempfile.mkstemp(prefix=".signals-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def index_prev_tail(key, symbol, today_iso):
    """B590: the index future's previous-session last 30 bars, fetched once a day (a failed fetch is retried after 5 min). Never raises."""
    c = PREV_TAIL.get(symbol)
    if c and c.get("day") == today_iso and (c.get("bars") or time.time() - c.get("t", 0) < 300):
        return c.get("bars")
    bars = []
    try:
        d = datetime.fromisoformat(today_iso).date()
        resp = post("/clone-v2/market/futures/candles", {"underlying": symbol, "interval": 1,
                                                        "from_date": (d - timedelta(days=5)).isoformat(),
                                                        "to_date": (d - timedelta(days=1)).isoformat()}, key)
        bars = [list(b[:6]) for b in (resp.get("bars") or [])[-F_NEED:]]
    except Exception:
        bars = []
    PREV_TAIL[symbol] = {"day": today_iso, "bars": bars, "t": time.time()}
    return bars


def fut_snapshot(key, symbol, today_iso, futures, idx_bars):
    """Index-future price lean + premium (basis) trend from today's 1m futures candles. Read-only; None on any problem."""
    row = futures.get(symbol)
    if not row or not idx_bars:
        return None
    resp = post("/clone-v2/market/futures/candles", {"underlying": symbol, "interval": 1,
                                                    "from_date": today_iso, "to_date": today_iso}, key)
    bars = resp.get("bars")
    lean_bars, pv = with_prev(bars, index_prev_tail(key, symbol, today_iso) if F_PREV and len(bars or ()) < F_NEED else None)   # B590
    lean = m_lean(lean_bars, 30)
    if not lean:
        return None
    _ois = resp.get("oi")
    FUT_TAIL[symbol] = {"day": today_iso, "expiry": row[3], "bars": [list(b[:6]) for b in bars[-FUT_TAIL_KEEP:]],   # B662: the live futures price extends
                        "oi": list(_ois[-FUT_TAIL_KEEP:]) if isinstance(_ois, list) and len(_ois) == len(bars) else None,   # this tail every few seconds
                        "prev": index_prev_tail(key, symbol, today_iso) if F_PREV and len(bars) < F_NEED else None}
    out = {"expiry": row[3], "bullish": lean["bullish"], "bearish": lean["bearish"], "lean": lean["lean"],
           "strength": lean["strength"]}
    if pv:
        out["pv"] = pv   # B590
    bu = futures_buildup(bars, resp.get("oi")) if futures_buildup else None
    if bu:   # B253: price + open-interest build-up; agrees -> small boost, disagrees -> halve the tilt
        out["buildup"] = bu["state"]; out["oi_change_pct"] = bu["oi_change_pct"]
        sign = 1 if bu["direction"] == "BULLISH" else -1
        tilt = out["bullish"] - 50
        if tilt != 0 and (tilt > 0) == (sign == 1):
            out["bullish"] = max(0, min(100, round(50 + tilt * (1 + 0.25 * bu["weight"]))))
        elif tilt != 0:
            out["bullish"] = round(50 + tilt / 2)
        out["bearish"] = 100 - out["bullish"]
    return basis_step(out, bars, idx_bars, lean["bullish"])


def basis_step(out, bars, idx_bars, lean_bullish):
    """The index F's last step (B252), in its own function since B662 so that the live F of an index uses the same maths: when the futures
    premium over the spot moved against the lean in the last 30 common minutes, the tilt is halved."""
    spot_by_t = {int(b[0]): float(b[4]) for b in idx_bars or ()}
    basis = [(int(b[0]), float(b[4]) - spot_by_t[int(b[0])]) for b in bars if int(b[0]) in spot_by_t]
    if len(basis) >= 31:
        change = basis[-1][1] - basis[-31][1]
        out["basis"] = round(basis[-1][1], 2)
        out["basis_change_30m"] = round(change, 2)
        if (change > 0) != (lean_bullish > 50) and change != 0:
            out["bullish"] = round((out["bullish"] + 50) / 2)       # premium trend disagrees: halve the tilt
            out["bearish"] = 100 - out["bullish"]
            out["basis_agrees"] = False
        else:
            out["basis_agrees"] = True
    return out


def oi_snapshot(key, symbol, today_iso, expiry_cache, gap_s=0, chain_sink=None):
    """Nearest-expiry option-chain OI-change lean for one index (read-only). None on any problem."""
    if window_oi_change is None:
        return None
    exp = expiry_cache.get(symbol)
    reused = False
    if not exp or exp[0] != today_iso:
        # B556 (owner 14 Dec 09:22 report, O 15 h old): the nearest listed expiry only changes when it has passed, so the cached one (or the
        # one saved with the last chain, which survives a restart) is reused while it is still >= today. Before, every name needed a fresh
        # expiry call each morning - two option calls per name in the slow 1-per-3 s lane, so the first lap after the open took ~2x as long.
        _old = exp[1] if exp else ((BOX_STATE.get("chains") or {}).get(symbol) or {}).get("expiry")
        if isinstance(_old, str) and _old >= today_iso:
            exp = (today_iso, _old)
            expiry_cache[symbol] = exp
            reused = True
    if not exp or exp[0] != today_iso:
        _bad = expiry_cache.get(symbol + "!")   # B490: a failed expiry lookup (token, 429, 5xx) is not retried every cycle - wait 5 minutes (it was 79 calls per 10 minutes)
        if _bad and time.time() - _bad < 300:
            return None
        try:
            dates = post("/clone-v2/market/options/expiries", {"symbol": symbol}, key).get("expiries") or []
        except Exception as exc:
            if not (isinstance(exc, urllib.error.HTTPError) and exc.code == 429):   # B556: a pacing refusal is retried after the loop's own back-off, not 5 min later
                expiry_cache[symbol + "!"] = time.time()
            raise
        nxt = next((d for d in dates if isinstance(d, str) and d >= today_iso), None)
        if not nxt:
            expiry_cache[symbol + "!"] = time.time()
            return None
        expiry_cache.pop(symbol + "!", None)
        exp = (today_iso, nxt)
        expiry_cache[symbol] = exp
        if gap_s:
            time.sleep(gap_s)
    try:
        metrics = post("/clone-v2/market/options/chain", {"symbol": symbol, "expiry": exp[1]}, key)
    except Exception as exc:
        if reused and not (isinstance(exc, urllib.error.HTTPError) and exc.code == 429):
            expiry_cache.pop(symbol, None)   # B556: a reused expiry the chain refuses is looked up fresh next turn
        raise
    share, reason = window_oi_change(metrics)
    if chain_sink is not None:   # B268: the whole chain summary is kept on the server (phones read it, not Dhan)
        chain_sink["metrics"] = {k: metrics.get(k) for k in ("ce_oi", "pe_oi", "pcr", "max_pain", "strike_count", "atm_window", "atm_window_status", "source", "freshness", "signal_eligible") if k in metrics}   # B317: the phone rejects a chain without source/freshness/signal_eligible
        if type(metrics.get("fetched_at")) in (int, float):
            chain_sink["at"] = metrics["fetched_at"]   # B662: when Dhan answered (a copy from the gateway's memory is not "now")
    row = {"expiry": exp[1], "pcr": metrics.get("pcr"), "max_pain": metrics.get("max_pain"), "reason": reason}
    if share:
        row.update(bullish=share[0], bearish=share[1])
    return row


def news_refresh(now, opener=None):
    """Every 10 min: Google News RSS headline cue for the 3 indices. Read-only, display + ledger only."""
    if not NEWS_ON:
        NEWS_STATE["cue"] = {}
        return {}
    if v3_news_cue is None or now - NEWS_STATE["at"] < NEWS_EVERY_S:
        return NEWS_STATE["cue"]
    NEWS_STATE["at"] = now
    cue = {}
    opener = opener or urllib.request.build_opener()
    for sym, query in v3_news_cue.NEWS_QUERIES.items():
        try:
            url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
                {"q": query + " when:1d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 BOT KING personal headline reader"})
            with opener.open(req, timeout=8) as resp:
                raw = resp.read(262_145)
            if len(raw) > 262_144:
                continue
            items = v3_news_cue.parse_news_rss(raw, "Google News RSS", now)
            row = v3_news_cue.headline_signal(items)
            row["t"] = int(now)
            cue[sym] = row
        except Exception:
            continue  # one feed failing never stops the runner
    if cue:
        NEWS_STATE["cue"] = cue
    return NEWS_STATE["cue"]


def oi_morning_step(ledger, out, now, field="oi_lean", book_key="oi_morning", stat_key="oi_stats"):
    """Pure: record the first decisive OI lean after 09:20 IST per index, score it vs the close (>=15:20 IST).

    Scored only when the lean was decisive (|bullish-50| >= 10); balanced readings are not scored.
    """
    ist = datetime.fromtimestamp(now, IST)
    day, hm = ist.date().isoformat(), ist.hour * 60 + ist.minute
    book = ledger.setdefault(book_key, {})
    stats = ledger.setdefault(stat_key, {})
    for old in [d for d in book if d != day]:
        if old < day:
            book.pop(old, None)
    today = book.setdefault(day, {})
    for symbol in sorted(set(out.get(field) or {}) | set(today)):
        row = (out.get(field) or {}).get(symbol) or {}
        spot = (out.get("spot") or {}).get(symbol)
        if (symbol not in today and 560 <= hm < 700 and type(spot) in (int, float)
                and type(row.get("bullish")) in (int, float)):
            today[symbol] = {"bullish": row["bullish"], "spot": float(spot), "at": int(now)}
        rec = today.get(symbol)
        if rec and not rec.get("scored") and hm >= 920 and type(spot) in (int, float):
            rec["scored"] = True
            if abs(rec["bullish"] - 50) >= 10 and spot != rec["spot"]:
                st = stats.setdefault(symbol, {"n": 0, "hits": 0})
                st["n"] += 1
                st["hits"] += int((spot > rec["spot"]) == (rec["bullish"] > 50))
                st["un"] = st.get("un", 0) + 1                      # B295: samples whose market direction is known
                st["up"] = st.get("up", 0) + int(spot > rec["spot"])  # ... and how many of them the market rose
    return ledger


def closed_lean(old, new):
    """B728 (owner's copy of 31 Dec 08:24: BANKNIFTY "O —"): a reading of the closed hours without a direction no longer wipes the last good one from the
    screen. The good one stays with its own time; the plain reading rides along under "flat" and open_lean() puts it back, so nothing of this
    reaches a vote of the open market."""
    if type(new.get("bullish")) in (int, float) or not isinstance(old, dict) or type(old.get("bullish")) not in (int, float):
        return new
    return dict({k: v for k, v in old.items() if k != "flat"}, flat=new)


def open_lean(v):
    return v["flat"] if isinstance(v, dict) and isinstance(v.get("flat"), dict) else v


def cycle(key, now, minute_index, previous):
    out = {"generated_utc": datetime.fromtimestamp(now, timezone.utc).isoformat(),
           "market_open": bool(regular_equity_hours(datetime.fromtimestamp(now, timezone.utc))),
           "live_orders_enabled": False, "mode": "READ_ONLY_ANALYSIS", "box_base": "1m", "symbols": {}}
    if not out["market_open"]:
        # B256: while closed, keep ONE light read-only refresh of the three index option-chain OI leans
        # (every 30 min, a handful of requests) so the O box shows measured HIST data instead of staying empty.
        out["note"] = "market closed; option OI lean refreshed every 30 min only"
        carried = (previous or {}).get("oi_lean") or {}
        if carried:
            out["oi_lean"] = carried
        if minute_index % 30 == 0 or not carried:
            today = datetime.fromtimestamp(now, IST).date().isoformat()
            for s_ in SYMBOLS:
                try:
                    snap = oi_snapshot(key, s_, today, OI_EXPIRY_CACHE)
                except Exception:
                    snap = None
                if snap:
                    out.setdefault("oi_lean", {})[s_] = closed_lean(carried.get(s_), dict(snap, t=int(now), closed=True))
        return out
    if (previous or {}).get("oi_lean"):   # B728: what the closed hours kept for the eye goes back to the plain reading before the open market uses it
        previous = dict(previous, oi_lean={k: open_lean(v) for k, v in previous["oi_lean"].items()})
    try:
        quotes = post("/clone-v2/market/quotes", {"symbols": list(SYMBOLS)}, key).get("quotes", {})
    except Exception as exc:   # B556: the quote lane's own table stands in; before, one refused call skipped the whole minute
        quotes = {s: {"ltp": float((QUOTE_PREV.get(s) or (None,))[0])} for s in SYMBOLS
                  if type((QUOTE_PREV.get(s) or (None,))[0]) in (int, float)}
        out["quote_err"] = ("%s" % (getattr(exc, "code", None) or type(exc).__name__))[:12]
    today = datetime.fromtimestamp(now, IST).date().isoformat()
    m_bars = {}
    out["spot"] = {s: (quotes.get(s) or {}).get("ltp") for s in SYMBOLS
                   if type((quotes.get(s) or {}).get("ltp")) in (int, float)}
    try:
        carried = (previous or {}).get("oi_lean") or {}
        if minute_index % 5 == 0 or not carried:
            for s in SYMBOLS:
                try:
                    snap = oi_snapshot(key, s, today, OI_EXPIRY_CACHE)
                except Exception:
                    snap = None
                if snap:
                    out.setdefault("oi_lean", {})[s] = dict(snap, t=int(now))
        elif carried:
            out["oi_lean"] = carried
    except Exception:
        pass  # OI lean is best-effort
    idx_bars = {}
    for symbol in SYMBOLS:
        out["symbols"][symbol] = {}
        for frame, interval in FRAMES:
            if interval != 1 and not OLD_SIGNAL_LANE:   # B678: the 5m candles were read for the old lane only
                continue
            if interval == 5 and minute_index % 5 != 0 and previous:
                kept = (previous.get("symbols", {}).get(symbol, {}) or {}).get(frame)
                if kept:
                    out["symbols"][symbol][frame] = kept
                    continue
            try:
                response = with_integrity(post("/clone-v2/market/candles", {
                    "symbol": symbol, "interval": interval,
                    "from_date": today, "to_date": today}, key))
                if interval == 1:
                    idx_bars[symbol] = response.get("bars")
                    if response.get("bars"):   # B678: for the log line - the newest index candle the cycle really got
                        out.setdefault("idx_bar_t", {})[symbol] = int(response["bars"][-1][0])
                    lean = m_lean(response.get("bars"))
                    ltp = (quotes.get(symbol) or {}).get("ltp")
                    if lean and type(ltp) in (int, float):
                        out.setdefault("m_lean", {})[symbol] = dict(lean, ltp=float(ltp), mv=min_move(response.get("bars"), ltp, 20))
                        m_bars[symbol] = response.get("bars")
                    if type(ltp) in (int, float):
                        for hz, hl in m_leans(response.get("bars")).items():
                            if hz != "20" and hl:
                                out.setdefault("m_horizons", {}).setdefault(symbol, {})[hz] = dict(hl, ltp=float(ltp), mv=min_move(response.get("bars"), ltp, int(hz)))
                if OLD_SIGNAL_LANE:
                    out["symbols"][symbol][frame] = evaluate(symbol, frame, response, quotes.get(symbol), now)
            except urllib.error.HTTPError as exc:
                out.setdefault("idx_err", {})[symbol] = "HTTP %s" % exc.code
                if OLD_SIGNAL_LANE:
                    out["symbols"][symbol][frame] = {"state": "ERROR", "reason": "HTTP %s" % exc.code}
            except Exception as exc:  # keep the loop alive; never print payloads
                out.setdefault("idx_err", {})[symbol] = type(exc).__name__
                if OLD_SIGNAL_LANE:
                    out["symbols"][symbol][frame] = {"state": "ERROR", "reason": type(exc).__name__}
    try:
        carried_f = {k: v for k, v in ((previous or {}).get("fut_lean") or {}).items() if k in SYMBOLS}   # B260: share leans are merged later
        if minute_index % 5 == 0 or not carried_f:
            futures = (json.loads(FUTURES_FILE.read_text(encoding="utf-8")).get("futures")
                       if FUTURES_FILE.exists() else {}) or {}
            for s in SYMBOLS:
                try:
                    snap = fut_snapshot(key, s, today, futures, idx_bars.get(s))
                except Exception:
                    snap = None
                if snap:
                    out.setdefault("fut_lean", {})[s] = dict(snap, t=int(now))
        elif carried_f:
            out["fut_lean"] = carried_f
    except Exception:
        pass  # futures lean is best-effort
    try:   # B253: heavy-weight constituents lean per index (candles every 5 min, carried between)
        carried_h = (previous or {}).get("heavy_lean") or {}
        if heavy_lean is None:
            pass
        elif minute_index % 5 == 0 or not carried_h:
            cache = {}
            for s in SYMBOLS:
                names = [n for n in constituents(s)]
                for n in names:
                    if n not in cache:
                        try:
                            cache[n] = with_integrity(post("/clone-v2/market/candles", {
                                "symbol": n, "interval": 1, "from_date": today, "to_date": today}, key)).get("bars")
                        except Exception:
                            cache[n] = None
                hl = heavy_lean(s, cache)
                if hl:
                    out.setdefault("heavy_lean", {})[s] = dict(hl, t=int(now))
        elif carried_h:
            out["heavy_lean"] = carried_h
    except Exception:
        pass  # heavy-weight lean is best-effort
    for symbol, lean in (out.get("m_lean") or {}).items():
        try:
            fl = (out.get("fut_lean") or {}).get(symbol) or {}
            fbias = ("BULLISH" if fl.get("bullish", 50) >= 55 else "BEARISH" if fl.get("bullish", 50) <= 45 else None)
            # B255: box base is ALWAYS the 1m frame (owner rule); 3m/5m stay scanner-only options
            one_m = (out["symbols"].get(symbol) or {}).get("1m") or {}
            tech_b = one_m.get("bias") if one_m.get("bias") in ("BULLISH", "BEARISH") else None
            hv = (out.get("heavy_lean") or {}).get(symbol) or {}
            hbias = ("BULLISH" if hv.get("bullish", 50) >= 60 else "BEARISH" if hv.get("bullish", 50) <= 40 else None)
            biases = [b for b in (tech_b, fbias, hbias) if b]
            ctx = m_context(lean, m_bars.get(symbol), biases, now, (out.get("oi_lean") or {}).get(symbol),
                            prev_close(key, symbol, today))
            if ctx:
                lean["context"] = ctx
        except Exception:
            pass  # context is best-effort
    return out


BIAS_STATE = {}   # B318: (symbol, frame) -> {"stable": bias, "cand": bias, "n": cycles the new direction has held}
BIAS_NEED = {"1m": 3, "5m": 2, "15m": 2}


def change_events(previous, out, now, state=None):
    """Pure: bias/state changes between two cycles -> list of journal rows (B246).
    B318: with a `state` dict a change counts only after the NEW direction has held for 2-3 cycles (1m needs 3), so a 1-minute flicker
    is not journalled and the raw bias is untouched; the journal row says it was confirmed ("flip": True) for the phone's "अभी पलटा" mark."""
    events = []
    if not isinstance(previous, dict) or not out.get("market_open"):
        return events
    for symbol, frames in (out.get("symbols") or {}).items():
        for frame, row in (frames or {}).items():
            old = ((previous.get("symbols") or {}).get(symbol) or {}).get(frame) or {}
            new_bias, old_bias = row.get("bias"), old.get("bias")
            if row.get("state") != "LIVE_VERIFIED" or not new_bias:
                continue
            if state is None:
                if new_bias != old_bias:
                    events.append({"t": int(now), "symbol": symbol, "frame": frame, "event": "BIAS", "from": old_bias, "to": new_bias,
                                   "bullish": row.get("bullish"), "bearish": row.get("bearish")})
                continue
            st = state.setdefault((symbol, frame), {"stable": old_bias or new_bias, "cand": None, "n": 0})
            if new_bias == st["stable"]:
                st["cand"], st["n"] = None, 0
                continue
            st["n"] = st["n"] + 1 if st["cand"] == new_bias else 1
            st["cand"] = new_bias
            if st["n"] >= BIAS_NEED.get(frame, 2):
                events.append({"t": int(now), "symbol": symbol, "frame": frame, "event": "BIAS", "from": st["stable"], "to": new_bias,
                               "bullish": row.get("bullish"), "bearish": row.get("bearish"), "flip": True})
                st["stable"], st["cand"], st["n"] = new_bias, None, 0
    return events


def append_journal(events, path=None):
    path = path or JOURNAL_FILE
    if not events:
        return
    lines = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        pass
    lines.extend(json.dumps(e, separators=(",", ":")) for e in events)
    atomic_write(path, "\n".join(lines[-JOURNAL_KEEP:]) + "\n")


PREV_CLOSE = {}   # (symbol, today) -> previous session close; best-effort, fetched once per day


def prev_close(key, symbol, today):
    ck = (symbol, today)
    if ck in PREV_CLOSE:
        return PREV_CLOSE[ck]
    val = None
    try:
        from datetime import date, timedelta as _td
        d0 = date.fromisoformat(today)
        resp = with_integrity(post("/clone-v2/market/candles", {
            "symbol": symbol, "interval": 1, "from_date": (d0 - _td(days=6)).isoformat(),
            "to_date": (d0 - _td(days=1)).isoformat()}, key))
        for b in reversed(resp.get("bars") or []):
            if type(b[4]) in (int, float) and b[4] > 0:
                val = float(b[4]); break
    except Exception:
        val = None
    PREV_CLOSE[ck] = val
    return val


def ledger_step(ledger, out, now):
    """Pure: record M predictions every 5 min, score them after 20 min. Mutates and returns ledger."""
    ledger.setdefault("pending", []); ledger.setdefault("stats", {}); ledger.setdefault("last_t", {})
    if not out.get("market_open"):
        return ledger
    for symbol, lean in (out.get("m_lean") or {}).items():
        if now - ledger["last_t"].get(symbol, 0) >= LEDGER_EVERY_S and lean.get("lean") in ("BULLISH", "BEARISH", "NEUTRAL"):
            row_ = {"t": int(now), "symbol": symbol, "lean": lean["lean"], "entry": lean["ltp"],
                    "mv": lean.get("mv", 0.0), "s": lean.get("strength", 0.0)}
            ctx_ = lean.get("context") or {}
            if ctx_:
                row_["w"] = ctx_.get("window"); row_["c"] = "%d/%d" % (ctx_.get("agree", 0), ctx_.get("total", 0))
            ledger["pending"].append(row_)
            ledger["last_t"][symbol] = int(now)
    for symbol, hz_map in (out.get("m_horizons") or {}).items():
        for hz, lean in (hz_map or {}).items():
            key = symbol + "@" + hz
            if now - ledger["last_t"].get(key, 0) >= LEDGER_EVERY_S and lean.get("lean") in ("BULLISH", "BEARISH", "NEUTRAL"):
                ledger["pending"].append({"t": int(now), "symbol": symbol, "lean": lean["lean"],
                                          "entry": lean["ltp"], "h": int(hz), "mv": lean.get("mv", 0.0),
                                          "s": lean.get("strength", 0.0), "w": window_of(now)})
                ledger["last_t"][key] = int(now)
    keep = []
    for row in ledger["pending"]:
        hz = row.get("h", LEDGER_HORIZON_S // 60)
        if now - row["t"] < hz * 60:
            keep.append(row); continue
        price = ((out.get("m_lean") or {}).get(row["symbol"]) or {}).get("ltp")
        hit = resolve_prediction(row["entry"], row["lean"], price, row.get("mv", 0.0)) if price is not None else None
        if hit is None:
            ledger["flat"] = ledger.get("flat", 0) + 1   # neutral / noise-sized / no price: counted, not scored
            continue
        skey = row["symbol"] if "h" not in row else row["symbol"] + "@" + str(row["h"])
        st = ledger["stats"].setdefault(skey, {"n": 0, "hits": 0, "up": 0})
        st["n"] += 1; st["hits"] += int(bool(hit))
        went_up = (price > row["entry"])
        st["up"] = st.get("up", 0) + int(went_up)   # B252 baseline: how often the market simply rose
        hzv = row.get("h", LEDGER_HORIZON_S // 60)
        gk_list = [("sb", "%s:%s" % (hzv, strength_band(row.get("s", 0))))]
        if "h" not in row:
            gk_list += [("w", row.get("w")), ("c", row.get("c"))]
        elif hzv == 30 and row.get("w"):
            gk_list += [("w30", row.get("w"))]
        for gk, gv in gk_list:
            if gv:
                g = ledger.setdefault("groups", {}).setdefault(gk + ":" + str(gv), {"n": 0, "hits": 0})
                g["n"] += 1; g["hits"] += int(bool(hit))
    ledger["pending"] = keep[-400:]
    return ledger


VOTE_MIN_N = 30          # scored samples a box needs before it may vote
VOTE_MIN_RATE = 55.0     # measured hit-rate (%) a box needs before it may vote


OVERLAP_30M = 6          # samples every 5 min on a 30-min horizon overlap; ~1/6 is independent evidence


def _gate_row(n_eff, hits_eff, base=None):
    rate = round(100 * hits_eff / n_eff, 1) if n_eff else None
    low = wilson_low(hits_eff, n_eff) if n_eff else None
    edge = round(rate - base, 1) if (rate is not None and base is not None) else None
    ok = bool(n_eff >= VOTE_MIN_N and rate is not None and rate >= VOTE_MIN_RATE
              and low is not None and low >= 50.0 and (edge is None or edge > 0))
    # B255: vote weight 0..1 from the measured Wilson lower bound (50 -> 0, 100 -> 1); unproven boxes weigh 0
    # B258: stronger weight from the measured EDGE over the coin-flip baseline (10 points of edge = full weight);
    # without a baseline fall back to the old Wilson-low scale. Unproven boxes still weigh 0.
    if ok and edge is not None:
        weight = round(min(1.0, max(0.0, edge / 10.0)), 2)
    else:
        weight = round(max(0.0, (low - 50.0) / 50.0), 2) if (ok and low is not None) else 0.0
    return {"n": n_eff, "hit_rate": rate, "wilson_low": low, "baseline": base, "edge": edge,
            "need_n": VOTE_MIN_N, "need_rate": VOTE_MIN_RATE, "eligible": ok, "weight": weight}


BOX_HORIZON = {"M": "30-60m", "T": "30m", "C": "30m", "H": "30m", "F": "30m", "O": "day", "N": "day",
               "H_morning": "day", "D": "next-day"}


def vote_gate(ledger, replay=None):
    """Pure evidence gate per box (B252): enough INDEPENDENT scored samples, hit-rate above the bar,
    the 90% lower confidence bound (Wilson) at or above 50%, and an edge over the market-drift baseline.

    M: 30-minute rows (overlap divided by 6, live and replay alike), pooled, plus per-symbol and per-window rows.
    Baseline = share of the majority direction among scored moves (what always saying 'up' or 'down' would score).
    O/N/F: daily morning-lean ledgers (one sample per day, no overlap, no baseline).
    """
    def agg(stats, match=None):
        n = hits = up = 0
        for k, v in (stats or {}).items():
            if match is None or match(k):
                n += int(v.get("n", 0)); hits += int(v.get("hits", 0)); up += int(v.get("up", 0))
        return n, hits, up

    out = {}
    n, hits, up = agg(ledger.get("stats"), lambda k: k.endswith("@30"))
    rep = ((replay or {}).get("m_hit") or {}).get("30m") or {}
    if type(rep.get("n")) is int and type(rep.get("hit_rate")) in (int, float) and rep["n"] > 0:
        n += rep["n"]; hits += round(rep["n"] * rep["hit_rate"] / 100)
        if type(rep.get("up_rate")) in (int, float):
            up += round(rep["n"] * rep["up_rate"] / 100)
        else:
            up += rep["n"] // 2   # drift unknown: assume 50/50
    n_eff, h_eff, u_eff = n // OVERLAP_30M, round(hits / OVERLAP_30M), round(up / OVERLAP_30M)
    base = round(100 * max(u_eff, n_eff - u_eff) / n_eff, 1) if n_eff else None
    out["M"] = _gate_row(n_eff, h_eff, base)
    by_sym = {}
    for k, v in (ledger.get("stats") or {}).items():
        if k.endswith("@30"):
            sn, sh, su = int(v.get("n", 0)) // OVERLAP_30M, round(int(v.get("hits", 0)) / OVERLAP_30M), round(int(v.get("up", 0)) / OVERLAP_30M)
            sb = round(100 * max(su, sn - su) / sn, 1) if sn else None
            by_sym[k[:-3]] = _gate_row(sn, sh, sb)
    out["M_symbols"] = by_sym
    by_win = {}
    for k, v in (ledger.get("groups") or {}).items():
        if k.startswith("w30:"):
            wn, wh = int(v.get("n", 0)) // OVERLAP_30M, round(int(v.get("hits", 0)) / OVERLAP_30M)
            by_win[k[4:]] = _gate_row(wn, wh, None)
    out["M_windows"] = by_win
    for box in ("T", "C", "H", "F"):   # B259: F is scored on past futures candles by the replay as well
        r_ = (((replay or {}).get("box_hit") or {}).get(box) or {}).get("30m") or {}
        if type(r_.get("n")) is int and r_["n"] > 0 and type(r_.get("hit_rate")) in (int, float):
            bn, bh = r_["n"] // OVERLAP_30M, round(r_["n"] * r_["hit_rate"] / 100 / OVERLAP_30M)
            bu_ = round((r_.get("up_rate") or 50) * bn / 100)
            out[box] = _gate_row(bn, bh, round(100 * max(bu_, bn - bu_) / bn, 1) if bn else None)
        else:
            out[box] = _gate_row(0, 0, None)
    for box, field in (("O", "oi_stats"), ("N", "news_stats"), ("F", "fut_stats"), ("H_morning", "heavy_stats")):
        n, hits, _ = agg(ledger.get(field))
        if box == "F" and (out.get("F") or {}).get("n", 0) > 0:
            continue   # replay already measured F; live ledger numbers join only while the replay has none
        # B295: baseline = what always saying the majority direction would have scored, but only when EVERY
        # sample knows its market direction (older samples did not record it -> no baseline, as before).
        un = sum(int(v.get("un", 0)) for v in (ledger.get(field) or {}).values())
        up = sum(int(v.get("up", 0)) for v in (ledger.get(field) or {}).values())
        base = round(100 * max(up, un - up) / un, 1) if (n and un == n) else None
        out[box] = _gate_row(n, hits, base)
    nd = (replay or {}).get("next_day") or {}
    dn = dh = du = 0
    for v in nd.values():
        if isinstance(v, dict) and type(v.get("n")) is int and type(v.get("hit_rate")) in (int, float):
            dn += v["n"]; dh += round(v["n"] * v["hit_rate"] / 100); du += round(v["n"] * (v.get("up_rate") or 50) / 100)
    out["D"] = _gate_row(dn, dh, round(100 * max(du, dn - du) / dn, 1) if dn else None)
    for box, row in out.items():
        if box in BOX_HORIZON and isinstance(row, dict):
            row["horizon"] = BOX_HORIZON[box]
    return out


def ledger_summary(ledger):
    rows = {}
    for symbol, st in (ledger.get("stats") or {}).items():
        n = st.get("n", 0)
        rows[symbol] = {"n": n, "hits": st.get("hits", 0),
                        "hit_rate": round(100 * st.get("hits", 0) / n, 1) if n else None}
    groups = {k: {"n": v.get("n", 0), "hit_rate": round(100 * v.get("hits", 0) / v["n"], 1) if v.get("n") else None}
              for k, v in (ledger.get("groups") or {}).items()}
    oi = {k: {"n": v.get("n", 0), "hit_rate": round(100 * v.get("hits", 0) / v["n"], 1) if v.get("n") else None}
          for k, v in (ledger.get("oi_stats") or {}).items()}
    news = {k: {"n": v.get("n", 0), "hit_rate": round(100 * v.get("hits", 0) / v["n"], 1) if v.get("n") else None}
            for k, v in (ledger.get("news_stats") or {}).items()}
    fut = {k: {"n": v.get("n", 0), "hit_rate": round(100 * v.get("hits", 0) / v["n"], 1) if v.get("n") else None}
           for k, v in (ledger.get("fut_stats") or {}).items()}
    return {"horizon_minutes": LEDGER_HORIZON_S // 60, "scored": rows, "groups": groups, "oi_morning": oi, "news_morning": news, "fut_morning": fut,
            "heavy_morning": {k: {"n": v.get("n", 0), "hit_rate": round(100 * v.get("hits", 0) / v["n"], 1) if v.get("n") else None}
                              for k, v in (ledger.get("heavy_stats") or {}).items()},
            "note": "M is a forward lean; not a vote until a measured hit-rate is accepted by the owner"}


def summary(out):
    if not OLD_SIGNAL_LANE and out.get("market_open"):
        # B678: what the minute cycle really brought, short enough for the log's cut: price, newest candle (IST), a real error by name
        parts = []
        for s in SYMBOLS:
            px, bt = (out.get("spot") or {}).get(s), (out.get("idx_bar_t") or {}).get(s)
            err = (out.get("idx_err") or {}).get(s)
            parts.append("%s %s c%s%s" % (s, "NO-PRICE" if px is None else round(px, 1),
                                          datetime.fromtimestamp(bt, IST).strftime("%H:%M") if bt else "none", " ERR " + err if err else ""))
        tail = "F%d O%d" % tuple(sum(s in (out.get(k) or {}) for s in SYMBOLS) for k in ("fut_lean", "oi_lean"))
        return "market_open=True | %s | %s%s" % (" ; ".join(parts), tail, " quotes ERR " + out["quote_err"] if out.get("quote_err") else "")
    parts = []
    for symbol, frames in out.get("symbols", {}).items():
        for frame, row in frames.items():
            parts.append("%s %s %s %s" % (symbol, frame, row.get("state"),
                                          row.get("bias") or row.get("reason", "")[:30]))
    return "market_open=%s | %s" % (out.get("market_open"), " ; ".join(parts) or out.get("note", ""))


MASTER_URL = "https://images.dhan.co/api-data/api-scrip-master.csv"
LOT_FILE = Path(os.environ.get("BOTKING_LOT_FILE", str(OUT_FILE.parent / "lot-sizes.json")))
LOT_REFRESH_S = 12 * 3600


FNO_HYPHEN_FIX = os.environ.get("BOTKING_FNO_HYPHEN_NAMES", "1") != "0"   # B549: BAJAJ-AUTO-Dec2026-FUT was read as "BAJAJ" -> no futures / share options for BAJAJ-AUTO


def fno_name(trading_symbol):
    """Underlying of a Dhan scrip-master F&O trading symbol. A roster name that itself holds a hyphen (BAJAJ-AUTO) is matched whole."""
    sym = str(trading_symbol or "").strip().upper()
    if FNO_HYPHEN_FIX:
        for n in STOCK_ROSTER:
            if "-" in n and sym.startswith(n + "-"):
                return n
    return sym.split("-")[0].strip()


def parse_lot_sizes(lines):
    """Pure: Dhan scrip-master lines -> {"NIFTY": 65, ...} for index and stock options (first seen wins)."""
    lots = {}
    for row in csv.DictReader(lines):
        if row.get("SEM_INSTRUMENT_NAME") not in ("OPTIDX", "OPTSTK"):
            continue
        name = fno_name(row.get("SEM_TRADING_SYMBOL", ""))
        try:
            lot = int(float(row.get("SEM_LOT_UNITS")))
        except (TypeError, ValueError):
            continue
        if name and 0 < lot <= 100000 and name not in lots:
            lots[name] = lot
    return lots


CONTRACT_FILE = Path(os.environ.get("BOTKING_OPTION_CONTRACTS", str(OUT_FILE.parent / "option-contracts.json")))
CONTRACT_UNDERLYINGS = ("NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY")
FUTURES_FILE = Path(os.environ.get("BOTKING_FUTURES_CONTRACTS", str(OUT_FILE.parent / "futures-contracts.json")))


STOCK_EXPIRIES = 2   # B667


def parse_option_contracts(lines, today_iso, keep_expiries=3):
    """Pure: scrip-master lines -> {"NIFTY|2026-12-02|24500|CE": [segment, security_id, lot]} for
    the nearest `keep_expiries` expiries of each index underlying (B324: and the nearest of each roster share; B667: the two nearest, so the 09:31
    version can move to the next month by itself in the expiry week). Never raises on bad rows."""
    per = {}
    for row in csv.DictReader(lines):
        kind = row.get("SEM_INSTRUMENT_NAME")
        if kind not in ("OPTIDX", "OPTSTK"):
            continue
        name = fno_name(row.get("SEM_TRADING_SYMBOL", ""))
        if kind == "OPTIDX" and name not in CONTRACT_UNDERLYINGS:
            continue
        if kind == "OPTSTK" and (name not in STOCK_ROSTER or str(row.get("SEM_EXM_EXCH_ID", "")).strip().upper() != "NSE"):
            continue   # B324: share options (nearest expiry only) for the 11-name pool
        side = str(row.get("SEM_OPTION_TYPE", "")).strip().upper()
        exch = str(row.get("SEM_EXM_EXCH_ID", "")).strip().upper()
        expiry = str(row.get("SEM_EXPIRY_DATE", ""))[:10]
        try:
            sid = int(row.get("SEM_SMST_SECURITY_ID"))
            lot = int(float(row.get("SEM_LOT_UNITS")))
            strike = float(row.get("SEM_STRIKE_PRICE"))
        except (TypeError, ValueError):
            continue
        if (side not in ("CE", "PE") or exch not in ("NSE", "BSE") or expiry < today_iso
                or lot <= 0 or strike <= 0 or len(expiry) != 10):
            continue
        per.setdefault(name, {}).setdefault(expiry, []).append(
            ("%s|%s|%g|%s" % (name, expiry, strike, side), [exch + "_FNO", sid, lot]))
    out = {}
    for name, by_exp in per.items():
        for expiry in sorted(by_exp)[:(keep_expiries if name in CONTRACT_UNDERLYINGS else STOCK_EXPIRIES)]:
            out.update(dict(by_exp[expiry]))
    return out


def parse_future_contracts(lines, today_iso):
    """Pure: scrip-master lines -> {"NIFTY": ["NSE_FNO", security_id, lot, "2026-12-30"]} nearest index future (B260: and roster-share futures)."""
    best = {}
    for row in csv.DictReader(lines):
        kind = row.get("SEM_INSTRUMENT_NAME")
        if kind not in ("FUTIDX", "FUTSTK"):
            continue
        name = fno_name(row.get("SEM_TRADING_SYMBOL", ""))
        exch = str(row.get("SEM_EXM_EXCH_ID", "")).strip().upper()
        expiry = str(row.get("SEM_EXPIRY_DATE", ""))[:10]
        try:
            sid = int(row.get("SEM_SMST_SECURITY_ID"))
            lot = int(float(row.get("SEM_LOT_UNITS")))
        except (TypeError, ValueError):
            continue
        allowed = name in CONTRACT_UNDERLYINGS if kind == "FUTIDX" else (name in STOCK_ROSTER and exch == "NSE")
        if (not allowed or exch not in ("NSE", "BSE") or len(expiry) != 10
                or expiry < today_iso or lot <= 0):
            continue
        if name not in best or expiry < best[name][3]:
            best[name] = [exch + "_FNO", sid, lot, expiry]
    return best


def lot_by_expiry(contracts):
    """{"NIFTY|2026-12-02": 65, ...}: exact lot per underlying+expiry (lots can differ by expiry)."""
    out = {}
    for key, row in (contracts or {}).items():
        parts = key.split("|")
        if len(parts) == 4 and isinstance(row, list) and len(row) == 3:
            out.setdefault(parts[0] + "|" + parts[1], row[2])
    return out


MASTER_MORNING_MIN = 7 * 60          # B664: one fresh contract list every morning (07:00 IST), so expired contracts are gone before the open
MASTER_HOLD_MIN = (9 * 60, 15 * 60 + 45)   # B664: weekdays, a usable list is not replaced in these minutes
MASTER_RETRY_S = 300   # B664: after a failed or incomplete read the next try is 5 minutes later (it was every minute, 31 MB each)
MASTER_TRY = [0.0]


def contracts_expired(futures, today_iso):
    """B664: True when a stored nearest future has already expired (the list is from before the expiry day), so the list must be read again."""
    return any(isinstance(r, list) and len(r) == 4 and str(r[3]) < today_iso for r in (futures or {}).values())


def master_due(now, fetched, usable, expired):
    """B664: read Dhan's contract list (31 MB) now? No usable list or an expired one: at once, also in the market. Otherwise never on a weekday
    09:00-15:45; outside that when the list is 12 h old or from before 07:00 today. (Before: every 12 h, so 09:09 or 10:06 on market days.)"""
    ist = datetime.fromtimestamp(now, IST)
    if not usable or (expired and datetime.fromtimestamp(fetched, IST).date() < ist.date()):
        return True
    mins = ist.hour * 60 + ist.minute
    if ist.weekday() < 5 and MASTER_HOLD_MIN[0] <= mins < MASTER_HOLD_MIN[1]:
        return False
    morning = ist.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() + MASTER_MORNING_MIN * 60
    return now - fetched >= LOT_REFRESH_S or (now >= morning and fetched < morning)


def master_download(path):
    """B664: the list goes to a file in small pieces. A cut-off download raises, so half a list is never used."""
    with urllib.request.urlopen(MASTER_URL, timeout=180) as resp:
        want = resp.headers.get("Content-Length")
        got = 0
        with open(path, "wb") as fh:
            while True:
                part = resp.read(262144)
                if not part:
                    break
                fh.write(part)
                got += len(part)
    if want and want.isdigit() and got != int(want):
        raise OSError("contract list cut off")
    return got


def load_lot_sizes(now):
    """Cached lot-size map from Dhan's public scrip master (when it is read again: master_due). Never raises.
    B664: read line by line from a file; the whole text in memory took about 180 MB of the server's 945 (50 MB were left at 10:06 on 22 Dec)."""
    try:
        cached = json.loads(LOT_FILE.read_text(encoding="utf-8")) if LOT_FILE.exists() else {}
    except (OSError, ValueError):
        cached = {}
    if not isinstance(cached, dict):
        cached = {}
    try:   # B260: an older futures file has indices only; force one refresh so the share futures appear
        futs = (json.loads(FUTURES_FILE.read_text(encoding="utf-8")).get("futures") or {}) if FUTURES_FILE.exists() else {}
        has_stock_fut = any(k in futs for k in STOCK_ROSTER)
    except (OSError, ValueError, AttributeError):
        futs, has_stock_fut = {}, False
    try:   # B324: an older contract file holds the indices only; force one refresh so the share options appear
        has_stock_opt = False
        if CONTRACT_FILE.exists():
            with open(CONTRACT_FILE, encoding="utf-8") as fh:
                has_stock_opt = ('"stocks":%d' % STOCK_EXPIRIES) in fh.read(80).replace(" ", "")   # B667: a list with one expiry per share is read again once
    except (OSError, ValueError):
        has_stock_opt = False
    today = datetime.fromtimestamp(now, IST).date().isoformat()
    usable = bool(cached.get("lots") and (cached.get("hyphen") or not FNO_HYPHEN_FIX)   # B549: one forced re-read so BAJAJ-AUTO futures/options appear
                  and has_stock_fut and has_stock_opt and VIX_ID_FILE.exists()
                  and cached.get("roster") == list(STOCK_ROSTER))   # B604: a changed roster re-reads the scrip master once, so new names get their options/futures/lots now, not up to 12 h later
    if not master_due(now, float(cached.get("fetched", 0) or 0), usable, contracts_expired(futs, today)):
        return cached["lots"]
    if 0 <= now - MASTER_TRY[0] < MASTER_RETRY_S:
        return cached.get("lots") or {}
    MASTER_TRY[0] = now
    tmp = LOT_FILE.parent / ("scrip-master.%d.tmp" % os.getpid())

    def rows():
        return open(tmp, encoding="utf-8", errors="replace", newline="")
    t0 = time.time()
    try:
        size = master_download(tmp)
        with rows() as fh:
            lots = parse_lot_sizes(fh)
        if lots.get("NIFTY"):
            atomic_write(LOT_FILE, json.dumps({"fetched": int(now), "lots": lots, "hyphen": 1, "roster": list(STOCK_ROSTER)}) + "\n")
            contracts = new_futs = None
            try:
                with rows() as fh:
                    contracts = parse_option_contracts(fh, today)
                if contracts:
                    atomic_write(CONTRACT_FILE, json.dumps({"stocks": STOCK_EXPIRIES, "fetched": int(now), "contracts": contracts},
                                                          separators=(",", ":")) + "\n")
            except Exception:
                pass  # contracts are best-effort
            try:   # B318: India VIX id straight from the scrip master (no guessing): the gateway reads it at start
                with rows() as fh:
                    for row in csv.DictReader(fh):
                        if str(row.get("SEM_TRADING_SYMBOL", "")).strip().upper() in ("INDIA VIX", "INDIAVIX") and str(row.get("SEM_INSTRUMENT_NAME", "")).upper() == "INDEX":
                            atomic_write(VIX_ID_FILE, json.dumps({"id": int(float(row["SEM_SMST_SECURITY_ID"])), "segment": str(row.get("SEM_SEGMENT", "")),
                                                                  "symbol": str(row.get("SEM_TRADING_SYMBOL", ""))}) + "\n")
                            break
                    else:
                        atomic_write(VIX_ID_FILE, json.dumps({"id": None, "note": "INDIA VIX row not found in the scrip master"}) + "\n")
            except Exception:
                pass
            try:
                with rows() as fh:
                    new_futs = parse_future_contracts(fh, today)
                if new_futs:
                    atomic_write(FUTURES_FILE, json.dumps({"fetched": int(now), "futures": new_futs}) + "\n")
            except Exception:
                pass  # futures list is best-effort
            names = list(SYMBOLS) + list(STOCK_ROSTER)
            print("CONTRACT_LIST ok | lots %d/%d | futures %d/%d | options %d | %.1f MB in %.0f s" % (
                sum(1 for n in names if n in lots), len(names), sum(1 for n in names if n in (new_futs or {})), len(names),
                len(contracts or {}), size / 1e6, time.time() - t0), flush=True)
            return lots
        print("CONTRACT_LIST no NIFTY row, old list stays", flush=True)
    except Exception as exc:
        print("CONTRACT_LIST failed, old list stays:", type(exc).__name__, flush=True)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    return cached.get("lots") or {}


FUT_TAIL = {}   # B553: name -> {"day", "expiry", "bars": last ~90 futures 1m bars, "oi": same length or None} (memory only)
FUT_TAIL_KEEP = 90
# B590 (owner 16 Dec "हाँ, बनाओ"): F needs 30 bars of today (m_lean _MIN[30]), so from 09:15 to ~09:45 no F could be made and nothing said why
# (sf stopped at 09:14, live 11 -> 1, entries from 09:30 waited for "fresh" data). Until today has 30 bars, the previous session's last bars are
# put in front ONLY for the lean (same maths); the OI build-up still uses today's bars. Off with BOTKING_F_PREV=0.
F_PREV = os.environ.get("BOTKING_F_PREV", "1") != "0"
F_NEED = 30
PREV_TAIL = {}   # B590: index symbol -> {"day": today_iso, "bars": previous session's last 30 1m bars, "t": fetched at}


def with_prev(day_bars, prev_bars, need=F_NEED):
    """B590: (bars for the lean, how many previous-session bars were put in front). Today's bars alone once there are `need` of them."""
    day_bars = list(day_bars or [])
    if not F_PREV or len(day_bars) >= need or not prev_bars:
        return day_bars, 0
    add = [list(b) for b in list(prev_bars)[-(need - len(day_bars)):]]
    return add + day_bars, len(add)
LIVE_F_MAX_GAP_S = 600   # the candle tail must end within 10 min of the live sample, else live bars would leave a hole


def fut_row(day_bars, day_oi, expiry, now, day, prev=None, name=None):
    """The F row (futures lean + build-up) from one day's futures bars. Same maths as before B553, shared by the candle and live paths.
    B590: `prev` (previous session's last bars) fills the lean window while today has fewer than 30 bars."""
    lean_bars, pv = with_prev(day_bars, prev)
    lean = m_lean(lean_bars, 30, now=now)
    if not lean:
        return None
    row = {"expiry": expiry, "bullish": lean["bullish"], "bearish": lean["bearish"],
           "lean": lean["lean"], "strength": lean["strength"], "t": int(now), "day": day}
    if name in SYMBOLS:
        row["lb"] = lean["bullish"]   # B662: the lean before the build-up step (basis_step compares the premium trend with it)
    if pv:
        row["pv"] = pv   # B590: how many of the 30 lean bars came from the previous session
    bu = futures_buildup(day_bars, day_oi) if futures_buildup and day_oi else None
    if bu:
        row["buildup"] = bu["state"]; row["oi_change_pct"] = bu["oi_change_pct"]
        sign = 1 if bu["direction"] == "BULLISH" else -1
        tilt = row["bullish"] - 50
        if tilt != 0 and (tilt > 0) == (sign == 1):
            row["bullish"] = max(0, min(100, round(50 + tilt * (1 + 0.25 * bu["weight"]))))
        elif tilt != 0:
            row["bullish"] = round(50 + tilt / 2)
        row["bearish"] = 100 - row["bullish"]
    if name in SYMBOLS:   # B662: an index: same last step as fut_snapshot, against the spot candles the runner already holds
        basis_step(row, day_bars, (BOX_STATE.get("bars") or {}).get(name), row.pop("lb"))
    return row


def fut_refresh_name(key, name, futures, lo, today_iso, now):
    """One name's futures lean + build-up (1 Dhan call). Never raises."""
    try:
        resp = post("/clone-v2/market/futures/candles", {"underlying": name, "interval": 1,
                                                        "from_date": lo, "to_date": today_iso}, key)
        bars = resp.get("bars") or []
        last_day = datetime.fromtimestamp(bars[-1][0], IST).date().isoformat() if bars else None
        idx = [k for k, b in enumerate(bars) if datetime.fromtimestamp(b[0], IST).date().isoformat() == last_day]
        day_bars = [bars[k] for k in idx]
        oi_all = resp.get("oi")
        day_oi = [oi_all[k] for k in idx] if isinstance(oi_all, list) and len(oi_all) == len(bars) else None
        prev = [list(b[:6]) for b in bars[:idx[0]][-F_NEED:]] if idx else []   # B590: the previous session's last bars (same request, no extra call)
        if day_bars:
            FUT_TAIL[name] = {"day": last_day, "expiry": futures[name][3], "bars": [list(b[:6]) for b in day_bars[-FUT_TAIL_KEEP:]],
                              "oi": (list(day_oi[-FUT_TAIL_KEEP:]) if day_oi else None), "prev": prev}
        row = fut_row(day_bars, day_oi, futures[name][3], now, last_day, prev=prev, name=name)
        if not row:
            return False
        row["src"] = "c"
        STOCK_STATE["fut"][name] = row
        BOX_STATE["sr_ok_t"] = int(time.time())   # B556: report line sf= (age of the last good futures refresh)
        return True
    except Exception as exc:
        BOX_STATE["sr_err"] = ("%s" % (getattr(exc, "code", None) or type(exc).__name__))[:12]
        return False   # one share failing never stops the rotation


def fut_live_update(name, live, now):
    """B553 (owner 13 Dec): the live futures price + OI (WebSocket, seconds old) extend the last candle tail by the current minute and the
    F lean is recomputed with the SAME maths. Before, B417 skipped the candle refresh for exactly these names and nothing turned the live
    data into F - so the names that mattered most had the oldest F (median 228 s at entry). Returns True when F was refreshed."""
    tail = FUT_TAIL.get(name)
    try:
        lt, px, oi = live.get("t"), float(live.get("px")), float(live.get("oi") or 0)
    except (TypeError, ValueError, AttributeError):
        return False
    if not tail or type(lt) not in (int, float) or not px > 0 or not tail.get("bars"):
        return False
    if datetime.fromtimestamp(lt, IST).date().isoformat() != tail.get("day"):
        return False
    old = (STOCK_STATE["fut"].get(name) or {}).get("t")
    if type(old) in (int, float) and old >= lt:
        return False   # nothing newer than what F already has
    bars, ois = tail["bars"], tail.get("oi")
    m = int(lt // 60) * 60
    last = bars[-1]
    if m < last[0] or m - last[0] > LIVE_F_MAX_GAP_S:
        return False
    if m == last[0]:
        last[2] = max(last[2], px); last[3] = min(last[3], px); last[4] = px
        if ois and oi > 0:
            ois[-1] = oi
    else:
        bars.append([m, px, px, px, px, 0])
        if ois is not None:
            ois.append(oi if oi > 0 else ois[-1])
        del bars[:-FUT_TAIL_KEEP]
        if ois is not None:
            del ois[:-FUT_TAIL_KEEP]
    row = fut_row(bars, ois if ois and len(ois) == len(bars) else None, tail.get("expiry"), lt, tail["day"], prev=tail.get("prev"), name=name)
    if not row:
        return False
    row["src"] = "live"
    STOCK_STATE["fut"][name] = row
    return True


def load_futures():
    try:
        return (json.loads(FUTURES_FILE.read_text(encoding="utf-8")).get("futures") if FUTURES_FILE.exists() else {}) or {}
    except (OSError, ValueError):
        return {}


def stock_refresh(key, now, today_iso):
    """B260: rotate through the roster shares: a few futures leans and a few headline cues per cycle (display + ledger
    context only, never a vote). Leans come from the last session's candles when the market is closed."""
    try:
        futures = (json.loads(FUTURES_FILE.read_text(encoding="utf-8")).get("futures")
                   if FUTURES_FILE.exists() else {}) or {}
    except (OSError, ValueError):
        futures = {}
    names = [n for n in tuple(STOCK_ROSTER) + SYMBOLS if n in futures]   # B262: indices too (last session when closed)
    start = STOCK_STATE["cursor"]
    picked = [names[(start + k) % len(names)] for k in range(min(STOCK_FUT_PER_CYCLE, len(names)))] if names else []
    lo = (datetime.fromtimestamp(now, IST).date() - timedelta(days=4)).isoformat()
    _open, _pool = market_flow.read_priority(PRIORITY_FILE, now) if market_flow else ([], [])   # B406: names that matter right now are refreshed first
    _prio = [n for n in market_flow.due(_open, {k: (v or {}).get("t") for k, v in STOCK_STATE["fut"].items()}, now, 30, 5)
             + market_flow.due(_pool, {k: (v or {}).get("t") for k, v in STOCK_STATE["fut"].items()}, now, 90, 6)
             + market_flow.due(market_flow.read_batch(PRIORITY_FILE, now), {k: (v or {}).get("t") for k, v in STOCK_STATE["fut"].items()}, now, 300, 4) if n in futures] if market_flow else []   # B442
    _prio = list(dict.fromkeys(_prio))
    _livef = market_flow.read_live(str(OUT_FILE.parent / market_flow.LIVE_FILE_NAME), now) if market_flow else {}   # B417
    # B553: a live name still needs one candle tail to extend. B556 (owner 14 Dec 09:22 report, F stale, live=11): the tail must be from
    # TODAY - a 09:10 pre-open fetch holds Friday's bars, fut_live_update refuses another day, and this line used to drop the name for good.
    _prio = [n for n in _prio if n not in _livef or (FUT_TAIL.get(n) or {}).get("day") != today_iso
             or (STOCK_STATE["fut"].get(n) or {}).get("day") != today_iso]
    _ist = datetime.fromtimestamp(now, IST)
    if in_session(now) and (_ist.hour, _ist.minute) >= (9, 16):   # B556: after the open, every F still from an older session is fetched first (8 a run)
        _old_day = [n for n in names if n not in SYMBOLS and (STOCK_STATE["fut"].get(n) or {}).get("day") != today_iso]
        _prio = list(dict.fromkeys(_old_day[:8] + _prio))
    _prio = [n for n in _prio if n not in SYMBOLS]   # the indices' futures come from the minute cycle itself
    _rot = picked[:max(3, STOCK_FUT_PER_CYCLE - len(_prio))]   # the rotation keeps at least 3 names a cycle; the cursor advances only by what was used
    for name in _prio + [n for n in _rot if n not in _prio]:
        if quiet_skip((STOCK_STATE["fut"].get(name) or {}).get("t"), now):   # B553: market closed, F already from the final candles
            continue
        fut_refresh_name(key, name, futures, lo, today_iso, now)
    BOX_STATE["sr_t"] = int(time.time())   # B556: when the last futures refresh run finished
    STOCK_STATE["cursor"] = (start + len(_rot)) % max(1, len(names) or 1)
    if not NEWS_ON:
        STOCK_STATE["news"] = {}   # B542: no fetch, and no old headline leans left in the table
    if v3_news_cue is not None and NEWS_ON:
        opener = urllib.request.build_opener()
        base = int(now // 60) * STOCK_NEWS_PER_CYCLE
        for k in range(STOCK_NEWS_PER_CYCLE):
            name = STOCK_ROSTER[(base + k) % len(STOCK_ROSTER)]
            try:
                row = share_news_row(opener, name, "1d", now)
                if row is not None and "bullish" not in row:
                    # B281: too few clear cues in one day -> look back 3 days once; the row says so (older headlines are weaker evidence)
                    wide = share_news_row(opener, name, "3d", now)
                    if wide is not None and "bullish" in wide:
                        wide["window"] = "3d"
                        row = wide
                if row is None:
                    continue
                row["t"] = int(now)
                STOCK_STATE["news"][name] = row
            except Exception:
                continue
    stock_state_save()


_BG = {"stock": None}


def stock_refresh_bg(key, now, today_iso):
    """B437: one stock_refresh at a time in its own thread; the cycle goes on with whatever the last run left in STOCK_STATE."""
    th = _BG.get("stock")
    if th is not None and th.is_alive():
        return
    import threading

    def _run():
        try:
            stock_refresh(key, now, today_iso)
        except Exception:
            pass
    th = threading.Thread(target=_run, daemon=True)
    _BG["stock"] = th
    th.start()


def share_news_row(opener, name, window, now):
    """B281: headline cue row for one share over the given look-back window ("1d"/"3d"); None when the feed fails."""
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": NEWS_NAMES.get(name, name) + " share India when:" + window, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 BOT KING personal headline reader"})
    with opener.open(req, timeout=8) as resp:
        raw = resp.read(262_145)
    if len(raw) > 262_144:
        return None
    items = v3_news_cue.parse_news_rss(raw, "Google News RSS", now)
    row = v3_news_cue.headline_signal(items)
    heads = [str(i.get("title", ""))[:110] for i in (items or ())[:2] if isinstance(i, dict) and i.get("title")]
    if heads:
        row["heads"] = heads   # B295: the actual headlines, shown even when no clear direction forms (display only)
    return row


def oi_names():
    """B268: indices come back every few shares so their chains stay fresh; shares fill in between."""
    names = []
    shares = [x for x in STOCK_ROSTER if not CHAIN_STOCKS or x in CHAIN_STOCKS]   # B649 (owner 21 Dec "3 इंडेक्स + BSE"): chains only for these
    if not shares:
        return list(SYMBOLS)
    for i in range(0, len(shares), 9):
        names.extend(SYMBOLS)
        names.extend(shares[i:i + 9])
    return names


def chains_load():
    """B295: keep the stored option-chain summaries across a runner restart (an update restarts it; the store used to shrink to a few names)."""
    try:
        rows = (json.loads(CHAINS_FILE.read_text(encoding="utf-8")) or {}).get("rows")
        if isinstance(rows, dict):
            for k, v in rows.items():
                if isinstance(v, dict) and (k in STOCK_ROSTER or k in SYMBOLS):   # B604: a removed share's stored chain is not carried over
                    BOX_STATE["chains"].setdefault(k, v)
    except (OSError, ValueError, AttributeError):
        pass


def chains_save():
    try:
        atomic_write(CHAINS_FILE, json.dumps({"v": 1, "at": int(time.time()), "rows": BOX_STATE["chains"]}, separators=(",", ":")))
    except Exception:
        pass


FOCUS_FILE = CHAINS_FILE.parent / "chain-focus.json"
PRIORITY_FILE = CHAINS_FILE.parent / "flow-priority.json"   # B406: written by the bot: names with an open/waiting trade + the chosen shortlist
WANT_FILE = CHAINS_FILE.parent / "fresh-want.json"   # B553: written by the gateway when the bot wants fresh F/O for an entry
FOCUS_MAX_AGE_S = 25


ORDER_LANE_EVERY_S = 45     # B417 (was 12): a 1-minute candle changes once a minute and the live price/futures come from the quote call, so 12 s only fed Dhan's 429s. B362 (was 3): a 1-minute bar changes once a minute and the open option's PRICE comes from the urgent quote lane, so the order's underlying candles every 12 s are enough - the rest of Dhan's history lane stays free for the 54-name scan


def open_order_names(key, names):
    """B317 order mode: the underlyings of the orders that are OPEN right now (from the server's own book), [] when none."""
    try:
        book = gateway_get("/clone-v2/paper/book", key, timeout=6)
    except Exception:
        return []
    out = []
    for o in (book or {}).get("orders") or []:
        if isinstance(o, dict) and o.get("status") == "OPEN":
            nm = str(o.get("symbol") or "").split()[0]
            if nm in names and nm not in out:
                out.append(nm)
    return out


def order_lane_loop(key):
    """B317: with an open order, the market view for THAT name must be as fresh as Dhan allows (hold / raise stop / exit advice
    depends on it); the 54-name round robin keeps running slowly in its own threads. No open order: this lane sleeps."""
    names = list(SYMBOLS) + list(STOCK_ROSTER)
    while True:
        try:
            if not bool((BOX_STATE.get("last_out") or {}).get("market_open")):
                BOX_STATE["order_names"] = []
                time.sleep(20)
                continue
            focus = open_order_names(key, set(names))
            BOX_STATE["order_names"] = focus
            _wants = [n for n in (market_flow.read_want(WANT_FILE, time.time()) if market_flow else {}) if n in names and n not in focus]
            if _wants:   # B553: an entry waits for fresh futures: refresh them now (a live name only needs its candle tail once)
                try:
                    _fut = load_futures()
                    _now = time.time()
                    _lo = (datetime.fromtimestamp(_now, IST).date() - timedelta(days=4)).isoformat()
                    _ti = datetime.fromtimestamp(_now, IST).date().isoformat()
                    _ft = {k: (v or {}).get("t") for k, v in STOCK_STATE["fut"].items()}
                    for name in market_flow.due([n for n in _wants if n in _fut], _ft, _now, 45, 3):
                        fut_refresh_name(key, name, _fut, _lo, _ti, time.time())
                        time.sleep(0.45)
                    box_publish(time.time())
                except Exception:
                    pass
            if not focus:
                time.sleep(6)
                continue
            now = time.time()
            today_iso = datetime.fromtimestamp(now, IST).date().isoformat()
            lo = candle_from(now)
            lo_f = (datetime.fromtimestamp(now, IST).date() - timedelta(days=4)).isoformat()   # futures: unchanged
            for name in focus:
                try:
                    resp = with_integrity(post("/clone-v2/market/candles", {
                        "symbol": name, "interval": 1, "from_date": lo, "to_date": today_iso}, key))
                    raw = resp.get("bars") or []
                    if raw:
                        BOX_STATE["rows"][name] = box_table.build_row(raw, time.time())
                        BOX_STATE["bars"][name] = [list(b[:6]) for b in raw[-CANDLE_KEEP_BARS:]]
                        BOX_STATE.setdefault("c_t", {})[name] = time.time()
                except urllib.error.HTTPError as exc:
                    if exc.code == 429:
                        time.sleep(OI_BACKOFF_S)
                        break   # B417: Dhan said wait - the rest of this round is skipped instead of every name retrying into the same wall
                except Exception:
                    pass
                time.sleep(0.4)
            try:   # B406: the money verdict of a trade needs its FUTURES fresh too (shares' futures used to be refreshed in a ~8 minute rotation)
                _fut = load_futures()
                _livef = market_flow.read_live(str(OUT_FILE.parent / market_flow.LIVE_FILE_NAME), time.time())   # B417: names with seconds-old live futures need no candle call
                for name in market_flow.due([n for n in focus if n in _fut and n not in _livef], {k: (v or {}).get("t") for k, v in STOCK_STATE["fut"].items()}, time.time(), 30, 3):
                    fut_refresh_name(key, name, _fut, lo_f, today_iso, time.time())
                    time.sleep(0.4)
            except Exception:
                pass
            box_publish(time.time())
        except Exception:
            pass
        time.sleep(ORDER_LANE_EVERY_S)


def oi_focus(now, names):
    """B310: the symbol a phone is looking at right now (written by the gateway), or None. Keeps the viewed chain a few seconds old."""
    try:
        with open(FOCUS_FILE, encoding="utf-8") as fh:
            d = json.load(fh)
        sym, at = d.get("symbol"), d.get("at")
        if isinstance(sym, str) and sym in names and isinstance(at, (int, float)) and 0 <= now - at <= FOCUS_MAX_AGE_S:
            return sym
    except (OSError, ValueError, AttributeError):
        pass
    return None


OI_WHY_SHORT = (("Seven listed strikes", "7k"), ("Previous OI missing", "pOI"), ("Invalid strike", "stk"), ("no chain", "nc"))


def oi_result_apply(box_state, name, snap, fresh_chain, now):
    """B656 (owner 22 Dec "कारण ख़त्म करना था"): store one chain turn's O lean. A fresh chain that shows NO measurable direction (OI change too small /
    balanced) now clears the old lean: before, the lean of an earlier turn stayed with its old time, so BSE showed "O 1322 s old" at 10:34 although its
    chain had just been read, and the bot traded on a 22-minute-old direction. A failed fetch (no chain) keeps the old lean, which then ages honestly.
    Returns True when a lean was stored."""
    if snap and type(snap.get("bullish")) in (int, float):
        box_state["oi"][name] = dict(snap, t=int(now))
        box_state["oi_ok_t"] = int(now)   # B556: report shows how long ago the last O lean was refreshed
        box_state.setdefault("oi_why", {}).pop(name, None)
        return True
    if fresh_chain:
        box_state["oi"].pop(name, None)
        box_state["oi_flat_t"] = int(now)
    return False


def o_flat(name, lean):
    """B728: True when the last reading did come but had no direction (equal, or a change too small)."""
    why = lean.get("reason") if isinstance(lean, dict) and type(lean.get("bullish")) not in (int, float) else (BOX_STATE.get("oi_why") or {}).get(name)
    return str(why or "").startswith("OI")


def oi_why_code(reason):
    """B557: a 2-4 letter code for why a chain gave no O lean (shown in the short report next to the name)."""
    r = str(reason or "no chain")
    for k, v in OI_WHY_SHORT:
        if r.startswith(k):
            return v
    return (r.split() or ["?"])[0][:6]


def session_start(now):
    """B557: 09:00 IST of today - an O lean older than this is from an earlier session."""
    d = datetime.fromtimestamp(now, IST)
    return d.replace(hour=9, minute=0, second=0, microsecond=0).timestamp()


def tier2_names(open_names, shortlist, names, cap=None):
    """B603 item 8 (owner 17 Dec): tier 2 = NIFTY, BANKNIFTY, SENSEX + open-trade names + shortlist, at most 11 names."""
    cap = OI_TIER2_MAX if cap is None else cap
    return [x for x in dict.fromkeys(["NIFTY", "BANKNIFTY", "SENSEX"] + list(open_names or ()) + list(shortlist or ())) if x in names][:cap]


def chain_stall_note(now, saved=False, path=None):
    """B603 items 11/16: a chain-loop stall = no chain saved for OI_STALL_S in market hours. Writes one row when it starts
    and one when it ends (with its length) to chain-stalls.jsonl; the report's CS line reads it. Never raises."""
    try:
        st = BOX_STATE.setdefault("chain_stall", {"last_ok": now, "open": None})
        path = path or str(OUT_FILE.parent / "chain-stalls.jsonl")
        if saved:
            if st.get("open"):
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"t": int(now), "end": 1, "from": int(st["open"]), "s": int(now - st["open"])}) + "\n")
                st["open"] = None
            st["last_ok"] = now
            return
        if not in_session(now):
            st["last_ok"] = now
            return
        if not st.get("open") and now - st.get("last_ok", now) >= OI_STALL_S:
            st["open"] = st.get("last_ok", now)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"t": int(now), "start": 1, "from": int(st["open"]), "last": BOX_STATE.get("oi_stats", {}).get("last", "")[:60]}) + "\n")
    except Exception:
        pass


def chain_watchdog():
    """B603 item 11: looks every 15 s whether the chain loop still saves chains (a stuck loop cannot report itself)."""
    while True:
        time.sleep(15)
        chain_stall_note(time.time())


def chain_turn(key, name, now, stats, gap_s=0):
    """One chain call for one name: stores the chain, its O lean and the small study files. Returns "ok" / "none" (no direction) / "429" (Dhan's own
    refusal) / "wait" (our own pacing or cooldown, Dhan was not asked) / "fail". B662: the time stored is the time Dhan ANSWERED, not "now"."""
    try:
        today_iso = datetime.fromtimestamp(now, IST).date().isoformat()
        sink = {}
        snap = oi_snapshot(key, name, today_iso, OI_EXPIRY_CACHE, gap_s=gap_s, chain_sink=sink)
        _at = sink.get("at")
        got = float(_at) if type(_at) in (int, float) and -5 <= time.time() - _at <= 120 else now
        if sink.get("metrics") is not None and snap:
            _was = (BOX_STATE["chains"].get(name) or {}).get("t")
            BOX_STATE["chains"][name] = {"t": int(got), "expiry": snap.get("expiry"), "metrics": sink["metrics"]}
            chain_stall_note(time.time(), True)
            CHAIN_PACE.got(name, got, _was)
            prev_oi_verify(name, snap.get("expiry"), sink["metrics"], today_iso)
            if F18 is not None and name in ("NIFTY", "BANKNIFTY", "SENSEX"):
                try:
                    F18.update(name, snap, sink["metrics"], BOX_STATE["bars"].get(name), (QUOTE_PREV.get(name) or (None,))[0], now, _read_vix())
                except Exception as exc:
                    stats["last"] = ("f18 %s: %s" % (name, type(exc).__name__))[:80]
            if OI_TIMELINE is not None:
                try:
                    import oi_lock as _olx
                    _ch = _olx.side_change(sink["metrics"])
                    OI_TIMELINE.record(name, (QUOTE_PREV.get(name) or (None,))[0], _ch["ce"], _ch["pe"], now, (snap or {}).get("bullish"))
                    OI_TIMELINE.tick(now)
                except Exception as exc:
                    stats["last"] = ("oi_timeline %s: %s" % (name, type(exc).__name__))[:80]
            if OI_LOCK is not None:
                try:
                    OI_LOCK.update(name, snap, sink["metrics"], (QUOTE_PREV.get(name) or (None,))[0], now)
                except Exception as exc:
                    stats["last"] = ("oi_lock %s: %s" % (name, type(exc).__name__))[:80]
        if oi_result_apply(BOX_STATE, name, snap, sink.get("metrics") is not None, got):
            stats["ok"] += 1
            return "ok"
        stats["none"] += 1
        stats["last"] = ("%s: %s" % (name, (snap or {}).get("reason") or "no chain"))[:80]
        BOX_STATE.setdefault("oi_why", {})[name] = oi_why_code((snap or {}).get("reason") or "no chain")   # B557
        return "none"
    except urllib.error.HTTPError as exc:
        return chain_refused(name, exc, stats)
    except Exception as exc:
        stats["fail"] += 1
        stats["last"] = "%s: %s" % (name, type(exc).__name__)
        BOX_STATE.setdefault("oi_why", {})[name] = type(exc).__name__[:8]   # B557
        return "fail"


def chain_refused(name, exc, stats):
    stats["fail"] += 1
    try:
        _body = " ".join(exc.read(300).decode("utf-8", "replace").split())[:100]   # B309: the gateway's reason incl. Dhan's code
    except Exception:
        _body = ""
    stats["last"] = ("%s: HTTP %s %s" % (name, exc.code, _body)).strip()[:140]
    BOX_STATE.setdefault("oi_why", {})[name] = str(exc.code)   # B557
    if exc.code != 429:
        return "fail"
    try:
        stage = exc.headers.get("X-BotKing-429-Stage") if exc.headers else None
    except Exception:
        stage = None
    return "429" if stage in (None, "PROVIDER_QUOTA") else "wait"


# ---- B662 (owner 23 Dec "429 लौटे नहीं, 4 + 35 का हिसाब अलग अलग रहे"): the chain lane ----
# Market hours: only the 4 traded names, evenly spaced. 33 s per name (7.3 calls a minute) is the pace that ran the whole of 22 Dec without one 429;
# 21 Dec had 429s at ~11 calls a minute. After a full day without a 429 the next day goes one step faster (30, then 26 s, never below).
# One 429 puts it back to 33 s and it never speeds up by itself again. The other 35 shares get NO chain call in market hours: their live O comes from
# their own connection (gateway, live-oi35.json) and needs only yesterday's closing OI, read here once in the evening (18:30) or, if missed, at 08:15.
PACE_ON = bool(CHAIN_STOCKS) and os.environ.get("BOTKING_CHAIN_PACE", "1") != "0"
PACE_STEPS = (33.0, 30.0, 26.0)
PACE_NAMES = 4
PACE_FILE = OUT_FILE.parent / "chain-pace.json"
PREV_OI_PATH = OUT_FILE.parent / "prev-oi.json"
PREV_CHECK_FILE = OUT_FILE.parent / "prev-oi-check.json"
SLOW_NAMES = tuple(x for x in STOCK_ROSTER if x not in CHAIN_STOCKS) if CHAIN_STOCKS else ()
BASE_CHAIN = CHAIN_STOCKS
ACTIVE_SEEN = {"at": 0.0}


def active_refresh(now):
    """B712: the shares whose chains are read in market hours follow the gateway's word for the day (BSE and the shares among the evening's five). Without a word for today,
    or with an unreadable one, it is the owner's fixed list. More names never means more calls: each only waits longer (ChainPace)."""
    global CHAIN_STOCKS, SLOW_NAMES
    if not BASE_CHAIN or night_five is None or now - ACTIVE_SEEN["at"] < 20:
        return
    ACTIVE_SEEN["at"] = now
    got = night_five.active_shares(str(OUT_FILE.parent), datetime.fromtimestamp(now, IST).date().isoformat(), BASE_CHAIN, STOCK_ROSTER)
    if got != tuple(CHAIN_STOCKS):
        CHAIN_STOCKS = got
        SLOW_NAMES = tuple(x for x in STOCK_ROSTER if x not in got)
        print("LIVE_NAMES", " ".join(got), flush=True)
SLOW_PASS_GAP_S = 12.0
SLOW_PASS_TRIES = 3


class ChainPace:
    """The fast names' spacing + today's counts; kept in chain-pace.json so a restart or an update carries the day on."""

    def __init__(self, path):
        self.path = Path(path)
        self.att = {}   # name -> last attempt (memory only)
        self.s = {"day": None, "step": PACE_STEPS[0], "hold": False, "hist": []}
        self.saved = 0.0
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and d.get("step") in PACE_STEPS:
                self.s = d
        except (OSError, ValueError):
            pass

    @staticmethod
    def clean_day(d, names=4):   # names = 4 is also the most the pace is ever shared by (PACE_NAMES)
        """A full market day (first call by 09:20, last after 15:25, at least 85% of the planned calls) without a single 429."""
        try:
            return d["e"] == 0 and d["first"] <= "09:20" and d["last"] >= "15:25" and d["n"] >= 0.85 * 378 * 60 * names / d["step"]
        except (KeyError, TypeError):
            return False

    def roll(self, now, names=4):
        day = datetime.fromtimestamp(now, IST).date().isoformat()
        s = self.s
        if s.get("day") == day:
            return
        if s.get("day") and s.get("n"):
            s.setdefault("hist", []).append({k: s.get(k) for k in ("day", "step", "n", "e", "first", "last")})
            del s["hist"][:-10]
            if self.clean_day(s, names) and not s.get("hold"):
                s["step"] = PACE_STEPS[min(PACE_STEPS.index(s["step"]) + 1, len(PACE_STEPS) - 1)]
        s.update(day=day, n=0, e=0, first=None, last=None, g={}, hit=[])

    def gap(self, now, names):
        self.roll(now, min(len(names), PACE_NAMES))
        try:
            step = float(os.environ.get("BOTKING_CHAIN_STEP_S") or self.s["step"])
        except ValueError:
            step = self.s["step"]
        # B667: more names never means faster calls. The gap between two calls stays what four names get (33 s / 4); each name just waits longer.
        return max(step, PACE_STEPS[-1]) / max(1, min(len(names), PACE_NAMES))

    def pick(self, names):
        return min(names, key=lambda n: (self.att.get(n, 0), names.index(n)))

    def note(self, name, now, result):
        self.att[name] = now
        s = self.s
        hm = datetime.fromtimestamp(now, IST).strftime("%H:%M")
        if in_session(now):
            s["n"] = (s.get("n") or 0) + 1
            s["first"] = s.get("first") or hm
            s["last"] = hm
        if result == "429":
            s["e"] = (s.get("e") or 0) + 1
            s["step"], s["hold"] = PACE_STEPS[0], True
            s.setdefault("hit", []).append([hm, name])
            del s["hit"][:-12]
        if result == "429" or now - self.saved >= 60:
            self.save(now)

    def got(self, name, t, was):
        """Real seconds between two answers of Dhan for the same name today: [count, sum, longest]."""
        if type(was) in (int, float) and 0 < t - was < 3600 and in_session(t) and in_session(was):
            g = self.s.setdefault("g", {}).setdefault(name, [0, 0, 0])
            g[0] += 1
            g[1] += int(t - was)
            g[2] = max(g[2], int(t - was))

    def save(self, now):
        self.saved = now
        try:
            atomic_write(self.path, json.dumps(self.s, separators=(",", ":")))
        except Exception:
            pass


CHAIN_PACE = ChainPace(PACE_FILE)


def fast_chain_time(now):
    """09:10-15:45 of a trading day (and the 09:14-15:32 session itself): the paced lane; every other hour is the quiet one."""
    return in_session(now) or not data_quiet(now)


def next_trading_day(now):
    d = datetime.fromtimestamp(now, IST)
    for k in range(1, 12):
        n = d + timedelta(days=k)
        if regular_equity_day is not None and regular_equity_day(n):
            return n.date().isoformat()
    return None


def prev_oi_load():
    try:
        d = json.loads(PREV_OI_PATH.read_text(encoding="utf-8"))
        return d["names"] if isinstance(d.get("names"), dict) else {}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}


SLOW_PASS = {"key": None, "tries": {}, "e429": 0}


def slow_pass_job(now):
    """(which, for_day, name) of the next closing-OI read, or None. which: "e" = 18:30 to midnight of a trading day (for the next trading day),
    "m" = 08:15-08:58 of a trading day (for today, what the evening missed). Never while the market or its refresh window is open."""
    if not SLOW_NAMES or regular_equity_day is None or fast_chain_time(now):
        return None
    d = datetime.fromtimestamp(now, IST)
    if not regular_equity_day(d):
        return None
    hm = d.hour * 60 + d.minute
    if hm >= 18 * 60 + 30:
        which, day = "e", next_trading_day(now)
    elif 8 * 60 + 15 <= hm < 8 * 60 + 58:
        which, day = "m", d.date().isoformat()
    else:
        return None
    if day is None:
        return None
    if SLOW_PASS["key"] != (which, day):
        SLOW_PASS.update(key=(which, day), tries={}, e429=0)
    if SLOW_PASS["e429"] >= 4:   # Dhan keeps refusing: leave it for the next window
        return None
    have = prev_oi_load()
    todo = [n for n in list(SLOW_NAMES) + sorted(set(oi_names())) if (have.get(n) or {}).get("for") != day and SLOW_PASS["tries"].get(n, 0) < SLOW_PASS_TRIES]
    if not todo:
        return None
    return which, day, min(todo, key=lambda n: SLOW_PASS["tries"].get(n, 0))


def slow_pass_turn(key, job, now, stats):
    """One share's full chain while the market is closed: its closing OI goes to prev-oi.json (tomorrow's "yesterday"), the chain itself to the store
    the phone reads. The 4 fast names are saved too, only to compare our saved OI with Dhan's previous_oi the next morning."""
    which, day, name = job
    SLOW_PASS["tries"][name] = SLOW_PASS["tries"].get(name, 0) + 1
    try:
        sink = {}
        snap = oi_snapshot(key, name, day, OI_EXPIRY_CACHE, gap_s=SLOW_PASS_GAP_S, chain_sink=sink)
        oi = market_flow.closing_oi(sink.get("metrics")) if market_flow and snap else None
        if not oi:
            stats["none"] += 1
            stats["last"] = "%s: closing OI missing" % name
            return "none"
        have = prev_oi_load()
        have[name] = {"for": day, "exp": snap.get("expiry"), "oi": oi, "t": int(now), "src": which}
        atomic_write(PREV_OI_PATH, json.dumps({"v": 1, "at": int(now), "names": have}, separators=(",", ":")))
        rows = ((sink["metrics"] or {}).get("atm_window") or {}).get("rows") or []
        if name in SLOW_NAMES and sum((r["ce"].get("oi") or 0) + (r["pe"].get("oi") or 0) for r in rows) > 0:
            t = int(now) if which == "e" else int(last_close_end(now) or now)   # a morning read shows the last close, so it carries that time
            BOX_STATE["chains"][name] = {"t": t, "expiry": snap.get("expiry"), "metrics": sink["metrics"]}
            if which == "e":
                oi_result_apply(BOX_STATE, name, snap, False, now)   # B728: closed market - no direction now keeps the last good one (an O from an earlier session never votes, B557)
            chains_save()
        stats["ok"] += 1
        return "ok"
    except urllib.error.HTTPError as exc:
        r = chain_refused(name, exc, stats)
        if r == "429":
            SLOW_PASS["e429"] += 1
        return r
    except Exception as exc:
        stats["fail"] += 1
        stats["last"] = "%s: %s" % (name, type(exc).__name__)
        return "fail"


def prev_oi_verify(name, expiry, metrics, today_iso):
    """Once a day per fast name: our saved closing OI against Dhan's previous_oi in today's first chain (report line PV). Never raises."""
    try:
        chk = BOX_STATE.setdefault("pv_chk", {"day": None, "v": {}})
        if chk["day"] != today_iso:
            chk.update(day=today_iso, v={})
        if name in chk["v"] or not in_session(time.time()):
            return
        e = prev_oi_load().get(name) or {}
        if e.get("for") != today_iso:
            chk["v"][name] = None
        elif str(e.get("exp")) != str(expiry):
            chk["v"][name] = "exp"
        else:
            chk["v"][name] = list(market_flow.prev_oi_check(e, metrics))
        atomic_write(PREV_CHECK_FILE, json.dumps(chk, separators=(",", ":")))
    except Exception:
        pass


def fast_chain_lap(key, now, stats):
    """One paced call for the fast name that has waited longest; returns how many seconds to sleep before the next one."""
    fast = sorted(set(oi_names()), key=lambda n: (SYMBOLS + STOCK_ROSTER).index(n))
    gap = CHAIN_PACE.gap(now, fast)
    name = CHAIN_PACE.pick(fast)
    r = chain_turn(key, name, now, stats, gap_s=gap)
    CHAIN_PACE.note(name, now, r)
    BOX_STATE["pace_n"] = BOX_STATE.get("pace_n", 0) + 1
    if BOX_STATE["pace_n"] % 2 == 0:
        stock_state_save()
        chains_save()
    gap = CHAIN_PACE.gap(now, fast)
    left = now + gap - time.time()
    if left <= 0:   # the turn needed an expiry list first (two calls), or Dhan was very slow: a full gap again, never two calls close together
        left = gap
    return max(1.0, 12.0 if r == "429" else 0.0, left)


def oi_loop(key):
    """B264/B268: option-chain OI leans and the full chain summaries in their own thread, one name every ~OI_CALL_GAP_S s
    (Dhan allows one chain call per ~3 s), so the minute cycle is never delayed. Phones read the result, not Dhan."""
    stats = BOX_STATE.setdefault("oi_stats", {"ok": 0, "fail": 0, "none": 0, "last": ""})
    names = oi_names() + ([] if CHAIN_STOCKS else ["FINNIFTY"])   # B649: no FINNIFTY chain while only the 4 names are on. B312: the phone's FINNIFTY chain comes from the server too (option-only underlying)
    n = len(names)
    while True:
        now = time.time()
        _w = stage_wait(now, "chain")   # B586 S6
        if _w:
            time.sleep(min(_w, 30))
            continue
        active_refresh(now)   # B712
        if PACE_ON:   # B662: the 4 fast names evenly paced in market hours; the 35 slow shares once, only while the market is closed
            try:
                if fast_chain_time(now):
                    time.sleep(fast_chain_lap(key, now, stats))
                    continue
                _job = slow_pass_job(now)
                if _job:
                    _r = slow_pass_turn(key, _job, now, stats)
                    time.sleep(60.0 if _r == "429" else SLOW_PASS_GAP_S)
                    continue
            except Exception as exc:   # this thread must never die: the 4 chains would stop for the day
                stats["last"] = "pace: %s" % type(exc).__name__
                time.sleep(SLOW_PASS_GAP_S)
                continue
        fx = oi_focus(now, names)
        _ord = [x for x in (BOX_STATE.get("order_names") or []) if x in names]
        if _ord:   # B317 order mode: the open order's chain every turn (about every 3-4 s), the round robin only in between
            _turn = int(now // OI_CALL_GAP_S)
            if _turn % 4 == 0:   # B362: the open order's chain only every 4th turn (~13 s; was every turn), the viewed chain on odd turns (B358), the round robin in between
                fx = _ord[(_turn // 4) % len(_ord)]
            elif not (fx and fx not in _ord and _turn % 2 == 1):
                fx = None
            BOX_STATE["oi_focus_turn"] = True
        if not fx and market_flow and not data_quiet(now):   # B617 (owner 18 Dec): no priority chain picks after the close (they skipped quiet_skip and ran till 18:58)   # B406: the open trades' and the shortlist's chains first (refreshed when older than 30 s / 120 s), then the round robin
            try:
                _po, _pp = market_flow.read_priority(PRIORITY_FILE, now)
                _pb = market_flow.read_batch(PRIORITY_FILE, now)   # B442
                _last = {k: (v or {}).get("t") for k, v in BOX_STATE["chains"].items()}
                _want = list(market_flow.read_want(WANT_FILE, now))   # B553: a name the bot is about to enter gets its chain first (when > 20 s old)
                _lv = set()
                if hasattr(market_flow, "read_live_oi") and market_flow.live_o_on(OUT_FILE.parent):   # B572: a name with a fresh live O needs its chain only as a check, about every 2 min
                    _lv = set(market_flow.read_live_oi(str(OUT_FILE.parent / market_flow.LIVE_OI_FILE), now))
                _t2 = tier2_names(_po, _pp, names)   # B603 item 8: tier 2 chains every ~40 s even when the name has a live O
                BOX_STATE["tier2"] = _t2
                _d = (market_flow.due([x for x in _want if x in names and x not in _lv], _last, now, 20, 1)
                      or market_flow.due([x for x in _po if x in names and x not in _lv], _last, now, 15, 1)
                      or market_flow.due(_t2, _last, now, OI_TIER2_DUE_S, 1)
                      or market_flow.due([x for x in _pp if x in names and x not in _lv], _last, now, OI_POOL_DUE_S, 1)   # B553: open trades 30 -> 15 s, shortlist 90 -> 60 s (B564: 45 s)
                      or market_flow.due([x for x in _pb if x in names], _last, now, 90, 1)
                      or market_flow.due([x for x in names if x in _lv], _last, now, 120, 1))
                if _d:
                    fx = _d[0]
                    BOX_STATE["oi_focus_turn"] = True
            except Exception:
                pass
        picked_focus = bool(fx) and bool(BOX_STATE.get("oi_focus_turn"))
        if picked_focus:   # B310: every other call goes to the chain a phone is viewing; the round-robin still advances on the other turns
            name = fx
            if quiet_skip((BOX_STATE["chains"].get(name) or {}).get("t"), now):   # B617: after the close a phone-viewed chain that is already final is not fetched again
                BOX_STATE["oi_focus_turn"] = False
                time.sleep(1)
                continue
            # B564: up to OI_FOCUS_RUN priority turns in a row (open trades + the 11 shortlisted names first), then one round-robin turn
            BOX_STATE["oi_focus_run"] = BOX_STATE.get("oi_focus_run", 0) + 1
            BOX_STATE["oi_focus_turn"] = BOX_STATE["oi_focus_run"] < OI_FOCUS_RUN
        else:
            name = names[BOX_STATE["oi_cursor"] % n]
            BOX_STATE["oi_cursor"] = (BOX_STATE["oi_cursor"] + 1) % n
            BOX_STATE["oi_focus_turn"] = True
            BOX_STATE["oi_focus_run"] = 0
            if quiet_skip((BOX_STATE["chains"].get(name) or {}).get("t"), now):   # B553: market closed and this chain is already the final one
                BOX_STATE["oi_quiet"] = BOX_STATE.get("oi_quiet", 0) + 1
                time.sleep(60 if BOX_STATE["oi_quiet"] >= n else 1)   # a whole lap with nothing to fetch: look again in a minute
                continue
            BOX_STATE["oi_quiet"] = 0
        _res = chain_turn(key, name, now, stats, gap_s=OI_CALL_GAP_S)
        if _res in ("429", "wait"):   # shared Dhan limit (phones, index lane): retry the same name after a longer pause
            if not picked_focus:
                BOX_STATE["oi_cursor"] = (BOX_STATE["oi_cursor"] - 1) % n
            time.sleep(OI_BACKOFF_S if not picked_focus else 8)   # B368: a refused turn for the chain a phone is VIEWING retries in 8 s (the gateway refuses locally during its own cooldown, no extra Dhan hit) - 31 s per refusal kept the viewed chain 260 s old
        if BOX_STATE["oi_cursor"] % 8 == 0:
            stock_state_save()
            chains_save()
        _mo = bool((BOX_STATE.get("last_out") or {}).get("market_open")) or in_session(time.time())   # B556: the fast gap from 09:14, even when the minute cycle's copy is stale
        time.sleep(OI_STEADY_GAP_S if PACE_ON else OI_CALL_GAP_S if (_ord or _mo or len(BOX_STATE["oi"]) < OI_STEADY_COUNT) else OI_STEADY_GAP_S)   # B317: order mode keeps the fast gap; B442: market hours too (shortlist + batch chains every ~90 s)


def candles_save():
    """B268: two sessions of 1m candles for every name in ONE compressed file; the phone reads it once, then only deltas."""
    if not BOX_STATE["bars"]:
        return   # B273: never overwrite the stored candles with an empty set (e.g. right after a restart)
    try:
        import gzip
        payload = {"v": 1, "at": int(time.time()), "interval": 1,
                   "bars": {k: v[-CANDLE_KEEP_BARS:] for k, v in BOX_STATE["bars"].items()}}
        data = gzip.compress(json.dumps(payload, separators=(",", ":")).encode("utf-8"), 6)
        if len(data) < 4_000_000:
            tmp = CANDLES_FILE.with_suffix(".tmp")
            tmp.write_bytes(data)
            os.replace(str(tmp), str(CANDLES_FILE))
    except Exception:
        pass


def candles_load():
    """B273: after a restart start from the stored candles, so the box table and the Scanner never go empty while the first pass runs."""
    try:
        import gzip
        data = json.loads(gzip.decompress(CANDLES_FILE.read_bytes()))
        now = time.time()
        for name, bars in (data.get("bars") or {}).items():
            if isinstance(bars, list) and bars and name not in BOX_STATE["bars"] and (name in STOCK_ROSTER or name in SYMBOLS):   # B604: removed shares drop out of the box table
                BOX_STATE["bars"][name] = [list(b[:6]) for b in bars[-CANDLE_KEEP_BARS:]]
                if box_table is not None:
                    BOX_STATE["rows"][name] = box_table.build_row(bars, now)
    except Exception:
        pass


def ram_hist_sample(now, proc="/proc"):
    """B576: one RAM sample: available / swap used (MB), the biggest gateway process, its parent-most pid, this runner's size and pid."""
    mi = {}
    try:
        for ln in open(proc + "/meminfo", encoding="utf-8"):
            k, _, v = ln.partition(":")
            mi[k] = int(v.split()[0]) // 1024
    except (OSError, ValueError):
        return None
    gw, gp, gpid, grss = 0, 0, {}, {}
    try:
        for d in os.listdir(proc):
            if not d.isdigit():
                continue
            try:
                cmd = open("%s/%s/cmdline" % (proc, d), "rb").read().replace(b"\0", b" ")
                if b"clone_v2_gateway" not in cmd:
                    continue
                st = open("%s/%s/status" % (proc, d), encoding="utf-8").read()
                rss = int([x for x in st.splitlines() if x.startswith("VmRSS:")][0].split()[1]) // 1024
                ppid = int([x for x in st.splitlines() if x.startswith("PPid:")][0].split()[1])
                gpid[int(d)] = ppid
                grss[int(d)] = rss
                gw = max(gw, rss)
            except (OSError, ValueError, IndexError):
                continue
    except OSError:
        pass
    gp = next((p for p, pp in sorted(gpid.items()) if pp not in gpid), 0)
    gm = grss.get(gp, 0)   # B577: the gateway itself (parent-most pid) vs its report children (forks share the parent's pages, so their RSS looks as big)
    gc = max([v for k, v in grss.items() if k != gp] or [0])
    rn = 0
    try:
        rn = int([x for x in open(proc + "/self/status", encoding="utf-8").read().splitlines() if x.startswith("VmRSS:")][0].split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    row = {"t": int(now), "av": mi.get("MemAvailable", 0), "sw": mi.get("SwapTotal", 0) - mi.get("SwapFree", 0), "gw": gw, "gm": gm, "gc": gc, "gp": gp, "rn": rn, "rp": os.getpid()}
    try:   # B594: kernel OOM kills so far (a jump between two samples = the kernel killed a process for RAM)
        for ln in open(proc + "/vmstat", encoding="utf-8"):
            if ln.startswith("oom_kill "):
                row["ok"] = int(ln.split()[1])
                break
    except (OSError, ValueError, IndexError):
        pass
    try:   # B598 (owner 16 Dec): index chain ages during market hours (report CH|बाज़ार max)
        _d = datetime.fromtimestamp(now, IST)
        if _d.weekday() < 5 and 555 <= _d.hour * 60 + _d.minute <= 930:
            row["ch"] = [int(now - c["t"]) if isinstance(c, dict) and type(c.get("t")) in (int, float) else None
                         for c in (BOX_STATE["chains"].get(n) for n in ("NIFTY", "BANKNIFTY", "SENSEX"))]
    except Exception:
        pass
    for key, unit in (("gq", "botking-clone-v2.service"), ("rq", "botking-clone-signal-runner.service")):   # B594: real RAM of each service incl. children (cgroup)
        for f in ("/sys/fs/cgroup/system.slice/%s/memory.current" % unit, "/sys/fs/cgroup/memory/system.slice/%s/memory.usage_in_bytes" % unit):
            try:
                row[key] = int(open(f).read().strip()) // 1048576
                break
            except (OSError, ValueError):
                continue
    return row


def ram_hist_loop():
    """B576 (owner 15 Dec): every 5 minutes one line in ram-hist.jsonl (kept to ~3 days) - the report shows today's minimum free RAM, swap, process sizes and restarts."""
    path = OUT_FILE.parent / "ram-hist.jsonl"
    while True:
        try:
            r = ram_hist_sample(time.time())
            if r:
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(r, separators=(",", ":")) + "\n")
                if path.stat().st_size > 400000:
                    keep = path.read_text(encoding="utf-8").splitlines()[-900:]
                    atomic_write(path, "\n".join(keep) + "\n")
        except Exception:
            pass
        time.sleep(300)


def daily_file_names():
    """B563: names present in the daily file (0 when missing)."""
    try:
        return set((json.loads(DAILY_FILE.read_text(encoding="utf-8")).get("bars") or {}).keys())
    except Exception:
        return set()


def daily_collect(names, old, fetch, sleep=time.sleep, passes=4, pause=20.0):
    """B563 (owner 14 Dec, report: daily candles for only 21 of 54 names -> 33 names "इतिहास कम" all day): a name that fails (429) is retried in later passes
    and, if it still fails, keeps its bars from the previous file instead of being dropped. `fetch(name)` returns bars or None."""
    got = {n: v for n, v in (old or {}).items() if n in names and v}
    fresh = set()
    todo = list(names)
    for k in range(passes):
        nxt = []
        for name in todo:
            try:
                bars = fetch(name)
            except Exception:
                bars = None
            if bars:
                got[name] = [list(b[:6]) for b in bars[-DAILY_KEEP:]]
                fresh.add(name)
            else:
                nxt.append(name)
        todo = nxt
        if not todo:
            break
        sleep(pause * (k + 1))
    return got, fresh, todo


def daily_evening_due(now, mtime):
    """B667: one more read of the daily candles after 19:00 on a trading day (the file's 12-hour clock left it a day behind every evening)."""
    d = datetime.fromtimestamp(now, IST)
    if regular_equity_day is None or not regular_equity_day(d) or d.hour < 19:
        return False
    return mtime < d.replace(hour=19, minute=0, second=0, microsecond=0).timestamp()


def daily_fetch_loop(key):
    """B274: daily candles (last ~45 sessions) for every name, refreshed about twice a day, for the trade advisor (5/10/30-day ranges and trend).
    B563: failed names are retried and keep their older bars; the file counts as fresh only when (nearly) every name is in it."""
    names = list(SYMBOLS) + list(STOCK_ROSTER)
    while True:
        try:
            age_ok = DAILY_FILE.exists() and time.time() - DAILY_FILE.stat().st_mtime < 12 * 3600
        except OSError:
            age_ok = False
        try:
            if age_ok and daily_evening_due(time.time(), DAILY_FILE.stat().st_mtime):   # B667
                age_ok = False
        except OSError:
            pass
        have = daily_file_names()
        # B586 S7: in market hours a file that already has (nearly) every name is never refetched (one Dhan call per name at the open
        # competed with the candle lane); the twice-a-day refresh runs outside the session.
        fresh = (age_ok or (in_session(time.time()) and DAILY_FILE.exists())) and len(have & set(names)) >= int(0.9 * len(names))
        if not fresh:
            today = datetime.fromtimestamp(time.time(), IST).date()
            lo = (today - timedelta(days=75)).isoformat()
            try:
                old = json.loads(DAILY_FILE.read_text(encoding="utf-8")).get("bars") or {}
            except Exception:
                old = {}

            def _fetch(name):
                try:
                    resp = with_integrity(post("/clone-v2/market/daily", {"symbol": name, "interval": 1, "from_date": lo,
                                                                         "to_date": today.isoformat()}, key))
                    return resp.get("bars") or None
                except urllib.error.HTTPError as exc:
                    if exc.code == 429:
                        time.sleep(OI_BACKOFF_S)
                    return None
                except Exception:
                    return None

            got, got_new, missing = daily_collect(names, old, _fetch)
            if len(got) >= 10 and got_new:   # never replace a good file with a nearly empty one
                atomic_write(DAILY_FILE, json.dumps({"v": 1, "at": int(time.time()), "bars": got}, separators=(",", ":")) + "\n")
        time.sleep(1800 if fresh else 600)


def morning_ready_loop(key):
    """B667 (owner 23 Dec): from 19:10 the frozen list for the next morning's 09:31 version (morning_pick.EveningJob). No Dhan call in market hours;
    the only calls are the past 1-minute candles of a name with fewer than 20 days of history, 6 s apart, in the evening."""
    def fetch(name, lo, hi):
        return with_integrity(post("/clone-v2/market/candles", {"symbol": name, "interval": 1, "from_date": lo, "to_date": hi}, key, timeout=40)).get("bars") or []

    def contracts():
        return json.loads(CONTRACT_FILE.read_text(encoding="utf-8")).get("contracts") or {}

    def daily():
        return json.loads(DAILY_FILE.read_text(encoding="utf-8")).get("bars") or {}
    job = morning_pick.EveningJob(str(OUT_FILE.parent), list(STOCK_ROSTER), {
        "bars": lambda: BOX_STATE["bars"], "daily": daily, "chains": lambda: BOX_STATE["chains"], "contracts": contracts, "fetch": fetch, "history": HISTORY,
        "is_day": regular_equity_day, "next_day": next_trading_day})
    while True:
        try:
            job.turn(time.time())
            now = time.time()
            if night_five is not None:   # B712: right after it, tomorrow's five names for the main bot
                doc = night_five.evening(str(OUT_FILE.parent), now, job.days_for(now), list(SYMBOLS) + list(STOCK_ROSTER), morning_pick.read_json(str(OUT_FILE.parent / morning_pick.READY_FILE)))
                if doc:
                    print("NIGHT_FIVE for %s data %s | %s | measured %d fit %d of %d" % (doc["for"], doc["data"], " ".join(doc["names"]) or doc["why"], doc["n"][1], doc["n"][2], doc["n"][0]), flush=True)
        except Exception as exc:
            print("MORNING_LIST failed:", type(exc).__name__, exc, flush=True)
        time.sleep(60)


MOVE_FILE = Path(os.environ.get("BOTKING_MOVE_OUT", str(OUT_FILE.parent / "move-study.json")))


def move_study_loop(key):
    """B305: nightly (after 16:00 IST) 1-minute bars of ~25 sessions -> pullback/swing statistics. Display/learning only."""
    import move_study as ms
    while True:
        try:
            now = time.time()
            ist = datetime.fromtimestamp(now, IST)
            if (ist.hour, ist.minute) >= (16, 0) and ist.weekday() < 5 and ms.due(str(MOVE_FILE), now):
                old = {n: r for n, r in (ms.load(str(MOVE_FILE)).get("symbols", {}) or {}).items() if n in STOCK_ROSTER or n in SYMBOLS}   # B604
                roster = list(STOCK_ROSTER)
                k = ist.timetuple().tm_yday
                names = list(SYMBOLS) + [roster[(k * 4 + i) % len(roster)] for i in range(4)] if roster else list(SYMBOLS)

                def fetch(lo, hi, sym):
                    return with_integrity(post("/clone-v2/market/candles", {"symbol": sym, "interval": 1, "from_date": lo,
                                                                            "to_date": hi}, key, timeout=40)).get("bars") or []
                doc = ms.run(fetch, names)
                old.update({n: r for n, r in doc["symbols"].items() if r.get("slots")})
                doc["symbols"] = old
                atomic_write(MOVE_FILE, json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n")
        except Exception:
            pass
        time.sleep(1800)


SIM_FILE = OUT_FILE.parent / "sim-latest.json"


SIM_CODE_FILES = ("sim_bot.py", "auto_bot.py", "trade_advisor.py", "box_table.py", "scanner_engine.py", "market_flow.py", "server_paper_positions.py")


def sim_code_ver():
    """B460: fingerprint of the code the simulator replays - a new deployed bot version makes the simulator due again at once (no waiting for tomorrow)."""
    import hashlib
    here = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.sha1()
    for f in SIM_CODE_FILES:
        try:
            h.update(open(os.path.join(here, f), "rb").read())
        except OSError:
            pass
    return h.hexdigest()[:10]


def sim_due(now, last_at, last_ver=None, ver=None):
    """B439/B460: the simulator runs outside market hours (after 16:15 or before 08:00 IST, weekends too) when the last run is 20 h+ old,
    OR when the bot code changed since the last run (then at least 30 minutes after the previous run)."""
    ist = datetime.fromtimestamp(now, IST)
    hm = ist.hour * 60 + ist.minute
    quiet = ist.weekday() >= 5 or hm >= 16 * 60 + 15 or hm < 8 * 60
    if not quiet:
        return False
    if (now - (last_at or 0)) >= 20 * 3600:
        return True
    return bool(ver and last_ver != ver and (now - (last_at or 0)) >= 30 * 60)


def _in_market_hours():
    n = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    return n.weekday() < 5 and 8 * 60 + 45 <= n.hour * 60 + n.minute < 16 * 60 + 15


def _mem_avail_mb():
    try:
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemAvailable:"):
                return int(ln.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    return 9999


SIM_MIN_FREE_MB = 150   # B465: below this the simulator is stopped so the gateway / report never hang (HTTP 504)


def _run_sim(cmd, env, timeout):
    """B465/B469: run one simulator process at nice 19; kill it if free memory falls under SIM_MIN_FREE_MB. Why it ended is written to sim-stderr.log."""
    import subprocess
    log = SIM_FILE.with_name("sim-stderr.log")
    try:
        fh = open(str(log), "ab")
    except OSError:
        fh = subprocess.DEVNULL
    tag = ("noflow" if env.get("BOTKING_SIM_NOFLOW") else "evgate" if env.get("BOTKING_SIM_EVGATE") else "main")
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=fh, preexec_fn=lambda: os.nice(19))
    t0 = time.time()
    why = None
    while p.poll() is None:
        time.sleep(5)
        if _mem_avail_mb() < SIM_MIN_FREE_MB:
            why = "KILLED_LOW_MEMORY (%d MB free)" % _mem_avail_mb()
        elif time.time() - t0 > timeout:
            why = "KILLED_TIMEOUT"
        if why:
            p.kill()
            p.wait()
            break
    try:
        if fh is not subprocess.DEVNULL:
            fh.write(("\n[%s] %s run: exit=%s after %d s%s\n" % (time.strftime("%d %b %H:%M:%S", time.gmtime(time.time() + 19800)), tag, p.returncode,
                                                               time.time() - t0, (" " + why) if why else "")).encode("utf-8"))
            fh.close()
            if log.stat().st_size > 60000:   # keep only the end
                data = log.read_bytes()[-30000:]
                log.write_bytes(data)
    except OSError:
        pass
    return why is None and p.returncode == 0


def sim_loop():
    """B439: nightly simulator (sim_bot.py): the last 25 days replayed minute by minute through the real auto-bot + paper engine,
    in a separate low-priority process (paper only; never touches the live paper book)."""
    import subprocess
    while True:
        try:
            try:
                _doc = json.loads(SIM_FILE.read_text(encoding="utf-8"))
                last, last_ver = _doc.get("at"), (None if _doc.get("partial") else _doc.get("ver"))   # a run cut short by the market is run again
            except (OSError, ValueError, AttributeError):
                last, last_ver = None, None
            _ver = sim_code_ver()
            if _mem_avail_mb() >= SIM_MIN_FREE_MB + 100 and sim_due(time.time(), last, last_ver, _ver):
                atomic_write(SIM_FILE.with_name("sim-running.json"), json.dumps({"started": int(time.time())}) + "\n")   # B443: the report says it is running
                here = os.path.dirname(os.path.abspath(__file__))
                env = dict(os.environ, PYTHONPATH=here, BOTKING_SIM_VER=_ver)
                _run_sim([sys.executable, os.path.join(here, "sim_bot.py"), "--days", "25"], env, 4 * 3600)
                try:   # B449: A/B — same 25 days with the money-flow exit switched off, own result file (never touches sim-latest.json)
                    ab = SIM_FILE.with_name("sim-noflow.json")
                    if not _in_market_hours():
                        _run_sim([sys.executable, os.path.join(here, "sim_bot.py"), "--days", "25", "--offline", str(SIM_FILE.parent / "sim-data")],
                                 dict(env, BOTKING_SIM_NOFLOW="1", BOTKING_SIM_OUT=str(ab)), 3 * 3600)
                except Exception:
                    pass
                try:   # B453: third run - skip trades whose own expected value (after cost) is negative
                    if not _in_market_hours():
                        _run_sim([sys.executable, os.path.join(here, "sim_bot.py"), "--days", "25", "--offline", str(SIM_FILE.parent / "sim-data")],
                                 dict(env, BOTKING_SIM_EVGATE="1", BOTKING_SIM_OUT=str(SIM_FILE.with_name("sim-evgate.json"))), 3 * 3600)
                except Exception:
                    pass
                if not SIM_FILE.exists() or (time.time() - (json.loads(SIM_FILE.read_text(encoding="utf-8")).get("at") or 0)) > 3600:
                    atomic_write(SIM_FILE, json.dumps({"v": 1, "at": int(time.time()), "failed": True}) + "\n")   # never retry in a tight loop
        except Exception:
            pass
        time.sleep(600)


TELEGRAM_FILE = Path(os.environ.get("BOTKING_TELEGRAM_CFG", str(OUT_FILE.parent / "telegram.json")))
TELEGRAM_STATE = {"last_at": 0.0, "last_ev": 0.0, "fails": 0, "last_err": ""}


def gateway_get(path, key, timeout=10):
    req = urllib.request.Request(GATEWAY + path, headers={"X-BotKing-Key": key, "X-BotKing-Lane": "server"})   # B603: the runner, not a phone
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read(2_000_000))


def telegram_note(ok, why):
    TELEGRAM_STATE["fails"] = 0 if ok else TELEGRAM_STATE["fails"] + 1
    TELEGRAM_STATE["last_err"] = why
    try:
        atomic_write(TELEGRAM_FILE.with_name("telegram-status.json"),
                     json.dumps({"at": int(time.time()), "ok": bool(ok), "err": why}) + "\n")
    except Exception:
        pass


def telegram_loop(key):
    """B305: market line every N seconds while the market is open + an instant note when a paper trade closes. Needs the private
    telegram.json (made by ops/install_telegram_20261130.sh); without it this loop just idles."""
    if os.environ.get("BOTKING_TELEGRAM", "0") != "1":   # B490 (owner 09 Dec): the Telegram message function is removed (it was for listening while driving); BOTKING_TELEGRAM=1 would bring it back
        return
    import telegram_alerts as ta
    # B310: the last closed trade already told about is kept in a file, so a runner restart no longer loses a close message
    ev_file = TELEGRAM_FILE.with_name("telegram-last-event.json")
    try:
        TELEGRAM_STATE["last_ev"] = float(json.loads(ev_file.read_text(encoding="utf-8")).get("t"))
    except Exception:
        TELEGRAM_STATE["last_ev"] = time.time()
    while True:
        time.sleep(2)
        try:
            cfg = ta.load_cfg(str(TELEGRAM_FILE))
            if not cfg or not cfg["on"]:
                time.sleep(10)
                continue
            now = time.time()
            TELEGRAM_STATE["off"], texts = ta.poll_commands(cfg, TELEGRAM_STATE.get("off", 0))
            for tx in texts:   # B305: /stop /start /30 /60 /120 /status typed to the bot
                reply = ta.handle_text(str(TELEGRAM_FILE), tx)
                if reply:
                    telegram_note(*ta.send(cfg, reply))
            cfg = ta.load_cfg(str(TELEGRAM_FILE)) or cfg
            if not cfg["on"]:
                continue
            if TELEGRAM_STATE["fails"] >= 5:   # Telegram/network refuses: back off a minute instead of hammering
                time.sleep(60); TELEGRAM_STATE["fails"] = 0
            try:
                evs = gateway_get("/clone-v2/paper/events?since=%s" % TELEGRAM_STATE["last_ev"], key).get("events") or []
            except Exception as exc:
                evs = []
                TELEGRAM_STATE["last_err"] = "events:" + type(exc).__name__   # B310: no longer silent
            for ev in evs:
                txt = ta.event_text(ev)
                try:   # B312: add WHY (from the trade review) to the close message; never blocks the message
                    rv = (gateway_get("/clone-v2/paper/review?id=%s" % ev.get("id"), key).get("reviews") or [None])[0]
                    if txt and rv:
                        import trade_review as _tr
                        txt += "\n" + _tr.text_line(rv)
                except Exception:
                    pass
                sent_ok = True
                if txt:
                    ok_, why_ = ta.send(cfg, txt)
                    telegram_note(ok_, why_)
                    sent_ok = bool(ok_)
                if not sent_ok:
                    break   # keep it and try the same close again next round (never skipped)
                TELEGRAM_STATE["last_ev"] = max(TELEGRAM_STATE["last_ev"], float(ev.get("closed_at") or 0))
                try:
                    atomic_write(ev_file, json.dumps({"t": TELEGRAM_STATE["last_ev"]}) + "\n")
                except Exception:
                    pass
            if in_session(now) and now - TELEGRAM_STATE["last_at"] >= cfg["interval_s"]:
                # B310 (owner 11:25): ONLY while a trade is running — its price and profit/loss every interval. Nothing is sent
                # when no trade runs (no repeated "no trade"/"closed" lines); a close is told once by the event above.
                try:
                    lines = ta.open_trades_lines(gateway_get("/clone-v2/paper/book", key))
                except Exception as exc:
                    lines = []
                    TELEGRAM_STATE["last_err"] = "book:" + type(exc).__name__
                if lines:
                    quotes = json.loads(QUOTES_FILE.read_text(encoding="utf-8"))
                    if quotes.get("market_open"):
                        t_ = time.strftime("%H:%M:%S", time.gmtime(now + 19800))
                        telegram_note(*ta.send(cfg, "सौदा चल रहा • " + t_ + "\n" + "\n".join(lines)))
                TELEGRAM_STATE["last_at"] = now
        except Exception as exc:
            TELEGRAM_STATE["last_err"] = type(exc).__name__
            time.sleep(10)


TICK_API_CHECK_S = int(os.environ.get("BOTKING_TICK_API_CHECK_S", "900"))   # B564: the Data API is still asked per name for check + gap fill; B586 S4: every 15 min (was 5) while live-tick candles cover the newest minutes
_API_RAW = {}   # name -> the last API candles (4 days, 5 around a holiday), the base the tick candles are added to


def tick_candles_use(name, tbars, now):
    """B564: when the last API fetch is under 5 minutes old and the live-tick candles reach the last closed minute,
    rebuild the name's row from API + tick candles and skip the Data-API call. Any doubt -> False (API as before)."""
    try:
        c_t = (BOX_STATE.get("c_t") or {}).get(name)
        base = _API_RAW.get(name)
        if not tbars or not base or c_t is None or now - c_t >= TICK_API_CHECK_S:
            return False
        merged = market_flow.merge_tick_bars(base, tbars, now)
        if not merged:
            return False
        BOX_STATE["rows"][name] = box_table.build_row(merged, now)
        BOX_STATE["bars"][name] = merged[-CANDLE_KEEP_BARS:]
        BOX_STATE.setdefault("tick_n", {})[name] = now
        return True
    except Exception:
        return False


def box_fetch_loop(key):
    """B268: every name's 1m candles in their own thread (Dhan Data API: 5/s, we use about 3/s at most), so the table and
    the candle store stay about a minute fresh without delaying the minute cycle."""
    names = list(SYMBOLS) + list(STOCK_ROSTER)
    sweep = 0
    while True:
        started = time.time()
        _w = stage_wait(started, "candles")   # B586 S6
        if _w:
            time.sleep(min(_w, 30))
            continue
        sweep += 1
        today_iso = datetime.fromtimestamp(started, IST).date().isoformat()
        lo = candle_from(started)
        _open_now = bool((BOX_STATE.get("last_out") or {}).get("market_open"))
        _tier_a = set(SYMBOLS)   # B422 tiers: A = indices + names with an open/waiting trade + the bot's shortlist (candles every sweep); B = the other shares (every 6th sweep, only for ranking)
        if market_flow:
            try:
                _to, _tp = market_flow.read_priority(PRIORITY_FILE, started)
                _tier_a |= set(_to) | set(_tp) | set(market_flow.read_batch(PRIORITY_FILE, started))   # B442: + the batch the bot compares next
            except Exception:
                pass
        BOX_STATE["tier_a"] = sorted(_tier_a)
        _tick = {}   # B564: 1-minute candles the gateway builds from live ticks (empty when the feed is down)
        if _open_now and market_flow and hasattr(market_flow, "read_tick_bars"):
            try:
                _tick = market_flow.read_tick_bars(PRIORITY_FILE.parent / market_flow.TICK_BARS_FILE, started)
            except Exception:
                _tick = {}
        _order = [n for n in names if n in _tier_a] + [n for n in names if n not in _tier_a]   # B437: the names that matter (open/waiting trades, shortlist, indices) are fetched FIRST in every sweep
        for i, name in enumerate(_order):
            now = time.time()
            if _open_now and name not in _tier_a and sweep % 12 != 0:   # B442: the batches cover the other shares now; a full sweep only as a safety net
                continue   # B325 -> B422: shares outside tier A get candles every 6th sweep while the market is open (was every 2nd): fewer Dhan Data-API calls, the names that matter stay fresh
            if quiet_skip(BOX_STATE.setdefault("c_t", {}).get(name), now):   # B553: market closed and this name already has the final candles
                continue
            if tick_candles_use(name, _tick.get(name), now):   # B564: ticks cover the newest minutes; the Data API only every 5 minutes
                continue
            for _try in (0, 1):   # B437: a refused name is retried once after the short cooldown (it used to stay old for the rest of the sweep)
                try:
                    resp = with_integrity(post("/clone-v2/market/candles", {
                        "symbol": name, "interval": 1, "from_date": lo, "to_date": today_iso}, key))
                    raw = resp.get("bars") or []
                    if raw:
                        _API_RAW[name] = [list(b[:6]) for b in raw]
                        BOX_STATE["rows"][name] = box_table.build_row(raw, now)
                        BOX_STATE["bars"][name] = [list(b[:6]) for b in raw[-CANDLE_KEEP_BARS:]]
                        BOX_STATE.setdefault("c_t", {})[name] = now   # B553: candle fetch time (quiet skip + report age)
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code == 429:
                        time.sleep(OI_BACKOFF_S)
                        continue
                    break
                except Exception:
                    break   # one name failing never stops the pass
            if i % 9 == 8:
                box_publish(time.time())
        box_publish(time.time())
        _sw = BOX_STATE.setdefault("sweeps", collections.deque(maxlen=60)); _sw.append(round(time.time() - started, 1))   # B437: how long each sweep took (report)
        candles_save()
        try:
            scanner_publish(time.time())
        except Exception:
            pass
        market_open = bool((BOX_STATE.get("last_out") or {}).get("market_open"))
        time.sleep(2 if (market_open or in_session(time.time())) else closed_sleep(time.time(), 300))   # B554: the clock also counts (the minute cycle's open flag can lag the 09:15 open)


def box_refresh(key, now, today_iso, market_open, out):
    """B261/B268: called once per minute cycle. The cycle's fresh index leans are handed to the table; candles for every
    name are fetched by box_fetch_loop (own thread), so this call does no network work."""
    if box_table is None:
        return None
    BOX_STATE["last_out"] = out
    return box_publish(now)


def news_tone(nw):
    """B268: one colour word for the phone: GOOD (green), BAD (red), NEUTRAL (yellow; also when there is no direction)."""
    if isinstance(nw, dict) and type(nw.get("bullish")) in (int, float):
        if nw["bullish"] >= 60:
            return "GOOD"
        if nw["bullish"] <= 40:
            return "BAD"
    return "NEUTRAL"


def _copy(d):
    """B277: several threads write these dicts; copy with a retry so a publish never dies on 'changed size during iteration'."""
    for _ in range(5):
        try:
            return dict(d)
        except RuntimeError:
            time.sleep(0.01)
    return {}


def chain_for_record(name, now):
    """B662: the money recorder gets a chain only while it is current; before, a share's chain of an earlier hour or day was written as this minute's."""
    c = BOX_STATE["chains"].get(name)
    return c if isinstance(c, dict) and type(c.get("t")) in (int, float) and now - c["t"] <= 600 else None


GRP_FILE = OUT_FILE.parent / "grp-ages.json"


def group_ages(now, rows):
    """B662: once a minute in the session, the real age (s) of the data of both groups: [HH:MM, oldest chain / O / F of the 4, middle O age + names with O,
    middle F age + names with F of the 35]. The report's GP line shows now, the usual and the worst of the day. Never raises."""
    try:
        if not in_session(now) or now - BOX_STATE.get("grp_t", 0) < 60:
            return
        BOX_STATE["grp_t"] = now
        day = datetime.fromtimestamp(now, IST).date().isoformat()
        g = BOX_STATE.get("grp")
        if g is None:
            try:
                g = json.loads(GRP_FILE.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                g = {}
        if g.get("day") != day:
            g = {"day": day, "s": []}
        BOX_STATE["grp"] = g
        fast = [n for n in rows if n not in SLOW_NAMES and (n in SYMBOLS or n in CHAIN_STOCKS)]

        def box_age(n, b):
            t = (rows[n].get(b) or {}).get("t") if isinstance(rows[n].get(b), dict) else None
            return int(max(0, now - t)) if type(t) in (int, float) and t >= session_start(now) else None

        def worst(v):
            return None if not v or None in v else max(v)

        def mid(v):
            v = sorted(x for x in v if x is not None)
            return [v[len(v) // 2] if v else None, len(v)]
        ch = [(BOX_STATE["chains"].get(n) or {}).get("t") for n in fast]
        g["s"].append([datetime.fromtimestamp(now, IST).strftime("%H:%M"), worst([int(now - t) if t else None for t in ch]),
                       worst([box_age(n, "O") for n in fast]), worst([box_age(n, "F") for n in fast])]
                      + mid([box_age(n, "O") for n in rows if n in SLOW_NAMES]) + mid([box_age(n, "F") for n in rows if n in SLOW_NAMES]))
        del g["s"][:-400]
        atomic_write(GRP_FILE, json.dumps(g, separators=(",", ":")))
    except Exception:
        pass


def box_publish(now):
    """Assemble the one-call table from the rows, share leans and the last cycle's index leans."""
    if box_table is None:
        return None
    out = BOX_STATE.get("last_out") or {}
    market_open = bool(out.get("market_open"))
    stats = BOX_STATE.setdefault("oi_stats", {"ok": 0, "fail": 0, "none": 0, "last": ""})
    if market_flow is not None and not data_quiet(now):   # B553: live futures -> F for every name with a seconds-old WebSocket sample
        try:
            _lvf = market_flow.read_live(str(OUT_FILE.parent / market_flow.LIVE_FILE_NAME), now)
            BOX_STATE["live_n"] = len(_lvf)
            for _n, _s in _lvf.items():
                if _n in SLOW_NAMES and now - ((STOCK_STATE["fut"].get(_n) or {}).get("t") or 0) < 55:
                    continue   # B662: a slow share's F once a minute
                if _n in STOCK_ROSTER or _n in SYMBOLS:   # B662: the indices' F from the live future too (was the 5-minute candle turn only)
                    fut_live_update(_n, _s, now)
        except Exception:
            pass
    futs = _copy(STOCK_STATE["fut"])
    for _k, _v in (out.get("fut_lean") or {}).items():   # B553: the minute cycle's copy may be older than a live update - the newer row wins
        _o = futs.get(_k)
        if not (isinstance(_o, dict) and isinstance(_v, dict) and type(_o.get("t")) in (int, float) and type(_v.get("t")) in (int, float) and _o["t"] > _v["t"]):
            futs[_k] = _v
    news = _copy(STOCK_STATE["news"]) if NEWS_ON else {}
    if NEWS_ON:
        news.update(out.get("news_cue") or {})
    oi = _copy(BOX_STATE["oi"]); oi.update(out.get("oi_lean") or {})
    live_o = {}
    if market_flow is not None and window_oi_change is not None and in_session(now) and hasattr(market_flow, "read_live_oi"):
        try:   # B572 (owner 14 Dec, item 4): the O lean from the live options connection (seconds old); the chain lean stays as backup + check
            _lo_on = market_flow.live_o_on(OUT_FILE.parent)
            _cmp = BOX_STATE.get("lo_cmp")
            if _cmp is None:
                _cmp = BOX_STATE["lo_cmp"] = market_flow.LiveOCompare()
            _day = datetime.fromtimestamp(now, IST).date().isoformat()
            _rd = market_flow.read_live_oi(str(OUT_FILE.parent / market_flow.LIVE_OI_FILE), now)   # B581: rd = fresh entries read (n = those with a direction)
            for _n, _e in _rd.items():
                _sh, _why = window_oi_change(market_flow.live_o_metrics(_e))
                if not _sh:
                    continue
                live_o[_n] = {"bullish": _sh[0], "bearish": _sh[1], "expiry": _e.get("exp"), "t": _e["t"]}
                _c = oi.get(_n)
                if isinstance(_c, dict) and type(_c.get("t")) in (int, float) and abs(_e["t"] - _c["t"]) <= 60 and _c.get("expiry") == _e.get("exp"):
                    _cmp.add(_day, _n, _c["t"], _c.get("bullish"), _sh[0])
            if SLOW_NAMES:   # B662: the slow shares' live O (their own file, once a minute); a fast name is never taken from it
                _w35 = market_flow.read_json(str(OUT_FILE.parent / market_flow.LIVE_OI35_FILE))
                for _n, _e in market_flow.live_oi_rows(_w35, now, market_flow.LIVE_OI35_MAX_AGE_S).items():
                    if _n not in SLOW_NAMES or _n in live_o:
                        continue
                    _sh, _why = window_oi_change(market_flow.live_o_metrics(_e))
                    if _sh:
                        live_o[_n] = {"bullish": _sh[0], "bearish": _sh[1], "expiry": _e.get("exp"), "t": _e["t"]}
                    else:
                        BOX_STATE.setdefault("oi_why", {})[_n] = oi_why_code(_why)
                for _n, _c in (_w35.get("why") or {}).items():
                    BOX_STATE.setdefault("oi_why", {})[_n] = str(_c)
            BOX_STATE["lo_stat"] = {"on": _lo_on, "n": sum(1 for _n in live_o if _n not in SLOW_NAMES), "n35": sum(1 for _n in live_o if _n in SLOW_NAMES), "rd": len(_rd), "cmp_n": _cmp.n, "cmp_same": _cmp.same}
            if not _lo_on:
                live_o = {}
        except Exception as exc:
            live_o = {}
            BOX_STATE["lo_stat"] = {"err": type(exc).__name__}
    rows = {}
    for name in list(SYMBOLS) + list(STOCK_ROSTER):
        base = BOX_STATE["rows"].get(name)
        row = dict(base) if base else {"t": int(now), "bars": 0}
        if name in futs and type(futs[name].get("bullish")) in (int, float):
            row["F"] = {"b": futs[name]["bullish"], "s": futs[name]["bearish"],
                        "buildup": futs[name].get("buildup"), "day": futs[name].get("day"), "t": futs[name].get("t")}   # B553: t = when F was computed
        nw = news.get(name)
        if isinstance(nw, dict):
            if type(nw.get("bullish")) in (int, float):
                row["N"] = {"b": nw["bullish"], "s": nw["bearish"], "n": nw.get("n")}
            elif nw.get("n"):
                row["N"] = {"n": nw.get("n"), "dir": None}
            if isinstance(row.get("N"), dict) and nw.get("heads"):
                row["N"]["heads"] = nw["heads"]
        row["news_tone"] = news_tone(nw)   # B268: separate news colour (not a vote)
        o = oi.get(name)
        if (isinstance(o, dict) and in_session(now) and type(o.get("t")) in (int, float) and o["t"] < session_start(now)):
            o = None   # B557 (owner 14 Dec 09:54 report, O p90 16 h): an O lean from an earlier session is not shown or voted as today's
        if isinstance(o, dict) and type(o.get("bullish")) in (int, float):
            row["O"] = {"b": o["bullish"], "s": o["bearish"], "expiry": o.get("expiry"), "pcr": o.get("pcr"), "t": o.get("t")}
        lo = live_o.get(name)
        if lo:   # B572: live O wins while it is fresh; the chain's PCR stays; "src" says where the lean came from
            row["O"] = {"b": lo["bullish"], "s": lo["bearish"], "expiry": lo.get("expiry"), "pcr": (o or {}).get("pcr") if isinstance(o, dict) else None,
                        "t": lo["t"], "src": "live"}
        if not row.get("O") and o_flat(name, oi.get(name)):
            row["oeq"] = 1   # B728: display only - the phone says "O बराबर", not "no data"; no vote reads it
        rows[name] = row
    if market_open and market_flow is not None:   # B401: "where did the money go" recorder (shadow; never trades)
        try:
            _lv = market_flow.read_live(str(OUT_FILE.parent / market_flow.LIVE_FILE_NAME), now)   # B414: futures price+OI from the gateway's own quote call (seconds old)
            def _fut_of(n):
                s = _lv.get(n)
                if s and s.get("buildup"):
                    return {"buildup": s["buildup"], "oi_change_pct": s.get("fo"), "t": s["t"]}
                return futs.get(n)
            FLOW_REC.tick(now, list(SYMBOLS) + list(STOCK_ROSTER),
                          lambda n: float((BOX_STATE["bars"].get(n) or [[0, 0, 0, 0, 0]])[-1][4] or 0),
                          _fut_of, lambda n: chain_for_record(n, now), lambda n: (BOX_STATE["rows"].get(n) or {}).get("O"))
        except Exception:
            pass
    if (not market_open) and market_flow is not None and now - ARCHIVE_STATE["t"] > 600:   # B461: keep every finished day's recorder rows for the simulator
        ARCHIVE_STATE["t"] = now
        try:
            market_flow.archive_days(str(FLOW_FILE), str(OUT_FILE.parent / "flow-archive"), now)
        except Exception:
            pass
    table = box_table.assemble_table(rows, now, market_open, {"oi_stats": dict(stats), "missing": {b: [k for k in rows if not rows[k].get(b)] for b in ("TCMFNO" if NEWS_ON else "TCMFO")},
                                                    "news_n_only": [k for k in rows if isinstance(rows[k].get("N"), dict) and "b" not in rows[k]["N"]],
                                                    "sweep_s": (list(BOX_STATE.get("sweeps") or [])[-60:]),
                                                    "c_t": {k: int(v) for k, v in (BOX_STATE.get("c_t") or {}).items()},   # B553: candle fetch time per name (report ages)
                                                    "live_n": BOX_STATE.get("live_n", 0), "quiet": data_quiet(now), "lo": BOX_STATE.get("lo_stat"),
                                                    "diag": dict({k: BOX_STATE.get(k) for k in ("cy_t", "cy_err", "sr_t", "sr_ok_t", "sr_err", "oi_ok_t")},   # B556
                                                                 ox=sorted([[k, (BOX_STATE.get("oi_why") or {}).get(k, "-")] for k in rows if k in STOCK_ROSTER and not rows[k].get("O")], key=lambda x: x[1] == "-")[:6])})   # B557: names with no O today + why
    text = json.dumps(table, separators=(",", ":"))
    if len(text.encode("utf-8")) < 250000:
        atomic_write(BOX_FILE, text + "\n")
    group_ages(now, rows)   # B662
    return {"rows": len(rows), "with_T": sum(1 for r in rows.values() if r.get("T"))}


def agg_bars(bars, minutes, now):
    """B269: completed N-minute candles built from 1m bars (epoch seconds); the still-forming bucket is dropped."""
    size = minutes * 60
    out, cur = [], None
    for b in bars:
        key = int(b[0]) // size * size
        if cur is None or cur[0] != key:
            if cur is not None:
                out.append(cur)
            cur = [key, b[1], b[2], b[3], b[4], b[5]]
        else:
            cur[2] = max(cur[2], b[2]); cur[3] = min(cur[3], b[3]); cur[4] = b[4]; cur[5] += b[5]
    if cur is not None:
        out.append(cur)
    return [b for b in out if b[0] + size <= now]


SCAN_HIST = {}   # B271: name -> last 5m biases from recent publishes (stability check)
DIR = {"BULLISH": 1, "BEARISH": -1}


def lean_dir(b, s_):
    if type(b) in (int, float) and type(s_) in (int, float):
        return 1 if b - s_ >= 10 else -1 if s_ - b >= 10 else 0
    return None


def durability(name, bars, now, frames, box_row, tone):
    """B271: how likely the lean can HOLD (60 minutes / 2 hours / 1 day): independent checks, each agrees or not. Not a probability.
    Returns None unless the 5m frame is directional and at least 5 checks could be evaluated."""
    f5 = frames.get("5m")
    d = DIR.get((f5 or {}).get("bias"))
    if not d or not bars:
        return None
    ist = lambda t: datetime.fromtimestamp(t, IST).date()
    today = ist(bars[-1][0])
    day_bars = [b for b in bars if ist(b[0]) == today]
    prev = [b for b in bars if ist(b[0]) < today]
    price = bars[-1][4]
    checks = []
    f1, f15 = frames.get("1m"), frames.get("15m")
    checks.append(("1m=5m", None if not f1 else DIR.get(f1["bias"]) == d))
    checks.append(("15m", None if not f15 else DIR.get(f15["bias"]) == d))
    hist = SCAN_HIST.get(name, [])
    checks.append(("stable", None if len(hist) < 5 else all(h == d for h in hist[-5:])))
    vol = sum(b[5] for b in day_bars)
    if vol > 0:
        vwap = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in day_bars) / vol
        checks.append(("vwap", (price > vwap) if d > 0 else (price < vwap)))
    else:
        checks.append(("vwap", None))
    checks.append(("prev_close", None if not prev else ((price > prev[-1][4]) if d > 0 else (price < prev[-1][4]))))
    h60 = agg_bars(bars, 60, now)
    if len(h60) >= 8:
        recent, before = sum(b[4] for b in h60[-4:]) / 4, sum(b[4] for b in h60[-8:-4]) / 4
        checks.append(("multi_session", (recent > before) if d > 0 else (recent < before)))
    else:
        checks.append(("multi_session", None))
    box_row = box_row or {}
    m60 = ((box_row.get("M") or {}).get("h60") or {})
    checks.append(("M60", None if not m60.get("lean") else DIR.get(m60.get("lean")) == d))
    sides = [lean_dir((box_row.get(k) or {}).get("b"), (box_row.get(k) or {}).get("s")) for k in ("T", "C", "F")]
    sides = [x for x in sides if x is not None]
    checks.append(("T/C/F", None if len(sides) < 2 else sum(1 for x in sides if x == d) * 2 > len(sides)))
    checks.append(("news", None if tone not in ("GOOD", "BAD") else (tone == "GOOD") == (d > 0)))
    used = [(n, ok) for n, ok in checks if ok is not None]
    if len(used) < 5:
        return None
    yes = [n for n, ok in used if ok]
    score = round(100 * len(yes) / len(used))
    ok = dict(used)
    if ok.get("prev_close") and ok.get("multi_session") and ok.get("15m") and score >= 75:
        horizon = "1d"
    elif ok.get("15m") and score >= 65:
        horizon = "2h"
    elif score >= 55:
        horizon = "60m"
    else:
        horizon = None
    return {"score": score, "horizon": horizon, "yes": yes, "no": [n for n, v in used if not v]}


def scanner_publish(now):
    """B269/B271: Scanner table + Super Five on the server: the owner's 17 filters over the stored 1m candles (1m, 5m, 15m frames);
    Super Five keeps only names whose lean has durability for at least 60 minutes."""
    market_open = bool((BOX_STATE.get("last_out") or {}).get("market_open"))
    filters = server_filters()
    rows, ranked_in, durs = {}, {"1m": {}, "5m": {}}, {}
    for name, bars in list(BOX_STATE["bars"].items()):
        done = [b for b in bars if b[0] + 60 <= now]
        one = done[-SCANNER_BARS:]
        row, frames = {}, {}
        for tf, series, fresh_s in (("1m", one, 180), ("5m", agg_bars(one, 5, now), 600), ("15m", agg_bars(done, 15, now), 1800)):
            try:
                res = analyze(series, filters, tf) if len(series) >= 30 else None
            except Exception:
                res = None
            if not res:
                continue
            frames[tf] = res
            row[tf] = {"bias": res["bias"], "score": res["score"], "count": res["count"], "ts": res.get("timestamp"),
                       "price": res.get("price"), "votes": [[v.get("name"), v.get("vote")] for v in res["votes"]]}
            if tf != "15m" and market_open and res.get("timestamp") and now - res["timestamp"] <= fresh_s:
                ranked_in[tf][name] = dict(res, source="server", freshness="verified_live", live_verified=True)
        if "5m" in frames:
            h = SCAN_HIST.setdefault(name, [])
            h.append(DIR.get(frames["5m"]["bias"], 0))
            del h[:-12]
        dur = durability(name, done, now, frames, BOX_STATE["rows"].get(name), news_tone(STOCK_STATE["news"].get(name)))
        if dur:
            durs[name] = dur
            row["dur"] = {"s": dur["score"], "h": dur["horizon"]}
        if row:
            rows[name] = row
        if LAB is not None and market_open and name in SYMBOLS and row.get("5m") and done:
            try:   # B318: shadow filter lab (never trades)
                LAB.step(name, row["5m"]["votes"], done, now)
            except Exception:
                pass
    top = {tf: [{"symbol": r["symbol"], "bias": r["bias"], "score": r["score"], "ts": r["timestamp"]}
                for r in rank_candidates(ranked_in[tf], 5, 180 if tf == "1m" else 600)] for tf in ("1m", "5m")}
    super5 = []
    for r in rank_candidates(ranked_in["5m"], 60, 600):
        d = durs.get(r["symbol"])
        if d and d["horizon"]:
            super5.append({"symbol": r["symbol"], "bias": r["bias"], "score": r["score"], "durability": d["score"],
                           "horizon": d["horizon"], "combined": round((r["score"] + d["score"]) / 2),
                           "yes": d["yes"], "no": d["no"], "ts": r["timestamp"]})
    super5_hist = False
    if not super5 and not market_open:
        # B317: market closed -> the last session's 5m lean with durability, clearly HIST (live ranking needs fresh live candles).
        # Directional filter agreement x durability; it switches to the live list by itself once the market is open.
        for name, row_ in rows.items():
            f5 = row_.get("5m") or {}
            d = durs.get(name)
            if f5.get("bias") in ("BULLISH", "BEARISH") and isinstance(f5.get("score"), (int, float)) and f5.get("count", 0) >= 30 and d and d.get("horizon"):
                super5.append({"symbol": name, "bias": f5["bias"], "score": f5["score"], "durability": d["score"], "horizon": d["horizon"],
                               "combined": round((f5["score"] + d["score"]) / 2), "yes": d.get("yes"), "no": d.get("no"), "ts": f5.get("ts"), "hist": True})
        super5_hist = bool(super5)
    super5.sort(key=lambda x: (-x["combined"], -x["durability"], x["symbol"]))
    table = {"v": 2, "at": int(now), "market_open": market_open, "filters": filters, "count": len(rows), "rows": rows,
             "top5": top, "super5": super5[:5]}
    if super5_hist:
        table["super5_hist"] = True
    text = json.dumps(table, separators=(",", ":"))
    if rows and len(text.encode("utf-8")) < 250000:   # B273: an empty table never replaces a good one
        atomic_write(SCANNER_FILE, text + "\n")
    return {"rows": len(rows), "top5": {k: len(v) for k, v in top.items()}, "super5": len(super5[:5])}


class MomentumIO:
    """What backend/momentum_paper.py needs from outside: prices through the gateway, the share list from Dhan's contract file."""

    def __init__(self, key):
        self.key = key

    def nifty(self):
        import momentum_paper as mp
        now = time.time()
        day = datetime.fromtimestamp(now, IST).date()
        if regular_equity_day is not None and not regular_equity_day(datetime.fromtimestamp(now, IST)):
            return []
        bars = post("/clone-v2/market/daily", {"symbol": "NIFTY", "interval": 1, "from_date": (day - timedelta(days=399)).isoformat(),
                                               "to_date": day.isoformat()}, self.key).get("bars") or []
        if bars and mp.ist_day(bars[-1][0]) < day:
            q = (post("/clone-v2/market/quotes", {"symbols": ["NIFTY", "BANKNIFTY", "SENSEX"]}, self.key).get("quotes") or {}).get("NIFTY") or {}
            if q.get("ltp") and abs(q["ltp"] - bars[-1][4]) > 0.001:   # the same price as the last close = no session today
                bars = mp.with_today(bars, [q["ltp"], 0], now)
        return bars

    def next_day(self, day):
        d = datetime.fromisoformat(day).replace(tzinfo=IST)
        for _i in range(12):
            d += timedelta(days=1)
            if regular_equity_day(d) if regular_equity_day is not None else d.weekday() < 5:
                break
        return d.date().isoformat()

    def shares(self):
        import momentum_paper as mp
        tmp = LOT_FILE.parent / ("scrip-master-eq.%d.tmp" % os.getpid())
        try:
            master_download(tmp)
            with open(tmp, encoding="utf-8", errors="replace", newline="") as fh:
                return mp.shares_from_master(fh)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    def quotes(self, ids):
        return post("/clone-v2/market/eq-quotes", {"ids": ids}, self.key, timeout=40).get("quotes") or {}

    def daily(self, sid):
        return post("/clone-v2/market/eq-daily", {"ids": [sid]}, self.key).get("bars") or []


def momentum_loop(key):
    """Momentum shares, PAPER ONLY (owner 23 Dec): one short step every 10 minutes on trading evenings (16:20-23:00); on the last
    evening of a month it reads the 1000 most traded shares one by one (~25 minutes, saved every 50, so a restart carries on)."""
    said = None
    while True:
        pause = 600
        try:
            import momentum_paper as mp
            if mp.quiet(time.time()):
                word = mp.day_job(MomentumIO(key))
                if word != said:
                    said = word
                    print("MOMENTUM", word, flush=True)
        except Exception as exc:
            if type(exc).__name__ != said:
                said = type(exc).__name__
                print("MOMENTUM failed", said, str(getattr(exc, "code", ""))[:4], flush=True)
            if isinstance(exc, OSError) and not isinstance(exc, urllib.error.HTTPError):   # B702: a cut or reset connection and a timeout too, not only "refused"
                pause = 60   # the gateway is still starting (both services restart together after an update)
        time.sleep(pause)


def main():
    key = SSK_FILE.read_bytes().strip().decode("ascii")
    once = "--once" in sys.argv
    stock_state_load()
    candles_load()
    chains_load()
    if not once:
        import threading
        threading.Thread(target=quote_loop, args=(key,), daemon=True).start()
        threading.Thread(target=oi_loop, args=(key,), daemon=True).start()
        threading.Thread(target=chain_watchdog, daemon=True).start()   # B603 item 11
        threading.Thread(target=box_fetch_loop, args=(key,), daemon=True).start()
        threading.Thread(target=order_lane_loop, args=(key,), daemon=True).start()   # B317
        threading.Thread(target=vix_loop, args=(key,), daemon=True).start()          # B318
        threading.Thread(target=doctor_loop, daemon=True).start()                    # B318
        threading.Thread(target=daily_fetch_loop, args=(key,), daemon=True).start()
        if morning_pick is not None and regular_equity_day is not None:
            threading.Thread(target=morning_ready_loop, args=(key,), daemon=True).start()   # B667
        threading.Thread(target=ram_hist_loop, daemon=True).start()   # B576
        threading.Thread(target=move_study_loop, args=(key,), daemon=True).start()
        threading.Thread(target=telegram_loop, args=(key,), daemon=True).start()
        threading.Thread(target=momentum_loop, args=(key,), daemon=True).start()
        if os.environ.get("BOTKING_SIM_ON") == "1" and os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sim_bot.py")):   # B474 (owner 09 Dec): the simulator is OFF (it does not fit in 945 MB); live paper is the test
            threading.Thread(target=sim_loop, daemon=True).start()                     # B439
    previous, minute_index = None, 0
    while True:
        now = time.time()
        try:
            out = cycle(key, now, minute_index, previous)
            try:
                nc = news_refresh(now)
                if nc:
                    out["news_cue"] = nc
            except Exception:
                pass  # headline cue is best-effort
            try:
                ledger = json.loads(LEDGER_FILE.read_text(encoding="utf-8")) if LEDGER_FILE.exists() else {}
                ledger = ledger_step(ledger if isinstance(ledger, dict) else {}, out, now)
                ledger = oi_morning_step(ledger, out, now)
                ledger = oi_morning_step(ledger, out, now, "news_cue", "news_morning", "news_stats")
                ledger = oi_morning_step(ledger, out, now, "fut_lean", "fut_morning", "fut_stats")
                ledger = oi_morning_step(ledger, out, now, "heavy_lean", "heavy_morning", "heavy_stats")
                atomic_write(LEDGER_FILE, json.dumps(ledger) + "\n")
                out["m_ledger"] = ledger_summary(ledger)
                try:
                    rp = Path(os.environ.get("BOTKING_REPLAY_OUT", str(OUT_FILE.parent / "replay-latest.json")))
                    out["vote_gate"] = vote_gate(ledger, json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None)
                except Exception:
                    pass  # gate is informational until the phone wiring reads it
            except Exception:
                pass  # ledger is best-effort; never stop the runner
            try:
                out["lot_sizes"] = load_lot_sizes(now)
                cdata = json.loads(CONTRACT_FILE.read_text(encoding="utf-8")) if CONTRACT_FILE.exists() else {}
                out["lot_by_expiry"] = lot_by_expiry(cdata.get("contracts") if isinstance(cdata, dict) else {})
            except Exception:
                pass  # lot sizes are best-effort
            try:
                au = Path("/home/opc/botking-clone-v2-private/autoupdate-status.json")
                if au.exists():
                    out["autoupdate"] = json.loads(au.read_text(encoding="utf-8"))
            except Exception:
                pass  # update status is informational only
            try:
                rp = Path(os.environ.get("BOTKING_REPLAY_OUT", str(OUT_FILE.parent / "replay-latest.json")))
                if rp.exists():
                    out["replay"] = json.loads(rp.read_text(encoding="utf-8"))
            except Exception:
                pass  # replay summary is informational only
            try:   # B260: share F/N leans join the output AFTER the ledger step so the index-only ledger stays clean
                stock_refresh_bg(key, now, datetime.fromtimestamp(now, IST).date().isoformat())   # B437: runs beside the cycle (Google news timeouts / Dhan waits no longer hold the minute cycle)
                for field, state_key in (("fut_lean", "fut"), ("news_cue", "news")):
                    merged = dict(STOCK_STATE[state_key]); merged.update(out.get(field) or {})
                    if merged:
                        out[field] = merged
            except Exception:
                pass  # share leans are best-effort
            try:   # B261: server box table (one-call snapshot for the phone)
                box_refresh(key, now, datetime.fromtimestamp(now, IST).date().isoformat(),
                            bool(out.get("market_open")), out)
            except Exception:
                pass  # box table is best-effort
            atomic_write(OUT_FILE, cap_signal_size(out) + "\n")
            try:   # B297: keep the day's experience (reads the files written above; best-effort)
                if HISTORY is not None:
                    HISTORY.tick(now)
            except Exception:
                pass
            try:
                append_journal(change_events(previous, out, now, BIAS_STATE))
            except Exception:
                pass  # journal is best-effort; never stop the runner
            previous = out
            BOX_STATE["cy_t"] = int(now)   # B556: report line cy= (age of the last complete minute cycle)
            print(summary(out), flush=True)
        except Exception as exc:
            print("CYCLE_FAILED", type(exc).__name__, flush=True)
            BOX_STATE["cy_err"] = type(exc).__name__[:12]
            try:   # B556: the futures refresh never waits on a failed cycle
                stock_refresh_bg(key, now, datetime.fromtimestamp(now, IST).date().isoformat())
            except Exception:
                pass
        minute_index += 1
        if once:
            return 0
        time.sleep(max(5, 60 - (time.time() % 60) + CYCLE_DELAY_S))


def exit_mark(why):
    """B594 (owner 16 Dec): one line in exits.jsonl when the runner stops (term = systemd stop/restart, err:X = a crash), so the report's
    RS line can say why it restarted. No line + a higher kernel oom_kill count = the kernel killed it (RAM)."""
    try:
        with open(OUT_FILE.parent / "exits.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": int(time.time()), "s": "rn", "why": str(why)[:16]}, separators=(",", ":")) + "\n")
    except Exception:
        pass


def _run_marked():
    import signal

    def _term(signum, frame):
        exit_mark("term")
        raise SystemExit(0)
    try:
        signal.signal(signal.SIGTERM, _term)
    except Exception:
        pass
    try:
        return main()
    except SystemExit:
        raise
    except BaseException as exc:   # noqa: BLE001 - recorded, then the normal crash (systemd restarts on failure)
        exit_mark("err:" + type(exc).__name__)
        raise


if __name__ == "__main__":
    raise SystemExit(_run_marked())

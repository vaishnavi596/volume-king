"""B261 server box table: the same T / C / M / F / N / O numbers the phone shows, computed once on the server.

Pure functions, standard library only (Python 3.9). T and C reuse the phone's own helpers (scanner_engine,
analysis_quality, historical_session_window, five_engine, filter_wiring_audit), so the numbers match what the
phone computes from the same 1m candles. Server T uses the DEFAULT filter set; the phone may refine with the
owner's own filters later. Nothing here is a vote and nothing places an order.
"""
import json
import time

from scanner_engine import analyze, server_filters
from analysis_quality import quality_check
from historical_session_window import historical_regular_session_bars
from five_engine import completed_timeframe_candle_balance, historical_candle_balance
from filter_wiring_audit import CANDLE_FILTERS
from v3_m_forward import m_lean

TABLE_VERSION = 1


def completed_session_bars(raw, now):
    """1m candles of the regular session that are fully closed; [] when nothing usable."""
    if not isinstance(raw, list):
        return []
    try:
        bars = historical_regular_session_bars(raw, "1m")
    except Exception:
        return []
    return [b for b in bars if isinstance(b, (list, tuple)) and len(b) >= 6 and b[0] + 60 <= now]


IST_TZ = None


def fill_gaps(bars, max_gap_min=6):
    """B317: Dhan sends NO candle for a minute without a trade, and the filter engine rejects a series with one missing minute
    inside a session. A quiet minute = price unchanged: fill it with a flat zero-volume candle (open=high=low=close=previous close).
    A hole longer than max_gap_min inside one session is not filled: only the bars AFTER it are kept. Overnight gaps are untouched."""
    from datetime import datetime, timedelta, timezone
    tz = timezone(timedelta(hours=5, minutes=30))
    out = []
    for b in bars:
        if out:
            prev = out[-1]
            if datetime.fromtimestamp(prev[0], tz).date() == datetime.fromtimestamp(b[0], tz).date():
                missing = int(round((b[0] - prev[0]) / 60.0)) - 1
                if missing > max_gap_min:
                    out = []
                elif missing > 0:
                    for k in range(1, missing + 1):
                        out.append([prev[0] + 60 * k, prev[4], prev[4], prev[4], prev[4], 0.0])
        out.append(list(b[:6]))
    return out


def tech_box(bars, now):
    """Phone rule: quality check, analyze with the filter set, canonical candle filters only, >= 1 directional vote."""
    if not bars:
        return None
    quality = quality_check(bars, 60, now=bars[-1][0] + 60)
    if not quality.get("usable"):
        # B317: one bad candle among days of data must not blank the whole box; the valid candles are used when enough remain
        only_bad_rows = set(quality.get("reasons") or []) <= {"Invalid OHLC or volume values"}
        if not (only_bad_rows and quality.get("completed_count", 0) >= 30):
            return None
    result = analyze(quality["bars"], server_filters(), "1m")
    bulls = bears = 0
    seen = set()
    for item in result.get("votes") or []:
        name = item.get("name") if isinstance(item, dict) else None
        if name not in CANDLE_FILTERS or name in seen:
            continue
        seen.add(name)
        vote = item.get("vote")
        if type(vote) is int and vote == 1:
            bulls += 1
        elif type(vote) is int and vote == -1:
            bears += 1
    total = bulls + bears
    if not total:
        return None
    return {"b": round(100 * bulls / total), "s": round(100 * bears / total), "n": total}


def candle_box(raw, now):
    out = completed_timeframe_candle_balance({"source": "Dhan", "_scanner_timeframe": "1m", "bars": raw}, "1m", now=now)
    if isinstance(out, dict) and "bullish" in out:
        return {"b": out["bullish"], "s": out["bearish"]}
    return wider_candle_box(raw, now)


def wider_candle_box(raw, now):
    """Server-only fallback (B262): quiet symbols (SENSEX) have fewer than 5 directional bodies in the last 8 candles.
    Widen the same body-direction count to the last 12/16/20 completed, contiguous 1m candles. Still HIST, not a vote."""
    bars = completed_session_bars(raw, now)
    clean = quality_check(bars, 60, now=bars[-1][0] + 60)["bars"] if bars else []
    run = []
    for bar in reversed(clean):
        if run and run[-1][0] - bar[0] != 60:
            break
        run.append(bar)
    run.reverse()
    for size in (12, 16, 20):
        if len(run) < size:
            break
        out = historical_candle_balance(run, sample_size=size)
        if out:
            return {"b": out["bullish"], "s": out["bearish"], "wide": size}
    return None


def m_box(bars):
    row = {}
    for hz in (30, 60):
        lean = m_lean(bars, hz) if bars else None
        if lean:
            row["h%d" % hz] = {"b": lean["bullish"], "s": lean["bearish"], "lean": lean["lean"]}
    return row or None


def build_row(raw, now, fut=None, news=None, oi=None):
    """One symbol's row. Missing parts stay None (shown as WAIT with a reason by the phone)."""
    bars = completed_session_bars(raw, now)
    try:
        filled = fill_gaps(bars) if bars else bars   # B317: quiet shares have missing minutes
    except Exception:
        filled = bars
    row = {"t": int(now), "bars": len(bars)}
    if len(filled) != len(bars):
        row["filled"] = len(filled) - len(bars)
    row["last_bar"] = int(bars[-1][0]) if bars else None
    why = {}   # B317: WHY a box is empty (the server report shows the most common reasons)
    try:
        row["T"] = tech_box(filled, now)
        if row["T"] is None:
            q = quality_check(bars, 60, now=bars[-1][0] + 60) if bars else {"reasons": ["no completed 1m bars"]}
            why["T"] = ("; ".join(q.get("reasons") or []) or "no directional candle vote")[:80]
            try:   # B317: the engine's own reason, vote count and the candle-filter votes (so the report names the real cause)
                _r = analyze(q.get("bars") or filled, server_filters(), "1m")
                _cv = [(v.get("name"), v.get("vote")) for v in (_r.get("votes") or []) if isinstance(v, dict) and v.get("name") in CANDLE_FILTERS]
                why["T"] += " | engine: %s | votes=%d candle=%s | filled=%d" % (str(_r.get("reason"))[:60], len(_r.get("votes") or []), str(_cv)[:90], len(filled) - len(bars))
            except Exception as exc2:
                why["T"] += " | diag error " + type(exc2).__name__
    except Exception as exc:
        row["T"] = None
        why["T"] = "error " + type(exc).__name__
    try:
        row["C"] = candle_box(filled if filled else raw, now)
        if row["C"] is None:
            _o = completed_timeframe_candle_balance({"source": "Dhan", "_scanner_timeframe": "1m", "bars": filled if filled else raw}, "1m", now=now)
            why["C"] = "fewer than 5 directional candle bodies (bars=%d) | %s" % (len(bars), str({k: _o.get(k) for k in list(_o)[:6]} if isinstance(_o, dict) else _o)[:140])
    except Exception as exc:
        row["C"] = None
        why["C"] = "error " + type(exc).__name__
    if why:
        row["why"] = why
    try:
        row["M"] = m_box(bars)
    except Exception:
        row["M"] = None
    if isinstance(fut, dict) and type(fut.get("bullish")) in (int, float):
        row["F"] = {"b": fut["bullish"], "s": fut["bearish"], "buildup": fut.get("buildup"), "day": fut.get("day")}
    if isinstance(news, dict) and type(news.get("bullish")) in (int, float):
        row["N"] = {"b": news["bullish"], "s": news["bearish"], "n": news.get("n")}
    elif isinstance(news, dict) and news.get("n"):
        row["N"] = {"n": news.get("n"), "dir": None}
    if isinstance(oi, dict) and type(oi.get("bullish")) in (int, float):
        row["O"] = {"b": oi["bullish"], "s": oi["bearish"], "expiry": oi.get("expiry"), "pcr": oi.get("pcr")}
    return row


def assemble_table(rows, now, market_open, extra=None):
    out = {"v": TABLE_VERSION, "at": int(now), "market_open": bool(market_open), "box_base": "1m",
           "filters": "owner17", "count": len(rows), "rows": rows}
    if extra:
        out.update(extra)
    return out

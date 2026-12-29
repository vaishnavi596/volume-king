"""B295: turn the server Scanner table (17 owner filters on 1m/5m/15m for 54 names) into the phone's per-name scan results.

Pure; no network. The phone used to rebuild the same table name by name from Dhan history (paced 1.5 s each, "1/51, 5/51...").
Server rows are tagged from_server and historical/unverified on the phone, so every existing freshness guard still treats them as
completed-candle evidence, never as a live-verified signal."""
MIN_ROWS = 30   # B713: was 40 while the roster is 39-40 names (B604), so one missing name switched the whole table off
MAX_AGE_OPEN = 600          # seconds; a server table older than this while the market is open is not used
MAX_AGE_CLOSED = 4 * 86400  # after the close the last table stays valid over a weekend


def table_ready(table, now, market_open):
    if not isinstance(table, dict) or not isinstance(table.get("rows"), dict) or len(table["rows"]) < MIN_ROWS:
        return False
    at = table.get("at")
    if type(at) not in (int, float) or at <= 0:
        return False
    return 0 <= now - at <= (MAX_AGE_OPEN if market_open else MAX_AGE_CLOSED)


def rows_for(table, symbols, tf="5m"):
    out = {}
    if not isinstance(table, dict):
        return out
    rows = table.get("rows") or {}
    for sym in symbols:
        fr = (rows.get(sym) or {}).get(tf)
        if not isinstance(fr, dict) or type(fr.get("ts")) not in (int, float):
            continue
        votes = [{"name": v[0], "vote": v[1], "detail": "server"} for v in (fr.get("votes") or [])
                 if isinstance(v, (list, tuple)) and len(v) == 2 and isinstance(v[0], str)]
        out[sym] = {"symbol": sym, "bias": fr.get("bias") or "WAIT", "score": fr.get("score") or 0, "count": fr.get("count") or len(votes),
                    "timestamp": fr["ts"], "price": fr.get("price"), "timeframe": tf, "votes": votes, "reason": "server scanner table",
                    "source": "Dhan", "historical": True, "live_verified": False, "freshness": "unverified", "from_server": True}
    return out


def status_text(table, now, n_used):
    at = (table or {}).get("at")
    age = int(now - at) if type(at) in (int, float) else None
    return "सर्वर से %d/%d नाम • ताज़ा %s सेकंड पहले" % (n_used, len((table or {}).get("rows") or {}), "?" if age is None else age)

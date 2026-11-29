"""B279: bulk candle preload from the server (pure, no Flet/network). The server keeps two sessions of 1m candles for every name in one
gzip file; the phone reads it ONCE and fills only the names whose own 1m history is empty (the phone's own numbers always win)."""
import gzip, math, zlib

MAX_COMPRESSED = 4_200_000
MAX_DECOMPRESSED = 24_000_000


def decode(raw):
    """gzip (or plain) JSON bytes -> dict, or None. Bounded so a bad reply can never exhaust memory."""
    import json
    if not isinstance(raw, (bytes, bytearray)) or not raw or len(raw) > MAX_COMPRESSED:
        return None
    try:
        if raw[:2] == b"\x1f\x8b":
            d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            raw = d.decompress(bytes(raw), MAX_DECOMPRESSED + 1)
            if len(raw) > MAX_DECOMPRESSED:
                return None
        out = json.loads(raw)
    except (OSError, ValueError, zlib.error, UnicodeError):
        return None
    return out if isinstance(out, dict) else None


def _bar(b):
    if not isinstance(b, (list, tuple)) or len(b) < 5:
        return None
    try:
        row = [float(x) for x in b[:5]] + [float(b[5]) if len(b) > 5 and b[5] is not None else 0.0]
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(x) for x in row) or row[0] <= 0:
        return None
    o, h, l, c = row[1:5]
    if min(o, h, l, c) <= 0 or h < max(o, c, l) - 1e-9 or l > min(o, c, h) + 1e-9:
        return None
    return row


def seed_rows(payload, now, market_open):
    """{name: [[ts,o,h,l,c,v],...]} of clean ascending 1m bars. Empty when the file is missing, malformed, or (market open) older than 10 min."""
    if not isinstance(payload, dict) or payload.get("interval") not in (1, "1m", None):
        return {}
    at = payload.get("at")
    if type(at) not in (int, float) or at <= 0:
        return {}
    if market_open and now - at > 600:
        return {}
    out = {}
    for name, bars in (payload.get("bars") or {}).items():
        if not isinstance(name, str) or not isinstance(bars, list):
            continue
        clean, last = [], 0.0
        for b in bars:
            r = _bar(b)
            if r is None or r[0] <= last:
                continue
            clean.append(r)
            last = r[0]
        if len(clean) >= 30:
            out[name] = clean
    return out

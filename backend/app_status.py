"""B300 app status board (server only; display only): each phone app posts a tiny 'हालत की पर्ची' every few minutes
(version, role, connection flags, names of recent errors). The server report prints them so the owner pastes ONE report.
No keys, PINs, URLs or account data are accepted - every field is clipped and allow-listed."""
import json
import os
import tempfile
import threading
import time

KEEP_S = 2 * 86400
MAX_APPS = 12
LOCK = threading.Lock()


def _clip(x, n):
    return str(x if x is not None else "")[:n]


def clean(body):
    b = body if isinstance(body, dict) else {}
    errs = [_clip(e, 90) for e in (b.get("errors") or [])[:5]] if isinstance(b.get("errors"), list) else []
    return {"id": _clip(b.get("id"), 12), "role": _clip(b.get("role"), 8), "ver": _clip(b.get("ver"), 12),
            "server": bool(b.get("server")), "phone_dhan": bool(b.get("phone_dhan")), "watch": _clip(b.get("watch"), 20),
            "table_ok": bool(b.get("table_ok")), "market": bool(b.get("market")), "errors": errs}


def record(path, body, now=None):
    now = now or time.time()
    row = clean(body)
    if not row["id"]:
        raise ValueError("NO_ID")
    row["t"] = int(now)
    with LOCK:
        data = load(path)
        data[row["id"]] = row
        keep = {k: v for k, v in data.items() if now - v.get("t", 0) <= KEEP_S}
        for k in sorted(keep, key=lambda k: keep[k]["t"])[:-MAX_APPS]:
            keep.pop(k)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(keep, fh, separators=(",", ":"))
        os.replace(tmp, path)
    return {"saved": True}


def load(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def summary_lines(path, now=None):
    now = now or time.time()
    rows = sorted(load(path).values(), key=lambda r: -r.get("t", 0))
    if not rows:
        return ["ऐप की स्थिति: अभी किसी ऐप की पर्ची नहीं आई (ऐप 273 या उससे नया चाहिए)"]
    out = ["ऐप की स्थिति (%d ऐप):" % len(rows)]
    for r in rows:
        mins = max(0, int((now - r.get("t", now)) // 60))
        out.append("  %s v%s • %s मिनट पहले • सर्वर %s • वॉच %s • फ़ोन-Dhan %s • त्रुटियाँ %d%s" % (
            r.get("role", "?"), r.get("ver", "?"), mins, "जुड़ा" if r.get("server") else "नहीं",
            r.get("watch") or "?", "चालू" if r.get("phone_dhan") else "बंद", len(r.get("errors", [])),
            (" • " + "; ".join(r["errors"][:2])) if r.get("errors") else ""))
    return out

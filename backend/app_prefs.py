"""B550 (owner 12 Dec): the phone's own settings (language, paper capital/risk, watchlist edits, switches) kept on the
server too, so a clean install refills them after the mobile + PIN login. Settings only: every key that could hold a
key, token, PIN, password or address is dropped here as well as on the phone; values are plain and size-capped."""
import json
import os
import tempfile
import threading
import time

MAX_BYTES = 64 * 1024
MAX_KEYS = 300
LOCK = threading.Lock()
BAD_PARTS = ("key", "token", "secret", "pass", "pin", "ssk", "totp", "access", "api_url", "client", "pairing", "cookie", "auth")


def _ok_key(k):
    k = str(k)
    if not k or k.startswith("_") or len(k) > 60:
        return False
    low = k.lower()
    return not any(p in low for p in BAD_PARTS)


def _scalar(v):
    if v is None or isinstance(v, (bool, int, float)):
        return True, v
    if isinstance(v, str):
        return True, v[:500]
    return False, None


def _value(v, depth=0):
    ok, out = _scalar(v)
    if ok:
        return True, out
    if depth >= 2:
        return False, None
    if isinstance(v, list):
        res = []
        for item in v[:300]:
            good, val = _value(item, depth + 1)
            if good:
                res.append(val)
        return True, res
    if isinstance(v, dict):
        res = {}
        for kk, item in list(v.items())[:200]:
            if not _ok_key(kk):
                continue
            good, val = _value(item, depth + 1)
            if good:
                res[str(kk)] = val
        return True, res
    return False, None


def clean(prefs):
    out = {}
    if not isinstance(prefs, dict):
        return out
    for k, v in list(prefs.items())[:MAX_KEYS]:
        if not _ok_key(k):
            continue
        good, val = _value(v)
        if good:
            out[str(k)] = val
    if len(json.dumps(out, ensure_ascii=False).encode("utf-8")) > MAX_BYTES:
        raise ValueError("TOO_BIG")
    return out


def load(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path, prefs, now=None):
    row = {"prefs": clean(prefs), "t": int(now or time.time())}
    with LOCK:
        d = os.path.dirname(path) or "."
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(row, fh, ensure_ascii=False)
        os.replace(tmp, path)
    return {"saved": True, "t": row["t"], "count": len(row["prefs"])}


def read(path):
    data = load(path)
    prefs = data.get("prefs") if isinstance(data.get("prefs"), dict) else {}
    return {"prefs": clean(prefs), "t": int(data.get("t") or 0)}

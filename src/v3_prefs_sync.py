"""B550 (owner 12 Dec): keep the phone's own settings on the server too, so a clean install refills them after the
mobile + PIN login. Pure helpers (no Flet, no network). Never sends keys, tokens, PINs, passwords or addresses:
the same name filter runs on the server (backend/app_prefs.py)."""
import hashlib
import json

DONE_FLAG = "_prefs_sync_done"
BAD_PARTS = ("key", "token", "secret", "pass", "pin", "ssk", "totp", "access", "api_url", "client", "pairing", "cookie", "auth")
SIMPLE = (str, int, float, bool, type(None))


def key_ok(k):
    k = str(k)
    if not k or k.startswith("_") or len(k) > 60:
        return False
    low = k.lower()
    return not any(p in low for p in BAD_PARTS)


def _plain(v, depth=0):
    if isinstance(v, SIMPLE):
        return True
    if depth >= 2:
        return False
    if isinstance(v, (list, tuple)):
        return all(_plain(x, depth + 1) for x in v)
    if isinstance(v, dict):
        return all(isinstance(k, str) and _plain(x, depth + 1) for k, x in v.items())
    return False


def payload(prefs):
    """The part of prefs that may go to the server."""
    out = {}
    for k, v in dict(prefs or {}).items():
        if key_ok(k) and _plain(v):
            out[str(k)] = list(v) if isinstance(v, tuple) else v
    return out


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def needs_restore_check(prefs):
    return not (prefs or {}).get(DONE_FLAG)


def restore_updates(server_prefs):
    """Settings from the server to put into a fresh install (filtered again)."""
    return payload(server_prefs if isinstance(server_prefs, dict) else {})


def status_line(state):
    st = state or {}
    if st.get("restored"):
        return "सेटिंग्स सर्वर से वापस आईं (%s)" % st.get("restored")
    if st.get("at"):
        return "सेटिंग्स सर्वर पर रखी: %s • नया इंस्टॉल लॉगिन के बाद इन्हें खुद भर लेगा" % st["at"]
    if st.get("error"):
        return "सेटिंग्स सर्वर पर नहीं जा सकीं (%s) • अगली बार फिर कोशिश" % st["error"]
    return "सेटिंग्स सर्वर पर: सर्वर से जुड़ने के बाद रखी जाएँगी"

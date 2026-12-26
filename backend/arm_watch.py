"""B552 (owner 13 Dec): one short line on whether Oracle has given the free Ampere A1 (ARM) machine yet.

ops/oci_arm_retry.py runs on the server every few minutes (systemd timer, --once). It writes ~/arm-created.json when the
machine is made, and (from B552) ~/arm-last.json with its latest result. Older copies of the script only print to the
journal, so the newest matching journal line (last 20 minutes) is the fallback. Only the LATEST result is kept: nothing
is stored here, each read replaces the last. Read-only; never calls Oracle; never shows keys or ids.
"""
import json
import os
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone

try:   # B702: the same day-off answer as the ask itself (ops/oci_arm_retry.py), so Home does not say "paused" while it asks on a holiday
    from v3_equity_session_calendar import nse_day_off
except ImportError:
    def nse_day_off(d):
        return d.weekday() >= 5

IST = timezone(timedelta(hours=5, minutes=30))
CACHE_S = 60
JOURNAL_WINDOW = "-20min"
_PATTERN = "no capacity|CREATED|too many requests|- error|image:|refusing|not found"
_lock = threading.Lock()
_cache = {"at": 0.0, "val": None}


def _home():
    h = os.environ.get("BOTKING_ARM_HOME") or os.path.expanduser("~")
    return h if h and h != "~" else "/home/opc"


def _read_json(path, limit=4096):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            d = json.loads(fh.read(limit))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _hm(ts):
    try:
        return datetime.fromtimestamp(float(ts), IST).strftime("%d %b %H:%M")
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"


def _journal_last(runner=subprocess.run):
    """Newest matching line of the retry script from the system or user journal (empty when unreadable)."""
    for extra in ([], ["--user"]):
        try:
            r = runner(["journalctl"] + extra + ["--no-pager", "-q", "-o", "cat", "--since", JOURNAL_WINDOW,
                                                 "-g", _PATTERN, "-n", "1"],
                       capture_output=True, text=True, timeout=6)
            line = (r.stdout or "").strip().splitlines()
            if line:
                return line[-1][:140]
        except Exception:
            continue
    return ""


def clean(msg):
    """Never pass on an Oracle id (ocid1....) - keep the readable part only."""
    out = []
    for w in str(msg or "").split():
        out.append("[id]" if "ocid1." in w else w)
    return " ".join(out)[:140]


def kind_of(last):
    """What the latest answer was: the script's own word (B671), or read from an older script's text."""
    k = str((last or {}).get("kind") or "")
    if k:
        return k
    m = str((last or {}).get("msg") or "").lower()
    if "created" in m:
        return "made"
    if "no capacity" in m:
        return "cap"
    if "too many requests" in m or "error 429" in m:
        return "busy"
    if any("error %d" % c in m for c in (400, 401, 403, 404)):
        return "auth"
    return "err" if "error" in m or "not found" in m else "?"


def counts(home, now, hours=24):
    """Tries of the last `hours` by answer from ~/arm-stats.json, or {} when the script has not written it yet."""
    d = _read_json(os.path.join(home, "arm-stats.json"), 65536) or {}
    out = {}
    for k, row in (d.get("h") if isinstance(d.get("h"), dict) else {}).items():
        try:
            if int(now) // 3600 - hours < int(k) <= int(now) // 3600:
                for name, n in row.items():
                    out[str(name)[:8]] = out.get(str(name)[:8], 0) + int(n)
        except (TypeError, ValueError, AttributeError):
            continue
    return out


NAMES = (("cap", "जगह नहीं"), ("busy", "429"), ("auth", "इजाज़त/खाता गड़बड़"), ("err", "दूसरी गड़बड़"), ("net", "कनेक्शन नहीं"), ("made", "मिली"))


def counts_text(c):
    if not c:
        return ""
    return " • 24 घंटे में %d कोशिश: " % sum(c.values()) + ", ".join("%s %d" % (t, c[k]) for k, t in NAMES if c.get(k))


def today_count(home, now):
    """B680: tries since IST midnight - the script's own day count, else the hour rows that began today (a script from before B680)."""
    d = _read_json(os.path.join(home, "arm-stats.json"), 65536) or {}
    today = datetime.fromtimestamp(now, IST)
    day = d.get("day")
    if isinstance(day, list) and len(day) == 2 and day[0] == today.date().isoformat() and isinstance(day[1], int):
        return day[1]
    start, n = today.replace(hour=0, minute=0, second=0, microsecond=0).timestamp(), 0
    for k, row in (d.get("h") if isinstance(d.get("h"), dict) else {}).items():
        try:
            if start <= int(k) * 3600 <= now:
                n += sum(int(x) for x in row.values())
        except (TypeError, ValueError, AttributeError):
            continue
    return n


SHORT = {"cap": "जगह नहीं", "busy": "Oracle ने रुकने को कहा", "net": "कनेक्शन नहीं", "err": "दूसरी गड़बड़", "auth": "इजाज़त नहीं"}


def caption(st, home, now):
    """B680 (owner 24 Dec "दिख नहीं रहा, ट्राई कर रहा है कि नहीं"): one short line that is always on Home. Made / stopped / fault keep their own words."""
    if st.get("home"):
        return st["home"]
    if st.get("state") == "paused":
        return "ARM: बाज़ार में रुकी • 15:30 से फिर"
    last = _read_json(os.path.join(home, "arm-last.json")) or {}
    at = last.get("at") if isinstance(last.get("at"), (int, float)) else None
    n = today_count(home, now)
    if at is None:
        return "ARM: कोशिश चालू" if st.get("state") == "ok" else "ARM: अभी कोई कोशिश नहीं दिखी"
    same = datetime.fromtimestamp(at, IST).date() == datetime.fromtimestamp(now, IST).date()
    parts = ["ARM: कोशिश चालू" if st.get("state") == "ok" else "ARM: अगली कोशिश का इंतज़ार", "आख़िरी " + (_hm(at)[-5:] if same else _hm(at)), "आज %d बार" % n]
    why = SHORT.get(kind_of(last))
    return " • ".join(parts + ([why] if why else []))


STOP_S = 60 * 60          # no try for this long (outside the market pause) = stopped
BAD_S = 2 * 3600          # 429 / network / other errors for this long without one normal answer = a fault worth a Home line


def _active_from(now):
    """Start of the present stretch in which tries are expected: today 15:30 after a market day's pause, else long ago."""
    d = datetime.fromtimestamp(now, IST)
    if not nse_day_off(d) and (d.hour, d.minute) >= (15, 30) and os.environ.get("BOTKING_ARM_MARKET_PAUSE", "1") != "0":
        return d.replace(hour=15, minute=30, second=0, microsecond=0).timestamp()
    return 0.0


def status(now=None, home=None, journal=None):
    """{"got", "line", "state", "home"} - line = report caption; home = the Home line, only for: machine made, asking stopped, or a fault.
    B671 (owner 23 Dec): silent while the answer is the normal "no capacity" and during the deliberate market pause."""
    now = time.time() if now is None else now
    home = home or _home()
    made = _read_json(os.path.join(home, "arm-created.json"))
    if made:
        t = "ARM मशीन मिल गई ✓ %s OCPU / %s GB • %s" % (made.get("ocpus", "?"), made.get("mem", "?"), _hm(made.get("at")))
        return {"got": True, "line": t, "state": "got", "home": t}
    last = _read_json(os.path.join(home, "arm-last.json"))
    if last and not isinstance(last.get("at"), (int, float)):
        last = None
    n24 = counts_text(counts(home, now))
    if market_paused(now):   # B591 (16 Dec): B565 stops the retry Mon-Fri 09:10-15:30 on purpose - that is not a fault, so no alarm
        if last and 0 <= now - last["at"] <= 20 * 60:
            return {"got": False, "state": "paused", "home": "", "line": "ARM अभी नहीं मिली • आख़िरी कोशिश %s: %s" % (_hm(last["at"]), clean(last.get("msg"))) + n24}
        return {"got": False, "paused": True, "state": "paused", "home": "",
                "line": "ARM: बाज़ार समय (9:10-15:30) में कोशिश जानबूझकर बंद • 15:30 के बाद फिर शुरू"
                        + (" • आख़िरी %s: %s" % (_hm(last["at"]), clean(last.get("msg"))) if last else "") + n24}
    if last and 0 <= now - last["at"] <= 20 * 60:
        line = "ARM अभी नहीं मिली • आख़िरी कोशिश %s: %s" % (_hm(last["at"]), clean(last.get("msg"))) + n24
        kind = kind_of(last)
        since = (_read_json(os.path.join(home, "arm-stats.json"), 65536) or {}).get("bad_since")
        if kind == "auth":
            return {"got": False, "state": "error", "line": line, "home": "ARM मशीन माँगने में गड़बड़: Oracle ने इजाज़त नहीं दी (%s)" % _hm(last["at"])}
        if kind in ("busy", "err", "net") and isinstance(since, (int, float)) and now - max(since, _active_from(now)) >= BAD_S:
            why = {"busy": "Oracle बार-बार रुकने को कह रहा है", "net": "Oracle से कनेक्शन नहीं हो रहा"}.get(kind, "Oracle से ग़लत जवाब आ रहा है")
            return {"got": False, "state": "error", "line": line, "home": "ARM मशीन माँगने में गड़बड़: %s (%s से)" % (why, _hm(since))}
        return {"got": False, "state": "ok", "line": line, "home": ""}
    j = (journal if journal is not None else _journal_last)()
    if j:
        return {"got": False, "state": "ok", "home": "", "line": "ARM अभी नहीं मिली • आख़िरी कोशिश: " + clean(j) + n24}
    line = "ARM: पिछले 20 मिनट में कोई कोशिश नहीं दिखी (टाइमर बंद, या लॉग पढ़ नहीं पाए)"
    if last:
        line += " • आख़िरी %s: %s" % (_hm(last["at"]), clean(last.get("msg"))) + n24
    stopped = bool(last) and now - max(last["at"], _active_from(now)) >= STOP_S   # never on a server that has not asked at all
    return {"got": False, "state": "stopped" if stopped else "quiet", "line": line,
            "home": "ARM मशीन माँगना रुक गया • आख़िरी कोशिश %s" % _hm(last["at"]) if stopped else ""}


def market_paused(now):
    """B591: same window as ops/oci_arm_retry.market_pause_left (B565): Mon-Fri 09:10-15:30 IST, unless BOTKING_ARM_MARKET_PAUSE=0."""
    if os.environ.get("BOTKING_ARM_MARKET_PAUSE", "1") == "0":
        return False
    d = datetime.fromtimestamp(now, IST)
    return not nse_day_off(d) and (9, 10) <= (d.hour, d.minute) < (15, 30)


def cached(now=None):
    now = time.time() if now is None else now
    with _lock:
        if _cache["val"] is None or now - _cache["at"] >= CACHE_S:
            try:
                _cache["val"] = status(now)
                _cache["val"]["cap"] = caption(_cache["val"], _home(), now)   # B680
            except Exception as exc:
                _cache["val"] = {"got": False, "line": "ARM जाँच नहीं हो सकी (%s)" % type(exc).__name__, "cap": "ARM: अभी जाँच नहीं हो सकी"}
            _cache["at"] = now
        return dict(_cache["val"])

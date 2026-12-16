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

IST = timezone(timedelta(hours=5, minutes=30))
CACHE_S = 60
JOURNAL_WINDOW = "-20min"
_PATTERN = "no capacity|CREATED|too many requests|- error|image:|refusing|not found"
_lock = threading.Lock()
_cache = {"at": 0.0, "val": None}


def _home():
    h = os.environ.get("BOTKING_ARM_HOME") or os.path.expanduser("~")
    return h if h and h != "~" else "/home/opc"


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            d = json.loads(fh.read(4096))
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
        out.append("[id]" if w.startswith("ocid1.") else w)
    return " ".join(out)[:140]


def status(now=None, home=None, journal=None):
    """{"got": bool, "line": str} - the one caption line."""
    now = time.time() if now is None else now
    home = home or _home()
    made = _read_json(os.path.join(home, "arm-created.json"))
    if made:
        return {"got": True, "line": "ARM मशीन मिल गई ✓ %s OCPU / %s GB • %s" % (made.get("ocpus", "?"), made.get("mem", "?"), _hm(made.get("at")))}
    last = _read_json(os.path.join(home, "arm-last.json"))
    if last and isinstance(last.get("at"), (int, float)) and 0 <= now - last["at"] <= 20 * 60:
        return {"got": False, "line": "ARM अभी नहीं मिली • आख़िरी कोशिश %s: %s" % (_hm(last["at"]), clean(last.get("msg")))}
    j = (journal if journal is not None else _journal_last)()
    if j:
        return {"got": False, "line": "ARM अभी नहीं मिली • आख़िरी कोशिश: " + clean(j)}
    if market_paused(now):   # B591 (16 Dec): B565 stops the retry Mon-Fri 09:10-15:30 on purpose - that is not a fault, so no alarm
        return {"got": False, "paused": True, "line": "ARM: बाज़ार समय (9:10-15:30) में कोशिश जानबूझकर बंद • 15:30 के बाद फिर शुरू"}
    return {"got": False, "line": "ARM: पिछले 20 मिनट में कोई कोशिश नहीं दिखी (टाइमर बंद, या लॉग पढ़ नहीं पाए)"}


def market_paused(now):
    """B591: same window as ops/oci_arm_retry.market_pause_left (B565): Mon-Fri 09:10-15:30 IST, unless BOTKING_ARM_MARKET_PAUSE=0."""
    if os.environ.get("BOTKING_ARM_MARKET_PAUSE", "1") == "0":
        return False
    d = datetime.fromtimestamp(now, IST)
    return d.weekday() < 5 and (9, 10) <= (d.hour, d.minute) < (15, 30)


def cached(now=None):
    now = time.time() if now is None else now
    with _lock:
        if _cache["val"] is None or now - _cache["at"] >= CACHE_S:
            try:
                _cache["val"] = status(now)
            except Exception as exc:
                _cache["val"] = {"got": False, "line": "ARM जाँच नहीं हो सकी (%s)" % type(exc).__name__}
            _cache["at"] = now
        return dict(_cache["val"])

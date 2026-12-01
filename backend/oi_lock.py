"""B294 OI lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five code).

At 9:15, 9:20 and 9:25 IST the first option-chain reading of every name (3 indices + 51 shares) at/after that time is LOCKED for the day:
call-side and put-side OI change (vs the previous session) over the 7 ATM strikes, the lean they give, and the price at that moment.
Near the close (15:20-15:30) the last price per name is kept, so each lock can be scored: did the day move the way the lock leaned?
A small history (last 10 days) is kept for the week view. Pure Python + one JSON file; no network, no orders."""
import json
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SLOTS = (("0915", 9 * 60 + 15), ("0920", 9 * 60 + 20), ("0925", 9 * 60 + 25))
SLOT_WINDOWS = {"0915": 5, "0920": 10, "0925": 8}   # minutes after the slot start in which a reading still counts           # a reading counts for a slot if it is taken within 8 minutes after it (a full chain pass takes a few minutes)
CLOSE_FROM, CLOSE_TO = 15 * 60 + 20, 15 * 60 + 31
KEEP_DAYS = 10
CLEAR_LEAN = 60                # bullish% >= 60 -> bullish, <= 40 -> bearish, else "no clear lean"


def _num(x):
    return type(x) in (int, float) and x == x and abs(x) != float("inf")


def side_change(metrics):
    """-> {'ce': pct|None, 'pe': pct|None} OI change in % of the previous OI, over the listed ATM window (same rows the O box uses)."""
    window = (metrics or {}).get("atm_window") if isinstance(metrics, dict) else None
    rows = window.get("rows") if isinstance(window, dict) else None
    out = {"ce": None, "pe": None}
    if not isinstance(rows, (list, tuple)):
        return out
    for side in ("ce", "pe"):
        d = base = 0.0
        n = 0
        for r in rows:
            leg = r.get(side) if isinstance(r, dict) else None
            if isinstance(leg, dict) and _num(leg.get("oi")) and _num(leg.get("previous_oi")):
                d += leg["oi"] - leg["previous_oi"]
                base += leg["previous_oi"]
                n += 1
        if n >= 3 and base > 0:
            out[side] = round(100.0 * d / base, 2)
    return out


def lean_word(bullish):
    if not _num(bullish):
        return None
    return "BULL" if bullish >= CLEAR_LEAN else "BEAR" if bullish <= 100 - CLEAR_LEAN else "NONE"


def minute_of(ts):
    d = datetime.fromtimestamp(ts, IST)
    return d.hour * 60 + d.minute


class OiLock:
    def __init__(self, path, clock=time.time):
        self.path = str(path)
        self.hist_path = self.path.replace(".json", "-history.json")
        self.clock = clock
        self.lock = threading.Lock()
        self.day = None
        self._load()

    def _blank(self, iso):
        return {"v": 1, "day": iso, "slots": {k: {} for k, _ in SLOTS}, "close": {}}

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and isinstance(data.get("slots"), dict):
                self.day = data
        except (OSError, ValueError):
            self.day = None

    def _write(self, path, obj):
        d = os.path.dirname(path) or "."
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".oilock-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def _archive(self, old):
        try:
            with open(self.hist_path, "r", encoding="utf-8") as fh:
                hist = json.load(fh)
            hist = hist if isinstance(hist, list) else []
        except (OSError, ValueError):
            hist = []
        if any(h.get("day") == old.get("day") for h in hist):
            return
        hist.append(old)
        self._write(self.hist_path, hist[-KEEP_DAYS:])

    def update(self, name, snap, metrics, price, now=None):
        """Call after every chain reading. Returns the slot keys newly locked for `name`."""
        now = now or self.clock()
        t = datetime.fromtimestamp(now, IST)
        if t.weekday() >= 5:
            return []
        iso = t.date().isoformat()
        mod = t.hour * 60 + t.minute
        locked = []
        with self.lock:
            if self.day is None or self.day.get("day") != iso:
                if self.day and self.day.get("day") and any(self.day["slots"].get(k) for k, _ in SLOTS):
                    self._archive(self.day)
                self.day = self._blank(iso)
            changed = False
            ch = side_change(metrics)
            bullish = (snap or {}).get("bullish") if isinstance(snap, dict) else None
            for i, (key, start) in enumerate(SLOTS):
                end = start + SLOT_WINDOWS[key]   # B308: the 9:20 window is 10 min and may overlap 9:25 - a full chain pass of 54 names takes ~3 min and Dhan 502s skip names; only 12/54 names made the 5-minute window on 30 Nov
                if start <= mod < end and name not in self.day["slots"][key]:
                    if ch["ce"] is None and ch["pe"] is None:
                        continue                                  # nothing usable yet: keep waiting inside the window
                    self.day["slots"][key][name] = {"t": int(now), "b": bullish if _num(bullish) else None, "lean": lean_word(bullish),
                                                    "ce": ch["ce"], "pe": ch["pe"], "px": price if _num(price) else None}
                    locked.append(key)
                    changed = True
            if CLOSE_FROM <= mod < CLOSE_TO and _num(price):
                self.day["close"][name] = price
                changed = True
            if changed:
                self._write(self.path, self.day)
        return locked

    def snapshot(self):
        with self.lock:
            return json.loads(json.dumps(self.day)) if self.day else {"v": 1, "day": None, "slots": {k: {} for k, _ in SLOTS}, "close": {}}

    def history(self):
        try:
            with open(self.hist_path, "r", encoding="utf-8") as fh:
                h = json.load(fh)
            return h if isinstance(h, list) else []
        except (OSError, ValueError):
            return []


def score(day, slot="0920"):
    """For one day and slot: per name, did the lean match the move from the lock price to the close? -> (hits, total, no_lean)"""
    hits = total = none = 0
    for name, r in ((day or {}).get("slots", {}).get(slot) or {}).items():
        close = (day.get("close") or {}).get(name)
        if not (_num(close) and _num(r.get("px")) and r["px"] > 0):
            continue
        if r.get("lean") in (None, "NONE"):
            none += 1
            continue
        move = close - r["px"]
        if move == 0:
            continue
        total += 1
        hits += 1 if (move > 0) == (r["lean"] == "BULL") else 0
    return hits, total, none


def summary_lines(day, history=None, slot="0920"):
    """Lines for the server report."""
    if not day or not day.get("day"):
        return ["OI लॉक: आज का लॉक अभी नहीं बना (9:15 / 9:20 / 9:25 पर बनता है)"]
    out = []
    for key, _ in SLOTS:
        rows = day["slots"].get(key) or {}
        bull = sum(1 for r in rows.values() if r.get("lean") == "BULL")
        bear = sum(1 for r in rows.values() if r.get("lean") == "BEAR")
        out.append("OI लॉक %s:%s • %d नाम लॉक • तेज़ी की ओर %d • मंदी की ओर %d • साफ़ नहीं %d" % (key[:2], key[2:], len(rows), bull, bear, len(rows) - bull - bear))
    for idx in ("NIFTY", "BANKNIFTY", "SENSEX"):
        r = (day["slots"].get("0920") or {}).get(idx)
        if r:
            out.append("  %s 9:20 • कॉल ΔOI %s%% • पुट ΔOI %s%% • %s" % (idx, "—" if r.get("ce") is None else "%+.1f" % r["ce"], "—" if r.get("pe") is None else "%+.1f" % r["pe"],
                                                                      {"BULL": "तेज़ी की ओर", "BEAR": "मंदी की ओर", "NONE": "साफ़ नहीं", None: "—"}[r.get("lean")]))
    days = list(history or []) + [day]
    for d in days[-6:]:
        h, n, z = score(d)
        if n or z:
            out.append("  %s: 9:20 का लॉक बंद भाव से %d/%d मिला (%d में साफ़ रुझान नहीं)" % (d.get("day"), h, n, z))
    return out

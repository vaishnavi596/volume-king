"""B308 OI timeline (server only; display/study only - NEVER a vote, never read by advice code).

The 9:20 OI lock tells how the market leaned at 9:20. This keeps the whole day behind it, so the lock can be judged honestly:
every name (3 indices + 51 shares) gets a compact row [minute, price, call-OI-change %, put-OI-change %] at most every GAP_MIN minutes
between 09:15 and 15:35 IST. After the close each day is analysed once (did the 9:20 lean hold to the close? how far did the market
go with / against it? did the lean flip by 11:00 / 13:00?) and the small result is kept for ever in oi-timeline-study.json, so the
25-day answer builds up by itself day after day. Pure Python + gzip files in the private directory; no network, no orders."""
import gzip
import json
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
FROM_MIN, TO_MIN = 9 * 60 + 15, 15 * 60 + 35
GAP_MIN = 3
FLUSH_S = 60
KEEP_DAYS = 800
LOCK_MIN = 9 * 60 + 20
CHECKS = (("1100", 11 * 60), ("1300", 13 * 60))
CLOSE_FROM, CLOSE_TO = 15 * 60 + 15, 15 * 60 + 35
NEUTRAL_BAND = 2.0          # |put% - call%| below this = no clear OI lean


def _num(x):
    return type(x) in (int, float) and x == x and abs(x) != float("inf")


def _atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.chmod(tmp, 0o600)
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _read(path, gz=False):
    try:
        raw = Path(path).read_bytes()
        return json.loads(gzip.decompress(raw) if gz else raw)
    except (OSError, ValueError, EOFError):
        return None


def lean_of(ce, pe):
    """Put OI building faster than call OI = bullish lean (support), the other way = bearish."""
    if not (_num(ce) and _num(pe)):
        return None
    d = pe - ce
    return "BULL" if d > NEUTRAL_BAND else "BEAR" if d < -NEUTRAL_BAND else "NONE"


def analyse(rows):
    """rows: [[min, px, ce, pe], ...] of ONE name for one day -> dict or None.
    lock = first row at/after 9:20 that has an OI lean; close = last price in 15:15-15:35."""
    rows = [r for r in rows if isinstance(r, (list, tuple)) and len(r) >= 4 and _num(r[1])]
    rows.sort(key=lambda r: r[0])
    lock = next((r for r in rows if r[0] >= LOCK_MIN and lean_of(r[2], r[3]) is not None), None)
    closes = [r for r in rows if CLOSE_FROM <= r[0] <= CLOSE_TO]
    if lock is None or not closes or lock[1] <= 0:
        return None
    lean = lean_of(lock[2], lock[3])
    px0, close = float(lock[1]), float(closes[-1][1])
    after = [float(r[1]) for r in rows if r[0] >= lock[0]]
    sign = 1 if lean == "BULL" else -1 if lean == "BEAR" else 0
    out = {"lean": lean, "px": round(px0, 2), "close": round(close, 2), "at": lock[0],
           "move_pct": round(100.0 * (close - px0) / px0, 3),
           "hi_pct": round(100.0 * (max(after) - px0) / px0, 3), "lo_pct": round(100.0 * (min(after) - px0) / px0, 3)}
    if sign:
        out["hit"] = bool((close > px0) == (sign > 0)) if close != px0 else None
        out["fav_pct"] = round(max(100.0 * sign * (p - px0) / px0 for p in after), 3)
        out["adv_pct"] = round(min(100.0 * sign * (p - px0) / px0 for p in after), 3)
    for key, minute in CHECKS:
        r = next((x for x in rows if x[0] >= minute and x[0] <= minute + 25), None)
        out["lean" + key] = lean_of(r[2], r[3]) if r else None
    return out


CAL_BUCKETS = ((0, 20), (20, 40), (40, 60), (60, 80), (80, 101))
CAL_AHEAD_MIN = 20
CAL_FLAT_PCT = 0.02          # a move smaller than this (in %) after 20 minutes counts as flat and is not scored


def calibration(rows):
    """Rows of ONE name with a bullish % (5th value): for each reading, did the price go up 20 minutes later? -> {bucket: [n, up]}.
    This is the 'the app said X% bullish - how often did the market really rise' table; it is a score check, not a probability promise."""
    rows = sorted([r for r in rows if isinstance(r, (list, tuple)) and len(r) >= 5 and _num(r[1]) and r[1] > 0], key=lambda r: r[0])
    out = {}
    for i, r in enumerate(rows):
        if not _num(r[4]) or r[0] < LOCK_MIN or r[0] > 15 * 60 + 10:
            continue
        nxt = next((x for x in rows[i + 1:] if x[0] >= r[0] + CAL_AHEAD_MIN and x[0] <= r[0] + CAL_AHEAD_MIN + 12), None)
        if nxt is None:
            continue
        mv = 100.0 * (nxt[1] - r[1]) / r[1]
        if abs(mv) < CAL_FLAT_PCT:
            continue
        key = next("%d-%d" % (lo, min(hi, 100)) for lo, hi in CAL_BUCKETS if lo <= r[4] < hi)
        b = out.setdefault(key, [0, 0])
        b[0] += 1
        b[1] += 1 if mv > 0 else 0
    return out


def summarise(day_analysis):
    """{name: analyse(...)} -> compact day summary used for the 25-day table."""
    hit = tot = flip11 = flip13 = held11 = held13 = nolean = 0
    fav = []
    adv = []
    idx = {}
    for name, a in day_analysis.items():
        if not a:
            continue
        if a["lean"] in (None, "NONE"):
            nolean += 1
        else:
            if a.get("hit") is not None:
                tot += 1
                hit += 1 if a["hit"] else 0
            if _num(a.get("fav_pct")):
                fav.append(a["fav_pct"])
                adv.append(a["adv_pct"])
            for key in ("1100", "1300"):
                v = a.get("lean" + key)
                if v in ("BULL", "BEAR"):
                    same = v == a["lean"]
                    if key == "1100":
                        held11 += same
                        flip11 += (not same)
                    else:
                        held13 += same
                        flip13 += (not same)
        if name in ("NIFTY", "BANKNIFTY", "SENSEX"):
            idx[name] = {k: a.get(k) for k in ("lean", "move_pct", "hit", "fav_pct", "adv_pct", "hi_pct", "lo_pct")}
    return {"hit": hit, "total": tot, "nolean": nolean, "held11": held11, "flip11": flip11, "held13": held13, "flip13": flip13,
            "avg_fav": round(sum(fav) / len(fav), 3) if fav else None, "avg_adv": round(sum(adv) / len(adv), 3) if adv else None,
            "idx": idx}


class OiTimeline:
    def __init__(self, base, clock=time.time):
        self.base = Path(base)
        self.clock = clock
        self.lock = threading.Lock()
        self.day = None            # iso date of the file in memory
        self.names = {}
        self.last = {}             # name -> last recorded minute
        self.dirty = False
        self.flushed_at = 0.0
        self.analysed = set()

    def path(self, day):
        return self.base / ("oi-timeline-%s.json.gz" % day)

    def study_path(self):
        return self.base / "oi-timeline-study.json"

    def _load_day(self, iso):
        data = _read(self.path(iso), gz=True)
        self.day = iso
        self.names = data.get("names", {}) if isinstance(data, dict) else {}
        self.last = {n: r[-1][0] for n, r in self.names.items() if r}
        self.dirty = False

    def _flush(self, force=False, now=None):
        now = now if now is not None else self.clock()
        if not self.dirty or not self.day:
            return
        if not force and now - self.flushed_at < FLUSH_S:
            return
        _atomic(self.path(self.day), gzip.compress(json.dumps({"v": 1, "day": self.day, "names": self.names}, separators=(",", ":")).encode()))
        self.dirty = False
        self.flushed_at = now

    def record(self, name, price, ce, pe, now=None, bull=None):
        """Call after every chain reading of `name`. Returns True when a row was stored."""
        now = now or self.clock()
        t = datetime.fromtimestamp(now, IST)
        if t.weekday() >= 5:
            return False
        mod = t.hour * 60 + t.minute
        if not (FROM_MIN <= mod <= TO_MIN) or not _num(price):
            return False
        if not (_num(ce) or _num(pe)):
            return False
        iso = t.date().isoformat()
        with self.lock:
            if self.day != iso:
                self._flush(force=True, now=now)
                self._load_day(iso)
                self._prune()
            if mod - self.last.get(name, -99) < GAP_MIN:
                return False
            self.names.setdefault(name, []).append([mod, round(float(price), 2), ce if _num(ce) else None, pe if _num(pe) else None,
                                                    int(round(bull)) if _num(bull) else None])
            self.last[name] = mod
            self.dirty = True
            self._flush(now=now)
        return True

    def flush(self):
        with self.lock:
            self._flush(force=True)

    def _prune(self):
        try:
            files = sorted(self.base.glob("oi-timeline-????-??-??.json.gz"))
            for f in files[:-KEEP_DAYS]:
                f.unlink()
        except OSError:
            pass

    def study(self):
        data = _read(self.study_path())
        return data if isinstance(data, list) else []

    def analyse_day(self, iso, force=False):
        """Analyse one finished day once and append it to the study file. -> summary or None."""
        if not force and (iso in self.analysed or any(d.get("day") == iso for d in self.study())):
            return None
        with self.lock:
            if self.day == iso:
                self._flush(force=True)
        data = _read(self.path(iso), gz=True)
        names = data.get("names") if isinstance(data, dict) else None
        if not names:
            return None
        per = {n: analyse(r) for n, r in names.items()}
        cal = {}
        for r in names.values():
            for k, (n_, up_) in calibration(r).items():
                b = cal.setdefault(k, [0, 0])
                b[0] += n_
                b[1] += up_
        done = [a for a in per.values() if a]
        if len(done) < 5:           # a half-recorded day is not a result
            return None
        s = summarise(per)
        s["day"], s["names"], s["cal"] = iso, len(done), cal
        study = [d for d in self.study() if d.get("day") != iso] + [s]
        _atomic(self.study_path(), json.dumps(study[-KEEP_DAYS:], ensure_ascii=False, separators=(",", ":")).encode())
        self.analysed.add(iso)
        return s

    def tick(self, now=None):
        """Housekeeping: flush; after 15:45 IST on a weekday analyse today (once)."""
        now = now or self.clock()
        t = datetime.fromtimestamp(now, IST)
        with self.lock:
            self._flush(now=now)
        if t.weekday() < 5 and t.hour * 60 + t.minute >= 15 * 60 + 45:
            return self.analyse_day(t.date().isoformat())
        return None


def report_lines(base):
    """Lines for the server report: today's coverage + the 25-day table of how the 9:20 lean did."""
    base = Path(base)
    study = _read(base / "oi-timeline-study.json")
    study = study if isinstance(study, list) else []
    today = datetime.now(IST).date().isoformat()
    rows = _read(base / ("oi-timeline-%s.json.gz" % today), gz=True)
    out = []
    if isinstance(rows, dict) and rows.get("names"):
        names = rows["names"]
        out.append("OI-टाइमलाइन आज: %d नाम • %d पंक्तियाँ (9:15–15:35, हर ~%d मिनट)" % (len(names), sum(len(v) for v in names.values()), GAP_MIN))
    else:
        out.append("OI-टाइमलाइन आज: अभी कोई पंक्ति नहीं (बाज़ार खुलने पर बनेगी)")
    if not study:
        out.append("OI-टाइमलाइन अध्ययन: पहला दिन 15:45 के बाद बनेगा; 25 दिन पूरे होने तक यह रुझान है, सबूत नहीं")
        return out
    last = study[-25:]
    hit = sum(d.get("hit", 0) for d in last)
    tot = sum(d.get("total", 0) for d in last)
    out.append("OI 9:20 लॉक अध्ययन (%d दिन): बंद भाव तक सही %d/%d%s" % (len(last), hit, tot, " (%.0f%%)" % (100.0 * hit / tot) if tot else ""))
    cal = {}
    for d in last:
        for k, (n_, up_) in (d.get("cal") or {}).items():
            b = cal.setdefault(k, [0, 0])
            b[0] += n_
            b[1] += up_
    if cal:
        out.append("सटीकता-तालिका (ऐप का बुलिश %% बनाम 20 मिनट बाद असल में ऊपर, %d दिन): " % len(last) + " • ".join(
            "%s%%→%s" % (k, ("%d%% (%d बार)" % (100.0 * v[1] / v[0], v[0])) if v[0] else "—") for k, v in sorted(cal.items(), key=lambda kv: int(kv[0].split("-")[0]))))
    for d in last[-5:]:
        fav = d.get("avg_fav")
        adv = d.get("avg_adv")
        out.append("  %s: सही %s/%s • साथ की औसत चाल %s%% • उल्टी औसत चाल %s%% • 11 बजे तक वही %s/%s" % (
            d.get("day"), d.get("hit"), d.get("total"), "—" if fav is None else "%+.2f" % fav, "—" if adv is None else "%+.2f" % adv,
            d.get("held11"), (d.get("held11", 0) or 0) + (d.get("flip11", 0) or 0)))
    return out

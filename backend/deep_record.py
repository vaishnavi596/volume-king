"""B551 (owner 12 Dec "जोड़ दें"): the deep record - RECORDS ONLY, never votes, never places or changes an order.

One small append-only file per IST day (deep-YYYYMMDD.jsonl) in the private folder, written straight to disk (nothing is
kept in memory, the server has 945 MB). Rows:
  k=entry  every real paper trade at entry: each box's lean, each filter's vote, ADX / VIX / IV / OI lean, NIFTY's move,
           how far the underlying already ran (ATR), premium strength, bid / ask of the bought contract
  k=exit   the same trade at its exit (price, reason, P&L, bid / ask)
  k=p      once a minute while a trade is open: premium, OI, IV, bid / ask of that contract (chain age in seconds)
  k=twin   every paper shadow (inverted twin, weighted vote, trend day ...) when it closes - kept for ever, not only the last 400
Files older than 2 days are gzipped; files older than 90 days are removed. Switch off with BOTKING_DEEP_REC=0."""
import gzip
import json
import os
import shutil
import threading
import time
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
ON = os.environ.get("BOTKING_DEEP_REC", "1") != "0"
KEEP_DAYS = 90
GZIP_AFTER_DAYS = 2
MAX_LINE = 4000
PREFIX = "deep-"


def _clean(x, depth=0):
    """JSON-safe copy: finite numbers, short strings, small lists / dicts (never a secret: callers pass market data only)."""
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, (int, float)):
        return round(x, 4) if x == x and abs(x) != float("inf") else None
    if isinstance(x, str):
        return x[:200]
    if depth >= 3:
        return None
    if isinstance(x, (list, tuple)):
        return [_clean(v, depth + 1) for v in list(x)[:60]]
    if isinstance(x, dict):
        return {str(k)[:40]: _clean(v, depth + 1) for k, v in list(x.items())[:60]}
    return str(x)[:80]


def leg_quote(chain, strike, side):
    """(ltp, oi, iv, bid, ask) of one contract from the stored ATM window, or None. Missing fields stay None (never invented)."""
    rows = (chain or {}).get("rows") if isinstance(chain, dict) else None
    if not rows:
        return None
    try:
        row = min(rows, key=lambda r: abs(float(r.get("strike")) - float(strike)))
    except (TypeError, ValueError):
        return None
    if abs(float(row.get("strike") or 0) - float(strike)) > 0.01:
        return None
    leg = row.get("ce" if str(side).upper() == "CE" else "pe") or {}
    return {"ltp": leg.get("last_price"), "oi": leg.get("oi"), "iv": leg.get("iv"), "bid": leg.get("bid"), "ask": leg.get("ask")}


def votes_by_filter(scan_row):
    """Each filter's own 5m vote: {"VWAP": 1, "RSI 14": -1, ...}."""
    out = {}
    for v in ((scan_row or {}).get("5m") or {}).get("votes") or []:
        if isinstance(v, (list, tuple)) and len(v) == 2 and isinstance(v[0], str) and v[1] in (-1, 0, 1):
            out[v[0][:24]] = v[1]
    return out


class DeepRecord:
    def __init__(self, folder, clock=time.time):
        self.folder = folder
        self.clock = clock
        self.lock = threading.Lock()
        self.rows_today = 0
        self.day = None
        self.last_error = None
        self._tidied = None
        self._last_p = {}

    def _path(self, day):
        return os.path.join(self.folder, "%s%s.jsonl" % (PREFIX, day))

    def write(self, kind, rec, now=None):
        if not ON or not self.folder:
            return False
        now = now or self.clock()
        day = datetime.fromtimestamp(now, IST).strftime("%Y%m%d")
        try:
            line = json.dumps(dict(_clean(rec) or {}, k=kind, t=int(now)), ensure_ascii=False, separators=(",", ":"))
            if len(line) > MAX_LINE:
                line = json.dumps({"k": kind, "t": int(now), "cut": True, "id": str((rec or {}).get("id"))[:40]}, separators=(",", ":"))
            with self.lock:
                if day != self.day:
                    self.day, self.rows_today = day, 0
                    self._tidy(now)
                os.makedirs(self.folder, exist_ok=True)
                with open(self._path(day), "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
                self.rows_today += 1
            return True
        except Exception as exc:   # recording must never break the bot
            self.last_error = type(exc).__name__
            return False

    def minute(self, pid, rec, now=None):
        """At most one k=p row per trade per minute."""
        now = now or self.clock()
        if now - self._last_p.get(pid, 0) < 55:
            return False
        self._last_p[pid] = now
        if len(self._last_p) > 200:
            self._last_p = {k: v for k, v in self._last_p.items() if now - v < 3600}
        return self.write("p", dict(rec or {}, id=pid), now)

    def _tidy(self, now):
        today = datetime.fromtimestamp(now, IST).date()
        if self._tidied == today:
            return
        self._tidied = today
        try:
            names = os.listdir(self.folder)
        except OSError:
            return
        for f in names:
            if not f.startswith(PREFIX):
                continue
            stem = f[len(PREFIX):].split(".")[0]
            try:
                d = datetime.strptime(stem, "%Y%m%d").date()
            except ValueError:
                continue
            full = os.path.join(self.folder, f)
            age = (today - d).days
            try:
                if age > KEEP_DAYS:
                    os.remove(full)
                elif age >= GZIP_AFTER_DAYS and f.endswith(".jsonl"):
                    with open(full, "rb") as src, gzip.open(full + ".gz.tmp", "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    os.replace(full + ".gz.tmp", full + ".gz")
                    os.remove(full)
            except OSError:
                pass

    def status_line(self, now=None):
        now = now or self.clock()
        day = datetime.fromtimestamp(now, IST).strftime("%Y%m%d")
        counts = {}
        size = 0
        try:
            p = self._path(day)
            size = os.path.getsize(p)
            with open(p, "r", encoding="utf-8") as fh:
                for ln in fh:
                    i = ln.find('"k":"')
                    if i >= 0:
                        k = ln[i + 5:ln.find('"', i + 5)]
                        counts[k] = counts.get(k, 0) + 1
        except OSError:
            pass
        files = 0
        try:
            files = sum(1 for f in os.listdir(self.folder) if f.startswith(PREFIX))
        except OSError:
            pass
        if not ON:
            return "गहरा रिकॉर्ड: बंद (BOTKING_DEEP_REC=0)"
        return "गहरा रिकॉर्ड (सिर्फ़ दर्ज, सौदे पर असर नहीं): आज प्रवेश %d • निकास %d • हर-मिनट %d • शैडो %d • %d KB • फ़ाइलें %d%s" % (
            counts.get("entry", 0), counts.get("exit", 0), counts.get("p", 0), counts.get("twin", 0), size // 1024, files,
            (" • त्रुटि " + self.last_error) if self.last_error else "")

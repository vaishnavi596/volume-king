"""B297 history bank (server only; pure Python + gzip files; reads the runner's own private files, never calls Dhan, never places an order).

Why: the app should learn from its own experience instead of asking for history again and again. Every trading day it keeps, in the private
directory (outside the code, so installs/uninstalls/updates never touch it):
  * snapshots at 09:20, then every 30-60 minutes to 15:20, and 15:32 IST (13 a day, B308): the six boxes of all 54 names, prices, option-chain summaries
    (PCR, max pain, OI totals, the 7 ATM strikes with previous OI), scanner top/Super Five and per-name 5m bias, the OI lock;
  * after the close: the whole day's 1-minute candles of every name.
Nothing here feeds back into votes or advice; it is raw experience for later study (hit rates, OI behaviour, what the market did next day)."""
import gzip
import json
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
SLOTS = (("0920", 9 * 60 + 20), ("1000", 10 * 60), ("1030", 10 * 60 + 30), ("1100", 11 * 60), ("1130", 11 * 60 + 30), ("1200", 12 * 60),
         ("1300", 13 * 60), ("1330", 13 * 60 + 30), ("1400", 14 * 60), ("1430", 14 * 60 + 30), ("1500", 15 * 60), ("1520", 15 * 60 + 20),
         ("1532", 15 * 60 + 32))   # B308: 13 snapshots a day (was 6): the owner wants every OI / move step from 9:20 to the close kept
SLOT_WINDOW_MIN = 12        # a slot is written if the runner is alive within 12 minutes after it (restarts, slow cycles)
KEEP_DAYS = 800
MAX_DAY_BYTES = 3_000_000


def _read(path, gz=False):
    try:
        raw = Path(path).read_bytes()
        return json.loads(gzip.decompress(raw) if gz else raw)
    except (OSError, ValueError, EOFError):
        return None


def _atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, str(path))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _compact_boxes(table):
    out = {}
    for name, r in ((table or {}).get("rows") or {}).items():
        if not isinstance(r, dict):
            continue
        row = {}
        for k in ("T", "C", "F", "N", "O"):
            v = r.get(k)
            if isinstance(v, dict):
                row[k] = {x: v[x] for x in ("b", "s", "buildup", "n", "pcr", "expiry", "heads") if x in v}
        if isinstance(r.get("M"), dict):
            row["M"] = r["M"]
        if r.get("news_tone"):
            row["tone"] = r["news_tone"]
        if row:
            out[name] = row
    return out


def _compact_chains(table):
    out = {}
    for name, r in ((table or {}).get("rows") or {}).items():
        m = (r or {}).get("metrics") if isinstance(r, dict) and "metrics" in r else r
        if not isinstance(m, dict):
            continue
        row = {k: m.get(k) for k in ("ce_oi", "pe_oi", "pcr", "max_pain", "strike_count") if k in m}
        win = (m.get("atm_window") or {}).get("rows") if isinstance(m.get("atm_window"), dict) else None
        if isinstance(win, list):
            row["atm"] = [[w.get("strike"), (w.get("ce") or {}).get("oi"), (w.get("ce") or {}).get("previous_oi"),
                           (w.get("pe") or {}).get("oi"), (w.get("pe") or {}).get("previous_oi")] for w in win if isinstance(w, dict)]
        if isinstance(r, dict) and r.get("expiry"):
            row["expiry"] = r["expiry"]
        out[name] = row
    return out


def _compact_scanner(table):
    rows = {}
    for name, r in ((table or {}).get("rows") or {}).items():
        f = (r or {}).get("5m") if isinstance(r, dict) else None
        if isinstance(f, dict):
            rows[name] = [f.get("bias"), f.get("score"), f.get("count")]
    return {"5m": rows, "top5": (table or {}).get("top5"), "super5": (table or {}).get("super5")}


class HistoryBank:
    def __init__(self, base, clock=time.time):
        self.base = Path(base)
        self.dir = self.base / "history-bank"
        self.clock = clock
        self.lock = threading.Lock()

    def day_path(self, day):
        return self.dir / (day + ".json.gz")

    def candle_path(self, day):
        return self.dir / (day + "-candles.json.gz")

    def tick(self, now=None):
        """Write every slot that is due and not yet written today. Returns the list of slot keys written."""
        now = now or self.clock()
        t = datetime.fromtimestamp(now, IST)
        if t.weekday() >= 5:
            return []
        day, mod = t.date().isoformat(), t.hour * 60 + t.minute
        written = []
        with self.lock:
            rec = _read(self.day_path(day), gz=True) or {"v": 1, "day": day, "slots": {}}
            for key, start in SLOTS:
                if not (start <= mod < start + SLOT_WINDOW_MIN) or key in rec["slots"]:
                    continue
                boxes = _read(self.base / "boxes-latest.json")
                if key != "1532" and not (isinstance(boxes, dict) and boxes.get("market_open")):
                    continue                                    # holiday or feed down: nothing worth keeping
                if key == "1532" and not rec["slots"]:
                    continue                                    # no earlier slot today -> not a trading day
                snap = {"at": int(now),
                        "boxes": _compact_boxes(boxes),
                        "quotes": {k: [v.get("ltp"), v.get("chg")] for k, v in ((_read(self.base / "quotes-latest.json") or {}).get("rows") or {}).items() if isinstance(v, dict)},
                        "chains": _compact_chains(_read(self.base / "chains-latest.json")),
                        "scanner": _compact_scanner(_read(self.base / "scanner-latest.json")),
                        "oi_lock": (_read(self.base / "oi-lock.json") or {}).get("slots")}
                rec["slots"][key] = snap
                written.append(key)
                if key == "1532":
                    self._save_candles(day)
            if written:
                data = gzip.compress(json.dumps(rec, separators=(",", ":")).encode("utf-8"), 6)
                if len(data) <= MAX_DAY_BYTES:
                    _atomic(self.day_path(day), data)
                    self._prune()
                else:
                    written = []
        return written

    def _save_candles(self, day):
        cd = _read(self.base / "candles-latest.json.gz", gz=True) or {}
        start = datetime.fromisoformat(day).replace(tzinfo=IST).timestamp()
        end = start + 86400
        bars = {}
        for name, rows in (cd.get("bars") or {}).items():
            today = [b for b in rows if isinstance(b, (list, tuple)) and len(b) >= 6 and start <= b[0] < end]
            if today:
                bars[name] = today
        if bars:
            data = gzip.compress(json.dumps({"v": 1, "day": day, "interval": 1, "bars": bars}, separators=(",", ":")).encode("utf-8"), 6)
            if len(data) <= 6_000_000:
                _atomic(self.candle_path(day), data)

    def _prune(self):
        try:
            days = sorted(p.name[:10] for p in self.dir.glob("????-??-??.json.gz"))
            for old in days[:-KEEP_DAYS]:
                for p in (self.day_path(old), self.candle_path(old)):
                    try:
                        p.unlink()
                    except OSError:
                        pass
        except OSError:
            pass

    def days(self):
        try:
            return sorted(p.name[:10] for p in self.dir.glob("????-??-??.json.gz"))
        except OSError:
            return []

    def get(self, day, candles=False):
        day = str(day)[:10]
        if len(day) != 10 or not day.replace("-", "").isdigit():
            return None
        return _read(self.candle_path(day) if candles else self.day_path(day), gz=True)

    def stats(self):
        days = self.days()
        total = 0
        try:
            total = sum(p.stat().st_size for p in self.dir.glob("*.json.gz"))
        except OSError:
            pass
        return {"days": len(days), "first": days[0] if days else None, "last": days[-1] if days else None, "bytes": total}


def summary_lines(bank):
    s = bank.stats()
    if not s["days"]:
        return ["इतिहास बैंक: अभी कोई दिन नहीं (पहला दिन आज 9:20 के बाद बनेगा)"]
    return ["इतिहास बैंक: %d दिन (%s से %s) • %d KB" % (s["days"], s["first"], s["last"], round(s["bytes"] / 1024))]

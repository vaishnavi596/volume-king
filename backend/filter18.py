"""B299 '18 फ़िल्टर' lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five/scanner code).

At 9:20 IST the first option-chain reading of NIFTY, BANKNIFTY and SENSEX is combined with the previous session's candles
into up to 18 yes/no votes (bull +1 / bear -1 / neutral 0 / None = no data on the server). Indicators that need data the server does
not collect (VWAP, premium candles, depth, theta, SMC) stay None - nothing is invented. B332: Volume (put vs call volume near the ATM), IV
(ATM put vs call implied volatility) and VIX (India VIX day change) are filled from data the server already reads.
Near the close the last price is kept, so the lock can be scored. Pure Python + one JSON file; no network, no orders."""
import json
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
NAMES = ("NIFTY", "BANKNIFTY", "SENSEX")
SLOT_START, SLOT_END = 9 * 60 + 20, 9 * 60 + 28
CLOSE_FROM, CLOSE_TO = 15 * 60 + 20, 15 * 60 + 31
KEEP_DAYS = 10
MOVE_PCT = 0.10          # spot/price-action move that counts as a direction
NEAR_PCT = 0.15          # 'near' a pivot level
# B339 (owner 02 Dec 22:12): only filters that can carry data. Theta, VWAP spot/premium, EMA9 premium, Depth and SMC were always empty
# (the server does not collect their inputs) and were removed from the count: 18 -> 12. Add one back only together with its data feed.
INDICATORS = (("oi", "OI"), ("oichg", "OI बदलाव %"), ("pcr", "PCR"), ("pivot", "Pivot"), ("res", "Resistance"),
              ("spot", "Spot"), ("volume", "Volume"), ("pa", "Price Action"), ("vix", "VIX"),
              ("fib", "Fibonacci"), ("sup", "Support"), ("iv", "IV"))
LABEL = dict(INDICATORS)


def _num(x):
    return type(x) in (int, float) and x == x and abs(x) != float("inf")


def _sign(x, edge=0.0):
    return 1 if x > edge else -1 if x < -edge else 0


def sessions(bars, now):
    """-> (today_bars_up_to_now, prev_session_bars) from [t,o,h,l,c,v] 1m bars (t = epoch seconds)."""
    today = datetime.fromtimestamp(now, IST).date()
    by = {}
    for b in bars or []:
        if isinstance(b, (list, tuple)) and len(b) >= 5 and all(_num(x) for x in b[:5]):
            by.setdefault(datetime.fromtimestamp(b[0], IST).date(), []).append(b)
    cur = [b for b in by.get(today, []) if b[0] <= now]
    older = sorted(d for d in by if d < today)
    return cur, (by[older[-1]] if older else [])


def levels(prev):
    if not prev:
        return None
    hi, lo, cl = max(b[2] for b in prev), min(b[3] for b in prev), prev[-1][4]
    p = (hi + lo + cl) / 3.0
    return {"hi": hi, "lo": lo, "cl": cl, "p": p, "r1": 2 * p - lo, "s1": 2 * p - hi}


def compute(snap, metrics, bars, price, now, vix=None):
    """-> dict of indicator votes + totals. Every vote is +1 / -1 / 0 or None (no data)."""
    ind = {k: None for k, _ in INDICATORS}
    bullish = (snap or {}).get("bullish") if isinstance(snap, dict) else None
    if _num(bullish):
        ind["oi"] = 1 if bullish >= 60 else -1 if bullish <= 40 else 0
    m = metrics if isinstance(metrics, dict) else {}
    try:
        from oi_lock import side_change
        ch = side_change(m)
    except Exception:
        ch = {"ce": None, "pe": None}
    if ch["ce"] is not None and ch["pe"] is not None:
        ind["oichg"] = _sign(ch["pe"] - ch["ce"], 0.5)          # puts building faster than calls = support
    pcr = m.get("pcr")
    if _num(pcr):
        ind["pcr"] = 1 if pcr >= 1.1 else -1 if pcr <= 0.9 else 0
    rows = ((m.get("atm_window") or {}).get("rows") or []) if isinstance(m.get("atm_window"), dict) else []
    if rows:
        atm = (m.get("atm_window") or {}).get("atm")
        near = sorted(rows, key=lambda r: abs((r.get("strike") or 0) - (atm or 0)))[:7]
        cv = [r["ce"]["volume"] for r in near if _num((r.get("ce") or {}).get("volume"))]
        pv = [r["pe"]["volume"] for r in near if _num((r.get("pe") or {}).get("volume"))]
        if len(cv) == len(pv) == len(near) and sum(cv) > 0 and sum(pv) > 0:
            ratio = sum(pv) / float(sum(cv))                       # more put volume than call volume = support (like PCR, but of today's traded volume)
            ind["volume"] = 1 if ratio >= 1.2 else -1 if ratio <= 0.8 else 0
        atm_row = next((r for r in rows if r.get("strike") == atm), None)
        if atm_row and _num((atm_row.get("ce") or {}).get("iv")) and _num((atm_row.get("pe") or {}).get("iv")):
            skew = atm_row["pe"]["iv"] - atm_row["ce"]["iv"]       # puts priced richer than calls = fear; calls richer = greed (IV is in % points)
            ind["iv"] = -1 if skew >= 1.0 else 1 if skew <= -1.0 else 0
    if isinstance(vix, dict) and _num(vix.get("chg")):
        ind["vix"] = -1 if vix["chg"] >= 2.0 else 1 if vix["chg"] <= -2.0 else 0   # VIX up 2%+ on the day = fear; down 2%+ = calm
    cur, prev = sessions(bars, now)
    lv = levels(prev)
    px = price if _num(price) and price > 0 else (cur[-1][4] if cur else None)
    if px and lv:
        ind["pivot"] = _sign(px - lv["p"])
        near = px * NEAR_PCT / 100.0
        ind["res"] = 1 if px >= lv["r1"] else -1 if lv["r1"] - px <= near else 0
        ind["sup"] = -1 if px <= lv["s1"] else 1 if px - lv["s1"] <= near else 0
        rng = lv["hi"] - lv["lo"]
        if rng > 0:
            pos = (px - lv["lo"]) / rng
            ind["fib"] = 1 if pos >= 0.618 else -1 if pos <= 0.382 else 0
        ind["spot"] = _sign((px - lv["cl"]) / lv["cl"] * 100.0, MOVE_PCT)
    if px and cur:
        ind["pa"] = _sign((px - cur[0][1]) / cur[0][1] * 100.0, MOVE_PCT)
    bull = sum(1 for v in ind.values() if v == 1)
    bear = sum(1 for v in ind.values() if v == -1)
    computed = sum(1 for v in ind.values() if v is not None)
    lean = "BULL" if bull > bear else "BEAR" if bear > bull else "NONE"
    top = max(bull, bear)
    grade = "STRONG" if computed >= 8 and top / computed >= 0.75 else "MID" if computed >= 6 and top / computed >= 0.6 else "NONE"
    if grade == "NONE":
        lean = "NONE"
    return {"ind": ind, "total": len(INDICATORS), "bull": bull, "bear": bear, "computed": computed, "lean": lean, "grade": grade,
            "px": px if _num(px) else None}


class Filter18Lock:
    def __init__(self, path, clock=time.time):
        self.path = str(path)
        self.clock = clock
        self.lock = threading.Lock()
        self.day = None
        self.hist = []
        self._load()

    def _blank(self, iso):
        return {"v": 1, "day": iso, "lock": {}, "close": {}}

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                self.day = data.get("cur") if isinstance(data.get("cur"), dict) else None
                self.hist = [d for d in data.get("hist", []) if isinstance(d, dict)][-KEEP_DAYS:]
        except (OSError, ValueError):
            pass

    def _write(self):
        try:
            d = os.path.dirname(self.path) or "."
            fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"cur": self.day, "hist": self.hist[-KEEP_DAYS:]}, fh, separators=(",", ":"))
            os.replace(tmp, self.path)
        except OSError:
            pass

    def update(self, name, snap, metrics, bars, price, now=None, vix=None):
        """Call after each chain reading. Returns True when `name` was locked now."""
        if name not in NAMES:
            return False
        now = now or self.clock()
        t = datetime.fromtimestamp(now, IST)
        if t.weekday() >= 5:
            return False
        iso, mod = t.date().isoformat(), t.hour * 60 + t.minute
        with self.lock:
            if self.day is None or self.day.get("day") != iso:
                if self.day and self.day.get("lock"):
                    self.hist.append(self.day)
                    self.hist = self.hist[-KEEP_DAYS:]
                self.day = self._blank(iso)
            changed = locked = False
            if SLOT_START <= mod < SLOT_END and name not in self.day["lock"]:
                res = compute(snap, metrics, bars, price, now, vix)
                if res["computed"] >= 4 and res["ind"]["oi"] is not None:     # wait for a usable reading inside the window
                    res["t"] = int(now)
                    self.day["lock"][name] = res
                    changed = locked = True
            if CLOSE_FROM <= mod < CLOSE_TO and _num(price):
                self.day["close"][name] = price
                changed = True
            if changed:
                self._write()
        return locked

    def snapshot(self):
        with self.lock:
            return {"cur": self.day or {}, "hist": list(self.hist)}


def score(day):
    """-> (hits, total): locks with a lean whose close moved the same way as the lock price."""
    hits = total = 0
    for name, r in ((day or {}).get("lock") or {}).items():
        cl = ((day or {}).get("close") or {}).get(name)
        if r.get("lean") in ("BULL", "BEAR") and _num(cl) and _num(r.get("px")):
            total += 1
            if (cl > r["px"]) == (r["lean"] == "BULL") and cl != r["px"]:
                hits += 1
    return hits, total

#!/usr/bin/env python3
"""B439: closed-market SIMULATOR (paper only, never a real order).

Replays the last N trading days minute by minute through the REAL AutoBot + the REAL PaperEngine:
entry search, waiting orders, stop, averaging levels, trail / profit lock, target, money-flow exits, carry.

Data (fetched once per night from the local gateway, after the close):
  * 1-minute candles of each name (the same /clone-v2/market/candles the runner uses), 5-day chunks
  * 1-minute futures candles with open interest (money flow / F box)
What is NOT real (said in the report):
  * option premiums: Dhan's expired-option history is not entitled on this account, so a premium is
    Black-Scholes from the underlying (fixed IV per name, nearest weekly/monthly expiry)
  * option-chain money (call/put OI) and news: not available historically - the money guard runs on futures only
  * (B459) the PLAN and the order-book advice now come from the REAL trade_advisor (same context as the live gateway)
  * the data is always 'fresh' (this tests the trading logic, not the feed)

Run:  python3 sim_bot.py [--days 25] [--names NIFTY,BANKNIFTY,...] [--offline DIR]
Writes sim-latest.json in the private dir. Standard library only (Python 3.9).
"""
import bisect
import gzip
import json
import math
import os
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

if os.path.dirname(os.path.abspath(__file__)) not in sys.path:   # (tests already have it; never push it to the front there)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.environ.get("BOTKING_GATEWAY_ROOT", "/home/opc/botking-clone-v2-runtime"))   # auto_bot / paper engine live in the gateway runtime
import box_table  # noqa: E402
import trade_advisor as advisor  # noqa: E402
import market_flow  # noqa: E402
import auto_bot as ab  # noqa: E402
from auto_bot import AutoBot  # noqa: E402
from server_paper_positions import PaperEngine  # noqa: E402
from scanner_engine import analyze, server_filters  # noqa: E402
from v3_m_forward import m_lean  # noqa: E402
try:
    from v3_fut_buildup import futures_buildup  # noqa: E402
except ImportError:
    futures_buildup = None

IST = timezone(timedelta(hours=5, minutes=30))
PRIV = Path(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"))
OUT = PRIV / "sim-latest.json"
DATA_DIR = PRIV / "sim-data"
INDICES = ("NIFTY", "BANKNIFTY", "SENSEX")
DEFAULT_SHARES = ("RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "SBIN", "BAJFINANCE", "AXISBANK", "MARUTI",
                  "LT", "TECHM", "TITAN", "ADANIENT")   # B604: roster 36 - removed names swapped for kept ones
IV = {"NIFTY": 0.13, "BANKNIFTY": 0.15, "SENSEX": 0.14}
IV_SHARE = 0.28
LOT_DEFAULT = {"NIFTY": 65, "BANKNIFTY": 30, "SENSEX": 20}
SCANNER_BARS = 300
WARM_DAYS = 4
SIM_RAW_BARS = 800
SIM_WARM_EXTRA = 8
SPREAD = {"NIFTY": 0.004, "BANKNIFTY": 0.005, "SENSEX": 0.006}   # B462: half-spread of an option in % of its price (buy above / sell below the mid) - an assumption, no bid/ask is recorded yet
SPREAD_SHARE = 0.010


def half_spread(n):
    return float(os.environ.get("BOTKING_SIM_SPREAD", "1")) * SPREAD.get(n, SPREAD_SHARE)
SIM_MIN_BOXES = 3   # live needs 4 of 6 boxes; the sim has only 4 (T, C, M, F - no news / option-chain history), so 3 of 4


# ---------------- option model ----------------
def _ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_premium(spot, strike, years, iv, call):
    """Black-Scholes premium (rate 0). Never below 0.05 (the exchange tick)."""
    intrinsic = max(0.0, spot - strike) if call else max(0.0, strike - spot)
    if years <= 0 or iv <= 0 or spot <= 0:
        return round(max(0.05, intrinsic), 2)
    s = iv * math.sqrt(years)
    d1 = (math.log(spot / strike) + 0.5 * s * s) / s
    d2 = d1 - s
    px = spot * _ncdf(d1) - strike * _ncdf(d2) if call else strike * _ncdf(-d2) - spot * _ncdf(-d1)
    return round(max(0.05, px, intrinsic), 2)


def bs_delta(spot, strike, years, iv, call):
    if years <= 0 or iv <= 0:
        return 1.0 if (call and spot > strike) or (not call and spot < strike) else 0.0
    s = iv * math.sqrt(years)
    d1 = (math.log(spot / strike) + 0.5 * s * s) / s
    return _ncdf(d1) if call else _ncdf(d1) - 1.0


def _last_weekday(y, m, wd):
    d = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    while d.weekday() != wd:
        d -= timedelta(days=1)
    return d


def expiry_for(name, day):
    """Nearest expiry on/after `day`: NIFTY weekly Tuesday, SENSEX weekly Thursday, BANKNIFTY and shares monthly last Tuesday."""
    if name in ("NIFTY", "SENSEX"):
        wd = 1 if name == "NIFTY" else 3
        d = day
        while d.weekday() != wd:
            d += timedelta(days=1)
        return d
    e = _last_weekday(day.year, day.month, 1)
    if e < day:
        nm = date(day.year + (day.month == 12), day.month % 12 + 1, 1)
        e = _last_weekday(nm.year, nm.month, 1)
    return e


def strike_step(name, spot):
    if name == "NIFTY":
        return 50.0
    if name in ("BANKNIFTY", "SENSEX"):
        return 100.0
    for lim, st in ((250, 2.5), (500, 5.0), (1000, 10.0), (2500, 20.0), (5000, 50.0)):
        if spot < lim:
            return st
    return 100.0


# ---------------- data ----------------
def _post(path, body, key):
    from clone_signal_runner import post
    return post(path, body, key)


def fetch(key, names, days, today, sleep_s=0.8, log=print):
    """1m candles + 1m futures (with OI) for the last `days` trading days (+ warm-up), in 5-day chunks. One json.gz per name."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    span = int(days * 1.5) + WARM_DAYS + 3
    for n in names:
        bars, fut, oi = {}, {}, {}
        to = today   # after the close today's session is complete too
        while to >= today - timedelta(days=span):
            frm = to - timedelta(days=5)
            for path, body, sink in (("/clone-v2/market/candles", {"symbol": n, "interval": 1}, "b"),
                                     ("/clone-v2/market/futures/candles", {"underlying": n, "interval": 1}, "f")):
                b2 = dict(body, from_date=frm.isoformat(), to_date=to.isoformat())
                for _try in (0, 1, 2):
                    try:
                        r = _post(path, b2, key)
                        rows = r.get("bars") or []
                        if sink == "b":
                            for x in rows:
                                bars[int(x[0])] = x[:6]
                        else:
                            ois = r.get("oi") if isinstance(r.get("oi"), list) and len(r["oi"]) == len(rows) else None
                            for k, x in enumerate(rows):
                                fut[int(x[0])] = x[:6]
                                if ois:
                                    oi[int(x[0])] = ois[k]
                        break
                    except Exception as exc:
                        if "429" in str(exc):
                            time.sleep(14)
                            continue
                        break
                time.sleep(sleep_s)
            to = frm - timedelta(days=1)
        ts = sorted(bars)
        fts = sorted(fut)
        doc = {"name": n, "bars": [bars[t] for t in ts], "fut": [fut[t] for t in fts],
               "oi": [oi.get(t) for t in fts] if oi else None, "at": int(time.time())}
        with gzip.open(DATA_DIR / ("%s.json.gz" % n), "wt", encoding="utf-8") as fh:
            json.dump(doc, fh, separators=(",", ":"))
        log("SIM_FETCH %s bars=%d fut=%d oi=%s" % (n, len(doc["bars"]), len(doc["fut"]), bool(oi)))


def load(data_dir, names, keep_days=None):
    """B471: keep_days trims each series to the recent window (lean memory: the 1 GB server was killing the sim)."""
    import gc
    out = {}
    for n in names:
        p = Path(data_dir) / ("%s.json.gz" % n)
        try:
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            continue
        if keep_days and d.get("bars"):
            cut = d["bars"][-1][0] - keep_days * 86400 * 1.5
            d["bars"] = [b for b in d["bars"] if b[0] >= cut]
        if d.get("bars"):
            out[n] = d
        gc.collect()
    return out


def _day_of(ts):
    return datetime.fromtimestamp(ts, IST).date()


def _lots():
    try:
        from clone_signal_runner import load_lot_sizes
        v = load_lot_sizes(time.time()) or {}
        return {k: int(x) for k, x in v.items() if isinstance(x, (int, float)) and x > 0}
    except Exception:
        return {}


def _agg(bars, minutes):
    size = minutes * 60
    out, cur = [], None
    for b in bars:
        key = int(b[0]) // size * size
        if cur is None or cur[0] != key:
            if cur is not None:
                out.append(cur)
            cur = [key, b[1], b[2], b[3], b[4], b[5]]
        else:
            cur[2] = max(cur[2], b[2]); cur[3] = min(cur[3], b[3]); cur[4] = b[4]; cur[5] += b[5]
    if cur is not None:
        out.append(cur)
    return out


# ---------------- the simulated world ----------------
class World:
    def __init__(self, data, lots, cfg_live=None, workdir=None):
        self.data = data
        self.names = list(data)
        self.ts = {n: [int(b[0]) for b in d["bars"]] for n, d in data.items()}
        self.fts = {n: [int(b[0]) for b in d.get("fut") or []] for n, d in data.items()}
        self.lots = lots
        self.now = 0.0
        self.minute_t0 = 0
        self.spot_now = {}
        self.filters = server_filters()
        self.cache = {}
        self.labels = {}   # label -> (name, strike, call, expiry date)
        self.workdir = workdir or tempfile.mkdtemp(prefix="botking-sim-")
        self.paper = PaperEngine(None, clock=lambda: self.now)
        self.flow_rows = {}
        self._daily_cache = {}
        self.real_n = self.bs_n = 0   # B461: premiums taken from the recorded live window vs Black-Scholes
        try:
            self.arch = market_flow.load_archive(os.environ.get("BOTKING_FLOW_ARCHIVE", str(PRIV / "flow-archive")))
        except Exception:
            self.arch = {}
        self._arch_t = {d: {n: [r.get("t", 0) for r in rows] for n, rows in names.items()} for d, names in self.arch.items()}
        self._ctx_cache = {}
        deps = {
            "signals": self.signals, "strikes": self.strikes, "spot": self.spot, "spot_loose": self.spot, "last_px": self.spot,
            "plan": self.plan, "open": self.open, "open_ids": self.open_ids, "position": self.position, "vix": lambda: None,
            "edit_stop": lambda i, s: self.paper.edit_levels(i, {"stop": s}),
            "drop_levels": lambda i: self.paper.edit_levels(i, {"levels": []}),
            "study": lambda n: None, "pending": self.pending, "reprice": lambda i, lim: self.paper.set_limit(i, lim),
            "chain_rows": lambda n: None, "cancel_pending": self.paper.cancel_pending, "flow": (lambda n: None) if os.environ.get("BOTKING_SIM_NOFLOW") else self.flow,
            "priority": lambda *a: None, "advice": lambda i: None, "close": lambda i, px, reason="MANUAL": self.paper.close(i, px, reason),
            "today_net": self.paper._today_net, "result": self.result, "closed_info": self.closed_info,
            "advice": self.advice, "age": lambda n: 5.0, "universe": lambda: list(self.names), "day_bars": self.day_bars,
        }
        self.bot = AutoBot(os.path.join(self.workdir, "sim.auto.json"), deps, clock=lambda: self.now)
        for _m in ("_tape_save", "_scout_save", "_save"):   # no disk writes every step (the live bot saves its files; the sim keeps them in memory)
            if hasattr(self.bot, _m):
                setattr(self.bot, _m, lambda *a, **k: None)
        ab.MIN_BOXES = min(ab.MIN_BOXES, SIM_MIN_BOXES)
        cfg = dict(cfg_live or {})
        rules = cfg.get("rules") or [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "15:15"}]
        self.bot.set_config(True, int(cfg.get("max_day") or 200), int(cfg.get("max_open") or 10), rules, cfg.get("carry", True))
        for k in ("morning", "pool"):
            if isinstance(cfg.get(k), dict):
                self.bot.cfg[k] = dict(cfg[k])

    # -- time / prices --
    def _upto(self, n, t):
        """index of the first bar that is NOT complete at time t (bars complete at ts+60)."""
        return bisect.bisect_right(self.ts[n], t - 60)

    def spot(self, n):
        return self.spot_now.get(n)

    def day_bars(self, n):
        if n not in self.data:
            return None
        d0 = datetime.fromtimestamp(self.now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        i0 = bisect.bisect_left(self.ts[n], d0)
        return self.data[n]["bars"][i0:self._upto(n, self.now)]

    # -- signals (the same box + scanner rows the runner writes) --
    def signals(self, n):
        key = (n, self.minute_t0)
        if key in self.cache:
            return self.cache[key]
        d = self.data.get(n)
        if not d:
            return None, None
        hi = self._upto(n, self.now)
        lo = bisect.bisect_left(self.ts[n], self.now - (WARM_DAYS + 2) * 86400)
        raw = [list(b) for b in d["bars"][max(lo, hi - SIM_RAW_BARS):hi]]   # the live candle store keeps ~800 bars too
        if len(raw) < 30:
            self.cache[key] = (None, None)
            return None, None
        box = box_table.build_row(raw, self.now, fut=self.fut_lean(n), oi=self.recorded_obox(n))
        done = raw
        one = done[-SCANNER_BARS:]
        scan = {}
        for tf, series in (("1m", one), ("5m", _agg(one, 5)), ("15m", _agg(done, 15))):
            try:
                res = analyze(series, self.filters, tf) if len(series) >= 30 else None
            except Exception:
                res = None
            if res:
                scan[tf] = {"bias": res["bias"], "score": res["score"], "count": res["count"], "ts": res.get("timestamp"),
                            "price": res.get("price"), "votes": [[v.get("name"), v.get("vote")] for v in res["votes"]]}
        if len(self.cache) > 4000:
            self.cache.clear()
        self.cache[key] = (box, scan or None)
        return self.cache[key]

    def _fut_upto(self, n):
        d = self.data.get(n) or {}
        hi = bisect.bisect_right(self.fts.get(n) or [], self.now - 60)
        d0 = datetime.fromtimestamp(self.now, IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        lo = bisect.bisect_left(self.fts.get(n) or [], d0)
        fb = (d.get("fut") or [])[lo:hi]
        oi = (d.get("oi") or [])[lo:hi] if d.get("oi") else None
        if oi and any(x is None for x in oi):
            oi = None
        return fb, oi

    def fut_lean(self, n):
        fb, oi = self._fut_upto(n)
        if len(fb) < 45:
            return None
        lean = m_lean(fb, 30)
        if not lean:
            return None
        bull = lean["bullish"]
        bu = futures_buildup(fb, oi) if (futures_buildup and oi) else None
        if bu:
            tilt = bull - 50
            if tilt and (tilt > 0) == (bu["direction"] == "BULLISH"):
                bull = max(0, min(100, round(50 + tilt * (1 + 0.25 * bu["weight"]))))
            elif tilt:
                bull = round(50 + tilt / 2)
        return {"bullish": bull, "bearish": 100 - bull, "buildup": (bu or {}).get("state"), "day": None}

    def _arch_rows(self, n):
        day = _day_of(self.now).isoformat()
        rows = (self.arch.get(day) or {}).get(n)
        if not rows:
            return None, None
        ts = self._arch_t[day][n]
        return rows, ts

    def flow(self, n):
        """Recorder-style money rows. With a recorded live day: the REAL rows (futures build-up + call/put option money); else futures only."""
        rows, ts = self._arch_rows(n)
        if rows:
            hi = bisect.bisect_right(ts, self.now)
            lo = bisect.bisect_left(ts, self.now - 1800)
            return rows[lo:hi]
        fb, oi = self._fut_upto(n)
        rows = []
        if not fb or not oi or not futures_buildup:
            return rows
        for k in range(max(31, len(fb) - 20), len(fb) + 1):
            bu = futures_buildup(fb[:k], oi[:k])
            t = int(fb[k - 1][0]) + 60
            rows.append({"t": t, "n": n, "px": fb[k - 1][4], "bu": (bu or {}).get("state"), "fo": (bu or {}).get("oi_change_pct"), "ft": t})
        return rows

    def recorded_obox(self, n):
        """B463: the option-chain (O) box as the live bot saw it (recorded, <= 10 minutes old) or None."""
        rows, ts = self._arch_rows(n)
        if not rows:
            return None
        i = bisect.bisect_right(ts, self.now) - 1
        while i >= 0 and self.now - ts[i] <= 600:
            ob = rows[i].get("ob")
            if ob:
                return {"bullish": ob[0], "bearish": ob[1], "pcr": ob[2], "expiry": ob[3]}
            i -= 1
        return None

    def real_premium(self, n, strike, call):
        """The recorded live option price (ATM+-5 window, <= 3 minutes old) or None."""
        rows, ts = self._arch_rows(n)
        if not rows:
            return None
        i = bisect.bisect_right(ts, self.now) - 1
        if i < 0 or self.now - ts[i] > 180:
            return None
        for r in rows[i].get("w") or []:
            if abs(float(r[0]) - float(strike)) < 1e-6:
                v = r[2] if call else r[4]
                return float(v) if isinstance(v, (int, float)) and v > 0 else None
        return None

    # -- options --
    def _years(self, exp):
        end = datetime(exp.year, exp.month, exp.day, 15, 30, tzinfo=IST).timestamp()
        return max(0.0, (end - self.now) / (365.0 * 86400))

    def premium(self, label):
        n, k, call, exp = self.labels[label]
        real = self.real_premium(n, k, call)
        if real:
            self.real_n += 1
            return real
        s = self.spot_now.get(n)
        if s:
            self.bs_n += 1
        return bs_premium(s, k, self._years(exp), IV.get(n, IV_SHARE), call) if s else None

    def strikes(self, n):
        s = self.spot_now.get(n)
        if not s:
            return None
        st = strike_step(n, s)
        atm = round(s / st) * st
        return expiry_for(n, _day_of(self.now)).isoformat(), [atm + st * i for i in range(-10, 11)]

    def _daily(self, n):
        """Completed daily candles of the name from its 1-minute history (what the live advisor reads from daily-latest.json)."""
        day = _day_of(self.now)
        c = self._daily_cache.get(n)
        if c and c[0] == day:
            return c[1]
        by = {}
        for b in self.data[n]["bars"]:
            d = _day_of(b[0])
            if d >= day:
                break
            r = by.get(d)
            if r is None:
                by[d] = [b[0], b[1], b[2], b[3], b[4], b[5]]
            else:
                r[2] = max(r[2], b[2]); r[3] = min(r[3], b[3]); r[4] = b[4]; r[5] += b[5]
        out = [by[k] for k in sorted(by)]
        self._daily_cache[n] = (day, out)
        return out

    def ctx(self, n):
        """The advisor's context of one name, built exactly like the live gateway (candles + daily + the real box row + scanner row)."""
        key = (n, self.minute_t0)
        if key in self._ctx_cache:
            return self._ctx_cache[key]
        box, scan = self.signals(n)
        hi = self._upto(n, self.now)
        bars = [list(b) for b in self.data[n]["bars"][max(0, hi - SIM_RAW_BARS):hi]]
        c = advisor.build_context(bars, self._daily(n), box, scan, None, self.now) if bars else None
        if len(self._ctx_cache) > 400:
            self._ctx_cache.clear()
        self._ctx_cache[key] = c
        return c

    def advice(self, pid):
        """The same live opinion (advisor.assess) the order book shows - the bot acts on it too."""
        p = next((dict(x) for x in self.paper.open_positions() if x["id"] == pid), None)
        if not p:
            return None
        n = str(p["symbol"]).split()[0]
        c = self.ctx(n) if n in self.data else None
        return advisor.assess(p, c, self.now, self.paper.last_price.get(p["symbol"])) if c else None

    def plan(self, n, expiry_iso, strike, side):
        s = self.spot_now.get(n)
        if not s:
            return {"ok": False, "reason": "no spot"}
        exp = date.fromisoformat(expiry_iso)
        call = side == "CE"
        iv = IV.get(n, IV_SHARE)
        prem = self.real_premium(n, strike, call) or bs_premium(s, strike, self._years(exp), iv, call)
        if prem < 1:
            return {"ok": False, "reason": "premium too small"}
        lot = self.lots.get(n) or LOT_DEFAULT.get(n, 1)
        if os.environ.get("BOTKING_SIM_OLDPLAN"):   # the old fixed plan (A/B only)
            return {"ok": True, "plan": "NOW", "premium": prem, "stop_premium": round(prem * 0.8, 2), "target_premium": round(prem * 1.25, 2),
                    "agree_pct": 80, "lot_size": lot, "iv": iv * 100,
                    "delta": round(bs_delta(s, strike, self._years(exp), iv, call), 2), "rr_now": 1.25, "text": "SIM"}
        c = self.ctx(n)
        if not c:
            return {"ok": False, "reason": "no candle history"}
        exp_ts = datetime(exp.year, exp.month, exp.day, 15, 30, tzinfo=IST).timestamp()
        plan = advisor.option_entry(call, s, strike, exp_ts, prem, c, self.now)   # the SAME advisor the live gateway uses
        if isinstance(plan, dict):
            plan["lot_size"] = lot
        return plan

    def open(self, n, expiry_iso, strike, side, lots, stop, target, partial, limit=None, levels=None, target_avg=None):
        exp = date.fromisoformat(expiry_iso)
        label = "%s %g %s %s" % (n, strike, side, exp.strftime("%d%b%y"))
        self.labels[label] = (n, float(strike), side == "CE", exp)
        entry = self.premium(label) * (1 + half_spread(n))   # B462: you pay the ask
        pending = limit is not None
        if pending:
            if not (0 < float(limit) < entry):
                raise RuntimeError("limit must be below the premium")
            entry = float(limit)
        return self.paper.open_option(label, {"seg": "SIM", "sid": abs(hash(label)) % 10 ** 9},
                                      self.lots.get(n) or LOT_DEFAULT.get(n, 1), lots, entry, stop, target,
                                      list(levels or []), (target_avg if levels else None), None, None, pending, partial)

    def open_ids(self):
        return {p["id"] for p in self.paper.positions if p.get("status") in ("OPEN", "PENDING")}

    def position(self, pid):
        p = next((dict(x) for x in self.paper.open_positions() if x["id"] == pid), None)
        return p, (self.paper.last_price.get(p["symbol"]) if p else None)

    def pending(self, pid):
        p = next((x for x in self.paper.pending_positions() if x["id"] == pid), None)
        return {"limit": p.get("limit"), "ltp": self.paper.last_price.get(p["symbol"])} if p else None

    def result(self, pid):
        p = next((x for x in self.paper.positions if x["id"] == pid), None)
        if not p or p.get("status") != "CLOSED":
            return None
        v = p.get("net_pnl") if isinstance(p.get("net_pnl"), (int, float)) else p.get("pnl")
        return float(v) if isinstance(v, (int, float)) else None

    def closed_info(self, pid):
        p = next((x for x in self.paper.positions if x["id"] == pid), None)
        if not p or p.get("status") not in ("CLOSED", "CANCELLED"):
            return None
        v = p.get("net_pnl") if isinstance(p.get("net_pnl"), (int, float)) else p.get("pnl")
        return {"reason": p.get("reason"), "exit": p.get("exit"), "pnl": v, "closed_at": p.get("closed_at")}

    # -- the clock --
    def _mark(self):
        prices = {}
        for label in list(self.labels):
            v = self.premium(label)
            if v:
                prices[label] = v * (1 - half_spread(self.labels[label][0]))   # B462: stops / targets / exits trade at the bid
        self.paper.STOP_FILL_LIVE = False   # B661: the sim walks only 4 points a minute - the candle's low is not the fill price
        self.paper.observe(prices)

    def run_day(self, day):
        has_o = any(r.get("ob") for rows in (self.arch.get(day.isoformat()) or {}).values() for r in rows[:300])
        ab.MIN_BOXES = max(ab.MIN_BOXES, 4) if has_o else min(ab.MIN_BOXES, SIM_MIN_BOXES)   # B463: with the recorded O box the sim has the live bot's own 4 boxes
        d0 = datetime(day.year, day.month, day.day, tzinfo=IST).timestamp()
        steps = 0
        for minute in range(9 * 60 + 15, 15 * 60 + 30):
            if minute % 10 == 0 and market_window():
                raise StopSim()
            t0 = d0 + minute * 60
            self.minute_t0 = int(t0)
            bars = {}
            for n in self.names:
                i = bisect.bisect_left(self.ts[n], t0)
                if i < len(self.ts[n]) and self.ts[n][i] == t0:
                    bars[n] = self.data[n]["bars"][i]
            if not bars:
                continue
            for k, frac in enumerate((15, 30, 45, 63)):   # four ticks inside the minute: open, high/low in candle order, close
                for n, b in bars.items():
                    o, h, l, c = float(b[1]), float(b[2]), float(b[3]), float(b[4])
                    path = (o, l, h, c) if c >= o else (o, h, l, c)
                    self.spot_now[n] = path[k]
                self.now = t0 + frac
                self._mark()
                try:
                    self.bot.fast_manage()
                except Exception:
                    pass
                if k in (1, 3):
                    try:
                        self.bot.step()
                        steps += 1
                    except Exception as exc:
                        print("SIM_STEP_ERROR", day, minute, type(exc).__name__, exc)
        return steps


class StopSim(Exception):
    """B448: the market is about to open (or is open): the simulator stops at once so the server is free for the live data."""


def market_window(now=None):
    """B448: weekdays 08:45-16:15 IST - the simulator never runs inside it."""
    ist = datetime.fromtimestamp(time.time() if now is None else now, IST)
    hm = ist.hour * 60 + ist.minute
    return ist.weekday() < 5 and 8 * 60 + 45 <= hm < 16 * 60 + 15


def summarize(world, days, started):
    trades = []
    for p in world.paper.positions:
        if p.get("status") not in ("CLOSED",):
            continue
        v = p.get("net_pnl") if isinstance(p.get("net_pnl"), (int, float)) else p.get("pnl")
        trades.append({"sym": p.get("symbol"), "opened": p.get("opened_at"), "closed": p.get("closed_at"), "entry": p.get("entry"),
                       "exit": p.get("exit"), "reason": p.get("reason"), "pnl": round(float(v or 0), 2), "lots": p.get("lots"),
                       "averaged": bool(p.get("averaged"))})
    by_reason, by_day = {}, {}
    for t in trades:
        r = by_reason.setdefault(str(t["reason"]), {"n": 0, "pnl": 0.0, "win": 0})
        r["n"] += 1; r["pnl"] = round(r["pnl"] + t["pnl"], 2); r["win"] += t["pnl"] > 0
        dk = _day_of(t["opened"] or 0).isoformat() if t["opened"] else "?"
        d = by_day.setdefault(dk, {"n": 0, "pnl": 0.0, "win": 0})
        d["n"] += 1; d["pnl"] = round(d["pnl"] + t["pnl"], 2); d["win"] += t["pnl"] > 0
    tape = {}
    try:
        for row in (getattr(world.bot, "tape", None) or []):
            c = row.get("c") if isinstance(row, dict) else None
            if c:
                tape[c] = tape.get(c, 0) + 1
    except Exception:
        pass
    wins = sum(1 for t in trades if t["pnl"] > 0)
    return {"v": 1, "at": int(time.time()), "took_s": round(time.time() - started, 1), "days": [d.isoformat() for d in days],
            "names": world.names, "trades": len(trades), "wins": wins, "losses": len(trades) - wins,
            "pnl": round(sum(t["pnl"] for t in trades), 2), "by_reason": by_reason, "by_day": by_day,
            "worst": sorted(trades, key=lambda t: t["pnl"])[:5], "best": sorted(trades, key=lambda t: -t["pnl"])[:3],
            "still_open": len(world.open_ids()), "tape": tape,
            "pool_swaps": sum(len(x[1]) for x in ((world.bot.state.get("pool") or {}).get("swaps") or [])),   # B442: shortlist changes (last day)
            "journal": world.bot.journal_lines(limit=6) if hasattr(world.bot, "journal_lines") else [],
            "real_days": sorted(d for d in getattr(world, "arch", {}) if d in {x.isoformat() for x in days}),
            "real_prem": getattr(world, "real_n", 0), "bs_prem": getattr(world, "bs_n", 0),
            "model": "premium=recorded live price on days in flow-archive else Black-Scholes(IV %s, shares %.0f%%); boxes %d of 4 (no news); money guard = recorded futures+option money on archive days else futures only; plan = real trade_advisor; data always fresh"
                     % ({k: "%.0f%%" % (v * 100) for k, v in IV.items()}, IV_SHARE * 100, SIM_MIN_BOXES)}


def report_lines(path=OUT):
    """Lines for the server report (Reports page -> 'मार्केट')."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    at = datetime.fromtimestamp(d.get("at", 0), IST).strftime("%d %b %H:%M")
    out = ["सिम्युलेटर (%s, %d दिन, %d नाम, %.0f s): %d सौदे • जीते %d हारे %d • लाभ-हानि %.0f • अभी खुले %d"
           % (at, len(d.get("days") or []), len(d.get("names") or []), d.get("took_s") or 0, d.get("trades", 0), d.get("wins", 0),
              d.get("losses", 0), d.get("pnl", 0), d.get("still_open", 0))]
    br = d.get("by_reason") or {}
    if br:
        out.append("  निकास-वार: " + " • ".join("%s %d (जीते %d, %.0f)" % (k, v["n"], v["win"], v["pnl"]) for k, v in sorted(br.items(), key=lambda kv: kv[1]["pnl"])))
    for t in (d.get("worst") or [])[:3]:
        out.append("  सबसे बुरा: %s • %s • %s → %s • %.0f" % (datetime.fromtimestamp(t.get("opened") or 0, IST).strftime("%d %b %H:%M"), t.get("sym"), t.get("entry"), t.get("exit"), t.get("pnl") or 0) + " • " + str(t.get("reason")))
    if d.get("tape"):
        out.append("  एंट्री-रुकावटें: " + " • ".join("%s %d" % kv for kv in sorted(d["tape"].items(), key=lambda kv: -kv[1])[:8]))
    out.append("  मॉडल: " + str(d.get("model", ""))[:160])
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    started = time.time()
    days_n = int(argv[argv.index("--days") + 1]) if "--days" in argv else 25
    names = argv[argv.index("--names") + 1].split(",") if "--names" in argv else list(INDICES + DEFAULT_SHARES)
    data_dir = Path(argv[argv.index("--offline") + 1]) if "--offline" in argv else DATA_DIR
    if "--offline" not in argv:
        from clone_signal_runner import SSK_FILE
        key = SSK_FILE.read_bytes().strip().decode("ascii")
        fetch(key, names, days_n + SIM_WARM_EXTRA, datetime.now(IST).date())   # B459: extra days only warm the advisor's daily profile (it needs >= 5 completed days)
    data = load(data_dir, names, days_n + SIM_WARM_EXTRA + 2)
    if not data:
        print("SIM_NO_DATA")
        return 1
    all_days = sorted({_day_of(b[0]) for d in data.values() for b in d["bars"]})
    days = [d for d in all_days if d.weekday() < 5][-days_n:]
    cfg = None
    try:
        sp = os.environ.get("BOTKING_PAPER_STATE_FILE") or str(PRIV / "paper_state.json")
        cfg = (json.loads(Path(sp + ".auto.json").read_text(encoding="utf-8")) or {}).get("cfg")
    except (OSError, ValueError):
        cfg = None
    world = World(data, _lots(), cfg)
    stopped = False
    done = 0
    for d in days:
        try:
            world.run_day(d)
        except StopSim:
            stopped = True
            print("SIM_STOPPED_FOR_MARKET", d.isoformat(), flush=True)
            break
        done += 1
        print("SIM_DAY", d.isoformat(), "trades_so_far", sum(1 for p in world.paper.positions if p.get("status") == "CLOSED"), flush=True)
        try:   # B447: progress after every day, so the report shows the simulator's orders while it runs
            pr = summarize(world, days, started)
            pr.update({"done_days": days.index(d) + 1, "total_days": len(days), "last_day": d.isoformat()})
            pt = Path(os.environ.get("BOTKING_SIM_OUT", str(OUT))).with_name("sim-progress.json")
            pt.with_name(pt.name + ".tmp").write_text(json.dumps(pr, separators=(",", ":")), encoding="utf-8")
            pt.with_name(pt.name + ".tmp").replace(pt)
        except Exception as exc:
            print("SIM_PROGRESS_ERROR", type(exc).__name__, exc, flush=True)
    res = summarize(world, days, started)
    res["ver"] = os.environ.get("BOTKING_SIM_VER")   # B460: which bot code this result belongs to
    if stopped:
        res["partial"] = True
        res["done_days"] = done
        res["total_days"] = len(days)
    out = Path(os.environ.get("BOTKING_SIM_OUT", str(OUT)))
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(res, separators=(",", ":")), encoding="utf-8")
    tmp.replace(out)
    print("SIM_DONE", res["trades"], res["wins"], res["losses"], res["pnl"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

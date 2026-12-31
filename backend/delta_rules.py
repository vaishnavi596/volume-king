"""B693 (owner 25 Dec "हाँ, बनाओ"): one rule per coin on the Delta TESTNET (the Demo account, play money), side by side. NOT real money.

* DEMO ONLY, like delta_demo.py: every call goes to the Delta testnet address; any other address is refused (the Client refuses it).
* SOL keeps its own hedge in its own service (delta_demo.py), untouched. This service runs the other three, in three NEW Demo
  sub-accounts of their own, so no coin ever books into another coin's money (the SOL hedge counts its profit from its own wallet):
    ETH  - the owner's hedge: start with 3 averages, when the last one has filled add 2 more one step further on and move the stop out
           by the same 2 steps, up to 9 (study staged-averages-study-2026-12-25.md). Sub-account A = LONG, B = SHORT. It is the SOL
           hedge's own, tested order code (delta_demo.Demo) with the added pairs; once the day's loss limit is reached no new pair
           is added and the stop stays where it is.
    BTC  - 4-hour trend (outside-methods-study-2026-12-25.md, method 3): a 4-hour close at the highest / lowest of the last 42 closes
           opens LONG / SHORT; the exit is a 4-hour close past a stop 2.5 x ATR(14) behind the best close (it only moves in the
           trade's favour); no TP; size = 1 % of the stake lost at that stop, never more than 2x the stake. Read on the testnet's own
           4-hour bars (that is where the orders fill). Because the tested exit is on the close, the order resting on Delta is a
           safety stop 1 ATR further out, moved with the trail. Sub-account C.
    GOLD - the 3-of-4 filter line with target 2x (crypto engine's f3_rr2): signal, ADX and ATR from the paper engine's state (real
           prices); stop and target rest on Delta from the Demo fill; a flipped signal closes. Sub-account C.
* Each rule has its own switch (off at start; only the owner turns it on, from the phone), its own day loss limit and its own money.
  A limit only stops NEW trades (and ETH's next pair); an open trade keeps its stop on Delta.
* Record table (record only, paper, real Delta prices from the paper engine's state - no second download): every rule on every coin
  (SOL, BTC, ETH, GOLD) from the same start; the 2x line's own books come from the paper engine. Append-only records, never cut.
* Keys: read from the environment (the same root-only file as the SOL Demo); never printed, logged, stored or sent anywhere but in
  the signed request headers to the testnet.
Stdlib only, python3.9."""
import json
import os
import sys
import time
from datetime import datetime

try:
    from . import delta_demo as dd
except ImportError:
    import delta_demo as dd

DEMO_ONLY = True   # there is no real-money path in this file
TESTNET = dd.TESTNET
H4 = 14400
COINS = ("SOL", "BTC", "ETH", "GOLD")
SYM = {"SOL": "SOLUSD", "BTC": "BTCUSD", "ETH": "ETHUSD", "GOLD": "XAUTUSD"}
RULE_NAMES = {"h8": "हेज 8 औसत", "h32": "हेज 3 + 2", "trend": "4 घंटे की चाल", "f3": "लक्ष्य 2 गुना"}
ETH_SETTINGS = {"demo_on": False, "rest_avg": 2, "day_loss": 40.0, "ceiling": 600.0, "close_mode": "manual", "cooldown": 15,
                "trade_loss_cap": 180.0, "total_loss": 400.0, "cap_ok": False,
                "sides": {s: {"on": True, "lev": 10, "range": 10, "max_avg": 3, "base": 10.0, "avg": 7.5, "mult": 1.1, "tp": 1.6} for s in ("L", "S")}}
DEFAULTS = {"on": {"btc": False, "gold": False}, "day_loss": {"btc": 15.0, "gold": 15.0}, "stake_btc": 500.0, "gold_margin": 15.0}
CMDS = ("eth_on", "eth_off", "btc_on", "btc_off", "gold_on", "gold_off", "close_eth", "close_btc", "close_gold")
ETH_POL = tuple("eth_" + x for x in dd.POL_CMDS) + ("eth_close_L", "eth_close_S")   # B704: the one hedge policy on the ETH hedge (owner's press only)
CMDS = CMDS + ETH_POL
TREND = {"look": 42, "atr_n": 14, "k": 2.5, "risk": 0.01, "max_x": 2.0, "lev": 10, "safety_atr": 1.0}
F3 = {"rr": 2.0, "trail_at": 99.0}   # the 2x line (crypto engine NEW_LINES["f3_rr2"])
FB = {"base": 15.0, "lev": 10, "atr_mult": 1.5, "stop_min": 0.8, "stop_max": 3.0, "rr": 2.0, "trail_at": 1.0, "adx_min": 20.0, "cooldown": 900}
STOP_PAUSE = 1800
PAPER = {"lev": 10, "range": 10, "base": 10.0, "avg": 7.5, "mult": 1.1, "tp": 1.6}


def clean_settings(s):
    s = s if isinstance(s, dict) else {}
    on, dl = s.get("on") or {}, s.get("day_loss") or {}
    return {"on": {k: bool(on.get(k, False)) for k in ("btc", "gold")},
            "day_loss": {k: dd._num(dl.get(k), 1, 500, DEFAULTS["day_loss"][k]) for k in ("btc", "gold")},
            "stake_btc": dd._num(s.get("stake_btc"), 100, 5000, DEFAULTS["stake_btc"]),
            "gold_margin": dd._num(s.get("gold_margin"), 5, 200, DEFAULTS["gold_margin"])}


def clean_cmd(c):
    a = str((c or {}).get("action") or "")
    if a not in CMDS:
        raise ValueError("unknown action")
    return {"action": a, "at": int(time.time())}


# ---------------------------------------------------------------- the 4-hour trend rule (pure; paper and Demo use the same code)
def trend_bar(st, bars, stake):
    """one completed 4-hour bar (the last of `bars`, oldest first, each [t, o, h, l, c]). Same steps as the study's rule3: first the
    open trade's trail and exit on this close, then (when flat) a new break of the last 42 closes. st holds pos / best / stop / atr.
    Returns the events of this bar: ("exit", close) and / or ("enter", side 1 / -1, close, notional $, rule stop)."""
    n = TREND["look"]
    if len(bars) < max(n, TREND["atr_n"] + 1):
        return []
    tr = []
    for i in range(len(bars) - TREND["atr_n"], len(bars)):
        h, l, pc = float(bars[i][2]), float(bars[i][3]), float(bars[i - 1][4])
        tr.append(max(h - l, abs(h - pc), abs(l - pc)))
    atr, c = sum(tr) / len(tr), float(bars[-1][4])
    st["atr"], st["t"] = atr, int(bars[-1][0])
    ev = []
    pos = int(st.get("pos") or 0)
    if pos:
        st["best"] = max(st["best"], c) if pos == 1 else min(st["best"], c)
        s = st["best"] - pos * TREND["k"] * atr
        st["stop"] = max(st["stop"], s) if pos == 1 else min(st["stop"], s)
        if (c < st["stop"]) if pos == 1 else (c > st["stop"]):
            ev.append(("exit", c))
            st["pos"], pos = 0, 0
    if not pos:
        w = [float(b[4]) for b in bars[-n:]]
        side = 1 if c >= max(w) else (-1 if c <= min(w) else 0)
        if side and atr > 0:
            st.update(pos=side, best=c, stop=c - side * TREND["k"] * atr)
            notional = min(TREND["max_x"] * stake, stake * TREND["risk"] / (TREND["k"] * atr / c))
            ev.append(("enter", side, c, notional, st["stop"]))
    return ev


def h4_from_rows(rows, now):
    """completed 4-hour bars from Delta candle rows (any order, dicts with time/open/high/low/close); the running bar is left out"""
    cur = int(now) - int(now) % H4
    out = {}
    for r in rows or []:
        try:
            t = int(r["time"])
            if t < cur:
                out[t] = [t, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])]
        except (KeyError, TypeError, ValueError):
            continue
    return [out[k] for k in sorted(out)]


def f3_signal(row):
    g = (row or {}).get("groups") or {}
    up, dn = int(g.get("up") or 0), int(g.get("dn") or 0)
    return "UP" if up >= 3 else ("DOWN" if dn >= 3 else None)


def f3_dist(fb, atr_pct):
    return min(FB["stop_max"], max(FB["stop_min"], float(fb.get("atr_mult", FB["atr_mult"])) * float(atr_pct or 1.0)))


# ---------------------------------------------------------------- paper books for the record table (real price)
def px_fresh(row, st, now, limit=120):
    """B695: a price is fresh when its own age (crypto_engine writes 0 for a price seen this second) plus the age of the crypto
    state file is at most `limit` seconds; no age, a bad age or no file time means too old. B693 read `px_age or 999`, so a
    fresh price (age 0) was taken as old: the record table stayed empty and the gold rule would not open."""
    try:
        age = float(row.get("px_age"))
        at = float((st or {}).get("at"))
    except (TypeError, ValueError):
        return False
    if age != age or at != at:   # NaN
        return False
    return age + max(0.0, now - at) <= limit


class PaperHedge:
    """one coin, both sides always on, the Demo's own ladder maths (dd.level_price / stop_price): 10x, 10 %, TP 1.6 %, $10 first,
    averages $7.5 x1.1; staged: start 3, when the last has filled add 2 (stop out 2 steps), up to 9; else 8 averages in 10 %.
    Fees: taker 0.05 % to open and at the stop, maker 0.02 % for averages and the TP; 8-hourly funding; 30 min pause after a stop."""
    def __init__(self, st, staged):
        self.staged = staged
        self.st = st
        for s in ("L", "S"):
            st.setdefault(s, {"q": 0.0, "cost": 0.0, "first": None, "n": 0, "stage": 0, "wait": 0, "pnl": 0.0, "fees": 0.0, "fund": 0.0,
                              "tp": 0, "stops": 0, "opened": 0})

    def cf(self, sd):
        n0 = 3 if self.staged else 8
        base = dict(PAPER, max_avg=n0)
        if not sd.get("stage"):
            return base
        step = base["range"] / (n0 + 0.5)
        k = int(sd["stage"])
        return dict(base, max_avg=n0 + 2 * k, range=base["range"] + 2 * k * step)

    def net(self, px):
        out = 0.0
        for s in ("L", "S"):
            sd = self.st[s]
            out += sd["pnl"]
            if sd["q"]:
                out += (px * sd["q"] - sd["cost"]) * (1 if s == "L" else -1)
        return out

    def step(self, t, px, out, coin, rule):
        for s in ("L", "S"):
            sd, sg = self.st[s], (1 if s == "L" else -1)
            if not sd["q"]:
                if t >= sd["wait"]:
                    m = PAPER["base"] * PAPER["lev"]
                    sd.update(q=m / px, cost=m, first=px, n=0, stage=0, opened=int(t))
                    f = m * dd.FEE_TAKER
                    sd["pnl"] -= f
                    sd["fees"] += f
                continue
            for _ in range(12):
                cf = self.cf(sd)
                if sd["n"] < cf["max_avg"]:
                    lp = dd.level_price(sd["first"], cf, s, sd["n"] + 1)
                    beyond_stop = (lp <= dd.stop_price(sd["first"], cf, s)) if s == "L" else (lp >= dd.stop_price(sd["first"], cf, s))
                    if not beyond_stop and ((px <= lp) if s == "L" else (px >= lp)):
                        m = PAPER["avg"] * PAPER["mult"] ** sd["n"] * PAPER["lev"]
                        sd["q"] += m / lp
                        sd["cost"] += m
                        f = m * dd.FEE_MAKER
                        sd["pnl"] -= f
                        sd["fees"] += f
                        sd["n"] += 1
                        continue
                if self.staged and sd["n"] >= cf["max_avg"] and cf["max_avg"] + 2 <= 9:
                    sd["stage"] += 1
                    continue
                break
            cf = self.cf(sd)
            sp = dd.stop_price(sd["first"], cf, s)
            avg = sd["cost"] / sd["q"]
            tpp = avg * (1 + sg * PAPER["tp"] / 100)
            why = "stop" if ((px <= sp) if s == "L" else (px >= sp)) else ("tp" if ((px >= tpp) if s == "L" else (px <= tpp)) else None)
            if why:
                xp = sp if why == "stop" else tpp
                gross = (xp * sd["q"] - sd["cost"]) * sg
                f = xp * sd["q"] * (dd.FEE_TAKER if why == "stop" else dd.FEE_MAKER)
                sd["pnl"] += gross - f
                sd["fees"] += f
                sd[why if why == "tp" else "stops"] += 1
                out.append({"t": int(t), "rule": rule, "coin": coin, "side": s, "why": why, "n": sd["n"], "first": round(sd["first"], 6),
                            "avg": round(avg, 6), "px": round(xp, 6), "net": round(gross - f, 4), "opened": sd["opened"]})
                sd.update(q=0.0, cost=0.0, first=None, n=0, stage=0, wait=int(t) + (STOP_PAUSE if why == "stop" else 0))

    def funding(self, px, fr):
        for s in ("L", "S"):
            sd = self.st[s]
            if sd["q"] and fr is not None:
                pay = sd["q"] * px * float(fr) / 100 * (1 if s == "L" else -1)
                sd["pnl"] -= pay
                sd["fund"] -= pay


class PaperTrend:
    """the 4-hour rule on real 4-hour bars (paper engine's h4.json), $500 stake, fills at the next price seen, taker fees, funding"""
    def __init__(self, st):
        self.st = st
        st.setdefault("rule", {})
        st.setdefault("q", 0.0)
        for k in ("pnl", "fees", "fund", "entry"):
            st.setdefault(k, 0.0)
        st.setdefault("trades", 0)
        st.setdefault("last_t", 0)
        st.setdefault("todo", [])

    def net(self, px):
        return self.st["pnl"] + ((px - self.st["entry"]) * self.st["q"] if self.st["q"] else 0.0)

    def bars(self, bars, stake):
        for i, b in enumerate(bars):
            if b[0] <= self.st["last_t"]:
                continue
            self.st["last_t"] = b[0]
            self.st["todo"] += [list(e) for e in trend_bar(self.st["rule"], bars[:i + 1], stake)]

    def fill(self, t, px, out, coin):
        for e in self.st["todo"]:
            if e[0] == "exit" and self.st["q"]:
                q = self.st["q"]
                gross = (px - self.st["entry"]) * q
                f = abs(q) * px * dd.FEE_TAKER
                self.st["pnl"] += gross - f
                self.st["fees"] += f
                out.append({"t": int(t), "rule": "trend", "coin": coin, "side": "L" if q > 0 else "S", "why": "trail", "entry": round(self.st["entry"], 6),
                            "px": round(px, 6), "net": round(gross - f, 4)})
                self.st["q"], self.st["entry"] = 0.0, 0.0
            elif e[0] == "enter" and not self.st["q"]:
                q = e[1] * float(e[3]) / px
                f = abs(q) * px * dd.FEE_TAKER
                self.st["q"], self.st["entry"] = q, px
                self.st["pnl"] -= f
                self.st["fees"] += f
                self.st["trades"] += 1
        self.st["todo"] = []

    def funding(self, px, fr):
        if self.st["q"] and fr is not None:
            pay = self.st["q"] * px * float(fr) / 100
            self.st["pnl"] -= pay
            self.st["fund"] -= pay


# ---------------------------------------------------------------- the testnet client with fills and candles
class Client(dd.Client):
    def fills(self, pid, since):
        r = self.request("GET", "/v2/fills", {"product_ids": pid, "start_time": int(float(since) * 1e6), "page_size": 100})
        return [x for x in (r or []) if isinstance(x, dict)] if isinstance(r, list) else []

    def candles4h(self, now, days=12):
        end = int(now)
        r = self.request("GET", "/v2/history/candles", {"resolution": "4h", "symbol": self.sym, "start": end - days * 86400, "end": end}, auth=False)
        return r if isinstance(r, list) else []


def fills_net(fills, cv):
    """profit of a finished trade from Delta's own fills of that coin: sells - buys - commission (funding is not in fills)"""
    out, ok = 0.0, False
    for f in fills:
        try:
            q, p = abs(float(f.get("size") or 0)) * cv, float(f.get("price") or 0)
            out += (q * p) * (1 if f.get("side") == "sell" else -1) - float(f.get("commission") or 0)
            ok = True
        except (TypeError, ValueError):
            continue
    return round(out, 4) if ok else None


# ---------------------------------------------------------------- the service
def refused(exc):
    """Delta said no to this order; its being down (5xx) or busy (429) is not a no"""
    return isinstance(exc, dd.DeltaError) and not str(exc).startswith(("HTTP_5", "HTTP_429"))


class Rules:
    def __init__(self, base_dir, keys=None, now=time.time, price_file=None, h4_file=None):
        self.dir, self.now, self.price_file, self.h4_file = base_dir, now, price_file, h4_file
        os.makedirs(self.dir, exist_ok=True)
        keys = keys or {}
        mk = lambda acct, sym: Client(keys[acct][0], keys[acct][1], sym=sym) if keys.get(acct) else None
        self.c = {"btc": mk("C", SYM["BTC"]), "gold": mk("C", SYM["GOLD"])}
        eth_dir = os.path.join(self.dir, "eth")
        os.makedirs(eth_dir, exist_ok=True)
        if not os.path.exists(os.path.join(eth_dir, "settings.json")):   # the ETH hedge starts with the owner's 3 + 2 numbers, switched off
            dd._write(os.path.join(eth_dir, "settings.json"), ETH_SETTINGS)
        self.eth = dd.Demo(eth_dir, {"L": mk("A", SYM["ETH"]), "S": mk("B", SYM["ETH"])}, now=now, price_file=price_file,
                           coin="ETH", staged={"max": 9}, records=False)
        st = dd._read(os.path.join(self.dir, "rules.json"), {}) or {}
        self.m = {k: dict({"pos": None, "pnl": 0.0, "trades": 0, "wins": 0, "day": {"d": "", "pnl": 0.0}, "pause": 0, "last_why": "", "note": "",
                           "rule": {}, "last_t": 0}, **((st.get("m") or {}).get(k) or {})) for k in ("btc", "gold")}
        self.paper = st.get("paper") or {}
        self.since = int(st.get("since") or 0)
        self.fslot = int(st.get("fslot") or 0)
        self.events = list(st.get("events") or [])[-40:]
        self.pressed = []   # B700: what became of the last presses
        self.products, self.px, self.err = {}, {}, {}
        self.key_err = {"A": None, "B": None, "C": None}
        self.key_ok_c, self.mode_c, self.mode_c_at, self.lev_note = 0, None, 0, {"btc": "", "gold": ""}
        self.mode_fix_at = 0
        self.settings = clean_settings(dd._read(os.path.join(self.dir, "settings.json"), {}))
        self._h4mt = None
        self._h4 = {}

    # -- helpers
    def note(self, text):
        self.events.append("%s %s" % (datetime.fromtimestamp(self.now(), dd.IST).strftime("%d %H:%M"), str(text)[:110]))
        self.events = self.events[-40:]

    def day(self, k):
        d = datetime.fromtimestamp(self.now(), dd.IST).strftime("%Y-%m-%d")
        m = self.m[k]
        if m["day"].get("d") != d:
            m["day"] = {"d": d, "pnl": 0.0}
        return m["day"]

    def day_hit(self, k):
        return self.day(k)["pnl"] <= -abs(self.settings["day_loss"][k])

    def rows(self):
        st = dd._read(self.price_file, {}) if self.price_file else {}
        rows = {r.get("coin"): r for r in (st or {}).get("coins") or [] if isinstance(r, dict)}
        return rows, st or {}

    def h4(self):
        try:
            stt = os.stat(self.h4_file)
            mt = (stt.st_ino, stt.st_mtime_ns, stt.st_size)
        except (OSError, TypeError):
            return self._h4
        if mt != self._h4mt:
            self._h4mt, self._h4 = mt, (dd._read(self.h4_file, {}) or {}).get("bars") or {}
        return self._h4

    # -- commands from the phone
    def take_cmd(self):
        for cmd in dd.ce.pop_cmds(self.dir):   # B700: every waiting press, in the order it was pressed
            why = ""
            try:
                why = self.do_cmd(cmd) or ""
            except Exception as exc:
                why = "%s %s" % (type(exc).__name__, str(exc)[:40])
                self.note("⚠ बटन %s नहीं चला (%s)" % (str(cmd.get("action"))[:20], why))
            self.pressed = dd.ce.answer(self.pressed, cmd, self.now(), why)

    def do_cmd(self, cmd):
        a = str(cmd.get("action") or "")
        if a in ("eth_on", "eth_off", "close_eth"):
            dd.ce.push_cmd(self.eth.dir, {"action": {"eth_on": "demo_on", "eth_off": "demo_off", "close_eth": "close_all"}[a]})
            return
        if a in ETH_POL:   # B704: Hold / end / averages again / its switch / cut one side, passed to the ETH hedge (its own answer shows there)
            dd.ce.push_cmd(self.eth.dir, {"action": a[4:]})
            return
        k = a.split("_")[1] if a.startswith("close_") else a.split("_")[0]
        if k not in ("btc", "gold"):
            return
        st = clean_settings(dd._read(os.path.join(self.dir, "settings.json"), {}))
        if a.endswith("_on") or a.endswith("_off"):
            st["on"][k] = a.endswith("_on")
            dd._write(os.path.join(self.dir, "settings.json"), st)
            dd._append(os.path.join(self.dir, "settings-log.jsonl"), {"t": int(self.now()), "who": "phone", "changed": {"on.%s" % k: st["on"][k]}})
            self.settings = st
            self.note("%s %s" % ("BTC चाल" if k == "btc" else "सोना 2 गुना", "चालू (आपने)" if st["on"][k] else "बंद (आपने)"))
        elif a.startswith("close_"):
            if self.m[k]["pos"] and not self.close(k, "manual"):
                return "Delta ने अभी पूरा बंद नहीं किया, सर्वर ख़ुद फिर कोशिश कर रहा है"

    # -- Demo: one position of one coin on account C
    def pos(self, k):
        c, p = self.c[k], self.products.get(k)
        return c.position(p["id"]) if c and p else None

    def book(self, k, why):
        """the position is flat on Delta: count the trade from Delta's own fills of this coin since it opened"""
        m, c, p = self.m[k], self.c[k], self.products[k]
        po = m["pos"] or {}
        try:   # the stop or target left over on a flat position goes at once
            c.cancel_all(p["id"])
            m["sweep"] = False
        except dd.DeltaError:
            m["sweep"] = True   # B700: tried again every loop, before any new trade
        net = None
        try:
            net = fills_net(c.fills(p["id"], po.get("opened_at") or self.now() - 86400), float(p.get("contract_value") or 1))
        except dd.DeltaError:
            net = None
        est = net is None
        if est:   # no fills read: a plain estimate from the entry and the last price
            cv = float(p.get("contract_value") or 1)
            net = round((float(self.px.get(k) or po.get("entry") or 0) - float(po.get("entry") or 0)) * po.get("size", 0) * cv * po.get("side", 1)
                        - float(self.px.get(k) or 0) * po.get("size", 0) * cv * dd.FEE_TAKER * 2, 4)
        why = why or ("tp" if net >= 0 else "stop")
        m["pnl"] = round(m["pnl"] + net, 4)
        m["trades"] += 1
        m["wins"] += 1 if net > 0 else 0
        self.day(k)["pnl"] = round(self.day(k)["pnl"] + net, 4)
        m["last_why"], m["pause"] = why, self.now() + (STOP_PAUSE if why in ("stop", "flip", "trail") else (FB["cooldown"] if k == "gold" else 0))
        row = {"t": int(self.now()), "rule": k, "coin": "BTC" if k == "btc" else "GOLD", "side": "L" if po.get("side", 1) > 0 else "S", "why": why,
               "entry": po.get("entry"), "size": po.get("size"), "net": net, "est": est, "opened_at": po.get("opened_at"), "line": "demo"}
        dd._append(os.path.join(self.dir, "trades.jsonl"), row)
        self.note("%s बंद: %s %+.2f$%s" % ("BTC चाल" if k == "btc" else "सोना", why, net, " (अनुमान)" if est else ""))
        m["pos"], m["closing"] = None, ""

    def close(self, k, why):
        """B700: close FIRST (reduce only, so neither this order nor a stop that fires meanwhile can open the opposite side), read the position
        again, and only when Delta shows it flat take the leftover stop and target off (book). A close that fails or fills in part leaves the
        stop on Delta and stays noted in m["closing"]: every loop tries it again until the position is flat."""
        c, p, m = self.c[k], self.products.get(k), self.m[k]
        if not c or not m["pos"]:
            return False
        m["closing"] = m.get("closing") or why
        if not p:   # pressed right after a restart: the loop closes it as soon as it knows the coin's product
            return False
        try:
            ps = c.position(p["id"])
            if ps["size"]:
                out = lambda again: c.place(p["id"], abs(ps["size"]), "sell" if ps["size"] > 0 else "buy", order_type="market_order", reduce_only=True,
                                            tag=("bkx%s%d%s" % (k[:2], int(self.now()), again))[:32])
                try:
                    out("")
                except dd.DeltaError as exc:
                    if not refused(exc) or not self.target_off(k):
                        raise
                    out("b")   # the full-size target was in the way: once more without it, the stop stays on
                ps = c.position(p["id"])
        except dd.DeltaError as exc:
            self.err[k] = "close: %s" % str(exc)[:60]
            return False
        if ps["size"]:
            self.err[k] = "close: %d lot बाकी, फिर कोशिश" % abs(ps["size"])
            return False
        self.book(k, m["closing"])
        return True

    def target_off(self, k):
        """takes only the target (the reduce-only limit order) off Delta, never the stop; True when one was there. The page then says it is off"""
        c, p, m = self.c[k], self.products[k], self.m[k]
        tgts = [o for o in c.orders(p["id"]) if o.get("reduce_only") and o.get("order_type") == "limit_order" and not o.get("stop_order_type")]
        for o in tgts:
            c.cancel(p["id"], o["id"])
        if tgts:
            m["pos"]["tgt"] = None
            self.note("%s: बंद करने के लिए लक्ष्य हटाया, स्टॉप लगा है" % ("BTC" if k == "btc" else "सोना"))
        return bool(tgts)

    def guard(self, k, ps):
        """B700: every loop, for an open trade: which stop does Delta really hold? The page shows that one; a missing stop goes back on at once
        (at the last wanted price), a second one left over comes off. A price already past the wanted stop closes the trade, as the stop would have."""
        c, p, m = self.c[k], self.products[k], self.m[k]
        po, pid, tick = m["pos"], p["id"], float(p.get("tick_size") or 0.01)
        want = po.get("want") or po.get("stop")
        if not want and k == "gold" and m.get("dist"):
            want = po["entry"] * (1 - po["side"] * float(m["dist"]) / 100)
        out = "sell" if po["side"] > 0 else "buy"
        held = [o for o in c.orders(pid) if o.get("stop_order_type") == "stop_loss_order" and o.get("side", out) == out]
        if held:
            near = min(held, key=lambda o: abs(float(o.get("stop_price") or 0) - float(want or 0)))
            po["stop"], po["no_stop"] = float(near.get("stop_price") or 0) or None, 0
            for o in held:
                if o is not near:
                    try:
                        c.cancel(pid, o["id"])
                    except dd.DeltaError:
                        pass   # still a closing-only order: the next loop tries again
            if want and po["stop"] and abs(po["stop"] - float(want)) >= tick and self.now() >= float(po.get("move_at") or 0) \
                    and po["side"] * (float(self.px[k]) - float(want)) > tick:   # the trail's move did not reach Delta: again, at most every 5 minutes
                po["move_at"] = self.now() + 300
                self.set_stop(k, want, abs(ps["size"]))
            return
        po["stop"] = None
        if not want:
            return
        if po["side"] * (float(self.px[k]) - float(want)) <= tick:
            self.close(k, "stop")
            return
        self.note("⚠ %s स्टॉप Delta पर नहीं था, फिर लगाया जा रहा है" % ("BTC" if k == "btc" else "सोना"))
        self.set_stop(k, want, abs(ps["size"]))

    def settle(self, k, ps):
        """B700: what comes before any new decision in a loop. True = the loop goes on, False = nothing else this time"""
        c, p, m = self.c[k], self.products[k], self.m[k]
        op = m.get("opening")
        if op and not m["pos"]:   # the opening order went out but its answer was lost: if it filled, it is ours, with its stop
            m["opening"], m["note"] = None, ""
            name = "BTC चाल" if k == "btc" else "सोना"
            if ps["size"] and (ps["size"] > 0) == (op["side"] > 0):
                self.note("%s खुला: %s %d lot (Delta ने देर से बताया)" % (name, "LONG" if op["side"] > 0 else "SHORT", abs(ps["size"])))
                self.adopt(k, ps, op)
                return False
            if not ps["size"]:
                m["note"] = "खुलने का ऑर्डर नहीं भरा"
                self.note("%s: खुलने का ऑर्डर नहीं भरा" % name)
        if m["pos"] and not ps["size"]:
            self.book(k, m.get("closing"))   # the stop or target on Delta took it, or our own close filled late
        if m.get("sweep") and not m["pos"] and not ps["size"]:   # a leftover order that did not come off: first that, then a new trade
            c.cancel_all(p["id"])
            m["sweep"] = False
        if m["pos"]:
            self.guard(k, ps)
            if m["pos"] and m.get("closing"):
                self.close(k, m["closing"])
                return not m["pos"]
        return True

    def fix_mode(self, c):
        """B705 (owner 26 Dec "Auto karo"): Demo account C to isolated margin, at most once an hour; both results are written down"""
        if self.now() - self.mode_fix_at < 3600:
            return
        self.mode_fix_at = self.now()
        try:
            uid = (c.balance() or {}).get("uid")
            if not uid:
                raise dd.DeltaError("खाता id नहीं मिला")
            c.set_margin_mode(uid)
            self.mode_c, self.mode_c_at = "isolated", self.now()
            self.note("खाता C: margin mode Isolated किया (अपने-आप)")
        except Exception as exc:
            self.note("⚠ खाता C margin mode नहीं बदला (%s): Demo साइट पर हाथ से बदलें" % str(exc)[:40])

    def open(self, k, side, size, stop_px):
        """market in, then the stop at once (and the target for gold); a stop Delta refuses twice closes the position again"""
        c, p = self.c[k], self.products[k]
        pid = p["id"]
        lev = TREND["lev"] if k == "btc" else int(self.f3cfg()["lev"])
        shared = self.mode_c in ("cross", "portfolio")
        try:
            c.set_leverage(pid, lev)
            self.lev_note[k] = ""
        except dd.DeltaError as exc:   # B696: account C may be cross: only a refusal about the margin mode is passed over
            if not (dd.mode_refusal(str(exc)) or dd.lev_unsupported(str(exc)) or shared):
                raise
            shared = True
            self.lev_note[k] = "leverage Delta ख़ुद रखता है (%s): आकार contract में वही" % str(exc)[:40]
        if shared:   # B698: a loss is paid from the whole account - the loss at the stop plus the margin must be there before the order
            px, cv = float(self.px[k]), float(p.get("contract_value") or 1)
            dist = abs(px - float(stop_px)) if stop_px else px * float(self.m[k].get("dist") or 3) / 100
            want = size * cv * (dist + px / lev)
            money = float((c.balance() or {}).get("total") or 0)
            if money < want:
                self.m[k]["note"] = "साझा margin वाला खाता: स्टॉप तक घाटा + margin के लिए $%.0f चाहिए, है $%.0f" % (want, money)
                return False
        t0 = int(self.now())
        op = self.m[k]["opening"] = {"side": side, "size": size, "stop": stop_px, "t0": t0}
        self.save()   # B700: noted on disk before the order, so a lost answer or a restart never leaves a trade without its stop
        try:
            c.place(pid, size, "buy" if side > 0 else "sell", order_type="market_order", tag=("bko%s%d" % (k[:2], t0))[:32])
        except dd.DeltaError as exc:   # B705: a portfolio account does not trade gold: put account C on isolated, the next loop tries again
            if "margin_mode" in str(exc):
                self.fix_mode(c)
            raise
        ps = c.position(pid)
        if not ps["size"]:   # maybe Delta shows it a moment late: "opening" stays, the next loop takes it over with its stop or drops it (settle)
            self.m[k]["note"] = "ऑर्डर गया, Delta की पुष्टि का इंतज़ार"
            return False
        self.m[k]["opening"] = None
        self.adopt(k, ps, op)
        return True

    def adopt(self, k, ps, op):
        """a filled opening order becomes the open trade: the stop at once, then the target for gold"""
        c, p, side = self.c[k], self.products[k], op["side"]
        ent, stop_px, tgt_px = ps["entry"] or self.px[k], op["stop"], None
        self.m[k]["pos"] = {"side": side, "size": abs(ps["size"]), "entry": ent, "opened_at": op["t0"], "stop": None, "tgt": None}
        self.m[k]["closing"] = ""
        if k == "gold":   # stop and target from the Demo fill, same % as the paper line
            d = self.m[k]["dist"]
            stop_px, tgt_px = ent * (1 - side * d / 100), ent * (1 + side * d * F3["rr"] / 100)
        self.set_stop(k, stop_px)
        if tgt_px and self.m[k]["pos"]:
            tick = p.get("tick_size") or 0.01
            try:
                c.place(p["id"], abs(ps["size"]), "sell" if side > 0 else "buy", limit_price=str(dd._round_tick(tgt_px, tick)), reduce_only=True,
                        tag=("bkt%s%d" % (k[:2], op["t0"]))[:32])
                self.m[k]["pos"]["tgt"] = dd._round_tick(tgt_px, tick)
            except dd.DeltaError as exc:
                self.note("⚠ %s लक्ष्य नहीं लगा (%s)" % (k, str(exc)[:40]))

    def set_stop(self, k, stop_px, size=None):
        """the new stop goes on first; only then the old one comes off - never a moment without a stop"""
        c, p, po = self.c[k], self.products[k], self.m[k]["pos"]
        pid, tick = p["id"], p.get("tick_size") or 0.01
        sp = dd._round_tick(stop_px, tick)
        po["want"] = sp   # B700: kept, so a stop that is missing on Delta can go back on
        if po.get("stop") and abs(float(po["stop"]) - sp) < float(tick):
            return
        old = [o for o in c.orders(pid) if o.get("stop_order_type") == "stop_loss_order"]
        try:
            c.place(pid, size or po["size"], "sell" if po["side"] > 0 else "buy", order_type="market_order", stop_price=str(sp),
                    stop_type="stop_loss_order", reduce_only=True, tag=("bks%s%d%s" % (k[:2], int(self.now()), str(sp)[-4:]))[:32])
            po["stop"], po["no_stop"] = sp, 0
        except dd.DeltaError as exc:
            if refused(exc):   # B700: a refusal counts; Delta being down does not (it is tried again every loop)
                po["no_stop"] = int(po.get("no_stop") or 0) + 1
            self.note("⚠ %s स्टॉप नहीं लगा (%s)" % (k, str(exc)[:40]))
            if not old and int(po.get("no_stop") or 0) >= 2:
                self.close(k, "no_stop")
            return
        for o in old:
            try:
                c.cancel(pid, o["id"])
            except dd.DeltaError as exc:
                if "not_found" not in str(exc):
                    self.note("⚠ %s पुराना स्टॉप नहीं हटा" % k)

    def f3cfg(self):
        rows, st = self.rows()
        fb = dict(FB, **(((st.get("settings") or {}).get("coin_fb") or {}).get("GOLD") or {}))
        fb.update(F3)
        fb["base"] = self.settings["gold_margin"]
        return fb

    def may_open(self, k, margin):
        m = self.m[k]
        if not self.settings["on"][k]:
            return "बंद"
        if self.day_hit(k):
            return "आज की घाटा सीमा पूरी"
        if self.now() < float(m.get("pause") or 0):
            return "रुका है"
        try:
            bal = self.c[k].balance()
        except dd.DeltaError as exc:
            return dd.key_problem(str(exc)) or "Delta: %s" % str(exc)[:40]
        if float(bal.get("avail") or 0) < margin * 1.05:
            return "पैसा कम: $%.0f चाहिए" % margin
        return ""

    def demo_btc(self):
        k, c, m = "btc", self.c["btc"], self.m["btc"]
        p = self.products[k]
        cv = float(p.get("contract_value") or 0.001)
        ps = c.position(p["id"])
        if not self.settle(k, ps):
            return
        if not m["pos"] and ps["size"] and self.c[k].position(p["id"])["size"]:
            m["note"] = "बिना रिकॉर्ड की position मिली: स्टॉप देखें, नया सौदा नहीं"
            return
        now = self.now()
        last_done = now - now % H4 - H4   # start of the newest bar that has closed
        if now % H4 < 60 or (m["last_t"] and last_done <= m["last_t"]):   # nothing new yet (one minute after the close for a final bar)
            return
        bars = h4_from_rows(c.candles4h(now), now)
        if not bars or bars[-1][0] <= m["last_t"]:
            return
        fresh = not m["last_t"]
        stake = self.settings["stake_btc"]
        for i, b in enumerate(bars):
            if b[0] <= m["last_t"]:
                continue
            m["last_t"] = b[0]
            ev = trend_bar(m["rule"], bars[:i + 1], stake)
            if fresh:   # the first read only warms the rule up: no trade from an old bar, and the rule waits for a NEW break
                m["rule"]["pos"] = 0
                continue
            dd._append(os.path.join(self.dir, "signals.jsonl"), {"t": int(now), "bar": b[0], "close": b[4], "atr": round(m["rule"].get("atr") or 0, 4),
                                                                  "pos": m["rule"].get("pos"), "stop": round(m["rule"].get("stop") or 0, 4), "ev": ev, "line": "btc"})
            for e in ev:
                if e[0] == "exit" and m["pos"]:
                    self.close(k, "trail")
                elif e[0] == "enter" and not m["pos"]:
                    size = int(float(e[3]) / (self.px[k] * cv))
                    if size < 1:
                        m["note"] = "lot बड़ा: $%.0f का सौदा, सबसे छोटा lot $%.0f" % (e[3], self.px[k] * cv)
                        continue
                    why = self.may_open(k, size * self.px[k] * cv / TREND["lev"])
                    if why:
                        m["note"] = "संकेत आया, सौदा नहीं: " + why
                        continue
                    if self.open(k, e[1], size, e[4] - e[1] * TREND["safety_atr"] * m["rule"]["atr"]):
                        self.note("BTC चाल खुली: %s %d lot, स्टॉप %.0f" % ("LONG" if e[1] > 0 else "SHORT", size, e[4]))
                    if m.get("opening"):   # not known yet whether it filled: any later bar waits for the next loop
                        return
        if m["pos"] and m["rule"].get("pos") == m["pos"]["side"]:   # the safety stop follows the trail, 1 ATR further out
            self.set_stop(k, m["rule"]["stop"] - m["pos"]["side"] * TREND["safety_atr"] * m["rule"]["atr"])

    def demo_gold(self):
        k, c, m = "gold", self.c["gold"], self.m["gold"]
        p = self.products[k]
        cv = float(p.get("contract_value") or 0.001)
        ps = c.position(p["id"])
        if not self.settle(k, ps):
            return
        if not m["pos"] and ps["size"] and self.c[k].position(p["id"])["size"]:
            m["note"] = "बिना रिकॉर्ड की position मिली: स्टॉप देखें, नया सौदा नहीं"
            return
        rows, st = self.rows()
        row = rows.get("GOLD") or {}
        if not row.get("px") or not px_fresh(row, st, self.now()):
            m["note"] = "सोने का असली भाव पुराना: नया सौदा नहीं"
            return
        sig = f3_signal(row)
        if m["pos"]:
            if sig and sig != ("UP" if m["pos"]["side"] > 0 else "DOWN"):
                self.close(k, "flip")
            return
        fb = self.f3cfg()
        if not sig or float(row.get("adx") or 0) < fb["adx_min"]:
            m["note"] = "संकेत नहीं (%s, ADX %s)" % (sig or "3/4 नहीं", row.get("adx"))
            return
        margin = fb["base"]
        size = int(margin * fb["lev"] / (self.px[k] * cv))
        why = self.may_open(k, margin) if size >= 1 else "lot बड़ा"
        if why:
            m["note"] = why
            return
        m["dist"] = round(f3_dist(fb, row.get("atr")), 3)
        side = 1 if sig == "UP" else -1
        if self.open(k, side, size, None):
            m["note"] = ""
            self.note("सोना 2 गुना खुला: %s %d lot, स्टॉप %.2f%%" % ("LONG" if side > 0 else "SHORT", size, m["dist"]))

    def demo(self):
        for k in ("btc", "gold"):
            c = self.c[k]
            if not (c and c.ok()):
                continue
            try:
                if k not in self.products:
                    self.products[k] = c.product()
                tk = c.ticker()
                self.px[k] = float(tk.get("mark_price") or tk.get("close") or 0) or None
                self.key_err["C"] = None
                self.err[k] = ""
                if self.px[k]:
                    (self.demo_btc if k == "btc" else self.demo_gold)()
                    self.key_ok_c = int(self.now())   # B696: a signed call (the position read) worked with key C
                    if self.now() - self.mode_c_at >= 600:
                        self.mode_c_at = self.now()
                        try:
                            self.mode_c = c.margin_mode()
                        except Exception:
                            pass
            except dd.DeltaError as exc:
                self.key_err["C"] = dd.key_problem(str(exc))
                self.err[k] = str(exc)[:80]
            except Exception as exc:   # one bad reply never stops the other rule or the loop
                self.err[k] = "%s %s" % (type(exc).__name__, str(exc)[:60])

    # -- record table (paper, real prices)
    def paper_step(self):
        rows, st = self.rows()
        if not rows:
            return
        t = self.now()
        if not self.since:
            self.since = int(t)
        out = []
        slot = int(t // 28800)
        do_fund = slot != self.fslot
        self.fslot = slot
        bars = self.h4()
        for coin in COINS:
            row = rows.get(coin) or {}
            px = row.get("px")
            fresh = px_fresh(row, st, t)
            if not px or not fresh:
                continue
            px = float(px)
            book = self.paper.setdefault(coin, {})
            for rule, staged in (("h8", False), ("h32", True)):
                h = PaperHedge(book.setdefault(rule, {}), staged)
                if do_fund:
                    h.funding(px, row.get("fund"))
                h.step(t, px, out, coin, rule)
            tr = PaperTrend(book.setdefault("trend", {}))
            b = bars.get(coin) or []
            if b:
                if not tr.st["last_t"]:   # warm up on the bars before the start, no trade from them
                    for i in range(len(b)):
                        trend_bar(tr.st["rule"], b[:i + 1], 500.0)
                    tr.st["last_t"] = b[-1][0]
                    tr.st["rule"]["pos"] = 0
                else:
                    tr.bars(b, 500.0)
            if do_fund:
                tr.funding(px, row.get("fund"))
            tr.fill(t, px, out, coin)
            book["px"] = px
        for r in out:
            dd._append(os.path.join(self.dir, "paper-trades.jsonl"), r)

    def table(self, crypto_state):
        lines = ((crypto_state or {}).get("fb_lines") or {}).get("f3_rr2") or {}
        f3c = lines.get("coins") or {}
        out = {}
        for coin in COINS:
            b = self.paper.get(coin) or {}
            px = float(b.get("px") or 0)
            r = {}
            for rule, staged in (("h8", False), ("h32", True)):
                if b.get(rule) and px > 0:   # B704 (Doc list): no price yet = no number (the page shows "—"), never a made-up 0.0
                    r[rule] = round(PaperHedge(b[rule], staged).net(px), 2)
            if b.get("trend") and px > 0:
                r["trend"] = round(PaperTrend(b["trend"]).net(px), 2)
            if coin in f3c:
                r["f3"] = f3c[coin]
            out[coin] = r
        return {"since": self.since, "f3_since": lines.get("since"), "rows": out}

    # -- one loop
    def tick(self):
        self.settings = clean_settings(dd._read(os.path.join(self.dir, "settings.json"), {}))
        self.take_cmd()
        for k in ("btc", "gold"):
            self.day(k)
        try:   # B696: ETH may use only what its own ladder needs at 9 averages (+5 %): nothing changes in an account of its own,
            # and in an account shared with SOL it stays off SOL's money
            self.eth.budget = round(max([dd.ladder_loss(self.eth.stage_cf({"stage": 3}, self.eth.cf(x)))["need"] for x in ("L", "S")]
                                        + [self.eth.pol_plan(self.eth.pol(x), x)[0] for x in ("L", "S") if self.eth.pol_on.get(x)]) * 1.05, 2)   # B704: + the new rule's band
        except Exception:
            self.eth.budget = None
        try:
            self.eth.tick()
        except Exception as exc:
            self.err["eth"] = "%s %s" % (type(exc).__name__, str(exc)[:60])
        bad = [d for d in self.eth.pressed if not d["ok"] and self.now() - d["t"] <= 60]
        mine = [x for x in self.pressed if x["a"] == "close_eth" or x["a"] in ETH_POL]
        if bad and mine:   # B700: an ETH press is carried out by the ETH hedge; its refusal is this press's answer
            mine[-1].update(ok=False, why=bad[-1]["why"])
        self.demo()
        try:
            self.paper_step()
        except Exception as exc:
            self.err["paper"] = "%s %s" % (type(exc).__name__, str(exc)[:60])
        self.save()

    def state(self):
        rows, st = self.rows()
        ms = {}
        for k in ("btc", "gold"):
            m, c = self.m[k], self.c[k]
            cv = float((self.products.get(k) or {}).get("contract_value") or 0)
            po, px = m["pos"], self.px.get(k)
            upnl = round((px - po["entry"]) * po["size"] * cv * po["side"], 2) if po and px and cv else 0.0
            ms[k] = {"on": self.settings["on"][k], "key": bool(c and c.ok()), "pos": po, "closing": bool(m.get("closing")), "upnl": upnl, "pnl": round(m["pnl"], 2), "trades": m["trades"],
                     "wins": m["wins"], "day": m["day"], "day_limit": self.settings["day_loss"][k], "day_hit": self.day_hit(k), "note": m.get("note") or "",
                     "err": self.err.get(k) or "", "px": px, "lot_usd": round(px * cv, 2) if px and cv else None,
                     "rule": {x: (round(v, 4) if isinstance(v, float) else v) for x, v in (m.get("rule") or {}).items()}}
        ms["btc"]["stake"] = self.settings["stake_btc"]
        ms["gold"]["margin"] = self.settings["gold_margin"]
        eth = self.eth.state()
        eth_sides = {s: {x: eth["sides"][s].get(x) for x in ("open", "n", "max", "stage", "stage_hold", "stop", "avg", "size", "open_net", "pnl",
                                                             "tp_n", "stops", "key_state", "key_err", "block", "run_range", "loss_now", "bal",
                                                             "order_err", "mode", "lev_note", "budget", "pol", "avg_why", "liq", "at_stop", "tp", "fund", "liq_stop")}
                     for s in ("L", "S")}
        return {"ver": 1, "demo_only": True, "net": "testnet", "at": int(self.now()), "settings": self.settings,
                "eth": {"on": eth["demo_on"], "px": eth["px"], "sides": eth_sides, "day": eth["day"], "day_hit": eth["day_hit"],
                        "day_limit": eth["settings"]["day_loss"], "cap": eth["settings"]["trade_loss_cap"], "err": eth["err"],
                        "trades": eth["trades"][-10:], "events": eth["events"][-6:]},
                "btc": ms["btc"], "gold": ms["gold"], "table": self.table(st), "events": self.events[-12:], "pressed": self.pressed,
                "key_err": self.key_err, "err": {k: v for k, v in self.err.items() if v},
                "key_c": self.key_state_c(), "mode_c": self.mode_c, "lev_note": {k: v for k, v in self.lev_note.items() if v}}

    def key_state_c(self):
        """B696: key C as the A/B keys show it: none, refused, ok (a signed call worked in the last 2 minutes) or wait"""
        c = self.c.get("btc")
        if not (c and c.ok()):
            return "none"
        if self.key_err.get("C"):
            return "refused"
        return "ok" if self.key_ok_c and self.now() - self.key_ok_c < 120 else "wait"

    def save(self):
        dd._write(os.path.join(self.dir, "rules.json"), {"m": self.m, "paper": self.paper, "since": self.since, "fslot": self.fslot,
                                                         "events": self.events})
        dd._write(os.path.join(self.dir, "state.json"), self.state())


def keys_from_env(env=None):
    env = os.environ if env is None else env
    out = {}
    for a in ("A", "B", "C"):
        k, s = env.get("DELTA_RULES_%s_KEY" % a, ""), env.get("DELTA_RULES_%s_SECRET" % a, "")
        if k and s:
            out[a] = (k, s)
    return out


def main():
    priv = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
    r = Rules(os.path.join(priv, "delta-rules"), keys_from_env(), price_file=os.path.join(priv, "crypto", "state.json"),
              h4_file=os.path.join(priv, "crypto", "h4.json"))
    r.note("सेवा शुरू (Demo, testnet, ETH / BTC / सोना)")
    while True:
        r.tick()
        busy = r.eth.demo_on or any(r.settings["on"].values()) or any(m["pos"] for m in r.m.values())
        time.sleep(5 if busy else 20)


if __name__ == "__main__":
    sys.exit(main())

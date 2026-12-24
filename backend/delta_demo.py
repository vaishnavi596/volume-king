"""B677 (owner 24 Dec "10x, 15%"): the SOL hedge on Delta Exchange India's TESTNET (the Demo account, play money). NOT real money.

* DEMO ONLY: the code talks to the Delta testnet address and nothing else; any other address (the real-money one included) is refused here.
  Moving to real money is a later, separate decision of the owner and needs a code change - no setting or command can do it.
* Two sub-accounts, one key each: LONG (only buys to open) and SHORT (only sells to open), so the two sides never net.
* Orders sit on Delta in advance (owner 20/24 Dec): right after a side opens, its stop (stop-market, reduce-only, at -range % from the first
  entry, always before liquidation), its take-profit (limit, reduce-only, tp % from the average) and the NEXT `rest_avg` averaging limit
  orders. After a fill the stop and TP are re-sized/re-priced (new one first, old one cancelled after - never a moment without a stop).
  When a side is closed every order left on it is cancelled at once.
* The owner turns the Demo on and off on the phone; nothing here turns itself on. Closing a side on the warning is by hand unless the
  owner flips the switch to auto; the stop on Delta stays in both modes.
* Paper is untouched: the paper crypto engine runs as before. Beside the Demo a record-only paper line ("cmp") runs the same settings
  on the real SOL price from the paper engine's state file (one shared price feed, no second download), from the same start time.
* Keys: read from the environment (systemd EnvironmentFile, a root-only file); never printed, logged, stored in state or sent anywhere
  but in the signed request headers to the testnet.
Stdlib only, python3.9."""
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from . import crypto_engine as ce
except ImportError:
    import crypto_engine as ce

DEMO_ONLY = True   # there is no real-money path in this file
TESTNET = "https://cdn-ind.testnet.deltaex.org"
COIN, SYMBOL = "SOL", "SOLUSD"
IST = timezone(timedelta(hours=5, minutes=30))
LEVS = (5, 10, 15)
RANGES = (5, 10, 15, 20, 25, 30, 35)
AVGS = (3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)
MAINT = 0.005
FEE_TAKER, FEE_MAKER = 0.0005, 0.0002   # Delta India futures (support article "Fees on Options and Futures Trading")
INR_PER_USD = 85.0   # Delta India's own rupee rate for the wallet
P5_CF = {"on": True, "lev": 5, "range": 30, "max_avg": 10, "base": 15.0, "avg": 11.0, "mult": 1.1, "tp": 1.6}   # record-only paper line
SIDE_DEFAULT = {"on": True, "lev": 15, "range": 10, "max_avg": 10, "base": 10.0, "avg": 7.5, "mult": 1.1, "tp": 1.6}   # B677: 2/3 of the Anmol sizes so all 10 averages fit about $150 a side
DEFAULTS = {"demo_on": False, "rest_avg": 2, "day_loss": 40.0, "ceiling": 600.0, "close_mode": "manual", "cooldown": 15,
            "sides": {"L": dict(SIDE_DEFAULT), "S": dict(SIDE_DEFAULT)}}
CMDS = ("demo_on", "demo_off", "close_L", "close_S", "close_all", "mode_manual", "mode_auto", "warn_ok_L", "warn_ok_S")
WARN_USED = 60.0   # % of the range used
STOP_PAUSE = 1800  # B660-like: 30 min pause on a side after a stop or a cut
WARN_HOLD = 60     # seconds a warning must hold before auto mode closes the side


def key_problem(msg):
    """B677: a Delta error about the key put in plain Hindi for the page; None when it is not about the key"""
    m = str(msg or "").lower()
    if "ip" in m.split("_") or "ip_" in m or "whitelist" in m:
        return "IP मना: key में सर्वर IP 130.210.80.24 डालें"
    if "invalid_api_key" in m or "api_key" in m or m.startswith("http_401"):
        return "key ग़लत या Demo की नहीं (असली खाते की key यहाँ नहीं चलती)"
    if "unauthorized" in m or "permission" in m or m.startswith("http_403"):
        return "key में Trading की अनुमति नहीं: नई key बनाते समय Trading चुनें"
    if "signature" in m:
        return "secret ग़लत लगता है: key और secret फिर से डालें"
    return None


class DeltaError(Exception):
    pass


def _num(x, lo, hi, d):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return d
    return d if v != v else max(lo, min(hi, v))


def _pick(x, allowed, d):
    try:
        v = int(float(x))
    except (TypeError, ValueError):
        return d
    return v if v in allowed else d


def clean_side(p, base=None):
    p = p if isinstance(p, dict) else {}
    b = dict(base or SIDE_DEFAULT)
    return {"on": bool(p.get("on", b["on"])), "lev": _pick(p.get("lev"), LEVS, b["lev"]), "range": _pick(p.get("range"), RANGES, b["range"]),
            "max_avg": _pick(p.get("max_avg"), AVGS, b["max_avg"]), "base": _num(p.get("base"), 5, 500, b["base"]),
            "avg": _num(p.get("avg"), 1, 500, b["avg"]), "mult": _num(p.get("mult"), 1, 2, b["mult"]), "tp": _num(p.get("tp"), 0.3, 10, b["tp"])}


def clean_settings(s):
    s = s if isinstance(s, dict) else {}
    sides = s.get("sides") if isinstance(s.get("sides"), dict) else {}
    return {"demo_on": False,   # never from a settings write: only the phone's own "demo_on" command turns the Demo on
            "rest_avg": _pick(s.get("rest_avg"), (1, 2, 3, 4, 5, 10, 15), DEFAULTS["rest_avg"]),
            "day_loss": _num(s.get("day_loss"), 5, 1000, DEFAULTS["day_loss"]), "ceiling": _num(s.get("ceiling"), 50, 20000, DEFAULTS["ceiling"]),
            "close_mode": "auto" if s.get("close_mode") == "auto" else "manual", "cooldown": int(_num(s.get("cooldown"), 5, 3600, DEFAULTS["cooldown"])),
            "sides": {k: clean_side(sides.get(k)) for k in ("L", "S")}}


def clean_cmd(c):
    act = str((c or {}).get("action") or "")
    if act not in CMDS:
        raise ValueError("unknown demo command")
    return {"action": act, "at": int(time.time())}


def ladder_cap(cf, n=None):
    """money one side locks when every average is filled (start + all averages), $"""
    n = cf["max_avg"] if n is None else n
    return float(cf["base"]) + sum(float(cf["avg"]) * float(cf["mult"]) ** i for i in range(int(n)))


def step_pct(cf):
    return float(cf["range"]) / (int(cf["max_avg"]) + 0.5)


def level_price(first, cf, side, i):
    """price of average i (1..max) - each one step below (LONG) / above (SHORT) the one before, from the first entry"""
    f = (1 - step_pct(cf) / 100.0) if side == "L" else (1 + step_pct(cf) / 100.0)
    return first * f ** i


def stop_price(first, cf, side):
    return first * (1 - cf["range"] / 100.0) if side == "L" else first * (1 + cf["range"] / 100.0)


def plan_check(cf):
    """the owner's numbers before a change: money for all averages, loss at the stop, liquidation distance, safe or not.
    Same isolated-margin walk as the paper page's range chips (B660 range_safe), on a price of 100."""
    lev = float(cf["lev"])
    q, cost, mg, last, n, filled = cf["base"] * lev / 100.0, cf["base"] * lev, cf["base"], 100.0, int(cf["max_avg"]), 0
    st = step_pct(cf)
    liq_at = None
    for i in range(n):
        trig = last * (1 - st / 100)
        liq = (cost - mg) / ((1 - MAINT) * q)
        if liq >= trig:
            liq_at = round((1 - liq / 100.0) * 100, 1)
            break
        m = cf["avg"] * cf["mult"] ** i
        q, cost, mg, last, filled = q + m * lev / trig, cost + m * lev, mg + m, trig, filled + 1
    liq = (cost - mg) / ((1 - MAINT) * q)
    stop = 100 - cf["range"]
    safe = liq_at is None and liq < stop
    loss = cost - q * stop + cost * FEE_TAKER * 2 if safe else mg
    safe_levs = [lv for lv in LEVS if lv != cf["lev"] and plan_check_lev(cf, lv)]
    return {"need": round(ladder_cap(cf), 2), "stop_loss": round(loss, 2), "liq_pct": liq_at if liq_at is not None else round(100 - liq, 1),
            "filled_before_liq": filled if liq_at is not None else n, "safe": bool(safe), "safe_levs": safe_levs}


def plan_check_lev(cf, lev):
    c2 = dict(cf, lev=lev)
    lv = float(lev)
    q, cost, mg, last = c2["base"] * lv / 100.0, c2["base"] * lv, c2["base"], 100.0
    st = step_pct(c2)
    for i in range(int(c2["max_avg"])):
        trig = last * (1 - st / 100)
        if (cost - mg) / ((1 - MAINT) * q) >= trig:
            return False
        m = c2["avg"] * c2["mult"] ** i
        q, cost, mg, last = q + m * lv / trig, cost + m * lv, mg + m, trig
    return (cost - mg) / ((1 - MAINT) * q) < 100 - c2["range"]


def contracts(margin, lev, px, cv):
    if not px or not cv:
        return 0
    return max(1, int(round(float(margin) * float(lev) / (float(px) * float(cv)))))


def _round_tick(px, tick):
    tick = float(tick or 0.001)
    return round(round(float(px) / tick) * tick, 8)


# ---------------------------------------------------------------- the signed testnet client
class Client:
    def __init__(self, key, secret, base=TESTNET, opener=None):
        if base != TESTNET:
            raise DeltaError("DEMO_ONLY: only the Delta testnet address is allowed")
        self.base, self._key, self._secret = base, str(key or ""), str(secret or "")
        self.opener = opener or urllib.request.urlopen
        self.last_ms = None

    def __repr__(self):
        return "Client(testnet, key=%s)" % ("set" if self._key else "none")

    def ok(self):
        return bool(self._key and self._secret)

    def request(self, method, path, query=None, body=None, auth=True):
        qs = ("?" + "&".join("%s=%s" % (k, urllib.parse.quote_plus(str(v))) for k, v in query.items())) if query else ""
        data = json.dumps(body, separators=(",", ":")) if body is not None else ""
        headers = {"User-Agent": "botking-demo", "Content-Type": "application/json", "Accept": "application/json"}
        if auth:
            if not self.ok():
                raise DeltaError("NO_KEY")
            ts = str(int(time.time()))
            sig = hmac.new(self._secret.encode(), (method + ts + path + qs + data).encode(), hashlib.sha256).hexdigest()
            headers.update({"api-key": self._key, "timestamp": ts, "signature": sig})
        url = self.base + path + qs
        if not url.startswith(TESTNET + "/"):
            raise DeltaError("DEMO_ONLY")
        req = urllib.request.Request(url, data=data.encode() if data else None, method=method, headers=headers)
        t0 = time.monotonic()
        try:
            with self.opener(req, timeout=8) as r:
                out = json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            try:
                out = json.loads(e.read().decode() or "{}")
            except Exception:
                out = {}
            err = (out.get("error") or {}) if isinstance(out, dict) else {}
            raise DeltaError("HTTP_%s %s" % (e.code, (err.get("code") if isinstance(err, dict) else err) or ""))
        finally:
            self.last_ms = int((time.monotonic() - t0) * 1000)
        if isinstance(out, dict) and out.get("success") is False:
            err = out.get("error") or {}
            raise DeltaError(str(err.get("code") if isinstance(err, dict) else err)[:60])
        return out.get("result") if isinstance(out, dict) and "result" in out else out

    # -- reads
    def product(self):
        return self.request("GET", "/v2/products/%s" % SYMBOL, auth=False)

    def ticker(self):
        return self.request("GET", "/v2/tickers/%s" % SYMBOL, auth=False)

    def position(self, pid):
        r = self.request("GET", "/v2/positions", {"product_id": pid})
        r = r[0] if isinstance(r, list) and r else r
        r = r if isinstance(r, dict) else {}
        return {"size": int(float(r.get("size") or 0)), "entry": float(r.get("entry_price") or 0) or None,
                "liq": float(r.get("liquidation_price") or 0) or None, "margin": float(r.get("margin") or 0)}

    def orders(self, pid):
        r = self.request("GET", "/v2/orders", {"product_ids": pid, "states": "open,pending"})
        return [o for o in (r or []) if isinstance(o, dict)]

    def balance(self):
        rows = self.request("GET", "/v2/wallet/balances") or []
        rows = [w for w in rows if isinstance(w, dict)] if isinstance(rows, list) else []
        sym = lambda w: str(w.get("asset_symbol") or (w.get("asset") or {}).get("symbol") or "")
        best = next((w for w in rows if sym(w) == "USD"), None) or next((w for w in rows if float(w.get("balance") or 0) > 0), None)
        if not best:
            return {"total": 0.0, "avail": 0.0, "asset": "-"}
        # B677: orders are margined in USD; if Delta ever sends the wallet in INR, turn it into USD at Delta's rate
        k = 1.0 / INR_PER_USD if sym(best) == "INR" else 1.0
        uid = best.get("user_id")   # B677: which Delta account this key reads (shown on the page; two sides on one account are refused)
        return {"total": float(best.get("balance") or 0) * k, "avail": float(best.get("available_balance") or 0) * k, "asset": sym(best),
                "uid": str(uid) if uid not in (None, "") else None}

    # -- writes (testnet only)
    def set_leverage(self, pid, lev):
        return self.request("POST", "/v2/products/%s/orders/leverage" % pid, body={"leverage": int(lev)})

    def place(self, pid, size, side, order_type="limit_order", limit_price=None, stop_price=None, stop_type=None, reduce_only=False, tag=""):
        body = {"product_id": pid, "size": int(size), "side": side, "order_type": order_type}
        if limit_price is not None:
            body["limit_price"] = str(limit_price)
        if stop_type:
            body.update(stop_order_type=stop_type, stop_price=str(stop_price), stop_trigger_method="mark_price")
        if reduce_only:
            body["reduce_only"] = True
        if tag:
            body["client_order_id"] = tag[:32]
        return self.request("POST", "/v2/orders", body=body)

    def cancel(self, pid, oid):
        return self.request("DELETE", "/v2/orders", body={"id": oid, "product_id": pid})

    def cancel_all(self, pid):
        return self.request("DELETE", "/v2/orders/all", body={"product_id": pid, "cancel_limit_orders": True, "cancel_stop_orders": True})


def _read(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def _write(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, separators=(",", ":"))
    os.replace(tmp, path)


def _append(path, obj):
    """B677: every closed trade is also added to an append-only day book (never trimmed, never overwritten) for the nightly backup"""
    try:
        with open(path, "a") as f:
            f.write(json.dumps(obj, separators=(",", ":")) + "\n")
    except OSError:
        pass


def new_side_state():
    return {"open": False, "first": None, "n": 0, "opened_at": 0, "bal_open": None, "closed_at": 0, "warn_since": 0, "warn_ok": False,
            "mismatch": "", "last_size": 0, "pnl": 0.0, "fees": 0.0, "cycles": 0, "tp": 0, "stops": 0, "manual": 0}


# ---------------------------------------------------------------- the Demo engine
class Demo:
    def __init__(self, base_dir, clients=None, now=time.time, price_file=None):
        self.dir = base_dir
        os.makedirs(self.dir, exist_ok=True)
        self.now = now
        self.clients = clients or {}
        self.price_file = price_file
        st = _read(os.path.join(self.dir, "demo.json"), {}) or {}
        self.sides = {k: dict(new_side_state(), **((st.get("sides") or {}).get(k) or {})) for k in ("L", "S")}
        self.trades = list(st.get("trades") or [])[-200:]
        self.day = st.get("day") or {"d": "", "L": 0.0, "S": 0.0}
        self.events = list(st.get("events") or [])[-40:]
        self.started_at = st.get("started_at") or 0
        self.cmp = st.get("cmp") or {}
        # B677: second record-only paper line, fixed 5x / 30 % / 10 averages (user's yes 24 Dec 12:07), runs from its own start
        self.p5 = st.get("p5") or {}
        self.p5_since = st.get("p5_since") or 0
        self.p5_worst = float(st.get("p5_worst") or 0.0)
        self.fslot = st.get("fslot") or {}
        self.key_err = {"L": None, "S": None}
        self.demo_on = bool(st.get("demo_on", False))
        self.close_mode = st.get("close_mode") or "manual"
        self.settings = clean_settings(_read(os.path.join(self.dir, "settings.json"), {}))
        self.product = None
        self.px = None
        self.err = ""
        self.ms = None
        self.bal = {"L": None, "S": None}
        self.pos = {"L": None, "S": None}
        self.ords = {"L": [], "S": []}
        self.hist = list(st.get("hist") or [])[-1500:]   # (t, testnet mark) every ~60 s for the 24 h move

    # -- small helpers
    def note(self, text):
        self.events.append("%s %s" % (datetime.fromtimestamp(self.now(), IST).strftime("%d %H:%M"), str(text)[:110]))
        self.events = self.events[-40:]

    def cf(self, s):
        return self.settings["sides"][s]

    def day_reset(self):
        d = datetime.fromtimestamp(self.now(), IST).strftime("%Y-%m-%d")
        if self.day.get("d") != d:
            self.day = {"d": d, "L": 0.0, "S": 0.0}

    def day_hit(self):
        return (self.day.get("L", 0.0) + self.day.get("S", 0.0)) <= -abs(self.settings["day_loss"])

    def need_total(self):
        return sum(ladder_cap(self.cf(s)) for s in ("L", "S") if self.cf(s)["on"])

    def real_row(self):
        """the real SOL row (price, funding, spread) from the paper engine's state file (shared feed) - for the record-only lines"""
        if not self.price_file:
            return None
        try:   # B677 hotfix: read (and parse) the shared file only when it changed - small memory and CPU while idle
            mt = os.stat(self.price_file).st_mtime
        except OSError:
            return None
        if getattr(self, "_row_mt", None) == mt:
            return self._row
        st = _read(self.price_file, {})
        row = next((r for r in (st or {}).get("coins") or [] if isinstance(r, dict) and r.get("coin") == COIN and r.get("px")), None)
        del st
        self._row_mt, self._row = mt, row
        return row

    def real_px(self):
        r = self.real_row()
        return float(r["px"]) if r else None

    # -- commands from the phone
    def take_cmd(self):
        p = os.path.join(self.dir, "cmd.json")
        cmd = _read(p)
        if not cmd:
            return
        try:
            os.remove(p)
        except OSError:
            pass
        act = str(cmd.get("action") or "")
        if act == "demo_on":
            if not self.started_at:
                self.started_at = int(self.now())
            self.demo_on = True
            self.note("Demo चालू (आपने दबाया)")
        elif act == "demo_off":
            self.demo_on = False
            self.note("Demo बंद: नया सौदा नहीं, खुले सौदों के स्टॉप/TP Delta पर लगे रहेंगे")
        elif act in ("close_L", "close_S"):
            self.close_side(act[-1], "manual")
        elif act == "close_all":
            self.demo_on = False
            for s in ("L", "S"):
                self.close_side(s, "manual")
            self.note("सब बंद: दोनों तरफ़ बंद, सारे ऑर्डर हटे, Demo बंद")
        elif act in ("mode_manual", "mode_auto"):
            self.close_mode = act[5:]
            self.note("काटने का तरीका: " + ("अपने-आप" if self.close_mode == "auto" else "हाथ से"))
        elif act in ("warn_ok_L", "warn_ok_S"):
            self.sides[act[-1]]["warn_ok"] = True

    # -- one side
    def close_side(self, s, why):
        c = self.clients.get(s)
        pid = (self.product or {}).get("id")
        if not c or not c.ok() or not pid:
            return
        try:
            c.cancel_all(pid)
            if not self.sides[s]["open"]:
                return
            pos = c.position(pid)
            if pos["size"]:
                c.place(pid, abs(pos["size"]), "sell" if pos["size"] > 0 else "buy", order_type="market_order", reduce_only=True, tag="bk-close")
            self.sides[s]["close_why"] = why
            self.note("%s बंद (%s)" % ("LONG" if s == "L" else "SHORT", "आपने" if why == "manual" else "चेतावनी पर अपने-आप"))
        except DeltaError as exc:
            self.err = "close %s: %s" % (s, exc)

    def warning(self, s, px):
        sd, cf = self.sides[s], self.cf(s)
        if not sd["open"] or not sd["first"] or not px:
            return None
        adverse = (1 - px / sd["first"]) * 100 if s == "L" else (px / sd["first"] - 1) * 100
        used = max(0.0, adverse / cf["range"] * 100)
        mv24 = None
        old = [p for t, p in self.hist if t <= self.now() - 86400 + 120]
        if old:
            mv24 = (px / old[-1] - 1) * 100 * (-1 if s == "L" else 1)   # + = against this side
        why = []
        if used >= WARN_USED:
            why.append("रेंज का %d%% इस्तेमाल" % used)
        if mv24 is not None and mv24 > cf["range"] / 2.0:
            why.append("24 घंटे में %.1f%% उल्टा" % mv24)
        return {"used": round(used, 1), "mv24": round(mv24, 2) if mv24 is not None else None, "why": why}

    def same_key(self):
        a, b = self.clients.get("L"), self.clients.get("S")
        ka, kb = getattr(a, "_key", None), getattr(b, "_key", None)
        return bool(a and b and a.ok() and b.ok() and ka and ka == kb)

    def manage(self, s):
        c, sd, cf = self.clients.get(s), self.sides[s], self.cf(s)
        pid, cv, tick = self.product["id"], float(self.product.get("contract_value") or 1), self.product.get("tick_size") or 0.001
        buy, sell = ("buy", "sell") if s == "L" else ("sell", "buy")
        pos, ords = c.position(pid), c.orders(pid)
        self.pos[s], self.ords[s] = pos, ords
        self.bal[s] = c.balance()
        size = abs(pos["size"])
        wrong_way = (pos["size"] < 0 and s == "L") or (pos["size"] > 0 and s == "S")
        if wrong_way:
            sd["mismatch"] = "उल्टी position मिली: नया सौदा बंद"
            return
        if not size and sd["open"] and not sd["last_size"]:
            if self.now() - sd["opened_at"] > 30:   # the opening order never filled
                c.cancel_all(pid)
                sd.update(open=False, closed_at=self.now())
                self.note("%s: खुलने का ऑर्डर नहीं भरा" % ("LONG" if s == "L" else "SHORT"))
            return
        if not size:
            if sd["open"]:   # the side just closed (TP, stop, or by hand): cancel every leftover order at once
                c.cancel_all(pid)
                bal = self.bal[s]["total"] if self.bal[s] else None
                pnl = round(bal - sd["bal_open"], 4) if bal is not None and sd["bal_open"] is not None else 0.0
                why = sd.pop("close_why", None) or ("tp" if pnl >= 0 else "stop")
                sd.update(open=False, first=None, n=0, closed_at=self.now(), last_size=0, warn_since=0, warn_ok=False, mismatch="")
                sd["pnl"] += pnl
                sd["cycles"] += 1
                sd["pause_until"] = self.now() + (STOP_PAUSE if why != "tp" else 0)   # after a stop or a cut, wait before opening that side again
                sd["tp" if why == "tp" else "stops" if why == "stop" else "manual"] += 1
                self.day_reset()
                self.day[s] = round(self.day.get(s, 0.0) + pnl, 4)
                self.trades.append({"t": int(self.now()), "side": s, "why": why, "pnl": pnl})
                _append(os.path.join(self.dir, "trades.jsonl"), dict(self.trades[-1], line="demo"))
                self.trades = self.trades[-200:]
                self.note("%s बंद: %s %+.2f$" % ("LONG" if s == "L" else "SHORT", {"tp": "TP", "stop": "स्टॉप", "manual": "हाथ से", "auto": "अपने-आप"}.get(why, why), pnl))
                return
            if ords:   # nothing open but orders rest: leftovers from a close or a restart - clear them before anything new
                c.cancel_all(pid)
                return
            if not self.may_open(s):
                return
            if self.now() - sd["closed_at"] < self.settings["cooldown"]:
                return
            px = self.px
            n0 = contracts(cf["base"], cf["lev"], px, cv)
            c.set_leverage(pid, cf["lev"])
            sd["bal_open"] = self.bal[s]["total"] if self.bal[s] else None
            c.place(pid, n0, buy, order_type="market_order", tag="bk-open")
            sd.update(open=True, first=None, n=0, n0=n0, opened_at=self.now(), last_size=0, mismatch="")
            self.note("%s खुला: %d contract, %dx, रेंज %d%%" % ("LONG" if s == "L" else "SHORT", n0, cf["lev"], cf["range"]))
            pos, ords = c.position(pid), c.orders(pid)   # put the stop on at once, in the same loop
            self.pos[s], self.ords[s] = pos, ords
            size = abs(pos["size"])
            if not size:
                return
        # a position is open
        if not sd["open"]:   # found without our record (restart, or a stray fill): look after it, but open nothing new until it is gone
            sd.update(open=True, first=pos["entry"], n=0, n0=size, opened_at=self.now(), mismatch="बिना रिकॉर्ड की position मिली: स्टॉप लगाया, नया सौदा बंद")
            sd["bal_open"] = sd["bal_open"] if sd["bal_open"] is not None else (self.bal[s]["total"] if self.bal[s] else None)
        if not sd["first"]:
            sd["first"] = pos["entry"]
        sd["n"] = self.avg_count(size, sd, cf, s, cv)
        sd["last_size"] = size
        avg = pos["entry"] or sd["first"]
        stops = [o for o in ords if o.get("stop_order_type") == "stop_loss_order"]
        tps = [o for o in ords if o.get("reduce_only") and o.get("order_type") == "limit_order" and not o.get("stop_order_type")]
        avgs = [o for o in ords if not o.get("reduce_only") and not o.get("stop_order_type")]
        # 1. the stop: always there, sized to the whole position, price fixed from the first entry
        sp = _round_tick(stop_price(sd["first"], cf, s), tick)
        good = [o for o in stops if int(float(o.get("size") or 0)) == size and abs(float(o.get("stop_price") or 0) - sp) <= float(tick)]
        if not good:
            c.place(pid, size, sell, order_type="market_order", stop_price=sp, stop_type="stop_loss_order", reduce_only=True, tag="bk-stop")
            for o in stops:
                c.cancel(pid, o["id"])
        # 2. the take-profit: limit at tp % from the average, whole position
        tpp = _round_tick(avg * (1 + cf["tp"] / 100.0) if s == "L" else avg * (1 - cf["tp"] / 100.0), tick)
        good = [o for o in tps if int(float(o.get("size") or 0)) == size and abs(float(o.get("limit_price") or 0) - tpp) <= float(tick)]
        if not good:
            c.place(pid, size, sell, limit_price=tpp, reduce_only=True, tag="bk-tp")
            for o in tps:
                c.cancel(pid, o["id"])
        # 3. the next averages: only the next `rest_avg` levels rest on Delta, and only those the money in the account covers
        want = []
        # B677: Delta's available balance already has the margin of the averages resting now taken out - add it back,
        # and count each average at its real contract size (whole contracts), so a resting order is never judged short by itself
        avail = (self.bal[s] or {}).get("avail") or 0.0
        avail += sum(float(o.get("size") or 0) * float(o.get("limit_price") or 0) * cv / float(cf["lev"]) for o in avgs)
        sd["unfunded"] = []
        for i in range(sd["n"] + 1, min(cf["max_avg"], sd["n"] + self.settings["rest_avg"]) + 1):
            m = cf["avg"] * cf["mult"] ** (i - 1)
            lp = _round_tick(level_price(sd["first"], cf, s, i), tick)
            q = contracts(m, cf["lev"], lp, cv)
            need = q * lp * cv / float(cf["lev"]) * (1 + FEE_TAKER)
            if need > avail:
                sd["unfunded"].append(i)
                continue
            avail -= need
            want.append((lp, q))
        have = {(round(float(o.get("limit_price") or 0), 6), int(float(o.get("size") or 0))): o for o in avgs}
        for lp, q in want:
            if (round(lp, 6), q) not in have:
                c.place(pid, q, buy, limit_price=lp, tag="bk-avg")
        keep = {(round(lp, 6), q) for lp, q in want}
        for k, o in have.items():
            if k not in keep:
                c.cancel(pid, o["id"])
        # 4. the warning on a one-way move (owner: tell me, I close; auto only if the owner switched it on)
        w = self.warning(s, self.px)
        sd["warn"] = w
        if w and w["why"] and not sd.get("warn_ok"):
            sd["warn_since"] = sd["warn_since"] or self.now()
            if self.close_mode == "auto" and self.now() - sd["warn_since"] >= WARN_HOLD:
                self.close_side(s, "auto")
        else:
            sd["warn_since"] = 0

    def avg_count(self, size, sd, cf, s, cv):
        """how many averages the position size holds: the first order's contracts + each level's contracts, in order"""
        tot, n = int(sd.get("n0") or size), 0
        for i in range(1, int(cf["max_avg"]) + 1):
            lp = level_price(sd["first"], cf, s, i)
            tot += contracts(cf["avg"] * cf["mult"] ** (i - 1), cf["lev"], lp, cv)
            if tot > size:
                break
            n = i
        return n

    def may_open(self, s):
        sd, cf = self.sides[s], self.cf(s)
        sd["block"] = ""
        if not self.demo_on:
            sd["block"] = "Demo बंद"
        elif not cf["on"]:
            sd["block"] = "यह तरफ़ बंद"
        elif sd.get("mismatch"):
            sd["block"] = sd["mismatch"]
        elif self.now() < sd.get("pause_until", 0):
            sd["block"] = "स्टॉप/काटने के बाद %d मिनट रुकेगा" % max(1, int((sd["pause_until"] - self.now()) / 60))
        elif not plan_check(cf)["safe"]:
            sd["block"] = "liq स्टॉप से पहले: यह जोड़ी नहीं चलेगी"
        elif self.need_total() > self.settings["ceiling"]:
            sd["block"] = "आपकी सीमा $%.0f से ज़्यादा चाहिए" % self.settings["ceiling"]
        elif self.day_hit():
            sd["block"] = "आज की घाटा सीमा पूरी"
        elif (self.bal[s] or {}).get("avail", 0) < ladder_cap(cf):
            sd["block"] = "खाते में पैसा कम: $%.0f चाहिए" % ladder_cap(cf)
        return not sd["block"]

    # -- the record-only paper line (same settings, real price, same start time)
    def paper_line(self, key, book, cfs, row, may_open):
        """advance one record-only paper line on the real price: fees, half the live spread, and 8-hourly funding all counted"""
        t, px = self.now(), float(row["px"])
        try:
            fr = float(row.get("fund")) if row.get("fund") is not None else None
        except (TypeError, ValueError):
            fr = None
        slot = int(t // 28800)
        pay_fund = fr is not None and self.fslot.get(key) not in (None, slot)
        if self.fslot.get(key) != slot:
            self.fslot[key] = slot
        try:
            slip = min(0.5, float(row.get("spread") or 0.0))
        except (TypeError, ValueError):
            slip = 0.0
        for s in ("L", "S"):
            cf = cfs[s]
            sd = book.setdefault(s, ce.new_side(s, 650.0))
            if pay_fund and sd.get("qty"):
                pay = sd["qty"] * px * fr / 100 * (1 if s == "L" else -1)
                sd["wallet"] -= pay
                sd["fund"] = sd.get("fund", 0.0) - pay
                sd["pnl"] -= pay
            cfg = {"lev": cf["lev"], "base": cf["base"], "avg": cf["avg"], "mult": cf["mult"], "max_avg": cf["max_avg"], "steps": [step_pct(cf)],
                   "tp_floor": cf["tp"], "tp_target": cf["tp"], "part_tp": 0.0, "cooldown": self.settings["cooldown"], "guard": False,
                   "stop_pct": cf["range"], "fee_pct": 0.059, "wallet_side": 650.0, "fixed_tp": True}
            out = []
            ce.step_side(sd, px, t, cfg, {"may_open": cf.get("on", True) and may_open, "slip": slip}, out, COIN, key)
            for ev in out:
                _append(os.path.join(self.dir, "trades.jsonl"), dict(ev, line=key, side=s))

    def cmp_step(self):
        row = self.real_row()
        if not row:
            return
        px = float(row["px"])
        if self.started_at:
            self.paper_line("demo_cmp", self.cmp, {s: self.cf(s) for s in ("L", "S")}, row, self.demo_on)
        if not self.p5_since:
            self.p5_since = int(self.now())
        self.paper_line("p5", self.p5, {"L": P5_CF, "S": P5_CF}, row, True)
        self.p5_worst = min(self.p5_worst, sum(ce.side_net(sd, px) for sd in self.p5.values()))
        self.cmp_px = px

    # -- one loop
    def tick(self):
        self.err = ""
        self.settings = clean_settings(_read(os.path.join(self.dir, "settings.json"), {}))
        self.take_cmd()
        self.day_reset()
        any_c = next((c for c in self.clients.values() if c and c.ok()), None)
        try:
            if any_c is None:
                self.err = "NO_KEY"
            else:
                if not self.product:
                    self.product = any_c.product()
                tk = any_c.ticker()
                self.px = float(tk.get("mark_price") or tk.get("close") or 0) or None
                self.ms = any_c.last_ms
                if self.px and (not self.hist or self.now() - self.hist[-1][0] >= 60):
                    self.hist.append((int(self.now()), self.px))
                    self.hist = self.hist[-1500:]
                same = self.same_key()
                for s in ("L", "S"):   # B677: read both accounts first, so two keys of one account are caught before any order
                    c = self.clients.get(s)
                    self.key_err[s] = None
                    if c and c.ok() and not same:
                        try:
                            self.bal[s] = c.balance()
                        except DeltaError as exc:
                            self.key_err[s] = key_problem(str(exc))
                            if not self.key_err[s]:
                                raise
                ul, us = (self.bal.get("L") or {}).get("uid"), (self.bal.get("S") or {}).get("uid")
                one = bool(ul and ul == us)
                for s in ("L", "S"):
                    c = self.clients.get(s)
                    if same:
                        self.key_err[s] = "LONG और SHORT में एक ही key: हर तरफ़ अलग सब-अकाउंट या अलग Demo खाता चाहिए"
                        continue
                    if one:
                        self.key_err[s] = "LONG और SHORT की key एक ही खाते (id %s) की हैं: key बनाते समय Account Name में अलग सब-अकाउंट चुनें" % ul
                        continue
                    if c and c.ok() and self.px and not self.key_err[s]:
                        try:   # one side's bad key never stops the other side
                            self.manage(s)
                        except DeltaError as exc:
                            self.key_err[s] = key_problem(str(exc))
                            if not self.key_err[s]:
                                raise
        except DeltaError as exc:
            self.err = str(exc)[:80]
        except Exception as exc:   # never die on one bad reply; the stop on Delta keeps guarding
            self.err = "%s %s" % (type(exc).__name__, str(exc)[:60])
        try:
            self.cmp_step()
        except Exception as exc:
            self.err = self.err or "cmp %s" % type(exc).__name__
        self.save()

    def state(self):
        rows = {}
        for s in ("L", "S"):
            sd, cf = self.sides[s], self.cf(s)
            pos, bal = self.pos[s] or {}, self.bal[s]
            need = ladder_cap(cf)
            cv = float((self.product or {}).get("contract_value") or 0)
            sz, ent = abs(pos.get("size") or 0), pos.get("entry")
            upnl = round((self.px - ent) * sz * cv * (1 if s == "L" else -1), 2) if sz and ent and self.px and cv else 0.0
            stp = stop_price(sd["first"], cf, s) if sd["first"] else None
            at_stop = round(-((ent - stp) * sz * cv * (1 if s == "L" else -1)) - stp * sz * cv * FEE_TAKER, 2) if sz and ent and stp and cv else None
            rows[s] = {"upnl": upnl, "at_stop": at_stop, "cv": cv,"cf": cf, "plan": plan_check(cf), "open": sd["open"], "first": sd["first"], "n": sd["n"], "max": cf["max_avg"],
                       "size": abs(pos.get("size") or 0), "avg": pos.get("entry"), "liq": pos.get("liq"),
                       "liq_pct": round(abs(pos["liq"] / self.px - 1) * 100, 1) if pos.get("liq") and self.px else None,
                       "stop": round(stop_price(sd["first"], cf, s), 4) if sd["first"] else None,
                       "tp": round((pos.get("entry") or 0) * (1 + cf["tp"] / 100.0 if s == "L" else 1 - cf["tp"] / 100.0), 4) if pos.get("entry") else None,
                       "orders": len(self.ords[s] or []), "bal": bal, "need": round(need, 2),
                       "spare": round((bal or {}).get("total", 0) - need, 2) if bal else None, "unfunded": sd.get("unfunded") or [],
                       "warn": sd.get("warn"), "warn_since": sd.get("warn_since") or 0, "block": sd.get("block", ""), "mismatch": sd.get("mismatch", ""),
                       "pnl": round(sd["pnl"], 2), "cycles": sd["cycles"], "tp_n": sd["tp"], "stops": sd["stops"], "manual": sd["manual"],
                       "key": bool(self.clients.get(s) and self.clients[s].ok()), "key_err": self.key_err.get(s), "uid": (bal or {}).get("uid")}
        cmp = {}
        cpx = getattr(self, "cmp_px", None)
        for s, sd in (self.cmp or {}).items():
            cmp[s] = {"net": round(ce.side_net(sd, cpx or 0), 2) if cpx else round(sd.get("wallet", 650) - sd.get("dep", 650), 2),
                      "tp": sd.get("tp", 0), "stops": sd.get("stops", 0), "open": bool(sd.get("qty")), "n": sd.get("n", 0)}
        return {"ver": 1, "demo_only": True, "net": "testnet", "at": int(self.now()), "demo_on": self.demo_on, "close_mode": self.close_mode,
                "px": self.px, "ms": self.ms, "err": self.err, "settings": self.settings, "sides": rows, "day": self.day,
                "day_hit": self.day_hit(), "need_total": round(self.need_total(), 2), "trades": self.trades[-20:], "events": self.events[-15:],
                "started_at": self.started_at, "cmp": cmp, "cmp_px": cpx, "p5": self.p5_state(cpx)}

    def p5_state(self, px):
        if not self.p5_since or not px:
            return {"since": self.p5_since}
        sides = {s: {"net": round(ce.side_net(sd, px), 2), "open": bool(sd.get("qty")), "n": sd.get("n", 0),
                     "margin": round(sd.get("margin", 0.0), 2) if sd.get("qty") else 0.0} for s, sd in self.p5.items()}
        vals = list(self.p5.values())
        return {"since": self.p5_since, "cf": P5_CF, "sides": sides, "net": round(sum(x["net"] for x in sides.values()), 2),
                "open_margin": round(sum(x["margin"] for x in sides.values()), 2), "worst": round(self.p5_worst, 2),
                "tp": sum(v.get("tp", 0) for v in vals), "stops": sum(v.get("stops", 0) for v in vals),
                "fees": round(sum(v.get("fees", 0) for v in vals), 2), "fund": round(sum(v.get("fund", 0) for v in vals), 2)}

    def save(self):
        _write(os.path.join(self.dir, "demo.json"), {"sides": self.sides, "trades": self.trades, "day": self.day, "events": self.events,
                                                    "started_at": self.started_at, "cmp": self.cmp, "demo_on": self.demo_on,
                                                    "p5": self.p5, "p5_since": self.p5_since, "p5_worst": self.p5_worst, "fslot": self.fslot,
                                                    "close_mode": self.close_mode, "hist": self.hist[-1500:]})
        _write(os.path.join(self.dir, "state.json"), self.state())


def clients_from_env(env=None):
    env = os.environ if env is None else env
    out = {}
    for s in ("L", "S"):
        k, sec = env.get("DELTA_DEMO_%s_KEY" % s, ""), env.get("DELTA_DEMO_%s_SECRET" % s, "")
        out[s] = Client(k, sec) if k and sec else None
    return out


def main():
    priv = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
    d = Demo(os.path.join(priv, "delta-demo"), clients_from_env(), price_file=os.path.join(priv, "crypto", "state.json"))
    d.note("सेवा शुरू (Demo, testnet)")
    while True:
        d.tick()
        busy = d.demo_on or any(x["open"] for x in d.sides.values())
        keyed = any(c and c.ok() for c in d.clients.values())
        time.sleep(3 if busy else (10 if keyed else 30))   # B677 hotfix: with no key and nothing open, look every 30 s (the paper 5x/30% line steps each minute)


if __name__ == "__main__":
    sys.exit(main())

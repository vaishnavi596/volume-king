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
import re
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
            "trade_loss_cap": 150.0, "total_loss": 200.0, "cap_ok": False,   # B681 safety limits (owner can change on the page)
            "sides": {"L": dict(SIDE_DEFAULT), "S": dict(SIDE_DEFAULT)}}
CMDS = ("demo_on", "demo_off", "close_L", "close_S", "close_all", "mode_manual", "mode_auto", "warn_ok_L", "warn_ok_S")
# B704: the one hedge policy on the Demo - each side's own switch (OFF until the owner presses it), Hold / end Hold / averages again
POL_CMDS = tuple("pol_%s_%s" % (w, x) for w in ("on", "off", "hold", "end", "resume") for x in ("L", "S"))
CMDS = CMDS + POL_CMDS
WARN_USED = 60.0   # % of the range used
STOP_PAUSE = 1800  # B660-like: 30 min pause on a side after a stop or a cut
WARN_HOLD = 60     # seconds a warning must hold before auto mode closes the side


def key_problem(msg):
    """B677: a Delta error about the key put in plain Hindi for the page; None when it is not about the key"""
    m = str(msg or "").lower()
    if "ip" in m.split("_") or "ip_" in m or "whitelist" in m:
        return "IP मना: key में सर्वर IP 130.210.80.24 डालें"
    if "expired" in m and "signature" in m:   # B681: Delta's own code first - a 401 alone does not say which part is wrong
        return "समय का मेल नहीं (signature पुराना): सर्वर की घड़ी देखनी होगी, key ठीक हो सकती है"
    if "signature" in m:
        return "secret ग़लत लगता है: key और secret फिर से डालें"
    if "invalid_api_key" in m or "api_key" in m:
        return "Delta इस key को नहीं पहचानता: key Demo (testnet) की नहीं या ग़लत कॉपी हुई (असली खाते की key यहाँ नहीं चलती)"
    if "unauthorized" in m or "permission" in m or m.startswith("http_403"):
        return "key में Trading की अनुमति नहीं: नई key बनाते समय Trading चुनें"
    if m.startswith("http_401"):
        return "key ग़लत या Demo की नहीं (असली खाते की key यहाँ नहीं चलती)"
    return None


FIX_FROM = 1798197000   # B697: 25 Dec 2026 16:40 IST - Demo money was moved into accounts with open trades after this; trades booked from the
                        # wallet after it get a correction record beside them (the wrong record stays as it is)


def _fill_time(f):
    """B697: a fill's time in seconds from Delta's created_at (ISO text or microseconds); None when it cannot be read"""
    v = f.get("created_at")
    try:
        if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
            v = float(v)
            return v / 1e6 if v > 1e12 else v
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def trade_net(fills, cv):
    """B697: profit of one finished trade from that coin's own fills: sells - buys - commission (funding is not in fills and is left
    out). None when the fills cannot be read or do not add up to a flat trade (bought and sold contracts differ)."""
    out, buy, sell, ok = 0.0, 0, 0, False
    for f in fills or []:
        try:
            n, px = abs(int(float(f.get("size") or 0))), float(f.get("price") or 0)
            if not n or px <= 0 or f.get("side") not in ("buy", "sell"):
                continue
            out += n * cv * px * (1 if f["side"] == "sell" else -1) - float(f.get("commission") or 0)
            buy, sell = buy + (n if f["side"] == "buy" else 0), sell + (n if f["side"] == "sell" else 0)
            ok = True
        except (TypeError, ValueError):
            continue
    return round(out, 4) if ok and buy == sell else None


def fills_fees(fills):
    """B697: commission paid on the fills so far"""
    out = 0.0
    for f in fills or []:
        try:
            out += float(f.get("commission") or 0)
        except (TypeError, ValueError):
            continue
    return round(out, 4)


MODE_WORDS = ("portfolio", "cross", "margin_mode", "isolated")


def mode_refusal(msg):
    """B696: a refusal whose own words are about the margin mode (only such a refusal of the leverage call may be passed over)"""
    m = str(msg or "").lower()
    return any(w in m for w in MODE_WORDS)


def lev_unsupported(msg):
    """B698: Delta's bare code "unsupported" (seen on the leverage call in a portfolio account, 25 Dec); used only for that call"""
    return str(msg or "").strip().lower().split()[-1:] == ["unsupported"]


STEP_WORD = {"leverage": "leverage बदलना", "open": "खुलने का ऑर्डर", "stop": "स्टॉप", "tp": "TP", "avg": "औसत", "read": "Delta से पढ़ना"}


def close_reason(prev_ords, ords, fills, px, guard=None):
    """B697: why a trade closed, from which order did it - never from the sign of the profit. A fill that names our stop or TP order
    decides; else the one of the two that is gone while the other still stands; else the one nearer to the last price."""
    stop = [o for o in prev_ords if o.get("stop_order_type") == "stop_loss_order"]
    tp = [o for o in prev_ords if o.get("reduce_only") and o.get("order_type") == "limit_order" and not o.get("stop_order_type")]
    sid, tid = {str(o.get("id")) for o in stop}, {str(o.get("id")) for o in tp}
    for f in reversed(fills or []):
        oid = str(f.get("order_id") or "")
        if oid and oid in sid:
            return "stop"
        if oid and oid in tid:
            return "tp"
    now_ids = {str(o.get("id")) for o in ords or []}
    if sid and tid:
        if sid & now_ids and not tid & now_ids:
            return "tp"
        if tid & now_ids and not sid & now_ids:
            return "stop"
    guard = guard or {}
    sp = float(stop[0].get("stop_price") or 0) if stop else float(guard.get("sp") or 0)
    tpp = float(tp[0].get("limit_price") or 0) if tp else float(guard.get("tpp") or 0)
    if px and sp and tpp:
        return "stop" if abs(px - sp) < abs(px - tpp) else "tp"
    return "tp" if tpp and not sp else "stop"


def est_net(prev_pos, prev_ords, why, px, cv, s, guard=None):
    """B697: a closed trade's profit when its fills cannot be read: from the last position and the price of the order that closed it,
    fees at the taker rate; the wallet (which money moved in or out changes) is never used"""
    size, ent = abs(int(prev_pos.get("size") or 0)), prev_pos.get("entry")
    if not size or not ent:
        return 0.0
    guard = guard or {}
    exit_px = guard.get("sp") if why == "stop" and guard.get("sp") else guard.get("tpp") if why == "tp" and guard.get("tpp") else px
    for o in prev_ords or []:
        if why == "stop" and o.get("stop_order_type") == "stop_loss_order":
            exit_px = float(o.get("stop_price") or px or ent)
        if why == "tp" and o.get("reduce_only") and o.get("order_type") == "limit_order" and not o.get("stop_order_type"):
            exit_px = float(o.get("limit_price") or px or ent)
    exit_px = float(exit_px or ent)
    d = 1 if s == "L" else -1
    return round((exit_px - float(ent)) * size * cv * d - (float(ent) + exit_px) * size * cv * FEE_TAKER, 4)


def _b36(n):
    n, out = int(abs(n)), ""
    while True:
        n, r = divmod(n, 36)
        out = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + out
        if not n:
            return out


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
            "trade_loss_cap": _num(s.get("trade_loss_cap"), 10, 5000, DEFAULTS["trade_loss_cap"]),
            "total_loss": _num(s.get("total_loss"), 10, 20000, DEFAULTS["total_loss"]),
            "cap_ok": bool(s.get("cap_ok")),   # the owner's second yes: a running trade may widen past the loss cap
            "sides": {k: clean_side(sides.get(k)) for k in ("L", "S")}}


PLAN_RE = re.compile(r"^plan_([LS])_(5|10|15|20|25|30|35)_([ABCD])(?:_(\d{1,2}))?(_cap)?$")


def clean_cmd(c):
    act = str((c or {}).get("action") or "")
    if act not in CMDS and not PLAN_RE.match(act):   # B682: plan_<side>_<range>_<choice>[_<part %>][_cap]
        raise ValueError("unknown demo command")
    return {"action": act, "at": int(time.time())}


def range_choices(pos, cf, px, money, rng, cap=None):
    """B682 (owner 24 Dec 15:09-15:10): a wider range on a running side, four ways, each with the money it needs.
    pos = {side, contracts, cv, avg, first, n, lev, placed_margin}; cf = the side's settings; money = what the side's account holds.
    A = keep the remaining averages, spread to the new range; B = the smallest change that fits the money (fewer, then smaller
    averages); C = up to 5 more averages, only when all are filled; D = close the smallest part so the rest reaches the new stop.
    Each: need, money, short, loss at the stop, new average, break-even distance, fits, plus what it changes. Pure."""
    s, cv, lev = pos["side"], float(pos.get("cv") or 1), float(pos["lev"])
    sg = 1 if s == "L" else -1
    q0, avg0, first, n = float(pos["contracts"]), float(pos["avg"]), float(pos["first"]), int(pos["n"])
    stop = first * (1 - sg * rng / 100.0)
    mg0 = float(pos.get("placed_margin") or (q0 * cv * avg0 / lev))

    def finish(q, cost, mg, extra):
        avg = cost / q if q else avg0
        loss = abs(avg - stop) * q * cv + (cost + q * stop) * cv * FEE_TAKER
        hold = loss + MAINT * q * cv * stop
        need = max(mg, hold)
        be = (avg / px - 1) * 100 * sg if px else None
        d = {"need": round(need, 2), "money": round(money, 2), "short": round(max(0.0, need - money), 2), "loss": round(loss, 2),
             "avg": round(avg, 4), "be_pct": round(be, 2) if be is not None else None, "fits": need <= money}
        if cap is not None:
            d["over_cap"] = loss > cap
        d.update(extra)
        return d

    def ladder(total_avgs, scale, count):
        """the remaining averages n+1..n+count, spread evenly from the last level to the new stop (never past the price)"""
        q, cost, mg = q0, q0 * avg0, mg0
        step = rng / (total_avgs + 0.5)
        for i in range(n + 1, n + count + 1):
            lp = first * (1 - step / 100.0) ** i if s == "L" else first * (1 + step / 100.0) ** i   # as level_price
            lp = min(lp, px) if s == "L" else max(lp, px)
            if (s == "L" and lp <= stop) or (s == "S" and lp >= stop):
                break
            m = float(cf["avg"]) * float(cf["mult"]) ** (i - 1) * scale
            k = max(1, int(round(m * lev / (lp * cv))))
            q, cost, mg = q + k, cost + k * lp, mg + k * lp * cv / lev
        return q, cost, mg

    M = int(cf["max_avg"])
    left = max(0, M - n)
    out = {}
    q, cost, mg = ladder(M, 1.0, left)
    out["A"] = finish(q, cost, mg, {"avgs": M, "scale": 1.0, "text": "सारे बचे %d औसत नए दायरे में" % left})
    if left:
        best = None
        for scale in (1.0, 0.75, 0.5):
            for k in range(left, -1, -1):
                q, cost, mg = ladder(n + k, scale, k)
                d = finish(q, cost, mg, {"avgs": n + k, "scale": scale,
                                         "text": "%d औसत%s" % (k, "" if scale == 1.0 else ", आकार %d%%" % round(scale * 100))})
                if d["fits"]:
                    best = d
                    break
            if best:
                break
        out["B"] = best or dict(finish(q0, q0 * avg0, mg0, {"avgs": n, "scale": 1.0, "text": "बचे औसत हटाकर भी"}), fits=False)
    else:
        out["B"] = {"na": "सारे औसत भर चुके: बदलाव से पैसा नहीं घटता, D देखें"}
    if not left:
        q, cost, mg = ladder(M + 5, 1.0, 5)
        out["C"] = finish(q, cost, mg, {"avgs": M + 5, "scale": 1.0, "text": "5 और औसत नए दायरे में"})
    else:
        out["C"] = {"na": "सारे औसत भरने के बाद ही"}
    upnl = (px - avg0) * q0 * cv * sg
    best = None
    for pct in range(5, 95, 5):
        keep = int(q0 * (100 - pct) / 100.0)
        if keep < 1:
            break
        booked = upnl * (q0 - keep) / q0 - (q0 - keep) * cv * px * FEE_TAKER
        real = round((q0 - keep) / q0 * 100)   # whole contracts: the real share closed can be more than the step
        d = finish(float(keep), keep * avg0, mg0 * keep / q0, {"part": pct, "keep": int(keep), "booked": round(booked, 2), "real_part": real,
                                                               "text": "%d%% काटें (%d contract), %d रखें" % (real, int(q0) - keep, keep)})
        d["money"] = round(money + min(0.0, booked), 2)
        d["fits"] = d["need"] <= d["money"]
        d["short"] = round(max(0.0, d["need"] - d["money"]), 2)
        if d["fits"]:
            best = d
            break
    out["D"] = best or {"na": "हिस्सा काटकर भी पैसा पूरा नहीं"}
    return out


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


def ladder_loss(cf, n=None):
    """B681: loss at the stop with the first entry and n averages filled (all when n is None), fees in - liquidation ignored,
    because spare money is added to the position as margin (isolated) so the stop comes first. Also the margin the position must
    hold at the stop so it is not liquidated there, and how much has to be added on top of the order margins. Price 100."""
    lev, n = float(cf["lev"]), int(cf["max_avg"] if n is None else n)
    q, cost, mg, last = cf["base"] * lev / 100.0, cf["base"] * lev, cf["base"], 100.0
    st = step_pct(cf)
    for i in range(n):
        p = last * (1 - st / 100)
        m = cf["avg"] * cf["mult"] ** i
        q, cost, mg, last = q + m * lev / p, cost + m * lev, mg + m, p
    stop = 100 - cf["range"]
    loss = cost - q * stop + cost * FEE_TAKER + q * stop * FEE_TAKER
    hold = loss + MAINT * q * stop
    return {"loss": round(loss, 2), "hold": round(hold, 2), "order_margin": round(mg, 2), "extra": round(max(0.0, hold - mg), 2),
            "need": round(max(mg, hold), 2)}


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
    def __init__(self, key, secret, base=TESTNET, opener=None, sym=SYMBOL):
        if base != TESTNET:
            raise DeltaError("DEMO_ONLY: only the Delta testnet address is allowed")
        self.base, self._key, self._secret = base, str(key or ""), str(secret or "")
        self.sym = str(sym or SYMBOL)   # B693: the coin this client trades (SOL unless the rules service gives another)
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
        return self.request("GET", "/v2/products/%s" % self.sym, auth=False)

    def ticker(self):
        return self.request("GET", "/v2/tickers/%s" % self.sym, auth=False)

    def change_margin(self, pid, delta):
        """B681: add (or remove, negative) margin on the open isolated position - moves its liquidation price away.
        Delta's 'Add/Remove position margin'; testnet only like every other call."""
        return self.request("POST", "/v2/positions/change_margin", body={"product_id": pid, "delta_margin": "%.4f" % float(delta)})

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

    def fills(self, pid, since):
        """B697: this coin's own fills since a time (seconds) - a trade's profit from them never moves when money is put in or taken out"""
        r = self.request("GET", "/v2/fills", {"product_ids": pid, "start_time": int(float(since) * 1e6), "page_size": 100})
        return [x for x in (r or []) if isinstance(x, dict)] if isinstance(r, list) else []

    def margin_mode(self):
        """B696: the account's margin mode (isolated / cross / portfolio) if Delta's trading preferences tell it; None when they don't"""
        r = self.request("GET", "/v2/users/trading_preferences")
        r = r if isinstance(r, dict) else {}
        for k in ("margin_mode", "default_margin_mode"):
            v = str(r.get(k) or "").strip().lower()
            if v:
                return "portfolio" if "portfolio" in v else "cross" if "cross" in v else "isolated" if "isolated" in v else v[:20]
        return None

    # -- writes (testnet only)
    def set_margin_mode(self, uid, mode="isolated"):
        """B705: change this Demo account's margin mode (Delta: PUT /v2/users/margin_mode)"""
        return self.request("PUT", "/v2/users/margin_mode", body={"margin_mode": mode, "subaccount_user_id": str(uid)})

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
    def __init__(self, base_dir, clients=None, now=time.time, price_file=None, coin=COIN, staged=None, records=True, budget=None):
        """B693: coin / staged / records let the rules service run its own ETH hedge with this same, tested order code; the SOL service
        calls it with none of them, so SOL works exactly as before. staged = {"max": 9}: start with the settings' averages (3) and,
        each time the last one has filled, add 2 more one step further on and move the stop out by the same 2 steps."""
        self.coin, self.staged, self.records = coin, staged, records
        self.budget = float(budget) if budget else None   # B696: most money this coin may use in its account (None = the whole account, as SOL)
        self.mode = {"L": None, "S": None}   # B696: each account's margin mode, when Delta tells it
        self.mode_at = {"L": 0, "S": 0}
        self.lev_note = {"L": "", "S": ""}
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
        self.pressed = []   # B700: what became of the last presses
        self.started_at = st.get("started_at") or 0
        self.cmp = st.get("cmp") or {}
        # B677: second record-only paper line, fixed 5x / 30 % / 10 averages (user's yes 24 Dec 12:07), runs from its own start
        self.p5 = st.get("p5") or {}
        self.p5_since = st.get("p5_since") or 0
        self.p5_worst = float(st.get("p5_worst") or 0.0)
        self.fslot = st.get("fslot") or {}
        self.key_err = {"L": None, "S": None}
        self.fees_now = {"L": None, "S": None}   # B697: (time read, commission so far) of the open trade, from its fills
        self.fixed = st.get("fixed_b697") or {}   # B697: sides whose old wallet-booked trades were checked once
        self.key_ok_at = {"L": 0, "S": 0}   # B685: when Delta last answered this side's key (its wallet read worked)
        self.synced = {"L": False, "S": False}   # B681: after a (re)start no new entry until that side was read and matched once
        self.px_age, self.spread = None, None
        self.demo_on = bool(st.get("demo_on", False))
        self.pol_on = {k: bool((st.get("pol_on") or {}).get(k, False)) for k in ("L", "S")}   # B704: only the owner's press changes it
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

    def pol(self, s):
        """B704: the one hedge policy's numbers for this coin and side - the same ones the paper hedge page edits (one place to change
        them); the Demo's own switch is separate and only the owner's press turns it on"""
        self.real_row()
        p = ce.pol_clean_side((getattr(self, "_pol", None) or {}).get(s), self.coin)
        p["on"] = bool(self.pol_on.get(s))
        return p

    def pol_plan(self, pol, s, first=None):
        """money for the whole band and the loss at the stop, from a first entry, in Delta's whole contracts (B704: SOL's contract is one
        coin, so a $59 or $60 order is the same one contract; the loss follows the price): every average filled, fees in. need = the
        larger of the orders' margin and (loss at the stop + maintenance), as the old ladder's money check (B699)."""
        first = first or self.px
        if not first:
            return 0.0, 0.0
        cv = float((self.product or {}).get("contract_value") or 0)
        lev = float(pol["lev"])
        sp = ce.pol_at(first, s, pol["stop"])
        qty = cost = fee = 0.0
        for i, x in enumerate([0.0] + ce.pol_levels(pol)):
            lp = ce.pol_at(first, s, x)
            q = contracts(pol["size"] / lev, lev, lp, cv) * cv if cv else pol["size"] / lp   # no product read yet: the exact size
            qty, cost, fee = qty + q, cost + q * lp, fee + q * lp * (FEE_TAKER if i == 0 else FEE_MAKER)
        loss = (cost - qty * sp if s == "L" else qty * sp - cost) + qty * sp * FEE_TAKER + fee
        need = max(cost / lev, loss + MAINT * qty * sp)
        return need, max(0.0, loss)

    # -- B732 (owner 31 Dec 12:35 "नियम के साथ बनाइए"): the money of a side against liquidation
    def side_money(self, s):
        """what this side may lose before Delta liquidates it: the whole account behind it (its own sub-account; a coin's share of a shared one). When margin could
        not be added to an isolated position, only what is already in it. None = not known, and then no stop is moved."""
        b, sd = self.bal[s] or {}, self.sides[s]
        tot = float(b.get("total") or 0)
        if tot <= 0:
            return None
        if self.budget:
            tot = min(tot, self.budget)
        pos = self.pos[s] or {}
        mg = float(pos.get("margin") or 0)
        if mg and pos.get("liq") and self.now() - float(sd.get("mg_no") or 0) < 3600 and self.mode.get(s) not in ("cross", "portfolio") and not sd.get("shared"):
            return mg   # only where Delta itself names a liquidation price for the position; tried again after an hour
        return max(tot, mg)   # a balance smaller than the margin already in the position is a half-read answer, never a reason to cut

    def liq_guard(self, s, pos, size, cv, sp, tick):
        """The stop to stand on Delta: the rule's own while the money reaches it, else a nearer one a little before liquidation. It moves only when two reads in a
        row say so, stays put for small changes, and goes back by itself when the owner has added the money."""
        sd, name = self.sides[s], "LONG" if s == "L" else "SHORT"
        money, ent, old = self.side_money(s), float(pos.get("entry") or 0), sd.get("liq_sp")
        if money is None or not ent or not size:
            return float(old) if old else sp
        q = size * cv
        want = ce.liq_stop(q, ent * q, s, float(sp), money)
        if want is None:
            if old and ce.liq_stop(q, ent * q, s, float(sp), money - 1.0) is not None:
                return float(old)   # within a dollar of the line: no going back and forth
            if old:
                self.note("%s पैसा पूरा: स्टॉप वापस %s पर" % (name, sp))
            sd.update(liq_sp=None, liq_n=0)
            return sp
        sd["liq_n"] = int(sd.get("liq_n") or 0) + 1
        if not old and sd["liq_n"] < 2:
            return sp
        want = _round_tick(want, tick)
        if old and abs(want / float(old) - 1) < 0.0025:
            return float(old)
        sd["liq_sp"] = want
        self.note("⚠ %s पैसा कम: स्टॉप liq से पहले %s पर (अपना स्टॉप %s) • नए औसत रुके" % (name, want, sp))
        return want

    def fund(self, s):
        """this side's row for the warning on Home (crypto_engine.fund_row)"""
        sd, cv = self.sides[s], float((self.product or {}).get("contract_value") or 0)
        have = self.side_money(s)
        if have is None or not self.px or not cv or not self.demo_on:
            return None
        newr = bool(sd["open"] and sd.get("rule") == "new" and sd["first"])
        pol = self.pol(s) if newr or (self.pol_on.get(s) and not sd["open"]) else None
        cf = self.cf(s)
        if not sd["open"] and not cf["on"]:
            return None
        lev = float(sd.get("lev") or cf["lev"]) if sd["open"] else float((pol or cf)["lev"])
        if pol:
            stop = ce.POL_HOLD_STOP if newr and sd.get("hold") else pol["stop"]
            need = self.pol_plan(pol, s, sd["first"] if newr else None)[0]
            lv = [(x, contracts(pol["size"] / pol["lev"], lev, ce.pol_at(sd["first"] or self.px, s, x), cv) * cv) for x in ce.pol_levels(pol)]
        else:
            rcf = self.stage_cf(sd, dict(cf, lev=lev, range=sd.get("range_now") or cf["range"], max_avg=sd.get("plan_max") or cf["max_avg"])) if sd["open"] else cf
            stop, need, f0 = float(rcf["range"]), ladder_loss(rcf)["need"], sd["first"] or self.px
            lv = [(ce.pol_against(f0, s, level_price(f0, rcf, s, i)), contracts(rcf["avg"] * rcf["mult"] ** (i - 1), lev, level_price(f0, rcf, s, i), cv) * cv) for i in range(1, int(rcf["max_avg"]) + 1)]
        pos = self.pos[s] or {}
        size, ent = abs(pos.get("size") or 0), pos.get("entry")
        if not (sd["open"] and size and ent and sd["first"]):
            return ce.fund_row("demo", self.coin, s, have, need, stop, px=self.px)
        q, more = size * cv, [] if newr and (sd.get("hold") or sd.get("frozen")) else [x for x in lv[int(sd["n"] or 0):] if x[0] < stop]
        if not more:
            need = max(0.0, ce.money_at(q, ent * q, s, ce.pol_at(sd["first"], s, stop)))
        return ce.fund_row("demo", self.coin, s, have, need, stop, ce.fund_cover(q, ent * q, s, sd["first"], stop, lev, have, more), ce.pol_against(sd["first"], s, self.px),
                           ce.money_ends(q, ent * q, s, have), sd.get("liq_sp"), self.px)

    def pol_count(self, size, sd, pol, s, cv):
        """how many averages the position holds under the new rule (first order + each level's placed contracts, in order)"""
        tot, n = int(sd.get("n0") or size), 0
        placed = sd.get("placed") or {}
        lv = ce.pol_levels(pol)
        for i in range(1, len(lv) + 1):
            if str(i) in placed:
                tot += int(placed[str(i)])
            else:
                tot += contracts(pol["size"] / pol["lev"], sd.get("lev") or pol["lev"], ce.pol_at(sd["first"], s, lv[i - 1]), cv)
            if tot > size:
                break
            n = i
        return n

    def day_reset(self):
        d = datetime.fromtimestamp(self.now(), IST).strftime("%Y-%m-%d")
        if self.day.get("d") != d:
            self.day = {"d": d, "L": 0.0, "S": 0.0}

    def day_hit(self):
        return (self.day.get("L", 0.0) + self.day.get("S", 0.0)) <= -abs(self.settings["day_loss"])

    def total_hit(self):
        return sum(self.sides[k]["pnl"] for k in ("L", "S")) <= -abs(self.settings["total_loss"])

    def need_total(self):
        return sum((self.pol_plan(self.pol(s), s)[0] if self.pol_on.get(s) else ladder_loss(self.cf(s))["need"]) for s in ("L", "S") if self.cf(s)["on"])

    def real_row(self):
        """the real SOL row (price, funding, spread) from the paper engine's state file (shared feed) - for the record-only lines"""
        if not self.price_file:
            return None
        try:   # B677 hotfix: read (and parse) the shared file only when it changed - small memory and CPU while idle
            stt = os.stat(self.price_file)
            mt = (stt.st_ino, stt.st_mtime_ns, stt.st_size)   # B685: a file rewritten within the same clock tick still counts as changed
        except OSError:
            return None
        if getattr(self, "_row_mt", None) == mt:
            return self._row
        st = _read(self.price_file, {})
        row = next((r for r in (st or {}).get("coins") or [] if isinstance(r, dict) and r.get("coin") == self.coin and r.get("px")), None)
        self._pol = (((st or {}).get("settings") or {}).get("policy") or {}).get(self.coin)   # B704: the one policy's numbers for this coin
        del st
        self._row_mt, self._row = mt, row
        return row

    def real_px(self):
        r = self.real_row()
        return float(r["px"]) if r else None

    # -- commands from the phone
    def take_cmd(self):
        for cmd in ce.pop_cmds(self.dir):   # B700: every waiting press, in the order it was pressed
            why = ""
            try:
                why = self.do_cmd(cmd) or ""
            except Exception as exc:
                why = "%s %s" % (type(exc).__name__, str(exc)[:40])
                self.note("⚠ बटन %s नहीं चला (%s)" % (str(cmd.get("action"))[:20], why))
            self.pressed = ce.answer(self.pressed, cmd, self.now(), why)

    def do_cmd(self, cmd):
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
            return self.close_side(act[-1], "manual")
        elif act == "close_all":
            self.demo_on = False
            why = [x for x in (self.close_side(s, "manual") for s in ("L", "S")) if x]
            if why:
                return why[0]
            self.note("सब बंद: दोनों तरफ़ बंद, सारे ऑर्डर हटे, Demo बंद")
        elif act in ("mode_manual", "mode_auto"):
            self.close_mode = act[5:]
            self.note("काटने का तरीका: " + ("अपने-आप" if self.close_mode == "auto" else "हाथ से"))
        elif act in ("warn_ok_L", "warn_ok_S"):
            self.sides[act[-1]]["warn_ok"] = True
        elif act in POL_CMDS:
            return self.pol_cmd(act)
        elif PLAN_RE.match(act):
            self.take_plan(PLAN_RE.match(act))

    def pol_cmd(self, act):
        """B704: the owner's press on the new rule. "" = done, else why not (the page shows it)."""
        _p, w, s = act.split("_")
        sd, name = self.sides[s], "LONG" if s == "L" else "SHORT"
        if w in ("on", "off"):
            self.pol_on[s] = w == "on"
            self.note("%s %s: नया नियम %s (आपने) • चलता सौदा अपने नियम पर पूरा होगा" % (self.coin, name, "चालू" if w == "on" else "बंद"))
            return ""
        if not sd.get("open") or sd.get("rule") != "new":
            return "नए नियम का खुला सौदा नहीं"
        if w == "hold":
            if sd.get("hold"):
                return "पहले से होल्ड में"
            pos, cv = self.pos.get(s) or {}, float((self.product or {}).get("contract_value") or 0)
            size, ent = abs(float(pos.get("size") or 0)), float(pos.get("entry") or 0)
            if not size or not ent or not cv:
                return "Delta से position नहीं पढ़ी, थोड़ी देर बाद"
            need = ce.pol_hold_need(size * cv, ent * size * cv, sd["first"], s)
            have = float((self.bal.get(s) or {}).get("total") or 0)
            if self.budget:
                have = min(have, self.budget)
            if have + 1e-9 < need:
                return "पैसा कम: चाहिए $%.0f, है $%.0f, कमी $%.0f" % (need, have, need - have)
            sd.update(hold=True, hold_at=int(self.now()), frozen=True)
            self.note("%s %s होल्ड (आपने): औसत रुके, स्टॉप 65%% पर जाएगा (चाहिए $%.0f, है $%.0f)" % (self.coin, name, need, have))
            return ""
        if w == "end":
            if not sd.get("hold"):
                return "होल्ड में नहीं"
            sd.update(hold=False, hold_at=0)
            self.note("%s %s होल्ड हटा (आपने): स्टॉप वापस नियम पर" % (self.coin, name))
            return ""
        if sd.get("hold"):
            return "पहले होल्ड हटाएँ"
        sd.update(frozen=False, warn_at=0, warn_off=True)
        self.note("%s %s: औसत फिर चालू (आपने), इस सौदे में चेतावनी फिर नहीं रोकेगी" % (self.coin, name))
        return ""

    def take_plan(self, m):
        """B682: the owner picked one way to widen a running side. D reduces FIRST (if that fails nothing else changes, the old stop
        stays); then the side's range is saved, and the next loop places the new stop for the new size before the old one is removed,
        then moves the averages."""
        s, rng, ch, part, cap = m.group(1), int(m.group(2)), m.group(3), int(m.group(4) or 0), bool(m.group(5))
        sd, name = self.sides[s], "LONG" if s == "L" else "SHORT"
        if not sd.get("open"):
            self.note("%s: खुला सौदा नहीं, दायरा-योजना नहीं लगी" % name)
            return
        ch_info = ((self.choices_for(s) or {}).get(rng) or {}).get(ch) or {}
        if ch_info.get("na") or not ch_info:
            self.note("%s: योजना %s अभी नहीं चलेगी" % (name, ch))
            return
        if ch == "D":
            c, pid = self.clients.get(s), (self.product or {}).get("id")
            pos = self.pos.get(s) or {}
            size = abs(int(pos.get("size") or 0))
            keep = int(size * (100 - part) / 100.0)
            cut = size - keep
            if not c or not pid or cut < 1 or keep < 1:
                self.note("%s: हिस्सा नहीं कटा (आकार)" % name)
                return
            try:
                self.send(s, "part", pid, cut, "sell" if s == "L" else "buy", order_type="market_order", reduce_only=True, price_key=int(self.now()))
            except DeltaError as exc:
                self.note("⚠ %s: हिस्सा नहीं कटा (%s) • पुराना स्टॉप लगा है, कुछ नहीं बदला" % (name, str(exc)[:40]))
                return
            sd["n_lock"] = sd["plan_max"] = int(sd.get("n", 0))   # the filled levels stay counted; no new averages on the smaller part
            self.note("%s: %d%% काटा (%d contract), %d बचे" % (name, part, cut, keep))
        elif ch == "B":
            sd["plan_max"], sd["plan_scale"] = int(ch_info["avgs"]), float(ch_info["scale"])
        elif ch == "C":
            sd["plan_max"] = int(ch_info["avgs"])
        else:
            sd["plan_max"], sd["plan_scale"] = None, 1.0
        st = dict(self.settings)
        st["sides"] = json.loads(json.dumps(self.settings["sides"]))
        old = st["sides"][s].get("range")
        st["sides"][s]["range"] = rng
        if cap:
            st["cap_ok"] = True
        _write(os.path.join(self.dir, "settings.json"), st)
        self.settings = clean_settings(st)
        _append(os.path.join(self.dir, "settings-log.jsonl"), {"t": int(self.now()), "who": "phone: दायरा-योजना %s" % ch,
                                                                 "changed": {"sides.%s.range" % s: [old, rng]}, "plan": ch, "part": part or None})
        self.note("%s: दायरा %s%% → %d%% (योजना %s)" % (name, old, rng, ch))

    def choices_for(self, s):
        """B682: for an open side, every wider range with its four ways and their money (shown on the page)"""
        sd, pos, cf = self.sides[s], self.pos.get(s) or {}, self.cf(s)
        size, ent = abs(int(pos.get("size") or 0)), pos.get("entry")
        if not sd.get("open") or not size or not ent or not self.px or not sd.get("first"):
            return {}
        cv = float((self.product or {}).get("contract_value") or 1)
        money = float((self.bal.get(s) or {}).get("total") or 0)
        p = {"side": s, "contracts": size, "cv": cv, "avg": ent, "first": sd["first"], "n": sd.get("n", 0), "lev": sd.get("lev", cf["lev"]),
             "placed_margin": float(pos.get("margin") or 0) or None}
        cfx = dict(cf, max_avg=sd.get("plan_max") or cf["max_avg"])
        return {r: range_choices(p, cfx, self.px, money, r, self.settings["trade_loss_cap"]) for r in RANGES if r > (sd.get("range_now") or cf["range"])}

    # -- one side
    def close_side(self, s, why):
        """a manual close answers with the reason when it did not go through ("" = done)"""
        c = self.clients.get(s)
        if not c or not c.ok():
            return ""
        try:
            self.product = self.product or c.product()   # B700: a press right after a restart is not lost
            pid = (self.product or {}).get("id")
            if not pid:
                return "Delta से कॉइन नहीं मिला"
            c.cancel_all(pid)
            if not self.sides[s]["open"]:
                return ""
            pos = c.position(pid)
            if pos["size"]:
                self.send(s, "close", pid, abs(pos["size"]), "sell" if pos["size"] > 0 else "buy", order_type="market_order", reduce_only=True, price_key=int(self.now()))
            self.sides[s]["close_why"] = why
            self.note("%s बंद (%s)" % ("LONG" if s == "L" else "SHORT", {"manual": "आपने", "near": "लक्ष्य के पास लौटा, अपने-आप", "stop": "स्टॉप पार",
                                                                         "no_stop": "स्टॉप नहीं लग सका"}.get(why, "चेतावनी पर अपने-आप")))
            return ""
        except DeltaError as exc:
            self.err = "close %s: %s" % (s, exc)
            return "Delta: %s" % str(exc)[:40]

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

    def coid(self, s, kind, price=None, size=None, extra=""):
        """B685 (24 Dec: Delta refused the second average with duplicate_client_order_id - every order had the same id per kind):
        one id per order, the same for a retry of the SAME request (so a lost reply cannot double an order); 32 characters at most"""
        trade = int(self.sides[s].get("opened_at") or 0)
        h = hashlib.sha1(("%s|%s|%s|%s|%s" % (kind, trade, price, size, extra)).encode()).hexdigest()[:10]
        return ("bk%s%s%s%s" % (kind[:2], s, _b36(trade), h))[:32]

    def send(self, s, kind, pid, size, side, price_key=None, **k):
        """place one order with its own id; a reply 'duplicate id' means Delta may already have this very order (a retry): if an
        open order carries that id it is fine, else one fresh id is tried"""
        c = self.clients[s]
        pk = price_key if price_key is not None else (k.get("limit_price") if k.get("limit_price") is not None else k.get("stop_price"))
        tag = self.coid(s, kind, pk, size)
        try:
            return c.place(pid, size, side, tag=tag, **k)
        except DeltaError as exc:
            if "duplicate_client_order_id" not in str(exc):
                raise
            if any(str(o.get("client_order_id") or "") == tag for o in c.orders(pid)):
                return {}
            return c.place(pid, size, side, tag=self.coid(s, kind, pk, size, extra="r%d" % int(self.now())), **k)

    def drop(self, s, pid, oid):
        """B689: cancel one order; Delta saying it no longer has it (filled, or removed by Delta itself when a newer reduce-only
        order took its place) is not an error - the order is gone, which is what we wanted. Returns True when it is gone."""
        try:
            self.clients[s].cancel(pid, oid)
            return True
        except DeltaError as exc:
            if "open_order_not_found" in str(exc) or "order_not_found" in str(exc):
                return True
            self.note("⚠ %s पुराना ऑर्डर नहीं हटा (%s)" % ("LONG" if s == "L" else "SHORT", str(exc)[:40]))
            return False

    def same_key(self):
        a, b = self.clients.get("L"), self.clients.get("S")
        ka, kb = getattr(a, "_key", None), getattr(b, "_key", None)
        return bool(a and b and a.ok() and b.ok() and ka and ka == kb)

    def manage(self, s):
        c, sd, cf = self.clients.get(s), self.sides[s], self.cf(s)
        pid, cv, tick = self.product["id"], float(self.product.get("contract_value") or 1), self.product.get("tick_size") or 0.001
        buy, sell = ("buy", "sell") if s == "L" else ("sell", "buy")
        self.step = "read"
        prev_ords, prev_pos = list(self.ords.get(s) or []), dict(self.pos.get(s) or {})   # B697: what stood before this read (why a trade closed)
        pos, ords = c.position(pid), c.orders(pid)
        self.pos[s], self.ords[s] = pos, ords
        self.fix_old(s, c, pid, float(self.product.get("contract_value") or 1))
        self.bal[s] = c.balance()
        self.synced[s] = True   # B681: this side was read from Delta at least once since the start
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
                fl = self.trade_fills(c, pid, sd)
                why = sd.pop("close_why", None) or close_reason(prev_ords, ords, fl, self.px, sd.get("guard"))
                c.cancel_all(pid)
                pnl = trade_net(fl, cv) if fl is not None else None
                est = pnl is None
                if est:   # B697: no fills read: an estimate from the last position and the order that closed it - never the wallet
                    pnl = est_net(prev_pos, prev_ords, why, self.px, cv, s, sd.get("guard"))
                rule = sd.get("rule") or "old"
                sd.update(open=False, first=None, n=0, closed_at=self.now(), last_size=0, warn_since=0, warn_ok=False, mismatch="",
                          rule=None, hold=False, frozen=False, hold_at=0, warn_at=0, warn_off=False, avg_why="", liq_sp=None, liq_n=0, mg_no=0)
                if rule == "new":   # B704: the new rule's results are also counted on their own
                    sd["pnl_new"] = round(float(sd.get("pnl_new") or 0) + pnl, 4)
                    sd["cycles_new"] = int(sd.get("cycles_new") or 0) + 1
                sd["pnl"] += pnl
                sd["cycles"] += 1
                sd["pause_until"] = self.now() + (STOP_PAUSE if why != "tp" else 0)   # after a stop or a cut, wait before opening that side again
                sd["tp" if why in ("tp", "near") else "stops" if why == "stop" else "manual"] += 1
                self.day_reset()
                self.day[s] = round(self.day.get(s, 0.0) + pnl, 4)
                self.trades.append({"t": int(self.now()), "side": s, "why": why, "pnl": pnl, "src": "estimate" if est else "fills",
                                    "opened_at": int(sd.get("opened_at") or 0), "funding": "not counted", "rule": rule})
                _append(os.path.join(self.dir, "trades.jsonl"), dict(self.trades[-1], line="demo"))
                self.trades = self.trades[-200:]
                self.note("%s बंद: %s %+.2f$%s" % ("LONG" if s == "L" else "SHORT", {"tp": "TP", "stop": "स्टॉप", "manual": "हाथ से", "auto": "अपने-आप", "near": "लक्ष्य के पास"}.get(why, why), pnl,
                                                 " (अनुमान: Delta के fills नहीं मिले)" if est else ""))
                self.fees_now[s] = None
                return
            if ords:   # nothing open but orders rest: leftovers from a close or a restart - clear them before anything new
                c.cancel_all(pid)
                return
            if not self.may_open(s):
                return
            if self.now() - sd["closed_at"] < self.settings["cooldown"]:
                return
            px = self.px
            pol = self.pol(s) if self.pol_on.get(s) else None   # B704: the side's NEXT trade takes the new rule once its switch is on
            lev = int(pol["lev"]) if pol else cf["lev"]
            n0 = contracts(pol["size"] / pol["lev"], lev, px, cv) if pol else contracts(cf["base"], cf["lev"], px, cv)
            self.lev_note[s] = ""
            self.step = "leverage"
            shared = False
            try:
                c.set_leverage(pid, lev)
            except DeltaError as exc:   # B696: only a refusal about the margin mode is passed over (cross / portfolio keep their own leverage)
                if not (mode_refusal(str(exc)) or lev_unsupported(str(exc)) or self.mode.get(s) in ("cross", "portfolio")):
                    raise
                shared = True   # B698: such an account pays a loss from the whole account - the money check holds before the order goes out
                self.lev_note[s] = "Delta ने leverage %dx नहीं बदला (%s): इस खाते में leverage Delta ख़ुद रखता है, आकार contract में वही" % (lev, str(exc)[:40])
            sd["shared"] = shared
            why = self.shared_short(s, cf, pol)
            if why:
                sd["block"] = why
                return
            self.step = "open"
            sd["bal_open"] = self.bal[s]["total"] if self.bal[s] else None
            sd["opened_at"] = self.now()   # B685: the trade's own mark is in every order id of this trade
            self.send(s, "open", pid, n0, buy, order_type="market_order", price_key="open")
            sd.update(open=True, first=None, n=0, n0=n0, opened_at=sd["opened_at"], last_size=0, mismatch="", lev=lev, range_now=cf["range"],
                      placed={}, widened=0, margin_added=0.0, short=0.0, no_stop=0, plan_max=None, plan_scale=1.0, n_lock=None, stage=0, stage_hold="",
                      rule="new" if pol else "old", hold=False, frozen=False, hold_at=0, warn_at=0, warn_off=False, avg_why="", liq_sp=None, liq_n=0, mg_no=0)
            if pol:
                self.note("%s खुला (नया नियम): %d contract, %dx, स्टॉप %g%%, %d औसत" % ("LONG" if s == "L" else "SHORT", n0, lev, pol["stop"], len(ce.pol_levels(pol))))
            else:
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
        # B681: the running trade keeps the leverage it opened with; the range may change while it runs (owner 24 Dec), but a
        # widening whose loss at the stop passes the owner's cap waits for the second yes (cap_ok)
        sd.setdefault("lev", cf["lev"])
        sd.setdefault("range_now", cf["range"])
        sd.setdefault("placed", {})
        if sd.get("rule") == "new":   # B704: a trade opened under the new rule keeps it to its end
            return self.manage_pol(s, c, pid, cv, tick, pos, ords, size, buy, sell)
        want_rng = cf["range"]
        if want_rng != sd["range_now"]:
            trial = dict(cf, lev=sd["lev"], range=want_rng)
            if want_rng > sd["range_now"] and ladder_loss(trial)["loss"] > self.settings["trade_loss_cap"] and not self.settings.get("cap_ok"):
                sd["hold_why"] = "रेंज %d%% पर स्टॉप घाटा $%.0f > आपकी सीमा $%.0f: दूसरी हाँ बाकी, पुरानी रेंज %d%% चालू" % (
                    want_rng, ladder_loss(trial)["loss"], self.settings["trade_loss_cap"], sd["range_now"])
            else:
                if want_rng > sd["range_now"]:
                    sd["widened"] = int(sd.get("widened") or 0) + 1
                self.note("%s रेंज %d%% → %d%% (चलता सौदा)" % ("LONG" if s == "L" else "SHORT", sd["range_now"], want_rng))
                sd["range_now"], sd["hold_why"] = want_rng, ""
        rcf = dict(cf, lev=sd["lev"], range=sd["range_now"], max_avg=sd.get("plan_max") or cf["max_avg"],
                   avg=float(cf["avg"]) * float(sd.get("plan_scale") or 1.0))   # B682: a widening plan changes this trade only
        base_rcf = rcf
        rcf = self.stage_cf(sd, base_rcf)
        sd["n"] = self.avg_count(size, sd, rcf, s, cv)
        if self.staged:
            rcf = self.stage_up(s, sd, base_rcf, rcf)
        sd["last_size"] = size
        avg = pos["entry"] or sd["first"]
        stops = [o for o in ords if o.get("stop_order_type") == "stop_loss_order"]
        tps = [o for o in ords if o.get("reduce_only") and o.get("order_type") == "limit_order" and not o.get("stop_order_type")]
        avgs = [o for o in ords if not o.get("reduce_only") and not o.get("stop_order_type")]
        # 0. price already past the (new) stop: the owner confirmed the change on the page, so close now at market
        sp = _round_tick(stop_price(sd["first"], rcf, s), tick)
        sp = self.liq_guard(s, pos, size, cv, sp, tick)   # B732
        if not self.guard_orders(s, c, pid, cv, tick, pos, size, sell, stops, tps, sp, cf["tp"], avg):
            return
        # 3. the next averages: only the next `rest_avg` levels rest on Delta, and only those the money in the account covers;
        # Delta's available balance already has the margin of the averages resting now taken out - add it back; real contract sizes
        want = []
        self.step = "avg"
        avail = (self.bal[s] or {}).get("avail") or 0.0
        avail += sum(float(o.get("size") or 0) * float(o.get("limit_price") or 0) * cv / float(sd["lev"]) for o in avgs)
        if self.budget:   # B696: in an account shared with another coin, this coin uses only its own share
            avail = min(avail, self.budget - size * float(avg or 0) * cv / float(sd["lev"]))
        sd["unfunded"] = []
        for i in [] if sd.get("liq_sp") else range(sd["n"] + 1, min(rcf["max_avg"], sd["n"] + self.settings["rest_avg"]) + 1):   # B732: none while the stop stands before liquidation
            m = rcf["avg"] * rcf["mult"] ** (i - 1)
            lp = _round_tick(level_price(sd["first"], rcf, s, i), tick)
            if (s == "L" and lp <= sp) or (s == "S" and lp >= sp):
                break   # never an average at or past the stop
            q = contracts(m, sd["lev"], lp, cv)
            need = q * lp * cv / float(sd["lev"]) * (1 + FEE_TAKER)
            if need > avail:
                sd["unfunded"].append(i)
                continue
            avail -= need
            want.append((lp, q))
            sd["placed"][str(i)] = q
        # B685: an average is matched by its price - a partly filled one rests with a smaller size and must not be replaced (that would overfill)
        have = {round(float(o.get("limit_price") or 0), 6): o for o in avgs}
        for lp, q in want:
            if round(lp, 6) not in have:
                try:
                    self.send(s, "avg", pid, q, buy, limit_price=lp)
                except DeltaError as exc:   # B685: one refused average never stops the next one or the other side
                    self.note("⚠ %s औसत %s नहीं लगा (%s)" % ("LONG" if s == "L" else "SHORT", lp, str(exc)[:40]))
        keep = {round(lp, 6) for lp, q in want}
        for k, o in have.items():
            if k not in keep:
                self.drop(s, pid, o["id"])
        # 4. the warning on a one-way move (owner: tell me, I close; auto only if the owner switched it on)
        w = self.warning(s, self.px)
        sd["warn"] = w
        if w and w["why"] and not sd.get("warn_ok"):
            sd["warn_since"] = sd["warn_since"] or self.now()
            if self.close_mode == "auto" and self.now() - sd["warn_since"] >= WARN_HOLD:
                self.close_side(s, "auto")
        else:
            sd["warn_since"] = 0

    def manage_pol(self, s, c, pid, cv, tick, pos, ords, size, buy, sell):
        """B704: a side whose trade opened under the one hedge policy. Averages rest at fixed % from the first entry (equal size), the
        target steps down as averages fill, the stop sits at the policy's % (65 % while on the owner's Hold) and always before
        liquidation; a 10 % move that breaks the 7-day low (LONG) / high (SHORT) stops the averages (the owner can start them again)."""
        sd, name = self.sides[s], "LONG" if s == "L" else "SHORT"
        pol = self.pol(s)
        lv = ce.pol_levels(pol)
        sd["n"] = self.pol_count(size, sd, pol, s, cv)
        sd["last_size"] = size
        avg = pos["entry"] or sd["first"]
        hold = bool(sd.get("hold"))
        stops = [o for o in ords if o.get("stop_order_type") == "stop_loss_order"]
        tps = [o for o in ords if o.get("reduce_only") and o.get("order_type") == "limit_order" and not o.get("stop_order_type")]
        avgs = [o for o in ords if not o.get("reduce_only") and not o.get("stop_order_type")]
        sp = _round_tick(ce.pol_at(sd["first"], s, ce.POL_HOLD_STOP if hold else pol["stop"]), tick)
        sp = self.liq_guard(s, pos, size, cv, sp, tick)   # B732
        tp_pct = ce.pol_target_pct(pol, sd["n"])
        if not self.guard_orders(s, c, pid, cv, tick, pos, size, sell, stops, tps, sp, tp_pct, avg):
            return
        # the warning: 10 % against and the 7-day low / high broken (real prices, from the paper engine's file)
        row = self.real_row() or {}
        wk = row.get("wk") or [None, None]
        rp = float(row.get("px") or 0) or None
        if pol["warn"] and not hold and not sd.get("frozen") and not sd.get("warn_off") and self.px and rp \
                and ce.pol_against(sd["first"], s, self.px) >= ce.POL_WARN_AT \
                and ((s == "L" and wk[0] is not None and rp < float(wk[0])) or (s == "S" and wk[1] is not None and rp > float(wk[1]))):
            sd.update(frozen=True, warn_at=int(self.now()))
            self.note("⚠ %s %s चेतावनी: %.1f%% उल्टा और 7 दिन का %s टूटा • औसत रुके (होल्ड, काटें या फिर चालू: आपका फ़ैसला)" % (
                self.coin, name, ce.pol_against(sd["first"], s, self.px), "low" if s == "L" else "high"))
        # the averages: the next `rest_avg` levels rest on Delta, only those the money covers; none on Hold or after the warning
        want = []
        self.step = "avg"
        sd["unfunded"], sd["avg_why"] = [], ""
        if hold:
            sd["avg_why"] = "होल्ड: औसत रुके, स्टॉप 65%"
        elif sd.get("frozen"):
            sd["avg_why"] = "चेतावनी: औसत रुके"
        elif sd.get("stop_part"):
            sd["avg_why"] = "स्टॉप पूरे आकार पर नहीं: नया औसत नहीं"
        elif sd.get("liq_sp"):
            sd["avg_why"] = "पैसा कम: औसत रुके, स्टॉप liq से पहले %s पर" % sd["liq_sp"]
        else:
            avail = (self.bal[s] or {}).get("avail") or 0.0
            avail += sum(float(o.get("size") or 0) * float(o.get("limit_price") or 0) * cv / float(sd["lev"]) for o in avgs)
            if self.budget:
                avail = min(avail, self.budget - size * float(avg or 0) * cv / float(sd["lev"]))
            for i in range(sd["n"] + 1, min(len(lv), sd["n"] + self.settings["rest_avg"]) + 1):
                lp = _round_tick(ce.pol_at(sd["first"], s, lv[i - 1]), tick)
                if (s == "L" and lp <= sp) or (s == "S" and lp >= sp):
                    break
                q = contracts(pol["size"] / pol["lev"], sd["lev"], lp, cv)
                need = q * lp * cv / float(sd["lev"]) * (1 + FEE_TAKER)
                if need > avail:
                    sd["unfunded"].append(i)
                    continue
                avail -= need
                want.append((lp, q))
                sd["placed"][str(i)] = q
            if sd["unfunded"]:
                sd["avg_why"] = "पैसा कम: औसत %s नहीं लगे" % ", ".join(str(x) for x in sd["unfunded"])
            elif sd["n"] >= len(lv):
                sd["avg_why"] = "सारे %d औसत भरे" % len(lv)
        have = {round(float(o.get("limit_price") or 0), 6): o for o in avgs}
        for lp, q in want:
            if round(lp, 6) not in have:
                try:
                    self.send(s, "avg", pid, q, buy, limit_price=lp)
                except DeltaError as exc:
                    self.note("⚠ %s औसत %s नहीं लगा (%s)" % (name, lp, str(exc)[:40]))
        keep = {round(lp, 6) for lp, q in want}
        for k, o in have.items():
            if k not in keep:
                self.drop(s, pid, o["id"])
        sd["warn"], sd["warn_since"] = None, 0
        # optional, OFF by default: book when the gain came most of the way to the target and turned back (our server watches it)
        if pol["near_on"] and self.px and avg:
            gain = (self.px / avg - 1) * 100 * (1 if s == "L" else -1)
            if gain >= pol["near_frac"] * tp_pct:
                sd["peak"] = max(float(sd.get("peak") or 0), gain)
            elif sd.get("peak") and sd["peak"] - gain >= pol["near_back"] and gain > 0.15:
                sd["peak"] = 0.0
                self.close_side(s, "near")

    def guard_orders(self, s, c, pid, cv, tick, pos, size, sell, stops, tps, sp, tp_pct, avg):
        """the stop (whole position, before liquidation), the margin behind it and the take-profit - for both rules. False = stop here."""
        sd = self.sides[s]
        if self.px and ((s == "L" and self.px <= sp) or (s == "S" and self.px >= sp)):
            self.close_side(s, "stop")
            return False
        # 1. the stop: always there, sized to the whole position, price fixed from the first entry; exactly one
        good = [o for o in stops if int(float(o.get("size") or 0)) == size and abs(float(o.get("stop_price") or 0) - sp) <= float(tick)]
        sd["stop_part"] = ""
        if not good:
            self.step = "stop"
            try:   # the new stop for the WHOLE position goes on first; only then the old (smaller) one comes off
                self.send(s, "stop", pid, size, sell, order_type="market_order", stop_price=sp, stop_type="stop_loss_order", reduce_only=True)
                sd["no_stop"] = 0
            except DeltaError as exc:   # B681: a position must never stand without a stop - two failed tries with no stop at all close it
                sd["no_stop"] = int(sd.get("no_stop") or 0) + 1
                self.note("⚠ %s स्टॉप नहीं लगा (%s)" % ("LONG" if s == "L" else "SHORT", str(exc)[:40]))
                if stops:   # B685: the old stop stays; no new averages until the stop covers the whole position
                    sd["stop_part"] = "स्टॉप अभी पुराने आकार (%s contract) पर, पूरे %d पर लगाने की कोशिश जारी • नया औसत नहीं" % (
                        int(float(stops[0].get("size") or 0)), size)
                elif sd["no_stop"] >= 2:
                    self.close_side(s, "no_stop")
                return False
            for o in stops:
                self.drop(s, pid, o["id"])
        else:
            for o in [o for o in stops if o is not good[0]]:   # a doubled stop is removed
                self.drop(s, pid, o["id"])   # B689: an order Delta already removed no longer stops the TP and the averages
        # 1b. margin: the position must hold enough so the stop comes before liquidation (spare money is added, isolated)
        notional_stop = size * cv * sp
        loss_stop = abs(avg - sp) * size * cv + notional_stop * FEE_TAKER
        hold = loss_stop + MAINT * notional_stop + 0.01 * notional_stop
        mg_now = float(pos.get("margin") or 0)
        sd["short"] = 0.0
        if mg_now and hold - mg_now > 0.5:
            add = hold - mg_now
            free = (self.bal[s] or {}).get("avail") or 0.0
            if free >= add:
                try:
                    c.change_margin(pid, add)
                    sd["margin_added"] = round(float(sd.get("margin_added") or 0) + add, 2)
                    sd["mg_no"] = 0
                    self.note("%s margin +$%.2f (स्टॉप से पहले liq न आए)" % ("LONG" if s == "L" else "SHORT", add))
                except DeltaError as exc:
                    sd["short"], sd["mg_no"] = round(add, 2), self.now()   # B732: only the money already in the position counts then
                    self.note("⚠ %s margin नहीं जुड़ा (%s)" % ("LONG" if s == "L" else "SHORT", str(exc)[:40]))
            else:
                sd["short"] = round(add - free, 2)
        # 2. the take-profit: limit at tp % from the average, whole position
        tpp = _round_tick(avg * (1 + tp_pct / 100.0) if s == "L" else avg * (1 - tp_pct / 100.0), tick)
        sd["guard"] = {"sp": float(sp), "tpp": float(tpp)}   # B697: where the stop and the TP stand now (why a trade closed, if Delta's orders do not say)
        good = [o for o in tps if int(float(o.get("size") or 0)) == size and abs(float(o.get("limit_price") or 0) - tpp) <= float(tick)]
        if not good:
            placed = False
            self.step = "tp"
            try:
                self.send(s, "tp", pid, size, sell, limit_price=tpp, reduce_only=True)
                placed = True
            except DeltaError as exc:   # B685: a refused TP never stops the stop, the averages or the other side; the old TP stays
                self.note("⚠ %s TP नहीं लगा (%s)" % ("LONG" if s == "L" else "SHORT", str(exc)[:40]))
            if placed:
                for o in tps:   # B689: each old TP on its own; one Delta already removed is fine (it was the "TP नहीं लगा" of 24 Dec 23:23)
                    self.drop(s, pid, o["id"])
                self.tp_check(s, pid, size, sell, tpp, tick)
        else:
            for o in [o for o in tps if o is not good[0]]:
                self.drop(s, pid, o["id"])
        return True

    def tp_check(self, s, pid, size, sell, tpp, tick):
        """B689: after a TP change read Delta's orders again: exactly one TP for the whole position - none left: place it once more
        with a fresh id; two or more: keep the one at the right price and size, remove the rest"""
        c = self.clients[s]
        try:
            ords = c.orders(pid)
        except DeltaError:
            return
        tps = [o for o in ords if o.get("reduce_only") and o.get("order_type") == "limit_order" and not o.get("stop_order_type")]
        good = [o for o in tps if int(float(o.get("size") or 0)) == size and abs(float(o.get("limit_price") or 0) - tpp) <= float(tick)]
        if not tps:
            try:
                self.send(s, "tp", pid, size, sell, price_key="%s-again" % tpp, limit_price=tpp, reduce_only=True)
                self.note("%s TP दोबारा लगाया (पहला Delta पर नहीं मिला)" % ("LONG" if s == "L" else "SHORT"))
            except DeltaError as exc:
                self.note("⚠ %s TP नहीं लगा (%s)" % ("LONG" if s == "L" else "SHORT", str(exc)[:40]))
            return
        keep = good[0] if good else tps[-1]
        for o in tps:
            if o is not keep:
                self.drop(s, pid, o["id"])

    def stage_cf(self, sd, rcf):
        """B693: the running ladder with its added pairs: 2 more averages and the stop 2 steps further out per pair, same step"""
        k = int(sd.get("stage") or 0) if self.staged else 0
        if not k:
            return rcf
        step = float(rcf["range"]) / (int(rcf["max_avg"]) + 0.5)
        return dict(rcf, max_avg=int(rcf["max_avg"]) + 2 * k, range=round(float(rcf["range"]) + 2 * k * step, 4))

    def stage_up(self, s, sd, base_rcf, rcf):
        """B693: the last average has filled - add the next pair, unless the day's loss limit is reached (then no pair, the stop stays
        where it is), the stop loss of the bigger ladder passes the loss cap, or the ladder is at its most"""
        sd["stage_hold"] = ""
        if sd["n"] < int(rcf["max_avg"]) or int(rcf["max_avg"]) + 2 > int(self.staged.get("max", 9)):
            return rcf
        if self.day_hit():
            sd["stage_hold"] = "आज की घाटा सीमा पूरी: अगली 2 औसत नहीं, स्टॉप वहीं"
            return rcf
        nxt = self.stage_cf(dict(sd, stage=int(sd.get("stage") or 0) + 1), base_rcf)
        if ladder_loss(nxt)["loss"] > self.settings["trade_loss_cap"]:
            sd["stage_hold"] = "अगली 2 औसत पर स्टॉप घाटा $%.0f > सीमा $%.0f: नहीं जोड़ीं" % (ladder_loss(nxt)["loss"], self.settings["trade_loss_cap"])
            return rcf
        short = self.shared_short(s, nxt)
        if short:
            sd["stage_hold"] = "अगली 2 औसत नहीं: " + short
            return rcf
        sd["stage"] = int(sd.get("stage") or 0) + 1
        self.note("%s: %d औसत भरे, 2 और जोड़ीं (कुल %d), स्टॉप %.1f%%" % ("LONG" if s == "L" else "SHORT", sd["n"], nxt["max_avg"], nxt["range"]))
        return nxt

    def avg_count(self, size, sd, cf, s, cv):
        """how many averages the position size holds: the first order's contracts + each level's contracts, in order"""
        if sd.get("n_lock") is not None:   # B682: after a part was closed the count no longer follows the size
            return int(sd["n_lock"])
        tot, n = int(sd.get("n0") or size), 0
        placed = sd.get("placed") or {}
        for i in range(1, int(cf["max_avg"]) + 1):
            if str(i) in placed:   # B681: the size actually placed for that level (a range change moves the levels, not the fills)
                tot += int(placed[str(i)])
            else:
                lp = level_price(sd["first"], cf, s, i)
                tot += contracts(cf["avg"] * cf["mult"] ** (i - 1), cf["lev"], lp, cv)
            if tot > size:
                break
            n = i
        return n

    def trade_fills(self, c, pid, sd):
        """B697: this trade's own fills since it opened; None when they cannot be read"""
        try:
            if not callable(getattr(c, "fills", None)):
                return None
            return c.fills(pid, float(sd.get("opened_at") or self.now()) - 5)
        except Exception:
            return None

    def read_fees(self, s, c):
        """B697: commission paid so far on the open trade, read from its fills at most once a minute"""
        sd, pid = self.sides[s], (self.product or {}).get("id")
        if not sd.get("open") or not pid:
            self.fees_now[s] = None
            return
        f = self.fees_now.get(s)
        if f and self.now() - f[0] < 60:
            return
        fl = self.trade_fills(c, pid, sd)
        self.fees_now[s] = (self.now(), fills_fees(fl)) if fl is not None else None

    def fix_old(self, s, c, pid, cv):
        """B697, once per side: a trade booked from the wallet after money was moved in (from FIX_FROM) gets a correction record beside
        it, worked out from that trade's own fills; the wrong record stays as it is. The side's total and the day are put right."""
        if self.fixed.get(s):
            return
        rows = sorted([r for r in self.trades if r.get("side") == s], key=lambda r: r.get("t", 0))
        todo = [r for r in rows if int(r.get("t") or 0) >= FIX_FROM and not r.get("src") and r.get("line") != "correction"]
        done = {r.get("fixes_t") for r in rows if r.get("line") == "correction"}
        if not callable(getattr(c, "fills", None)):
            self.fixed[s] = "no fills call"
            return
        try:
            for r in todo:
                if r.get("t") in done:
                    continue
                before = [x.get("t", 0) for x in rows if x.get("t", 0) < r["t"] and x.get("line") != "correction"]
                start = (max(before) if before else r["t"] - 7 * 86400) + 1
                fl = [f for f in c.fills(pid, start) if (_fill_time(f) or 0) <= r["t"] + 5]
                right = trade_net(fl, cv)
                if right is None:
                    self.note("⚠ %s %s का सौदा: fills से सही अंक नहीं बना, पुराना रिकॉर्ड जैसा है" % ("LONG" if s == "L" else "SHORT",
                                                                                         datetime.fromtimestamp(r["t"], IST).strftime("%d %H:%M")))
                    continue
                delta = round(right - float(r.get("pnl") or 0), 4)
                why = r.get("why") if r.get("why") in ("manual", "auto", "no_stop") else ("tp" if right >= 0 else "stop")
                row = {"t": int(self.now()), "side": s, "why": why, "pnl": delta, "line": "correction", "fixes_t": r["t"], "was": r.get("pnl"),
                       "right": right, "src": "fills", "funding": "not counted"}
                self.trades.append(row)
                _append(os.path.join(self.dir, "trades.jsonl"), dict(row))
                self.sides[s]["pnl"] = round(self.sides[s]["pnl"] + delta, 4)
                self.day_reset()
                if datetime.fromtimestamp(r["t"], IST).strftime("%Y-%m-%d") == self.day.get("d"):
                    self.day[s] = round(self.day.get(s, 0.0) + delta, 4)
                if r.get("why") == "tp" and why == "stop":   # the counts follow the right reason
                    self.sides[s]["tp"] = max(0, self.sides[s]["tp"] - 1)
                    self.sides[s]["stops"] += 1
                self.note("%s %s का सौदा सुधारा: %+.2f$ → %+.2f$ (पैसा डालना मुनाफ़ा नहीं)" % (
                    "LONG" if s == "L" else "SHORT", datetime.fromtimestamp(r["t"], IST).strftime("%d %H:%M"), float(r.get("pnl") or 0), right))
            self.fixed[s] = int(self.now())
        except DeltaError:
            return   # fills not readable now: try again next loop

    def shared_short(self, s, cf, pol=None):
        """B696: in a cross or portfolio account a loss is paid from the whole account (no liquidation price of its own), so the account
        must hold the ladder's loss at the stop plus its margin; returns the reason when it does not, else ''. B698: an account whose
        leverage call Delta refused for its mode counts as such an account too, though Delta does not tell its mode."""
        if self.mode.get(s) not in ("cross", "portfolio") and not self.sides[s].get("shared"):
            return ""
        ll = ladder_loss(cf)
        if pol:   # B704: a side on the new rule needs the new rule's band, not the old ladder's
            need, loss = self.pol_plan(pol, s)
            ll = {"need": round(need, 2), "loss": round(loss, 2)}
        money = float((self.bal.get(s) or {}).get("total") or 0)
        if self.budget:
            money = min(money, self.budget)
        want = ll["need"]   # B699: need = the larger of the orders' margin and (loss at the stop + maintenance) - the loss is already in it
        if money < want:
            return "%s खाता: स्टॉप तक घाटा $%.0f और margin के लिए $%.0f चाहिए, है $%.0f" % (
                {"portfolio": "Portfolio", "cross": "Cross"}.get(self.mode.get(s), "साझा margin वाला"), ll["loss"], want, money)
        return ""

    def read_mode(self, s, c):
        """B696: the account's margin mode, read at most every 10 minutes; a failed read leaves it as it was"""
        if self.now() - self.mode_at.get(s, 0) < 600 or not callable(getattr(c, "margin_mode", None)):
            return
        self.mode_at[s] = self.now()
        try:
            self.mode[s] = c.margin_mode()
        except Exception:
            pass

    def may_open(self, s):
        sd, cf = self.sides[s], self.cf(s)
        sd["block"] = ""
        pol = self.pol(s) if self.pol_on.get(s) else None   # B704: the new rule's own money and loss
        if pol:
            need, loss = self.pol_plan(pol, s)
        else:
            lc = ladder_loss(cf)
            need, loss = lc["need"], lc["loss"]
        if not self.demo_on:
            sd["block"] = "Demo बंद"
        elif not cf["on"]:
            sd["block"] = "यह तरफ़ बंद"
        elif sd.get("mismatch"):
            sd["block"] = sd["mismatch"]
        elif self.now() < sd.get("pause_until", 0):
            sd["block"] = "स्टॉप/काटने के बाद %d मिनट रुकेगा" % max(1, int((sd["pause_until"] - self.now()) / 60))
        elif not self.synced.get(s):
            sd["block"] = "शुरू होने के बाद Delta से मिलान बाकी"
        elif self.px_age is not None and self.px_age > 60:
            sd["block"] = "भाव पुराना (%d सेकंड): नया सौदा नहीं" % self.px_age
        elif self.spread is not None and self.spread > 0.3:
            sd["block"] = "bid-ask फ़ासला %.2f%%: नया सौदा नहीं" % self.spread
        elif pol and not self.px:
            sd["block"] = "भाव नहीं"
        elif loss > self.settings["trade_loss_cap"]:
            sd["block"] = "स्टॉप पर घाटा $%.0f, आपकी सीमा $%.0f से ज़्यादा" % (loss, self.settings["trade_loss_cap"])
        elif self.total_hit():
            sd["block"] = "कुल घाटा सीमा $%.0f पूरी" % self.settings["total_loss"]
        elif self.need_total() > self.settings["ceiling"]:
            sd["block"] = "आपकी सीमा $%.0f से ज़्यादा चाहिए" % self.settings["ceiling"]
        elif self.day_hit():
            sd["block"] = "आज की घाटा सीमा पूरी"
        elif min((self.bal[s] or {}).get("avail", 0), self.budget or 1e12) < need:
            sd["block"] = "पैसा कम: $%.0f चाहिए (औसत + स्टॉप तक margin)%s" % (need, ", इस कॉइन का हिस्सा $%.0f" % self.budget if self.budget else "")
        elif self.shared_short(s, cf, pol):
            sd["block"] = self.shared_short(s, cf, pol)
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
                   "stop_pct": cf["range"], "fee_pct": 0.059, "wallet_side": 650.0, "fixed_tp": True, "topup": True}
            out = []
            ce.step_side(sd, px, t, cfg, {"may_open": cf.get("on", True) and may_open, "slip": slip}, out, COIN, key)
            for ev in out:
                _append(os.path.join(self.dir, "trades.jsonl"), dict(ev, line=key, side=s))

    def cmp_step(self):
        if not self.records:   # B693: the rules service keeps its own record table
            return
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
                try:   # B681: no new entry on a stale price or a wide spread
                    ts = float(tk.get("timestamp") or 0)
                    self.px_age = max(0.0, self.now() - (ts / 1e6 if ts > 1e12 else ts)) if ts else None
                    qd = tk.get("quotes") or {}
                    bid, ask = float(qd.get("best_bid") or 0), float(qd.get("best_ask") or 0)
                    self.spread = (ask - bid) / ((ask + bid) / 2) * 100 if 0 < bid < ask else None
                except (TypeError, ValueError):
                    self.px_age, self.spread = None, None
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
                            self.key_ok_at[s] = int(self.now())
                            self.read_mode(s, c)
                        except DeltaError as exc:
                            self.key_err[s] = key_problem(str(exc))
                            if self.key_err[s]:   # B685: a key Delta refuses shows no old account id or money
                                self.bal[s], self.key_ok_at[s] = None, 0
                            else:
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
                            self.sides[s]["order_err"] = ""
                            self.read_fees(s, c)
                        except DeltaError as exc:
                            self.key_err[s] = key_problem(str(exc))
                            if not self.key_err[s]:   # B685: an order Delta refuses stops only that step of that side, never the other side
                                self.sides[s]["order_err"] = ("%s|%s" % (getattr(self, "step", "") or "", str(exc)))[:90]   # B698: which step
                                self.err = self.err or "%s: %s" % ("LONG" if s == "L" else "SHORT", str(exc)[:60])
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
            need = ladder_loss(cf)["need"]
            cv = float((self.product or {}).get("contract_value") or 0)
            sz, ent = abs(pos.get("size") or 0), pos.get("entry")
            upnl = round((self.px - ent) * sz * cv * (1 if s == "L" else -1), 2) if sz and ent and self.px and cv else 0.0
            stp = stop_price(sd["first"], cf, s) if sd["first"] else None
            at_stop = round(-((ent - stp) * sz * cv * (1 if s == "L" else -1)) - stp * sz * cv * FEE_TAKER, 2) if sz and ent and stp and cv else None
            open_net = upnl   # B687: the open part as it would book now: fees and funding already paid since the open (wallet change) + price gain - the fee to close
            if sd["open"] and sz and cv and self.px and ent:   # B697: fees from the trade's own fills (else an estimate), never the wallet
                fees = (self.fees_now.get(s) or (0, None))[1]
                if fees is None:
                    fees = ent * sz * cv * FEE_TAKER
                open_net = round(upnl - fees - self.px * sz * cv * FEE_TAKER, 2)
            rows[s] = {"upnl": upnl, "open_net": open_net if sd["open"] else 0.0, "at_stop": at_stop, "cv": cv,"cf": cf, "plan": plan_check(cf), "open": sd["open"], "first": sd["first"], "n": sd["n"], "max": cf["max_avg"],
                       "size": abs(pos.get("size") or 0), "avg": pos.get("entry"), "liq": pos.get("liq"),
                       "liq_pct": round(abs(pos["liq"] / self.px - 1) * 100, 1) if pos.get("liq") and self.px else None,
                       "stop": round(stop_price(sd["first"], cf, s), 4) if sd["first"] else None,
                       "tp": round((pos.get("entry") or 0) * (1 + cf["tp"] / 100.0 if s == "L" else 1 - cf["tp"] / 100.0), 4) if pos.get("entry") else None,
                       "orders": len(self.ords[s] or []), "bal": bal, "need": round(need, 2),
                       "spare": round((bal or {}).get("total", 0) - need, 2) if bal else None, "unfunded": sd.get("unfunded") or [],
                       "warn": sd.get("warn"), "warn_since": sd.get("warn_since") or 0, "block": sd.get("block", ""), "mismatch": sd.get("mismatch", ""),
                       "pnl": round(sd["pnl"], 2), "cycles": sd["cycles"], "tp_n": sd["tp"], "stops": sd["stops"], "manual": sd["manual"],
                       "key": bool(self.clients.get(s) and self.clients[s].ok()), "key_err": self.key_err.get(s), "uid": (bal or {}).get("uid"),
                       "key_state": self.key_state(s), "mode": self.mode.get(s), "lev_note": self.lev_note.get(s) or "",
                       "order_err": sd.get("order_err") or "", "budget": self.budget,
                       "run_lev": sd.get("lev") if sd["open"] else None, "run_range": sd.get("range_now") if sd["open"] else None,
                       "widened": int(sd.get("widened") or 0), "margin_added": float(sd.get("margin_added") or 0), "short": float(sd.get("short") or 0),
                       "hold_why": sd.get("hold_why") or "", "loss_cap_line": ladder_loss(cf)["loss"],
                       "choices": {str(k): v for k, v in self.choices_for(s).items()} if sd["open"] else {},
                       "plan_max": sd.get("plan_max"), "plan_scale": sd.get("plan_scale") or 1.0}
            pol = self.pol(s)   # B704: the new rule on this side
            lv = ce.pol_levels(pol)
            newr = bool(sd["open"] and sd.get("rule") == "new" and sd["first"])
            pneed, ploss = self.pol_plan(pol, s, sd["first"] if newr else None)
            pv = {"on": bool(self.pol_on.get(s)), "rule": (sd.get("rule") or "old") if sd["open"] else None, "hold": bool(sd.get("hold")) if newr else False,
                  "frozen": bool(sd.get("frozen")) if newr else False, "hold_at": sd.get("hold_at") or 0, "warn_at": sd.get("warn_at") or 0,
                  "max": len(lv), "size": pol["size"], "lev": pol["lev"], "stop_pct": pol["stop"], "need": round(pneed, 2), "loss": round(ploss, 2),
                  "pnl": round(float(sd.get("pnl_new") or 0), 2), "cycles": int(sd.get("cycles_new") or 0)}
            if newr:
                spct = ce.POL_HOLD_STOP if sd.get("hold") else pol["stop"]
                stp = ce.pol_at(sd["first"], s, spct)
                tgt = ce.pol_target_pct(pol, sd["n"])
                pv.update(stop_pct=spct, tgt_pct=tgt)
                if sz and ent and cv:
                    pv["hold_need"] = round(ce.pol_hold_need(sz * cv, ent * sz * cv, sd["first"], s), 2)
                rows[s].update(max=len(lv), stop=round(stp, 4), run_range=spct, run_lev=sd.get("lev"),
                               tp=round(ent * (1 + tgt / 100.0 if s == "L" else 1 - tgt / 100.0), 4) if ent else None,
                               at_stop=round(-((ent - stp) * sz * cv * (1 if s == "L" else -1)) - stp * sz * cv * FEE_TAKER, 2) if sz and ent and cv else None)
            rows[s]["pol"] = pv
            try:   # B732
                rows[s]["fund"] = self.fund(s)
            except Exception as exc:
                rows[s]["fund"] = None
                self.err = self.err or "fund %s" % type(exc).__name__
            # B704 (Doc list): why the next average does not rest on Delta, in one line (the page shows it)
            rows[s]["avg_why"] = (sd.get("avg_why") or sd.get("stop_part") or sd.get("stage_hold") or sd.get("hold_why")
                                  or ("पैसा कम: औसत %s नहीं लगे" % ", ".join(str(x) for x in sd.get("unfunded") or []) if sd.get("unfunded") else "")) if sd["open"] else ""
            if self.staged and not newr:   # B693: the ladder as it runs now (pairs added), for the rules page (B704: not on a new-rule trade)
                run = self.stage_cf(sd, dict(cf, range=sd.get("range_now") or cf["range"])) if sd["open"] else cf
                rows[s].update(stage=int(sd.get("stage") or 0) if sd["open"] else 0, stage_hold=sd.get("stage_hold") or "", max=run["max_avg"],
                               run_range=run["range"] if sd["open"] else None,
                               stop=round(stop_price(sd["first"], run, s), 4) if sd["first"] and sd["open"] else rows[s]["stop"],
                               loss_now=ladder_loss(run, min(sd["n"], run["max_avg"]))["loss"] if sd["open"] else None)
            if sd["open"] and sd.get("liq_sp"):   # B732: the stop that really stands on Delta
                q_ = sz * cv
                rows[s].update(stop=sd["liq_sp"], liq_stop=True, at_stop=round(-ce.pol_loss_at(q_, ent * q_, s, sd["liq_sp"]) - sd["liq_sp"] * q_ * FEE_TAKER, 2) if q_ and ent else rows[s]["at_stop"])
        cmp = {}
        cpx = getattr(self, "cmp_px", None)
        for s, sd in (self.cmp or {}).items():
            cmp[s] = {"net": round(ce.side_net(sd, cpx or 0), 2) if cpx else round(sd.get("wallet", 650) - sd.get("dep", 650), 2),
                      "tp": sd.get("tp", 0), "stops": sd.get("stops", 0), "open": bool(sd.get("qty")), "n": sd.get("n", 0)}
        return {"ver": 1, "demo_only": True, "net": "testnet", "at": int(self.now()), "demo_on": self.demo_on, "close_mode": self.close_mode,
                "px": self.px, "ms": self.ms, "err": self.err, "settings": self.settings, "sides": rows, "day": self.day,
                "day_hit": self.day_hit(), "need_total": round(self.need_total(), 2), "trades": self.trades[-20:], "events": self.events[-15:], "pressed": self.pressed,
                "started_at": self.started_at, "cmp": cmp, "cmp_px": cpx, "p5": self.p5_state(cpx), "safety": self.safety(rows)}

    def key_state(self, s):
        """B685: none = no key saved; ok = Delta answered this key in the last 2 minutes; refused = Delta says no; wait = saved, no answer yet"""
        c = self.clients.get(s)
        if not (c and c.ok()):
            return "none"
        if self.key_err.get(s):
            return "refused"
        return "ok" if self.key_ok_at.get(s) and self.now() - self.key_ok_at[s] < 120 else "wait"

    def safety(self, rows):
        """B681: one line at the top - empty list = safe; else what is wrong, most urgent first"""
        out = []
        for s in ("L", "S"):
            r, sd, name = rows.get(s) or {}, self.sides[s], "LONG" if s == "L" else "SHORT"
            if r.get("key_err"):
                out.append("%s: key" % name)
            if sd["open"] and sd.get("no_stop"):
                out.append("%s: स्टॉप नहीं" % name)
            if sd.get("short"):
                out.append("%s: पैसा कम $%.0f" % (name, sd["short"]))
            if sd.get("mismatch"):
                out.append("%s: हिसाब नहीं मिला" % name)
        if self.err and self.err != "NO_KEY":
            out.append("Delta से गड़बड़")
        if self.px_age is not None and self.px_age > 60:
            out.append("भाव पुराना")
        if self.day_hit():
            out.append("आज की घाटा सीमा")
        if self.total_hit():
            out.append("कुल घाटा सीमा")
        return out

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
                                                    "close_mode": self.close_mode, "hist": self.hist[-1500:], "fixed_b697": self.fixed,
                                                    "pol_on": self.pol_on})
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

"""B623 (owner 19 Dec "ओके ... बिल्ड करें"): BOT KING crypto segment - Delta Exchange India, PAPER ONLY.

Two engines in one small process (stdlib only, python3.9):
  * SearchEngine - 24x7 per-coin direction (UP/DOWN/RANGE) from 7 crypto filters, every 5 minutes, each filter's hit-rate kept in shadow.
  * WorkEngine   - ONE auto-bot: opens the hedge (LONG + SHORT ladders), averages, exits the profitable side, re-opens it.
                   Modes: hedge / long only / short only. Four paper tracks run side by side (owner decisions A + C):
                   preset Anmol or "30% safe", each with and without the -35% hard stop. LONG and SHORT have separate wallets.
Data: Delta's PUBLIC market data only (no API key, no account access, never an order).
RAM guard: light mode in NSE hours, pause below a free-RAM floor, resume after free RAM stays high, missed minutes replayed from candles.
Nothing here touches the NSE gateway, runner, Dhan or any order route."""
import json
import math
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timedelta, timezone

LIVE_ORDERS_ENABLED = False   # paper only; there is no order code in this file
API = "https://api.india.delta.exchange"
IST = timezone(timedelta(hours=5, minutes=30))
COINS = ["BTC", "ETH", "SOL", "GOLD", "SILVER"]
SYMBOL = {"BTC": "BTCUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "GOLD": "XAUTUSD", "SILVER": "SILVERUSD"}   # owner decision E
METALS = ("GOLD", "SILVER")
PRESETS = {
    # from the owner's Anmol Bot screens (19 Dec): base 15 USDT, averaging 11 USDT x1.1, max 10, drop 3.3 %, TP floor 1.3 / target 1.6 % from average, 15x
    "anmol": {"name": "Anmol", "lev": 15, "base": 15.0, "avg": 11.0, "mult": 1.1, "max_avg": 10, "steps": [3.3],
              "tp_floor": 1.3, "tp_target": 1.6, "part_tp": 0.0, "cooldown": 15, "guard": False},
    # survives ~30 % one way: widening steps, 6 averages, half booked at +1 %, trend guard on
    "safe30": {"name": "30% सुरक्षित", "lev": 15, "base": 15.0, "avg": 15.0, "mult": 1.25, "max_avg": 6, "steps": [3, 4, 5, 6, 7, 8],
               "tp_floor": 1.3, "tp_target": 1.6, "part_tp": 1.0, "cooldown": 15, "guard": True},
}
FILTER_TRACK = "filter_bot"   # B630 (owner 20 Dec "हाँ, दोनों बनाओ"): NIFTY-style paper bot - trades only when 3 of 4 vote groups agree
TRACKS = ["anmol_stop", "anmol_nostop", "anmol_guard", "safe30_stop", "safe30_nostop", FILTER_TRACK]   # B625: + Anmol with the trend guard (no stop)
RECENT_PER_TRACK = 15   # B684: closed trades every method always keeps in the short list the phone shows
GROUPS = {"T": ("T1", "T4"), "C": ("M15",), "F": ("ADX", "BTC"), "O": ("FUND", "OI")}   # B660 (owner 22 Dec "ओके"): VOL (32% right) no longer votes - still measured in the shadow
GROUP_NEED = 4   # B660: all 4 groups the same way (was 3) - fewer, better auto bot trades
NEW_LINES = {"f3_rr2": {"rr": 2.0, "trail_at": 99.0}, "f3_rr3": {"rr": 3.0, "trail_at": 99.0}}   # B690 (owner 25 Dec "दोनों शुरू करो"): paper lines beside the auto bot, 3 of 4, no early trail, target 2x / 3x the stop
F3_TRACK = "filter3_rec"   # B681 (coordinator, 24 Dec: the auto bot took no trade 22 Dec 19:58 - 24 Dec 11:45): record-only twin of the auto bot
                           # that opens when 3 of 4 groups agree - own book, same size / stop / costs; never counted in the totals or limits
GOLD_OWN = {"lev": 5, "stop_pct": 30.0, "range": 30, "steps": [round(30 / 10.5, 3)], "tp_floor": 1.0, "tp_target": 1.0}   # B681 (owner 24 Dec "हाँ, दोनों कर दो")
POLICY_TRACK = "policy"   # B704 (owner 26 Dec): the one hedge policy's own paper book per coin and side - counted apart from the old rule
GOLD_RULE = {"on": True, "size": 100.0, "stop": 1.5, "tgt": 3.0, "lo": 30.0, "hi": 70.0}   # B707 (owner 26 Dec "गोल्ड वाला भी"): gold's own rule, RECORD ONLY
STOP_PAUSE = 1800   # B660: after a stop the auto bot waits 30 min on that coin (900 s after a TP)
RANGES = (5, 10, 15, 20, 25, 30, 35)   # B660: hedge range switch - stop at -X % from the first entry, the averages spread inside it
DAY_LOSS = {"mine": 40.0, "auto": 8.0}   # B660: default daily loss limit per coin ($) - hedge bot / auto bot
FB = {"base": 15.0, "lev": 10, "atr_mult": 1.5, "stop_min": 0.8, "stop_max": 3.0, "rr": 2.0, "trail_at": 1.0, "adx_min": 20.0, "cooldown": 900}
DEFAULTS = {"running": True, "mode": "hedge", "coins": {c: True for c in COINS}, "presets": PRESETS, "wallet_side": 650.0,
            "fee_pct": 0.059, "stop_pct": 35.0, "main_track": "anmol_stop", "ram_pause_mb": 120, "ram_resume_mb": 180}
FILTERS = ["T1", "T4", "M15", "ADX", "BTC", "FUND", "OI", "VOL"]
MAINT = 0.005   # maintenance margin share of notional for the paper liquidation check


def priv_dir():
    return os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "crypto")


def _append_lines(path, rows):
    """B690: append-only records (never rewritten, never cut)"""
    with open(path, "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")


def _read(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _write(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, separators=(",", ":"))
    os.replace(tmp, path)


def _num(v, lo, hi, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if math.isnan(x) or x < lo or x > hi:
        return default
    return x


def clean_preset(p, base):
    p = p if isinstance(p, dict) else {}
    out = dict(base)
    out["lev"] = int(_num(p.get("lev"), 1, 50, base["lev"]))
    for k, lo, hi in (("base", 1, 10000), ("avg", 0, 10000), ("mult", 1, 3), ("tp_floor", 0.1, 20), ("tp_target", 0.1, 30), ("part_tp", 0, 20)):
        out[k] = _num(p.get(k), lo, hi, base[k])
    out["max_avg"] = int(_num(p.get("max_avg"), 0, 20, base["max_avg"]))
    out["cooldown"] = int(_num(p.get("cooldown"), 0, 3600, base["cooldown"]))
    st = p.get("steps", base["steps"])
    if isinstance(st, (int, float, str)):
        st = [st]
    st = [_num(x, 0.2, 50, None) for x in (st if isinstance(st, list) else [])][:20]
    out["steps"] = [x for x in st if x is not None] or list(base["steps"])
    if out["tp_target"] < out["tp_floor"]:
        out["tp_target"] = out["tp_floor"]
    out["guard"] = bool(p.get("guard", base["guard"]))
    out["name"] = base["name"]
    return out


def clean_settings(s):
    """The phone may change everything here; anything odd falls back to the default (never raises)."""
    s = s if isinstance(s, dict) else {}
    out = json.loads(json.dumps(DEFAULTS))
    out["running"] = bool(s.get("running", True))
    out["mode"] = s.get("mode") if s.get("mode") in ("hedge", "long", "short") else "hedge"
    coins = s.get("coins") if isinstance(s.get("coins"), dict) else {}
    out["coins"] = {c: bool(coins.get(c, True)) for c in COINS}
    pr = s.get("presets") if isinstance(s.get("presets"), dict) else {}
    out["presets"] = {k: clean_preset(pr.get(k), PRESETS[k]) for k in PRESETS}
    out["wallet_side"] = _num(s.get("wallet_side"), 10, 1e6, DEFAULTS["wallet_side"])
    mg = s.get("migr") if isinstance(s.get("migr"), dict) else {}
    out["migr"] = {str(k): int(v) for k, v in mg.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}   # B681: one-time server changes done
    out["fee_pct"] = _num(s.get("fee_pct"), 0, 1, DEFAULTS["fee_pct"])
    out["stop_pct"] = _num(s.get("stop_pct"), 5, 90, DEFAULTS["stop_pct"])
    out["main_track"] = s.get("main_track") if s.get("main_track") in TRACKS else DEFAULTS["main_track"]
    out["ram_pause_mb"] = int(_num(s.get("ram_pause_mb"), 50, 600, DEFAULTS["ram_pause_mb"]))
    out["ram_resume_mb"] = int(_num(s.get("ram_resume_mb"), out["ram_pause_mb"] + 20, 900, max(DEFAULTS["ram_resume_mb"], out["ram_pause_mb"] + 20)))
    # B637 (owner 20 Dec "सबका अलग अलग अपना सेटिंग"): every coin has its OWN hedge bot and auto bot settings + run/stop.
    # Missing (first start after the update) -> seeded from today's preset of the chosen track, so nothing changes or resets.
    cc = s.get("coin_cfg") if isinstance(s.get("coin_cfg"), dict) else {}
    cf = s.get("coin_fb") if isinstance(s.get("coin_fb"), dict) else {}
    out["coin_cfg"] = {c: clean_coin_cfg(cc.get(c), out, c) for c in COINS}
    out["coin_fb"] = {c: clean_coin_fb(cf.get(c), out["coins"].get(c, True)) for c in COINS}
    out["policy"] = clean_policy(s.get("policy"), COINS)   # B704: every switch starts OFF
    out["gold_rule"] = gr_clean(s.get("gold_rule"))   # B707
    out["weekend"] = wk_clean(s.get("weekend"))   # B708: the main switch starts OFF
    return out


def patch_settings(saved, path, value):
    """B704: change ONE setting and keep every other one as saved on the server (two quick saves from the phone can no longer wipe each
    other). path = "policy.SOL.L.stop" or a list; only known roots may be changed. Returns the cleaned settings."""
    parts = path.split(".") if isinstance(path, str) else list(path or [])
    if not parts or parts[0] not in ("policy", "coin_cfg", "coin_fb", "coins", "mode", "running", "main_track", "wallet_side", "fee_pct", "stop_pct", "gold_rule", "weekend"):
        raise ValueError("bad path")
    if len(parts) > 6 or any(not isinstance(p, str) or not p or len(p) > 20 for p in parts):
        raise ValueError("bad path")
    s = clean_settings(saved)
    node = s
    for k in parts[:-1]:
        if not isinstance(node.get(k), dict):
            raise ValueError("bad path")
        node = node[k]
    node[parts[-1]] = value
    return clean_settings(s)


HEDGE_TRACKS = [t for t in TRACKS if t != FILTER_TRACK]
COIN_KEYS = ("lev", "base", "avg", "mult", "max_avg", "steps", "tp_floor", "tp_target", "part_tp", "cooldown", "guard")


def clean_coin_cfg(p, settings, coin):
    """B637: one coin's own hedge bot = a method (which of the 5 ladders is 'yours') + its own numbers + on/off.
    B638 (owner 20 Dec): LONG and SHORT each have their own numbers and on/off (old single settings seed both)."""
    p = p if isinstance(p, dict) else {}
    track = p.get("track") if p.get("track") in HEDGE_TRACKS else settings["main_track"] if settings["main_track"] in HEDGE_TRACKS else HEDGE_TRACKS[0]
    preset, stop = track.split("_")
    base = dict(settings["presets"][preset])
    if stop == "guard":
        base["guard"] = True
    out = {"track": track}
    for sd in ("L", "S"):
        src = p.get(sd) if isinstance(p.get(sd), dict) else p
        one = clean_preset({k: src.get(k, base[k]) for k in COIN_KEYS}, base)
        one.pop("name", None)
        one["stop_pct"] = _num(src.get("stop_pct"), 0, 90, settings["stop_pct"] if stop == "stop" else 0.0)
        one["on"] = bool(src.get("on", settings["coins"].get(coin, True)))
        try:
            rg = int(float(src.get("range") or 0))
        except (TypeError, ValueError):
            rg = 0
        one["range"] = rg if rg in RANGES else 0   # B660: which range button set these numbers (0 = typed by hand)
        out[sd] = one
    out["on"] = out["L"]["on"] or out["S"]["on"]
    out["day_loss"] = _num(p.get("day_loss"), 0, 100000, DAY_LOSS["mine"])   # B660: 0 = no limit
    return out


def clean_coin_fb(p, on=True):
    """B637: one coin's own auto (filter) bot numbers + on/off."""
    p = p if isinstance(p, dict) else {}
    return {"on": bool(p.get("on", on)), "base": _num(p.get("base"), 1, 10000, FB["base"]), "lev": int(_num(p.get("lev"), 1, 50, FB["lev"])),
            "atr_mult": _num(p.get("atr_mult"), 0.5, 5, FB["atr_mult"]), "rr": _num(p.get("rr"), 0.5, 6, FB["rr"]),
            "day_loss": _num(p.get("day_loss"), 0, 100000, DAY_LOSS["auto"])}   # B660


def clean_cmd(body):
    body = body if isinstance(body, dict) else {}
    act = body.get("action")
    if act == "pol":   # B704: the owner's press on one side of the new rule
        if body.get("coin") not in COINS or body.get("side") not in ("L", "S") or body.get("what") not in ("hold", "end_hold", "cut", "resume"):
            raise ValueError("bad press")
        return {"action": "pol", "coin": body["coin"], "side": body["side"], "what": body["what"], "id": "%d" % int(time.time() * 1000), "at": int(time.time())}
    if act == "wk":   # B708: the owner's press in the weekend tool (paper only)
        if body.get("coin") not in WK_COINS:
            raise ValueError("bad press")
        return dict(wk_parse(body.get("side"), body.get("what")), action="wk", coin=body["coin"], side=body["side"], id="%d" % int(time.time() * 1000), at=int(time.time()))
    if act not in ("start", "stop", "close_all", "reset"):
        raise ValueError("unknown action")
    return {"action": act, "id": "%d" % int(time.time() * 1000), "at": int(time.time())}


# ---------------------------------------------------------------- the phone's presses (B700: a queue, so a quick second press never replaces the first)

def push_cmd(folder, cmd):
    """one file per press: cmd.json when it is free (as before), else a file of its own beside it; q = the order they were pressed in"""
    cmd = dict(cmd, q=time.time_ns())
    tmp = os.path.join(folder, ".cmd-%d-%d.tmp" % (cmd["q"], os.getpid()))
    with open(tmp, "w") as f:
        json.dump(cmd, f, separators=(",", ":"))
    try:
        os.link(tmp, os.path.join(folder, "cmd.json"))   # only one writer can win the free place
        os.remove(tmp)
    except OSError:
        os.replace(tmp, os.path.join(folder, "cmd-%d.json" % cmd["q"]))
    return cmd


def pop_cmds(folder):
    """every waiting press, oldest first; each file is taken off before it is carried out, so a press never runs twice"""
    try:
        names = [n for n in os.listdir(folder) if n == "cmd.json" or (n.startswith("cmd-") and n.endswith(".json"))]
    except OSError:
        return []
    got = []
    for n in names:
        p = os.path.join(folder, n)
        c = _read(p)
        try:
            os.remove(p)
        except OSError:
            continue
        if isinstance(c, dict) and c:
            got.append(c)
    return sorted(got, key=lambda c: c.get("q") or 0)


def answer(done, cmd, now, why=""):
    """what became of a press, for the page: the last six"""
    return (list(done or []) + [{"a": str(cmd.get("action") or "")[:40], "t": int(now), "ok": not why, "why": str(why)[:60]}])[-6:]


# ---------------------------------------------------------------- maths (pure, tested)
def ema(vals, n):
    if not vals:
        return None
    k = 2.0 / (n + 1)
    e = vals[0]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
    return e


def rsi(closes, n=14):
    if len(closes) < n + 1:
        return None
    g = l = 0.0
    for a, b in zip(closes[-n - 1:-1], closes[-n:]):
        d = b - a
        g += max(d, 0)
        l += max(-d, 0)
    if l == 0:
        return 100.0
    return 100 - 100 / (1 + g / l)


def adx(bars, n=14):
    """bars: [t,o,h,l,c]; returns (adx, +di, -di) or (None, None, None)."""
    if len(bars) < 2 * n + 1:
        return None, None, None
    trs, pdm, mdm = [], [], []
    for a, b in zip(bars[:-1], bars[1:]):
        up, dn = b[2] - a[2], a[3] - b[3]
        pdm.append(up if up > dn and up > 0 else 0.0)
        mdm.append(dn if dn > up and dn > 0 else 0.0)
        trs.append(max(b[2] - b[3], abs(b[2] - a[4]), abs(b[3] - a[4])))

    def wild(xs):
        s = sum(xs[:n])
        out = [s]
        for x in xs[n:]:
            s = s - s / n + x
            out.append(s)
        return out
    tr, p, m = wild(trs), wild(pdm), wild(mdm)
    dxs, pdi, mdi = [], 0.0, 0.0
    for t, a, b in zip(tr, p, m):
        if t <= 0:
            continue
        pdi, mdi = 100 * a / t, 100 * b / t
        dxs.append(100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0.0)
    if len(dxs) < n:
        return None, None, None
    a = sum(dxs[:n]) / n
    for d in dxs[n:]:
        a = (a * (n - 1) + d) / n
    return a, pdi, mdi


def atr_pct(bars, n=14):
    if len(bars) < n + 1:
        return None
    trs = [max(b[2] - b[3], abs(b[2] - a[4]), abs(b[3] - a[4])) for a, b in zip(bars[-n - 1:-1], bars[-n:])]
    return 100 * (sum(trs) / n) / bars[-1][4] if bars[-1][4] else None


def group(bars, sec):
    """1m (or 1h) bars -> bigger bars of `sec` seconds; [t,o,h,l,c]."""
    out = []
    for b in bars:
        t = int(b[0]) - int(b[0]) % sec
        if out and out[-1][0] == t:
            o = out[-1]
            o[2] = max(o[2], b[2])
            o[3] = min(o[3], b[3])
            o[4] = b[4]
        else:
            out.append([t, b[1], b[2], b[3], b[4]])
    return out


def oi_vote(oi_now, oi_then, px, px_then):
    """New money (open interest up by more than 0.2 %) goes the way the price went (more than 0.1 %); no new money = no vote."""
    dpx = px / px_then - 1
    return 0 if oi_now / oi_then - 1 <= 0.002 else (1 if dpx > 0.001 else (-1 if dpx < -0.001 else 0))


def oi_hour(points, t):
    """B714: the point (t, oi, price) of an hour ago - the newest one that is at least 60 minutes old, None when the feed was out then (older than 75)."""
    old = next((p for p in reversed(points) if p[0] <= t - 3600), None)
    return old if old and old[0] >= t - 4500 else None


def votes(h1, m1, funding, oi_now, oi_then, px_then, btc_t1=None):
    """Per-filter vote (+1 up, -1 down, 0 none) and the regime numbers. h1/m1 bars [t,o,h,l,c]."""
    v = {}
    c1 = [b[4] for b in h1]
    if len(c1) >= 50:
        e20, e50 = ema(c1[-120:], 20), ema(c1[-120:], 50)
        v["T1"] = 1 if e20 > e50 and c1[-1] > e20 else (-1 if e20 < e50 and c1[-1] < e20 else 0)
    h4 = group(h1, 4 * 3600)
    c4 = [b[4] for b in h4]
    if len(c4) >= 20:
        e = ema(c4[-60:], 20)
        v["T4"] = 1 if c4[-1] > e * 1.002 else (-1 if c4[-1] < e * 0.998 else 0)
    m15 = group(m1, 900)
    c15 = [b[4] for b in m15]
    if len(c15) >= 16:
        e9, r = ema(c15[-40:], 9), rsi(c15, 14)
        v["M15"] = 1 if c15[-1] > e9 and r is not None and r > 55 else (-1 if c15[-1] < e9 and r is not None and r < 45 else 0)
    a, pdi, mdi = adx(h1[-80:])
    if a is not None:
        v["ADX"] = 0 if a < 20 else (1 if pdi > mdi else -1)
    if btc_t1 is not None:
        v["BTC"] = btc_t1
    if funding is not None:
        v["FUND"] = -1 if funding > 0.03 else (1 if funding < -0.01 else 0)   # crowded side tends to get squeezed
    if oi_now and oi_then and px_then and m1:
        v["OI"] = oi_vote(oi_now, oi_then, m1[-1][4], px_then)
    done = [b for b in h1[:-1] if len(b) > 5 and b[5] > 0]   # B625: volume vote on the last COMPLETED hour (the running hour has no volume yet)
    if len(done) >= 21:
        last, avg = done[-1], sum(b[5] for b in done[-21:-1]) / 20.0
        if avg > 0 and last[5] >= 1.5 * avg:
            v["VOL"] = 1 if last[4] > last[1] else (-1 if last[4] < last[1] else 0)
        else:
            v["VOL"] = 0
    return v, a, atr_pct(h1[-30:])


def weights(shadow):
    """B625: like the NSE weighted vote - a filter that was right more often counts more (after 20 checked samples), 0.5x .. 1.5x."""
    w = {}
    for f, k in (shadow or {}).items():
        n = (k or {}).get("n", 0)
        if f != "LEAN" and n >= 20:
            w[f] = max(0.5, min(1.5, (100.0 * k.get("hit", 0) / n) / 50.0))
    return w


def lean(v, adx_val, w=None):
    w = w or {}
    up = sum(w.get(f, 1.0) for f, x in v.items() if x > 0)
    dn = sum(w.get(f, 1.0) for f, x in v.items() if x < 0)
    conf = round(100.0 * max(up, dn) / (up + dn)) if up + dn else 50
    side = "UP" if up - dn >= 2 else ("DOWN" if dn - up >= 2 else "RANGE")
    strong = side != "RANGE" and conf >= 70 and (adx_val or 0) > 25
    return side, conf, strong


def group_votes(v):
    """B630: the 8 filters folded into 4 groups like the NIFTY bot's T / C / F / O; each group +1 / -1 / 0. Signal = 3 of 4 the same way."""
    g = {}
    for k, fs in GROUPS.items():
        sm = sum(v.get(f, 0) for f in fs)
        g[k] = 1 if sm > 0 else (-1 if sm < 0 else 0)
    up = sum(1 for x in g.values() if x > 0)
    dn = sum(1 for x in g.values() if x < 0)
    return g, ("UP" if up >= GROUP_NEED else ("DOWN" if dn >= GROUP_NEED else None)), up, dn


def step_filter(sides, px, t, sig, adx_val, atr_pct, may_open, fee, slip, out, coin, fb=None, track=FILTER_TRACK):
    """B630: one paper trade per coin. sides = {"L": sd, "S": sd}. sig = (signal, up, down)."""
    sgn = {"L": 1, "S": -1}
    for s, sd in sides.items():
        if not sd["qty"]:
            continue
        if s == "L":
            sd["peak"] = max(sd["peak"] or px, px)
        else:
            sd["peak"] = min(sd["peak"] or px, px)
        dist = sd.get("fdist") or 1.0
        gain = (px / sd["first"] - 1) * 100 * sgn[s]
        if gain >= float((fb or {}).get("trail_at", FB["trail_at"])):   # trail: the stop follows the best price at the same distance (B690: a line may switch it off)
            trail = sd["peak"] * (1 - sgn[s] * dist / 100)
            sd["fstop"] = max(sd["fstop"], trail) if s == "L" else min(sd["fstop"], trail)
            sd["armed"] = True
        why = None
        if (px <= sd["fstop"]) if s == "L" else (px >= sd["fstop"]):
            why = "trail" if sd.get("armed") and gain > 0 else "stop"
        elif (px >= sd["ftgt"]) if s == "L" else (px <= sd["ftgt"]):
            why = "tp"
        elif sig[0] and sig[0] != ("UP" if s == "L" else "DOWN"):
            why = "flip"
        if why:
            sd["tp" if why in ("tp", "trail") else "stops"] += 1
            sd["last_why"] = why if (why != "trail" or gain <= 0) else "tp"   # B660: a stop pauses this coin 30 min
            _close(sd, px, 1.0, fee, why, t, out, coin, track, False, slip)
    if not may_open or not sig[0] or (adx_val or 0) < FB["adx_min"]:
        return
    if any(sd["qty"] for sd in sides.values()):
        return
    s = "L" if sig[0] == "UP" else "S"
    sd = sides[s]
    lastc = max(sides.values(), key=lambda x: x.get("closed_at") or 0)
    wait = STOP_PAUSE if lastc.get("last_why") in ("stop", "flip") else FB["cooldown"]
    if t - (lastc.get("closed_at") or 0) < wait:
        return
    fb = dict(FB, **(fb or {}))   # B637: the coin's own base / lev / stop x ATR / target x stop
    dist = min(FB["stop_max"], max(FB["stop_min"], fb["atr_mult"] * (atr_pct or 1.0)))
    _fill(sd, px, fb["base"], fb["lev"], fee, slip)
    a = side_avg(sd)
    sd.update(first=a, opened_at=t, peak=a, armed=False, n=0, fdist=round(dist, 3),
              fstop=a * (1 - sgn[s] * dist / 100), ftgt=a * (1 + sgn[s] * dist * fb["rr"] / 100),
              fwhy="%d/4 वर्ग %s" % (sig[1] if s == "L" else sig[2], "ऊपर" if s == "L" else "नीचे"))


# ---------------------------------------------------------------- one ladder side (pure, tested)
def new_side(side, wallet):
    return {"side": side, "qty": 0.0, "cost": 0.0, "first": 0.0, "last": 0.0, "n": 0, "peak": 0.0, "armed": False, "half": False,
            "wallet": wallet, "fees": 0.0, "fund": 0.0, "pnl": 0.0, "cycles": 0, "tp": 0, "stops": 0, "liq": 0, "closed_at": 0.0,
            "opened_at": 0.0, "dd": 0.0, "dep": wallet, "slip": 0.0, "margin": 0.0}   # B638: margin = money locked in this position (isolated)   # B627: dep = paper money put in (start + refills)


def side_avg(sd):
    return sd["cost"] / sd["qty"] if sd["qty"] else 0.0


def side_upnl(sd, px):
    if not sd["qty"]:
        return 0.0
    return (px - side_avg(sd)) * sd["qty"] * (1 if sd["side"] == "L" else -1)


def _slipped(sd, px, opening, slip_pct):
    """B627: paper fills pay half Delta's live spread - a buy fills a little higher, a sell a little lower."""
    if not slip_pct:
        return px
    buy = (sd["side"] == "L") == opening
    return px * (1 + slip_pct / 100) if buy else px * (1 - slip_pct / 100)


def _fill(sd, px, margin, lev, fee_pct, slip_pct=0.0):
    fp = _slipped(sd, px, True, slip_pct)
    sd["slip"] = sd.get("slip", 0.0) + abs(fp - px) * margin * lev / fp
    px = fp
    notional = margin * lev
    q = notional / px
    sd["qty"] += q
    sd["cost"] += q * px
    fee = notional * fee_pct / 100
    sd["fees"] += fee
    sd["wallet"] -= fee
    sd["pnl"] -= fee   # B626: entry fees count in the profit/loss too (exit fees already did)
    sd["last"] = px
    sd["margin"] = sd.get("margin", 0.0) + margin   # B638: isolated margin grows with every entry / average


def _close(sd, px, frac, fee_pct, reason, t, out, coin, track, gap, slip_pct=0.0):
    q = sd["qty"] * frac
    if q <= 0:
        return
    fp = _slipped(sd, px, False, slip_pct)
    sd["slip"] = sd.get("slip", 0.0) + abs(fp - px) * q
    px = fp
    avgp = side_avg(sd)
    gross = (px - avgp) * q * (1 if sd["side"] == "L" else -1)
    fee = q * px * fee_pct / 100
    sd["wallet"] += gross - fee
    sd["fees"] += fee
    sd["pnl"] += gross - fee
    out.append({"t": int(t), "coin": coin, "track": track, "side": sd["side"], "why": reason, "avg": round(avgp, 6), "px": round(px, 6),
                "qty": round(q, 6), "pnl": round(gross - fee, 4), "n": sd["n"], "gap": bool(gap)})
    sd["qty"] -= q
    sd["cost"] -= q * avgp
    sd["margin"] = sd.get("margin", 0.0) * max(0.0, 1.0 - frac)
    if frac >= 0.999 or sd["qty"] <= 1e-12:
        sd.update({"qty": 0.0, "cost": 0.0, "n": 0, "margin": 0.0, "armed": False, "half": False, "peak": 0.0, "closed_at": t, "first": 0.0, "last": 0.0})
        sd["cycles"] += 1


def step_side(sd, px, t, cfg, ctx, out, coin, track, gap=False):
    """Advance one side at price px. cfg = preset + stop + fee; ctx = {may_open, may_avg_deep, double_base, no_new_avg}."""
    long_ = sd["side"] == "L"
    fee = cfg["fee_pct"]
    sl = ctx.get("slip", 0.0)
    sd.setdefault("dep", cfg["wallet_side"])
    if not sd["qty"]:
        if ctx.get("may_open") and t - sd["closed_at"] >= cfg["cooldown"]:
            if sd["wallet"] < cfg["base"]:
                return
            _fill(sd, px, cfg["base"] * (2 if ctx.get("double_base") else 1), cfg["lev"], fee, sl)
            sd["first"] = px
            sd["opened_at"] = t
        return
    avgp = side_avg(sd)
    gain = (px / avgp - 1) * 100 * (1 if long_ else -1)
    sd["dd"] = min(sd["dd"], gain)
    # B681 (opt-in, the Demo's record lines): like the Demo, spare wallet money is moved into the position so the stop comes first
    if cfg.get("topup") and cfg.get("stop_pct") and sd["first"]:
        sp = sd["first"] * (1 - cfg["stop_pct"] / 100.0) if long_ else sd["first"] * (1 + cfg["stop_pct"] / 100.0)
        hold = abs(avgp - sp) * sd["qty"] + (MAINT + 0.01) * sd["qty"] * sp
        add = hold - side_margin(sd, cfg["lev"])
        free = sd["wallet"] - side_margin(sd, cfg["lev"])
        if add > 0.01 and free > 0:
            add = min(add, free)
            sd["margin"] = side_margin(sd, cfg["lev"]) + add
            sd["topup"] = sd.get("topup", 0.0) + add
    # B638 (owner 20 Dec "liq असली Delta जैसा"): isolated margin - only the money put into THIS position can be lost
    if side_margin(sd, cfg["lev"]) + side_upnl(sd, px) <= MAINT * sd["qty"] * px:
        _close(sd, px, 1.0, fee, "liq", t, out, coin, track, gap, sl)
        sd["liq"] += 1
        sd["dep"] = sd.get("dep", cfg["wallet_side"]) + (cfg["wallet_side"] - sd["wallet"])   # B627: the refill counts as new money put in
        sd["wallet"] = cfg["wallet_side"]   # paper: refill and count it
        return
    if cfg.get("stop_pct") and sd["first"]:
        move = (px / sd["first"] - 1) * 100 * (1 if long_ else -1)
        if move <= -cfg["stop_pct"]:
            _close(sd, px, 1.0, fee, "stop", t, out, coin, track, gap, sl)
            sd["stops"] += 1
            return
        if cfg.get("mine"):   # B732: the owner's own ladder is cut a little before liquidation when the money in the trade does not reach its stop; the comparison ladders stay as they are
            pull = liq_stop(sd["qty"], sd["cost"], sd["side"], pol_at(sd["first"], sd["side"], cfg["stop_pct"]), side_margin(sd, cfg["lev"]))
            if pull and past(sd["side"], px, pull):
                _close(sd, px, 1.0, fee, "liq_stop", t, out, coin, track, gap, sl)
                sd["stops"] += 1
                return
    if cfg["part_tp"] and not sd["half"] and gain >= cfg["part_tp"]:
        _close(sd, px, 0.5, fee, "half", t, out, coin, track, gap, sl)
        sd["half"] = True
        return
    if cfg.get("fixed_tp") and gain >= cfg["tp_target"]:   # B677: the Demo comparison line books at the target like the resting TP order on Delta (paper tracks never set this)
        _close(sd, px, 1.0, fee, "tp", t, out, coin, track, gap, sl)
        sd["tp"] += 1
        return
    if gain >= cfg["tp_target"] and not sd["armed"]:
        sd["armed"], sd["peak"] = True, px
    if sd["armed"]:
        sd["peak"] = max(sd["peak"], px) if long_ else min(sd["peak"], px)
        floor = avgp * (1 + cfg["tp_floor"] / 100) if long_ else avgp * (1 - cfg["tp_floor"] / 100)
        trail = sd["peak"] * (0.997 if long_ else 1.003)
        hit = px <= max(floor, trail) if long_ else px >= min(floor, trail)
        if hit:
            _close(sd, px, 1.0, fee, "tp", t, out, coin, track, gap, sl)
            sd["tp"] += 1
        return
    if sd["n"] < cfg["max_avg"] and not ctx.get("no_new_avg"):
        if ctx.get("trend_against") and sd["n"] >= 3:
            return   # owner's 30 % plan: in a strong trend against this side, stop averaging after average 3
        st = cfg["steps"][min(sd["n"], len(cfg["steps"]) - 1)]
        drop = (1 - px / sd["last"]) * 100 if long_ else (px / sd["last"] - 1) * 100   # B627: 3.3 % below the last fill (same as the card)
        if drop >= st:
            m = cfg["avg"] * (cfg["mult"] ** sd["n"])
            if sd["wallet"] + side_upnl(sd, px) - m > MAINT * (sd["qty"] * px + m * cfg["lev"]):
                _fill(sd, px, m, cfg["lev"], fee, sl)
                sd["n"] += 1


def step_policy(sd, px, t, pol, ctx, out, coin, lohi=(None, None), fee=0.059, gap=False):
    """B704: advance one side under the one hedge policy (paper). Averages sit at fixed % from the first entry; the target is a step
    target from the average price; the stop sits at pol stop % (65 % on hold); spare money of the side is moved into the position so the
    stop always comes before liquidation (like the Demo). Never opens while ctx["may_open"] is False."""
    side = sd["side"]
    sl = ctx.get("slip", 0.0)
    if not sd["qty"]:
        if ctx.get("may_open") and pol.get("on") and t >= sd.get("wait_until", 0):
            if sd["wallet"] < pol["size"] / pol["lev"]:
                return
            _fill(sd, px, pol["size"] / pol["lev"], pol["lev"], fee, sl)
            sd.update(first=px, opened_at=t, n=0, frozen=False, hold=False, warn_at=0, hold_at=0, peak=0.0, rule="new", warn_off=False)
        return
    first = sd["first"] or px
    hold = bool(sd.get("hold"))
    stop = POL_HOLD_STOP if hold else pol["stop"]
    lv = pol_levels(pol)
    # spare money into the position so the stop comes first (the Demo does the same on Delta)
    sp = pol_at(first, side, stop)
    need = max(0.0, pol_loss_at(sd["qty"], sd["cost"], side, sp)) + (MAINT + 0.002) * sd["qty"] * sp
    if need > side_margin(sd, pol["lev"]):
        sd["margin"] = min(max(side_margin(sd, pol["lev"]), need), max(side_margin(sd, pol["lev"]), sd["wallet"]))
    if pol_against(first, side, px) >= stop:   # the stop sits nearer than liquidation, so a price walking there meets the stop first
        _close(sd, px, 1.0, fee, "hold_stop" if hold else "stop", t, out, coin, POLICY_TRACK, gap, sl)
        sd["stops"] += 1
        sd["wait_until"] = t + STOP_PAUSE
        return
    if side_margin(sd, pol["lev"]) + side_upnl(sd, px) <= MAINT * sd["qty"] * px:
        _close(sd, px, 1.0, fee, "liq", t, out, coin, POLICY_TRACK, gap, sl)
        sd["liq"] += 1
        sd["wait_until"] = t + STOP_PAUSE
        return
    # B732: the side's money does not reach the stop - out a little before liquidation, and no average that the money left cannot carry
    pull = liq_stop(sd["qty"], sd["cost"], side, sp, sd["wallet"])
    if pull and past(side, px, pull):
        _close(sd, px, 1.0, fee, "liq_stop", t, out, coin, POLICY_TRACK, gap, sl)
        sd["stops"] += 1
        sd["wait_until"] = t + STOP_PAUSE
        return
    # averages: every level the price has passed (a jump fills several at once, each at this price)
    while not hold and not sd.get("frozen") and sd["n"] < len(lv) and pol_against(first, side, px) >= lv[sd["n"]]:
        if LIQ_STOP_ON and sd["wallet"] - side_margin(sd, pol["lev"]) < pol["size"] / pol["lev"]:
            break
        _fill(sd, px, pol["size"] / pol["lev"], pol["lev"], fee * 0.34, sl)   # resting limit orders pay the maker fee
        sd["n"] += 1
        sd["peak"] = 0.0
    avgp = side_avg(sd)
    tgt = pol_target_pct(pol, sd["n"])
    gain = (px / avgp - 1) * 100 * (1 if side == "L" else -1)
    if gain >= tgt:
        _close(sd, px, 1.0, fee, "tp", t, out, coin, POLICY_TRACK, gap, sl)
        sd["tp"] += 1
        sd["wait_until"] = t
        return
    if pol.get("near_on"):   # optional, OFF by default: book when it came most of the way and turned back
        if gain >= pol["near_frac"] * tgt:
            sd["peak"] = max(sd.get("peak") or 0.0, gain)
        elif sd.get("peak") and sd["peak"] - gain >= pol["near_back"] and gain > 2 * fee:
            _close(sd, px, 1.0, fee, "near", t, out, coin, POLICY_TRACK, gap, sl)
            sd["tp"] += 1
            sd["wait_until"] = t
            return
    if pol.get("warn") and not hold and not sd.get("frozen") and not sd.get("warn_off") and pol_warn_now(side, px, first, lohi[0], lohi[1]):
        sd["frozen"] = True
        sd["warn_at"] = int(t)
        ctx.setdefault("events", []).append("%s %s चेतावनी: %.1f%% उल्टा, 7 दिन का %s टूटा, औसत रुके" % (
            coin, "LONG" if side == "L" else "SHORT", pol_against(first, side, px), "low" if side == "L" else "high"))


def pol_press(sd, what, pol, px, t, fee, out, coin):
    """B704: the owner's press on one side: hold / end_hold / cut / resume. Returns "" or why it was refused."""
    side = sd["side"]
    if not sd["qty"]:
        return "सौदा खुला नहीं"
    if what == "hold":
        if sd.get("hold"):
            return "पहले से होल्ड में"
        need = pol_hold_need(sd["qty"], sd["cost"], sd["first"], side)
        have = sd["wallet"]
        if have + 1e-9 < need:
            return "पैसा कम: चाहिए $%.0f, है $%.0f, कमी $%.0f" % (need, have, need - have)
        sd.update(hold=True, hold_at=int(t), frozen=True)
        return ""
    if what == "end_hold":
        if not sd.get("hold"):
            return "होल्ड में नहीं"
        sd.update(hold=False, hold_at=0)
        return ""
    if what == "resume":
        if sd.get("hold"):
            return "पहले होल्ड ख़त्म करें"
        sd.update(frozen=False, warn_at=0, warn_off=True)   # the owner chose to average again: the warning does not stop this trade again
        return ""
    if what == "cut":
        _close(sd, px, 1.0, fee, "manual", t, out, coin, POLICY_TRACK, False)
        sd["wait_until"] = t + STOP_PAUSE
        return ""
    return "unknown"


def pol_view(sd, pol, px, t):
    """B704: what the phone shows for one side of the new rule"""
    side = sd["side"]
    q = sd["qty"]
    first = sd.get("first") or 0.0
    lv = pol_levels(pol)
    v = {"on": bool(pol.get("on")), "open": bool(q), "n": sd.get("n", 0) if q else 0, "max": len(lv), "hold": bool(sd.get("hold")) if q else False,
         "frozen": bool(sd.get("frozen")) if q else False, "warn_at": sd.get("warn_at") or 0, "hold_at": sd.get("hold_at") or 0,
         "net": round(side_net(sd, px or 0), 2), "pnl": round(sd["pnl"], 2), "tp_n": sd["tp"], "stops": sd["stops"], "cycles": sd["cycles"],
         "wallet": round(sd["wallet"], 2), "stop_pct": POL_HOLD_STOP if (q and sd.get("hold")) else pol["stop"]}
    if q and first:
        avgp = side_avg(sd)
        tgt = pol_target_pct(pol, sd["n"])
        stop = v["stop_pct"]
        v.update(avg=round(avgp, 6), first=first, qty=round(q, 8), upnl=round(side_upnl(sd, px or 0), 2), tgt_pct=tgt,
                 tp=round(pol_target_price(avgp, side, tgt), 6), stop=round(pol_at(first, side, stop), 6),
                 against=round(pol_against(first, side, px), 2) if px else None,
                 stop_loss=round(pol_loss_at(q, sd["cost"], side, pol_at(first, side, stop)), 2),
                 next=round(pol_at(first, side, lv[sd["n"]]), 6) if (sd["n"] < len(lv) and not v["frozen"]) else None,
                 hold_need=round(pol_hold_need(q, sd["cost"], first, side), 2),
                 days_hold=round((t - sd["hold_at"]) / 86400, 1) if sd.get("hold_at") else None)
        lq = liq_price(sd, lev=pol["lev"])
        v["liq"] = round(lq, 6) if lq else None
        pull = liq_stop(q, sd["cost"], side, pol_at(first, side, stop), sd["wallet"])
        if pull:   # B732: the money does not reach the range's stop
            v["pull"] = v["stop"] = round(pull, 6)
        v["margin"], v["lev"] = round(side_margin(sd, pol["lev"]), 2), pol["lev"]   # B713: the capital account counts this trade too
    if px:
        v["full_need"], _n = pol_full_need(pol, first or px, side)
        v["full_need"] = round(v["full_need"], 2)
    v["line"] = pol_next_line(side, v, pol, px)
    return v


def track_cfg(settings, track, coin=None, side="L"):
    if track == FILTER_TRACK:   # B630: one entry, no averages; stop / target come from ATR (step_filter)
        fb = (settings.get("coin_fb") or {}).get(coin) or FB
        cfg = dict(settings["presets"]["anmol"], base=fb["base"], lev=fb["lev"], max_avg=0, guard=False, part_tp=0)
        cfg.update(stop_pct=0, fee_pct=settings["fee_pct"], wallet_side=settings["wallet_side"], filter=True)
        return cfg
    cc = (settings.get("coin_cfg") or {}).get(coin)
    if cc and cc.get("track") == track:   # B637: the coin's own bot - its own numbers on its chosen ladder; B638: per side
        one = cc.get(side) if isinstance(cc.get(side), dict) else cc
        cfg = {k: one[k] for k in COIN_KEYS}
        cfg["steps"] = list(one["steps"])
        cfg.update(stop_pct=one["stop_pct"], fee_pct=settings["fee_pct"], wallet_side=settings["wallet_side"], mine=True, on_coin=bool(one.get("on", True)))
        return cfg
    preset, stop = track.split("_")
    cfg = dict(settings["presets"][preset])
    cfg["stop_pct"] = settings["stop_pct"] if stop == "stop" else 0
    if stop == "guard":
        cfg["guard"] = True   # B625: same preset, but the filters may hold averaging / double the winning side
    cfg["fee_pct"] = settings["fee_pct"]
    cfg["wallet_side"] = settings["wallet_side"]
    return cfg


def side_margin(sd, lev=15):
    """B638: isolated margin of the open position; positions from before B638 get avg x qty / leverage."""
    if not sd["qty"]:
        return 0.0
    m = sd.get("margin") or 0.0
    return m if m > 0 else side_avg(sd) * sd["qty"] / max(1.0, float(lev or 15))


def liq_price(sd, maint=MAINT, lev=15):
    """B638: price where this position's own (isolated) margin + running P&L falls to maintenance - like Delta isolated margin."""
    q, w, a = sd["qty"], side_margin(sd, lev), side_avg(sd)
    if not q:
        return None
    p = (a * q - w) / ((1 - maint) * q) if sd["side"] == "L" else (w + a * q) / ((1 + maint) * q)
    return p if p > 0 else None


def roll_h1(h1, m1, loaded_to=0):
    """B700: the hours carried on from the 1-minute bars since the last download, so the running hour is always the real running hour and the one
    before it has its real close. An hour that was still running at the download keeps no volume (it was only a part of it)."""
    out = [b if int(b[0]) + 3600 <= loaded_to or len(b) < 6 else b[:5] for b in h1]
    if not out:
        return out
    last = int(out[-1][0])
    hours = {}
    for b in m1:
        k = int(b[0]) - int(b[0]) % 3600
        if k < last or k + 3600 <= loaded_to:
            continue
        g = hours.get(k)
        if g is None:
            hours[k] = [k, b[1], b[2], b[3], b[4]]
        else:
            g[2], g[3], g[4] = max(g[2], b[2]), min(g[3], b[3]), b[4]
    if last in hours:
        a, g = out[-1], hours.pop(last)
        out[-1] = [last, a[1], max(a[2], g[2]), min(a[3], g[3]), g[4]]
    return out + [hours[k] for k in sorted(hours)]


def h4_bars(h1, now):
    """B693: 4-hour bars [t, o, h, l, c] from 1-hour bars; only bars that have closed and hold all four hours"""
    cur = int(now) - int(now) % 14400
    out = {}
    for b in h1 or []:
        k = int(b[0]) - int(b[0]) % 14400
        if k >= cur:
            continue
        g = out.setdefault(k, [k, float(b[1]), float(b[2]), float(b[3]), float(b[4]), 0, int(b[0])])
        g[2], g[3] = max(g[2], float(b[2])), min(g[3], float(b[3]))
        if int(b[0]) >= g[6]:
            g[4], g[6] = float(b[4]), int(b[0])
        if int(b[0]) <= k:
            g[1] = float(b[1])
        g[5] += 1
    return [v[:5] for k, v in sorted(out.items()) if v[5] >= 4]


def side_net(sd, px):
    """B627: true net of one side = wallet + running P&L - money put in; every fee, funding and slippage is already inside."""
    return sd["wallet"] + side_upnl(sd, px) - sd.get("dep", sd["wallet"])


def ladder_need(cfg, move):
    """B625: wallet one side needs so a straight move of `move` % from the first entry, with every average that fits filled, does not
    liquidate (loss + maintenance). Pure % maths - the same for every coin and price. Also the averages it fills."""
    lev, last, n = cfg["lev"], 100.0, 0
    qty, cost = cfg["base"] * lev / 100.0, cfg["base"] * lev
    while n < cfg["max_avg"]:
        nxt = last * (1 - cfg["steps"][min(n, len(cfg["steps"]) - 1)] / 100)
        if 100 - nxt > move + 1e-9:
            break
        m = cfg["avg"] * cfg["mult"] ** n
        qty += m * lev / nxt
        cost += m * lev
        last, n = nxt, n + 1
    p = 100 - move
    return round(cost - qty * p + MAINT * qty * p, 1), n


def ladder_levels(cfg, side, first):
    """Prices where each average triggers (if price walks straight there), plus the +-25 / +-35 % marks from the first entry."""
    out, last = [], first
    sgn = -1 if side == "L" else 1
    for n in range(cfg["max_avg"]):
        st = cfg["steps"][min(n, len(cfg["steps"]) - 1)]
        last = last * (1 + sgn * st / 100)
        out.append(round(last, 6))
    return out, {"25": round(first * (1 + sgn * 0.25), 6), "35": round(first * (1 + sgn * 0.35), 6)}


def ctx_for(settings, cfg, side, ln, t_ist, coin):
    """What this side may do now. ln = (lean, conf, strong)."""
    mode = settings["mode"]
    allowed = mode == "hedge" or (mode == "long" and side == "L") or (mode == "short" and side == "S")
    on = cfg["on_coin"] if "on_coin" in cfg else settings["coins"].get(coin, True)
    may_open = settings["running"] and on and allowed
    against = bool(ln and ln[2] and ((ln[0] == "UP" and side == "S") or (ln[0] == "DOWN" and side == "L")))
    withit = bool(ln and ln[2] and ((ln[0] == "UP" and side == "L") or (ln[0] == "DOWN" and side == "S")))
    ctx = {"may_open": may_open, "trend_against": cfg["guard"] and against, "double_base": cfg["guard"] and withit}
    if cfg["guard"]:
        hm = t_ist.hour * 100 + t_ist.minute
        if 1900 <= hm < 2130:
            ctx["no_new_avg"] = True   # US open: wait with new averages
        wk = t_ist.weekday()
        if coin in METALS and (wk == 6 or (wk == 5 and hm >= 330) or (wk == 0 and hm < 330)):
            ctx["may_open"] = False   # gold/silver: the real market is shut at the weekend
    return ctx




# ---------------------------------------------------------------- B704: one hedge policy for every coin (owner 26 Dec), pure maths
# B704 (owner 26 Dec "हाँ, ये पूरे क्रिप्टो के लिए बनेगा ... एडिटिंग तो हर कॉइन के लिए अलग अलग"): ONE hedge policy for every coin.
# 
# The rule (owner's 4 + 3, numbers from bot-king/crypto-policy-study-2026-12-26.md):
#   * LONG and SHORT together, equal orders (same dollar size), 10x.
#   * averages: 4 by 5 % against (default 1.5 / 3 / 4 / 5 %), then 3 more in every further 5 % (+1.25 / +2.5 / +3.75), up to the stop band.
#   * target per step, from the average price: 1.6 % up to 4 averages, 1.3 to 7, 1.0 to 10, 0.8 to 13, 0.6 after.
#   * warning: 10 % or more against and the 7-day low (LONG) / high (SHORT) broken -> no more averages (the owner is told).
#   * stop at X % from the first entry (SOL 25, others 30).
#   * Hold (only on the owner's press): no more averages, stop 65 %, then wait. Only when the money for a 65 % move is there.
#   * near-target exit (owner 26 Dec 12:13): optional, OFF by default (the study found it costs more than it saves).
# Pure maths, no I/O; used by the paper engine (crypto_engine) and the Demo (delta_demo). Every switch starts OFF.
POL_BANDS = [b + x for b in (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60) for x in (1.25, 2.5, 3.75)]
POL_TP_STEPS = (4, 7, 10, 13)          # a target step ends at this many averages
POL_HOLD_STOP = 65.0
POL_WARN_AT = 10.0                     # % against before the 7-day warning is looked at
POL_SIZE = {"SOL": 59.0, "BTC": 50.0, "ETH": 32.0, "GOLD": 50.0, "SILVER": 50.0}   # dollar size of one order (Delta's smallest: 1 SOL, 0.001 BTC, 0.01 ETH)
POL_STOP = {"SOL": 25.0}               # others 30
POL_BASE = {"on": False, "lev": 10, "tp": [1.6, 1.3, 1.0, 0.8, 0.6], "first4": [1.5, 3.0, 4.0, 5.0], "stop": 30.0, "warn": True,
        "near_on": False, "near_frac": 0.9, "near_back": 0.3}


def pol_defaults(coin):
    d = dict(POL_BASE, tp=list(POL_BASE["tp"]), first4=list(POL_BASE["first4"]))
    d["size"] = POL_SIZE.get(coin, 50.0)
    d["stop"] = POL_STOP.get(coin, POL_BASE["stop"])
    return d


def pol_clean_side(p, coin):
    """one side's numbers; anything odd falls back to the default (never raises). The switch starts OFF."""
    p = p if isinstance(p, dict) else {}
    d = pol_defaults(coin)
    out = {"on": bool(p.get("on", False))}
    out["lev"] = int(_num(p.get("lev"), 1, 25, d["lev"]))
    out["size"] = _num(p.get("size"), 1, 100000, d["size"])
    out["stop"] = _num(p.get("stop"), 5, 60, d["stop"])
    tp = p.get("tp") if isinstance(p.get("tp"), list) else d["tp"]
    tp = [_num(x, 0.2, 10, None) for x in tp][:5]
    out["tp"] = tp if len(tp) == 5 and None not in tp else list(d["tp"])
    f4 = p.get("first4") if isinstance(p.get("first4"), list) else d["first4"]
    f4 = [_num(x, 0.2, 5, None) for x in f4][:4]
    ok = len(f4) == 4 and None not in f4 and all(a < b for a, b in zip(f4, f4[1:]))
    out["first4"] = f4 if ok else list(d["first4"])
    out["warn"] = bool(p.get("warn", d["warn"]))
    out["near_on"] = bool(p.get("near_on", False))
    out["near_frac"] = _num(p.get("near_frac"), 0.5, 0.99, d["near_frac"])
    out["near_back"] = _num(p.get("near_back"), 0.05, 2, d["near_back"])
    return out


def clean_policy(p, coins):
    p = p if isinstance(p, dict) else {}
    return {c: {s: pol_clean_side((p.get(c) or {}).get(s) if isinstance(p.get(c), dict) else None, c) for s in ("L", "S")} for c in coins}


def pol_levels(pol, stop=None):
    """% against (from the first entry) where each average sits, inside the stop band"""
    st = pol["stop"] if stop is None else stop
    return [x for x in list(pol["first4"]) + POL_BANDS if x < st]


def pol_tstep(n):
    for i, k in enumerate(POL_TP_STEPS):
        if n <= k:
            return i
    return len(POL_TP_STEPS)


def pol_target_pct(pol, n):
    return pol["tp"][pol_tstep(n)]


def pol_at(first, side, pct):
    return first * (1 - pct / 100.0) if side == "L" else first * (1 + pct / 100.0)


def pol_against(first, side, px):
    return (1 - px / first) * 100.0 if side == "L" else (px / first - 1) * 100.0


def pol_target_price(avg, side, pct):
    return avg * (1 + pct / 100.0) if side == "L" else avg * (1 - pct / 100.0)


def pol_loss_at(qty, cost, side, px):
    """money lost if the whole position closes at px (positive = loss)"""
    return (cost - qty * px) if side == "L" else (qty * px - cost)


def pol_hold_need(qty, cost, first, side):
    """money one side needs so a 65 % move from the first entry, with no more averages, does not liquidate (loss + maintenance)"""
    p = pol_at(first, side, POL_HOLD_STOP)
    return max(0.0, pol_loss_at(qty, cost, side, p)) + MAINT * qty * p


def pol_full_need(pol, first, side):
    """money one side needs with every average of the band filled and the stop hit: margin + loss (what resting orders and a Cross account take)"""
    lv = pol_levels(pol)
    qty, cost = pol["size"] / first, pol["size"]
    for x in lv:
        p = pol_at(first, side, x)
        qty += pol["size"] / p
        cost += pol["size"]
    sp = pol_at(first, side, pol["stop"])
    return cost / pol["lev"] + max(0.0, pol_loss_at(qty, cost, side, sp)), len(lv)


def pol_week_lohi(h1, now):
    """7-day low and high from finished hourly bars before the running hour (None while fewer than 7 days are known)"""
    cur = int(now) - int(now) % 3600
    bars = [b for b in (h1 or []) if int(b[0]) < cur][-168:]
    if len(bars) < 168:
        return None, None
    return min(float(b[3]) for b in bars), max(float(b[2]) for b in bars)


def pol_warn_now(side, px, first, lo7, hi7):
    if not first or pol_against(first, side, px) < POL_WARN_AT:
        return False
    if side == "L":
        return lo7 is not None and px < lo7
    return hi7 is not None and px > hi7


def pol_next_line(side, pos, pol, px):
    """one plain line: what happens next on this side"""
    if not pos.get("qty"):
        return "नया सौदा अगली चाल पर खुलेगा" if pol.get("on") else "नया नियम बंद है"
    if pos.get("hold"):
        return "होल्ड: TP %s पर बंद, या स्टॉप 65%% पर" % _pol_p(pos.get("tp"))
    if pos.get("frozen"):
        return "औसत रुके: TP %s पर बंद, या स्टॉप %s%% पर" % (_pol_p(pos.get("tp")), _pol_f(pol["stop"]))
    if pos.get("next"):
        return "अगला औसत %s पर, TP %s" % (_pol_p(pos.get("next")), _pol_p(pos.get("tp")))
    return "सारे औसत भरे: TP %s, या स्टॉप %s%%" % (_pol_p(pos.get("tp")), _pol_f(pol["stop"]))


def _pol_p(v):
    if not v:
        return "—"
    return ("$%.2f" % v) if v >= 1 else ("$%.4f" % v)


def _pol_f(v):
    return ("%g" % v)


# ---------------------------------------------------------------- B732: money against liquidation, and the stop that always comes first
# B732 (owner 31 Dec 12:26 "डैशबोर्ड पर वार्निंग ... इस अकाउंट में इतना पैसा ट्रांसफ़र करें", 12:35 "ठीक है, नियम के साथ बनाइए"; figures bot-king/crypto-liq-money-2026-12-31.md):
#   * the warning: how much money a side has, how much its whole range needs, how far against it that money lasts, and what to add;
#   * the rule: a side whose money does not reach its own stop is cut at a nearer stop, a little before liquidation, and takes no more averages.
# Only tells and cuts: nothing here moves money between accounts, and more money puts liquidation off, it does not make the loss at the stop smaller.
LIQ_STOP_ON = os.environ.get("BOTKING_LIQSTOP", "1") != "0"
LIQ_FEE = 0.00059        # taker fee with tax, to close
LIQ_ROOM = 0.01          # the nearer stop stands where 1 % of the position's value is still left above maintenance (a fast price slips past a stop)
FUND_NEAR, FUND_RED = 10.0, 5.0   # % of move left to liquidation: yellow, red
FUND_STEPS = (5, 10, 15, 20, 25, 30, 35)
FUND_CV = {"BTC": 0.001, "ETH": 0.01, "SOL": 1.0, "GOLD": 0.001, "SILVER": 0.1}   # one contract on Delta


def money_at(qty, cost, side, px):
    """money the position must hold so that it still stands at px: the loss there, maintenance and the fee to close"""
    return pol_loss_at(qty, cost, side, px) + (MAINT + LIQ_FEE) * qty * px


def money_ends(qty, cost, side, money, room=0.0):
    """the price where `money` is used up but for maintenance, the closing fee and `room` (a share of the position's value); None = never"""
    k = MAINT + LIQ_FEE + room
    p = (cost - money) / (qty * (1 - k)) if side == "L" else (cost + money) / (qty * (1 + k))
    return p if p > 0 else None


def liq_stop(qty, cost, side, want, money):
    """None while the money reaches the wanted stop; else the nearer stop, a little before liquidation"""
    if not LIQ_STOP_ON or not qty or money_at(qty, cost, side, want) <= money:
        return None
    p = money_ends(qty, cost, side, money, LIQ_ROOM)
    return None if p is None or (p <= want if side == "L" else p >= want) else p


def past(side, px, at):
    return px <= at if side == "L" else px >= at


def fund_cover(qty, cost, side, first, stop, lev, money, levels=()):
    """how many % against the first entry the money lasts (at most the stop), averages filling on the way as long as the bot would place them:
    an average goes in only from money that is not already held in the position up to its stop. levels = [(%, quantity), ...] still to come."""
    sp = pol_at(first, side, stop)
    for x, dq in list(levels) + [(stop, 0.0)]:
        p = money_ends(qty, cost, side, money) if qty else None
        at = pol_against(first, side, p) if p else 1e9
        if at < x:
            return round(max(0.0, at), 1)
        m = dq * pol_at(first, side, x) / lev
        if dq and money - max(cost / lev, min(money, money_at(qty, cost, side, sp))) >= m:
            qty, cost = qty + dq, cost + m * lev
    return float(stop)


def fund_need(pol, first, side, cv=0.0):
    """money one side needs with every average of its range filled and the price at the stop (the Demo page's "चाहिए": Delta's whole contracts, fees in)"""
    qty = cost = fee = 0.0
    sp = pol_at(first, side, pol["stop"])
    for i, x in enumerate([0.0] + pol_levels(pol)):
        p = pol_at(first, side, x)
        q = max(1, int(round(pol["size"] / (p * cv)))) * cv if cv else pol["size"] / p
        qty, cost, fee = qty + q, cost + q * p, fee + q * p * (0.0005 if i == 0 else 0.0002)
    return max(cost / pol["lev"], pol_loss_at(qty, cost, side, sp) + qty * sp * (0.0005 + MAINT) + fee)


def fund_row(book, coin, side, have, need, stop, cover=None, now=None, liq=None, pull=None, px=None):
    """one side for the warning. lv: 0 = the money is there, 1 = short, 2 = liquidation within 10 % of move, 3 = within 5 %"""
    short = max(0.0, need - have)
    r = {"b": book, "c": coin, "s": side, "op": 1 if now is not None else 0, "have": round(have, 2), "need": round(need, 2), "short": round(short, 2) if short > 0.5 else 0, "stop": stop, "lv": 0}
    if now is not None:
        r.update(now=round(now, 1), cover=cover, left=round(max(0.0, cover - now), 1))
    if r["short"]:
        r["lv"] = 1 if now is None or r["left"] > FUND_NEAR else 2 if r["left"] > FUND_RED else 3
        r["add"] = int(math.ceil(short / 5.0) * 5)
    if liq:
        r["liq"] = round(liq, 6)
    if pull:
        r["pull"] = round(pull, 6)
    if px:
        r["px"] = px
    return r


def fund_levels(pol, n, first, side):
    return [(x, pol["size"] / pol_at(first, side, x)) for x in pol_levels(pol)[n:]]


def paper_funds(eng):
    """the paper sides for the warning: the coin's own old ladder (only the money inside the trade counts, like Delta's isolated margin) and the new rule (its whole wallet)"""
    out = []
    for c in COINS:
        px = (eng.tick.get(c) or {}).get("px")
        if not px:
            continue
        cc = (eng.settings.get("coin_cfg") or {}).get(c, {})
        tr = cc.get("track", eng.settings["main_track"])
        for s in ("L", "S"):
            sd = eng.sides.get("%s|%s|%s" % (tr, c, s))
            cfg = track_cfg(eng.settings, tr, c, s)
            if sd and sd["qty"] and sd["first"] and cfg.get("stop_pct") and cfg.get("mine"):
                q, cost, m, want = sd["qty"], sd["cost"], side_margin(sd, cfg["lev"]), pol_at(sd["first"], s, cfg["stop_pct"])
                out.append(fund_row("old", c, s, m, money_at(q, cost, s, want), cfg["stop_pct"], fund_cover(q, cost, s, sd["first"], cfg["stop_pct"], cfg["lev"], m),
                                    pol_against(sd["first"], s, px), money_ends(q, cost, s, m), liq_stop(q, cost, s, want, m), px))
            pol, sd = eng.settings["policy"][c][s], eng.sides["%s|%s|%s" % (POLICY_TRACK, c, s)]
            if sd["qty"] and sd["first"]:
                stop = POL_HOLD_STOP if sd.get("hold") else pol["stop"]
                more = [] if sd.get("hold") or sd.get("frozen") else fund_levels(pol, sd["n"], sd["first"], s)
                q, cost, m = sd["qty"], sd["cost"], sd["wallet"]
                need = max(money_at(q, cost, s, pol_at(sd["first"], s, stop)), 0.0 if not more else fund_need(pol, sd["first"], s))
                out.append(fund_row("new", c, s, m, need, stop, fund_cover(q, cost, s, sd["first"], stop, pol["lev"], m, more), pol_against(sd["first"], s, px),
                                    money_ends(q, cost, s, m), liq_stop(q, cost, s, pol_at(sd["first"], s, stop), m), px))
            elif pol.get("on"):
                out.append(fund_row("new", c, s, sd["wallet"], fund_need(pol, px, s), pol["stop"], px=px))
    return out


def fund_table(eng):
    """for the page behind the warning: money per coin and side at 5 to 35 % against, on that coin's own settings of the new rule; worked out again only when a price moved 1 % or a setting changed"""
    old, out = getattr(eng, "_fund_tab", None) or {}, {}
    for c in COINS:
        px = (eng.tick.get(c) or {}).get("px")
        if not px:
            continue
        pols = eng.settings["policy"][c]
        sig = json.dumps(pols, sort_keys=True)
        k = old.get(c)
        if not (k and k["sig"] == sig and abs(px / k["px"] - 1) < 0.01):
            k = {"sig": sig, "px": px, "v": {"stop": [pols["L"]["stop"], pols["S"]["stop"]], "lev": pols["L"]["lev"], "n": [len(pol_levels(pols["L"], x)) for x in FUND_STEPS],
                                             "L": [int(round(fund_need(dict(pols["L"], stop=x), px, "L", FUND_CV.get(c, 0)))) for x in FUND_STEPS],
                                             "S": [int(round(fund_need(dict(pols["S"], stop=x), px, "S", FUND_CV.get(c, 0)))) for x in FUND_STEPS]}}
        old[c] = k
        out[c] = k["v"]
    eng._fund_tab = old
    return out


# ---------------------------------------------------------------- the service
def walk(seq, step_pct=0.05):
    out = [seq[0]]
    for a, b in zip(seq[:-1], seq[1:]):
        n = max(1, int(abs(b / a - 1) * 100 / step_pct + 0.999)) if a else 1
        out.extend(a + (b - a) * i / n for i in range(1, n + 1))
    return out


# ---------------------------------------------------------------- B707: gold's own rule (RECORD ONLY, study bot-king/gold-rsi-study-2026-12-26, sketch A)
# Direction = the 200-hour average (EMA), 15-minute RSI(14, Wilder) only for the moment: above the average LONG when RSI was under `lo` and
# comes back over it, below the average SHORT when RSI was over `hi` and comes back under it. Works on Delta's own finished 15-minute candles
# only, so a restart or an outage gives the same record as no outage. One trade at a time, 5 days at most, no order code.
GR_BAR = 900
GR_K = 2.0 / 801                  # EMA of 200 hours on 15-minute closes (as in the study)
GR_KH = 1 - (1 - GR_K) ** 4       # the same average fed with hourly closes (start value only)
GR_BARS = 480                     # 5 days
GR_COST = 0.14                    # % a round trip: 2 x (0.05 fee + 0.02 slippage), as in the study
GR_SEED = 400                     # 15-minute candles read once at the very start; the average's start value comes from the hours already in memory
GR_WAIT = {"up_low": "RSI %g के नीचे जाए, फिर वापस %g के ऊपर आए, तब LONG", "up_back": "RSI %g के नीचे है, वापस %g के ऊपर आते ही LONG",
           "dn_high": "RSI %g के ऊपर जाए, फिर वापस %g के नीचे आए, तब SHORT", "dn_back": "RSI %g के ऊपर है, वापस %g के नीचे आते ही SHORT"}


def gr_clean(p):
    p = p if isinstance(p, dict) else {}
    d = GOLD_RULE
    return {"on": bool(p.get("on", d["on"])), "size": _num(p.get("size"), 1, 100000, d["size"]), "stop": _num(p.get("stop"), 0.3, 10, d["stop"]),
            "tgt": _num(p.get("tgt"), 0.3, 20, d["tgt"]), "lo": _num(p.get("lo"), 5, 45, d["lo"]), "hi": _num(p.get("hi"), 55, 95, d["hi"])}


def gr_seed(h1, bars):
    """a fresh start: the average from the finished hours before the first 15-minute candle, then nothing yet for RSI"""
    old = [b for b in h1 or [] if int(b[0]) + 3600 <= bars[0][0]] if bars else []
    if len(old) < 300:
        return None
    e = old[0][4]
    for b in old[1:]:
        e = b[4] * GR_KH + e * (1 - GR_KH)
    return {"t": int(bars[0][0]) - GR_BAR, "c": old[-1][4], "ema": e, "n": 0, "ag": 0.0, "al": 0.0, "rsi": 50.0, "prev": 50.0, "pos": None, "miss": 0}


def gr_bar(g, b, cfg, may_open=True):
    """one finished 15-minute candle [t,o,h,l,c] -> list of events ("close" / "open"); g is changed in place"""
    t, o, h, lo, c = int(b[0]), b[1], b[2], b[3], b[4]
    out, po = [], g.get("pos")
    if t <= g["t"]:
        return out
    g["miss"] = g.get("miss", 0) + max(0, (t - g["t"]) // GR_BAR - 1)
    shut = False
    if po:
        k = 1 if po["side"] == "L" else -1
        fav, bad = (h, lo) if k > 0 else (lo, h)
        px = why = None
        if (bad - po["stop"]) * k <= 0:   # stop first when both are in one candle; a candle that opens past the stop fills at its open
            px, why = (o if (o - po["stop"]) * k < 0 else po["stop"]), "stop"
        elif (fav - po["tgt"]) * k >= 0:
            px, why = po["tgt"], "tp"
        elif (t - po["bar"]) // GR_BAR >= GR_BARS:
            px, why = c, "time"
        po["best"] = max(po["best"], round((fav / po["px"] - 1) * 100 * k, 3))
        po["worst"] = min(po["worst"], round((bad / po["px"] - 1) * 100 * k, 3))
        if px is not None:
            gross = (px / po["px"] - 1) * 100 * k
            net = gross - po["cost"]
            out.append(dict({x: po[x] for x in ("id", "side", "px", "stop", "tgt", "size", "cost", "best", "worst")}, kind="close", t0=po["t"], t=t + GR_BAR,
                            exit=round(px, 4), why=why, gross=round(gross, 4), net=round(net, 4), pnl=round(net * po["size"] / 100, 4)))
            g["pos"], shut = None, True
    ch = c - g["c"]
    up, dn = max(ch, 0.0), max(-ch, 0.0)
    g["n"] += 1
    if g["n"] <= 14:   # Wilder: the first value is the plain mean of 14 changes
        g["ag"] += up / 14
        g["al"] += dn / 14
    else:
        g["ag"], g["al"] = (g["ag"] * 13 + up) / 14, (g["al"] * 13 + dn) / 14
    g["prev"] = g["rsi"]
    if g["n"] > 14:
        g["rsi"] = 100 - 100 / (1 + g["ag"] / g["al"]) if g["al"] > 0 else (100.0 if g["ag"] > 0 else 50.0)
    g["ema"] = c * GR_K + g["ema"] * (1 - GR_K)
    g["t"], g["c"] = t, c
    if g.get("pos") or shut or not (may_open and cfg["on"]):
        return out
    side = "L" if c > g["ema"] and g["prev"] < cfg["lo"] <= g["rsi"] else ("S" if c <= g["ema"] and g["prev"] > cfg["hi"] >= g["rsi"] else None)
    if side:
        k = 1 if side == "L" else -1
        g["pos"] = {"id": "%s%d" % (side, t + GR_BAR), "side": side, "bar": t, "t": t + GR_BAR, "px": c, "stop": round(c * (1 - k * cfg["stop"] / 100), 4),
                    "tgt": round(c * (1 + k * cfg["tgt"] / 100), 4), "size": cfg["size"], "cost": GR_COST, "best": 0.0, "worst": 0.0}
        out.append(dict({x: g["pos"][x] for x in ("id", "side", "t", "px", "stop", "tgt", "size", "cost")}, kind="open", rsi=round(g["rsi"], 2),
                        prev=round(g["prev"], 2), ema=round(g["ema"], 4), rule={x: cfg[x] for x in ("stop", "tgt", "lo", "hi")}))
    return out


def gr_rows(path):
    """the record file read once at start: closed trades and every id already written (the file is the truth, it is never rewritten)"""
    closed, ids = [], set()
    try:
        with open(path, encoding="utf-8") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                    ids.add((r["kind"], r["id"]))
                    if r["kind"] == "close":
                        closed.append({x: r.get(x) for x in ("id", "side", "t0", "px", "t", "exit", "why", "net", "pnl")})
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        pass
    return closed, ids


def gr_view(g, closed, cfg, px, t, since, err=""):
    """what the phone's gold part shows"""
    n = len(closed)
    out = {"cfg": cfg, "since": since, "err": err, "ready": bool(g and g["n"] >= 100), "next": (int(t) // GR_BAR + 1) * GR_BAR,
           "tot": {"n": n, "win": sum(1 for r in closed if (r["pnl"] or 0) > 0), "net": round(sum(r["pnl"] or 0 for r in closed), 2),
                   "worst": round(min(r["pnl"] or 0 for r in closed), 2) if n else None, "tp": sum(1 for r in closed if r["why"] == "tp"),
                   "stops": sum(1 for r in closed if r["why"] == "stop"), "time": sum(1 for r in closed if r["why"] == "time")},
           "recent": closed[-10:]}
    if not g:
        return out
    up = g["c"] > g["ema"]
    w = ("up_back" if g["rsi"] < cfg["lo"] else "up_low") if up else ("dn_back" if g["rsi"] > cfg["hi"] else "dn_high")
    lv = cfg["lo"] if up else cfg["hi"]
    out.update(dir="UP" if up else "DOWN", ema=round(g["ema"], 2), rsi=round(g["rsi"], 1), bar=g["t"] + GR_BAR, wait=w, wait_text=GR_WAIT[w] % (lv, lv), miss=g.get("miss", 0))
    po = g.get("pos")
    if po:
        k = 1 if po["side"] == "L" else -1
        net = (px / po["px"] - 1) * 100 * k - po["cost"] if px else None
        out["pos"] = dict({x: po[x] for x in ("side", "t", "px", "stop", "tgt", "size", "best", "worst")}, end=po["bar"] + (GR_BARS + 1) * GR_BAR,
                          net=round(net, 3) if net is not None else None, pnl=round(net * po["size"] / 100, 2) if net is not None else None)
    return out


# ---------------------------------------------------------------- B708: "शनिवार-रविवार" (owner 26 Dec "हाँ, पेपर पर बनाओ"): a hand tool, PAPER ONLY
# Own book (weekend-trades.jsonl, append only; weekend.json), own total and report line. It never touches the hedge book, a wallet, a daily
# limit or the Demo, and it has no order code. The owner presses खोलें inside the window (Sat 00:00 to Mon 00:00 IST); stop and target are
# watched here on the same prices as the paper hedge; whatever is open closes at Sun 23:55 IST (late = at the first price after, marked).
# Beside it a record-only line does what the study's one lasting rule would do (side by the 200-hour average, Sat 09:00, target 1.5, stop 3).
WK_COINS = ("BTC", "ETH", "SOL")   # gold lost every time in the study (it does not move at the weekend)
WK_TGT, WK_STOP, WK_SIZE = (1.0, 1.5), (2.0, 2.5, 3.0), (10.0, 1000.0)
WK_IN, WK_TP, WK_MK = 0.07, 0.02, 0.08   # % as in the study: entry taker 0.05 + slippage 0.02; target maker 0.02; stop / Sunday / hand cut taker 0.05 + slippage 0.03
WK_RULE = {"tgt": 1.5, "stop": 3.0, "size": 100.0, "at": 9 * 3600, "late": 1800}   # the study's rule; opens up to 30 min after Sat 09:00, else "missed"
WK_SHUT = 47 * 3600 + 55 * 60      # Sat 00:00 + 47 h 55 min = Sun 23:55 IST
WK_LATE = 120                      # closed more than 2 minutes after 23:55 = late (server or prices were away)


def wk_clean(p):
    p = p if isinstance(p, dict) else {}
    return {"on": bool(p.get("on", False))}   # the main switch starts OFF


def wk_bounds(t):
    """(Sat 00:00, Sun 23:55, Mon 00:00) IST of the weekend t is in, else of the next one"""
    d = (int(t) + 19800) // 86400
    wd = (d + 3) % 7   # 0 = Monday (1 Jan 1970 was a Thursday)
    sat = d - (wd - 5) if wd >= 5 else d + (5 - wd)
    s0 = sat * 86400 - 19800
    return s0, s0 + WK_SHUT, s0 + 2 * 86400


def wk_ma(h1, t, n=200):
    """the 200-hour average of closes, finished hours only (as in the study); None while fewer are known"""
    fin = [b[4] for b in h1 or [] if int(b[0]) + 3600 <= t]
    return sum(fin[-n:]) / n if len(fin) >= n else None


def wk_money(tgt, stop, size):
    """win at the target and loss at the stop after fees ($), and how often the target must come to break even (%)"""
    win, loss = size * (tgt - WK_IN - WK_TP) / 100, size * (stop + WK_IN + WK_MK) / 100
    return round(win, 2), round(loss, 2), round(100 * loss / (win + loss))


def wk_parse(side, what):
    """the phone's press: side H/L/S + "open:<tgt>:<stop>:<size>:<key>", or side L/S/A + "cut" """
    if what == "cut":
        if side not in ("L", "S", "A"):
            raise ValueError("bad press")
        return {"what": "cut"}
    p = str(what or "").split(":")
    if len(p) != 5 or p[0] != "open" or side not in ("H", "L", "S"):
        raise ValueError("bad press")
    try:
        tgt, stop, size = float(p[1]), float(p[2]), float(p[3])
    except ValueError:
        raise ValueError("bad press") from None
    if tgt not in WK_TGT or stop not in WK_STOP or not WK_SIZE[0] <= size <= WK_SIZE[1] or not p[4].isalnum() or len(p[4]) > 24:
        raise ValueError("bad press")
    return {"what": "open", "tgt": tgt, "stop": stop, "size": round(size, 2), "k": p[4]}


def wk_new(coin, side, px, t, tgt, stop, size, kind, s0):
    k = 1 if side == "L" else -1
    return {"id": "%s%s%s%d" % ("R" if kind == "rule" else "H", coin, side, int(t)), "coin": coin, "side": side, "kind": kind, "wk": s0, "t": int(t),
            "px": px, "tgt": round(px * (1 + k * tgt / 100), 6), "stop": round(px * (1 - k * stop / 100), 6), "tgt_pct": tgt, "stop_pct": stop,
            "size": size, "fund": 0.0, "best": 0.0, "worst": 0.0}


def wk_pnl(po, px, why="mk"):
    """net % and $ if it closed at px now (fees of that exit, funding paid so far)"""
    k = 1 if po["side"] == "L" else -1
    net = (px / po["px"] - 1) * 100 * k - WK_IN - (WK_TP if why == "tp" else WK_MK)
    return net, net * po["size"] / 100 + po.get("fund", 0.0)


def wk_check(po, px, t):
    """None, or (exit price, why) for one price: past the stop = closed at that price in full (a jump counts whole); the target = at the target"""
    k = 1 if po["side"] == "L" else -1
    mv = (px / po["px"] - 1) * 100 * k
    po["best"], po["worst"] = max(po["best"], round(mv, 3)), min(po["worst"], round(mv, 3))
    if t >= po["wk"] + WK_SHUT:
        return px, "sun"
    if (px - po["stop"]) * k <= 0:
        return px, "stop"
    if (px - po["tgt"]) * k >= 0:
        return po["tgt"], "tp"
    return None


def wk_close(po, px, t, why):
    net, pnl = wk_pnl(po, px, why)
    late = why == "sun" and t - (po["wk"] + WK_SHUT) > WK_LATE
    return dict({x: po[x] for x in ("id", "coin", "side", "kind", "wk", "px", "tgt", "stop", "tgt_pct", "stop_pct", "size", "fund", "best", "worst")},
                rec="close", t0=po["t"], t=int(t), exit=round(px, 6), why=why, late=late, net=round(net, 4), pnl=round(pnl, 4))


WK_KEEP = ("id", "coin", "side", "kind", "wk", "t0", "px", "t", "exit", "why", "late", "net", "pnl", "size")


def wk_rows(path):
    """the record file read once at start (the file is the truth, never rewritten): closed trades and every id written"""
    closed, ids = [], set()
    try:
        with open(path, encoding="utf-8") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                    ids.add((r["rec"], r["id"]))
                    if r["rec"] == "close":
                        closed.append({x: r.get(x) for x in WK_KEEP})
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        pass
    return closed, ids


def wk_sum(rows):
    n = len(rows)
    return {"n": n, "win": sum(1 for r in rows if (r.get("pnl") or 0) > 0), "net": round(sum(r.get("pnl") or 0 for r in rows), 2),
            "tp": sum(1 for r in rows if r.get("why") == "tp"), "stops": sum(1 for r in rows if r.get("why") == "stop"),
            "sun": sum(1 for r in rows if r.get("why") == "sun"), "late": sum(1 for r in rows if r.get("late")), "wks": len({r.get("wk") for r in rows})}


def http_json(path, params=None, timeout=15):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"User-Agent": "botking-crypto/1", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def mem_avail_mb():
    try:
        with open("/proc/meminfo") as fh:
            for ln in fh:
                if ln.startswith("MemAvailable:"):
                    return int(ln.split()[1]) // 1024
    except OSError:
        pass
    return None


def rss_mb():
    try:
        with open("/proc/self/status") as fh:
            for ln in fh:
                if ln.startswith("VmRSS:"):
                    return int(ln.split()[1]) // 1024
    except OSError:
        pass
    return None


def nse_hours(t_ist):
    return t_ist.weekday() <= 4 and 900 <= t_ist.hour * 100 + t_ist.minute < 1545


class Engine:
    def __init__(self, base=None, now=time.time, fetch=http_json):
        self.dir = base or priv_dir()
        os.makedirs(self.dir, exist_ok=True)
        self.now, self.fetch = now, fetch
        self.settings = clean_settings(_read(os.path.join(self.dir, "settings.json"), {}))
        self.hold_all = self.read_hold()
        st = _read(os.path.join(self.dir, "engine.json"), {}) or {}
        self.sides = st.get("sides") if isinstance(st.get("sides"), dict) else {}
        self.shadow = st.get("shadow") if isinstance(st.get("shadow"), dict) else {}
        self.last_cmd = self.boot_cmd = st.get("last_cmd")
        self.pressed = []
        self.fund_at = st.get("fund_at", 0)
        self.pauses = st.get("pauses", 0)
        self.gap_min = st.get("gap_min", 0)
        self.m1 = {c: deque(maxlen=1500) for c in COINS}
        self.h1 = {c: [] for c in COINS}
        self.tick = {}
        self.oi_hist = {c: deque(maxlen=200) for c in COINS}   # one point per look = 17-33 minutes, so the hour-old point of the OI vote is (almost) never there
        self.oi_min = {c: deque(maxlen=90) for c in COINS}   # B714 (owner 29 Dec 21:23 "बाकी भी सुधार लगा दें"): one point a minute, for the auto bot's own vote only
        self.auto_sig = {}
        self.snaps = {c: deque(maxlen=40) for c in COINS}
        self.lean = {}
        self.fsig = {}
        self.fgroups = {}
        self.votes = {}
        self.regime = {}
        self.mode = "START"
        self.paused_since = st.get("paused_since") or 0
        self.high_since = 0
        self.low_reads = 0
        self.pause_info = st.get("pause_info") or {}
        self.gap_trades = st.get("gap_trades", 0)
        self.ddmax = st.get("ddmax") if isinstance(st.get("ddmax"), dict) else {}
        self.day = st.get("day") if isinstance(st.get("day"), dict) and isinstance(st.get("day", {}).get("pnl"), dict) else {"d": "", "pnl": {}}
        self.boot_gap_from = st.get("saved_at") or 0   # B627: the service itself was off (install/restart) - fill that gap too
        self.err = 0
        self.last_err = ""
        self.feed_ok_at = 0
        self.last_vote = 0
        self.last_h1 = 0
        self.h1_to, self.h1_try = {}, 0   # B700: per coin, up to when its hours were downloaded
        if not st.get("votes_ok_since"):   # B700: before this moment the hourly / 4-hour votes could be up to an hour old; old records stay as they are
            self.votes_new = True
        self.votes_ok_since = st.get("votes_ok_since") or int(self.now())
        self.last_save = 0
        self.beat = time.time()
        self.events = deque(st.get("events") or [], maxlen=20)
        self.recent = keep_recent(seed_recent(st.get("recent") or [], os.path.join(self.dir, "ledger.jsonl")), 120)
        if st.get("ver", 1) < 2:   # B625 (owner 19 Dec): paper wallet per side 500 -> 600, so a 35 % move can be measured
            if self.settings["wallet_side"] == 500.0:
                self.settings["wallet_side"] = 600.0
                if os.path.exists(os.path.join(self.dir, "settings.json")):
                    _write(os.path.join(self.dir, "settings.json"), self.settings)
            for sd in self.sides.values():
                sd["wallet"] = sd.get("wallet", 500.0) + 100.0
                sd["dep"] = sd.get("dep", 500.0) + 100.0
            self.note("wallet 500 -> 600 per side")
        if st.get("ver", 1) < 3 and st:   # B628 (owner 20 Dec "हाँ, $650 के साथ"): wallet per side 600 -> 650, so a 35 % move shows "काफ़ी"
            if self.settings["wallet_side"] == 600.0:
                self.settings["wallet_side"] = 650.0
                if os.path.exists(os.path.join(self.dir, "settings.json")):
                    _write(os.path.join(self.dir, "settings.json"), self.settings)
                for sd in self.sides.values():
                    sd["wallet"] = sd.get("wallet", 600.0) + 50.0
                    sd["dep"] = sd.get("dep", 600.0) + 50.0
                self.note("wallet 600 -> 650 per side")
        for tr in TRACKS + [F3_TRACK, POLICY_TRACK] + list(NEW_LINES):
            for c in COINS:
                for s in ("L", "S"):
                    self.sides.setdefault("%s|%s|%s" % (tr, c, s), new_side(s, self.settings["wallet_side"]))
        self.f3_since = st.get("f3_since") or int(self.now())
        self.lines_since = st.get("lines_since") or int(self.now())   # B690
        self.shadow_day = st.get("shadow_day") if isinstance(st.get("shadow_day"), dict) else {"d": "", "k": {}}   # B690: per day and coin
        gs = _read(os.path.join(self.dir, "gold-rule.json"), {}) or {}   # B707: gold's own rule, own state and record files
        self.gr, self.gr_since = gs.get("g") if isinstance(gs.get("g"), dict) else None, gs.get("since") or int(self.now())
        self.gr_closed, self.gr_ids = gr_rows(os.path.join(self.dir, "gold-trades.jsonl"))
        self.gr_try, self.gr_tries, self.gr_err = 0, 0, ""
        ws = _read(os.path.join(self.dir, "weekend.json"), {}) or {}   # B708: the weekend tool's own state and record files
        self.wk_pos = {k: v for k, v in (ws.get("pos") or {}).items() if isinstance(v, dict)}
        self.wk_keys, self.wk_fund_at = list(ws.get("keys") or [])[-50:], ws.get("fund_at") or int(self.now())
        self.wk_since = ws.get("since") or int(self.now())
        self.wk_closed, self.wk_ids = wk_rows(os.path.join(self.dir, "weekend-trades.jsonl"))
        self.wk_err, self.wk_last = "", ws.get("last") or {}
        self.sig3_last, self.sig_wait = {}, []   # B690: last 3-of-4 signal per coin; signals waiting for their 1 h / 4 h price
        if getattr(self, "votes_new", False) and st:
            self.note("1 और 4 घंटे के वोट अब से सही कैंडल पर")
        for sd in self.sides.values():   # B627: sides from before the "money put in" field: start money = the wallet size then
            sd.setdefault("dep", self.settings["wallet_side"] if st.get("ver", 1) >= 3 else (650.0 if st.get("ver", 1) >= 2 or sd.get("wallet", 0) > 550 else self.settings["wallet_side"]))
            sd.setdefault("slip", 0.0)
        for k, sd in self.sides.items():   # B638: open positions from before B638 - margin = notional / their leverage
            if sd.get("qty") and not sd.get("margin") and not k.startswith(F3_TRACK + "|") and k.split("|")[0] not in NEW_LINES and not k.startswith(POLICY_TRACK + "|"):
                tr, c = k.split("|")[0], k.split("|")[1]
                sd["margin"] = side_avg(sd) * sd["qty"] / max(1.0, float(track_cfg(self.settings, tr, c, sd["side"])["lev"]))

    # -- logging
    def read_hold(self):
        """B726: Home's one button over every rule (hold_all.py, one folder up). It stops new trades of the hedge and auto bots only; open trades and all record lines go on."""
        got = _read(os.path.join(os.path.dirname(os.path.abspath(self.dir)), "hold-all.json"), {})
        return isinstance(got, dict) and got.get("on") is True

    def note(self, text):
        self.events.append("%s %s" % (datetime.fromtimestamp(self.now(), IST).strftime("%d %H:%M"), text[:120]))

    # -- data
    def load_history(self, coin, since=None):
        sym = SYMBOL[coin]
        end = int(self.now())
        if since is None:
            h = self.fetch("/v2/history/candles", {"resolution": "1h", "symbol": sym, "start": end - 30 * 86400, "end": end})
            got = [[int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]), float(x.get("volume") or 0)]
                   for x in sorted((h or {}).get("result") or [], key=lambda x: x["time"])]
            if got:   # B700: an empty answer never wipes the hours we have
                self.h1[coin], self.h1_to[coin] = got, end
            since = end - 600 * 60
        m = self.fetch("/v2/history/candles", {"resolution": "1m", "symbol": sym, "start": int(since), "end": end})
        rows = [[int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])]
                for x in sorted((m or {}).get("result") or [], key=lambda x: x["time"])]
        have = {b[0] for b in self.m1[coin]}
        new = [r for r in rows if r[0] not in have]
        self.m1[coin].extend(new)
        if new and have and new[0][0] < max(have):   # B661: older minutes fetched later go to their own place, not to the end
            rows_ = sorted(self.m1[coin], key=lambda b: b[0])
            self.m1[coin].clear()
            self.m1[coin].extend(rows_)
        return new

    def poll_tickers(self):
        data = self.fetch("/v2/tickers/" + ",".join(SYMBOL[c] for c in COINS))
        res = (data or {}).get("result")
        res = res if isinstance(res, list) else [res] if isinstance(res, dict) else []
        rev = {v: k for k, v in SYMBOL.items()}
        t = self.now()
        for r in res:
            c = rev.get(r.get("symbol"))
            if not c:
                continue
            try:
                px = float(r.get("mark_price") or r.get("close"))
            except (TypeError, ValueError):
                continue
            fr = r.get("funding_rate")
            oi = r.get("oi")
            sp = None
            try:   # B627: half the live bid/ask spread is the paper slippage (capped 0.5 %)
                qd = r.get("quotes") or {}
                bid, ask = float(qd.get("best_bid")), float(qd.get("best_ask"))
                if 0 < bid < ask:
                    sp = min(0.5, (ask - bid) / ((ask + bid) / 2) * 100 / 2)
            except (TypeError, ValueError):
                pass
            self.tick[c] = {"px": px, "fund": float(fr) if fr is not None else None, "oi": float(oi) if oi not in (None, "") else None, "t": t, "slip": sp or 0.0}
            if self.tick[c]["oi"]:
                self.oi_hist[c].append((t, self.tick[c]["oi"], px))
                if not self.oi_min[c] or t - self.oi_min[c][-1][0] >= 55:
                    self.oi_min[c].append((t, self.tick[c]["oi"], px))
            bars = self.m1[c]
            mt = int(t) - int(t) % 60
            if bars and bars[-1][0] == mt:
                b = bars[-1]
                b[2], b[3], b[4] = max(b[2], px), min(b[3], px), px
            else:
                bars.append([mt, px, px, px, px])
        if self.tick:
            self.feed_ok_at = t

    def write_h4(self, t):
        """B700: only from hours that had ended when they were downloaded, never from a part of an hour"""
        bars = {c: h4_bars(self.h1[c], min(t, self.h1_to.get(c, 0))) for c in COINS if self.h1.get(c)}
        last = {c: b[-1][0] for c, b in bars.items() if b}
        if not last or last == getattr(self, "h4_last", None):
            return
        self.h4_last = last
        _write(os.path.join(self.dir, "h4.json"), {"at": int(t), "bars": {c: b[-80:] for c, b in bars.items()}})

    def run_votes(self):
        t = self.now()
        btc_t1 = None
        for c in COINS:
            if c not in self.tick:
                continue
            m1 = list(self.m1[c])
            h1 = self.h1[c] = roll_h1(self.h1[c], m1, self.h1_to.get(c, 0))
            old = [x for x in self.oi_hist[c] if x[0] <= t - 3600]
            oi_then, px_then = (old[-1][1], old[-1][2]) if old else (None, None)
            v, a, atr = votes(h1, m1, self.tick[c].get("fund"), self.tick[c].get("oi"), oi_then, px_then,
                              btc_t1 if c in ("ETH", "SOL") else None)
            if c == "BTC":
                btc_t1 = v.get("T1")
            self.votes[c] = v
            self.regime[c] = {"adx": round(a, 1) if a is not None else None, "atr": round(atr, 2) if atr is not None else None}
            self.lean[c] = lean(v, a, weights(self.shadow))
            g, sg, up, dn = group_votes(v)   # B630: the filter bot's 4 groups
            self.fgroups[c] = g
            self.fsig[c] = (sg, up, dn)
            va = self.auto_votes(c, v, m1, t)
            self.snaps[c].append((t, self.tick[c]["px"], dict(v, OI60=va["OI"]) if "OI" in va else v, self.lean[c][0]))   # OI60: only counted (right / wrong), it votes nowhere else
        try:   # B693: completed 4-hour bars of every coin for the Demo rules' record table (4-hour trend), written when a new one closes
            self.write_h4(t)
        except Exception as exc:
            self.note("h4 fail " + type(exc).__name__)
        self.score_shadow(t)
        try:
            self.rec_signals(t)
        except Exception as exc:
            self.note("sig %s" % type(exc).__name__)
        self.last_vote = t

    def auto_votes(self, c, v, m1, t):
        """B714: the auto bot (paper) needs all 4 groups, and its O group waits for an hour-old open interest. That vote goes to the auto bot ALONE:
        the hedge bot's lean, the 3-of-4 record lines and the Delta Demo's gold rule (delta_rules reads row["groups"]) keep the votes they had."""
        va, old, now = dict(v), oi_hour(self.oi_min[c], t), self.tick[c].get("oi")
        va.pop("OI", None)
        if old and now and m1:
            va["OI"] = oi_vote(now, old[1], m1[-1][4], old[2])
        g, sg, up, dn = group_votes(va)
        pts = self.oi_min[c]
        self.auto_sig[c] = {"v": va, "g": g, "sig": sg, "up": up, "dn": dn, "oi": va.get("OI"), "min": int((t - pts[0][0]) // 60) if pts else 0}
        return va

    def score_shadow(self, t):
        """Each vote is judged 60 minutes later: right when the price moved >= 0.2 % its way."""
        for c in COINS:
            px = (self.tick.get(c) or {}).get("px")
            if not px:
                continue
            keep = deque(maxlen=40)
            for s in self.snaps[c]:
                if t - s[0] < 3600:
                    keep.append(s)
                    continue
                mv = (px / s[1] - 1) * 100
                if abs(mv) < 0.2:
                    continue
                d = 1 if mv > 0 else -1
                for f, x in list(s[2].items()) + [("LEAN", 1 if s[3] == "UP" else (-1 if s[3] == "DOWN" else 0))]:
                    if not x:
                        continue
                    k = self.shadow.setdefault(f, {"n": 0, "hit": 0})
                    k["n"] += 1
                    k["hit"] += 1 if x == d else 0
                    self.shadow_add(t, c, f, x == d)
            self.snaps[c] = keep

    def shadow_add(self, t, c, f, hit):
        """B690: the shadow count per IST day and coin; a finished day goes whole to shadow-days.jsonl"""
        d = datetime.fromtimestamp(t, IST).strftime("%Y-%m-%d")
        sd = self.shadow_day
        if sd.get("d") != d:
            if sd.get("d") and sd.get("k"):
                _append_lines(os.path.join(self.dir, "shadow-days.jsonl"), [{"d": sd["d"], "k": sd["k"]}])
            self.shadow_day = sd = {"d": d, "k": {}}
        k = sd["k"].setdefault("%s|%s" % (c, f), [0, 0])
        k[0] += 1
        k[1] += 1 if hit else 0

    # -- paper work engine
    def work(self, coin, px, t, gap=False, only=("L", "S")):
        out = []
        ln = self.lean.get(coin)
        t_ist = datetime.fromtimestamp(t, IST)
        slip = (self.tick.get(coin) or {}).get("slip") or 0.0
        for tr in TRACKS:
            if tr == FILTER_TRACK:   # B630: the filter bot moves on live prices only (no gap replay for it)
                if not gap:
                    fs = self.fsig.get(coin) or (None, 0, 0)
                    fb = (self.settings.get("coin_fb") or {}).get(coin) or dict(FB, on=True)
                    may = self.settings["running"] and fb.get("on", True) and not self.day_hit("auto", coin) and not self.hold_all   # B726; B660: daily loss limit
                    rg = self.regime.get(coin) or {}
                    was = self.rec_before(coin)
                    au = self.auto_sig.get(coin)
                    step_filter({s: self.sides["%s|%s|%s" % (tr, coin, s)] for s in ("L", "S")}, px, t, (au["sig"], au["up"], au["dn"]) if au else fs, rg.get("adx"), rg.get("atr"),
                                may, self.settings["fee_pct"], slip, out, coin, fb)
                    f3 = (("UP" if fs[1] >= 3 else ("DOWN" if fs[2] >= 3 else None)), fs[1], fs[2])   # B681: 3 of 4, record only
                    step_filter({s: self.sides["%s|%s|%s" % (F3_TRACK, coin, s)] for s in ("L", "S")}, px, t, f3, rg.get("adx"), rg.get("atr"),
                                self.settings["running"] and fb.get("on", True), self.settings["fee_pct"], slip, out, coin, fb, track=F3_TRACK)
                    for name, ov in NEW_LINES.items():   # B690: paper only, own books, in no total
                        step_filter({s: self.sides["%s|%s|%s" % (name, coin, s)] for s in ("L", "S")}, px, t, f3, rg.get("adx"), rg.get("atr"),
                                    self.settings["running"] and fb.get("on", True), self.settings["fee_pct"], slip, out, coin, dict(fb, **ov), track=name)
                    self.rec_after(coin, px, t, was, rg)
                continue
            for s in only:
                if coin == "GOLD" and not self.sides["%s|%s|%s" % (tr, coin, s)]["qty"]:
                    self.gold_switch(s, tr)   # B681: gold's own setting from the next trade of each side
                cfg = track_cfg(self.settings, tr, coin, s)   # B638: LONG and SHORT have their own numbers
                if cfg.get("mine") and self.day_hit("mine", coin):
                    cfg["on_coin"] = False   # B660: daily loss limit reached - open positions keep running, no new ones today
                sd = self.sides["%s|%s|%s" % (tr, coin, s)]
                ctx = ctx_for(self.settings, cfg, s, ln, t_ist, coin)
                ctx["slip"] = slip
                if cfg.get("mine") and self.hold_all:
                    ctx["may_open"] = False   # B726
                if cfg.get("mine") and self.pol_on(coin, s):
                    ctx["may_open"] = False   # B704: the new rule took this side over - the running old trade finishes, no new one
                step_side(sd, px, t, cfg, ctx, out, coin, tr, gap)
        self.work_policy(coin, px, t, gap, only, out, t_ist, slip)
        if out:
            self.log_closed(out)
            if gap:
                self.gap_trades += len(out)
        return out

    def pol_on(self, coin, s):
        return bool((((self.settings.get("policy") or {}).get(coin) or {}).get(s) or {}).get("on"))

    def work_policy(self, coin, px, t, gap, only, out, t_ist, slip):
        """B704: the one hedge policy, per side. Opens only when the switch is ON, the coin's old-rule trade on that side is closed,
        the bot runs, the trade mode allows the side and today's loss limit of the coin's hedge bot is not reached."""
        lohi = pol_week_lohi(self.h1.get(coin), t)
        cc = (self.settings.get("coin_cfg") or {}).get(coin) or {}
        mt = cc.get("track", self.settings["main_track"])
        mode = self.settings["mode"]
        for s in only:
            pol = self.settings["policy"][coin][s]
            sd = self.sides["%s|%s|%s" % (POLICY_TRACK, coin, s)]
            if not pol.get("on") and not sd["qty"]:
                continue
            old = self.sides.get("%s|%s|%s" % (mt, coin, s)) or {}
            allowed = mode == "hedge" or (mode == "long" and s == "L") or (mode == "short" and s == "S")
            ctx = {"may_open": self.settings["running"] and allowed and not old.get("qty") and not self.day_hit("mine", coin) and not self.hold_all, "slip": slip}
            if coin in METALS:
                hm, wk = t_ist.hour * 100 + t_ist.minute, t_ist.weekday()
                if wk == 6 or (wk == 5 and hm >= 330) or (wk == 0 and hm < 330):
                    ctx["may_open"] = False
            step_policy(sd, px, t, pol, ctx, out, coin, lohi, self.settings["fee_pct"], gap)
            for e in ctx.get("events", []):
                self.note(e)

    def gold_switch(self, s, tr):
        """B681 (owner 24 Dec "हाँ, दोनों कर दो"): gold moves ~1/3 of SOL; its own paper setting 5x / range 30 % / TP 1 % - applied once
        per side when that side of the coin's own bot is flat (a running trade keeps what it opened with); written to the settings log."""
        migr = self.settings.setdefault("migr", {})
        key = "gold_own_v1_" + s
        cc = (self.settings.get("coin_cfg") or {}).get("GOLD") or {}
        if migr.get(key) or cc.get("track") != tr or not isinstance(cc.get(s), dict):
            return
        old = dict(cc[s])
        cc[s].update(GOLD_OWN)
        migr[key] = int(self.now())
        _write(os.path.join(self.dir, "settings.json"), self.settings)
        self.settings = clean_settings(self.settings)
        changed = {"coin_cfg.GOLD.%s.%s" % (s, k): [old.get(k), v] for k, v in GOLD_OWN.items() if old.get(k) != v}
        try:
            with open(os.path.join(self.dir, "settings-log.jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"t": int(self.now()), "at": datetime.fromtimestamp(self.now(), IST).strftime("%Y-%m-%d %H:%M:%S"),
                                     "who": "server: सोने की अपनी सेटिंग, अगले सौदे से", "changed": changed}, ensure_ascii=False, separators=(",", ":")) + "\n")
        except OSError:
            pass
        self.note("GOLD %s: अपनी सेटिंग 5x / 30%% / TP 1%%" % ("LONG" if s == "L" else "SHORT"))

    def day_key(self, t=None):
        return datetime.fromtimestamp(t or self.now(), IST).strftime("%Y-%m-%d")

    def day_pnl(self, bot, coin):
        """B660: today's (IST) closed profit/loss of one coin's hedge bot ("mine") or auto bot ("auto")."""
        if self.day.get("d") != self.day_key():
            self.day = {"d": self.day_key(), "pnl": {}}
        return self.day["pnl"].get("%s|%s" % (bot, coin), 0.0)

    def day_hit(self, bot, coin):
        part = "coin_fb" if bot == "auto" else "coin_cfg"
        lim = float(((self.settings.get(part) or {}).get(coin) or {}).get("day_loss") or 0)
        return lim > 0 and self.day_pnl(bot, coin) <= -lim

    REC_TRACKS = (FILTER_TRACK, F3_TRACK) + tuple(NEW_LINES)

    def rec_before(self, coin):
        return {(tr, s): bool(self.sides["%s|%s|%s" % (tr, coin, s)]["qty"]) for tr in self.REC_TRACKS for s in ("L", "S")}

    def rec_after(self, coin, px, t, was, rg):
        """B690: every auto-bot-style trade gets a record: the votes and groups at entry, ADX/ATR, stop and target, best and worst price,
        and the 5-minute prices while open (288 at most); written whole to lines.jsonl when it closes"""
        for (tr, s), w in was.items():
            sd = self.sides["%s|%s|%s" % (tr, coin, s)]
            if not sd["qty"]:
                continue
            r = sd.get("rec")
            au = (self.auto_sig.get(coin) if tr == FILTER_TRACK else None) or {}
            if not w or not isinstance(r, dict):
                r = sd["rec"] = {"t0": int(t), "px0": round(side_avg(sd), 6), "stop": round(sd.get("fstop") or 0, 6), "tgt": round(sd.get("ftgt") or 0, 6),
                                 "votes": dict(au.get("v") or self.votes.get(coin) or {}), "groups": dict(au.get("g") or self.fgroups.get(coin) or {}), "adx": rg.get("adx"), "atr": rg.get("atr"),
                                 "fund0": round(sd.get("fund", 0.0), 6), "fee_in": round(side_avg(sd) * sd["qty"] * self.settings["fee_pct"] / 100, 6),
                                 "hi": px, "lo": px, "path": [round(px, 6)], "pt": int(t)}
            r["hi"], r["lo"] = max(r.get("hi", px), px), min(r.get("lo", px), px)
            if t - r.get("pt", 0) >= 300 and len(r.get("path", [])) < 288:
                r.setdefault("path", []).append(round(px, 6))
                r["pt"] = int(t)

    def rec_write(self, out):
        rows = []
        for r in out:
            if r.get("track") not in self.REC_TRACKS:
                continue
            sd = self.sides.get("%s|%s|%s" % (r["track"], r["coin"], r["side"])) or {}
            rec = sd.pop("rec", None) or {}
            row = dict(r, kind="trade", fund=round(sd.get("fund", 0.0) - rec.get("fund0", sd.get("fund", 0.0)), 6), **{k: v for k, v in rec.items() if k not in ("pt", "fund0")})
            row["exit"] = row.get("px")
            rows.append(row)
        if rows:
            _append_lines(os.path.join(self.dir, "lines.jsonl"), rows)

    def rec_signals(self, t):
        """B690: a row each time a coin's 3-of-4 signal changes (votes, groups, ADX, ATR, price), and the price 1 h and 4 h later"""
        rows = []
        for c, (sg, up, dn) in self.fsig.items():
            s3 = "UP" if up >= 3 else ("DOWN" if dn >= 3 else None)
            px = (self.tick.get(c) or {}).get("px")
            if not px:
                continue
            if c in self.sig3_last and self.sig3_last[c] != s3:
                rg = self.regime.get(c) or {}
                rows.append({"kind": "signal", "t": int(t), "coin": c, "px": px, "sig3": s3, "sig4": sg, "up": up, "dn": dn,
                             "votes": dict(self.votes.get(c) or {}), "groups": dict(self.fgroups.get(c) or {}), "adx": rg.get("adx"), "atr": rg.get("atr")})
                if s3:
                    self.sig_wait.append([int(t), c, px, s3, 0])
            self.sig3_last[c] = s3
        keep = []
        for w in self.sig_wait:
            t0, c, px0, s3, done = w
            px = (self.tick.get(c) or {}).get("px")
            for i, h in enumerate((1, 4)):
                if not done & (1 << i) and px and t - t0 >= h * 3600:
                    rows.append({"kind": "after", "t": int(t), "t0": t0, "coin": c, "sig3": s3, "h": h, "px0": px0, "px": px,
                                 "mv": round((px / px0 - 1) * 100 * (1 if s3 == "UP" else -1), 3)})
                    done |= 1 << i
            w[4] = done
            if done != 3 and t - t0 < 6 * 3600:
                keep.append(w)
        self.sig_wait = keep[-200:]
        if rows:
            _append_lines(os.path.join(self.dir, "signals.jsonl"), rows)

    def log_closed(self, out):
        for r in out:   # B660: today's closed P&L per coin and bot, for the daily loss limit
            bot = "auto" if r.get("track") == FILTER_TRACK else ("mine" if r.get("track") in (POLICY_TRACK, ((self.settings.get("coin_cfg") or {}).get(r.get("coin")) or {}).get("track")) else None)   # B704: the new rule counts in the same daily limit
            if bot:
                self.day_pnl(bot, r.get("coin"))
                k = "%s|%s" % (bot, r.get("coin"))
                self.day["pnl"][k] = round(self.day["pnl"].get(k, 0.0) + float(r.get("pnl") or 0), 4)
        try:
            self.rec_write(out)   # B690: never stops the ledger below
        except Exception as exc:
            self.note("rec %s" % type(exc).__name__)
        if out:
            self.recent = keep_recent(self.recent + list(out), 120)   # B684
        with open(os.path.join(self.dir, "ledger.jsonl"), "a", encoding="utf-8") as fh:
            for r in out:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")

    def funding(self, t):
        """Funding at 05:30 / 13:30 / 21:30 IST (8-hourly): longs pay a positive rate, shorts receive it."""
        slot = int(t // 28800)   # B661: 00:00 / 08:00 / 16:00 UTC (was half an hour late)
        if slot == int(self.fund_at // 28800):
            return
        self.fund_at = t
        for key, sd in self.sides.items():
            c = key.split("|")[1]
            fr = (self.tick.get(c) or {}).get("fund")
            if not sd["qty"] or fr is None:
                continue
            pay = sd["qty"] * self.tick[c]["px"] * fr / 100 * (1 if sd["side"] == "L" else -1)
            sd["wallet"] -= pay
            sd["fund"] -= pay
            sd["pnl"] -= pay

    def replay_gap(self, since, boot=False):
        """After a RAM pause: walk the missed 1-minute candles through the ladders (marked gap).
        boot = after a restart: load_history already put these minutes in memory, so they are taken from there (B661: "nothing new" = nothing was replayed)."""
        mins = 0
        for c in COINS:
            try:
                new = self.load_history(c, since)
            except Exception as exc:
                self.note("gap %s %s" % (c, type(exc).__name__))
                continue
            if boot:   # whole minutes after the last save, not the minute still running
                new = sorted((b for b in self.m1[c] if since <= b[0] <= self.now() - 60), key=lambda b: b[0])
            for b in new:
                # B627: each side walks its own WORST path first (long: open-low-high-close, short: open-high-low-close), so a candle that
                # touched both its TP and its stop counts the stop; the path is cut into <= 0.05 % steps so every average / TP / stop /
                # liquidation fills within 0.05 % of its own price, not at the candle's extreme.
                for side, seq in (("L", (b[1], b[3], b[2], b[4])), ("S", (b[1], b[2], b[3], b[4]))):
                    for p in walk(seq):
                        self.work(c, p, b[0] + 30, gap=True, only=(side,))
            mins = max(mins, len(new))
        self.gap_min += mins
        return mins

    def apply_cmd(self):
        for cmd in pop_cmds(self.dir):
            if cmd.get("id") is not None and cmd.get("id") == self.boot_cmd:   # already carried out before B700 (its file was left in place then)
                continue
            why = ""
            try:
                self.apply_one(cmd)
            except Exception as exc:   # one bad press never takes the next one with it
                why = "%s %s" % (type(exc).__name__, str(exc)[:40])
                self.note("cmd %s fail %s" % (cmd.get("action"), why))
            self.pressed = answer(self.pressed, cmd, self.now(), why)

    def apply_one(self, cmd):
        self.last_cmd = cmd.get("id")
        act = cmd.get("action")
        if act == "wk":   # B708: open / cut in the weekend tool; a refusal goes back to the page
            why = ""
            try:
                why = self.wk_press(cmd, self.now()) or ""
            except ValueError as exc:
                why = str(exc)
            self.wk_last = {"t": int(self.now()), "ok": not why, "text": why or ("%s %s" % (cmd.get("coin"), "खुला" if cmd.get("what") == "open" else "कटा"))}
            self.wk_save()
            if why:
                raise ValueError(why)
            return
        if act == "pol":   # B704: hold / end hold / cut / resume on one side of the new rule; a refusal goes back to the page
            c, sd_ = cmd.get("coin"), cmd.get("side")
            sd = self.sides.get("%s|%s|%s" % (POLICY_TRACK, c, sd_))
            px = (self.tick.get(c) or {}).get("px")
            if sd is None or not px:
                raise ValueError("no price")
            out = []
            why = pol_press(sd, cmd.get("what"), self.settings["policy"][c][sd_], px, self.now(), self.settings["fee_pct"], out, c)
            if out:
                self.log_closed(out)
            self.note("%s %s %s %s" % (c, "LONG" if sd_ == "L" else "SHORT", cmd.get("what"), why or "ठीक"))
            if why:
                raise ValueError(why)
            return
        s = dict(self.settings)
        if act == "start":
            s["running"] = True
        elif act in ("stop", "close_all"):
            s["running"] = False
        if act == "close_all":
            out = []
            t = self.now()
            for key, sd in self.sides.items():
                tr, c, _s = key.split("|")
                px = (self.tick.get(c) or {}).get("px")
                if sd["qty"] and px:
                    _close(sd, px, 1.0, self.settings["fee_pct"], "manual", t, out, c, tr, False)
            if out:
                self.log_closed(out)
        if act == "reset":
            for k, sd in list(self.sides.items()):
                if not sd["qty"]:
                    self.sides[k] = new_side(sd["side"], self.settings["wallet_side"])
        _write(os.path.join(self.dir, "settings.json"), s)
        self.settings = clean_settings(s)
        self.note("cmd " + str(act))

    # -- state for the phone and the report
    def state(self):
        t = self.now()
        avail = mem_avail_mb()
        tracks = {}
        for tr in TRACKS:
            eq = net = fees = fund = 0.0
            n = tp = st = lq = cyc = 0
            for c in COINS:
                for s in ("L", "S"):
                    sd = self.sides["%s|%s|%s" % (tr, c, s)]
                    px = (self.tick.get(c) or {}).get("px") or 0
                    eq += sd["wallet"] + side_upnl(sd, px)
                    net += side_net(sd, px)
                    fees += sd["fees"]
                    fund += sd["fund"]
                    tp += sd["tp"]
                    st += sd["stops"]
                    lq += sd["liq"]
                    cyc += sd["cycles"]
                    n += 1 if sd["qty"] else 0
            start = self.settings["wallet_side"] * len(COINS) * 2
            dm = self.ddmax.setdefault(tr, {"peak": 0.0, "dd": 0.0})   # B627: biggest fall of the track's net from its best point
            dm["peak"] = max(dm["peak"], net)
            dm["dd"] = min(dm["dd"], net - dm["peak"])
            slip = sum(self.sides["%s|%s|%s" % (tr, c, s)].get("slip", 0.0) for c in COINS for s in ("L", "S"))
            tracks[tr] = {"equity": round(eq, 2), "start": start, "net": round(net, 2), "fees": round(fees, 2), "fund": round(fund, 2),
                          "slip": round(slip, 4), "maxdd": round(dm["dd"], 2), "peak": round(dm["peak"], 2),
                          "open": n, "tp": tp, "stops": st, "liq": lq, "cycles": cyc}
        f3 = {"net": 0.0, "fees": 0.0, "fund": 0.0, "tp": 0, "stops": 0, "open": 0, "cycles": 0}   # B681: record-only 3-of-4 twin
        for c in COINS:
            for sd_ in (self.sides["%s|%s|%s" % (F3_TRACK, c, x)] for x in ("L", "S")):
                pxc = (self.tick.get(c) or {}).get("px") or 0
                f3["net"] += side_net(sd_, pxc)
                f3["fees"] += sd_["fees"]
                f3["fund"] += sd_["fund"]
                f3["tp"] += sd_["tp"]
                f3["stops"] += sd_["stops"]
                f3["cycles"] += sd_["cycles"]
                f3["open"] += 1 if sd_["qty"] else 0
        f3 = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in f3.items()}
        f3["since"] = self.f3_since
        lines = {}
        for name in NEW_LINES:   # B690
            b = {"net": 0.0, "fees": 0.0, "fund": 0.0, "tp": 0, "stops": 0, "open": 0, "cycles": 0}
            by = {}
            for c in COINS:
                pxc = (self.tick.get(c) or {}).get("px") or 0
                for sd_ in (self.sides["%s|%s|%s" % (name, c, x)] for x in ("L", "S")):
                    by[c] = by.get(c, 0.0) + side_net(sd_, pxc)   # B693: per coin, for the Demo rules' record table
                    b["net"] += side_net(sd_, pxc)
                    b["fees"] += sd_["fees"]
                    b["fund"] += sd_["fund"]
                    b["tp"] += sd_["tp"]
                    b["stops"] += sd_["stops"]
                    b["cycles"] += sd_["cycles"]
                    b["open"] += 1 if sd_["qty"] else 0
            lines[name] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in b.items()}
            lines[name]["since"] = self.lines_since
            lines[name]["coins"] = {c: round(v, 2) for c, v in by.items()}
        main = self.settings["main_track"]
        coins = []
        for c in COINS:
            tk = self.tick.get(c) or {}
            px = tk.get("px")
            m1 = self.m1[c]
            chg = None
            if px and len(m1) > 60:
                chg = round((px / m1[-61][4] - 1) * 100, 2)
            h1 = self.h1[c]
            chg24 = round((px / h1[-25][4] - 1) * 100, 2) if px and len(h1) > 25 and h1[-25][4] else None   # B628: for the coin's detail view
            ln = self.lean.get(c) or ("—", 50, False)
            row = {"coin": c, "sym": SYMBOL[c], "px": px, "px_age": int(t - tk["t"]) if tk.get("t") else None, "chg1h": chg, "chg24": chg24, "spread": tk.get("slip") if tk.get("t") else None, "fund": tk.get("fund"), "oi": tk.get("oi"), "lean": ln[0], "conf": ln[1],
                   "strong": ln[2], "votes": self.votes.get(c, {}), "adx": (self.regime.get(c) or {}).get("adx"), "atr": (self.regime.get(c) or {}).get("atr"),
                   "on": self.settings["coins"].get(c, True), "sides": {}, "tracks": {}}
            for tr in TRACKS:   # B624: every track's ladders, so the phone can show the chosen track with its own average count
                row["tracks"][tr] = {}
                for s in ("L", "S"):
                    cfg = track_cfg(self.settings, tr, c, s)
                    sd = self.sides["%s|%s|%s" % (tr, c, s)]
                    avgp = side_avg(sd)
                    nxt = None
                    if sd["qty"] and sd["n"] < cfg["max_avg"]:
                        stp = cfg["steps"][min(sd["n"], len(cfg["steps"]) - 1)]
                        nxt = sd["last"] * (1 - stp / 100) if s == "L" else sd["last"] * (1 + stp / 100)
                    tpx = (avgp * (1 + cfg["tp_target"] / 100) if s == "L" else avgp * (1 - cfg["tp_target"] / 100)) if sd["qty"] else None
                    if tr == FILTER_TRACK:
                        tpx = sd.get("ftgt") if sd["qty"] else None
                    lv, mk = ladder_levels(cfg, s, sd["first"] or px or 0)
                    n25, _a25 = ladder_need(cfg, 25)
                    n35, _a35 = ladder_need(cfg, 35)
                    lq = liq_price(sd, lev=cfg["lev"])
                    row["tracks"][tr][s] = {"open": bool(sd["qty"]), "avg": round(avgp, 6) if sd["qty"] else None, "n": sd["n"], "max": cfg["max_avg"],
                                            "net": round(side_net(sd, px or 0), 2), "liq": round(lq, 6) if lq else None,
                                            "liq_pct": round(abs(lq / px - 1) * 100, 1) if lq and px else None,
                                            "levels": lv, "marks": mk, "need25": n25, "need35": n35, "fills25": _a25, "fills35": _a35,
                                            "upnl": round(side_upnl(sd, px or 0), 2), "next": round(nxt, 6) if nxt else None, "tp": round(tpx, 6) if tpx else None,
                                            "first": sd["first"] or None, "wallet": round(sd["wallet"], 2), "cycles": sd["cycles"], "pnl": round(sd["pnl"], 2),
                                            "notional": round(sd["qty"] * (px or 0), 2), "qty": round(sd["qty"], 8), "margin": round(side_margin(sd, cfg["lev"]), 4),
                                            "lev": cfg["lev"], "on": bool(cfg.get("on_coin", True)), "last": round(sd["last"], 6) if sd["qty"] else None}   # B634: the phone works out the average boxes
                    if tr == FILTER_TRACK:   # B630
                        row["tracks"][tr][s].update(stop=round(sd["fstop"], 6) if sd["qty"] and sd.get("fstop") else None, why=sd.get("fwhy") if sd["qty"] else None)
            row["sides"] = row["tracks"][main]
            mt = (self.settings.get("coin_cfg") or {}).get(c, {}).get("track", main)   # B637: the coin's own hedge bot
            row["mine"] = dict(row["tracks"].get(mt) or {}, track=mt)
            for s in ("L", "S"):   # B732: where the owner's own ladder is cut before liquidation, when its money does not reach its stop
                sd, cfg = self.sides["%s|%s|%s" % (mt, c, s)], track_cfg(self.settings, mt, c, s)
                pull = liq_stop(sd["qty"], sd["cost"], s, pol_at(sd["first"], s, cfg["stop_pct"]), side_margin(sd, cfg["lev"])) if sd["qty"] and sd["first"] and cfg.get("stop_pct") and cfg.get("mine") else None
                if pull:
                    row["mine"][s] = dict(row["mine"][s], pull=round(pull, 6))
            row["day"] = {"mine": round(self.day_pnl("mine", c), 2), "auto": round(self.day_pnl("auto", c), 2),
                          "mine_hit": self.day_hit("mine", c), "auto_hit": self.day_hit("auto", c)}   # B660
            fsg = self.fsig.get(c) or (None, 0, 0)
            row["groups"] = {"g": self.fgroups.get(c, {}), "sig": fsg[0], "up": fsg[1], "dn": fsg[2]}
            if c in self.auto_sig:   # B714: what the auto bot itself goes by
                row["auto"] = {k: x for k, x in self.auto_sig[c].items() if k != "v"}
            row["policy"] = {s: pol_view(self.sides["%s|%s|%s" % (POLICY_TRACK, c, s)], self.settings["policy"][c][s], px, t) for s in ("L", "S")}   # B704
            row["wk"] = list(pol_week_lohi(self.h1.get(c), t))   # B704: 7-day low / high (finished hours) - the Demo's warning reads it from here
            coins.append(row)
        mine = {"equity": 0.0, "net": 0.0, "fees": 0.0, "fund": 0.0, "slip": 0.0, "open": 0, "tp": 0, "stops": 0, "liq": 0, "cycles": 0, "on": 0}
        for c in COINS:   # B637: your own hedge bot = each coin's chosen ladder with its own settings
            cc = (self.settings.get("coin_cfg") or {}).get(c, {})
            mt = cc.get("track", main)
            px = (self.tick.get(c) or {}).get("px") or 0
            mine["on"] += 1 if cc.get("on", True) else 0
            for s in ("L", "S"):
                sd = self.sides["%s|%s|%s" % (mt, c, s)]
                mine["equity"] += sd["wallet"] + side_upnl(sd, px)
                mine["net"] += side_net(sd, px)
                mine["fees"] += sd["fees"]
                mine["fund"] += sd["fund"]
                mine["slip"] += sd.get("slip", 0.0)
                mine["open"] += 1 if sd["qty"] else 0
                for k in ("tp", "stops", "liq", "cycles"):
                    mine[k] += sd[k]
        mine = {k: (round(v, 4 if k == "slip" else 2) if isinstance(v, float) else v) for k, v in mine.items()}
        mine["start"] = self.settings["wallet_side"] * len(COINS) * 2
        pt = {"net": 0.0, "fees": 0.0, "fund": 0.0, "tp": 0, "stops": 0, "liq": 0, "open": 0, "cycles": 0, "on": 0}   # B704: the new rule, counted apart
        for c in COINS:
            px = (self.tick.get(c) or {}).get("px") or 0
            for s in ("L", "S"):
                sd = self.sides["%s|%s|%s" % (POLICY_TRACK, c, s)]
                pt["net"] += side_net(sd, px)
                pt["fees"] += sd["fees"]
                pt["fund"] += sd["fund"]
                pt["open"] += 1 if sd["qty"] else 0
                pt["on"] += 1 if self.settings["policy"][c][s].get("on") else 0
                for k in ("tp", "stops", "liq", "cycles"):
                    pt[k] += sd[k]
        pt = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in pt.items()}
        acc = {f: {"n": v["n"], "pct": round(100.0 * v["hit"] / v["n"]) if v["n"] else None} for f, v in self.shadow.items()}
        st = {"at": int(t), "mode": self.mode, "running": self.settings["running"], "trade_mode": self.settings["mode"], "main_track": main,
              "ram": {"avail": avail, "rss": rss_mb(), "pauses": self.pauses, "gap_min": self.gap_min, "gap_trades": self.gap_trades},
              "feed_age": int(t - self.feed_ok_at) if self.feed_ok_at else None, "err": self.err, "last_err": self.last_err,
              "coins": coins, "tracks": tracks, "mine": mine, "policy": pt, "gold_rule": gr_view(self.gr, self.gr_closed, self.settings["gold_rule"], (self.tick.get("GOLD") or {}).get("px"), t, self.gr_since, self.gr_err),
              "weekend": self.wk_view(t),
              "filter3": f3, "fb_lines": lines, "shadow": acc, "votes_ok_since": self.votes_ok_since, "pressed": self.pressed, "settings": self.settings, "events": list(self.events), "live_orders": False,
              "recent": keep_recent(self.recent, 60), "pause": self.pause_info}
        try:   # B732: only what the warning shows; a fault here never stops the engine's file
            st["funds"], st["fund_tab"] = paper_funds(self), fund_table(self)
        except Exception as exc:
            st["funds"], st["fund_tab"] = [], {}
            self.note("funds %s %s" % (type(exc).__name__, str(exc)[:40]))
        st["lines"] = report_lines(st)
        return st

    def save(self, full=True):
        t = self.now()
        _write(os.path.join(self.dir, "state.json"), self.state())
        if full or t - self.last_save > 30:
            _write(os.path.join(self.dir, "engine.json"), {"ver": 3, "sides": self.sides, "shadow": self.shadow, "last_cmd": self.last_cmd, "fund_at": self.fund_at,
                                                           "pauses": self.pauses, "gap_min": self.gap_min, "paused_since": self.paused_since, "pause_info": self.pause_info,
                                                           "gap_trades": self.gap_trades, "ddmax": self.ddmax, "day": self.day, "saved_at": int(t),
                                                           "events": list(self.events), "recent": list(self.recent), "f3_since": self.f3_since,
                                                           "lines_since": self.lines_since, "shadow_day": self.shadow_day,
                                                           "votes_ok_since": self.votes_ok_since})
            self.last_save = t

    # -- B708: the weekend tool
    def wk_px(self, c, t):
        tk = self.tick.get(c) or {}
        return tk.get("px") if tk.get("px") and t - tk.get("t", 0) < 60 else None

    def wk_save(self):
        _write(os.path.join(self.dir, "weekend.json"), {"since": self.wk_since, "pos": self.wk_pos, "keys": self.wk_keys[-50:], "fund_at": self.wk_fund_at, "last": self.wk_last})

    def wk_write(self, rows):
        """record first (append only), then the state; a row already in the file is never written twice (a restart between the two)"""
        rows = [r for r in rows if (r["rec"], r["id"]) not in self.wk_ids]
        if rows:
            _append_lines(os.path.join(self.dir, "weekend-trades.jsonl"), rows)
        for r in rows:
            self.wk_ids.add((r["rec"], r["id"]))
            if r["rec"] == "close":
                self.wk_closed.append({x: r.get(x) for x in WK_KEEP})
        self.wk_save()

    def wk_press(self, cmd, t):
        c, sd = cmd["coin"], cmd["side"]
        if cmd["what"] == "cut":   # works at any time, switch on or off
            keys = [k for k in ("%s|L" % c, "%s|S" % c) if k in self.wk_pos and (sd == "A" or k.endswith("|" + sd))]
            if not keys:
                return "खुला सौदा नहीं"
            px = self.wk_px(c, t)
            if not px:
                return "भाव पुराना, कुछ देर बाद दबाएँ"
            rows = [wk_close(self.wk_pos.pop(k), px, t, "hand") for k in keys]
            self.wk_write(rows)
            self.note("वीकेंड %s हाथ से कटा %+.2f" % (c, sum(r["pnl"] for r in rows)))
            return ""
        if cmd["k"] in self.wk_keys:   # the same press twice (a double tap, a resend) opens once
            return ""
        if not self.settings["weekend"]["on"]:
            return "शनिवार-रविवार का स्विच बंद है"
        s0, shut, _m0 = wk_bounds(t)
        if not s0 <= t < shut:
            return "खिड़की %s को 00:00 पर खुलेगी" % datetime.fromtimestamp(s0, IST).strftime("%d-%m")
        sides = ["L", "S"] if sd == "H" else [sd]
        busy = [s for s in sides if "%s|%s" % (c, s) in self.wk_pos]
        if busy:
            return "%s %s पहले से खुला" % (c, "LONG" if busy[0] == "L" else "SHORT")
        px = self.wk_px(c, t)
        if not px:
            return "भाव पुराना, कुछ देर बाद दबाएँ"
        rows = []
        for s in sides:
            po = wk_new(c, s, px, t, cmd["tgt"], cmd["stop"], cmd["size"], "hand", s0)
            po["mode"] = sd
            self.wk_pos["%s|%s" % (c, s)] = po
            rows.append(dict(po, rec="open", key=cmd["k"]))
        self.wk_keys = (self.wk_keys + [cmd["k"]])[-50:]
        self.wk_write(rows)
        self.note("वीकेंड %s %s $%g खुला" % (c, {"H": "हेज", "L": "LONG", "S": "SHORT"}[sd], cmd["size"]))
        return ""

    def wk_step(self, t):
        """every pass, no request of its own: funding, stop / target / Sunday 23:55 on fresh prices, and the Sat 09:00 rule line"""
        rows, (s0, shut, _m0), keep = [], wk_bounds(t), False
        slot = int(t // 28800)   # funding as the paper hedge: 00:00 / 08:00 / 16:00 UTC, longs pay a positive rate
        if slot != int(self.wk_fund_at // 28800):
            self.wk_fund_at, keep = int(t), True
            for po in self.wk_pos.values():
                fr = (self.tick.get(po["coin"]) or {}).get("fund")
                if fr is not None:
                    px = self.wk_px(po["coin"], t) or po["px"]
                    po["fund"] = round(po["fund"] - po["size"] / po["px"] * px * fr / 100 * (1 if po["side"] == "L" else -1), 6)
        for key, po in list(self.wk_pos.items()):
            px = self.wk_px(po["coin"], t)
            hit = wk_check(po, px, t) if px else None
            if hit:
                rows.append(wk_close(self.wk_pos.pop(key), hit[0], t, hit[1]))
        at = s0 + WK_RULE["at"]
        if at <= t < shut and at + WK_RULE["late"] >= self.wk_since:   # a weekend that began before this tool came in is left out
            for c in WK_COINS:
                rid = "R%s%d" % (c, s0)
                if ("open", rid) in self.wk_ids or ("miss", rid) in self.wk_ids:
                    continue
                px, ma = self.wk_px(c, t), wk_ma(self.h1.get(c), t)
                if t - at > WK_RULE["late"]:   # the server or the prices were away at 09:00: counted as missed, never opened late
                    rows.append({"rec": "miss", "id": rid, "kind": "rule", "coin": c, "wk": s0, "t": int(t), "why": "late" if px else "no price"})
                elif px and ma:
                    po = wk_new(c, "L" if px > ma else "S", px, t, WK_RULE["tgt"], WK_RULE["stop"], WK_RULE["size"], "rule", s0)
                    po["id"], po["ma"] = rid, round(ma, 4)
                    self.wk_pos["R" + c] = po
                    rows.append(dict(po, rec="open"))
        if rows:
            self.wk_write(rows)
            for r in rows:
                if r["rec"] == "close":
                    self.note("वीकेंड %s%s %s %+.2f%s" % ("नियम " if r["kind"] == "rule" else "", r["coin"], r["why"], r["pnl"], " देर से" if r.get("late") else ""))
        elif keep or (self.wk_pos and int(t) % 300 < 10):
            self.wk_save()   # funding, best / worst kept now and then

    def wk_view(self, t):
        """what the phone's weekend part shows"""
        s0, shut, m0 = wk_bounds(t)
        coins = {}
        for c in WK_COINS:
            px, ma = self.wk_px(c, t), wk_ma(self.h1.get(c), t)
            coins[c] = {"px": px, "ma": round(ma, 4) if ma else None, "sug": ("L" if px > ma else "S") if px and ma else None}
        pos = []
        for key, po in sorted(self.wk_pos.items()):
            px = self.wk_px(po["coin"], t)
            net, pnl = wk_pnl(po, px) if px else (None, None)
            pos.append(dict({x: po.get(x) for x in ("id", "coin", "side", "kind", "mode", "t", "px", "tgt", "stop", "tgt_pct", "stop_pct", "size", "fund")},
                            key=key, now=px, net=round(net, 3) if net is not None else None, pnl=round(pnl, 2) if pnl is not None else None))
        hand = [r for r in self.wk_closed if r.get("kind") == "hand"]
        rule = [r for r in self.wk_closed if r.get("kind") == "rule"]
        open_h = [p["pnl"] for p in pos if p["kind"] == "hand" and p["pnl"] is not None]
        return {"on": self.settings["weekend"]["on"], "inside": s0 <= t < shut, "start": s0, "shut": shut, "end": m0, "since": self.wk_since, "coins": coins,
                "pos": pos, "tot": wk_sum(hand), "this": {"closed": round(sum(r["pnl"] or 0 for r in hand if r.get("wk") == s0), 2), "open": round(sum(open_h), 2), "n_open": len(open_h)},
                "rule": dict(wk_sum(rule), miss=sum(1 for r, _i in self.wk_ids if r == "miss"), recent=rule[-6:]),
                "recent": hand[-10:], "last": self.wk_last, "err": self.wk_err}

    def gold_step(self, t):
        """B707: once per finished 15-minute candle one small request (normally 1 candle, 400 at the very first start; after an outage the
        missed ones), then the rule. Record only: it touches no side, no wallet, no total and no order."""
        last = int(t) // GR_BAR * GR_BAR - GR_BAR   # the newest finished candle
        if (self.gr and self.gr["t"] >= last) or t - last - GR_BAR < 12 or t - self.gr_try < (30 if self.gr_tries < 4 else 300):
            return   # an answer that does not come is asked again after 30 s, from the fourth time every 5 minutes
        self.gr_try, self.gr_tries = t, self.gr_tries + 1
        g = self.gr
        start = g["t"] + GR_BAR if g else last - (GR_SEED - 1) * GR_BAR
        got = self.fetch("/v2/history/candles", {"resolution": "15m", "symbol": SYMBOL["GOLD"], "start": int(start), "end": int(min(last + GR_BAR - 1, start + 1900 * GR_BAR))})
        bars = {int(x["time"]): [int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])] for x in (got or {}).get("result") or []}
        bars = [bars[k] for k in sorted(bars) if start <= k <= last and k % GR_BAR == 0]
        if not bars:
            return
        if g is None:
            g = gr_seed(self.h1.get("GOLD"), bars)
            if g is None:
                self.gr_err = "1 घंटे का इतिहास कम"
                return
        else:
            g = json.loads(json.dumps(g))   # worked on a copy: a failed write leaves the old state, the next try does the same candles again
        rows, cfg = [], self.settings["gold_rule"]
        live = (self.tick.get("GOLD") or {}).get("px")
        for b in bars:
            for e in gr_bar(g, b, cfg, b[0] + GR_BAR >= self.gr_since and g["n"] >= 100):
                if (e["kind"], e["id"]) not in self.gr_ids:
                    rows.append(dict(e, seen=int(t), live=live))   # live = Delta's price when the rule saw the candle (how far from the record's price)
        if rows:
            _append_lines(os.path.join(self.dir, "gold-trades.jsonl"), rows)
            for r in rows:
                self.gr_ids.add((r["kind"], r["id"]))
                if r["kind"] == "close":
                    self.gr_closed.append({x: r.get(x) for x in ("id", "side", "t0", "px", "t", "exit", "why", "net", "pnl")})
        self.gr, self.gr_err, self.gr_tries = g, "", 0
        _write(os.path.join(self.dir, "gold-rule.json"), {"since": self.gr_since, "g": g})

    # -- one loop pass; returns seconds to sleep
    def once(self):
        t = self.now()
        self.beat = time.time()
        self.settings = clean_settings(_read(os.path.join(self.dir, "settings.json"), self.settings))
        self.hold_all = self.read_hold()
        self.apply_cmd()
        avail = mem_avail_mb()
        t_ist = datetime.fromtimestamp(t, IST)
        low = avail is not None and avail < self.settings["ram_pause_mb"]
        self.low_reads = self.low_reads + 1 if low else 0
        # B628 (owner 20 Dec "भाव लाइव नहीं"): low free RAM no longer stops prices - the engine itself is ~25 MB, stopping freed nothing.
        # LOW = prices + paper ladders keep running, only the hourly history download waits; back to normal after 2 minutes of enough RAM.
        if self.low_reads >= 2 and self.mode != "LOW":
            self.pause_info = {"at": int(t), "free": avail}
            self.pauses += 1
            self.high_since = 0
            self.note("LOW free %d MB (भाव चालू)" % avail)
            self.mode = "LOW"
        elif self.mode in ("LOW", "PAUSED"):
            if avail is not None and avail >= self.settings["ram_resume_mb"]:
                self.high_since = self.high_since or t
                if t - self.high_since >= 120:
                    self.note("RAM ok free %d MB" % avail)
                    self.pause_info = dict(self.pause_info, resumed=int(t))
                    self.mode = "RESUME"
                    if self.paused_since:   # an old (B627) pause left in engine.json: fill its missed minutes once
                        try:
                            self.note("gap replay %d min" % self.replay_gap(self.paused_since))
                        except Exception as exc:
                            self.note("gap fail " + type(exc).__name__)
                        self.paused_since = 0
            elif not low:
                self.high_since = 0
        if self.mode in ("PAUSED",):
            self.mode = "LOW"
        heavy_ok = self.mode != "LOW"
        if self.mode != "LOW":
            self.mode = "LIGHT" if nse_hours(t_ist) else "FULL"
        try:
            # hourly: 30 days of 1h + the last 10 h of 1m (10 calls). B700: one minute after every full hour, so the closed hour is read whole;
            # an attempt that failed is repeated after a minute, prices go on meanwhile
            due = int(t) // 3600 != int(self.last_h1) // 3600 and int(t) % 3600 >= 60 and t - self.h1_try >= 60
            if not self.h1["BTC"] or (heavy_ok and (due or t - self.last_h1 > 7200 and t - self.h1_try >= 60)):
                self.h1_try, had = t, bool(self.h1["BTC"])
                try:
                    for c in COINS:
                        self.load_history(c, None)
                    self.last_h1 = t
                except Exception as exc:
                    if not had:
                        raise
                    self.err += 1
                    self.last_err = "h1 %s %s" % (type(exc).__name__, str(exc)[:60])
                if self.boot_gap_from and t - self.boot_gap_from > 120:
                    try:
                        self.note("off-gap replay %d min" % self.replay_gap(self.boot_gap_from, boot=True))
                    except Exception as exc:
                        self.note("off-gap fail " + type(exc).__name__)
                self.boot_gap_from = 0
            self.poll_tickers()
            self.funding(t)
            if t - self.last_vote >= 300:
                self.run_votes()
            for c, tk in self.tick.items():
                if t - tk["t"] < 60:
                    self.work(c, tk["px"], t)
            try:   # B707: gold's own record rule never stops anything else
                self.gold_step(t)
            except Exception as exc:
                self.gr_err = "%s %s" % (type(exc).__name__, str(exc)[:60])
            try:   # B708: the weekend tool never stops anything else either
                self.wk_step(t)
            except Exception as exc:
                self.wk_err = "%s %s" % (type(exc).__name__, str(exc)[:60])
        except Exception as exc:
            self.err += 1
            self.last_err = "%s %s" % (type(exc).__name__, str(exc)[:80])
        self.save(False)
        return 5 if self.mode == "FULL" else 10   # B628: prices every 5 s (10 s in NSE hours / low RAM)


def recent_group(r):
    """B684: one method's list; gold and silver apart, because they have their own page (B681)."""
    return r.get("track"), r.get("coin") in METALS


def keep_recent(rows, total, per=RECENT_PER_TRACK):
    """B684 (owner's page of 24 Dec: the auto bot had 104 closed trades and an empty list): the newest `total` rows of all methods together plus
    each method's own newest `per` (gold / silver counted apart), so a busy ladder no longer pushes a quiet bot out. Order (old -> new) stays."""
    seen, out = {}, []
    for i, r in enumerate(reversed([x for x in rows if isinstance(x, dict)])):
        k = recent_group(r)
        seen[k] = seen.get(k, 0) + 1
        if i < total or seen[k] <= per:
            out.append(r)
    return out[::-1]


def seed_recent(rows, path, per=RECENT_PER_TRACK, max_bytes=2_000_000):
    """B684: once at start - a method with fewer than `per` rows in the short list gets its older ones from the end of the ledger (read only, line by line)."""
    rows = [x for x in rows if isinstance(x, dict)]
    have = {(tr, m): sum(1 for r in rows if recent_group(r) == (tr, m)) for tr in TRACKS for m in (False, True)}
    need = {k: deque(maxlen=per) for k, n in have.items() if n < per}
    if not need:
        return rows
    known = {json.dumps(r, separators=(",", ":")) for r in rows if recent_group(r) in need}
    try:
        with open(path, "rb") as fh:
            size = os.fstat(fh.fileno()).st_size
            if size > max_bytes:
                fh.seek(size - max_bytes)
                fh.readline()   # the cut line
            for raw in fh:
                try:
                    r = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(r, dict) and recent_group(r) in need and isinstance(r.get("t"), (int, float)):
                    need[recent_group(r)].append(r)
    except OSError:
        return rows
    old = [r for q in need.values() for r in q if json.dumps(r, separators=(",", ":")) not in known]
    return sorted(old + rows, key=lambda r: r.get("t") or 0) if old else rows


def trim_state(st, track):
    """B636 (owner 20 Dec): keep one track's per-coin ladders (the one on the phone's screen); every track's totals, report lines and settings stay."""
    track = str(track or "")
    if not isinstance(st, dict) or (track not in TRACKS and track != "mine"):
        return st
    out = dict(st)
    rows = []
    for r in st.get("coins") or []:
        if not isinstance(r, dict):
            continue
        r2 = dict(r)
        tr = r.get("tracks") or {}
        keep = [FILTER_TRACK] if track == "mine" else [track]   # B637: "mine" = each coin's own bot (row["mine"]) + the auto bot
        r2["tracks"] = {k: tr.get(k) for k in keep if k in tr}
        r2["sides"] = {}
        rows.append(r2)
    out["coins"] = rows
    mine_tr = {r.get("coin"): (r.get("mine") or {}).get("track") for r in rows}
    out["recent"] = [x for x in (st.get("recent") or []) if isinstance(x, dict) and (x.get("track") in (None, track) or
                     (track == "mine" and x.get("track") in (FILTER_TRACK, POLICY_TRACK, mine_tr.get(x.get("coin")))))]
    out["recent"] = keep_recent(out["recent"], 30)   # B684: with "mine" the auto bot keeps its 15 beside the hedge bots
    out["trimmed"] = track
    return out


def report_lines(st):
    """Coded lines for the one-button full report (CR / CX / CT / CF / CE)."""
    r = st.get("ram") or {}
    out = ["CR|%s|%s|rss %sMB|free %sMB|pause %s|gap %smin/%s सौदे|feed %ss|err %s" % (
        st.get("mode"), "चालू" if st.get("running") else "रुका", r.get("rss"), r.get("avail"), r.get("pauses"), r.get("gap_min"), r.get("gap_trades", 0),
        st.get("feed_age"), st.get("err"))]
    cx = []
    for c in st.get("coins") or []:
        px = c.get("px")
        cx.append("%s %s %s%s%s" % (c["coin"], ("%.4g" % px) if px else "-", (c.get("lean") or "-")[:1], c.get("conf"), "!" if c.get("strong") else ""))
    out.append("CX|" + "|".join(cx))
    for tr, v in (st.get("tracks") or {}).items():
        out.append("CT|%s%s|eq %.0f/%.0f|net %+.2f|fee %.2f|fund %+.2f|slip %.3f|maxDD %.2f|open %d|tp %d st %d lq %d" % (
            tr, "*" if tr == st.get("main_track") else "", v["equity"], v["start"], v["net"], v["fees"], v["fund"], v.get("slip", 0), v.get("maxdd", 0),
            v["open"], v["tp"], v["stops"], v["liq"]))
    out.append("CS|" + " ".join("%s %s%%" % (c["coin"], ("%.4f" % c["spread"]) if c.get("spread") is not None else "-") for c in st.get("coins") or []))   # B632: live half-spread % = paper slippage per fill
    sh = st.get("shadow") or {}
    out.append("CF|" + " ".join("%s %s/%d" % (f, ("%d%%" % sh[f]["pct"]) if sh[f].get("pct") is not None else "-", sh[f]["n"])
                               for f in FILTERS + ["LEAN"] if f in sh) if sh else "CF|अभी नमूना नहीं (60 मिनट बाद)")
    if st.get("funds"):   # B732: money of every open paper side against liquidation (P = old ladder, N = new rule): have/need $, move left to liquidation, the nearer stop
        out.append("CM|" + "|".join("%s %s%s $%.0f/%.0f %s%s" % (r["c"], r["s"], "N" if r["b"] == "new" else "P", r["have"], r["need"], "%.1f%%" % r["left"] if r["lv"] else "पूरा", " ST* %s" % _r6(r["pull"]) if r.get("pull") else "")
                                    for r in st["funds"] if r.get("op")))
    if st.get("votes_ok_since"):   # B700: rows older than this have votes from partly wrong hourly candles
        out.append("CO|वोट सही " + datetime.fromtimestamp(st["votes_ok_since"], IST).strftime("%d-%m %H:%M") + " से")
    gr = st.get("gold_rule") or {}
    if gr:   # B707: gold's own rule (record only)
        tt, po, hm = gr.get("tot") or {}, gr.get("pos"), lambda x: datetime.fromtimestamp(x, IST).strftime("%d-%m %H:%M")
        out.append("CG|%s|%s|EMA200h %s|RSI %s|कैंडल %s|%s|सौदे %s जीत %s नेट %+.2f बुरा %s|TP %s ST %s समय %s|छूटी %s%s" % (
            "चालू" if (gr.get("cfg") or {}).get("on") else "बंद", gr.get("dir") or "-", gr.get("ema") or "-", gr.get("rsi") or "-", hm(gr["bar"]) if gr.get("bar") else "-",
            "%s %.2f ST %.2f TG %.2f अभी %s" % (po["side"], po["px"], po["stop"], po["tgt"], po.get("pnl")) if po else "खाली", tt.get("n", 0), tt.get("win", 0), tt.get("net") or 0,
            tt.get("worst"), tt.get("tp", 0), tt.get("stops", 0), tt.get("time", 0), gr.get("miss", 0), "|गड़बड़ " + gr["err"] if gr.get("err") else ""))
        for r in (gr.get("recent") or [])[-3:]:
            out.append("CG+|%s %s %.2f > %s %.2f|%s|%+.2f%%" % (hm(r["t0"]), r["side"], r["px"], hm(r["t"]), r["exit"], r["why"], r["net"]))
    wk = st.get("weekend") or {}
    if wk:   # B708: the weekend tool (paper, own book)
        tt, ru, th, hm = wk.get("tot") or {}, wk.get("rule") or {}, wk.get("this") or {}, lambda x: datetime.fromtimestamp(x, IST).strftime("%d-%m %H:%M")
        out.append("CW|%s|%s|खुले %d|इस वीकेंड बंद %+.2f खुला %+.2f|कुल %+.2f सौदे %s जीत %s वीकेंड %s|TP %s ST %s रवि %s देर %s|नियम %+.2f सौदे %s जीत %s छूटे %s%s" % (
            "चालू" if wk.get("on") else "बंद", "खिड़की खुली" if wk.get("inside") else "खिड़की " + hm(wk["start"]) if wk.get("start") else "-",
            len(wk.get("pos") or []), th.get("closed") or 0, th.get("open") or 0, tt.get("net") or 0, tt.get("n", 0), tt.get("win", 0), tt.get("wks", 0),
            tt.get("tp", 0), tt.get("stops", 0), tt.get("sun", 0), tt.get("late", 0), ru.get("net") or 0, ru.get("n", 0), ru.get("win", 0), ru.get("miss", 0),
            "|गड़बड़ " + wk["err"] if wk.get("err") else ""))
        for p in wk.get("pos") or []:
            out.append("CW+|%s %s %s %s @%s TG %s ST %s अभी %s" % ("नियम" if p["kind"] == "rule" else "हाथ", p["coin"], p["side"], p["size"], _r6(p["px"]), _r6(p["tgt"]), _r6(p["stop"]), p.get("pnl")))
    if st.get("last_err"):
        out.append("CE|" + st["last_err"][:120])
    return out


def _r6(x):
    return ("%.6g" % x) if isinstance(x, (int, float)) else "-"


def main():
    eng = Engine()
    eng.note("start")

    def watchdog():
        while True:
            time.sleep(60)
            if time.time() - eng.beat > 300:   # crypto doctor: a stuck loop restarts only this service (systemd Restart=always)
                os._exit(3)
    threading.Thread(target=watchdog, daemon=True).start()
    while True:
        try:
            wait = eng.once()
        except Exception as exc:
            eng.err += 1
            eng.last_err = "loop %s" % type(exc).__name__
            wait = 30
        time.sleep(wait)


if __name__ == "__main__":
    sys.exit(main())

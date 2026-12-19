"""B274 trade advisor (pure functions, no network, no orders): suggested stop-loss / target before an order, and a continuous
HOLD / RAISE_STOP / EXTEND_TARGET / AVERAGE_OK / AVERAGE_NO / REVIEW / EXIT opinion on every open paper order.

It is an opinion computed from candles, daily history, the six boxes and the news colour. It is never a promise of profit and it
never places, changes or closes an order by itself."""
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
DIRS = {"BULLISH": 1, "BEARISH": -1}


def _day(t):
    return datetime.fromtimestamp(t, IST).date()


def resample(bars, minutes, now):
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
    return [b for b in out if b[0] + size <= now]


def atr(bars, n=14):
    if len(bars) < n + 1:
        return None
    trs = [max(b[2] - b[3], abs(b[2] - p[4]), abs(b[3] - p[4])) for p, b in zip(bars[-n - 1:-1], bars[-n:])]
    return sum(trs) / len(trs)


def lean_dir(b, s):
    if type(b) in (int, float) and type(s) in (int, float):
        return 1 if b - s >= 10 else -1 if s - b >= 10 else 0
    return None


def daily_profile(daily, today):
    """5/10/30-day behaviour from completed daily candles (today's partial candle is ignored)."""
    done = [b for b in (daily or []) if _day(b[0]) < today]
    if len(done) < 5:
        return None
    rng = lambda xs: sum(b[2] - b[3] for b in xs) / len(xs)
    last30 = done[-30:]
    return {"atr14": atr(done, 14) or rng(done[-5:]), "range5": rng(done[-5:]), "range10": rng(done[-10:]),
            "range30": rng(last30), "prev_high": done[-1][2], "prev_low": done[-1][3], "prev_close": done[-1][4],
            "move5": done[-1][4] - done[-5][4], "move30": done[-1][4] - last30[0][4],
            "hi30": max(b[2] for b in last30), "lo30": min(b[3] for b in last30), "days": len(done)}


def build_context(bars, daily, box_row, scan_row, tone, now):
    """Everything the advisor needs about ONE name; None when the candles are too thin."""
    done = [b for b in (bars or []) if b[0] + 60 <= now]
    if len(done) < 30:
        return None
    today = _day(done[-1][0])
    day = [b for b in done if _day(b[0]) == today]
    five = resample(done, 5, now)
    vol = sum(b[5] for b in day)
    vwap = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in day) / vol if vol > 0 else None
    prof = daily_profile(daily, today)
    ctx = {"price": done[-1][4], "ts": done[-1][0], "vwap": vwap, "atr5": atr(five, 14) or atr(done, 14),
           "day_high": max(b[2] for b in day), "day_low": min(b[3] for b in day), "profile": prof,
           "box": box_row or {}, "scan": scan_row or {}, "tone": tone, "bars": done, "five": five}
    sup, res = set(), set()
    p = ctx["price"]
    for v in ([prof["prev_high"], prof["prev_low"], prof["hi30"], prof["lo30"]] if prof else []) + [ctx["day_high"], ctx["day_low"]] + ([vwap] if vwap else []):
        (res if v > p else sup).add(round(v, 2))
    last = five[-60:]
    for i in range(2, len(last) - 2):          # 5-minute swing points
        if last[i][2] == max(x[2] for x in last[i - 2:i + 3]):
            (res if last[i][2] > p else sup).add(round(last[i][2], 2))
        if last[i][3] == min(x[3] for x in last[i - 2:i + 3]):
            (res if last[i][3] > p else sup).add(round(last[i][3], 2))
    ctx["res"], ctx["sup"] = sorted(res), sorted(sup, reverse=True)
    return ctx


def agreement(ctx, d):
    """Independent checks for direction d (+1 up / -1 down): True = supports, False = against, None = no evidence."""
    p, checks = ctx["price"], []
    scan = ctx["scan"] or {}
    for tf in ("1m", "5m", "15m"):
        fr = scan.get(tf)
        checks.append((tf, None if not fr or fr.get("bias") not in DIRS else DIRS[fr["bias"]] == d))
    checks.append(("vwap", None if not ctx["vwap"] else (p > ctx["vwap"]) == (d > 0)))
    prof = ctx["profile"]
    checks.append(("prev_close", None if not prof else (p > prof["prev_close"]) == (d > 0)))
    checks.append(("trend5d", None if not prof else (prof["move5"] > 0) == (d > 0)))
    checks.append(("trend30d", None if not prof else (prof["move30"] > 0) == (d > 0)))
    last = [b[4] for b in ctx["bars"][-8:]]
    checks.append(("momentum", None if len(last) < 8 else ((last[-1] - last[0]) > 0) == (d > 0) if last[-1] != last[0] else None))
    box = ctx["box"]
    for k in ("T", "C", "F", "O"):
        v = lean_dir((box.get(k) or {}).get("b"), (box.get(k) or {}).get("s"))
        checks.append((k, None if v in (None, 0) else v == d))
    m60 = ((box.get("M") or {}).get("h60") or {}).get("lean")
    checks.append(("M60", None if m60 not in DIRS else DIRS[m60] == d))
    tone = ctx["tone"]
    checks.append(("news", None if tone not in ("GOOD", "BAD") else (tone == "GOOD") == (d > 0)))
    used = [(n, ok) for n, ok in checks if ok is not None]
    yes = [n for n, ok in used if ok]
    return {"yes": yes, "no": [n for n, ok in used if not ok], "n": len(used),
            "pct": round(100 * len(yes) / len(used)) if used else None}


def suggest(side, ctx):
    """Before the order: stop-loss and target from candle structure and the daily range, with a plain verdict."""
    d = 1 if side == "BUY" else -1
    p, a5 = ctx["price"], ctx["atr5"]
    prof = ctx["profile"]
    if not a5 or not prof:
        return {"ok": False, "reason": "सलाह के लिए कैंडल या दैनिक इतिहास अभी कम है"}
    a_d = prof["atr14"]
    floor_d, cap_d = 1.2 * a5, min(0.5 * a_d, 3.5 * a5)
    structure = [x for x in (ctx["sup"] if d > 0 else ctx["res"]) if floor_d <= abs(p - x) <= cap_d]
    if structure:
        near = structure[0]
        stop = near - d * 0.25 * a5
        basis = "पास का %s %.2f के बाहर" % ("सपोर्ट" if d > 0 else "रेज़िस्टेंस", near)
    else:
        stop = p - d * 1.5 * a5
        basis = "1.5 × 5-मिनट ATR"
    risk = abs(p - stop)
    ahead = [x for x in (ctx["res"] if d > 0 else ctx["sup"]) if abs(x - p) >= 1.5 * risk]
    room = max(0.0, prof["range10"] - (ctx["day_high"] - ctx["day_low"]))
    if ahead and abs(ahead[0] - p) <= max(prof["range10"], 1.5 * risk):
        target, tbasis = ahead[0], "अगला %s %.2f" % ("रेज़िस्टेंस" if d > 0 else "सपोर्ट", ahead[0])
    else:
        target, tbasis = p + d * max(1.5 * risk, 0.6 * prof["range10"]), "10-दिन की औसत चाल का हिस्सा"
    rr = abs(target - p) / risk if risk else 0
    ag = agreement(ctx, d)
    pct = ag["pct"] if ag["pct"] is not None else 0
    notes = []
    if rr < 1.5:
        notes.append("जोखिम:लाभ 1:1.5 से कम")
    if room < 0.3 * prof["range10"]:
        notes.append("आज की औसत चाल लगभग पूरी हो चुकी, आगे कम जगह")
    if ag["n"] < 6:
        notes.append("सबूत कम (%d जाँचें)" % ag["n"])
    verdict = "सही" if pct >= 65 and rr >= 1.5 and ag["n"] >= 6 and room >= 0.3 * prof["range10"] else "न लें" if pct < 45 else "सावधान"
    return {"ok": True, "side": side, "price": round(p, 2), "stop": round(stop, 2), "target": round(target, 2),
            "rr": round(rr, 2), "risk_per_unit": round(risk, 2), "agree_pct": pct, "yes": ag["yes"], "no": ag["no"],
            "verdict": verdict, "stop_basis": basis, "target_basis": tbasis, "notes": notes,
            "day_range_left": round(room, 2), "avg_range": {"5d": round(prof["range5"], 2), "10d": round(prof["range10"], 2), "30d": round(prof["range30"], 2)}}


def assess(pos, ctx, now, last_price=None):
    """After the order: one opinion on one OPEN position. `pos` is the paper position dict."""
    kind_opt = pos.get("kind") == "OPTION"
    d_pos = 1 if pos.get("side") == "BUY" else -1
    d_mkt = (1 if "CE" in str(pos.get("symbol", "")).split() else -1) if kind_opt else d_pos   # option BUY: CE wants up, PE wants down
    px = last_price if last_price else ctx["price"]
    fills = pos.get("fills") or []
    avg = (sum(f["price"] * f["qty"] for f in fills) / sum(f["qty"] for f in fills)) if fills else pos["entry"]
    stop_locked = bool(pos.get("stop")) and (pos["stop"] - avg) * d_pos >= 0   # B387: stop already at/above cost -> 1 R must not collapse to ~0
    unit = abs(avg - pos["stop"]) if (pos.get("stop") and not stop_locked) else (0.2 * avg if kind_opt else 1.5 * (ctx["atr5"] or 0.01 * avg))
    unit = unit or 0.01 * avg
    r = (px - avg) * d_pos / unit
    ag = agreement(ctx, d_mkt)
    pct = ag["pct"] if ag["pct"] is not None else 50
    enough = ag["n"] >= 6
    good, bad = enough and pct >= 60, enough and pct <= 40
    held_min = (now - (pos.get("opened_at") or now)) / 60
    stop, target = pos.get("stop"), pos.get("target")
    reasons = ["%d%% संकेत आपकी दिशा में (%s)" % (pct, ", ".join(ag["yes"][:6]) or "-"),
               "R = %+.2f (1 R = %.2f)" % (r, unit)]
    if ag["no"]:
        reasons.append("विपरीत: " + ", ".join(ag["no"][:6]))
    out = {"id": pos["id"], "symbol": pos["symbol"], "px": round(px, 2), "r": round(r, 2), "agree_pct": pct,
           "yes": ag["yes"], "no": ag["no"], "new_stop": None, "new_target": None}

    def done(action, level, title, extra=None):
        out.update(action=action, level=level, title=title, reasons=reasons + (extra or []))
        return out
    if kind_opt and not last_price:   # B346: no live option price yet -> the underlying's price must never stand in for it (it gave R=+158 and a 'raise stop' above the premium)
        out["r"] = None
        return done("HOLD", "watch", "भाव का इंतज़ार: ऑप्शन का ताज़ा भाव आते ही सलाह मिलेगी", ["ऑप्शन का भाव अभी नहीं आया, इसलिए सलाह रुकी है"])
    near_stop = stop is not None and abs(px - stop) <= 0.2 * unit
    if bad and (r < 0.5 or near_stop):
        return done("EXIT", "act", "निकल जाइए: बाज़ार उलटा, इस ऑर्डर में संभावना घट गई")
    if bad:
        return done("EXIT", "act", "मुनाफ़ा बचाकर निकलिए: बाज़ार पलट रहा है")
    if -0.8 <= r <= -0.25 and not pos.get("averaged") and pos.get("levels"):
        if pct >= 65 and "15m" in ag["yes"]:
            return done("AVERAGE_OK", "watch", "एवरेजिंग ठीक: दिशा और बड़ा ढाँचा अब भी आपके साथ")
        if pct < 50:
            return done("AVERAGE_NO", "act", "एवरेजिंग मत कीजिए: संकेत कमज़ोर हैं")
    if r >= 1 and good and stop is not None:
        lock = avg + d_pos * (0.5 * unit if r < 2 else 1.0 * unit)
        better = (lock > stop) if d_pos > 0 else (lock < stop)
        if better:
            out["new_stop"] = round(lock, 2)
            return done("RAISE_STOP", "act", "स्टॉप-लॉस ऊपर कीजिए ताकि मुनाफ़ा सुरक्षित रहे")
    if target is not None and stop is not None and not bad:   # B387: profit protection by progress to the target (owner 4 Dec: hold, never cut a loss, but lock gains)
        total = abs(target - avg)
        prog = ((px - avg) * d_pos / total) if total else 0
        if prog >= 0.5:
            lock = avg + d_pos * (0.4 * total if prog >= 0.75 else 0.0)
            better = (lock > stop) if d_pos > 0 else (lock < stop)
            safe = (lock < px) if d_pos > 0 else (lock > px)
            if better and safe:
                out["new_stop"] = round(lock, 2)
                return done("RAISE_STOP", "act", "आधे से ज़्यादा रास्ता तय: स्टॉप %s ले आइए" % ("लागत पर" if prog < 0.75 else "मुनाफ़े के 40% पर"))
    if target is not None and good and not kind_opt:
        total = abs(target - avg)
        if total > 0 and abs(px - avg) >= 0.75 * total and (px - avg) * d_pos > 0:
            ahead = [x for x in (ctx["res"] if d_pos > 0 else ctx["sup"]) if (x - target) * d_pos > 0.5 * unit]
            new_t = ahead[0] if ahead else target + d_pos * 0.75 * unit
            out["new_target"] = round(new_t, 2)
            return done("EXTEND_TARGET", "watch", "टारगेट बढ़ाया जा सकता है: चाल मज़बूत है")
    if held_min >= 90 and abs(r) < 0.3:
        return done("REVIEW", "watch", "90 मिनट से ऑर्डर कहीं नहीं गया: एक बार विचार कीजिए")
    if not enough:
        return done("HOLD", "watch", "होल्ड, पर सबूत कम हैं")
    if pct < 55:
        return done("REVIEW", "watch", "सावधान: संकेत मिले-जुले हैं, ऑर्डर पर नज़र रखिए")
    return done("HOLD", "ok", "होल्ड कीजिए: सब ठीक चल रहा है")


# ---- B275: option premium entry plan ("buy now, wait for a dip, or do not buy" and the most you should pay) ----
import math


def _cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_price(spot, strike, years, vol, call):
    """Black-Scholes premium (zero rate); used only to translate underlying levels into premium levels."""
    intrinsic = max(spot - strike, 0.0) if call else max(strike - spot, 0.0)
    if years <= 0 or vol <= 0 or spot <= 0:
        return intrinsic
    sd = vol * math.sqrt(years)
    d1 = (math.log(spot / strike) + 0.5 * sd * sd) / sd
    d2 = d1 - sd
    return spot * _cdf(d1) - strike * _cdf(d2) if call else strike * _cdf(-d2) - spot * _cdf(-d1)


def implied_vol(premium, spot, strike, years, call):
    intrinsic = max(spot - strike, 0.0) if call else max(strike - spot, 0.0)
    if premium <= intrinsic + 1e-6 or years <= 0:
        return None
    lo, hi = 0.01, 4.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if bs_price(spot, strike, years, mid, call) < premium:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def option_entry(call, spot, strike, expiry_ts, premium, ctx, now):
    """Entry plan for BUYING one option contract. `ctx` is the underlying's context. Not a prediction: an arithmetic plan."""
    years = max(expiry_ts - now, 300) / (365 * 86400.0)
    iv = implied_vol(premium, spot, strike, years, call)
    if iv is None:
        return {"ok": False, "reason": "प्रीमियम से अस्थिरता (IV) नहीं निकल सकी: प्रीमियम केवल इंट्रिंसिक के बराबर है"}
    d = 1 if call else -1
    base = suggest("BUY" if call else "SELL", ctx)
    if not base.get("ok"):
        return {"ok": False, "reason": base.get("reason")}
    price_at = lambda s: bs_price(s, strike, years, iv, call)
    stop_p, target_p = price_at(base["stop"]), price_at(base["target"])
    rr_now = (target_p - premium) / (premium - stop_p) if premium > stop_p else 0.0
    max_pay = (target_p + 1.5 * stop_p) / 2.5          # above this the risk:reward falls under 1:1.5
    delta = (price_at(spot * 1.001) - price_at(spot * 0.999)) / (spot * 0.002)
    a5 = ctx["atr5"]
    cands = [x for x in (ctx["sup"] if call else ctx["res"]) if 0.6 * a5 <= abs(spot - x) <= 2.5 * a5][:2]
    wait = []
    for lv in cands:
        w = price_at(lv)
        if w > stop_p:
            wait.append({"underlying": round(lv, 2), "premium": round(w, 2),
                         "rr": round((target_p - w) / (w - stop_p), 2) if w > stop_p else None})
    ext = ((spot - ctx["vwap"]) * d / a5) if ctx.get("vwap") else 0.0
    pct = base["agree_pct"]
    days = (expiry_ts - now) / 86400.0
    notes = []
    if days <= 1:
        notes.append("एक्सपायरी का दिन: समय-क्षय तेज़ है, ज़्यादा देर रुकने का नुकसान है")
    if ext > 1.5:
        notes.append("अंडरलाइंग VWAP से %.1f ATR आगे निकल चुका है (%s हुआ)" % (ext, "चढ़ा" if call else "गिरा"))   # B622d: PE side says fallen
    if base["verdict"] == "न लें" or pct < 45:
        plan = "AVOID"
        text = "अभी न लगाएँ: बाज़ार इस दिशा में साथ नहीं (%d%% संकेत)" % pct
    elif ext > 1.5 and wait and pct >= 55:
        plan = "WAIT"
        text = "रुककर लगाइए: अंडरलाइंग %s हुआ है। पुलबैक पर प्रीमियम लगभग %.2f तक आ सकता है (पक्का नहीं)" % (("चढ़ा" if call else "गिरा"), wait[0]["premium"])
    elif ext > 1.5 and pct >= 55:
        plan = "WAIT"
        text = "रुकिए: अंडरलाइंग बहुत %s हुआ है, पुलबैक का इंतज़ार कीजिए। जल्दी लेनी ही हो तो %.2f से ऊपर नहीं" % (("चढ़ा" if call else "गिरा"), max_pay)
    elif rr_now >= 1.5 and pct >= 60:
        plan = "NOW"
        text = "अभी लगा सकते हैं, पर %.2f से ऊपर नहीं" % max_pay
    elif wait and pct >= 55:
        plan = "WAIT"
        text = "थोड़ा रुकिए: बेहतर प्रीमियम लगभग %.2f पर मिल सकता है" % wait[0]["premium"]
    else:
        plan = "AVOID" if pct < 55 else "WAIT"
        text = "सावधान: जोखिम:लाभ अभी कमज़ोर है, %.2f से नीचे का भाव मिले तभी लगाइए" % max_pay
    return {"ok": True, "plan": plan, "ext": round(ext, 2), "text": text, "premium": round(premium, 2), "iv": round(iv, 3), "delta": round(delta, 3),
            "stop_premium": round(stop_p, 2), "target_premium": round(target_p, 2), "rr_now": round(rr_now, 2),
            "max_pay": round(max_pay, 2), "wait": wait, "agree_pct": pct, "verdict": base["verdict"], "yes": base["yes"], "no": base["no"],
            "underlying_stop": base["stop"], "underlying_target": base["target"], "days_to_expiry": round(days, 2), "notes": notes}


def auto_protect_changes(pos, item):
    """B387: edits (for paper.edit_levels) that the advisor's opinion allows to apply BY ITSELF to an open position:
    stop only ever moves toward profit and stays on the safe side of the live price; target only ever moves further out. NEVER an exit."""
    if not isinstance(item, dict) or not isinstance(pos, dict):
        return {}
    buy = pos.get("side") == "BUY"
    px = item.get("px")
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v == v
    out = {}
    ns, cur = item.get("new_stop"), pos.get("stop")
    if item.get("action") == "RAISE_STOP" and num(ns) and num(cur) and num(px) and ((cur < ns < px) if buy else (px < ns < cur)):
        out["stop"] = round(float(ns), 2)
    nt, ct = item.get("new_target"), pos.get("target")
    if item.get("action") == "EXTEND_TARGET" and num(nt) and num(ct) and ((nt > ct) if buy else (nt < ct)):
        out["target"] = round(float(nt), 2)
    return out

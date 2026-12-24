"""B248: pure maths for the friendly option order ticket (no I/O, no orders).

BUY: stop below entry, target above. SELL: mirrored. Money is premium x units.
"""
import math

WINDOWS = (("OPEN_VOLATILE", 555, 585, "bad", "9:15–9:45 झटकों का समय • नई एंट्री से बचें"),
           ("SETTLING", 585, 600, "warn", "9:45–10:00 शांत हो रहा है • इंतज़ार बेहतर"),
           ("BEST_TREND", 600, 690, "good", "10:00–11:30 आम तौर पर दिशा साफ़ • बेहतर समय"),
           ("MIDDAY_QUIET", 690, 810, "bad", "11:30–13:30 ठंडी/बग़ल की चाल • टारगेट कम लगता है"),
           ("AFTERNOON", 810, 900, "warn", "13:30–15:00 ठीक • थीटा तेज़"),
           ("LATE_RISKY", 900, 931, "bad", "15:00 के बाद नई एंट्री जोखिम भरी"))


def time_hint(ts):
    """(window, level, hindi text) for an epoch time. General market-hours table, NOT measured on this account."""
    from datetime import datetime, timezone, timedelta
    t = datetime.fromtimestamp(ts, timezone(timedelta(hours=5, minutes=30)))
    m = t.hour * 60 + t.minute
    for name, a, b, lvl, msg in WINDOWS:
        if a <= m < b:
            return name, lvl, msg
    return "OTHER", "bad", "बाज़ार का नियमित समय नहीं"


def _num(x):
    try:
        v = float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None

def price_from_pct(entry, pct, side, kind):
    """kind 'sl' or 'tg'. Returns price or None."""
    e, p = _num(entry), _num(pct)
    if e is None or p is None or e <= 0 or p <= 0:
        return None
    sign = 1 if side == "BUY" else -1
    move = -sign if kind == "sl" else sign
    price = e * (1 + move * p / 100.0)
    return round(price, 2) if price > 0 else None

def pct_from_price(entry, price, side, kind):
    """Percent distance in the correct direction; None if price is on the wrong side."""
    e, q = _num(entry), _num(price)
    if e is None or q is None or e <= 0 or q <= 0:
        return None
    sign = 1 if side == "BUY" else -1
    move = -sign if kind == "sl" else sign
    pct = (q - e) / e * 100.0 * move
    return round(pct, 2) if pct > 0 else None

def ticket_summary(entry, side, lots, unit, sl_price, tg_price):
    """Rupee view. Every field None when inputs are invalid."""
    e, q, u = _num(entry), None, None
    try:
        q = int(lots); u = int(unit)
    except (TypeError, ValueError):
        return {"valid": False, "reason": "lots/unit"}
    if e is None or e <= 0 or q <= 0 or u <= 0:
        return {"valid": False, "reason": "entry/lots/unit"}
    qty = q * u
    sl, tg = _num(sl_price), _num(tg_price)
    sign = 1 if side == "BUY" else -1
    out = {"valid": True, "qty": qty, "invested": round(e * qty, 2),
           "max_loss": round(e * qty, 2) if side == "BUY" else None,
           "loss": None, "profit": None, "rr": None, "sl_ok": False, "tg_ok": False}
    if sl is not None and sl > 0 and (sl - e) * sign < 0:
        out["sl_ok"] = True
        out["loss"] = round(abs(e - sl) * qty, 2)
    if tg is not None and tg > 0 and (tg - e) * sign > 0:
        out["tg_ok"] = True
        out["profit"] = round(abs(tg - e) * qty, 2)
    if out["loss"] and out["profit"]:
        out["rr"] = round(out["profit"] / out["loss"], 1)
    return out


def averaging_scenarios(entry, lots, unit, levels, stop, target, target_avg, stop_avg=None):
    """Rupee view for 'no averaging' and after each owner-typed level (BUY only, same contract).

    levels: [(price, lots), ...] any order. Returns [] on invalid input. Each row:
    label, lots, qty, avg, invested, loss_at_stop, profit_at_target, target.
    """
    e, s, t = _num(entry), _num(stop), _num(target)
    try:
        q0, u = int(lots), int(unit)
    except (TypeError, ValueError):
        return []
    if None in (e, s, t) or e <= 0 or q0 <= 0 or u <= 0 or not (s < e < t):
        return []
    lv = []
    for price, n in levels or []:
        p, k = _num(price), None
        try:
            k = int(n)
        except (TypeError, ValueError):
            pass
        if p is not None and k and k > 0 and s < p < e:
            lv.append((p, k))
    lv.sort(key=lambda x: -x[0])
    ta = _num(target_avg)
    sa = _num(stop_avg)
    if sa is not None and (not lv or not 0 < sa < lv[-1][0]):
        return []
    rows = []
    qty, cost = q0 * u, e * q0 * u
    def row(label, n_lots, q, c, tgt, stp):
        avg = c / q
        return {"label": label, "lots": n_lots, "qty": q, "avg": round(avg, 2), "invested": round(c, 2),
                "stop": stp, "loss_at_stop": round((avg - stp) * q, 2),
                "target": tgt, "profit_at_target": (round((tgt - avg) * q, 2) if tgt and tgt > avg else None)}
    rows.append(row("औसत नहीं", q0, qty, cost, t, s))
    n_lots = q0
    for i, (p, k) in enumerate(lv, 1):
        n_lots += k
        qty += k * u
        cost += p * k * u
        rows.append(row("स्तर %d के बाद (₹%g)" % (i, p), n_lots, qty, cost, ta if ta else t, sa if sa is not None else s))
    return rows


def strike_owner(owner, name, choice, date):
    """B684: does the strike in the ticket still belong to this name and expiry? -> (keep, new owner to store).
    owner = [name, expiry choice, expiry date] saved with the strike. An expiry date that is not loaded yet ("") is compared by the
    choice (Nearest / Next / Manual), so a plain reload of the same name never empties the box; a strike without an owner is not kept."""
    now = [str(name or ""), str(choice or ""), str(date or "")]
    if not (isinstance(owner, (list, tuple)) and len(owner) == 3) or owner[0] != now[0]:
        return False, now
    if owner[2] and now[2]:
        return owner[2] == now[2], now
    if owner[1] != now[1]:
        return False, now
    return True, [now[0], now[1], now[2] or str(owner[2] or "")]

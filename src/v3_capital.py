"""B282 capital, risk and sizing maths (pure, no Flet, no network, no orders). All numbers are the owner's paper capital: it starts at the
chosen amount EVERY day (yesterday's loss never carries over); the day's realised P&L and money in open orders change what is free now."""


def _n(x):
    return x if type(x) in (int, float) and x == x and abs(x) != float("inf") else None


def day_summary(capital, orders, risk_pct=1.0):
    """capital: owner's chosen amount. orders: server book rows (open ones + today's closed). Returns a dict for the Home/Risk cards."""
    cap = _n(capital) or 0.0
    invested = max_loss = floating = realised = 0.0
    open_n = closed_n = 0
    worst = None
    for o in orders or []:
        qty = _n(o.get("qty")) or 0
        if o.get("status") == "CLOSED":
            closed_n += 1
            _net = _n(o.get("net_pnl"))   # B360: after-costs result, the same number the order dashboard uses (Home showed the gross one: 8,376 vs 5,966)
            realised += _net if _net is not None else (_n(o.get("pnl")) or 0.0)
            continue
        if o.get("status") != "OPEN":   # B357: waiting (PENDING) and cancelled orders hold no money and are not open trades
            continue
        open_n += 1
        entry = _n(o.get("entry")) or 0.0
        _inv = _n(o.get("invested"))   # B361: the server's own money-in-use (fills minus partial sells) when it sends one
        invested += _inv if _inv is not None else entry * qty
        stop = _n(o.get("stop"))
        sign = 1 if o.get("side") == "BUY" else -1
        if stop is not None and entry:
            loss = max(0.0, (entry - stop) * sign) * qty
            max_loss += loss
        fp = _n(o.get("floating_pnl")) or 0.0
        floating += fp
        if worst is None or fp < worst[1]:
            worst = (o.get("symbol"), fp)
    equity = cap + realised + floating
    free = cap + realised - invested
    limit = cap * (_n(risk_pct) or 0) / 100.0
    warns = []
    if cap <= 0:
        warns.append("पूँजी Settings में डालें")
    else:
        if free < 0:
            warns.append("लगी रकम पूँजी से ज़्यादा है")
        if limit and max_loss > limit * max(1, open_n):
            warns.append("कुल जोखिम तय सीमा से ऊपर")
        if (realised + floating) < -0.03 * cap:
            warns.append("आज का नुकसान पूँजी के 3% से ऊपर — नया ऑर्डर सोचकर लगाएँ")
    return {"capital": cap, "free": free, "invested": invested, "max_loss": max_loss, "max_loss_pct": (100 * max_loss / cap) if cap else None,
            "floating": floating, "realised": realised, "day_pnl": realised + floating, "equity": equity, "open": open_n, "closed": closed_n,
            "worst": worst, "risk_limit_per_trade": limit, "warnings": warns}


def size_for_risk(capital, risk_pct, entry, stop, unit=1, free=None, max_lots=None):
    """Most lots/units the owner's risk % allows when the stop is hit; also capped by free money. Returns dict or None."""
    cap, rp, e, s = _n(capital), _n(risk_pct), _n(entry), _n(stop)
    u = _n(unit) or 1
    if not cap or not rp or not e or s is None or e <= 0 or u <= 0:
        return None
    per_unit = abs(e - s)
    if per_unit <= 0:
        return None
    risk_money = cap * rp / 100.0
    by_risk = int(risk_money // (per_unit * u))
    by_cash = int(((free if _n(free) is not None else cap) // (e * u)))
    lots = max(0, min(by_risk, by_cash))
    capped = bool(max_lots) and lots > max_lots   # B305: owner's own ceiling (6 lots) on top of risk % and free money
    if capped:
        lots = int(max_lots)
    return {"lots": lots, "by_risk": by_risk, "by_cash": by_cash, "risk_money": risk_money, "loss_at_stop": lots * per_unit * u, "invested": lots * e * u,
            "limited_by": ("आपकी तय सीमा" if capped else "जोखिम %" if by_risk <= by_cash else "बची पूँजी")}


def cash_vs_option(spot, stop_u, target_u, unit, premium, stop_p, target_p, buy=True):
    """Same lot, same idea: put the money in the share (cash) or in the option (premium). Plain numbers + a one-line leaning (not a guarantee)."""
    v = [_n(x) for x in (spot, stop_u, target_u, unit, premium, stop_p, target_p)]
    if any(x is None or x <= 0 for x in v):
        return None
    spot, stop_u, target_u, unit, prem, stop_p, target_p = v
    sign = 1 if buy else -1
    cash = {"cost": spot * unit, "profit": (target_u - spot) * sign * unit, "loss": (spot - stop_u) * sign * unit}
    opt = {"cost": prem * unit, "profit": (target_p - prem) * unit, "loss": (prem - stop_p) * unit}
    if cash["profit"] <= 0 or cash["loss"] <= 0 or opt["profit"] <= 0 or opt["loss"] <= 0:
        return None
    cash["rr"] = cash["profit"] / cash["loss"]
    opt["rr"] = opt["profit"] / opt["loss"]
    cash["ret"] = 100 * cash["profit"] / cash["cost"]
    opt["ret"] = 100 * opt["profit"] / opt["cost"]
    if opt["rr"] >= cash["rr"] * 1.15 and opt["cost"] < cash["cost"]:
        pick, why = "ऑप्शन", "कम पैसे में समान चाल का बेहतर जोखिम:इनाम"
    elif cash["rr"] >= opt["rr"] * 1.15:
        pick, why = "कैश", "ऑप्शन का जोखिम:इनाम कमज़ोर (समय/IV की क़ीमत)"
    else:
        pick, why = "बराबर", "दोनों में जोखिम:इनाम लगभग बराबर — कम पैसे वाला ऑप्शन, पर समय की क़ीमत याद रखें"
    return {"cash": cash, "option": opt, "pick": pick, "why": why}


def averaging_plan(premium, stop_p, target_p, wait):
    """Average levels from the advisor's pull-back list. After averaging the stop stays at the same invalidation level; shows the new average."""
    out = []
    e, s, t = _n(premium), _n(stop_p), _n(target_p)
    if not e or s is None or not t:
        return out
    for w in wait or []:
        p = _n((w or {}).get("premium"))
        if not p or p <= s or p >= e:
            continue
        avg = (e + p) / 2.0
        out.append({"level": round(p, 2), "avg_after": round(avg, 2), "stop": round(s, 2), "target": round(t, 2),
                    "rr_after": round((t - avg) / (avg - s), 2) if avg > s else None})
    return out[:2]

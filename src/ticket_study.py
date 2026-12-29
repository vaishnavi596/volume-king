"""B305: ticket hints from the nightly move study (how often a swing reached X points). Pure; display only, never fills a field by itself."""
LOT_CAPS = (6, 6, 4)   # owner's limit: entry lots, average-1 lots, average-2 lots


def reach_share(cdf, points):
    """Share (0..1) of swings that reached at least `points` (linear between rows of the [[pts, share], ...] table)."""
    try:
        pts = [(float(a), float(b)) for a, b in cdf]
        points = float(points)
    except (TypeError, ValueError):
        return None
    if not pts or points != points:
        return None
    if points <= 0:
        return 1.0
    if points <= pts[0][0]:
        return pts[0][1] + (1.0 - pts[0][1]) * (pts[0][0] - points) / pts[0][0]
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if a <= points <= b:
            return x + (y - x) * (points - a) / (b - a)
    return pts[-1][1] * 0.5


def _n(v):
    try:
        f = float(v)
        return f if f == f and abs(f) != float("inf") else None
    except (TypeError, ValueError):
        return None


def swings_of(study, symbol):
    try:
        sw = ((study or {}).get("symbols") or {}).get(symbol, {}).get("swings")
        return sw if isinstance(sw, dict) and sw.get("cdf") else None
    except AttributeError:
        return None


def hint_lines(study, symbol, entry, sl, tg, delta, limit=None):
    """-> {"wait": [...], "sl": [...], "tg": [...]} spec lines {"text","tone"} (tone: good / warn / bad / muted).
    Option premium moves about `delta` x the underlying, so premium distance / delta = underlying points."""
    out = {"wait": [], "sl": [], "tg": []}
    sw = swings_of(study, symbol)
    d, e = _n(delta), _n(entry)
    if not sw:
        for k in ("tg",):   # B713: said once on the ticket, was under three fields
            out[k].append({"text": "25 दिन के स्विंग के आँकड़े अभी जमा हो रहे हैं", "tone": "muted"})
        return out
    if not d or d <= 0 or not e or e <= 0:
        return out
    days = sw.get("days", "?")

    def share(prem_gap):
        pts = abs(prem_gap) / d
        return pts, reach_share(sw["cdf"], pts)

    lim = _n(limit)
    if lim and lim < e:
        pts, sh = share(e - lim)
        if sh is not None:
            out["wait"].append({"text": "प्रतीक्षा-भाव तक उतरने को अंडरलाइंग ~%d अंक नीचे जाना होगा • %d दिन में इतना स्विंग %d%% बार आया" % (round(pts), days, round(sh * 100)),
                                "tone": "good" if sh >= 0.4 else "warn" if sh >= 0.15 else "bad"})
    s = _n(sl)
    if s and s < e:
        pts, sh = share(e - s)
        if sh is not None:
            out["sl"].append({"text": "SL तक अंडरलाइंग ~%d अंक उल्टा चाहिए • %d दिन में इतना उल्टा स्विंग %d%% बार आया (यानी इतनी बार SL कटता)" % (round(pts), days, round(sh * 100)),
                              "tone": "bad" if sh >= 0.5 else "warn" if sh >= 0.25 else "good"})
    t = _n(tg)
    if t and t > e:
        pts, sh = share(t - e)
        if sh is not None:
            out["tg"].append({"text": "टारगेट को अंडरलाइंग ~%d अंक चढ़ना होगा • %d दिन में इतना स्विंग %d%% बार आया%s" % (
                round(pts), days, round(sh * 100), " • बहुत दूर" if sh < 0.1 else ""), "tone": "good" if sh >= 0.4 else "warn" if sh >= 0.15 else "bad"})
    return out


def lot_cap_lines(lots, lv1, lv2):
    """Soft warnings (never a block) when typed lots pass the owner's 6/6/4 limit."""
    out = []
    for name, v, cap in (("पहली खरीद", lots, LOT_CAPS[0]), ("औसत 1", lv1, LOT_CAPS[1]), ("औसत 2", lv2, LOT_CAPS[2])):
        n = _n(v)
        if n is not None and n > cap:
            out.append({"text": "⚠ %s: %d लॉट — आपकी तय सीमा %d" % (name, n, cap), "tone": "bad"})
    return out


def scenario_rows(entry, lots, unit, avg_rows, sl, tg):
    """The three situations: only first buy / first + avg1 / first + avg1 + avg2.
    avg_rows = [(price, lots), ...] (filled ones only, in order). Returns list of dicts with plain numbers."""
    e, l, u = _n(entry), _n(lots), _n(unit)
    s, t = _n(sl), _n(tg)
    if not (e and l and u):
        return []
    rows, tot_l, tot_cost = [], 0.0, 0.0
    steps = [(e, l)] + [(float(p), float(n)) for p, n in avg_rows if _n(p) and _n(n) and float(n) > 0]
    names = ["सिर्फ़ पहली खरीद", "पहली + औसत 1", "पहली + औसत 1 + औसत 2"]
    for i, (p, n) in enumerate(steps[:3]):
        tot_l += n
        tot_cost += p * n * u
        qty = tot_l * u
        avg = tot_cost / qty
        rows.append({"name": names[i], "lots": tot_l, "avg": round(avg, 2), "invested": round(tot_cost),
                     "profit": round((t - avg) * qty) if t else None, "loss": round((avg - s) * qty) if s else None})
    return rows


import math


def _cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_price(spot, strike, years, vol, call):
    """Black-Scholes premium (zero rate) - same arithmetic the server advice uses; only turns underlying levels into premium levels."""
    intrinsic = max(spot - strike, 0.0) if call else max(strike - spot, 0.0)
    if years <= 0 or vol <= 0 or spot <= 0:
        return intrinsic
    sd = vol * math.sqrt(years)
    d1 = (math.log(spot / strike) + 0.5 * sd * sd) / sd
    d2 = d1 - sd
    return spot * _cdf(d1) - strike * _cdf(d2) if call else strike * _cdf(-d2) - spot * _cdf(-d1)


def solve_spot(premium, strike, years, vol, call):
    """Underlying that gives `premium` at this vol (the server derived the vol from that same underlying, so this recovers it)."""
    lo, hi = strike * 0.5, strike * 1.5
    for _ in range(80):
        mid = (lo + hi) / 2
        px = bs_price(mid, strike, years, vol, call)
        if (px < premium) == call:      # call: price rises with spot; put: falls
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def levels(premium, strike, call, iv, days, study, symbol, agree_pct=None, plan=None, free=None, unit=1):
    """Premium levels from arithmetic only (no risk-limit input): the 25-day swing sizes (median / 75th / 90th percentile, in underlying points)
    are applied to the underlying behind this premium and re-priced with the option model (vol, expiry, gamma included).
      wait = after a median swing against us, avg1 = after a 75th-percentile swing, avg2 = after a 90th-percentile swing,
      sl   = a median swing beyond avg2, target = a 75th-percentile swing in our favour.
    Lots follow how many of the checks agree (more agreement = more lots, within the 6/6/4 caps) and what the cash allows.
    -> dict or None when the model cannot be run."""
    sw = swings_of(study, symbol)
    pm, k, v, d = _n(premium), _n(strike), _n(iv), _n(days)
    if not (sw and pm and pm > 0 and k and v and v > 0 and d is not None and d > 0):
        return None
    p50, p75, p90 = _n(sw.get("p50")), _n(sw.get("p75")), _n(sw.get("p90"))
    if not (p50 and p75 and p90):
        return None
    yrs = d / 365.0
    spot = solve_spot(pm, k, yrs, v, call)
    adv = -1.0 if call else 1.0          # an adverse underlying move is down for a call, up for a put
    px = lambda move: max(round(bs_price(spot + move, k, yrs, v, call), 2), 0.05)
    out = {"wait": px(adv * p50), "avg1": px(adv * p75), "avg2": px(adv * p90), "sl": px(adv * (p90 + p50)), "tg": px(-adv * p75),
           "spot": round(spot, 1), "pts": {"wait": p50, "avg1": p75, "avg2": p90, "sl": p90 + p50, "tg": p75},
           "basis": "%s दिन के स्विंग (आम %g / बड़ा %g / सबसे बड़ा %g अंक) + विकल्प-मॉडल" % (sw.get("days", "?"), p50, p75, p90)}
    out["avg1"] = min(out["avg1"], out["wait"])
    out["avg2"] = min(out["avg2"], out["avg1"])
    out["sl"] = min(out["sl"], out["avg2"])
    pct = _n(agree_pct)
    n0 = 1 if pct is None or pct < 60 else 3 if pct < 80 else LOT_CAPS[0]
    if plan == "AVOID":
        n0 = 1
    n1, n2 = min(n0, LOT_CAPS[1]), min(n0, LOT_CAPS[2])
    f, u = _n(free), _n(unit) or 1
    if f and f > 0:                       # cash check only: all three buys together must be payable
        while n0 > 1 and (n0 * out["wait"] + n1 * out["avg1"] + n2 * out["avg2"]) * u > f:
            n0 -= 1
            n1, n2 = min(n0, LOT_CAPS[1]), min(n0, LOT_CAPS[2])
    out.update({"lots0": n0, "lots1": n1, "lots2": n2})
    return out


def auto_levels(entry, lots, study, symbol, delta, sl_gap_pct=4.0, with_wait=False):
    """Suggested boxes for a ticket (the owner edits them afterwards).
    Averages sit at the median / 75th-percentile 25-day swing (underlying points x delta), clamped to 3-15 % of the entry;
    without study numbers: 5 % and 10 % below. SL is sl_gap_pct below the last average. Lots follow the 6/6/4 caps.
    -> {"avg1","avg2","lots1","lots2","sl","basis"} or None."""
    e = _n(entry)
    if not e or e <= 0:
        return None
    n = _n(lots) or 1
    g1, g2, basis = 5.0, 10.0, "सामान्य % (25 दिन के आँकड़े अभी नहीं)"
    sw, d = swings_of(study, symbol), _n(delta)
    if sw and d and d > 0 and _n(sw.get("p50")) and _n(sw.get("p75")):
        g1 = min(15.0, max(3.0, sw["p50"] * d / e * 100.0))
        g2 = min(15.0, max(g1 + 2.0, sw["p75"] * d / e * 100.0))
        basis = "%s दिन के स्विंग से" % sw.get("days", "?")
    a1, a2 = e * (1 - g1 / 100.0), e * (1 - g2 / 100.0)
    wait = None
    if with_wait:   # B309: the waiting price is the first pull-back; the averages sit one and two steps further down (same order as ticket_study.levels)
        g3 = min(25.0, max(g2 + 2.0, g2 * 1.5))
        wait, a1, a2 = e * (1 - g1 / 100.0), e * (1 - g2 / 100.0), e * (1 - g3 / 100.0)
    gt = 20.0
    if sw and d and d > 0 and _n(sw.get("p75")):
        gt = min(30.0, max(10.0, sw["p75"] * d / e * 100.0))
    return {"tg": round(e * (1 + gt / 100.0), 2), "avg1": round(a1, 2), "avg2": round(a2, 2),
            "lots1": int(min(max(n, 1), LOT_CAPS[1])), "lots2": int(min(max(n, 1), LOT_CAPS[2])),
            "sl": round(a2 * (1 - sl_gap_pct / 100.0), 2), "basis": basis, "wait": (round(wait, 2) if wait is not None else None)}

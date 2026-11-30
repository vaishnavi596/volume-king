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
        for k in out:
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

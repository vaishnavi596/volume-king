"""B305: move study. How far does price pull back before the main move, and how big are the swings?
Pure functions on 1-minute bars [ts, o, h, l, c, ...]; a nightly job (runner) feeds ~25 sessions. Display/learning only."""
import json
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
VERSION = 3                       # 2 = adds swing (zigzag) statistics, 3 = adds the 'how often did a swing reach X points' table
HORIZON_MIN = 60
STEP_MIN = 15
SLOTS = (("सुबह 9:20-10:30", 560, 630), ("दोपहर 10:30-12:30", 630, 750), ("बाद में 12:30-14:30", 750, 870))


def _ts(v):
    if isinstance(v, (int, float)):
        v = float(v)
        return v / 1000.0 if v > 1e11 else v
    try:
        return datetime.fromisoformat(str(v)).timestamp()
    except Exception:
        return None


def by_day(bars):
    days = {}
    for b in bars or []:
        try:
            t = _ts(b[0]); o, h, l, c = (float(x) for x in b[1:5])
        except Exception:
            continue
        if t is None or min(o, h, l, c) <= 0:
            continue
        dt = datetime.fromtimestamp(t, IST)
        days.setdefault(dt.date().isoformat(), []).append((dt.hour * 60 + dt.minute, h, l, c))
    for k in days:
        days[k].sort()
    return days


def samples(day_bars):
    """One sample per STEP_MIN: entry = close of that minute; look HORIZON_MIN ahead. Returns dicts in % of entry."""
    out = []
    idx = {m: i for i, (m, _h, _l, _c) in enumerate(day_bars)}
    for start in range(560, 871, STEP_MIN):
        i = idx.get(start)
        if i is None:
            continue
        entry = day_bars[i][3]
        fwd = [x for x in day_bars[i + 1:] if x[0] <= start + HORIZON_MIN]
        if len(fwd) < 20:
            continue
        hi_k = max(range(len(fwd)), key=lambda k: fwd[k][1])
        lo_k = min(range(len(fwd)), key=lambda k: fwd[k][2])
        up = (fwd[hi_k][1] - entry) / entry * 100
        dn = (entry - fwd[lo_k][2]) / entry * 100
        if up >= dn:      # market went up: pullback = deepest dip before the peak
            pre = (entry - min(x[2] for x in fwd[:hi_k + 1])) / entry * 100
            side, swing = "UP", up
        else:
            pre = (max(x[1] for x in fwd[:lo_k + 1]) - entry) / entry * 100
            side, swing = "DOWN", dn
        out.append({"slot": start, "side": side, "swing": swing, "pull": max(pre, 0.0), "range": up + dn})
    return out


def pct(vals, q):
    v = sorted(vals)
    if not v:
        return None
    k = (len(v) - 1) * q
    f = int(k)
    return round(v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f), 3)


ZZ_THR = 0.10                     # % : a swing is counted when price reverses by at least this much (about 26 points on NIFTY)
ZZ_BUCKETS = ((0.10, 0.20), (0.20, 0.30), (0.30, 0.50), (0.50, 0.80), (0.80, 99.0))


def zigzag(closes, thr_pct=ZZ_THR):
    """Swings of one session: list of (direction, size_pct) where each swing ends when price turns back by thr_pct from its extreme."""
    if len(closes) < 10:
        return []
    out, direction = [], 0
    ext = start = closes[0]
    for c in closes[1:]:
        if direction >= 0 and c > ext:
            ext = c
            if direction == 0 and (ext - start) / start * 100 >= thr_pct:
                direction = 1
            continue
        if direction <= 0 and c < ext:
            ext = c
            if direction == 0 and (start - ext) / start * 100 >= thr_pct:
                direction = -1
            continue
        if direction == 1 and (ext - c) / ext * 100 >= thr_pct:
            out.append((1, (ext - start) / start * 100)); start, ext, direction = ext, c, -1
        elif direction == -1 and (c - ext) / ext * 100 >= thr_pct:
            out.append((-1, (start - ext) / start * 100)); start, ext, direction = ext, c, 1
    return out


def swing_stats(days, ref_price):
    """Across sessions: how many swings per day, their sizes (% and points), and the share of swings of each size band."""
    ups, downs, per_day = [], [], []
    for db in days.values():
        if len(db) < 200:
            continue
        sw = zigzag([x[3] for x in db])
        per_day.append(len(sw))
        for d, z in sw:
            (ups if d > 0 else downs).append(z)
    allz = ups + downs
    if len(allz) < 10:
        return None
    pt = lambda v: round(v * ref_price / 100) if v is not None else None
    bands = []
    for lo, hi in ZZ_BUCKETS:
        n = sum(1 for z in allz if lo <= z < hi)
        bands.append({"lo_pts": pt(lo), "hi_pts": pt(hi) if hi < 90 else None, "share": round(n / len(allz), 2)})
    cdf = []   # share of swings that reached at least X points (X = 25, 50, ... 400)
    for x in range(25, 401, 25):
        cdf.append([x, round(sum(1 for z in allz if z * ref_price / 100 >= x) / len(allz), 3)])
    return {"cdf": cdf, "days": len(per_day), "per_day": round(sum(per_day) / len(per_day), 1), "n": len(allz),
            "up_avg": pt(sum(ups) / len(ups)) if ups else None, "down_avg": pt(sum(downs) / len(downs)) if downs else None,
            "p50": pt(pct(allz, .5)), "p75": pt(pct(allz, .75)), "p90": pt(pct(allz, .9)), "bands": bands, "ref": round(ref_price)}


def study(bars):
    days = by_day(bars)
    allr = []
    for d, db in days.items():
        if len(db) >= 200:   # skip half sessions / holes
            allr.extend(samples(db))
    res = {"days": len([1 for d in days.values() if len(d) >= 200]), "n": len(allr), "slots": {}}
    for name, lo, hi in SLOTS:
        rows = [r for r in allr if lo <= r["slot"] < hi]
        if len(rows) < 8:
            continue
        pull = [r["pull"] for r in rows]; sw = [r["swing"] for r in rows]
        res["slots"][name] = {"n": len(rows),
                              "pull50": pct(pull, .5), "pull75": pct(pull, .75), "pull90": pct(pull, .9),
                              "swing25": pct(sw, .25), "swing50": pct(sw, .5), "swing75": pct(sw, .75),
                              "up_share": round(sum(1 for r in rows if r["side"] == "UP") / len(rows), 2)}
    try:
        last = next(x[3] for k in sorted(days, reverse=True) for x in days[k][-1:])
        res["swings"] = swing_stats(days, last)
    except Exception:
        res["swings"] = None
    return res


def reach_share(cdf, points):
    """Share (0..1) of swings that reached at least `points` (linear between table rows; None when unknown)."""
    try:
        pts = [(float(a), float(b)) for a, b in cdf]
    except (TypeError, ValueError):
        return None
    if not pts or points is None or points != points:
        return None
    if points <= pts[0][0]:
        return 1.0 if points <= 0 else pts[0][1] + (1.0 - pts[0][1]) * (pts[0][0] - points) / pts[0][0]
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if a <= points <= b:
            return x + (y - x) * (points - a) / (b - a)
    return pts[-1][1] * 0.5   # beyond the table: rarer than the last row


def suggest(slot_stats):
    """SL just beyond the usual pullback (75th pct); target = typical swing (median). % of underlying."""
    if not slot_stats:
        return None
    return {"sl_pct": slot_stats["pull75"], "target_pct": slot_stats["swing50"]}


def report_lines(doc):
    lines = []
    for sym, r in sorted((doc or {}).get("symbols", {}).items()):
        if not r.get("slots"):
            continue
        sw = r.get("swings")
        if sw:
            lines.append("स्विंग %s (%d दिन, ~%s अंक पर): दिन में ~%s पलटाव • औसत ऊपर %s / नीचे %s अंक • आधे स्विंग %s अंक तक, 75%% %s तक, 90%% %s तक • " % (
                sym, sw["days"], sw["ref"], sw["per_day"], sw["up_avg"], sw["down_avg"], sw["p50"], sw["p75"], sw["p90"]) + " ".join(
                "%s-%s:%d%%" % (b["lo_pts"], b["hi_pts"] or "+", round(b["share"] * 100)) for b in sw["bands"]))
        lines.append("चाल-अध्ययन %s (%d दिन): " % (sym, r.get("days", 0)) + " • ".join(
            "%s पुलबैक %s%%/%s%% स्विंग %s%%" % (n, s["pull50"], s["pull75"], s["swing50"]) for n, s in r["slots"].items()))
    if not lines:
        lines.append("चाल-अध्ययन: अभी नहीं चला (रात में चलेगा)")
    return lines


def load(path):
    try:
        with open(path) as fh:
            return json.load(fh)
    except Exception:
        return {}


def due(path, now, every_s=20 * 3600):
    d = load(path)
    return d.get("v") != VERSION or now - d.get("at", 0) >= every_s   # a result from older code is re-run once


def run(fetch, symbols, days_back=36, chunk_days=5, pause=3.0, sleep=time.sleep, now=None):
    """fetch(from_iso, to_iso, symbol) -> bars. Walks back in 5-day chunks (gateway limit). Returns the document."""
    now = now or time.time()
    today = datetime.fromtimestamp(now, IST).date()
    doc = {"v": VERSION, "at": int(now), "symbols": {}}
    for sym in symbols:
        bars = []
        hi = today
        while (today - hi).days < days_back:
            lo = hi - timedelta(days=chunk_days - 1)
            try:
                bars.extend(fetch(lo.isoformat(), hi.isoformat(), sym) or [])
            except Exception:
                pass
            sleep(pause)
            hi = lo - timedelta(days=1)
        doc["symbols"][sym] = study(bars)
    return doc

"""B485: nightly research over the 54 names (read-only data -> one small JSON file + report lines).

v1 is a MEASUREMENT: per name typical daily range / 15-minute move / gaps / trend, and how the bot's own trades on that name did, then an A list (full attention),
a B list (slow lane) and the rest. It does not trade by itself. Every run also checks the PREVIOUS run's A list against what the next day really did
(range and the bot's own P&L), so the ranking has to earn its place before the bot uses it."""
import json
import os
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
A_SIZE = 12
B_SIZE = 20


def _day(ts):
    return datetime.fromtimestamp(ts, IST).strftime("%Y-%m-%d")


def _pct_rank(values):
    """value -> 0..1 rank (ties share the mean rank)."""
    items = sorted(values.items(), key=lambda kv: kv[1])
    n = len(items)
    out = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and items[j + 1][1] == items[i][1]:
            j += 1
        r = ((i + j) / 2.0) / max(1, n - 1)
        for k in range(i, j + 1):
            out[items[k][0]] = r
        i = j + 1
    return out


def _move15(bars):
    """mean absolute 15-minute close change in percent from 1-minute bars (only pairs 15 minutes apart inside a session)."""
    if not bars or len(bars) < 40:
        return None
    tot = n = 0
    for i in range(len(bars) - 15):
        dt = bars[i + 15][0] - bars[i][0]
        if 840 <= dt <= 960 and bars[i][4]:
            tot += abs(bars[i + 15][4] / bars[i][4] - 1.0)
            n += 1
    return (100.0 * tot / n) if n else None


def _trades_by_name(journal):
    out = {}
    for j in journal or []:
        try:
            e = j.get("exit")
            if not e or e.get("pnl") is None:
                continue
            r = out.setdefault(str(j.get("name")), [0, 0, 0.0])
            r[0] += 1
            r[1] += 1 if e["pnl"] > 0 else 0
            r[2] += float(e["pnl"])
        except Exception:
            continue
    return out


def compute(daily, minute, journal, now=None):
    now = now or time.time()
    jt = _trades_by_name(journal)
    rows = {}
    for name, d in (daily or {}).items():
        try:
            d = [b for b in d if b and len(b) >= 5 and b[4]]
            if len(d) < 6:
                continue
            last = d[-10:]
            atr = 100.0 * sum((b[2] - b[3]) / b[4] for b in last) / len(last)
            gaps = [abs(last[i][1] / last[i - 1][4] - 1.0) for i in range(1, len(last)) if last[i - 1][4]]
            gap = 100.0 * sum(gaps) / len(gaps) if gaps else 0.0
            tr5 = 100.0 * (d[-1][4] / d[-6][4] - 1.0)
            tr20 = 100.0 * (d[-1][4] / d[-21][4] - 1.0) if len(d) >= 21 else None
            m15 = _move15((minute or {}).get(name))
            n, w, net = jt.get(name, [0, 0, 0.0])
            shrunk = (net / n) * (n / (n + 4.0)) if n else 0.0
            rows[name] = {"atr": round(atr, 2), "gap": round(gap, 2), "tr5": round(tr5, 2), "tr20": None if tr20 is None else round(tr20, 2),
                          "m15": None if m15 is None else round(m15, 3), "n": n, "w": w, "net": round(net), "exp": round(shrunk, 1),
                          "last_day": _day(d[-1][0])}
        except Exception:
            continue
    if not rows:
        return {"day": _day(now), "rows": {}, "A": [], "B": [], "rest": []}
    rm = _pct_rank({k: (v["m15"] if v["m15"] is not None else v["atr"] / 4.0) for k, v in rows.items()})
    ra = _pct_rank({k: v["atr"] for k, v in rows.items()})
    re_ = _pct_rank({k: v["exp"] for k, v in rows.items()})
    for k, v in rows.items():
        v["score"] = round(100.0 * (0.5 * rm[k] + 0.3 * ra[k] + 0.2 * re_[k]), 1)
    order = sorted(rows, key=lambda k: -rows[k]["score"])
    return {"day": _day(now), "at": int(now), "rows": rows, "A": order[:A_SIZE], "B": order[A_SIZE:A_SIZE + B_SIZE], "rest": order[A_SIZE + B_SIZE:]}


def evaluate(prev, daily, journal):
    """How did the previous A list do on the day after it was made? (range of that day and the bot's own P&L that day)"""
    if not prev or not prev.get("A"):
        return None
    pday = prev.get("day")
    nxt = None
    rng = {}
    for name, d in (daily or {}).items():
        for b in d or []:
            try:
                if _day(b[0]) > pday and b[4]:
                    nd = _day(b[0])
                    nxt = nd if nxt is None else min(nxt, nd)
            except Exception:
                continue
    if nxt is None:
        return None
    for name, d in (daily or {}).items():
        for b in d or []:
            try:
                if _day(b[0]) == nxt and b[4]:
                    rng[name] = 100.0 * (b[2] - b[3]) / b[4]
            except Exception:
                continue
    A = set(prev["A"])
    ra = [v for k, v in rng.items() if k in A]
    rr = [v for k, v in rng.items() if k not in A]
    net_a = net_r = n_a = n_r = 0
    for j in journal or []:
        try:
            e = j.get("exit")
            if not e or e.get("pnl") is None or _day(j["t"]) != nxt:
                continue
            if j.get("name") in A:
                net_a += e["pnl"]; n_a += 1
            else:
                net_r += e["pnl"]; n_r += 1
        except Exception:
            continue
    if not ra or not rr:
        return None
    return {"day": nxt, "A_range": round(sum(ra) / len(ra), 2), "rest_range": round(sum(rr) / len(rr), 2),
            "A_net": round(net_a), "A_n": n_a, "rest_net": round(net_r), "rest_n": n_r}


def run(base, daily, minute, journal, now=None, force=False):
    """Compute and store when the stored result is older than 3 hours; returns the stored document. Never raises."""
    path = os.path.join(base, "nightly-research.json")
    prev = None
    try:
        with open(path, encoding="utf-8") as fh:
            prev = json.load(fh)
    except Exception:
        prev = None
    now = now or time.time()
    try:
        if prev and not force and now - float(prev.get("at") or 0) < 3 * 3600 and prev.get("rows"):
            return prev
        doc = compute(daily, minute, journal, now)
        hist = list((prev or {}).get("history") or [])
        if prev and prev.get("day") and prev.get("day") != doc["day"]:
            ev = evaluate(prev, daily, journal)
            if ev and not any(h.get("day") == ev["day"] for h in hist):
                hist.append(ev)
        doc["history"] = hist[-20:]
        if doc["rows"]:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, ensure_ascii=False)
            os.replace(tmp, path)
        return doc
    except Exception:
        return prev or {}


def lines(doc):
    if not doc or not doc.get("rows"):
        return ["रात का शोध: अभी डेटा नहीं (दैनिक कैंडल चाहिए)"]
    r = doc["rows"]
    def fmt(k):
        v = r[k]
        return "%s(दायरा %.1f%%, 15मि चाल %s, अपने सौदे %d/%d %+d)" % (k, v["atr"], ("%.2f%%" % v["m15"]) if v["m15"] is not None else "—", v["w"], v["n"], v["net"])
    out = ["रात का शोध (%s, 54 नामों का माप; अभी सिर्फ़ मापन, सौदे इससे नहीं चलते):" % doc.get("day")]
    out.append("  A-सूची (पूरा ध्यान): " + " • ".join(fmt(k) for k in doc["A"]))
    out.append("  B-सूची (धीमी लेन): " + ", ".join(doc["B"]))
    weak = list(reversed(doc["rest"]))[:8]
    if weak:
        out.append("  सबसे पीछे: " + ", ".join("%s(%.1f%%)" % (k, r[k]["atr"]) for k in weak))
    for h in (doc.get("history") or [])[-3:]:
        out.append("  कसौटी %s: पिछली A-सूची का दिन-दायरा %.2f%% बनाम बाकी %.2f%% • हमारे सौदे A %d (%+d) बनाम बाकी %d (%+d)" % (
            h["day"], h["A_range"], h["rest_range"], h["A_n"], h["A_net"], h["rest_n"], h["rest_net"]))
    return out

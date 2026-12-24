"""B318 filter lab (shadow mode, never trades, never changes the phone's 17 filters).

Every 5 minutes, per index, it records what each filter voted (the 5m frame the bot reads) plus three candidate signals that are
NOT in the owner's 17 yet: ORB (break of the first 15-minute high/low), PDHL (previous day high/low) and ADX (trend strength).
15 minutes later it records which way the index really moved, so after 1-2 weeks the hit-rate of every filter (and of the
4-category agreement the bot uses) is known from data, not from guesses. Pure functions + one small JSON journal.
"""
import json
import os
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SAMPLE_EVERY_S = 300
HORIZON_S = 900
DEAD_BAND_PCT = 0.03        # a move smaller than this is "flat" (no direction)
KEEP = 20000   # B379: was 3000

# category of each voting filter (owner's 4 groups). Info-only filters never count in the bot's gate.
CATEGORY = {"Supertrend": "trend", "EMA 9/21": "trend", "MACD": "momentum", "RSI 14": "momentum",
            "SMC Structure": "structure", "Liquidity Sweep": "structure", "VWAP": "level", "Volume": "level",
            "ORB": "level", "PDHL": "level"}
INFO_ONLY = ("SMA 5/20", "Order Block", "FVG", "Pivot Points")      # kept visible, not counted
CATEGORIES = ("trend", "momentum", "structure", "level")


def category_agreement(votes, allowed=None):
    """votes = [[name, vote], ...]. Returns (direction +1/-1/0, categories agreeing, {category: +1/-1/0}).
    A category's direction is the sign of the sum of its voters' votes; direction = the side with >= 3 categories."""
    per = {c: 0 for c in CATEGORIES}
    for item in votes or []:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        name, vote = item
        cat = CATEGORY.get(name)
        if cat is None or (allowed is not None and name not in allowed) or vote not in (-1, 1):
            continue
        per[cat] += vote
    sign = {c: (1 if v > 0 else -1 if v < 0 else 0) for c, v in per.items()}
    up = sum(1 for v in sign.values() if v == 1)
    down = sum(1 for v in sign.values() if v == -1)
    if up >= 3 and up > down:
        return 1, up, sign
    if down >= 3 and down > up:
        return -1, down, sign
    return 0, max(up, down), sign


def _day(ts):
    return datetime.fromtimestamp(ts, IST).date()


def orb_vote(bars, now):
    """+1 / -1 when price is beyond the first 15-minute range of today, 0 inside it, None before 09:30 or without data."""
    if not bars:
        return None
    today = _day(bars[-1][0])
    day = [b for b in bars if _day(b[0]) == today and (9, 15) <= (datetime.fromtimestamp(b[0], IST).hour, datetime.fromtimestamp(b[0], IST).minute) < (15, 30)]
    first = [b for b in day if datetime.fromtimestamp(b[0], IST).hour * 60 + datetime.fromtimestamp(b[0], IST).minute < 9 * 60 + 30]
    if len(first) < 12 or len(day) <= len(first):
        return None
    hi, lo, px = max(b[2] for b in first), min(b[3] for b in first), day[-1][4]
    return 1 if px > hi else -1 if px < lo else 0


def pdhl_vote(bars):
    """+1 above the previous trading day's high, -1 below its low, 0 between; None without a previous day."""
    if not bars:
        return None
    today = _day(bars[-1][0])
    prev_days = sorted({_day(b[0]) for b in bars if _day(b[0]) < today})
    if not prev_days:
        return None
    prev = [b for b in bars if _day(b[0]) == prev_days[-1]]
    if len(prev) < 100:
        return None
    hi, lo, px = max(b[2] for b in prev), min(b[3] for b in prev), bars[-1][4]
    return 1 if px > hi else -1 if px < lo else 0


def resample5(bars):
    out, cur, key = [], None, None
    for b in bars:
        k = int(b[0] // 300)
        if k != key:
            if cur:
                out.append(cur)
            cur, key = [k * 300, b[1], b[2], b[3], b[4], b[5]], k
        else:
            cur[2], cur[3], cur[4], cur[5] = max(cur[2], b[2]), min(cur[3], b[3]), b[4], cur[5] + b[5]
    if cur:
        out.append(cur)
    return out


def adx(bars5, n=14):
    """Wilder ADX on 5m bars; None with fewer than 2n+1 bars."""
    if len(bars5) < 2 * n + 1:
        return None
    tr, pdm, mdm = [], [], []
    for i in range(1, len(bars5)):
        h, l, pc = bars5[i][2], bars5[i][3], bars5[i - 1][4]
        up, dn = h - bars5[i - 1][2], bars5[i - 1][3] - l
        tr.append(max(h - l, abs(h - pc), abs(l - pc)))
        pdm.append(up if up > dn and up > 0 else 0.0)
        mdm.append(dn if dn > up and dn > 0 else 0.0)

    def wilder(x):
        s = sum(x[:n])
        out = [s]
        for v in x[n:]:
            s = s - s / n + v
            out.append(s)
        return out

    st, sp, sm = wilder(tr), wilder(pdm), wilder(mdm)
    dx = []
    for t, p, m in zip(st, sp, sm):
        if t <= 0:
            dx.append(0.0)
            continue
        pi, mi = 100 * p / t, 100 * m / t
        dx.append(100 * abs(pi - mi) / (pi + mi) if pi + mi else 0.0)
    if len(dx) < n:
        return None
    a = sum(dx[:n]) / n
    for v in dx[n:]:
        a = (a * (n - 1) + v) / n
    return round(a, 1)


class Lab:
    def __init__(self, path=None, clock=None):
        self.path, self.rows = path, []
        self.last = {}
        if path:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict) and isinstance(data.get("rows"), list):
                    self.rows = data["rows"][-KEEP:]
            except (OSError, ValueError):
                pass

    def save(self):
        if not self.path:
            return
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"v": 1, "rows": self.rows[-KEEP:]}, fh, separators=(",", ":"))
            os.replace(tmp, self.path)
        except OSError:
            pass

    def step(self, name, votes5, bars, now):
        """Record one sample (at most one per name per 5 minutes) and resolve old ones. votes5 = [[filter, vote], ...]."""
        if not bars or not votes5 or now - self.last.get(name, 0) < SAMPLE_EVERY_S:
            return False
        px = bars[-1][4]
        votes = {n: v for n, v in votes5 if isinstance(n, str) and v in (-1, 0, 1)}
        votes["ORB"] = orb_vote(bars, now)
        votes["PDHL"] = pdhl_vote(bars)
        a = adx(resample5([b for b in bars if _day(b[0]) == _day(bars[-1][0])]))
        self.rows.append({"t": int(now), "n": name, "px": px, "v": votes, "adx": a})
        self.last[name] = now
        self.resolve({name: px}, now)
        cut = self.rows[:-KEEP]
        if cut and self.path:   # B676: the cut vote rows go to keep/filter-lab-YYYYMM.jsonl first - nothing recorded is lost
            try:
                d = os.path.join(os.path.dirname(os.path.abspath(self.path)), "keep")
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, "filter-lab-%s.jsonl" % datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).strftime("%Y%m")), "a", encoding="utf-8") as fh:
                    for r in cut:
                        fh.write(json.dumps(r, separators=(",", ":"), default=str) + "\n")
            except Exception:
                pass
        del self.rows[:-KEEP]
        self.save()
        return True

    def resolve(self, prices, now):
        changed = False
        for r in self.rows:
            if "o" in r or now - r["t"] < HORIZON_S:
                continue
            px = prices.get(r["n"])
            if px is None or now - r["t"] > HORIZON_S * 3:
                continue
            move = 100.0 * (px - r["px"]) / r["px"]
            r["o"] = 1 if move > DEAD_BAND_PCT else -1 if move < -DEAD_BAND_PCT else 0
            changed = True
        if changed:
            self.save()

    def summary(self):
        """Per filter: directional votes, hits, hit-rate; plus the 4-category gate and an ADX split. Plain Hindi lines."""
        done = [r for r in self.rows if r.get("o") is not None and "o" in r]
        lines = ["फ़िल्टर-लैब (छाया, 15 मिनट बाद की चाल से मिलान): %d नमूने, %d परिणाम-सहित" % (len(self.rows), len(done))]
        if not done:
            return lines + ["  अभी परिणाम नहीं — बाज़ार चलने पर भरेगा"]
        names = sorted({n for r in done for n in r["v"]})
        for n in names:
            hits = tot = 0
            for r in done:
                v = r["v"].get(n)
                if v in (-1, 1) and r["o"] in (-1, 1):
                    tot += 1
                    hits += 1 if v == r["o"] else 0
            if tot:
                tag = " (जानकारी-मात्र)" if n in INFO_ONLY else ""
                lines.append("  %-15s %3d वोट, सही %2d%%%s" % (n, tot, round(100 * hits / tot), tag))
        gh = gt = 0
        for r in done:
            d, _, _ = category_agreement([[k, v] for k, v in r["v"].items()])
            if d and r["o"] in (-1, 1):
                gt += 1
                gh += 1 if d == r["o"] else 0
        lines.append("  4-वर्ग शर्त (≥3 सहमत): %d मौक़े, सही %s" % (gt, ("%d%%" % round(100 * gh / gt)) if gt else "–"))
        for label, test in (("ADX<20 (भीड़)", lambda a: a is not None and a < 20), ("ADX≥25 (रुझान)", lambda a: a is not None and a >= 25)):
            sub = [r for r in done if test(r.get("adx"))]
            h = t = 0
            for r in sub:
                d, _, _ = category_agreement([[k, v] for k, v in r["v"].items()])
                if d and r["o"] in (-1, 1):
                    t += 1
                    h += 1 if d == r["o"] else 0
            lines.append("  %s पर शर्त: %d मौक़े, सही %s" % (label, t, ("%d%%" % round(100 * h / t)) if t else "–"))
        return lines

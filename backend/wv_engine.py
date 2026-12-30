"""B617 (owner 18 Dec 2026, "15 सुधार"): the accuracy-weighted vote that decides a trade's direction from 21 Dec.

Every input gives a vote: +1 (up = CE), -1 (down = PE) or 0. Each input's weight is its own accuracy over the
last WV_DAYS trading days minus 50, measured separately for its up votes (CE) and its down votes (PE), from the
decision tape (the underlying's move 15 minutes later, o15). Small samples are pulled towards 50 (shrinkage),
and an input below WV_MIN_ACC gets weight 0. This is the standard weighted-majority rule (weight = log-odds of
accuracy, which near 50% is ~ accuracy - 50).

Pure functions only - auto_bot.py calls them; nothing here places orders.
"""
import glob
import json
import os
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

WV_FROM = os.environ.get("BOTKING_WV_FROM", "2026-12-21")          # the new method trades from this IST date
WV_ON = os.environ.get("BOTKING_WV", "1") != "0"
WV_DAYS = int(os.environ.get("BOTKING_WV_DAYS", "5") or 5)
WV_SHARE = float(os.environ.get("BOTKING_WV_SHARE", "60") or 60)   # one side must hold this % of the voting weight. B658 (owner 22 Dec 12:34 "60% करो"): was 70 - on 22 Dec 64% of the signals it blocked were right
WV_MIN_INPUTS = int(os.environ.get("BOTKING_WV_MIN_INPUTS", "3") or 3)
WV_MIN_ACC = float(os.environ.get("BOTKING_WV_MIN_ACC", "52") or 52)
WV_PRIOR = 50          # shrinkage: (right + 50) / (judged + 100)
WV_MOVE_MIN = 0.03     # o15 smaller than this (%) is not judged (same as the R line)
SECTOR_MIN = 0.1       # sector peers' mean move (%) needed for the sector-opposite vote
DAY_TREND_MIN = 0.5    # the name's own move since the open (%) needed for the day-trend vote
NOON_FROM, NOON_TO = 11 * 60, 12 * 60   # 11:00-11:59 no new trade (owner 18 Dec)
NOON_ON = os.environ.get("BOTKING_NOON_BLOCK", "0") == "1"   # B657 (owner 22 Dec 11:52 "हाँ, बंद करो"): OFF - on 22 Dec it blocked 143 signals, 93% of 68 judged were right; trades of 11:00-11:59 are counted on the NN report line. =1 brings the block back
CHASE_POS = 0.9        # no entry in the last 10% of the day's range in the trade's direction
MID_LO, MID_HI = 1.0 / 3, 2.0 / 3       # C4: no entry in the middle third of the day's range

INPUTS = ("T", "C", "M", "F", "O", "D", "FL", "SO", "DT")
LABELS = {"FL": "फ़िल्टर", "SO": "सेक्टर-उल्टा", "DT": "दिन-रुझान"}


def on(now):
    if not WV_ON:
        return False
    try:
        return datetime.fromtimestamp(now, IST).date().isoformat() >= WV_FROM
    except Exception:
        return False


def _sgn(x, lim=0.0):
    if not isinstance(x, (int, float)):
        return None
    return 1 if x > lim else (-1 if x < -lim else 0)


def row_votes(bx=None, fd=None, sx=None):
    """Votes of every input from what a tape row (or a live decision) holds. None = no data for that input."""
    v = {}
    bx = bx if isinstance(bx, dict) else {}
    for k in ("T", "C", "M", "F", "O", "D"):
        if bx.get(k) in (1, -1, 0):
            v[k] = bx[k]
    if fd in (1, -1, 0):
        v["FL"] = fd
    sx = sx if isinstance(sx, dict) else {}
    s = _sgn(sx.get("sm"), SECTOR_MIN)
    if s is not None:
        v["SO"] = -s          # sector-opposite: lean against the sector peers' move (shadow 17-18 Dec: 62-63%)
    d = _sgn(sx.get("dm"), DAY_TREND_MIN)
    if d is not None:
        v["DT"] = d
    return v


def tally(rows, counts=None):
    """counts[input][CE|PE] = [right, judged] from tape decision rows that have o15."""
    c = counts if counts is not None else {}
    for r in rows or []:
        if not isinstance(r, dict) or r.get("k") != "d":
            continue
        o = r.get("o15")
        if not isinstance(o, (int, float)) or abs(o) < WV_MOVE_MIN:
            continue
        for k, vote in row_votes(r.get("bx"), r.get("fd"), r.get("sx")).items():
            if vote not in (1, -1):
                continue
            side = "CE" if vote > 0 else "PE"
            cell = c.setdefault(k, {}).setdefault(side, [0, 0])
            cell[1] += 1
            if (o > 0) == (vote > 0):
                cell[0] += 1
    return c


def weights_from(counts):
    """{input: {"CE": w, "PE": w, "aCE": acc%, "aPE": acc%, "nCE": n, "nPE": n}}"""
    out = {}
    for k in INPUTS:
        e = {}
        for side in ("CE", "PE"):
            right, n = ((counts or {}).get(k) or {}).get(side, [0, 0])
            acc = 100.0 * (right + WV_PRIOR) / (n + 2 * WV_PRIOR)
            e[side] = round(acc - 50.0, 2) if acc >= WV_MIN_ACC else 0.0
            e["a" + side] = round(acc, 1)
            e["n" + side] = n
        out[k] = e
    return out


# B639 (owner 21 Dec "सलाह मानें"): an input with too few judged days does not vote until this IST date (its shadow count goes on).
HOLD_UNTIL = {"D": os.environ.get("BOTKING_WV_HOLD_D", "2026-12-24")}


def apply_holds(weights, day):
    """CE/PE weight 0 for every held input before its date; the entry is marked hold=<date> for the WV report line."""
    out = dict(weights or {})
    for k, until in HOLD_UNTIL.items():
        if until and str(day) < until:
            e = dict(out.get(k) or {})
            e["CE"], e["PE"], e["hold"] = 0.0, 0.0, until
            out[k] = e
    return out


def flat_if_empty(weights):
    """No judged history at all (new server / archives missing): every input weighs 1, so the bot never stops on a data gap."""
    if any((e or {}).get("CE") or (e or {}).get("PE") for e in (weights or {}).values()):
        return weights, False
    return {k: dict((weights or {}).get(k) or {}, CE=1.0, PE=1.0) for k in INPUTS}, True


def decide(votes, weights):
    """(direction +1/-1/0, share % of the leading side, inputs with data, up mass, down mass)."""
    have = [k for k in INPUTS if k in (votes or {})]
    up = sum((weights.get(k) or {}).get("CE", 0.0) for k in have if votes[k] == 1)
    dn = sum((weights.get(k) or {}).get("PE", 0.0) for k in have if votes[k] == -1)
    tot = up + dn
    if len(have) < WV_MIN_INPUTS or tot <= 0:
        return 0, 0.0, len(have), round(up, 2), round(dn, 2)
    share = 100.0 * max(up, dn) / tot
    d = 1 if up > dn else (-1 if dn > up else 0)
    if share < WV_SHARE:
        d = 0
    return d, round(share, 1), len(have), round(up, 2), round(dn, 2)


def tell(votes, weights, d):
    """B720, for the eye only: {"c": votes that carried weight, "n": votes with a side, "x": votes against d, "k": names of the counted ones}. decide() never reads it."""
    said = [k for k in INPUTS if (votes or {}).get(k) in (1, -1)]
    used = [k for k in said if ((weights or {}).get(k) or {}).get("CE" if votes[k] > 0 else "PE", 0) > 0]
    return {"c": len(used), "n": len(said), "x": sum(1 for k in said if votes[k] == -d) if d else 0, "k": [LABELS.get(k, k) for k in used]}


BAL_MIN_SIDE = 2   # B706 (owner 28 Dec): a side with fewer weighted inputs than this = lopsided weights


def lopsided(weights):
    """B706: True when the CE side or the PE side has fewer than BAL_MIN_SIDE inputs with any weight."""
    return min(sum(1 for k in INPUTS if (weights or {}).get(k, {}).get(s, 0) > 0) for s in ("CE", "PE")) < BAL_MIN_SIDE


def balanced():
    """B706: every input weighs 1 on both sides."""
    return {k: {"CE": 1.0, "PE": 1.0} for k in INPUTS}


def archive_rows(tape_path, today_iso, days=WV_DAYS):
    """Decision rows of the last `days` dated tape archives before today (files <tape>-YYYYMMDD.json)."""
    if not tape_path:
        return []
    base = tape_path[:-5] if tape_path.endswith(".json") else tape_path
    files = []
    for f in glob.glob(base + "-????????.json"):
        tag = f[-13:-5]
        if tag.isdigit() and tag < today_iso.replace("-", ""):
            files.append((tag, f))
    rows = []
    for _, f in sorted(files)[-days:]:
        try:
            with open(f, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                rows.extend(r for r in data if isinstance(r, dict) and r.get("k") == "d")
        except (OSError, ValueError):
            continue
    return rows


def gates(minute, pos, side, scan_row):
    """New hard gates (besides data freshness / disagree which stay in auto_bot). Returns a Hindi reason or None.
    pos = place of the price in today's range (0 low .. 1 high); side 'CE' / 'PE'."""
    if NOON_ON and NOON_FROM <= minute < NOON_TO:
        return "11 बजे का घंटा: नया सौदा नहीं (11:00-11:59)"
    d = 1 if side == "CE" else -1
    for tf in ("5m", "15m"):
        b = ((scan_row or {}).get(tf) or {}).get("bias")
        if (b == "BULLISH" and d < 0) or (b == "BEARISH" and d > 0):
            return "रुझान ख़िलाफ़: %s %s" % (tf, "तेज़ी" if b == "BULLISH" else "मंदी")
    if isinstance(pos, (int, float)):
        p = pos if d > 0 else 1.0 - pos
        if p >= CHASE_POS:
            return "पीछा-रोक: भाव दिन की रेंज के आख़िरी 10%% पर (%.2f)" % p
        if MID_LO < pos < MID_HI:
            return "बीच-ज़ोन: भाव दिन की रेंज के बीच (%.2f)" % pos
    return None


def trend_label(sx):
    d = _sgn((sx or {}).get("dm"), DAY_TREND_MIN)
    return {1: "चढ़ता", -1: "गिरता", 0: "रेंज"}.get(d, "-")


def wv_line(weights):
    """WV|input:CEw/PEw ... - today's weights (accuracy - 50; 0 = not used)."""
    weights, flat = flat_if_empty(weights)
    parts = ["बराबर-भार(इतिहास नहीं)"] if flat else []
    for k in INPUTS:
        e = (weights or {}).get(k) or {}
        parts.append("%s:%g/%g%s" % (k, e.get("CE", 0), e.get("PE", 0), ("(रुका<%s)" % e["hold"][5:]) if e.get("hold") else ""))
    return "WV|" + " ".join(parts)

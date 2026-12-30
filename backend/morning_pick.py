"""B667 (owner 23 Dec 2026 "पहले दो बनाओ"): the 09:31 morning version (PAPER ONLY) and the hedge RECORD.

Evening (signal runner, from 19:10 IST): build_ready() writes the frozen list for the next trading day - which of the 36 shares have clean data and an
option worth taking, and the five that usually move most. No CALL / PUT in the evening: over 8 years an evening trend rule was right 48.8% of the time.
Morning (gateway, MorningBot): at 09:31 a share is picked when its first-16-minute volume is more than 3 times its own 20-day average; above the day's
open = CALL, below = PUT. At most 5, at most 3 on one side, one ATM lot, one trade per name per day, stop 25%, no target, out at 15:14.
Bought at the ask and sold at the bid, so the real buy/sell gap is in the result. A signal that could not be traded is followed as a record.
Second try (owner 23 Dec "दूसरा रिकॉर्ड करो"), RECORD ONLY: a picked name that hit its stop gets one more trade written down, never placed. Fixed
beforehand: 5 minutes after the stop and before 14:30, above the day's open = CALL, below = PUT, the ATM option of that moment, stop 25%, out at 15:14.
Hedge: for every picked name the same trade with the option two strikes further out sold beside it is written down. It never opens a trade.

This is the best lead of the 23 Dec check, not a proven edge (+1% a trade on 918 old trades, maybe luck). Nothing here talks to Dhan or places an order.
Design: bot-king/daily5-plan-2026-12-23.md. Pure Python 3.9; the gateway and the runner hand in everything through functions."""
import json
import math
import os
import threading
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def _env(name, default):
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return float(default)


SRC = "M931"                                        # mark on every paper position this module opens
VOL_X = _env("BOTKING_M931_VOL_X", 3.0)             # first 16 minutes' volume must be more than this many times the 20-day average
FIVE, FIVE_LAST_M = int(_env("BOTKING_TOP5_N", 5)), 9 * 60 + 38       # B675: the fixed five of every day; the last minute a name may take a free place
MAX_PICKS = int(_env("BOTKING_M931_MAX", 5))
SIDE_MAX = int(_env("BOTKING_M931_SIDE_MAX", 3))
STOP_PCT = _env("BOTKING_M931_STOP", 25.0)
SPREAD_MAX = _env("BOTKING_M931_SPREAD", 1.0)       # % between bid and ask at the entry; wider = no trade, only a record
SPREAD_EVENING = _env("BOTKING_M931_SPREAD_EVE", 2.0)   # the day's usual gap above this keeps a name off the ready list
LOT_MIN = _env("BOTKING_M931_LOT_MIN", 5000)
LOT_MAX = _env("BOTKING_M931_LOT_MAX", 25000)
FIVE_LOT_MAX = _env("BOTKING_TOP5_LOT_MAX", 40000)      # B688 (owner 24 Dec 23:14 "हाँ, बनाकर भेज दो"): the five a day buy a lot up to this (the 3-times rule keeps LOT_MAX)
FIVE_GAP_LAST = _env("BOTKING_TOP5_GAP_LAST", 2.0)      # ... and at the end of the two-minute wait take a gap up to this; before that SPREAD_MAX
STRICT_PREM = _env("BOTKING_STRICT_PREM", 80)           # B723 (owner 30 Dec "ज़रूरी नहीं कि हम लोग 5 ही शेयर रखें ... जैसा मार्केट हो"): the option of a 09:31 share costs at least this (rupees a piece)
EQUAL_RS = 15000.0                                      # ... and the record "the same money in every trade": each result reckoned as if this much had gone in
HARD_OUT = ("day", "bars", "vol", "contract")           # only these evening marks keep a share out of the five: no clean data, or no option at all
CALC = 2                                                # how the evening list reckons a lot; a list made with an older reckoning is made again before its day opens
ROLL_DAYS = int(_env("BOTKING_M931_ROLL_DAYS", 3))  # this many calendar days or fewer to expiry: the next month's option
HEDGE_STEPS = 2
EXPOSURE = 0.035                                    # rough extra margin on the sold leg (share of the contract value); shown as an estimate
FEE = 25.0                                          # rupees per order, as everywhere in the app
BASE_DAYS, BASE_MIN = 20, 10
FIRST_CHECK = 60
CHECK_AVG_PCT = -8.0
OPEN_M, PICK_M, PICK_LAST_M, TRY_LAST_M, OUT_M = 9 * 60 + 15, 9 * 60 + 31, 9 * 60 + 34, 9 * 60 + 37, 15 * 60 + 14
SECOND_WAIT_S, SECOND_LAST_M, SECOND_TRY_M = 300, 14 * 60 + 30, 5
READY_FROM_M, READY_LAST_M = 19 * 60 + 10, 8 * 60 + 58
READY_FILE, VOL_FILE, SPREAD_FILE, STATE_FILE, DAYS_FILE, CARD_FILE = (
    "morning-ready.json", "morning-vol16.json", "morning-spread.json", "morning-state.json", "morning-days.jsonl", "morning-card.json")
WHY = {"day": "आज का भाव नहीं आया", "bars": "कैंडल अधूरी", "vol": "वॉल्यूम का इतिहास कम", "contract": "ऑप्शन की सूची में नहीं", "costly": "लॉट महँगा", "cheap": "लॉट बहुत सस्ता",
       "spread": "ख़रीद-बिक्री का फ़र्क़ बड़ा", "skip": "आपने हटाया", "side": "एक तरफ़ 3 पहले से", "max": "5 पहले से", "noquote": "ऑप्शन का भाव नहीं मिला",
       "engine": "पेपर इंजन ने मना किया", "paused": "पहली जाँच में रुका", "ready": "तैयार सूची से बाहर", "held": "आपने सब नए सौदे रोके थे",
       "prem": "ऑप्शन ₹%g से सस्ता" % STRICT_PREM,
       "second": "स्टॉप के बाद दूसरा, सिर्फ़ रिकॉर्ड", "flat": "भाव खुलने वाले भाव पर ही"}


# ---------------- small helpers ----------------
def ist(now):
    return datetime.fromtimestamp(now, IST)


def day_of(now):
    return ist(now).date().isoformat()


def minute_of(now):
    d = ist(now)
    return d.hour * 60 + d.minute


def at_minute(now, minute):
    d = ist(now)
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() + minute * 60


def num(v):
    return type(v) in (int, float) and math.isfinite(v)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write_json(path, doc):
    tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, path)


# ---------------- evening side (signal runner) ----------------
def first16(bars, day):
    """(volume, open, close, bars) of 09:15-09:30 of `day` from 1-minute bars [t,o,h,l,c,v]; None when fewer than 12 of the 16 bars are there."""
    out = []
    for b in bars or []:
        if len(b) >= 6:
            d = ist(b[0])
            if d.date().isoformat() == day and OPEN_M <= d.hour * 60 + d.minute < PICK_M:
                out.append(b)
    if len(out) < 12:
        return None
    return sum(float(b[5] or 0) for b in out), float(out[0][1]), float(out[-1][4]), len(out)


def vol_add(book, name, day, vol):
    """One day's first-16-minute volume into the book {name: {day: volume}}; the newest 40 days stay."""
    if not (num(vol) and vol > 0):
        return False
    d = book.setdefault(name, {})
    d[day] = int(vol)
    for old in sorted(d)[:-40]:
        d.pop(old, None)
    return True


def vol_base(book, name, before):
    """(average of the last 20 days before `before`, how many days) - (None, n) with fewer than 10 days."""
    d = (book or {}).get(name) or {}
    v = [d[k] for k in sorted(d) if k < before][-BASE_DAYS:]
    return (sum(v) / float(len(v)) if len(v) >= BASE_MIN else None), len(v)


def daily_with_today(daily, minute, day):
    """The daily bars with `day` added from its own 1-minute bars when Dhan's daily answer does not have it yet (seen every evening 9-22 Dec: the
    21:40 list used prices up to the day before). Needs a whole session of bars; anything else gives the list back as it is."""
    daily = [b for b in (daily or []) if b and len(b) >= 5]
    if daily and day_of(daily[-1][0]) >= day:
        return daily
    m = [b for b in (minute or []) if len(b) >= 5 and day_of(b[0]) == day and OPEN_M <= minute_of(b[0]) < 15 * 60 + 30]
    if len(m) < 340 or minute_of(m[-1][0]) < 15 * 60 + 24:
        return daily
    return daily + [[int(at_minute(m[0][0], 0)), m[0][1], max(b[2] for b in m), min(b[3] for b in m), m[-1][4], sum(float(b[5] or 0) for b in m if len(b) > 5)]]


def last_session(now, trading_day):
    """The session whose prices are the newest ones at `now`: today from 09:15 of a trading day, else the trading day before."""
    t = now if minute_of(now) >= OPEN_M else now - 86400
    for _ in range(12):
        if trading_day(t):
            return day_of(t)
        t -= 86400
    return None


def closed_change(bars, ltp, day, before=None):
    """B714: the change % of session `day` once it is over, from the daily closes. Dhan's quote gives no change for an index after the close, and Home said 0.0% on a
    day of -0.46%. `ltp` (the last traded price, up to 0.2% off the official close) stands in until the day's own bar is there. None when the day before is not in the bars
    (`before` = the session before `day`: a file that ends earlier would give the change of several days)."""
    bars = [b for b in bars or [] if b and len(b) >= 5 and num(b[4]) and b[4] > 0]
    old = [b for b in bars if day_of(b[0]) < day]
    if not old or (before and day_of(old[-1][0]) < before) or (datetime.strptime(day, "%Y-%m-%d") - datetime.strptime(day_of(old[-1][0]), "%Y-%m-%d")).days > 6:   # a daily file that is days behind
        return None
    end = next((b[4] for b in reversed(bars) if day_of(b[0]) == day), ltp)
    return round(100.0 * (end / old[-1][4] - 1.0), 2) if num(end) and end > 0 else None


def move15(bars):
    tot = n = 0
    b = bars or []
    for i in range(0, len(b) - 15):
        if 840 <= b[i + 15][0] - b[i][0] <= 960 and b[i][4]:
            tot += abs(b[i + 15][4] / b[i][4] - 1.0)
            n += 1
    return 100.0 * tot / n if n >= 40 else None


def pick_expiry(expiries, day):
    """The nearest expiry with more than ROLL_DAYS calendar days left; the last listed one if none has (then the caller sees the few days left)."""
    d0 = datetime.strptime(day, "%Y-%m-%d").date()
    good = sorted(e for e in expiries or () if e >= day)
    for e in good:
        if (datetime.strptime(e, "%Y-%m-%d").date() - d0).days > ROLL_DAYS:
            return e
    return good[-1] if good else None


def contracts_of(contracts, names):
    """{"BSE|2026-12-29|2500|CE": [seg, sid, lot]} -> {name: {expiry: {strike: lot}}} in one pass."""
    want, out = set(names), {}
    for key, row in (contracts or {}).items():
        a = key.split("|")
        if len(a) == 4 and a[3] == "CE" and a[0] in want and isinstance(row, (list, tuple)) and len(row) == 3:
            try:
                out.setdefault(a[0], {}).setdefault(a[1], {})[float(a[2])] = int(row[2])
            except ValueError:
                continue
    return out


def workdays(a, b):
    """Mondays to Fridays after `a`, up to and including `b` (iso dates)."""
    a, b = (datetime.strptime(x, "%Y-%m-%d").date() for x in (a, b))
    return sum(1 for i in range(1, (b - a).days + 1) if (a + timedelta(days=i)).weekday() < 5)


def lot_cost(px, by_exp, exp, chain, data_day):
    """(rupees of one ATM lot, estimated?) from the evening chain. The chain is of the nearest expiry; for another one the premium grows with the
    square root of the working days left, counted from the day the prices are of. (None, False) without a chain or on the chain's own last day.
    B688: the days were calendar days from the day the list is FOR. On 1,521 real cases (NSE closing files Mar 2025 - Oct 2026, 0-3 days before the
    last days of a month's option) that was 27% too high in the middle and 48% off on the last day; this is 14% off either way, rather low than high -
    a share let through by mistake is stopped by the live price at 09:31, one kept out by mistake is lost."""
    rows = (((chain or {}).get("metrics") or {}).get("atm_window") or {}).get("rows") or []
    best = None
    for r in rows:
        try:
            c, p = float(r["ce"].get("last_price") or 0), float(r["pe"].get("last_price") or 0)
            if c > 0 and p > 0 and (best is None or abs(r["strike"] - px) < abs(best[0] - px)):
                best = (float(r["strike"]), (c + p) / 2.0)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    ks = (by_exp or {}).get(exp) or {}
    if not best or not ks:
        return None, False
    lot = ks[min(ks, key=lambda k: abs(k - px))]
    prem, est = best[1], False
    ce = str((chain or {}).get("expiry") or "")
    if ce != exp and ce:
        try:
            a, b = workdays(data_day, ce), workdays(data_day, exp)
        except ValueError:
            return None, False
        if a < 1 or b < 1:
            return None, False
        prem, est = prem * math.sqrt(b / float(a)), True
    return prem * lot, est


def build_ready(now, for_day, data_day, names, daily, minute, vols, chains, contracts, spreads):
    """The evening list for `for_day` from data up to `data_day` only. Every name gets a row; ok = False carries the reasons."""
    con = contracts_of(contracts, names)
    rows = {}
    for n in names:
        why = []
        d = daily_with_today((daily or {}).get(n), (minute or {}).get(n), data_day)
        px = float(d[-1][4]) if d and num(d[-1][4]) else None
        if not d or day_of(d[-1][0]) != data_day:
            why.append("day")
        f16 = first16((minute or {}).get(n), data_day)
        if not f16:
            why.append("bars")
        base, nb = vol_base(vols, n, for_day)
        if base is None:
            why.append("vol")
        last = [b for b in d[-10:] if b[4]]
        rng = 100.0 * sum((b[2] - b[3]) / b[4] for b in last) / len(last) if len(last) >= 5 else None
        exp = pick_expiry((con.get(n) or {}).keys(), for_day)
        cost, est = (None, False)
        if exp is None:
            why.append("contract")
        elif px:
            cost, est = lot_cost(px, con.get(n), exp, (chains or {}).get(n), data_day)
            if cost is not None and cost > LOT_MAX:
                why.append("costly")
            elif cost is not None and cost < LOT_MIN:
                why.append("cheap")
        spr = (spreads or {}).get(n)
        spr = spr[0] if isinstance(spr, (list, tuple)) and spr and num(spr[0]) else None
        if spr is not None and spr > SPREAD_EVENING:
            why.append("spread")
        m15 = move15((minute or {}).get(n))
        rows[n] = {"ok": not why, "why": why, "px": px, "rng": round(rng, 2) if rng is not None else None, "m15": round(m15, 2) if m15 is not None else None,
                   "exp": exp, "cost": int(cost) if cost is not None else None, "est": bool(est), "spr": round(spr, 2) if spr is not None else None,
                   "v16": int(base) if base else None, "n16": nb}
    good = [n for n in names if rows[n]["ok"]]
    clean = [n for n in names if not set(rows[n]["why"]) & {"day", "bars", "vol"}]
    top = sorted((n for n in good if rows[n]["rng"] is not None), key=lambda n: -rows[n]["rng"])[:5]
    return {"v": 1, "calc": CALC, "for": for_day, "data": data_day, "made": int(now), "rows": rows, "top": top,
            "n": [len(names), len(clean), len(good)], "whole": len(clean) >= 0.9 * len(names)}


def freeze_ready(base, doc, now):
    """Writes the list once. A list for a day that has already opened is never written or changed; an incomplete one may be made again before 08:58."""
    if now >= datetime.strptime(doc["for"], "%Y-%m-%d").replace(tzinfo=IST).timestamp() + READY_LAST_M * 60:
        return False
    p = os.path.join(base, READY_FILE)
    old = read_json(p)
    if old.get("for") == doc["for"]:
        if not doc.get("whole") or (old.get("whole") and old.get("calc", 1) >= doc.get("calc", 1)):
            return False
        try:   # B688: the list that is replaced stays on file, one line each
            os.makedirs(os.path.join(base, "keep"), exist_ok=True)
            with open(os.path.join(base, "keep", "morning-ready-replaced.jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(old, separators=(",", ":"), ensure_ascii=False) + "\n")
        except OSError:
            return False
    write_json(os.path.join(base, "morning-ready-%s.json" % doc["for"]), doc)
    write_json(p, doc)
    try:
        for f in sorted(x for x in os.listdir(base) if x.startswith("morning-ready-2"))[:-60]:
            os.remove(os.path.join(base, f))
    except OSError:
        pass
    return True


def score_day(base, day, daily, minute):
    """Report card of the list made BEFORE `day`: how far its five moved that day against the other ready names. Reads only the frozen file of that
    day, so nothing known later can flatter it. Kept once per day in morning-card.json."""
    doc = read_json(os.path.join(base, "morning-ready-%s.json" % day))
    if not doc.get("top") or float(doc.get("made") or 0) >= datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=IST).timestamp() + OPEN_M * 60:
        return None
    p = os.path.join(base, CARD_FILE)
    card = read_json(p)
    days = card.setdefault("days", {})
    if day in days:
        return days[day]
    rng = {}
    for n, r in doc["rows"].items():
        if r.get("ok"):
            d = daily_with_today((daily or {}).get(n), (minute or {}).get(n), day)
            b = next((x for x in reversed(d) if day_of(x[0]) == day and x[4]), None)
            if b:
                rng[n] = 100.0 * (b[2] - b[3]) / b[4]
    a, r = [rng[n] for n in doc["top"] if n in rng], [v for n, v in rng.items() if n not in doc["top"]]
    if len(a) < 4 or len(r) < 5:
        return None
    days[day] = [round(sum(a) / len(a), 2), round(sum(r) / len(r), 2)]
    for old in sorted(days)[:-60]:
        days.pop(old)
    write_json(p, card)
    return days[day]


class EveningJob:
    """The runner's evening work, one look a minute. deps: bars() | daily() | chains() | contracts() | fetch(name, lo, hi) | history (HistoryBank or None)
    | is_day(datetime) | next_day(now) -> iso date. Order: today's first-16-minute volumes, the older ones, last list's report card, the new list."""

    def __init__(self, base, names, deps, sleep=time.sleep):
        self.base, self.names, self.deps, self.sleep = base, names, deps, sleep
        self.next_try = 0.0
        self.again = {}                             # B688: day -> how often its list was reckoned again (an older reckoning found)

    def days_for(self, now):
        """(data day, day of the list) or None while the list is not due: 19:10 of a trading day to 08:58 of the next one, all day on holidays."""
        d, m = ist(now), minute_of(now)
        if self.deps["is_day"](d):
            if READY_LAST_M <= m < READY_FROM_M:
                return None
            if m >= READY_FROM_M:
                return d.date().isoformat(), self.deps["next_day"](now)
            for_day = d.date().isoformat()
        else:
            for_day = self.deps["next_day"](now)
        for k in range(1, 12):
            p = d - timedelta(days=k)
            if self.deps["is_day"](p):
                return p.date().isoformat(), for_day
        return None

    def volumes(self, data_day, minute, allow_calls):
        """The book of first-16-minute volumes: today from the live bars, older days from the saved day files, a name that still has fewer than 20 days
        (new on the list) from Dhan's past candles once a day."""
        p = os.path.join(self.base, VOL_FILE)
        doc = read_json(p)
        book, seen = doc.setdefault("vol", {}), doc.setdefault("seen", [])
        changed = False
        for n in self.names:
            f = first16(minute.get(n), data_day)
            if f and (book.get(n) or {}).get(data_day) != int(f[0]):
                changed |= vol_add(book, n, data_day, f[0])
        hist = self.deps.get("history")
        if hist is not None:
            for day in hist.days()[-35:]:
                if day in seen or day >= data_day:
                    continue
                bars = (hist.get(day, candles=True) or {}).get("bars") or {}
                for n in self.names:
                    f = first16(bars.get(n), day)
                    if f:
                        vol_add(book, n, day, f[0])
                seen.append(day)
                changed = True
            del seen[:-60]
        tried = doc.setdefault("tried", {})
        if allow_calls:
            d1 = datetime.strptime(data_day, "%Y-%m-%d").date()
            for n in self.names:
                if len(book.get(n) or {}) >= BASE_DAYS or tried.get(n) == data_day:
                    continue
                tried[n] = data_day
                changed = True
                for k in range(6):   # 6 x 5 calendar days back
                    hi = d1 - timedelta(days=5 * k)
                    try:
                        bars = self.deps["fetch"](n, (hi - timedelta(days=4)).isoformat(), hi.isoformat())
                    except Exception:
                        bars = []
                    for day in {day_of(b[0]) for b in bars or [] if b}:
                        f = first16(bars, day)
                        if f and day not in (book.get(n) or {}):
                            vol_add(book, n, day, f[0])
                    self.sleep(6)
        if changed:
            write_json(p, doc)
        return book

    def turn(self, now):
        due = self.days_for(now)
        if not due or not due[1] or now < self.next_try:
            return None
        data_day, for_day = due
        old = read_json(os.path.join(self.base, READY_FILE))
        if old.get("for") == for_day and old.get("whole"):
            if old.get("calc", 1) >= CALC or self.again.get(for_day, 0) >= 3:
                return None
            self.again[for_day] = self.again.get(for_day, 0) + 1
        self.next_try = now + 600
        minute = self.deps["bars"]()
        minute = {n: list(minute.get(n) or []) for n in self.names}
        daily = self.deps["daily"]()
        book = self.volumes(data_day, minute, True)
        try:
            score_day(self.base, data_day, daily, minute)
        except Exception as exc:
            print("MORNING_CARD failed:", type(exc).__name__, flush=True)
        sp = read_json(os.path.join(self.base, SPREAD_FILE))
        doc = build_ready(now, for_day, data_day, self.names, daily, minute, book, self.deps["chains"](), self.deps["contracts"](),
                          sp.get("names") if sp.get("day") == data_day else {})
        done = freeze_ready(self.base, doc, now)
        print("MORNING_LIST for %s data %s | clean %d ready %d of %d | top %s | %s" % (
            for_day, data_day, doc["n"][1], doc["n"][2], doc["n"][0], " ".join(doc["top"]), "saved" if done else "kept the old one"), flush=True)
        return doc


# ---------------- morning side (gateway) ----------------
def quote_ok(q, now, max_age):
    return bool(q) and num(q.get("bid")) and num(q.get("ask")) and 0 < q["bid"] <= q["ask"] and now - float(q.get("t") or 0) <= max_age


def spread_pct(q):
    return 100.0 * (q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2.0)


def sell_px(q):
    """What a sale gets now: the bid; the last price when there is no believable bid."""
    if not q:
        return None
    b, l = q.get("bid"), q.get("ltp")
    if num(b) and b > 0 and (not num(l) or l <= 0 or b >= 0.8 * l):
        return float(b)
    return float(l) if num(l) and l > 0 else None


def buy_px(q):
    if not q:
        return None
    a, l = q.get("ask"), q.get("ltp")
    if num(a) and a > 0 and (not num(l) or l <= 0 or a <= 1.25 * l + 0.1):
        return float(a)
    return float(l) if num(l) and l > 0 else None


def choose(rows, ready, skip=(), paused=False):
    """[(name, side, None or why it is only recorded)] - the biggest move first, at most MAX_PICKS trades, at most SIDE_MAX on one side."""
    hits = [n for n, r in rows.items() if num(r.get("x")) and r["x"] > VOL_X and num(r.get("mv")) and r["mv"] != 0]
    hits.sort(key=lambda n: (-abs(rows[n]["mv"]), n))
    out, cnt = [], {"CE": 0, "PE": 0}
    for n in hits:
        side = "CE" if rows[n]["mv"] > 0 else "PE"
        rr = (ready.get("rows") or {}).get(n) or {}
        if n in skip:
            why = "skip"
        elif not rr.get("ok"):
            why = (rr.get("why") or ["ready"])[0]
        elif paused:
            why = "paused"
        elif cnt["CE"] + cnt["PE"] >= MAX_PICKS:
            why = "max"
        elif cnt[side] >= SIDE_MAX:
            why = "side"
        else:
            why = None
            cnt[side] += 1
        out.append((n, side, why))
    return out


def equal_money(t):
    """The net result of a trade had EQUAL_RS gone into it instead of one lot (a part of a lot counts: this is only a record)."""
    if not (num(t.get("net")) and num(t.get("in")) and t["in"] > 0 and t.get("lot")):
        return None
    return round((t["net"] + 2 * FEE) / (t["in"] * t["lot"]) * EQUAL_RS - 2 * FEE)


class MorningBot:
    """deps (functions): stock(name) -> {"ltp","vol","open","t"} | chain(name) -> {expiry: [strikes]} | contract(name, exp, strike, side) -> {"seg","sid","lot"}
    | quote(seg, sid) -> {"bid","ask","ltp","t"} | want(seg, sid) | alive(now) -> bool | trading_day(now) -> bool | open(...) -> position
    | position(id) -> position or None | close(id, price, reason) | index(name) -> % move or None | vix() | old(since) -> stats of the recorded old bot."""

    state_file, days_file, day_keys = STATE_FILE, DAYS_FILE, ("d", "at", "st", "rows", "snap", "trades")
    five = strict = None                            # FiveBot / StrictBot, when they run beside this one
    lot_max, gap_last = LOT_MAX, SPREAD_MAX         # B688: the most one lot may cost; the widest gap taken at the end of the wait
    prem_min = 0                                    # B723: the least the option itself may cost (StrictBot alone has one)

    def __init__(self, base, deps, clock=time.time):
        self.base, self.deps, self.clock = base, deps, clock
        self.lock = threading.RLock()
        self.ready, self.ready_mt = {}, None
        self.spread = {}
        self.spread_day = None
        self.saved = self.want_at = self.spread_saved = 0.0
        self.err = None
        self.s = {"v": 1, "since": None, "day": {}, "closed": [], "skip": {}}
        if base:
            d = read_json(os.path.join(base, self.state_file))
            if d.get("v") == 1:
                self.s.update(d)
            sp = read_json(os.path.join(base, SPREAD_FILE))
            self.spread_day, self.spread = sp.get("day"), {k: [v[0]] * min(3, v[1]) for k, v in (sp.get("names") or {}).items() if isinstance(v, list) and len(v) == 2}

    # ---- files ----
    def path(self, name):
        return os.path.join(self.base, name)

    def _keep(self, name, rows):
        """B676: append-only lines (one JSON a line) - what is written here is never cut or rewritten."""
        try:
            fn = self.path(name)
            os.makedirs(os.path.dirname(fn), exist_ok=True)
            with open(fn, "a", encoding="utf-8") as fh:
                for r in rows:
                    fh.write(json.dumps(r, separators=(",", ":"), default=str) + "\n")
        except Exception:
            pass

    def save(self, now, force=True):
        if self.base and (force or now - self.saved >= 30):
            self.saved = now
            write_json(self.path(self.state_file), self.s)

    def load_ready(self):
        if not self.base:
            return self.ready
        try:
            mt = os.stat(self.path(READY_FILE)).st_mtime
        except OSError:
            return self.ready
        if mt != self.ready_mt:
            d = read_json(self.path(READY_FILE))
            if d.get("rows"):
                self.ready, self.ready_mt = d, mt
        return self.ready

    def set_skip(self, name, on):
        """The owner takes one name off the list of the coming morning (or puts it back). No effect once that morning's picks are made."""
        with self.lock:
            r = self.load_ready()
            d = r.get("for")
            if not d or name not in (r.get("rows") or {}):
                raise ValueError("यह नाम तैयार सूची में नहीं")
            if self.clock() >= datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=IST).timestamp() + PICK_M * 60:
                raise ValueError("आज का चुनाव हो चुका, अब बदल नहीं सकते")
            cur = set(self.s["skip"].get(d) or [])
            (cur.add if on else cur.discard)(name)
            self.s["skip"] = {d: sorted(cur)}
            self.save(self.clock())
            return sorted(cur)

    def note_spread(self, name, spr, now):
        """The usual gap between bid and ask of a name's ATM options during the day (from the live windows the gateway has anyway)."""
        if not num(spr) or not (9 * 60 + 25 <= minute_of(now) < 15 * 60 + 20):
            return
        d = day_of(now)
        with self.lock:
            if self.spread_day != d:
                if self.spread_day and self.spread and self.base:   # B676: the finished day's bid-ask gaps go to morning-spread-days.jsonl before the new day starts
                    self._keep("morning-spread-days.jsonl", [{"day": self.spread_day, "names": {k: [sorted(x)[len(x) // 2], len(x)] for k, x in self.spread.items() if x}}])
                self.spread_day, self.spread = d, {}
            v = self.spread.setdefault(name, [])
            v.append(round(float(spr), 3))
            del v[:-400]
            if self.base and now - self.spread_saved >= 600:
                self.spread_saved = now
                write_json(self.path(SPREAD_FILE), {"day": d, "names": {k: [sorted(x)[len(x) // 2], len(x)] for k, x in self.spread.items() if x}})

    # ---- one look (about every second) ----
    def step(self):
        now = self.clock()
        with self.lock:
            m = minute_of(now)
            if not self.deps["trading_day"](now) or not (8 * 60 <= m < 15 * 60 + 40):
                return
            day = self.s["day"]
            if day.get("d") != day_of(now):
                left = [t for t in day.get("trades") or [] if t.get("st") == "open"]   # the server was off at the close: they end at the first price
                day = self.s["day"] = {"d": day_of(now), "st": "wait", "pre": {}, "snap": {}, "rows": {}, "trades": left}
                self.save(now)
            r = self.load_ready()
            if day["st"] == "wait":
                self._before(now, m, day, r)
            if day["st"] in ("picked", "none", "nodata", "noready") or day["trades"]:
                self._after(now, m, day)
            self.save(now, False)

    def _names(self, r):
        return list((r.get("rows") or {}).keys())

    def _before(self, now, m, day, r):
        good = r.get("for") == day["d"]
        names = self._names(r)
        if 9 * 60 + 8 <= m < OPEN_M:   # the volume of the pre-open auction, to be taken off (the 1-minute history starts at 09:15)
            for n in names:
                q = self.deps["stock"](n)
                if q and num(q.get("vol")) and now - float(q.get("t") or 0) <= 120:
                    day["pre"][n] = int(q["vol"])
            return
        if m < OPEN_M:
            return
        if m >= 9 * 60 + 20 and "0920" not in day["snap"]:
            day["snap"]["0920"] = self._vols(names, now)
        if good and PICK_M - 4 <= m < PICK_M and now - self.want_at >= 20:   # the options of the likely names get on the live feed a few minutes early
            self.want_at = now
            for n, x in self._measure(now, day, r).items():
                if num(x.get("x")) and x["x"] > 0.66 * VOL_X:
                    for side in ("CE", "PE"):
                        self._legs({"n": n, "s": side}, x["px"], day["d"])
        if m < PICK_M:
            return
        if not good:
            day["st"] = "noready"
        elif m > TRY_LAST_M:                        # the server was off at 09:31: hours later is not this rule any more
            day["st"] = "nodata"
        elif not self.deps["alive"](now) and m < PICK_LAST_M:
            return
        else:
            rows = self._measure(now, day, r)
            if sum(1 for x in rows.values() if num(x.get("x"))) < 0.6 * max(1, r["n"][1]):
                if m < PICK_LAST_M:
                    return
                day["st"] = "nodata"
            day["rows"] = rows
            if day["st"] == "wait":
                self.s["since"] = self.s.get("since") or day["d"]
                got = choose(rows, r, self.s["skip"].get(day["d"]) or (), self.check()["paused"])
                nf = self.deps["index"]("NIFTY")
                for n, side, why in got:
                    day["trades"].append({"n": n, "s": side, "d": day["d"], "st": "try", "miss": why, "x": rows[n]["x"], "mv": rows[n]["mv"], "spot": rows[n]["px"],
                                          "nf": nf, "vix": (self.deps["vix"]() or {}).get("ltp")})
                day["st"] = "picked" if got else "none"
        day["at"] = int(now)
        self.save(now)

    def _vols(self, names, now):
        out = {}
        for n in names:
            q = self.deps["stock"](n)
            if q and num(q.get("vol")):
                out[n] = int(q["vol"])
        return out

    def _measure(self, now, day, r):
        """name -> {"x": volume against its own average, "mv": % since the day's open, "px"}; "no" says what was missing."""
        t0 = at_minute(now, OPEN_M)
        el = (now - t0) / 60.0
        out = {}
        for n, rr in (r.get("rows") or {}).items():
            q = self.deps["stock"](n) or {}
            base = rr.get("v16")
            if not base:
                out[n] = {"no": "vol"}
                continue
            if not (num(q.get("vol")) and num(q.get("ltp")) and num(q.get("open")) and q["open"] > 0 and q["ltp"] > 0) or not t0 <= float(q.get("t") or 0) or now - q["t"] > 90:
                out[n] = {"no": "px"}
                continue
            v, pre = float(q["vol"]), float(day["pre"].get(n) or 0)
            if 0 < pre < 0.5 * v:
                v -= pre
            if el > 16:
                v *= 16.0 / el      # looked a little late: the volume of 16 minutes
            out[n] = {"x": round(v / base, 2), "mv": round(100.0 * (q["ltp"] / q["open"] - 1.0), 3), "px": q["ltp"], "v": int(v)}
        return out

    # ---- options ----
    def _legs(self, t, spot, day):
        """Fills the option to buy (ATM) and the one the hedge record sells (two strikes further out) and asks for both on the live feed."""
        ch = self.deps["chain"](t["n"]) or {}
        exp = pick_expiry(ch.keys(), day)
        ks = sorted(ch.get(exp) or [])
        if not ks:
            return False
        i = min(range(len(ks)), key=lambda j: (abs(ks[j] - spot), ks[j]))
        c = self.deps["contract"](t["n"], exp, ks[i], t["s"])
        if not c:
            return False
        t.update(exp=exp, k=ks[i], seg=c["seg"], sid=c["sid"], lot=c["lot"])
        self.deps["want"](c["seg"], c["sid"])
        j = i + HEDGE_STEPS if t["s"] == "CE" else i - HEDGE_STEPS
        h = self.deps["contract"](t["n"], exp, ks[j], t["s"]) if 0 <= j < len(ks) else None
        if h:
            t["h"] = {"k": ks[j], "seg": h["seg"], "sid": h["sid"]}
            self.deps["want"](h["seg"], h["sid"])
        return True

    def _try(self, t, now, m):
        last = m >= t.get("dl", TRY_LAST_M)
        if "sid" not in t and not self._legs(t, t["spot"], t["d"]):
            t.update(st="miss", miss=t.get("miss") or "contract")
            return
        q = self.deps["quote"](t["seg"], t["sid"])
        if not quote_ok(q, now, 20):
            if last:
                t.update(st="miss", miss=t.get("miss") or "noquote")
            return
        gap, cost = spread_pct(q), q["ask"] * t["lot"]
        if not t.get("miss"):
            late = last or bool(t.get("late"))      # B688: a name that takes a free place after the wait gets the wider limit at once
            wide = gap > (self.gap_last if late else SPREAD_MAX)
            if q["ask"] < self.prem_min:
                t["miss"] = "prem"
            elif cost > self.lot_max:
                if wide and not last and self.gap_last > SPREAD_MAX:
                    return                          # a far-off seller's price says nothing about the lot yet
                t["miss"] = "costly"
            elif cost < LOT_MIN:
                t["miss"] = "cheap"
            elif wide:
                if not last:
                    return
                t["miss"] = "spread"
        ask = float(q["ask"])
        stop = round(ask * (1 - STOP_PCT / 100.0), 2)
        if not t.get("miss") and self.deps.get("held") and self.deps["held"]():   # B726: followed to its exit like every missed one, only no paper money goes in
            t["miss"] = "held"
        if not t.get("miss"):
            try:
                pos = self.deps["open"](t["n"], t["exp"], t["k"], t["s"], {"seg": t["seg"], "sid": t["sid"], "lot": t["lot"]}, ask, stop, [q["bid"], q["ask"]])
                t["id"] = pos["id"]
            except Exception as exc:
                t["miss"], t["err"] = "engine", str(exc)[:60]
        t.update(st="open", **{"in": ask, "stop": stop, "ba0": [q["bid"], q["ask"]], "gap0": round(gap, 2), "t0": int(now), "money": int(cost), "low": 0.0, "high": 0.0})

    # ---- while trades run ----
    def _second(self, t, now, m, day):
        """The stopped name once more, as a record: no paper position, not in the bot's result."""
        if now - t["t1"] < SECOND_WAIT_S:
            return
        t["again"] = 1
        if m >= SECOND_LAST_M:
            return
        q = self.deps["stock"](t["n"]) or {}
        if not (num(q.get("ltp")) and num(q.get("open")) and q["open"] > 0 and q["ltp"] > 0 and now - float(q.get("t") or 0) <= 90) or q["ltp"] == q["open"]:
            t.pop("again")      # no fresh price (or exactly at the open): looked at again a second later
            return
        mv = round(100.0 * (q["ltp"] / q["open"] - 1.0), 3)
        day["trades"].append({"n": t["n"], "s": "CE" if mv > 0 else "PE", "d": t["d"], "st": "try", "miss": "second", "two": 1, "dl": m + SECOND_TRY_M, "x": t["x"], "mv": mv,
                              "spot": q["ltp"], "nf": self.deps["index"]("NIFTY"), "vix": t.get("vix")})

    def _after(self, now, m, day):
        if m >= 10 * 60 and "1000" not in day["snap"] and day["rows"]:
            day["snap"]["1000"] = self._vols(day["rows"], now)
        for t in list(day["trades"]):
            old = t["d"] != day["d"]
            if t["st"] == "out" and t.get("id") and t.get("why") == "STOP_LOSS" and not t.get("again") and not old:
                self._second(t, now, m, day)
            if t["st"] == "try":
                self._try(t, now, m)
                if t["st"] != "try":
                    self.save(now)
            if t["st"] == "open":
                self._run(t, now, m, old)
            elif t["st"] == "out" and not t.get("hold") and not old:   # stopped earlier: the same option is followed to 15:14 to see what waiting would have given
                self._hold(t, now, m)
        if now - self.want_at >= 60:   # keeps every followed option on the live feed (also after a restart)
            self.want_at = now
            for t in day["trades"]:
                if t.get("sid") and (t["st"] == "open" or (t["st"] == "out" and not t.get("hold"))):
                    for leg in (t, t.get("h") or {}):
                        if leg.get("sid"):
                            self.deps["want"](leg["seg"], leg["sid"])
        if m >= OUT_M + 1 and day["st"] != "done" and not any(t["st"] in ("try", "open") for t in day["trades"]):
            self._finish(now, day)

    def _hedge_in(self, t, now):
        h = t.get("h")
        if not h or "in" in h or h.get("no"):
            return
        q = self.deps["quote"](h["seg"], h["sid"])
        if quote_ok(q, now, 60):
            h.update(**{"in": float(q["bid"]), "ba0": [q["bid"], q["ask"]], "t0": int(now), "low": 0.0,
                        "money": int((t["in"] - q["bid"]) * t["lot"] + EXPOSURE * t["spot"] * t["lot"])})
        elif now - t["t0"] > 90:
            h["no"] = "noquote"

    def _marks(self, t, now):
        """(sale price, net if sold now, buy-back price of the sold leg, net of the hedged pair) - after costs."""
        q = self.deps["quote"](t["seg"], t["sid"])
        px = sell_px(q) if q and now - float(q.get("t") or 0) <= 600 else None
        net = (px - t["in"]) * t["lot"] - 2 * FEE if px is not None else None
        h = t.get("h") or {}
        hb = hn = None
        if "in" in h:
            hq = self.deps["quote"](h["seg"], h["sid"])
            hb = buy_px(hq) if hq and now - float(hq.get("t") or 0) <= 600 else None
            if hb is not None and px is not None:
                hn = net - (hb - h["in"]) * t["lot"] - 2 * FEE
        return q, px, net, hb, hn

    def _run(self, t, now, m, old):
        if not old:
            self._hedge_in(t, now)
        q, px, net, hb, hn = self._marks(t, now)
        h = t.get("h") or {}
        if net is not None:
            t["px"], t["net"] = px, round(net)
            t["low"], t["high"] = min(t["low"], round(net)), max(t["high"], round(net))
        if hn is not None:
            h["px"], h["net"], h["low"] = hb, round(hn), min(h.get("low", 0.0), round(hn))
        out = why = None
        pos = self.deps["position"](t["id"]) if t.get("id") else None
        if t.get("id") and (pos is None or pos.get("status") != "OPEN"):   # the paper engine ended it (stop, by hand, 15:15)
            out, why = float((pos or {}).get("exit") or t.get("px") or t["in"]), (pos or {}).get("reason") or "GONE"
            if pos and num(pos.get("net_pnl")):
                net = pos["net_pnl"]
        elif not t.get("id") and q and num(q.get("ltp")) and 0 < q["ltp"] <= t["stop"] and now - float(q.get("t") or 0) <= 60:
            out, why = min(t["stop"], px or t["stop"]), "STOP_LOSS"
        elif (m >= OUT_M or old) and px is not None and OPEN_M < m:
            fine = quote_ok(q, now, 60) and q["bid"] >= 0.9 * float(q.get("ltp") or q["bid"])
            if fine or now >= at_minute(now, OUT_M) + 40 or old:
                out, why = px, "TIME_1514"
                if t.get("id"):
                    try:
                        self.deps["close"](t["id"], px, why)
                        pos = self.deps["position"](t["id"])
                        net = pos["net_pnl"] if pos and num(pos.get("net_pnl")) else net
                    except Exception as exc:
                        self.err = type(exc).__name__
                        return
        if out is None:
            return
        t.update(st="out", out=round(out, 2), why=why, t1=int(now), net=round(net if net is not None and why != "STOP_LOSS" or t.get("id") else (out - t["in"]) * t["lot"] - 2 * FEE))
        t["ba1"] = [q.get("bid"), q.get("ask")] if q else None
        g0 = (t["ba0"][1] - t["ba0"][0]) / 2.0
        g1 = (t["ba1"][1] - t["ba1"][0]) / 2.0 if t["ba1"] and num(t["ba1"][0]) and num(t["ba1"][1]) and t["ba1"][1] >= t["ba1"][0] > 0 else g0
        t["cost"] = round(2 * FEE + (g0 + g1) * t["lot"])
        t["low"] = min(t["low"], t["net"])
        if "in" in h and hb is not None:
            h["out"] = hb
            h["net"] = round(t["net"] - (hb - h["in"]) * t["lot"] - 2 * FEE)
            h["low"] = min(h.get("low", 0.0), h["net"])
        elif "in" in h:
            h["no"] = "noquote"
        if why == "TIME_1514":
            t["hold"] = [t["net"], h.get("net") if "out" in h else None]
        self.s["closed"].append({"d": t["d"], "n": t["n"], "s": t["s"], "real": bool(t.get("id")), "miss": t.get("miss"), "x": t.get("x"), "in": t["in"], "lot": t["lot"], "net": t["net"],
                                 "cost": t["cost"], "gap": t["gap0"], "why": why, "two": t.get("two"), "h": h.get("net") if "out" in h else None, "low": t["low"], "hl": h.get("low") if "out" in h else None})
        if self.base and len(self.s["closed"]) > 1500:   # B676: the cut rows go to keep/morning-closed-YYYYMM.jsonl first
            self._keep(os.path.join("keep", "%s-closed-%s.jsonl" % (self.state_file.split("-")[0], datetime.fromtimestamp(now, IST).strftime("%Y%m"))), self.s["closed"][:-1500])
        del self.s["closed"][:-1500]
        self.save(now)

    def _hold(self, t, now, m):
        if m < OUT_M:
            return
        _q, _px, net, _hb, hn = self._marks(t, now)
        if net is not None or m > OUT_M:
            t["hold"] = [round(net) if net is not None else None, round(hn) if hn is not None else None]

    def _finish(self, now, day):
        """The day's record: every ready name at 09:31 and where it stood at 15:14, picked or not - so the rule can be checked on days nobody had seen."""
        if day["rows"]:
            for n, x in day["rows"].items():
                q = self.deps["stock"](n)
                if q and num(q.get("ltp")) and num(x.get("px")) and x["px"] > 0:
                    x["end"] = round(100.0 * (q["ltp"] / x["px"] - 1.0), 3)
        day["st"] = "done" if day["st"] in ("picked", "none") else day["st"]
        day["done"] = int(now)
        if self.base and not day.get("kept"):
            day["kept"] = 1
            try:
                with open(self.path(self.days_file), "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({k: day.get(k) for k in self.day_keys}, separators=(",", ":"), ensure_ascii=False) + "\n")
            except OSError as exc:
                self.err = type(exc).__name__
        self.save(now)

    # ---- numbers ----
    def check(self):
        """The first check the owner was promised: after 60 real paper trades an average worse than -8% of the money stops new ones (records go on)."""
        c = [x for x in self.s["closed"] if x.get("real")]
        avg = sum(100.0 * x["net"] / (x["in"] * x["lot"]) for x in c) / len(c) if c else None
        return {"n": len(c), "of": FIRST_CHECK, "avg_pct": round(avg, 2) if avg is not None else None, "paused": len(c) >= FIRST_CHECK and avg < CHECK_AVG_PCT}

    @staticmethod
    def _stat(rows):
        if not rows:
            return {"n": 0}
        by = {}
        for d, v in rows:
            by[d] = by.get(d, 0) + v
        return {"n": len(rows), "w": sum(1 for _d, v in rows if v > 0), "avg": round(sum(v for _d, v in rows) / float(len(rows))), "sum": round(sum(v for _d, v in rows)),
                "worst": round(min(min(by.values()), 0))}

    def totals(self):
        c = self.s["closed"]
        real = [x for x in c if x.get("real")]
        pair = [x for x in real if num(x.get("h"))]
        out = {"m": self._stat([(x["d"], x["net"]) for x in real]), "rec": self._stat([(x["d"], x["net"]) for x in c if not x.get("real") and not x.get("two")]),
               "two": self._stat([(x["d"], x["net"]) for x in c if x.get("two")]),
               "buy": self._stat([(x["d"], x["net"]) for x in pair]), "hedge": self._stat([(x["d"], x["h"]) for x in pair])}
        if real:
            out["m"]["cost"] = round(sum(x["cost"] for x in real) / float(len(real)))
        return out

    def today(self, day):
        """The 09:31 version's own trades of the day (running ones at their price now) and since the start, for the table beside the old bot."""
        t = [x for x in day.get("trades") or [] if x.get("id") and x.get("d") == day.get("d")]
        done, tot = [x["net"] for x in t if x["st"] == "out"], self._stat([(x["d"], x["net"]) for x in self.s["closed"] if x.get("real")])
        return {"n": len(t), "open": len(t) - len(done), "w": sum(1 for v in done if v > 0), "l": sum(1 for v in done if v <= 0),
                "net": sum(x["net"] for x in t if num(x.get("net"))), "tn": tot["n"], "tw": tot.get("w", 0), "tnet": tot.get("sum", 0)}

    def both(self, day):
        """{"m": the 09:31 version, "a": the old bot with the lots it took (1-3-6), "l136": the chain now, "o": the same at 1 lot, "r": the old bot's trades the other way round, "b": trades its direction rule stopped, "w": its trades with a 15% stop, "x": its trades sold after 5 minutes, "p" / "q": with stop 10% and target 5% / 7% (all but m and o record only)}"""
        try:
            d = self.deps["duel"]() or {}
        except Exception:
            d = {}
        return {"m": self.today(day), "a": d.get("a"), "l136": d.get("l136"), "o": d.get("o"), "r": d.get("r"), "b": d.get("b"), "w": d.get("w"), "x": d.get("x"), "p": d.get("p"), "q": d.get("q"), "lk": d.get("lk"), "s": d.get("s"), "s2": d.get("s2"), "f2": d.get("f2"), "m4": d.get("m4"), "m6": d.get("m6"), "since": d.get("since")}

    def _show(self, t):
        h = t.get("h") or {}
        out = {k: t.get(k) for k in ("n", "s", "k", "x", "mv", "st", "in", "px", "out", "stop", "net", "low", "money", "lot", "why", "t0", "t1", "id", "gap0", "cost", "two")}
        out["miss"] = WHY.get(t.get("miss"), t.get("miss")) if t.get("miss") else None
        if num(t.get("in")) and num(t.get("net")) and t.get("lot"):
            out["pct"] = round(100.0 * t["net"] / (t["in"] * t["lot"]), 1)
        out["h"] = {k: h.get(k) for k in ("k", "in", "px", "out", "net", "low", "money", "no")} if h else None
        return out

    def view(self):
        """Everything the phone shows (rides along with the cards it already fetches)."""
        now = self.clock()
        if not self.lock.acquire(timeout=1.0):
            return None
        try:
            r = self.load_ready()
            day = self.s["day"] if self.s["day"].get("d") == day_of(now) else {}
            rows = r.get("rows") or {}
            card = [v for _k, v in sorted((read_json(self.path(CARD_FILE)).get("days") or {}).items())] if self.base else []
            pub = {"v": 1, "at": int(now), "day": day.get("d"), "st": day.get("st") or "wait", "pick_at": day.get("at"),
                   "picks": [self._show(t) for t in day.get("trades") or [] if t["d"] == day.get("d") or t["st"] == "open"],
                   "idx": [[n, self.deps["index"](n)] for n in ("NIFTY", "BANKNIFTY", "SENSEX")], "sum": self.totals(), "both": self.both(day), "check": self.check(), "vol_x": VOL_X, "err": self.err,
                   "ready": {"for": r.get("for"), "data": r.get("data"), "made": r.get("made"), "n": r.get("n"),
                             "top": [dict(n=n, **{k: rows[n].get(k) for k in ("rng", "m15", "cost", "est", "spr")}) for n in r.get("top") or [] if n in rows],
                             "ok": [n for n in rows if rows[n].get("ok") and n not in (r.get("top") or [])],
                             "out": [[n, WHY.get((rows[n].get("why") or ["?"])[0], "?")] for n in rows if not rows[n].get("ok")],
                             "all": [n for n in rows if not set(rows[n].get("why") or ()) & set(HARD_OUT)],   # B688: the shares the five a day may take
                             "skip": self.s["skip"].get(r.get("for")) or []} if rows else None,
                   "card": [len(card), round(sum(v[0] for v in card) / len(card), 2), round(sum(v[1] for v in card) / len(card), 2)] if card else None}
            if self.five is not None:
                pub["five"] = self.five.block()
            if self.strict is not None:
                pub["strict"] = self.strict.block()
            return json.loads(json.dumps(pub))
        finally:
            self.lock.release()


class FiveBot(MorningBot):
    """B675 (owner 24 Dec "5 शेयर चुनेंगे जिसमें सबसे ज़्यादा हो और उसी में अपना वो ट्रेड करे"): five shares EVERY day, PAPER ONLY - at 09:31 the five with the most
    first-16-minute volume against their own 20-day average, whether or not that is above 3 times; CALL above the day's open, PUT below, one ATM lot, one trade
    per name, the same exits as the 3-times version. A name whose option cannot be bought (gap, lot price, no quote) makes room for the next one of the ranking.
    B688 (owner 24 Dec 23:14): every share with clean data is ranked, by volume alone. The evening's marks "lot too dear" and "gap too wide" do not count here
    (near an expiry they are guesses about another month's option, and left 9 shares of 36 for 28 Dec); the live price of the option itself decides at 09:31:
    a lot up to FIVE_LOT_MAX, a gap up to SPREAD_MAX, at the end of the two-minute wait up to FIVE_GAP_LAST. The gap is written down with every trade.
    All five may be on one side; the split is kept. Paper book, state and result are its own, so the 3-times version counts exactly as before - a share both
    of them take is bought once in each book. The numbers of the morning are the 3-times version's own: one measurement for both."""
    state_file, days_file, day_keys = "top5-state.json", "top5-days.jsonl", ("d", "at", "st", "rank", "left", "trades")
    lot_max, gap_last, slot = FIVE_LOT_MAX, FIVE_GAP_LAST, "five"

    def __init__(self, base, deps, main, clock=time.time):
        MorningBot.__init__(self, base, deps, clock)
        self.main = main
        setattr(main, self.slot, self)

    def load_ready(self):
        return self.main.load_ready()

    def check(self):
        return dict(MorningBot.check(self), paused=False)       # five every day is the owner's wish: the first check is shown, it stops nothing

    def _rank(self, rows, r, day):
        """([[name, x, % since the open]] most volume first, every share with clean data; [[name, x, why]] the ones left out)."""
        skip, ok, left = self.main.s["skip"].get(day) or (), [], []
        for n in sorted((n for n, x in rows.items() if num(x.get("x"))), key=lambda n: (-rows[n]["x"], n)):
            rr, x = (r.get("rows") or {}).get(n) or {}, rows[n]
            hard = [w for w in rr.get("why") or () if w in HARD_OUT] or ([] if rr.get("ok") or rr.get("why") else ["ready"])
            why = "skip" if n in skip else hard[0] if hard else "flat" if not num(x.get("mv")) or x["mv"] == 0 else None
            if why:
                left.append([n, x["x"], why])
            else:
                ok.append([n, x["x"], x["mv"], x["px"]])
        return ok, left

    def _before(self, now, m, day, r):
        md = self.main.s["day"]
        if m < PICK_M - 4 or md.get("d") != day["d"]:
            return
        if m < PICK_M:
            if r.get("for") == day["d"] and now - self.want_at >= 20:   # the likely options get on the live feed a few minutes early
                self.want_at = now
                for n, _x, mv, px in self._rank(self.main._measure(now, md, r), r, day["d"])[0][:2 * FIVE]:
                    self._legs({"n": n, "s": "CE" if mv > 0 else "PE"}, px, day["d"])
            return
        if md["st"] == "wait":
            return                                  # it is still waiting for the feed, at most until 09:34
        if md["st"] in ("noready", "nodata"):
            day["st"] = md["st"]
        elif m > FIVE_LAST_M:
            day["st"] = "nodata"
        else:
            rank, left = self._rank(md.get("rows") or {}, r, day["d"])
            self.s["since"] = self.s.get("since") or day["d"]
            day["rank"], day["next"] = rank[:40], 0
            day["left"] = [x for x in left if len(rank) < FIVE or x[1] > rank[FIVE - 1][1]]     # more volume than the fifth name, but no usable option
            day["st"] = "picked" if rank else "none"
            for _ in range(FIVE):
                self._add(day, m)
        day["at"] = int(now)
        self.save(now)

    def _add(self, day, m):
        i = day["next"]
        if i >= len(day["rank"]):
            return
        day["next"] = i + 1
        n, x, mv, px = day["rank"][i]
        day["trades"].append({"n": n, "s": "CE" if mv > 0 else "PE", "d": day["d"], "st": "try", "miss": None, "x": x, "mv": mv, "spot": px, "dl": m + (1 if m >= PICK_M + 2 else 2), "late": int(m >= PICK_M + 2),
                              "nf": self.deps["index"]("NIFTY"), "vix": (self.deps["vix"]() or {}).get("ltp")})

    def _try(self, t, now, m):
        MorningBot._try(self, t, now, m)
        if t["st"] == "open" and not t.get("id") and not t.get("two") and t.get("miss") != "held":      # not bought: no record is followed, the next name gets the place
            t["st"] = "miss"

    def _after(self, now, m, day):
        MorningBot._after(self, now, m, day)
        for t in list(day["trades"]):
            if t["st"] == "miss" and not t.get("two") and not t.get("gone") and t["d"] == day["d"]:
                t["gone"] = 1
                if m <= FIVE_LAST_M:
                    self._add(day, m)
                self.save(now)

    def block(self):
        """Its part of the phone's page."""
        if not self.lock.acquire(timeout=1.0):
            return None
        try:
            day = self.s["day"] if self.s["day"].get("d") == day_of(self.clock()) else {}
            t = [x for x in day.get("trades") or [] if x["d"] == day.get("d") or x["st"] == "open"]
            real = [x for x in t if x.get("id")]
            return {"st": day.get("st") or "wait", "pick_at": day.get("at"), "of": FIVE, "all": 1, "lot_max": self.lot_max, "gaps": [SPREAD_MAX, self.gap_last], "picks": [self._show(x) for x in t if x["st"] != "miss"], "today": self.today(day),
                    "miss": [[x["n"], WHY.get(x.get("miss"), x.get("miss"))] for x in t if x["st"] == "miss" and not x.get("two")],
                    "left": [[n, x, WHY.get(w, w)] for n, x, w in day.get("left") or []], "split": [sum(1 for x in real if x["s"] == s) for s in ("CE", "PE")],
                    "sum": self.totals(), "check": self.check(), "since": self.s.get("since"), "err": self.err}
        finally:
            self.lock.release()


class StrictBot(FiveBot):
    """B723 (owner 30 Dec 16:51 "ज़रूरी नहीं कि हम लोग 5 ही शेयर रखें, 3 भी रख सकते हैं, 2 भी ... जैसा मार्केट हो"): the 09:31 shares, as many as the market gives - 0 to
    FIVE. PAPER ONLY. A share is taken only when its first 16 minutes' volume is above VOL_X times its own average AND its option costs STRICT_PREM or more; most
    volume first; a day without one is a day without a trade. Lot and gap limits, the 25% stop and the 15:14 close are FiveBot's.
    FiveBot itself goes on untouched beside it, as the record of the old way (always five), in its own book and count. This class has its own book, state and day
    file. The hedge pair and "the same money in every trade" are written down with every trade, record only. Nothing here reaches the main bot: that one trades the
    evening's five names (night_five) from the first paper book and never reads this module's picks."""
    state_file, days_file, day_keys = "strict-state.json", "strict-days.jsonl", ("d", "at", "st", "rank", "left", "top", "trades")
    slot, prem_min = "strict", STRICT_PREM

    def _rank(self, rows, r, day):
        ok, left = FiveBot._rank(self, rows, r, day)
        return [x for x in ok if x[1] > VOL_X], [x for x in left if x[1] > VOL_X]

    def _before(self, now, m, day, r):
        FiveBot._before(self, now, m, day, r)
        if day["st"] in ("picked", "none") and "top" not in day:       # the busiest share of the morning, so that a day without a trade says how near it was
            ok = FiveBot._rank(self, self.main.s["day"].get("rows") or {}, r, day["d"])[0]
            day["top"] = ok[0][:2] if ok else None
            self.save(now)

    def _run(self, t, now, m, old):
        MorningBot._run(self, t, now, m, old)
        if t["st"] == "out" and t.get("id") and "eq" not in t:
            t["eq"] = self.s["closed"][-1]["eq"] = equal_money(t)
            self.save(now)

    def _show(self, t):
        return dict(MorningBot._show(self, t), eq=equal_money(t))

    def totals(self):
        return dict(MorningBot.totals(self), eq=self._stat([(x["d"], equal_money(x)) for x in self.s["closed"] if x.get("real")]))

    def over(self, day):
        """[[name, volume times, None when bought or why not, price of its option]] - every share of today above VOL_X times, most volume first."""
        t = {x["n"]: x for x in day.get("trades") or [] if not x.get("two") and x.get("d") == day.get("d")}
        out = [[n, x, WHY.get(w, w), None] for n, x, w in day.get("left") or []]
        for n, x, _mv, _px in day.get("rank") or []:
            v = t.get(n)
            out.append([n, x, None if v and v.get("id") else "ऑप्शन के भाव का इंतज़ार" if v and v["st"] == "try" else WHY.get((v or {}).get("miss") or "max", "?"), (v or {}).get("in")])
        return sorted(out, key=lambda x: (-x[1], x[0]))

    def block(self):
        out = FiveBot.block(self)
        if out is None or not self.lock.acquire(timeout=1.0):
            return None
        try:
            day = self.s["day"] if self.s["day"].get("d") == day_of(self.clock()) else {}
            out.update(vol_x=VOL_X, prem=self.prem_min, eq_rs=EQUAL_RS, over=self.over(day), top=day.get("top"))
            old, since = self.main.five, self.s.get("since")
            if old is not None and since:                              # the old way over the same days, for a fair comparison
                out["old"] = self._stat([(x["d"], x["net"]) for x in list(old.s["closed"]) if x.get("real") and x["d"] >= since])
            return out
        finally:
            self.lock.release()


# ---------------- coded report lines (server_report) ----------------
def report_lines(base, now):
    """M9 = the 09:31 version: mode and list, M9T = one line per trade or record of the last day, M9S = totals since the start."""
    s, r = read_json(os.path.join(base, STATE_FILE)), read_json(os.path.join(base, READY_FILE))
    if not s and not r:
        return ["M9|09:31 वाला रूप: अभी सूची नहीं बनी"]
    day = s.get("day") or {}
    hm = lambda x: ist(x).strftime("%H:%M") if x else "-"
    out = ["M9|%s|सूची %s के लिए, डेटा %s, बनी %s, तैयार %s|आज %s %s @%s%s" % (
        "09:31 और पुराना बोट, दोनों पेपर में", str(r.get("for") or "-")[5:], str(r.get("data") or "-")[5:],
        hm(r.get("made")), "/".join(str(x) for x in reversed(r.get("n") or [])) or "-", str(day.get("d") or "-")[5:],
        {"wait": "इंतज़ार", "picked": "चुने", "none": "कोई नहीं", "nodata": "डेटा नहीं मिला", "noready": "सूची नहीं थी", "done": "पूरा"}.get(day.get("st"), "-"), hm(day.get("at")), "")]
    for t in (day.get("trades") or [])[:12]:
        h = t.get("h") or {}
        out.append("M9T|%s %s %s|x%s चाल %s%%|%s|%s -> %s %s|फ़र्क़ %s%%|नेट %s निचला %s|हेज %s|15:14 तक %s" % (
            t.get("n"), t.get("s"), "%g" % t["k"] if num(t.get("k")) else "-", t.get("x"), t.get("mv"), "सौदा" if t.get("id") else "रिकॉर्ड: %s" % (t.get("miss") or "-"), t.get("in", "-"),
            t.get("out", t.get("px", "-")), t.get("why") or t.get("st"), t.get("gap0", "-"), t.get("net", "-"), t.get("low", "-"), h.get("net", h.get("no") or "-"),
            "/".join(str(x) for x in t.get("hold") or []) or "-"))
    c = s.get("closed") or []
    real, rec = [x for x in c if x.get("real")], [x for x in c if not x.get("real") and not x.get("two")]
    one = lambda v: "n%d w%d औसत %+d" % (len(v), sum(1 for x in v if x > 0), round(sum(v) / float(len(v)))) if v else "n0"
    out.append("M9S|%s से|सौदे %s|रिकॉर्ड %s|स्टॉप के बाद दूसरा %s|खर्च औसत %s|हेज जोड़ी: ख़रीद %s, हेज %s" % (
        str(s.get("since") or "-")[5:], one([x["net"] for x in real]), one([x["net"] for x in rec]), one([x["net"] for x in c if x.get("two")]), round(sum(x["cost"] for x in real) / float(len(real))) if real else "-",
        one([x["net"] for x in real if num(x.get("h"))]), one([x["h"] for x in real if num(x.get("h"))])))
    return out


def five_lines(base):
    """B675: M5 = the five of every day: today, M5T = one line per trade, M5S = totals, split by volume and by side."""
    s = read_json(os.path.join(base, FiveBot.state_file))
    if not s:
        return ["M5|रोज़ के 5: अभी शुरू नहीं"]
    day, c = s.get("day") or {}, [x for x in s.get("closed") or [] if x.get("real")]
    t = day.get("trades") or []
    real = [x for x in t if x.get("id")]
    one = lambda v: "n%d w%d %+d" % (len(v), sum(1 for x in v if x > 0), round(sum(v))) if v else "n0"
    out = ["M5|रोज़ के 5|आज %s %s @%s|सौदे %d (CALL %d PUT %d)|जगह बदली %s|ऊपर थे पर ऑप्शन ठीक नहीं %s" % (
        str(day.get("d") or "-")[5:], day.get("st") or "-", ist(day["at"]).strftime("%H:%M") if day.get("at") else "-", len(real), sum(1 for x in real if x["s"] == "CE"), sum(1 for x in real if x["s"] == "PE"),
        ",".join("%s:%s" % (x["n"], x.get("miss")) for x in t if x["st"] == "miss" and not x.get("two")) or "-", ",".join("%s x%s:%s" % tuple(x) for x in (day.get("left") or [])[:5]) or "-")]
    for x in real:
        h = x.get("h") or {}
        out.append("M5T|%s %s %s|x%s चाल %s%%|%s -> %s %s|फ़र्क़ %s%%|नेट %s निचला %s|हेज %s" % (
            x["n"], x["s"], "%g" % x["k"], x.get("x"), x.get("mv"), x.get("in"), x.get("out", x.get("px", "-")), x.get("why") or x["st"], x.get("gap0", "-"), x.get("net", "-"), x.get("low", "-"), h.get("net", h.get("no") or "-")))
    out.append("M5S|%s से|कुल %s|3 गुना से ऊपर %s|नीचे %s|CALL %s|PUT %s|हेज जोड़ी %s बनाम %s" % (
        str(s.get("since") or "-")[5:], one([x["net"] for x in c]), one([x["net"] for x in c if (x.get("x") or 0) > VOL_X]), one([x["net"] for x in c if (x.get("x") or 0) <= VOL_X]),
        one([x["net"] for x in c if x["s"] == "CE"]), one([x["net"] for x in c if x["s"] == "PE"]), one([x["net"] for x in c if num(x.get("h"))]), one([x["h"] for x in c if num(x.get("h"))])))
    return out


def strict_lines(base):
    """B723: K5 = the 09:31 shares that pass both conditions: today, K5T = one line per trade, K5S = totals beside the hedge pair, equal money and the old way (M5) over the same days."""
    s = read_json(os.path.join(base, StrictBot.state_file))
    if not s:
        return ["K5|09:31 दोनों शर्त वाले: अभी शुरू नहीं"]
    day, c = s.get("day") or {}, [x for x in s.get("closed") or [] if x.get("real")]
    t = day.get("trades") or []
    real, top = [x for x in t if x.get("id")], day.get("top")
    one = lambda v: "n%d w%d %+d" % (len(v), sum(1 for x in v if x > 0), round(sum(v))) if v else "n0"
    no = ["%s x%s:%s%s" % (x["n"], x.get("x"), x.get("miss"), " ₹%s" % x["in"] if num(x.get("in")) else "") for x in t if x["st"] == "miss" and not x.get("two")] + ["%s x%s:%s" % tuple(x) for x in day.get("left") or []]
    out = ["K5|09:31 दोनों शर्त (x>%g, ऑप्शन ₹%g+)|आज %s %s @%s|सौदे %d|%g गुना से ऊपर %d|नहीं लिए %s|सबसे ऊपर %s" % (
        VOL_X, STRICT_PREM, str(day.get("d") or "-")[5:], day.get("st") or "-", ist(day["at"]).strftime("%H:%M") if day.get("at") else "-", len(real), VOL_X, len(day.get("rank") or []) + len(day.get("left") or []),
        ",".join(no[:8]) or "-", "%s x%s" % tuple(top) if top else "-")]
    for x in real:
        h = x.get("h") or {}
        out.append("K5T|%s %s %s|x%s चाल %s%%|%s -> %s %s|फ़र्क़ %s%%|नेट %s निचला %s|हेज %s|बराबर पैसा %s" % (
            x["n"], x["s"], "%g" % x["k"], x.get("x"), x.get("mv"), x.get("in"), x.get("out", x.get("px", "-")), x.get("why") or x["st"], x.get("gap0", "-"), x.get("net", "-"), x.get("low", "-"), h.get("net", h.get("no") or "-"), equal_money(x)))
    old = [x["net"] for x in read_json(os.path.join(base, FiveBot.state_file)).get("closed") or [] if x.get("real") and s.get("since") and x["d"] >= s["since"]]
    out.append("K5S|%s से|कुल %s|हेज जोड़ी %s बनाम %s|बराबर ₹%d %s|उन्हीं दिनों पुराना तरीका %s" % (
        str(s.get("since") or "-")[5:], one([x["net"] for x in c]), one([x["net"] for x in c if num(x.get("h"))]), one([x["h"] for x in c if num(x.get("h"))]), EQUAL_RS, one([equal_money(x) for x in c]), one(old)))
    return out

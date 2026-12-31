"""B712 (owner 29 Dec 2026 12:15 "रोज़ का रोज़ 5 ये रात में छाँट ले, नेक्स्ट डे हम लोग को 5 में ही ट्रेड करना है", 12:28 "तीनों बनाओ"): every evening the five names the
main PAPER bot trades the next day, out of ALL names - indices and shares on the same footing. CALL or PUT is decided during the day by the bot, as before.

Day (gateway): Legs measures, for the option each name would really be bought in TOMORROW, the gap between buyer and seller, the premium, the lot and the
day's turnover. Until now only the nearest month was measured, also on the last days when the bot already buys the next one.
Evening (signal runner, after the morning version's list): make() takes the names with clean data whose option the bot could buy at all (its own premium floor and
money limit) and is cheap to get in and out of (gap), the busiest first, and writes night5.json for the next trading day (holidays respected).
Next day (gateway): the bot reads the list once before the open and keeps it for the day. No list, an old one or an empty one = the old four names.

Nothing here talks to Dhan or places an order. Pure Python 3.9."""
import json
import os
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
OLD4 = ("NIFTY", "BANKNIFTY", "SENSEX", "BSE")          # what the bot traded until now: the fallback, and a record line of its own
INDEXES = ("NIFTY", "BANKNIFTY", "SENSEX")
N = 5
PREM_MIN = float(os.environ.get("BOTKING_PREM_MIN_AM", "80"))          # the bot's own floor before 14:00 (auto_bot.PREM_MIN_AM)
LOT_MAX = float(os.environ.get("BOTKING_CAP_PER_TRADE", "40000"))      # the bot's own money limit for 1 lot (auto_bot.CAP_PER_TRADE)
GAPS = (1.0, 2.0)                                       # % between buyer and seller: first choice, and what is still taken when fewer than five pass
MIN_SAMPLES = 12                                        # an hour of looks (one every five minutes); fewer = not measured
EVERY_S, FROM_M, TO_M = 300, 9 * 60 + 25, 15 * 60 + 30
MADE_FROM_M, MADE_LAST_M = 19 * 60 + 10, 8 * 60 + 58
LIST_FILE, LEGS_FILE, ACTIVE_FILE, KEEP_FILE = "night5.json", "buy-legs.json", "active-names.json", "night5.jsonl"
WHY = {"data": "आज का डेटा अधूरा", "measure": "ऑप्शन का भाव नहीं नापा", "cheap": "प्रीमियम ₹%g से कम" % PREM_MIN, "costly": "1 लॉट ₹%d से ऊपर" % LOT_MAX,
       "gap": "ख़रीद-बिक्री का फ़र्क़ बड़ा", "turn": "कम कारोबार"}


def ist(now):
    return datetime.fromtimestamp(now, IST)


def day_of(now):
    return ist(now).date().isoformat()


def minute_of(now):
    d = ist(now)
    return d.hour * 60 + d.minute


def num(v):
    return type(v) in (int, float) and v == v and abs(v) != float("inf")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write_json(path, doc):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, path)


def days_left(expiry, day):
    return (datetime.strptime(expiry, "%Y-%m-%d") - datetime.strptime(day, "%Y-%m-%d")).days


def expiry_on(expiries, day, last=1):
    """The expiry bought on `day`: the nearest one, or the next when it has `last` calendar days or fewer left (the bot: 1, B568; the 09:31 version: 3)."""
    good = sorted(e for e in expiries or () if e >= day)
    return next((e for e in good if days_left(e, day) > last), good[-1] if good else None)


# ---------------- day side (gateway) ----------------
def plan(contracts, names, day, next_day, morning_last=3):
    """One pass over the contract file -> {name: {"near": nearest expiry today, "buy": the bot's expiry on `next_day`, "morn": the 09:31 version's, "ks": {expiry: strikes}}}."""
    want, by = set(names), {}
    for key in list(contracts or {}):
        a = key.split("|")
        if len(a) == 4 and a[3] == "CE" and a[0] in want and a[1] >= day:
            try:
                by.setdefault(a[0], {}).setdefault(a[1], []).append(float(a[2]))
            except ValueError:
                continue
    out = {}
    for n, v in by.items():
        near, buy, morn = min(v), expiry_on(v, next_day), expiry_on(v, next_day, morning_last)
        out[n] = {"near": near, "buy": buy, "morn": morn, "ks": {e: sorted(v[e]) for e in {near, buy, morn} if e}}
    return out


class Legs:
    """The day's measurements of every name's option: {name: {expiry: {"g": gaps %, "p": premium, "lot", "turn": rupees traded, "k", "t"}}}. Kept in buy-legs.json, so a
    restart in the middle of the day carries on."""

    def __init__(self, base):
        self.path = os.path.join(base, LEGS_FILE)
        d = read_json(self.path)
        self.day, self.rows, self.last, self.saved = d.get("day"), d.get("n") if isinstance(d.get("n"), dict) else {}, {}, 0.0
        self.why = d.get("why") if isinstance(d.get("why"), dict) else {}

    def missed(self, name, code, now):
        """B729: why this minute could not measure the name ("price", "hole", "quote"); each cause is counted for the day, the evening list names the commonest one."""
        d = day_of(now)
        if self.day != d:
            self.day, self.rows, self.last, self.why = d, {}, {}, {}
        if FROM_M <= minute_of(now) < TO_M:
            w = self.why.setdefault(name, {})
            w[code] = w.get(code, 0) + 1

    def note(self, name, exp, atm, legs, lot, now):
        """legs = [(strike, CE row, PE row)] of the strikes around the price (feed rows: ltp, bid, ask, vol, t). One look every five minutes counts."""
        d = day_of(now)
        if self.day != d:
            self.day, self.rows, self.last, self.why = d, {}, {}, {}
        if not (FROM_M <= minute_of(now) < TO_M) or now - self.last.get((name, exp), 0) < EVERY_S - 5:
            return False
        gaps, prem, turn, vols = [], [], 0.0, []
        for k, ce, pe in legs:
            for r in (ce, pe):
                r = r or {}
                if not num(r.get("ltp")) or r["ltp"] <= 0 or now - float(r.get("t") or 0) > 900:
                    continue
                v = r.get("vol")
                if num(v) and v > 0:
                    vols.append(int(v))
                    turn += int(v) * r["ltp"]
                if k == atm:
                    prem.append(float(r["ltp"]))
                    b, a = r.get("bid"), r.get("ask")
                    if num(b) and num(a) and 0 < b <= a:
                        gaps.append(200.0 * (a - b) / (a + b))
        if not prem or not gaps:
            return False
        if lot and any(v % int(lot) for v in vols):   # counted in lots, not in shares
            turn *= int(lot)
        self.last[(name, exp)] = now
        r = self.rows.setdefault(name, {}).setdefault(exp, {"g": []})
        r["g"] = (r["g"] + [round(sum(gaps) / len(gaps), 3)])[-90:]
        r.update(p=round(sum(prem) / len(prem), 2), lot=int(lot or 0), turn=int(turn), k=atm, t=int(now))
        return True

    def save(self, now, plans=None):
        if self.day != day_of(now) or not self.rows:
            return False
        for n, p in (plans or {}).items():
            if n in self.rows:
                self.rows[n]["buy"] = p.get("buy")
        write_json(self.path, {"v": 1, "day": self.day, "at": int(now), "n": self.rows, "why": self.why})
        self.saved = now
        return True


# ---------------- evening side (signal runner) ----------------
def median(v):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def make(now, for_day, data_day, names, legs, bad=(), traded=True):
    """The list for `for_day`. legs = buy-legs.json of `data_day`; bad = names whose own candles or prices are not whole that day."""
    whole = (legs or {}).get("day") == data_day
    rows, ok = {}, []
    for n in names:
        q = ((legs or {}).get("n") or {}).get(n) if whole else None
        exp = (q or {}).get("buy")
        r = (q or {}).get(exp) if exp else None
        out = {"exp": exp}
        if n in bad:
            out["why"] = "data"
        elif not isinstance(r, dict) or len(r.get("g") or []) < MIN_SAMPLES or not r.get("lot"):
            out["why"] = "measure"
            mw = ((legs or {}).get("why") or {}).get(n) if whole else None
            if mw:   # B729
                out["mw"] = max(sorted(mw), key=lambda k: mw[k])
        else:
            gap, cost = median(r["g"]), r["p"] * r["lot"]
            out.update(gap=round(gap, 2), prem=r["p"], lot=r["lot"], cost=int(cost), turn=r["turn"])
            if r["p"] < PREM_MIN:
                out["why"] = "cheap"
            elif LOT_MAX > 0 and cost > LOT_MAX:
                out["why"] = "costly"
            elif gap > GAPS[-1]:
                out["why"] = "gap"
            else:
                ok.append(n)
        rows[n] = out
    ok.sort(key=lambda n: (0 if rows[n]["gap"] <= GAPS[0] else 1, -rows[n]["turn"], n))   # the narrow ones first, the busiest first among them
    pick = ok[:N]
    for n in ok[N:]:
        rows[n]["why"] = "turn" if rows[n]["gap"] <= GAPS[0] else "gap"
    return {"v": 1, "for": for_day, "data": data_day, "made": int(now), "names": pick, "rows": rows, "n": [len(names), sum(1 for r in rows.values() if "gap" in r), len(ok)],
            "why": None if pick else "measure" if not any("gap" in r for r in rows.values()) else "none"}


def evening(base, now, due, names, ready):
    """Writes the next day's list once; a list without names may be made again until 08:58. due = (data day, day of the list) from the morning version's own evening job, so
    both follow the same calendar. ready = its list for the same day (which shares have whole data). Returns the new document or None."""
    if not due or not due[1]:
        return None
    data_day, for_day = due
    p = os.path.join(base, LIST_FILE)
    old = read_json(p)
    if old.get("for") == for_day and (old.get("names") or now - float(old.get("made") or 0) < 1800):
        return None
    if ready.get("for") != for_day and (minute_of(now) < MADE_FROM_M + 30 and day_of(now) == data_day):
        return None   # the morning version's list comes first: it knows whose candles are whole
    if now >= datetime.strptime(for_day, "%Y-%m-%d").replace(tzinfo=IST).timestamp() + MADE_LAST_M * 60:
        return None
    rr = ready.get("rows") or {} if ready.get("for") == for_day else {}
    bad = {n for n in names if n not in INDEXES and (n not in rr or set(rr[n].get("why") or ()) & {"day", "bars"})}
    doc = make(now, for_day, data_day, names, read_json(os.path.join(base, LEGS_FILE)), bad)
    write_json(p, doc)
    try:   # every list ever made stays, one line each (keep/ goes with the nightly backup)
        os.makedirs(os.path.join(base, "keep"), exist_ok=True)
        with open(os.path.join(base, "keep", KEEP_FILE), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n")
    except OSError:
        pass
    return doc


MISSED = {"price": "नाम का लाइव भाव नहीं आया", "hole": "पास की किसी स्ट्राइक का CALL या PUT सूची में नहीं", "quote": "ऑप्शन का ख़रीद-बिक्री भाव नहीं आया", "data": "दिन की कैंडल अधूरी"}


def unmeasured(doc, day):
    """B729 (owner 31 Dec 09:19), for Home: the names of the newest list whose evening measurement did not finish, with the cause where it is known; None when there are none or the
    list is an old one. The list itself is not touched."""
    if not isinstance(doc, dict) or str(doc.get("for") or "") < day:
        return None
    rows = doc.get("rows") or {}
    bad = [[n, MISSED.get("data" if r.get("why") == "data" else r.get("mw"))] for n, r in rows.items() if isinstance(r, dict) and r.get("why") in ("data", "measure")]
    return {"for": doc["for"], "n": bad[:6], "all": len(bad), "of": len(rows)} if bad else None


# ---------------- next day (gateway: the bot; runner: whose chains are read) ----------------
def names_for(doc, day):
    """(names of the list for `day`, why there are none)."""
    if not isinstance(doc, dict) or not doc.get("for"):
        return [], "none"
    if doc["for"] != day:
        return [], "old"
    got = [n for n in doc.get("names") or [] if isinstance(n, str)][:N]
    return got, None if got else "empty"


def write_active(base, day, names, now):
    """The gateway's word to the runner: whose live data is needed today (the five and the old four)."""
    p = os.path.join(base, ACTIVE_FILE)
    old = read_json(p)
    if old.get("day") == day and old.get("names") == list(names):
        return False
    write_json(p, {"day": day, "names": list(names), "at": int(now)})
    return True


def active_shares(base, day, default, roster):
    """The shares with live chains today: the active file's when it is of `day`, else `default`."""
    d = read_json(os.path.join(base, ACTIVE_FILE))
    if d.get("day") != day:
        return tuple(default)
    got = [n for n in d.get("names") or [] if n in roster]
    return tuple(dict.fromkeys(list(default) + got))


FALL_WHY = {"off": "5 नाम वाला नियम बंद है", "none": "5 नाम की सूची अभी नहीं बनी", "old": "आज की सूची नहीं बनी", "empty": "किसी नाम की नाप पूरी नहीं हुई"}

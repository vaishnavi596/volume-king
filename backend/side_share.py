"""B729 (owner 30 Dec 18:22, 31 Dec 09:19 "हाँ, तीनों बनाओ"): rule 18, the separate PAPER line "60-70% जिस तरफ़". CALL when 70% or more of the votes point up, PUT when 70% or more
point down, held until that side falls under 50%. NIFTY, BANKNIFTY, SENSEX and BSE, 1 lot, one trade at a time in a name.

The rule was written down before any result of this line was seen (bot-king/side-share-rule-18-exact-2026-12-31.md = form "ख" of the study of 30 Dec) and is not tuned here:
  the share is read once a minute from the bot's own nine votes, each with weight 1 (3 or more of them must have a side); a minute without a reading keeps the last one for 5 minutes;
  in from the 09:30 minute to the 14:45 minute, ATM, nearest expiry 2 or more calendar days away; the same side again only after its share was under 70% in between;
  out when the own side is under 50%, when a finished minute's price is 25% or more under the purchase, or at 15:14. No target, no trail, none of the main bot's blocks.
Bought at the ask and sold at the bid (the study took 0.62% instead).

Its own state, records, switch and total. It only READS the votes: the main bot's trades, weights, lots, 3-loss stop and settings are not touched, and its trades enter no other total.
Not proven: 13 days gave +16,424, without 30 Dec -17,685; up to 13 losses in a row. No order is ever placed; this module talks to nobody. Pure Python 3.9."""
import json
import os
import threading
import time
from datetime import datetime

try:
    from .morning_pick import at_minute, day_of, minute_of, num, quote_ok, read_json, sell_px, write_json
    from .one_way_day import expiry_for, hhmm
except ImportError:
    from morning_pick import at_minute, day_of, minute_of, num, quote_ok, read_json, sell_px, write_json
    from one_way_day import expiry_for, hhmm

PAPER_ONLY = True
NAMES = ("NIFTY", "BANKNIFTY", "SENSEX", "BSE")
VOTES = ("T", "C", "M", "F", "O", "D", "FL", "SO", "DT")      # wv_engine.INPUTS, in the order they are written to the record
OPEN_M = 9 * 60 + 15
FIRST_I, LAST_I, END_I = 15, 330, 359       # bars counted from 09:15: 09:30, 14:45, 15:14
IN, OUT, LOSS, MIN_VOTES, KEEP_MIN = 70.0, 50.0, 0.75, 3, 5
ENTRY_WAIT_S = 120                          # no believable price for so long = the chance is written down as missed
FEE = 25.0                                  # rupees per order, as everywhere in the app
STATE_FILE, TRADES_FILE, DAYS_FILE, MIN_FILE = "side-share-state.json", "side-share-trades.jsonl", "side-share-days.jsonl", "side-share-min-%s.jsonl"
MISS = {"off": "बटन बंद था", "held": "आपने सब नए सौदे रोके थे", "contract": "ऑप्शन नहीं मिला", "noquote": "ऑप्शन का भाव नहीं आया"}


def share(votes):
    """(% of the votes with a side that point up, how many have a side); None as the share with fewer than 3."""
    v = votes or {}
    up, dn = sum(1 for k in VOTES if v.get(k) == 1), sum(1 for k in VOTES if v.get(k) == -1)
    return (100.0 * up / (up + dn) if up + dn >= MIN_VOTES else None), up + dn


def word(votes):
    """The nine votes as nine characters: + up, - down, 0 equal, . no data."""
    v = votes or {}
    return "".join({1: "+", -1: "-", 0: "0"}.get(v.get(k), ".") for k in VOTES)


class SideShareBot:
    """deps: votes(name, now) -> {input: +1/-1/0} or None when the data is old | spot(name) -> price | chain(name) -> {expiry: [strikes]} | contract(name, exp, strike, side) ->
    {"seg","sid","lot"} | quote(seg, sid) -> {"bid","ask","ltp","t"} | want(seg, sid) | trading_day(now) -> bool | held() -> the owner's stop button."""

    def __init__(self, base, deps, clock=time.time):
        self.base, self.deps, self.clock = base, deps, clock
        self.lock = threading.RLock()
        self.err = None
        self.last, self.fin = {}, {}                # name -> (minute, price its open option could be sold at): newest, and of the newest finished minute
        self.want_at = 0.0
        self.s = {"v": 1, "on": True, "since": None, "day": {}, "open": {}, "closed": [], "days": [], "by": {}, "tot": {"n": 0, "w": 0, "sum": 0, "top": 0, "dd": 0, "run": 0, "worst": 0}}
        d = read_json(self.path(STATE_FILE)) if base else {}
        if d.get("v") == 1:
            self.s.update(d)

    def path(self, name):
        return os.path.join(self.base, name)

    def save(self):
        if self.base:
            write_json(self.path(STATE_FILE), self.s)

    def _keep(self, name, row):
        """Append-only: a line written here is never cut or changed."""
        if self.base:
            with open(self.path(name), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")

    def set_on(self, on):
        """The owner's switch. Off = no new trade; running ones go on to their own exit, the shares are still recorded."""
        if not isinstance(on, bool):
            raise ValueError("चालू/बंद सही नहीं")
        with self.lock:
            if on != self.s["on"]:
                self.s["on"] = on
                self.s["sw"] = (self.s.get("sw") or [])[-19:] + [[int(self.clock()), int(on)]]
                self.save()
            return on

    # ---- one look (every second) ----
    def step(self):
        now = self.clock()
        with self.lock:
            m = minute_of(now)
            if not (OPEN_M - 5 <= m < 15 * 60 + 40) or not self.deps["trading_day"](now):
                return
            today, day = day_of(now), self.s["day"]
            if day.get("d") != today:
                if day.get("d") and not day.get("kept"):
                    self._day_end(day)
                day = self.s["day"] = {"d": today, "n": {n: {"arm": [1, 1], "free": 0} for n in NAMES}, "done": [], "miss": {}}
                self.last, self.fin = {}, {}
                self.s["open"] = {n: t for n, t in self.s["open"].items() if t["st"] == "open"}      # a purchase that never came about yesterday
                self.save()
            i = m - OPEN_M                          # the minute that is running
            for n, t in list(self.s["open"].items()):
                if t["st"] == "open":
                    self._price(n, t, now, i, today)
            if i >= 1 and now - at_minute(now, m) >= 1.0 and day.get("seen") != i - 1:
                self._minute(now, today, day, i - 1)
            for n, t in list(self.s["open"].items()):
                if t["st"] == "try":
                    self._enter(n, t, now, i)
            if m >= 15 * 60 + 16 and not day.get("kept") and not self.s["open"]:
                self._day_end(day)
                self.save()

    # ---- once a minute: the share, then exits, then entries ----
    def _minute(self, now, today, day, i):
        day["seen"] = i
        if i < FIRST_I - 1 or i > END_I:
            return
        rec = {}
        for n in NAMES:
            x, one = day["n"][n], None
            try:
                one = self.deps["votes"](n, now)
            except Exception:
                one = None
            sh, k = share(one)
            rec[n] = word(one) if one else None
            x["v"], x["k"] = word(one) if one else None, k
            if sh is not None:
                x["sh"], x["sm"] = round(sh, 1), i
            elif num(x.get("sm")) and i - x["sm"] > KEEP_MIN:
                x.pop("sh", None)
            sh, t = x.get("sh"), self.s["open"].get(n)
            if t and t["st"] == "open" and t["d"] == today and not t.get("bye"):
                own = None if sh is None else sh if t["s"] == "CE" else 100.0 - sh
                p = self.fin.get(n)
                if p and p[0] == i and p[1] <= t["in"] * LOSS:
                    t["bye"] = "STOP_25"
                elif i > t["m"] and own is not None and own < OUT:
                    t["bye"] = "SHARE_50"
                elif i >= END_I - 1:
                    t["bye"] = "TIME_1514"
                if own is not None:
                    t["own"] = round(own, 1)
                if t.get("bye"):
                    t["bm"] = i
                    self._price(n, t, now, i + 1, today)
            if sh is not None:
                self._cross(n, x, sh, now, today, i)
        self._keep(MIN_FILE % today[:7].replace("-", ""), {"t": "%s %s" % (today, hhmm(i)), "v": [rec[n] for n in NAMES]})
        if now - self.want_at >= 55 and FIRST_I - 3 <= i <= LAST_I:     # the options that could be bought next get on the live feed early: a subscription, no data call
            self.want_at = now
            for n in NAMES:
                if n not in self.s["open"]:
                    for s in ("CE", "PE"):
                        c = self._contract(n, s, today)
                        if c:
                            self.deps["want"](c["seg"], c["sid"])
        self.save()

    def _cross(self, n, x, sh, now, today, i):
        for j, s in enumerate(("CE", "PE")):
            own = sh if s == "CE" else 100.0 - sh
            if own < IN:
                x["arm"][j] = 1
            elif x["arm"][j] and n not in self.s["open"] and FIRST_I <= i <= LAST_I and i >= x["free"]:
                x["arm"][j] = 0
                t = {"n": n, "d": today, "st": "try", "s": s, "i": i, "own0": round(own, 1), "v0": x.get("v"), "dl": at_minute(now, OPEN_M + i + 1) + ENTRY_WAIT_S}
                c = self._contract(n, s, today)
                if c:
                    t.update(c)
                    self.deps["want"](c["seg"], c["sid"])
                if not self.s["on"] or self._held() or not c:
                    self._missed(n, t, "off" if not self.s["on"] else "held" if self._held() else "contract", i + 1)
                else:
                    self.s["open"][n] = t

    def _held(self):
        return bool(self.deps.get("held") and self.deps["held"]())

    def _contract(self, n, s, today):
        try:
            px, ch = self.deps["spot"](n), self.deps["chain"](n) or {}
        except Exception:
            return None
        exp = expiry_for(ch.keys(), today)
        if not exp or not (num(px) and px > 0) or not ch[exp]:
            return None
        k = min(ch[exp], key=lambda z: (abs(z - px), z))
        got = self.deps["contract"](n, exp, k, s)
        return dict(got, exp=exp, k=k, spot=px) if got else None

    def _missed(self, n, t, why, i):
        self.s["open"].pop(n, None)
        day = self.s["day"]
        day["miss"][why] = day["miss"].get(why, 0) + 1
        day["n"][n]["free"] = max(day["n"][n]["free"], i)
        self._keep(TRADES_FILE, dict(t, st="miss", miss=why))

    # ---- the trade ----
    def _enter(self, n, t, now, i):
        if self._held() or not self.s["on"]:
            self._missed(n, t, "held" if self.s["on"] else "off", i)
            self.save()
            return
        q = self.deps["quote"](t["seg"], t["sid"])
        if not quote_ok(q, now, 20) or 100.0 * (q["ask"] - q["bid"]) / q["ask"] > 5.0:
            if now > t["dl"]:
                self._missed(n, t, "noquote", i)
                self.save()
            return
        ask, bid = float(q["ask"]), float(q["bid"])
        self.s["since"] = self.s.get("since") or t["d"]
        t.pop("dl", None)
        t.update(st="open", ba0=[bid, ask], t0=int(now), stop=round(ask * LOSS, 2), m=i, px=bid, own=t["own0"], money=round(ask * t["lot"]))
        t["in"], t["hi"], t["lo"] = ask, bid, bid
        t["net"], t["pt"] = self._net(t, bid), int(now)
        self.last[n] = (i, bid)
        self.save()

    @staticmethod
    def _net(t, px):
        return round((px - t["in"]) * t["lot"] - 2 * FEE)

    def _price(self, n, t, now, i, today):
        """The newest price; a trade that has its word to go leaves at the first price it gets."""
        q = self.deps["quote"](t["seg"], t["sid"])
        px = sell_px(q) if q and num(q.get("t")) and now - q["t"] <= 60 else None
        if t["d"] != today:                         # the server was off at 15:14: the first price of the next session, or the last known one after 4 days
            self.deps["want"](t["seg"], t["sid"])
            if i >= 0 and (px is not None or now - t["t0"] > 4 * 86400):
                self._out(n, t, now, px if px is not None else t["px"], "NEXT_DAY", q, None)
            return
        if px is not None:
            t["px"], t["net"], t["pt"] = px, self._net(t, px), int(now)
            t["hi"], t["lo"] = max(t["hi"], px), min(t["lo"], px)
            if n in self.last and self.last[n][0] < i:
                self.fin[n] = self.last[n]
            self.last[n] = (i, px)
        if now - t.get("wa", 0) >= 55:
            t["wa"] = int(now)
            self.deps["want"](t["seg"], t["sid"])
        if t.get("bye") and (px is not None or i > t["bm"] + 5):
            self._out(n, t, now, t["px"], t["bye"], q, t["bm"])
        elif i >= END_I and not t.get("bye"):       # the 15:14 minute itself, also right after a restart
            t["bye"], t["bm"] = "TIME_1514", i - 1

    def _out(self, n, t, now, px, why, q, i):
        t.update(st="out", out=round(px, 2), why=why, t1=int(now), net=self._net(t, px), ba1=[q.get("bid"), q.get("ask")] if q else None)
        for k in ("bye", "bm", "wa"):
            t.pop(k, None)
        self.s["open"].pop(n, None)
        self.last.pop(n, None)
        self.fin.pop(n, None)
        day = self.s["day"]
        if i is not None:
            day["n"][n]["free"] = i + 2             # one whole minute between a way out and the next way in, as in the study
        tot, by = self.s["tot"], self.s["by"].setdefault(n, [0, 0, 0])
        tot["n"] += 1
        tot["w"] += t["net"] > 0
        tot["sum"] += t["net"]
        tot["top"] = max(tot["top"], tot["sum"])
        tot["dd"] = max(tot["dd"], tot["top"] - tot["sum"])
        tot["run"] = 0 if t["net"] > 0 else tot["run"] + 1
        tot["worst"] = max(tot["worst"], tot["run"])
        self.s["by"][n] = [by[0] + 1, by[1] + (t["net"] > 0), by[2] + t["net"]]
        self._keep(TRADES_FILE, t)
        short = {k: t.get(k) for k in ("n", "s", "k", "exp", "t0", "t1", "in", "out", "net", "why", "own0", "money")}
        day["done"].append(short)
        self.s["closed"] = (self.s["closed"] + [dict(short, d=t["d"])])[-20:]      # every trade whole is in the record file
        self.save()

    def _day_end(self, day):
        day["kept"] = 1
        d = day.get("done") or []
        row = [day["d"], len(d), sum(1 for t in d if t["net"] > 0), sum(t["net"] for t in d)]
        self.s["days"] = (self.s["days"] + [row])[-90:]
        self._keep(DAYS_FILE, {"d": day["d"], "on": int(self.s["on"]), "n": row[1], "w": row[2], "net": row[3], "miss": day.get("miss"),
                               "by": {n: [len(z), sum(t["net"] for t in z)] for n in NAMES for z in [[t for t in d if t["n"] == n]] if z}})

    # ---- for the phone, the one list of rules and the report ----
    def view(self):
        if not self.lock.acquire(timeout=1.0):
            return None
        try:
            now, day = self.clock(), self.s["day"]
            here = day.get("d") == day_of(now)
            rows = []
            for n in NAMES:
                x, t = (day.get("n") or {}).get(n) or {} if here else {}, self.s["open"].get(n)
                d = [z for z in day.get("done") or [] if z["n"] == n] if here else []
                rows.append({"n": n, "sh": x.get("sh"), "k": x.get("k"), "d": [len(d), sum(1 for z in d if z["net"] > 0), sum(z["net"] for z in d)], "tot": self.s["by"].get(n),
                             "t": {k: t.get(k) for k in ("st", "s", "k", "exp", "in", "px", "stop", "net", "t0", "money", "own")} if t else None})
            return json.loads(json.dumps({"v": 1, "on": self.s["on"], "day": day_of(now), "m": minute_of(now), "live": bool(self.deps["trading_day"](now)), "since": self.s.get("since"), "rows": rows,
                                          "tot": self.s["tot"], "miss": {MISS.get(k, k): v for k, v in (day.get("miss") or {}).items()} if here else {}, "closed": self.s["closed"][-8:],
                                          "days": self.s["days"][-5:], "err": self.err}))
        finally:
            self.lock.release()


def report_lines(base):
    """SS = switch, the last reading of each name (share up, the nine votes); SST = the total since the start, by name, and the chances missed today."""
    s = read_json(os.path.join(base, STATE_FILE))
    if not s:
        return ["SS|60-70% वाला: अभी शुरू नहीं"]
    day, tot = s.get("day") or {}, s.get("tot") or {}
    x = day.get("n") or {}
    i = day.get("seen")
    return ["SS|%s|%s %s|%s" % ("ON" if s.get("on") else "OFF", str(day.get("d") or "-")[5:], hhmm(i) if num(i) else "-", "|".join(
                "%s %s %s" % (n[:4], ("C%g" % z["sh"] if z["sh"] >= 50 else "P%g" % (100 - z["sh"])) if num(z.get("sh")) else "-", z.get("v") or "-") for n in NAMES for z in [x.get(n) or {}])),
            "SST|from %s|n%s w%s %+d|dd %d|run%s worst%s|%s|miss %s" % (str(s.get("since") or "-")[5:], tot.get("n", 0), tot.get("w", 0), tot.get("sum") or 0, -(tot.get("dd") or 0), tot.get("run", 0), tot.get("worst", 0),
                                                                     " ".join("%s:%d/%d%+d" % (n[:4], v[0], v[1], v[2]) for n, v in (s.get("by") or {}).items()) or "-",
                                                                     " ".join("%s%d" % kv for kv in (day.get("miss") or {}).items()) or "-")]

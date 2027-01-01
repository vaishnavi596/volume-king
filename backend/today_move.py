"""B739 (owner 1 Jan 2027 12:29, 14:13 "हाँ, नियम 19 बनाओ"): rule 19, the separate PAPER line "आज की चाल". Its side comes from today's own move and from nothing older: no vote, no weight of
the last 5 days. The day's 5 names (the same the main bot has), CALL or PUT, 1 lot, one trade at a time in a name, no limit on the number of trades.

The rule is form "A + W + P" of the study of 1 Jan (bot-king/today-market-rule-check-2027-01-01.md) and is not tuned here. R = the name's usual day: mean of (high - low) / open of the last
10 sessions, times today's open. Read once a minute, at the close of a finished 1-minute bar:
  side: up when the close is 0.35 R or more above today's open, down when 0.35 R or more below; it ends when the move is back inside 0.15 R;
  in: a side, and today's range is 0.7 R or more, and the last 60 minutes were clean (12 steps of 5 minutes: way made / way walked 0.35 or more); bars 10:15 to 14:44. The same side again only
  after it had ended in between. ATM, nearest expiry 2 or more calendar days away;
  out: the side ends (the other side can open in the same minute), or a finished minute's price is 25% or more under the highest one since the purchase, or 15:15. No target at 5%.
Bought at the ask and sold at the bid (the study took 0.62% instead).

Its own state, records, switch and total; nothing of the main bot or of rule 18 is read or touched. Not proven: 11-31 Dec +24,738 in 53 trades, without 30 Dec +1,691; quiet days lose.
No order is ever placed; this module talks to nobody. Pure Python 3.9."""
import json
import os
import threading
import time

try:
    from .morning_pick import at_minute, day_of, minute_of, num, quote_ok, read_json, sell_px, write_json
    from .one_way_day import fill, hhmm
    from .side_share import SideShareBot
except ImportError:
    from morning_pick import at_minute, day_of, minute_of, num, quote_ok, read_json, sell_px, write_json
    from one_way_day import fill, hhmm
    from side_share import SideShareBot

PAPER_ONLY = True
OPEN_M = 9 * 60 + 15
FIRST_I, LAST_I, END_I = 60, 329, 359       # bars counted from 09:15: 10:15, 14:44, 15:14
ON, OFF, RANGE, CLEAN, TRAIL = 0.35, 0.15, 0.7, 0.35, 0.75
DAYS, MIN_DAYS = 10, 5
ENTRY_WAIT_S = 120                          # no believable price for so long = the chance is written down as missed
STATE_FILE, TRADES_FILE, DAYS_FILE, MIN_FILE = "today-move-state.json", "today-move-trades.jsonl", "today-move-days.jsonl", "today-move-min-%s.jsonl"
MISS = {"off": "बटन बंद था", "held": "आपने सब नए सौदे रोके थे", "contract": "ऑप्शन नहीं मिला", "noquote": "ऑप्शन का भाव नहीं आया"}
WAIT = {"early": "10:16 से पहले नहीं", "late": "14:45 के बाद नया नहीं", "data": "ताज़ा भाव का इंतज़ार", "small": "आज का दायरा अभी छोटा है", "move": "चाल अभी कम है", "messy": "चाल साफ़ नहीं, उलझी है",
        "same": "इस चाल का सौदा हो चुका"}


# ---------------- the rule (pure) ----------------
def usual(daily, today):
    """The name's usual day as a part of its open, from the last 10 sessions before today; None with fewer than 5."""
    b = [x for x in daily or [] if x and len(x) >= 5 and all(num(v) and v > 0 for v in x[1:5]) and day_of(x[0]) < today][-DAYS:]
    return sum((x[2] - x[3]) / x[1] for x in b) / len(b) if len(b) >= MIN_DAYS else None


def sides(rows, r):
    """The side after each bar, +1 / -1 / 0. rows = [[o,h,l,c], ..] without a hole, r = the usual day in points."""
    o0, s, out = rows[0][0], 0, []
    for b in rows:
        mv = b[3] - o0
        if s and mv * s < OFF * r:
            s = 0
        if s <= 0 and mv >= ON * r:
            s = 1
        elif s >= 0 and mv <= -ON * r:
            s = -1
        out.append(s)
    return out


def look(rows, r):
    """What the newest bar says: {"s": side, "mv": move, "rg": range (both in usual days), "ef": how clean the last hour was or None}."""
    o0, c = rows[0][0], rows[-1][3]
    q = [b[3] for b in rows[-61::5]] if len(rows) >= 61 else []
    walked = sum(abs(a - b) for a, b in zip(q, q[1:]))
    return {"s": sides(rows, r)[-1], "mv": (c - o0) / r, "rg": (max(b[1] for b in rows) - min(b[2] for b in rows)) / r, "ef": abs(q[-1] - q[0]) / walked if walked > 0 else None}


def waits(i, x, arm):
    """Why no purchase at bar i, or None when all is there. arm = {side: may it be bought}."""
    if i < FIRST_I:
        return "early"
    if i > LAST_I:
        return "late"
    return "small" if x["rg"] < RANGE else "move" if not x["s"] else "messy" if x["ef"] is None or x["ef"] < CLEAN else None if arm[0 if x["s"] > 0 else 1] else "same"


# ---------------- the paper line ----------------
class TodayMoveBot(SideShareBot):
    """Rule 18's switch, option choice and rupees; everything else is its own. deps: names() -> the day's names | bars(name) -> [[ts,o,h,l,c,v]] the server has anyway | daily(name) -> its daily
    bars | stock(name) -> {"ltp","t"} | spot, chain, contract, quote, want, trading_day, held as in rule 18."""

    def __init__(self, base, deps, clock=time.time):
        self.base, self.deps, self.clock = base, deps, clock
        self.lock = threading.RLock()
        self.err = None
        self.last, self.fin = {}, {}                # name -> (minute, price its open option could be sold at): newest, and of the newest finished minute
        self.ticks, self.tick_day = {}, None        # name -> {minute: [o,h,l,c]} from the live price: only the last few minutes are kept
        self.s = {"v": 1, "on": True, "since": None, "day": {}, "open": {}, "closed": [], "days": [], "by": {}, "tot": {"n": 0, "w": 0, "sum": 0, "top": 0, "dd": 0, "run": 0, "worst": 0}}
        d = read_json(self.path(STATE_FILE)) if base else {}
        if d.get("v") == 1:
            self.s.update(d)

    def save(self):
        if self.base:
            write_json(self.path(STATE_FILE), self.s)

    # ---- bars ----
    def _tick(self, names, now, today):
        if self.tick_day != today:
            self.ticks, self.tick_day = {}, today
        for n in names:
            q = self.deps["stock"](n) or {}
            t, px = q.get("t"), q.get("ltp")
            if not (num(t) and num(px) and px > 0) or day_of(t) != today or not 0 <= now - t <= 90:
                continue
            i, z = minute_of(t) - OPEN_M, self.ticks.setdefault(n, {})
            if 0 <= i <= END_I:
                b = z.setdefault(i, [px, px, px, px])
                b[1], b[2], b[3] = max(b[1], px), min(b[2], px), px
                for k in [k for k in z if k < i - 15]:
                    del z[k]

    def rows(self, n, count, today):
        """Bars 0..count-1 of today, or None when too much is missing. The server's own candles first; its newest one may be half a minute, there the live price's bar stands."""
        out, newest = [None] * count, -1
        for b in self.deps["bars"](n) or []:
            i = minute_of(b[0]) - OPEN_M if len(b) >= 5 and day_of(b[0]) == today else -1
            if i >= 0:
                newest = max(newest, i)
                if i < count and all(num(v) and v > 0 for v in b[1:5]):
                    out[i] = [float(v) for v in b[1:5]]
        for i, b in self.ticks.get(n, {}).items():
            if i < count and (out[i] is None or i >= newest):
                out[i] = [float(v) for v in b]
        real = [b is not None for b in out]
        if sum(real) < 0.9 * count or not any(real[-2:]) or not any(real[:5]):
            return None
        first = real.index(True)
        out[:first] = [[out[first][0]] * 4 for _ in range(first)]
        return fill(out, count)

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
                day = self.s["day"] = {"d": today, "nm": [], "n": {}, "done": [], "miss": {}}
                self.last, self.fin = {}, {}
                self.s["open"] = {n: t for n, t in self.s["open"].items() if t["st"] == "open"}      # a purchase that never came about yesterday
                self.save()
            i = m - OPEN_M                          # the minute that is running
            self._tick(day["nm"], now, today)
            for n, t in list(self.s["open"].items()):
                if t["st"] == "open":
                    self._price(n, t, now, i, today)
            if i >= 1 and now - at_minute(now, m) >= 1.0 and day.get("seen") != i - 1:
                self._minute(now, today, day, i - 1)
            elif i < 1 and not day["nm"]:
                self._names(day)
            for n, t in list(self.s["open"].items()):
                if t["st"] == "try":
                    self._enter(n, t, now, i)
            if m >= 15 * 60 + 17 and not day.get("kept") and not self.s["open"]:
                self._day_end(day)
                self.save()

    def _names(self, day):
        """The day's names; fixed from the first bar that can be bought on."""
        try:
            got = [str(n) for n in self.deps["names"]() or []][:5]
        except Exception:
            got = []
        if got and got != day["nm"]:
            day["nm"] = got
        for n in day["nm"]:
            day["n"].setdefault(n, {"arm": [1, 1], "s": 0})

    # ---- once a minute: the side, then exits, then entries ----
    def _minute(self, now, today, day, i):
        day["seen"] = i
        if i > END_I:
            return
        if i < FIRST_I or not day["nm"]:
            self._names(day)
        rec = {}
        for n in day["nm"]:
            x, t = day["n"][n], self.s["open"].get(n)
            if not num(x.get("r")):
                try:
                    x["r"] = usual(self.deps["daily"](n), today)
                except Exception:
                    x["r"] = None
            rows = None
            if num(x["r"]):
                try:
                    rows = self.rows(n, i + 1, today)
                except Exception:
                    rows = None
            g = look(rows, x["r"] * rows[0][0]) if rows else None
            if g:
                x["s"], x["at"] = g["s"], i
                x["mv"], x["rg"], x["ef"] = round(g["mv"], 3), round(g["rg"], 3), None if g["ef"] is None else round(g["ef"], 3)
                for j, s in enumerate((1, -1)):
                    if g["s"] != s:
                        x["arm"][j] = 1
            if t and t["st"] == "open" and t["d"] == today and not t.get("bye"):
                self._leave(n, t, g, now, today, i)
            x["w"] = waits(i, g, x["arm"]) if g else "early" if i < FIRST_I else "late" if i > LAST_I else "data"
            if g and not x["w"] and n not in self.s["open"]:
                self._buy(n, x, g, now, today, i)
            rec[n] = [rows[-1][3], x["s"], x["mv"], x["rg"], x["ef"], "open" if n in self.s["open"] else x["w"]] if g else None
            if g and n not in self.s["open"] and FIRST_I - 5 <= i < LAST_I and abs(g["mv"]) >= ON - 0.1 and now - x.get("wa", 0) >= 55:
                x["wa"] = int(now)                  # the likely option gets on the live feed a little early: a subscription, no data call
                c = self._contract(n, "CE" if g["mv"] > 0 else "PE", today)
                if c:
                    self.deps["want"](c["seg"], c["sid"])
        if day["nm"]:
            self._keep(MIN_FILE % today[:7].replace("-", ""), {"t": "%s %s" % (today, hhmm(i)), "n": rec})
        self.save()

    def _leave(self, n, t, g, now, today, i):
        p = self.fin.get(n)
        if p and p[0] == i and i > t["i"]:
            t["peak"] = max(t["peak"], p[1])
            t["stop"] = round(t["peak"] * TRAIL, 2)
            if p[1] <= t["peak"] * TRAIL:
                t["bye"] = "TRAIL_25"
        if not t.get("bye") and g and i > t["i"] and g["s"] != (1 if t["s"] == "CE" else -1):
            t["bye"] = "MOVE_BACK"
        if i >= END_I and not t.get("bye"):
            t["bye"] = "TIME_1515"
        if t.get("bye"):
            t["bm"] = i
            self._price(n, t, now, i + 1, today)

    def _buy(self, n, x, g, now, today, i):
        s = "CE" if g["s"] > 0 else "PE"
        x["arm"][0 if s == "CE" else 1] = 0
        t = {"n": n, "d": today, "st": "try", "s": s, "i": i, "mv0": x["mv"], "rg0": x["rg"], "ef0": x["ef"], "r": round(x["r"], 5), "dl": at_minute(now, OPEN_M + i + 1) + ENTRY_WAIT_S}
        c = self._contract(n, s, today)
        if c:
            t.update(c)
            self.deps["want"](c["seg"], c["sid"])
        why = "off" if not self.s["on"] else "held" if self._held() else None if c else "contract"
        if why:
            self._missed(n, t, why)
        else:
            self.s["open"][n] = t

    def _missed(self, n, t, why):
        self.s["open"].pop(n, None)
        miss = self.s["day"]["miss"]
        miss[why] = miss.get(why, 0) + 1
        self._keep(TRADES_FILE, dict(t, st="miss", miss=why))

    # ---- the trade ----
    def _enter(self, n, t, now, i):
        if self._held() or not self.s["on"]:
            self._missed(n, t, "held" if self.s["on"] else "off")
            self.save()
            return
        q = self.deps["quote"](t["seg"], t["sid"])
        if not quote_ok(q, now, 20) or 100.0 * (q["ask"] - q["bid"]) / q["ask"] > 5.0:
            if now > t["dl"]:
                self._missed(n, t, "noquote")
                self.save()
            return
        ask, bid = float(q["ask"]), float(q["bid"])
        self.s["since"] = self.s.get("since") or t["d"]
        t.pop("dl", None)
        t.update(st="open", ba0=[bid, ask], t0=int(now), peak=ask, stop=round(ask * TRAIL, 2), i=max(t["i"], i - 1), px=bid, money=round(ask * t["lot"]))
        t["in"], t["hi"], t["lo"] = ask, bid, bid
        t["net"], t["pt"] = self._net(t, bid), int(now)
        self.last[n] = (i, bid)
        self.save()

    def _price(self, n, t, now, i, today):
        """The newest price; a trade that has its word to go leaves at the first price it gets."""
        q = self.deps["quote"](t["seg"], t["sid"])
        px = sell_px(q) if q and num(q.get("t")) and now - q["t"] <= 60 else None
        if t["d"] != today:                         # the server was off at 15:15: the first price of the next session, or the last known one after 4 days
            self.deps["want"](t["seg"], t["sid"])
            if i >= 0 and (px is not None or now - t["t0"] > 4 * 86400):
                self._out(n, t, now, px if px is not None else t["px"], "NEXT_DAY", q)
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
        if t.get("bye"):
            if px is not None or i > t["bm"] + 5:
                self._out(n, t, now, t["px"], t["bye"], q)
        elif i > END_I + 1:                         # the 15:15 look itself was missed (a restart)
            t["bye"], t["bm"] = "TIME_1515", i

    def _out(self, n, t, now, px, why, q):
        t.update(st="out", out=round(px, 2), why=why, t1=int(now), net=self._net(t, px), ba1=[q.get("bid"), q.get("ask")] if q else None)
        for k in ("bye", "bm", "wa"):
            t.pop(k, None)
        self.s["open"].pop(n, None)
        self.last.pop(n, None)
        self.fin.pop(n, None)
        tot, by, won = self.s["tot"], self.s["by"].get(n) or [0, 0, 0], int(t["net"] > 0)
        tot["n"] += 1
        tot["w"] += won
        tot["sum"] += t["net"]
        tot["top"] = max(tot["top"], tot["sum"])
        tot["dd"] = max(tot["dd"], tot["top"] - tot["sum"])
        tot["run"] = 0 if won else tot["run"] + 1
        tot["worst"] = max(tot["worst"], tot["run"])
        self.s["by"][n] = [by[0] + 1, by[1] + won, by[2] + t["net"]]
        self._keep(TRADES_FILE, t)
        short = {k: t.get(k) for k in ("n", "s", "k", "exp", "t0", "t1", "in", "out", "net", "why", "money")}
        self.s["day"]["done"].append(short)
        self.s["closed"] = (self.s["closed"] + [dict(short, d=t["d"])])[-20:]      # every trade whole is in the record file
        self.save()

    def _day_end(self, day):
        day["kept"] = 1
        d = day.get("done") or []
        row = [day["d"], len(d), sum(1 for t in d if t["net"] > 0), sum(t["net"] for t in d)]
        self.s["days"] = (self.s["days"] + [row])[-90:]
        by = {}
        for t in d:
            z = by.setdefault(t["n"], [0, 0])
            z[0] += 1
            z[1] += t["net"]
        self._keep(DAYS_FILE, {"d": day["d"], "on": int(self.s["on"]), "nm": day.get("nm"), "n": row[1], "w": row[2], "net": row[3], "miss": day.get("miss"), "by": by,
                               "last": {n: [x.get(k) for k in ("s", "mv", "rg", "ef", "r")] for n, x in (day.get("n") or {}).items()}})

    # ---- for the phone, the one list of rules and the report ----
    def view(self):
        if not self.lock.acquire(timeout=1.0):
            return None
        try:
            now, day = self.clock(), self.s["day"]
            here = day.get("d") == day_of(now)
            rows = []
            for n in list(day.get("nm") or []) + [n for n in self.s["open"] if n not in (day.get("nm") or [])]:
                x, t = (day.get("n") or {}).get(n) or {} if here else {}, self.s["open"].get(n)
                d = [z for z in day.get("done") or [] if z["n"] == n] if here else []
                r = x.get("r")
                rows.append({"n": n, "s": x.get("s"), "mv": round(100 * x["mv"] * r, 2) if num(x.get("mv")) and num(r) else None, "need": round(100 * ON * r, 2) if num(r) else None,
                             "w": WAIT.get(x.get("w")), "d": [len(d), sum(1 for z in d if z["net"] > 0), sum(z["net"] for z in d)],
                             "t": {k: t.get(k) for k in ("st", "s", "k", "exp", "in", "px", "stop", "net", "t0", "money")} if t else None})
            return json.loads(json.dumps({"v": 1, "on": self.s["on"], "day": day_of(now), "live": bool(self.deps["trading_day"](now)), "since": self.s.get("since"), "rows": rows, "tot": self.s["tot"],
                                          "miss": {MISS.get(k, k): v for k, v in (day.get("miss") or {}).items()} if here else {}, "closed": self.s["closed"][-8:], "days": self.s["days"][-5:],
                                          "err": self.err}))
        finally:
            self.lock.release()


def report_lines(base):
    """TM = switch, then each name's side, move / range / cleanness (in usual days) and why it waits; TMT = the total since the start, by name, and the chances missed today."""
    s = read_json(os.path.join(base, STATE_FILE))
    if not s:
        return ["TM|आज की चाल: अभी शुरू नहीं"]
    day, tot, i = s.get("day") or {}, s.get("tot") or {}, (s.get("day") or {}).get("seen")
    f = lambda v: "%g" % round(v, 2) if num(v) else "-"   # noqa: E731
    say = []
    for n in day.get("nm") or []:
        x = (day.get("n") or {}).get(n) or {}
        say.append("%s %s m%s r%s e%s %s" % (n[:5], {1: "UP", -1: "DN"}.get(x.get("s"), "0"), f(x.get("mv")), f(x.get("rg")), f(x.get("ef")), "open" if n in (s.get("open") or {}) else x.get("w") or "-"))
    return ["TM|%s|%s %s|%s" % ("ON" if s.get("on") else "OFF", str(day.get("d") or "-")[5:], hhmm(i) if num(i) else "-", "|".join(say) or "no names"),
            "TMT|from %s|n%s w%s %+d|dd %d|run%s worst%s|%s|miss %s" % (str(s.get("since") or "-")[5:], tot.get("n", 0), tot.get("w", 0), tot.get("sum") or 0, -(tot.get("dd") or 0), tot.get("run", 0), tot.get("worst", 0),
                                                                     " ".join("%s:%d/%d%+d" % (n[:5], v[0], v[1], v[2]) for n, v in (s.get("by") or {}).items()) or "-",
                                                                     " ".join("%s%d" % kv for kv in (day.get("miss") or {}).items()) or "-")]

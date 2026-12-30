"""B721 (owner 30 Dec 13:20 "हाँ, बनवाओ"): the separate PAPER line "एक तरफ़ा दिन". NIFTY only, 1 lot, at most one trade a day.

The rule was fixed before its results were seen (bot-king/one-way-day-rule-exact-2026-12-30.md, rule "ख" with the 25% trail) and is not tuned here:
  a finished 1-minute bar from 10:15 to 13:59 whose close is 0.6% or more from the day's open, in the outer 20% of the day's range so far, with the last
  15 and the last 60 minutes the same way. The first such bar of the day counts, no other. Up = CALL, down = PUT, ATM, nearest expiry 2 or more calendar
  days away. Out when the option's last price of a finished minute is 25% or more under the highest such price since the entry (the entry price is the
  first), or with the 15:14 minute. No target.
What is really tradable differs from the study in one thing: it is bought at the ask and sold at the bid, so the gap is in the result (the study took 0.62%).

Its own book, state, record, switch and total. It shares nothing with the main bot: no lot steps, no 3-loss stop, no limits, no big-move block (that block's
state is only written beside the trade), and its trades enter no other total. Not proven: over 2023-26 the rule made +0.7% to +2.2% a trade, had 10 losses in
a row and was once about Rs 57,000 a lot under its best. No order is ever placed; this module talks to nobody. Pure Python 3.9."""
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

try:
    from .morning_pick import at_minute, day_of, ist, minute_of, num, quote_ok, read_json, sell_px, write_json
except ImportError:
    from morning_pick import at_minute, day_of, ist, minute_of, num, quote_ok, read_json, sell_px, write_json

PAPER_ONLY = True
NAME, STEP = "NIFTY", 50
OPEN_M = 9 * 60 + 15
FIRST_I, LAST_I, END_I = 60, 284, 359       # bars counted from 09:15: 10:15, 13:59, 15:14
MOVE, EDGE, TRAIL, MIN_DAYS = 0.6, 0.80, 0.75, 2
ENTRY_WAIT_S = 120                          # no believable price for so long after the signal bar = the day's one chance is written down as missed
FEE = 25.0                                  # rupees per order, as everywhere in the app
STATE_FILE, TRADES_FILE, DAYS_FILE = "one-way-state.json", "one-way-trades.jsonl", "one-way-days.jsonl"
MISS = {"off": "बटन बंद था", "held": "आपने सब नए सौदे रोके थे", "late": "सर्वर उस समय बंद था", "contract": "ऑप्शन नहीं मिला", "noquote": "ऑप्शन का भाव नहीं आया"}


# ---------------- the rule (pure) ----------------
def fill(bars, n):
    """[[o,h,l,c] or None] of n minutes -> the same with a missing minute carrying the last price on; None before the first bar."""
    out, last = [], None
    for i in range(n):
        b = bars[i] if i < len(bars) else None
        if b is None and last is not None:
            b = [last] * 4
        out.append(b)
        last = b[3] if b is not None else last
    return out


def look(rows, i):
    """What bar i says: {"mv","pos","m15","m60","need":[what is missing],"s":+1/-1,...}; None without enough bars. rows = fill(...)."""
    if i < 0 or i >= len(rows) or rows[0] is None or not rows[0][0]:
        return None
    o0, c = rows[0][0], rows[i][3]
    hh, ll = max(r[1] for r in rows[:i + 1]), min(r[2] for r in rows[:i + 1])
    mv = (c / o0 - 1.0) * 100.0
    s = 1 if mv > 0 else -1
    pos = (c - ll) / (hh - ll) if hh > ll else 0.5
    d15 = (c - rows[i - 15][3]) * s if i >= 15 else None
    d60 = (c - rows[i - 60][3]) * s if i >= 60 else None
    need = [k for k, good in (("time", FIRST_I <= i <= LAST_I), ("move", abs(mv) >= MOVE), ("edge", (pos if s > 0 else 1.0 - pos) >= EDGE),
                              ("m15", d15 is not None and d15 > 0), ("m60", d60 is not None and d60 > 0)) if not good]
    return {"i": i, "s": s, "mv": round(mv, 3), "pos": round(pos, 3), "need": need, "o0": o0, "hh": hh, "ll": ll, "c": c}


def expiry_for(expiries, day):
    """The nearest expiry 2 or more calendar days after `day` (today not counted)."""
    d0 = datetime.strptime(day, "%Y-%m-%d").date()
    good = sorted(e for e in expiries or () if (datetime.strptime(e, "%Y-%m-%d").date() - d0).days >= MIN_DAYS)
    return good[0] if good else None


def hhmm(i):
    return "%02d:%02d" % divmod(OPEN_M + i, 60)


# ---------------- the paper line ----------------
class OneWayBot:
    """deps: stock(name) -> {"ltp","open","t"} | bars() -> [[ts,o,h,l,c,v]] of NIFTY the server has anyway | chain(name) -> {expiry: [strikes]} |
    contract(name, exp, strike, side) -> {"seg","sid","lot"} | quote(seg, sid) -> {"bid","ask","ltp","t"} | want(seg, sid) | trading_day(now) -> bool |
    regime(now) -> the main bot's big-move state (for the record only)."""

    def __init__(self, base, deps, clock=time.time):
        self.base, self.deps, self.clock = base, deps, clock
        self.lock = threading.RLock()
        self.err = None
        self.ticks, self.tick_day = {}, None        # minute -> [o,h,l,c] from the live price
        self.last = None                            # (minute, price) the option could be sold at, newest
        self.want_at = 0.0
        self.s = {"v": 1, "on": True, "since": None, "day": {}, "closed": [], "tot": {"n": 0, "w": 0, "sum": 0, "s75": 0, "top": 0, "dd": 0}}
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
        """The owner's switch. Off = no new trade; a running one goes on to its own exit."""
        if not isinstance(on, bool):
            raise ValueError("चालू/बंद सही नहीं")
        with self.lock:
            if on != self.s["on"]:
                self.s["on"] = on
                self.s["sw"] = (self.s.get("sw") or [])[-19:] + [[int(self.clock()), int(on)]]
                self.save()
            return on

    # ---- bars ----
    def _tick(self, now, day):
        if self.tick_day != day:
            self.ticks, self.tick_day = {}, day
        q = self.deps["stock"](NAME) or {}
        t, px = q.get("t"), q.get("ltp")
        if not (num(t) and num(px) and px > 0) or day_of(t) != day or not 0 <= now - t <= 90:
            return
        i = minute_of(t) - OPEN_M
        if 0 <= i <= END_I:
            b = self.ticks.setdefault(i, [px, px, px, px])
            b[1], b[2], b[3] = max(b[1], px), min(b[2], px), px

    def rows(self, n, day):
        """(bars 0..n-1, how many are real). The server's own candles first; its newest one may be half a minute, there the live price's bar stands."""
        out, got = [None] * n, [b for b in (self.deps["bars"]() or []) if len(b) >= 5 and day_of(b[0]) == day]
        for b in got:
            i = minute_of(b[0]) - OPEN_M
            if 0 <= i < n and all(num(x) and x > 0 for x in b[1:5]):
                out[i] = [float(x) for x in b[1:5]]
        newest = minute_of(got[-1][0]) - OPEN_M if got else -1
        for i, b in self.ticks.items():
            if i < n and (out[i] is None or i >= newest):
                out[i] = list(b)
        return fill(out, n), [b is not None for b in out]

    # ---- one look (every second) ----
    def step(self):
        now = self.clock()
        with self.lock:
            m = minute_of(now)
            if not (OPEN_M - 5 <= m < 15 * 60 + 40) or not self.deps["trading_day"](now):
                return
            today, day = day_of(now), self.s["day"]
            t = day.get("t")
            if day.get("d") != today:
                if day.get("d") and not day.get("kept"):
                    self._day_end(day)              # the server was off at the close: yesterday's line first
                if t and t["st"] == "open":
                    self._old(t, now)
                    if t["st"] == "open":
                        return                      # nothing new before yesterday's trade has its price
                day = self.s["day"] = {"d": today, "i": FIRST_I - 1, "gap": 0, "c": None, "t": None}
                self.last = None
                self.save()
            self._tick(now, today)
            i = m - OPEN_M - 1                      # the newest finished bar
            if i >= 0 and now - at_minute(now, m) >= 1.0 and day.get("seen") != i:
                self._minute(now, today, day, i)
            t = day.get("t")
            if t and t["st"] == "try":
                self._enter(t, now)
            if t and t["st"] == "open":
                self._run(t, now, m - OPEN_M)
            if m >= 15 * 60 + 16 and not day.get("kept") and not (t and t["st"] in ("try", "open")):
                self._day_end(day)
                self.save()

    def _minute(self, now, today, day, i):
        day["seen"] = i
        if day.get("t") or i > END_I:
            return
        rows, real = self.rows(i + 1, today)
        whole = lambda j: sum(real[:j + 1]) >= 0.9 * (j + 1) and all(any(real[max(0, k - 1):k + 1]) for k in (j, j - 15, j - 60))
        if i < FIRST_I or i > LAST_I:
            day["c"] = look(rows, i)
        else:
            for j in range(day["i"] + 1, i + 1):    # every bar once, in order - also the ones that passed while the server was restarting
                if not whole(j):
                    if i - j < 5:
                        day["c"] = {"i": j, "need": ["data"]}
                        break                       # the server's own candles may still bring it
                    day["gap"] += 1
                    day["i"] = j
                    continue
                c = day["c"] = look(rows, j)
                day["i"] = j
                if not c["need"]:
                    self._signal(c, now, today, day)
                    break
        c = day["c"]
        if c and num(c.get("mv")):
            day["far"] = max(day.get("far") or 0, abs(c["mv"]))
            if i >= FIRST_I - 5 and i < LAST_I and abs(c["mv"]) >= MOVE - 0.2 and now - self.want_at >= 55:
                self.want_at = now                  # the likely option gets on the live feed a little early: a subscription, no data call
                k = self._contract(c, today)
                if k:
                    self.deps["want"](k["seg"], k["sid"])
        self.save()

    def _contract(self, c, today):
        ch = self.deps["chain"](NAME) or {}
        exp = expiry_for(ch.keys(), today)
        if not exp:
            return None
        k, side = float(round(c["c"] / STEP) * STEP), "CE" if c["s"] > 0 else "PE"
        got = self.deps["contract"](NAME, exp, k, side)
        return dict(got, exp=exp, k=k, s=side) if got else None

    def _signal(self, c, now, today, day):
        try:
            g = self.deps["regime"](now) or {}
        except Exception:
            g = {}
        t = day["t"] = {"d": today, "st": "try", "i": c["i"], "sig": {k: c[k] for k in ("mv", "pos", "o0", "hh", "ll", "c")}, "s": "CE" if c["s"] > 0 else "PE",
                        "block": {k: g.get(k) for k in ("level", "dir", "max_swing", "range_pct", "calm")},
                        "dl": at_minute(now, OPEN_M + c["i"] + 1) + ENTRY_WAIT_S}
        k = self._contract(c, today)
        if not self.s["on"]:
            t.update(st="miss", miss="off")
        elif self.deps.get("held") and self.deps["held"]():   # B726
            t.update(st="miss", miss="held")
        elif now > t["dl"]:
            t.update(st="miss", miss="late")
        elif not k:
            t.update(st="miss", miss="contract")
        if k:
            t.update(exp=k["exp"], k=k["k"], seg=k["seg"], sid=k["sid"], lot=k["lot"], left=(datetime.strptime(k["exp"], "%Y-%m-%d") - datetime.strptime(today, "%Y-%m-%d")).days)
            self.deps["want"](k["seg"], k["sid"])

    def _enter(self, t, now):
        if self.deps.get("held") and self.deps["held"]():   # B726: pressed between the signal and the purchase
            t.update(st="miss", miss="held")
            self.save()
            return
        q = self.deps["quote"](t["seg"], t["sid"])
        if not quote_ok(q, now, 20) or 100.0 * (q["ask"] - q["bid"]) / q["ask"] > 5.0:
            if now > t["dl"]:
                t.update(st="miss", miss="noquote")
                self.save()
            return
        ask = float(q["ask"])
        self.s["since"] = self.s.get("since") or t["d"]
        t.update(st="open", **{"in": ask, "ba0": [q["bid"], q["ask"]], "t0": int(now), "peak": ask, "stop": round(ask * TRAIL, 2), "m": minute_of(now) - OPEN_M - 1, "px": float(q["bid"]),
                               "money": round(ask * t["lot"]), "x75": {"st": "open"}})
        self._mark(t, now, float(q["bid"]))
        self.last = (minute_of(now) - OPEN_M, float(q["bid"]))
        self.save()

    @staticmethod
    def _net(t, px):
        return round((px - t["in"]) * t["lot"] - 2 * FEE)

    def _mark(self, t, now, px):
        t["px"], t["net"], t["pt"] = px, self._net(t, px), int(now)
        x = t["x75"]
        if x["st"] == "open" and (px <= t["in"] * 0.93 or px >= t["in"] * 1.05):   # what the main bot's 7/5 would have made of the same purchase
            x.update(st="out", why="STOP" if px < t["in"] else "TARGET", px=px, net=self._net(t, px), t1=int(now))

    def _run(self, t, now, i):
        """i = the minute that is running. The trail looks once a minute, at the last price of each finished one."""
        done = self.last if self.last and self.last[0] < i else None
        q = self.deps["quote"](t["seg"], t["sid"])
        px = sell_px(q) if q and num(q.get("t")) and now - q["t"] <= 60 else None
        if done and done[0] > t["m"]:
            p, t["m"] = done[1], done[0]
            t["peak"] = max(t["peak"], p)
            t["stop"] = round(t["peak"] * TRAIL, 2)
            if p <= t["peak"] * TRAIL:
                return self._out(t, now, p, "TRAIL", q)
            if done[0] >= END_I:
                return self._out(t, now, p, "TIME_1514", q)
            self.save()
        if px is not None:
            self._mark(t, now, px)
            self.last = (i, px)
        if now - self.want_at >= 55:
            self.want_at = now
            self.deps["want"](t["seg"], t["sid"])
        if i > END_I and (px is not None or i > END_I + 5):    # no price in the 15:14 minute itself: the first after it, at the end the last one known
            self._out(t, now, px if px is not None else t["px"], "TIME_1514", q)

    def _old(self, t, now):
        """A trade left open because the server was off at 15:14 ends at the first price after that; one without any price for 4 days at its last."""
        self.deps["want"](t["seg"], t["sid"])
        if minute_of(now) < OPEN_M:
            return
        q = self.deps["quote"](t["seg"], t["sid"])
        px = sell_px(q) if quote_ok(q, now, 60) else None
        if px is not None or now - t["t0"] > 4 * 86400:
            self._out(t, now, px if px is not None else t["px"], "NEXT_DAY", q)

    def _out(self, t, now, px, why, q=None):
        t.update(st="out", out=round(px, 2), why=why, t1=int(now), net=self._net(t, px), px=px, ba1=[q.get("bid"), q.get("ask")] if q else None)
        if t["x75"]["st"] == "open":
            t["x75"].update(st="out", why=why, px=px, net=t["net"], t1=int(now))
        tot = self.s["tot"]
        tot["n"] += 1
        tot["w"] += t["net"] > 0
        tot["sum"] += t["net"]
        tot["s75"] += t["x75"]["net"]
        tot["top"] = max(tot["top"], tot["sum"])
        tot["dd"] = max(tot["dd"], tot["top"] - tot["sum"])
        self._keep(TRADES_FILE, t)
        self.s["closed"] = (self.s["closed"] + [{k: t.get(k) for k in ("d", "s", "k", "in", "out", "net", "why")}])[-60:]     # every trade whole is in the record file
        self.last = None
        self.save()

    def _day_end(self, day):
        day["kept"] = 1
        t = day.get("t")
        self._keep(DAYS_FILE, {"d": day["d"], "on": int(self.s["on"]), "far": round(day.get("far") or 0, 3), "gap": day.get("gap"), "last": day.get("c"),
                               "t": {k: t.get(k) for k in ("st", "miss", "i", "s", "k", "exp", "sig", "block", "net")} if t else None})

    # ---- for the phone and the report ----
    def view(self):
        if not self.lock.acquire(timeout=1.0):
            return None
        try:
            now, day = self.clock(), self.s["day"]
            t = day.get("t") if day.get("d") == day_of(now) or (day.get("t") or {}).get("st") == "open" else None
            c = day.get("c") if day.get("d") == day_of(now) else None
            tot = dict(self.s["tot"])
            if t and t["st"] == "open":
                tot["now"] = tot["sum"] + t.get("net", 0)
            show = {k: t.get(k) for k in ("st", "s", "k", "exp", "in", "px", "peak", "stop", "out", "net", "why", "t0", "t1", "money", "x75", "lot", "i", "block")} if t else None
            if t and t.get("miss"):
                show["miss"] = MISS.get(t["miss"], t["miss"])
            return json.loads(json.dumps({"v": 1, "on": self.s["on"], "day": day_of(now), "m": minute_of(now), "live": bool(self.deps["trading_day"](now)), "since": self.s.get("since"),
                                          "c": {k: c.get(k) for k in ("i", "s", "mv", "pos", "need")} if c else None, "t": show, "tot": tot, "closed": self.s["closed"][-5:], "err": self.err}))
        finally:
            self.lock.release()


def report_lines(base):
    """OW = switch, today, what is missing; OWT = today's trade or the missed signal; OWS = the total since the start."""
    s = read_json(os.path.join(base, STATE_FILE))
    if not s:
        return ["OW|एक तरफ़ा दिन: अभी शुरू नहीं"]
    day, tot = s.get("day") or {}, s.get("tot") or {}
    c, t = day.get("c") or {}, day.get("t")
    out = ["OW|%s|%s|चाल %s%% जगह %s @%s|कमी %s|कैंडल छूटी %s" % ("चालू" if s.get("on") else "बंद", str(day.get("d") or "-")[5:], c.get("mv", "-"), c.get("pos", "-"),
                                                           hhmm(c["i"]) if num(c.get("i")) else "-", ",".join(c.get("need") or []) or "-", day.get("gap", "-"))]
    if t:
        b, x = t.get("block") or {}, t.get("x75") or {}
        out.append("OWT|%s %s %s|संकेत %s चाल %s%%|%s|%s -> %s ऊँचा %s स्टॉप %s %s|नेट %s|7/5 पर %s %s|रोक L%s दिशा %s" % (
            t.get("s"), "%g" % t["k"] if num(t.get("k")) else "-", str(t.get("exp") or "-")[5:], hhmm(t["i"]), (t.get("sig") or {}).get("mv"), t.get("miss") or t.get("st"), t.get("in", "-"), t.get("out", t.get("px", "-")),
            t.get("peak", "-"), t.get("stop", "-"), t.get("why") or "", t.get("net", "-"), x.get("net", "-"), x.get("why") or "", b.get("level", "-"), b.get("dir", "-")))
    out.append("OWS|%s से|n%s w%s %+d|7/5 पर %+d|सबसे गहरा %d" % (str(s.get("since") or "-")[5:], tot.get("n", 0), tot.get("w", 0), tot.get("sum") or 0, tot.get("s75") or 0, -(tot.get("dd") or 0)))
    return out

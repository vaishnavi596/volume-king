"""B672 follow-up (24 Dec): the SOL hedge on past prices, BOTH sides at once (as the Demo runs them), for the money question.
5-minute Delta India SOLUSD prices (1-hour if 5-minute is not served), funding every 8 h from Delta's FUNDING:SOLUSD history when
served (longs pay a positive rate, shorts receive; said in the output when missing), fees 0.05 % a side, Demo rules (first $15,
averages $11 x1.1 spread evenly in the range, TP 1.6 % from the average, stop -range % from the first entry, 15 min wait after a TP,
30 min after a stop). Output per setting and per year: net, TPs, stops, funding, the worst fall of the two sides TOGETHER (booked +
open), the most money locked at once, and money needed = most locked + worst fall. Read only, no key, no order."""
import json
import sys
import time
import urllib.request

FEE = 0.0005
UA = {"User-Agent": "botking-backtest"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode()).get("result") or []


def candles(sym, res, sec, days):
    out, end = [], int(time.time())
    start_all = end - days * 86400
    while end > start_all:
        start = max(start_all, end - 1990 * sec)
        rows = get("https://api.india.delta.exchange/v2/history/candles?resolution=%s&symbol=%s&start=%d&end=%d" % (res, sym, start, end))
        if not rows:
            break
        out += [(int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in rows]
        end = start - 1
    return sorted(set(out))


class Side:
    def __init__(self, s, lev, rng, n_avg):
        self.s, self.lev, self.rng, self.n_avg = s, lev, rng, n_avg
        self.sgn = 1 if s == "L" else -1
        self.step = rng / (n_avg + 0.5)
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.filled = 0
        self.wait_until = 0
        self.booked = 0.0
        self.tp = self.stops = 0
        self.fund = 0.0

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def open(self, t, px):
        self.first, self.filled = px, 0
        self.q, self.cost, self.mg = 15.0 * self.lev / px, 15.0 * self.lev, 15.0
        self.booked -= self.cost * FEE

    def close(self, t, px, why):
        self.booked += self.sgn * (px * self.q - self.cost) - px * self.q * FEE
        if why == "tp":
            self.tp += 1
        else:
            self.stops += 1
        self.wait_until = t + (900 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None
        return why

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait_until:
                self.open(t, o)
            return None
        stop = self.first * (1 - self.sgn * self.rng / 100)
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        while self.filled < self.n_avg:   # averages first (they are resting limit orders)
            lp = self.first * (1 - self.sgn * self.step / 100) ** (self.filled + 1) if self.s == "L" else self.first * (1 + self.step / 100) ** (self.filled + 1)
            hit = (worst <= lp) if self.s == "L" else (worst >= lp)
            if not hit or ((self.s == "L" and lp <= stop) or (self.s == "S" and lp >= stop)):
                break
            m = 11.0 * 1.1 ** self.filled
            self.q += m * self.lev / lp
            self.cost += m * self.lev
            self.mg += m
            self.booked -= m * self.lev * FEE * 0.4   # limit = maker 0.02 %
            self.filled += 1
        if (self.s == "L" and worst <= stop) or (self.s == "S" and worst >= stop):
            return self.close(t, stop, "stop")
        tpp = (self.cost / self.q) * (1 + self.sgn * 0.016)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            return self.close(t, tpp, "tp")
        return None


def run(bars, fund, lev, rng, n_avg):
    sides = {"L": Side("L", lev, rng, n_avg), "S": Side("S", lev, rng, n_avg)}
    peak, worst, most_locked, fund_paid = 0.0, 0.0, 0.0, 0.0
    years = {}
    last_slot = None
    for t, o, h, l, c in bars:
        y = time.strftime("%Y", time.gmtime(t))
        yr = years.setdefault(y, {"start": sum(x.booked for x in sides.values()), "tp": 0, "stops": 0})
        for s in sides.values():
            r = s.bar(t, o, h, l, c)
            if r == "tp":
                yr["tp"] += 1
            elif r == "stop":
                yr["stops"] += 1
        slot = t // 28800
        if fund is not None and slot != last_slot:
            last_slot = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for s in sides.values():
                    if s.q:
                        pay = s.q * c * fr / 100 * s.sgn
                        s.booked -= pay
                        s.fund -= pay
                        fund_paid += pay
        eq = sum(s.booked + s.upnl(c) for s in sides.values())
        peak = max(peak, eq)
        worst = min(worst, eq - peak)
        most_locked = max(most_locked, sum(s.mg for s in sides.values()))
        yr["end"] = sum(x.booked for x in sides.values())
    for y, v in years.items():
        v["net"] = round(v["end"] - v["start"], 2)
    return {"lev": lev, "range": rng, "avgs": n_avg, "net": round(sum(s.booked for s in sides.values()), 2),
            "tp": sum(s.tp for s in sides.values()), "stops": sum(s.stops for s in sides.values()), "funding_paid": round(fund_paid, 2),
            "worst_fall_both": round(worst, 2), "most_locked": round(most_locked, 2), "money_needed": round(most_locked - worst, 2),
            "years": {y: {"net": v["net"], "tp": v["tp"], "stops": v["stops"]} for y, v in sorted(years.items())}}


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 730
    res = "5m"
    try:
        bars = candles("SOLUSD", "5m", 300, days)
        if len(bars) < 10000:
            raise RuntimeError("few")
    except Exception as exc:
        print("NOTE: 5-minute candles not served (%s) - hourly instead" % type(exc).__name__)
        bars, res = candles("SOLUSD", "1h", 3600, days), "1h"
    print("DATA Delta India SOLUSD %s: %d bars, %s -> %s" % (res, len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])), time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))))
    fund = None
    try:
        fr = candles("FUNDING:SOLUSD", "1h", 3600, days)
        if fr:
            fund = {}
            for t, o, h, l, c in fr:
                fund.setdefault((t // 28800) * 28800, c)
            vals = sorted(fund.values())
            print("FUNDING %d points (8-hourly), median %.4f%%, range %.4f%% .. %.4f%%" % (len(fund), vals[len(vals) // 2], vals[0], vals[-1]))
    except Exception as exc:
        print("NOTE: funding history not served (%s) - funding NOT counted" % type(exc).__name__)
    out = {"res": res, "bars": len(bars), "funding": fund is not None, "rows": []}
    for lev, rng in ((15, 10), (10, 15), (5, 30)):
        for n in (10, 15):
            r = run(bars, fund, lev, rng, n)
            out["rows"].append(r)
            print("RUN %dx %d%% %d avg: net $%.2f (TP %d, stops %d, funding paid $%.2f) | worst fall both sides $%.2f | most locked $%.2f | money needed $%.2f | years %s" % (
                lev, rng, n, r["net"], r["tp"], r["stops"], r["funding_paid"], r["worst_fall_both"], r["most_locked"], r["money_needed"],
                " ".join("%s:%+.0f(%dTP/%dS)" % (y, v["net"], v["tp"], v["stops"]) for y, v in r["years"].items())))
    json.dump(out, open("sol_hedge_backtest2.json", "w"), indent=1)


if __name__ == "__main__":
    main()

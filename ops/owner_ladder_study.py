"""26 Dec study (owner 10:51/10:53): one simple hedge rule - start 5 % range with 5 averages; when the move against reaches about
4.5 % the range becomes 10 % with 8 averages in all; near 10 % (9 %) it becomes 20 % with 10 in all; when the 10th fills, 2 more
(12 in all) inside the same 20 %; after that the owner cuts by hand. Compared with fixed 10 %/8 and 25 %/8, and a ladder that widens
once (5 -> 10, stop at 10). SOL, BTC, ETH 5-minute Delta India prices, 2 years, both sides at once, the Demo's money rules: 10x,
first $10, averages $7.5 x1.1, TP 1.6 % from the average, fees 0.05 % taker (open, close, stop) and 0.02 % maker (averages),
8-hourly funding, 30 min pause after a stop. "stop" variants: stop at the last range from the first entry, spare money added as
margin so the stop comes before liquidation. "hold" variants: no stop at 20 % - the trade is held until its TP, or until the
side's money M ($500 or $1000) cannot carry the open loss (counted as "money out", the whole loss booked), or the data end
(counted "still open", marked to the last price). When the range widens, the averages not yet filled and the new ones are spread
from the price at that moment to the new range edge. Each result is the average of 4 runs started 0-3 bars apart. Read only."""
import json
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

FEE, MAKER, MAINT, LEV, BASE, AVG, MULT, TP = 0.0005, 0.0002, 0.005, 10.0, 10.0, 7.5, 1.1, 1.6

# name: (steps [(range %, averages in all, move against % that switches to it)], end: "stop" or "hold", money per side for hold)
VARIANTS = {
    "owner_stop20": ([(5, 5, None), (10, 8, 4.5), (20, 10, 9.0), (20, 12, "n10")], "stop", None),
    "owner_stop20_early": ([(5, 5, None), (10, 8, 4.0), (20, 10, 8.0), (20, 12, "n10")], "stop", None),
    "owner_hold_500": ([(5, 5, None), (10, 8, 4.5), (20, 10, 9.0), (20, 12, "n10")], "hold", 500.0),
    "owner_hold_1000": ([(5, 5, None), (10, 8, 4.5), (20, 10, 9.0), (20, 12, "n10")], "hold", 1000.0),
    "once_5_10": ([(5, 5, None), (10, 8, 4.5)], "stop", None),
    "fixed10_8": ([(10, 8, None)], "stop", None),
    "fixed25_8": ([(25, 8, None)], "stop", None),
}


class Side:
    def __init__(self, s, steps, end, money):
        self.s, self.steps, self.end, self.money = s, steps, end, money
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = 0.0
        self.tp = self.stops = self.outs = 0
        self.losses, self.trades = [], []
        self.reach = [dict(n=0, tp=0, stop=0, out=0, open=0, on=0) for _ in steps]

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def used(self, px):
        return (1 - px / self.first) * 100 if self.s == "L" else (px / self.first - 1) * 100

    def at(self, pct):
        return self.first * (1 - self.sgn * pct / 100)

    def stop_px(self):
        if self.end == "hold":   # no stop: the range only widens, the owner cuts by hand
            return None
        return self.at(self.rng)

    def spread(self, p_from, n, rng):
        left = rng - self.used(p_from)
        st = left / (n + 0.5)
        return [self.at(self.used(p_from) + st * (i + 1)) for i in range(n)]

    def open(self, t, px):
        self.first, self.k, self.t0 = px, 0, t
        self.rng, total = self.steps[0][0], self.steps[0][1]
        self.levels = self.spread(px, total, self.rng)
        self.sizes = [AVG * MULT ** i for i in range(total)]
        self.n = 0
        self.q, self.cost, self.mg = BASE * LEV / px, BASE * LEV, BASE
        self.booked -= self.cost * FEE
        self.worst_used = self.worst_loss = self.most_money = 0.0
        self.reach[0]["n"] += 1

    def step_up(self, p):
        """switch to the next step at price p: unfilled + new averages spread from p to the new range edge"""
        self.reach[self.k]["on"] += 1
        self.k += 1
        self.rng, total = self.steps[self.k][0], self.steps[self.k][1]
        self.reach[self.k]["n"] += 1
        left = total - self.n
        self.sizes = self.sizes[:self.n] + [AVG * MULT ** (self.n + i) for i in range(left)]
        self.levels = self.levels[:self.n] + self.spread(p, left, self.rng)

    def close(self, t, px, why):
        g = self.sgn * (px * self.q - self.cost)
        net = g - px * self.q * FEE
        if why == "out":
            net = min(net, -self.money)
        self.booked += net
        self.reach[self.k][why if why in ("tp", "stop", "out", "open") else "stop"] += 1
        if why == "tp":
            self.tp += 1
        elif why == "out":
            self.outs += 1
            self.losses.append(net)
        elif why == "stop":
            self.stops += 1
            self.losses.append(net)
        self.trades.append({"why": why, "net": round(net, 2), "days": round((t - self.t0) / 86400, 2), "worst_used": round(self.worst_used, 2),
                            "worst_loss": round(self.worst_loss, 2), "money": round(self.most_money, 2), "step": self.k})
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None

    def locked(self, px):
        if not self.q:
            return 0.0
        if self.end == "stop":
            sp = self.at(self.rng)
            return max(self.mg, abs(self.cost / self.q - sp) * self.q + (MAINT + 0.01) * self.q * sp)
        return self.mg + max(0.0, -self.upnl(px))

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait_until:
                self.open(t, o)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        hit = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        for _ in range(60):
            sp = self.stop_px()
            nxt = self.steps[self.k + 1] if self.k + 1 < len(self.steps) else None
            trig = self.at(nxt[2]) if nxt and nxt[2] != "n10" else None
            lv = self.levels[self.n] if self.n < len(self.levels) else None
            if lv is not None and sp is not None and ((self.s == "L" and lv <= sp) or (self.s == "S" and lv >= sp)):
                lv = None
            out = None
            if self.end == "hold":   # the side's money cannot carry the open loss any more
                # equity = money + upnl <= maintenance  ->  price where money + sgn*(p*q - cost) = MAINT*q*p
                d = self.q * (self.sgn - MAINT) if self.s == "L" else self.q * (-1 - MAINT)
                out = (self.sgn * self.cost - self.money) / d if self.s == "L" else (self.cost + self.money) / (self.q * (1 + MAINT))
            cands = [(p, k) for p, k in ((lv, "avg"), (trig, "step"), (out, "out"), (sp, "stop")) if p is not None and hit(p)]
            if not cands:
                break
            p, k = max(cands, key=lambda x: x[0]) if self.s == "L" else min(cands, key=lambda x: x[0])
            self.worst_used = max(self.worst_used, self.used(p))
            if k == "avg":
                m = self.sizes[self.n]
                self.q += m * LEV / p
                self.cost += m * LEV
                self.mg += m
                self.booked -= m * LEV * MAKER
                self.n += 1
                if nxt and nxt[2] == "n10" and self.n >= self.steps[self.k][1]:
                    self.step_up(p)
            elif k == "step":
                self.step_up(p)
            elif k == "out":
                self.close(t, p, "out")
                return
            else:
                self.close(t, p, "stop")
                return
        self.worst_used = max(self.worst_used, self.used(worst))
        self.worst_loss = min(self.worst_loss, self.upnl(worst))
        self.most_money = max(self.most_money, self.mg + max(0.0, -self.upnl(worst)))
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def run(bars, fund, name):
    steps, end, money = VARIANTS[name]
    sides = {s: Side(s, steps, end, money) for s in ("L", "S")}
    peak = fall = most = 0.0
    years, last_slot = {}, None
    for t, o, h, l, c in bars:
        y = time.strftime("%Y", time.gmtime(t))
        yr = years.setdefault(y, {"start": sum(x.booked + x.upnl(c) for x in sides.values())})
        for s in sides.values():
            s.bar(t, o, h, l, c)
        slot = t // 28800
        if fund is not None and slot != last_slot:
            last_slot = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for s in sides.values():
                    if s.q:
                        s.booked -= s.q * c * fr / 100 * s.sgn
        eq = sum(s.booked + s.upnl(c) for s in sides.values())
        peak = max(peak, eq)
        fall = min(fall, eq - peak)
        most = max(most, sum(s.locked(c) for s in sides.values()))
        yr["end"] = eq
    last_c = bars[-1][4]
    still = []
    for s in sides.values():
        if s.q:
            still.append({"side": s.s, "open_loss": round(s.upnl(last_c), 2), "worst_used": round(s.worst_used, 2),
                          "days": round((bars[-1][0] - s.t0) / 86400, 1), "step": s.k})
            s.reach[s.k]["open"] += 1
    ls = [x for s in sides.values() for x in s.losses]
    tr = [x for s in sides.values() for x in s.trades]
    reach = [{k: sum(s.reach[i][k] for s in sides.values()) for k in ("n", "tp", "stop", "out", "open", "on")} for i in range(len(steps))]
    deep = [x for x in tr if x["step"] >= len(steps) - 1 or x["worst_used"] >= 9]
    return {"name": name, "net": round(sum(s.booked + s.upnl(last_c) for s in sides.values()), 2),
            "y25": round(years.get("2025", {}).get("end", 0) - years.get("2025", {}).get("start", 0), 2),
            "y26": round(years.get("2026", {}).get("end", 0) - years.get("2026", {}).get("start", 0), 2),
            "tp": sum(s.tp for s in sides.values()), "stops": sum(s.stops for s in sides.values()), "outs": sum(s.outs for s in sides.values()),
            "worst_trade": round(min(ls), 2) if ls else 0.0, "avg_loss": round(sum(ls) / len(ls), 2) if ls else 0.0,
            "fall": round(fall, 2), "locked": round(most, 2), "need": round(most - fall, 2), "reach": reach, "still_open": still,
            "deep": {"n": len(deep), "tp": sum(1 for x in deep if x["why"] == "tp"),
                     "days_max": max([x["days"] for x in deep] or [0]), "worst_used": max([x["worst_used"] for x in deep] or [0]),
                     "worst_loss": min([x["worst_loss"] for x in deep] or [0]), "money_max": max([x["money"] for x in deep] or [0])}}


def main():
    days = 730
    out = {}
    for coin, sym in (("SOL", "SOLUSD"), ("BTC", "BTCUSD"), ("ETH", "ETHUSD")):
        bars = [b[:5] for b in candles(sym, "5m", 300, days)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        print("DATA %s %d bars %s -> %s" % (coin, len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])),
                                            time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))), flush=True)
        for name in VARIANTS:
            rs = [run(bars[k:], fund, name) for k in (0, 1, 2, 3)]
            avg = lambda key: sum(r[key] for r in rs) / len(rs)
            r0 = rs[0]
            print("ROW %s %s: net %.0f (%.0f..%.0f) | 2025 %.0f 2026 %.0f | TP %.0f stops %.0f out %.0f | worst %.0f avg loss %.1f | fall %.0f locked %.0f need %.0f" % (
                coin, name, avg("net"), min(r["net"] for r in rs), max(r["net"] for r in rs), avg("y25"), avg("y26"), avg("tp"), avg("stops"), avg("outs"),
                avg("worst_trade"), avg("avg_loss"), avg("fall"), avg("locked"), avg("need")), flush=True)
            print("REACH %s %s: %s" % (coin, name, " | ".join("step%d n%d tp%d stop%d out%d open%d on%d" % (i, x["n"], x["tp"], x["stop"], x["out"], x["open"], x["on"])
                                                         for i, x in enumerate(r0["reach"]))), flush=True)
            print("DEEP %s %s: %s | still open %s" % (coin, name, r0["deep"], r0["still_open"]), flush=True)
            out["%s %s" % (coin, name)] = rs
    json.dump(out, open("range_lev_study.json", "w"), indent=1)


if __name__ == "__main__":
    main()

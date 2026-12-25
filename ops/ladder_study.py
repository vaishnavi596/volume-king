"""25 Dec study (owner 10:37: start at 5 %, widen by itself when the move against passes 80 % of the range: 5 -> 10 -> 15 -> 20 -> 30,
with an upper limit). SOL 5-minute Delta India prices, 2 years, both sides at once, the Demo's present rules: 10x, first $10,
averages $7.5 x1.1, 8 averages spread evenly in the range (step = range / 8.5), TP 1.6 % from the average, stop = range % from the
first entry; fees 0.05 % taker (open, close, stop), 0.02 % maker (averages); 8-hourly funding; after a TP the side opens again at the
next bar, after a stop or liquidation 30 min later. Liquidation is real (isolated, margin = the order margins, Delta maintenance
0.5 % of notional) unless "topup": spare money is added as margin so the stop comes first (what the Demo does). A ladder trade
starts at 5 % again after it closes. Read only, no key, no order."""
import json
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

FEE, MAKER, MAINT, LEV, BASE, AVG, MULT, NAVG, TP = 0.0005, 0.0002, 0.005, 10.0, 10.0, 7.5, 1.1, 8, 1.6
STEPS = [5.0, 10.0, 15.0, 20.0, 30.0]


class Side:
    def __init__(self, s, start, cap, how, topup, navg=NAVG, mult=MULT):
        self.s, self.start, self.cap, self.how, self.topup, self.navg, self.mult = s, start, cap, how, topup, navg, mult
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = 0.0
        self.tp = self.stops = self.liqs = 0
        self.losses = []
        self.widen = 0
        self.extra = 0.0   # money for averages added after a widening (way c)
        self.max_extra = 0.0
        self.p4 = {"tp": 0, "stop": 0, "liq": 0}   # trades whose move against passed 4 %
        self.trade_p4 = False

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def stop_px(self):
        return self.first * (1 - self.sgn * self.rng / 100)

    def liq_px(self):
        """isolated: margin + gain = maintenance; LONG: q*p - cost + mg = MAINT*q*p"""
        if self.topup or not self.q:
            return None
        if self.s == "L":
            return (self.cost - self.mg) / (self.q * (1 - MAINT))
        return (self.cost + self.mg) / (self.q * (1 + MAINT))

    def locked(self):
        if not self.q:
            return 0.0
        if not self.topup:
            return self.mg
        sp = self.stop_px()
        hold = abs(self.cost / self.q - sp) * self.q + (MAINT + 0.01) * self.q * sp
        return max(self.mg, hold)

    def levels_from(self, px_from, n, rng_left):
        st = rng_left / (n + 0.5)
        return [px_from * (1 - self.sgn * st / 100) ** (i + 1) if self.s == "L" else px_from * (1 + st / 100) ** (i + 1) for i in range(n)]

    def open(self, t, px):
        self.first, self.rng, self.n = px, self.start, 0
        n0 = int(self.rng) if self.how == "perpct" else self.navg   # owner 10:39: 5 % = 5 averages, 10 % = 10 ...
        self.levels = self.levels_from(px, n0, self.rng)
        self.sizes = [AVG * self.mult ** i for i in range(n0)]
        self.q, self.cost, self.mg = BASE * LEV / px, BASE * LEV, BASE
        self.booked -= self.cost * FEE
        self.trade_p4 = False
        self.extra_now = 0.0

    def close(self, t, px, why):
        g = self.sgn * (px * self.q - self.cost)
        net = g - px * self.q * FEE if why != "liq" else -self.mg
        self.booked += net
        if why == "tp":
            self.tp += 1
        else:
            self.losses.append(net)
            if why == "liq":
                self.liqs += 1
            else:
                self.stops += 1
        if self.trade_p4:
            self.p4[why] += 1
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None

    def used(self, px):
        return (1 - px / self.first) * 100 if self.s == "L" else (px / self.first - 1) * 100

    def widen_now(self):
        nxt = [x for x in STEPS if x > self.rng and x <= self.cap]
        if not nxt:
            return
        old = self.rng
        self.rng = nxt[0]
        self.widen += 1
        left = len(self.levels) - self.n
        last = self.levels[self.n - 1] if self.n else self.first
        used_last = self.used(last)
        if self.how == "spread" and left > 0:   # the averages not yet filled move into the new range
            self.levels = self.levels[:self.n] + self.levels_from(last, left, self.rng - used_last)
        elif self.how in ("more", "perpct"):   # more averages, spread over the new range, extra money (perpct: one per 1 % of range)
            add = int(self.rng - old) if self.how == "perpct" else 4
            rest = self.levels[self.n:]
            sizes_rest = self.sizes[self.n:]
            new_lv = self.levels_from(last, left + add, self.rng - used_last)
            k = len(self.sizes)
            new_sz = sizes_rest + [AVG * self.mult ** (k + i) for i in range(add)]
            self.levels = self.levels[:self.n] + new_lv
            self.sizes = self.sizes[:self.n] + new_sz
            self.extra_now += sum(AVG * self.mult ** (k + i) for i in range(add))
            self.max_extra = max(self.max_extra, self.extra_now)

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait_until:
                self.open(t, o)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        hit = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        # walk the move against in price order: averages, the 80 % mark, liquidation, the stop
        for _ in range(40):
            sp = self.stop_px()
            lq = self.liq_px()
            trig = self.first * (1 - self.sgn * 0.8 * self.rng / 100) if self.cap > self.rng else None
            lv = self.levels[self.n] if self.n < len(self.levels) else None
            if lv is not None and ((self.s == "L" and lv <= sp) or (self.s == "S" and lv >= sp)):
                lv = None
            cands = [(p, k) for p, k in ((lv, "avg"), (trig, "widen"), (lq, "liq"), (sp, "stop")) if p is not None and hit(p)]
            if not cands:
                break
            p, k = max(cands, key=lambda x: x[0]) if self.s == "L" else min(cands, key=lambda x: x[0])
            if self.used(p) >= 4.0:
                self.trade_p4 = True
            if k == "avg":
                m = self.sizes[self.n]
                self.q += m * LEV / p
                self.cost += m * LEV
                self.mg += m
                self.booked -= m * LEV * MAKER
                self.n += 1
            elif k == "widen":
                self.widen_now()
            elif k == "liq":
                self.close(t, p, "liq")
                return
            else:
                self.close(t, p, "stop")
                return
        if self.used(worst) >= 4.0:
            self.trade_p4 = True
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def run(bars, fund, start, cap, how, topup, navg=NAVG, mult=MULT):
    sides = {"L": Side("L", start, cap, how, topup, navg, mult), "S": Side("S", start, cap, how, topup, navg, mult)}
    peak = worst = most = 0.0
    years = {}
    last_slot = None
    for t, o, h, l, c in bars:
        y = time.strftime("%Y", time.gmtime(t))
        yr = years.setdefault(y, {"start": sum(x.booked for x in sides.values())})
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
        worst = min(worst, eq - peak)
        most = max(most, sum(s.locked() for s in sides.values()))
        yr["end"] = sum(x.booked for x in sides.values())
    ls = [x for s in sides.values() for x in s.losses]
    p4 = {k: sum(s.p4[k] for s in sides.values()) for k in ("tp", "stop", "liq")}
    return {"start": start, "cap": cap, "how": how, "topup": topup, "navg": navg, "mult": mult, "net": round(sum(s.booked for s in sides.values()), 2),
            "tp": sum(s.tp for s in sides.values()), "stops": sum(s.stops for s in sides.values()), "liqs": sum(s.liqs for s in sides.values()),
            "avg_loss": round(sum(ls) / len(ls), 2) if ls else 0.0, "worst_trade": round(min(ls), 2) if ls else 0.0,
            "widen": sum(s.widen for s in sides.values()), "extra_max": round(max(s.max_extra for s in sides.values()), 2),
            "fall": round(worst, 2), "locked": round(most, 2), "need": round(most - worst, 2), "p4": p4,
            "years": {y: round(v["end"] - v["start"], 2) for y, v in sorted(years.items())}}


def main():
    days = 730
    bars = candles("SOLUSD", "5m", 300, days)
    print("DATA SOLUSD 5m %d bars %s -> %s" % (len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])), time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))), flush=True)
    fund = {}
    for t, o, h, l, c in candles("FUNDING:SOLUSD", "1h", 3600, days):
        fund.setdefault((t // 28800) * 28800, c)
    print("FUNDING points", len(fund), flush=True)
    rows = []
    for topup in (False, True):
        for fx in (5.0, 10.0, 15.0, 20.0):
            rows.append(run(bars, fund, fx, fx, "fixed", topup))
        for cap in (10.0, 15.0, 20.0, 30.0):
            for how in ("keep", "spread", "more"):
                rows.append(run(bars, fund, 5.0, cap, how, topup))
        for mult in (1.1, 1.0):   # owner 10:39: averages = range % (5 at 5 %, 10 at 10 % ...), and equal sizes
            for fx in (5.0, 10.0, 15.0, 20.0):
                rows.append(run(bars, fund, fx, fx, "fixed", topup, navg=int(fx), mult=mult))
            for cap in (10.0, 15.0, 20.0):
                rows.append(run(bars, fund, 5.0, cap, "perpct", topup, mult=mult))
    for r in rows:
        print("ROW %s start %s cap %s %s n%s x%s: net %.2f | yrs %s | TP %d stop %d liq %d | avg loss %.2f worst %.2f | widen %d extra %.2f | fall %.2f locked %.2f need %.2f | passed4: tp %d stop %d liq %d" % (
            "topup" if r["topup"] else "real", r["start"], r["cap"], r["how"], r["navg"], r["mult"], r["net"], r["years"], r["tp"], r["stops"], r["liqs"], r["avg_loss"], r["worst_trade"],
            r["widen"], r["extra_max"], r["fall"], r["locked"], r["need"], r["p4"]["tp"], r["p4"]["stop"], r["p4"]["liq"]), flush=True)
    json.dump(rows, open("ladder_study.json", "w"), indent=1)


if __name__ == "__main__":
    main()

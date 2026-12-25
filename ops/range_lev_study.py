"""25 Dec range x leverage study (owner 11:16: 20 or 25 % for good?). Same position size in dollars at every leverage ($100 first, $75 x1.1 averages notional), so leverage changes only margin and liquidation. Based on the TP study (owner 10:47 "हाँ, TP की परख करो"). Delta India 5-minute prices, 2 years, both sides at once, Demo rules: 10x,
first $10, averages $7.5 x1.1 spread evenly in the range (step = range / (n + 0.5)), stop = range % from the first entry, fees 0.05 %
taker / 0.02 % maker averages, 8-hourly funding, real isolated liquidation (Delta maintenance 0.5 %, margin = order margins only);
after a TP the side opens at the next bar, after a stop / liquidation 30 min later. TP 1.6 .. 6 % from the average, ranges 10/15/20,
averages 0/3/5/8. Read only, no key, no order."""
import json
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

FEE, MAKER, MAINT, LEV, BASE, AVG, MULT = 0.0005, 0.0002, 0.005, 10.0, 10.0, 7.5, 1.1


class Side:
    def __init__(self, s, rng, navg, tp, lev=10.0, topup=False):
        self.s, self.rng, self.navg, self.tpp, self.lev, self.topup = s, rng, navg, tp, lev, topup
        self.loss_hold = []
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = self.fees = self.fund = 0.0
        self.wins, self.losses, self.holds = [], [], []
        self.tp = self.stops = self.liqs = 0
        self.t_open = 0
        self.trade_fees = 0.0
        self.trade_fund = 0.0

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def open(self, t, px):
        self.first, self.n, self.t_open = px, 0, t
        st = self.rng / (self.navg + 0.5)
        self.levels = [px * (1 - self.sgn * st / 100) ** (i + 1) if self.s == "L" else px * (1 + st / 100) ** (i + 1) for i in range(self.navg)]
        self.q, self.cost, self.mg = BASE * LEV / px, BASE * LEV, BASE * LEV / self.lev
        f = self.cost * FEE
        self.booked -= f
        self.fees += f
        self.trade_fees, self.trade_fund = f, 0.0

    def close(self, t, px, why):
        g = self.sgn * (px * self.q - self.cost)
        f = px * self.q * FEE if why != "liq" else 0.0
        net_px = g - f if why != "liq" else -self.mg
        self.booked += net_px
        self.fees += f
        full = net_px - self.trade_fees - self.trade_fund   # whole trade: entry and average fees and funding were booked earlier
        (self.wins if why == "tp" else self.losses).append(full)
        self.holds.append((t - self.t_open) / 3600.0)
        if why != "tp":
            self.loss_hold.append((t - self.t_open) / 3600.0)
        if why == "tp":
            self.tp += 1
        elif why == "liq":
            self.liqs += 1
        else:
            self.stops += 1
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None

    def liq_px(self):
        if self.s == "L":
            return (self.cost - self.mg) / (self.q * (1 - MAINT))
        return (self.cost + self.mg) / (self.q * (1 + MAINT))

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait_until:
                self.open(t, o)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        hit = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        sp = self.first * (1 - self.sgn * self.rng / 100)
        for _ in range(12):
            lq = None if self.topup else self.liq_px()
            lv = self.levels[self.n] if self.n < len(self.levels) else None
            if lv is not None and ((self.s == "L" and lv <= sp) or (self.s == "S" and lv >= sp)):
                lv = None
            cands = [(p, k) for p, k in ((lv, "avg"), (lq, "liq"), (sp, "stop")) if p is not None and hit(p)]
            if not cands:
                break
            p, k = max(cands, key=lambda x: x[0]) if self.s == "L" else min(cands, key=lambda x: x[0])
            if k == "avg":
                m = AVG * MULT ** self.n
                self.q += m * LEV / p
                self.cost += m * LEV
                self.mg += m * LEV / self.lev
                f = m * LEV * MAKER
                self.booked -= f
                self.fees += f
                self.trade_fees += f
                self.n += 1
            else:
                self.close(t, p, k)
                return
        tpp = (self.cost / self.q) * (1 + self.sgn * self.tpp / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def locked(s):
    if not s.q:
        return 0.0
    if not s.topup:
        return s.mg
    sp = s.first * (1 - s.sgn * s.rng / 100)
    return max(s.mg, abs(s.cost / s.q - sp) * s.q + (MAINT + 0.01) * s.q * sp)


def run(bars, fund, rng, navg, tp, lev=10.0, topup=False):
    sides = {"L": Side("L", rng, navg, tp, lev, topup), "S": Side("S", rng, navg, tp, lev, topup)}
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
                        pay = s.q * c * fr / 100 * s.sgn
                        s.booked -= pay
                        s.fund -= pay
                        s.trade_fund -= pay
        eq = sum(s.booked + s.upnl(c) for s in sides.values())
        peak = max(peak, eq)
        worst = min(worst, eq - peak)
        most = max(most, sum(locked(s) for s in sides.values()))
        yr["end"] = sum(x.booked for x in sides.values())
    W = [x for s in sides.values() for x in s.wins]
    Ls = [x for s in sides.values() for x in s.losses]
    H = [x for s in sides.values() for x in s.holds]
    aw = sum(W) / len(W) if W else 0.0
    al = sum(Ls) / len(Ls) if Ls else 0.0
    LH = [x for s in sides.values() for x in s.loss_hold]
    return {"rng": rng, "navg": navg, "tp": tp, "lev": lev, "topup": topup, "loss_hold_h": round(sum(LH) / len(LH), 1) if LH else None, "net": round(sum(s.booked for s in sides.values()), 2),
            "years": {y: round(v["end"] - v["start"], 2) for y, v in sorted(years.items())},
            "tps": len(W), "stops": sum(s.stops for s in sides.values()), "liqs": sum(s.liqs for s in sides.values()),
            "avg_win": round(aw, 2), "avg_loss": round(al, 2),
            "win_pct": round(100.0 * len(W) / (len(W) + len(Ls)), 1) if W or Ls else None,
            "need_pct": round(100.0 * -al / (aw - al), 1) if aw > 0 and al < 0 else None,
            "worst": round(min(Ls), 2) if Ls else 0.0, "fall": round(worst, 2), "locked": round(most, 2), "need": round(most - worst, 2),
            "hold_h": round(sum(H) / len(H), 1) if H else None, "fees": round(sum(s.fees for s in sides.values()), 2),
            "funding": round(sum(s.fund for s in sides.values()), 2)}


def main():
    days = 730
    res = {}
    for coin, sym in (("SOL", "SOLUSD"), ("BTC", "BTCUSD"), ("ETH", "ETHUSD")):
        bars = candles(sym, "5m", 300, days)
        fund = {}
        for t, o, h, l, c in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((t // 28800) * 28800, c)
        print("DATA %s %d bars" % (coin, len(bars)), flush=True)
        rows = []
        for topup in (False, True):
            for lev in (10.0, 5.0, 3.0):
                for rng in (10.0, 20.0, 25.0, 30.0, 35.0):
                    r = run(bars, fund, rng, 8, 1.6, lev, topup)
                    rows.append(r)
                    print("ROW %s %s %gx r%g: net %.2f %s | TP %d stop %d liq %d | loss avg %.2f worst %.2f | loss open %sh | locked %.2f need %.2f" % (
                        coin, "topup" if topup else "real", lev, rng, r["net"], r["years"], r["tps"], r["stops"], r["liqs"], r["avg_loss"], r["worst"],
                        r["loss_hold_h"], r["locked"], r["need"]), flush=True)
        res[coin] = rows
    json.dump(res, open("range_lev_study.json", "w"))


if __name__ == "__main__":
    main()

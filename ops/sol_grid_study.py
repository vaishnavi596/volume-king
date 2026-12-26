"""26 Dec study 3: the owner's 4+3 rule (averages at 1, 2, 3, 4 %, then +1.25, +2.5, +3.75 % in every further 5 % band) with equal
whole-contract averages: first 1 (or 2) contracts, 1 contract each average, up to the band of the last stop. Targets 1.0/1.3/1.6/2.0 %
from the average, last stop 10/15/20/25/30/35 % from the first entry. SOL 1 contract = 1 SOL, BTC = 0.001 BTC, ETH = 0.01 ETH (ETH run with
4 contracts per order so its size is near SOL's). 10x. Delta India 5-minute prices, 2 years, both sides at once, fees 0.05 % taker
(open, TP close, stop) and 0.02 % maker (averages), 8-hourly funding, 30 min pause after a stop. Money: "need" = margin + open loss
(what a Cross account, or resting average orders, take); "alive" = open loss + 0.5 % maintenance (what keeps an isolated position with
added margin from liquidation). Read only, no key, no order."""
import json
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

FEE, MAKER, MAINT, LEV = 0.0005, 0.0002, 0.005, 10.0
LV = [1, 2, 3, 4] + [b + x for b in (5, 10, 15, 20, 25, 30) for x in (1.25, 2.5, 3.75)]
# owner 11:18 "one step ahead": beyond 10 % the 3 averages sit in the last part of each band (13, 13.75, 14.5 in 10-15 %)
LV_LATE = [1, 2, 3, 4, 6.25, 7.5, 8.75] + [b + x for b in (10, 15, 20, 25, 30) for x in (3.0, 3.75, 4.5)]


def yr(t):
    return time.strftime("%Y", time.gmtime(t))


class Side:
    def __init__(self, s, cv, first, avg, tp, stop, lvs=None):
        self.s, self.cv, self.first_n, self.avg_n, self.tp, self.stop = s, cv, first, avg, tp, stop
        self.lv = [x for x in (lvs or LV) if x < stop]
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = 0.0
        self.p0 = None
        self.wait = 0
        self.booked, self.fees, self.fund = {}, {}, {}
        self.res = {}
        self.need_max = self.alive_max = 0.0

    def add(self, d, y, v):
        d[y] = d.get(y, 0.0) + v

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def at(self, pct):
        return self.p0 * (1 - self.sgn * pct / 100)

    def fill(self, t, px, n, rate):
        qty = n * self.cv
        self.q += qty
        self.cost += qty * px
        f = qty * px * rate
        self.add(self.fees, yr(t), f)
        self.add(self.booked, yr(t), -f)

    def open(self, t, px):
        self.p0, self.n, self.t0 = px, 0, t
        self.q = self.cost = 0.0
        self.fill(t, px, self.first_n, FEE)

    def close(self, t, px, why):
        y = yr(t)
        g = self.sgn * (px * self.q - self.cost)
        f = px * self.q * FEE
        self.add(self.fees, y, f)
        self.add(self.booked, y, g - f)
        r = self.res.setdefault(y, {"tp": 0, "stop": 0, "worst": 0.0, "early": 0})
        r[why] += 1
        if why == "stop":
            r["worst"] = min(r["worst"], g - f)
        if self.n <= 4:
            r["early"] += 1
        self.wait = t + (0 if why == "tp" else 1800)
        self.q = self.cost = 0.0
        self.p0 = None

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait:
                self.open(t, o)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        hit = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        while self.n < len(self.lv) and hit(self.at(self.lv[self.n])):
            self.fill(t, self.at(self.lv[self.n]), self.avg_n, MAKER)
            self.n += 1
        sp = self.at(self.stop)
        wp = sp if hit(sp) else worst
        loss = max(0.0, -self.upnl(wp))
        self.need_max = max(self.need_max, self.cost / LEV + loss)
        self.alive_max = max(self.alive_max, loss + MAINT * self.q * wp)
        if hit(sp):
            self.close(t, sp, "stop")
            return
        tpp = (self.cost / self.q) * (1 + self.sgn * self.tp / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def run(bars, fund, cv, first, avg, tp, stop, lvs=None):
    sides = [Side(s, cv, first, avg, tp, stop, lvs) for s in ("L", "S")]
    last = None
    both = 0.0
    for t, o, h, l, c in bars:
        for s in sides:
            s.bar(t, o, h, l, c)
        slot = t // 28800
        if slot != last:
            last = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for s in sides:
                    if s.q:
                        v = s.q * c * fr / 100 * s.sgn
                        s.add(s.booked, yr(t), -v)
                        s.add(s.fund, yr(t), v)
        both = max(both, sum(s.cost / LEV + max(0.0, -s.upnl(l if s.s == "L" else h)) for s in sides if s.q))
    lc = bars[-1][4]
    out = {"open_now": round(sum(s.upnl(lc) for s in sides), 2), "need_side": round(max(s.need_max for s in sides), 2),
           "alive_side": round(max(s.alive_max for s in sides), 2), "need_both": round(both, 2), "y": {}}
    for y in ("2025", "2026"):
        out["y"][y] = {"net": round(sum(s.booked.get(y, 0) for s in sides), 2), "fees": round(sum(s.fees.get(y, 0) for s in sides), 2),
                       "funding": round(sum(s.fund.get(y, 0) for s in sides), 2),
                       "tp": sum(s.res.get(y, {}).get("tp", 0) for s in sides), "stops": sum(s.res.get(y, {}).get("stop", 0) for s in sides),
                       "early": sum(s.res.get(y, {}).get("early", 0) for s in sides),
                       "worst": round(min(s.res.get(y, {}).get("worst", 0) for s in sides), 2)}
    out["y"]["2026"]["net"] = round(out["y"]["2026"]["net"] + out["open_now"], 2)   # open trades marked to the last price
    return out


def main():
    days = 730
    allres = {}
    for coin, sym, cv, mult in (("SOL", "SOLUSD", 1.0, 1), ("BTC", "BTCUSD", 0.001, 1), ("ETH", "ETHUSD", 0.01, 4)):
        bars = [b[:5] for b in candles(sym, "5m", 300, days)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        print("DATA %s %d last %.4f" % (coin, len(bars), bars[-1][4]), flush=True)
        for first, sp in (("plain", LV), ("late", LV_LATE)):
            for tp in (1.3, 1.6, 2.0):
                for stop in (15, 20, 25, 30, 35):
                    r = run(bars, fund, cv * mult, 1, 1, tp, stop, sp)
                    a, b = r["y"]["2025"], r["y"]["2026"]
                    print("ROW %s %s tp%.1f st%d: 2025 %.0f (tp %d st %d fee %.0f fund %.0f worst %.0f) | 2026 %.0f (tp %d st %d fee %.0f fund %.0f worst %.0f) | open now %.0f | side need %.0f alive %.0f both %.0f | early %d/%d" % (
                        coin, first, tp, stop, a["net"], a["tp"], a["stops"], a["fees"], a["funding"], a["worst"], b["net"], b["tp"], b["stops"], b["fees"], b["funding"], b["worst"],
                        r["open_now"], r["need_side"], r["alive_side"], r["need_both"], a["early"] + b["early"], a["tp"] + b["tp"] + a["stops"] + b["stops"]), flush=True)
                    allres["%s %s tp%.1f st%d" % (coin, first, tp, stop)] = r
    json.dump(allres, open("range_lev_study.json", "w"), indent=1)


if __name__ == "__main__":
    main()

"""25 Dec staged averages study (owner 11:46: "start with 3 averages, add 2 more as the market runs that way"). Study only.
Settings written before the run: 10x, $10 first order, averages $7.5 x1.1 in the order they are taken, TP 1.6 % from the average,
spare money topped up (no liquidation), fees 0.05 % / 0.02 %, 8-hourly funding, both sides always on, after a stop 30 min wait.
  fixed3 / fixed5 / fixed8 : that many averages spread evenly in a 10 % range, stop 10 % from the first entry.
  staged_i_N  (N = 5, 7, 9): start like fixed3 (step 10 / 3.5 = 2.86 %); when the last open average fills, 2 more are placed evenly
             between it and the SAME stop, until N averages.
  staged_ii_N (N = 5, 7, 9): start like fixed3; when the last open average fills, 2 more are placed at the next steps (2.86 % on)
             and the stop moves out by 2 steps (the range widens), until N. (Waiting for one more step past the last fill is not
             possible here: with 3 averages in 10 % that step lies past the stop.)
  pre_N    (N = 5, 7, 9): check row: the same final ladder as staged_ii_N placed all at once from the start.
Money: the most margin locked at once by one side (first order + every average placed, filled or waiting).
Each row runs at start offsets 0, 1, 2, 3 bars (5-minute), reported as average and spread. Also fixed3 scaled to the staged row's
worst stop loss. Delta India 5-minute prices, 2 years, SOL / BTC / ETH."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from metal_hedge_backtest import candles  # noqa: E402

TAKER, MAKER, LEV, BASE, AVG, MULT, RNG, TP = 0.0005, 0.0002, 10.0, 10.0, 7.5, 1.1, 10.0, 1.6


class Side:
    def __init__(self, s, mode, cap):
        self.s, self.mode, self.cap = s, mode, cap
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = 0.0
        self.tp = self.stops = 0
        self.stop_losses = []
        self.tf = 0.0
        self.peak_mg = 0.0

    def note_margin(self):
        self.peak_mg = max(self.peak_mg, BASE + sum(AVG * MULT ** i for i in range(len(self.lv_pct))))

    def px_at(self, pct):
        return self.first * (1 - self.sgn * pct / 100)

    def open(self, px):
        self.first, self.n = px, 0
        n0 = self.cap if self.mode == "fixed" else 3
        self.step = RNG / (n0 + 0.5)
        self.stop_pct = RNG
        if self.mode == "pre":
            n0 = self.cap
            self.stop_pct = RNG + (self.cap - 3) * self.step
        self.lv_pct = [self.step * (i + 1) for i in range(n0)]
        self.note_margin()
        self.q, self.cost = BASE * LEV / px, BASE * LEV
        f = self.cost * TAKER
        self.booked -= f
        self.tf = f

    def close(self, t, px, why):
        net = self.sgn * (px * self.q - self.cost) - px * self.q * TAKER
        self.booked += net
        if why == "tp":
            self.tp += 1
        else:
            self.stops += 1
            self.stop_losses.append(net - self.tf)
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = 0.0
        self.first = None

    def used(self, p):
        return (1 - p / self.first) * 100 if self.s == "L" else (p / self.first - 1) * 100

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait_until:
                self.open(c)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        far = self.used(worst)
        for _ in range(20):
            if self.n < len(self.lv_pct) and self.lv_pct[self.n] < self.stop_pct and far >= self.lv_pct[self.n]:
                p = self.px_at(self.lv_pct[self.n])
                m = AVG * MULT ** self.n
                self.q += m * LEV / p
                self.cost += m * LEV
                f = m * LEV * MAKER
                self.booked -= f
                self.tf += f
                self.n += 1
                continue
            if self.mode in ("i", "ii") and self.n == len(self.lv_pct) and len(self.lv_pct) < self.cap:
                last = self.lv_pct[-1]
                if self.mode == "i":   # 2 more between the last fill and the same stop
                    gap = (self.stop_pct - last) / 3.0
                    self.lv_pct += [last + gap, last + 2 * gap]
                else:   # ii: 2 more at the next steps, stop moves out by 2 steps
                    self.lv_pct += [last + self.step, last + 2 * self.step]
                    self.stop_pct += 2 * self.step
                self.note_margin()
                continue
            break
        if far >= self.stop_pct:
            self.close(t, self.px_at(self.stop_pct), "stop")
            return
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def run(bars, fund, mode, cap):
    sides = {"L": Side("L", mode, cap), "S": Side("S", mode, cap)}
    years, last_slot, peak, worst = {}, None, 0.0, 0.0
    for t, o, h, l, c in bars:
        y = years.setdefault(time.strftime("%Y", time.gmtime(t)), {"start": sum(s.booked for s in sides.values())})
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
                        s.tf += pay
        eq = sum(s.booked + (s.sgn * (c * s.q - s.cost) if s.q else 0.0) for s in sides.values())
        peak = max(peak, eq)
        worst = min(worst, eq - peak)
        y["end"] = sum(s.booked for s in sides.values())
    sl = [x for s in sides.values() for x in s.stop_losses]
    return {"net": sum(s.booked for s in sides.values()), "y25": years.get("2025", {}).get("end", 0) - years.get("2025", {}).get("start", 0),
            "y26": years.get("2026", {}).get("end", 0) - years.get("2026", {}).get("start", 0),
            "tp": sum(s.tp for s in sides.values()), "stops": len(sl), "avg_stop": sum(sl) / len(sl) if sl else 0.0,
            "worst_stop": min(sl) if sl else 0.0, "fall": worst, "margin": max(s.peak_mg for s in sides.values())}


def main():
    days = 730
    rows = [("fixed", 3), ("fixed", 5), ("fixed", 8)] + [("i", n) for n in (5, 7, 9)] + [("ii", n) for n in (5, 7, 9)] + [("pre", n) for n in (5, 7, 9)]
    for coin, sym in (("SOL", "SOLUSD"), ("BTC", "BTCUSD"), ("ETH", "ETHUSD")):
        bars = [b[:5] for b in candles(sym, "5m", 300, days)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        print("DATA %s %d" % (coin, len(bars)), flush=True)
        res = {}
        for mode, cap in rows:
            rs = [run(bars[k:], fund, mode, cap) for k in (0, 1, 2, 3)]
            avg = lambda key: sum(r[key] for r in rs) / len(rs)
            res[(mode, cap)] = {k: avg(k) for k in rs[0]}
            nets = [r["net"] for r in rs]
            print("ROW %s %s%d: net avg %.0f (%.0f..%.0f) | 2025 %.0f 2026 %.0f | TP %.0f stops %.0f | stop avg %.2f worst %.2f | fall %.0f | margin %.0f" % (
                coin, mode, cap, avg("net"), min(nets), max(nets), avg("y25"), avg("y26"), avg("tp"), avg("stops"), avg("avg_stop"), avg("worst_stop"), avg("fall"), avg("margin")), flush=True)
        f3 = res[("fixed", 3)]
        for mode in ("i", "ii"):
            for n in (5, 7, 9):
                r = res[(mode, n)]
                k = r["worst_stop"] / f3["worst_stop"] if f3["worst_stop"] else 1.0
                print("SCALED %s fixed3 x%.2f to %s%d worst stop: net %.0f (2025 %.0f, 2026 %.0f) vs staged %.0f (2025 %.0f, 2026 %.0f)" % (
                    coin, k, mode, n, f3["net"] * k, f3["y25"] * k, f3["y26"] * k, r["net"], r["y25"], r["y26"]), flush=True)


if __name__ == "__main__":
    main()

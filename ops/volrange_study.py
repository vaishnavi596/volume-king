"""25 Dec: range that follows the market's swing (owner 11:51: "read the market, shift the averages, widen or narrow the range").
Study only. Written before the run:
  ATR = 14-bar ATR of 4-hour bars, last COMPLETED 4-hour bar only (no look-ahead), in % of price.
  Range R = clamp(k * ATR%, 5, 25), k = 4, 7, 10 (10 % range is about 7 x a typical 4-hour ATR).
  Ladders: even8 = 8 averages evenly in R, stop R;  staged9 = start 3 in R (step R/3.5), when the last open one fills add 2 at the
           next steps and move the stop out 2 steps, up to 9, stop never past 35 %.
  Modes:   once  = R fixed at the first entry for the whole trade;
           reset = at each new 4-hour bar R is worked out again; averages not yet filled are spread again between the last fill and
                   the new stop (stop never pulled inside the price already reached).
  Size:    every trade is scaled so that a stop on the full ladder costs the same $46 (the 10 % / 8 averages Demo stop).
  Base:    fixed 10 %, even8, same $46 stop.   Random check: R drawn at random in 5-25 % at each entry (2 seeds), same ladders.
  Common:  10x, first order 10 : averages 7.5 x1.1 (before scaling), TP 1.6 % from the average, fees 0.05/0.02 %, funding,
           30 min wait after a stop, money topped up. Each row at start offsets 0-3 bars. 14 settings + 4 random rows.
  Pass:    choose the one setting with the best 2025 sum of the three coins; it passes only if in 2026 it is positive on all three
           coins and better than the base on each."""
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from metal_hedge_backtest import candles  # noqa: E402

TAKER, MAKER, LEV, BASE, AVG, MULT, TP, TARGET = 0.0005, 0.0002, 10.0, 10.0, 7.5, 1.1, 1.6, 46.0


def stop_cost(levels, stop):
    c = BASE * LEV * stop / 100
    for i, p in enumerate(levels):
        if p >= stop:
            break
        c += AVG * MULT ** i * LEV * (stop - p) / 100
    return c


class Side:
    def __init__(self, s, cfg, rnd):
        self.s, self.cfg, self.rnd = s, cfg, rnd
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = 0.0
        self.tp = 0
        self.sl = []
        self.tf = 0.0

    def rng(self, atr):
        k = self.cfg["k"]
        if k == "fixed":
            return 10.0
        if k == "rand":
            return self.rnd.uniform(5, 25)
        return min(25.0, max(5.0, k * atr))

    def layout(self, R, from_n=0):
        if self.cfg["lad"] == "even8":
            step = R / 8.5
            self.lv = self.lv[:from_n] + [step * (i + 1) for i in range(from_n, 8)]
            self.stop = R
        else:
            self.step = R / 3.5
            keep = self.lv[:from_n]
            n_total = max(3, from_n + (0 if from_n < 3 else (2 if from_n == len(self.lv) else len(self.lv) - from_n)))
            n_total = max(n_total, len(self.lv)) if from_n else 3
            last = keep[-1] if keep else 0.0
            self.lv = keep + [last + self.step * (j + 1) for j in range(n_total - from_n)]
            self.stop = min(35.0, max(R, self.lv[-1] + self.step / 2) if len(self.lv) > 3 else R)

    def open(self, px, atr):
        self.first, self.n, self.lv = px, 0, []
        R = self.rng(atr)
        self.layout(R)
        if self.cfg["lad"] == "even8":
            full_lv, full_stop = self.lv, self.stop
        else:
            st = R / 3.5
            full_lv = [st * (i + 1) for i in range(9)]
            full_stop = min(35.0, R + 6 * st)
        self.f = TARGET / stop_cost(full_lv, full_stop)
        self.q, self.cost = BASE * self.f * LEV / px, BASE * self.f * LEV
        fee = self.cost * TAKER
        self.booked -= fee
        self.tf = fee

    def px_at(self, pct):
        return self.first * (1 - self.sgn * pct / 100)

    def used(self, p):
        return (1 - p / self.first) * 100 if self.s == "L" else (p / self.first - 1) * 100

    def close(self, t, px, why):
        net = self.sgn * (px * self.q - self.cost) - px * self.q * TAKER
        self.booked += net
        if why == "tp":
            self.tp += 1
        else:
            self.sl.append(net - self.tf)
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = 0.0
        self.first = None

    def reset(self, atr, c):
        if not self.q or self.cfg["mode"] != "reset" or self.cfg["k"] in ("fixed", "rand"):
            return
        R = min(25.0, max(5.0, self.cfg["k"] * atr))
        reached = max(0.0, self.used(c))
        if self.cfg["lad"] == "even8":
            last = self.lv[self.n - 1] if self.n else 0.0
            left = 8 - self.n
            stop = max(R, last + 0.5, reached + 0.5)
            step = (stop - last) / (left + 0.5) if left else 0
            self.lv = self.lv[:self.n] + [last + step * (j + 1) for j in range(left)]
            self.stop = stop
        else:
            st = R / 3.5
            last = self.lv[self.n - 1] if self.n else 0.0
            left = len(self.lv) - self.n
            self.step = st
            self.lv = self.lv[:self.n] + [last + st * (j + 1) for j in range(left)]
            self.stop = min(35.0, max(self.lv[-1] + st / 2, reached + 0.5))

    def bar(self, t, h, l, c, atr):
        if not self.q:
            if t >= self.wait_until and atr:
                self.open(c, atr)
            return
        far = self.used(l if self.s == "L" else h)
        best = h if self.s == "L" else l
        for _ in range(30):
            if self.n < len(self.lv) and self.lv[self.n] < self.stop and far >= self.lv[self.n]:
                p = self.px_at(self.lv[self.n])
                m = AVG * MULT ** self.n * self.f
                self.q += m * LEV / p
                self.cost += m * LEV
                fee = m * LEV * MAKER
                self.booked -= fee
                self.tf += fee
                self.n += 1
                continue
            if self.cfg["lad"] == "staged9" and self.n == len(self.lv) and len(self.lv) < 9:
                last = self.lv[-1]
                self.lv += [last + self.step, last + 2 * self.step]
                self.stop = min(35.0, self.stop + 2 * self.step)
                continue
            break
        if far >= self.stop:
            self.close(t, self.px_at(self.stop), "stop")
            return
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def atr_series(bars):
    """ATR% of the last completed 4-hour bar, for each 5-minute bar."""
    out, cur, hist, prev_c, atr = [], None, [], None, None
    for t, o, h, l, c in bars:
        b = t // 14400
        if cur is None or b != cur[0]:
            if cur is not None:
                tr = max(cur[2] - cur[3], abs(cur[2] - prev_c) if prev_c else 0, abs(cur[3] - prev_c) if prev_c else 0)
                hist.append(tr / cur[4] * 100)
                hist = hist[-14:]
                prev_c = cur[4]
                atr = sum(hist) / len(hist) if len(hist) == 14 else None
            cur = [b, o, h, l, c]
        else:
            cur[2], cur[3], cur[4] = max(cur[2], h), min(cur[3], l), c
        out.append(atr)
    return out


def run(bars, atrs, fund, cfg, seed=0):
    rnd = random.Random(seed)
    sides = {"L": Side("L", cfg, rnd), "S": Side("S", cfg, rnd)}
    years, last_slot, last_4h, peak, worst = {}, None, None, 0.0, 0.0
    for (t, o, h, l, c), atr in zip(bars, atrs):
        y = years.setdefault(time.strftime("%Y", time.gmtime(t)), {"start": sum(s.booked for s in sides.values())})
        if t // 14400 != last_4h:
            last_4h = t // 14400
            if atr:
                for s in sides.values():
                    s.reset(atr, o)
        for s in sides.values():
            s.bar(t, h, l, c, atr)
        slot = t // 28800
        if slot != last_slot:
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
    sl = [x for s in sides.values() for x in s.sl]
    yr = lambda k: years.get(k, {}).get("end", 0) - years.get(k, {}).get("start", 0)
    return {"net": sum(s.booked for s in sides.values()), "y25": yr("2025"), "y26": yr("2026"), "tp": sum(s.tp for s in sides.values()),
            "stops": len(sl), "avg_stop": sum(sl) / len(sl) if sl else 0.0, "fall": worst}


def main():
    days = 730
    cfgs = [("base", {"k": "fixed", "lad": "even8", "mode": "once"})]
    for k in (4, 7, 10):
        for lad in ("even8", "staged9"):
            for mode in ("once", "reset"):
                cfgs.append(("k%d_%s_%s" % (k, lad, mode), {"k": k, "lad": lad, "mode": mode}))
    cfgs.append(("base_staged9", {"k": "fixed", "lad": "staged9", "mode": "once"}))
    rand = [("rand_%s_s%d" % (lad, sd), {"k": "rand", "lad": lad, "mode": "once"}, sd) for lad in ("even8", "staged9") for sd in (1, 2)]
    for coin, sym in (("SOL", "SOLUSD"), ("BTC", "BTCUSD"), ("ETH", "ETHUSD")):
        bars = [b[:5] for b in candles(sym, "5m", 300, days)]
        atrs = atr_series(bars)
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        typ = sorted(a for a in atrs if a)[len([a for a in atrs if a]) // 2]
        print("DATA %s %d median 4h ATR %.2f%%" % (coin, len(bars), typ), flush=True)
        for name, cfg, *sd in cfgs + rand:
            rs = [run(bars[k:], atrs[k:], fund, cfg, (sd[0] if sd else 0) * 10 + k) for k in (0, 1, 2, 3)]
            a = lambda key: sum(r[key] for r in rs) / len(rs)
            nets = [r["net"] for r in rs]
            print("ROW %s %s: net %.0f (%.0f..%.0f) | 2025 %.0f 2026 %.0f | TP %.0f stops %.0f stop avg %.1f | fall %.0f" % (
                coin, name, a("net"), min(nets), max(nets), a("y25"), a("y26"), a("tp"), a("stops"), a("avg_stop"), a("fall")), flush=True)


if __name__ == "__main__":
    main()

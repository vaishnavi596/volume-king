"""25 Dec entry-timing study (owner 10:58 "हाँ, ये परख चलाओ"). Delta India 5-minute prices, 2 years, SOL / BTC / ETH, 8-hourly
funding. Demo rules: 10x, $10 first, $7.5 x1.1 averages, 8 averages spread evenly in a 10 % range, TP 1.6 % from the average, stop
10 % from the first entry, real isolated liquidation (0.5 %), after a TP the side may open at the next bar, after a stop 30 min later.
Entry rules (fixed before the run): always (the Demo); stretch = LONG only when price is X % below its W-hour average, SHORT only
when X % above; with = the opposite (go with the move); random = same number of entries as a stretch rule, at random flat bars
(3 seeds). W = 12, 24, 72 h; X = 1, 2, 3, 4. Fees 0.05 % taker / 0.02 % maker (Delta's support page; GST not counted).
Fee mode "taker": entry and TP at taker, averages maker at a touch (as earlier studies). Fee mode "maker": entry, averages and TP
rest as limit orders, filled only when price trades through them (not at a touch), entry limit at the bar's close, cancelled after
3 bars (counted as missed); stop at taker. Read only, no key, no order."""
import json
import random
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

TAKER, MAKER, MAINT, LEV, BASE, AVG, MULT, NAVG, RNG, TP = 0.0005, 0.0002, 0.005, 10.0, 10.0, 7.5, 1.1, 8, 10.0, 1.6


class Side:
    def __init__(self, s, maker):
        self.s, self.maker = s, maker
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = self.fees = 0.0
        self.wins, self.losses = [], []
        self.tf = 0.0
        self.pending = None   # (limit price, bars left) for a maker entry
        self.opens = self.missed = 0

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def fee(self, x):
        self.booked -= x
        self.fees += x
        self.tf += x

    def open(self, px, maker):
        self.first, self.n = px, 0
        st = RNG / (NAVG + 0.5)
        self.levels = [px * (1 - self.sgn * st / 100) ** (i + 1) if self.s == "L" else px * (1 + st / 100) ** (i + 1) for i in range(NAVG)]
        self.q, self.cost, self.mg = BASE * LEV / px, BASE * LEV, BASE
        self.tf = 0.0
        self.fee(self.cost * (MAKER if maker else TAKER))
        self.opens += 1

    def close(self, t, px, why, maker=False):
        g = self.sgn * (px * self.q - self.cost)
        if why == "liq":
            net = -self.mg
        else:
            f = px * self.q * (MAKER if maker else TAKER)
            net = g - f
            self.fees += f
        self.booked += net
        full = net - self.tf
        (self.wins if why == "tp" else self.losses).append(full)
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None

    def liq_px(self):
        if self.s == "L":
            return (self.cost - self.mg) / (self.q * (1 - MAINT))
        return (self.cost + self.mg) / (self.q * (1 + MAINT))

    def bar(self, t, o, h, l, c, want):
        if not self.q:
            if self.pending:   # a resting maker entry
                lp, left = self.pending
                if (self.s == "L" and l < lp) or (self.s == "S" and h > lp):
                    self.pending = None
                    self.open(lp, True)
                else:
                    self.pending = (lp, left - 1) if left > 1 else None
                    if not self.pending:
                        self.missed += 1
                    return
            elif t >= self.wait_until and want:
                if self.maker:
                    self.pending = (c, 3)
                else:
                    self.open(c, False)
                return
            else:
                return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        through = (lambda p: worst < p) if self.s == "L" else (lambda p: worst > p)
        touch = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        sp = self.first * (1 - self.sgn * RNG / 100)
        for _ in range(12):
            lq = self.liq_px()
            lv = self.levels[self.n] if self.n < len(self.levels) else None
            if lv is not None and ((self.s == "L" and lv <= sp) or (self.s == "S" and lv >= sp)):
                lv = None
            c1 = [(lv, "avg")] if lv is not None and (through(lv) if self.maker else touch(lv)) else []
            c2 = [(p, k) for p, k in ((lq, "liq"), (sp, "stop")) if touch(p)]
            cands = c1 + c2
            if not cands:
                break
            p, k = max(cands, key=lambda x: x[0]) if self.s == "L" else min(cands, key=lambda x: x[0])
            if k == "avg":
                m = AVG * MULT ** self.n
                self.q += m * LEV / p
                self.cost += m * LEV
                self.mg += m
                self.fee(m * LEV * MAKER)
                self.n += 1
            else:
                self.close(t, p, k)
                return
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        hit = ((best > tpp) if self.s == "L" else (best < tpp)) if self.maker else ((best >= tpp) if self.s == "L" else (best <= tpp))
        if hit:
            self.close(t, tpp, "tp", self.maker)


def sma_dev(bars, hours):
    n = hours * 12
    out, s, q = [], 0.0, []
    for b in bars:
        q.append(b[4])
        s += b[4]
        if len(q) > n:
            s -= q.pop(0) if False else 0
        out.append(None)
    # rolling with prefix sums (fast)
    cs = [0.0]
    for b in bars:
        cs.append(cs[-1] + b[4])
    out = []
    for i, b in enumerate(bars):
        if i + 1 < n:
            out.append(None)
        else:
            m = (cs[i + 1] - cs[i + 1 - n]) / n
            out.append((b[4] / m - 1) * 100)
    return out


def run(bars, fund, rule, dev=None, x=0.0, maker=False, prob=None, seed=0):
    sides = {"L": Side("L", maker), "S": Side("S", maker)}
    rnd = random.Random(seed)
    peak = worst = most = 0.0
    years = {}
    last_slot = None
    flat_bars = 0
    for i, (t, o, h, l, c) in enumerate(bars):
        y = time.strftime("%Y", time.gmtime(t))
        yr = years.setdefault(y, {"start": sum(s.booked for s in sides.values())})
        d = dev[i] if dev else None
        for s in sides.values():
            if rule == "always":
                want = True
            elif rule == "random":
                want = rnd.random() < prob
            elif d is None:
                want = False
            elif rule == "stretch":
                want = d <= -x if s.s == "L" else d >= x
            else:   # with the move
                want = d >= x if s.s == "L" else d <= -x
            if not s.q and not s.pending and t >= s.wait_until:
                flat_bars += 1
            s.bar(t, o, h, l, c, want)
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
        eq = sum(s.booked + s.upnl(c) for s in sides.values())
        peak = max(peak, eq)
        worst = min(worst, eq - peak)
        most = max(most, sum(s.mg for s in sides.values()))
        yr["end"] = sum(s.booked for s in sides.values())
    W = [v for s in sides.values() for v in s.wins]
    L = [v for s in sides.values() for v in s.losses]
    aw = sum(W) / len(W) if W else 0.0
    al = sum(L) / len(L) if L else 0.0
    n = len(W) + len(L)
    net = sum(s.booked for s in sides.values())
    return {"rule": rule, "x": x, "maker": maker, "seed": seed, "net": round(net, 2), "trades": n, "per_trade": round(net / n, 3) if n else None,
            "years": {k: round(v["end"] - v["start"], 2) for k, v in sorted(years.items())},
            "win_pct": round(100.0 * len(W) / n, 1) if n else None, "need_pct": round(100.0 * -al / (aw - al), 1) if aw > 0 and al < 0 else None,
            "fall": round(worst, 2), "need": round(most - worst, 2), "fees": round(sum(s.fees for s in sides.values()), 2),
            "opens": sum(s.opens for s in sides.values()), "missed": sum(s.missed for s in sides.values()), "flat_bars": flat_bars}


def main():
    days = 730
    out = {}
    for coin, sym in (("SOL", "SOLUSD"), ("BTC", "BTCUSD"), ("ETH", "ETHUSD")):
        bars = candles(sym, "5m", 300, days)
        fund = {}
        for t, o, h, l, c in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((t // 28800) * 28800, c)
        print("DATA %s %d bars %s -> %s" % (coin, len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])), time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))), flush=True)
        rows = []
        for maker in (False, True):
            r = run(bars, fund, "always", maker=maker)
            r["w"] = 0
            rows.append(r)
        for w in (12, 24, 72):
            dev = sma_dev(bars, w)
            for x in (1.0, 2.0, 3.0, 4.0):
                for rule in ("stretch", "with"):
                    for maker in (False, True):
                        r = run(bars, fund, rule, dev, x, maker)
                        r["w"] = w
                        rows.append(r)
                        if rule == "stretch" and not maker:
                            prob = r["opens"] / max(1, r["flat_bars"])
                            for seed in (1, 2, 3):
                                rr = run(bars, fund, "random", prob=prob, seed=seed)
                                rr["w"], rr["x"] = w, x
                                rows.append(rr)
        for r in rows:
            print("ROW %s %s w%s x%s %s s%s: net %.2f %s | trades %d per %.3f | win%% %s need%% %s | fall %.2f need$ %.2f | fees %.2f | missed %d" % (
                coin, r["rule"], r["w"], r["x"], "maker" if r["maker"] else "taker", r["seed"], r["net"], r["years"], r["trades"], r["per_trade"] or 0,
                r["win_pct"], r["need_pct"], r["fall"], r["need"], r["fees"], r["missed"]), flush=True)
        out[coin] = rows
    json.dump(out, open("entry_study.json", "w"))


if __name__ == "__main__":
    main()

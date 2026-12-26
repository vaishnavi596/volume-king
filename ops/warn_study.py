"""26 Dec study 5: the 4+3 rule, 1 contract first and each average (SOL 1, BTC 0.001, ETH 0.04), 10x, TP 1.6 %, stop 25 %, with a
warning looked at on every 5-minute bar once the trade is 10 % or more against (only data known at that bar):
 W1: 4-hour trend against the side: last finished 4-hour close below (LONG) / above (SHORT) its 20-bar EMA and ADX(14) > 25.
 W2: the price breaks the low (LONG) / high (SHORT) of the 7 days before this bar.
 R1/R2: random warning, decided when a trade first reaches 10 %, given to the same share of trades as W1/W2 got.
Actions: flag (no change, only marked, to judge the warning), a = no more averages (stop stays 25 %), b15 / b20 = no more averages and
cut at 15 / 20 % from the first entry, c = cut at the warning. Same data, fees and funding as the other 26 Dec studies. Read only."""
import json
import random
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

FEE, MAKER, LEV, TP, STOP = 0.0005, 0.0002, 10.0, 1.6, 25.0
LV = [x for x in [1, 2, 3, 4] + [b + y for b in (5, 10, 15, 20, 25, 30) for y in (1.25, 2.5, 3.75)] if x < STOP]


def bars_c(side, h, l):
    return l if side.s == "L" else h


def yr(t):
    return time.strftime("%Y", time.gmtime(t))


def signals(bars):
    """per 5-minute bar: w1L, w1S (4-hour trend against LONG / SHORT), lo7, hi7 (7-day low / high before this bar)"""
    n = len(bars)
    w1L, w1S = [False] * n, [False] * n
    h4 = []   # finished 4-hour bars (o, h, l, c)
    cur, cur_slot = None, None
    ema = None
    k = 2 / 21
    tr_s = pdm_s = mdm_s = adx = None
    state = (False, False)
    for i, (t, o, h, l, c) in enumerate(bars):
        slot = t // 14400
        if cur_slot is not None and slot != cur_slot:
            ho, hh, hl, hc = cur
            if h4:
                po, ph, pl, pc = h4[-1]
                tr = max(hh - hl, abs(hh - pc), abs(hl - pc))
                up, dn = hh - ph, pl - hl
                pdm = up if up > dn and up > 0 else 0.0
                mdm = dn if dn > up and dn > 0 else 0.0
                if tr_s is None:
                    tr_s, pdm_s, mdm_s = tr, pdm, mdm
                else:
                    tr_s = tr_s - tr_s / 14 + tr
                    pdm_s = pdm_s - pdm_s / 14 + pdm
                    mdm_s = mdm_s - mdm_s / 14 + mdm
                pdi = 100 * pdm_s / tr_s if tr_s else 0
                mdi = 100 * mdm_s / tr_s if tr_s else 0
                dx = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0
                adx = dx if adx is None else (adx * 13 + dx) / 14
            h4.append(cur)
            ema = hc if ema is None else ema + k * (hc - ema)
            strong = adx is not None and adx > 25 and len(h4) > 30
            state = (strong and hc < ema, strong and hc > ema)
            cur = None
        if cur is None:
            cur, cur_slot = (o, h, l, c), slot
        else:
            cur = (cur[0], max(cur[1], h), min(cur[2], l), c)
        w1L[i], w1S[i] = state
    # 7-day rolling low / high of the bars before i (monotonic deques)
    from collections import deque
    W = 2016
    lo7, hi7 = [None] * n, [None] * n
    dl, dh = deque(), deque()
    for i in range(n):
        while dl and dl[0] < i - W:
            dl.popleft()
        while dh and dh[0] < i - W:
            dh.popleft()
        if i >= W:
            lo7[i] = bars[dl[0]][3]
            hi7[i] = bars[dh[0]][2]
        l, h = bars[i][3], bars[i][2]
        while dl and bars[dl[-1]][3] >= l:
            dl.pop()
        dl.append(i)
        while dh and bars[dh[-1]][2] <= h:
            dh.pop()
        dh.append(i)
    return w1L, w1S, lo7, hi7


class Side:
    def __init__(self, s, cv, warn, act, p, rng, hold_side="both", usd=None):
        self.s, self.cv, self.warn, self.act, self.p, self.rng = s, cv, warn, act, p, rng
        self.hold_side, self.usd = hold_side, usd
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = 0.0
        self.p0 = None
        self.wait = 0
        self.booked, self.fees = {}, {}
        self.out = []
        self.need = 0.0

    def add(self, d, y, v):
        d[y] = d.get(y, 0.0) + v

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def at(self, pct):
        return self.p0 * (1 - self.sgn * pct / 100)

    def used(self, px):
        return (1 - px / self.p0) * 100 if self.s == "L" else (px / self.p0 - 1) * 100

    def fill(self, t, px, rate):
        qty = self.usd / px if self.usd else self.cv
        self.q += qty
        self.cost += qty * px
        f = qty * px * rate
        self.add(self.fees, yr(t), f)
        self.add(self.booked, yr(t), -f)

    def open(self, t, px):
        self.p0, self.n, self.t0 = px, 0, t
        self.q = self.cost = 0.0
        self.fill(t, px, FEE)
        self.warned = False
        self.seen10 = False
        self.stop = STOP
        self.deep = 0.0
        self.wworst = 0.0
        self.t_w = None

    def close(self, t, px, why):
        y = yr(self.t0)
        g = self.sgn * (px * self.q - self.cost)
        f = px * self.q * FEE
        self.add(self.fees, yr(t), f)
        self.add(self.booked, yr(t), g - f)
        self.out.append({"y": y, "why": why, "net": g - f, "warned": self.warned, "ten": self.seen10, "deep": self.deep,
                         "days_w": (t - self.t_w) / 86400 if self.t_w else 0.0, "wworst": self.wworst, "side": self.s})
        self.wait = t + (0 if why == "tp" else 1800)
        self.q = self.cost = 0.0
        self.p0 = None

    def warn_now(self, i, h, l, sig):
        w1L, w1S, lo7, hi7 = sig
        if self.warn == "W1":
            return w1L[i] if self.s == "L" else w1S[i]
        if self.hold_side == "L" and self.s == "S":
            return False
        if self.warn in ("T10", "T15", "T20"):
            return self.used(bars_c(self, h, l)) >= int(self.warn[1:])
        if self.warn == "W2":
            if self.s == "L":
                return lo7[i] is not None and l < lo7[i]
            return hi7[i] is not None and h > hi7[i]
        return False

    def bar(self, i, t, o, h, l, c, sig):
        if not self.q:
            if t >= self.wait:
                self.open(t, o)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        hit = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        stop_avg = self.warned and self.act in ("a", "b15", "b20", "w", "w20", "h65")
        while not stop_avg and self.n < len(LV) and hit(self.at(LV[self.n])):
            self.fill(t, self.at(LV[self.n]), MAKER)
            self.n += 1
        self.deep = max(self.deep, min(self.used(worst), self.stop))
        sp = self.at(self.stop)
        self.need = max(self.need, self.cost / LEV + max(0.0, -self.upnl(sp if hit(sp) else worst)))
        if hit(sp):
            self.close(t, sp, "stop" if self.stop == STOP else ("hold65" if self.stop == 65.0 else "cut"))
            return
        if self.warned:
            self.wworst = min(self.wworst, self.upnl(worst))
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")
            return
        if self.warned and self.act == "w20" and self.wworst < 0 and self.upnl(c) >= 0.2 * self.wworst:
            self.close(t, c, "rec")
            return
        if self.used(c) >= 10 and not self.warned:
            first10 = not self.seen10
            self.seen10 = True
            w = self.warn_now(i, h, l, sig) if self.warn in ("W1", "W2", "T10", "T15", "T20") else (first10 and self.warn in ("R1", "R2") and self.rng.random() < self.p)
            if w:
                self.warned = True
                self.t_w = t
                self.wworst = self.upnl(c)
                if self.act in ("w", "w20"):
                    self.stop = 1e9
                elif self.act == "h65":
                    self.stop = 65.0
                if self.act == "b15":
                    self.stop = 15.0
                elif self.act == "b20":
                    self.stop = 20.0
                elif self.act == "c":
                    self.close(t, c, "cut")
                    return
                if self.used(c) >= self.stop:
                    self.close(t, c, "cut")
        elif self.used(c) >= 10:
            self.seen10 = True


def run(bars, fund, sig, cv, warn, act, p=0.0, seed=1, hold_side="both", usd=None):
    rng = random.Random(seed)
    sides = [Side(s, cv, warn, act, p, rng, hold_side, usd) for s in ("L", "S")]
    last = None
    for i, (t, o, h, l, c) in enumerate(bars):
        for s in sides:
            s.bar(i, t, o, h, l, c, sig)
        slot = t // 28800
        if slot != last:
            last = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for s in sides:
                    if s.q:
                        s.add(s.booked, yr(t), -s.q * c * fr / 100 * s.sgn)
    lc = bars[-1][4]
    tr = [x for s in sides for x in s.out]
    still = [{"side": s.s, "open_loss": round(s.upnl(lc), 2), "days_w": round((bars[-1][0] - s.t_w) / 86400, 1) if s.t_w else None,
              "wworst": round(s.wworst, 2), "warned": s.warned} for s in sides if s.q]
    res = {"open_now": round(sum(s.upnl(lc) for s in sides), 2), "need": round(max(s.need for s in sides), 2), "y": {}, "still": still}
    for y in ("2025", "2026"):
        ty = [x for x in tr if x["y"] == y]
        wv = [x for x in ty if x["warned"]]
        nw = [x for x in ty if x["ten"] and not x["warned"]]
        res["y"][y] = {"net": round(sum(s.booked.get(y, 0) for s in sides) + (res["open_now"] if y == "2026" else 0), 2),
                       "fees": round(sum(s.fees.get(y, 0) for s in sides), 2),
                       "tp": sum(1 for x in ty if x["why"] == "tp"), "stops": sum(1 for x in ty if x["why"] == "stop"),
                       "cuts": sum(1 for x in ty if x["why"] == "cut"), "worst": round(min([x["net"] for x in ty] or [0]), 2),
                       "ten": sum(1 for x in ty if x["ten"]),
                       "warned": len(wv), "warned_tp": sum(1 for x in wv if x["why"] == "tp"), "warned_25": sum(1 for x in wv if x["deep"] >= 24.99),
                       "nowarn10": len(nw), "nowarn10_tp": sum(1 for x in nw if x["why"] == "tp"), "nowarn10_25": sum(1 for x in nw if x["deep"] >= 24.99),
                       "rec": sum(1 for x in ty if x["why"] == "rec"),
                       "w_days_max": round(max([x["days_w"] for x in wv] or [0]), 1),
                       "w_days_avg": round(sum(x["days_w"] for x in wv) / len(wv), 1) if wv else 0.0,
                       "w_worst_open": round(min([x["wworst"] for x in wv] or [0]), 2),
                       "trades": len(ty), "hold65": sum(1 for x in ty if x["why"] == "hold65"),
                       "w_days_med": round(sorted(x["days_w"] for x in wv)[len(wv) // 2], 1) if wv else 0.0,
                       "w_by_side": {sd: {"n": sum(1 for x in wv if x.get("side") == sd), "tp": sum(1 for x in wv if x.get("side") == sd and x["why"] == "tp"),
                                          "h65": sum(1 for x in wv if x.get("side") == sd and x["why"] == "hold65")} for sd in ("L", "S")}}
    return res


def line(coin, tag, r):
    s = []
    for y in ("2025", "2026"):
        v = r["y"][y]
        s.append("%s %.0f (tp %d stop %d cut %d worst %.0f fee %.0f | 10%%: %d, warned %d -> tp %d / 25%% %d; not warned %d -> tp %d / 25%% %d)" % (
            y, v["net"], v["tp"], v["stops"], v["cuts"], v["worst"], v["fees"], v["ten"], v["warned"], v["warned_tp"], v["warned_25"],
            v["nowarn10"], v["nowarn10_tp"], v["nowarn10_25"]))
    hold = " ".join("%s: rec %d, held after warning avg %.1f max %.1f days, worst open %.0f" % (y, r["y"][y]["rec"], r["y"][y]["w_days_avg"], r["y"][y]["w_days_max"], r["y"][y]["w_worst_open"]) for y in ("2025", "2026"))
    print("ROW %s %s: %s | need %.0f | %s | still open %s" % (coin, tag, " || ".join(s), r["need"], hold, r["still"]), flush=True)


def hold_line(coin, tag, r):
    s = []
    for y in ("2025", "2026"):
        v = r["y"][y]
        s.append("%s net %.0f trades %d tp %d stop25 %d hold65 %d worst %.0f | held %d (L %d tp %d 65%% %d, S %d tp %d 65%% %d) wait med %.1f max %.1f d, worst open %.0f" % (
            y, v["net"], v["trades"], v["tp"], v["stops"], v["hold65"], v["worst"], v["warned"], v["w_by_side"]["L"]["n"], v["w_by_side"]["L"]["tp"], v["w_by_side"]["L"]["h65"],
            v["w_by_side"]["S"]["n"], v["w_by_side"]["S"]["tp"], v["w_by_side"]["S"]["h65"], v["w_days_med"], v["w_days_max"], v["w_worst_open"]))
    print("HOLD %s %s: %s || need %.0f | open now %s" % (coin, tag, " || ".join(s), r["need"], r["still"]), flush=True)


def main_hold():
    days = 730
    for coin, sym, cv in (("SOL", "SOLUSD", 1.0), ("BTC", "BTCUSD", 0.001), ("ETH", "ETHUSD", 0.04)):
        bars = [b[:5] for b in candles(sym, "5m", 300, days)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        sig = signals(bars)
        print("DATA %s %d" % (coin, len(bars)), flush=True)
        for size, usd in (("1 contract", None), ("$60 each", 60.0)):
            hold_line(coin, size + " base 25%", run(bars, fund, sig, cv, "none", "flag", usd=usd))
            for w in ("T10", "T20", "W2"):
                for hs in ("both", "L"):
                    hold_line(coin, "%s hold at %s, %s" % (size, w, "LONG+SHORT" if hs == "both" else "LONG only"),
                              run(bars, fund, sig, cv, w, "h65", hold_side=hs, usd=usd))


def main():
    days = 730
    out = {}
    for coin, sym, cv in (("SOL", "SOLUSD", 1.0), ("BTC", "BTCUSD", 0.001), ("ETH", "ETHUSD", 0.04)):
        bars = [b[:5] for b in candles(sym, "5m", 300, days)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        sig = signals(bars)
        print("DATA %s %d" % (coin, len(bars)), flush=True)
        base = run(bars, fund, sig, cv, "none", "flag")
        line(coin, "base", base)
        out[coin + " base"] = base
        for w in ("W1", "W2"):
            fl = run(bars, fund, sig, cv, w, "flag")
            line(coin, w + " flag", fl)
            ten = sum(fl["y"][y]["ten"] for y in ("2025", "2026"))
            p = sum(fl["y"][y]["warned"] for y in ("2025", "2026")) / ten if ten else 0.0
            print("RATE %s %s: warned share of 10%% trades %.2f" % (coin, w, p), flush=True)
            for act in ("a", "b15", "b20", "c", "w", "w20"):
                r = run(bars, fund, sig, cv, w, act)
                line(coin, "%s %s" % (w, act), r)
                out["%s %s %s" % (coin, w, act)] = r
                rr = [run(bars, fund, sig, cv, "R" + w[1], act, p, seed) for seed in (1, 2, 3)]
                avg = {y: sum(x["y"][y]["net"] for x in rr) / 3 for y in ("2025", "2026")}
                print("RAND %s %s %s (p %.2f, 3 seeds): 2025 %.0f 2026 %.0f" % (coin, w, act, p, avg["2025"], avg["2026"]), flush=True)
        for w in ("T10", "T15"):
            for act in ("w", "w20"):
                r = run(bars, fund, sig, cv, w, act)
                line(coin, "%s %s" % (w, act), r)
                out["%s %s %s" % (coin, w, act)] = r
    json.dump(out, open("range_lev_study.json", "w"), indent=1)


if __name__ == "__main__":
    main_hold() if "hold" in sys.argv else main()

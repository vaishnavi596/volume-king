"""24 Dec study (owner: range 5-35 % as an option, later maybe automatic). SOL 5-minute Delta India prices, both sides at once, fees
(0.05 % taker, 0.02 % maker averages) and 8-hourly funding, 15x, first $15, averages $11 x1.1 spread evenly in the range, TP 1.6 %
from the average, stop -range % from the first entry, waits 15 min after a TP and 30 min after a stop. Spare money is added as
margin so the stop always comes before liquidation (as the Demo does from B678); money needed = the most locked at once (order
margins or the margin the position must hold at its stop, whichever is larger, both sides) + the worst fall of both sides together.
Modes: fixed 5..35 %; "entry": the range is chosen at each entry from the last 24 h (2 x the 24 h high-low %, 5..35); "widen":
starts at 10 % and moves the stop out by 10 points (up to 35) each time 80 % of the range is used - the trap the owner should see.
Also GOLD rows for the settings on the paper page. Read only, no key, no order."""
import json
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles, run as metal_run  # noqa: E402

FEE, MAKER, MAINT = 0.0005, 0.0002, 0.005


class Side:
    def __init__(self, s, lev, mode, fixed):
        self.s, self.lev, self.mode, self.fixed = s, lev, mode, fixed
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.filled = 0
        self.rng = fixed
        self.wait_until = 0
        self.booked = 0.0
        self.tp = self.stops = self.widen = 0
        self.max_loss = 0.0

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def stop_px(self):
        return self.first * (1 - self.sgn * self.rng / 100)

    def locked(self):
        if not self.q:
            return 0.0
        sp = self.stop_px()
        hold = abs(self.cost / self.q - sp) * self.q + (MAINT + 0.01) * self.q * sp
        return max(self.mg, hold)

    def open(self, t, px, rng):
        self.first, self.filled, self.rng = px, 0, rng
        self.step = rng / 10.5
        self.q, self.cost, self.mg = 15.0 * self.lev / px, 15.0 * self.lev, 15.0
        self.booked -= self.cost * FEE

    def close(self, t, px, why):
        g = self.sgn * (px * self.q - self.cost)
        self.booked += g - px * self.q * FEE
        self.max_loss = min(self.max_loss, g)
        if why == "tp":
            self.tp += 1
        else:
            self.stops += 1
        self.wait_until = t + (900 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None

    def bar(self, t, o, h, l, c, vol24):
        if not self.q:
            if t >= self.wait_until:
                rng = self.fixed
                if self.mode == "entry":
                    rng = max(5.0, min(35.0, round(2 * vol24 / 5) * 5)) if vol24 else 10.0
                elif self.mode == "widen":
                    rng = 10.0
                self.open(t, o, rng)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        while self.filled < 10:
            lp = self.first * (1 - self.sgn * self.step / 100) ** (self.filled + 1) if self.s == "L" else self.first * (1 + self.step / 100) ** (self.filled + 1)
            sp = self.stop_px()
            if not ((worst <= lp) if self.s == "L" else (worst >= lp)) or ((self.s == "L" and lp <= sp) or (self.s == "S" and lp >= sp)):
                break
            m = 11.0 * 1.1 ** self.filled
            self.q += m * self.lev / lp
            self.cost += m * self.lev
            self.mg += m
            self.booked -= m * self.lev * MAKER
            self.filled += 1
        if self.mode == "widen" and self.rng < 35:
            used = (1 - worst / self.first) * 100 if self.s == "L" else (worst / self.first - 1) * 100
            if used >= 0.8 * self.rng:
                self.rng = min(35.0, self.rng + 10)   # the stop moves out; the averages already filled stay, the rest keep their spacing
                self.widen += 1
        sp = self.stop_px()
        if (self.s == "L" and worst <= sp) or (self.s == "S" and worst >= sp):
            self.close(t, sp, "stop")
            return
        tpp = (self.cost / self.q) * (1 + self.sgn * 0.016)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def vols(bars):
    """24 h high-low % before each bar, from hourly buckets (cheap)"""
    hb = {}
    for t, o, h, l, c in bars:
        k = t // 3600
        a = hb.get(k)
        hb[k] = (max(a[0], h), min(a[1], l)) if a else (h, l)
    out = []
    for t, o, h, l, c in bars:
        k = t // 3600
        xs = [hb[j] for j in range(k - 24, k) if j in hb]
        out.append((max(x[0] for x in xs) / min(x[1] for x in xs) - 1) * 100 if len(xs) >= 20 else None)
    return out


def run(bars, fund, mode, fixed, lev=15, vl=None):
    sides = {"L": Side("L", lev, mode, fixed), "S": Side("S", lev, mode, fixed)}
    peak = worst = most = 0.0
    years = {}
    last_slot = None
    for i, (t, o, h, l, c) in enumerate(bars):
        vol24 = vl[i] if vl else None
        y = time.strftime("%Y", time.gmtime(t))
        yr = years.setdefault(y, {"start": sum(x.booked for x in sides.values())})
        for s in sides.values():
            s.bar(t, o, h, l, c, vol24)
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
    return {"mode": mode, "fixed": fixed, "lev": lev, "net": round(sum(s.booked for s in sides.values()), 2),
            "tp": sum(s.tp for s in sides.values()), "stops": sum(s.stops for s in sides.values()), "widenings": sum(s.widen for s in sides.values()),
            "worst_trade": round(min(s.max_loss for s in sides.values()), 2), "worst_fall_both": round(worst, 2), "most_locked": round(most, 2),
            "money_needed": round(most - worst, 2), "years": {y: round(v["end"] - v["start"], 2) for y, v in sorted(years.items())}}


def main():
    days = 730
    out = {}
    bars = candles("SOLUSD", "5m", 300, days)
    print("DATA SOLUSD 5m %d bars %s -> %s" % (len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])), time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))))
    fund = {}
    for t, o, h, l, c in candles("FUNDING:SOLUSD", "1h", 3600, days):
        fund.setdefault((t // 28800) * 28800, c)
    rows = []
    vl = vols(bars)
    for fx in (5, 10, 15, 20, 25, 30, 35):
        rows.append(run(bars, fund, "fixed", float(fx)))
    rows.append(run(bars, fund, "entry", 0.0, vl=vl))
    rows.append(run(bars, fund, "widen", 10.0))
    for r in rows:
        print("SOL %s %s: net $%.2f TP %d stops %d widen %d worst trade $%.2f worst fall both $%.2f most locked $%.2f need $%.2f years %s" % (
            r["mode"], r["fixed"], r["net"], r["tp"], r["stops"], r["widenings"], r["worst_trade"], r["worst_fall_both"], r["most_locked"], r["money_needed"], r["years"]))
    out["sol_range"] = rows
    gb = candles("XAUTUSD", "5m", 300, days)
    gf = {}
    for t, o, h, l, c in candles("FUNDING:XAUTUSD", "1h", 3600, days):
        gf.setdefault((t // 28800) * 28800, c)
    g = []
    for lev, rng, n, tp in ((15, 15, 10, 1.6), (15, 10, 10, 1.6), (10, 15, 10, 1.6), (5, 30, 10, 1.6), (15, 15, 10, 1.0), (15, 5, 10, 0.5), (15, 3, 5, 0.3)):
        r = metal_run(gb, gf, lev, rng, n, tp)
        g.append(r)
        print("GOLD %dx %d%% %davg TP%.1f: net $%.2f TP %d stop %d liq %d %.1fh/trade gross %.2f fees %.2f worst %.2f need %.2f" % (
            lev, rng, n, tp, r["net"], r["tp"], r["stops"], r["liqs"], r["hours_per_trade"] or 0, r["gross"], r["fees"], r["worst_fall_both"], r["money_needed"]))
    out["gold_rows"] = g
    json.dump(out, open("range_study.json", "w"), indent=1)


if __name__ == "__main__":
    main()

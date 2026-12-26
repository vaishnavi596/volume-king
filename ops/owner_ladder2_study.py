"""26 Dec study 2 (owner 11:00 IST): first order $4 at 10x; averages: 4 by 5 % against (at 1, 2, 3, 4 %), then 3 more in every further
5 % band (at +1.25, +2.5, +3.75 % inside it): 10 % = 7, 15 % = 10, 20 % = 13, 25 % = 16, 30 % = 19, 35 % = 22. No stop: the trade is held
until its TP (1.6 % from the average), spare money is always added so nothing is liquidated, and the money that needs is measured.
A: averages $3 growing x1.1; B: equal $3 averages. Yardsticks: the same with a stop at 35 % from the first entry, and fixed 10 % with
8 averages ($4, $3 x1.1, stop 10 %). Same data, fees and funding as the 25 Dec studies: Delta India 5-minute prices, 2 years, both
sides at once, taker 0.05 %, maker 0.02 % on averages, 8-hourly funding, 30 min pause after a stop. Read only, no key, no order."""
import json
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

FEE, MAKER, LEV, BASE, TP = 0.0005, 0.0002, 10.0, 4.0, 1.6
OWNER = [1, 2, 3, 4] + [b + x for b in (5, 10, 15, 20, 25, 30) for x in (1.25, 2.5, 3.75)]
STEPS = [5, 10, 15, 20, 25, 30, 35, 40, 50, 60]


def sizes(n, mult):
    return [3.0 * mult ** i for i in range(n)]


VARIANTS = {
    "A_hold": (OWNER, sizes(22, 1.1), None),
    "B_hold": (OWNER, sizes(22, 1.0), None),
    "A_stop35": (OWNER, sizes(22, 1.1), 35.0),
    "B_stop35": (OWNER, sizes(22, 1.0), 35.0),
    "fixed10_8": ([10.0 / 8.5 * (i + 1) for i in range(8)], sizes(8, 1.1), 10.0),
}


def yr(t):
    return time.strftime("%Y", time.gmtime(t))


class Side:
    def __init__(self, s, lv, sz, stop):
        self.s, self.lv, self.sz, self.stop = s, lv, sz, stop
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = 0.0
        self.trades = []

    def at(self, pct):
        return self.first * (1 - self.sgn * pct / 100)

    def used(self, px):
        return (1 - px / self.first) * 100 if self.s == "L" else (px / self.first - 1) * 100

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def need(self, px):
        return self.mg + max(0.0, -self.upnl(px)) if self.q else 0.0

    def open(self, t, px):
        self.first, self.t0, self.n = px, t, 0
        self.q, self.cost, self.mg = BASE * LEV / px, BASE * LEV, BASE
        self.booked -= self.cost * FEE
        self.deep = self.worst = self.most = 0.0
        self.hit_at = {}

    def mark(self, t, d):
        self.deep = max(self.deep, d)
        for k in STEPS:
            if d >= k and k not in self.hit_at:
                self.hit_at[k] = t

    def close(self, t, px, why):
        net = self.sgn * (px * self.q - self.cost) - px * self.q * FEE
        self.booked += net
        self.trades.append({"y": yr(self.t0), "why": why, "net": round(net, 2), "days": round((t - self.t0) / 86400, 2),
                            "deep": round(self.deep, 2), "worst": round(self.worst, 2), "most": round(self.most, 2), "n": self.n,
                            "side": self.s, "t0": self.t0, "t_end": t, "t35": self.hit_at.get(35), "t40": self.hit_at.get(40)})
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait_until:
                self.open(t, o)
            return
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        hit = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        while True:
            lvp = self.at(self.lv[self.n]) if self.n < len(self.lv) else None
            sp = self.at(self.stop) if self.stop else None
            if lvp is not None and sp is not None and self.lv[self.n] >= self.stop:
                lvp = None
            if lvp is not None and hit(lvp) and not (sp is not None and hit(sp) and self.used(sp) < self.used(lvp)):
                m = self.sz[self.n]
                self.q += m * LEV / lvp
                self.cost += m * LEV
                self.mg += m
                self.booked -= m * LEV * MAKER
                self.n += 1
                continue
            if sp is not None and hit(sp):
                self.mark(t, self.stop)
                self.worst = min(self.worst, self.upnl(sp))
                self.most = max(self.most, self.need(sp))
                self.close(t, sp, "stop")
                return
            break
        self.mark(t, self.used(worst))
        self.worst = min(self.worst, self.upnl(worst))
        self.most = max(self.most, self.need(worst))
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def run(bars, fund, name):
    lv, sz, stop = VARIANTS[name]
    sides = {s: Side(s, lv, sz, stop) for s in ("L", "S")}
    years, last_slot, most_both, peak, fall = {}, None, 0.0, 0.0, 0.0
    for t, o, h, l, c in bars:
        y = yr(t)
        ys = years.setdefault(y, {"start": sum(x.booked + x.upnl(c) for x in sides.values())})
        for s in sides.values():
            s.bar(t, o, h, l, c)
        slot = t // 28800
        if slot != last_slot:
            last_slot = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for s in sides.values():
                    if s.q:
                        s.booked -= s.q * c * fr / 100 * s.sgn
        eq = sum(s.booked + s.upnl(c) for s in sides.values())
        peak, fall = max(peak, eq), min(fall, eq - max(peak, eq))
        most_both = max(most_both, sum(s.need(l if s.s == "L" else h) for s in sides.values()))
        ys["end"] = eq
    last_t, last_c = bars[-1][0], bars[-1][4]
    tr = [x for s in sides.values() for x in s.trades]
    for s in sides.values():
        if s.q:
            tr.append({"y": yr(s.t0), "why": "open", "net": round(s.upnl(last_c), 2), "days": round((last_t - s.t0) / 86400, 2),
                       "deep": round(s.deep, 2), "worst": round(s.worst, 2), "most": round(s.most, 2), "n": s.n, "side": s.s,
                       "t0": s.t0, "t_end": None, "t35": s.hit_at.get(35), "t40": s.hit_at.get(40)})
    out = {"name": name, "net": round(sum(s.booked + s.upnl(last_c) for s in sides.values()), 2), "most_both": round(most_both, 2),
           "fall": round(fall, 2), "years": {}}
    for y in sorted(years):
        ty = [x for x in tr if x["y"] == y]
        st = []
        for k in STEPS + [99]:
            pas = [x for x in ty if x["deep"] >= (k if k != 99 else 35.0001)]
            st.append({"step": k, "passed": len(pas), "tp": sum(1 for x in pas if x["why"] == "tp"),
                       "stop": sum(1 for x in pas if x["why"] == "stop"), "open": sum(1 for x in pas if x["why"] == "open")})
        per_side = {sd: [{"step": k, "passed": sum(1 for x in ty if x["side"] == sd and x["deep"] >= k),
                          "tp": sum(1 for x in ty if x["side"] == sd and x["deep"] >= k and x["why"] == "tp")} for k in STEPS] for sd in ("L", "S")}
        hit35 = [{"side": x["side"], "open": time.strftime("%Y-%m-%d", time.gmtime(x["t0"])),
                  "days_to_35": round((x["t35"] - x["t0"]) / 86400, 1),
                  "days_to_40": round((x["t40"] - x["t0"]) / 86400, 1) if x.get("t40") else None,
                  "back": time.strftime("%Y-%m-%d", time.gmtime(x["t_end"])) if x["t_end"] and x["why"] == "tp" else x["why"],
                  "deepest": x["deep"], "days": x["days"]} for x in ty if x.get("t35")]
        out["years"][y] = {"per_side": per_side, "hit35": hit35, "net": round(years[y]["end"] - years[y]["start"], 2), "trades": len(ty), "tp": sum(1 for x in ty if x["why"] == "tp"),
                           "stops": sum(1 for x in ty if x["why"] == "stop"), "open": sum(1 for x in ty if x["why"] == "open"),
                           "days_max": max([x["days"] for x in ty] or [0]), "worst": min([x["worst"] for x in ty] or [0]),
                           "most_side": max([x["most"] for x in ty] or [0]), "deep_max": max([x["deep"] for x in ty] or [0]),
                           "past35": [x for x in ty if x["deep"] > 35], "steps": st}
    out["still_open"] = [x for x in tr if x["why"] == "open"]
    return out


def main():
    # check of the coordinator's sums: LONG held to 35 % against, all 22 averages filled
    for name in ("A_hold", "B_hold"):
        lv, sz, _ = VARIANTS[name]
        q = BASE * LEV / 1.0 + sum(m * LEV / (1 - p / 100) for p, m in zip(lv, sz))
        cost = BASE * LEV + sum(m * LEV for m in sz)
        loss = q * 0.65 - cost
        print("CHECK %s at 35%%: margin %.1f open loss %.1f needed %.1f" % (name, cost / LEV, loss, cost / LEV - loss), flush=True)
    days = 730
    out = {}
    for coin, sym in (("SOL", "SOLUSD"), ("BTC", "BTCUSD"), ("ETH", "ETHUSD")):
        bars = [b[:5] for b in candles(sym, "5m", 300, days)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        print("DATA %s %d %s -> %s" % (coin, len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])), time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))), flush=True)
        for th in (5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 50.0, 60.0):
            moves, ext, ext_t, dirn = [], bars[0][4], bars[0][0], 0
            hi, hi_t, lo, lo_t = bars[0][2], bars[0][0], bars[0][3], bars[0][0]
            for t, o, h, l, c in bars:
                if h > hi: hi, hi_t = h, t
                if l < lo: lo, lo_t = l, t
                if dirn >= 0 and l <= hi * (1 - th / 100):
                    moves.append(("fall", time.strftime("%Y-%m-%d", time.gmtime(hi_t)), time.strftime("%Y-%m-%d", time.gmtime(t)), round((t - hi_t) / 86400, 1), round(hi, 4)))
                    dirn, lo, lo_t = -1, l, t
                elif dirn <= 0 and h >= lo * (1 + th / 100):
                    moves.append(("rise", time.strftime("%Y-%m-%d", time.gmtime(lo_t)), time.strftime("%Y-%m-%d", time.gmtime(t)), round((t - lo_t) / 86400, 1), round(lo, 4)))
                    dirn, hi, hi_t = 1, h, t
            fl = [m for m in moves if m[0] == "fall"]
            rs = [m for m in moves if m[0] == "rise"]
            byy = lambda ms, y: sum(1 for m in ms if m[2][:4] == y)
            print("MARKET %s %.0f%%: falls %d (2025 %d, 2026 %d) rises %d (2025 %d, 2026 %d)%s" % (coin, th, len(fl), byy(fl, "2025"), byy(fl, "2026"),
                  len(rs), byy(rs, "2025"), byy(rs, "2026"), (" | " + str(moves)) if th >= 35 else ""), flush=True)
        for name in VARIANTS:
            r = run(bars, fund, name)
            print("ROW %s %s: net %.0f | both sides money %.0f | fall %.0f" % (coin, name, r["net"], r["most_both"], r["fall"]), flush=True)
            for y, v in r["years"].items():
                print("YEAR %s %s %s: net %.0f trades %d tp %d stops %d open %d | days max %.1f | worst open %.0f | money one side %.0f | deepest %.1f%%" % (
                    coin, name, y, v["net"], v["trades"], v["tp"], v["stops"], v["open"], v["days_max"], v["worst"], v["most_side"], v["deep_max"]), flush=True)
                print("STEPS %s %s %s: %s" % (coin, name, y, " | ".join("%s%% %d->tp%d stop%d open%d" % (x["step"] if x["step"] != 99 else ">35", x["passed"], x["tp"], x["stop"], x["open"]) for x in v["steps"])), flush=True)
                print("SIDES %s %s %s: %s" % (coin, name, y, " || ".join(sd + " " + " ".join("%d%%:%d/%d" % (x["step"], x["passed"], x["tp"]) for x in v["per_side"][sd]) for sd in ("L", "S"))), flush=True)
                for h in v["hit35"]:
                    print("HIT35 %s %s %s: %s" % (coin, name, y, h), flush=True)
                if False and v["past35"]:
                    print("PAST35 %s %s %s: %s" % (coin, name, y, v["past35"]), flush=True)
            print("OPEN %s %s: %s" % (coin, name, r["still_open"]), flush=True)
            out["%s %s" % (coin, name)] = r
    json.dump(out, open("range_lev_study.json", "w"), indent=1)


if __name__ == "__main__":
    main()

"""26 Dec study 7 (owner 12:06: one crypto hedge policy, numbers first). The 4+3 rule (4 averages by 5 % against, then 3 more in
every further 5 %), equal dollar orders at today's sizes (SOL $60, BTC $50, ETH $32), 10x, both sides at once, Delta India 5-minute
prices, 2 years, fees 0.05 % taker / 0.02 % maker, 8-hourly funding, 30 min pause after a stop. Grid: target flat 1.0/1.3/1.6/2.0 %
or per step (falling ladders, by how many averages are filled), stop 15-35 %, first-four spacing S1 (1,2,3,4), S2 (1.25,2.5,3.75,5),
S3 (1.5,3,4,5), warning off / W2 (averages stop at 10 %+ against when the 7-day low/high breaks). Pass 1 = one start time; pass 2 = the
best cells and their neighbours at 3 start times (0, 15, 35 minutes later) plus x1.1 sizes. Read only, no key, no order.
Usage: python ops/policy_study.py SOL"""
import json
import sys
import time
from collections import deque

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

FEE, MAKER, LEV = 0.0005, 0.0002, 10.0
SPACING = {"S1": [1, 2, 3, 4], "S2": [1.25, 2.5, 3.75, 5.0], "S3": [1.5, 3, 4, 5]}
BANDS = [b + x for b in (5, 10, 15, 20, 25, 30) for x in (1.25, 2.5, 3.75)]
# per step targets: index by filled averages: <=4, <=7, <=10, <=13, more
TARGETS = {"f1.0": [1.0] * 5, "f1.3": [1.3] * 5, "f1.6": [1.6] * 5, "f2.0": [2.0] * 5,
           "L1": [1.6, 1.3, 1.0, 0.8, 0.6], "L2": [2.0, 1.6, 1.3, 1.0, 0.8], "L3": [1.3, 1.0, 0.8, 0.6, 0.5]}
STOPS = [15, 20, 25, 30, 35]
COINS = {"SOL": ("SOLUSD", 60.0), "BTC": ("BTCUSD", 50.0), "ETH": ("ETHUSD", 32.0)}


def yr(t):
    return time.strftime("%Y", time.gmtime(t))


def ym(t):
    return time.strftime("%Y-%m", time.gmtime(t))


def tstep(n):
    return 0 if n <= 4 else 1 if n <= 7 else 2 if n <= 10 else 3 if n <= 13 else 4


def week_lohi(bars):
    W = 2016
    n = len(bars)
    lo7, hi7 = [None] * n, [None] * n
    dl, dh = deque(), deque()
    for i in range(n):
        while dl and dl[0] < i - W:
            dl.popleft()
        while dh and dh[0] < i - W:
            dh.popleft()
        if i >= W:
            lo7[i], hi7[i] = bars[dl[0]][3], bars[dh[0]][2]
        while dl and bars[dl[-1]][3] >= bars[i][3]:
            dl.pop()
        dl.append(i)
        while dh and bars[dh[-1]][2] <= bars[i][2]:
            dh.pop()
        dh.append(i)
    return lo7, hi7


def run(bars, fund, lohi, usd, tgt, stop, sp, warn, mult=1.0, slip_stop=0.0, rng=None, delay_max=0):
    lv = [x for x in SPACING[sp] + BANDS if x < stop]
    lo7, hi7 = lohi
    sides = []
    for s in ("L", "S"):
        sides.append({"s": s, "g": 1 if s == "L" else -1, "q": 0.0, "cost": 0.0, "p0": None, "wait": 0, "n": 0, "frozen": False,
                      "need": 0.0})
    booked, month, trades = {}, {}, []

    def add(d, k, v):
        d[k] = d.get(k, 0.0) + v

    last = None
    for i, (t, o, h, l, c) in enumerate(bars):
        for S in sides:
            g = S["g"]
            if not S["q"]:
                if t >= S["wait"]:
                    S["p0"], S["n"], S["frozen"], S["t0"] = o, 0, False, t
                    S["q"], S["cost"] = usd / o, usd
                    add(booked, yr(t), -usd * FEE); add(month, ym(t), -usd * FEE)
                continue
            p0 = S["p0"]
            worst = l if g == 1 else h
            best = h if g == 1 else l
            at = lambda pct: p0 * (1 - g * pct / 100)
            hit = (lambda p: worst <= p) if g == 1 else (lambda p: worst >= p)
            while not S["frozen"] and S["n"] < len(lv) and hit(at(lv[S["n"]])):
                px = at(lv[S["n"]]); m = usd * mult ** (S["n"] + 1)
                S["q"] += m / px; S["cost"] += m; S["n"] += 1
                add(booked, yr(t), -m * MAKER); add(month, ym(t), -m * MAKER)
            spx = at(stop)
            wp = spx if hit(spx) else worst
            S["need"] = max(S["need"], S["cost"] / LEV + max(0.0, -g * (S["q"] * wp - S["cost"])))
            if hit(spx):
                spx = spx * (1 - g * slip_stop / 100)
                net = g * (S["q"] * spx - S["cost"]) - S["q"] * spx * FEE
                add(booked, yr(t), net); add(month, ym(t), net)
                trades.append((yr(S["t0"]), "stop", net)); S["q"] = S["cost"] = 0.0; S["wait"] = t + 1800
                continue
            tp = S["cost"] / S["q"] * (1 + g * tgt[tstep(S["n"])] / 100)
            if (g == 1 and best >= tp) or (g == -1 and best <= tp):
                net = g * (S["q"] * tp - S["cost"]) - S["q"] * tp * FEE
                add(booked, yr(t), net); add(month, ym(t), net)
                trades.append((yr(S["t0"]), "tp", net)); S["q"] = S["cost"] = 0.0
                S["wait"] = t + (rng.randint(0, delay_max) * 300 if rng else 0)
                continue
            if warn and not S["frozen"] and g * (1 - c / p0) * 100 >= 10:
                if (g == 1 and lo7[i] is not None and l < lo7[i]) or (g == -1 and hi7[i] is not None and h > hi7[i]):
                    S["frozen"] = True
        slot = t // 28800
        if slot != last:
            last = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for S in sides:
                    if S["q"]:
                        v = -S["q"] * c * fr / 100 * S["g"]
                        add(booked, yr(t), v); add(month, ym(t), v)
    lc = bars[-1][4]
    op = sum(S["g"] * (S["q"] * lc - S["cost"]) for S in sides if S["q"])
    add(booked, "2026", op)
    st = [x for x in trades if x[1] == "stop"]
    return {"y25": round(booked.get("2025", 0), 1), "y26": round(booked.get("2026", 0), 1), "n": len(trades),
            "stops": len(st), "stop_share": round(len(st) / len(trades), 4) if trades else 0,
            "worst": round(min([x[2] for x in trades] or [0]), 1), "worst_month": round(min(month.values()), 1),
            "need": round(max(S["need"] for S in sides), 1), "open_now": round(op, 1)}


def score(r):
    return (min(r["y25"], r["y26"]), r["worst"], r["y25"] + r["y26"])


def main():
    coin = sys.argv[1]
    sym, usd = COINS[coin]
    bars = [b[:5] for b in candles(sym, "5m", 300, 730)]
    fund = {}
    for x in candles("FUNDING:" + sym, "1h", 3600, 730):
        fund.setdefault((x[0] // 28800) * 28800, x[4])
    print("DATA %s %d" % (coin, len(bars)), flush=True)
    lohi = week_lohi(bars)
    res = {}
    for tg in TARGETS:
        for stp in STOPS:
            for sp in SPACING:
                for w in (0, 1):
                    r = run(bars, fund, lohi, usd, TARGETS[tg], stp, sp, w)
                    res[(tg, stp, sp, w)] = r
                    print("P1 %s %s st%d %s w%d: %s" % (coin, tg, stp, sp, w, json.dumps(r)), flush=True)
    # pass 2: top 8 by score and their stop neighbours, 3 start times
    top = sorted(res, key=lambda k: score(res[k]), reverse=True)[:8]
    cand = set(top)
    for k in top:
        for d in (-5, 5):
            if k[1] + d in STOPS:
                cand.add((k[0], k[1] + d, k[2], k[3]))
    for k in sorted(cand):
        rs = [res[k]] + [run(bars[sh:], fund, (lohi[0][sh:], lohi[1][sh:]), usd, TARGETS[k[0]], k[1], k[2], k[3]) for sh in (3, 7)]
        for key in ("y25", "y26"):
            vals = sorted(x[key] for x in rs)
            print("P2 %s %s st%d %s w%d %s: median %.1f worst %.1f all %s" % (coin, k[0], k[1], k[2], k[3], key, vals[1], vals[0], vals), flush=True)
        print("P2W %s %s st%d %s w%d: worst trade %s need %s stop share %s" % (coin, k[0], k[1], k[2], k[3],
              [x["worst"] for x in rs], [x["need"] for x in rs], [x["stop_share"] for x in rs]), flush=True)
    for k in top[:3]:
        r = run(bars, fund, lohi, usd, TARGETS[k[0]], k[1], k[2], k[3], mult=1.1)
        print("X11 %s %s st%d %s w%d: %s" % (coin, k[0], k[1], k[2], k[3], json.dumps(r)), flush=True)
    json.dump({"%s|%s|%s|%s" % k: v for k, v in res.items()}, open("policy_%s.json" % coin, "w"))


if __name__ == "__main__":
    main()

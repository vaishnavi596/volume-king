"""26 Dec study 8 (owner 12:13): near-target exit on the policy winners. Once a side has gone frac (70/80/90 %) of the way from its
average to its target, and then turns back by `back` % of price, book there instead of waiting for the full target (only if the trade
is still above fees). Bars hide the order inside them: "worse" checks the turn-back before the target inside a bar, "better" the other
way. For every near-exit it looks ahead: did the price later reach the full target before the stop ("cost"), hit the stop first, or
neither within 60 days ("saved"). Same data and rule as policy_study.py. Read only."""
import json
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402
from policy_study import SPACING, BANDS, TARGETS, COINS, FEE, MAKER, LEV, week_lohi, tstep, yr  # noqa: E402

CANDS = {"SOL": [("L1", 25, "S3", 1), ("L1", 30, "S3", 1)], "BTC": [("L1", 25, "S2", 1), ("L1", 30, "S3", 1)],
         "ETH": [("f1.3", 30, "S2", 1), ("L1", 30, "S3", 1)]}


def run(bars, fund, lohi, usd, tgt, stop, sp, warn, near=None, worse=True):
    lv = [x for x in SPACING[sp] + BANDS if x < stop]
    lo7, hi7 = lohi
    sides = [{"g": g, "q": 0.0, "cost": 0.0, "wait": 0} for g in (1, -1)]
    booked, trades, nears = {}, [], []
    add = lambda k, v: booked.__setitem__(k, booked.get(k, 0.0) + v)
    last = None
    for i, (t, o, h, l, c) in enumerate(bars):
        for S in sides:
            g = S["g"]
            if not S["q"]:
                if t >= S["wait"]:
                    S.update(p0=o, n=0, frozen=False, t0=t, q=usd / o, cost=usd, peak=None)
                    add(yr(t), -usd * FEE)
                continue
            p0 = S["p0"]
            worst, best = (l, h) if g == 1 else (h, l)
            at = lambda pct: p0 * (1 - g * pct / 100)
            hit = (lambda p: worst <= p) if g == 1 else (lambda p: worst >= p)
            while not S["frozen"] and S["n"] < len(lv) and hit(at(lv[S["n"]])):
                px = at(lv[S["n"]])
                S["q"] += usd / px; S["cost"] += usd; S["n"] += 1; S["peak"] = None
                add(yr(t), -usd * MAKER)
            spx = at(stop)
            if hit(spx):
                net = g * (S["q"] * spx - S["cost"]) - S["q"] * spx * FEE
                add(yr(t), net); trades.append(("stop", net)); S["q"] = S["cost"] = 0.0; S["wait"] = t + 1800
                continue
            avg = S["cost"] / S["q"]
            tgp = tgt[tstep(S["n"])]
            tp = avg * (1 + g * tgp / 100)
            tp_hit = (g == 1 and best >= tp) or (g == -1 and best <= tp)
            near_px = None
            if near and S["peak"] is not None:
                frac, back = near
                arm = avg * (1 + g * frac * tgp / 100)
                if (g == 1 and S["peak"] >= arm) or (g == -1 and S["peak"] <= arm):
                    ex = S["peak"] * (1 - g * back / 100)
                    if (g == 1 and worst <= ex) or (g == -1 and worst >= ex):
                        net_ex = g * (S["q"] * ex - S["cost"]) - S["q"] * ex * FEE
                        if net_ex > 0:
                            near_px = ex
            if near_px is not None and (worse or not tp_hit):
                net = g * (S["q"] * near_px - S["cost"]) - S["q"] * near_px * FEE
                add(yr(t), net); trades.append(("near", net)); nears.append((i, g, tp, spx))
                S["q"] = S["cost"] = 0.0; S["wait"] = t
                continue
            if tp_hit:
                net = g * (S["q"] * tp - S["cost"]) - S["q"] * tp * FEE
                add(yr(t), net); trades.append(("tp", net)); S["q"] = S["cost"] = 0.0; S["wait"] = t
                continue
            S["peak"] = best if S["peak"] is None else (max(S["peak"], best) if g == 1 else min(S["peak"], best))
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
                        add(yr(t), -S["q"] * c * fr / 100 * S["g"])
    lc = bars[-1][4]
    add("2026", sum(S["g"] * (S["q"] * lc - S["cost"]) for S in sides if S["q"]))
    # look ahead for each near exit
    cost = saved_stop = stuck = 0
    for i, g, tp, spx in nears:
        res = "stuck"
        for j in range(i + 1, min(len(bars), i + 17280)):
            _, _, h, l, _ = bars[j]
            if (g == 1 and l <= spx) or (g == -1 and h >= spx):
                res = "stop"; break
            if (g == 1 and h >= tp) or (g == -1 and l <= tp):
                res = "tp"; break
        if res == "tp":
            cost += 1
        elif res == "stop":
            saved_stop += 1
        else:
            stuck += 1
    return {"y25": round(booked.get("2025", 0), 1), "y26": round(booked.get("2026", 0), 1), "tp": sum(1 for x in trades if x[0] == "tp"),
            "near": len(nears), "stops": sum(1 for x in trades if x[0] == "stop"), "worst": round(min([x[1] for x in trades] or [0]), 1),
            "later_tp": cost, "later_stop": saved_stop, "later_stuck": stuck}


def main():
    for coin in ("SOL", "BTC", "ETH"):
        sym, usd = COINS[coin]
        bars = [b[:5] for b in candles(sym, "5m", 300, 730)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, 730):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        lohi = week_lohi(bars)
        print("DATA %s %d" % (coin, len(bars)), flush=True)
        for k in CANDS[coin]:
            base = run(bars, fund, lohi, usd, TARGETS[k[0]], k[1], k[2], k[3])
            print("NEAR %s %s st%d %s w%d plain: %s" % (coin, k[0], k[1], k[2], k[3], json.dumps(base)), flush=True)
            for frac in (0.7, 0.8, 0.9):
                for back in (0.3, 0.5):
                    for worse in (True, False):
                        r = run(bars, fund, lohi, usd, TARGETS[k[0]], k[1], k[2], k[3], (frac, back), worse)
                        print("NEAR %s %s st%d %s w%d f%.1f b%.1f %s: %s" % (coin, k[0], k[1], k[2], k[3], frac, back, "worse" if worse else "better", json.dumps(r)), flush=True)


if __name__ == "__main__":
    main()

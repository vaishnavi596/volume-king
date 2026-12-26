"""26 Dec study 10 (owner 14:02: on Saturday and Sunday prices move only 1-2 %, so a special weekend hedge with a small target should
make good money - check it). Read only, no key, no order. Delta India 5-minute prices, 2 years, with 8-hourly funding.
1. The claim: per weekend (Sat 00:00 to Mon 00:00 IST = Fri 18:30 to Sun 18:30 UTC) the high-low range and the open-to-close move, against
   the same 48 hours on weekdays (Tue 00:00 to Thu 00:00 IST); share of weekends inside 1/2/3/5 %, the worst ones; the hours around the
   US futures open (Sun 23:00 UTC = Mon 04:30 IST) apart.
2. The hedge only on weekends: LONG and SHORT open at the start, targets 0.3-1.6 %, 0-3 averages spaced by a share of the coin's median
   weekend range, stop 2/3/5 % or none, a new pair side after each target; at the end: close all (C), stop new trades 6 h before and then
   close (N), or let open trades run on to their own target/stop (R). Equal money: $50 an order, 10x. Costs: entry taker 0.05 %, target
   maker 0.02 % (limit on Delta) or taker (T), stop and closes taker plus 0.03 % slippage, funding paid. Chosen on 2025, checked on 2026.
3. The same chosen setting on weekday windows, on 200 random 48-hour windows per year, and the settled policy all week (per week).
Usage: python ops/weekend_study.py"""
import json
import random
import statistics as stx
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402
from policy_study import TARGETS, week_lohi, run as policy_run  # noqa: E402

COINS = {"BTC": "BTCUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "GOLD": "XAUTUSD"}
BACKSTOP = {"SOL": 25.0, "BTC": 30.0, "ETH": 30.0, "GOLD": 30.0}
TAKER, MAKER, SLIP, USD, LEV = 0.0005, 0.0002, 0.0003, 50.0, 10.0
TGT = [0.3, 0.5, 0.8, 1.0, 1.3, 1.6]
NAVG = [0, 1, 2, 3]
SPK = [0.25, 0.5]
STOPS = [2.0, 3.0, 5.0, None]
ENDS = ["C", "N", "R"]
WIN = 172800


def yr(t):
    return time.strftime("%Y", time.gmtime(t))


def starts(bars, dow, hh):
    """window starts: weekday dow (0 = Monday, UTC) at hh hours UTC"""
    t0, t1 = bars[0][0], bars[-1][0]
    d = t0 - t0 % 86400
    out = []
    while d < t1:
        if time.gmtime(d).tm_wday == dow:
            s = d + int(hh * 3600)
            if s >= t0 and s + WIN <= t1:
                out.append(s)
        d += 86400
    return out


def index_of(bars):
    return {b[0]: i for i, b in enumerate(bars)}


def window(bars, idx, s, length=WIN):
    i = idx.get(s)
    if i is None:
        i = next((k for k, b in enumerate(bars) if b[0] >= s), len(bars))
    j = i
    while j < len(bars) and bars[j][0] < s + length:
        j += 1
    return i, j


def claim(bars, idx, ss):
    rng, oc = [], []
    for s in ss:
        i, j = window(bars, idx, s)
        if j - i < 400:
            continue
        o = bars[i][1]
        hi = max(b[2] for b in bars[i:j]); lo = min(b[3] for b in bars[i:j])
        rng.append(((hi - lo) / o * 100, s)); oc.append(abs(bars[j - 1][4] / o - 1) * 100)
    r = sorted(x[0] for x in rng)
    share = {k: round(sum(1 for x in r if x <= k) / len(r) * 100) for k in (1, 2, 3, 5)}
    worst = [(round(x, 1), time.strftime("%d %b %Y", time.gmtime(s + 19800))) for x, s in sorted(rng, reverse=True)[:3]]
    return {"n": len(r), "range_median": round(stx.median(r), 2), "range_p90": round(r[int(len(r) * 0.9)], 2),
            "move_median": round(stx.median(oc), 2), "inside_pct": share, "worst": worst}


def sim(bars, fund, i, j, tgt, navg, spacing, stop, end, coin, maker_exit=True, hard_end=None):
    """one window from bar i to j: returns (net booked at the window end incl. open trades marked there, final net incl. run-on, trades)"""
    sides = [{"g": 1, "q": 0.0, "cost": 0.0, "p0": None, "n": 0, "done": False}, {"g": -1, "q": 0.0, "cost": 0.0, "p0": None, "n": 0, "done": False}]
    lv = [spacing * (k + 1) for k in range(navg)]
    st = stop if stop is not None else None
    net, trades = 0.0, 0
    last_slot = None
    t_end = bars[j - 1][0] if j > i else 0
    no_new = t_end - 6 * 3600 if end == "N" else t_end
    k = i
    end_mark = None
    limit = min(len(bars), j + 8640) if end == "R" else j   # run-on: up to 30 days after
    while k < limit:
        t, o, h, l, c = bars[k]
        inwin = k < j
        if not inwin and end_mark is None:
            end_mark = net + sum(S["g"] * (S["q"] * bars[j - 1][4] - S["cost"]) for S in sides if S["q"])
            if end != "R":
                break
        if not inwin and not any(S["q"] for S in sides):
            break
        for S in sides:
            g = S["g"]
            if not S["q"]:
                if inwin and not S["done"] and t < no_new:
                    S["p0"], S["n"], S["q"], S["cost"] = o, 0, USD / o, USD
                    net -= USD * TAKER
                continue
            p0 = S["p0"]
            worst, best = (l, h) if g == 1 else (h, l)
            at = lambda pct: p0 * (1 - g * pct / 100)
            hit = (lambda p: worst <= p) if g == 1 else (lambda p: worst >= p)
            sp = st if st is not None else (BACKSTOP[coin] if not inwin else None)
            if sp is not None and hit(at(sp)):
                px = at(sp) * (1 - g * SLIP)
                net += g * (S["q"] * px - S["cost"]) - S["q"] * px * TAKER
                S["q"] = S["cost"] = 0.0; S["done"] = True; trades += 1
                continue
            while S["n"] < len(lv) and hit(at(lv[S["n"]])):
                px = at(lv[S["n"]]); S["q"] += USD / px; S["cost"] += USD; S["n"] += 1
                net -= USD * MAKER
            tp = S["cost"] / S["q"] * (1 + g * tgt / 100)
            if (g == 1 and best >= tp) or (g == -1 and best <= tp):
                fee = MAKER if maker_exit else TAKER + SLIP
                net += g * (S["q"] * tp - S["cost"]) - S["q"] * tp * fee
                S["q"] = S["cost"] = 0.0; trades += 1
                continue
        slot = t // 28800
        if slot != last_slot:
            last_slot = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for S in sides:
                    if S["q"]:
                        net -= S["q"] * c * fr / 100 * S["g"]
        k += 1
    lc = bars[min(k, len(bars) - 1)][4] if k > i else bars[i][4]
    if end_mark is None:
        end_mark = net + sum(S["g"] * (S["q"] * lc - S["cost"]) for S in sides if S["q"])
    for S in sides:   # what is still open at the end (C, N: closed at market; R: still open after 30 days, marked)
        if S["q"]:
            px = lc * (1 - S["g"] * SLIP)
            net += S["g"] * (S["q"] * px - S["cost"]) - S["q"] * px * TAKER
            trades += 1
    return end_mark, net, trades


def stats(vals):
    if not vals:
        return {"n": 0}
    v = sorted(vals)
    return {"n": len(v), "total": round(sum(v), 1), "median": round(v[len(v) // 2], 2), "worst": round(v[0], 1),
            "losing_pct": round(sum(1 for x in v if x < 0) / len(v) * 100), "per_week": round(sum(v) / len(v), 2)}


def main():
    out = {}
    rnd = random.Random(7)
    for coin, sym in COINS.items():
        bars = [b[:5] for b in candles(sym, "5m", 300, 730)]
        if len(bars) < 5000:
            print("DATA %s too short %d" % (coin, len(bars)), flush=True)
            continue
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, 730):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        idx = index_of(bars)
        print("DATA %s %d bars from %s" % (coin, len(bars), time.strftime("%d %b %Y", time.gmtime(bars[0][0]))), flush=True)
        we, wd = starts(bars, 4, 18.5), starts(bars, 0, 18.5)   # Fri 18:30 UTC = Sat 00:00 IST; Mon 18:30 UTC = Tue 00:00 IST
        cw, cd = claim(bars, idx, we), claim(bars, idx, wd)
        # Sunday evening US open: Sun 21:00-Mon 03:00 UTC against the 6 hours before
        us = []
        for s in starts(bars, 6, 21):
            i, j = window(bars, idx, s, 6 * 3600); a, b = window(bars, idx, s - 6 * 3600, 6 * 3600)
            if j - i > 50 and b - a > 50:
                us.append((max(x[2] for x in bars[i:j]) - min(x[3] for x in bars[i:j])) / bars[i][1] * 100
                          - (max(x[2] for x in bars[a:b]) - min(x[3] for x in bars[a:b])) / bars[a][1] * 100)
        print("CLAIM %s weekend %s" % (coin, json.dumps(cw)), flush=True)
        print("CLAIM %s weekday %s" % (coin, json.dumps(cd)), flush=True)
        print("USOPEN %s 6h range after minus before: median %.2f, larger in %d%% of %d" % (
            coin, stx.median(us), sum(1 for x in us if x > 0) / len(us) * 100, len(us)), flush=True)
        med = cw["range_median"]
        res = {}
        for tg in TGT:
            for na in NAVG:
                for kk in (SPK if na else [0]):
                    for spp in STOPS:
                        for e in ENDS:
                            for mk in (True, False):
                                key = (tg, na, kk, spp, e, mk)
                                per = {"2025": [], "2026": []}
                                mark = {"2025": [], "2026": []}
                                for s in we:
                                    i, j = window(bars, idx, s)
                                    if j - i < 400 or yr(s) not in per:
                                        continue
                                    m, n, _t = sim(bars, fund, i, j, tg, na, max(0.2, kk * med), spp, e, coin, mk)
                                    per[yr(s)].append(n); mark[yr(s)].append(m)
                                res[key] = {y: stats(per[y]) for y in per}
                                res[key]["mark_worst"] = {y: round(min(mark[y] or [0]), 1) for y in mark}
        n_var = len(res)
        best = sorted(res, key=lambda k: (res[k]["2025"].get("median", -1e9), res[k]["2025"].get("total", -1e9)), reverse=True)[:5]
        print("VARIANTS %s %d (chosen on 2025 by median weekend)" % (coin, n_var), flush=True)
        for k in best:
            print("BEST %s t%.1f a%d k%.2f st%s %s %s: 2025 %s | 2026 %s | worst at weekend end %s" % (
                coin, k[0], k[1], k[2], k[3], k[4], "maker" if k[5] else "taker", json.dumps(res[k]["2025"]), json.dumps(res[k]["2026"]),
                res[k]["mark_worst"]), flush=True)
        # smallest target with a positive 2026 median (maker exit, close at the end, no averages, no stop)
        for tg in TGT:
            for mk in (True, False):
                r = res[(tg, 0, 0, None, "C", mk)]
                print("TGT %s t%.1f %s plain pair: 2025 med %s tot %s | 2026 med %s tot %s" % (coin, tg, "maker" if mk else "taker",
                      r["2025"].get("median"), r["2025"].get("total"), r["2026"].get("median"), r["2026"].get("total")), flush=True)
        k = best[0]
        sp = max(0.2, k[2] * med)
        for name, ss in (("weekday", wd), ("random", None)):
            for y in ("2025", "2026"):
                if ss is None:
                    lo = [b[0] for b in bars if yr(b[0]) == y]
                    pick = [lo[rnd.randrange(len(lo) - WIN // 300)] for _ in range(200)] if len(lo) > WIN // 300 else []
                else:
                    pick = [s for s in ss if yr(s) == y]
                vals = []
                for s in pick:
                    i, j = window(bars, idx, s - s % 300)
                    if j - i >= 400:
                        vals.append(sim(bars, fund, i, j, k[0], k[1], sp, k[3], k[4], coin, k[5])[1])
                print("CMP %s %s %s: %s" % (coin, name, y, json.dumps(stats(vals))), flush=True)
        lohi = week_lohi(bars)
        pr = policy_run(bars, fund, lohi, USD, TARGETS["L1"], BACKSTOP[coin], "S3", 1)
        print("POLICY %s all week $50: 2025 %s (%.1f a week) | 2026 %s (%.1f a week) | worst trade %s need %s" % (
            coin, pr["y25"], pr["y25"] / 52, pr["y26"], pr["y26"] / 51, pr["worst"], pr["need"]), flush=True)
        out[coin] = {"claim_weekend": cw, "claim_weekday": cd, "best": [["%s" % (x,), res[x]] for x in best], "policy": pr}
    json.dump(out, open("weekend_study.json", "w"))


if __name__ == "__main__":
    main()

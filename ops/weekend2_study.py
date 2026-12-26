"""26 Dec study 11 (owner 14:17): a hand tool for the weekend - hedge pair or one side, target 1 / 1.5 %, stop 2 / 2.5 / 3 %, no averages,
anything open closes Sunday night (Mon 00:00 IST). Saturday 00:00 to Monday 00:00 IST, Delta India 5-minute prices, 2 years, funding.
Costs: entry taker 0.05 % + 0.02 % slippage (by hand, at market), target maker 0.02 % (limit), stop and the Sunday-night close taker
0.05 % + 0.03 % slippage. $50 an order. Where a bar touches both, the stop counts first. Read only, no key, no order."""
import json
import random
import statistics as stx
import sys
import time

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402

COINS = {"BTC": "BTCUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "GOLD": "XAUTUSD"}
USD, TK, MK, SLE, SLX = 50.0, 0.0005, 0.0002, 0.0002, 0.0003
TGTS, STOPS = [1.0, 1.5], [2.0, 2.5, 3.0]
OFF = {"sat_am": 9 * 3600, "sat_pm": 18 * 3600, "sun_am": 33 * 3600}   # hours after Sat 00:00 IST
MODES = ["hedge0", "hedge1", "hedgeN", "long", "short", "ma200", "vs24", "bounce"]
WIN = 172800


def yr(t):
    return time.strftime("%Y", time.gmtime(t))


def need_rate(t, s):
    win = t / 100 - MK - TK - SLE
    loss = s / 100 + TK + SLX + TK + SLE
    return loss / (win + loss)


def trade(bars, k, end, g, t, s, fund):
    """one trade from bar k (enters at its open) to the end index; returns (net $, how, exit bar)"""
    p0 = bars[k][1] * (1 + g * SLE)
    q = USD / p0
    net = -USD * TK
    tp, sp = p0 * (1 + g * t / 100), p0 * (1 - g * s / 100)
    last = None
    for i in range(k, end):
        tt, o, h, l, c = bars[i]
        slot = tt // 28800
        if slot != last and i > k:
            last = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                net -= g * q * c * fr / 100
        worst, best = (l, h) if g == 1 else (h, l)
        if (g == 1 and worst <= sp) or (g == -1 and worst >= sp):
            px = sp * (1 - g * SLX)
            return net + g * q * (px - p0) - q * px * TK, "stop", i
        if (g == 1 and best >= tp) or (g == -1 and best <= tp):
            return net + g * q * (tp - p0) - q * tp * MK, "tp", i
    px = bars[end - 1][4] * (1 - g * SLX)
    return net + g * q * (px - p0) - q * px * TK, "end", end - 1


def side_for(mode, bars, k, w0, ma):
    px = bars[k][1]
    if mode == "long":
        return 1
    if mode == "short":
        return -1
    if mode == "ma200":
        return 1 if ma[k] is not None and px > ma[k] else -1
    if mode == "vs24":
        j = max(0, k - 288)
        return -1 if px > bars[j][1] else 1
    if mode == "bounce":
        hi = max(b[2] for b in bars[w0:k + 1]); lo = min(b[3] for b in bars[w0:k + 1])
        return -1 if px > (hi + lo) / 2 else 1
    return 0


def run_one(bars, k, end, w0, mode, t, s, fund, ma):
    """returns (net $, list of hows)"""
    if not mode.startswith("hedge"):
        g = side_for(mode, bars, k, w0, ma)
        n, how, _ = trade(bars, k, end, g, t, s, fund)
        return n, [how]
    again = {"hedge0": 0, "hedge1": 1, "hedgeN": 99}[mode]
    tot, hows = 0.0, []
    for g in (1, -1):
        kk, left = k, again + 1
        while left and kk < end - 1:
            n, how, ex = trade(bars, kk, end, g, t, s, fund)
            tot += n; hows.append(how); left -= 1
            if how == "end":
                break
            kk = ex + 1
    return tot, hows


def sma_hours(bars, n=200):
    """200-hour average of closes, known at each bar from finished hours only"""
    out, hours, cur_h, closes = [None] * len(bars), [], None, []
    s = 0.0
    for i, b in enumerate(bars):
        h = b[0] // 3600
        if cur_h is not None and h != cur_h:
            hours.append(closes[-1]); s += closes[-1]
            if len(hours) > n:
                s -= hours[-n - 1]
        cur_h = h
        closes.append(b[4])
        if len(hours) >= n:
            out[i] = s / n
    return out


def main():
    rnd = random.Random(11)
    allres = {}
    for coin, sym in COINS.items():
        bars = [b[:5] for b in candles(sym, "5m", 300, 730)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, 730):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        idx = {b[0]: i for i, b in enumerate(bars)}
        ma = sma_hours(bars)
        t0 = bars[0][0] - bars[0][0] % 86400
        weekends = []
        d = t0
        while d < bars[-1][0]:
            if time.gmtime(d).tm_wday == 4:
                s0 = d + 66600   # Fri 18:30 UTC = Sat 00:00 IST
                if s0 in idx and s0 + WIN <= bars[-1][0]:
                    i0 = idx[s0]
                    e = i0
                    while e < len(bars) and bars[e][0] < s0 + WIN:
                        e += 1
                    if e - i0 > 500:
                        weekends.append((s0, i0, e))
            d += 86400
        print("DATA %s %d bars, %d weekends from %s" % (coin, len(bars), len(weekends), time.strftime("%d %b %Y", time.gmtime(bars[0][0]))), flush=True)
        res = {}
        for mode in MODES:
            for ent in list(OFF) + ["random"]:
                for t in TGTS:
                    for s in STOPS:
                        per = {"2025": [], "2026": []}
                        hows = {"2025": [], "2026": []}
                        for s0, i0, e in weekends:
                            y = yr(s0)
                            if y not in per:
                                continue
                            if ent == "random":
                                vals = []
                                for _ in range(10):
                                    k = rnd.randrange(i0, e - 24)   # at least 2 hours before the Sunday-night close
                                    n, hw = run_one(bars, k, e, i0, mode, t, s, fund, ma)
                                    vals.append(n); hows[y] += hw
                                per[y].append(sum(vals) / len(vals))
                            else:
                                k = idx.get(s0 + OFF[ent])
                                if k is None or k >= e - 1:
                                    continue
                                n, hw = run_one(bars, k, e, i0, mode, t, s, fund, ma)
                                per[y].append(n); hows[y] += hw
                        row = {}
                        for y in per:
                            v = sorted(per[y])
                            if not v:
                                continue
                            hw = hows[y]
                            row[y] = {"n": len(v), "total": round(sum(v), 1), "median": round(v[len(v) // 2], 2), "worst": round(v[0], 1),
                                      "losing": round(sum(1 for x in v if x < 0) / len(v) * 100),
                                      "tp": round(hw.count("tp") / len(hw) * 100), "stop": round(hw.count("stop") / len(hw) * 100),
                                      "end": round(hw.count("end") / len(hw) * 100)}
                        res["%s|%s|%.1f|%.1f" % (mode, ent, t, s)] = row
        both = [k for k, r in res.items() if all(r.get(y, {}).get("total", -1) > 0 for y in ("2025", "2026"))]
        print("BOTH_YEARS_POSITIVE %s %d of %d: %s" % (coin, len(both), len(res), both[:12]), flush=True)
        rank = sorted(res, key=lambda k: min(res[k].get(y, {}).get("total", -1e9) for y in ("2025", "2026")), reverse=True)
        for k in rank[:10]:
            print("TOP %s %s: %s" % (coin, k, json.dumps(res[k])), flush=True)
        for k in ("hedge0|sat_am|1.0|2.0", "hedge0|sat_am|1.5|3.0", "hedgeN|sat_am|1.0|2.0", "long|sat_am|1.0|2.0", "short|sat_am|1.0|2.0",
                  "long|random|1.0|2.0", "short|random|1.0|2.0", "ma200|random|1.0|2.0", "vs24|random|1.0|2.0", "bounce|random|1.0|2.0",
                  "ma200|sat_am|1.5|3.0", "bounce|sun_am|1.0|2.0"):
            print("KEY %s %s: %s" % (coin, k, json.dumps(res.get(k))), flush=True)
        allres[coin] = res
    for t in TGTS:
        for s in STOPS:
            print("NEED t%.1f s%.1f: target must come in %.0f%% of one-side trades (no Sunday-night closes)" % (t, s, need_rate(t, s) * 100), flush=True)
    json.dump(allres, open("weekend2_study.json", "w"))


if __name__ == "__main__":
    main()

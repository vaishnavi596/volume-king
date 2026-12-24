"""B672 (owner 24 Dec): does the one-way-move warning ("पैसा मत डालें, काट देना बेहतर") lose less than waiting for the stop?

Replays the SOL hedge ladder on past hourly SOL prices, both sides, with the Demo's rules (first order $15, averages $11 x1.1,
spread evenly inside the range, fixed TP 1.6 % from the average, stop at -range % from the first entry, fees 0.05 % a side).
Whenever a side's warning fires (60 % of the range used, or a 24 h move against it of more than half the range) it compares:
  * by hand   - the owner closes at the next hour's open after the warning
  * auto      - the bot closes one minute after the warning; on hourly data that is the same next open (said in the output)
  * wait      - the side runs on to its TP or its stop, as without the warning
Output: how often cutting lost less than waiting, how often the price came back to the TP, and the $ totals.
Prices: Delta India public candles (SOLUSD); if that address cannot be reached, Binance public SOLUSDT hourly data instead (said in
the output). Read only, no key, no order."""
import json
import sys
import time
import urllib.request

FEE = 0.0005


def fetch_delta(days):
    out, end = [], int(time.time())
    start_all = end - days * 86400
    while end > start_all:
        start = max(start_all, end - 1990 * 3600)
        url = "https://api.india.delta.exchange/v2/history/candles?resolution=1h&symbol=SOLUSD&start=%d&end=%d" % (start, end)
        req = urllib.request.Request(url, headers={"User-Agent": "botking-backtest"})
        with urllib.request.urlopen(req, timeout=20) as r:
            rows = json.loads(r.read().decode()).get("result") or []
        if not rows:
            break
        out += [(int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in rows]
        end = start - 1
    return sorted(set(out))


def fetch_binance(days):
    out, start = [], (int(time.time()) - days * 86400) * 1000
    while True:
        url = "https://api.binance.com/api/v3/klines?symbol=SOLUSDT&interval=1h&limit=1000&startTime=%d" % start
        req = urllib.request.Request(url, headers={"User-Agent": "botking-backtest"})
        with urllib.request.urlopen(req, timeout=20) as r:
            rows = json.loads(r.read().decode())
        if not rows:
            break
        out += [(int(x[0] / 1000), float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in rows]
        if len(rows) < 1000:
            break
        start = rows[-1][0] + 3600000
    return out


def run(bars, lev, rng, max_avg=10, base=15.0, avg=11.0, mult=1.1, tp=1.6, side="L"):
    step = rng / (max_avg + 0.5)
    sgn = 1 if side == "L" else -1
    res = []   # one row per warned trade: (cut_pnl, wait_pnl, wait_end)
    i, n = 0, len(bars)
    trades = 0
    total = {"tp": 0, "stop": 0, "pnl": 0.0, "worst_run": 0.0}
    run_pnl = peak = 0.0
    while i < n - 2:
        first = bars[i][4]
        q, cost, filled = base * lev / first, base * lev, 0
        stop = first * (1 - sgn * rng / 100)
        warned_at = None
        j = i + 1
        end = None
        while j < n:
            t, o, h, l, c = bars[j]
            # fills of the next averages inside this bar
            while filled < max_avg:
                lp = first * (1 - sgn * step / 100) ** (filled + 1) if side == "L" else first * (1 + step / 100) ** (filled + 1)
                if (side == "L" and l <= lp) or (side == "S" and h >= lp):
                    m = avg * mult ** filled
                    q += m * lev / lp
                    cost += m * lev
                    filled += 1
                else:
                    break
            avgp = cost / q
            tpp = avgp * (1 + sgn * tp / 100)
            hit_stop = (side == "L" and l <= stop) or (side == "S" and h >= stop)
            hit_tp = (side == "L" and h >= tpp) or (side == "S" and l <= tpp)
            if hit_stop:   # the worse case first inside one bar
                end = ("stop", sgn * (stop - avgp) * q - (cost + stop * q) * FEE)
                break
            if hit_tp:
                end = ("tp", sgn * (tpp - avgp) * q - (cost + tpp * q) * FEE)
                break
            if warned_at is None:
                used = max(0.0, sgn * (first - c) / first * 100) / rng * 100
                mv24 = None
                if j >= 24:
                    mv24 = sgn * (bars[j - 24][4] - c) / bars[j - 24][4] * 100
                if used >= 60 or (mv24 is not None and mv24 > rng / 2):
                    if j + 1 < n:
                        px = bars[j + 1][1]   # next hour's open
                        warned_at = (j, sgn * (px - avgp) * q - (cost + px * q) * FEE)
            j += 1
        if end is None:
            break
        trades += 1
        total[end[0]] += 1
        total["pnl"] += end[1]
        run_pnl += end[1]
        peak = max(peak, run_pnl)
        total["worst_run"] = min(total["worst_run"], run_pnl - peak)
        if warned_at is not None:
            res.append((round(warned_at[1], 2), round(end[1], 2), end[0]))
        i = j + 1
    return trades, res, total


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 730
    src = "Delta India SOLUSD"
    try:
        bars = fetch_delta(days)
        if len(bars) < 500:
            raise RuntimeError("too few Delta candles")
    except Exception as exc:
        print("NOTE: Delta India candles not reachable (%s) - using Binance SOLUSDT hourly instead" % type(exc).__name__)
        bars, src = fetch_binance(days), "Binance SOLUSDT"
    print("DATA %s: %d hourly bars, %s -> %s" % (src, len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])), time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))))
    out = {"src": src, "bars": len(bars), "from": bars[0][0], "to": bars[-1][0], "rows": []}
    for lev, rng in ((10, 15), (15, 10), (5, 30)):
        for side in ("L", "S"):
            trades, res, total = run(bars, lev, rng, side=side)
            better = sum(1 for cut, wait, e in res if cut > wait)
            back = sum(1 for cut, wait, e in res if e == "tp")
            cut_sum = round(sum(x[0] for x in res), 2)
            wait_sum = round(sum(x[1] for x in res), 2)
            row = {"lev": lev, "range": rng, "side": side, "trades": trades, "warned": len(res), "cut_better": better, "came_back": back,
                   "cut_total": cut_sum, "wait_total": wait_sum, "all": total}
            out["rows"].append(row)
            print("ALL %dx %d%% %s: %d TP, %d stops, net $%.2f, worst fall $%.2f" % (lev, rng, side, total["tp"], total["stop"], total["pnl"], total["worst_run"]))
            print("R %dx %d%% %s: trades %d, warned %d, cut better %d, came back to TP %d, cut total $%.2f vs wait total $%.2f" % (
                lev, rng, side, trades, len(res), better, back, cut_sum, wait_sum))
    print("NOTE: by hand and auto both close at the next hour's open on hourly data; auto's 1-minute wait cannot be told apart here")
    json.dump(out, open("sol_warning_backtest.json", "w"), indent=1)


if __name__ == "__main__":
    main()

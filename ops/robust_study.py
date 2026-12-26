"""26 Dec study 9: the chosen defaults under stress: stop slippage 0.05 %, and 20 different entry timings (after every target the
next entry waits a random 0-30 minutes, 20 seeds), plus 20 later start days (0-57 days). Median and worst per year. Read only."""
import random
import sys

sys.path.insert(0, "ops")
from metal_hedge_backtest import candles  # noqa: E402
from policy_study import TARGETS, COINS, week_lohi, run  # noqa: E402

FINAL = {"SOL": ("L1", 25, "S3", 1), "BTC": ("L1", 30, "S3", 1), "ETH": ("L1", 30, "S3", 1)}


def main():
    for coin, k in FINAL.items():
        sym, usd = COINS[coin]
        bars = [b[:5] for b in candles(sym, "5m", 300, 730)]
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, 730):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        lohi = week_lohi(bars)
        base = run(bars, fund, lohi, usd, TARGETS[k[0]], k[1], k[2], k[3])
        slip = run(bars, fund, lohi, usd, TARGETS[k[0]], k[1], k[2], k[3], slip_stop=0.05)
        print("ROB %s base %s | slip %s" % (coin, base, slip), flush=True)
        for name, rs in (("delay", [run(bars, fund, lohi, usd, TARGETS[k[0]], k[1], k[2], k[3], slip_stop=0.05, rng=random.Random(s), delay_max=6) for s in range(20)]),
                         ("startday", [run(bars[d * 288:], fund, (lohi[0][d * 288:], lohi[1][d * 288:]), usd, TARGETS[k[0]], k[1], k[2], k[3], slip_stop=0.05) for d in range(0, 60, 3)])):
            for y in ("y25", "y26"):
                v = sorted(r[y] for r in rs)
                print("ROB %s %s %s: median %.1f worst %.1f best %.1f losing %d of %d" % (coin, name, y, v[len(v) // 2], v[0], v[-1], sum(1 for x in v if x < 0), len(v)), flush=True)
            w = sorted(r["worst"] for r in rs)
            print("ROB %s %s worst trade median %.1f worst %.1f" % (coin, name, w[len(w) // 2], w[0]), flush=True)


if __name__ == "__main__":
    main()

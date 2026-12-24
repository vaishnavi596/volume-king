"""24 Dec study (owner: gold and silver move slowly, little profit or loss shown): the hedge ladder on GOLD (XAUTUSD) and SILVER
(SILVERUSD) past prices, both sides at once, to find which TP, range, average spacing and leverage suit each metal, and whether any
setting makes money. Same rules as ops/sol_hedge_backtest2.py: 5-minute Delta India candles, funding every 8 h when served, fees
0.05 % taker (entry, TP, stop) and 0.02 % maker (averages), first $15, averages $11 x1.1 spread evenly in the range, stop -range %
from the first entry, 15 min wait after a TP, 30 min after a stop. Added: isolated liquidation (0.5 % maintenance) - a side whose
loss eats its margin is closed at that price with the whole margin lost. Also the typical day of each coin (BTC, ETH, SOL, GOLD,
SILVER): median day range and median close-to-close move on daily candles. Read only, no key, no order."""
import json
import statistics
import sys
import time
import urllib.request

FEE, MAKER, MAINT = 0.0005, 0.0002, 0.005
UA = {"User-Agent": "botking-backtest"}
SYM = {"BTC": "BTCUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "GOLD": "XAUTUSD", "SILVER": "SILVERUSD"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode()).get("result") or []


def candles(sym, res, sec, days):
    out, end = [], int(time.time())
    start_all = end - days * 86400
    while end > start_all:
        start = max(start_all, end - 1990 * sec)
        rows = get("https://api.india.delta.exchange/v2/history/candles?resolution=%s&symbol=%s&start=%d&end=%d" % (res, sym, start, end))
        if not rows:
            break
        out += [(int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in rows]
        end = start - 1
    return sorted(set(out))


class Side:
    def __init__(self, s, lev, rng, n_avg, tp):
        self.s, self.lev, self.rng, self.n_avg, self.tpp = s, lev, rng, n_avg, tp
        self.sgn = 1 if s == "L" else -1
        self.step = rng / (n_avg + 0.5)
        self.q = self.cost = self.mg = 0.0
        self.first = None
        self.filled = 0
        self.wait_until = 0
        self.opened = 0
        self.booked = self.fees = self.gross = 0.0
        self.tp = self.stops = self.liqs = 0
        self.held = 0

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def open(self, t, px):
        self.first, self.filled, self.opened = px, 0, t
        self.q, self.cost, self.mg = 15.0 * self.lev / px, 15.0 * self.lev, 15.0
        f = self.cost * FEE
        self.booked -= f
        self.fees += f

    def close(self, t, px, why):
        g = self.sgn * (px * self.q - self.cost)
        if why == "liq":
            g = -self.mg
        f = px * self.q * FEE if why != "liq" else 0.0
        self.booked += g - f
        self.gross += g
        self.fees += f
        self.held += t - self.opened
        if why == "tp":
            self.tp += 1
        elif why == "stop":
            self.stops += 1
        else:
            self.liqs += 1
        self.wait_until = t + (900 if why == "tp" else 1800)
        self.q = self.cost = self.mg = 0.0
        self.first = None
        return why

    def liq_px(self):
        # isolated: loss reaches margin - maintenance of the notional
        avg = self.cost / self.q
        return avg - self.sgn * (self.mg - MAINT * self.cost) / self.q

    def bar(self, t, o, h, l, c):
        if not self.q:
            if t >= self.wait_until:
                self.open(t, o)
            return None
        stop = self.first * (1 - self.sgn * self.rng / 100)
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        while self.filled < self.n_avg:
            k = (1 - self.sgn * self.step / 100) if self.s == "L" else (1 + self.step / 100)
            lp = self.first * k ** (self.filled + 1)
            hit = (worst <= lp) if self.s == "L" else (worst >= lp)
            if not hit or ((self.s == "L" and lp <= stop) or (self.s == "S" and lp >= stop)):
                break
            lq = self.liq_px()
            if (self.s == "L" and lq >= lp) or (self.s == "S" and lq <= lp):
                break   # liquidated before this average
            m = 11.0 * 1.1 ** self.filled
            self.q += m * self.lev / lp
            self.cost += m * self.lev
            self.mg += m
            f = m * self.lev * MAKER
            self.booked -= f
            self.fees += f
            self.filled += 1
        lq = self.liq_px()
        if (self.s == "L" and lq >= stop) or (self.s == "S" and lq <= stop):
            if (self.s == "L" and worst <= lq) or (self.s == "S" and worst >= lq):
                return self.close(t, lq, "liq")
        if (self.s == "L" and worst <= stop) or (self.s == "S" and worst >= stop):
            return self.close(t, stop, "stop")
        tpp = (self.cost / self.q) * (1 + self.sgn * self.tpp / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            return self.close(t, tpp, "tp")
        return None


def run(bars, fund, lev, rng, n_avg, tp):
    sides = {"L": Side("L", lev, rng, n_avg, tp), "S": Side("S", lev, rng, n_avg, tp)}
    peak, worst, most_locked, fund_paid = 0.0, 0.0, 0.0, 0.0
    years = {}
    last_slot = None
    for t, o, h, l, c in bars:
        y = time.strftime("%Y", time.gmtime(t))
        yr = years.setdefault(y, {"start": sum(x.booked for x in sides.values())})
        for s in sides.values():
            s.bar(t, o, h, l, c)
        slot = t // 28800
        if fund is not None and slot != last_slot:
            last_slot = slot
            fr = fund.get(slot * 28800)
            if fr is not None:
                for s in sides.values():
                    if s.q:
                        pay = s.q * c * fr / 100 * s.sgn
                        s.booked -= pay
                        fund_paid += pay
        eq = sum(s.booked + s.upnl(c) for s in sides.values())
        peak = max(peak, eq)
        worst = min(worst, eq - peak)
        most_locked = max(most_locked, sum(s.mg for s in sides.values()))
        yr["end"] = sum(x.booked for x in sides.values())
    closes = sum(s.tp + s.stops + s.liqs for s in sides.values())
    gross = sum(s.gross for s in sides.values())
    fees = sum(s.fees for s in sides.values())
    return {"lev": lev, "range": rng, "avgs": n_avg, "tp_pct": tp, "net": round(sum(s.booked for s in sides.values()), 2),
            "tp": sum(s.tp for s in sides.values()), "stops": sum(s.stops for s in sides.values()), "liqs": sum(s.liqs for s in sides.values()),
            "per_side": {k: {"tp": s.tp, "stops": s.stops, "liqs": s.liqs, "net": round(s.booked, 2)} for k, s in sides.items()},
            "hours_per_trade": round(sum(s.held for s in sides.values()) / 3600 / closes, 1) if closes else None,
            "gross": round(gross, 2), "fees": round(fees, 2), "funding_paid": round(fund_paid, 2),
            "worst_fall_both": round(worst, 2), "most_locked": round(most_locked, 2), "money_needed": round(most_locked - worst, 2),
            "years": {y: round(v["end"] - v["start"], 2) for y, v in sorted(years.items())}}


def typical_day(days):
    out = {}
    for c, sym in SYM.items():
        try:
            d = candles(sym, "1d", 86400, days)
        except Exception as exc:
            out[c] = {"err": type(exc).__name__}
            continue
        if len(d) < 30:
            out[c] = {"days": len(d)}
            continue
        rng = [(h - l) / o * 100 for t, o, h, l, cl in d if o]
        mv = [abs(d[i][4] / d[i - 1][4] - 1) * 100 for i in range(1, len(d))]
        out[c] = {"days": len(d), "from": time.strftime("%Y-%m-%d", time.gmtime(d[0][0])), "median_day_range_pct": round(statistics.median(rng), 2),
                  "median_close_move_pct": round(statistics.median(mv), 2), "p90_day_range_pct": round(sorted(rng)[int(len(rng) * 0.9)], 2)}
        print("DAY %s %s" % (c, json.dumps(out[c])))
    return out


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 730
    res_all = {"typical_day": typical_day(days), "metals": {}}
    grid_lev, grid_rng, grid_avg, grid_tp = (5, 10, 15, 25), (3, 5, 8, 10, 15, 20, 30), (5, 10), (0.3, 0.5, 0.8, 1.0, 1.6)
    for coin in ("GOLD", "SILVER"):
        sym = SYM[coin]
        res = "5m"
        try:
            bars = candles(sym, "5m", 300, days)
            if len(bars) < 5000:
                raise RuntimeError("few")
        except Exception as exc:
            print("NOTE %s: 5-minute candles not served (%s) - hourly instead" % (coin, exc))
            bars, res = candles(sym, "1h", 3600, days), "1h"
        if not bars:
            print("NOTE %s: no candles" % coin)
            continue
        print("DATA %s %s %s: %d bars, %s -> %s" % (coin, sym, res, len(bars), time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])), time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0]))))
        fund = None
        try:
            fr = candles("FUNDING:" + sym, "1h", 3600, days)
            if fr:
                fund = {}
                for t, o, h, l, c in fr:
                    fund.setdefault((t // 28800) * 28800, c)
                print("FUNDING %s %d points" % (coin, len(fund)))
        except Exception as exc:
            print("NOTE %s: funding not served (%s)" % (coin, type(exc).__name__))
        rows = []
        for lev in grid_lev:
            for rng in grid_rng:
                for n in grid_avg:
                    for tp in grid_tp:
                        rows.append(run(bars, fund, lev, rng, n, tp))
        rows.sort(key=lambda r: -r["net"])
        res_all["metals"][coin] = {"res": res, "bars": len(bars), "from": time.strftime("%Y-%m-%d", time.gmtime(bars[0][0])),
                                   "to": time.strftime("%Y-%m-%d", time.gmtime(bars[-1][0])), "funding": fund is not None, "rows": rows}
        print("TOP %s (of %d):" % (coin, len(rows)))
        for r in rows[:12]:
            print("  %dx %d%% %davg TP%.1f: net $%.2f TP %d stop %d liq %d %.1fh/trade gross %.2f fees %.2f fund %.2f worst %.2f need %.2f years %s" % (
                r["lev"], r["range"], r["avgs"], r["tp_pct"], r["net"], r["tp"], r["stops"], r["liqs"], r["hours_per_trade"] or 0,
                r["gross"], r["fees"], r["funding_paid"], r["worst_fall_both"], r["money_needed"], r["years"]))
        pos = [r for r in rows if r["net"] > 0]
        print("POSITIVE %s: %d of %d" % (coin, len(pos), len(rows)))
    json.dump(res_all, open("metal_hedge_backtest.json", "w"), indent=1)


if __name__ == "__main__":
    main()

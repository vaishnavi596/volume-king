"""25 Dec "think away from the straight method" study (owner 11:27 / 11:28; study only, nothing changed anywhere).
SOL / BTC / ETH, Delta India 5-minute prices, 2 years, fees 0.05 % taker / 0.02 % maker, 8-hourly funding, no look-ahead
(votes from the engine's own code on data up to each bar). Hedge rules as the Demo: 10x, $10 + 8 averages $7.5 x1.1 in 10 %,
TP 1.6 %, spare money topped up. Choice on 2025 only (sum of the three coins), judged on 2026 per coin; random versions for luck.
Settings fixed before the run:
  L  (added after the wait run, owner 11:26): open a side only when the plain vote lean (more group votes up than down, no 3-of-4
     needed) points its way; and the same lean reversed. Random skips matched.
  1  sideways only: open new sides only while 1-hour ADX < 20, or < 25, or the last 24 h high-low < 4 %. Random skips matched.
  2  pay down the loser: when a side closes at TP, 50 % or 100 % of that win cuts the other side's losing position (partial close);
     compared with keeping the money (always-on).
  3  add on winners: one position with the plain lean when ADX >= 20, $10 x10, add $7.5 each time price moves s % further its way
     (s 1 or 2, at most 4 adds), stop trails d % from the best price (d 3 or 5), no averaging against. Random direction matched.
  4  pause the coin for 6, 24 or 72 h after a stop. Random pause after the same number of random closes.
  5  the owner's lots on the 2x / 3x crypto lines (3 of 4, no early trail): 1-3-6 (up after a loss, third loss stops the day, back to
     1 after a win, the day stops once it is in profit), beside 1-1-1 with the same stopping rules and plain 1 lot always."""
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import ce_copy as ce  # noqa: E402
from filter_study import candles  # noqa: E402

TAKER, MAKER, LEV, BASE, AVG, MULT, NAVG, RNG, TP = 0.0005, 0.0002, 10.0, 10.0, 7.5, 1.1, 8, 10.0, 1.6
IST = 19800


def yr(t):
    return time.strftime("%Y", time.gmtime(t))


def series(h1s, m5, coin, btc_t1=None):
    """per 5-minute bar: lean (+1/-1/0), ADX, T1; and the two filter lines' trades (engine's step_filter, 3 of 4, no trail)"""
    lean, adx, t1 = [], [], []
    lines = {"rr2": {"trail_at": 99.0}, "rr3": {"trail_at": 99.0, "rr": 3.0}}
    sides = {k: {"L": ce.new_side("L", 650.0), "S": ce.new_side("S", 650.0)} for k in lines}
    trades = {k: [] for k in lines}
    hi, hist = 0, []
    for k, b in enumerate(m5):
        t = b[0]
        hist.append(b)
        if len(hist) > 400:
            del hist[:100]
        while hi < len(h1s) and h1s[hi][0] + 3600 <= t + 300:
            hi += 1
        done = h1s[max(0, hi - 120):hi]
        if len(done) < 60:
            lean.append(0); adx.append(None); t1.append(None)
            continue
        hb = (t + 300) - (t + 300) % 3600
        part = []
        for x in reversed(hist):
            if x[0] < hb:
                break
            part.append(x)
        part.reverse()
        h1 = [list(x) for x in done]
        if part:
            h1.append([hb, part[0][1], max(x[2] for x in part), min(x[3] for x in part), part[-1][4], 0.0])
        v, a, atr = ce.votes(h1, hist[-150:], None, None, None, None, btc_t1[k] if btc_t1 else None)
        g, _s, up, dn = ce.group_votes(v)
        lean.append(1 if up > dn else (-1 if dn > up else 0))
        adx.append(a)
        t1.append(v.get("T1"))
        sg3 = ("UP" if up >= 3 else ("DOWN" if dn >= 3 else None), up, dn)
        path = [b[1], b[2], b[3], b[4]] if b[4] < b[1] else [b[1], b[3], b[2], b[4]]
        for name, fb in lines.items():
            out = []
            old = dict(ce.FB)
            ce.FB.update(fb)
            for p in path[:-1]:
                ce.step_filter(sides[name], p, t, sg3, a, atr, False, 0.059, 0.0, out, coin, fb=fb, track=name)
            ce.step_filter(sides[name], path[-1], t + 299, sg3, a, atr, True, 0.059, 0.0, out, coin, fb=fb, track=name)
            ce.FB.clear(); ce.FB.update(old)
            trades[name] += out
    return lean, adx, t1, trades


class Side:
    def __init__(self, s):
        self.s, self.sgn = s, (1 if s == "L" else -1)
        self.q = self.cost = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = 0.0
        self.tp = self.stops = self.opens = 0

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def open(self, px):
        self.first, self.n = px, 0
        st = RNG / (NAVG + 0.5)
        self.levels = [px * (1 - self.sgn * st / 100) ** (i + 1) if self.s == "L" else px * (1 + st / 100) ** (i + 1) for i in range(NAVG)]
        self.q, self.cost = BASE * LEV / px, BASE * LEV
        self.booked -= self.cost * TAKER
        self.opens += 1

    def close(self, t, px, why):
        net = self.sgn * (px * self.q - self.cost) - px * self.q * TAKER
        self.booked += net
        if why == "tp":
            self.tp += 1
        else:
            self.stops += 1
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = 0.0
        self.first = None
        return net

    def cut(self, px, money):
        """close part of a losing position so that the loss booked is about `money`"""
        u = self.upnl(px)
        if not self.q or u >= 0 or money <= 0:
            return 0.0
        f = min(1.0, money / -u)
        qd, cd = self.q * f, self.cost * f
        net = self.sgn * (px * qd - cd) - px * qd * TAKER
        self.q -= qd
        self.cost -= cd
        self.booked += net
        if self.q <= 1e-12:
            self.q = self.cost = 0.0
            self.first = None
        return net

    def bar(self, t, o, h, l, c, want):
        """returns 'tp' / 'stop' / None and the trade's booked part"""
        if not self.q:
            if t >= self.wait_until and want:
                self.open(c)
            return None, 0.0
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        passed = (lambda p: worst <= p) if self.s == "L" else (lambda p: worst >= p)
        sp = self.first * (1 - self.sgn * RNG / 100)
        while self.n < NAVG:
            lv = self.levels[self.n]
            if (self.s == "L" and lv <= sp) or (self.s == "S" and lv >= sp) or not passed(lv):
                break
            m = AVG * MULT ** self.n
            self.q += m * LEV / lv
            self.cost += m * LEV
            self.booked -= m * LEV * MAKER
            self.n += 1
        if passed(sp):
            return "stop", self.close(t, sp, "stop")
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            return "tp", self.close(t, tpp, "tp")
        return None, 0.0


def hedge(bars, fund, gate=None, paydown=0.0, pause_h=0, rand_pause=None, seed=0):
    """gate(i, side) -> may open; paydown = share of a TP win that cuts the other side's loser; pause after a stop (or random close)"""
    sides = {"L": Side("L"), "S": Side("S")}
    rnd = random.Random(seed)
    years, last_slot, pause_until, peak, worst, flat, pauses = {}, None, 0, 0.0, 0.0, 0, 0
    for i, (t, o, h, l, c) in enumerate(bars):
        y = years.setdefault(yr(t), {"start": sum(s.booked for s in sides.values())})
        for k, s in sides.items():
            if not s.q and t >= s.wait_until:
                flat += 1
            want = t >= pause_until and (gate(i, s) if gate else True)
            why, net = s.bar(t, o, h, l, c, want)
            if why == "tp" and paydown and net > 0:
                other = sides["S" if k == "L" else "L"]
                other.cut(c, paydown * net)
            hit = (why == "stop") if rand_pause is None else (why is not None and rnd.random() < rand_pause)
            if hit and pause_h:
                pause_until = t + pause_h * 3600
                pauses += 1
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
        y["end"] = sum(s.booked for s in sides.values())
    return {"net": round(sum(s.booked for s in sides.values()), 2), "years": {k: round(v["end"] - v["start"], 2) for k, v in sorted(years.items())},
            "tp": sum(s.tp for s in sides.values()), "stops": sum(s.stops for s in sides.values()), "opens": sum(s.opens for s in sides.values()),
            "flat": flat, "fall": round(worst, 2), "pauses": pauses}


def winners(bars, fund, lean, adx, s_pct, d_pct, rand=None, seed=0):
    """idea 3: one position with the move, adds on winners, trailing stop, no averaging against"""
    rnd = random.Random(seed)
    booked, q, cost, side, best, last_add, adds, wait = 0.0, 0.0, 0.0, 0, 0.0, 0.0, 0, 0
    years, last_slot, peak, worst, n, wins = {}, None, 0.0, 0.0, 0, 0
    for i, (t, o, h, l, c) in enumerate(bars):
        y = years.setdefault(yr(t), {"start": booked})
        if not q:
            if t >= wait and lean[i] and adx[i] is not None and adx[i] >= 20:
                side = lean[i] if rand is None else rnd.choice((1, -1))
                q, cost, best, last_add, adds = BASE * LEV / c, BASE * LEV, c, c, 0
                booked -= cost * TAKER
        else:
            fav, adv = (h, l) if side > 0 else (l, h)
            best = max(best, fav) if side > 0 else min(best, fav)
            stop = best * (1 - side * d_pct / 100)
            if (side > 0 and adv <= stop) or (side < 0 and adv >= stop):
                net = side * (stop * q - cost) - stop * q * TAKER
                booked += net
                n += 1
                wins += 1 if net > 0 else 0
                q = cost = 0.0
                wait = t + 1800
            else:
                while adds < 4 and ((side > 0 and fav >= last_add * (1 + s_pct / 100)) or (side < 0 and fav <= last_add * (1 - s_pct / 100))):
                    p = last_add * (1 + side * s_pct / 100)
                    q += AVG * LEV / p
                    cost += AVG * LEV
                    booked -= AVG * LEV * TAKER
                    last_add, adds = p, adds + 1
        slot = t // 28800
        if fund is not None and slot != last_slot:
            last_slot = slot
            fr = fund.get(slot * 28800)
            if fr is not None and q:
                booked -= q * c * fr / 100 * side
        eq = booked + (side * (c * q - cost) if q else 0.0)
        peak = max(peak, eq)
        worst = min(worst, eq - peak)
        y["end"] = booked
    return {"net": round(booked, 2), "years": {k: round(v["end"] - v["start"], 2) for k, v in sorted(years.items())}, "trades": n,
            "win_pct": round(100.0 * wins / n, 1) if n else None, "fall": round(worst, 2)}


def lots(trades, plan, stops=True):
    """idea 5: trades of all coins in time order, IST days; plan e.g. (1, 3, 6) or (1, 1, 1)"""
    rows = sorted(trades, key=lambda x: x["t"])
    day, k, losses, dpnl, stopped = None, 0, 0, 0.0, False
    total, peak, worst, days = 0.0, 0.0, 0.0, {}
    years = {}
    for r in rows:
        d = time.strftime("%Y-%m-%d", time.gmtime(r["t"] + IST))
        if d != day:
            day, k, losses, dpnl, stopped = d, 0, 0, 0.0, False
        if stops and stopped:
            continue
        lot = plan[min(k, len(plan) - 1)]
        p = r["pnl"] * lot
        total += p
        dpnl += p
        days[d] = days.get(d, 0.0) + p
        years[yr(r["t"])] = years.get(yr(r["t"]), 0.0) + p
        peak = max(peak, total)
        worst = min(worst, total - peak)
        if r["pnl"] > 0:
            k = 0
            if stops and dpnl > 0:
                stopped = True
        else:
            k += 1
            losses += 1
            if stops and losses >= 3:
                stopped = True
    return {"net": round(total, 2), "years": {k2: round(v, 2) for k2, v in sorted(years.items())}, "worst_day": round(min(days.values()), 2) if days else 0.0,
            "fall": round(worst, 2), "days": len(days)}


def main():
    days = 730
    data = {}
    for coin, sym in (("BTC", "BTCUSD"), ("ETH", "ETHUSD"), ("SOL", "SOLUSD")):
        m5 = candles(sym, "5m", 300, days)
        h1 = candles(sym, "1h", 3600, days + 40)
        fund = {}
        for x in candles("FUNDING:" + sym, "1h", 3600, days):
            fund.setdefault((x[0] // 28800) * 28800, x[4])
        data[coin] = (m5, h1, fund)
        print("DATA %s m5 %d" % (coin, len(m5)), flush=True)
    S = {}
    S["BTC"] = series(data["BTC"][1], data["BTC"][0], "BTC")
    bt = {data["BTC"][0][k][0]: S["BTC"][2][k] for k in range(len(data["BTC"][0]))}
    for c in ("ETH", "SOL"):
        S[c] = series(data[c][1], data[c][0], c, [bt.get(b[0]) for b in data[c][0]])
    print("SERIES done", flush=True)
    R = {}
    for c in ("SOL", "BTC", "ETH"):
        m5, _h, fund = data[c]
        bars = [b[:5] for b in m5]
        lean, adx, _t1, ftr = S[c]
        rng24 = []
        hi_, lo_ = [], []
        from collections import deque
        dq_h, dq_l = deque(), deque()
        for i, b in enumerate(bars):   # 24 h high-low % (rolling 288 bars, monotonic queues)
            while dq_h and bars[dq_h[-1]][2] <= b[2]:
                dq_h.pop()
            dq_h.append(i)
            while dq_l and bars[dq_l[-1]][3] >= b[3]:
                dq_l.pop()
            dq_l.append(i)
            while dq_h[0] <= i - 288:
                dq_h.popleft()
            while dq_l[0] <= i - 288:
                dq_l.popleft()
            rng24.append((bars[dq_h[0]][2] / bars[dq_l[0]][3] - 1) * 100 if i >= 288 else None)
        r = {}
        r["always"] = hedge(bars, fund)
        gates = {"lean": lambda i, s: lean[i] == s.sgn, "lean_rev": lambda i, s: lean[i] == -s.sgn,
                 "adx20": lambda i, s: adx[i] is not None and adx[i] < 20, "adx25": lambda i, s: adx[i] is not None and adx[i] < 25,
                 "rng4": lambda i, s: rng24[i] is not None and rng24[i] < 4.0}
        for name, g in gates.items():
            r[name] = hedge(bars, fund, gate=g)
            p = r[name]["opens"] / max(1, r[name]["flat"])
            for sd in (1, 2):
                rr = random.Random(100 + sd)
                r["rand_%s_s%d" % (name, sd)] = hedge(bars, fund, gate=lambda i, s, rr=rr, p=p: rr.random() < p)
        for k in (0.5, 1.0):
            r["paydown%g" % k] = hedge(bars, fund, paydown=k)
        for ph in (6, 24, 72):
            r["pause%d" % ph] = hedge(bars, fund, pause_h=ph)
            st = r["always"]["stops"] / max(1, r["always"]["stops"] + r["always"]["tp"])
            for sd in (1, 2):
                r["rand_pause%d_s%d" % (ph, sd)] = hedge(bars, fund, pause_h=ph, rand_pause=st, seed=sd)
        for s_ in (1.0, 2.0):
            for d_ in (3.0, 5.0):
                r["win_s%g_d%g" % (s_, d_)] = winners(bars, fund, lean, adx, s_, d_)
                for sd in (1, 2):
                    r["rand_win_s%g_d%g_s%d" % (s_, d_, sd)] = winners(bars, fund, lean, adx, s_, d_, rand=True, seed=sd)
        R[c] = (r, ftr)
        for k, v in r.items():
            print("ROW %s %s: %s" % (c, k, json.dumps(v)), flush=True)
    # idea 5: lots on the two lines, all coins together
    for name in ("rr2", "rr3"):
        tr = [x for c in R for x in R[c][1][name]]
        print("LINE %s trades %d" % (name, len(tr)), flush=True)
        for label, plan, st in (("plain1", (1,), False), ("111_rules", (1, 1, 1), True), ("136_rules", (1, 3, 6), True), ("136_norules", (1, 3, 6), False)):
            print("LOTS %s %s: %s" % (name, label, json.dumps(lots(tr, plan, st))), flush=True)


if __name__ == "__main__":
    main()

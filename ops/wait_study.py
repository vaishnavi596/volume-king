"""25 Dec "look at the direction and wait" study (owner 11:25). Study only.
Settings fixed before the run (written here):
  always      - the Demo: both sides open whenever flat.
  a_strict    - LONG opens only when the bot's 3-of-4 group vote says UP, SHORT only when it says DOWN.
  a_light     - a side opens unless the 3-of-4 vote points against it.
  b15 / b30   - averages held while price moved >= 1.5 % / 3 % against the side over the last 60 min; when the move slows below
                that, every average already passed is taken at the then price.
  a_strict+b15, a_light+b15.
  random controls: random entry skips with the same number of entries as a_strict / a_light, random average holds with the same
  share of held bars as b15 (2 seeds each).
Demo rules: 10x, $10 + 8 averages $7.5 x1.1 in a 10 % range, TP 1.6 %, stop 10 % from the first entry, spare money topped up
(no liquidation), fees 0.05 % taker / 0.02 % maker averages, 8-hourly funding, entry at the 5-minute close. Votes: the engine's own
code (ops/ce_copy.py) on the data up to that bar's close (no look-ahead); FUND / OI have no history (O group 0)."""
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import ce_copy as ce  # noqa: E402
from filter_study import candles  # noqa: E402

TAKER, MAKER, LEV, BASE, AVG, MULT, NAVG, RNG, TP = 0.0005, 0.0002, 10.0, 10.0, 7.5, 1.1, 8, 10.0, 1.6


def vote_series(h1s, m5, btc_t1=None):
    """3-of-4 signal per 5-minute bar (+1 / -1 / 0) and the bar's T1 vote"""
    sig, t1 = [], []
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
            sig.append(0)
            t1.append(None)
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
        sig.append(1 if up >= 3 else (-1 if dn >= 3 else 0))
        t1.append(v.get("T1"))
    return sig, t1


class Side:
    def __init__(self, s):
        self.s = s
        self.sgn = 1 if s == "L" else -1
        self.q = self.cost = 0.0
        self.first = None
        self.wait_until = 0
        self.booked = 0.0
        self.tp = self.stops = 0
        self.opens = 0
        self.held_bars = self.in_bars = 0

    def upnl(self, px):
        return self.sgn * (px * self.q - self.cost) if self.q else 0.0

    def open(self, px):
        self.first, self.n, self.owed = px, 0, 0
        st = RNG / (NAVG + 0.5)
        self.levels = [px * (1 - self.sgn * st / 100) ** (i + 1) if self.s == "L" else px * (1 + st / 100) ** (i + 1) for i in range(NAVG)]
        self.q, self.cost = BASE * LEV / px, BASE * LEV
        self.booked -= self.cost * TAKER
        self.opens += 1

    def close(self, t, px, why):
        self.booked += self.sgn * (px * self.q - self.cost) - px * self.q * TAKER
        if why == "tp":
            self.tp += 1
        else:
            self.stops += 1
        self.wait_until = t + (0 if why == "tp" else 1800)
        self.q = self.cost = 0.0
        self.first = None

    def fill(self, p, maker=True):
        m = AVG * MULT ** self.n
        self.q += m * LEV / p
        self.cost += m * LEV
        self.booked -= m * LEV * (MAKER if maker else TAKER)
        self.n += 1

    def bar(self, t, o, h, l, c, want, hold):
        if not self.q:
            if t >= self.wait_until and want:
                self.open(c)
            return
        self.in_bars += 1
        worst = l if self.s == "L" else h
        best = h if self.s == "L" else l
        sp = self.first * (1 - self.sgn * RNG / 100)
        passed = lambda p: (worst <= p) if self.s == "L" else (worst >= p)
        if hold:
            self.held_bars += 1
            k = self.n
            while k < NAVG and passed(self.levels[k]) and not ((self.s == "L" and self.levels[k] <= sp) or (self.s == "S" and self.levels[k] >= sp)):
                k += 1
            self.owed = max(getattr(self, "owed", 0), k)   # averages passed while held
        else:
            owed = getattr(self, "owed", 0)
            while self.n < min(owed, NAVG):   # missed while held: taken now at the close (market)
                self.fill(c, maker=False)
            self.owed = 0
            while self.n < NAVG:
                lv = self.levels[self.n]
                if (self.s == "L" and lv <= sp) or (self.s == "S" and lv >= sp) or not passed(lv):
                    break
                self.fill(lv)
        if passed(sp):
            self.close(t, sp, "stop")
            return
        tpp = (self.cost / self.q) * (1 + self.sgn * TP / 100)
        if (self.s == "L" and best >= tpp) or (self.s == "S" and best <= tpp):
            self.close(t, tpp, "tp")


def run(bars, fund, sig, entry="always", hold_pct=None, p_skip=None, p_hold=None, seed=0):
    sides = {"L": Side("L"), "S": Side("S")}
    rnd = random.Random(seed)
    peak = worst = 0.0
    years = {}
    last_slot = None
    flat = 0
    for i, (t, o, h, l, c) in enumerate(bars):
        y = time.strftime("%Y", time.gmtime(t))
        yr = years.setdefault(y, {"start": sum(s.booked for s in sides.values())})
        mv = (c / bars[i - 12][4] - 1) * 100 if i >= 12 else 0.0
        for s in sides.values():
            if entry == "always":
                want = True
            elif entry == "a_strict":
                want = sig[i] == s.sgn
            elif entry == "a_light":
                want = sig[i] != -s.sgn
            else:   # random skip
                want = rnd.random() >= p_skip
            if not s.q and t >= s.wait_until:
                flat += 1
            if hold_pct is not None:
                hold = (-mv if s.s == "L" else mv) >= hold_pct
            elif p_hold is not None:
                hold = rnd.random() < p_hold
            else:
                hold = False
            s.bar(t, o, h, l, c, want, hold)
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
        yr["end"] = sum(s.booked for s in sides.values())
    return {"net": round(sum(s.booked for s in sides.values()), 2), "years": {k: round(v["end"] - v["start"], 2) for k, v in sorted(years.items())},
            "tp": sum(s.tp for s in sides.values()), "stops": sum(s.stops for s in sides.values()), "opens": sum(s.opens for s in sides.values()),
            "flat": flat, "held": sum(s.held_bars for s in sides.values()), "inb": sum(s.in_bars for s in sides.values()), "fall": round(worst, 2)}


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
        print("DATA %s m5 %d h1 %d" % (coin, len(m5), len(h1)), flush=True)
    sig, t1 = {}, {}
    sig["BTC"], t1["BTC"] = vote_series(data["BTC"][1], data["BTC"][0])
    bt = {data["BTC"][0][k][0]: t1["BTC"][k] for k in range(len(t1["BTC"]))}
    for c in ("ETH", "SOL"):
        m5 = data[c][0]
        sig[c], _ = vote_series(data[c][1], m5, [bt.get(b[0]) for b in m5])
        print("VOTES %s up %d down %d" % (c, sig[c].count(1), sig[c].count(-1)), flush=True)
    for c in ("SOL", "BTC", "ETH"):
        m5, _h, fund = data[c]
        bars = [b[:5] for b in m5]
        rows = {}
        rows["always"] = run(bars, fund, sig[c])
        for e in ("a_strict", "a_light"):
            rows[e] = run(bars, fund, sig[c], entry=e)
        for hp in (1.5, 3.0):
            rows["b%g" % hp] = run(bars, fund, sig[c], hold_pct=hp)
        for e in ("a_strict", "a_light"):
            rows[e + "+b1.5"] = run(bars, fund, sig[c], entry=e, hold_pct=1.5)
        for e in ("a_strict", "a_light"):
            r = rows[e]
            p = 1 - r["opens"] / max(1, r["flat"])
            for sd in (1, 2):
                rows["rand_skip_%s_s%d" % (e, sd)] = run(bars, fund, sig[c], entry="rand", p_skip=p, seed=sd)
        r = rows["b1.5"]
        ph = r["held"] / max(1, r["inb"])
        for sd in (1, 2):
            rows["rand_hold_s%d" % sd] = run(bars, fund, sig[c], p_hold=ph, seed=sd)
        for k, r in rows.items():
            print("ROW %s %s: net %.2f %s | TP %d stop %d | opens %d | held %d/%d | fall %.2f" % (c, k, r["net"], r["years"], r["tp"], r["stops"], r["opens"], r["held"], r["inb"], r["fall"]), flush=True)


if __name__ == "__main__":
    main()

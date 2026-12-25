"""25 Dec 2026: five methods from outside research on Delta India prices, SOL / BTC / ETH, 25 Dec 2024 - 25 Dec 2026 00:00 UTC.
Rules, costs and the pass test were written down BEFORE this run in the note crypto-outside-research-2026-12-25.md and are not tuned here:
 1A/1B daily close breakout, 5 look-backs 10/20/30/60/90, stop at the channel's middle (ratchets), size 25 % / 90-day volatility, max 2x;
       1A long only, 1B long and short
 2     market = mean daily change of the three; every 5th day (all five start days, averaged) long all three for 5 days when the market's
       28-day change is in the top third of all its 28-day changes so far, else cash
 3     4-hour close at a 42-bar high / low -> long / short, stop 2.5 x ATR(14) from the best close, risk 1 % of $100, max 2x
 4A/4B 30-minute close 4 % or more under the one before -> long $10 for 24 h (4B: also a 5 % stop)
 5     1A, but no new long while the 7-day mean funding is above 90 % of its own last 180 days
$100 a coin, no compounding. Decision on a closed bar, trade at the next 5-minute open. Cost a side 0.059 % (taker + 18 % GST) + 0.02 %
slippage, real funding; also at double cost. PASS = all three coins together up in both years, up at double cost, better than 95 % of 200
copies of the same trades moved to random times, largest fall under 25 % of the $300.
Read only: public prices, no key, no order."""
import json
import sys
import time
import urllib.request

import numpy as np

DAY = 86400
S0 = 1735084800          # 25 Dec 2024 00:00 UTC
MID = S0 + 365 * DAY     # 25 Dec 2025
E0 = S0 + 730 * DAY      # 25 Dec 2026
PRE = 20 * DAY           # 5-minute bars before the start, for the 4-hour rule
COST = 0.00059 + 0.0002
COINS = ("SOL", "BTC", "ETH")
API = "https://api.india.delta.exchange/v2"


def get(url):
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "botking-backtest"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 * (k + 1))
    raise RuntimeError("%s: %s" % (url, err))


def candles(sym, res, sec, start, end):
    out, a = {}, start
    while a < end:
        b = min(end, a + 1900 * sec)
        for x in get("%s/history/candles?resolution=%s&symbol=%s&start=%d&end=%d" % (API, res, sym, a, b)).get("result") or []:
            if x.get("close") is not None:
                out[int(x["time"])] = tuple(float(x[k]) for k in ("open", "high", "low", "close"))
        a = b
    return out


def load():
    d = {}
    for c in COINS:
        s = c + "USD"
        p = get("%s/products/%s" % (API, s)).get("result") or {}
        five = {t: v for t, v in candles(s, "5m", 300, S0 - PRE, E0).items() if S0 - PRE <= t < E0}
        day = candles(s, "1d", DAY, S0 - 1500 * DAY, S0)
        fund = candles("FUNDING:" + s, "1h", 3600, S0 - 200 * DAY, E0)
        oi = candles("OI:" + s, "1d", DAY, S0 - 200 * DAY, E0)
        d[c] = {"five": five, "day": day, "fund": fund, "oi": oi,
                "spec": {k: p.get(k) for k in ("contract_value", "taker_commission_rate", "maker_commission_rate")}}
    return d


def grid(five, a, b):
    """5-minute bars on an even grid; a missing bar repeats the last close."""
    n = (b - a) // 300
    g = np.zeros((n, 4))
    last, miss = None, 0
    for i in range(n):
        v = five.get(a + i * 300)
        if v is None:
            miss += 1
            if last is None:
                v = five[min(five)]
                v = (v[0],) * 4
            else:
                v = (last,) * 4
        g[i] = v
        last = v[3]
    return g, miss


def simulate(q, px, end_px, frate, adj=None, cost=COST):
    """q[i] = units held during bar i, changed at that bar's open. Returns the running profit in $ (one value a bar) and fees."""
    nxt = np.append(px[1:], end_px)
    pnl = q * (nxt - px)
    dq = np.abs(np.diff(np.concatenate(([0.0], q, [0.0]))))
    fee = dq[:-1] * px * cost
    fee[-1] += dq[-1] * end_px * cost
    pnl = pnl - fee - q * px * frate
    if adj is not None:
        pnl = pnl + adj
    return np.cumsum(pnl), float(fee.sum())


# ---- rules: each returns q (units per 5-minute bar of the test) for one coin ----
def donchian_signal(cl, n, short, block=None):
    """cl = daily closes (oldest first). sig[i] = position decided at the close of day i."""
    sig = np.zeros(len(cl))
    pos, stop = 0, 0.0
    for i in range(len(cl)):
        if i + 1 < n:
            continue
        w = cl[i + 1 - n:i + 1]
        hi, lo = w.max(), w.min()
        mid, c = (hi + lo) / 2, cl[i]
        if pos == 1:
            stop = max(stop, mid)
            if c < stop:
                pos = 0
        elif pos == -1:
            stop = min(stop, mid)
            if c > stop:
                pos = 0
        if pos == 0:
            if c >= hi and not (block is not None and block[i]):
                pos, stop = 1, mid
            elif short and c <= lo:
                pos, stop = -1, mid
        sig[i] = pos
    return sig


def rule1(cl, first, px, short, block=None, lot=None):
    """first = index in cl of the first test day. Decision of day first-1 trades at test bar 0."""
    sigs = np.array([donchian_signal(cl, n, short, block) for n in (10, 20, 30, 60, 90)])
    ret = np.append(0.0, cl[1:] / cl[:-1] - 1)
    q = np.zeros(len(px))
    cur, last_sum = 0.0, None
    for d in range(len(px) // 288):
        i, b = first - 1 + d, d * 288
        vol = ret[i - 89:i + 1].std(ddof=1) * np.sqrt(365)
        s = sigs[:, i]
        tgt = 100.0 * s.mean() * min(2.0, 0.25 / vol)
        now = cur * px[b]
        key = tuple(s)
        if key != last_sum or (now and abs(tgt - now) / abs(now) > 0.2):
            cur = tgt / px[b]
            if lot:
                cur = round(cur / lot) * lot
        last_sum = key
        q[b:b + 288] = cur
    trades = 0
    for s in sigs:
        x = s[first - 1:first - 1 + len(px) // 288]
        trades += int(((x != 0) & (np.append(0, x[:-1]) != x)).sum())
    return q, trades


def rule2_plan(mret, first, ndays):
    """mret = the market's daily change. want[d][o] = hold on test day d for start day o."""
    idx = np.cumprod(1 + mret)
    r28 = np.full(len(idx), np.nan)
    r28[28:] = idx[28:] / idx[:-28] - 1
    want = np.zeros((ndays, 5), bool)
    for o in range(5):
        on = False
        for d in range(ndays):
            i = first - 1 + d
            if d == 0 or d % 5 == o:   # day 0 opens every start day once, then each keeps its own 5-day step
                h = r28[28:i + 1]
                on = bool(r28[i] >= np.quantile(h, 2 / 3))
            want[d, o] = on
    return want


def rule2(want, px):
    q = np.zeros(len(px))
    trades = 0
    for o in range(5):
        cur = 0.0
        for d in range(want.shape[0]):
            b = d * 288
            if want[d, o] and not cur:
                cur = 20.0 / px[b]
                trades += 1
            elif not want[d, o]:
                cur = 0.0
            q[b:b + 288] += cur
    return q, trades


def rule3(g, pre, px):
    """g = 5-minute grid including the bars before the test."""
    n = len(g) // 48
    x = g[:n * 48].reshape(n, 48, 4)
    hi, lo, cl = x[:, :, 1].max(1), x[:, :, 2].min(1), x[:, -1, 3]
    pc = np.append(cl[0], cl[:-1])
    tr = np.maximum(hi - lo, np.maximum(abs(hi - pc), abs(lo - pc)))
    q = np.zeros(len(px))
    pos, cur, best, stop, trades = 0, 0.0, 0.0, 0.0, 0
    for i in range(42, n):
        atr, c = tr[i - 13:i + 1].mean(), cl[i]
        b = (i + 1) * 48 - pre
        if pos:
            best = max(best, c) if pos == 1 else min(best, c)
            s = best - pos * 2.5 * atr
            stop = max(stop, s) if pos == 1 else min(stop, s)
            if (c < stop) if pos == 1 else (c > stop):
                pos, cur = 0, 0.0
        if not pos and b >= 0 and b < len(px):
            w = cl[i - 41:i + 1]
            pos = 1 if c >= w.max() else (-1 if c <= w.min() else 0)
            if pos:
                best, stop = c, c - pos * 2.5 * atr
                cur = pos * min(200.0, 1.0 / (2.5 * atr / c)) / px[b]
                trades += 1
        if 0 <= b < len(px):
            q[b:b + 48] = cur
    return q, trades


def rule4(g, pre, px, stop_pct=None):
    cl = g[:, 3][5::6]
    q, adj = np.zeros(len(px)), np.zeros(len(px))
    free, trades = 0, []
    t = g[pre:]
    for k in range(1, len(cl)):
        b = (k + 1) * 6 - pre
        if b < 0 or b >= len(px) or b < free or cl[k] / cl[k - 1] - 1 > -0.04:
            continue
        e, u = min(b + 288, len(px)), 10.0 / px[b]
        free = b + 288
        done = False
        if stop_pct:
            sp = px[b] * (1 - stop_pct)
            for j in range(b, e):
                if t[j, 2] <= sp:
                    fill = min(sp, px[j])
                    q[b:j + 1] = u
                    nx = px[j + 1] if j + 1 < len(px) else t[j, 3]
                    adj[j] += u * (fill - nx)
                    trades.append((b, fill / px[b] - 1))
                    done = True
                    break
        if not done:
            q[b:e] = u
            trades.append((b, (px[e] if e < len(px) else t[-1, 3]) / px[b] - 1))
    return q, adj, trades


def shifted(q, px, off):
    """the same holdings (size in $ at the start of each, length, direction, order) moved off bars later, wrapping round."""
    n = len(q)
    cut = np.flatnonzero(np.diff(q)) + 1
    st = np.concatenate(([0], cut))
    en = np.concatenate((cut, [n]))
    out = np.zeros(n)
    for a, b in zip(st, en):
        if q[a] == 0:
            continue
        usd = q[a] * px[a]
        a2, b2 = a + off, b + off
        if a2 >= n:
            a2, b2 = a2 - n, b2 - n
        out[a2:min(b2, n)] = usd / px[a2]
        if b2 > n:
            out[0:b2 - n] = usd / px[0]
    return out


def fall(eq, base):
    e = base + np.concatenate(([0.0], eq))
    pk = np.maximum.accumulate(e)
    return float((e / pk - 1).min() * 100)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--local":
        raw = json.load(open(sys.argv[2]))
        data = {c: {k: ({int(t): tuple(v) for t, v in x.items()} if k != "spec" else x) for k, x in raw[c].items()} for c in COINS}
    else:
        data = load()
        json.dump(data, open("outside_data.json", "w"))
    n = (E0 - S0) // 300
    pre = PRE // 300
    half = (MID - S0) // 300
    G, PX, ENDPX, FR, CL, FIRST, BLOCK, LOT = {}, {}, {}, {}, {}, {}, {}, {}
    for c in COINS:
        d = data[c]
        G[c], miss = grid(d["five"], S0 - PRE, E0)
        PX[c], ENDPX[c] = G[c][pre:, 0], G[c][-1, 3]
        hist = {t: v[3] for t, v in d["day"].items() if t < S0}
        dcl = G[c][:, 3].reshape(-1, 288)[:, -1]
        for i, v in enumerate(dcl[PRE // DAY:]):
            hist[S0 + i * DAY] = v
        days = sorted(hist)
        a = S0 // DAY
        # keep only the unbroken run of days that ends at the last test day
        k = len(days) - 1
        while k > 0 and days[k] - days[k - 1] == DAY:
            k -= 1
        days = days[k:]
        CL[c] = np.array([hist[t] for t in days])
        FIRST[c] = days.index(a * DAY)
        # funding: the first hourly value of each 8-hour slot, in %, paid at the slot's first bar (as the earlier studies)
        slot = {}
        for t in sorted(d["fund"]):
            slot.setdefault(t // 28800, d["fund"][t][3] / 100)
        fr = np.zeros(n)
        for i in range(0, n, 96):
            fr[i] = slot.get((S0 + i * 300) // 28800, 0.0)
        FR[c] = fr
        LOT[c] = float(d["spec"].get("contract_value") or 0)
        # rule 5: 7-day mean funding known at each day's close
        blk = np.zeros(len(days), bool)
        m7 = {}
        for i, t in enumerate(days):
            e = (t + DAY) // 28800
            v = [slot[s] for s in range(e - 21, e) if s in slot]
            if len(v) >= 18:
                m7[i] = float(np.mean(v))
            h = [m7[j] for j in range(max(0, i - 179), i + 1) if j in m7]
            if i in m7 and len(h) >= 90:
                blk[i] = m7[i] > np.quantile(h, 0.9)
        BLOCK[c] = blk
        print("DATA %s bars %d missing %d | daily history before the test %d days | funding %d slots from %s | OI daily rows %d from %s | spec %s | block days in test %d of 730" % (
            c, n, miss, FIRST[c], len(slot), time.strftime("%Y-%m-%d", time.gmtime(min(slot) * 28800)) if slot else None, len(d["oi"]),
            time.strftime("%Y-%m-%d", time.gmtime(min(d["oi"]))) if d["oi"] else None, d["spec"], int(blk[FIRST[c] - 1:FIRST[c] + 729].sum())), flush=True)
    m = min(FIRST.values())
    rets = []
    for c in COINS:
        x = CL[c][FIRST[c] - m:]
        rets.append(np.append(0.0, x[1:] / x[:-1] - 1))
    want = rule2_plan(np.mean(rets, 0), m, 730)
    res = {}

    def add(name, qs, trades, adjs=None):
        res[name] = (qs, trades, adjs or {c: None for c in COINS})

    r = {c: rule1(CL[c], FIRST[c], PX[c], False) for c in COINS}
    add("1A", {c: r[c][0] for c in COINS}, {c: r[c][1] for c in COINS})
    r = {c: rule1(CL[c], FIRST[c], PX[c], True) for c in COINS}
    add("1B", {c: r[c][0] for c in COINS}, {c: r[c][1] for c in COINS})
    r = {c: rule2(want, PX[c]) for c in COINS}
    add("2", {c: r[c][0] for c in COINS}, {c: r[c][1] for c in COINS})
    r = {c: rule3(G[c], pre, PX[c]) for c in COINS}
    add("3", {c: r[c][0] for c in COINS}, {c: r[c][1] for c in COINS})
    for nm, sp in (("4A", None), ("4B", 0.05)):
        r = {c: rule4(G[c], pre, PX[c], sp) for c in COINS}
        add(nm, {c: r[c][0] for c in COINS}, {c: len(r[c][2]) for c in COINS}, {c: r[c][1] for c in COINS})
        for c in COINS:
            print("EVENTS %s %s %s" % (nm, c, [(time.strftime("%Y-%m-%d %H:%M", time.gmtime(S0 + b * 300)), round(x * 100, 2)) for b, x in r[c][2]]))
    r = {c: rule1(CL[c], FIRST[c], PX[c], False, BLOCK[c]) for c in COINS}
    add("5", {c: r[c][0] for c in COINS}, {c: r[c][1] for c in COINS})
    if all(LOT.values()):
        for nm, sh in (("1A-lots", False), ("1B-lots", True)):
            r = {c: rule1(CL[c], FIRST[c], PX[c], sh, None, LOT[c]) for c in COINS}
            add(nm, {c: r[c][0] for c in COINS}, {c: r[c][1] for c in COINS})
    add("HOLD", {c: np.full(n, 100.0 / PX[c][0]) for c in COINS}, {c: 1 for c in COINS})
    rnd = np.random.default_rng(20261225)
    offs = rnd.integers(1, n, 200)
    out = {}
    for name, (qs, trades, adjs) in res.items():
        eq, fees, eq2 = {}, {}, {}
        for c in COINS:
            eq[c], fees[c] = simulate(qs[c], PX[c], ENDPX[c], FR[c], adjs[c])
            eq2[c], _ = simulate(qs[c], PX[c], ENDPX[c], FR[c], adjs[c], 2 * COST)
        tot = sum(eq.values())
        rn = None
        if name != "HOLD" and "lots" not in name:
            v = [sum(simulate(shifted(qs[c], PX[c], int(o)), PX[c], ENDPX[c], FR[c])[0][-1] for c in COINS) for o in offs]
            rn = {"beat_pct": round(100.0 * np.mean(np.array(v) < tot[-1]), 1), "median": round(float(np.median(v)), 2), "p95": round(float(np.quantile(v, 0.95)), 2)}
        for c in COINS:
            e = eq[c]
            held = float((qs[c] != 0).mean() * 100)
            print("ROW %s %s: net %.2f | y1 %.2f y2 %.2f | double cost %.2f | fall %.1f%% | trades %d | fees %.2f | in market %.0f%% | mean size $%.0f" % (
                name, c, e[-1], e[half - 1], e[-1] - e[half - 1], eq2[c][-1], fall(e, 100), trades[c], fees[c], held, np.abs(qs[c] * PX[c]).mean()))
        y1, y2, dbl, fl = tot[half - 1], tot[-1] - tot[half - 1], sum(eq2[c][-1] for c in COINS), fall(tot, 300)
        ok = bool(rn and y1 > 0 and y2 > 0 and dbl > 0 and rn["beat_pct"] > 95 and fl > -25)
        print("SUM %s: net %.2f | y1 %.2f y2 %.2f | double cost %.2f | fall %.1f%% of $300 | random %s | %s" % (name, tot[-1], y1, y2, dbl, fl, rn, "PASS" if ok else "no pass"), flush=True)
        out[name] = {"net": tot[-1], "y1": y1, "y2": y2, "double": dbl, "fall": fl, "random": rn, "pass": ok, "month": [round(float(tot[min(n, (k + 1) * 30 * 288) - 1]), 2) for k in range(25)]}
        print("PATH %s every 30 days: %s" % (name, out[name]["month"]))
    json.dump(out, open("outside_study.json", "w"))


if __name__ == "__main__":
    main()

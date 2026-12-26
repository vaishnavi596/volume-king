"""Gold on 15-minute bars (study only, read only, public prices, no key, no bot change).
Part 0 data + check against Delta XAUTUSD; Part 1 corrections; Part 2 RSI(14) crossings and RSI with corrections;
Part 3 simple rules picked on one year and checked on the other, against random entries.
Everything is in log price; an up-move and its mirror (down-move) go through the same code."""
import csv, io, json, os, sys, time, urllib.request, zipfile, datetime as dt
import numpy as np

UTC = dt.timezone.utc
NOW = int(time.time()) // 900 * 900
SIZES = [0.01, 0.02, 0.03, 0.05]
LV = [0.2, 0.3, 0.382, 0.4, 0.5, 0.62, 1.0]
COST = 2 * (0.0005 + 0.0002)      # taker 0.05 % + slippage 0.02 %, both sides
rng = np.random.default_rng(7)
P = lambda *a: print(*a, flush=True)


# ------------------------------------------------------------ data
def raw(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "study"}), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404, 451):
                return None
        except Exception:
            pass
        time.sleep(2 + 3 * i)
    return None


def delta(sym, days=760):
    out, end, empty = {}, NOW, 0
    stop = end - days * 86400
    while end > stop and empty < 2:
        start = max(stop, end - 1990 * 900)
        b = raw("https://api.india.delta.exchange/v2/history/candles?resolution=15m&symbol=%s&start=%d&end=%d" % (sym, start, end))
        rows = (json.loads(b).get("result") or []) if b else []
        empty = 0 if rows else empty + 1
        for x in rows:
            out[int(x["time"])] = [float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]), float(x.get("volume") or 0)]
        end = start - 1
    return out


def vision(sym, years, kind="spot"):
    """data.binance.vision, Binance's public price archive: monthly zips, daily zips for the running month."""
    out, base = {}, "https://data.binance.vision/data/%s" % kind
    d1 = dt.datetime.fromtimestamp(NOW, UTC).date()
    y, m = d1.year - years, d1.month
    names = []
    while (y, m) < (d1.year, d1.month):
        names.append("%s/monthly/klines/%s/15m/%s-15m-%04d-%02d.zip" % (base, sym, sym, y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    names += ["%s/daily/klines/%s/15m/%s-15m-%04d-%02d-%02d.zip" % (base, sym, sym, d1.year, d1.month, k) for k in range(1, d1.day)]
    miss = 0
    for n in names:
        b = raw(n)
        if not b:
            miss += 1
            continue
        z = zipfile.ZipFile(io.BytesIO(b))
        for r in csv.reader(io.StringIO(z.read(z.namelist()[0]).decode())):
            if not r[0].isdigit():
                continue
            t = int(r[0])
            while t > 10 ** 11:
                t //= 1000
            out[t] = [float(v) for v in r[1:6]]
    P("  %s %s: files %d, missing %d, bars %d" % (kind, sym, len(names), miss, len(out)))
    return out


def arr(d):
    t = np.array(sorted(d), dtype=np.int64)
    a = np.array([d[k] for k in t])
    return t, a


class S:
    """one price series in log price with RSI"""
    def __init__(s, t, a):
        s.t = t
        s.o, s.h, s.l, s.c = [np.log(a[:, k]) for k in range(4)]
        s.v = a[:, 4]
        px = a[:, 3]
        s.rsi, s.rsib = wilder(px), cutler(px)
        s.ema200 = ema(s.c, 800)       # 200 one-hour bars

    def flip(s):
        q = object.__new__(S)
        q.t, q.o, q.h, q.l, q.c, q.v = s.t, -s.o, -s.l, -s.h, -s.c, s.v
        q.rsi, q.rsib, q.ema200 = 100 - s.rsi, 100 - s.rsib, -s.ema200
        return q


def ema(x, n):
    k, e, out = 2 / (n + 1), x[0], np.empty(len(x))
    for i, v in enumerate(x):
        e = v * k + e * (1 - k)
        out[i] = e
    return out


def wilder(c, n=14):
    d = np.diff(c, prepend=c[0])
    g, l = np.maximum(d, 0), np.maximum(-d, 0)
    out = np.full(len(c), 50.0)
    ag, al = g[1:n + 1].mean(), l[1:n + 1].mean()
    for i in range(n + 1, len(c)):
        ag, al = (ag * (n - 1) + g[i]) / n, (al * (n - 1) + l[i]) / n
        out[i] = 100 - 100 / (1 + ag / al) if al > 0 else (100.0 if ag > 0 else 50.0)
    return out


def cutler(c, n=14):       # the bot's own rsi(): plain average of 14 changes
    d = np.diff(c, prepend=c[0])
    g = np.convolve(np.maximum(d, 0), np.ones(n), "full")[:len(c)]
    l = np.convolve(np.maximum(-d, 0), np.ones(n), "full")[:len(c)]
    with np.errstate(divide="ignore", invalid="ignore"):
        r = 100 - 100 / (1 + g / l)
    r = np.where(l <= 1e-12, np.where(g > 1e-12, 100.0, 50.0), r)
    r[:n + 1] = 50
    return r


# ------------------------------------------------------------ part 1: moves and corrections
def peaks(s, S_):
    """causal zigzag of size S_ (log): every running high of every up-move that is at least S_ big. (iH, H, L, leg id)"""
    th = np.log(1 + S_)
    out, leg = [], 0
    d, hi, lo, ih, il = 0, s.h[0], s.l[0], 0, 0
    org = lo
    for i in range(1, len(s.t)):
        h, l, c = s.h[i], s.l[i], s.c[i]
        if d >= 0:
            if d == 0 and l < lo:
                lo, il = l, i
            if h > hi:
                if d == 1:
                    out.append((ih, hi, org, leg))
                hi, ih = h, i
            if d == 0 and hi - lo >= th and ih > il:
                d, org, leg = 1, lo, leg + 1
            low = c if ih == i else l
            if hi - low >= th:
                if d == 1:
                    out.append((ih, hi, org, leg))
                d, lo, il = -1, low, i
        else:
            if l < lo:
                lo, il = l, i
            up = c if il == i else h
            if up - lo >= th:
                d, org, leg, hi, ih = 1, lo, leg + 1, up, i
    return out


def fate(s, pk):
    """what followed each high: how much of the move was given back before a new high. Keeps those that gave back 10 % or more."""
    ev, n = [], len(s.t)
    for ih, H, L, leg in pk:
        size, j, w, mn, jm, end = H - L, ih, 64, s.c[ih], ih, None
        touch = {}
        a = ih + 1
        while a < n:
            b = min(n, a + w)
            hh, ll = s.h[a:b] > H, s.l[a:b] <= L
            kh = int(hh.argmax()) if hh.any() else 10 ** 9
            kl = int(ll.argmax()) if ll.any() else 10 ** 9
            k = min(kh, kl)
            stop = a + k if k < 10 ** 9 else b      # the bar of the new high itself is not counted in the depth
            seg = s.l[a:stop + (1 if kl <= kh and kl < 10 ** 9 else 0)]
            if len(seg):
                for x in [0.1] + LV:
                    if x not in touch:
                        q = seg <= H - x * size + (1e-12 if x == 1 else 0)
                        if q.any():
                            touch[x] = a + int(q.argmax())
                m = int(seg.argmin())
                if seg[m] < mn:
                    mn, jm = seg[m], a + m
            if k < 10 ** 9:
                end = ("FULL" if kl <= kh else "NH", a + k)
                break
            a, w = b, w * 4
        if 0.1 in touch:
            ev.append(dict(ih=ih, H=H, L=L, leg=leg, size=size, depth=min((H - mn) / size, 1.0), jm=jm, end=end, touch=touch,
                           rp=float(s.rsi[max(0, ih - 3):ih + 1].max())))
    return ev


def shuffled(s, idx):
    """same bars, order thrown in the air: what plain chance gives with the same candle sizes"""
    pc = np.concatenate([[s.o[0]], s.c[:-1]])
    r = np.stack([s.o - pc, s.h - pc, s.l - pc, s.c - pc], 1)[idx][rng.permutation(len(idx))]
    base = np.concatenate([[0], np.cumsum(r[:-1, 3])])
    a = np.exp(np.stack([r[:, 0] + base, r[:, 1] + base, r[:, 2] + base, r[:, 3] + base, 0 * base], 1))
    a[:, 4] = 0
    return S(s.t[idx], a)


def pct(a, b):
    return 100.0 * a / b if b else float("nan")


def reach(ev):
    return [pct(sum(x in e["touch"] for e in ev), len(ev)) for x in LV]


def yr_sel(s, ev, a, b):
    return [e for e in ev if a <= s.t[e["ih"]] < b]


# ------------------------------------------------------------ trades
def run(s, i, side, sl, tp, maxb):
    """enter at close of bar i; sl/tp are log distances; the stop is taken first if both are in one bar. Returns (gross log result, exit bar)"""
    n = len(s.t)
    e, a, end = s.c[i], i + 1, min(n, i + 1 + maxb)
    w = 48
    while a < end:
        b = min(end, a + w)
        if side > 0:
            x, y = s.l[a:b] <= e - sl, s.h[a:b] >= e + tp
        else:
            x, y = s.h[a:b] >= e + sl, s.l[a:b] <= e - tp
        kx = int(x.argmax()) if x.any() else 10 ** 9
        ky = int(y.argmax()) if y.any() else 10 ** 9
        if kx < 10 ** 9 or ky < 10 ** 9:
            if kx <= ky:
                gap = (s.o[a + kx] - e) * side
                return min(-sl, gap), a + kx
            return tp, a + ky
        a, w = b, w * 3
    j = end - 1
    return (s.c[j] - e) * side, j


def book(s, sig, maxb, a, b):
    """sig: (bar, side, sl, tp) in time order, one trade at a time; entries inside [a, b)"""
    out, busy = [], -1
    for i, side, sl, tp in sig:
        if i <= busy or not a <= s.t[i] < b or i >= len(s.t) - 2 or sl <= 0 or tp <= 0:
            continue
        r, j = run(s, i, side, sl, tp, maxb)
        out.append((i, side, sl, tp, r - COST, j))
        busy = j
    return out


def stat(s, tr):
    if not tr:
        return dict(n=0, net=0.0, avg=0.0, win=0.0, wt=0.0, wm=0.0, dd=0.0)
    r = 100 * np.array([x[4] for x in tr])
    mon = {}
    for x, v in zip(tr, r):
        k = dt.datetime.fromtimestamp(int(s.t[x[0]]), UTC).strftime("%Y-%m")
        mon[k] = mon.get(k, 0) + v
    cum = np.cumsum(r)
    return dict(n=len(r), net=float(r.sum()), avg=float(r.mean()), win=100 * float((r > 0).mean()), wt=float(r.min()), wm=min(mon.values()),
                dd=float((np.maximum.accumulate(np.concatenate([[0], cum]))[1:] - cum).max()))


def rand_avg(s, tr, maxb, a, b, k):
    """same sides, stops and targets, entered at random times of the same year: mean per trade of each of k rounds"""
    ok = np.where((s.t >= a) & (s.t < b))[0]
    ok = ok[ok < len(s.t) - 3]
    res = []
    for _ in range(k):
        ii = rng.choice(ok, len(tr))
        res.append(100 * np.mean([run(s, int(i), x[1], x[2], x[3], maxb)[0] - COST for i, x in zip(ii, tr)]))
    return np.array(res)


def rules(s, evu, evd):
    """all rule variants -> {name: signals}"""
    R, n = {}, len(s.t)
    r = s.rsi
    prev = np.concatenate([[50.0], r[:-1]])
    cross = {}
    for lv in (55, 60, 70, 30, 40, 45):
        cross["up%d" % lv] = np.where((prev < lv) & (r >= lv))[0]
        cross["dn%d" % lv] = np.where((prev > lv) & (r <= lv))[0]
    trend = np.where(s.c > s.ema200, 1, -1)
    pairs = [(("up70", 1), ("dn30", -1), "RSI 70/30 chalu"), (("up60", 1), ("dn40", -1), "RSI 60/40 chalu"), (("up55", 1), ("dn45", -1), "RSI 55/45 chalu"),
             (("up70", -1), ("dn30", 1), "RSI 70/30 ulta"), (("dn70", -1), ("up30", 1), "RSI 70/30 lautne par"), (("up60", -1), ("dn40", 1), "RSI 60/40 ulta"),
             (("up40", 1), ("dn60", -1), "RSI 40/60 lautna")]
    for (ea, sa), (eb, sb), nm in pairs:
        ev = sorted([(int(i), sa) for i in cross[ea]] + [(int(i), sb) for i in cross[eb]])
        for f in ("sab", "trend"):
            e2 = [x for x in ev if f == "sab" or trend[x[0]] == x[1]]
            for sl, tp in ((0.5, 1.0), (1.0, 1.0), (1.0, 2.0), (1.5, 3.0), (2.0, 1.0)):
                R["%s|%s|sl%.1f tp%.1f" % (nm, f, sl, tp)] = [(i, sd, sl / 100, tp / 100) for i, sd in e2]
    for S_ in SIZES[:3]:
        for X in (0.3, 0.4, 0.5):
            for cond in ("bina RSI", "RSI<40", "RSI<30", "RSI>45", "peak RSI>=70", "peak RSI<70"):
                for ex in ("H", "1.5x"):
                    sig = []
                    for side, evs in ((1, evu[S_]), (-1, evd[S_])):
                        for e in evs:
                            j = e["touch"].get(X)
                            if j is None:
                                continue
                            c = s.c[j] * side
                            rr = r[j] if side > 0 else 100 - r[j]
                            if (cond == "RSI<40" and rr >= 40) or (cond == "RSI<30" and rr >= 30) or (cond == "RSI>45" and rr <= 45) or \
                               (cond == "peak RSI>=70" and e["rp"] < 70) or (cond == "peak RSI<70" and e["rp"] >= 70):
                                continue
                            sl, tp = c - e["L"], e["H"] - c
                            if ex == "1.5x":
                                tp += 0.5 * e["size"]
                            if sl > 0.001 and tp > 0.001:
                                sig.append((j, side, sl, tp))
                    R["lautna %d%% chaal>=%d%%|%s|TP %s" % (round(X * 100), round(S_ * 100), cond, ex)] = sorted(sig)
    return R


def f1(x):
    return " ".join("%5.1f" % v for v in x)


def main():
    P("now", dt.datetime.fromtimestamp(NOW, UTC))
    P("== PART 0 data")
    if os.environ.get("FAKE"):
        n = 4 * 365 * 96
        x = np.cumsum(rng.standard_t(4, n) * 0.0011) + 8
        o = np.concatenate([[8], x[:-1]])
        w = np.abs(rng.normal(0, 0.0007, (n, 2)))
        a = np.exp(np.stack([o, np.maximum(o, x) + w[:, 0], np.minimum(o, x) - w[:, 1], x, 0 * x], 1))
        t0 = NOW - n * 900
        px = {t0 + 900 * i: list(a[i]) for i in range(n)}
        dx = {k: v for k, v in px.items() if k > NOW - 240 * 86400}
        um = {}
    else:
        px = vision("PAXGUSDT", 4)
        dx = delta("XAUTUSD")
        pg = delta("PAXGUSD")
        P("  Delta XAUTUSD bars", len(dx), "from", dt.datetime.fromtimestamp(min(dx), UTC) if dx else None, "| Delta PAXGUSD bars", len(pg), "from",
          dt.datetime.fromtimestamp(min(pg), UTC) if pg else None)
        um = vision("XAUUSDT", 1, "futures/um")
    if len(px) < 60000:
        P("PAXG archive too short, stop")
        sys.exit(1)
    t, a = arr(px)
    P("  PAXG from", dt.datetime.fromtimestamp(int(t[0]), UTC), "to", dt.datetime.fromtimestamp(int(t[-1]), UTC), "gaps>15m:", int((np.diff(t) > 900).sum()),
      "biggest gap h: %.1f" % (np.diff(t).max() / 3600), "price first/last %.0f %.0f" % (a[0, 3], a[-1, 3]))
    Y = 365 * 86400
    end = int(t[-1]) + 900
    per = {"Y-now": (end - Y, end), "Y-1": (end - 2 * Y, end - Y), "Y-2": (end - 3 * Y, end - 2 * Y), "Y-3": (end - 4 * Y, end - 3 * Y)}
    main_y = ("Y-now", "Y-1")
    for k, (x, y) in per.items():
        q = (t >= x) & (t < y)
        if q.sum() < 5000:
            continue
        day = {}
        for tt, r in zip(t[q], a[q]):
            d = day.setdefault(tt // 86400, [r[1], r[2], r[0]])
            d[0], d[1] = max(d[0], r[1]), min(d[1], r[2])
        dr = [100 * (d[0] - d[1]) / d[2] for d in day.values()]
        wide = int((100 * (a[q, 1] - a[q, 2]) / a[q, 3] > 3).sum())
        P("  %s %s..%s bars %d price %.0f -> %.0f (%.0f%%), day range median %.2f%%, bars wider than 3%%: %d, bars with no trade %.1f%%" % (
            k, dt.datetime.fromtimestamp(x, UTC).date(), dt.datetime.fromtimestamp(y, UTC).date(), q.sum(), a[q][0, 3], a[q][-1, 3], 100 * (a[q][-1, 3] / a[q][0, 3] - 1),
            np.median(dr), wide, 100 * (a[q, 4] == 0).mean()))
    for nm, oth in (("Delta XAUTUSD", dx), ("Binance XAUUSDT perp", um)):
        com = np.array([k for k in t if int(k) in oth])
        if len(com) < 500:
            P("  compare", nm, "too few shared bars", len(com))
            continue
        A, B = np.log([px[int(k)][3] for k in com]), np.log([oth[int(k)][3] for k in com])
        P("  PAXG vs %s, %d shared bars from %s: gap mean %.2f%%, mean abs %.2f%%, return correlation 15m %.2f, 1h %.2f, 4h %.2f, 24h %.2f" % (
            nm, len(com), dt.datetime.fromtimestamp(int(com[0]), UTC).date(), 100 * (A - B).mean(), 100 * np.abs(A - B).mean(),
            *[np.corrcoef(A[k:] - A[:-k], B[k:] - B[:-k])[0, 1] for k in (1, 4, 16, 96)]))
    s = S(t, a)
    f = s.flip()
    ev = {("up", z): fate(s, peaks(s, z)) for z in SIZES}
    ev.update({("dn", z): fate(f, peaks(f, z)) for z in SIZES})
    xs = None
    if len(dx) > 5000:
        xt, xa = arr(dx)
        xs = S(xt, xa)
        xf = xs.flip()

    P("\n== PART 1 corrections. A case = a high of an up-move (at least that size from its start) after which price gave back at least 10% of the move.")
    P("reach = % of cases that gave back 20 30 38 40 50 62 100 % before a new high. coin = pure chance, 10%/level: " + f1([1000 * 0.01 / x for x in LV]))
    for d in ("up", "dn"):
        for z in SIZES:
            for k in per:
                e = yr_sel(s, ev[(d, z)], *per[k])
                done = [q for q in e if q["end"]]
                if not e:
                    continue
                dep = np.array([q["depth"] for q in done]) if done else np.array([0])
                big = [q for q in done if q["depth"] >= 0.2]
                hrs = np.median([(q["jm"] - q["ih"]) / 4 for q in big]) if big else 0
                hr2 = np.median([(q["end"][1] - q["ih"]) / 4 for q in big]) if big else 0
                P("  %s >=%d%% %-5s moves %3d cases %4d (open %d) reach %s | depth median %.0f%% p75 %.0f%% | size median %.1f%% | >=20%%: h to deepest %.1f, h to end %.1f" % (
                    d, z * 100, k, len({q["leg"] for q in e}), len(e), len(e) - len(done), f1(reach(e)), 100 * np.median(dep), 100 * np.percentile(dep, 75),
                    100 * np.median([q["size"] for q in e]), hrs, hr2))
    P(" counts for the last two years (cases reaching each level):")
    for d in ("up", "dn"):
        for z in SIZES:
            for k in main_y:
                e = yr_sel(s, ev[(d, z)], *per[k])
                P("  %s >=%d%% %-5s total %4d | %s" % (d, z * 100, k, len(e), " ".join("%d%%:%d" % (round(x * 100), sum(x in q["touch"] for q in e)) for x in LV)))
    P(" one count per move, seen afterwards: after the move's final high (known only later), share giving back each level before a new high; lowest = smallest visible because the zigzag needs a reversal of its own size")
    for d, ss in (("up", s), ("dn", f)):
        for z in SIZES:
            allp = {}
            for p in peaks(ss, z):
                allp[p[3]] = p
            last = fate(ss, list(allp.values()))
            for k in main_y:
                e = yr_sel(ss, last, *per[k])
                if e:
                    P("  %s >=%d%% %-5s moves %3d reach %s | depth median %.0f%%" % (d, z * 100, k, len(e), f1(reach(e)), 100 * np.median([q["depth"] for q in e])))
    P(" once a level is touched, how often the whole move is given back before a new high (coin = level itself):")
    for d in ("up", "dn"):
        for z in SIZES:
            for k in main_y:
                e = yr_sel(s, ev[(d, z)], *per[k])
                row = []
                for x in LV[:-1]:
                    g = [q for q in e if x in q["touch"] and q["end"]]
                    row.append("%d%%:%3.0f%%(%d)" % (round(x * 100), pct(sum(q["end"][0] == "FULL" for q in g), len(g)), len(g)))
                P("  %s >=%d%% %-5s %s" % (d, z * 100, k, " ".join(row)))
    P(" same bars shuffled, 8 rounds (chance with real candle sizes): reach, mean and lowest..highest at 30/50/100")
    for k in main_y:
        idx = np.where((t >= per[k][0]) & (t < per[k][1]))[0]
        acc = {}
        for _ in range(8):
            q = shuffled(s, idx)
            for d, qq in (("up", q), ("dn", q.flip())):
                for z in SIZES:
                    acc.setdefault((d, z), []).append(reach(fate(qq, peaks(qq, z))))
        for (d, z), v in acc.items():
            v = np.array(v)
            P("  %s >=%d%% %-5s %s | 30%%: %.0f..%.0f 50%%: %.0f..%.0f 100%%: %.0f..%.0f" % (d, z * 100, k, f1(np.nanmean(v, 0)), *[g(v[:, c]) for c in (1, 4, 6) for g in (np.nanmin, np.nanmax)]))
    if xs:
        P(" Delta XAUTUSD itself against PAXG over the same months:")
        a0 = int(xs.t[0])
        for d, q in (("up", xs), ("dn", xf)):
            for z in SIZES[:3]:
                e1, e2 = fate(q, peaks(q, z)), yr_sel(s, ev[(d, z)], a0, end)
                P("  %s >=%d%% XAUT cases %3d reach %s | PAXG cases %3d reach %s" % (d, z * 100, len(e1), f1(reach(e1)), len(e2), f1(reach(e2))))

    P("\n== PART 2a after RSI(14) crosses a level on 15m: mean change % of the next 1h 4h 24h MINUS the mean of all bars of that year; t from cases at least that far apart; up% = share of cases up")
    H = (4, 16, 96)

    def cross_table(q, pr, rs, label):
        prev = np.concatenate([[50.0], rs[:-1]])
        for lv in (70, 60, 55, 45, 40, 30):
            for w in ("up", "dn"):
                hit = (prev < lv) & (rs >= lv) if w == "up" else (prev > lv) & (rs <= lv)
                line = []
                for k in pr:
                    m = (q.t >= per[k][0]) & (q.t < per[k][1])
                    cell = []
                    for h in H:
                        fw = np.full(len(q.c), np.nan)
                        fw[:-h] = 100 * (q.c[h:] - q.c[:-h])
                        base = np.nanmean(fw[m])
                        ii, last = [], -10 ** 9
                        for i in np.where(hit & m & ~np.isnan(fw))[0]:
                            if i - last >= h:
                                ii.append(i)
                                last = i
                        v = fw[ii]
                        tt = (v.mean() - base) / (v.std(ddof=1) / len(v) ** 0.5) if len(v) > 5 else float("nan")
                        cell.append("%+.3f t%+.1f %2.0f%% n%d" % (v.mean() - base if len(v) else 0, tt, 100 * (v > 0).mean() if len(v) else 0, len(v)))
                    line.append(k + ": " + " / ".join(cell))
                P("  %s RSI %s %d | %s" % (label, "above" if w == "up" else "below", lv, " || ".join(line)))
    for k in per:
        m = (t >= per[k][0]) & (t < per[k][1])
        if m.sum() > 5000:
            P("  all bars %s: mean 1h/4h/24h %s, up%% %s; time RSI>70 %.1f%%, <30 %.1f%%" % (k, "/".join("%+.3f" % (100 * np.mean((s.c[h:] - s.c[:-h])[m[:-h]])) for h in H),
              "/".join("%.0f" % (100 * np.mean((s.c[h:] - s.c[:-h])[m[:-h]] > 0)) for h in H), 100 * (s.rsi[m] > 70).mean(), 100 * (s.rsi[m] < 30).mean()))
    cross_table(s, list(per), s.rsi, "PAXG")
    P(" the bot's own RSI (plain average), last two years:")
    cross_table(s, main_y, s.rsib, "bot")
    if xs:
        P(" Delta XAUTUSD (its own months, inside Y-now):")
        cross_table(xs, ("Y-now",), xs.rsi, "XAUT")
    P(" the bot's M15 vote today (RSI>55 and above EMA9 = up, RSI<45 and below = down): direction right 1h later when price moved >=0.2%, once an hour")
    for nm, q in (("PAXG", s), ("XAUT", xs)):
        if q is None:
            continue
        e9 = ema(q.c, 9)
        v = np.where((q.c > e9) & (q.rsib > 55), 1, np.where((q.c < e9) & (q.rsib < 45), -1, 0))[:-4]
        fw = 100 * (q.c[4:] - q.c[:-4])
        for k in main_y:
            m = (q.t[:-4] >= per[k][0]) & (q.t[:-4] < per[k][1]) & (q.t[:-4] % 3600 == 0) & (v != 0) & (np.abs(fw) >= 0.2)
            if m.sum() > 50:
                P("  %s %s: %d votes, right %.1f%% (up votes %.1f%%, down votes %.1f%%)" % (nm, k, m.sum(), 100 * (v[m] * fw[m] > 0).mean(),
                  100 * (fw[m & (v > 0)] > 0).mean(), 100 * (fw[m & (v < 0)] < 0).mean()))

    P("\n== PART 2b is a correction deeper after a high RSI? cases by the highest RSI at the high (last 4 bars); for down-moves the mirror (100-RSI)")
    BK = [(0, 60), (60, 70), (70, 80), (80, 101)]
    for d in ("up", "dn"):
        for z in SIZES[:3]:
            for lo, hi in BK:
                line = []
                for k in per:
                    e = [q for q in yr_sel(s, ev[(d, z)], *per[k]) if lo <= q["rp"] < hi]
                    line.append("%s n%4d %s" % (k, len(e), f1([reach(e)[c] for c in (1, 3, 4, 6)]) if e else "-"))
                P("  %s >=%d%% peak RSI %d-%d reach 30/40/50/100: %s" % (d, z * 100, lo, min(hi, 100), " | ".join(line)))
    P(" at the touch of a level: new high before giving back all, by RSI at that bar's close (mirror for down-moves). won - what chance gives from that very price, in points")
    for d, q in (("up", s), ("dn", f)):
        for z in SIZES[:3]:
            for X in (0.3, 0.4, 0.5):
                for lo, hi in ((0, 101), (0, 30), (30, 40), (40, 50), (50, 101)):
                    line = []
                    for k in per:
                        g = []
                        for e in yr_sel(s, ev[(d, z)], *per[k]):
                            j = e["touch"].get(X)
                            if j is None or not e["end"] or e["end"][1] <= j or not lo <= q.rsi[j] < hi:
                                continue
                            g.append((e["end"][0] == "NH", min(1, max(0, (q.c[j] - e["L"]) / e["size"]))))
                        line.append("%s n%3d won %3.0f%% (%+.0f)" % (k, len(g), 100 * np.mean([x[0] for x in g]), 100 * np.mean([x[0] - x[1] for x in g])) if len(g) >= 8 else "%s n%3d -" % (k, len(g)))
                    P("  %s >=%d%% at %d%% RSI %s: %s" % (d, z * 100, X * 100, "any" if hi - lo > 90 else "%d-%d" % (lo, min(hi, 100)), " | ".join(line)))

    P("\n== PART 3 rules. Cost %.2f%% a round trip. %% of position size, one trade at a time, longest hold 5 days. L = both sides together." % (100 * COST))
    evu, evd = {z: ev[("up", z)] for z in SIZES}, {z: ev[("dn", z)] for z in SIZES}
    R = rules(s, evu, evd)
    P(" variants tried:", len(R))
    MB = 480
    res = {}
    for nm, sig in R.items():
        res[nm] = {k: book(s, sig, MB, *per[k]) for k in per}
    st = {nm: {k: stat(s, v[k]) for k in per} for nm, v in res.items()}
    good = {k: sum(x[k]["net"] > 0 for x in st.values()) for k in per}
    P(" variants with profit: " + ", ".join("%s %d" % (k, v) for k, v in good.items()), "| in both Y-now and Y-1:", sum(x["Y-now"]["net"] > 0 and x["Y-1"]["net"] > 0 for x in st.values()),
      "| in all four years:", sum(all(x[k]["net"] > 0 for k in per) for x in st.values()))
    use = [nm for nm in st if min(st[nm][k]["n"] for k in main_y) >= 12]
    av = {k: np.array([st[nm][k]["avg"] for nm in use]) for k in per}
    rk = lambda x: np.argsort(np.argsort(x))
    P(" variants with at least 12 trades in each of the two years:", len(use), "| rank agreement between years (1 same, 0 none): Y-1 vs Y-now %.2f, Y-2 vs Y-1 %.2f" % (
        np.corrcoef(rk(av["Y-1"]), rk(av["Y-now"]))[0, 1], np.corrcoef(rk(av["Y-2"]), rk(av["Y-1"]))[0, 1]))
    show = lambda nm: " | ".join("%s n%d net%+.1f avg%+.3f win%.0f worst%.1f month%.1f dd%.1f" % (k, *[st[nm][k][c] for c in ("n", "net", "avg", "win", "wt", "wm", "dd")]) for k in per)
    for a_, b_ in (("Y-1", "Y-now"), ("Y-now", "Y-1")):
        P(" best 8 by net on %s, then look at %s:" % (a_, b_))
        for nm in sorted(use, key=lambda q: -st[q][a_]["net"])[:8]:
            P("  ", nm, "::", show(nm))
    both = sorted([nm for nm in use if st[nm]["Y-now"]["net"] > 0 and st[nm]["Y-1"]["net"] > 0], key=lambda q: -min(st[q]["Y-now"]["avg"], st[q]["Y-1"]["avg"]))
    P(" profit in both years: %d. Best 12 by the weaker year, against 200 rounds of random entries (same side, stop, target):" % len(both))
    for nm in both[:12]:
        q = []
        for k in main_y:
            ra = rand_avg(s, res[nm][k], MB, *per[k], 200)
            q.append("%s random avg %+.3f, beats %.0f%% of rounds" % (k, ra.mean(), 100 * (st[nm][k]["avg"] > ra).mean()))
        lo = " ".join("%s L%+.1f S%+.1f" % (k, *[100 * sum(x[4] for x in res[nm][k] if x[1] == sd) for sd in (1, -1)]) for k in main_y)
        P("  ", nm, "::", show(nm), "::", "; ".join(q), "::", lo)
    if xs:
        P(" the same rules on Delta XAUTUSD's own months:")
        xu, xd = {z: fate(xs, peaks(xs, z)) for z in SIZES}, {z: fate(xf, peaks(xf, z)) for z in SIZES}
        RX = rules(xs, xu, xd)
        a0 = int(xs.t[0])
        for nm in both[:12]:
            q, w = stat(xs, book(xs, RX[nm], MB, a0, end)), stat(s, book(s, R[nm], MB, a0, end))
            P("  ", nm, ":: XAUT n%d net%+.1f avg%+.3f win%.0f | PAXG same months n%d net%+.1f avg%+.3f" % (q["n"], q["net"], q["avg"], q["win"], w["n"], w["net"], w["avg"]))
    P(" the correction entry with and without RSI, side by side (avg % per trade after cost; random = same side, stop and target at random times, 20 rounds):")
    for z in (1, 2, 3):
        for X in (30, 40, 50):
            for cond in ("bina RSI", "RSI<40", "RSI<30", "RSI>45", "peak RSI>=70", "peak RSI<70"):
                nm = "lautna %d%% chaal>=%d%%|%s|TP H" % (X, z, cond)
                P("  %s: " % nm + " | ".join("%s n%d %+.3f (random %+.3f)" % (k, st[nm][k]["n"], st[nm][k]["avg"], rand_avg(s, res[nm][k], MB, *per[k], 20).mean() if res[nm][k] else 0) for k in main_y))
    P(" every variant: name :: net Y-now, Y-1, Y-2, Y-3 (trades)")
    for nm in st:
        P("  ", nm, "::", " ".join("%+.1f(%d)" % (st[nm][k]["net"], st[nm][k]["n"]) for k in per))
    P("END")


if __name__ == "__main__":
    main()

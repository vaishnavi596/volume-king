"""B705 check: the engine's own gold rule code (ops/ce_gold.py = backend/crypto_engine.py of the branch) on Delta's real XAUTUSD candles,
against the study's code on the same candles. Read only, public prices, no key."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gold_rsi_study as g
import ce_gold as ce

P = g.P
d = g.delta("XAUTUSD")
t, a = g.arr(d)
P("XAUT 15m candles", len(t), "missing", int((np.diff(t) // 900 - 1).sum()))
s = g.S(t, a)
MB = 480


def study(first, pct):
    prev = np.concatenate([[50.0], s.rsi[:-1]])
    tr = np.where(s.c > s.ema200, 1, -1)
    sig = sorted([(int(i), 1) for i in np.where((prev < 30) & (s.rsi >= 30) & (tr == 1))[0]] + [(int(i), -1) for i in np.where((prev > 70) & (s.rsi <= 70) & (tr == -1))[0]])
    L = (lambda sd, x: abs(np.log(1 + sd * x))) if pct else (lambda sd, x: x)
    out, busy = [], -1
    for i, sd in sig:
        if i < first or i <= busy or i + 1 >= len(t):
            continue
        r, j = g.run(s, i, sd, L(-sd, .015), L(sd, .03), MB)
        open_end = j == len(t) - 1 and j < i + MB and -L(-sd, .015) < r < L(sd, .03)
        if open_end:
            break
        gross = (np.exp(r * sd) - 1) * 100 * sd if pct else 100 * r
        out.append((int(t[i]) + 900, "L" if sd > 0 else "S", int(t[j]) + 900, round(float(gross) - 0.14, 3)))
        busy = j
    return out


def engine(first):
    b = [[int(x)] + [float(v) for v in y[:4]] for x, y in zip(t, a)]
    h = {}
    for x in b[:first - 400]:
        k = x[0] // 3600 * 3600
        h[k] = [k, 0, 0, 0, x[4]]
    st = ce.gr_seed([h[k] for k in sorted(h)][-720:], b[first - 400:first])
    out, cfg = [], ce.gr_clean({})
    for i in range(first - 400, len(b)):
        for e in ce.gr_bar(st, b[i], cfg, i >= first):
            if e["kind"] == "close":
                out.append((e["t0"], e["side"], e["t"], round(e["net"], 3)))
    return out, st


for first in (4000, 8000, 12000, 16000, 20000):
    e, st = engine(first)
    r, l = study(first, True), study(first, False)
    same = sum(1 for x in e if any(x[:3] == y[:3] and abs(x[3] - y[3]) < 0.002 for y in r))
    P("start at candle %d: engine %d trades net %+.2f | study in %% %d trades net %+.2f | same trades %d | study as first told (log distances) %d trades net %+.2f" % (
        first, len(e), sum(x[3] for x in e), len(r), sum(x[3] for x in r), same, len(l), sum(x[3] for x in l)))
    for x in sorted(set(e) ^ set(r))[:6]:
        P("   differs:", x, "engine" if x in e else "study")
    P("   average at the end: engine %.3f, study %.3f; RSI %.3f, %.3f; open now %s" % (st["ema"], np.exp(s.ema200[-1]), st["rsi"], s.rsi[-1], bool(st["pos"])))
e, _ = engine(4000)
P("last 8:", e[-8:])
P("END")

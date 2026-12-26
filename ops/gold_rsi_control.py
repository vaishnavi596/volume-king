"""Control run for gold_rsi_study: the same tables and all 178 rules on shuffled bars (order random inside each year), so chance is measured, not guessed."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import gold_rsi_study as g
P = g.P
ROUNDS = 40
KS = ("Y-now", "Y-1", "Y-2", "Y-3")
BK = [(0, 60), (60, 70), (70, 101)]


def evs(s):
    f = s.flip()
    return {z: g.fate(s, g.peaks(s, z)) for z in g.SIZES}, {z: g.fate(f, g.peaks(f, z)) for z in g.SIZES}


def buckets(s, u, d, per):
    out = {}
    for nm, e in (("up", u), ("dn", d)):
        for z in g.SIZES[:3]:
            for lo, hi in BK:
                for k in KS:
                    q = [x for x in g.yr_sel(s, e[z], *per[k]) if lo <= x["rp"] < hi]
                    out[nm, z, lo, k] = [g.pct(sum(X in x["touch"] for x in q), len(q)) for X in (0.3, 0.5, 1.0)] + [len(q)]
    return out


def nets(s, u, d, per):
    r = {}
    for nm, sig in g.rules(s, u, d).items():
        r[nm] = {k: g.stat(s, g.book(s, sig, 480, *per[k])) for k in KS}
    return r


def summ(r):
    pos = lambda ks: sum(all(v[k]["net"] > 0 for k in ks) for v in r.values())
    lead = [min(v["Y-now"]["avg"], v["Y-1"]["avg"]) for v in r.values() if min(v["Y-now"]["n"], v["Y-1"]["n"]) >= 12]
    l4 = [min(v[k]["avg"] for k in KS) for v in r.values() if min(v[k]["n"] for k in KS) >= 12]
    diff = [np.mean([r["lautna %d%% chaal>=%d%%|peak RSI<70|TP %s" % (X, z, t)][k]["avg"] - r["lautna %d%% chaal>=%d%%|peak RSI>=70|TP %s" % (X, z, t)][k]["avg"]
                     for X in (30, 40, 50) for z in (1, 2, 3) for t in ("H", "1.5x")]) for k in KS]
    return [pos(KS[:1]), pos(KS[1:2]), pos(KS[:2]), pos(KS), max(lead), max(l4)] + diff


def main():
    if os.environ.get("FAKE"):
        n = 4 * 365 * 96
        x = np.cumsum(g.rng.standard_t(4, n) * 0.0011) + 8
        o = np.concatenate([[8], x[:-1]])
        w = np.abs(g.rng.normal(0, 0.0007, (n, 2)))
        a = np.exp(np.stack([o, np.maximum(o, x) + w[:, 0], np.minimum(o, x) - w[:, 1], x, 0 * x], 1))
        t = np.arange(n) * 900 + g.NOW - n * 900
    else:
        t, a = g.arr(g.vision("PAXGUSDT", 4))
    s = g.S(t, a)
    Y, end = 365 * 86400, int(t[-1]) + 900
    per = {k: (end - (i + 1) * Y, end - i * Y) for i, k in enumerate(KS)}
    u, d = evs(s)
    rb, rn = buckets(s, u, d, per), nets(s, u, d, per)
    B, N = [], []
    idx = [np.where((t >= per[k][0]) & (t < per[k][1]))[0] for k in reversed(KS)]
    for _ in range(ROUNDS):
        parts, base = [], 0.0
        for ii in idx:
            q = g.shuffled(s, ii)
            m = np.stack([q.o, q.h, q.l, q.c], 1) + base
            base = m[-1, 3]
            parts.append(m)
        m = np.concatenate(parts)
        q = g.S(np.concatenate([t[ii] for ii in idx]), np.exp(np.column_stack([m, 0 * m[:, 0]])))
        qu, qd = evs(q)
        B.append(buckets(q, qu, qd, per))
        N.append(summ(nets(q, qu, qd, per)))
    P("== CONTROL A: reach 30/50/100 pct by the highest RSI at the high; real vs shuffled mean (sd over %d rounds)" % ROUNDS)
    for key in rb:
        nm, z, lo, k = key
        v = np.array([b[key][:3] for b in B])
        P("  %s >=%d%% RSI %s %-5s n%4d real %s | shuffled %s (sd %s)" % (nm, z * 100, {0: "<60", 60: "60-70", 70: ">=70"}[lo], k, rb[key][3], g.f1(rb[key][:3]), g.f1(np.nanmean(v, 0)), g.f1(np.nanstd(v, 0))))
    P("== CONTROL B: all rules on shuffled bars: number with profit in Y-now, Y-1, both, all four; best weaker-year average of two years, of four years; then (peak RSI<70 minus >=70) average per year")
    P("  real     ", " ".join("%7.2f" % x for x in summ(rn)))
    N = np.array(N)
    for nm, v in (("mean", N.mean(0)), ("lowest", N.min(0)), ("highest", N.max(0)), ("real beats % of rounds", 100 * (np.array(summ(rn)) > N).mean(0))):
        P("  %-9s" % nm, " ".join("%7.2f" % x for x in v))
    P("== CONTROL C: real rules with profit in all four years")
    for nm, v in rn.items():
        if all(v[k]["net"] > 0 for k in KS):
            P("  ", nm, "::", " | ".join("%s n%d net%+.1f avg%+.3f win%.0f worst%.1f month%.1f" % (k, *[v[k][c] for c in ("n", "net", "avg", "win", "wt", "wm")]) for k in KS))
    P("END")


if __name__ == "__main__":
    main()

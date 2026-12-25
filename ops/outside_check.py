"""Second look at outside_study.py, run after its result (so none of this decides pass or fail).
A. The profit of rules 1B, 2, 3 and 4A worked out again by separate plain code, trade by trade, from the same prices.
B. Rule 3 with nearby settings (look-back 21/42/84 bars, stop 2.0/2.5/3.5 ATR), and its trades one by one: win share, best trades taken out.
C. Rule 3 with Delta's whole lots at $100, $300 and $500 a coin.
Read only: public prices, no key, no order."""
import json
import statistics as st
import sys
import time

sys.path.insert(0, "ops")
import outside_study as o  # noqa: E402

C = 0.00079
D = o.DAY


def ts(t):
    return time.strftime("%Y-%m-%d", time.gmtime(t))


class Book:
    """one coin: signed units, average cash flow, funding; answers equity at any moment"""

    def __init__(self, fund):
        self.u, self.cash, self.fund, self.t = 0.0, 0.0, fund, None

    def trade(self, units, px, cost=C):
        self.cash -= units * px + abs(units) * px * cost
        self.u += units

    def pay(self, t, px):
        self.cash -= self.u * px * self.fund.get(t // 28800, 0.0)


def slots(fund):
    s = {}
    for t in sorted(fund):
        s.setdefault(t // 28800, fund[t][3] / 100)
    return s


def rule3(five, fund, look=42, k=2.5, equity=100.0, lot=None):
    f = slots(fund)
    bars = []   # 4-hour: start, high, low, close
    for t in range(o.S0 - o.PRE, o.E0, 14400):
        x = [five[t + j * 300] for j in range(48) if t + j * 300 in five]
        bars.append((t, max(v[1] for v in x), min(v[2] for v in x), x[-1][3]))
    book, side, best, stop, half, trades, op = Book(f), 0, 0, 0, None, [], None
    for i in range(1, len(bars)):
        t, _, _, c = bars[i]
        nt = t + 14400
        if i < max(look, 42):
            continue
        atr = sum(max(bars[j][1] - bars[j][2], abs(bars[j][1] - bars[j - 1][3]), abs(bars[j][2] - bars[j - 1][3])) for j in range(i - 13, i + 1)) / 14
        if nt >= o.E0:
            px = c
        else:
            px = five[nt][0]
        if side:
            best = max(best, c) if side > 0 else min(best, c)
            ns = best - side * k * atr
            stop = max(stop, ns) if side > 0 else min(stop, ns)
            if (side > 0 and c < stop) or (side < 0 and c > stop) or nt >= o.E0:
                book.trade(-book.u, px)
                trades.append((ts(op[0]), side, book.cash - op[1]))
                side = 0
        if nt >= o.E0:
            break
        if nt == o.MID:
            half = book.cash + book.u * px
        if side == 0 and nt >= o.S0:
            past = [b[3] for b in bars[i - look + 1:i + 1]]
            side = 1 if c == max(past) else (-1 if c == min(past) else 0)
            if side:
                usd = min(2 * equity, 0.01 * equity / (k * atr / c))
                u = usd / px
                if lot:
                    u = int(u / lot + 1e-9) * lot
                if u == 0:
                    side = 0
                else:
                    op = (nt, book.cash)
                    book.trade(side * u, px)
                    best, stop = c, c - side * k * atr
        for h in (0, 1):   # funding is due at 00, 08, 16; 4-hour bars open on each of them
            if h == 0 and nt % 28800 == 0 and book.u:
                book.pay(nt, px)
    return book.cash, half, trades


def rule1b(cl, first, five, fund):
    """cl: list of (day start, close); five look-backs kept as separate books of state, one net position"""
    f = slots(fund)
    book, state, half, last = Book(f), {n: [0, None] for n in (10, 20, 30, 60, 90)}, None, None
    for i in range(len(cl)):
        c = cl[i][1]
        for n, s in state.items():
            if i + 1 < n:
                continue
            w = [x[1] for x in cl[i + 1 - n:i + 1]]
            mid = (max(w) + min(w)) / 2
            if s[0] == 1:
                s[1] = max(s[1], mid)
                if c < s[1]:
                    s[0] = 0
            elif s[0] == -1:
                s[1] = min(s[1], mid)
                if c > s[1]:
                    s[0] = 0
            if s[0] == 0 and c == max(w):
                s[0], s[1] = 1, mid
            elif s[0] == 0 and c == min(w):
                s[0], s[1] = -1, mid
        t = cl[i][0] + D
        if t < o.S0:
            continue
        if t >= o.E0:
            book.trade(-book.u, c)
            break
        px = five[t][0]
        if t == o.MID:
            half = book.cash + book.u * px
        r = [cl[j][1] / cl[j - 1][1] - 1 for j in range(i - 89, i + 1)]
        goal = 100 * sum(s[0] for s in state.values()) / 5 * min(2, 0.25 / (st.stdev(r) * 365 ** 0.5))
        key = [s[0] for s in state.values()]
        if key != last or (book.u and abs(goal - book.u * px) > 0.2 * abs(book.u * px)):
            book.trade(goal / px - book.u, px)
        last = key
        for k in (0, 1, 2):
            tt = t + k * 28800
            book.pay(tt, five[tt][0])
    return book.cash, half


def rule4(five, fund):
    f, cash, free, tr = slots(fund), 0.0, 0, []
    for t in range(o.S0 - 1800, o.E0 - 1800, 1800):
        a, b, n = five[t - 300][3], five[t + 1500][3], t + 1800
        if b / a - 1 <= -0.04 and n >= free:
            x = five[n][0]
            end = n + D
            y = five[end][0] if end < o.E0 else five[o.E0 - 300][3]
            u = 10 / x
            net = u * (y - x) - 10 * C - u * y * C - sum(u * five[z][0] * f.get(z // 28800, 0) for z in range(-(-n // 28800) * 28800, min(end, o.E0), 28800))
            cash += net
            tr.append(net)
            free = end
    return cash, len(tr)


def main():
    data = o.load() if len(sys.argv) < 2 else {c: {k: ({int(t): tuple(v) for t, v in x.items()} if k != "spec" else x) for k, x in v.items()} for c, v in json.load(open(sys.argv[1])).items()}
    closes = {}
    for c in o.COINS:
        five = data[c]["five"]
        h = {t: v[3] for t, v in data[c]["day"].items() if t < o.S0}
        for t in range(o.S0, o.E0, D):
            h[t] = five[t + D - 300][3]
        ds = sorted(h)
        k = len(ds) - 1
        while k and ds[k] - ds[k - 1] == D:
            k -= 1
        closes[c] = [(t, h[t]) for t in ds[k:]]
    tot = {}
    for c in o.COINS:
        five, fund = data[c]["five"], data[c]["fund"]
        a = rule3(five, fund)
        b = rule1b(closes[c], None, five, fund)
        e = rule4(five, fund)
        print("CHECK %s: rule3 net %.2f y1 %.2f trades %d | rule1B net %.2f y1 %.2f | rule4A net %.2f trades %d" % (c, a[0], a[1], len(a[2]), b[0], b[1], e[0], e[1]), flush=True)
        for t in a[2]:
            tot.setdefault("tr", []).append((c,) + t)
    p = sorted(x[3] for x in tot["tr"])
    w = [x for x in p if x > 0]
    print("TRADES rule3: %d, win %.1f%%, average win %.2f, average loss %.2f, net %.2f, without best 5 %.2f, without best 10 %.2f | long %.2f short %.2f" % (
        len(p), 100 * len(w) / len(p), st.mean(w), st.mean(x for x in p if x <= 0), sum(p), sum(p[:-5]), sum(p[:-10]),
        sum(x[3] for x in tot["tr"] if x[2] > 0), sum(x[3] for x in tot["tr"] if x[2] < 0)))
    for look in (21, 42, 84):
        for k in (2.0, 2.5, 3.5):
            r = {c: rule3(data[c]["five"], data[c]["fund"], look, k) for c in o.COINS}
            print("NEAR look %d stop %.1f: net %.2f | y1 %.2f y2 %.2f | %s" % (look, k, sum(x[0] for x in r.values()), sum(x[1] for x in r.values()),
                  sum(x[0] - x[1] for x in r.values()), {c: round(x[0], 2) for c, x in r.items()}), flush=True)
    for eq in (100, 300, 500):
        r = {c: rule3(data[c]["five"], data[c]["fund"], equity=float(eq), lot=float(data[c]["spec"]["contract_value"])) for c in o.COINS}
        print("LOTS $%d a coin: %s net, trades %s" % (eq, {c: round(x[0], 2) for c, x in r.items()}, {c: len(x[2]) for c, x in r.items()}), flush=True)


if __name__ == "__main__":
    main()

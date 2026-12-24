"""Crypto auto bot filter study (read only, public Delta India prices, no key).
Replays the engine's own vote code (ops/ce_copy.py = backend/crypto_engine.py of 25 Dec) every 5 minutes on 2 years of prices:
1. each filter's hit rate the way the app scores it (60 min later, >= 0.2 % move) - every 5 min (overlapping, like the app) and once an
   hour (independent samples); by coin and by year half;
2. paper trades with the engine's own step_filter for a few signal rules, fees 0.059 % a side.
FUND / OI have no 2-year history here (live they almost never vote either), so the O group is 0."""
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
import ce_copy as ce  # noqa: E402

DAYS = int(os.environ.get("DAYS", "730"))
COINS = {"BTC": "BTCUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "GOLD": "XAUTUSD", "SILVER": "SILVERUSD"}


def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "study"}), timeout=30) as r:
                return json.loads(r.read().decode()).get("result") or []
        except Exception:
            time.sleep(2 + 3 * i)
    return []


def candles(sym, res, sec, days):
    out, end = {}, int(time.time())
    start_all = end - days * 86400
    while end > start_all:
        start = max(start_all, end - 1990 * sec)
        rows = get("https://api.india.delta.exchange/v2/history/candles?resolution=%s&symbol=%s&start=%d&end=%d" % (res, sym, start, end))
        if not rows:
            break
        for x in rows:
            out[int(x["time"])] = [int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]), float(x.get("volume") or 0)]
        end = start - 1
    return [out[k] for k in sorted(out)]


def sig_rule(rule, v):
    vv = dict(v)
    if rule.endswith("_adxrev") and "ADX" in vv:
        vv["ADX"] = -vv["ADX"]
    g, _s, up, dn = ce.group_votes(vv)
    need = 4 if rule.startswith("g4") else 3
    if rule.startswith("tonly"):
        t = g["T"] if v.get("T1") and v.get("T1") == v.get("T4") else 0
        s = "UP" if t > 0 else ("DOWN" if t < 0 else None)
        return (s, up, dn)
    s = "UP" if up >= need else ("DOWN" if dn >= need else None)
    if "_rev" in rule and s:
        s = "DOWN" if s == "UP" else "UP"
        up, dn = dn, up
    return (s, up, dn)


RULES = {"g4_live": {}, "g3_record": {}, "g3_rev": {}, "g3_adxrev": {}, "g3_notrail": {"trail_at": 99.0}, "g3_rr3_notrail": {"trail_at": 99.0, "rr": 3.0},
         "tonly": {}, "g3_rr3_trail2": {"rr": 3.0, "trail_at": 2.0}, "g3_rr2_trail2": {"trail_at": 2.0}}


def main():
    data = {}
    for c, sym in COINS.items():
        h1 = candles(sym, "1h", 3600, DAYS + 40)
        m5 = candles(sym, "5m", 300, DAYS)
        print(c, "h1", len(h1), "m5", len(m5), flush=True)
        if len(m5) > 2000 and len(h1) > 200:
            data[c] = (h1, m5)
    shadow = {}   # (coin, filter, mode, half) -> [n, hit]
    trades = {r: [] for r in RULES}
    sides = {r: {c: {"L": ce.new_side("L", 650.0), "S": ce.new_side("S", 650.0)} for c in data} for r in RULES}
    snaps = {c: [] for c in data}
    order = ["BTC"] + [c for c in data if c != "BTC"]
    idx = {c: {"h": 0, "m": 0} for c in data}
    all_t = sorted(set(b[0] for c in data for b in data[c][1]))
    first_t = {c: data[c][1][0][0] for c in data}
    tmin, tmax = all_t[0], all_t[-1]
    half_at = tmin + (tmax - tmin) / 2
    mbars = {c: {b[0]: b for b in data[c][1]} for c in data}
    hist = {c: [] for c in data}   # 5m bars so far
    sig_now = {r: {c: (None, 0, 0) for c in data} for r in RULES}
    reg = {c: (None, None) for c in data}
    for t in all_t:
        btc_t1 = None
        for c in order:
            b = mbars[c].get(t)
            if not b:
                continue
            hist[c].append(b)
            if len(hist[c]) > 400:
                del hist[c][:100]
            h1s, hi = data[c][0], idx[c]
            while hi["h"] < len(h1s) and h1s[hi["h"]][0] + 3600 <= t + 300:
                hi["h"] += 1
            done_h = h1s[max(0, hi["h"] - 120):hi["h"]]
            if len(done_h) < 60:
                continue
            hb = (t + 300) - (t + 300) % 3600
            part = []
            for x in reversed(hist[c]):
                if x[0] < hb:
                    break
                part.append(x)
            part.reverse()
            h1 = [list(x) for x in done_h]
            if part:
                h1.append([hb, part[0][1], max(x[2] for x in part), min(x[3] for x in part), part[-1][4], 0.0])
            v, a, atr = ce.votes(h1, hist[c][-150:], None, None, None, None, btc_t1 if c in ("ETH", "SOL") else None)
            if c == "BTC":
                btc_t1 = v.get("T1")
            px = b[4]
            reg[c] = (a, atr)
            ln = ce.lean(v, a)
            snaps[c].append((t, px, v, ln[0]))
            keep = []
            for s in snaps[c]:
                if t - s[0] < 3600:
                    keep.append(s)
                    continue
                mv = (px / s[1] - 1) * 100
                if abs(mv) >= 0.2:
                    d = 1 if mv > 0 else -1
                    hourly = s[0] % 3600 == 0
                    half = "1" if s[0] < half_at else "2"
                    for f, x in list(s[2].items()) + [("LEAN", 1 if s[3] == "UP" else (-1 if s[3] == "DOWN" else 0))]:
                        if not x:
                            continue
                        for mode in (["5m", "1h"] if hourly else ["5m"]):
                            k = shadow.setdefault("%s|%s|%s|%s" % (c, f, mode, half), [0, 0])
                            k[0] += 1
                            k[1] += 1 if x == d else 0
            snaps[c] = keep
            path = [b[1], b[2], b[3], b[4]] if b[4] < b[1] else [b[1], b[3], b[2], b[4]]
            for r, fb in RULES.items():
                sg = sig_rule(r, v)
                out = []
                old = dict(ce.FB)
                ce.FB.update(fb)
                for p in path[:-1]:   # exits along the bar, no new entry
                    ce.step_filter(sides[r][c], p, t, sg, a, atr, False, 0.059, 0.0, out, c, fb=fb, track=r)
                ce.step_filter(sides[r][c], path[-1], t + 299, sg, a, atr, True, 0.059, 0.0, out, c, fb=fb, track=r)
                ce.FB.clear(); ce.FB.update(old)
                for x in out:
                    x["half"] = "1" if x["t"] < half_at else "2"
                trades[r] += out
    res = {"from": tmin, "to": tmax, "half_at": half_at, "coins": {c: [data[c][1][0][0], len(data[c][1])] for c in data}, "shadow": shadow, "rules": {}}
    for r, xs in trades.items():
        def summ(ys):
            w = [y for y in ys if y["pnl"] > 0]
            lo = [y for y in ys if y["pnl"] <= 0]
            eq, pk, dd = 0.0, 0.0, 0.0
            for y in sorted(ys, key=lambda y: y["t"]):
                eq += y["pnl"]; pk = max(pk, eq); dd = min(dd, eq - pk)
            return {"n": len(ys), "win": round(100.0 * len(w) / len(ys), 1) if ys else None, "net": round(sum(y["pnl"] for y in ys), 2),
                    "avg_win": round(sum(y["pnl"] for y in w) / len(w), 3) if w else None, "avg_loss": round(sum(y["pnl"] for y in lo) / len(lo), 3) if lo else None,
                    "dd": round(dd, 2)}
        row = {"all": summ(xs), "h1": summ([x for x in xs if x["half"] == "1"]), "h2": summ([x for x in xs if x["half"] == "2"])}
        for c in data:
            row[c] = summ([x for x in xs if x["coin"] == c])
        res["rules"][r] = row
        print(r, row["all"], "| h1", row["h1"]["net"], "h2", row["h2"]["net"], flush=True)
    for r, row in res["rules"].items():
        print("COIN", r, " ".join("%s:%s/%s/%s%%(h1 %s h2 %s)" % (c, row[c]["n"], row[c]["net"], row[c]["win"],
              round(sum(x["pnl"] for x in trades[r] if x["coin"] == c and x["half"] == "1"), 1),
              round(sum(x["pnl"] for x in trades[r] if x["coin"] == c and x["half"] == "2"), 1)) for c in data), flush=True)
        xs = trades[r]
        fees = sum(0.059 / 100 * (x["qty"] * x["px"] + x["qty"] * x["avg"]) for x in xs)
        same = {}
        for x in xs:
            same.setdefault(x["t"] // 300, set()).add(x["coin"])
        print("FEE", r, round(fees, 1), "gross", round(row["all"]["net"] + fees, 1), "bars with 2+ coins closing", sum(1 for v in same.values() if len(v) > 1), "of", len(same), flush=True)
    for f in ("T1", "T4", "M15", "ADX", "BTC", "VOL"):
        print("HITC", f, " ".join("%s:%s/%s" % (c, *[(round(100.0 * shadow["%s|%s|1h|%s" % (c, f, h)][1] / shadow["%s|%s|1h|%s" % (c, f, h)][0], 1)
              if shadow.get("%s|%s|1h|%s" % (c, f, h), [0])[0] else None) for h in "12"]) for c in data), flush=True)
    for f in ("T1", "T4", "M15", "ADX", "BTC", "VOL", "LEAN"):
        for mode in ("5m", "1h"):
            n = sum(v[0] for k, v in shadow.items() if k.split("|")[1] == f and k.split("|")[2] == mode)
            h = sum(v[1] for k, v in shadow.items() if k.split("|")[1] == f and k.split("|")[2] == mode)
            print("HIT", f, mode, n, round(100.0 * h / n, 1) if n else None)
    json.dump(res, open("filter_study.json", "w"))


if __name__ == "__main__":
    main()

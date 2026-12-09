"""B484: time-of-day / hold-time / premium / early-move / verdict statistics from the auto-bot journal (read-only; uses the journal the report already loaded).
Every line is plain Hindi; wins/losses use the journal's own rupee P&L. Never raises."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def _trades(journal):
    out = []
    for j in journal or []:
        try:
            e = j.get("exit")
            if not e or e.get("px") in (None, 0) or e.get("pnl") is None or not j.get("path"):
                continue
            d = float(e["px"]) - float(j["entry"])
            if abs(d) < 1e-9:
                continue
            q = float(e["pnl"]) / d
            if q <= 0 or q > 1e6:
                continue
            out.append({"j": j, "q": q, "pnl": float(e["pnl"]), "t0": int(j["t"]), "t1": int(e.get("t") or j["t"]), "en": float(j["entry"]),
                        "xp": float(e["px"]), "path": j["path"], "reason": str(e.get("reason"))})
        except Exception:
            continue
    return out


def _row(n, w, net):
    return "%d सौदे • जीते %d (%d%%) • %+.0f" % (n, w, round(100.0 * w / n) if n else 0, net)


def lines(journal):
    T = _trades(journal)
    if len(T) < 5:
        return ["सौदा-आँकड़े (जर्नल): %d बंद सौदे — अभी कम" % len(T)]
    out = ["सौदा-आँकड़े (जर्नल, %d बंद सौदे, कुल %+.0f):" % (len(T), sum(x["pnl"] for x in T))]
    B = defaultdict(lambda: [0, 0, 0.0])
    for x in T:
        h = datetime.fromtimestamp(x["t0"], IST)
        k = "%02d:%02d" % (h.hour, 30 * (h.minute // 30))
        B[k][0] += 1; B[k][1] += x["pnl"] > 0; B[k][2] += x["pnl"]
    out.append("  एंट्री-समय (30 मि के खाने): " + " | ".join("%s %d/%d %+.0f" % (k, v[1], v[0], v[2]) for k, v in sorted(B.items())))
    a = [x for x in T if datetime.fromtimestamp(x["t0"], IST).hour >= 14]
    b = [x for x in T if datetime.fromtimestamp(x["t0"], IST).hour < 14]
    out.append("  14:00 से पहले: " + _row(len(b), sum(1 for x in b if x["pnl"] > 0), sum(x["pnl"] for x in b)) + "  ||  14:00 के बाद: " + _row(len(a), sum(1 for x in a if x["pnl"] > 0), sum(x["pnl"] for x in a)))
    H = defaultdict(lambda: [0, 0, 0.0])
    for x in T:
        m = (x["t1"] - x["t0"]) / 60.0
        k = "0-5" if m < 5 else "5-15" if m < 15 else "15-30" if m < 30 else "30-60" if m < 60 else "60+"
        H[k][0] += 1; H[k][1] += x["pnl"] > 0; H[k][2] += x["pnl"]
    out.append("  रुकने का समय (मिनट): " + " | ".join("%s %d/%d %+.0f" % (k, H[k][1], H[k][0], H[k][2]) for k in ("0-5", "5-15", "15-30", "30-60", "60+") if k in H))
    P = defaultdict(lambda: [0, 0, 0.0])
    for x in T:
        e = x["en"]
        k = "<10" if e < 10 else "10-30" if e < 30 else "30-80" if e < 80 else "80+"
        P[k][0] += 1; P[k][1] += x["pnl"] > 0; P[k][2] += x["pnl"]
    out.append("  प्रीमियम (₹): " + " | ".join("%s %d/%d %+.0f" % (k, P[k][1], P[k][0], P[k][2]) for k in ("<10", "10-30", "30-80", "80+") if k in P))
    G = defaultdict(lambda: [0, 0, 0.0])
    for x in T:
        r = None
        for t, px in x["path"]:
            if t - x["t0"] >= 180:
                r = px / x["en"] - 1.0
                break
        k = "—" if r is None else ("<-3%" if r < -.03 else "-3..0%" if r < 0 else "0..+3%" if r < .03 else ">+3%")
        G[k][0] += 1; G[k][1] += x["pnl"] > 0; G[k][2] += x["pnl"]
    out.append("  3 मिनट बाद भाव: " + " | ".join("%s %d/%d %+.0f" % (k, G[k][1], G[k][0], G[k][2]) for k in ("<-3%", "-3..0%", "0..+3%", ">+3%", "—") if k in G))
    L = defaultdict(lambda: [0, 0.0])
    for x in T:
        pk = max([p for _, p in x["path"]] + [x["xp"]]) / x["en"] - 1.0
        k = "जीत" if x["pnl"] > 0 else ("कभी नहीं चला (ग़लत एंट्री)" if pk < .01 else ("शिखर>=3% फिर हार (कमज़ोर निकास)" if pk >= .03 else "थोड़ा चला फिर हार"))
        L[k][0] += 1; L[k][1] += x["pnl"]
    out.append("  सौदों का फ़ैसला: " + " | ".join("%s %d %+.0f" % (k, v[0], v[1]) for k, v in sorted(L.items(), key=lambda a: a[1][1])))
    C = defaultdict(lambda: [0, 0.0])
    for x in T:
        C[x["reason"]][0] += 1; C[x["reason"]][1] += x["pnl"]
    D = defaultdict(lambda: [0, 0.0])
    for x in T:
        k = datetime.fromtimestamp(x["t1"], IST).strftime("%m-%d")
        D[k][0] += 1; D[k][1] += x["pnl"]
    out.append("  बंद होने के दिन के हिसाब से (रिपोर्ट से मिलाने को; जर्नल का आँकड़ा ख़र्च के बाद का है): " + " | ".join("%s %d सौदे %+.0f" % (k, v[0], v[1]) for k, v in sorted(D.items())))
    out.append("  निकास के कारण: " + " | ".join("%s %d %+.0f" % (k, v[0], v[1]) for k, v in sorted(C.items(), key=lambda a: a[1][1])))
    return out

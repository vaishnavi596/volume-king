"""B301 gateway call counter (server only; display only). Counts every request the GATEWAY serves (path + status) for the last 10 minutes so the
server report can show who is filling the Dhan quota (phone /market/* calls vs the rest) and how many were refused (429) or failed (5xx).
No bodies, keys or client identity are stored."""
import threading
import time
from collections import Counter, deque

WINDOW_S = 600
LOCK = threading.Lock()
EVENTS = deque(maxlen=30000)


def record(path, status, now=None):
    p = str(path or "")
    p = p.replace("/clone-v2/", "", 1) if p.startswith("/clone-v2/") else p
    with LOCK:
        EVENTS.append((now or time.time(), p[:48], int(status)))


def summary_lines(now=None, window=WINDOW_S, top=8):
    now = now or time.time()
    with LOCK:
        rows = [e for e in EVENTS if now - e[0] <= window]
    if not rows:
        return ["गेटवे कॉल (पिछले %d मिनट): अभी कोई गिनती नहीं (गेटवे अभी चालू हुआ)" % (window // 60)]
    total, c429, c5xx = Counter(), Counter(), Counter()
    for _, p, st in rows:
        total[p] += 1
        c429[p] += st == 429
        c5xx[p] += st >= 500
    market = sum(n for p, n in total.items() if p.startswith("market/"))
    out = ["गेटवे कॉल (पिछले %d मिनट): कुल %d • /market/* (फ़ोन से Dhan तक) %d • 429 कुल %d • 5xx कुल %d" % (
        window // 60, len(rows), market, sum(c429.values()), sum(c5xx.values()))]
    for p, n in total.most_common(top):
        out.append("  %s: %d%s%s" % (p, n, (" • 429: %d" % c429[p]) if c429[p] else "", (" • 5xx: %d" % c5xx[p]) if c5xx[p] else ""))
    return out

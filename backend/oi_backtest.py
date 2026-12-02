"""B293 OI-at-9:20 backtest (server only, read-only: Dhan expired/rolling options data + index spot; no orders, nothing feeds advice).

Question (owner, 29 Nov): if we read the open-interest change on BOTH sides (calls and puts) at 9:20 and compare it with the previous
session's close, how did the index behave that day and the next day? Uses Dhan /charts/rollingoption (strikes ATM-3..ATM+3, 1-minute
candles with oi + spot). The result is a small table + hit counts; with ~5 days it is a look, not proof. Unknown API answers are reported
as such (what came back), never invented."""
import json
import os
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
UNDERLYINGS = (("NIFTY", 13), ("BANKNIFTY", 25))
STRIKES = ("ATM-3", "ATM-2", "ATM-1", "ATM", "ATM+1", "ATM+2", "ATM+3")
SIDES = (("CALL", "ce"), ("PUT", "pe"))
REQUIRED = ["open", "close", "volume", "oi", "strike", "spot"]
DAYS_BACK = 36                     # calendar days -> about 25 trading days (B305: asked by the owner; falls back to what Dhan allows)
RESULT_V = 5   # B328: re-run once more: adds the 10/20/30-minute OI-change window study (same 1-minute data, no extra Dhan calls)
WINDOWS = (1,)                     # B309: Dhan docs: "You can fetch up to one day of data in a single API call" (the old 30/10/5/2-day windows were always refused)
WIN_MIN = (10, 20, 30)             # B328: OI change over the last 10 / 20 / 30 minutes ...
HOR_MIN = (10, 20, 30)             # ... against the index move over the next 10 / 20 / 30 minutes
SAMPLE_FROM, SAMPLE_TO, SAMPLE_STEP = 9 * 60 + 30, 14 * 60 + 30, 10   # one sample every 10 minutes, 9:30 - 14:30
INTRA_MIN_PCT = 0.5                # an intraday OI change below 0.5% of the OI is no direction
INTRA_MIN_STRIKES = 3
MIN_SHARE = 0.002                  # OI change must be at least 0.2% of the OI to count as a direction (same idea as the live O box)


def _num(x):
    return type(x) in (int, float) and x == x and abs(x) != float("inf")


def _leg(resp, key):
    d = (resp or {}).get("data") if isinstance(resp, dict) else None
    if not isinstance(d, dict):
        return None
    leg = d.get(key)
    if not isinstance(leg, dict):
        leg = next((v for v in d.values() if isinstance(v, dict) and v.get("timestamp")), None)
    if not isinstance(leg, dict) or not isinstance(leg.get("timestamp"), list):
        return None
    return leg


def series(leg):
    """-> {date: [(minute_of_day, oi, spot, strike)]} in time order (IST)."""
    out = {}
    ts, oi, spot, strike = (leg.get(k) or [] for k in ("timestamp", "oi", "spot", "strike"))
    for i, t in enumerate(ts):
        if not _num(t) or i >= len(oi) or i >= len(spot) or i >= len(strike):
            continue
        if not (_num(oi[i]) and _num(spot[i]) and _num(strike[i])):
            continue
        d = datetime.fromtimestamp(t, IST)
        out.setdefault(d.strftime("%Y-%m-%d"), []).append((d.hour * 60 + d.minute, oi[i], spot[i], strike[i]))
    for rows in out.values():
        rows.sort()
    return out


def at_or_after(rows, minute):
    for r in rows:
        if r[0] >= minute:
            return r
    return None


def analyse(per_strike):
    """per_strike = {side:{label: series}} -> list of per-day dicts (sorted by date).

    OI change for a day = OI at 9:20 minus the previous session's last OI of the SAME absolute strike (rolling labels move, so strikes
    are matched by their real strike price; only strikes seen at both times count)."""
    dates = sorted({d for s in per_strike.values() for ser in s.values() for d in ser})
    days = []
    for n, day in enumerate(dates):
        prev = dates[n - 1] if n else None
        row = {"date": day, "ce": None, "pe": None, "spot_open": None, "spot_920": None, "spot_close": None, "next_close": None}
        spots = {}
        for side_name, key in SIDES:
            delta = base = 0.0
            used = 0
            prev_last = {}
            if prev:
                for ser in per_strike.get(key, {}).values():
                    rows = ser.get(prev)
                    if rows:
                        last = rows[-1]
                        prev_last[last[3]] = last[1]
            for ser in per_strike.get(key, {}).values():
                rows = ser.get(day)
                if not rows:
                    continue
                spots[key] = rows
                cur = at_or_after(rows, 9 * 60 + 20)
                if cur and cur[3] in prev_last:
                    delta += cur[1] - prev_last[cur[3]]
                    base += prev_last[cur[3]]
                    used += 1
            if used >= 3 and base > 0:
                row[key] = {"delta": delta, "base": base, "strikes": used, "pct": round(100.0 * delta / base, 2)}
        any_rows = next(iter(spots.values()), None)
        if any_rows:
            o = at_or_after(any_rows, 9 * 60 + 15)
            m = at_or_after(any_rows, 9 * 60 + 20)
            row["spot_open"] = o[2] if o else None
            row["spot_920"] = m[2] if m else None
            row["spot_close"] = any_rows[-1][2]
        days.append(row)
    for n, row in enumerate(days[:-1]):
        row["next_close"] = days[n + 1]["spot_close"]
    return days


def read_side(delta_pct):
    return None if delta_pct is None else (1 if delta_pct > 0 else -1 if delta_pct < 0 else 0)


def judge(days):
    """Hit counts. CE reading: more call OI = bearish (writers cap the market), less = bullish. PE reading: more put OI = bullish."""
    def sign(a, b):
        return None if not (_num(a) and _num(b) and a != b) else (1 if b > a else -1)
    stats = {}
    for name in ("ce", "pe", "both", "rel"):   # B317: 'rel' = whichever side built MORE OI (put % vs call %) - the plain put-up reading is almost always 'up'
        for horizon in ("day", "next"):
            stats["%s_%s" % (name, horizon)] = [0, 0]
    stats["up_day"] = [0, 0]      # base rate: how often the index closed above its 9:20 level
    stats["up_next"] = [0, 0]
    table = []
    for r in days:
        ce, pe = r["ce"], r["pe"]
        ce_dir = None if not ce or abs(ce["pct"]) < MIN_SHARE * 100 else (-1 if ce["delta"] > 0 else 1)
        pe_dir = None if not pe or abs(pe["pct"]) < MIN_SHARE * 100 else (1 if pe["delta"] > 0 else -1)
        both = None
        if ce_dir is not None and pe_dir is not None:
            both = ce_dir if ce_dir == pe_dir else None          # only when both sides agree
        day_move = sign(r["spot_920"], r["spot_close"])
        next_move = sign(r["spot_close"], r["next_close"])
        rel = None
        if ce and pe and ce["pct"] != pe["pct"]:
            rel = 1 if pe["pct"] > ce["pct"] else -1
        for key_, mv_ in (("up_day", day_move), ("up_next", next_move)):
            if mv_ is not None:
                stats[key_][1] += 1
                stats[key_][0] += 1 if mv_ == 1 else 0
        for name, d in (("ce", ce_dir), ("pe", pe_dir), ("both", both), ("rel", rel)):
            for horizon, mv in (("day", day_move), ("next", next_move)):
                if d is not None and mv is not None:
                    stats["%s_%s" % (name, horizon)][1] += 1
                    stats["%s_%s" % (name, horizon)][0] += 1 if d == mv else 0
        table.append(dict(r, ce_dir=ce_dir, pe_dir=pe_dir, both=both, day_move=day_move, next_move=next_move))
    return table, stats


def _by_minute(rows):
    return {r[0]: r for r in rows}


def _near(bym, minute, tol=2):
    if not bym:
        return None
    for d in (0, -1, 1, -2, 2)[: 2 * tol + 1]:
        r = bym.get(minute + d)
        if r:
            return r
    return None


def intraday(per_strike):
    """B328 (owner, 2 Dec): does the OI change over the last 10/20/30 minutes lead the index over the next 10/20/30 minutes?
    Uses the same 1-minute rolling-option series (ATM-3..ATM+3, matched by real strike), sampling every 10 minutes between 9:30 and 14:30.
    Readings: 'ce' (call OI up = bearish, down = bullish), 'pe' (put OI up = bullish, down = bearish), 'rel' (the side whose OI grew MORE).
    Returns {"base": {h: [up, n]}, "counts": {"reading|w|h": [up_ok, up_n, down_ok, down_n]}} - what the reading said 'up' / 'down' and how often it was right."""
    idx = {k: {lab: {d: _by_minute(rows) for d, rows in ser.items()} for lab, ser in sides.items()} for k, sides in per_strike.items()}
    dates = sorted({d for s in idx.values() for ser in s.values() for d in ser})
    base = {h: [0, 0] for h in HOR_MIN}
    counts = {}

    def oi_map(key, day, minute):
        m = {}
        for per_day in idx.get(key, {}).values():
            r = _near(per_day.get(day), minute)
            if r and _num(r[1]) and _num(r[3]):
                m[r[3]] = r[1]
        return m

    def spot_at(spot_idx, minute):
        r = _near(spot_idx, minute)
        return r[2] if r else None

    for day in dates:
        spot_idx = None
        for key in ("ce", "pe"):
            for per_day in idx.get(key, {}).values():
                if per_day.get(day):
                    spot_idx = per_day[day]
                    break
            if spot_idx:
                break
        if not spot_idx:
            continue
        for t in range(SAMPLE_FROM, SAMPLE_TO + 1, SAMPLE_STEP):
            s0 = spot_at(spot_idx, t)
            if not _num(s0):
                continue
            moves = {}
            for h in HOR_MIN:
                s1 = spot_at(spot_idx, t + h)
                if _num(s1) and s1 != s0:
                    moves[h] = 1 if s1 > s0 else -1
                    base[h][1] += 1
                    base[h][0] += 1 if s1 > s0 else 0
            if not moves:
                continue
            now_maps = {k: oi_map(k, day, t) for k in ("ce", "pe")}
            for w in WIN_MIN:
                pct = {}
                for key in ("ce", "pe"):
                    then = oi_map(key, day, t - w)
                    common = [st for st in now_maps[key] if st in then and then[st] > 0]
                    if len(common) < INTRA_MIN_STRIKES:
                        continue
                    b = sum(then[st] for st in common)
                    pct[key] = 100.0 * sum(now_maps[key][st] - then[st] for st in common) / b
                reads = {}
                if "ce" in pct and abs(pct["ce"]) >= INTRA_MIN_PCT:
                    reads["ce"] = -1 if pct["ce"] > 0 else 1
                if "pe" in pct and abs(pct["pe"]) >= INTRA_MIN_PCT:
                    reads["pe"] = 1 if pct["pe"] > 0 else -1
                if "ce" in pct and "pe" in pct and pct["ce"] != pct["pe"] and max(abs(pct["ce"]), abs(pct["pe"])) >= INTRA_MIN_PCT:
                    reads["rel"] = 1 if pct["pe"] > pct["ce"] else -1
                for name, d in reads.items():
                    for h, mv in moves.items():
                        c = counts.setdefault("%s|%d|%d" % (name, w, h), [0, 0, 0, 0])
                        if d == 1:
                            c[1] += 1
                            c[0] += 1 if mv == 1 else 0
                        else:
                            c[3] += 1
                            c[2] += 1 if mv == -1 else 0
    return {"base": {str(h): v for h, v in base.items()}, "counts": counts}


def intraday_edges(st):
    """-> {(reading, w, h): (hit%, edge points, n)}. Edge = hit rate minus what a reading with NO information would score
    (same up/down mix applied to the index's own up/down base rate for that horizon)."""
    out = {}
    base = st.get("base") or {}
    for key, c in (st.get("counts") or {}).items():
        name, w, h = key.split("|")
        up, n = base.get(h, (0, 0))
        total = c[1] + c[3]
        if not n or not total:
            continue
        p_up = up / float(n)
        expected = (c[1] * p_up + c[3] * (1 - p_up)) / total
        hit = (c[0] + c[2]) / float(total)
        out[(name, int(w), int(h))] = (round(100 * hit), round(100 * (hit - expected)), total)
    return out


def intraday_lines(result):
    if not result or not result.get("ok"):
        return []
    names = {"rel": "ज़्यादा-बढ़ा-तरफ़", "pe": "पुट-OI", "ce": "कॉल-OI"}
    lines = ["OI-बदलाव की खिड़की (पिछले 10/20/30 मिनट का OI-बदलाव → अगले 10/20/30 मिनट की चाल) • हर 10 मिनट पर नमूना 9:30–14:30 • बना %s IST" % result.get("at", "")]
    for u in result.get("underlyings", []):
        st = u.get("intraday") if u.get("ok") else None
        if not st:
            continue
        lines.append("— %s — (हर खाने में: सही%% (आधार से अंतर, नमूने) • आधार से अंतर>0 = असली जानकारी)" % u["name"])
        base = st.get("base") or {}
        lines.append("  आधार: अगले 10/20/30 मिनट में ऊपर गया %s" % " / ".join(
            "%d%%" % round(100.0 * base[h][0] / base[h][1]) if base.get(h) and base[h][1] else "—" for h in ("10", "20", "30")))
        edges = intraday_edges(st)
        for name in ("rel", "pe", "ce"):
            for w in WIN_MIN:
                cells = []
                for h in HOR_MIN:
                    e = edges.get((name, w, h))
                    cells.append("आगे%d: %s" % (h, "—" if not e else "%d%%(%+d, n%d)" % (e[0], e[1], e[2])))
                lines.append("  %s • बदलाव %d मि: %s" % (names[name], w, " • ".join(cells)))
        ok = sorted(((e[1], k, e) for k, e in edges.items() if e[2] >= 40), reverse=True)
        if ok:
            lines.append("  सबसे अच्छे: " + " | ".join("%s %dमि→%dमि %d%%(%+d)" % (names[k[0]], k[1], k[2], e[0], e[1]) for _s, k, e in ok[:3]))
            strong = sum(1 for _s, _k, e in ok if e[1] >= 5)
            lines.append("  आधार से 5+ अंक ऊपर: %d में से %d खाने (n≥40) • नमूने आपस में जुड़े हैं, इसलिए ये अंदाज़ा हैं, सबूत नहीं" % (len(ok), strong))
    return lines if len(lines) > 1 else []


def _arrow(x):
    return "↑" if x == 1 else "↓" if x == -1 else "—"


def render(result):
    if not result or not result.get("ok"):
        return ["OI परीक्षण: " + str((result or {}).get("reason", "अभी नहीं चला"))]
    lines = ["OI परीक्षण (9:20 का OI-बदलाव, पिछले बंद के मुक़ाबले; कॉल और पुट दोनों) • बना %s IST" % result.get("at", "")]
    for u in result.get("underlyings", []):
        lines.append("— %s —" % u["name"])
        if not u.get("ok"):
            lines.append("  डेटा नहीं: %s" % u.get("reason", ""))
            continue
        for r in u["table"]:
            def f(side):
                s = r.get(side)
                return "—" if not s else "%+.1f%%" % s["pct"]
            move = ""
            if _num(r.get("spot_920")) and _num(r.get("spot_close")) and r["spot_920"]:
                move = "9:20→बंद %+.2f%%" % (100.0 * (r["spot_close"] - r["spot_920"]) / r["spot_920"])
            nxt = ""
            if _num(r.get("spot_close")) and _num(r.get("next_close")) and r["spot_close"]:
                nxt = " • अगला दिन %+.2f%%" % (100.0 * (r["next_close"] - r["spot_close"]) / r["spot_close"])
            lines.append("  %s  कॉल ΔOI %s (%s)  पुट ΔOI %s (%s)  दोनों %s | %s%s" % (
                r["date"][5:], f("ce"), _arrow(r.get("ce_dir")), f("pe"), _arrow(r.get("pe_dir")), _arrow(r.get("both")), move or "दिन का डेटा अधूरा", nxt))
        st = u["stats"]
        def hit(k):
            h, n = st.get(k) or (0, 0)
            return "%d/%d" % (h, n)
        lines.append("  सही निकला (दिन): कॉल %s • पुट %s • दोनों-सहमत %s" % (hit("ce_day"), hit("pe_day"), hit("both_day")))
        lines.append("  सही निकला (अगला दिन): कॉल %s • पुट %s • दोनों-सहमत %s" % (hit("ce_next"), hit("pe_next"), hit("both_next")))
        if st.get("rel_day"):   # B317: fairer reading + base rate
            lines.append("  पुट बनाम कॉल (जिस तरफ़ ज़्यादा OI बढ़ा) सही: दिन %s • अगला दिन %s • आधार: बाज़ार 9:20 से ऊपर बंद हुआ %s दिन, अगले दिन ऊपर %s" % (
                hit("rel_day"), hit("rel_next"), hit("up_day"), hit("up_next")))
    lines.append("नोट: सिर्फ़ कुछ दिन का नमूना है — रुझान देखने के लिए, सबूत नहीं। असली सलाह में अभी इसका कोई वज़न नहीं।")
    return lines


def fetch(post, security_id, strike, option, from_date, to_date, expiry_flag):
    payload = {"exchangeSegment": "NSE_FNO", "interval": "1", "securityId": str(security_id), "instrument": "OPTIDX", "expiryFlag": expiry_flag,
               "expiryCode": "1", "strike": strike, "drvOptionType": option, "requiredData": REQUIRED, "fromDate": from_date, "toDate": to_date}
    return post("/charts/rollingoption", payload)


def merge_legs(a, b):
    """Concatenate two leg dicts (lists per field); None-safe."""
    if a is None:
        return b
    if b is None:
        return a
    out = {}
    for k in set(a) | set(b):
        x, y = a.get(k), b.get(k)
        out[k] = (list(x) + list(y)) if isinstance(x, list) and isinstance(y, list) else (x if x is not None else y)
    return out


def probe_window(post, sid, end, flag, sleep, pause):
    """Largest window (days) that Dhan answers with OI for one ATM call; returns (window, why)."""
    why = ""
    for win in WINDOWS:
        try:
            d0 = end - timedelta(days=max(win, 1))
            while win == 1 and d0.weekday() >= 5:   # B309: probe on the last weekday before today
                d0 -= timedelta(days=1)
            resp = fetch(post, sid, "ATM", "CALL", d0.isoformat(), (d0 + timedelta(days=max(win, 1))).isoformat(), flag)
            sleep(pause)
            leg = _leg(resp, "ce")
            if leg is not None and leg.get("oi"):
                return win, ""
            why = "%dd: जवाब में OI नहीं आया (%s)" % (win, str(resp)[:80])
        except Exception as exc:
            why = "%dd: %s: %s%s" % (win, type(exc).__name__, str(exc)[:100], (" [" + exc.detail + "]") if getattr(exc, "detail", "") else "")   # B309: Dhan's own code
            sleep(pause)
    return None, why


def fetch_range(post, sid, strike, option, key, start, end, flag, win, sleep, pause):
    leg, lo = None, start
    if win == 1:   # B309: one trading day per call: fromDate = the day, toDate = the next day (the docs' own one-day example); weekends skipped
        while lo <= end:
            if lo.weekday() < 5:
                resp = fetch(post, sid, strike, option, lo.isoformat(), (lo + timedelta(days=1)).isoformat(), flag)
                sleep(pause)
                leg = merge_legs(leg, _leg(resp, key))
            lo += timedelta(days=1)
        return leg
    while lo <= end:
        hi = min(lo + timedelta(days=win), end)
        resp = fetch(post, sid, strike, option, lo.isoformat(), hi.isoformat(), flag)
        sleep(pause)
        leg = merge_legs(leg, _leg(resp, key))
        lo = hi + timedelta(days=1)
    return leg


def run(post, now=None, sleep=time.sleep, pause=1.2):
    """post(endpoint, payload) -> parsed JSON. Returns the result dict (also fine when Dhan refuses: the reason is kept)."""
    now = now or time.time()
    end = datetime.fromtimestamp(now, IST).date()
    start = end - timedelta(days=DAYS_BACK)
    out = {"ok": True, "at": datetime.fromtimestamp(now, IST).strftime("%d %b %H:%M"), "underlyings": []}
    for name, sid in UNDERLYINGS:
        info = {"name": name, "ok": False}
        out["underlyings"].append(info)
        per = {"ce": {}, "pe": {}}
        why = ""
        flag_used = None
        for flag in ("WEEK", "MONTH"):
            per = {"ce": {}, "pe": {}}
            win, why = probe_window(post, sid, end, flag, sleep, pause)
            if win is None:
                why = "%s %s" % (flag, why)
                continue
            try:
                for option, key in SIDES:
                    for strike in STRIKES:
                        leg = fetch_range(post, sid, strike, option, key, start, end, flag, win, sleep, pause)
                        if leg is None:
                            raise ValueError("%s %s %s: जवाब में डेटा नहीं" % (flag, option, strike))
                        if not leg.get("oi"):
                            raise ValueError("जवाब में OI नहीं आया (fields: %s)" % ",".join(sorted(leg)[:10]))
                        per[key][strike] = series(leg)
                flag_used = flag
                info["window_days"] = win
                break
            except Exception as exc:   # one flag failing (e.g. no weekly expiry) must not stop the other
                why = "%s: %s: %s" % (flag, type(exc).__name__, str(exc)[:160])
        if flag_used is None:
            info["reason"] = why or "डेटा नहीं मिला"
            continue
        days = analyse(per)
        table, stats = judge(days)
        info.update(ok=True, expiry_flag=flag_used, table=table[-30:], stats=stats)
        try:
            info["intraday"] = intraday(per)
        except Exception as exc:   # the new window study must never spoil the 9:20 study
            info["intraday_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:120])
    return out


def maybe_run(path_json, path_txt, feed_factory, now=None, min_gap_hours=20, path_window=None):
    """Once a day (after the close): fetch, analyse, write json + text. Returns the text lines or None when not due."""
    now = now or time.time()
    try:
        with open(path_json, encoding="utf-8") as fh:
            old_v = json.load(fh).get("v")
        if now - os.path.getmtime(path_json) < min_gap_hours * 3600 and old_v == RESULT_V:
            return None   # B305: a result from the older (8-day) code is re-run once at once
    except (OSError, ValueError, AttributeError):
        pass
    try:
        feed = feed_factory()
        res = run(feed._post, now)
    except Exception as exc:
        res = {"ok": False, "reason": "%s: %s" % (type(exc).__name__, str(exc)[:200]), "at": ""}
    res["v"] = RESULT_V
    lines = render(res)
    targets = [(path_json, json.dumps(res, ensure_ascii=False)), (path_txt, "\n".join(lines))]
    if path_window:
        wl = []
        try:
            wl = intraday_lines(res)
        except Exception as exc:
            wl = ["OI-बदलाव की खिड़की: गणना नहीं हो पाई (%s)" % type(exc).__name__]
        targets.append((path_window, "\n".join(wl or ["OI-बदलाव की खिड़की: अभी डेटा नहीं"])))
    for p, data in targets:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(data)
        os.replace(tmp, p)
    return lines

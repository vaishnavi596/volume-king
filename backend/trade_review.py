"""B312 trade review (server, pure; no I/O, no network, never touches orders or advice).

For every CLOSED paper trade: HOW the profit came / WHY the loss came, and which entry signals were right or wrong.
Rule (fixed, simple, shown to the owner): the trade's own result tells whether its direction was right.
 - trade won  -> signals that AGREED with the trade were right, signals that WARNED against it were wrong
 - trade lost -> signals that AGREED were wrong, signals that WARNED were right
One trade is an anecdote: the scoreboard says 'अभी सबूत नहीं' until MIN_SAMPLE trades per signal."""
import json

MIN_SAMPLE = 8
BIG_GIVEBACK_R = 0.5      # best R reached minus final R: how much of the open profit was given back


def _num(x):
    return float(x) if type(x) in (int, float) and x == x and abs(x) != float("inf") else None


def _list(v):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return []
    return [str(x) for x in v] if isinstance(v, list) else []


def _ctx(row):
    c = row.get("ctx")
    if isinstance(c, str):
        try:
            c = json.loads(c)
        except ValueError:
            c = None
    return c if isinstance(c, dict) else None


def review_row(row):
    """One closed trade -> {'id','symbol','won','why':[...Hindi lines], 'right':[names], 'wrong':[names], 'agree_pct'}."""
    pnl = _num(row.get("pnl"))
    if pnl is None:
        return None
    won = pnl > 0
    r_final, mfe, mae = _num(row.get("r_final")), _num(row.get("mfe_r")), _num(row.get("mae_r"))
    hold = _num(row.get("hold_min"))
    reason = {"STOP_LOSS": "स्टॉप-लॉस लगा", "TARGET": "टारगेट मिला", "MANUAL": "आपने हाथ से बंद किया"}.get(row.get("reason"), "सौदा बंद हुआ")
    why = []
    net = _num(row.get("net"))   # B715: the money shown is after costs, as in the order list; which signal was right still goes by the price move itself
    shown = pnl if net is None else net
    eaten = won and shown <= 0
    head = ("मुनाफ़ा ₹%s" if shown > 0 else "नुकसान ₹%s") % format(abs(shown), ",.0f")
    why.append("%s • %s%s" % (head, reason, (" • %d मिनट में" % round(hold)) if hold is not None else ""))
    if eaten:
        why.append("क्यों: भाव सही दिशा में गया, पर ख़र्च (₹%s) उस मुनाफ़े से बड़ा था।" % format(pnl - shown, ",.0f"))
    elif won:
        if row.get("reason") == "TARGET":
            why.append("कैसे: भाव सीधे टारगेट तक गया — दिशा सही थी।")
        elif row.get("reason") == "MANUAL":
            why.append("कैसे: दिशा सही थी और आपने मुनाफ़े में निकासी की।")
        else:
            why.append("कैसे: दिशा सही थी।")
        if mfe is not None and r_final is not None and mfe - r_final >= BIG_GIVEBACK_R:
            why.append("ध्यान: बीच में +%.1fR तक गया था, अंत में +%.1fR — मुनाफ़ा कुछ लौटा (आंशिक बुकिंग काम आ सकती थी)।" % (mfe, r_final))
    else:
        if mfe is not None and mfe >= BIG_GIVEBACK_R:
            why.append("क्यों: पहले +%.1fR मुनाफ़े में था, फिर पलटा — दिशा शुरू में सही, पर निकलने/आंशिक बुकिंग में चूक।" % mfe)
        elif mae is not None and mfe is not None and mfe < 0.2:
            why.append("क्यों: एंट्री के बाद लगभग सीधा उलटा गया (सबसे अच्छा सिर्फ़ +%.1fR) — एंट्री की दिशा ही ग़लत निकली।" % mfe)
        else:
            why.append("क्यों: भाव एंट्री की दिशा में टिका नहीं।")
        if row.get("averaged"):
            why.append("औसत किया गया था — नुकसान औसत की मात्रा के साथ बढ़ा।")
    c = _ctx(row)
    yes = no = []
    pct = None
    if c:
        ag = c.get("agree") or {}
        yes, no, pct = _list(ag.get("yes")), _list(ag.get("no")), ag.get("pct")
        if pct is not None:
            why.append("एंट्री पर %s%% संकेत आपकी दिशा में (%d साथ, %d विरुद्ध)।" % (pct, len(yes), len(no)))
    else:
        why.append("एंट्री का संदर्भ दर्ज नहीं हुआ — संकेतों की जाँच नहीं हो सकती।")
    right = (yes if won else no)
    wrong = (no if won else yes)
    if right:
        why.append("सही रहे: " + ", ".join(right))
    if wrong:
        why.append("ग़लत रहे: " + ", ".join(wrong))
    return {"id": row.get("id"), "symbol": row.get("symbol"), "won": won, "pnl": shown, "why": why, "right": right, "wrong": wrong,
            "agree_pct": pct, "closed_at": row.get("closed_at")}


def scoreboard(reviews):
    """Per signal: times right / times it spoke. Sorted by sample size. 'enough' only from MIN_SAMPLE trades."""
    tally = {}
    for rv in reviews:
        if not rv:
            continue
        for n in rv["right"]:
            t = tally.setdefault(n, [0, 0])
            t[0] += 1
            t[1] += 1
        for n in rv["wrong"]:
            t = tally.setdefault(n, [0, 0])
            t[1] += 1
    out = []
    for n, (hit, tot) in tally.items():
        out.append({"name": n, "right": hit, "total": tot, "pct": round(hit * 100.0 / tot) if tot else None, "enough": tot >= MIN_SAMPLE})
    out.sort(key=lambda r: (-r["total"], r["name"]))
    return out


def text_line(rv):
    """One short Hindi line for Telegram: why this trade ended the way it did."""
    if not rv:
        return ""
    return " | ".join(rv["why"][1:3])

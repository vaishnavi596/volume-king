"""B278 phone-side helpers for the server desk (pure, no Flet): turn the server's Super Five, order book, report and advice into
short Hindi lines and colour names, and decide which alerts are new. Nothing here talks to a broker or places an order."""

ACTION_HI = {"HOLD": "होल्ड", "RAISE_STOP": "स्टॉप ऊपर करें", "EXTEND_TARGET": "टारगेट बढ़ाएँ", "AVERAGE_OK": "एवरेजिंग ठीक",
             "AVERAGE_NO": "एवरेजिंग न करें", "REVIEW": "विचार करें", "EXIT": "निकल जाएँ", "NO_DATA": "डेटा नहीं"}
LEVEL_COLOR = {"ok": "green", "watch": "yellow", "act": "red"}
PLAN_HI = {"NOW": "अभी लगाएँ", "WAIT": "रुककर लगाएँ", "AVOID": "न लगाएँ"}
VERDICT_COLOR = {"सही": "green", "सावधान": "yellow", "न लें": "red"}


def fresh(table, now, open_s=300, closed_s=21600):
    """A server table is usable only while it is recent."""
    if not isinstance(table, dict) or type(table.get("at")) not in (int, float):
        return False
    return now - table["at"] <= (open_s if table.get("market_open") else closed_s)


def super_five_rows(scanner, now):
    """[(symbol, bias arrow, text, colour, reasons_text)] for the server Super Five; [] when the table is old or empty."""
    if not fresh(scanner, now):
        return []
    rows = []
    for x in (scanner.get("super5") or [])[:5]:
        up = x.get("bias") == "BULLISH"
        hz = {"60m": "60 मिनट", "2h": "2 घंटे", "1d": "1 दिन"}.get(x.get("horizon"), "-")
        text = "%s %s • स्कोर %s%% • टिकाऊपन %s%% • %s" % (x["symbol"], "▲" if up else "▼", x.get("score"), x.get("durability"), hz)
        why = "साथ: %s" % ", ".join(x.get("yes") or []) + (" • विपरीत: %s" % ", ".join(x.get("no") or []) if x.get("no") else "")
        rows.append((x["symbol"], "▲" if up else "▼", text, "green" if up else "red", why))
    return rows


def close_reason(r):
    return {"STOP_LOSS": "स्टॉप-लॉस लगा", "TARGET": "टारगेट लगा", "EXPIRY": "एक्सपायरी पर बंद", "SQUARE_OFF": "15:15 पर बंद", "BOT_SQUARE_OFF": "15:15 पर बंद",
            "MANUAL": "आपने बंद किया"}.get(r, "बंद")


def order_line(o):
    """One order -> (text, colour). Colour: green profit, red loss, yellow near the stop-loss / waiting."""
    sym, side, qty = o.get("symbol"), o.get("side"), o.get("qty")
    if o.get("status") == "CLOSED":
        pnl = o.get("pnl") or 0
        why = {"STOP_LOSS": "स्टॉप-लॉस लगा", "TARGET": "टारगेट लगा", "EXPIRY": "एक्सपायरी पर बंद"}.get(o.get("reason"), "बंद")
        return "%s %s×%s • %s • निकास %s • %+.2f" % (sym, side, qty, why, o.get("exit"), pnl), "green" if pnl > 0 else "red" if pnl < 0 else "yellow"
    if o.get("status") == "PENDING":   # B303: waiting (limit) entry
        px, lim = o.get("ltp"), o.get("limit")
        far = (" • अभी ₹%s (%.1f%% ऊपर)" % ("%g" % px, o["to_limit_pct"])) if px is not None and o.get("to_limit_pct") is not None else " • भाव का इंतज़ार"
        return "%s %s×%s • ⏳ प्रतीक्षा • ₹%s या नीचे आते ही खरीदेगा%s • आज 15:30 तक" % (sym, side, qty, "%g" % lim if lim else "-", far), "yellow"
    if o.get("status") == "CANCELLED":
        why = {"EXPIRED": "समय निकल गया", "MANUAL_CANCEL": "आपने रद्द किया", "DAILY_LOSS": "रोज़ की हानि-सीमा"}.get(o.get("reason"), "रद्द")
        return "%s %s×%s • प्रतीक्षा रद्द • %s" % (sym, side, qty, why), "yellow"
    fp = o.get("floating_pnl")
    if fp is None:
        return "%s %s×%s • खुला • भाव का इंतज़ार" % (sym, side, qty), "yellow"
    near = o.get("to_stop_pct") is not None and o["to_stop_pct"] < 0.3
    text = "%s %s×%s • खुला • %+.2f • स्टॉप से %s%% दूर" % (sym, side, qty, fp, o.get("to_stop_pct"))
    return text, "yellow" if near else ("green" if fp > 0 else "red" if fp < 0 else "yellow")


def order_status(o):
    """B301: open order -> (big profit/loss text, colour, plain status line) saying whether stop and target are set / not yet hit."""
    fp = o.get("floating_pnl")
    big = "भाव का इंतज़ार" if fp is None else "%s₹%s" % ("+" if fp >= 0 else "-", format(abs(fp), ",.0f"))
    col = "yellow" if fp is None else "green" if fp > 0 else "red" if fp < 0 else "yellow"
    tg, sl = o.get("target"), o.get("stop")
    if o.get("averaged") and o.get("target_if_averaged"):
        tg = o["target_if_averaged"]
    if o.get("averaged") and o.get("stop_if_averaged"):
        sl = o["stop_if_averaged"]
    parts = []
    parts.append("🎯 टारगेट ₹%s सेट" % ("%g" % tg) if tg is not None else "⚠ टारगेट सेट नहीं")
    parts.append("🛑 स्टॉप ₹%s सेट" % ("%g" % sl) if sl is not None else "⚠ स्टॉप सेट नहीं")
    try:
        qty, entry = float(o.get("qty")), float(o.get("entry"))
        if fp is not None and qty > 0 and tg is not None and entry > 0:
            px = entry + fp / qty if o.get("side") == "BUY" else entry - fp / qty
            d = (tg - px) / px * 100.0 if o.get("side") == "BUY" else (px - tg) / px * 100.0
            parts.append("टारगेट से ≈%.1f%% दूर" % max(d, 0.0))
    except (TypeError, ValueError, ZeroDivisionError):
        pass
    parts.append("होल्ड जारी: टारगेट और स्टॉप में से अभी कोई छुआ नहीं")
    return big, col, " • ".join(parts)


def order_tag(o, i, n):
    """B301: 'सौदा 1/2 • एंट्री ₹94.10 • 10:21 बजे • मात्रा 585' so two orders on the same contract can be told apart."""
    from datetime import datetime, timedelta, timezone
    parts = ["सौदा %d/%d" % (i, n)]
    try:
        parts.append("एंट्री ₹%.2f" % float(o.get("entry")))
    except (TypeError, ValueError):
        pass
    t = o.get("opened_at")
    if isinstance(t, (int, float)) and t > 0:
        parts.append(datetime.fromtimestamp(t, timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M बजे"))
    if o.get("qty") is not None:
        parts.append("मात्रा %s" % o.get("qty"))
    if o.get("tag"):   # B498: straight / inverted experiment mark
        parts.append(str(o.get("tag")))
    return " • ".join(parts)


def bot_day_lines(d):
    """B710: Home's stop row from the book's "bot_day": (state text, stopped?, button label, small line) or None (old server, market over, bot off on the Options page)."""
    if not isinstance(d, dict) or not d.get("on"):
        return None
    h = d.get("held")
    if not h:
        return ("ऑटो-बोट चल रहा है", False, "आज के लिए रोकें", "") if d.get("hours") else None
    from datetime import datetime, timedelta, timezone
    at = datetime.fromtimestamp(h["t"], timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M")
    net = h.get("net")
    text = "%s • %s पर%s" % ("लगातार 3 हार पर रुका" if h.get("why") == "3L" else "सब नियमों के साथ रुका" if h.get("why") == "ALL" else "आज के लिए रुका", at, " %s₹%s" % ("+" if net >= 0 else "-", format(abs(net), ",.0f")) if isinstance(net, (int, float)) else "")
    a = d.get("after") or {}
    small = "रोकने के बाद लेता तो: %d सौदे, %s₹%s%s (सिर्फ़ रिकॉर्ड)" % (a["n"], "+" if a["net"] >= 0 else "-", format(abs(a["net"]), ",.0f"), " • %d चल रहे" % a["open"] if a.get("open") else "") if a.get("n") else ""
    return text, True, "फिर चालू करें" if d.get("hours") and h.get("why") != "ALL" else None, " • ".join(x for x in ("रोज़ के 5 और खुले सौदे चलते रहेंगे" if d.get("hours") else "", small) if x)


def step_mark(o, lots=None):
    """B710 (owner 29 Dec 11:07): (lots, losses before it) of a trade the 1-3-6 rule took with 3 or 6 lots, else None. `lots` = what the phone knows of it from
    the server's position list, for a server that does not send "step" yet (3 lots = after one loss, more = after two)."""
    if not o.get("bot"):
        return None
    n = o.get("lots") if type(o.get("lots")) is int else lots
    if type(n) is not int or n < 2:
        return None
    k = o.get("step") or (None if "step" in o or n < 3 else 2 if n == 3 else 3)
    return (n, k - 1) if k in (2, 3) else None


def report_line(d):
    net, gross = day_net(d), d.get("pnl") or 0
    tail = " (खर्च से पहले %+.2f)" % gross if abs(net - gross) >= 0.01 else ""
    return "%s: %s ट्रेड • जीते %s • हारे %s • स्टॉप %s • टारगेट %s • नेट %+.2f%s" % (
        d.get("day"), d.get("trades"), d.get("wins"), d.get("losses"), d.get("stop"), d.get("target"), net, tail)


def day_net(d):
    """B661: one day / week / month row after costs; an older server without the net figure falls back to the gross one."""
    v = (d or {}).get("net")
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else ((d or {}).get("pnl") or 0)


def total_line(rep):
    """B661: the total of the days the server sent, after costs."""
    v = (rep or {}).get("total_net")
    gross = (rep or {}).get("total_pnl") or 0
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return "कुल लाभ-हानि (दिखे हुए, खर्च से पहले): %+.2f" % gross
    return "कुल नेट (दिखे हुए): %+.2f%s" % (v, " (खर्च से पहले %+.2f)" % gross if abs(v - gross) >= 0.01 else "")


def advice_line(item):
    """(title, reasons text, colour) for one open order."""
    act = ACTION_HI.get(item.get("action"), item.get("action"))
    extra = ""
    if item.get("new_stop") is not None:
        extra += " • नया स्टॉप %s" % item["new_stop"]
    if item.get("new_target") is not None:
        extra += " • नया टारगेट %s" % item["new_target"]
    head = "%s • %s%s" % (item.get("symbol"), act, extra)
    return head, " | ".join(item.get("reasons") or []) or item.get("title", ""), LEVEL_COLOR.get(item.get("level"), "yellow")


def suggest_lines(s):
    """Pre-order advice from /paper/suggest -> list of (text, colour)."""
    if not isinstance(s, dict) or not s.get("ok"):
        return [((s or {}).get("reason") or (s or {}).get("detail") or "सलाह उपलब्ध नहीं", "yellow")]
    out = [("%s • स्टॉप %s • टारगेट %s • जोखिम:लाभ 1:%s" % (s["verdict"], s["stop"], s["target"], s["rr"]), VERDICT_COLOR.get(s["verdict"], "yellow")),
           ("स्टॉप का आधार: %s • टारगेट: %s" % (s["stop_basis"], s["target_basis"]), "muted"),
           ("बाज़ार सहमति %s%% • साथ: %s" % (s["agree_pct"], ", ".join(s["yes"])) + ((" • विपरीत: " + ", ".join(s["no"])) if s["no"] else ""), "muted")]
    out += [(n, "yellow") for n in s.get("notes") or []]
    return out


def option_entry_lines(o):
    if not isinstance(o, dict) or not o.get("ok"):
        return [((o or {}).get("reason") or (o or {}).get("detail") or "योजना उपलब्ध नहीं", "yellow")]
    color = {"NOW": "green", "WAIT": "yellow", "AVOID": "red"}.get(o["plan"], "yellow")
    out = [("%s • %s" % (PLAN_HI.get(o["plan"], o["plan"]), o["text"]), color),
           ("प्रीमियम %s • स्टॉप %s • टारगेट %s • इससे ऊपर न दें: %s" % (o["premium"], o["stop_premium"], o["target_premium"], o["max_pay"]), "muted")]
    for w in o.get("wait") or []:
        out.append(("पुलबैक पर: अंडरलाइंग %s → प्रीमियम लगभग %s (जोखिम:लाभ 1:%s)" % (w["underlying"], w["premium"], w["rr"]), "muted"))
    out += [(n, "yellow") for n in o.get("notes") or []]
    out.append(("यह गणना का अनुमान है, गारंटी नहीं", "muted"))
    return out


def new_alerts(seen, events, advice_changes):
    """Alerts not shown yet. `seen` is a dict {"close":ts, "advice":ts} that this function advances. Returns [(text, colour)]."""
    out = []
    for e in events or []:
        if e.get("closed_at", 0) > seen.get("close", 0):
            seen["close"] = e["closed_at"]
            why = {"STOP_LOSS": "स्टॉप-लॉस लगा", "TARGET": "टारगेट लगा"}.get(e.get("reason"), "ऑर्डर बंद")
            pnl = e.get("pnl") or 0
            out.append(("%s: %s • %+.2f" % (e.get("symbol"), why, pnl), "green" if pnl > 0 else "red"))
    for c in advice_changes or []:
        if c.get("at", 0) > seen.get("advice", 0):
            seen["advice"] = c["at"]
            if c.get("action") in ("EXIT", "RAISE_STOP", "EXTEND_TARGET", "AVERAGE_NO", "REVIEW"):
                out.append(("सलाह • %s: %s" % (c.get("symbol"), c.get("title")), "red" if c["action"] == "EXIT" else "yellow"))
    return out[-5:]


def own_alerts(events, changes, orders):
    """B712 (owner 29 Dec, "सूचनाएँ" showed a closed trade's advice three times and the bot's trades): only what the owner's OWN hand trades need. An event stays when its trade
    is a hand trade; an advice only while that trade is still open. An old server that marks nothing: everything stays."""
    known = {o.get("id"): o for o in orders or [] if isinstance(o, dict)}
    if not any("bot" in o for o in known.values()):
        return list(events or []), list(changes or [])
    mine = lambda i: i in known and not known[i].get("bot")
    return [e for e in events or [] if mine(e.get("id"))], [c for c in changes or [] if mine(c.get("id")) and known[c["id"]].get("status") == "OPEN"]


def add_alerts(old, new, hm, keep=20):
    """The kept alerts with their time in front; the same words are not written a second time, only their time moves on."""
    out = list(old or [])
    for text, color in new or []:
        out = [m for m in out if m[0].split(" • ", 1)[-1] != text] + [("%s • %s" % (hm, text), color)]
    return out[-keep:]


def live_alerts(msgs, orders):
    """What the card shows: an advice goes away once no hand trade of that name is open any more; the note that a trade closed stays."""
    known = [o for o in orders or [] if isinstance(o, dict)]
    if not any("bot" in o for o in known):
        return list(msgs or [])
    live = ["सलाह • %s: " % o.get("symbol") for o in known if o.get("status") == "OPEN" and not o.get("bot")]
    return [m for m in msgs or [] if "सलाह • " not in m[0] or any(x in m[0] for x in live)]


def dashboard_split(orders):
    """B303: split the order book into the three dashboard captions.
    1) totals (closed net + floating), 2) closed/cancelled deals, 3) live (holding) and waiting deals."""
    orders = [o for o in (orders or []) if isinstance(o, dict)]
    closed = [o for o in orders if o.get("status") == "CLOSED"]
    cancelled = [o for o in orders if o.get("status") == "CANCELLED"]
    live = [o for o in orders if o.get("status") == "OPEN"]
    waiting = [o for o in orders if o.get("status") == "PENDING"]
    realized = 0.0
    for o in closed:
        v = o.get("net_pnl")
        realized += v if isinstance(v, (int, float)) else (o.get("pnl") or 0)
    floating = sum((o.get("floating_pnl") or 0) for o in live)
    def _net(o):   # B661: won / lost after costs, like the total above it
        return o["net_pnl"] if isinstance(o.get("net_pnl"), (int, float)) else (o.get("pnl") or 0)
    wins = sum(1 for o in closed if _net(o) > 0)
    return {"closed": closed, "cancelled": cancelled, "live": live, "waiting": waiting,
            "realized": round(realized, 2), "floating": round(floating, 2), "total": round(realized + floating, 2),
            "wins": wins, "losses": sum(1 for o in closed if _net(o) < 0)}


MONTHS = ("जन", "फ़र", "मार्च", "अप्रै", "मई", "जून", "जुल", "अग", "सितं", "अक्टू", "नवं", "दिसं")


def copy_stamp(kept, today):
    """B719: when the report was last copied. "2026-12-29 13:47" -> "13:47" on that day, "29 दिसं 13:47" after it (yesterday's time stood there as if it were today's)."""
    kept = str(kept or "")
    d, _, t = kept.partition(" ")
    if not t or d == today:
        return t or kept
    try:
        return "%d %s %s" % (int(d[8:10]), MONTHS[int(d[5:7]) - 1], t)
    except (ValueError, IndexError):
        return t


def day_peak(book, today):
    """B719: the most money in open trades at one time today, from the server's order book. None when it did not say, or when the kept book is another day's."""
    v = ((book or {}).get("capital") or {}).get("day_peak")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or ((book or {}).get("day") or today) != today:
        return None
    return v


def pnl_head(sp):
    """(big total text, colour, detail line) for dashboard caption 1."""
    t = sp.get("total") or 0
    big = "कुल लाभ-हानि %s₹%s" % ("+" if t >= 0 else "-", format(abs(t), ",.0f"))
    detail = "कटे सौदे (खर्च काटकर) %+.0f • चल रहे %+.0f • जीते %d • हारे %d" % (
        sp.get("realized") or 0, sp.get("floating") or 0, sp.get("wins") or 0, sp.get("losses") or 0)
    return big, ("green" if t > 0 else "red" if t < 0 else "yellow"), detail

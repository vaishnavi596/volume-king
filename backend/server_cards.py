"""B304 server-driven cards (display only). The SERVER builds ready-made blocks (title, coloured lines, a few whitelisted buttons) from
the paper order book; the phone just paints them. Changing a caption, a colour or the order of lines is then a server update, not a new app.
Allowed button actions are fixed here and in the phone: 'close' (end an open trade) and 'cancel' (drop a waiting entry)."""

REASON_HI = {"STOP_LOSS": "स्टॉप-लॉस लगा", "TARGET": "टारगेट लगा", "MANUAL": "आपने बंद किया", "SQUARE_OFF": "दिन के अंत में बंद", "EXPIRY": "एक्सपायरी पर बंद",
             "EXPIRED": "प्रतीक्षा का समय निकला", "MANUAL_CANCEL": "आपने रद्द किया", "DAILY_LOSS": "रोज़ की हानि-सीमा"}


def _money(v):
    return "%s₹%s" % ("+" if v >= 0 else "-", format(abs(v), ",.0f"))


def _col(v):
    return "green" if v > 0 else "red" if v < 0 else "yellow"


def build(book, now, price_age=None, bot_ids=None):
    bot_ids = set(bot_ids or ())
    tag = lambda o: "🤖 " if o.get("id") in bot_ids else ""   # B342: bot trades are marked, hand trades are not
    orders = [o for o in (book or {}).get("orders", []) if isinstance(o, dict)]
    closed = [o for o in orders if o.get("status") == "CLOSED"]
    cancelled = [o for o in orders if o.get("status") == "CANCELLED"]
    live = [o for o in orders if o.get("status") == "OPEN"]
    waiting = [o for o in orders if o.get("status") == "PENDING"]
    realized = sum((o["net_pnl"] if isinstance(o.get("net_pnl"), (int, float)) else (o.get("pnl") or 0)) for o in closed)
    floating = sum((o.get("floating_pnl") or 0) for o in live)
    total = realized + floating
    wins = sum(1 for o in closed if (o.get("pnl") or 0) > 0)
    losses = sum(1 for o in closed if (o.get("pnl") or 0) < 0)
    cards = [{"id": "pnl", "lines": [
        {"t": "कुल लाभ-हानि " + _money(total), "c": _col(total), "s": 22, "b": True},
        {"t": "कटे सौदे (खर्च काटकर) %+.0f • चल रहे %+.0f • जीते %d • हारे %d" % (realized, floating, wins, losses), "c": "muted", "s": 11}]}]
    cap = (book or {}).get("capital")
    if isinstance(cap, dict) and isinstance(cap.get("day_peak"), (int, float)):   # B326: peak capital in trades at one time (owner: top caption of the dashboard)
        def _hm(ts):
            from datetime import datetime, timezone, timedelta
            return datetime.fromtimestamp(ts, timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M") if ts else "—"
        def _lk(v):
            return "₹%s" % format(round(v), ",.0f")
        cards[0]["lines"].insert(1, {"t": "पीक पूँजी आज %s (%s) • अभी लगी %s" % (_lk(cap["day_peak"]), _hm(cap.get("day_at")), _lk(cap.get("now") or 0)), "c": "yellow", "s": 13, "b": True})
        if cap.get("all_peak"):
            cards[0]["lines"].insert(2, {"t": "अब तक का सबसे बड़ा पीक %s (%s %s)" % (_lk(cap["all_peak"]), cap.get("all_day") or "—", _hm(cap.get("all_at"))), "c": "muted", "s": 11})
    lines = [{"t": "कटे सौदे (आज) • %d" % (len(closed) + len(cancelled)), "c": "yellow", "s": 13, "b": True}]
    for o in closed:
        p = o.get("pnl") or 0
        lines.append({"t": "%s%s %s×%s • %s • निकास %s • %+.2f" % (tag(o), o.get("symbol"), o.get("side"), o.get("qty"),
                     ("स्टॉप लगा (ऊपर उठा स्टॉप, मुनाफ़ा बचा)" if o.get("reason") == "STOP_LOSS" and p >= 0 else REASON_HI.get(o.get("reason"), "बंद")), o.get("exit"), p), "c": _col(p)})   # B540: a raised stop hit in profit is not a loss
    for o in cancelled:
        lines.append({"t": "%s • प्रतीक्षा रद्द • %s" % (o.get("symbol"), REASON_HI.get(o.get("reason"), "रद्द")), "c": "yellow"})
    if len(lines) == 1:
        lines.append({"t": "आज अभी कोई सौदा कटा नहीं", "c": "muted"})
    cards.append({"id": "closed", "lines": lines})
    lines = [{"t": "चल रहे / होल्ड • %d    ⏳ प्रतीक्षा • %d" % (len(live), len(waiting)), "c": "yellow", "s": 13, "b": True}]
    if price_age is not None and price_age > 90 and (live or waiting):   # B305: SL / target are blind while prices are old
        lines.append({"t": "⚠ भाव %d सेकंड पुराना है — SL/टार्गेट की जाँच रुकी हो सकती है" % price_age, "c": "red", "b": True})
    for o in live:
        fp = o.get("floating_pnl")
        txt = "%s%s %s×%s • खुला • %s • एंट्री ₹%s" % (tag(o), o.get("symbol"), o.get("side"), o.get("qty"),
                                                   "भाव का इंतज़ार" if fp is None else "%+.2f" % fp, o.get("entry"))
        if o.get("booked"):
            txt += " • ✂ आधा बुक ₹%s (%s लॉट), बचे %s लॉट%s" % (format(o.get("booked_pnl") or 0, ",.0f"), o.get("booked_lots"), o.get("lots"),
                                                             ", वापस जुड़ना बाकी" if o.get("rebuy_lots") else "")
        lines.append({"t": txt, "c": "yellow" if fp is None else _col(fp), "btn": {"label": "बंद करें", "action": "close", "arg": o.get("id")}})
    for o in waiting:
        px, lim = o.get("ltp"), o.get("limit")
        far = (" • अभी ₹%g" % px) if px is not None else ""
        lines.append({"t": "%s %s×%s • ⏳ ₹%g या नीचे आते ही खरीदेगा%s • आज 15:30 तक" % (o.get("symbol"), o.get("side"), o.get("qty"), lim or 0, far),
                      "c": "yellow", "btn": {"label": "रद्द करें", "action": "cancel", "arg": o.get("id")}})
    if len(lines) == 1:
        lines.append({"t": "अभी कोई सौदा चल नहीं रहा, कोई प्रतीक्षा में नहीं", "c": "muted"})
    cards.append({"id": "live", "lines": lines})
    return {"at": now, "version": 1, "cards": cards}

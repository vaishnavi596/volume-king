"""B693 (owner 25 Dec "हाँ, बनाओ"): the Demo page's "one rule per coin" part, shown under the SOL hedge. Four rows - SOL hedge (as now),
ETH hedge 3 + 2, BTC 4-hour trend, gold 2x line - each with its own switch, today and total; below them the record-only table of every
rule on every coin (paper, real prices) and the three new sub-account keys. Read only, except the owner's own presses (switch, close)."""

KEY_NAMES = {"A": "ETH LONG (खाता A)", "B": "ETH SHORT (खाता B)", "C": "BTC + सोना (खाता C)"}
RULES = (("h8", "हेज 8 औसत"), ("h32", "हेज 3 + 2"), ("trend", "4 घंटे की चाल"), ("f3", "लक्ष्य 2 गुना"))


def _m(x, nd=2):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return ("+" if v > 0 else "") + ("%.*f$" % (nd, v))


def rows(p, rs, sol, only=None):
    """p = the DemoPanel (its helpers and colours), rs = the rules service's state, sol = the SOL Demo's state.
    only (B727) = one part for the one crypto page: "eth", "btc", "gold" or "table"; None = the whole Demo page as before"""
    ft, c = p.ft, p.c
    out = [] if only else [p.t("Demo: हर कॉइन पर एक नियम", 16, c["WHITE"], True),
           p.t("हर नियम का पैसा, बटन और दिन की सीमा अलग • सीमा सिर्फ़ नए सौदे रोकती है, खुले सौदे का स्टॉप Delta पर रहता है", 11, c["MUTED"])]
    if not rs.get("ok"):
        why = rs.get("reason") or "डेटा आ रहा है"
        out.append(p.t({"RULES_NOT_RUNNING": "नियम सेवा अभी शुरू नहीं हुई • सर्वर अपडेट के बाद", "HTTP_404": "सर्वर पर अभी नहीं पहुँचा • अपडेट के बाद",
                        "DISCONNECTED": "सर्वर से जुड़ा नहीं", "NO_REPLY": "सर्वर से जवाब नहीं आया"}.get(why, "नियम: %s" % why), 13,
                       c["MUTED"] if why in ("डेटा आ रहा है", "RULES_NOT_RUNNING") else c["GOLD"]))
        return out
    if rs.get("stale_reason"):
        out.append(p.t("सर्वर का ताज़ा जवाब नहीं आया (%s) • पुराने अंक" % rs["stale_reason"], 12, c["GOLD"]))
    if not rs.get("stale_reason") and (rs.get("age") or 0) > 60:   # B700: the service writes every 5-20 s
        out.append(p.t("⚠ नियम सेवा रुकी है: नीचे के अंक %s पुराने • लगे स्टॉप Delta पर रहते हैं" % old_word(rs["age"]), 13, c["RED"], True))
    pressed(p, rs, out)
    g = lambda x: c["GREEN"] if (x or 0) > 0 else c["RED"] if (x or 0) < 0 else c["WHITE"]
    # 1. SOL as it is now (its own service)
    sides = (sol or {}).get("sides") or {}
    sol_tot = sum(float((sides.get(s) or {}).get("pnl") or 0) for s in ("L", "S"))
    sday = (sol or {}).get("day") or {}
    sol_day = float(sday.get("L") or 0) + float(sday.get("S") or 0)
    part = lambda k: only in (None, k)   # noqa: E731
    if part("sol"):
        out.append(card(p, "SOL • हेज (अभी वाला)", bool((sol or {}).get("demo_on")), None,
                    ["आज %s • पक्का कुल %s • दिन की सीमा $%s" % (_m(sol_day), _m(sol_tot), ((sol or {}).get("settings") or {}).get("day_loss", "—")),
                     "सीमा पूरी होने पर भी पहले से Delta पर लगे औसत भर सकते हैं; स्टॉप वहीं रहता है"], g(sol_day)))
    # 2. ETH 3 + 2
    e = rs.get("eth") or {}
    lines = []
    for s, name in (("L", "LONG"), ("S", "SHORT")):
        sd = (e.get("sides") or {}).get(s) or {}
        if sd.get("open"):
            lines.append("%s: औसत %s/%s भरे • स्टॉप %s%% • अभी %s%s" % (name, sd.get("n"), sd.get("max"), sd.get("run_range") or "—", _m(sd.get("open_net")),
                                                                       (" • " + sd["stage_hold"]) if sd.get("stage_hold") else ""))
        else:
            lines.append("%s: खुला नहीं%s" % (name, (" • " + sd["block"]) if sd.get("block") else ""))
        why = refusal_word(sd.get("order_err"))
        if why:
            lines.append("%s: Delta ने नहीं माना: %s" % (name, why))
        if sd.get("lev_note"):
            lines.append("%s: %s" % (name, sd["lev_note"]))
        if sd.get("mode"):
            lines.append("%s खाता: %s margin" % (name, MODE_WORD.get(sd["mode"], sd["mode"])))
    eday = e.get("day") or {}
    etot = sum(float(((e.get("sides") or {}).get(s) or {}).get("pnl") or 0) for s in ("L", "S"))
    ed = float(eday.get("L") or 0) + float(eday.get("S") or 0)
    lines.append("आज %s • पक्का कुल %s • दिन की सीमा $%s%s" % (_m(ed), _m(etot), e.get("day_limit", "—"), " • सीमा पूरी: अगली 2 औसत और नया सौदा नहीं" if e.get("day_hit") else ""))
    new = [n for x, n in (("L", "LONG"), ("S", "SHORT")) if (((e.get("sides") or {}).get(x) or {}).get("pol") or {}).get("on")]   # B713: these sides no longer follow 3 + 2
    if new:
        lines.append("%s नए नियम पर%s: औसत, स्टॉप और घाटा नीचे लिखे हैं" % (" और ".join(new), " (चलता सौदा पुराने पर हो तो अगले से)"))
    if len(new) < 2:
        lines.append("3 औसत से शुरू, आख़िरी भरे तो 2 और (9 तक), स्टॉप साथ में 2 कदम आगे • 9 पर एक स्टॉप करीब $171 (सीमा $%s)" % e.get("cap", "—"))
    if part("eth"):
        out.append(card(p, "ETH • हेज" + ("" if len(new) == 2 else " 3 + 2"), bool(e.get("on")), "eth", lines, g(ed),
                        live=[(n, (e.get("sides") or {})[x].get("open_net")) for x, n in (("L", "LONG"), ("S", "SHORT")) if ((e.get("sides") or {}).get(x) or {}).get("open")],
                        more=[w for x in ("L", "S") for w in p.pol_rows((e.get("sides") or {}).get(x) or {}, x, "eth_")] if callable(getattr(p, "pol_rows", None)) else []))   # B704: the one hedge policy on the ETH hedge, each side's own switch and presses
    # 3. BTC 4-hour trend
    b = rs.get("btc") or {}
    po, ru = b.get("pos"), b.get("rule") or {}
    lines = ["%s %s lot @ %s • अभी %s • स्टॉप (Delta) %s" % ("LONG" if po["side"] > 0 else "SHORT", po.get("size"), po.get("entry"), _m(b.get("upnl")), po.get("stop"))
             if po and po.get("stop") else NO_STOP % (po.get("size"), po.get("entry"), _m(b.get("upnl"))) if po else "इंतज़ार: 7 दिन की ऊँचाई / निचाई टूटे तो सौदा • %s" % ("नियम की तरफ़ %s" % {1: "LONG", -1: "SHORT"}.get(ru.get("pos"), "कोई नहीं"))]
    if b.get("closing"):
        lines.append(CLOSING)
    if b.get("note"):
        lines.append(b["note"])
    lines.append("आज %s • पक्का कुल %s (%s सौदे) • सीमा $%s • पूँजी $%s • एक lot $%s" % (_m((b.get("day") or {}).get("pnl")), _m(b.get("pnl")), b.get("trades", 0),
                                                                                 b.get("day_limit", "—"), b.get("stake", "—"), b.get("lot_usd") or "—"))
    if part("btc"):
        out.append(card(p, "BTC • 4 घंटे की चाल", bool(b.get("on")), "btc", lines, g((b.get("day") or {}).get("pnl")), close="btc" if po else None,
                        live=[("LONG" if po["side"] > 0 else "SHORT", b.get("upnl"))] if po else []))
    # 4. gold 2x line
    o = rs.get("gold") or {}
    po = o.get("pos")
    lines = ["%s %s lot @ %s • अभी %s • स्टॉप (Delta) %s • लक्ष्य %s" % ("LONG" if po["side"] > 0 else "SHORT", po.get("size"), po.get("entry"), _m(o.get("upnl")),
                                                             po.get("stop"), po.get("tgt") or "नहीं लगा") if po and po.get("stop") else NO_STOP % (po.get("size"), po.get("entry"), _m(o.get("upnl"))) if po
             else (o.get("note") or "इंतज़ार: 4 में से 3 वोट एक तरफ़")]
    if o.get("closing"):
        lines.append(CLOSING)
    if rs.get("mode_c"):
        lines.append("BTC + सोना खाता: %s margin" % MODE_WORD.get(rs["mode_c"], rs["mode_c"]))
    for k in ("btc", "gold"):
        if (rs.get("lev_note") or {}).get(k):
            lines.append("%s: %s" % ("BTC" if k == "btc" else "सोना", rs["lev_note"][k]))
    lines.append("आज %s • पक्का कुल %s (%s सौदे) • सीमा $%s • margin $%s" % (_m((o.get("day") or {}).get("pnl")), _m(o.get("pnl")), o.get("trades", 0),
                                                                     o.get("day_limit", "—"), o.get("margin", "—")))
    if part("gold"):
        out.append(card(p, "सोना • लक्ष्य 2 गुना (3/4 वोट)", bool(o.get("on")), "gold", lines, g((o.get("day") or {}).get("pnl")), close="gold" if po else None,
                        live=[("LONG" if po["side"] > 0 else "SHORT", o.get("upnl"))] if po else []))
    if rs.get("err"):
        out.append(p.t("गड़बड़: " + " • ".join("%s %s" % kv for kv in rs["err"].items()), 11, c["RED"]))
    if part("table"):
        out.append(p.fold("rules_table", "सब नियम × सब कॉइन (सिर्फ़ रिकॉर्ड, असली भाव)", [table(p, rs.get("table") or {})]))
    return out


def card(p, title, on, key, lines, col, close=None, live=(), more=()):
    """B735 (owner 31 Dec 21:25): each running trade's profit or loss large on top, what is wrong in red, the day's sum and the buttons; the rule's words in the folded part."""
    ft, c = p.ft, p.c
    head = [p.t(title, 14, c["WHITE"], True), p.t("चालू" if on else "बंद", 12, c["GREEN"] if on else c["MUTED"], True)]
    ctr = [ft.Row(head, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)]
    if live:
        sign = lambda x: c["GREEN"] if (x or 0) > 0 else c["RED"] if (x or 0) < 0 else c["WHITE"]   # noqa: E731
        ctr.append(ft.Row([ft.Row([ft.Container(content=p.t(n, 11, c.get("BG", "#000000"), True), bgcolor=c.get("CALL" if n == "LONG" else "PUT", "#35C9C0"), border_radius=10, padding=5),
                                   p.t("%s$%.2f" % ("+" if (x or 0) > 0 else "-" if (x or 0) < 0 else "", abs(x or 0)), 21, sign(x), True)], spacing=6, tight=True) for n, x in live], spacing=16, wrap=True))
    bad = lambda x: x[:1] == "⚠" or "नहीं माना" in x   # noqa: E731
    ctr += [p.t(x, 12, c["RED"]) for x in lines[:-1] if bad(x)] + [p.t(x, 12, col or c["WHITE"]) for x in lines[-1:]]
    btns = []
    if key:
        btns.append(p.btn("बंद करो" if on else "चालू करो", lambda: ask_switch(p, key, on)))
    if close:
        btns.append(p.btn("अभी काटो", lambda: ask_close(p, close), color=c["RED"]))
    if btns:
        ctr.append(ft.Row(btns, spacing=6))
    how = [p.t(x, 12, c["WHITE"]) for x in lines[:-1] if not bad(x)] + list(more)
    return p.box(ctr + ([p.fold("rule_" + (key or "sol"), "नियम कैसे चल रहा है", how)] if how else []))


def table(p, tb):
    ft, c = p.ft, p.c
    coins = ("SOL", "ETH", "BTC", "GOLD")
    w = [92, 58, 58, 58, 58]
    cell = lambda txt, i, col=None, bold=False: ft.Container(content=p.t(txt, 11, col or c["WHITE"], bold), width=w[i])
    head = ft.Row([cell("नियम", 0, c["MUTED"], True)] + [cell("सोना" if x == "GOLD" else x, i + 1, c["MUTED"], True) for i, x in enumerate(coins)], spacing=2)
    out = [head]
    r = tb.get("rows") or {}
    for k, name in RULES:
        vals = [(r.get(x) or {}).get(k) for x in coins]
        out.append(ft.Row([cell(name, 0)] + [cell("—" if v is None else "%+.1f" % float(v), i + 1,
                                                    c["GREEN"] if (v or 0) > 0 else c["RED"] if (v or 0) < 0 else c["WHITE"]) for i, v in enumerate(vals)], spacing=2))
    out.append(p.t("$ में, फ़ीस और funding कटकर • पेपर, असली भाव • एक ही दिन से (लक्ष्य 2 गुना अपनी शुरुआत 25 दिसंबर से) • — = डेटा नहीं", 10, c["MUTED"]))
    return p.box(out)


def ask_switch(p, key, on):
    name = {"eth": "ETH हेज 3 + 2", "btc": "BTC 4 घंटे की चाल", "gold": "सोना लक्ष्य 2 गुना"}[key]
    if on:
        p.confirm("%s बंद करें?" % name, "नया सौदा नहीं खुलेगा। खुले सौदे का स्टॉप Delta पर लगा रहेगा।", lambda: p.page.run_task(send, p, key + "_off", name + " बंद"))
    else:
        p.confirm("%s चालू करें?" % name, "यह Delta के Demo (testnet) खाते में नक़ली पैसे से सौदे खोलेगा। असली पैसा नहीं लगेगा।",
                  lambda: p.page.run_task(send, p, key + "_on", name + " चालू"))


def ask_close(p, key):
    name = {"btc": "BTC चाल", "gold": "सोना"}[key]
    p.confirm("%s का सौदा अभी काटें?" % name, "सौदा अभी बाज़ार भाव पर बंद होगा और उसके बचे ऑर्डर हटेंगे।",
              lambda: p.page.run_task(send, p, "close_" + key, name + " बंद करने को भेजा"))


def old_word(sec):
    sec = int(sec)
    return "%d सेकंड" % sec if sec < 120 else "%d मिनट" % (sec // 60) if sec < 7200 else "%d घंटे" % (sec // 3600)


PRESS = {"eth_on": "ETH चालू", "eth_off": "ETH बंद", "btc_on": "BTC चालू", "btc_off": "BTC बंद", "gold_on": "सोना चालू", "gold_off": "सोना बंद",
         "close_eth": "ETH सौदे काटो", "close_btc": "BTC सौदा काटो", "close_gold": "सोने का सौदा काटो", "demo_on": "Demo चालू", "demo_off": "Demo बंद",
         "close_L": "LONG काटो", "close_S": "SHORT काटो", "close_all": "सब बंद", "mode_manual": "हाथ से काटना", "mode_auto": "अपने-आप काटना",
         "warn_ok_L": "LONG चेतावनी देखी", "warn_ok_S": "SHORT चेतावनी देखी"}
for _pre, _coin in (("", ""), ("eth_", "ETH ")):   # B704: the new rule's presses
    for _s, _n in (("L", "LONG"), ("S", "SHORT")):
        PRESS.update({_pre + "pol_on_" + _s: _coin + _n + " नया नियम चालू", _pre + "pol_off_" + _s: _coin + _n + " नया नियम बंद",
                      _pre + "pol_hold_" + _s: _coin + _n + " होल्ड", _pre + "pol_end_" + _s: _coin + _n + " होल्ड हटाओ",
                      _pre + "pol_resume_" + _s: _coin + _n + " औसत फिर चालू"})
    PRESS.update({"eth_close_L": "ETH LONG काटो", "eth_close_S": "ETH SHORT काटो"})


def pressed(p, st, out):
    """B700: what became of each press of the last 10 minutes - every one, in the order it was pressed"""
    from datetime import datetime, timedelta, timezone
    ist, at = timezone(timedelta(hours=5, minutes=30)), st.get("at") or 0
    for d in [x for x in st.get("pressed") or [] if isinstance(x, dict) and at - (x.get("t") or 0) < 600][-4:]:
        name = PRESS.get(d.get("a"), "दायरा बदलना" if str(d.get("a")).startswith("plan_") else str(d.get("a")))
        when = datetime.fromtimestamp(d.get("t") or 0, ist).strftime("%H:%M")
        out.append(p.t("%s बटन \"%s\": %s" % (when, name, "हो गया ✓" if d.get("ok") else d.get("why") or "नहीं हुआ"), 12, p.c["GREEN"] if d.get("ok") else p.c["RED"]))


async def send(p, action, done):
    import asyncio
    out = await asyncio.to_thread(p.gw.rules_cmd, action)
    p.snack(done if out.get("ok") else "नहीं गया: %s" % (out.get("reason") or out.get("detail") or "?"))
    await p.refresh()


NO_STOP = "⚠ Delta पर स्टॉप नहीं है: %s lot @ %s • अभी %s • सर्वर फिर लगा रहा है"   # B700: red; the stop shown is the one Delta really holds
CLOSING = "⚠ बंद हो रहा है: Delta ने अभी पूरा बंद नहीं किया, सर्वर हर कुछ सेकंड में फिर कोशिश कर रहा है"
MODE_WORD = {"isolated": "Isolated (हर सौदे का अपना)", "cross": "Cross (पूरा खाता साझा)", "portfolio": "Portfolio (पूरा खाता साझा)"}


def refusal_word(err):
    """B696: Delta's refusal of an ETH order in plain Hindi (the code stays at the end, so it can be looked up)"""
    e = str(err or "").strip()
    if not e:
        return ""
    step, _, e = e.rpartition("|") if "|" in e else ("", "", e)   # B698: "step|Delta's words"
    pre = (STEP_WORD.get(step, step) + " पर: ") if step else ""
    return pre + _refusal(e.strip())


STEP_WORD = {"leverage": "leverage बदलना", "open": "खुलने का ऑर्डर", "stop": "स्टॉप", "tp": "TP", "avg": "औसत", "read": "Delta से पढ़ना"}


def _refusal(e):
    m = e.lower()
    if m.split()[-1:] == ["unsupported"]:
        return "Delta इस खाते में यह नहीं मानता (%s)" % e
    if "insufficient_margin" in m:
        return "खाते में margin कम (%s)" % e
    if "portfolio" in m or "cross" in m or "margin_mode" in m:
        return "खाते का margin तरीका इसे नहीं मानता (%s)" % e
    if "leverage" in m:
        return "leverage नहीं बदला (%s)" % e
    return e


def key_word(rs, s):
    saved = bool((rs.get("keys") or {}).get(s))
    if rs.get("keys") is None:
        return "देख रहा है…"
    err = (rs.get("key_err") or {}).get(s)
    if s in ("A", "B"):
        sd = ((rs.get("eth") or {}).get("sides") or {}).get("L" if s == "A" else "S") or {}
        err = err or sd.get("key_err")
        if saved and sd.get("key_state") == "ok":
            return "चल रही ✓ (Delta जवाब दे रहा है)"
    if s == "C" and saved and rs.get("key_c") == "ok":   # B696: a signed call with key C worked
        return "चल रही ✓ (Delta जवाब दे रहा है)"
    if not saved:
        return "नहीं"
    return "सहेजी है, पर Delta नहीं मान रहा: %s" % err if err else "सहेजी है"

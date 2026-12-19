"""B283 inline advice (pure: no Flet, no network, no orders).

One coin, three sides: the SAME fields (premium, SL, target, average, lots) carry a caption BEFORE the order (ticket),
WHILE it runs (order card) and AFTER it closes. Every function returns a list of lines:
    {"text": str, "tone": "good|warn|bad|muted|info", "chip": None | {"label": str, "set": {...}}}
`chip["set"]` is applied only when the owner taps it; nothing is ever filled or sent by itself. Numbers are arithmetic opinion
from the server advisor (candles, daily history, 6 boxes, Black-Scholes translation of levels), not a guarantee.
"""


def _n(x):
    try:
        v = float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


def _m(x):
    return format(x, ",.0f")


def _p(x):
    return format(x, ",.2f")


def line(text, tone="muted", chip=None):
    return {"text": text, "tone": tone, "chip": chip}


def chip(label, **fields):
    return {"label": label, "set": fields}


def usable(res):
    """The gateway wrapper forces ok=True on any 200 answer, so a failed advisor answer ({'ok':False,'reason':..}) looks fine.
    Real advice always carries a plan and the premium levels."""
    return bool(res) and bool(res.get("plan")) and _n(res.get("stop_premium")) is not None and _n(res.get("target_premium")) is not None


def why_not(res):
    r = res or {}
    return str(r.get("reason") or r.get("detail") or ("सर्वर से जवाब नहीं मिला" if not r else "सलाह अभी बन नहीं सकी"))


PLAN_TONE = {"NOW": "good", "WAIT": "warn", "AVOID": "bad"}
PLAN_HI = {"NOW": "अभी लगा सकते हैं", "WAIT": "रुकिए", "AVOID": "अभी न लगाएँ"}


FACTOR_HI = {"1m": "1 मिनट", "5m": "5 मिनट", "15m": "15 मिनट", "vwap": "VWAP", "prev_close": "कल का बंद", "trend5d": "5 दिन का रुझान",
             "trend30d": "30 दिन का रुझान", "momentum": "ताज़ा गति", "T": "T बॉक्स", "C": "C बॉक्स", "F": "F बॉक्स", "O": "O बॉक्स",
             "M60": "M बॉक्स 60 मिनट", "news": "खबर"}


def factors_hi(names):
    """B305: plain Hindi names for the checks (was a raw English list like ['vwap', 'T'])."""
    return ", ".join(FACTOR_HI.get(n, str(n)) for n in (names or [])) or "कोई नहीं"


# ---------------------------------------------------------------- before the order (ticket)
def entry_lines(res, prem, time_level=None, time_text=None):
    """Under the premium/entry box."""
    if not usable(res):
        return [line("बाज़ार-आधारित सलाह अभी नहीं बनी: " + why_not(res), "warn")]
    out = []
    plan = res.get("plan")
    yes_, no_ = res.get("yes"), res.get("no")
    if not (isinstance(yes_, list) and isinstance(no_, list)):   # older/short answers carry plain counts
        out.append(line("%s • %s • बाज़ार का साथ %s%% (हाँ %s / ना %s)" % (PLAN_HI.get(plan, plan), res.get("verdict", ""), res.get("agree_pct", "-"),
                                                                           res.get("yes", "-"), res.get("no", "-")), PLAN_TONE.get(plan, "warn")))
        yes_ = no_ = None
    if yes_ is not None:
        out.append(line("%s • %s • बाज़ार का साथ %s%% (%d में से %d संकेत आपके साथ) • हाँ: %s • ना: %s" % (
            PLAN_HI.get(plan, plan), res.get("verdict", ""), res.get("agree_pct", "-"), len(yes_) + len(no_), len(yes_),
            factors_hi(yes_), factors_hi(no_)), PLAN_TONE.get(plan, "warn")))
    out.append(line(res.get("text", ""), PLAN_TONE.get(plan, "warn")))
    mp, pm = _n(res.get("max_pay")), _n(prem)
    if mp is not None and pm is not None:
        if pm > mp:
            out.append(line("आपका भाव ₹%s सीमा ₹%s से ऊपर: यहाँ जोखिम:इनाम 1:1.5 से नीचे चला जाता है" % (_p(pm), _p(mp)), "bad"))
        else:
            out.append(line("भाव ₹%s सीमा ₹%s के अंदर ✓ (इससे ऊपर न दें)" % (_p(pm), _p(mp)), "good"))
    d = _n(res.get("delta"))
    iv = _n(res.get("iv"))
    bits = []
    if iv is not None:
        bits.append("IV %.0f%%" % (iv * 100))
    if d:
        bits.append("डेल्टा %.2f → प्रीमियम ₹1 बढ़ने को अंडरलाइंग लगभग %.1f अंक चलना होगा" % (d, 1.0 / abs(d)))
    if res.get("days_to_expiry") is not None:
        bits.append("एक्सपायरी में %.1f दिन" % res["days_to_expiry"])
    if bits:
        out.append(line(" • ".join(bits), "muted"))
    for n in res.get("notes") or []:
        out.append(line("⚠ " + str(n), "warn"))
    if time_text:
        out.append(line("समय: " + time_text, {"good": "good", "warn": "warn", "bad": "bad"}.get(time_level, "muted")))
    return out


def sl_lines(res, entry, sl, qty, capital=None, risk_pct=None):
    """Under the SL box."""
    if not usable(res):
        return []
    e, s, adv = _n(entry), _n(sl), _n(res.get("stop_premium"))
    out = []
    if adv is None or not e:
        return out
    tip = chip("सलाह ₹%s लगाएँ" % _p(adv), sl_price=adv)
    ustop = res.get("underlying_stop")
    base = "SL सलाह ₹%s" % _p(adv) + ((" (अंडरलाइंग ₹%s टूटने पर)" % _p(ustop)) if ustop else "")
    if s is None:
        out.append(line(base, "info", tip))
        return out
    dist_t, dist_a = e - s, e - adv
    if dist_t <= 0:
        out.append(line("SL एंट्री से नीचे होना चाहिए • " + base, "bad", tip))
        return out
    ratio = dist_t / dist_a if dist_a > 0 else 1.0
    if ratio < 0.6:
        out.append(line("आपका SL सलाह से बहुत पास (%.0f%%): मामूली हिलने पर कट सकता है • %s" % (ratio * 100, base), "warn", tip))
    elif ratio > 1.5:
        out.append(line("आपका SL सलाह से %.1f गुना दूर: नुकसान बड़ा होगा • %s" % (ratio, base), "warn", tip))
    else:
        out.append(line("आपका SL सलाह के पास ✓ • " + base, "good"))
    q = _n(qty)
    if q:
        loss = dist_t * q
        extra = ""
        cap, rp = _n(capital), _n(risk_pct)
        if cap and rp:
            limit = cap * rp / 100.0
            extra = " • पूँजी का %.2f%% (तय सीमा ₹%s)" % (100 * loss / cap, _m(limit))
            if loss > limit * 1.001:
                out.append(line("SL पर नुकसान ₹%s%s — सीमा से ऊपर, लॉट घटाएँ या SL पास करें" % (_m(loss), extra), "bad"))
                return out
        out.append(line("SL लगा तो नुकसान ₹%s%s" % (_m(loss), extra), "muted"))
    return out


def tg_lines(res, entry, sl, tg, qty):
    """Under the target box."""
    if not usable(res):
        return []
    e, s, t, adv = _n(entry), _n(sl), _n(tg), _n(res.get("target_premium"))
    if adv is None or not e:
        return []
    out = []
    tip = chip("सलाह ₹%s लगाएँ" % _p(adv), tg_price=adv)
    utg = res.get("underlying_target")
    base = "टारगेट सलाह ₹%s" % _p(adv) + ((" (अंडरलाइंग ₹%s पर)" % _p(utg)) if utg else "")
    if t is None:
        out.append(line(base + " • बाज़ार का साथ %s%%" % res.get("agree_pct", "-"), "info", tip))
        return out
    if t <= e:
        out.append(line("टारगेट एंट्री से ऊपर होना चाहिए • " + base, "bad", tip))
        return out
    if t > adv * 1.3:
        out.append(line("आपका टारगेट सलाह से काफ़ी दूर: पहुँचने की संभावना घटती है • " + base, "warn", tip))
    elif t < adv * 0.7:
        out.append(line("आपका टारगेट सलाह से पास: मुनाफ़ा जल्दी बँधेगा पर इनाम कम • " + base, "warn", tip))
    else:
        out.append(line("आपका टारगेट सलाह के पास ✓ • " + base, "good"))
    if s is not None and e > s:
        rr = (t - e) / (e - s)
        tone = "good" if rr >= 1.5 else "warn" if rr >= 1.0 else "bad"
        q = _n(qty)
        profit = (" • टारगेट पर मुनाफ़ा ₹%s" % _m((t - e) * q)) if q else ""
        out.append(line("आपका जोखिम:इनाम 1:%.1f%s" % (rr, profit), tone))
        need = 100.0 / (100.0 + rr * 100.0)
        out.append(line("इस अनुपात में हर 100 में से लगभग %d सौदे सही जाएँ तभी बराबरी (ब्रेक-ईवन)" % round(need * 100), "muted"))
    return out


def avg_lines(res, entry, base_row, rows, capital=None, risk_pct=None, wait=None):
    """Under the average boxes. `rows` = option_ticket.averaging_scenarios output (first row is 'no averaging')."""
    if not usable(res):
        return []
    out = []
    e = _n(entry)
    s_adv, t_adv = _n(res.get("stop_premium")), _n(res.get("target_premium"))
    for i, w in enumerate(wait or []):
        pl = _n((w or {}).get("premium"))
        if not e or not pl or s_adv is None or t_adv is None or pl <= s_adv or pl >= e:
            continue
        avg = (e + pl) / 2.0
        rr = (t_adv - avg) / (avg - s_adv) if avg > s_adv else None
        out.append(line("औसत %d सलाह: ₹%s पर (अंडरलाइंग ₹%s के पास) → बराबर लॉट पर नया औसत ₹%s%s" % (
            i + 1, _p(pl), _p(w.get("underlying")), _p(avg), (" • जोखिम:इनाम 1:%.1f" % rr) if rr else ""), "info",
            chip("औसत %d भरें" % (i + 1), lv=i, price=round(pl, 2), stop=s_adv, target=t_adv)))
    if not out:
        out.append(line("औसत के लिए सलाह लायक सपोर्ट अभी पास नहीं • बिना औसत के चलना बेहतर", "muted"))
    if rows and len(rows) > 1:
        b = rows[0]
        cap, rp = _n(capital), _n(risk_pct)
        for r in rows[1:]:
            more = max(r["loss_at_stop"] - b["loss_at_stop"], 0)
            msg = "%s: SL टूटे तो औसत न करने से ₹%s ज़्यादा नुकसान" % (r["label"], _m(more))
            tone = "muted"
            if cap and rp and r["loss_at_stop"] > cap * rp / 100.0 * 1.001:
                msg += " • कुल ₹%s तय जोखिम सीमा ₹%s से ऊपर" % (_m(r["loss_at_stop"]), _m(cap * rp / 100.0))
                tone = "bad"
            out.append(line(msg, tone))
    out.append(line("औसत तभी जब अंडरलाइंग सपोर्ट पर टिके; SL टूटे तो औसत वाली मात्रा भी कटेगी", "muted"))
    return out


def lots_lines(sz, typed_lots, cap=None, rp=None):
    """Under the lots box. `sz` = v3_capital.size_for_risk output."""
    if not sz:
        return []
    n = _n(typed_lots)
    msg = "आपकी पूँजी ₹%s और %s%% जोखिम से अधिकतम %d लॉट (सीमा: %s) • SL पर नुकसान ₹%s • लगेगा ₹%s" % (
        _m(cap or 0), format(rp or 0, "g"), sz["lots"], sz["limited_by"], _m(sz["loss_at_stop"]), _m(sz["invested"]))
    out = []
    if n is not None and sz["lots"] and n > sz["lots"]:
        out.append(line("आपके %d लॉट सीमा %d से ज़्यादा • " % (n, sz["lots"]) + msg, "bad", chip("%d लॉट करें" % sz["lots"], lots=sz["lots"])))
    elif sz["lots"] == 0:
        out.append(line("इस SL पर एक लॉट भी सीमा से ऊपर बैठता है • " + msg, "bad"))
    else:
        out.append(line(msg, "good" if (n or 0) <= sz["lots"] else "warn",
                        chip("%d लॉट करें" % sz["lots"], lots=sz["lots"]) if n != sz["lots"] else None))
    return out


def cash_lines(cv):
    """One line: same idea in the share vs the option."""
    if not cv:
        return []
    c, o = cv["cash"], cv["option"]
    return [line("कैश बनाम ऑप्शन (1 लॉट के बराबर): कैश ₹%s लगे, मुनाफ़ा ₹%s / नुकसान ₹%s (1:%.1f) | ऑप्शन ₹%s लगे, मुनाफ़ा ₹%s / नुकसान ₹%s (1:%.1f) → %s बेहतर: %s" % (
        _m(c["cost"]), _m(c["profit"]), _m(c["loss"]), c["rr"], _m(o["cost"]), _m(o["profit"]), _m(o["loss"]), o["rr"], cv["pick"], cv["why"]), "muted")]


# ---------------------------------------------------------------- while it runs (order card)
def progress(o):
    """How far the price has walked from entry toward target (0..1+) and toward the stop (0..1+). BUY and SELL."""
    e, st, tg, ltp = _n(o.get("entry")), _n(o.get("stop")), _n(o.get("target")), _n(o.get("ltp"))
    if not e or ltp is None:
        return None, None
    sign = 1 if o.get("side") == "BUY" else -1
    to_t = ((ltp - e) * sign) / (abs(tg - e)) if tg is not None and tg != e else None
    to_s = ((e - ltp) * sign) / (abs(e - st)) if st is not None and st != e else None
    return to_t, to_s


def status(o, it=None):
    """('headline', tone, key). key: no_price|no_stop|stop_near|ok|profit|target_near|act."""
    to_t, to_s = progress(o)
    if to_t is None and to_s is None:
        return "भाव का इंतज़ार", "muted", "no_price"
    if o.get("stop") is None:
        return "स्टॉप नहीं लगा — पहले SL लगाएँ", "bad", "no_stop"
    if to_s is not None and to_s >= 0.75:
        return "स्टॉप के बहुत नज़दीक (%.0f%% रास्ता तय) — सावधान" % (min(to_s, 1) * 100), "bad", "stop_near"
    if it and it.get("level") == "act":
        return "सलाह: कार्रवाई चाहिए", "warn", "act"
    if to_t is not None and to_t >= 0.8:
        return "टारगेट के पास (%.0f%%) — मुनाफ़ा बचाएँ" % (min(to_t, 1) * 100), "good", "target_near"
    if to_t is not None and to_t >= 0.5:
        return "अच्छा चल रहा है (%.0f%% टारगेट तक) — स्टॉप ऊपर करने का समय" % (to_t * 100), "good", "profit"
    if to_s is not None and to_s >= 0.4:
        return "थोड़ा दबाव में (स्टॉप की ओर %.0f%%)" % (to_s * 100), "warn", "ok"
    return "ठीक चल रहा है", "good", "ok"


def order_lines(o, it=None):
    """{'head':[...], 'sl':[...], 'tg':[...], 'avg':[...]} for an OPEN order; same fields as the ticket."""
    head_t, tone, key = status(o, it)
    fp = _n(o.get("floating_pnl")) or 0.0
    ltp = _n(o.get("ltp"))
    head = [line(head_t + ((" • अभी ₹%s • P&L %s₹%s" % (_p(ltp), "+" if fp >= 0 else "-", _p(abs(fp)))) if ltp is not None else ""), tone)]
    if it and type(it.get("agree_pct")) in (int, float):
        head.append(line("टारगेट की तरफ़ जाने की गणना-राय %s%% (अनुमान, गारंटी नहीं)" % it["agree_pct"], "muted"))
    e, st, tg = _n(o.get("entry")), _n(o.get("stop")), _n(o.get("target"))
    sign = 1 if o.get("side") == "BUY" else -1
    sl, tgl, avg = [], [], []
    ns = _n((it or {}).get("new_stop"))
    nt = _n((it or {}).get("new_target"))
    to_t, to_s = progress(o)
    if st is None:
        sl.append(line("स्टॉप खाली है — कोई सुरक्षा नहीं", "bad"))
    else:
        sl.append(line("स्टॉप तक %s%% बाक़ी%s" % (o.get("to_stop_pct", "-"), (" • लगा तो नुकसान ₹%s" % _m(abs(e - st) * (_n(o.get("qty")) or 0))) if e else ""),
                       "bad" if key == "stop_near" else "muted"))
    if ns is not None and (st is None or (ns - st) * sign > 0):
        why = (it or {}).get("reasons") or []
        sl.append(line("स्टॉप ऊपर करें: ₹%s%s" % (_p(ns), (" • " + str(why[0])) if why else ""), "info", chip("स्टॉप ₹%s लागू करें" % _p(ns), stop=ns)))
    elif key == "profit" and e and st is not None and (e - st) * sign > 0:
        sl.append(line("आधे से ज़्यादा रास्ता तय: स्टॉप लागत (₹%s) पर ले आएँ तो नुकसान नहीं रहेगा" % _p(e), "info", chip("स्टॉप लागत पर करें", stop=round(e, 2))))
    elif key == "target_near" and e and ltp is not None and st is not None:
        lock = round(e + (ltp - e) * 0.5, 2) if sign > 0 else round(e - (e - ltp) * 0.5, 2)
        if (lock - st) * sign > 0:
            sl.append(line("टारगेट पास है: स्टॉप आधे मुनाफ़े (₹%s) पर ले आएँ" % _p(lock), "info", chip("स्टॉप ₹%s करें" % _p(lock), stop=lock)))
    if tg is None:
        tgl.append(line("टारगेट खाली है", "warn"))
    else:
        tgl.append(line("टारगेट तक %s%% बाक़ी" % o.get("to_target_pct", "-"), "muted"))
    if nt is not None and (tg is None or abs(nt - tg) > 1e-9):
        tgl.append(line("टारगेट सलाह: ₹%s" % _p(nt), "info", chip("टारगेट ₹%s लागू करें" % _p(nt), target=nt)))
    for lv in o.get("levels") or []:
        p = _n(lv.get("price"))
        if p is None:
            continue
        gap = abs((ltp - p) / ltp * 100) if ltp else None
        avg.append(line("औसत बाक़ी: ₹%s × %s लॉट%s • शाम 15:30 पर रद्द" % (_p(p), lv.get("lots"), (" • भाव से %.1f%% दूर" % gap) if gap is not None else ""), "muted"))
    return {"head": head, "sl": sl, "tg": tgl, "avg": avg, "key": key}


# ---------------------------------------------------------------- after it closes
def closed_lines(o):
    """Result caption for a CLOSED order, same card."""
    pnl = _n(o.get("pnl"))
    if pnl is None:
        return [line("बंद", "muted")]
    reason = str(o.get("reason") or "")
    why = {"TARGET": "टारगेट लगा", "STOP": "स्टॉप लगा", "STOP_LOSS": "स्टॉप-लॉस लगा", "TARGET_HIT": "टारगेट लगा", "SQUARE_OFF": "दिन के अंत में बंद", "TIME": "समय पूरा", "TRAIL": "ट्रेल स्टॉप लगा", "MANUAL": "हाथ से बंद", "SQUAREOFF": "दिन के अंत में बंद"}.get(reason.upper(), reason)
    return [line("%s • %s₹%s" % (why, "+" if pnl >= 0 else "-", _m(abs(pnl))), "good" if pnl > 0 else "bad" if pnl < 0 else "muted")]


# ---------------------------------------------------------------- when the server cannot give market-based advice
# B290: NO rule-of-thumb percentages. SL and target must always come from the market (server advice). Without it a field shows only
# neutral facts computed from what the owner typed, plus the reason the advice is missing (see entry_lines).
def facts_lines(entry, sl, tg, qty, capital=None, risk_pct=None, size=None, typed_lots=None):
    """Returns {'sl': [...], 'tg': [...], 'lots': [...]}; no suggested levels, no chips."""
    e = _n(entry)
    out = {"sl": [], "tg": [], "lots": []}
    if not e or e <= 0:
        return out
    s_, t_, q = _n(sl), _n(tg), _n(qty)
    if s_ is not None and e > s_ and q:
        loss = (e - s_) * q
        msg = "SL लगा तो नुकसान ₹%s" % _m(loss)
        cap, rp = _n(capital), _n(risk_pct)
        tone = "muted"
        if cap and rp and loss > cap * rp / 100.0 * 1.001:
            msg += " — तय जोखिम सीमा ₹%s से ऊपर" % _m(cap * rp / 100.0)
            tone = "bad"
        out["sl"].append(line(msg, tone))
        if t_ is not None and t_ > e:
            out["tg"].append(line("आपका जोखिम:इनाम 1:%.1f (बाज़ार-सलाह के बिना, सिर्फ़ आपके अंकों का हिसाब)" % ((t_ - e) / (e - s_)), "muted"))
    elif s_ is None:
        out["sl"].append(line("SL खाली — बाज़ार-आधारित सलाह आने पर यहाँ स्तर दिखेगा", "muted"))
    if size:
        out["lots"] = lots_lines(size, typed_lots, capital, risk_pct)
    return out

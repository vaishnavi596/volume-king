"""B279 smart Doctor summary (pure, no Flet, no network, no orders).

Turns the phone's existing read-only reports (master report, active report) and the server's report checks into ONE errors-first
list. Every finding says WHERE, WHAT, WHY and WHAT TO DO, and may carry a fix id the app can run:
  "safe_repair"        -> the existing bounded local repair
  "server:<action>"    -> one whitelisted server action (master key only)
Market-closed context: live-only facts ("not live", "no quote proof", "0 verified boxes") are healthy then, never errors."""

LEVELS = ("error", "warn", "ok")

SERVER_CHECK_TEXT = {
    "updater": ("सर्वर अपडेटर", "नया कोड लगाने का काम फेल/अटका है", "अभी अपडेट चलाएँ; फिर भी फेल हो तो लॉग देखें", "server:update_now"),
    "quotes_fresh": ("सर्वर भाव (quotes)", "भावों की फ़ाइल पुरानी है", "सिग्नल-रनर दोबारा चालू करें", "server:restart_runner"),
    "boxes_fresh": ("सर्वर 6 बॉक्स", "बॉक्स टेबल पुरानी है", "सिग्नल-रनर दोबारा चालू करें", "server:restart_runner"),
    "boxes_complete": ("सर्वर 6 बॉक्स", "कुछ नामों के T/C/M खाली हैं (कैंडल कम)", "कुछ मिनट रुकें; न भरे तो रनर रीस्टार्ट", "server:restart_runner"),
    "scanner_ok": ("सर्वर Scanner", "Scanner टेबल अधूरी (नाम < 40 या फ़िल्टर ≠ 17)", "रनर रीस्टार्ट करें", "server:restart_runner"),
    "scanner_fresh": ("सर्वर Scanner", "Scanner टेबल पुरानी है", "रनर रीस्टार्ट करें", "server:restart_runner"),
    "holiday_calendar": ("छुट्टी सूची", "2027 की NSE छुट्टी सूची अभी नहीं जुड़ी", "NSE की आधिकारिक सूची आते ही जोड़नी है (दिसंबर में)", None),
    "chains": ("सर्वर ऑप्शन चेन", "ऑप्शन चेन के नाम कम हैं", "थोड़ा रुकें; न भरे तो रनर रीस्टार्ट", "server:restart_runner"),
    "candles": ("सर्वर कैंडल", "कैंडल फ़ाइल में नाम कम हैं", "रनर रीस्टार्ट करें", "server:restart_runner"),
    "daily": ("सर्वर दैनिक इतिहास", "दैनिक कैंडल के नाम कम हैं", "रनर रीस्टार्ट करें (12 घंटे में खुद भरता है)", None),   # B443: informational only - a runner restart does not refill the nightly daily history (it killed the simulator on 07 Dec 18:34)
    "token": ("Dhan टोकन", "Dhan ने सर्वर का टोकन नहीं माना या घड़ियाँ कम", "सर्वर 10 मिनट में ख़ुद नया टोकन बनाता है (B531); न बने तो पर्ची token_health देखें", None),
    "chain_calls": ("सर्वर ऑप्शन चेन कॉल", "बाज़ार खुला है और चेन के सारे कॉल फेल (Dhan 502/429)", "गेटवे रीस्टार्ट करें; न सुधरे तो कुछ मिनट रुककर दोबारा जाँचें", "server:restart_gateway"),
    # B700: only told, never repaired by itself (fix None): a restart in the middle of open Demo trades is the owner's decision
    "crypto_fresh": ("क्रिप्टो सेवा", "क्रिप्टो सेवा 5 मिनट से रुकी है, उसके अंक पुराने हैं", "रिपोर्ट भेजें", None),
    "demo_fresh": ("Demo SOL सेवा", "SOL Demo की सेवा 5 मिनट से रुकी है; स्टॉप और TP Delta पर लगे रहते हैं", "रिपोर्ट भेजें", None),
    "rules_fresh": ("Demo ETH / BTC / सोना सेवा", "यह Demo सेवा 5 मिनट से रुकी है; लगे स्टॉप Delta पर रहते हैं", "रिपोर्ट भेजें", None),
    "paper_error": ("सर्वर पेपर इंजन", "पेपर इंजन ने त्रुटि दर्ज की", "गेटवे रीस्टार्ट करें; लॉग देखें", "server:restart_gateway"),
}
PHONE_LANE_POINTS = ("CONNECTION", "EQUITY_QUOTE_COVERAGE", "WATCHLIST_FAIR_REFRESH", "CONTINUOUS_QUOTE_AND_CANDLE_FRESHNESS", "HISTORICAL_INDEX_WORKER")
# B678 (owner 24 Dec "हाँ, हटा दो"): the phone's old self-checks of its OWN candle work and of the old last-trade-time mark. The server does this
# work now (its own quotes_fresh / boxes_fresh / candles checks stay), so on a healthy market day they could only ever say "not verified".
# Not counted while the server feeds the app and the phone's own scan is off; a real failure (status ERROR) is still shown.
OBSOLETE_PHONE_POINTS = ("WATCHLIST_FAIR_REFRESH", "CONTINUOUS_QUOTE_AND_CANDLE_FRESHNESS", "HISTORICAL_INDICATOR_RUNTIME", "HISTORICAL_INDEX_WORKER",
                         "QUOTE_TIMESTAMP_OBSERVATION")
POINT_HI = {"CONNECTION": "कनेक्शन", "EQUITY_QUOTE_COVERAGE": "शेयरों के भाव", "INDEX_QUOTE_COVERAGE": "इंडेक्स के भाव", "WATCHLIST_ROSTER": "वॉचलिस्ट के नाम",
            "WATCHLIST_SIGNAL_CACHE": "वॉचलिस्ट के सिग्नल", "WATCHLIST_FAIR_REFRESH": "वॉचलिस्ट ताज़ा होना", "OBSERVED_ERRORS": "स्क्रीन की त्रुटियाँ",
            "SERVER_PAPER_ENGINE": "सर्वर का पेपर इंजन", "GATEWAY_SSK": "सर्वर की चाबी (SSK)", "OPTIONS_CHAIN_AGE": "ऑप्शन चेन पुरानी", "O_VOTE_AGE": "O वोट पुराना",
            "SCANNER_STUCK": "Scanner रुका", "SUPER_FIVE_STALE": "Super Five पुराना", "WATCHLIST_NO_PROGRESS": "वॉचलिस्ट रुकी", "QUOTE_CONTRACT": "भाव का ढाँचा"}
ERROR_SERVER_CHECKS = ("updater", "token", "paper_error", "quotes_fresh", "boxes_fresh")


def _f(level, area, what, why="", todo="", fix=None, key=None):
    return {"level": level, "area": area, "what": what, "why": why, "todo": todo, "fix": fix, "key": key or (area + ":" + what)[:60]}


def _g(d, *path, default=None):
    for k in path:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
    return default if d is None else d


def phone_findings(master, active, ctx):
    """Findings from the phone's two reports. ctx: market_open (bool), server_connected (bool)."""
    out = []
    ok = []
    market = bool(ctx.get("market_open"))
    seg = _g(master, "segments", default={}) or {}
    gw = seg.get("GATEWAY_REFRESH") or {}
    if gw:
        if gw.get("oracle_connected") is False:
            out.append(_f("error", "कनेक्शन", "सर्वर (Oracle) से फ़ोन जुड़ा नहीं", "SSK/सर्वर लॉगिन नहीं है, इसलिए कोई सर्वर-डेटा नहीं आएगा", "Settings में SSK से जुड़ें", None, "gw_oracle"))
        else:
            ok.append("फ़ोन ↔ सर्वर जुड़ा")
        if gw.get("dhan_connected") is False and ctx.get("server_connected"):
            ok.append("फ़ोन का अपना Dhan बंद — सर्वर-डेटा चल रहा है (सामान्य)")
    wl = seg.get("WATCHLIST_54_70") or {}
    if wl:
        if (wl.get("duplicate_assignments") or 0) > 0:
            out.append(_f("error", "वॉचलिस्ट", "%s नाम दो-दो बार हैं" % wl["duplicate_assignments"], "एक नाम कई सूचियों में है", "डुप्लिकेट हटाएँ", None, "wl_dup"))
        elif wl.get("unique_selected_equities") != wl.get("verified_registry_equities"):
            out.append(_f("warn", "वॉचलिस्ट", "चुने %s नाम, सत्यापित %s" % (wl.get("unique_selected_equities"), wl.get("verified_registry_equities")), "कुछ नाम Dhan सूची में सत्यापित नहीं", "वॉचलिस्ट जाँचें", None, "wl_count"))
        else:
            ok.append("वॉचलिस्ट %s नाम ठीक" % wl.get("unique_selected_equities"))
        if market and ctx.get("phone_dhan") and (wl.get("selected_valid_dhan_prices") or 0) == 0:
            out.append(_f("warn", "वॉचलिस्ट", "0 नामों के Dhan भाव", "बाज़ार खुला है पर भाव नहीं आए", "सर्वर भाव देखें / रनर रीस्टार्ट", "server:restart_runner", "wl_prices"))
    ct = seg.get("CANDLE_TIMEFRAMES") or {}
    if ct and ((ctx or {}).get("scanner_hidden") or (ctx or {}).get("phone_scan_off")):   # B547: phone scanner is off -> its candle history is not used
        ct = {}
    if ct:
        if ct.get("scanner_matching_history") is False or (ct.get("selected_scanner_history_bars") or 0) < 60:
            out.append(_f("warn", "कैंडल", "Scanner के लिए कैंडल इतिहास कम (%s बार)" % ct.get("selected_scanner_history_bars"), "चुने टाइमफ़्रेम का इतिहास नहीं मिला", "Scanner में Refresh दबाएँ", None, "candle_hist"))
        else:
            ok.append("कैंडल इतिहास %s बार" % ct.get("selected_scanner_history_bars"))
    sc = seg.get("SCANNER_17") or {}
    if sc:
        if sc.get("selected_filters") != 17:
            out.append(_f("warn", "फ़िल्टर", "सक्रिय फ़िल्टर %s हैं (मालिक का सेट 17)" % sc.get("selected_filters"), "फ़िल्टर बदले गए हैं", "Settings → फ़िल्टर → Restore default 17", None, "f17"))
        elif (sc.get("remaining_unavailable") or 0) > 0 and market and ctx.get("phone_dhan"):   # B381: the phone scans only with its own Dhan on and the market open; otherwise the server table does it
            out.append(_f("warn", "फ़िल्टर", "%s फ़िल्टर की गणना नहीं हो पा रही" % sc["remaining_unavailable"], "इनका डेटा नहीं मिला", "Scanner Refresh; न हो तो रिपोर्ट भेजें", None, "f_calc"))
        else:
            ok.append("17 फ़िल्टर: %s गणना + %s संदर्भ" % (sc.get("calculated"), sc.get("oi_context_only")))
    sf = seg.get("SUPER_FIVE_ENGINES") or {}
    if sf:
        if market and (sf.get("verified_boxes") or 0) == 0 and not ctx.get("server_table_ok") and not ctx.get("srv_not_fetched"):   # B659
            out.append(_f("warn", "Super Five", "कोई बॉक्स सत्यापित नहीं", "बाज़ार खुला है पर न फ़ोन, न सर्वर के बॉक्स आए", "सर्वर जाँच देखें", "server:restart_runner", "sf_boxes"))
        else:
            ok.append("Super Five इंजन" + ("" if market else " (बाज़ार बंद: लाइव सत्यापन ज़रूरी नहीं)"))
    di = seg.get("DASHBOARD_INDICES") or {}
    if di:
        q = di.get("quotes_present") or {}
        missing = [k for k, v in q.items() if not v]
        if missing and market:
            out.append(_f("error", "डैशबोर्ड", "इंडेक्स भाव नहीं: " + ", ".join(missing), "बाज़ार खुला है पर भाव नहीं आए", "सर्वर भाव ताज़ा करें", "server:restart_runner", "dash_idx"))
        elif missing:
            ok.append("इंडेक्स भाव: बाज़ार बंद, अंतिम भाव")
        else:
            ok.append("3 इंडेक्स भाव मौजूद")
    on = seg.get("OPTIONS_NEWS_FUTURES") or {}
    if on:
        if (on.get("option_context_cache_entries") or 0) == 0 and (ctx or {}).get("options_hidden"):
            ok.append("ऑप्शन पेज छिपा — चेन सर्वर पर (सामान्य)")   # B549: light layout hides Options; the phone loads no chain itself
        elif (on.get("option_context_cache_entries") or 0) == 0:
            out.append(_f("warn", "ऑप्शन", "ऑप्शन संदर्भ खाली", "चेन अभी लोड नहीं हुई", "Options पेज खोलें", None, "opt_ctx"))
        else:
            ok.append("ऑप्शन संदर्भ %s" % on.get("option_context_cache_entries"))
    ch = seg.get("CHART_UI") or {}
    if ch and (ctx or {}).get("scanner_hidden"):   # B443: the Scanner tab (and its chart) is hidden on the phone -> nothing to check there
        ch = {}
    if ch:
        if ch.get("chart_exact_timeframe_cache_present") is False:
            out.append(_f("warn", "चार्ट", "चार्ट के लिए चुने टाइमफ़्रेम की कैंडल नहीं", "इस नाम/टाइमफ़्रेम का इतिहास नहीं आया", "Chart पेज पर Refresh", None, "chart_cache"))
        else:
            ok.append("चार्ट कैंडल मौजूद")
    pa = seg.get("PAPER_ADAPTER_AUDIT") or {}
    if pa:
        if pa.get("live_order_buttons_enabled") is True or (pa.get("orders_sent") or 0) > 0:
            out.append(_f("error", "सुरक्षा", "असली ऑर्डर का रास्ता खुला दिख रहा है!", "असली ऑर्डर हमेशा बंद रहने चाहिए", "ऐप तुरंत बंद करें और मुझे बताएँ", None, "live_orders"))
        else:
            ok.append("असली ऑर्डर बंद (सुरक्षित)")
    er = seg.get("ERRORS_COORDINATION") or {}
    if er:
        if er.get("active_display_failure_areas"):
            out.append(_f("error", "स्क्रीन", "ये हिस्से दिखने में फेल: " + ", ".join(map(str, er["active_display_failure_areas"][:5])), "डेटा पेज तक नहीं पहुँचा", "सुधारें दबाएँ", "safe_repair", "disp_fail"))
        if (er.get("scanner_fetch_failure_count") or 0) > 0 and not (ctx or {}).get("scanner_hidden") and not (ctx or {}).get("phone_scan_off"):
            out.append(_f("warn", "Scanner", "%s बार डेटा-फ़ेच फेल" % er["scanner_fetch_failure_count"], "स्कैन के दौरान डेटा नहीं मिला", "सुधारें दबाएँ", "safe_repair", "scan_fetch"))
        if (er.get("recent_error_count") or 0) > 3:
            names = [str(x)[:70] for x in real_errors(ctx.get("recent_errors"))][-3:]
            out.append(_f("warn", "ऐप", "हाल की त्रुटियाँ %s" % er["recent_error_count"], "; ".join(names) or "ऐप ने कई छोटी त्रुटियाँ दर्ज कीं", "पूरी रिपोर्ट कॉपी करके भेजें (सब त्रुटियाँ उसमें हैं)", None, "recent_err"))
    w = (master or {}).get("local_analysis_workers") or {}
    if (w.get("failed") or 0) > 0 or (w.get("submission_failed") or 0) > 0:
        out.append(_f("warn", "गणना", "%s गणनाएँ फेल" % ((w.get("failed") or 0) + (w.get("submission_failed") or 0)), "फ़ोन की विश्लेषण-कतार में गड़बड़ी", "ऐप दोबारा खोलें", None, "workers"))
    rh = (master or {}).get("renewal_health") or {}
    if rh and rh.get("link_down"):
        # B636 (owner 20 Dec): the call itself failed - say the link broke, not "token UNVERIFIED"
        out.append(_f("warn", "कनेक्शन", "सर्वर से जुड़ाव टूटा %s सेकंड, %s" % (rh.get("down_seconds") or 0, "टोकन पिछली बार ठीक था" if rh.get("token_last_ok") else "टोकन अभी जाँचा नहीं जा सका"),
                      "फ़ोन का नेटवर्क या सर्वर धीमा", "नेटवर्क देखें; अपने-आप दोबारा जुड़ेगा", None, "renew_link"))
    elif rh and rh.get("state") not in (None, "VALID"):
        # B332: the renewal metadata can be absent while the server's own token check passes (token on automatic renewal) - then it is a note, not an error
        srv_token_ok = any(isinstance(c, dict) and c.get("name") == "token" and c.get("ok") for c in (ctx.get("server_checks") or []))
        out.append(_f("warn" if srv_token_ok else "error", "टोकन", "टोकन-रिन्यूअल की स्थिति: %s" % rh.get("state"),
                      "सर्वर का टोकन ठीक है, सिर्फ़ रिन्यूअल-मेटाडेटा नहीं मिला" if srv_token_ok else "सर्वर का टोकन मेटाडेटा सही नहीं", "सर्वर जाँच देखें", None, "renew"))
    so = (master or {}).get("server_overview") or {}
    au = so.get("autoupdate") or {}
    res = str(au.get("result") or "")
    if res in ("FAILED_ROLLED_BACK", "BLOCKED_NO_INSTALLER", "BLOCKED_DOWNLOAD", "BLOCKED_LIVE_ORDERS_GUARD"):
        out.append(_f("error", "सर्वर अपडेट", "अपडेट फेल: " + res, "नया कोड लग नहीं पाया (पुराना सुरक्षित चल रहा है)", "अभी अपडेट चलाएँ", "server:update_now", "au_fail"))
    elif res == "CHECK_FAILED_NO_SHA":
        out.append(_f("warn", "सर्वर अपडेट", "GitHub से जाँच नहीं हो पाई", "इंटरनेट/GitHub सीमा; अगली मिनट-जाँच में खुद ठीक हो सकता है", "अभी अपडेट चलाएँ", "server:update_now", "au_check"))
    elif res:
        ok.append("सर्वर अपडेट: " + res)
    st = so.get("server_table") or {}
    if st:
        if st.get("boxes_received") is False:
            out.append(_f("error", "सर्वर टेबल", "फ़ोन को सर्वर की बॉक्स-टेबल नहीं मिली", "सर्वर बंद या SSK गलत", "सर्वर जाँच देखें", "server:restart_runner", "srv_tbl"))
        elif st.get("usable_now") is False and market and not (ctx or {}).get("srv_not_fetched"):   # B659: right after the app comes back, the phone copy is old until its first fetch - not a server fault
            out.append(_f("error", "सर्वर टेबल", "सर्वर की बॉक्स-टेबल पुरानी (%s सेकंड)" % st.get("table_age_seconds"), "रनर रुका लगता है", "रनर रीस्टार्ट करें", "server:restart_runner", "srv_tbl_old"))
        else:
            ok.append("सर्वर टेबल ताज़ा (%s नाम)" % st.get("count"))
    for it in (active or {}).get("issues") or []:
        if not isinstance(it, dict) or it.get("status") != "PENDING_OR_ERROR":
            continue
        name = str(it.get("check"))
        if name == "CONNECTION":
            out.append(_f("error", "कनेक्शन", "कनेक्शन अधूरा", str(it.get("connected")), "Settings में SSK जाँचें", None, "act_conn"))
        elif name == "WATCHLIST_SIGNAL_CACHE" and (ctx or {}).get("phone_scan_off"):
            ok.append("वॉचलिस्ट सिग्नल सर्वर-टेबल से (फ़ोन-स्कैन बंद)")   # B547
        elif name in ("EQUITY_QUOTE_COVERAGE", "INDEX_QUOTE_COVERAGE", "WATCHLIST_SIGNAL_CACHE"):
            out.append(_f("warn", "भाव/सिग्नल", "%s: %s/%s" % (name, it.get("available"), it.get("selected") or it.get("required")), "कुछ नामों के भाव/सिग्नल नहीं", "सुधारें दबाएँ", "safe_repair", "act_" + name))
        elif name == "OBSERVED_ERRORS":
            out.append(_f("warn", "ऐप", "हाल की त्रुटियाँ दर्ज", str(it.get("errors"))[:120], "रिपोर्ट कॉपी करके भेजें", None, "act_errors"))
        else:
            out.append(_f("warn", "जाँच", name, str(it)[:120], "सुधारें दबाएँ", "safe_repair", "act_" + name))
    for row in (active or {}).get("error_report") or []:
        if isinstance(row, dict) and row.get("point"):   # B310: readable text; the phone's own Dhan lane is switched off by design when the server feeds the app
            point = str(row.get("point"))
            if point == "WATCHLIST_SIGNAL_CACHE" and ctx.get("phone_scan_off"):   # B549: the same check also arrives as an error-report row
                ok.append("वॉचलिस्ट सिग्नल सर्वर-टेबल से (फ़ोन-स्कैन बंद)")
                continue
            if point in PHONE_LANE_POINTS and ctx.get("server_connected") and not ctx.get("phone_dhan"):
                ok.append("फ़ोन की अपनी Dhan लेन (%s) बंद — सर्वर से चल रहा है (सामान्य)" % point)
                continue
            if point in OBSOLETE_PHONE_POINTS and row.get("status") != "ERROR" and ctx.get("server_connected") and ctx.get("phone_scan_off"):
                continue   # B678
            row = {"title": point + ": " + str(row.get("reason") or row.get("status") or "")[:80]}
        text = row if isinstance(row, str) else (row.get("title") or row.get("what") or row.get("check") or str(row)) if isinstance(row, dict) else str(row)
        out.append(_f("warn", "ऐप", str(text)[:90], "ऐक्टिव जाँच ने पकड़ा", "सुधारें दबाएँ", "safe_repair", "ae_" + str(text)[:30]))
    return out, ok


DHAN_FAULTS = ("srv_quotes_fresh", "srv_boxes_fresh", "srv_candles", "srv_daily", "srv_chain_calls", "wl_prices", "sf_boxes", "dash_idx", "srv_tbl_old")
DHAN_TODO = {"down": "इंतज़ार करें, Dhan के लौटते ही भाव ख़ुद चालू होंगे; कुछ दोबारा चालू न करें",
             "refused": "दोबारा चालू करने से ठीक नहीं होगा; यह कोड रिपोर्ट में भेजें",
             "auth": "टोकन की जाँच हर 10 मिनट में ख़ुद होती है; आधे घंटे में ठीक न हो तो Dhan ऐप में Data API प्लान देखें"}


def dhan_state(checks):
    """B702: the server's own word on Dhan ({"kind","code","since","text"}), None while Dhan answers."""
    for c in checks or []:
        if isinstance(c, dict) and isinstance(c.get("dhan"), dict) and c["dhan"].get("kind") in DHAN_TODO and c["dhan"].get("text"):
            return c["dhan"]
    return None


def dhan_advice(f, dhan):
    """A fault that only follows from Dhan's outage: name Dhan, say wait, and offer (and later run) no restart - that cannot cure it."""
    if not dhan or f.get("key") not in DHAN_FAULTS:
        return f
    return dict(f, why=str(dhan["text"])[:120], todo=DHAN_TODO[dhan["kind"]], fix=None)


# B702: lines the phone writes for its own diary, not faults: going to the background and back, a new code package waiting, settings restored
NOT_ERRORS = (" जीवनचक्र: ", " नया कोड ", " सेटिंग्स सर्वर से वापस आईं")


def real_errors(rows):
    return [x for x in (rows or []) if not any(m in str(x) for m in NOT_ERRORS)]


def server_findings(checks, market_open=False):
    """Findings from the server-report checks ([{name, ok, detail}])."""
    out, ok = [], []
    for c in checks or []:
        if not isinstance(c, dict):
            continue
        name = str(c.get("name"))
        if c.get("ok"):
            ok.append("सर्वर %s ठीक" % name)
            continue
        area, why, todo, fix = SERVER_CHECK_TEXT.get(name, ("सर्वर " + name, "जाँच फेल", "रिपोर्ट देखें", None))
        level = "error" if name in ERROR_SERVER_CHECKS else "warn"
        out.append(_f(level, area, why, str(c.get("detail") or ""), todo, fix, "srv_" + name))
    return out, ok


def build(master=None, active=None, server_checks=None, ctx=None, now_text=""):
    ctx = dict(ctx or {})
    errs = [str(x)[:420] for x in (ctx.get("recent_errors") or [])]
    ctx.setdefault("server_checks", list(server_checks or []))
    pf, pok = phone_findings(master or {}, active or {}, ctx)
    sf, sok = server_findings(server_checks, ctx.get("market_open"))
    dhan = dhan_state(server_checks)
    seen, items = set(), []
    for f in pf + sf:
        if f["key"] in seen:
            continue
        seen.add(f["key"])
        items.append(dhan_advice(f, dhan))
    order = {"error": 0, "warn": 1}
    items.sort(key=lambda f: order.get(f["level"], 2))
    errors = [f for f in items if f["level"] == "error"]
    warns = [f for f in items if f["level"] == "warn"]
    healthy = pok + sok
    summary = "❌ गड़बड़ी %d • ⚠ सावधानी %d • ✅ ठीक %d" % (len(errors), len(warns), len(healthy))
    return {"summary": summary, "errors": errors, "warnings": warns, "healthy": healthy, "counts": (len(errors), len(warns), len(healthy)),
            "market_open": bool(ctx.get("market_open")), "text_short": short_text(summary, errors, warns, now_text), "text_main": main_text(summary, errors, warns, healthy, now_text, errs), "text_full": full_text(summary, errors, warns, healthy, master, active, server_checks, now_text, errs)}


def names(result, limit=8):
    """B678: every error / warning by name for the Home line's tap: [[level, "area: what", "why"]]; the ones over the limit are counted, never hidden."""
    items = list((result or {}).get("errors") or []) + list((result or {}).get("warnings") or [])
    out = []
    for f in items[:limit]:
        what = str(f.get("what") or "")
        code, sep, rest = what.partition(":")
        what = POINT_HI.get(code.strip(), code) + sep + rest
        why = str(f.get("why") or "")
        out.append([str(f.get("level")), ("%s: %s" % (f.get("area"), what))[:110], "" if why == "ऐक्टिव जाँच ने पकड़ा" else why[:110]])
    if len(items) > limit:
        out.append(["warn", "और %d" % (len(items) - limit), ""])
    return out


def _line(f):
    s = "%s [%s] %s" % ("❌" if f["level"] == "error" else "⚠", f["area"], f["what"])
    if f["why"]:
        s += "\n   क्यों: " + f["why"]
    if f["todo"]:
        s += "\n   करें: " + f["todo"]
    return s


def short_text(summary, errors, warns, now_text=""):
    lines = ["BOT KING डॉक्टर " + now_text, summary]
    for f in (errors + warns)[:25]:
        lines.append(_line(f))
    if not errors and not warns:
        lines.append("कोई गड़बड़ी या सावधानी नहीं")
    return "\n".join(lines)[:2000]


def main_text(summary, errors, warns, healthy, now_text="", recent_errors=None):
    """B660 (owner 22 Dec "ओके"): what the copy button gives - the summary, errors / cautions, the healthy list and recent app errors, no raw JSON
    (the raw server / phone data was ~84,000 characters and filled 4G AI's limit). The raw part has its own small button."""
    lines = [short_text(summary, errors, warns, now_text), "", "ठीक चल रहे:"] + ["✅ " + h for h in healthy]
    if recent_errors:
        lines += ["", "--- हाल की त्रुटियाँ (ऐप) ---"] + list(recent_errors)
    return "\n".join(lines)


def full_text(summary, errors, warns, healthy, master, active, server_checks, now_text="", recent_errors=None):
    import json
    lines = [main_text(summary, errors, warns, healthy, now_text, recent_errors)]
    lines += ["", "--- सर्वर जाँच (कच्चा) ---", json.dumps(server_checks or [], ensure_ascii=False)]
    lines += ["", "--- फ़ोन रिपोर्ट (कच्चा) ---", json.dumps(master or {}, ensure_ascii=False)[:60000]]
    lines += ["", "--- ऐक्टिव रिपोर्ट (कच्चा) ---", json.dumps(active or {}, ensure_ascii=False)[:30000]]
    return "\n".join(lines)

"""The "शेयर रखो" card on Home (owner 23 Dec): momentum shares, PAPER ONLY. Words and colours only; the numbers come ready from the server
(/clone-v2/snapshot/momentum, once per evening). Green / red mean profit / loss and nothing else."""

NAMES = ("NSE के शेयर", "रोक वाले बाहर", "आज सबसे ज़्यादा पैसे का कारोबार", "1 साल का भाव, ₹20 से ऊपर, सर्किट नहीं", "6 महीने से बड़ा कारोबार", "सबसे मज़बूत")
MONTHS = ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर")
PAST = (("", "यह नियम", "NIFTY"), ("2006 से 2016, सालाना", "20%", "10%"), ("2017 से 2026, सालाना", "27%", "12%"),
        ("सबसे बड़ी गिरावट 2008", "-77%", "-60%"), ("सबसे बड़ी गिरावट 2020", "-39%", "-36%"))   # test of 23 Dec 2026, after costs: momentum-plan-2026-12-23.md
RULES = ("नंबर: 6 और 12 महीने की बढ़त, शेयर की उछल-कूद से भाग",
         "मार्च, जून, सितंबर, दिसंबर के आख़िर में बदलाव",
         "पहले 40 में रहे तो रखो, बाहर हुआ तो बेचो • बीच में स्टॉप नहीं",
         "बचाव वाला: NIFTY 200 दिन की औसत से नीचे तो नकद (सिर्फ़ गिनती)",
         "लाभांश नहीं जुड़ता • पुराने साल आगे का वादा नहीं")


def inr(x):
    """1234567.8 -> "₹12,34,568"."""
    try:
        n = int(round(float(x)))
    except (TypeError, ValueError, OverflowError):
        return "—"
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while head:
            parts.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + "₹" + s


def pct(x):
    return "—" if not isinstance(x, (int, float)) else "%+.1f%%" % x


def tone(x):
    return "MUTED" if not isinstance(x, (int, float)) or abs(x) < 0.05 else "GREEN" if x > 0 else "RED"


def day_hi(d):
    try:
        return "%d %s" % (int(d[8:10]), MONTHS[int(d[5:7]) - 1])
    except (TypeError, ValueError, IndexError):
        return "—"


def ready(snap):
    return isinstance(snap, dict) and isinstance(snap.get("rows"), list)


def title(snap):
    """One line for the closed card."""
    if not ready(snap):
        return "शेयर रखो • पेपर"
    if not snap.get("start"):
        return "शेयर रखो • पेपर • " + ("सूची बन रही है" if snap.get("scan") or not snap.get("wait") else "कल ख़रीद")
    return "शेयर रखो  %s  %s  (NIFTY %s)" % (inr(snap.get("v")), pct(snap.get("pct")), pct(snap.get("nifty")))


def status(snap):
    """What is going on, in one line, or "" when nothing needs saying."""
    if not ready(snap):
        return {"NOT_STARTED": "पहली सूची बाज़ार वाले दिन शाम 4:20 के बाद बनेगी", "NOT_INSTALLED": "सर्वर का नया अपडेट लगते ही शुरू होगा"}.get((snap or {}).get("reason"), "सर्वर से अभी नहीं मिला")
    if snap.get("err"):
        return "सूची नहीं बनी: %s • अगली शाम फिर कोशिश" % snap["err"]
    if snap.get("scan"):
        return "शेयर पढ़े जा रहे हैं: %d / %d" % tuple(snap["scan"])
    if snap.get("wait") or snap.get("out"):
        t = "अगले कारोबारी दिन के बंद भाव पर"
        if snap.get("out"):
            t += " • बिकेंगे: " + ", ".join(snap["out"][:20])
        if snap.get("wait"):
            t += " • आएँगे: " + ", ".join(snap["wait"][:20])
        return t
    return ""


def next_text(snap):
    n = snap.get("next")
    try:
        return "अगला बदलाव %s के आख़िर में" % MONTHS[int(n[5:7]) - 1]
    except (TypeError, ValueError, IndexError):
        return ""


def build(ft, c, txt, snap, fold):
    """Controls of the opened card. c = colour names, txt = the app's text helper, fold(key, title, controls) = the app's remembered fold."""
    def cell(cap, val, colour="WHITE"):
        return ft.Container(content=ft.Column([txt(cap, 10, c["MUTED"]), txt(val, 13, c[colour], True)], spacing=0), bgcolor=c["PANEL2"], border_radius=8,
                            padding=ft.padding.symmetric(horizontal=6, vertical=3), expand=True)
    out = []
    say = status(snap)
    snap = snap if ready(snap) else {}
    if snap.get("start"):
        out.append(ft.Row([cell("आज कीमत", inr(snap.get("v"))), cell("नफ़ा", pct(snap.get("pct")), tone(snap.get("pct"))),
                           cell("NIFTY में होता", pct(snap.get("nifty"))), cell("बचाव वाला", pct(snap.get("guard")))], spacing=4))
        out.append(txt(" • ".join(x for x in ("%d शेयर" % len(snap.get("rows") or []), "नकद " + inr(snap.get("cash")), next_text(snap)) if x), 11, c["MUTED"]))
    if say:
        out.append(txt(say, 11, c["GOLD"] if snap.get("err") else c["MUTED"]))
    rows = snap.get("rows") or []

    def share(i, r):
        now = "अब " + inr(r["q"] * r["p"]) + (" (पुराना भाव)" if r.get("old") else "")
        return ft.Container(content=ft.Column([
            ft.Row([ft.Container(content=txt("%d. %s" % (i + 1, r["s"]), 12, c["WHITE"], True), expand=True), txt(pct(r.get("g")), 12, c[tone(r.get("g"))], True)], spacing=2),
            ft.Row([ft.Container(content=txt("%d × %s" % (r["q"], inr(r["b"])), 10, c["MUTED"]), expand=True), txt(now, 10, c["MUTED"])], spacing=2)], spacing=0),
            border=ft.border.all(1, c["BORDER"]), border_radius=8, padding=ft.padding.symmetric(horizontal=6, vertical=2), expand=True)
    cells = [share(i, r) for i, r in enumerate(rows)]
    for i in range(0, len(cells), 2):
        pair = cells[i:i + 2]
        out.append(ft.Row(pair + ([ft.Container(expand=True)] if len(pair) == 1 else []), spacing=4))
    if snap.get("closed"):
        done = list(reversed(snap["closed"]))
        out.append(fold("mom_closed", "निकले शेयर (%d)" % len(done), [
            ft.Row([ft.Container(content=txt("%s • %s से %s" % (x.get("sym"), day_hi(x.get("d0")), day_hi(x.get("d1"))), 11, c["WHITE"]), expand=True),
                    txt(("+" if (x.get("net") or 0) > 0 else "") + inr(x.get("net")), 11, c[tone(x.get("net"))], True)]) for x in done]))
    if snap.get("start"):
        gone = snap.get("leave") or []
        when = "%s की सूची में" % day_hi(snap.get("look"))
        out.append(fold("mom_leave", "अगले बदलाव पर कौन निकल सकता है (%d)" % len(gone), [
            txt("%s पहले 40 से बाहर: %s" % (when, ", ".join(gone)) if gone else "%s सब पहले 40 में हैं" % when, 11, c["WHITE"]),
            txt("सूची हर महीने के आख़िर में दोबारा देखी जाती है, ख़रीद-बिक्री साल में 4 बार", 10, c["MUTED"])]))
    how = []
    if len(snap.get("funnel") or []) == len(NAMES):
        for n, name in zip(snap["funnel"], NAMES):
            how.append(ft.Row([ft.Container(content=txt(str(n), 13, c["WHITE"], True), width=54), ft.Container(content=txt(name, 11, c["MUTED"]), expand=True)], spacing=6))
        how.append(txt("सूची की तारीख़: " + day_hi(snap.get("last_scan")), 10, c["MUTED"]))
    how += [txt("• " + r, 11, c["MUTED"]) for r in RULES]
    how.append(txt("पुराने हिसाब में (खर्च काटकर)", 11, c["WHITE"], True))
    for a, b, n in PAST:
        how.append(ft.Row([ft.Container(content=txt(a, 11, c["MUTED"]), expand=True), ft.Container(content=txt(b, 11, c["WHITE"], True), width=70),
                           ft.Container(content=txt(n, 11, c["MUTED"]), width=52)], spacing=4))
    out.append(fold("mom_how", "कैसे चुना", how))
    out.append(txt("सिर्फ़ पेपर • रोज़ शाम के भाव • ख़रीदने की सलाह नहीं", 10, c["MUTED"]))
    return out

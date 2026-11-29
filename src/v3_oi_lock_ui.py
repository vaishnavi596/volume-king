"""B295: pure text for the Home OI-lock card (no flet). Display only - nothing here is a vote and nothing in advice reads it."""
SLOTS = (("0915", "9:15"), ("0920", "9:20"), ("0925", "9:25"))
INDICES = ("NIFTY", "BANKNIFTY", "SENSEX")
WORD = {"BULL": "तेज़ी", "BEAR": "मंदी", "NONE": "साफ़ नहीं", None: "—"}
COLOR = {"BULL": "green", "BEAR": "red", "NONE": "muted", None: "muted"}


def _pct(x):
    return "—" if type(x) not in (int, float) else "%+.1f%%" % x


def slot_label(key):
    return dict(SLOTS).get(key, key)


def pick_names(text, known):
    """'sbin, tcs' -> ['SBIN','TCS'] (only names the lock has); empty -> the 3 indices."""
    want = [w.strip().upper() for w in str(text or "").replace(";", ",").replace(" ", ",").split(",") if w.strip()]
    got = [w for w in want if w in known]
    return got or [n for n in INDICES if n in known]


PRESETS = (("idx", "3 इंडेक्स"), ("NIFTY", "NIFTY"), ("BANKNIFTY", "BANKNIFTY"), ("SENSEX", "SENSEX"),
           ("top5", "टॉप 5"), ("top10", "टॉप 10"), ("all", "सभी 54"))


def choose(preset, text, rows):
    """Names to list: typed names win; else the preset. 'top N' = the N names whose lock leaned strongest (|bullish-50|)."""
    typed = [w for w in str(text or "").replace(";", ",").replace(" ", ",").split(",") if w.strip()]
    if typed:
        return pick_names(text, set(rows))
    if preset in INDICES:
        return [preset] if preset in rows else []
    if preset in ("top5", "top10"):
        n = 5 if preset == "top5" else 10
        ranked = sorted((k for k, r in rows.items() if type(r.get("b")) in (int, float)), key=lambda k: (-abs(rows[k]["b"] - 50), k))
        return ranked[:n]
    if preset == "all":
        return sorted(rows)
    return [n for n in INDICES if n in rows]


def move_since(rec, now_px):
    px, now = (rec or {}).get("px"), now_px
    if type(px) in (int, float) and type(now) in (int, float) and px > 0:
        return round(100.0 * (now - px) / px, 2)
    return None


def expect_line(rec, move):
    """Hedged: what the lock leaned, what the market did since, and whether the two agree. Never a promise."""
    lean = (rec or {}).get("lean")
    if lean in (None, "NONE"):
        return "लॉक पर साफ़ रुझान नहीं था, इसलिए कोई अनुमान नहीं"
    if move is None:
        return "लॉक %s की ओर था • अभी का भाव नहीं मिला" % WORD[lean]
    same = (move > 0) == (lean == "BULL") if move != 0 else None
    if same is None:
        return "लॉक %s की ओर था • भाव लॉक पर ही है" % WORD[lean]
    if same:
        return "लॉक %s की ओर था और भाव उसी तरफ़ %+.2f%% चला • रुझान मिल रहा है, गारंटी नहीं" % (WORD[lean], move)
    return "लॉक %s की ओर था पर भाव उल्टा %+.2f%% चला • अभी रुझान नहीं मिल रहा" % (WORD[lean], move)


def row_text(name, rec, now_px):
    if not rec:
        return name + " • लॉक नहीं बना", "muted"
    mv = move_since(rec, now_px)
    return "%s • %s • कॉल %s पुट %s • लॉक से %s" % (name, WORD.get(rec.get("lean")), _pct(rec.get("ce")), _pct(rec.get("pe")),
                                              "—" if mv is None else "%+.2f%%" % mv), COLOR.get(rec.get("lean"), "muted")


def counts_line(snap, slot):
    rows = ((snap or {}).get("day") or {}).get("slots", {}).get(slot) or {}
    bull = sum(1 for r in rows.values() if r.get("lean") == "BULL")
    bear = sum(1 for r in rows.values() if r.get("lean") == "BEAR")
    return "%s: %d नाम लॉक • तेज़ी %d • मंदी %d • साफ़ नहीं %d" % (slot_label(slot), len(rows), bull, bear, len(rows) - bull - bear)


def close_line(snap, slot):
    """The day's result once 15:20+ prices are in: how many locks matched the move to the close."""
    day = (snap or {}).get("day") or {}
    hit = tot = 0
    for name, r in (day.get("slots", {}).get(slot) or {}).items():
        c = (day.get("close") or {}).get(name)
        if type(c) in (int, float) and type(r.get("px")) in (int, float) and r.get("lean") in ("BULL", "BEAR") and c != r["px"]:
            tot += 1
            hit += int((c > r["px"]) == (r["lean"] == "BULL"))
    return "दिन का नतीजा (बंद भाव तक): %d में से %d लॉक सही" % (tot, hit) if tot else "दिन का नतीजा 3:20 के बाद दिखेगा"


def week_line(snap):
    w = [x for x in ((snap or {}).get("week") or []) if x.get("total")]
    return "पिछले दिन (9:20 लॉक): " + " • ".join("%s %d/%d" % (str(x.get("day"))[5:], x.get("hits", 0), x["total"]) for x in w[-5:]) if w else ""


NOISE = {"0915": "⚠ 9:15 की रीडिंग में शोर ज़्यादा: खुलते ही भाव और OI तेज़ी से बदलते हैं, इसे अकेले आधार न बनाएँ",
         "0920": "9:20 की रीडिंग 9:15 से कुछ शांत है, फिर भी पहले 15 मिनट में उतार-चढ़ाव ज़्यादा रहता है",
         "0925": "9:25 की रीडिंग सबसे शांत है, फिर भी यह सिर्फ़ जानकारी है, वोट नहीं"}


def noise_note(slot):
    """B298: caution caption under the slot buttons (display only; expiry day is not auto-detected)."""
    return NOISE.get(slot, "")

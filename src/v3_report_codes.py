"""B595 (owner 16 Dec): the phone's own lines of the one-button coded report.

DR  doctor findings + the top-3 app errors by name and count (was only "हाल की त्रुटियाँ 30")
PU  today's PAPER_UNAVAILABLE (the phone could not reach the server's paper engine): count, times, which call
AF  today's phone-doctor actions (update_now / restart ...): auto or approved, result
OT  the OTA code running on the phone, the APK version, and a newer code waiting for the next start
SH  the shadow-measurement lines in codes (2-3 lines instead of 12 word lines; the box line is left out, X already has it)
AP  B600: app <-> server link in market hours (09:15-15:30 weekdays, app open): per lane q prices / b box table / d desk (trades, advice) -
    good reads, failed reads, oldest data the phone held and when. Kept on the phone with the error tally so an app restart loses nothing.

Pure functions, no Flet - main.py passes its own state in. Report only: nothing here changes a trade rule.
"""
import re
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def _hm(ts):
    return datetime.fromtimestamp(ts, IST).strftime("%H:%M")


def _day0(now=None):
    return datetime.fromtimestamp(now or time.time(), IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def err_key(entry):
    """'16 Dec 14:19:02 IST dhan_options: FeedError [429]' -> 'dhan_options:FeedError'; '14:19:02 SLOW page.update 2.1s ...' -> 'SLOW page.update'."""
    e = str(entry or "")
    if " SLOW " in e or e.startswith("SLOW "):
        tail = e.split("SLOW ", 1)[1].split()
        return "SLOW " + " ".join(w for w in tail[:2] if not re.match(r"^[\d.]+(s|ms)?$", w))[:30]
    body = e.split(" IST ", 1)[-1]
    if ":" in body:
        area, rest = body.split(":", 1)
        return (area.strip() + ":" + (rest.strip().split()[0] if rest.strip() else "?"))[:40]
    return body[:40]


def dr_lines(doctor_at, findings, diagnostics, tally=None):
    """DR|at|n, DR|top|key xN (3), then one DR line per finding."""
    findings = [f for f in findings or [] if isinstance(f, dict)]
    out = ["DR|%s|%d" % (doctor_at or "—", len(findings))]
    cnt = {}
    for k, v in (tally or {}).items():
        cnt[k] = cnt.get(k, 0) + int(v)
    if not cnt:
        for e in diagnostics or []:
            k = err_key(e)
            cnt[k] = cnt.get(k, 0) + 1
    if cnt:
        top = sorted(cnt.items(), key=lambda kv: -kv[1])[:3]
        out.append("DR|top|" + "|".join("%s x%d" % kv for kv in top) + "|कुल %d" % sum(cnt.values()))
    for f in findings:
        out.append("DR|%s|%s|%s" % (f.get("level"), f.get("area"), f.get("what")))
    return out


def pu_line(events, now=None):
    """events: [(ts, path, why)] from clone_v2_gateway.PU_LOG."""
    d0 = _day0(now)
    ev = [e for e in events or [] if isinstance(e, (list, tuple)) and len(e) >= 2 and e[0] >= d0]
    if not ev:
        return "PU|आज 0"
    paths = {}
    for e in ev:
        paths[e[1]] = paths.get(e[1], 0) + 1
    why = {}
    for e in ev:
        if len(e) > 2 and e[2]:
            why[str(e[2])[:12]] = why.get(str(e[2])[:12], 0) + 1
    return "PU|आज %d|%s-%s|%s|कारण %s|आख़िरी: %s" % (len(ev), _hm(ev[0][0]), _hm(ev[-1][0]), ",".join("%s:%d" % kv for kv in sorted(paths.items(), key=lambda kv: -kv[1])[:4]),
                                         ",".join("%s:%d" % kv for kv in sorted(why.items(), key=lambda kv: -kv[1])[:3]) or "-",
                                         " ".join("%s %s%s" % (_hm(e[0]), e[1], ("(" + str(e[2])[:12] + ")") if len(e) > 2 and e[2] else "") for e in ev[-4:]))


def af_line(log, now=None):
    """log: DoctorGuard.log entries {at, action, approved, auto, skip, result, why}."""
    d0 = _day0(now)
    rows = [e for e in log or [] if isinstance(e, dict) and e.get("at", 0) >= d0]
    if not rows:
        return "AF|आज 0"
    how = lambda e: "छोड़ा" if e.get("skip") else ("auto" if e.get("auto") else ("मंज़ूर" if e.get("approved") else "?"))
    return "AF|आज %d|" % len(rows) + "|".join("%s %s %s %s" % (_hm(e["at"]), str(e.get("action"))[:14], how(e), str(e.get("result") or "")[:16]) for e in rows[-6:])


def ot_line(state, app_version, next_staged):
    st = state or {}
    cur = ("कोड%s %s" % (st.get("ota"), str(st.get("sha") or "")[:7])) if st.get("active") else ("APK का अपना कोड" + ((" (" + str(st.get("why"))[:30] + ")") if st.get("why") else ""))
    return "OT|%s|ऐप %s|%s" % (cur, app_version, ("नया कोड%s तैयार - ऐप दोबारा खोलें" % next_staged) if next_staged else "नया नहीं")


_SH = (("हर बॉक्स अकेले", None), ("15-मिनट औसत चाल", "mv"), ("VIX के हिसाब", "vx"), ("ADX के हिसाब", "adx"), ("समय के हिसाब", "tm"),
       ("सेक्टर के साथ", "sec+"), ("सेक्टर के उल्टा", "sec-"), ("OI बदलाव", "oi"), ("सबसे ज़्यादा आगे", "top3"), ("क्रम: बाकी", "rest"),
       ("इंडेक्स से आगे", "rs"), ("गैप की दिशा", "gap"))
_BAND = {"सुबह(<11)": "am", "दोपहर(11-14)": "mid", "बाद(14+)": "pm"}
_PART = re.compile(r"(\S+)\s+(\d+)%\s*\((\d+) में\)")
_ONE = re.compile(r"(\d+)%\s*\((\d+) में\)")


def sh_codes(lines):
    """12 shadow word lines -> 2-3 code lines: SH|band groups (mv/vx/adx/tm) and SH|single checks (sec/oi/top3/rest/rs/gap). %/n = right%/samples."""
    grp, one, other = [], [], []
    for l in lines or []:
        l = str(l).strip()
        code = next((c for m, c in _SH if m in l), "?")
        if code is None:
            continue   # the box line repeats X
        body = l.split(":", 1)[-1] if ":" in l else l
        if code in ("mv", "vx", "adx", "tm"):
            parts = ["%s:%s/%s" % (_BAND.get(b, b.replace("%", "")), p, n) for b, p, n in _PART.findall(body)]
            if parts:
                grp.append("%s %s" % (code, " ".join(parts)))
        elif code != "?":
            m = _ONE.search(body)
            if m:
                one.append("%s %s/%s" % (code, m.group(1), m.group(2)))
        elif l:
            other.append(l[:60])
    out = []
    if grp:
        out.append("SH|" + "|".join(grp))
    if one:
        out.append("SH|" + "|".join(one))
    if other:
        out.append("SH|" + " • ".join(other[:3]))
    return out or ["SH|आज का नमूना नहीं"]


KEY = ("DR|top ऐप की सबसे ज़्यादा 3 त्रुटियाँ (जगह:किस्म xबार)|कुल • PU फ़ोन से पेपर-इंजन कॉल फेल: आज बार|पहला-आख़िरी|कॉल:बार|आख़िरी 4 • "
       "AF फ़ोन-डॉक्टर के आदेश: समय आदेश auto/मंज़ूर/छोड़ा नतीजा • OT फ़ोन पर चल रहा OTA कोड|APK|नया तैयार? • "
       "SH शैडो जाँच बैंड:सही%/नमूने: mv नाम की 15मि चाल vx VIX adx ADX tm समय (am/mid/pm) • sec+/sec- सेक्टर साथ/उल्टा oi OI top3/rest इंडेक्स से आगे-पीछे rs आगे=तेज़ी gap गैप • "
       "AP ऐप-सर्वर जुड़ाव, बाज़ार में ऐप खुला रहते: q भाव b बॉक्स टेबल d सौदे/सलाह|ठीक/फेल पढ़ाई|max फ़ोन पर सबसे पुराना डेटा s@समय • "
       "HP इस हफ़्ते (सोम से)/इस महीने: अवधि n सौदे w जीते l हारे नेट (ख़र्च के बाद) • FZ ऐप अटका: बार|आख़िरी 3 • OL ऑर्डर टैप से सर्वर-जवाब (आख़िरी 20): avg max fail")


AP_LANES = (("q", "भाव"), ("b", "बॉक्स"), ("d", "सौदे"))


def _mkt(now):
    d = datetime.fromtimestamp(now, IST)
    return d.weekday() < 5 and 555 <= d.hour * 60 + d.minute <= 930


def ap_note(stat, lane, age, ok, now=None):
    """B600: one read of a server lane by the phone. Counted only in market hours. age = seconds old of the data held after this read
    (None = unknown). stat is changed in place: {'_day': 'YYYY-MM-DD', lane: [ok, fail, max_age, max_at]}. Returns True when counted."""
    now = now or time.time()
    if not isinstance(stat, dict) or not _mkt(now):
        return False
    day = datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d")
    if stat.get("_day") != day:
        stat.clear()
        stat["_day"] = day
    c = stat.setdefault(lane, [0, 0, 0.0, 0])
    c[0 if ok else 1] += 1
    if isinstance(age, (int, float)) and age == age and age >= 0 and age > c[2]:
        c[2], c[3] = round(float(age), 1), int(now)
    return True


def old_line(code, now):
    """B666 (owner 23 Dec 10:45 "दोनों जारी करो"): the server answers with its last report when RAM is low or a new one is still being built, and says so in
    "note"; the phone dropped it, so the 10:25 copy looked new though its server part was from 10:19. None when the report is a new one."""
    note = str((code or {}).get("note") or "").strip()
    if not note:
        return None
    why = note[note.index("(") + 1:].rstrip(") ") if "(" in note else note
    at = code.get("at")
    when = "का समय पता नहीं"
    if type(at) in (int, float) and at > 0:
        when = "%s का, %d मिनट पुराना" % (time.strftime("%H:%M", time.gmtime(at + 19800)), max(0, int(now - at) // 60))
    return "⚠ पुरानी रिपोर्ट|सर्वर वाला हिस्सा %s|%s" % (when, why)


def ap_line(stat, now=None):
    """B600: AP|q ok/fail max Ns@hh:mm|b ...|d ... for today, or a plain note when the app was not open in market hours today."""
    now = now or time.time()
    day = datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d")
    if not isinstance(stat, dict) or stat.get("_day") != day or not any(isinstance(stat.get(k), list) for k, _ in AP_LANES):
        return "AP|आज बाज़ार में ऐप खुला नहीं (कोई नमूना नहीं)"
    parts = []
    for k, _ in AP_LANES:
        c = stat.get(k)
        if not isinstance(c, list) or len(c) < 4:
            parts.append("%s -" % k)
            continue
        parts.append("%s %d/%d max %ds%s" % (k, c[0], c[1], int(c[2]), ("@" + _hm(c[3])) if c[3] else ""))
    return "AP|" + "|".join(parts)


def restore_today(saved, now=None):
    """B600: a saved {'_day': ..., ...} dict back only if it is today's, else {}."""
    now = now or time.time()
    day = datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d")
    return dict(saved) if isinstance(saved, dict) and saved.get("_day") == day else {}


def _d1(d):
    """2026-12-30 -> 30-12."""
    d = str(d or "")
    return "%s-%s" % (d[8:10], d[5:7]) if len(d) >= 10 else d or "-"


def brief_lines(ctx):
    """B725: the phone's own part of the ONE short report, after the server's #4 and before END. ctx: ver, ota (OTA state), next, doctor_at, findings (level, area, what, why, todo), diagnostics,
    tally, pu (events), ap (stat), guard (log), hp ([(name, period row)]), fz (n, last places), ds (disk stat), ol (order times), now. A part that cannot be read says so; none is dropped."""
    out = []

    def add(code, fn):
        try:
            v = fn()
            out.extend(v if isinstance(v, list) else [v] if v else [])
        except Exception as exc:
            out.append("%s|ERR %s" % (code, type(exc).__name__))

    st, ds = ctx.get("ota") or {}, ctx.get("ds") or {}
    fz, now = ctx.get("fz") or (0, []), ctx.get("now")

    def ph():
        run = ("%s %s" % (st.get("ota"), str(st.get("sha") or "")[:7])) if st.get("active") else "APK code"
        age = "" if not isinstance(ds.get("age"), int) else "opened with %dm old" % (ds["age"] // 60)
        return "|".join(x for x in ("PH", "app%s ota%s" % (ctx.get("ver"), run), "new%s ready" % ctx["next"] if ctx.get("next") else "", "frz%d" % fz[0], "save%d fail%d" % (ds.get("saves", 0), ds.get("fails", 0)), age) if x)

    def hp():
        c = []
        for nm, d in ctx.get("hp") or []:
            net = d.get("net") if d and d.get("net") is not None else (d or {}).get("pnl")
            c.append("%s %s" % (nm, "-" if not d else "%s n%d w%d %+.0f" % (d.get("period") or "", int(d.get("trades") or 0), int(d.get("wins") or 0), float(net or 0))))
        return "HP|" + "|".join(c) if c else ""

    def dr():
        fs = [f for f in ctx.get("findings") or [] if isinstance(f, dict)]
        tl = {k: v for k, v in (ctx.get("tally") or {}).items() if k != "_day"}
        top = sorted(tl.items(), key=lambda kv: -int(kv[1]))[:3]
        res = ["DR%d|%s%s" % (len(fs), ctx.get("doctor_at") or "not run", ("|ERR " + " ".join("%s x%s" % kv for kv in top)) if top else "")]
        for f in fs:   # what, why, what to do: the old "डॉक्टर कॉपी" button lives here now
            res.append("DR|%s|%s: %s%s%s" % (f.get("level"), f.get("area"), f.get("what"), "|क्यों: " + str(f["why"])[:140] if f.get("why") else "", "|करें: " + str(f["todo"])[:140] if f.get("todo") else ""))
        return res

    add("PH", ph)
    if fz[1]:
        add("FZ", lambda: "FZ|" + "|".join(str(x)[:110] for x in fz[1][-3:]))
    add("AP", lambda: ap_line(ctx.get("ap") or {}, now) if isinstance(ctx.get("ap"), dict) and ctx["ap"].get("_day") else "")
    add("PU", lambda: pu_line(ctx.get("pu"), now) if not pu_line(ctx.get("pu"), now).endswith("आज 0") else "")
    add("AF", lambda: af_line(ctx.get("guard"), now) if not af_line(ctx.get("guard"), now).endswith("आज 0") else "")
    ol = list(ctx.get("ol") or [])[-20:]
    if ol:
        add("OL", lambda: "OL|n%d avg%.1fs max%.1fs fail%d" % (len(ol), sum(x[1] for x in ol) / len(ol), max(x[1] for x in ol), sum(1 for x in ol if not x[3])))
    add("HP", hp)
    add("DR", dr)
    return out


def brief_join(server_text, phone):
    """The whole copy: the server's part, the phone's part inside #4 (COV stays near the end), END with the number of lines, so a cut paste shows."""
    lines = str(server_text or "").strip().split("\n")
    at = next((i for i in range(len(lines) - 1, -1, -1) if lines[i].startswith("COV|")), len(lines))
    lines = lines[:at] + list(phone) + lines[at:]
    return "\n".join(lines + ["END|%d lines" % (len(lines) + 1)])


def brief_add(text, more):
    """B733: the phone's #5-#7 go in before COV, and END counts the lines again, so a cut paste still shows."""
    lines = [l for l in str(text or "").split("\n") if not l.startswith("END|")]
    at = next((i for i in range(len(lines) - 1, -1, -1) if lines[i].startswith("COV|")), len(lines))
    lines = lines[:at] + [str(x) for x in more or []] + lines[at:]
    return "\n".join(lines + ["END|%d lines" % (len(lines) + 1)])

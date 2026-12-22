"""B553 (owner 13 Dec): data freshness line for the server report + a compact coded digest ("BK1 ...").

The word reports stay as they are. The digest is one short line of numbers (about 200 bytes) that says the same
health story in a few seconds of reading: data ages, WebSocket, trades, RAM, ARM. It is written to digest.json every
~10 minutes (the last line + one line per half hour of the day) so the nightly backup keeps it too.
Read-only: never touches trading, never contains a key, token or id.

Code key (also printed by key_line()):
  d=date-time  tr=trades/wins today  pnl=today's paper P&L  ws=WebSocket 1/0 + last tick age s
  F/O/C=median/p90 age (s) of futures box / chain box / candles over the 54 names  q=quote table age s
  live=names with seconds-old live futures  sw=median candle sweep s  rs=gateway RSS MB  av=server RAM free MB
  arm=1 when the ARM machine was obtained  qt=1 when the market is closed and data calls are paused
  cy/sf/so=seconds since the last complete minute cycle / good futures refresh / good chain lean (B556)  e=last cycle/futures error
  B572: dr=feed drops today:longest s  wo=options connection 1/0:tick age:contracts  po=09:10/09:14 check (1 ok, 0 re-opened, - none)
        lo=names on live O:chain checks agreeing/compared (off = chain-only)  su=ATM option volume surges recorded today
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
FILE_NAME = "digest.json"
WRITE_EVERY_S = 600
DAY_EVERY_S = 1800
DAY_KEEP = 40


def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _pct(vals, q):
    if not vals:
        return None
    vals = sorted(vals)
    import math
    return int(vals[max(0, min(len(vals) - 1, int(math.ceil(q * len(vals))) - 1))])   # nearest-rank


def ages(base, now):
    """Median / p90 ages (s) of F, O and candles over the boxes table, plus quote age, WS state, live count, sweep."""
    base = Path(base)
    b = _json(base / "boxes-latest.json") or {}
    rows = b.get("rows") or {}
    out = {}
    for box in ("F", "O"):
        v = [now - r[box]["t"] for r in rows.values() if isinstance(r, dict) and isinstance(r.get(box), dict)
             and type(r[box].get("t")) in (int, float)]
        out[box] = (_pct(v, 0.5), _pct(v, 0.9), len(v))
    ct = b.get("c_t") or {}
    v = [now - t for t in ct.values() if type(t) in (int, float)]
    out["C"] = (_pct(v, 0.5), _pct(v, 0.9), len(v))
    q = _json(base / "quotes-latest.json") or {}
    out["q"] = int(now - q["at"]) if type(q.get("at")) in (int, float) else None
    ws = _json(base / "ws-status.json") or {}
    out["ws"] = (1 if ws.get("connected") else 0, ws.get("age"), ws.get("subs")) if ws.get("at") else None
    out["live"] = b.get("live_n")
    sw = [x for x in (b.get("sweep_s") or []) if type(x) in (int, float)]
    out["sw"] = _pct(sw, 0.5)
    out["quiet"] = bool(b.get("quiet"))
    out["at"] = int(now - b["at"]) if type(b.get("at")) in (int, float) else None
    dg = b.get("diag") if isinstance(b.get("diag"), dict) else {}   # B556: which lane is behind (minute cycle / futures refresh / chains)
    for k, src in (("cy", "cy_t"), ("sf", "sr_ok_t"), ("so", "oi_ok_t")):
        out[k] = int(now - dg[src]) if type(dg.get(src)) in (int, float) else None
    out["e"] = ",".join(str(dg[k]) for k in ("cy_err", "sr_err") if dg.get(k)) or None
    out["feed"] = dict(feed_stats(ws, b, now), opt35=ws.get("opt35") if isinstance(ws.get("opt35"), dict) else None,   # B572, B662
                       pace=_json(base / "chain-pace.json") or {}, pv=_json(base / "prev-oi-check.json") or {})
    ox = dg.get("ox") if isinstance(dg.get("ox"), list) else []   # B557: names with no O lean today and why
    out["ox"] = ",".join("%s:%s" % (str(x[0])[:10], str(x[1])[:6]) for x in ox if isinstance(x, (list, tuple)) and len(x) == 2) or None
    return out


def _fmt(t):
    return "-" if t is None else str(t)


def feed_stats(ws, boxes, now):
    """B572: drops today, options connection, 09:10/09:14 check, live O use + match with the chain, volume surges."""
    day = datetime.fromtimestamp(now, IST).date()
    drops = [d for d in (ws.get("drops") or []) if isinstance(d, dict) and type(d.get("at")) in (int, float)
             and datetime.fromtimestamp(d["at"], IST).date() == day]
    longest = max([d.get("s") or 0 for d in drops], default=None)
    opt = ws.get("opt") if isinstance(ws.get("opt"), dict) else None
    pre = ws.get("preopen") if isinstance(ws.get("preopen"), dict) and ws["preopen"].get("day") == day.isoformat() else {}
    lo = boxes.get("lo") if isinstance(boxes.get("lo"), dict) else {}
    los = ws.get("lo") if isinstance(ws.get("lo"), dict) else {}
    return {"dr": len(drops), "drmax": (int(longest) if longest is not None else None), "down_s": ws.get("down_s"), "resubs": ws.get("resubs"),
            "silence": ws.get("silence"), "opt": opt, "pre": pre, "lo": lo, "win": los.get("names"), "win_ok": los.get("ok"), "su": los.get("surges"),
            "why": los.get("why") if isinstance(los.get("why"), dict) else {}, "lerr": los.get("err")}


def _pre_code(pre):
    def one(d):
        if not isinstance(d, dict) or not d:
            return "-"
        return "1" if all(d.values()) else "0"
    return one(pre.get("first")) + "/" + one(pre.get("last"))


def feed_line(base, now):
    """B572: one Hindi line for the server report (feed drops, options connection, 09:10 check, live O)."""
    base = Path(base)
    ws = _json(base / "ws-status.json") or {}
    b = _json(base / "boxes-latest.json") or {}
    if not ws.get("at"):
        return None
    f = feed_stats(ws, b, now)
    o = f["opt"] or {}
    lo = f["lo"]
    if lo.get("on") is False:
        lop = "बंद (सिर्फ़ चेन)"
    else:
        lop = "%s नाम (विंडो %s, पूरी %s)" % (_fmt(lo.get("n")), _fmt(f["win"]), _fmt(f["win_ok"]))
    cmp_ = ("%s/%s एक ही तरफ़" % (lo.get("cmp_same"), lo.get("cmp_n"))) if lo.get("cmp_n") else "अभी तुलना नहीं"
    pre = f["pre"]
    return ("फ़ीड (B572): आज रुकी %d बार%s • चुप्पी पर दोबारा जुड़ी %s • रुके कॉन्ट्रैक्ट दोबारा माँगे %s • ऑप्शन कनेक्शन %s (सदस्य %s, ताज़ा %s, रुकी %s बार)"
            " • 09:10/09:14 जाँच %s • लाइव O: %s • चेन से मेल %s • ऑप्शन वॉल्यूम उछाल %s (सिर्फ़ दर्ज)" % (
                f["dr"], (", सबसे लंबी %s s" % f["drmax"]) if f["drmax"] is not None else "", _fmt(f["silence"]), _fmt(f["resubs"]),
                ("जुड़ा" if o.get("connected") else "नहीं जुड़ा") if o else "नहीं है", _fmt(o.get("subs")), _fmt(o.get("fresh5")), _fmt(o.get("drops_n")),
                _pre_code(pre) if pre else "आज नहीं हुई", lop, cmp_, _fmt(f["su"])))


def age_line(base, now):
    """One Hindi line for the server report."""
    a = ages(base, now)

    def part(k, label):
        med, p90, n = a[k]
        return "%s %s/%s s (%d नाम)" % (label, _fmt(med), _fmt(p90), n)
    ws = a["ws"]
    return ("डेटा की उम्र (बीच का/90%%): %s • %s • %s • भाव-तालिका %s s • लाइव फ्यूचर्स %s नाम • WS %s%s • बाज़ार बंद होने पर कॉल रुकी: %s" % (
        part("F", "F"), part("O", "O"), part("C", "कैंडल"), _fmt(a["q"]), _fmt(a["live"]),
        ("जुड़ा" if ws and ws[0] else "नहीं") if ws else "?", (" (टिक %s s पहले, %s सदस्य)" % (_fmt(ws[1]), _fmt(ws[2]))) if ws else "",
        "हाँ" if a["quiet"] else "नहीं"))


def _mem():
    rss = av = None
    try:
        with open("/proc/self/status", encoding="utf-8") as fh:
            for ln in fh:
                if ln.startswith("VmRSS:"):
                    rss = int(ln.split()[1]) // 1024
    except OSError:
        pass
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for ln in fh:
                if ln.startswith("MemAvailable:"):
                    av = int(ln.split()[1]) // 1024
    except OSError:
        pass
    return rss, av


def line(base, now, trades=None, wins=None, pnl=None, arm=None):
    a = ages(base, now)
    rss, av = _mem()
    ws = a["ws"]

    def mp(k):
        return "%s/%s" % (_fmt(a[k][0]), _fmt(a[k][1]))
    parts = ["BK1", "d=" + datetime.fromtimestamp(now, IST).strftime("%m%d-%H%M"),
             "tr=%s/%s" % (_fmt(trades), _fmt(wins)), "pnl=" + ("%+.0f" % pnl if type(pnl) in (int, float) else "-"),
             "ws=" + ("%d:%s" % (ws[0], _fmt(ws[1])) if ws else "-"),
             "F=" + mp("F"), "O=" + mp("O"), "C=" + mp("C"), "q=" + _fmt(a["q"]), "live=" + _fmt(a["live"]),
             "sw=" + _fmt(a["sw"]), "rs=" + _fmt(rss), "av=" + _fmt(av),
             "arm=" + ("-" if arm is None else ("1" if arm else "0")), "qt=" + ("1" if a["quiet"] else "0"),
             "cy=" + _fmt(a.get("cy")), "sf=" + _fmt(a.get("sf")), "so=" + _fmt(a.get("so"))]
    if a.get("e"):
        parts.append("e=" + str(a["e"]).replace(" ", ""))
    parts.append("on=%s" % a["O"][2])   # B557: how many names have today's O lean
    if a.get("ox"):
        parts.append("ox=" + a["ox"].replace(" ", ""))
    fd = a.get("feed") or {}
    if fd:   # B572
        o = fd.get("opt") or {}
        lo = fd.get("lo") or {}
        parts.append("dr=%s:%s" % (fd.get("dr"), _fmt(fd.get("drmax"))))
        parts.append("wo=" + ("%d:%s:%s" % (1 if o.get("connected") else 0, _fmt(o.get("age")), _fmt(o.get("subs"))) if o else "-"))
        if fd.get("pre"):
            parts.append("po=" + _pre_code(fd["pre"]))
        parts.append("lo=" + ("off" if lo.get("on") is False else "%s:%s/%s" % (_fmt(lo.get("n")), _fmt(lo.get("cmp_same")), _fmt(lo.get("cmp_n")))))
        parts.append("su=" + _fmt(fd.get("su")))
        o3 = fd.get("opt35")   # B662: the slow shares' connection on:contracts:live O / shares[!why off]:reconnects
        if o3:
            parts.append("w3=%d:%s:%s/%s%s:%s" % (1 if o3.get("connected") else 0, _fmt(o3.get("subs")), _fmt(lo.get("n35")), _fmt(o3.get("names")),
                                                 ("!" + str(o3["off"]).replace(" ", "")) if o3.get("off") else "", max(0, (o3.get("connects") or 1) - 1)))
        pc = fd.get("pace") or {}
        if pc.get("day"):   # chain pace: seconds per name : real calls : 429s
            parts.append("cp=%s:%s:%s" % (_fmt(pc.get("step")), _fmt(pc.get("n")), _fmt(pc.get("e"))))
        pv = fd.get("pv") or {}
        if pv.get("day") == datetime.fromtimestamp(now, IST).date().isoformat():   # our saved closing OI against Dhan's previous_oi on the fast names
            parts.append("pv=" + ",".join("%s:%s" % (str(k)[:4], ("%s/%s" % (v[1], v[0])) if isinstance(v, list) and len(v) == 3 else v or "-") for k, v in sorted((pv.get("v") or {}).items())))
        _w = fd.get("why") or {}   # B581: gateway live-O windows: all/complete:first missing field counts (o=OI p=prev OI l=price) [!error]
        parts.append("lw=%s:%s:%s:o%sp%sl%s%s" % (_fmt(fd.get("win")), _fmt(fd.get("win_ok")), _fmt(lo.get("rd")), _w.get("oi", 0), _w.get("poi", 0), _w.get("ltp", 0),
                                              ("!" + str(fd["lerr"])) if fd.get("lerr") else ""))
    return " ".join(parts)


def key_line():
    return ("कोड: tr=सौदे/जीत pnl=आज का P&L ws=WS(1/0):टिक-उम्र F/O/C=बीच/90%% उम्र (s) q=भाव-तालिका उम्र "
            "live=लाइव फ्यूचर्स नाम sw=कैंडल चक्र s rs=गेटवे RAM MB av=खाली RAM MB arm=ARM मिली qt=बाज़ार बंद "
            "cy/sf/so=मिनट-चक्र/फ्यूचर्स/चेन आख़िरी सफल (s पहले) e=आख़िरी गड़बड़ी on=आज की O वाले नाम ox=बिना O वाले नाम:वजह "
            "dr=आज फ़ीड रुकी:सबसे लंबी s wo=ऑप्शन कनेक्शन:टिक-उम्र:सदस्य po=09:10/09:14 जाँच lo=लाइव O नाम:चेन से मेल/तुलना su=वॉल्यूम उछाल lw=लाइव O विंडो:पूरी:रनर ने पढ़ी:कमी o=OI p=पिछला OI l=भाव "
            "w3=35 शेयरों का कनेक्शन:कॉन्ट्रैक्ट:O वाले/कुल:दोबारा जुड़ा cp=4 की चेन हर नाम s:कॉल:429 pv=सहेजा OI Dhan से मिला/जाँचा")


def write(base, now, **kw):
    """Write digest.json: {"at","line","day":[one line per half hour of today]}. Never raises; returns the line or None."""
    try:
        p = Path(base) / FILE_NAME
        ln = line(base, now, **kw)
        old = _json(p) or {}
        day = list(old.get("day") or [])
        today = datetime.fromtimestamp(now, IST).strftime("%m%d")
        day = [x for x in day if isinstance(x, str) and ("d=" + today) in x]
        last_t = old.get("day_at") if type(old.get("day_at")) in (int, float) else 0
        day_at = last_t
        if not day or now - last_t >= DAY_EVERY_S:
            day.append(ln)
            day_at = now
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps({"at": int(now), "line": ln, "day": day[-DAY_KEEP:], "day_at": int(day_at)}, ensure_ascii=False), encoding="utf-8")
        os.replace(str(tmp), str(p))
        return ln
    except Exception:
        return None


def read(base):
    d = _json(Path(base) / FILE_NAME) or {}
    return {"line": d.get("line"), "day": list(d.get("day") or []), "at": d.get("at"), "key": key_line()}

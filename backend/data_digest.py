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
    ox = dg.get("ox") if isinstance(dg.get("ox"), list) else []   # B557: names with no O lean today and why
    out["ox"] = ",".join("%s:%s" % (str(x[0])[:10], str(x[1])[:6]) for x in ox if isinstance(x, (list, tuple)) and len(x) == 2) or None
    return out


def _fmt(t):
    return "-" if t is None else str(t)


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
    return " ".join(parts)


def key_line():
    return ("कोड: tr=सौदे/जीत pnl=आज का P&L ws=WS(1/0):टिक-उम्र F/O/C=बीच/90%% उम्र (s) q=भाव-तालिका उम्र "
            "live=लाइव फ्यूचर्स नाम sw=कैंडल चक्र s rs=गेटवे RAM MB av=खाली RAM MB arm=ARM मिली qt=बाज़ार बंद "
            "cy/sf/so=मिनट-चक्र/फ्यूचर्स/चेन आख़िरी सफल (s पहले) e=आख़िरी गड़बड़ी on=आज की O वाले नाम ox=बिना O वाले नाम:वजह")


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

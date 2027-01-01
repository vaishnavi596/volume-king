"""B724 (owner 30 Dec 20:20 "रिपोर्ट जो आए सब कोड में आए ... एक ही बटन से टोटल रिपोर्ट ... सर्वर से लेकर सब कुछ, क्रिप्टो का सारा रिपोर्ट"): the ONE report in short codes.

#1 totals, #2 every rule under its own fixed number (rules_book), #3 every record line R1..., #4 server and faults. It is made from rules_book's list and from the lines of the
long report, which stays as it is (Settings, "उन्नत"). Nothing is dropped in silence: a line of the long report whose code is not in PLACED below comes through whole under NEW,
a rule or record without figures is named in COV, and END closes the text so that a cut paste shows. Runs only in the report's own small process; reads, never writes."""
import re
from datetime import datetime

try:
    from . import rules_book as rb
except ImportError:
    import rules_book as rb

KEY_V = 2
# where each code of the long report went: a code of this report, or "long" = detail that stays in the long report and on the server
PLACED = {
    "BK0": "BKR", "SV": "SV", "DH": "DH", "WS": "WS", "TR": "TR", "CS": "WARN", "EP": "WARN", "KC": "long", "GP": "DATA", "CV": "DATA", "W3": "WS", "PV": "WARN", "PC": "long", "TP": "TR",
    "M9": "6", "M9T": "6", "M9S": "6", "M9D": "R", "M9L": "R", "M9R": "2 5 6", "M5": "5", "M5T": "5", "M5S": "5", "K5": "2", "K5T": "2", "K5S": "2", "OW": "3", "OWT": "3", "OWS": "3", "SS": "18", "SST": "18", "TM": "19", "TMT": "19",
    "CR": "CRS", "CX": "PX", "CT": "7 8 R", "CF": "VOTE", "CO": "long", "CM": "LQ", "CG": "R55", "CW": "9 R56", "CE": "WARN", "CP": "10 12", "CL": "R", "UP": "UPD", "CH": "DATA", "TK": "DH", "ER": "ERR", "HS": "5D", "DL": "DL",
    "NT": "long", "BG": "BK", "AC": "long", "RP": "long", "BK1": "long", "BK2": "long", "Z": "long", "T": "1", "T=": "1", "L136A": "1", "L136": "1", "TB": "long", "RE": "long", "DA": "long",
    "L": "LOSS", "SH": "R38-47", "DF": "long", "DU": "long", "N5": "NM", "DC": "long", "OD": "long", "WB": "long", "RR": "long", "NN": "long", "K": "R", "R": "NO", "RF": "NO", "TG": "long",
    "X": "BX15", "M": "MK", "P": "1", "N": "long", "G": "GATE", "WV": "W", "FS": "long", "Q4": "long", "S": "RAM", "RS": "UPD", "D": "RAM", "H": "long", "BW": "long", "HX": "long", "OR": "1", "SD": "SD", "CK": "CK",
    "DY": "long", "M2": "long", "SP": "long", "DN": "long", "SR": "long",
}
WHY = {"T": "T", "S": "S", "E": "E", "R": "R", "H": "H", "V": "V", None: ""}   # B729: V = the share fell under 50% (rule 18) or the day's move came back (rule 19)


def f(x, n=2):
    """+12.3 / -5 / +0 : a signed figure without trailing zeros."""
    if not rb.num(x):
        return "-"
    s = "%+.*f" % (n, x)
    return s.rstrip("0").rstrip(".") if "." in s else s


def p(x):
    return ("%.2f" % x).rstrip("0").rstrip(".") if rb.num(x) else "-"


def dm(d):
    d = str(d or "")
    return "%s-%s" % (d[8:10], d[5:7]) if len(d) >= 10 else "-"


def trade(t, marks=None):
    """.BSE 4150P 1007-1036 130.7>137.23 T +1256"""
    a = str(t.get("s") or "?").split()
    nm = a[0][:9] + (" " + a[1] + a[2][0] if len(a) > 2 else "")
    if len(a) > 2 and a[2] not in ("CE", "PE"):
        nm = " ".join(a)[:18]
    t0, t1 = t.get("t0"), t.get("t1")
    tail = (marks or {}).get((a[0], rb.hm(t0).replace(":", ""))) if rb.num(t0) else None
    return ".%s %s-%s %s>%s %s%s %s%s" % (nm, rb.hm(t0).replace(":", "") if rb.num(t0) else "?", rb.hm(t1).replace(":", "") if rb.num(t1) else "now", p(t.get("in")), p(t.get("out") if t1 else t.get("px")),
                                         WHY.get(t.get("why"), "") if t1 else "OPEN", " %dL" % t["lots"] if (t.get("lots") or 1) > 1 else "", f(t.get("net"), 0), " " + tail if tail else "")


def rule_line(r):
    no = r["no"]
    if r.get("err") or r.get("off_srv"):
        return "%d|%s" % (no, "ERR " + r["err"] if r.get("err") else "NOT RUNNING")
    if r.get("wait"):
        return "%d|%s|no file yet" % (no, "ON" if r["on"] else "?")
    c = [str(no), "ON" if r["on"] else "OFF"]
    if r["op"]:
        c += ["op%d" % r["op"]] + (["m%g" % r["m"]] if r["m"] else []) + (["u" + f(r["u"])] if r["u"] else [])
    if r["n"] or r["d"]:
        c.append("n%dw%d d%s" % (r["n"], r["w"], f(r["d"])))
    c.append("t%s%s" % (f(r["t"]), "" if r["k"] == "hold" else (" %d/%d" % (r["tn"], r["tw"])) if r["tw"] is not None else " n%s" % r["tn"]) if r["tn"] or r["t"] else "n0 so far")
    if r.get("since"):
        c.append("from " + dm(r["since"]))
    if r["k"] == "main":
        l, h, sw = r.get("l136") or {}, r.get("held"), r.get("sw") or {}
        c.append("L136 %s next%s lost%s" % ("on" if l.get("on") else "off", l.get("next", "-"), l.get("lost", "-")))
        c.append("hold %s" % (("%s %s" % (rb.hm(h["t"]).replace(":", "") if rb.num(h.get("t")) else "?", h.get("why") or "hand")) if h else "-"))
        if r.get("shut") or r.get("unm"):   # B729: the side with no weight today, the names the evening did not measure
            c.append("shut %s unm %s" % (r.get("shut") or "-", ",".join(n for n, _w in (r.get("unm") or {}).get("n") or []) or "-"))
        c.append("sw " + " ".join("%s%s" % (k, "+" if v else "-") for k, v in sorted(sw.items())))
        if r.get("run"):   # B738: days in a row at a loss; from 3 on Home warns
            c.append("loss days %d %s%s" % (r["run"]["n"], f(r["run"]["net"]), " WARN" if r["run"]["n"] >= 3 else ""))
    if r["k"] == "hold":
        c += ["v%s" % r.get("v"), "low " + " ".join("%s%+d%%" % (a, b) for a, b in r.get("low") or []), "top " + " ".join("%s%+d%%" % (a, b) for a, b in r.get("top") or [])]
    if r["k"] == "weekend":
        c.append("window %s" % (("%s %s" % (dm(rb.day_of(r["win"])), rb.hm(r["win"]).replace(":", ""))) if rb.num(r.get("win")) else "-"))
    if r.get("new"):
        c.append("new " + ",".join(r["new"]))
    if r.get("off"):
        c.append("off " + ",".join(r["off"]))
    if r.get("hit"):
        c.append("DAY LIMIT")
    if r["g"] in ("CR", "GO", "SI", "DEMO") and r["pos"]:
        c.append(" ".join("%s%s%s%s %s" % (x["s"].split()[0][:3], x["s"].split()[1][:1] if len(x["s"].split()) > 1 else "", x.get("n", ""), "n" if x.get("new") else "", f(x["net"])) for x in r["pos"]))
    return "|".join(c)


def _marks(lines):
    """Best and worst point of each main-bot trade from the long report's T lines: {(name, hhmm): "pk4.6/-3.7"}."""
    out = {}
    for l in lines:
        m = re.match(r"T\|([^|]+)\|[^|]*\|(\d{4})-[^|]*\|pk([+-][\d.]+) lo([+-][\d.]+)", l)
        if m:
            out[(m.group(1), m.group(2))] = "pk%s/%s" % (m.group(3).lstrip("+"), m.group(4))
    return out


def rec_lines(recs):
    """R1 3/3 +3032 t+2176 78/50 ... ; lines with nothing today and nothing in total are only named."""
    out, zero, none = [], [], []
    cell = []
    for no, _nm, cur, n, w, d, tn, _tw, t, note in recs:
        if note == "अभी कुछ नहीं":
            none.append(str(no))
            continue
        if note and str(note).startswith("पढ़ नहीं सके"):
            none.append("%d!" % no)
            continue
        if not n and not d and not tn and not t and not note:
            zero.append(str(no))
            continue
        s = "R%d" % no
        if n or d:
            s += " %s%s%s" % (n, "" if w is None else "/%d" % w, f(d))
        if t is not None:
            s += " t%s" % f(t) + ("n%s" % tn if tn else "")
        if note and not re.match(r"\d\d-\d\d$", str(note)):
            s += " " + str(note).replace("खुला", "open")
        cell.append(s)
    for i in range(0, len(cell), 8):
        out.append("|".join(cell[i:i + 8]))
    if zero:
        out.append("R0 " + " ".join(zero))
    if none:
        out.append("R- " + " ".join(none))
    return out


def _find(lines, code, rx=None, k=0):
    got = [l for l in lines if l.startswith(code + "|")]
    if rx is not None:
        got = [m for m in (re.search(rx, l) for l in got) if m]
    return got[k] if len(got) > k else None


def _g(m, i=1, d="-"):
    try:
        return m.group(i) or d
    except (AttributeError, IndexError):
        return d


def server_lines(L, checks):
    """#4 out of the long report's own lines; a line that does not have the expected shape comes through as it is."""
    out = []

    def add(code, fn, *src):
        try:
            v = fn()
        except Exception:
            v = None
        if v:
            out.append(v)
        else:   # never a hole: the long line itself
            raw = [l for s in src for l in L if l.startswith(s + "|")]
            out.extend(raw[:3] or ["%s|-" % code])

    j = lambda *a: "|".join(x for x in a if x)
    first = lambda c: _find(L, c) or ""

    def sv():
        a, b = _find(L, "SV", r"upd ([^|]*)\|sha (\w+)\|लगा [\d-]* ?([\d:]*)"), _find(L, "SV", r"gw (\S+) rn (\S+) tm (\S+)\|up (\d+)d")
        ld = _find(L, "SV", r"load ([\d.]+)")
        sg = lambda i: "+" if _g(b, i) == "active" else "!" + _g(b, i)
        return a and j("SV", "%s %s %s" % ("ok" if _g(a) == "UP_TO_DATE" else _g(a), _g(a, 2), _g(a, 3)), "gw%s rn%s tm%s" % (sg(1), sg(2), sg(3)), "load" + _g(ld), "up%sd" % _g(b, 4))

    def ram():
        s = _find(L, "S", r"minAv (\d+)MB@([^|]*)\|nowAv (\d+)MB")
        c = _find(L, "S", r"cgNow gw(\S+) rn(\S+)")
        q, dk, dc, oom, fr = _find(L, "SV", r"swap (\d+)MB"), _find(L, "SV", r"disk (\d+)%"), _find(L, "S", r"docMin (\d+)MB@(\S+?)(?:\||$)"), _find(L, "S", r"oom \+(\d+)"), _find(L, "D", r"diskFree ([\d.]+)")
        return s and j("RAM", "now%s min%s@%s" % (_g(s, 3), _g(s), _g(s, 2).split()[-1][:5]), dc and "doc%s@%s" % (_g(dc), _g(dc, 2)), c and "gw%s rn%s" % (_g(c), _g(c, 2)), "swap" + _g(q), "disk%s%% free%sG" % (_g(dk), _g(fr)),
                       oom and _g(oom) != "0" and "OOM" + _g(oom))

    def dh():
        s = _find(L, "DH", r"q (\S+)\|c (\S+)\|ch (\S+)\|")
        e, w = _find(L, "DH", r"429 ([\d:]+)-([\d:]+)"), _find(L, "DH", r"429क्यों ([^|]*)")
        t = _find(L, "TK", r"TK\|(\S+)\|बचे (\S+)")
        nw = _find(L, "TK", r"नया ([^|]*)")
        return s and j("DH", "q%s c%s ch%s" % (_g(s), _g(s, 2), _g(s, 3)), e and "429 %s-%s" % (_g(e), _g(e, 2)), w and _g(w).strip(), "token %s %sh" % (_g(t), _g(t, 2)), nw and "new " + _g(nw).strip())

    def data():
        a = _find(L, "GP", r"चेन (\S+) max (\S+?)\|O (\S+) max (\S+?)\|F (\S+) max (\S+?)\|35 शेयर: O (\S+) max (\S+)")
        c = _find(L, "CV", r"कॉल (\d+)")
        h = _find(L, "CH", r"CH\|(.*)")
        return a and j("DATA", "ch%s max%s" % (_g(a), _g(a, 2)), "O%s max%s" % (_g(a, 3), _g(a, 4)), "F%s max%s" % (_g(a, 5), _g(a, 6)), "35:%s max%s" % (_g(a, 7), _g(a, 8)), c and "calls" + _g(c)) or (h and None)

    def ws():
        s = _find(L, "WS", r"मुख्य (\S+) subs(\d+) re(\d+) down(\d+) drop(\d+)[^|]*\|ऑप्शन (\S+) subs(\d+) re(\d+) down(\d+)")
        w = _find(L, "W3", r"कनेक्शन (\S+?)\|")
        return s and j("WS", "main %s re%s down%s" % (_g(s), _g(s, 3), _g(s, 4)), "opt %s re%s down%s" % (_g(s, 6), _g(s, 8), _g(s, 9)), w and "35 " + _g(w))

    def crs():
        s = first("CR").split("|")
        if len(s) < 3:
            return None
        g = lambda rx: _g(re.search(rx, first("CR")))
        e = [l for l in L if l.startswith("CE|")]
        return j("CRS", s[1], "on" if s[2] == "चालू" else s[2], "rss%s free%s" % (g(r"rss (\d+)"), g(r"free (\d+)")), "low" + g(r"pause (\d+)"), "gap" + g(r"gap (\d+min/\d+)"), "feed" + g(r"feed ([^|\s]+)"), "err" + g(r"err (\d+)"), "age" + g(r"age ([^|\s]+)")) + (
            "\n" + "\n".join(e) if e else "")

    def bk():
        s = _find(L, "BG", r"BG\|([^|]*)\|([^|]*)\|([^|]*)")
        x = _find(L, "BG", r"ok(\d+)\|fail(\d+)\|held(\d+)\|miss(\d+)")
        m = [w for w in first("BG").split("|")[-1].split(",") if re.match(r"(M:|H:)|.*\.json", w)]
        return s and j("BK", "%s %s" % (_g(s, 2), _g(s)), x and "files%s fail%s held%s miss%s" % (_g(x), _g(x, 2), _g(x, 3), _g(x, 4)), ",".join(m)[:600])   # B728: was 120 - every missing file by its name

    def upd():
        s = first("UP")
        return s and "UPD|" + "|".join(re.sub(r"(\d\d):(\d\d) (\w+) .*", r"\1\2 \3", x) + ("!" if "फेल" in x or "✗" in x else "") for x in s.split("|")[1:])

    def ck():
        bad = [c for c in checks or [] if not c.get("ok")]
        return "CK|%d/%d%s" % (len(checks or []) - len(bad), len(checks or []), "|" + ",".join("%s(%s)" % (c.get("name"), c.get("detail")) for c in bad) if bad else "")

    for code, fn, src in (("SV", sv, ("SV",)), ("RAM", ram, ("S", "D")), ("DH", dh, ("DH", "TK")), ("WS", ws, ("WS", "W3")), ("DATA", data, ("GP", "CV", "CH")), ("CRS", crs, ("CR",)), ("BK", bk, ("BG",)), ("UPD", upd, ("UP",)), ("CK", ck, ())):
        add(code, fn, *src)
    for l in L:   # only when they say something
        c = l.split("|")[0]
        if (c == "ER" and "कोई नहीं" not in l) or (c == "CS" and not re.search(r"\|n0\b", l) and re.search(r"\|n\d", l)) or (c == "EP" and re.search(r">10s [1-9]", l)) or (c == "SD" and re.search(r"⚠|🔧|ℹ", l)):
            out.append(l.replace("ER|सर्वर|", "ERR|"))
    if first("DL") and "सीमा नहीं" not in first("DL"):
        out.append(first("DL"))
    return out


def market_lines(L):
    out = []
    x = _find(L, "X", r"X\|(.*)")
    if x:
        out.append("BX15|" + _g(x).replace("%/", "/"))
    w = _find(L, "WV", r"WV\|(T:[^|]*)")
    if w:
        out.append("W|" + " ".join(a.split(":")[0] + a.split("/")[-1] for a in _g(w).split()))
    no = []
    for l in L:
        if l.startswith("R|"):
            a = l.split("|")
            no.append("%s %s" % (a[1].replace("की पहल", "").replace("बाकी", "else").replace(" से पहल", "-"), a[2].replace(" कोड", "c")) + (" " + a[3].split("/")[0] if len(a) > 3 and a[3] not in ("-", "") and a[1] != "बाकी" else ""))
    if no:
        out.append("NO|" + "|".join(no))
    g = _find(L, "G")
    if g:
        out.append("GATE" + g[1:])
    mk = []
    for l in L:
        m = re.match(r"M\|(\S+?)\|o.*\|rng([\d.]+)%\|mv([+-][\d.]+)%", l)
        v = re.match(r"M\|VIX\|([\d.]+)\|chg([+-]?[\d.]+)%", l)
        if m:
            mk.append("%s%s r%s" % (m.group(1).replace("NIFTY", "NF"), m.group(3), m.group(2)))
        elif v:
            mk.append("VIX%s %s%%" % (v.group(1), v.group(2)))
    if mk:
        out.append("MK|" + "|".join(mk))
    hs = [re.match(r"HS\|\d{4}-\d\d-(\d\d)\|n(\S+) w(\S+) .*नेट ([-\d.]+)", l) for l in L]
    hs = [m for m in hs if m]
    if hs:
        out.append("5D|" + " ".join("%s:%s %s/%s" % (m.group(1), f(float(m.group(4)), 0), m.group(2), m.group(3)) for m in hs))
    cx = _find(L, "CX", r"CX\|(.*)")
    if cx:
        out.append("PX|" + "|".join(a.split()[0][:4] + p(float(a.split()[1])) + (" " + a.split()[2] if len(a.split()) > 2 else "") for a in _g(cx).split("|")))
    cf = _find(L, "CF", r"CF\|(.*)")
    if cf:
        out.append("VOTE|" + re.sub(r"(\w+) (\d+)%/(\d+)", r"\1:\2/\3", _g(cf)))
    ls = _find(L, "L")
    if ls and ls != "L|हार 0":
        out.append("LOSS" + ls[1:])
    return out


def fund_lines(fund):
    """B732: LQ = the crypto accounts against liquidation. D Demo / P paper; have/need $, +what to add, how far the price is against it > how far the money lasts / its stop, ST* = cut there before liquidation."""
    rows = [r for r in (fund or {}).get("rows") or [] if r["b"] == "demo" or r["lv"]]
    if not rows:
        return ["LQ|all full"] if fund and fund.get("rows") else []
    return ["LQ|" + "|".join("%s%s %s%s $%s/%s%s%s%s" % ("D" if r["b"] == "demo" else "P", r["no"], r["c"], r["s"], p(round(r["have"])), p(round(r["need"])), " +%d" % r["add"] if r.get("add") else " ok",
                                                         " %s>%s/%s%%" % (p(r["now"]), p(r["cover"]), p(r["stop"])) if r.get("op") else " idle", " ST*%s" % p(r["pull"]) if r.get("pull") else "") for r in rows)]


def text(now, market_open, long_text, rules, checks, night=None):
    """The server's part. The phone adds its own lines (PH to DR) and END."""
    L = [l for l in str(long_text or "").split("\n") if l.strip()]
    ru = rules or {}
    rows = ru.get("rows") or []
    marks = _marks(L)
    d = datetime.fromtimestamp(now, rb.IST)
    sha = _find(L, "SV", r"sha (\w+)")
    out = ["BKR|%s|%s|srv %s|key%d" % (d.strftime("%d-%m %H:%M"), "OPEN" if market_open else "close", _g(sha), KEY_V), "#1 TOTAL"]
    for t in ru.get("tot") or []:
        s = "$" if t["cur"] == rb.DOLLAR else ""
        out.append("%s|op%d%s|d%s%s|t%s%s" % (t["g"], t["op"], "|m%g%s" % (t["m"], s) if t["m"] else "", f(t["d"]), "|u" + f(t["u"]) if t["u"] else "", f(t["t"]), "|MISSING%d" % t["bad"] if t.get("bad") else ""))
    if rows:
        on = ru.get("on") or [0, 0, 0]
        off = [str(r["no"]) for r in rows if not r["on"]]
        out.append("ON paper%d demo%d hand%d|OFF %s" % (on[0], on[1], on[2], ",".join(off) or "-"))
    if (ru.get("stop") or {}).get("on"):
        out.append("HALT|no new trade of any rule since %s|open ones run on" % (datetime.fromtimestamp(ru["stop"]["at"], rb.IST).strftime("%d-%m %H:%M") if ru["stop"].get("at") else "?"))   # B726
    out.append("#2 RULES")
    for r in rows:
        out.append(rule_line(r))
        if r["k"] == "main":
            nx = r.get("next") or {}
            out.append("NM|%s%s|next %s" % (",".join(r.get("names") or []) or "-", " OLD4 " + str(r.get("why") or "") if r.get("old4") else "", ("%s %s" % (dm(nx.get("for")), ",".join(nx.get("names") or []) or str(nx.get("why") or "none"))) if nx else "-"))
        if r["g"] == "EQ":
            out += [trade(t, marks if r["k"] == "main" else None) for t in sorted((r.get("done") or []) + (r.get("pos") or []), key=lambda t: t.get("t0") or 0)]
        h = r.get("hand") or {}
        if h.get("op") or h.get("n"):
            out.append("1H|op%d|m%s|n%dw%d|d%s|u%s" % (h["op"], h["m"], h["n"], h["w"], f(h["d"]), f(h["u"])))
            out += [trade(t) for t in sorted((h.get("done") or []) + (h.get("pos") or []), key=lambda t: t.get("t0") or 0)]
        for c in {"strict": ("K5",), "oneway": ("OW", "OWT"), "side70": ("SS", "SST"), "today": ("TM", "TMT")}.get(r["k"], ()):   # why it did or did not trade today
            l = _find(L, c)
            if l and not r.get("wait"):
                out.append(l)
    out += fund_lines(ru.get("fund"))
    out.append("#3 RECORD today n/w sum, t total")
    out += rec_lines(ru.get("recs") or [])
    if night:
        out.append("NIGHT|" + " ".join(night))
    out += market_lines(L)
    out.append("#4 SERVER")
    out += server_lines(L, checks)
    new = [l for l in L if "|" in l and l.split("|")[0] not in PLACED and l.split("|")[0].split(" ")[0] not in PLACED and not l.startswith("कुंजी")]
    out += ["NEW|" + l for l in new[:12]]
    bad = [l for l in L if "पढ़ नहीं सके" in l]
    out += [l for l in bad if l not in out][:6]
    ms, rc = rb.missing(ru), [r[0] for r in rb.RECORDS if r[0] not in [x[0] for x in ru.get("recs") or []]]
    out.append("COV|rules %d/%d|rec %d/%d|miss %s" % (len(rb.RULES) - len(ms), len(rb.RULES), len(rb.RECORDS) - len(rc), len(rb.RECORDS), " ".join([str(x) for x in ms] + ["R%d" % x for x in rc]) or "-"))
    return "\n".join(out)

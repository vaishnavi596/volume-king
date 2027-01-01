"""B725 (owner 30 Dec 20:11 "कार्ड के रूप में", 20:55, 20:56; picture home-rules-wireframe-2026-12-30): Home by rules. Every rule that buys and sells has its own row under its
fixed number, shares, crypto, gold, silver and Demo apart, one sum on top. Words and layout only: numbers, names and figures come ready from the server's one list
(backend/rules_book.py, cards["rules"]); no clock but the server's, no network, no order here. An older server sends no "rules" and Home stays as it was."""
import fold_mark

WHAT = {"main": "रात के 5 नाम • स्टॉप 7%, टारगेट 5%, 15:15 पर बंद", "strict": "0 से 5 शेयर, 3 गुना कारोबार • स्टॉप 25%, 15:14", "oneway": "NIFTY 1 लॉट, दिन में 1 सौदा, 10:16 से 14:00",
        "hold": "20 मज़बूत शेयर, ₹1 लाख • 3 महीने में बदलाव", "five": "रोज़ 5 शेयर • स्टॉप 25%, 15:14", "m931": "3 गुना कारोबार, पुराना रूप",
        "c_hedge": "LONG और SHORT साथ, औसत", "c_auto": "चारों वोट एक तरफ़ हों तभी", "weekend": "सौदा सिर्फ़ आपके दबाने पर", "g_hedge": "LONG और SHORT साथ, औसत", "g_auto": "चारों वोट एक तरफ़ हों तभी",
        "s_hedge": "LONG और SHORT साथ, औसत", "s_auto": "चारों वोट एक तरफ़ हों तभी", "d_sol": "LONG और SHORT साथ", "d_eth": "3 + 2 औसत", "d_btc": "4 घंटे का रुझान", "d_gold": "टारगेट 2 गुना",
        "side70": "70% वोट जिस तरफ़ वही; 50% से नीचे, 25% या 15:14 पर बाहर", "today": "दिन के 5 नाम, आज जिधर चाल उधर; चाल लौटे, 25% या 15:15 पर बाहर"}
SHORT = {"EQ": "शेयर ऑप्शन", "HOLD": "शेयर रखो", "CR": "क्रिप्टो", "GO": "सोना", "SI": "चाँदी", "DEMO": "Demo"}
CARDS = (("CR", "क्रिप्टो: BTC, ETH, SOL"), ("GO", "सोना"), ("SI", "चाँदी"), ("DEMO", "Demo: नकली पैसा"))
RUN_WARN = 3   # B738: days in a row at a loss before Home warns
OLD_S = 420   # a service's file older than this is said to be old


def data(cards):
    """The server's rules block, or None (an older server)."""
    r = cards.get("rules") if isinstance(cards, dict) else None
    return r if isinstance(r, dict) and r.get("v") == 1 and isinstance(r.get("rows"), list) and r["rows"] else None


def row_of(v, key):
    return next((r for r in (v or {}).get("rows") or [] if r.get("k") == key), None)


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def money(x, cur="₹", sign=True):
    """+₹3,032 / -$1.66 / +$209; dollars keep the cents only under 100."""
    if not num(x):
        return "–"
    a = abs(x)
    s = format(round(a), ",d") if cur == "₹" or a >= 100 else ("%.2f" % a)
    if not float(s.replace(",", "")):
        return cur + "0"
    return ("-" if x < 0 else "+" if sign else "") + cur + s


def day2(iso):
    m = "जन फ़र मार्च अप्रै मई जून जुला अग सितं अक्टू नवं दिसं".split()
    try:
        return "%d %s" % (int(str(iso)[8:10]), m[int(str(iso)[5:7]) - 1])
    except (ValueError, IndexError):
        return ""


def when(t):
    """Epoch seconds -> "2 जन 00:00", Indian time."""
    import time
    g = time.gmtime(t + 19800)
    return day2(time.strftime("%Y-%m-%d", g)) + time.strftime(" %H:%M", g)


def sig(v, part, opened, more=None):
    """What a card of Home shows, as one text: the same text = the card on screen is right and is not built again (every ~15 s, phone stalls)."""
    import json
    if not v:
        return None
    if part == "r_total":
        got = [v.get("tot"), v.get("on"), v.get("stop")]
    elif part == "r_records":
        got = [v.get("rec"), more if opened("recs") else None]
    else:
        gs = ("EQ", "HOLD") if part == "r_shares" else (part[2:].upper(),)
        rows = [r for r in v["rows"] if r.get("g") in gs and r.get("k") != "main"]
        now = v.get("at")
        old = [int((now - r["at"]) / 60) if num(now) and num(r.get("at")) and now - r["at"] > OLD_S else 0 for r in rows]
        op = [r["no"] for r in rows if opened("rule%d" % r["no"])]
        got = [[{k: x for k, x in r.items() if k != "at"} for r in rows], old, op, more if op else None]
    return json.dumps(got, sort_keys=True, default=str)


class Rules:
    """p: v3_morning_page.Page (texts and colours). act: opened(key), flip(key), go(rule key), pages {rule key: ...}, bodies {rule key: function -> controls}."""

    def __init__(self, p, act):
        self.p, self.ft, self.a = p, p.ft, act

    # ---- pieces ----
    def chip(self, r):
        p, ft = self.p, self.ft
        word, col, fill = ("?", p.MUTED, False) if r.get("on") is None else ("हाथ", p.GOLD, False) if r["kd"] == "hand" and r["on"] else ("रुका", p.GOLD, True) if r.get("halt") else ("चालू", p.LIVE, False) if r["on"] else ("बंद", p.GOLD, True)
        return ft.Container(content=ft.Text(word, size=10, weight=ft.FontWeight.BOLD, color=p.BG if fill else col, no_wrap=True), bgcolor=col if fill else None, border=ft.border.all(1, col),
                            padding=ft.padding.symmetric(horizontal=5, vertical=0), border_radius=8)

    def cols(self, title, *caps):
        """A card's heading with its column names over the figures."""
        p = self.p
        return p.cells([p.txt(title, 15, p.ORANGE, True)] + [p.txt(c, 10, p.MUTED) for c in caps] + [p.txt("", 10, p.MUTED)], (66, 68, 30))

    def fig(self, x, cur, some=True, bold=True):
        p = self.p
        return p.txt(money(x, cur) if some else "–", 13, p.sgn_col(x) if some and num(x) and x else p.MUTED, bold)

    def head(self, r, end=None, tap=None):
        """number, name, on / off, today, total. Today is a dash until the rule has closed something today; total until it has ever traded."""
        p, ft = self.p, self.ft
        dem = r["g"] == "DEMO"
        name = ft.Row([p.no(r["no"]), p.txt(r["nm"], 13, p.WHITE, True), self.chip(r)], spacing=5, wrap=True, run_spacing=1, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        some = bool(r["n"] or r["d"])
        line = p.cells([name, self.fig(r["d"], r["cur"], some, not dem), self.fig(r["t"], r["cur"], bool(r["tn"] or r["t"] or r["op"]), not dem), end or p.txt("", 10, p.MUTED)], (66, 68, 30))
        return ft.Container(content=line, on_click=tap) if tap else line

    def under(self, r, now):
        """What the rule does, and what it has open now, each open trade with its own figure."""
        p = self.p
        out, note = [], []
        one = r["g"] in ("CR", "GO", "SI", "DEMO") and r["op"] and r["pos"]   # B735: each crypto trade stands once, on the crypto page; here only how many and their sum now
        if r.get("err") or r.get("off_srv"):
            return [p.txt("इस नियम का हाल नहीं आया" + (": " + str(r["err"]) if r.get("err") else ", सर्वर पर नहीं चल रहा"), 11, p.RED, True)]
        if r.get("wait") and r["on"] is None:
            return [p.txt("सर्वर से इसका हाल अभी नहीं आया", 11, p.GOLD)]
        if r["k"] == "weekend" and num(r.get("win")) and not r.get("inside"):
            note.append("खिड़की %s पर" % when(r["win"]))
        if r["k"] == "hold":
            note.append("अब %s" % money(r.get("v"), "₹", False))
        elif r["op"] and not one:
            note.append("%d खुले%s" % (r["op"], (", लगी %s" % money(r["m"], r["cur"], False)) if r["m"] else ""))
        if r.get("since") and r["k"] not in ("hold",) and r["cur"] == "₹":
            note.append("%s से %d सौदे" % (day2(r["since"]), r["tn"]))
        if r.get("hit"):
            note.append("आज की घाटा-सीमा लगी")
        if r.get("off"):
            note.append("बंद: " + ", ".join(r["off"]))
        out.append(p.txt(" • ".join([WHAT.get(r["k"], "")] + note), 11, p.MUTED))
        if num(r.get("at")) and num(now) and now - r["at"] > OLD_S:
            out.append(p.txt("यह हिसाब %d मिनट पुराना है" % round((now - r["at"]) / 60.0), 11, p.GOLD, True))
        if one:
            now_ = sum(x.get("net") or 0 for x in r["pos"])
            out.append(p.ctxt([("%d खुले, अभी " % r["op"], p.NAME), (money(now_, r["cur"]), p.sgn_col(now_))] + ([("  लगी %s" % money(r["m"], r["cur"], False), p.MUTED)] if r["m"] else []), 12, True))
        elif r["k"] in ("strict", "five", "m931", "oneway", "side70", "today"):
            for x in r["pos"]:
                out.append(p.pair(p.txt("%s  ₹%s → ₹%s" % (x.get("s"), "%g" % x["in"] if num(x.get("in")) else "–", "%g" % x["px"] if num(x.get("px")) else "–"), 11, p.NAME, True), p.txt(money(x.get("net")), 12, p.sgn_col(x.get("net") or 0), True)))
        return out

    def rule(self, r, now):
        """One rule: a tap opens its own part under it (shares) or its page (crypto, Demo)."""
        ft, body = self.ft, (self.a.get("bodies") or {}).get(r["k"])
        go = r["k"] if r["k"] in (self.a.get("pages") or {}) else None
        op = bool(body and self.a["opened"]("rule%d" % r["no"]))
        tap = (lambda e, k=r["no"]: self.a["flip"]("rule%d" % k)) if body else (lambda e, t=go: self.a["go"](t)) if go is not None else None
        out = [self.head(r, fold_mark.button(ft, None if go is not None else op, self.p.GOLD, self.p.PANEL2, True) if tap else None, tap)] + self.under(dict(r, pos=[]) if op and r["k"] in ("side70", "today") else r, now)   # B729: open, its own part has every trade under its name
        if op:
            try:
                got = body()
                out += got if isinstance(got, list) else [got]
            except Exception as exc:
                out.append(self.p.txt("यह हिस्सा नहीं बना: " + type(exc).__name__, 11, self.p.RED))
        return ft.Container(content=ft.Column(out, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.STRETCH), padding=ft.padding.only(left=2, right=2, top=2, bottom=3), border=ft.border.only(top=ft.border.BorderSide(1, self.p.BORDER)))

    # ---- cards ----
    def total(self, v):
        """What every part has open, the money in it, today's closed result and the whole."""
        p = self.p
        on = v.get("on") or [0, 0, 0]
        w, st = (30, 62, 66, 70), v.get("stop")
        rows = [p.pair(p.txt("कुल हिसाब", 15, p.ORANGE, True), p.txt("चालू: %d पेपर, %d Demo%s" % (on[0], on[1], ", %d हाथ वाला" % on[2] if on[2] else ""), 10, p.MUTED)),
                p.cells([p.txt(" ", 10, p.MUTED)] + [p.txt(x, 10, p.MUTED) for x in ("खुले", "लगी", "आज", "कुल")], w)]
        for t in v.get("tot") or []:
            demo, c = t["g"] == "DEMO", t["cur"]
            rows.append(p.cells([p.txt(SHORT.get(t["g"], t["nm"]), 12, p.MUTED if demo else p.WHITE, not demo), p.txt(t["op"] or "–", 12, p.WHITE if t["op"] else p.MUTED), p.txt("नकली" if demo else money(t["m"], c, False) if t["m"] else "–", 11, p.MUTED),
                                 self.fig(t["d"], c, bool(t["d"]), not demo), self.fig(t["t"], c, True, not demo)], w))
            if t.get("bad"):
                rows.append(p.txt("%s के %d नियम का हाल नहीं आया, जोड़ अधूरा है" % (SHORT.get(t["g"], ""), t["bad"]), 10, p.RED, True))
        rows.append(p.txt("आज = कटे सौदे • कुल = कटे और चल रहे, हर नियम की शुरुआत से", 10, p.MUTED))
        if isinstance(st, dict) and self.a.get("halt"):   # B726: one button over every new paper trade; a server without it shows none
            ft, on = self.ft, bool(st.get("on"))
            rows.append(ft.Row([ft.Container(content=p.txt("सब नए सौदे रुके हैं, %s से" % when(st["at"]) if on and num(st.get("at")) else "सब नए सौदे रुके हैं" if on else "सारे नियम नए सौदे ले रहे हैं", 12, p.GOLD if on else p.MUTED, on), expand=True),
                                ft.OutlinedButton("फिर चालू करें" if on else "सब नए सौदे रोकें", height=30, on_click=lambda e: self.a["halt"](not on), style=ft.ButtonStyle(color=p.GOLD, side=ft.BorderSide(1, p.GOLD), padding=ft.padding.symmetric(horizontal=12, vertical=0)))],
                               spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        return self.ft.Column(rows, spacing=3)

    def losing(self, r):
        """B738 (owner 1 Jan 12:02 "ऐप चेतावनी दिखाए, ये ठीक है"): the main bot closed RUN_WARN trading days in a row at a loss. Only tells; gone after a day in profit."""
        x, p = r.get("run"), self.p
        if not isinstance(x, dict) or not num(x.get("n")) or x["n"] < RUN_WARN:
            return []
        days = [d for d in x.get("days") or [] if isinstance(d, (list, tuple)) and len(d) == 2]
        return [p.box([p.txt("⚠ मुख्य बोट लगातार %d दिन घाटे में: कुल %s" % (x["n"], money(x.get("net"))), 13, p.RED, True),
                       p.txt(("" if len(days) == x["n"] else "आख़िरी %d दिन: " % len(days)) + " • ".join("%s %s" % (day2(d), money(v)) for d, v in days), 11, p.MUTED)], p.RED)]

    def notes(self, r):
        """B729 (owner 31 Dec 09:19): the side this bot can't take today, and the names the evening could not measure. Both only tell; neither changes a trade."""
        p, out = self.p, []
        if r.get("shut") in ("CE", "PE"):
            out.append(p.txt("आज %s बंद है, वज़न शून्य • सिर्फ़ मुख्य बोट में, बाकी नियम ले सकते हैं" % ("CALL" if r["shut"] == "CE" else "PUT"), 11, p.GOLD, True))
        u = r.get("unm")
        if isinstance(u, dict) and u.get("n"):
            if u.get("all") == u.get("of"):
                out.append(p.txt("⚠ %s की सूची: किसी नाम की शाम की नाप पूरी नहीं हुई" % day2(u.get("for")), 11, p.GOLD, True))
            else:
                why = next((w for _n, w in u["n"] if w), None) if len({w for _n, w in u["n"]}) == 1 else None
                more = (u.get("all") or 0) - len(u["n"])
                out.append(p.txt("⚠ शाम की नाप छूटी: %s • %s की सूची में गिनती नहीं हुई%s" % (", ".join(n for n, _w in u["n"]) + (" और %d" % more if more > 0 else ""), day2(u.get("for")),
                                                                                " • कारण: " + why if why else ""), 11, p.GOLD, True))
        return out

    def main(self, r, now, inside, first=()):
        """Rule 1: its own row, then what is open right now (first, B732), then the captions, the day's trades, names and the stop button."""
        hand = r.get("hand") or {}
        out = [self.cols("शेयर", "आज", "कुल"), self.head(r)] + list(first) + self.losing(r) + self.under(r, now) + self.notes(r)
        if hand.get("op") or hand.get("n"):
            p = self.p
            bits = (["%d खुले" % hand["op"]] if hand.get("op") else []) + (["आज %d कटे" % hand["n"]] if hand.get("n") else [])
            out.append(p.pair(self.ft.Row([p.no("हाथ"), p.txt("आपके अपने सौदे: " + ", ".join(bits), 12, p.WHITE, True)], spacing=5), p.txt(money((hand.get("d") or 0) + (hand.get("u") or 0)), 12, p.sgn_col((hand.get("d") or 0) + (hand.get("u") or 0)), True)))
        return self.ft.Column(out + list(inside), spacing=3, horizontal_alignment=self.ft.CrossAxisAlignment.STRETCH)

    def shares(self, v):
        """Rules 2 to 6, each opening its own old part."""
        rs = [r for r in v["rows"] if r["g"] in ("EQ", "HOLD") and r["k"] != "main"]
        return self.ft.Column([self.cols("शेयर के बाकी नियम", "आज", "कुल")] + [self.rule(r, v.get("at")) for r in rs], spacing=0, horizontal_alignment=self.ft.CrossAxisAlignment.STRETCH)

    def group(self, v, g, title):
        return self.ft.Column([self.cols(title, "आज", "कुल")] + [self.rule(r, v.get("at")) for r in v["rows"] if r["g"] == g], spacing=0, horizontal_alignment=self.ft.CrossAxisAlignment.STRETCH)

    def records(self, v, recs, busy=False):
        """The record-only lines, one closed line on Home; the list is asked from the server only when it is opened."""
        p, ft = self.p, self.ft
        n, op = v.get("rec") or [0, 0], bool(self.a["opened"]("recs"))
        head = ft.Container(content=p.pair(p.txt("सिर्फ़ रिकॉर्ड, कोई सौदा नहीं", 13, p.WHITE, True), ft.Row([p.txt("शेयर %d • क्रिप्टो %d" % (n[0], n[1]), 11, p.GOLD, True), fold_mark.button(ft, op, p.GOLD, p.PANEL2, True)], spacing=4, tight=True)), on_click=lambda e: self.a["flip"]("recs"))
        if not op:
            return head
        if not recs:
            return ft.Column([head, p.txt("यह सूची अभी फ़ोन पर नहीं है, यह हिस्सा एक बार खोलने पर आती है" if busy is None else "सूची आ रही है…" if busy else "सूची नहीं आई, सर्वर से जुड़ने पर दोबारा दबाएँ", 11, p.MUTED)], spacing=3)
        w = (64, 70)
        out = [head, p.cells([p.txt("नंबर और नाम", 10, p.MUTED), p.txt("आज", 10, p.MUTED), p.txt("कुल", 10, p.MUTED)], w)]
        for no, nm, cur, k, _w, d, tn, _tw, t, note in recs:
            out.append(p.cells([p.ctxt([("R%d  " % no, p.GOLD), (nm, p.WHITE), (("  %d सौदे" % k) if k else "", p.MUTED)], 11, False), p.txt(money(d, cur) if k or d else "–", 11, p.sgn_col(d) if num(d) and d else p.MUTED),
                                p.txt(money(t, cur) if num(t) and (tn or t) else "–", 11, p.sgn_col(t) if num(t) and t else p.MUTED)], w))
            if note and len(str(note)) > 6:
                out.append(p.txt("      " + str(note), 10, p.MUTED))
        out.append(p.txt("ये अंक देखने के लिए हैं, ऊपर के जोड़ में नहीं। कुल की जगह – का मतलब उस लाइन का सिर्फ़ दिन का हिसाब रखा जाता है।", 10, p.MUTED))
        return ft.Column(out, spacing=2)

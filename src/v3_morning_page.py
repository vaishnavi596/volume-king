"""B667 (owner 23 Dec 2026, both pictures approved: "पहले दो बनाओ", "ऐसा ही बनाओ"): the 09:31 morning version on the phone's Home.

Home after 09:31: a thin market line, today's chosen names, the hedge record, how the paper check stands, and the ready list for the next morning.
The server does everything; this file only turns the "morning" part of the cards answer into controls. No clock, no network, no order here."""
import fold_mark


LATE_LINES, LATE_FROM, LATE_TEXT = ("s", "s2", "f2", "m4", "m6", "p", "q", "lk", "x", "f"), 1798396200, "28 दिसं से"   # B688: lines whose first day is Monday 28 Dec 2026 (00:00 IST, against the server's own time in the block)
# B691 (owner 25 Dec "जो हम लोग का डेटा पीछे से भी है उससे भी तो गणना करके उसमें डेटा डाला जा सकता है"): the same lines worked out on the old bot's
# 246 trades of 11-24 Dec (10 days, hand trades left out, costs taken off) - frozen history, shown apart, never added to the live record above.
# (name, trades, won, lost, net, worst day, estimate from the price path?) - day lines by the server's own rules (day_stop_pick / day_lots_pick).
PAST = (("पुराना बोट (असली)", 246, 126, 120, -18486, -8472, False), ("₹500 पर रुकता तो", 96, 55, 41, -2754, -8472, False),
        ("₹500 / −₹1,000 पर रुकना", 20, 14, 6, 5088, -1307, False), ("रोज़ पहले 2 सौदे", 20, 15, 5, 6974, -579, False),
        ("1-2-4, पहले फ़ायदे तक", 19, 15, 4, 9718, 170, False), ("1-3-6, पहले फ़ायदे तक", 19, 15, 4, 12125, 498, False),
        ("1-3-6, हर हार गिनकर", 246, 126, 120, -8359, -13651, False), ("1-2-4, हर हार गिनकर", 246, 126, 120, -12171, -10053, False),   # B712: the bot's own rule on the same trades
        ("वही ऑप्शन बेचते तो", 246, 128, 118, -14219, -6598, True), ("स्टॉप 15 / टारगेट 5", 246, 161, 85, -33712, -18438, True),
        ("स्टॉप 10 / टारगेट 5", 246, 152, 94, -22300, -10784, True), ("स्टॉप 10 / टारगेट 7", 246, 129, 117, -29516, -14991, True),
        ("3% पर चालू, 0.5% लौटे", 246, 146, 100, -12371, -6554, True),
        ("5 मिनट पर निकलना", 192, 87, 105, -1865, -4298, True))
PAST_DAYS = "11-24 दिसं, 10 दिन"


def data(cards):
    """The server's morning block, or None (old server, or nothing yet)."""
    v = cards.get("morning") if isinstance(cards, dict) else None
    return v if isinstance(v, dict) and v.get("v") == 1 else None


def on(cards):
    """True when the server has the 09:31 version: Home shows the morning's names, the four fixed names sit on top of the Watchlist."""
    return data(cards) is not None


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def rs(v, sign=True):
    if not num(v):
        return "–"
    return (("+" if v >= 0 else "-") if sign else ("-" if v < 0 else "")) + "₹" + format(abs(v), ",.0f")


def px(v):
    return ("%.1f" % v) if num(v) else "–"


def day_words(iso, today):
    """"2026-12-24" -> "24 दिसंबर" (with "आज" when it is today)."""
    months = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()
    try:
        y, m, d = (int(x) for x in str(iso).split("-"))
        return ("आज, " if iso == today else "") + "%d %s" % (d, months[m - 1])
    except (ValueError, IndexError):
        return "–"


def short_day(iso):
    """"2026-12-28" -> "28 दिसं"."""
    m = "जन फ़र मार्च अप्रै मई जून जुला अग सितं अक्टू नवं दिसं".split()
    try:
        return "%d %s" % (int(str(iso)[8:10]), m[int(str(iso)[5:7]) - 1])
    except (ValueError, IndexError):
        return "–"


def step_words(d):
    """B709: "1-3-6: अगला 3 लॉट" from the server's word about the lot chain."""
    d = d if isinstance(d, dict) else {}
    if not d.get("on"):
        return "1-3-6 बंद, हर सौदा 1 लॉट"
    if d.get("all"):   # B712: every closed loss counts
        return "1-3-6: %sअगला %d लॉट" % ("%d हार, " % d["lost"] if d.get("lost") else "", d.get("next") or 1)
    return "1-3-6: बड़ा सौदा खुला, बाकी 1 लॉट" if d.get("busy") else "1-3-6: अगला सौदा %d लॉट" % (d.get("next") or 1)


def first(v):
    """The names chosen at 09:31 (without the second tries after a stop, which are only written down)."""
    return [t for t in v.get("picks") or [] if not t.get("two")]


def five(v):
    """The block of the five shares bought every day (B675), or None (old server, or switched off)."""
    f = v.get("five")
    return f if isinstance(f, dict) else None


def strict(v):
    """B723: the block of the 09:31 shares that pass both conditions (0 to 5 a day), or None (old server, or switched off)."""
    k = v.get("strict")
    return k if isinstance(k, dict) and five(v) else None


def times(x):
    """3.91 -> "3.9"; never rounded up to the limit it stayed under (2.98 -> "2.9")."""
    return "%.1f" % (int(x * 10 + 1e-6) / 10.0) if num(x) else "–"


def strict_words(k):
    """(the one sentence of the day, the line under it, [why each share above the volume limit was not bought])."""
    big, prem, st = k.get("vol_x") or 3, k.get("prem") or 80, k.get("st")
    both = "वॉल्यूम आम दिन से %g गुना से ज़्यादा और ऑप्शन ₹%g या उससे महँगा, दोनों हों तभी सौदा" % (big, prem)
    if st == "wait":
        return "सुबह 09:31 पर चुने जाएँगे, 0 से %d शेयर" % (k.get("of") or 5), both, []
    if st in ("noready", "nodata"):
        return "आज सौदा नहीं", "आज के लिए तैयार सूची नहीं बनी थी" if st == "noready" else "09:31 पर लाइव डेटा पूरा नहीं था", []
    over = k.get("over") or []
    got = [x for x in over if x[2] is None]
    why = ["%s, %s गुना: %s%s" % (n, times(x), w, " (₹%s)" % px(p) if num(p) else "") for n, x, w, p in over if w is not None]
    if not over:
        top = k.get("top")
        return "आज सौदा नहीं: किसी शेयर का वॉल्यूम %g गुना से ऊपर नहीं गया" % big, "सबसे ऊपर %s, %s गुना" % (top[0], times(top[1])) if top else both, []
    if not got:
        wait = any("इंतज़ार" in str(x[2]) for x in over)
        return ("%d शेयर %g गुना से ऊपर, ऑप्शन का भाव देखा जा रहा है" if wait else "आज सौदा नहीं: %d शेयर %g गुना से ऊपर था, पर दोनों शर्तें पूरी नहीं हुईं" if len(over) == 1 else
                "आज सौदा नहीं: %d शेयर %g गुना से ऊपर थे, पर दोनों शर्तें पूरी नहीं हुईं") % (len(over), big), "", why
    return "%d शेयर %g गुना से ऊपर, %d में सौदा" % (len(over), big, len(got)), "", why


def money_used(picks):
    """B719 (owner 30 Dec 10:46 "आज की पीक पूंजी ... दिख नहीं रहा है"): (rupees in the open trades now, the most at one time today, when). Real paper trades only:
    not a name that was not bought, not the record-only second trade. Worked out from what the server already sends for each trade."""
    ev = []
    for t in picks or []:
        if not t.get("id") or t.get("two") or t.get("st") not in ("open", "out") or not num(t.get("t0")):
            continue
        m = t.get("money") if num(t.get("money")) else t["in"] * t["lot"] if num(t.get("in")) and num(t.get("lot")) else None
        if m is None:
            continue
        ev.append((t["t0"], 1, m))
        if t["st"] == "out" and num(t.get("t1")):
            ev.append((t["t1"], 0, -m))   # at the same second a sale counts before a purchase
    now = peak = 0
    at = None
    for t_, _k, m in sorted(ev):
        now += m
        if now > peak:
            peak, at = now, t_
    return max(0, now), peak, at


def money_line(picks):
    now, peak, at = money_used(picks)
    return "लगी %s • आज की पीक %s%s" % (rs(now, False), rs(peak, False), " (%s)" % clock(at) if at else "")


def clock(t):
    """Epoch seconds -> "09:33" in India, whatever the phone's zone."""
    m = int(t + 19800) // 60 % 1440
    return "%02d:%02d" % (m // 60, m % 60)


def clock_i(i):
    """The minute after bar i of the day (0 = 09:15), "10:16" for the bar that ended then."""
    return "%02d:%02d" % divmod(9 * 60 + 16 + i, 60) if type(i) is int else "–"


def strike(k):
    return "%g" % k if num(k) else "–"


def rest_line(v):
    """The one line under the chosen names: what happened to the others."""
    picks = first(v)
    total = ((v.get("ready") or {}).get("n") or [36])[0]
    st = v.get("st")
    if st == "wait":
        return "सुबह 09:31 पर चुने जाएँगे, 0 से 5 नाम", "पहले 16 मिनट का वॉल्यूम आम दिन से %g गुना से ज़्यादा हो तभी" % (v.get("vol_x") or 3)
    if st == "noready":
        return "आज सौदा नहीं", "आज के लिए तैयार सूची नहीं बनी थी"
    if st == "nodata":
        return "आज सौदा नहीं", "09:31 पर लाइव डेटा पूरा नहीं था"
    if not picks:
        return "आज सौदा नहीं", "किसी शेयर का वॉल्यूम %g गुना से ज़्यादा नहीं हुआ" % (v.get("vol_x") or 3)
    return "बाकी %d शेयर: वॉल्यूम %g गुना से कम, सौदा नहीं" % (max(0, total - len(picks)), v.get("vol_x") or 3), ""


class Page:
    """ui: ft, txt, ctxt, sgn_col, fold (remembered_fold), colours (WHITE GOLD GREEN RED MUTED BORDER PANEL PANEL2 BG CALL PUT NAME ORANGE)."""

    def __init__(self, ft, ui):
        self.ft, self.u = ft, ui

    def __getattr__(self, k):
        try:
            return self.__dict__["u"][k]
        except KeyError:
            raise AttributeError(k) from None

    # ---- small pieces ----
    def box(self, children, col=None, bg=None):
        ft = self.ft
        return ft.Container(content=ft.Column(children, spacing=2), bgcolor=bg or self.PANEL2, padding=6, border_radius=8, border=ft.border.all(1, col or self.BORDER))

    def badge(self, side):
        ft = self.ft
        return ft.Container(content=ft.Text("CALL" if side == "CE" else "PUT", size=11, weight=ft.FontWeight.BOLD, color=self.BG, no_wrap=True), bgcolor=self.CALL if side == "CE" else self.PUT,
                            padding=ft.padding.symmetric(horizontal=9, vertical=2), border_radius=10)

    def pair(self, left, right):
        """Left text fills, right text stays whole."""
        ft = self.ft
        return ft.Row([ft.Container(content=left, expand=True), right], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def head(self, title, right=""):
        return self.pair(self.txt(title, 15, self.ORANGE, True), self.txt(right, 10, self.MUTED))

    def cells(self, parts, widths):
        """One table row: the first column fills, the others are right-aligned in fixed widths."""
        ft = self.ft
        out = [ft.Container(content=parts[0], expand=True)]
        for c, w in zip(parts[1:], widths):
            out.append(ft.Container(content=c, width=w, alignment=ft.alignment.center_right))
        return ft.Row(out, spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    # ---- Home ----
    def pick(self, t, ask_close=None, mark=None):
        ft, net, real = self.ft, t.get("net"), bool(t.get("id"))
        money = "भाव का इंतज़ार" if not num(net) else rs(net) + ((" (%+.0f%%)" % t["pct"]) if num(t.get("pct")) else "")
        rows = [ft.Row([self.txt(t.get("n", ""), 14, self.NAME, True), self.badge(t.get("s")), ft.Container(expand=True), self.txt(money, 14, self.sgn_col(net) if num(net) else self.MUTED, True)],
                       spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)]
        now_ = t.get("out") if num(t.get("out")) else t.get("px")
        rows.append(self.pair(self.ctxt([("सुबह वॉल्यूम %s गुना" % px(t.get("x")), self.GOLD if mark and num(t.get("x")) and t["x"] > mark else self.MUTED), ("    चाल %+.1f%%" % t["mv"] if num(t.get("mv")) else "", self.MUTED)], 11, False),
                              self.ctxt([("₹" + px(t.get("in")), self.NAME), (" → ", self.MUTED), ("₹" + px(now_), self.LIVE)], 12, True)))
        a, s, n = t.get("in"), t.get("stop"), now_
        bar = min(1.0, max(0.0, (n - s) / (2.0 * (a - s)))) if num(a) and num(s) and num(n) and a > s else 0.0   # stop at the left end, entry in the middle
        rows.append(ft.ProgressBar(value=bar, height=6, color=self.GREEN if num(net) and net >= 0 else self.RED, bgcolor=self.BORDER))
        end = {"STOP_LOSS": "स्टॉप लगा", "TIME_1514": "15:14 पर बंद हुआ", "MANUAL": "आपने बंद किया", "SQUARE_OFF": "15:15 पर बंद हुआ"}.get(t.get("why"), "बंद हुआ") if t.get("st") == "out" else "टारगेट नहीं, 15:14 पर बंद"
        rows.append(self.pair(self.txt("स्टॉप -25%", 11, self.MUTED), self.txt(end, 11, self.MUTED)))
        if not real:
            rows.append(self.txt("सौदा नहीं, सिर्फ़ रिकॉर्ड: " + str(t.get("miss") or "ऑप्शन के भाव का इंतज़ार"), 11, self.GOLD, True))
        b = self.box(rows, self.BORDER if not real or not num(net) else self.GREEN if net >= 0 else self.RED)
        if real and t.get("st") == "open" and ask_close:   # a tap asks before it closes, as on every other open trade
            b.on_click = lambda e, i=t["id"], n=t.get("n", ""): ask_close(i, n)
        return b

    def chosen(self, v, ask_close=None):
        picks = first(v)
        real = [t for t in picks if t.get("id")]
        out = [self.head("आज के चुने नाम: %d" % len(real) if v.get("st") != "wait" else "आज के चुने नाम", "09:31 पर पक्के • 5 तक")]
        out += [self.pick(t, ask_close) for t in real] + [self.pick(t) for t in picks if not t.get("id")]
        a, b = rest_line(v)
        out.append(self.box([self.txt(a, 12, self.WHITE, True)] + ([self.txt(b, 11, self.MUTED)] if b else [])))
        two = [t for t in v.get("picks") or [] if t.get("two")]
        if two:
            out.append(self.fold("m9_two", "स्टॉप के बाद दूसरा सौदा: %d, सिर्फ़ रिकॉर्ड" % len(two), [self.pick(t) for t in two]))
        return out

    def fives(self, v, ask_close=None, big_too=True):
        """B675 (owner 24 Dec): the five shares with the most volume, every day; the 3-times rule beside it, folded, with its own count."""
        f, big = five(v), v.get("vol_x") or 3
        real = [t for t in f.get("picks") or [] if t.get("id")]
        wait = [t for t in f.get("picks") or [] if not t.get("id") and not t.get("two")]
        st, sp, of = f.get("st"), f.get("split") or [0, 0], f.get("of") or 5
        out = [self.head("09:31 वाले %d शेयर" % ((len(real) or of) if st in ("picked", "done") else of), "सबसे ज़्यादा वॉल्यूम वाले")]
        out += [self.pick(t, ask_close, big) for t in real] + [self.pick(t, None, big) for t in wait]
        if st == "wait":
            a, b = "सुबह 09:31 पर चुने जाएँगे, रोज़ पक्के %d" % of, "पहले 16 मिनट का वॉल्यूम अपने आम दिन के मुक़ाबले सबसे ज़्यादा हो"
            pool = (v.get("ready") or {}).get("all")
            if f.get("all") and pool:
                a = "सुबह 09:31 पर चुने जाएँगे, सभी %d शेयरों में से %d" % (len(pool), of)
        elif st in ("noready", "nodata"):
            a, b = "आज सौदा नहीं", "आज के लिए तैयार सूची नहीं बनी थी" if st == "noready" else "09:31 पर लाइव डेटा पूरा नहीं था"
        else:
            a, b = "दिशा: CALL %d, PUT %d" % (sp[0], sp[1]), "हर नाम में दिन का एक सौदा, सुनहरा वॉल्यूम = %g गुना से ऊपर" % big
        rows = [self.txt(a, 12, self.WHITE, True), self.txt(money_line(f.get("picks")), 12, self.NAME, True), self.txt(b, 11, self.MUTED)]   # B719
        miss = f.get("miss") or []
        if st in ("picked", "done") and not wait and len(real) < of:
            rows.append(self.txt("आज %d की जगह %d सौदे: बाकी शेयरों का ऑप्शन ख़रीदने लायक नहीं मिला" % (of, len(real)), 11, self.GOLD, True))
        for n, why in miss[:4]:
            rows.append(self.txt("%s नहीं लिया, अगला नाम देखा: %s" % (n, why), 11, self.MUTED))
        if len(miss) > 4:
            rows.append(self.txt("और %d नाम भी नहीं लिए: %s" % (len(miss) - 4, ", ".join(n for n, _w in miss[4:12])), 11, self.MUTED))
        if f.get("left"):
            rows.append(self.txt("वॉल्यूम ज़्यादा था पर नहीं लिए: " + ", ".join("%s (%s)" % (n, why) for n, _x, why in f["left"][:4]), 11, self.MUTED))
        out.append(self.box(rows))
        two = [t for t in f.get("picks") or [] if t.get("two")]
        if two:
            out.append(self.fold("m5_two", "स्टॉप के बाद दूसरा सौदा: %d, सिर्फ़ रिकॉर्ड" % len(two), [self.pick(t) for t in two]))
        n = len([t for t in first(v) if t.get("id")])
        if big_too:
            out.append(self.fold("m9_big", "%g गुना वाला नियम, अलग हिसाब: आज %s" % (big, "%d सौदे" % n if v.get("st") != "wait" else "09:31 पर"), self.chosen(v, ask_close)))
        if f.get("err"):
            out.append(self.txt("रोज़ के %d वाले हिस्से में गड़बड़: %s" % (of, str(f["err"])[:60]), 10, self.RED))
        return out

    def stricts(self, v, ask_close=None, old=True):
        """B723 (owner 30 Dec "जैसा मार्केट हो"): the 09:31 shares that pass both conditions, 0 to 5; its count beside the comparisons; the old way (always five, a paper book of its own) folded - or, old=False, on its own row of Home."""
        k, f = strict(v), five(v)
        real = [t for t in k.get("picks") or [] if t.get("id")]
        done = k.get("st") in ("picked", "none", "done")
        out = [self.head("09:31 वाले शेयर" + (": आज %d" % len(real) if done else ""), "0 से %d, जैसा बाज़ार हो" % (k.get("of") or 5))]
        out += [self.pick(t, ask_close, k.get("vol_x") or 3) for t in real]
        a, b, why = strict_words(k)
        rows = [self.txt(a, 12, self.WHITE, True)] + ([self.txt(money_line(k.get("picks")), 12, self.NAME, True)] if real else []) + ([self.txt(b, 11, self.MUTED)] if b else [])
        rows += [self.txt(x, 11, self.GOLD) for x in why[:6]]
        if len(why) > 6:
            rows.append(self.txt("और %d शेयर भी नहीं लिए" % (len(why) - 6), 11, self.MUTED))
        out.append(self.box(rows))
        w, s = (38, 38, 66, 66), k.get("sum") or {}
        rows = [self.cells([self.txt("कुल, %s से" % short_day(k["since"]) if k.get("since") else "कुल", 11, self.MUTED)] + [self.txt(x, 11, self.MUTED) for x in ("सौदे", "जीत", "औसत", "नेट")], w)]
        for name, d, main in (("यह नियम", s.get("m"), True), ("हेज जोड़ी के साथ", s.get("hedge"), False), ("हर सौदे में ₹%s" % format(int(k.get("eq_rs") or 15000), ","), s.get("eq"), False), ("पुराना तरीका, रोज़ 5", k.get("old"), False)):
            d = d or {}
            n = d.get("n") or 0
            rows.append(self.cells([self.txt(name, 12, self.WHITE if main else self.GOLD, main), self.txt(n or "–", 12, self.WHITE, main), self.txt("%d%%" % round(100.0 * (d.get("w") or 0) / n) if n else "–", 12, self.WHITE, main),
                                    self.txt(rs(d.get("avg")) if n else "–", 12, self.sgn_col(d.get("avg")) if n else self.MUTED, main), self.txt(rs(d.get("sum")) if n else "–", 12, self.sgn_col(d.get("sum")) if n else self.MUTED, True)], w))
        rows.append(self.txt("सुनहरी लाइनें तुलना के लिए, इस नियम के सौदे नहीं", 10, self.MUTED))
        out.append(self.box(rows))
        two = [t for t in k.get("picks") or [] if t.get("two")]
        if two:
            out.append(self.fold("k5_two", "स्टॉप के बाद दूसरा सौदा: %d, सिर्फ़ रिकॉर्ड" % len(two), [self.pick(t) for t in two]))
        d = f.get("today") or {}
        if old:   # B725: these ARE paper trades, in a book of their own - "record only" was wrong
            out.append(self.fold("k5_old", "रोज़ पक्के %d (पुराना तरीका), अलग पेपर हिसाब: आज %s" % (f.get("of") or 5, rs(d.get("net")) if d.get("n") else "–"), self.fives(v, None, False)))
        if k.get("err"):
            out.append(self.txt("09:31 वाले हिस्से में गड़बड़: %s" % str(k["err"])[:60], 10, self.RED))
        return out

    def paper_check(self, v):
        s, w = v.get("sum") or {}, (44, 44, 62, 52)
        rows = [self.cells([self.txt(" ", 11, self.MUTED)] + [self.txt(x, 11, self.MUTED) for x in ("सौदे", "जीत", "औसत", "खर्च")], w)]
        o = (v.get("both") or {}).get("a") or (v.get("both") or {}).get("o") or {}
        old = {"n": o.get("tn") or 0, "w": o.get("tw") or 0, "avg": round(o["tnet"] / float(o["tn"])) if o.get("tn") else None}
        f, k = five(v), strict(v)
        names = (("सुबह वाला नियम", s.get("m") or {}, True), ("पुराना बोट", old, False)) if not f else \
            (("रोज़ के %d" % (f.get("of") or 5), (f.get("sum") or {}).get("m") or {}, True), ("%g गुना वाला नियम" % (v.get("vol_x") or 3), s.get("m") or {}, True), ("पुराना बोट", old, False))
        if k:
            names = (("09:31, दोनों शर्त", (k.get("sum") or {}).get("m") or {}, True),) + names
        for name, d, bold in names:
            n = d.get("n") or 0
            rows.append(self.cells([self.txt(name, 12, self.WHITE if bold else self.MUTED, bold), self.txt(n, 12, self.WHITE, bold), self.txt("%d%%" % round(100.0 * d["w"] / n) if n and num(d.get("w")) else "–", 12, self.WHITE, bold),
                                    self.txt(rs(d.get("avg")) if n else "–", 12, self.sgn_col(d.get("avg")) if n else self.MUTED, bold), self.txt(rs(d.get("cost"), False) if n and num(d.get("cost")) else "–", 12, self.MUTED, bold)], w))
        d = ((f.get("sum") or {}) if f else s).get("two") or {}
        n = d.get("n") or 0
        rows.append(self.cells([self.txt("स्टॉप के बाद दूसरा (सिर्फ़ रिकॉर्ड)", 12, self.MUTED), self.txt(n, 12, self.WHITE), self.txt("%d%%" % round(100.0 * (d.get("w") or 0) / n) if n else "–", 12, self.WHITE),
                                self.txt(rs(d.get("avg")) if n else "–", 12, self.sgn_col(d.get("avg")) if n else self.MUTED), self.txt("–", 12, self.MUTED)], w))
        c = (k or f or v).get("check") or {}
        n, of = c.get("n") or 0, c.get("of") or 60
        rows.append(self.pair(self.txt("09:31, दोनों शर्त: पहली जाँच %d सौदों पर" % of if k else ("रोज़ के %d की पहली जाँच %d सौदों पर" % (f.get("of") or 5, of)) if f else "पहली जाँच %d सौदों पर" % of, 11, self.MUTED), self.txt("%d / %d" % (n, of), 12, self.WHITE, True)))
        rows.append(self.ft.ProgressBar(value=min(1.0, n / float(of)), height=6, color=self.GOLD, bgcolor=self.BORDER))
        if (v.get("check") or {}).get("paused"):
            rows.append(self.txt(("%g गुना वाला नियम: " % (v.get("vol_x") or 3) if f else "") + "पहली जाँच में औसत बहुत कमज़ोर रहा, इसलिए नए सौदे रुके हैं, रिकॉर्ड चालू है", 11, self.RED, True))
        return [self.head("पेपर जाँच का हाल"), self.box(rows)]

    # ---- the two bots side by side ----
    def both(self, v):
        """One table under the day's account: the old bot, the same trades the other way round, the ones its direction rule stopped, its trades with a 15% or 10% stop and sold after 5 minutes (all record only), the 09:31 version."""
        b, w, f = v.get("both") or {}, (28, 44, 58, 62), five(v)
        if not b.get("m"):
            return []
        if f:
            b = dict(b, f=f.get("today"), k5=(strict(v) or {}).get("today"))
        morning = (("रोज़ के %d (09:31)" % (f.get("of") or 5), "f", True), ("%g गुना वाला (09:31)" % (v.get("vol_x") or 3), "m", True)) if f else (("सुबह 09:31", "m", True),)
        if strict(v):
            morning = (("09:31, दोनों शर्त", "k5", True), ("रोज़ पक्के %d, पुराना तरीका" % (f.get("of") or 5), "f", False)) + morning[1:]
        rows = [self.cells([self.txt(" ", 11, self.MUTED)] + [self.txt(x, 11, self.MUTED) for x in ("सौदे", "जीत/हार", "आज नेट", "कुल नेट")], w)]
        lvl = (b.get("s") or {}).get("lvl") or 500
        loss = (b.get("s2") or {}).get("loss") or 1000
        day_lines = (("पुराने 4 नाम (रिकॉर्ड)", "z", True), ("₹%d पर रुकता तो" % lvl, "s", True), ("₹%d / −₹%s पर रुकना" % (lvl, format(int(loss), ",")), "s2", True), ("रोज़ पहले 2 सौदे", "f2", True), ("1-2-4, पहले फ़ायदे तक", "m4", True), ("1-3-6, पहले फ़ायदे तक", "m6", True), ("1-2-4, हर हार गिनकर", "n4", True))
        for name, k, bold in ((("मुख्य बोट", "a", True), ("1 लॉट पर होता तो", "o", True)) if b.get("a") else (("पुराना बोट", "o", True),)) + tuple(x for x in day_lines if b.get(x[1]) and (x[1] != "z" or b["z"].get("from"))) + (("उल्टा होता तो", "r", False), ("नियम ने रोके", "b", False), ("स्टॉप 15 / टारगेट 5", "w", False), ("स्टॉप 10 / टारगेट 5", "p", False), ("स्टॉप 10 / टारगेट 7", "q", False), ("3% पर चालू, 0.5% लौटे", "lk", False), ("5 मिनट पर निकलना", "x", False)) + morning:
            d = b.get(k) or {}
            n, tn, col = d.get("n") or 0, d.get("tn") or 0, self.WHITE if bold and k == ("a" if b.get("a") else "o") else self.GOLD   # B683: the day lines are records (gold), bold beside the bot
            label = self.txt(name, 12 if bold else 11, col, bold)
            if k in ("s", "s2", "f2", "m4", "m6", "n4"):   # B683: each line's worst day under its name
                label = self.ft.Column([label, self.txt("बुरा दिन %s" % (rs(d.get("worst")) if num(d.get("worst")) else "–"), 9, self.MUTED)], spacing=0)
            if k == "a":   # B709 (owner 29 Dec): the bot itself, with what its next trade takes
                label = self.ft.Column([label, self.txt(step_words(b.get("l136")), 9, self.MUTED)], spacing=0)
            if k in LATE_LINES and not n and not tn and num(v.get("at")) and v["at"] < LATE_FROM:   # a line that has not begun shows its first day, never a 0 that reads like a result
                rows.append(self.cells([self.txt(name, 12 if bold else 11, col, bold)] + [self.txt(x, 11, self.MUTED) for x in ("–", "–", "–", LATE_TEXT)], w))
                continue
            rows.append(self.cells([label, self.txt(n, 12, self.WHITE, bold), self.txt("%d/%d" % (d.get("w") or 0, d.get("l") or 0), 12, self.WHITE, bold),
                                    self.txt(rs(d.get("net")) if n else "–", 12, self.sgn_col(d.get("net")) if n and num(d.get("net")) else self.MUTED, bold),
                                    self.txt(rs(d.get("tnet")) if tn else "–", 12, self.sgn_col(d.get("tnet")) if tn and num(d.get("tnet")) else self.MUTED, bold)], w))
        if b.get("a"):
            rows.append(self.txt("मुख्य बोट: 29/12 से हार पर 3, फिर 6 लॉट; जीत या तीसरी हार पर फिर 1 • 1 लॉट पर होता तो: वही सौदे, नीचे की हर लाइन भी 1 लॉट पर", 10, self.MUTED))
        rows.append(self.txt("सुनहरी लाइनें सिर्फ़ रिकॉर्ड। उल्टा: वही सौदे दूसरी तरफ़, स्टॉप 5% टारगेट 5%", 10, self.MUTED))
        if b.get("s"):   # B683 (owner 24 Dec "हाँ, डाल दो"; the other three lines: tests the owner asked for, record only)
            at, at2 = (b["s"] or {}).get("at"), (b.get("s2") or {}).get("at")
            hm = lambda t: "%02d:%02d" % (((int(t) + 19800) % 86400) // 3600, ((int(t) + 19800) % 3600) // 60)
            rows.append(self.txt("₹%d पर रुकता तो: पुराने बोट के वही सौदे; दिन का बंद फ़ायदा ₹%d होते ही आगे के नए सौदे नहीं (उस समय खुले सौदे असली नतीजे से)%s" % (
                lvl, lvl, (", आज %s पर रुकता" % hm(at)) if num(at) else ""), 10, self.MUTED))
            rows.append(self.txt("₹%d / −₹%s: वही, घाटा ₹%s होने पर भी रुकना%s • पहले 2 सौदे: रोज़ के सिर्फ़ पहले दो • 1-2-4 / 1-3-6 लॉट: घाटे पर अगले सौदे में लॉट बढ़ाना, पहले फ़ायदे या लगातार तीसरे घाटे पर दिन बंद" % (
                lvl, format(int(loss), ","), format(int(loss), ","), (", आज %s पर रुकता" % hm(at2)) if num(at2) else ""), 10, self.MUTED))
            rows.append(self.txt("ये पाँच लाइनें सिर्फ़ रिकॉर्ड, गिनती 28/12 से, नियम 1-2 जनवरी तक तय; बोट पूरे दिन चलता है", 10, self.MUTED))
        rows.append(self.txt("15/5, 10/5 और 10/7: वही सौदे, वही दिशा, चौड़े स्टॉप के साथ दिन के अंत तक", 10, self.MUTED))
        rows.append(self.txt("5 मिनट पर निकलना: वही सौदे, स्टॉप 7%, टारगेट नहीं", 10, self.MUTED))
        rows.append(self.txt("3% पर चालू: वही सौदे, स्टॉप 7% टारगेट 5%; भाव एक बार 3% ऊपर गया तो सबसे ऊँचे से 0.5% लौटते ही निकलना (उसी देखे भाव पर)", 10, self.MUTED))
        late = {}   # the younger lines count from their own first day
        for k, name in (("p", "10/5"), ("q", "10/7"), ("lk", "3% चालू"), ("x", "5 मिनट"), ("z", "पुराने 4 नाम"), ("n4", "1-2-4 हर हार")):
            f = str((b.get(k) or {}).get("from") or "")
            if len(f) == 10:
                late.setdefault("%d/%d" % (int(f[8:10]), int(f[5:7])), []).append(name)
        if len(str(b.get("since") or "")) == 10 and b.get("era"):   # B712: which lines are older than the rest
            late.setdefault("%d/%d" % (int(b["since"][8:10]), int(b["since"][5:7])), []).insert(0, "मुख्य बोट, 1 लॉट, उल्टा, नियम ने रोके, 15/5")
        for d, names in late.items():
            rows.append(self.txt("कुल की गिनती %s से: %s" % (d, ", ".join(names)), 10, self.MUTED))
        rows.append(self.txt("नियम ने रोके: एक दिशा में 2 खुले थे, इसलिए छूटे (स्टॉप 7% टारगेट 5%)", 10, self.MUTED))
        return [self.head("दोनों बोट, अलग-अलग", "पेपर • खर्च काटकर"), self.box(rows)] + self.eras(b) + self.past(w)

    def eras(self, b):
        """B712: the finished stretches of the main bot, each under one rule - when a rule changes, Home's totals start again and the old ones stay here."""
        rows = []
        for e in reversed(b.get("eras") or []):
            m, v = str(e.get("m") or ""), e.get("v") or {}
            a, o = v.get("a") or [0, 0, 0], v.get("o") or [0, 0, 0]
            rows.append(self.pair(self.txt("%s से %s तक • %s • %s" % (short_day(e.get("from")), short_day(e.get("to")), "रात के 5 नाम" if m[:1] == "5" else "पुराने 4 नाम",
                                           {"o": "1-3-6, एक समय एक", "a": "1-3-6, हर हार", "-": "1 लॉट"}.get(m[1:], "")), 11, self.WHITE),
                                  self.txt("%s (%d)" % (rs(a[2]), a[0]), 12, self.sgn_col(a[2]), True)))
            rows.append(self.txt("1 लॉट पर %s • जीते %d, हारे %d" % (rs(o[2]), o[1], o[0] - o[1]), 10, self.MUTED))
        return [self.head("नियम बदलने से पहले के हिस्से", "मुख्य बोट"), self.box(rows)] if rows else []

    def past(self, w):
        """B691: the past of the same lines (11-24 Dec), a separate small table under the live one - never mixed into its totals."""
        rows = [self.cells([self.txt(" ", 11, self.MUTED)] + [self.txt(x, 11, self.MUTED) for x in ("सौदे", "जीत/हार", "कुल नेट", "बुरा दिन")], w)]
        for name, n, won, lost, net, worst, est in PAST:
            col = self.WHITE if n == 246 and not est else self.GOLD
            rows.append(self.cells([self.txt(name + (" *" if est else ""), 11, col), self.txt(n, 11, self.WHITE), self.txt("%d/%d" % (won, lost), 11, self.WHITE),
                                    self.txt(rs(net), 11, self.sgn_col(net), True), self.txt(rs(worst), 11, self.sgn_col(worst))], w))
        for t in ("नियम ने रोके, रोज़ के 5 और 3 गुना वाला: पीछे का डेटा नहीं (रुके सौदे 24 दिसं से लिखे जाते हैं; उन शेयरों के ऑप्शन के पुराने असली भाव नहीं)",
                  "पुराने बोट के वही सौदे, खर्च काटकर; ऊपर की गिनती में नहीं जुड़ते • * भाव के रास्ते से अनुमान, खुला रहा तो आख़िरी भाव • 5 मिनट: 192 सौदों का रास्ता मिला",
                  "1-2-4 / 1-3-6: इन 10 दिन में लगातार 3 घाटे वाला दिन नहीं आया; आता तो उस दिन करीब ₹5,800 / ₹8,300 जाते"):
            rows.append(self.txt(t, 10, self.MUTED))
        return [self.fold("past_lines", "पीछे का हिसाब • %s" % PAST_DAYS, [self.box(rows)], True)]

    # ---- hedge record ----
    def hedge_title(self, v):
        both = [t for t in v.get("picks") or [] if t.get("id") and num(t.get("net")) and num((t.get("h") or {}).get("net"))]
        if not both:
            return "हेज का रिकॉर्ड"
        return "हेज का रिकॉर्ड   ख़रीद %s   हेज %s" % (rs(sum(t["net"] for t in both)), rs(sum(t["h"]["net"] for t in both)))

    def hedge(self, v):
        ft, w = self.ft, (100, 100)
        out = [ft.Row([ft.Container(content=self.txt("सिर्फ़ रिकॉर्ड, सौदा नहीं", 11, self.GOLD, True), padding=ft.padding.symmetric(horizontal=10, vertical=2), border_radius=10, border=ft.border.all(1, self.BORDER))],
                      alignment=ft.MainAxisAlignment.END)]
        line = lambda name, a, b, ca=None, cb=None, bold=False: self.cells([self.txt(name, 11, self.MUTED), self.txt(a, 12, ca or self.WHITE, bold), self.txt(b, 12, cb or self.WHITE, bold)], w)
        shown = 0
        for t in v.get("picks") or []:
            h = t.get("h") or {}
            if not t.get("id"):
                continue
            shown += 1
            end = lambda d: px(d.get("out") if num(d.get("out")) else d.get("px"))
            got = num(h.get("in"))
            rows = [self.cells([ft.Row([self.txt(t.get("n", ""), 13, self.NAME, True), self.badge(t.get("s"))], spacing=6), self.txt("सिर्फ़ ख़रीद", 11, self.WHITE, True), self.txt("हेज के साथ", 11, self.WHITE, True)], w),
                    ft.Divider(height=1, color=self.BORDER),
                    line("ख़रीदा", "₹%s → %s" % (px(t.get("in")), end(t)), "₹%s → %s" % (px(t.get("in")), end(t))),
                    line("बेचा (दूर वाला)", "नहीं", "₹%s → %s" % (px(h.get("in")), end(h)) if got else "भाव नहीं मिला"),
                    line("नेट, खर्च काटकर", rs(t.get("net")), rs(h.get("net")) if got else "–", self.sgn_col(t.get("net")), self.sgn_col(h.get("net")) if got else self.MUTED, True),
                    line("दिन का सबसे बड़ा घाटा", rs(t.get("low")) if t.get("low") else "₹0", (rs(h.get("low")) if h.get("low") else "₹0") if got else "–"),
                    line("लगने वाला पैसा, करीब", rs(t.get("money"), False), rs(h.get("money"), False) if got else "–")]
            out.append(self.box(rows))
        if not shown:
            out.append(self.txt("09:31 पर नाम चुने जाते ही यहाँ दोनों का हिसाब साथ-साथ दिखेगा", 11, self.MUTED))
        s = v.get("sum") or {}
        a, b = s.get("buy") or {}, s.get("hedge") or {}
        na, nb = a.get("n") or 0, b.get("n") or 0
        pct = lambda d, n: "%d%%" % round(100.0 * (d.get("w") or 0) / n) if n else "–"
        out += [self.txt("अब तक का मुक़ाबला", 13, self.ORANGE, True),
                self.box([line(" ", "सिर्फ़ ख़रीद", "हेज के साथ", bold=True), line("सौदे", na, nb), line("जीत", pct(a, na), pct(b, nb)),
                          line("हर सौदे का औसत", rs(a.get("avg")) if na else "–", rs(b.get("avg")) if nb else "–", self.sgn_col(a.get("avg")) if na else None, self.sgn_col(b.get("avg")) if nb else None),
                          line("सबसे बुरा दिन", rs(a.get("worst")) if na else "–", rs(b.get("worst")) if nb else "–")]),
                self.txt("ख़रीद असली बिक्री वाले भाव पर, बिक्री असली ख़रीद वाले भाव पर। लगने वाला पैसा अंदाज़ा है, ब्रोकर का मार्जिन अलग हो सकता है।", 10, self.MUTED)]
        return out

    # ---- tomorrow's ready list ----
    def ready(self, v, today, ask_skip):
        r = v.get("ready")
        if not r:
            return [self.txt("सूची शाम 7 बजे के बाद बनती है", 11, self.MUTED)]
        ft, n, skip = self.ft, list(r.get("n") or [36, 0, 0]), set(r.get("skip") or [])
        f = five(v) or {}
        pool = [k for k in r.get("all") or []] if f.get("all") else []      # B688: the five a day come from every share with clean data
        cell = lambda a, b: ft.Column([self.txt(a, 16, self.WHITE, True), self.txt(b, 10, self.MUTED)], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
        out = [self.txt("%s के लिए • डेटा: %s के बंद तक" % (day_words(r.get("for"), today), day_words(r.get("data"), None)), 11, self.MUTED),
               self.box([ft.Row([cell(n[0], "कुल शेयर"), self.txt("›", 14, self.MUTED), cell(n[1], "डेटा साफ़"), self.txt("›", 14, self.MUTED), cell(len(pool), "इनमें से चुनाव") if pool else cell(n[2], "ऑप्शन ठीक"), self.txt("›", 14, self.MUTED), cell(five(v).get("of") or 5 if five(v) and not strict(v) else "0-5", "सुबह 09:31 पर")],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN)]),
               self.head("सबसे ज़्यादा चलने वाले %d" % len(r.get("top") or []), "नज़र रखें, दिशा सुबह")]
        small = lambda a, b: ft.Container(content=ft.Column([self.txt(a, 10, self.MUTED), self.txt(b, 12, self.WHITE, True)], spacing=0), expand=True)
        for i, t in enumerate(r.get("top") or [], 1):
            gone = t["n"] in skip
            row = ft.Row([ft.Container(content=self.txt("%d. %s" % (i, t["n"]), 14, self.MUTED if gone else self.NAME, True), expand=True),
                          ft.Container(content=self.txt("हटाया" if gone else "नज़र", 11, self.RED if gone else self.GOLD, True), padding=ft.padding.symmetric(horizontal=12, vertical=1), border_radius=10, border=ft.border.all(1, self.BORDER))])
            b = self.box([row, ft.Row([small("दिन का दायरा", "%.1f%%" % t["rng"] if num(t.get("rng")) else "–"), small("15 मिनट चाल", "%.2f%%" % t["m15"] if num(t.get("m15")) else "–"),
                                       small("1 लॉट करीब", rs(t.get("cost"), False)), small("डेटा, ऑप्शन", "✓ ✓")], spacing=2)])
            b.on_click = lambda e, k=t["n"], g=gone: ask_skip(k, not g)
            out.append(b)
        top = [t["n"] for t in r.get("top") or []]
        ok = [k for k in pool if k not in top] if pool else r.get("ok") or []
        chips = [ft.Container(content=self.txt(k + (" ✕" if k in skip else ""), 11, self.RED if k in skip else self.NAME, True), padding=ft.padding.symmetric(horizontal=8, vertical=3), border_radius=8,
                              border=ft.border.all(1, self.BORDER), on_click=lambda e, k=k: ask_skip(k, k not in skip)) for k in ok]
        out.append(self.fold("m9_rest", ("बाकी %d शेयर, ये भी चुने जा सकते हैं" if pool else "बाकी %d तैयार शेयर") % len(ok), [ft.Row(chips, wrap=True, spacing=4, run_spacing=4)]))
        out.append(self.txt("सुबह 09:31 पर कौन चुना जाएगा", 13, self.ORANGE, True))
        big = v.get("vol_x") or 3
        rules = ("पहले 16 मिनट का वॉल्यूम आम दिन से %g गुना से ज़्यादा" % big, "खुलने से भाव ऊपर तो CALL, नीचे तो PUT", "सबसे बड़ी चाल वाले पहले, ज़्यादा से ज़्यादा 5, एक तरफ़ 3", "ऑप्शन में ख़रीद-बिक्री का फ़र्क़ 1% तक")
        if five(v):
            rules = ("पहले 16 मिनट का वॉल्यूम आम दिन के मुक़ाबले सबसे ज़्यादा, रोज़ पक्के %d" % (five(v).get("of") or 5), rules[1], rules[3] + ", नहीं तो अगला नाम", "%g गुना से ऊपर वाला नियम साथ में, हिसाब अलग (एक तरफ़ 3 तक)" % big)
        if pool:
            g = f.get("gaps") or [1, 2]
            rules = ("सभी %d शेयरों में से, पहले 16 मिनट का वॉल्यूम आम दिन के मुक़ाबले सबसे ज़्यादा, रोज़ %d" % (len(pool), f.get("of") or 5), rules[1],
                     "ऑप्शन का असली भाव 09:31 पर: 1 लॉट %s तक" % rs(f.get("lot_max") or 40000, False), "ख़रीद-बिक्री का फ़र्क़ पहले %g%% तक, 2 मिनट में न मिले तो %g%% तक, नहीं तो अगला नाम" % tuple(g), rules[3])
        k = strict(v)
        if k:
            rules = ("पहले 16 मिनट का वॉल्यूम आम दिन से %g गुना से ज़्यादा, सबसे ज़्यादा वाले पहले, 0 से %d" % (k.get("vol_x") or 3, k.get("of") or 5), rules[1],
                     "ऑप्शन ₹%g या उससे महँगा, 1 लॉट %s तक" % (k.get("prem") or 80, rs(k.get("lot_max") or 40000, False)), "ख़रीद-बिक्री का फ़र्क़ पहले %g%% तक, 2 मिनट में न मिले तो %g%% तक" % tuple(k.get("gaps") or (1, 2)),
                     "रोज़ पक्के %d (पुराना तरीका) साथ में, अपने अलग पेपर हिसाब में" % (f.get("of") or 5))
        for i, s in enumerate(rules, 1):
            out.append(self.txt("%d.  %s" % (i, s), 12, self.WHITE))
        bad = {}
        for k, why in r.get("out") or []:
            bad.setdefault(why, []).append(k)
        if bad:
            out.append(self.txt("शाम के निशान, सिर्फ़ %g गुना वाले नियम के लिए" % big if pool else "क्यों बाहर रहे", 13, self.ORANGE, True))
            for why, ks in sorted(bad.items(), key=lambda x: -len(x[1])):
                out.append(self.ctxt([(why + ": ", self.WHITE), (", ".join(ks), self.MUTED)], 11, False))
        c = v.get("card")
        if c:
            out.append(self.txt("सूची का सच्चा रिपोर्ट-कार्ड (%d दिन): ऊपर के 5 दिन में %.1f%% चले, बाकी तैयार शेयर %.1f%%" % tuple(c), 11, self.GOLD))
        out.append(self.box([self.txt("कोई नाम हटाना हो तो उस पर दबाएँ", 12, self.WHITE, True)]))
        return out

    # ---- B712 (owner 29 Dec "तीनों बनाओ", picture home-clean-wireframe): the clean Home, and everything else on the Reports page ----
    def no(self, n):
        ft = self.ft
        return ft.Container(content=ft.Text(str(n), size=11, weight=ft.FontWeight.BOLD, color=self.BG, no_wrap=True), bgcolor=self.ORANGE, padding=ft.padding.symmetric(horizontal=6, vertical=0), border_radius=9)

    def numbered(self, n, title, right=""):
        ft = self.ft
        t = self.txt(right, 10, self.MUTED)
        return ft.Row([self.no(n), self.txt(title, 15, self.ORANGE, True), ft.Container(expand=True), t], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def line(self, n, title, value, col, on_click, opened=None):
        """One thing of Home in one line; a tap opens it."""
        ft = self.ft
        end = fold_mark.mark(ft, opened, self.GOLD, 24)
        t = self.txt(title, 13, self.WHITE, True)
        return ft.Container(content=ft.Row([self.no(n), ft.Container(content=t, expand=True), self.txt(value, 13, col, True), end], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                            bgcolor=self.PANEL2, padding=ft.padding.symmetric(horizontal=8, vertical=6), border_radius=8, border=ft.border.all(1, self.BORDER), on_click=on_click)

    def names5(self, n5, today):
        """The names the main bot trades today, chosen last evening; without a list the old four, and why. In the evening the next day's names under them."""
        ft, names, five_ = self.ft, list(n5.get("names") or []), bool(n5.get("five"))
        out = [self.numbered(2, "आज के %d नाम" % len(names), "रात में चुने • मुख्य बोट इन्हीं में" if five_ else "पुराने नाम")]
        res, tiles = n5.get("res") or {}, []
        for n in names:
            k, op, net = (list(res.get(n) or []) + [0, 0, 0])[:3]
            nm = ft.Text(str(n), size=11 if len(str(n)) < 8 else 9, weight=ft.FontWeight.BOLD, color=self.NAME, no_wrap=True)
            tiles.append(ft.Container(content=ft.Column([nm, self.txt("सौदे %s" % (k or "–"), 10, self.LIVE if op else self.MUTED), self.txt(rs(net) if k > op else "चल रहा" if op else "–", 11, self.sgn_col(net) if k > op else self.MUTED, True)],
                                                       spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER), bgcolor=self.PANEL2, padding=ft.padding.symmetric(horizontal=1, vertical=3), border_radius=8,
                                      border=ft.border.all(1, self.BORDER), expand=True))
        out.append(ft.Row(tiles, spacing=4))
        return out + self.names5_notes(n5, today)

    def names5_notes(self, n5, today):
        """B737: what the day's list still has to say beside the names: why it is the old four or short, trades in other names, the next day's names."""
        names, five_, res, out = list(n5.get("names") or []), bool(n5.get("five")), n5.get("res") or {}, []
        if not five_ and n5.get("why"):
            out.append(self.txt("%s, इसलिए बोट पुराने %d नामों में ही सौदा लेता है" % (n5["why"], len(names)), 11, self.GOLD, True))
        if five_ and len(names) < 5:
            out.append(self.txt("शाम की छन्नी में %d ही नाम पास हुए, बोट इन्हीं में सौदा लेता है" % len(names), 11, self.GOLD, True))
        if n5.get("other"):
            out.append(self.txt("आज के बाकी सौदे: " + ", ".join("%s %s" % (n, rs((res.get(n) or [0, 0, 0])[2])) for n in n5["other"]), 10, self.MUTED))
        x = n5.get("next") or {}
        if x.get("for"):
            out.append(self.ctxt([("%s के लिए: " % day_words(x["for"], today), self.MUTED), (" • ".join(x["names"]), self.NAME)], 12, True) if x.get("names") else
                       self.txt("%s के लिए 5 नाम नहीं बने (%s): उस दिन पुराने 4 नाम" % (day_words(x["for"], today), x.get("why") or "–"), 11, self.GOLD, True))
        return out

    def bots(self, v, go_report=None):
        """The main bot and the few lines the owner still decides on, all counted from the same day and only over closed trades."""
        b, w = v.get("both") or {}, (38, 66, 76)
        era, new = b.get("era") or {}, isinstance(b.get("era"), dict)
        out = [self.numbered(3, "बोट का हिसाब", ("सब %s से" % short_day(era.get("from")) if new else "") + " • सिर्फ़ कटे सौदे" if new else "पेपर • खर्च काटकर")]
        rows = [self.cells([self.txt(" ", 11, self.MUTED)] + [self.txt(x, 11, self.MUTED) for x in ("सौदे", "आज", "कुल")], w)]
        lvl, loss = (b.get("s2") or {}).get("lvl") or 500, (b.get("s2") or {}).get("loss") or 1000
        names = (("मुख्य बोट", "a"), ("हमेशा 1 लॉट पर", "o"), ("पुराने 4 नाम", "z"), ("₹%d / -₹%s पर रुकना" % (lvl, format(int(loss), ",")), "s2"), ("रोज़ पहले 2 सौदे", "f2"), ("उल्टा होता तो", "r"), ("3% पर चालू, 0.5% लौटे", "lk"))
        for name, k in names:
            d = b.get(k)
            if not isinstance(d, dict) or (k == "z" and not d.get("from")):
                continue
            e = era.get(k) if new and isinstance(era.get(k), dict) else {"n": (d.get("n") or 0) - (d.get("open") or 0), "net": d.get("net"), "tn": d.get("tn"), "tnet": d.get("tnet")}
            main, n, tn = k == "a", e.get("n") or 0, e.get("tn") or 0
            label = self.txt(name, 12, self.WHITE if main else self.GOLD, main)
            if main:
                label = self.ft.Column([label, self.txt(step_words(b.get("l136")), 10, self.MUTED)], spacing=0)
            rows.append(self.cells([label, self.txt(tn or "–", 12, self.WHITE, main), self.txt(rs(e.get("net")) if n else "–", 12, self.sgn_col(e.get("net")) if n and num(e.get("net")) else self.MUTED, main),
                                    self.txt(rs(e.get("tnet")) if tn else "–", 12, self.sgn_col(e.get("tnet")) if tn and num(e.get("tnet")) else self.MUTED, True)], w))
        last = (b.get("eras") or [None])[-1]
        if last:
            a = (last.get("v") or {}).get("a") or [0, 0, 0]
            rows.append(self.txt("पुराना नियम (%s से): मुख्य बोट %s, %d सौदे" % (short_day(last.get("from")), rs(a[2]), a[0]), 10, self.MUTED))
        rows.append(self.txt("सुनहरी लाइनें सिर्फ़ रिकॉर्ड, सौदा नहीं", 10, self.MUTED))
        go = self.ft.Container(content=self.pair(self.txt("पीछे का हिसाब और बाकी रिकॉर्ड: रिपोर्ट पेज", 12, self.GOLD, True), self.txt("›", 13, self.GOLD, True)), on_click=go_report)
        return out + [self.box(rows + [go])]

    def home(self, v, today, act):
        """2 today's names, 3 the bot's account, 4 the 09:31 record in one line. act: go_report(e), ask_close(id, name), n5 (the server's block of the five names), opened(key), flip(key)."""
        ft, f = self.ft, five(v)
        n5, opened, flip = act.get("n5"), act.get("opened") or (lambda k: False), act.get("flip") or (lambda k: None)
        out = [self.ft.Container(content=ft.Column(self.names5(n5, today), spacing=3))] if isinstance(n5, dict) else []
        if (v.get("both") or {}).get("m"):
            out += self.bots(v, act.get("go_report"))
        k = strict(v)
        t = k.get("today") if k else f.get("today") if f else (v.get("both") or {}).get("m")
        n, net = (t or {}).get("n") or 0, (t or {}).get("net")
        on_ = bool(opened("five931"))
        none = "–" if not k else "आज 0 सौदे" if k.get("st") in ("picked", "none", "done", "noready", "nodata") else "09:31 पर"
        out.append(self.line(4, "09:31 वाले शेयर, पेपर" if k else "रोज़ के %d शेयर (09:31), रिकॉर्ड" % (f.get("of") or 5) if f else "सुबह 09:31 वाला, रिकॉर्ड", rs(net) if n else none, self.sgn_col(net) if n and num(net) else self.MUTED, lambda e: flip("five931"), on_))
        if on_:
            out += self.stricts(v, act.get("ask_close")) if k else self.fives(v, act.get("ask_close"), False) if f else self.chosen(v, act.get("ask_close"))
        if v.get("err"):
            out.append(self.txt("सुबह वाले हिस्से में गड़बड़: " + str(v["err"])[:60], 10, self.RED))
        return ft.Column(out, spacing=5)

    def watch_line(self, v, act):
        """6 (7 with the one-way card): the market in one line; a tap opens the Watchlist."""
        parts = [("बाज़ार  ", self.WHITE)]
        for n, p in (v.get("idx") or [])[:2]:
            parts += [(n + " ", self.NAME), (("▲%.1f%%" % p if p >= 0 else "▼%.1f%%" % -p) if num(p) else "–", self.sgn_col(p) if num(p) else self.MUTED), ("  ", self.MUTED)]
        ft = self.ft
        return ft.Container(content=ft.Row([self.no(act.get("no") or 6), ft.Container(content=self.ctxt(parts, 12, True), expand=True), self.txt("वॉचलिस्ट ›", 12, self.GOLD, True)], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                            bgcolor=self.PANEL2, padding=ft.padding.symmetric(horizontal=8, vertical=6), border_radius=8, border=ft.border.all(1, self.BORDER), on_click=act["go_watch"])

    def records(self, v, today, act):
        """Reports page: every line that left Home, still counted by the server as before. act: ask_skip(name, on), ask_close(id, name)."""
        ft, f = self.ft, five(v)
        out = self.both(v)
        if f:
            n = len([t for t in first(v) if t.get("id")])
            big = v.get("vol_x") or 3
            out.append(self.fold("m9_big", "%g गुना वाला नियम, अलग हिसाब: आज %s" % (big, "%d सौदे" % n if v.get("st") != "wait" else "09:31 पर"), self.chosen(v, act.get("ask_close"))))
        else:
            out += self.chosen(v, act.get("ask_close"))
        hv = dict(v, picks=f.get("picks") or [], sum=f.get("sum") or {}) if f else v      # the hedge record of the five; the 3-times rule's own is in the report
        k = strict(v)
        if k:
            old, hv = hv, dict(v, picks=k.get("picks") or [], sum=k.get("sum") or {})
        out.append(self.fold("m9_hedge", self.hedge_title(hv), self.hedge(hv), True))
        if k:
            out.append(self.fold("m5_hedge", "पुराना तरीका, रोज़ पक्के %d: %s" % (f.get("of") or 5, self.hedge_title(old)), self.hedge(old)))
        out += self.paper_check(v)
        d = (v.get("ready") or {}).get("for")
        title = "आज की तैयार सूची (कल की शाम 7 बजे के बाद)" if d == today else "अगले दिन की तैयार सूची" if d and d > today else "कल की तैयार सूची (शाम 7 बजे के बाद)"
        out.append(self.fold("m9_ready", title, self.ready(v, today, act["ask_skip"])))
        return ft.Column(out, spacing=4)

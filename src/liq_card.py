"""B732 (owner 31 Dec 12:26 "डैशबोर्ड पर वार्निंग ... इस अकाउंट में इतना पैसा ट्रांसफ़र करें", 12:35 "ये कैप्शन थोड़ा नीचे रहेगा और जो सौदा खुला हुआ है वो सबसे ऊपर रहेगा"; picture
crypto-liq-warning-home-2026-12-31): the crypto accounts against liquidation. One quiet line while every account has its money; a box with "इस खाते में $X डालें" when one is short.
It always stands under the open trades. Words and layout only: every figure comes ready from the server (rules_book.fund_block); nothing here moves money."""
import fold_mark

COIN = {"GOLD": "सोना", "SILVER": "चाँदी"}
SIDE = {"L": "LONG", "S": "SHORT"}
STEPS = (5, 10, 15, 20, 25, 30, 35)
OLD_S = 420


def data(v):
    f = (v or {}).get("fund")
    return f if isinstance(f, dict) and isinstance(f.get("rows"), list) and f["rows"] else None


def name(r):
    return "%s %s" % (COIN.get(r["c"], r["c"]), SIDE.get(r["s"], r["s"]))


def px(x):
    if not isinstance(x, (int, float)):
        return "–"
    return format(round(x), ",d") if x >= 10000 else "%.2f" % x if x >= 1 else "%.4f" % x


def pick(f):
    """(Demo accounts, Demo accounts that are short, paper sides worth a line on Home). An old paper ladder runs close to liquidation by its own leverage, so it speaks only at the last step."""
    demo = [r for r in f["rows"] if r["b"] == "demo"]
    return demo, [r for r in demo if r["lv"]], [r for r in f["rows"] if r["b"] != "demo" and r["lv"] >= (3 if r["b"] == "old" else 1)]


def title(demo, short, low):
    """B740: the top line counts every account that is short, paper too. Before, it looked at the Demo accounts alone and said "सब में पैसा पूरा" over a paper side that was $17 short."""
    if short:
        return "%d में पैसा कम" % len(short) if not low else "Demo के %d और पेपर के %d में पैसा कम" % (len(short), len(low))
    if low:
        return ("Demo में पूरा, पेपर के %d में कम" if demo else "पेपर के %d में पैसा कम") % len(low)
    return "सब में पैसा पूरा" if demo else "सिर्फ़ पेपर"


def sig(v, opened, coin):
    f = data(v)
    if not f:
        return None
    now = v.get("at") or 0
    keep = [{k: x for k, x in r.items() if k not in ("at", "px")} for r in f["rows"]]
    return [keep if opened else [keep[i] for i, r in enumerate(f["rows"]) if r["b"] == "demo" or r["lv"]], opened, coin if opened else None, f.get("tab") if opened else None,
            [int((now - r["at"]) / 60) for r in f["rows"] if r.get("at") and now - r["at"] > OLD_S][:1]]


class Card:
    """p: v3_morning_page.Page. act: opened() , flip(), coin() , choose(coin)."""

    def __init__(self, p, act):
        self.p, self.ft, self.a = p, p.ft, act

    def cell(self, cap, val, col):
        p, ft = self.p, self.ft
        return ft.Container(content=ft.Column([p.txt(cap, 10, p.MUTED), p.txt(val, 15, col, True)], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER), expand=1, padding=ft.padding.symmetric(horizontal=2, vertical=3), border=ft.border.all(1, p.BORDER), border_radius=8)

    def bar(self, r, col):
        """How far the price is against the trade, how far the money lasts, and the stop at the right end."""
        ft, p, st = self.ft, self.p, max(1.0, float(r["stop"]))
        a = max(0, min(100, int(round(100 * r["now"] / st))))
        b = max(a, min(100, int(round(100 * r["cover"] / st))))
        part = lambda w, bg: ft.Container(expand=w, height=9, bgcolor=bg)
        return ft.Column([ft.Container(content=ft.Row([part(w, bg) for w, bg in ((a, col), (b - a, p.MUTED), (100 - b, p.PANEL2)) if w], spacing=0), border=ft.border.all(1, p.BORDER)),
                          p.pair(p.txt("अभी %.1f%% उल्टा • पैसा %.1f%% तक" % (r["now"], r["cover"]), 11, p.NAME, True), p.txt("स्टॉप %g%%" % r["stop"], 11, p.MUTED))], spacing=1)

    def box(self, r):
        """One account that is short of money."""
        p, ft = self.p, self.ft
        red = r["lv"] >= 3
        col, add = (p.RED if red else p.GOLD), "$%d" % r["add"]
        rows = [p.txt(("⚠ %s: अभी %s डालें या काटें" if red else "⚠ %s खाते में %s डालें") % (name(r), add), 16, col, True)]
        cells = [("खाते में", "$%d" % r["have"], p.WHITE), ("चाहिए (%g%% तक)" % r["stop"], "$%d" % round(r["need"]), p.WHITE), ("कम", "$%d" % round(r["short"]), col)]
        if r.get("op"):
            cells.append(("liq तक चाल", "%.1f%%" % r["left"], col))
        rows.append(ft.Row([self.cell(*c) for c in cells], spacing=4))
        if r.get("op"):
            rows.append(self.bar(r, col))
        else:
            rows.append(p.txt("पूरा पैसा आने तक नया सौदा नहीं खुलेगा", 12, p.NAME, True))
        if r.get("pull"):
            rows.append(p.txt("पैसा नहीं आया तो सौदा liq से पहले %s पर कटेगा • नए औसत रुके हैं" % px(r["pull"]), 12, p.RED, True))
        if r.get("spare"):
            rows.append(p.txt("%s खाते में $%d ख़ाली है, वहाँ से भेज सकते हैं" % (SIDE["S" if r["s"] == "L" else "L"], r["spare"]), 12, p.NAME, True))
        rows.append(p.txt("पैसा आप Delta में ख़ुद भेजेंगे, ऐप नहीं भेजता", 11, p.MUTED))
        return ft.Container(content=ft.Column(rows, spacing=3, horizontal_alignment=ft.CrossAxisAlignment.STRETCH), border=ft.border.all(2, col), border_radius=8, padding=7)

    def paper(self, r):
        """A paper side: there is no money to send, so it only says what would happen."""
        p = self.p
        if not r.get("op"):
            return p.txt("पेपर %s: वॉलेट $%d, पूरी रेंज को $%d चाहिए" % (name(r), r["have"], round(r["need"])), 11, p.GOLD, True)
        end = " • %s पर पहले कटेगा" % px(r["pull"]) if r.get("pull") else ""
        return p.txt("पेपर %s: liq %s, %.1f%% चाल दूर%s" % (name(r), px(r.get("liq")), r["left"], end), 11, p.RED if r["lv"] >= 3 else p.GOLD, True)

    def line(self, r):
        """One side in the opened part."""
        p = self.p
        tag = {"demo": "Demo", "new": "पेपर नया", "old": "पेपर पुराना"}[r["b"]]
        col = (p.GREEN, p.GOLD, p.GOLD, p.RED)[r["lv"]]
        got = "$%d / $%d" % (r["have"], round(r["need"]))
        far = "–" if not r.get("op") else "%.1f%%" % r["left"] if r["lv"] else "स्टॉप तक"
        return p.cells([p.ctxt([(name(r), p.NAME), ("  " + tag, p.MUTED)], 11, True), p.txt(got, 11, p.WHITE), p.txt(far, 11, col, True), p.txt("पूरा" if not r["lv"] else "कम $%d" % round(r["short"]), 11, col, True)], (82, 58, 56))

    def table(self, f):
        """Money per side at 5 to 35 % against, for one coin (its own settings of the new rule)."""
        p, ft, tab = self.p, self.ft, f.get("tab") or {}
        if not tab:
            return []
        coin = self.a["coin"]()
        coin = coin if coin in tab else next(iter(x for x in ("SOL", "GOLD") if x in tab), next(iter(tab)))
        t = tab[coin]
        chip = lambda c: ft.Container(content=p.txt(COIN.get(c, c), 12, p.BG if c == coin else p.GOLD, True), bgcolor=p.GOLD if c == coin else None, border=ft.border.all(1, p.GOLD), border_radius=8, expand=1,
                                      alignment=ft.alignment.center, padding=ft.padding.symmetric(horizontal=2, vertical=5), on_click=lambda e, c=c: self.a["choose"](c))
        w = (50, 60, 60, 62)
        out = [p.txt("कितना उल्टा जाने पर एक तरफ़ को कितना पैसा चाहिए", 12, p.ORANGE, True), ft.Row([chip(c) for c in ("SOL", "GOLD", "BTC", "ETH", "SILVER") if c in tab], spacing=4),
               p.cells([p.txt(x, 10, p.MUTED) for x in ("उल्टा", "औसत", "LONG", "SHORT", "दोनों")], w)]
        for i, x in enumerate(STEPS):
            on = x in t["stop"]
            col = p.WHITE if x <= max(t["stop"]) else p.MUTED
            out.append(p.cells([p.txt("%d%%%s" % (x, "  आज का स्टॉप" if on else ""), 12, p.GOLD if on else col, on)] + [p.txt(v, 12, p.GOLD if on else col, on) for v in ("%d" % t["n"][i], "$%d" % t["L"][i], "$%d" % t["S"][i], "$%d" % (t["L"][i] + t["S"][i]))], w))
        out.append(p.txt("%sx • हर अंक से 10%% ऊपर रखें • ज़्यादा पैसा liq टालता है, स्टॉप का घाटा कम नहीं करता" % t["lev"], 10, p.MUTED))
        return out

    def build(self, v):
        p, ft, f = self.p, self.ft, data(v)
        demo, short, paper = pick(f)
        op = bool(self.a["opened"]())
        worst = max([r["lv"] for r in short] or [0])
        low = [r for r in f["rows"] if r["b"] != "demo" and r["lv"]]
        head = ft.Container(content=p.pair(p.txt("क्रिप्टो खाते: " + title(demo, short, low), 14, (p.GREEN, p.GOLD, p.GOLD, p.RED)[worst or (1 if low else 0)] if demo or low else p.WHITE, True), fold_mark.button(ft, op, p.GOLD, p.PANEL2, True)), on_click=lambda e: self.a["flip"]())
        out = [head]
        if demo and not short:
            out.append(p.txt(" • ".join("%s $%d/%d" % (name(r), r["have"], round(r["need"])) for r in demo), 11, p.MUTED))
        out += [self.box(r) for r in short[:2]]
        out += [p.txt("%s: $%d डालें (है $%d, चाहिए $%d)" % (name(r), r["add"], r["have"], round(r["need"])), 12, p.GOLD, True) for r in short[2:]]
        out += [self.paper(r) for r in paper[:3]]
        rest = [r for r in low if r not in paper[:3]]
        if rest and not op:   # B740: the short paper sides that have no line of their own above, named in one line
            out.append(p.txt("पेपर में कम: " + " • ".join("%s%s $%d (है $%d, चाहिए $%d)" % (name(r), " पुराना" if r["b"] == "old" else "", round(r["short"]), r["have"], round(r["need"])) for r in rest), 11, p.GOLD))
        now = v.get("at") or 0
        late = [now - r["at"] for r in demo or f["rows"] if r.get("at") and now - r["at"] > OLD_S]
        if late:
            out.append(p.txt("यह हिसाब %d मिनट पुराना है" % round(max(late) / 60.0), 11, p.GOLD, True))
        if op:
            out.append(p.cells([p.txt("खाता", 10, p.MUTED), p.txt("है / चाहिए", 10, p.MUTED), p.txt("liq तक चाल", 10, p.MUTED), p.txt("", 10, p.MUTED)], (82, 58, 56)))
            out += [self.line(r) for r in f["rows"]] + self.table(f)
        return ft.Column(out, spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

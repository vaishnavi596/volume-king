"""B721 (owner 30 Dec 13:20 "हाँ, बनवाओ"): the Home card of the separate paper line "एक तरफ़ा दिन". Words and layout only; the server decides and sends everything.
Two short lines while it waits or after it is done, the whole trade while one is open; a tap opens the last trades and the caution."""
import v3_morning_page as mp

NO = 5
CAUTION = "सिर्फ़ पेपर, अलग हिसाब • मुनाफ़ा साबित नहीं: 2023-26 की जाँच में 1 लॉट एक समय क़रीब ₹57,000 तक नीचे गया, और लगातार 10 हार भी आईं"
RULE = "NIFTY, 1 लॉट, दिन में एक सौदा, 10:16 से 14:00 • निकास: ऊँचे भाव से 25% नीचे या 15:14 • मुख्य बोट के नियम इस पर नहीं लगते"


def data(cards):
    d = (cards or {}).get("oneway") if isinstance(cards, dict) else None
    return d if isinstance(d, dict) and d.get("v") == 1 else None


def missing(c):
    """The conditions that are not met, in words."""
    need = (c or {}).get("need") or []
    if "data" in need:
        return ["कैंडल पूरी नहीं आई"]
    mv, out = c.get("mv"), []
    if "move" in need:
        out.append("चाल %s%%, चाहिए 0.6%%" % ("%+.2f" % mv if mp.num(mv) else "–"))
    if "edge" in need:
        out.append("भाव दिन के छोर पर नहीं")
    if "m15" in need:
        out.append("पिछले 15 मिनट उसी तरफ़ नहीं")
    if "m60" in need and "time" not in need:
        out.append("पिछला 1 घंटा उसी तरफ़ नहीं")
    return out


def state(d):
    """(short word for the head line, colour key, the line under it)."""
    t, c, m = d.get("t"), d.get("c"), d.get("m") or 0
    if t and t.get("st") == "open":
        return "सौदा चालू", "LIVE", ""
    if t and t.get("st") == "out":
        return "आज पूरा", "WHITE", ""
    if t and t.get("st") == "miss":
        return "आज सौदा नहीं", "MUTED", "%s पर संकेत आया, पर %s" % (mp.clock_i(t.get("i")), t.get("miss") or "सौदा नहीं हो सका")
    if t:
        return "संकेत आया", "GOLD", "ऑप्शन का भाव देख रहा है"
    if not d.get("on"):
        return "बंद", "MUTED", "नया सौदा नहीं लेगा • चालू करें: Options, ऑटो-बोट"
    if not d.get("live"):
        return "बाज़ार बंद", "MUTED", ""
    if m >= 14 * 60 + 1:
        return "आज सौदा नहीं", "MUTED", "दिन एक तरफ़ा नहीं बना"
    lack = missing(c) if c else []
    if m < 10 * 60 + 16:
        return "इंतज़ार", "GOLD", "10:16 से देखेगा" + (" • अभी " + lack[0].split(",")[0] if lack and "चाल" in lack[0] else "")
    return "इंतज़ार", "GOLD", "कमी: " + " • ".join(lack) if lack else "देख रहा है"


class Card:
    def __init__(self, page, opened, flip):
        self.p, self.opened, self.flip = page, opened, flip

    def tile(self, label, value, col):
        p, ft = self.p, self.p.ft
        return ft.Container(content=ft.Column([p.txt(label, 10, p.MUTED), p.txt(value, 12, col, True)], spacing=0), bgcolor=p.PANEL2, border_radius=8,
                            padding=ft.padding.symmetric(horizontal=5, vertical=3), expand=True)

    def trade(self, t):
        p, ft, live = self.p, self.p.ft, t.get("st") == "open"
        net, x = t.get("net"), t.get("x75") or {}
        head = p.pair(ft.Row([p.badge(t.get("s")), p.txt("NIFTY %s • %s" % (mp.strike(t.get("k")), mp.short_day(t.get("exp"))), 12, p.WHITE, True)], spacing=6), p.txt(mp.rs(net), 15, p.sgn_col(net) if mp.num(net) else p.MUTED, True))
        rows = [head, ft.Row([self.tile("ख़रीद", "₹" + mp.px(t.get("in")), p.WHITE), self.tile("अभी" if live else "निकला", "₹" + mp.px(t.get("px") if live else t.get("out")), p.NAME),
                              self.tile("सबसे ऊँचा", "₹" + mp.px(t.get("peak")), p.NAME), self.tile("स्टॉप अभी" if live else "स्टॉप था", "₹" + mp.px(t.get("stop")), p.GOLD)], spacing=4)]
        way = {"TRAIL": "ऊँचे भाव से 25% गिरा", "TIME_1514": "15:14 पर बंद", "NEXT_DAY": "सर्वर बंद था, अगले दिन के पहले भाव पर"}.get(t.get("why"), "")
        rows.append(p.txt("%s लगी • पीक %s • %s%s" % (mp.rs(t.get("money") if live else 0, False), mp.rs(t.get("money"), False), mp.clock(t["t0"]) if mp.num(t.get("t0")) else "–",
                                                       " से" if live else (" से %s • %s" % (mp.clock(t["t1"]) if mp.num(t.get("t1")) else "–", way))), 11, p.MUTED))
        if x.get("st") == "out":
            rows.append(p.txt("मुख्य बोट के 7/5 से यही सौदा: %s" % mp.rs(x.get("net")), 11, p.MUTED))
        b = t.get("block") or {}
        if (b.get("level") or 0) >= 2:
            rows.append(p.txt("मुख्य बोट इस समय बड़ी चाल की रोक में था", 10, p.MUTED))
        return p.box(rows, p.LIVE if live else None)

    def build(self, d, head=True):
        """head=False (B725): inside Home's row of rule 3, which has the name and the total already."""
        p, ft, t, tot = self.p, self.p.ft, d.get("t"), d.get("tot") or {}
        word, col, under = state(d)
        n, total = tot.get("n") or 0, tot.get("now") if mp.num(tot.get("now")) else tot.get("sum")
        right = "कुल %s" % mp.rs(total) if n or mp.num(tot.get("now")) else "शुरुआत"
        out = [p.txt(word if word.startswith("आज") else "आज: " + word, 12, getattr(p, col), True)] if not head else [p.line(NO, "एक तरफ़ा दिन • " + word, right, p.sgn_col(total) if (n or mp.num(tot.get("now"))) and mp.num(total) else p.MUTED, lambda e: self.flip(), self.opened)]
        if under:
            out.append(p.txt(under, 11, getattr(p, col)))
        if t and t.get("st") in ("open", "out"):
            out.append(self.trade(t))
        if self.opened:
            if n:
                out.append(p.txt("%s से %d सौदे, %d जीते • 7/5 से यही सौदे: %s • सबसे गहरा गड्ढा %s" % (
                    mp.short_day(d.get("since")), n, tot.get("w") or 0, mp.rs(tot.get("s75")), mp.rs(-(tot.get("dd") or 0))), 11, p.WHITE))
            for x in reversed(d.get("closed") or []):
                out.append(p.pair(p.txt("%s  %s %s  ₹%s → ₹%s" % (mp.short_day(x.get("d")), "CALL" if x.get("s") == "CE" else "PUT", mp.strike(x.get("k")), mp.px(x.get("in")), mp.px(x.get("out"))), 11, p.MUTED),
                                  p.txt(mp.rs(x.get("net")), 11, p.sgn_col(x.get("net")), True)))
            out += [p.txt(RULE, 10, p.MUTED), p.txt(CAUTION, 10, p.GOLD)]
        if d.get("err"):
            out.append(p.txt("इस हिस्से में गड़बड़: " + str(d["err"])[:60], 10, p.RED))
        return ft.Column(out, spacing=4)

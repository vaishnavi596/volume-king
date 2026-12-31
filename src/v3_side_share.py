"""B729 (owner 31 Dec 09:19 "हाँ, तीनों बनाओ"): the inside of rule 18's row on Home, the paper line "60-70% जिस तरफ़". Words and layout only; the server decides and sends everything.
One line a name with its share now (CALL or PUT, a bar), the open trade under it, today's count; then the total, the last trades and the caution."""
import v3_morning_page as mp

RULE = "70% वोट जिस तरफ़, उसी तरफ़ ख़रीद; 50% से नीचे आए, 25% गिरे या 15:14 पर बाहर • हर वोट बराबर • 4 नाम, 1 लॉट, 09:31 से 14:46"
CAUTION = "सिर्फ़ पेपर, मुख्य बोट से अलग • मुनाफ़ा साबित नहीं: 13 दिन +₹16,424, पर 30 दिसं हटाकर -₹17,685; लगातार 13 तक हार"
WAY = {"SHARE_50": "50% से नीचे", "STOP_25": "25% गिरा", "TIME_1514": "15:14", "NEXT_DAY": "अगले दिन"}


def data(cards):
    d = (cards or {}).get("side70") if isinstance(cards, dict) else None
    return d if isinstance(d, dict) and d.get("v") == 1 else None


def lean(sh):
    """(the word, the side) of a share that counts the votes pointing up."""
    if not mp.num(sh):
        return "–", None
    s = "CE" if sh >= 50 else "PE"
    return "%s %.0f%%" % ("CALL" if s == "CE" else "PUT", sh if s == "CE" else 100 - sh), s


class Card:
    def __init__(self, page):
        self.p = page

    def side_col(self, s, strong):
        p = self.p
        return p.MUTED if not strong else p.CALL if s == "CE" else p.PUT

    def bar(self, sh):
        """How many of the votes point up (left, CALL) and down (right, PUT)."""
        p, ft = self.p, self.p.ft
        if not mp.num(sh):
            return ft.Container(height=5)
        a = max(0, min(100, int(round(sh))))
        cells = [ft.Container(height=5, expand=w, bgcolor=self.side_col(s, True), border_radius=2) for w, s in ((a, "CE"), (100 - a, "PE")) if w]
        return ft.Row(cells, spacing=1)

    def name(self, r, live):
        p, ft = self.p, self.p.ft
        w, s = lean(r.get("sh"))
        sh = r.get("sh")
        strong = mp.num(sh) and max(sh, 100 - sh) >= 70
        d, t = r.get("d") or [0, 0, 0], r.get("t")
        out = [p.cells([p.txt(r.get("n"), 12, p.NAME, True), p.txt(w if live or mp.num(sh) else "–", 12, self.side_col(s, strong), True), p.txt("%d/%d" % (d[1], d[0]) if d[0] else "–", 11, p.MUTED),
                        p.txt(mp.rs(d[2]) if d[0] else "–", 12, p.sgn_col(d[2]) if d[0] else p.MUTED, True)], (74, 34, 66))]
        if mp.num(sh):
            out.append(self.bar(sh))
        if t and t.get("st") == "open":
            out.append(p.pair(ft.Row([p.badge(t.get("s")), p.txt("%s • ₹%s → ₹%s • स्टॉप ₹%s" % (mp.strike(t.get("k")), mp.px(t.get("in")), mp.px(t.get("px")), mp.px(t.get("stop"))), 11, p.WHITE, True)], spacing=5),
                              p.txt(mp.rs(t.get("net")), 12, p.sgn_col(t.get("net") or 0), True)))
        elif t:
            out.append(p.txt("70% पार, ऑप्शन का भाव देख रहा है", 11, p.GOLD))
        return ft.Column(out, spacing=1)

    def build(self, d):
        p, ft, tot = self.p, self.p.ft, d.get("tot") or {}
        out = [p.cells([p.txt("नाम", 10, p.MUTED), p.txt("वोट अभी", 10, p.MUTED), p.txt("जीते", 10, p.MUTED), p.txt("आज", 10, p.MUTED)], (74, 34, 66))]
        out += [self.name(r, d.get("live")) for r in d.get("rows") or []]
        if not d.get("on"):
            out.append(p.txt("बंद: नया सौदा नहीं लेगा • चालू करें: Options, ऑटो-बोट", 11, p.GOLD, True))
        if d.get("miss"):
            out.append(p.txt("आज छूटे मौक़े: " + ", ".join("%s %d" % kv for kv in d["miss"].items()), 11, p.MUTED))
        if tot.get("n"):
            out.append(p.txt("%s से %d सौदे, %d जीते • सबसे गहरा गड्ढा %s • लगातार हार %d तक" % (mp.short_day(d.get("since")), tot["n"], tot.get("w") or 0, mp.rs(-(tot.get("dd") or 0)), tot.get("worst") or 0), 11, p.WHITE))
        for x in reversed(d.get("closed") or []):
            out.append(p.pair(p.txt("%s %s  %s %s  ₹%s → ₹%s  %s" % (mp.short_day(x.get("d")), mp.clock(x["t0"]) if mp.num(x.get("t0")) else "", x.get("n"), "CALL" if x.get("s") == "CE" else "PUT", mp.px(x.get("in")), mp.px(x.get("out")),
                                                                     WAY.get(x.get("why"), "")), 10, p.MUTED), p.txt(mp.rs(x.get("net")), 11, p.sgn_col(x.get("net") or 0), True)))
        out += [p.txt(RULE, 10, p.MUTED), p.txt(CAUTION, 10, p.GOLD)]
        if d.get("err"):
            out.append(p.txt("इस हिस्से में गड़बड़: " + str(d["err"])[:60], 10, p.RED))
        return ft.Column(out, spacing=4)

"""B739 (owner 1 Jan 2027 14:13 "हाँ, नियम 19 बनाओ"): the inside of rule 19's row on Home, the paper line "आज की चाल". Words and layout only; the server decides and sends everything.
One line a name with today's move and what it needs, the open trade or the reason it waits under it; then the total, the last trades, the rule and the caution."""
import v3_morning_page as mp

RULE = "भाव आज के खुलने से आम दिन के एक तिहाई जितना चले और चाल साफ़ हो तो उसी तरफ़ ख़रीद • चाल लौटे, सबसे ऊँचे भाव से 25% गिरे या 15:15 पर बाहर • दूसरी तरफ़ चाल बने तो पलटता है • 1 लॉट, 10:16 से 14:45"
CAUTION = "सिर्फ़ पेपर, मुख्य बोट से अलग • मुनाफ़ा साबित नहीं: 14 दिन +₹24,738, पर 30 दिसं हटाकर +₹1,691; सपाट दिन में घाटा"
WAY = {"MOVE_BACK": "चाल लौटी", "TRAIL_25": "25% गिरा", "TIME_1515": "15:15", "NEXT_DAY": "अगले दिन"}


def data(cards):
    d = (cards or {}).get("today") if isinstance(cards, dict) else None
    return d if isinstance(d, dict) and d.get("v") == 1 else None


def pct(v):
    return "%+.2f%%" % v if mp.num(v) else "–"


class Card:
    def __init__(self, page):
        self.p = page

    def name(self, r):
        p, ft, d, t, s = self.p, self.p.ft, r.get("d") or [0, 0, 0], r.get("t"), r.get("s")
        col = p.CALL if s == 1 else p.PUT if s == -1 else p.MUTED
        out = [p.cells([p.txt(r.get("n"), 12, p.NAME, True), p.txt(pct(r.get("mv")), 12, col, True), p.txt("%d/%d" % (d[1], d[0]) if d[0] else "–", 11, p.MUTED),
                        p.txt(mp.rs(d[2]) if d[0] else "–", 12, p.sgn_col(d[2]) if d[0] else p.MUTED, True)], (74, 34, 66))]
        if t and t.get("st") == "open":
            out.append(p.pair(ft.Row([p.badge(t.get("s")), p.txt("%s • ₹%s → ₹%s • स्टॉप ₹%s" % (mp.strike(t.get("k")), mp.px(t.get("in")), mp.px(t.get("px")), mp.px(t.get("stop"))), 11, p.WHITE, True)], spacing=5),
                              p.txt(mp.rs(t.get("net")), 12, p.sgn_col(t.get("net") or 0), True)))
        elif t:
            out.append(p.txt("चाल बनी, ऑप्शन का भाव देख रहा है", 11, p.GOLD))
        elif r.get("w"):
            out.append(p.txt(r["w"] + (" • %.2f%% चाहिए" % r["need"] if mp.num(r.get("need")) and r["w"].startswith("चाल अभी") else ""), 11, p.MUTED))
        return ft.Column(out, spacing=1)

    def build(self, d):
        p, ft, tot = self.p, self.p.ft, d.get("tot") or {}
        out = [p.cells([p.txt("नाम", 10, p.MUTED), p.txt("आज की चाल", 10, p.MUTED), p.txt("जीते", 10, p.MUTED), p.txt("आज", 10, p.MUTED)], (74, 34, 66))]
        out += [self.name(r) for r in d.get("rows") or []] or [p.txt("आज के नाम अभी नहीं आए", 11, p.MUTED)]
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

"""B737 (owner 1 Jan 10:48 "ये 5 शेयर तो डैशबोर्ड पर तो दिखना चाहिए ना कि 5 शेयर का पोजीशन क्या है", 10:49): today's names of the main bot on Home, one row each, right under the
open trades: the open trade, or in one short line why there is none, and today's result; a switch hides the list and stays as it was left.

Words and layout only. The names are the server's list of the day (cards["night5"]), the reasons the bot's own status, the trades the book's; nothing is decided here."""
import re

TF = {"5m": "5 मिनट", "15m": "15 मिनट"}


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def side_word(d):
    return "CALL" if d == 1 else "PUT" if d == -1 else ""


def reason(st):
    """The bot's own last reason for a name, in one short line. Of a longer one only what stands in brackets or after a dash goes, and full() has it whole."""
    why = str((st or {}).get("why") or "").strip()
    if not why:
        return "पहली जाँच का इंतज़ार"
    m = re.match(r"रुझान ख़िलाफ़: (5m|15m) (तेज़ी|मंदी)$", why)
    if m:
        return "%s का रुझान %s, %s रुका" % (TF[m.group(1)], "ऊपर" if m.group(2) == "तेज़ी" else "नीचे", "PUT" if m.group(2) == "तेज़ी" else "CALL")
    m = re.match(r"वोट-भार कम: (\d+)% \(चाहिए ([\d.]+)\), (\d+) इनपुट \(चाहिए (\d+)\)$", why)
    if m:
        few = int(m.group(3)) < int(m.group(4))
        return "सिर्फ़ %s वोट, चाहिए %s" % (m.group(3), m.group(4)) if few and float(m.group(1)) >= float(m.group(2)) else "वोट का वज़न %s%%, चाहिए %s%%" % (m.group(1), m.group(2))
    m = re.match(r"समय-सीमा के बाहर \((.+)–(.+)\)$", why)
    if m:
        return "नए सौदे का समय %s से %s" % m.groups()
    return plain(why)


def full(st):
    """The reason to show when the figures are asked for, and in the copy: word for word where reason() only cut it."""
    why = str((st or {}).get("why") or "").strip()
    return why if why and reason(st) == plain(why) else reason(st)


def plain(why):
    return re.sub(r"\s*\([^()]*\)", "", why).split(" — ")[0].strip() or why


def figures(st):
    """What the reason was reckoned from; stands under a name only when it is asked for, and always in the copy of the page."""
    if not st or not any(k in st for k in ("box", "filter", "cats")):
        return ""
    m = re.search(r"(\d+) इनपुट \(चाहिए (\d+)\)", str(st.get("why") or ""))
    pc = lambda v: "%s%%" % v if num(v) else "—"   # noqa: E731
    return "बॉक्स %s • फ़िल्टर %s • वर्ग %s/4%s" % (pc(st.get("box")), pc(st.get("filter")), st.get("cats", "—"), " • %s इनपुट, चाहिए %s" % m.groups() if m else "")


def of_name(o, name):
    return str(o.get("symbol") or "").upper().startswith(str(name).upper() + " ")


def count_words(k, op, done):
    """"2 सौदे, 1 जीत, 1 हार"; the wins and losses only when they account for every closed trade."""
    if not k:
        return "सौदा नहीं"
    w, l = sum(1 for x in done if x >= 0), sum(1 for x in done if x < 0)
    out = ["%d %s" % (k, "सौदा" if k == 1 else "सौदे")]
    if len(done) == k - op:
        out += (["%d जीत" % w] if w else []) + (["%d हार" % l] if l else [])
    return ", ".join(out)


def rows(n5, bot, orders, today):
    """One dict a name, the running ones first, then those that traded, then the rest in the evening's order."""
    bot = bot if isinstance(bot, dict) else None
    sts, res, out = (bot or {}).get("names") or {}, n5.get("res") or {}, []
    fresh = bot is not None and str(bot.get("day") or "") == today
    for i, n in enumerate(n5.get("names") or []):
        k, op, net = (list(res.get(n) or []) + [0, 0, 0])[:3]
        mine = [o for o in orders or [] if o.get("bot") and of_name(o, n)]
        live = [o for o in mine if o.get("status") == "OPEN"]
        done = [o["net_pnl"] if num(o.get("net_pnl")) else o.get("pnl") or 0 for o in mine if o.get("status") == "CLOSED"]
        st = sts.get(n) if fresh else None
        text = None
        if not live:
            text = ("हाल आ रहा है" if bot is None else "ऑटो-बोट बंद है" if not bot.get("enabled", True) else "आज की जाँच अभी शुरू नहीं हुई" if not fresh
                    else "आज के लिए रुका, नया सौदा नहीं" if (bot.get("hold") or {}).get("held") else reason(st))
        out.append({"n": n, "live": live, "k": max(k, len(live)), "net": net if k > op else None, "text": text, "full": full(st) if text == reason(st) else text, "fig": figures(st), "small": count_words(max(k, len(live)), max(op, len(live)), done), "i": i})
    out.sort(key=lambda r: (not r["live"], not r["k"], r["i"]))
    return out


def summary(rs):
    a = sum(1 for r in rs if r["live"])
    return ", ".join((["%d चल रहा" % a] if a else []) + (["%d इंतज़ार" % (len(rs) - a)] if len(rs) > a else []))


def sig(bot):
    """The reasons as one text: when it changes the rows are drawn again; the figures alone wait for the usual repaint."""
    bot = bot if isinstance(bot, dict) else {}
    return repr((bot.get("day"), bot.get("enabled"), bool((bot.get("hold") or {}).get("held")), sorted((n, reason(v)) for n, v in (bot.get("names") or {}).items())))


def leg(o):
    m = re.search(r"\s([\d.]+)\s*(CE|PE)\b", str(o.get("symbol") or "").upper())
    return ("CALL " if m.group(2) == "CE" else "PUT ") + m.group(1) if m else str(o.get("symbol") or "")


def draw(p, rs, hidden, more, on_switch, on_more):
    """p: v3_morning_page.Page. hidden: the switch is off. more: the figures under each reason."""
    ft = p.ft
    px = lambda v: "₹%s" % format(round(v, 2), ",.10g") if num(v) else "–"   # noqa: E731
    head = ft.Row([p.txt("आज के %d नाम" % len(rs), 13, p.ORANGE, True), ft.Container(content=p.txt(summary(rs), 11, p.MUTED), expand=True)]
                  + ([] if hidden else [ft.Container(content=p.txt("अंक ▴" if more else "अंक ▾", 12, p.GOLD, True), on_click=on_more, padding=ft.padding.symmetric(horizontal=6, vertical=3))])
                  + [p.txt("छिपे" if hidden else "दिख रहे", 10, p.MUTED), ft.Container(content=ft.Switch(value=not hidden, active_color=p.GREEN, scale=0.75, on_change=on_switch), width=46, height=28, alignment=ft.alignment.center)],
                  spacing=5, vertical_alignment=ft.CrossAxisAlignment.CENTER)
    out = [head]
    for r in [] if hidden else rs:
        left, live = [p.ctxt([(r["n"] + (" " + leg(r["live"][0]) if len(r["live"]) == 1 else ""), p.NAME), ("  चल रहा" if r["live"] else "  इंतज़ार", p.LIVE if r["live"] else p.MUTED)], 13, True)], r["live"]
        for o in live:
            left.append(p.txt("%s%s → %s • स्टॉप %s • टारगेट %s" % (leg(o) + " • " if len(live) > 1 else "", px(o.get("entry")), px(o.get("ltp")), "%g" % o["stop"] if num(o.get("stop")) else "–", "%g" % o["target"] if num(o.get("target")) else "–"), 11, p.NAME))
        if r["text"]:
            left.append(p.txt(r["full"] if more else r["text"], 11, p.MUTED))
        if more and r["fig"]:
            left.append(p.txt(r["fig"], 10, p.MUTED))
        run = sum(o.get("floating_pnl") or 0 for o in live)
        right = [p.txt(p_money(run), 14, p.sgn_col(run), True)] if live else [p.txt(p_money(r["net"]) if r["net"] is not None else "–", 13, p.sgn_col(r["net"]) if r["net"] else p.MUTED, True)]
        right.append(p.txt(r["small"] + (", कटे %s" % p_money(r["net"]) if live and r["net"] is not None else ""), 10, p.MUTED))
        out.append(ft.Container(content=ft.Row([ft.Container(content=ft.Column(left, spacing=0), expand=True), ft.Column(right, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END)], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                                on_click=on_more, padding=ft.padding.symmetric(horizontal=2, vertical=3), border=ft.border.only(top=ft.border.BorderSide(1, p.BORDER))))
    return ft.Column(out, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)


def p_money(x):
    return ("-" if x < 0 else "+") + "₹" + format(abs(round(x)), ",d") if round(x) else "₹0"

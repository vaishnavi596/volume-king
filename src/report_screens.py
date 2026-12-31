"""B733 (owner 31 Dec 12:36 "पूरी रिपोर्ट आवे, कोई कैप्शन नहीं छूटे, कोई रिपोर्ट नहीं छूटे"): what the app's pages show and the one report did not carry.

#5 crypto, #6 Demo, #7 the share pages, in the same short codes, put together on the phone after the server's #4 from the small answers the pages themselves use (no long server report).
A part without data says "no data"; SCR at the end counts the parts, so a hole shows. PAGES says for every part of every page where the report carries it; the test walks the pages against it.
Never here: keys, secrets, account ids, anything typed into a field."""
import re
import time

EXTRA = []   # (code, function(ctx) -> line or list of lines): a new warning of another part of the app adds itself here, e.g. EXTRA.append(("MN", crypto_money_line))
KEY = ("KEY|1 5names sl7 tg5 out1515|2 0-5sh 3xvol opt80+ sl25 out1514|3 NF 1L 1/day 1016-1400 trail25|4 20sh 1lakh quarterly|5 5sh sl25 out1514|6 old 3xvol|7 10 12 L+S averages|"
       "8 11 13 all 4 votes|9 by hand|14 15 hedge|16 4h trend|17 tg2x|18 in70% out50% sl25 out1514")
SIDE = (("L", "LONG"), ("S", "SHORT"))
WHY = {"tp": "T", "half": "T/2", "stop": "S", "liq": "LIQ", "liq_stop": "SL*", "manual": "H", "trail": "TR", "flip": "FL", "near": "NR", "hold_stop": "HS"}
SHORT = {"NIFTY": "NF", "BANKNIFTY": "BN", "SENSEX": "SX"}


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def g(x, n=2):
    """A figure without trailing zeros; five digits are enough for a price."""
    if not num(x):
        return "-"
    if abs(x) >= 1000:
        n = min(n, 1)
    s = "%.*f" % (n, x)
    return (s.rstrip("0").rstrip(".") if "." in s else s) or "0"


def sg(x, n=2):
    return "-" if not num(x) else ("+" if x >= 0 else "") + g(x, n)


def hm(t, day=False):
    return time.strftime("%d-%m %H%M" if day else "%H%M", time.gmtime(t + 19800)) if num(t) else "-"


def vote(x):
    return "+" if x == 1 else "-" if x == -1 else "."


# ---- #5 crypto ----
def ladder(cf):
    st = cf.get("steps") or []
    return "%sx %s%% n%s $%s+%s*%s s%s tp%s/%s g%s" % (g(cf.get("lev")), g(cf.get("stop_pct")), cf.get("max_avg", "-"), g(cf.get("base")), g(cf.get("avg")), g(cf.get("mult")),
                                                      ",".join(g(x, 3) for x in st) or "-", g(cf.get("tp_floor")), g(cf.get("tp_target")), "+" if cf.get("guard") else "-")


def warnings(p, st):
    """LW: every liq / big move warning of the pages, with the sides it names and the nearest open one."""
    groups, near = {}, []
    for r in st.get("coins") or []:
        if not (p.ccfg(st, r["coin"], "mine") or {}).get("on", True):
            continue
        for kind, lev, x, safe, coin, name in p.warn_lines(r, "mine", p.sides_of(r, "mine"))[2]:
            groups.setdefault((kind, lev, x, safe), {}).setdefault(coin, []).append(name[0])
        near += p.liq_now(st, r, "mine")
    word = {"liq": "all", "held": "held"}
    out = ["%s %s%s" % (word.get(k[0], "move"), " ".join(c + ("" if len(v) == 2 else v[0]) for c, v in who.items()), " %sx/%s%%%s" % (g(float(k[1])), g(k[2]), ">%s" % g(k[3]) if k[3] else "") if k[1] not in ("", "None") else " %s%%" % g(k[2]))
           for k, who in groups.items()]
    out += ["now %s%s lq%s %s%% sp%s" % (c, s[0], g(lq), g(far, 1), g(sp)) for c, s, lq, sp, far in sorted(near, key=lambda w: w[4])]
    return "LW|" + ("|".join(out) or "none")


def c_side(p, st, r, s, name):
    d, pol, cf = (r.get("mine") or {}).get(s) or {}, p.pol_side(r, s), p.ccfg(st, r["coin"], "mine", s) or {}
    out = []
    if d.get("open") or not pol.get("open"):
        if d.get("open"):
            x, first = float(cf.get("stop_pct") or 0), d.get("first")
            sp = first * (1 - x / 100 if s == "L" else 1 + x / 100) if x and num(first) else None
            out.append(" %s|old %s/%s @%s u%s tp%s sp%s lq%s(%s%%) nx%s w%s" % (s, d.get("n"), d.get("max"), g(d.get("avg")), sg(d.get("upnl")), g(d.get("tp")), g(sp), g(d.get("liq")), g(d.get("liq_pct"), 1), g(d.get("next")), g(d.get("wallet"), 0)) + (" CUT BEFORE LIQ %s" % g(d["pull"]) if d.get("pull") else ""))
        else:
            out.append(" %s|%s" % (s, "OFF" if d.get("on") is False and not pol.get("on") else "empty, next by new" if pol.get("on") else "empty"))
        out[-1] += "|c%s t%s" % (d.get("cycles", 0), sg(d.get("pnl")))
    if pol.get("open"):
        out.append(" %s|new %s/%s @%s u%s tp%s(%s%%) sp%s%%(%s) lq%s nx%s%s%s|c%s t%s" % (
            s, pol.get("n"), pol.get("max"), g(pol.get("avg")), sg(pol.get("upnl")), g(pol.get("tp")), g(pol.get("tgt_pct")), g(pol.get("stop_pct")), sg(-abs(pol["stop_loss"]) if num(pol.get("stop_loss")) else None), g(pol.get("liq")), g(pol.get("next")),
            " HOLD%sd" % g(pol.get("days_hold"), 1) if pol.get("hold") else "", " FROZEN" if pol.get("frozen") and not pol.get("hold") else "", pol.get("cycles", 0), sg(pol.get("pnl"))) + (" CUT BEFORE LIQ %s" % g(pol["pull"]) if pol.get("pull") else ""))
    return out


def coin(p, st, r, demo):
    k, day, v, au = r["coin"], r.get("day") or {}, r.get("votes") or {}, r.get("auto") or r.get("groups") or {}
    hedge, auto, used, opens, _t = p.figures(r)
    gr = au.get("g") or {}
    out = ["%s|%s %s%%1h %s%%24h f%s oi%s|%s%s adx%s atr%s|%s|%s %s/%s|h%s a%s%s|used%s op%d|day h%s%s a%s%s" % (
        k, g(r.get("px")), sg(r.get("chg1h")), sg(r.get("chg24")), g(r.get("fund"), 4), g(r.get("oi"), 0), r.get("lean") or "-", r.get("conf", ""), g(r.get("adx"), 0), g(r.get("atr")),
        " ".join(a + vote(b) for a, b in v.items()) or "-", "".join(a + vote((b > 0) - (b < 0) if num(b) else 0) for a, b in gr.items()) or "-", au.get("up", 0), au.get("dn", 0), sg(hedge), sg(auto), demo, g(used, 0), opens,
        sg(day.get("mine")), " LIMIT" if day.get("mine_hit") else "", sg(day.get("auto")), " LIMIT" if day.get("auto_hit") else "")]
    for s, name in SIDE:
        out += c_side(p, st, r, s, name)
    cf, fb, pol = p.ccfg(st, k, "mine") or {}, p.ccfg(st, k, "filter_bot") or {}, {s: p.pol_cfg(k, s) for s, _n in SIDE}
    one = [cf.get(s) if isinstance(cf.get(s), dict) else cf for s, _n in SIDE]
    if cf:
        a, b = ladder(one[0]), ladder(one[1])
        runs = "".join(s + ("+" if o.get("on", True) else "-") for (s, _n), o in zip(SIDE, one))
        out.append(" set|%s %s%s|dl%s" % (runs, "LS " + a if a == b else "L " + a, "" if a == b else "|S " + b, g(cf.get("day_loss"))))
    if any(pol.values()):
        import crypto_page as cp
        w = lambda s: "%s%s %sx %s%% $%s n%d full%s" % (s, "+" if pol[s].get("on") else "-", g(pol[s].get("lev")), g(pol[s].get("stop")), g(pol[s].get("size")), len(cp.pol_levels(pol[s])), g(((r.get("policy") or {}).get(s) or {}).get("full_need"), 0))   # noqa: E731
        out.append(" new|%s|%s|w%s nb%s" % (w("L"), w("S"), "".join("+" if pol[s].get("warn") else "-" for s in "LS"), "".join("+" if pol[s].get("near_on") else "-" for s in "LS")))
    side = []
    for s, _n in SIDE:
        d = p.sides_of(r, "filter_bot").get(s) or {}
        side.append("%s%s c%s t%s" % (s, " @%s u%s sp%s tp%s %s" % (g(d.get("avg")), sg(d.get("upnl")), g(d.get("stop")), g(d.get("tp")), d.get("why") or "") if d.get("open") else "-", d.get("cycles", 0), sg(d.get("pnl"))))
    out.append(" auto|%s $%s %sx %satr %srr dl%s|%s" % ("on" if fb.get("on", True) else "OFF", g(fb.get("base")), g(fb.get("lev")), g(fb.get("atr_mult")), g(fb.get("rr")), g(fb.get("day_loss")), "|".join(side)))
    return out


def policy(p, st):
    """POL: the new rule's average steps (% against / target %), each different set once with the coins and sides that use it."""
    import crypto_page as cp
    got = {}
    for r in st.get("coins") or []:
        for s, _n in SIDE:
            c = p.pol_cfg(r["coin"], s)
            if c:
                got.setdefault(" ".join("%s/%s" % (g(x), g(cp.pol_tgt(c, n))) for n, x in enumerate(cp.pol_levels(c), 1)) or "none", []).append(r["coin"] + s)
    long = max(got, key=len) if got else ""
    return ["POL|" + ",".join(who) + "|" + (k if k == long or not long.startswith(k) else "first %d of the longest" % len(k.split())) for k, who in sorted(got.items(), key=lambda x: -len(x[0]))] or None


def money_need(fund):
    """FT: the crypto money card's table (B732): $ one side needs when the price goes 5 to 35 % against it. The accounts themselves are LQ in the server's part."""
    out = []
    for c, t in ((fund or {}).get("tab") or {}).items():
        out.append("%s %sx stop%s %s" % (c, g(t.get("lev")), "/".join(g(x) for x in t.get("stop") or []), " ".join("%d%%:%s/%s" % (x, g(a, 0), g(b, 0)) for x, a, b in zip((5, 10, 15, 20, 25, 30, 35), t.get("L") or [], t.get("S") or []))))
    return "FT|L/S $|" + "|".join(out) if out else None


def closed(p, st):
    mt = {r.get("coin"): (r.get("mine") or {}).get("track") for r in st.get("coins") or []}
    got = [y for y in st.get("recent") or [] if y.get("track") in (mt.get(y.get("coin")), "policy", "filter_bot")]
    kind = {"policy": "n", "filter_bot": "a"}
    one = ["%s %s%s%s %s%s" % (hm(y.get("t"), True), y.get("coin"), y.get("side"), kind.get(y.get("track"), "h"), WHY.get(y.get("why"), y.get("why") or "?"), sg(y.get("pnl"))) for y in reversed(got)]
    return ["XC|" + "|".join(one[i:i + 7]) for i in range(0, len(one), 7)] or ["XC|none"]


def money(p, st):
    k, fund = p.capital(st), p.fund(st)[0]
    lev = lambda L: "%sx now%s full%s free%s" % (g(L), g(k["nn"] / L + k["auto"] + k["pnow"], 0), g(k["nf"] / L + k["auto"] + k["pnew"], 0), g(k["fund"] - (k["nf"] / L + k["auto"] + k["pnew"]), 0))   # noqa: E731
    return "CQ|fund%s used%s full%s free%s|%s" % (g(fund, 0), g(k["now"], 0), g(k["full"], 0), g(k["free"], 0), "|".join(lev(L) for L in sorted({10.0, 15.0, float(k["lev"])})))


def compare(st):
    t = st.get("tracks") or {}
    return "TK5|" + "|".join("%s%s %s op%s tp%s sp%s lq%s fee%s fd%s dd%s" % (k, "*" if k == st.get("main_track") else "", sg(v.get("net")), v.get("open", 0), v.get("tp", 0), v.get("stops", 0), v.get("liq", 0), g(v.get("fees"), 1), sg(v.get("fund"), 1), g(v.get("maxdd"), 0))
                             for k, v in t.items() if isinstance(v, dict)) if t else None


def gold(st):
    z = st.get("gold_rule")
    if not isinstance(z, dict):
        return None
    c, po, t = z.get("cfg") or {}, z.get("pos") or {}, z.get("tot") or {}
    px = next((r.get("px") for r in st.get("coins") or [] if r.get("coin") == "GOLD"), None)
    return "GR|%s $%s sl%s tg%s rsi%s/%s|%s ema%s rsi%s next%s|%s|n%s w%s net%s tp%s sp%s time%s%s" % (
        "on" if c.get("on") else "OFF", g(c.get("size")), g(c.get("stop")), g(c.get("tgt")), g(c.get("lo")), g(c.get("hi")), z.get("dir") or "-", g(z.get("ema")), g(z.get("rsi"), 1), hm(z.get("next")),
        "%s %s>%s sp%s tg%s from %s" % ("L" if po.get("side") in ("L", 1) else "S", g(po.get("px")), g(px), g(po.get("stop")), g(po.get("tgt")), hm(po.get("t"), True)) if po else "no trade",
        t.get("n", 0), t.get("win", 0), sg(t.get("net")), t.get("tp", 0), t.get("stops", 0), t.get("time", 0), "|ERR " + str(z["err"])[:300] if z.get("err") else "")


def weekend(st):
    w = st.get("weekend")
    if not isinstance(w, dict):
        return None
    t, th, ru = w.get("tot") or {}, w.get("this") or {}, w.get("rule") or {}
    return "WK|%s %s|%s|hand %s|n%s w%s t%s this%s/%s|rule n%s t%s%s" % (
        "on" if w.get("on") else "OFF", "OPEN" if w.get("inside") else "from " + hm(w.get("start"), True), " ".join("%s%s ma%s" % (k, v.get("sug") or "-", g(v.get("ma"))) for k, v in (w.get("coins") or {}).items()) or "-",
        " ".join("%s%s@%s %s" % (x.get("coin"), x.get("side"), g(x.get("px")), sg(x.get("pnl"))) for x in w.get("pos") or [] if x.get("kind") == "hand") or "-", t.get("n", 0), t.get("win", t.get("wins", 0)), sg(t.get("net", 0)),
        sg(th.get("closed", 0)), sg(th.get("open", 0)), ru.get("n", 0), sg(ru.get("net", 0)), "|ERR " + str(w["err"])[:300] if w.get("err") else "")


# ---- #6 Demo ----
def d_side(s, d):
    pol = d.get("pol") or {}
    if not d.get("open"):
        a = "empty%s" % (" " + str(d["block"])[:300] if d.get("block") else "")
    else:
        b = (d.get("bal") or {}).get("total")
        a = "%s %s/%s @%s u%s tp%s sp%s(%s) lq%s" % (pol.get("rule") or "old", d.get("n", 0), d.get("max", "-"), g(d.get("avg")), sg(d.get("open_net")), g(d.get("tp")), g(d.get("stop")), sg(d.get("at_stop")), g(d.get("liq")))
        a += " acct%s need%s spare%s%s" % (g(b, 0), g(pol.get("need") if pol.get("rule") == "new" else d.get("need"), 0), g(d.get("spare"), 0), " ord%s" % d["orders"] if d.get("orders") is not None else "")
        w = d.get("warn") or {}
        a += ("|WARN " + ", ".join(str(x) for x in w["why"])[:300]) if w.get("why") else ""
        cf = d.get("cf") or {}
        if w.get("why") and cf:
            from delta_demo_page import ladder_cap
            a += "|cut now%s more%s" % (sg(d.get("upnl")), g(ladder_cap(cf) - ladder_cap(cf, d.get("n", 0)), 0))
        if d.get("widened") or d.get("margin_added"):
            a += "|wider x%s %sx %s%% margin+%s" % (d.get("widened", 0), g(d.get("run_lev")), g(d.get("run_range")), g(d.get("margin_added")))
        a += "|CUT BEFORE LIQ" if d.get("liq_stop") else ""
        a += "|SHORT OF MONEY %s" % g(d["short"], 0) if d.get("short") else ""
        a += "|not placed " + ",".join(map(str, d["unfunded"])) if d.get("unfunded") else ""
    a += "|HOLD" if pol.get("hold") else "|FROZEN" if pol.get("frozen") else ""
    a += "|t%s c%s tp%s sp%s" % (sg(d.get("pnl")), d.get("cycles", "-"), d.get("tp_n", 0), d.get("stops", 0))
    if pol:
        a += "|nw%s $%s %sx %s%% n%s need%s loss%s t%s" % ("+" if pol.get("on") else "-", g(pol.get("size")), g(pol.get("lev")), g(pol.get("stop_pct")), pol.get("max", "-"), g(pol.get("need"), 0), g(pol.get("loss"), 0), sg(pol.get("pnl")))
    for k in ("mismatch", "order_err", "key_err", "avg_why", "hold_why", "lev_note"):
        if d.get(k):
            a += "|%s %s" % (k, str(d[k])[:300])
    return " %s|%s" % (s, a)


def demo(sol, rules):
    out, S, R = [], sol or {}, rules or {}
    if S.get("sides"):
        c, day, sd = S.get("settings") or {}, S.get("day") or {}, S["sides"]
        safe = S.get("safety")
        cf = lambda s: "%s%sx %s%% n%s" % (s, g(((c.get("sides") or {}).get(s) or {}).get("lev")), g(((c.get("sides") or {}).get(s) or {}).get("range")), ((c.get("sides") or {}).get(s) or {}).get("max_avg", "-"))   # noqa: E731
        op = sum(d.get("open_net") or 0 for d in sd.values() if d.get("open"))
        out.append("DM|SOL %s px%s ms%s age%s|%s|bk%s op%s day%s/%s%s|cut %s|%s %s|lim%s tc%s tl%s rest%s" % (
            "on" if S.get("demo_on") else "OFF", g(S.get("px")), S.get("ms", "-"), S.get("age", "-"), "safe" if safe == [] else "UNSAFE " + " ".join(str(x) for x in safe)[:300] if safe else "safe?", sg(sum(d.get("pnl") or 0 for d in sd.values())), sg(op),
            sg((day.get("L") or 0) + (day.get("S") or 0)), g(c.get("day_loss")), " LIMIT" if S.get("day_hit") else "", S.get("close_mode") or "-", cf("L"), cf("S"), g(c.get("ceiling")), g(c.get("trade_loss_cap")), g(c.get("total_loss")), c.get("rest_avg", "-")))
        out += [d_side(s, sd.get(s) or {}) for s, _n in SIDE]
    else:
        out.append("DM|SOL no data %s" % (S.get("reason") or ""))
    if R.get("ok"):
        e = R.get("eth") or {}
        day = e.get("day") or {}
        out.append("DM|ETH %s px%s|day%s/%s%s%s" % ("on" if e.get("on") else "OFF", g(e.get("px")), sg((day.get("L") or 0) + (day.get("S") or 0)), g(e.get("day_limit")), " LIMIT" if e.get("day_hit") else "", "|ERR " + str(e["err"])[:300] if e.get("err") else ""))
        out += [d_side(s, (e.get("sides") or {}).get(s) or {}) for s, _n in SIDE]
        for k, nm in (("btc", "BTC"), ("gold", "GOLD")):
            b = R.get(k) or {}
            po = b.get("pos") or {}
            out.append("DM|%s %s px%s|%s|day%s/%s%s t%s %s/%s|%s lot%s%s%s" % (
                nm, "on" if b.get("on") else "OFF", g(b.get("px")), "%s%s@%s u%s sp%s" % ("L" if (po.get("side") or 0) > 0 else "S", po.get("size"), g(po.get("entry")), sg(b.get("upnl")), (g(po["stop"]) if po.get("stop") else " NONE ON DELTA") + (" tg%s" % g(po.get("tgt")) if k == "gold" else "") + (" CLOSING" if b.get("closing") else "")) if po else
                "no trade" + (" rule %s" % {1: "L", -1: "S"}.get((b.get("rule") or {}).get("pos"), "none") if k == "btc" else ""),
                sg((b.get("day") or {}).get("pnl")), g(b.get("day_limit")), " LIMIT" if b.get("day_hit") else "", sg(b.get("pnl")), b.get("trades", 0), b.get("wins", 0), "$%s" % g(b.get("stake") or b.get("margin")), g(b.get("lot_usd")),
                "|" + str(b["note"])[:300] if b.get("note") else "", "|ERR " + str(b["err"])[:300] if b.get("err") else ""))
    else:
        out.append("DM|ETH BTC GOLD no data %s" % (R.get("reason") or ""))
    ln = " ".join("%s %s" % x for x in (R.get("lev_note") or {}).items() if x[1])
    if R.get("mode_c") or ln or R.get("err"):
        out.append("DM|C margin %s %s%s" % (R.get("mode_c") or "-", ln, "|ERR " + " ".join("%s %s" % x for x in R["err"].items()) if isinstance(R.get("err"), dict) and R["err"] else ""))
    ks = {s: ((S.get("sides") or {}).get(s) or {}).get("key_state") or "-" for s in "LS"}
    ek = {("A", "B")[i]: (((R.get("eth") or {}).get("sides") or {}).get(s) or {}).get("key_state") or "-" for i, s in enumerate("LS")}
    out.append("DK|" + " ".join("%s:%s" % x for x in list(ks.items()) + list(ek.items()) + [("C", R.get("key_c") or "-")]))   # only the word for each key's state
    cm, p5 = S.get("cmp") or {}, S.get("p5") or {}
    if cm or p5:
        out.append("DC|paper same time %s|5x/30 %s dd%s tp%s sp%s" % (sg(sum((cm.get(s) or {}).get("net") or 0 for s in "LS")) if cm else "-", sg(p5.get("net")), g(p5.get("worst")), p5.get("tp", "-"), p5.get("stops", "-")))
    ev = [str(x) for x in (S.get("events") or [])[-5:]] + [str(x) for x in (R.get("events") or [])[-4:]] + [str(x) for x in ((R.get("eth") or {}).get("events") or [])[-4:]]
    if ev:
        out.append("DV|" + "|".join(re.sub(r"(\d\d):(\d\d)", r"\1\2", x)[:300] for x in ev))
    return out


# ---- #7 what the share pages show ----
def bot(words):
    """The main bot's own status lines: "NIFTY: बॉक्स 51.2% • फ़िल्टर 75.0% • वर्ग 2/4 • why" -> NF b51.2 f75 2/4 why; every other line as it is."""
    ab, names, rest = "", [], []
    for w in words or []:
        w = str(w).strip()
        m = re.match(r"(\S+): बॉक्स ([\d.]+)% • फ़िल्टर ([\d.]+)% • वर्ग (\d/\d)(?: • (.*))?$", w)
        if m:
            names.append("%s b%s f%s %s%s" % (SHORT.get(m.group(1), m.group(1)), g(float(m.group(2)), 1), g(float(m.group(3)), 1), m.group(4), " " + m.group(5)[:300] if m.group(5) else ""))
        elif re.match(r"आज \d+/\d+ सौदे", w):
            ab = w.replace("आज ", "").replace(" सौदे", "").replace(" • ", " ")
        elif w:
            rest.append(w[:300])
    out = ["AB|%s|%s" % (ab or "-", "|".join(names) or "no votes now")]
    return out + ["LG|" + x for x in rest[-5:]]


def open_trades(book, advice):
    adv = {i.get("id"): i for i in (advice or {}).get("items") or [] if isinstance(i, dict)}
    out = []
    for o in (book or {}).get("orders") or []:
        if o.get("status") not in ("OPEN", "PENDING"):
            continue
        a = adv.get(o.get("id")) or {}
        nm = str(o.get("symbol") or "?").split()
        out.append("OP|%s%s q%s @%s>%s sp%s tg%s u%s%s%s" % (" ".join(nm[:2]), nm[2][0] if len(nm) > 2 else "", o.get("qty"), g(o.get("entry")), g(o.get("ltp")), g(o.get("stop")), g(o.get("target")), sg(o.get("floating_pnl"), 0),
                                                              " WAIT@%s" % g(o.get("limit")) if o.get("status") == "PENDING" else "", "|%s R%s yes%s%%" % (a.get("action"), g(a.get("r")), a.get("agree_pct")) if a else ""))
    return out


def home(book, cap):
    b, c = (book or {}).get("capital") or {}, cap or {}
    if not b and not c:
        return None
    orders = (book or {}).get("orders") or []
    t = {"CE": [0, 0, 0.0], "PE": [0, 0, 0.0]}
    for o in orders:
        m = re.search(r"\b(CE|PE)\b", str(o.get("symbol") or ""))
        if m and o.get("status") == "CLOSED":
            v = o.get("net_pnl") if num(o.get("net_pnl")) else o.get("pnl") or 0
            t[m.group(1)][0 if v >= 0 else 1] += 1
            t[m.group(1)][2] += v
    wait = sum(1 for o in orders if o.get("status") == "PENDING")
    return "HM|used%s peak%s@%s all%s@%s|cap%s free%s risk%s|%s|wait%d cancel%d%s" % (
        g(b.get("now"), 0), g(b.get("day_peak"), 0), hm(b.get("day_at")), g(b.get("all_peak"), 0), str(b.get("all_day") or "-")[2:], g(c.get("capital"), 0), g(c.get("free"), 0), g(c.get("max_loss"), 0),
        " ".join("%s %d/%d%s" % (k, v[0], v[1], sg(v[2], 0)) for k, v in t.items()), wait, sum(1 for o in orders if o.get("status") == "CANCELLED"), "".join("|⚠ " + str(w)[:300] for w in c.get("warnings") or []))


def held(m):
    if not isinstance(m, dict) or not m.get("rows"):
        return None
    one = ["%s%s" % (x.get("s"), sg(x.get("g"), 0)) for x in m["rows"]]
    return ["HD|v%s cash%s %s%% nifty%s%% guard%s%s|next %s|leave %s|scan %s" % (g(m.get("v"), 0), g(m.get("cash"), 0), sg(m.get("pct")), sg(m.get("nifty")), sg(m.get("guard")), "" if m.get("guard_on") else " CASH", m.get("next") or "-", ",".join(str(x if not isinstance(x, dict) else x.get("s")) for x in m.get("leave") or []) or "0",
                                                                                   str(m.get("last_scan") or "-")[5:]) + ("|ERR " + str(m["err"])[:300] if m.get("err") else ""), "HD|" + " ".join(one)]


def picks(cards):
    v = (cards or {}).get("morning") if isinstance(cards, dict) else None
    if not isinstance(v, dict):
        return None
    out = []
    for no, blk in (("2", v.get("strict")), ("5", v.get("five")), ("6", v)):
        ps = (blk or {}).get("picks") or [] if isinstance(blk, dict) else []
        one = []
        for x in ps:
            if isinstance(x, dict):
                two, h = x.get("two"), x.get("h") or {}
                one.append("%s%s %sx %s%% low%s h%s%s%s" % (x.get("n"), str(x.get("s") or "")[:1], g(x.get("x"), 1), sg(x.get("mv"), 1), g(x.get("low"), 0), sg(h.get("net"), 0),
                                                            " 2nd%s%s" % (str(two.get("s") or "")[:1], sg(two.get("net"), 0)) if isinstance(two, dict) else "", " no:" + str(x["miss"])[:300] if x.get("miss") else ""))
        if one:
            out.append("PK%s|%s" % (no, "|".join(one)))
    return out


HOW = (("सीधे टारगेट", "direct"), ("मुनाफ़े में निकासी", "out in profit"), ("ख़र्च", "cost ate it"), ("फिर पलटा", "turned back"), ("सीधा उलटा", "against at once"), ("टिका नहीं", "did not hold"), ("कुछ लौटा", "gave back"),
       ("औसत किया", "averaged"), ("संदर्भ दर्ज नहीं", "no signals saved"))


def review(rv, day0):
    """RT: every checked trade: result, T/S/H, minutes, how it went, signals for-against, which were right (ok) and wrong (bad)."""
    if not isinstance(rv, dict) or not rv.get("ok"):
        return None
    sc = ["%s %s/%s" % (x.get("signal") or x.get("name"), x.get("right", 0), x.get("total", 0)) for x in rv.get("scoreboard") or []]
    out = ["RV|" + (" ".join(sc) or "no sample")]
    one = []
    for x in rv.get("reviews") or []:
        if isinstance(x, dict):
            nm = str(x.get("symbol") or "?").split()
            old = hm(x["closed_at"], True)[:5] + " " if num(x.get("closed_at")) and x["closed_at"] < day0 else ""
            why = " ".join(map(str, x.get("why") or []))
            mins, best, sides = re.search(r"(\d+) मिनट में", why), re.search(r"\+(-?[\d.]+)R", why), re.search(r"\((\d+) साथ, (\d+) विरुद्ध\)", why)
            how = [b for a, b in HOW if a in why]
            one.append(old + "%s%s %s %s%s %s%s yes%s%%%s ok:%s bad:%s" % (
                " ".join(nm[:2]), nm[2][0] if len(nm) > 2 else "", sg(x.get("pnl"), 0), "T" if "टारगेट मिला" in why else "S" if "स्टॉप-लॉस लगा" in why else "H" if "हाथ से बंद" in why else "E", " %sm" % mins.group(1) if mins else "",
                "+".join(how) or "-", " best%sR" % best.group(1) if best else "", x.get("agree_pct"), "(%s-%s)" % sides.groups() if sides else "", ",".join(map(str, x.get("right") or [])) or "-", ",".join(map(str, x.get("wrong") or [])) or "-"))
    return out + ["RT|" + "|".join(one[i:i + 3]) for i in range(0, len(one), 3)]


SHADOW = (("हर बॉक्स", "box"), ("नाम की 15", "atr"), ("VIX", "vix"), ("सेक्टर के साथ", "sec+"), ("सेक्टर के उल्टा", "sec-"), ("OI बदलाव", "oi"), ("टॉप-3", "top3"), ("ADX", "adx"), ("समय के", "time"),
          ("इंडेक्स से आगे", "rs"), ("गैप", "gap"))


def shadow(snap):
    """SHD: how often each measured lean was right 15 minutes later: box C58%/614 ..."""
    if not isinstance(snap, dict) or not snap.get("ok", True):
        return None
    one = []
    for x in snap.get("lines") or []:
        head, _c, tail = str(x).rpartition("): " if "%): " in str(x) else ": ")
        nm = next((b for a, b in SHADOW if a in head), head[:20])
        one.append(nm + " " + re.sub(r"\s*\((\d+) में\)", r"/\1", tail).replace(" • ", " "))
    return "SHD|" + ("|".join(one) or "no sample")


def paper(cards):
    """PC: the "पेपर जाँच" and hedge tables of the Reports page; PST: the fixed past table (11-24 Dec); ERA: the main bot's finished stretches."""
    v = (cards or {}).get("morning") if isinstance(cards, dict) else None
    if not isinstance(v, dict):
        return None
    out = []
    for no, blk in (("2", v.get("strict")), ("5", v.get("five")), ("6", v)):
        if not isinstance(blk, dict):
            continue
        s, c = blk.get("sum") or {}, blk.get("check") or {}
        one = ["%s n%d w%d avg%s worst%s%s" % (nm, d["n"], d.get("w", 0), sg(d.get("avg"), 0), sg(d.get("worst"), 0), " cost%s" % g(d["cost"], 0) if num(d.get("cost")) else "") for nm, d in ((k, s.get(k) or {}) for k in ("m", "two", "buy", "hedge", "rec")) if d.get("n")]
        out.append("PC%s|%s|check %s/%s%s%s" % (no, "|".join(one) or "n0", c.get("n", 0), c.get("of", 60), " avg%s%%" % sg(c["avg_pct"]) if num(c.get("avg_pct")) else "", " PAUSED" if c.get("paused") else ""))
    for e in reversed((v.get("both") or {}).get("eras") or []):
        w = e.get("v") or {}
        a, o = w.get("a") or [0, 0, 0], w.get("o") or [0, 0, 0]
        out.append("ERA|%s>%s %s|n%s w%s %s|1L %s" % (str(e.get("from"))[5:], str(e.get("to"))[5:], e.get("m") or "", a[0], a[1], sg(a[2], 0), sg(o[2], 0)))
    from v3_morning_page import PAST
    code = ("bot", "500", "500/-1000", "2/day", "124", "136", "136all", "124all", "sell*", "15/5*", "10/5*", "10/7*", "3%*", "5min*")
    return out + ["PST|11-24Dec|" + "|".join("%s n%d w%d %s bad%s" % (c, x[1], x[2], sg(x[4], 0), sg(x[5], 0)) for c, x in zip(code, PAST))]


def watch(rows):
    """rows: [(name, price words, V {"d", "p"}, box row, history {"n", "w", "net"})] of every name on the watch list."""
    one = []
    for nm, px, bx, h in rows or []:
        bx, h = bx or {}, h or {}
        v = bx.get("V") or {}
        s = "%s %s %s" % (SHORT.get(nm, nm), re.sub(r"[^\d.]", "", str(px or "")) or "-", ("+" if v.get("d") == 1 else "-" if v.get("d") == -1 else "~") + g(v.get("p"), 0) if v else "-")
        for k in "TCFO":
            e = bx.get(k) or {}
            a, b = e.get("b"), e.get("s")
            s += " %s%s" % (k, "?" if not num(a) or not num(b) else "%d" % round(a) if a > b else "-%d" % round(b) if b > a else "=")
        one.append(s + (" %s/%s%s" % (h.get("w", 0), h["n"], sg(h.get("net"), 0)) if h.get("n") else ""))
    out = ["WL|" + "|".join(one[i:i + 5]) for i in range(0, len(one), 5)]
    days = [[d for d in list((h or {}).get("days") or [])[-5:] if len(d) > 9] for _n, _p, _b, h in rows or []]
    dates = sorted({str(d[0]) for ds in days for d in ds})[-5:]
    if dates:   # HL: each day's highest / lowest move in %, oldest day first
        two = ["%s %s" % (SHORT.get(x[0], x[0]), " ".join("%s/%s" % (g(abs(d[8]), 1), g(abs(d[9]), 1)) if d and num(d[8]) and num(d[9]) else "-" for d in ({str(q[0]): q for q in ds}.get(k) for k in dates))) for x, ds in zip(rows, days) if ds]
        out += ["HL|+high/-low " + " ".join(k[8:10] + "-" + k[5:7] for k in dates)] + ["HL|" + "|".join(two[i:i + 5]) for i in range(0, len(two), 5)]
    return out or None


def lines(ctx):
    """ctx: panel (a never shown OnePanel over the crypto state), crypto, demo, rules, book, cap, advice, cards, momentum, review, watch, bot, shadow, chain, settings, arm, age, alerts, healthy, now."""
    out, st = [], ctx.get("crypto") or {}
    p, none, total = ctx.get("panel"), [], [0]

    def add(code, fn):
        total[0] += 1
        try:
            v = fn()
        except Exception as exc:
            v = "%s|ERR %s %s" % (code, type(exc).__name__, str(exc)[:300])
        if not v:
            none.append(code)
            v = "%s|no data" % code
        out.extend(v if isinstance(v, list) else [v])
    out.append(KEY)
    out.append("#5 CRYPTO")
    if st.get("coins") and p is not None:
        from crypto_one import demo_now, RULE
        add("CQ", lambda: money(p, st))
        add("LW", lambda: warnings(p, st))
        for r in st["coins"]:
            ok, _on, bk, run, _pos = demo_now(r["coin"], ctx.get("demo"), ctx.get("rules")) if RULE.get(r["coin"], (0, 0, None))[2] else (False, 0, 0, 0, 0)
            add(r["coin"], lambda r=r, w=" d" + sg(bk + run) if ok else "": coin(p, st, r, w))
        add("POL", lambda: policy(p, st))
        add("XC", lambda: closed(p, st))
        add("TK5", lambda: compare(st))
        add("GR", lambda: gold(st))
        add("WK", lambda: weekend(st))
        add("CEV", lambda: "CEV|" + "|".join(re.sub(r"(\d\d):(\d\d)", r"\1\2", str(x)).replace(" (भाव चालू)", "") for x in (st.get("events") or [])[-6:]))
    else:
        add("CQ", lambda: None)
    if isinstance(ctx.get("fund"), dict):
        add("FT", lambda: money_need(ctx["fund"]))
    for code, fn in list(EXTRA):
        add(code, lambda fn=fn: fn(ctx))
    out.append("#6 DEMO")
    add("DM", lambda: demo(ctx.get("demo"), ctx.get("rules")) if ctx.get("demo") or ctx.get("rules") else None)
    out.append("#7 SCREENS")
    now = ctx.get("now") or time.time()
    add("HM", lambda: home(ctx.get("book"), ctx.get("cap")))
    add("AB", lambda: bot(ctx.get("bot")) if ctx.get("bot") else None)
    op = open_trades(ctx.get("book"), ctx.get("advice"))
    out.extend(op)
    for x in (ctx.get("alerts") or [])[-6:]:
        out.append("AL|" + str(x)[:300])
    add("HD", lambda: held(ctx.get("momentum")))
    add("PK", lambda: picks(ctx.get("cards")) or (["PK|none today"] if isinstance((ctx.get("cards") or {}).get("morning"), dict) else None))
    add("RV", lambda: review(ctx.get("review"), now - (now + 19800) % 86400))
    add("PC", lambda: paper(ctx.get("cards")))
    add("SHD", lambda: shadow(ctx.get("shadow")))
    add("OC", lambda: "OC|" + str(ctx["chain"]) if ctx.get("chain") else None)
    add("SET", lambda: "SET|" + str(ctx["settings"]) if ctx.get("settings") else None)
    add("WL", lambda: watch(ctx.get("watch")))
    add("ARM", lambda: "ARM|" + str((ctx.get("arm") or {}).get("home") or (ctx.get("arm") or {}).get("cap") or "")[:300] if ctx.get("arm") else None)
    age = ctx.get("age") or {}
    add("AGE", lambda: "AGE|%s%s" % (str(age.get("line") or "ok")[:300], "|FEED " + str(age["feed"])[:300] if age.get("feed") else "") if age else None)
    if ctx.get("healthy") is not None:
        out.append("OK%d" % ctx["healthy"])
    out.append("SCR|parts %d/%d%s" % (total[0] - len(none), total[0], "|no data " + " ".join(none) if none else ""))
    import page_copy
    return page_copy.clean("\n".join(out)).split("\n")   # an error text of the exchange may carry an account id: masked like in the page copy

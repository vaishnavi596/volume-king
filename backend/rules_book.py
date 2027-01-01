"""B724 (owner 30 Dec 20:11 / 20:20 / 20:56): the ONE list of every rule that buys and sells, each with its fixed number, and every record-only line.

Home's cards, the one-button report and the crypto page all take number, name, today and total from here, so the same rule never has two names or two sums.
Numbers are fixed for ever: a new rule takes the next free number (18 on), a stopped rule keeps its own and nobody gets it again (tests/test_v3_b724_rules_book.py goes red).
Nothing here trades, changes a setting or writes a file: `collect` only reads states that other parts have already loaded.

Today = closed trades of the day. Total = closed trades since the rule began plus the running result of the open ones - for every rule alike, Demo included."""
import re
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
RUPEE, DOLLAR = "₹", "$"

# (number, key, name, group, kind). kind: paper = trades by itself on paper, hand = only on the owner's press, demo = Delta's play money
RULES = (
    (1, "main", "मुख्य बोट", "EQ", "paper"),
    (2, "strict", "09:31 वाले शेयर", "EQ", "paper"),
    (3, "oneway", "एक तरफ़ा दिन", "EQ", "paper"),
    (4, "hold", "शेयर रखो", "HOLD", "paper"),
    (5, "five", "रोज़ पक्के 5", "EQ", "paper"),
    (6, "m931", "3 गुना वाला (पुराना)", "EQ", "paper"),
    (7, "c_hedge", "क्रिप्टो हेज", "CR", "paper"),
    (8, "c_auto", "क्रिप्टो ऑटो बोट", "CR", "paper"),
    (9, "weekend", "शनिवार-रविवार टूल", "CR", "hand"),
    (10, "g_hedge", "सोना हेज", "GO", "paper"),
    (11, "g_auto", "सोना ऑटो बोट", "GO", "paper"),
    (12, "s_hedge", "चाँदी हेज", "SI", "paper"),
    (13, "s_auto", "चाँदी ऑटो बोट", "SI", "paper"),
    (14, "d_sol", "Demo SOL हेज", "DEMO", "demo"),
    (15, "d_eth", "Demo ETH हेज", "DEMO", "demo"),
    (16, "d_btc", "Demo BTC रुझान", "DEMO", "demo"),
    (17, "d_gold", "Demo सोना 2 गुना", "DEMO", "demo"),
    (18, "side70", "60-70% वाला", "EQ", "paper"),   # B729 (owner 31 Dec 09:19)
    (19, "today", "आज की चाल", "EQ", "paper"),   # B739 (owner 1 Jan 2027 14:13)
)
STOPPED = ()   # numbers of rules that no longer run: they stay in RULES, their number is never given again
GROUPS = (("EQ", "शेयर के ऑप्शन", RUPEE), ("HOLD", "शेयर रखो", RUPEE), ("CR", "क्रिप्टो BTC ETH SOL", DOLLAR), ("GO", "सोना", DOLLAR), ("SI", "चाँदी", DOLLAR), ("DEMO", "Demo (नकली पैसा)", DOLLAR))
COINS = {"CR": ("BTC", "ETH", "SOL"), "GO": ("GOLD",), "SI": ("SILVER",)}

# Record only - never a trade. (number, source, code, name). source: duel = a line beside the main bot, kind = a paper twin, mark = a day count of an old filter,
# track = a crypto book of its own, own = its own place in a state file
RECORDS = (
    (1, "duel", "o", "वही सौदे 1 लॉट पर"), (2, "duel", "r", "वही सौदे उल्टे, 5/5"), (3, "duel", "b", "एक दिशा वाले नियम ने रोके"), (4, "duel", "w", "स्टॉप 15, टारगेट 5"),
    (5, "duel", "p", "स्टॉप 10, टारगेट 5"), (6, "duel", "q", "स्टॉप 10, टारगेट 7"), (7, "duel", "x", "5 मिनट पर निकलना"), (8, "duel", "lk", "3% पर ताला, 0.5 लौटे तो बाहर"),
    (9, "duel", "s", "₹500 पर दिन रुकता तो"), (10, "duel", "s2", "₹500 या -₹1,000 पर रुकता तो"), (11, "duel", "f2", "रोज़ पहले 2 सौदे"), (12, "duel", "m4", "1-2-4, पहले फ़ायदे तक"),
    (13, "duel", "m6", "1-3-6, पहले फ़ायदे तक"), (14, "duel", "n4", "1-2-4, हर हार पर"), (15, "duel", "z", "पुराने 4 नाम"),
    (16, "kind", "I", "वही सौदा उल्टा, 7/5"), (17, "kind", "S", "सीधा जुड़वाँ (पुराना)"), (18, "kind", "CS", "संकेत पर तुरंत, सीधा"), (19, "kind", "CI", "संकेत पर तुरंत, उल्टा"),
    (20, "kind", "TR", "रुझान वाले दिन"), (21, "kind", "WV", "भार वाले वोट"), (22, "kind", "PB", "वापसी पर ख़रीद"), (23, "kind", "AP", "3% पर स्टॉप ख़रीद भाव पर"),
    (24, "kind", "P5", "स्टॉप 5, टारगेट 5"), (25, "kind", "P8", "स्टॉप 8, टारगेट 5"), (26, "kind", "VS", "नाम की चाल से स्टॉप"), (27, "kind", "LF", "कम सौदे, 09:45 से 11:00"),
    (28, "kind", "LI", "कम सौदे, उल्टा"), (29, "kind", "SB", "सबसे मज़बूत एक डिब्बा"), (30, "kind", "PG", "प्रीमियम की शर्त ने रोके"), (31, "kind", "MS", "न भरे ऑर्डर"),
    (32, "kind", "N1", "5 मिनट की चाल साथ हो"), (33, "kind", "N2", "चाल साथ, 0.03 से 0.15%"), (34, "kind", "BO", "पुराने भार"), (35, "kind", "BW", "बराबर भार"),
    (36, "kind", "RX", "दिशा और आगे की जाँच, दोनों रोकतीं"), (37, "kind", "HD", "दिन रुकने के बाद के सौदे"),
    (38, "mark", "C1", "पुराना डेटा"), (39, "mark", "C2", "स्टॉप के बाद दोबारा"), (40, "mark", "C3", "दिन के उल्टा"), (41, "mark", "C4", "बीच का ज़ोन"), (42, "mark", "C5", "डिब्बे असहमत"),
    (43, "mark", "C6", "अनुपात"), (44, "mark", "C7", "डेल्टा उल्टा"), (45, "mark", "C8", "20 मिनट में दोबारा"), (46, "mark", "C9", "T उल्टा"), (47, "mark", "BE", "2.5% पर स्टॉप ख़रीद भाव पर"),
    (48, "track", "anmol_nostop", "हेज, बिना स्टॉप"), (49, "track", "anmol_guard", "हेज, रुझान की रोक"), (50, "track", "safe30_stop", "हेज 30%, स्टॉप के साथ"), (51, "track", "safe30_nostop", "हेज 30%, बिना स्टॉप"),
    (52, "track", "filter3_rec", "ऑटो बोट, 4 में से 3 वोट"), (53, "track", "f3_rr2", "ऑटो बोट, टारगेट 2 गुना"), (54, "track", "f3_rr3", "ऑटो बोट, टारगेट 3 गुना"),
    (55, "own", "gold_rule", "सोने का अपना नियम"), (56, "own", "weekend_rule", "शनिवार-रविवार का अपना नियम"), (57, "own", "demo_cmp", "Demo SOL की पेपर बराबरी"), (58, "own", "demo_p5", "SOL 5x, 30% रेंज"),
    (59, "own", "table", "सब नियम, सब कॉइन (Demo तालिका)"), (60, "own", "pair", "09:31 की हेज जोड़ी"), (61, "own", "second", "स्टॉप के बाद दूसरा सौदा"), (62, "own", "equal", "हर सौदे में बराबर पैसा"),
    (63, "own", "ow75", "एक तरफ़ा दिन, 7/5 पर"), (64, "own", "miss", "09:31 के छूटे सौदे"),
)
KIND_OF_DUEL = {"I5": "r", "RD": "b", "S15": "w", "S10": "q", "X5": "x", "L3": "lk", "O4": "z"}   # these twins are counted inside a main-bot line, not a second time
MAIN_TRACKS = ("filter_bot", "policy", "anmol_stop")   # the crypto books that ARE rules 7, 8, 10-13

NAMES = {r[1]: r[2] for r in RULES}
NUM = {r[1]: r[0] for r in RULES}


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def day_of(t):
    return datetime.fromtimestamp(t, IST).strftime("%Y-%m-%d")


def hm(t):
    return datetime.fromtimestamp(t, IST).strftime("%H:%M")


def _row(key, **kw):
    no, k, nm, g, kd = next(r for r in RULES if r[1] == key)
    out = {"no": no, "k": k, "nm": nm, "g": g, "kd": kd, "cur": RUPEE if g in ("EQ", "HOLD") else DOLLAR, "on": None, "op": 0, "m": 0, "n": 0, "w": 0, "d": 0, "u": 0, "t": 0, "tn": 0, "tw": 0,
           "since": None, "pos": []}
    out.update(kw)
    dp = 0 if out["cur"] == RUPEE else 2
    for f in ("m", "d", "u", "t"):
        out[f] = round(out[f] or 0, dp) if dp else int(round(out[f] or 0))
    return out


# ---- shares ----
def _why(r):
    r = str(r or "")
    return "S" if "STOP" in r or "LOSS" in r else "T" if "TARGET" in r else "R" if "TRAIL" in r else "E" if "TIME" in r or "15" in r or "DAY" in r else "H"


def _order(o):
    """One trade of the main book: [name, side + strike, from, to, bought at, sold / now, why, net, lots, 'हाथ']."""
    return {"s": o.get("symbol"), "t0": o.get("opened_at"), "t1": o.get("closed_at"), "in": o.get("entry"), "out": o.get("exit"), "px": o.get("ltp"), "why": _why(o.get("reason")) if o.get("closed_at") else None,
            "net": o.get("net_pnl") if o.get("closed_at") else o.get("floating_pnl"), "lots": o.get("lots")}


def main_row(inp, now):
    """Rule 1. Its total comes from the bot's own count (since 24 Dec, real lots), today's trades from the order book; hand trades are kept apart inside it."""
    m = inp.get("main") or {}
    du = m.get("duel") or {}
    day, ids, taps = day_of(now), set(m.get("ids") or []), set(m.get("taps") or [])
    od = [o for o in m.get("orders") or [] if isinstance(o, dict) and o.get("status") in ("OPEN", "CLOSED")]
    bot = lambda o: (o.get("id") in ids or bool(o.get("tag"))) and o.get("id") not in taps   # the bot labels every trade of its own; a ticket or a tap on the board is the owner's hand
    mine = [o for o in od if bot(o)]
    hand = [o for o in od if not bot(o)]
    opened = [o for o in mine if o.get("status") == "OPEN"]
    done = [o for o in mine if o.get("status") == "CLOSED" and num(o.get("closed_at")) and day_of(o["closed_at"]) == day]
    u = sum(o["floating_pnl"] for o in opened if num(o.get("floating_pnl")))
    k = "a" if "a" in (du.get("tot") or {}) else "o"
    tot = (du.get("tot") or {}).get(k) or [0, 0, 0.0]
    v = [x for x in list((du.get(k) or {}).values()) if num(x)]
    net = [o["net_pnl"] for o in done if num(o.get("net_pnl"))]
    row = _row("main", on=bool(m.get("on")), op=len(opened), m=sum(o.get("invested") or 0 for o in opened), n=len(net), w=sum(1 for x in net if x > 0), d=sum(net), u=u,
               t=tot[2] + sum(v) + u, tn=tot[0] + len(v), tw=tot[1] + sum(1 for x in v if x > 0), since=m.get("since") or "2026-12-24",
               pos=[_order(o) for o in opened], done=[_order(o) for o in done])
    ho = [o for o in hand if o.get("status") == "OPEN"]
    hd = [o for o in hand if o.get("status") == "CLOSED" and num(o.get("closed_at")) and day_of(o["closed_at"]) == day]
    hn = [o["net_pnl"] for o in hd if num(o.get("net_pnl"))]
    row["hand"] = {"op": len(ho), "m": int(round(sum(o.get("invested") or 0 for o in ho))), "n": len(hn), "w": sum(1 for x in hn if x > 0), "d": int(round(sum(hn))),
                   "u": int(round(sum(o["floating_pnl"] for o in ho if num(o.get("floating_pnl"))))), "pos": [_order(o) for o in ho], "done": [_order(o) for o in hd]}
    h = m.get("held")
    row["held"] = {"t": h.get("t"), "why": h.get("why"), "net": h.get("net")} if isinstance(h, dict) else None
    row["l136"] = m.get("l136") or {}
    row["names"], row["old4"] = list(m.get("names") or []), bool(m.get("old4"))
    row["next"] = m.get("next")
    row["sw"] = m.get("sw") or {}
    row["shut"], row["unm"] = m.get("shut"), m.get("unm")   # B729: the side whose votes weigh nothing today; the names the evening could not measure
    row["run"] = m.get("run")   # B738: days in a row that closed at a loss
    return row


def _mb_trade(t):
    return {"s": "%s %s %s" % (t.get("n"), ("%g" % t["k"]) if num(t.get("k")) else "-", t.get("s")), "t0": t.get("t0"), "t1": t.get("t1"), "in": t.get("in"), "out": t.get("out"), "px": t.get("px"),
            "why": _why(t.get("why")) if t.get("st") == "out" else None, "net": t.get("net"), "lots": 1}


def morning_row(key, s, now, on=True):
    """Rules 2, 5 and 6: the raw state of a 09:31 bot (morning_pick). Only trades of its paper book count (they have an id)."""
    if not isinstance(s, dict) or s.get("v") != 1:
        return _row(key, on=on, wait=1)
    day = s.get("day") or {}
    tr = [t for t in day.get("trades") or [] if t.get("id")]
    op = [t for t in tr if t.get("st") == "open"]
    done = [t for t in tr if t.get("st") == "out" and num(t.get("t1")) and day_of(t["t1"]) == day_of(now)]
    cl = [x for x in list(s.get("closed") or []) if x.get("real")]
    u = sum(t["net"] for t in op if num(t.get("net")))
    out = _row(key, on=on, op=len(op), m=sum(t.get("money") or 0 for t in op), n=len(done), w=sum(1 for t in done if t["net"] > 0), d=sum(t["net"] for t in done), u=u,
               t=sum(x["net"] for x in cl) + u, tn=len(cl), tw=sum(1 for x in cl if x["net"] > 0), since=s.get("since"), pos=[_mb_trade(t) for t in op], done=[_mb_trade(t) for t in done])
    out["st"] = day.get("st") if day.get("d") == day_of(now) else "wait"
    return out


def oneway_row(s, now):
    if not isinstance(s, dict) or s.get("v") != 1:
        return _row("oneway", on=True, wait=1)
    day, tot = s.get("day") or {}, s.get("tot") or {}
    t = day.get("t") or {}
    op = t.get("st") == "open"
    done = t.get("st") == "out" and num(t.get("t1")) and day_of(t["t1"]) == day_of(now)
    one = {"s": "NIFTY %s %s" % (("%g" % t["k"]) if num(t.get("k")) else "-", t.get("s")), "t0": t.get("t0"), "t1": t.get("t1"), "in": t.get("in"), "out": t.get("out"), "px": t.get("px"),
           "why": _why(t.get("why")) if done else None, "net": t.get("net"), "lots": 1}
    u = t.get("net") or 0 if op else 0
    return _row("oneway", on=bool(s.get("on")), op=int(op), m=t.get("money") if op else 0, n=int(bool(done)), w=int(bool(done and t["net"] > 0)), d=t["net"] if done else 0, u=u, t=(tot.get("sum") or 0) + u,
                tn=tot.get("n") or 0, tw=tot.get("w") or 0, since=s.get("since"), pos=[one] if op else [], done=[one] if done else [], live=1)


def side70_row(s, now, key="side70"):
    """Rules 18 and 19 (B739, the same shape of state): several trades at a time, one in a name."""
    if not isinstance(s, dict) or s.get("v") != 1:
        return _row(key, on=True, wait=1)
    tot, today = s.get("tot") or {}, day_of(now)
    one = lambda t, live: {"s": "%s %s %s" % (t.get("n"), ("%g" % t["k"]) if num(t.get("k")) else "-", t.get("s")), "t0": t.get("t0"), "t1": None if live else t.get("t1"), "in": t.get("in"), "out": t.get("out"),
                           "px": t.get("px"), "why": None if live else {"STOP_25": "S", "SHARE_50": "V", "MOVE_BACK": "V"}.get(t.get("why")) or _why(t.get("why")), "net": t.get("net"), "lots": 1}
    op = [t for t in list((s.get("open") or {}).values()) if t.get("st") == "open"]
    done = [t for t in list((s.get("day") or {}).get("done") or []) if num(t.get("t1")) and day_of(t["t1"]) == today]
    u = sum(t.get("net") or 0 for t in op)
    return _row(key, on=bool(s.get("on")), op=len(op), m=sum(t.get("money") or 0 for t in op), n=len(done), w=sum(1 for t in done if t["net"] > 0), d=sum(t["net"] for t in done), u=u,
                t=(tot.get("sum") or 0) + u, tn=tot.get("n") or 0, tw=tot.get("w") or 0, since=s.get("since"), pos=[one(t, 1) for t in op], done=[one(t, 0) for t in done], live=1)


def hold_row(st, now):
    """Rule 4, shares bought and kept (momentum_paper's file)."""
    if not isinstance(st, dict) or st.get("v") != 1:
        return _row("hold", on=None, wait=1)
    pos = list((st.get("pos") or {}).values())
    val = (st.get("cash") or 0) + sum(p["q"] * p["px"] for p in pos)
    eq = st.get("eq") or []
    today = day_of(now)
    d = eq[-1][1] - eq[-2][1] if len(eq) > 1 and str(eq[-1][0])[:10] == today else 0
    chg = sorted(((p["sym"], round(100.0 * (p["px"] / p["buy"] - 1))) for p in pos if p.get("buy")), key=lambda x: x[1])
    out = _row("hold", on=True, op=len(pos), m=sum(p.get("cost") or 0 for p in pos), d=d, u=0, t=val - (st.get("cap") or 0), since=st.get("start"))
    out.update(v=int(round(val)), low=[list(x) for x in chg[:3]], top=[list(x) for x in chg[::-1][:1]], at=str(eq[-1][0])[:10] if eq else None)
    return out


# ---- crypto, gold, silver ----
def _ladder(c, sd, s, new):
    return {"s": "%s %s" % (c, "LONG" if s == "L" else "SHORT"), "n": sd.get("n") or 0, "max": sd.get("max"), "net": sd.get("upnl") or 0, "in": sd.get("avg"), "stop": sd.get("stop"), "tp": sd.get("tp"), "new": 1 if new else 0}


def _today_rows(st, coins, tracks, now):
    day = day_of(now)
    return [r for r in st.get("recent") or [] if r.get("coin") in coins and r.get("track") in tracks.get(r.get("coin"), ()) and num(r.get("t")) and num(r.get("pnl")) and day_of(r["t"]) == day]


def crypto_rows(st, now):
    """Rules 7, 8, 10-13 out of the crypto service's state file: the hedge of a coin = its own ladder + the new rule's book, the auto bot = filter_bot."""
    if not isinstance(st, dict) or not st.get("coins"):
        return [_row(k, on=None, wait=1) for k in ("c_hedge", "c_auto", "g_hedge", "g_auto", "s_hedge", "s_auto")]
    by = {c.get("coin"): c for c in st["coins"]}
    sett = st.get("settings") or {}
    run = bool(st.get("running", True))
    out = []
    for g, hk, ak in (("CR", "c_hedge", "c_auto"), ("GO", "g_hedge", "g_auto"), ("SI", "s_hedge", "s_auto")):
        cs = [by[c] for c in COINS[g] if c in by]
        for key, part in ((hk, "mine"), (ak, "auto")):
            op, m, u, t, tn, on, pos, off = 0, 0.0, 0.0, 0.0, 0, False, [], []
            tracks = {}
            for c in cs:
                nm = c["coin"]
                books = [((c.get("tracks") or {}).get("filter_bot") or {}, 0)] if part == "auto" else [(c.get("mine") or {}, 0), (c.get("policy") or {}, 1)]
                tracks[nm] = ("filter_bot",) if part == "auto" else ((c.get("mine") or {}).get("track"), "policy")
                if part == "auto":
                    o = bool(((sett.get("coin_fb") or {}).get(nm) or {}).get("on", True))
                else:
                    o = bool(((sett.get("coin_cfg") or {}).get(nm) or {}).get("on", True)) or any(((c.get("policy") or {}).get(s) or {}).get("on") for s in ("L", "S"))
                on = on or o
                if not o:
                    off.append(nm)
                for bk, new in books:
                    for s in ("L", "S"):
                        sd = bk.get(s) or {}
                        t += sd.get("net") or 0
                        tn += (sd.get("cycles") or 0) if part != "auto" else (sd.get("cycles") or 0)
                        if sd.get("open"):
                            op += 1
                            m += sd.get("margin") or 0
                            u += sd.get("upnl") or 0
                            pos.append(_ladder(nm, sd, s, new))
            tr = _today_rows(st, [c["coin"] for c in cs], tracks, now)
            fresh = day_of(st.get("at") or 0) == day_of(now)
            r = _row(key, on=run and on, op=op, m=m, u=u, t=t, tn=tn, tw=None, n=len(tr), w=sum(1 for x in tr if x["pnl"] > 0),
                     d=sum((c.get("day") or {}).get(part) or 0 for c in cs) if fresh else 0, pos=pos)
            if off:
                r["off"] = off
            if part == "mine":
                r["new"] = [c["coin"] for c in cs if any(((c.get("policy") or {}).get(s) or {}).get("on") for s in ("L", "S"))]
                r["old"] = [c["coin"] for c in cs if c["coin"] not in r["new"]]
            r["at"] = st.get("at")
            out.append(r)
    return out


def weekend_row(st, now):
    w = (st or {}).get("weekend") or {}
    if not w:
        return _row("weekend", on=None, wait=1)
    tot, this = w.get("tot") or {}, w.get("this") or {}
    pos = [p for p in w.get("pos") or [] if isinstance(p, dict) and p.get("kind") == "hand"]   # the tool's own rule is record only
    day = day_of(now)
    done = [r for r in w.get("recent") or [] if isinstance(r, dict) and num(r.get("pnl")) and num(r.get("end")) and day_of(r["end"]) == day]
    u = this.get("open") or 0
    out = _row("weekend", on=bool(w.get("on")), op=len(pos), m=sum(p.get("size") or 0 for p in pos), u=u, t=(tot.get("net") or 0) + u, tn=tot.get("n") or 0, tw=tot.get("win") or 0,
               n=len(done), w=sum(1 for r in done if r["pnl"] > 0), d=sum(r["pnl"] for r in done), pos=[{"s": "%s %s" % (p.get("coin"), "LONG" if p.get("side") == "L" else "SHORT"), "net": p.get("pnl") or 0, "in": p.get("px")} for p in pos])
    out.update(win=w.get("start"), inside=bool(w.get("inside")))
    return out


def demo_rows(demo, rules, now):
    out = []
    day = day_of(now)

    def today(d, *ks):
        d = d or {}
        return sum(d.get(k) or 0 for k in ks) if d.get("d") == day else 0

    def hedge(key, st, coin, on):
        if not isinstance(st, dict) or not st.get("sides"):
            return _row(key, on=None, wait=1)
        op, u, t, tn, m, pos = 0, 0.0, 0.0, 0, 0.0, []
        for s in ("L", "S"):
            sd = st["sides"].get(s) or {}
            t += sd.get("pnl") or 0
            tn += sd.get("cycles") or ((sd.get("tp_n") or 0) + (sd.get("stops") or 0))
            if sd.get("open"):
                op += 1
                u += sd.get("open_net") or 0
                m += (sd.get("warn") or {}).get("used") or 0
                pos.append({"s": "%s %s" % (coin, "LONG" if s == "L" else "SHORT"), "n": sd.get("n") or 0, "max": sd.get("max"), "net": sd.get("open_net") or 0, "in": sd.get("avg"), "stop": sd.get("stop"), "tp": sd.get("tp")})
        tr = [x for x in st.get("trades") or [] if num(x.get("t")) and num(x.get("pnl")) and day_of(x["t"]) == day]
        return _row(key, on=bool(on), op=op, u=u, t=t + u, tn=tn, tw=None, n=len(tr), w=sum(1 for x in tr if x["pnl"] > 0), d=today(st.get("day"), "L", "S"), pos=pos, hit=bool(st.get("day_hit")))

    out.append(hedge("d_sol", demo, "SOL", (demo or {}).get("demo_on")))
    eth = (rules or {}).get("eth")
    out.append(hedge("d_eth", eth, "ETH", (eth or {}).get("on")))
    for key, k, coin in (("d_btc", "btc", "BTC"), ("d_gold", "gold", "GOLD")):
        st = (rules or {}).get(k)
        if not isinstance(st, dict):
            out.append(_row(key, on=None, wait=1))
            continue
        p = st.get("pos")
        u = (st.get("upnl") or 0) if p else 0
        side = p.get("side") if isinstance(p, dict) else None
        d = today(st.get("day"), "pnl")
        out.append(_row(key, on=bool(st.get("on")), op=int(bool(p)), u=u, t=(st.get("pnl") or 0) + u, tn=st.get("trades") or 0, tw=st.get("wins") or 0, d=d,
                        pos=[{"s": "%s %s" % (coin, {"L": "LONG", "S": "SHORT"}.get(side, side or "")), "net": u}] if p else [], hit=bool(st.get("day_hit"))))
    for r in out:
        src = demo if r["k"] == "d_sol" else rules
        if isinstance(src, dict) and src.get("at"):
            r["at"] = int(src["at"])
    return out


# ---- everything ----
def _safe(key, fn, *a):
    """One broken state never takes the others off Home: that rule alone says so."""
    try:
        return fn(*a)
    except Exception as exc:
        return dict(_row(key, on=None), err=type(exc).__name__)


def service_rows(inp, now):
    """The rules that live in files of their own (4 and 7 to 17). The gateway keeps this answer for some seconds, never the parsed files."""
    rows = [_safe("hold", hold_row, inp.get("hold"), now)]
    try:
        rows += crypto_rows(inp.get("crypto"), now)
    except Exception as exc:
        rows += [dict(_row(k, on=None), err=type(exc).__name__) for k in ("c_hedge", "c_auto", "g_hedge", "g_auto", "s_hedge", "s_auto")]
    rows.append(_safe("weekend", weekend_row, inp.get("crypto"), now))
    try:
        rows += demo_rows(inp.get("demo"), inp.get("delta"), now)
    except Exception as exc:
        rows += [dict(_row(k, on=None), err=type(exc).__name__) for k in ("d_sol", "d_eth", "d_btc", "d_gold")]
    return rows


def fund_block(inp, now):
    """B732 (owner 31 Dec 12:26): the crypto sides against liquidation for the warning on Home: Demo's accounts first (there money can really be moved), then paper.
    Money, need and distance come ready from the services (crypto_engine.fund_row); None = no service sends them yet."""
    cr, demo, eth = inp.get("crypto") or {}, inp.get("demo") or {}, (inp.get("delta") or {}).get("eth") or {}
    rows, seen = [], False
    for st, no, on, at in ((demo, 14, demo.get("demo_on"), demo.get("at")), (eth, 15, eth.get("on"), (inp.get("delta") or {}).get("at"))):
        sides = st.get("sides") or {}
        two = {s: (sides.get(s) or {}).get("fund") for s in ("L", "S")}
        seen = seen or any("fund" in (sides.get(s) or {}) for s in ("L", "S"))
        for s, o in (("L", "S"), ("S", "L")):
            r, other = two[s], two[o]
            if on and isinstance(r, dict):
                spare = int(other["have"] - other["need"]) if isinstance(other, dict) else 0
                rows.append(dict(r, no=no, at=at, **({"spare": spare} if r["lv"] and spare >= 5 else {})))
    if isinstance(cr.get("funds"), list):
        seen = True
        nos = {c: NUM[{"CR": "c_hedge", "GO": "g_hedge", "SI": "s_hedge"}[g]] for g, cs in COINS.items() for c in cs}
        rows += [dict(r, no=nos.get(r.get("c")), at=cr.get("at")) for r in cr["funds"] if isinstance(r, dict)]
    if not seen:
        return None
    rows.sort(key=lambda r: (r["b"] != "demo", -r["lv"], r.get("left", 99.0), r["no"], r["s"]))
    return {"rows": rows, "tab": cr.get("fund_tab") or {}}


def collect(inp, now, full=False):
    """inp: main {on, ids, taps, orders, duel, held, l136, names, old4, next, sw, since}, strict / five / m931 / oneway / side70 / today / hold = raw states, crypto / demo / delta = the services' state.json
    (or svc = service_rows made a moment ago). full = with today's closed trades one by one (the report); Home has them in its order book."""
    rows = [_safe("main", main_row, inp, now), _safe("strict", morning_row, "strict", inp.get("strict"), now), _safe("oneway", oneway_row, inp.get("oneway"), now),
            _safe("five", morning_row, "five", inp.get("five"), now), _safe("m931", morning_row, "m931", inp.get("m931"), now), _safe("side70", side70_row, inp.get("side70"), now), _safe("today", side70_row, inp.get("today"), now, "today")] + [dict(r) for r in inp.get("svc") or service_rows(inp, now)]
    if not full:
        for r in rows:
            r.pop("done", None)
            if r["g"] in ("CR", "GO", "SI", "DEMO"):
                r["pos"] = [{k: x[k] for k in ("s", "n", "net", "new") if x.get(k) is not None} for x in r["pos"]]
        rows[0]["hand"] = dict(rows[0].get("hand") or {}, done=len((rows[0].get("hand") or {}).get("done") or []))
    rows.sort(key=lambda r: r["no"])
    tot = []
    for g, nm, cur in GROUPS:
        rs = [r for r in rows if r["g"] == g]
        x = {"g": g, "nm": nm, "cur": cur, "op": sum(r["op"] for r in rs), "m": sum(r["m"] for r in rs), "d": sum(r["d"] for r in rs), "u": sum(r["u"] for r in rs), "t": sum(r["t"] for r in rs),
             "bad": sum(1 for r in rs if r.get("wait") and r["on"] is None or r.get("err"))}
        if g == "EQ":   # hand trades sit inside rule 1's card, with their own mark; today's sum counts them too
            h = rs[0].get("hand") or {}
            for f in ("op", "m", "d", "u"):
                x[f] += h.get(f) or 0
            x["t"] += (h.get("d") or 0) + (h.get("u") or 0)
        for f in ("m", "d", "u", "t"):
            x[f] = round(x[f], 2) if cur == DOLLAR else int(round(x[f]))
        tot.append(x)
    fund = inp.get("fund")
    if "fund" not in inp:
        fund = _fund_safe(inp, now)
    stop = inp.get("stop") or {}
    if stop.get("on"):   # B726: the owner's one button; the shares held, Demo and trades by hand are not under it
        for r in rows:
            if r["kd"] == "paper" and r["k"] != "hold" and r["on"]:
                r["halt"] = 1
    return {"v": 1, "at": int(now), "stop": {"on": bool(stop.get("on")), "at": stop.get("at")} if stop else None, "rows": rows, "tot": tot, "fund": fund, "on": [sum(1 for r in rows if r["on"] and r["kd"] == k) for k in ("paper", "demo", "hand")],
            "rec": [sum(1 for r in RECORDS if r[1] in ("duel", "kind", "mark") or r[0] >= 60), sum(1 for r in RECORDS if r[1] in ("track", "own") and r[0] < 60)]}


def _fund_safe(inp, now):
    try:
        return fund_block(inp, now)
    except Exception:   # a broken state takes only the warning, never the list
        return None


MARK = re.compile(r"\b(C\d|BE)[\d.]* (?:रोकता|बचाता) n(\d+) ([+-]?\d+)")


def records(inp, now, duel=None, kinds=None, marks=None):
    """Every record-only line: [number, name, cur, today n, today won, today sum, total n, total won, total sum, note]. None = that figure is not kept.
    duel = auto_bot.duel_view, kinds = auto_bot.kind_stats of today, marks = the text line of auto_bot.loss_c_lines."""
    day, cr = day_of(now), inp.get("crypto") or {}
    mk = {m[0]: (int(m[1]), int(m[2])) for m in MARK.findall(marks or "")}
    m9 = [inp.get(k) for k in ("strict", "five", "m931") if isinstance(inp.get(k), dict)]
    closed = [x for s in m9 for x in list(s.get("closed") or [])]
    ow = (inp.get("oneway") or {}) if isinstance(inp.get("oneway"), dict) else {}

    def rows9(rows, key="net"):
        rows = [r for r in rows if num(r.get(key))]
        td = [r[key] for r in rows if r.get("d") == day]
        return [len(td), sum(1 for x in td if x > 0), sum(td), len(rows), sum(1 for r in rows if r[key] > 0), sum(r[key] for r in rows)]

    def one(no, src, code):
        if src == "duel":
            v = (duel or {}).get(code)
            return None if not v else [v["n"] - v["open"], v["w"], v["net"], v["tn"], v["tw"], v["tnet"]] + ([str(v["from"])[5:]] if v.get("from") else [])
        if src == "kind":
            v = (kinds or {}).get(code) or [0, 0, 0]
            return None if kinds is None else [v[0], v[1], v[2], None, None, None]
        if src == "mark":
            v = mk.get(code) or (0, 0)
            return None if marks is None else [v[0], None, v[1], None, None, None]
        if src == "track":
            t = cr.get("filter3") if code == "filter3_rec" else (cr.get("fb_lines") or {}).get(code) or (cr.get("tracks") or {}).get(code)
            if not isinstance(t, dict):
                return None
            td = [r["pnl"] for r in cr.get("recent") or [] if r.get("track") == code and num(r.get("pnl")) and num(r.get("t")) and day_of(r["t"]) == day]
            return [len(td), sum(1 for x in td if x > 0), sum(td), t.get("cycles"), None, t.get("net")]
        if code in ("gold_rule", "weekend_rule"):
            t = ((cr.get("gold_rule") or {}).get("tot") if code == "gold_rule" else (cr.get("weekend") or {}).get("rule"))
            if t is None:
                return None
            p = (cr.get("gold_rule") or {}).get("pos") if code == "gold_rule" else None
            return [None, None, None, t.get("n"), t.get("win"), t.get("net")] + (["%s खुला %+.2f" % ({"L": "LONG", "S": "SHORT"}.get(p.get("side"), "?"), p.get("pnl") or 0)] if p else [])
        if code == "demo_cmp":
            c = (inp.get("demo") or {}).get("cmp")
            return None if not c else [None, None, None, sum((v.get("tp") or 0) + (v.get("stops") or 0) for v in c.values()), None, sum(v.get("net") or 0 for v in c.values())]
        if code == "demo_p5":
            c = (inp.get("demo") or {}).get("p5")
            return None if not c else [None, None, None, (c.get("tp") or 0) + (c.get("stops") or 0), None, c.get("net")]
        if code == "table":
            t = ((inp.get("delta") or {}).get("table") or {}).get("rows")
            return None if not t else [None, None, None, None, None, None, " / ".join("%s %s" % (c[:3], " ".join("%s%+.1f" % ({"trend": "tr"}.get(k, k), x) for k, x in v.items() if num(x))) for c, v in t.items())]
        if code == "pair":
            return rows9([r for r in closed if r.get("real")], "h")
        if code == "second":
            return rows9([r for r in closed if r.get("two")])
        if code == "equal":
            return rows9([r for r in closed if r.get("real")], "eq")
        if code == "miss":
            return rows9([r for r in closed if not r.get("real") and not r.get("two")])
        if code == "ow75":
            t = ow.get("tot") or {}
            return [None, None, None, t.get("n") or 0, None, t.get("s75") or 0] if ow else [0, 0, 0, 0, 0, 0]
        return None

    out = []
    for no, src, code, nm in RECORDS:
        dol = src == "track" or code in ("gold_rule", "weekend_rule", "demo_cmp", "demo_p5", "table")
        try:
            v = one(no, src, code)
        except Exception as exc:
            v = [None] * 6 + ["पढ़ नहीं सके: " + type(exc).__name__]
        v = list(v) if v is not None else [None] * 6 + ["अभी कुछ नहीं"]
        for i in (2, 5):
            if num(v[i]):
                v[i] = round(v[i], 2) if dol else int(round(v[i]))
        out.append([no, nm, DOLLAR if dol else RUPEE] + v[:6] + [v[6] if len(v) > 6 else None])
    return out


def missing(payload):
    """Every number of RULES that is not in the payload (the report's COV line and the test use this same check)."""
    got = [r.get("no") for r in (payload or {}).get("rows") or []]
    return [r[0] for r in RULES if r[0] not in STOPPED and got.count(r[0]) != 1]

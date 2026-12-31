"""B727 (owner 30 Dec 20:23 "क्रिप्टो पेज को भी व्यवस्थित करने का ज़रूरत था", yes 20:55; picture crypto-one-page-wireframe-2026-12-30): ONE crypto page beside the five old ones.

Chips on top: सब / BTC / ETH / SOL / सोना / चाँदी. Every coin's paper hedge, auto bot and (at the bottom, in its own frame, play money, in no sum) its Demo rule, under the owner's fixed numbers
(rule_list.py). Nothing new is decided here: every box, button and question is the old pages' own (crypto_page.CryptoPanel, delta_demo_page.DemoPanel), only the order is new. What is folded is
built when it is opened, so the page stays light; changing the coin shuts what was open, so no press lands on another coin."""
import crypto_page
import delta_demo_page
import delta_rules_page
import fold_mark
import rule_list
from crypto_page import CryptoPanel, METALS, _f, _m, _px

COINS = (("BTC", "BTC"), ("ETH", "ETH"), ("SOL", "SOL"), ("GOLD", "सोना"), ("SILVER", "चाँदी"))
NAME = dict(COINS)
RULE = {"BTC": (7, 8, 16), "ETH": (7, 8, 15), "SOL": (7, 8, 14), "GOLD": (10, 11, 17), "SILVER": (12, 13, None)}   # hedge, auto bot, Demo
DEMO_PART = {"ETH": "eth", "BTC": "btc", "GOLD": "gold"}


def num(x):
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def demo_now(coin, sol, rules):
    """(known?, on?, booked, running, [(side, its words, running)]) of a coin's Demo rule."""
    if coin == "SOL":
        sides, on, ok = (sol or {}).get("sides") or {}, bool((sol or {}).get("demo_on")), bool((sol or {}).get("sides"))
    elif coin == "ETH":
        e = (rules or {}).get("eth") or {}
        sides, on, ok = e.get("sides") or {}, bool(e.get("on")), bool((rules or {}).get("ok"))
    else:
        b = (rules or {}).get(DEMO_PART.get(coin, "")) or {}
        po = b.get("pos")
        run = num(b.get("upnl")) if po else 0.0
        return bool((rules or {}).get("ok")), bool(b.get("on")), num(b.get("pnl")), run, [("LONG" if po.get("side", 0) > 0 else "SHORT", "%s lot @ %s" % (po.get("size"), po.get("entry")), run)] if po else []
    pos = [(n, "औसत %s/%s" % (sides[s].get("n", 0), sides[s].get("max", 0)), num(sides[s].get("open_net"))) for s, n in (("L", "LONG"), ("S", "SHORT")) if (sides.get(s) or {}).get("open")]
    return ok, on, sum(num((sides.get(s) or {}).get("pnl")) for s in ("L", "S")), sum(x[2] for x in pos), pos


class DemoPart(delta_demo_page.DemoPanel):
    """The Demo page cut to one coin (or to its accounts and keys); its loop, questions and forms are the Demo page's own."""

    def __init__(self, *a, **k):
        delta_demo_page.DemoPanel.__init__(self, *a, **k)
        self.coin, self.opened, self.told = None, False, lambda: None
        self.frame.border = self.ft.border.all(2, self.c["GOLD"])

    def show(self, coin, opened):
        self.coin, self.opened, self.every, self.last_sig = coin, opened, 5 if opened else 15, None

    def paint(self):
        self.live.controls = self.body() if self.opened else []
        self.frame.visible = self.opened
        self.fresh_ref = None if self.opened else self.fresh_ref
        self.told()

    def body(self):
        st, rs, coin, c = self.state or {}, self.rules or {}, self.coin, self.c
        rows = [self.t("DEMO • %s • नकली पैसा (Delta testnet)" % (NAME.get(coin) or "खाते और चाबी"), 14, c["GOLD"], True)]
        if coin is None:
            ev = st.get("events") or []
            return rows + self.safe_list(self.keys_box, st) + (self.safe_list(delta_rules_page.rows, self, rs, st, "table") if rs.get("ok") else []) + \
                ([self.fold("events", "Demo की घटनाएँ", [self.t(x, 12, c["MUTED"]) for x in reversed(ev[-10:])])] if ev else [])
        if coin != "SOL" and coin not in DEMO_PART:
            return rows
        if coin != "SOL":
            return rows + self.safe_list(delta_rules_page.rows, self, rs, st, DEMO_PART[coin])
        if not st.get("sides"):
            return rows + [self.t("Demo का हाल अभी नहीं आया: %s" % (st.get("reason") or "डेटा आ रहा है"), 13, c["MUTED"])]
        on, day, bad = bool(st.get("demo_on")), st.get("day") or {}, st.get("safety")
        if bad is not None:
            rows.append(self.t("सुरक्षित ✓" if not bad else "⚠ " + " • ".join(bad), 13, c["GREEN"] if not bad else c["RED"], True))
        if st.get("stale_reason"):
            rows.append(self.t("सर्वर का ताज़ा जवाब नहीं आया (%s) • पुराने अंक" % st["stale_reason"], 12, c["GOLD"]))
        rows += self.safe_list(self.pressed_rows, st) + [self.safe(self.total_line, st), self.safe(self.money_box, st), self.safe(self.mode_row, st)]
        rows += [self.safe(self.side_card, st, s) for s in ("L", "S")] + [self.safe(self.compare_line, st), self.safe(self.p5_line, st)]
        rows.append(self.t("आज का पक्का %s / घाटा सीमा $%.0f%s" % (_m(num(day.get("L")) + num(day.get("S"))), num((st.get("settings") or {}).get("day_loss", 40)), " • सीमा पूरी, आज नया सौदा नहीं" if st.get("day_hit") else ""), 13,
                           c["RED"] if st.get("day_hit") else c["WHITE"]))
        rows.append(self.ft.Row([self.btn("DEMO SOL बंद करो" if on else "DEMO SOL चालू करो", self.ask_onoff), self.btn("DEMO SOL सब काटो", self.ask_close_all, strong=True)], spacing=6))
        return rows + self.safe_list(self.settings_box, st)


class OnePanel(CryptoPanel):
    def __init__(self, ft, page, gw, colors, visible, log_error=None, cache=None, demo_cache=None, hold=None):
        CryptoPanel.__init__(self, ft, page, gw, colors, visible, log_error, cache, "dash", hold=hold)   # "dash": all five coins, the coins' own bots and the auto bot in one answer
        self.settings_host.visible, self.settings_built = False, True
        self.demo = DemoPart(ft, page, gw, colors, visible, log_error, demo_cache, hold=hold)
        self.demo_head = ft.Container()
        self.control = ft.Column([self.live, self.demo_head, self.demo.control], spacing=4)
        self.fresh = False
        self.pick(self.coin(), paint=False)
        self.demo.told = self.demo_came

    def demo_came(self):
        """New Demo figures: the table of all coins shows them too."""
        if self.coin() is None and (self.state or {}).get("coins") and not self.fresh:
            self.paint()
        else:
            self.paint_demo()

    # ---- what is chosen and open
    def coin(self):
        k = self.cache.get("one_coin")
        return k if k in NAME else None

    def is_open(self, k):
        return k in (self.cache.get("one_open") or ())

    def pick(self, coin, paint=True):
        """Another coin: everything that was open shuts."""
        if coin != self.coin() or not paint:
            self.cache["one_open"] = [k for k in self.cache.get("one_open") or () if not paint]
        self.cache["one_coin"] = coin
        self.demo.show(coin, self.is_open("demo") and coin != "SILVER")
        if paint:
            self.redraw(True)

    def flip(self, k):
        o = [x for x in self.cache.get("one_open") or () if x != k]
        self.cache["one_open"] = o if self.is_open(k) else o + [k]
        if k == "demo":
            self.demo.show(self.coin(), self.is_open(k))
        self.redraw(k == "demo")

    def redraw(self, demo=False):
        self.fresh = True   # a tap changes the shape: the page is set anew, never patched onto another coin's boxes
        try:
            self.paint()
            if demo:
                self.demo.paint()
        except Exception as exc:
            self.log_error("crypto_one", exc)
        try:
            self.control.update()
        except Exception:   # not on the screen (yet)
            pass

    def set_live(self, new):
        if self.fresh:
            self.fresh, self.live.controls = False, new
            self.forms_seen = tuple(id(f["ctl"]) for f in self.forms.values())
        else:
            CryptoPanel.set_live(self, new)

    def start(self):
        out = CryptoPanel.start(self)
        self.demo.start()
        return out

    def revive(self):
        a, b = CryptoPanel.revive(self), self.demo.revive()
        return a or b

    # ---- pieces
    def tag(self, no, demo=False):
        c, ft = self.c, self.ft
        return ft.Container(content=ft.Text(str(no), size=11, weight=ft.FontWeight.BOLD, color=c["BG"]), bgcolor=c["GOLD"], border_radius=10, padding=ft.padding.symmetric(horizontal=7, vertical=1))

    def row(self, left, right):
        ft = self.ft
        return ft.Row([ft.Row(left, spacing=5, wrap=True, run_spacing=0, expand=True)] + right, spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def drop(self, key, title, small, body, force=False):
        """A folded part, built only while it is open."""
        ft, c = self.ft, self.c
        op = force or self.is_open(key)
        head = ft.Container(content=self.row([self.t(title, 13, c["WHITE"], True)], [self.t(small, 11, c["MUTED"]), fold_mark.button(ft, op, c["GOLD"], c["PANEL"])]), on_click=lambda e: self.flip(key),
                            padding=ft.padding.only(left=8, right=5, top=4, bottom=4), bgcolor=c["PANEL2"], border_radius=8)
        if not op:
            return head
        try:
            got = body()
        except Exception as exc:
            self.log_error("crypto_one_" + key, exc)
            got = self.t("यह हिस्सा नहीं बना: " + type(exc).__name__, 12, c["RED"])
        return ft.Column([head] + (got if isinstance(got, list) else [got]), spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def col(self, x):
        return self.c["GREEN"] if x > 0 else self.c["RED"] if x < 0 else self.c["MUTED"]

    def figures(self, r):
        """(hedge net, auto net, money in, open sides, booked today) of a coin: closed and running together, fees off."""
        mine, au, pol = r.get("mine") or {}, self.sides_of(r, "filter_bot"), {s: self.pol_side(r, s) for s in ("L", "S")}
        every = [mine.get("L") or {}, mine.get("S") or {}, pol["L"], pol["S"], au.get("L") or {}, au.get("S") or {}]
        opens = [d for d in every if d.get("open")]
        day = r.get("day") or {}
        return (sum(num(d.get("net")) for d in every[:4]), sum(num(d.get("net")) for d in every[4:]), sum(num(d.get("margin")) for d in opens), len(opens), num(day.get("mine")) + num(day.get("auto")))

    def closed(self, st, coin=None):
        mt = {r.get("coin"): (r.get("mine") or {}).get("track") for r in st.get("coins") or []}
        got = [y for y in st.get("recent") or [] if y.get("track") in (mt.get(y.get("coin")), "policy", "filter_bot") and coin in (None, y.get("coin"))]
        return self.box([self.trade_line(x, True) for x in list(reversed(got))[:20]] or [self.t("हाल की सूची में कोई बंद सौदा नहीं", 12, self.c["MUTED"])], pad=8)

    # ---- the page
    def paint(self):
        ft, c, st = self.ft, self.c, self.state or {}
        if not st.get("coins"):
            CryptoPanel.paint(self)
            return
        cur = self.coin()
        chip = lambda k, name: ft.Container(content=self.t(name, 13, c["BG"] if k == cur else c["WHITE"], True), bgcolor=c["GOLD"] if k == cur else c["PANEL2"], border_radius=14, expand=1,
                                            alignment=ft.alignment.center, padding=ft.padding.symmetric(horizontal=2, vertical=7), on_click=lambda e, k=k: self.pick(k))   # noqa: E731
        out = [ft.Row([chip(None, "सब")] + [chip(k, n) for k, n in COINS], spacing=4)]
        if st.get("stale_reason"):
            out.append(self.box([self.t("पिछला डेटा • सर्वर से जवाब नहीं • अपने-आप फिर कोशिश", 13, c["GOLD"], True)]))
        r = next((x for x in st["coins"] if x.get("coin") == cur), None)
        out += self.one_coin(r, st) if r else self.all_coins(st)
        self.set_live(out)
        self.paint_demo()

    def all_coins(self, st):
        ft, c = self.ft, self.c
        figs = {r["coin"]: self.figures(r) for r in st["coins"]}
        s = [sum(f[i] for f in figs.values()) for i in range(5)]
        tile = lambda a, b, col=None: ft.Container(content=ft.Column([self.t(a, 11, c["MUTED"]), self.t(b, 14, col or c["WHITE"], True)], spacing=0), expand=1, padding=6, bgcolor=c["PANEL2"], border_radius=8)   # noqa: E731
        age, on = self.price_age(st), st.get("running")
        cell = lambda x, w, col, bold=True: ft.Container(content=self.t(x, 12, col, bold), width=w, alignment=ft.alignment.center_right)   # noqa: E731
        line = lambda first, cells, tap=None: ft.Container(content=ft.Row([ft.Container(content=first, expand=True)] + cells, spacing=3), on_click=tap, padding=ft.padding.symmetric(vertical=5),   # noqa: E731
                                                           border=ft.border.only(top=ft.border.BorderSide(1, c["BORDER"])) if tap else None)
        w = (62, 66, 58, 58)
        table = [line(self.t("कॉइन", 11, c["MUTED"]), [cell(x, k, c["MUTED"], False) for x, k in zip(("भाव", "हेज", "ऑटो", "Demo"), w)])]
        for r in st["coins"]:
            k, f = r["coin"], figs[r["coin"]]
            ok, _on, bk, run, _pos = demo_now(k, self.demo.state, self.demo.rules) if RULE.get(k, (0, 0, None))[2] else (False, False, 0, 0, [])
            table.append(line(self.t(NAME.get(k, k), 14, c["WHITE"], True), [cell(_px(r.get("px")), w[0], c.get("LIVE", "#7FD1FF"), False), cell(_m(f[0]), w[1], self.col(f[0])), cell(_m(f[1]), w[2], self.col(f[1])),
                                                                             cell(_m(bk + run) if ok else "–", w[3], self.col(bk + run) if ok else c["MUTED"], False)], lambda e, k=k: self.pick(k)))
        table.append(self.t("हेज 7, 10, 12 • ऑटो 8, 11, 13 • Demo 14 से 17 • लाइन दबाने पर वही कॉइन", 11, c["MUTED"]))
        wk, main = st.get("weekend") or {}, st.get("main_track")
        stop = lambda label, col, a: ft.Container(content=ft.ElevatedButton(label, bgcolor=col, color=c["BG"], height=38, style=ft.ButtonStyle(padding=4), on_click=lambda e: self.ask(a)), expand=1)   # noqa: E731
        return [self.box([self.row([self.t("कुल हिसाब • पेपर", 15, c["GOLD"], True)], [self.t(_m(s[0] + s[1]), 17, self.col(s[0] + s[1]), True)]),
                          ft.Row([tile("फ़ंड", "$" + "{:,.0f}".format(self.fund(st)[0])), tile("अभी लगी", "$%.0f" % s[2]), tile("खुले", s[3]), tile("आज कटे", _m(s[4]), self.col(s[4]))], spacing=4),
                          self.t("हेज %s • ऑटो बोट %s • भाव %s पुराना • बोट %s" % (_m(s[0]), _m(s[1]), "%ss" % age if age is not None else "—", "चालू" if on else "रुका"), 11,
                                 c["MUTED"] if on and age is not None and age <= 20 else c["GOLD"])], pad=8)] + self.warn_box(st, "mine") + [
                self.box(table, pad=8),
                self.drop("closed", "कटे सौदे", "हेज और ऑटो साथ", lambda: self.closed(st)),
                self.drop("weekend", "9  शनिवार-रविवार टूल", "चालू" if wk.get("on") else "बंद", lambda: self.weekend_box(st)),
                self.drop("capital", "पूँजी और लीवरेज की जाँच", "", lambda: self.capital_box(st)),
                self.drop("records", "तुलना और सिर्फ़ रिकॉर्ड", "कोई सौदा नहीं", lambda: [self.box([self.t("5 तरीकों की तुलना", 14, c["GOLD"], True)] + self.track_rows(st, main), pad=8), self.f3_line(st), self.votes_box(st)]),
                self.drop("bot", "पेपर बोट: चालू, रोकें, सब बंद", "पूछकर ही", lambda: self.box([self.t("यह पाँचों कॉइन के पेपर सौदों पर लगेगा, Demo पर नहीं", 12, c["MUTED"]), ft.Row(
                    [stop("पेपर START", c["GREEN"], "start"), stop("पेपर STOP", c["RED"], "stop"), stop("पेपर सब बंद", c["RED"], "close_all")], spacing=4)], pad=8))]

    def votes_box(self, st):
        sh = st.get("shadow") or {}
        return self.box([self.t("वोट कितने सही: " + (" • ".join("%s %s%%/%s" % (k, v.get("pct") if v.get("pct") is not None else "—", v.get("n")) for k, v in sh.items()) or "अभी नमूना नहीं"), 12),
                         self.t("घटनाएँ: " + " | ".join((st.get("events") or [])[-6:]), 11, self.c["MUTED"])], pad=8)

    def one_coin(self, r, st):
        ft, c, k = self.ft, self.c, r["coin"]
        hedge, auto, money, opens, today = self.figures(r)
        pa = None if r.get("px_age") is None else int(r["px_age"]) + max(0, int(st.get("age") or 0))
        nh, na = RULE[k][:2]
        mine, au, pol = r.get("mine") or {}, self.sides_of(r, "filter_bot"), {s: self.pol_side(r, s) for s in ("L", "S")}
        sides = ft.Row([self.side_box(mine.get(s) or {}, s, r, "mine", pol[s]) for s in ("L", "S")], spacing=5, vertical_alignment=ft.CrossAxisAlignment.START)
        note = []
        for s, name in (("L", "LONG"), ("S", "SHORT")):   # average price, target and stop of what runs, as in the picture
            d = pol[s] if pol[s].get("open") and not (mine.get(s) or {}).get("open") else mine.get(s) or {}
            if d.get("open"):
                sp, first = num((self.ccfg(st, k, "mine", s) or {}).get("stop_pct")), num(d.get("first"))
                at = d.get("pull") or d.get("stop") or (first * (1 - sp / 100 if s == "L" else 1 + sp / 100) if sp and first else None)
                note.append(self.t("%s: औसत भाव %s • टारगेट %s%s" % (name, _px(d.get("avg")), _px(d.get("tp")), " • स्टॉप %s" % _px(at) if at else ""), 11, c["MUTED"]))
        warned = any(p.get("open") and p.get("frozen") for p in pol.values())   # the new rule's warning: its cut button stands open
        cf = self.ccfg(st, k, "filter_bot")
        run = [(s, au.get(s) or {}) for s in ("L", "S") if (au.get(s) or {}).get("open")]
        pwords = "दोनों तरफ़ चालू" if all(self.pol_cfg(k, s).get("on") for s in ("L", "S")) else "एक तरफ़ चालू" if any(self.pol_cfg(k, s).get("on") for s in ("L", "S")) else "बंद"
        out = [self.box([self.row([self.t(NAME[k], 16, None, True), self.price_text(k, r.get("px"), pa, 15)], [self.t(_m(hedge + auto) + " पेपर", 15, self.col(hedge + auto), True)]),
                         self.t("आज कटे %s • लगी $%s • %d खुले" % (_m(today), _f(money, 0), opens), 11, c["MUTED"])], pad=8)]
        out += self.warn_box(dict(st, coins=[r]), "mine")
        out.append(self.box([self.row([self.tag(nh), self.t(rule_list.NAMES[nh], 14, c["WHITE"], True)], [self.t(_m(hedge), 14, self.col(hedge), True)]), sides] + note + self.warn_lines(r, "mine", mine)[0] + [
            self.drop("hset", "रेंज, लीवरेज, औसत की सेटिंग", "और LONG / SHORT रोकें", lambda: self.coin_bot_box(r, "mine", st)),
            self.drop("policy", "नया नियम", pwords, lambda: self.policy_box(r, st), force=warned),
            self.drop("detail", "पूरा ब्योरा", "दिशा, वोट, हर औसत", lambda: self.coin_detail(r, "mine", st, boxes=False))], pad=8))
        out.append(self.box([self.row([self.tag(na), self.t(rule_list.NAMES[na], 14, c["WHITE"], True)], [self.t(_m(auto), 14, self.col(auto), True)]),
                             ft.Row([self.side_box(d, s, r, "filter_bot") for s, d in run], spacing=5) if run else
                             self.t("%s • $%s, %sx" % ("खाली, चारों वोट एक तरफ़ होने का इंतज़ार" if cf.get("on", True) else "रुका", _f(cf.get("base"), 0), cf.get("lev", "—")), 11, c["MUTED"]),
                             self.drop("auto", "वोट, सेटिंग और रोकें", "", lambda: self.coin_detail(r, "filter_bot", st))], pad=8))
        out.append(self.drop("closed", "%s के कटे सौदे" % NAME[k], "हेज और ऑटो", lambda: self.closed(st, k)))
        wk = st.get("weekend")
        if k in crypto_page.WK_COINS_P and isinstance(wk, dict):
            out.append(self.drop("weekend", "9  शनिवार-रविवार: %s" % NAME[k], "चालू" if wk.get("on") else "बंद", lambda: self.weekend_coin(k, wk)))
        if k == "GOLD":
            out.append(self.drop("gold", "सोने का अपना नियम", "सिर्फ़ रिकॉर्ड", lambda: self.gold_box(st)))
        return out

    def weekend_coin(self, k, w):
        ft, c = self.ft, self.c
        rows = [self.wk_card(k, (w.get("coins") or {}).get(k) or {}, bool(w.get("on")), w)]
        for p in [p for p in w.get("pos") or [] if p.get("kind") == "hand" and p.get("coin") == k]:
            rows.append(ft.Row([self.t("%s $%g @ %s • अभी %s" % ("LONG" if p.get("side") == "L" else "SHORT", p.get("size") or 0, _px(p.get("px")), _m(p.get("pnl"))), 13, c["WHITE"], True),
                                ft.ElevatedButton("अभी काटें", bgcolor=c["RED"], color=c["BG"], height=32, on_click=lambda e, q=p: self.ask_wk_cut(q))], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True))
        return self.box(rows, pad=6)

    def paint_demo(self):
        """The Demo's own line at the bottom: always there, in no paper sum; its buttons only when it is opened."""
        ft, c, k = self.ft, self.c, self.coin()
        no = RULE[k][2] if k else None
        badge = ft.Container(content=self.t("DEMO", 11, c["BG"], True), bgcolor=c["WHITE"], border_radius=6, padding=ft.padding.symmetric(horizontal=6, vertical=1))
        arrow = fold_mark.button(ft, self.is_open("demo"), c["GOLD"], c["PANEL"])
        if k == "SILVER":
            rows = [self.row([badge, self.t("चाँदी का Demo नहीं है", 12, c["MUTED"])], [])]
        elif k is None:
            rows = [self.row([badge, self.t("खाते और चाबी (नकली पैसा)", 13, c["WHITE"], True)], [arrow])]
        else:
            ok, on, bk, run, pos = demo_now(k, self.demo.state, self.demo.rules)
            rows = [self.row([badge, self.tag(no), self.t(rule_list.NAMES[no].replace("Demo ", ""), 13, c["WHITE"], True)], [self.t(_m(bk + run) if ok else "—", 14, self.col(bk + run) if ok else c["MUTED"], True), arrow]),
                    self.t(("%s • %s • कटे सौदे %s" % ("चालू" if on else "बंद", " • ".join("%s %s, अभी %s" % (a, b, _m(x)) for a, b, x in pos) or "कोई खुला नहीं", _m(bk))) if ok else "Demo का हाल अभी नहीं आया", 11, c["MUTED"]),
                    self.t("नकली पैसा, पेपर के कुल में नहीं जुड़ता • बटन: दबाकर खोलें", 10, c["MUTED"])]
            sides = (self.demo.state or {}).get("sides") or {}
            for s, name in (("L", "LONG"), ("S", "SHORT")) if k == "SOL" else ():
                d = sides.get(s) or {}
                if d.get("open") and (d.get("warn") or {}).get("why"):
                    rows.append(self.t("⚠ %s: काट देना बेहतर, काटने का बटन इसी के अंदर" % name, 12, c["RED"], True))
        self.demo_head.content = ft.Column(rows, spacing=2)
        self.demo_head.border, self.demo_head.border_radius, self.demo_head.padding = ft.border.all(2, c["GOLD"]), 8, 8
        self.demo_head.on_click = None if k == "SILVER" else lambda e: self.flip("demo")

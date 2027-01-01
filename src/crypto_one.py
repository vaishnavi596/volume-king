"""B727 (owner 30 Dec 20:23 "क्रिप्टो पेज को भी व्यवस्थित करने का ज़रूरत था", yes 20:55; picture crypto-one-page-wireframe-2026-12-30): ONE crypto page beside the five old ones.

Chips on top: सब / BTC / ETH / SOL / सोना / चाँदी. Every coin's paper hedge, auto bot and (at the bottom, in its own frame, play money, in no sum) its Demo rule, under the owner's fixed numbers
(rule_list.py). Nothing new is decided here: every box, button and question is the old pages' own (crypto_page.CryptoPanel, delta_demo_page.DemoPanel), only the order is new. What is folded is
built when it is opened, so the page stays light; changing the coin shuts what was open, so no press lands on another coin.

B735 (owner 31 Dec 21:18 "क्रिप्टो का एक ही सौदा 3 जगह दिख रहा है", 21:25 "प्रॉफिट एंड लॉस ... हाईलाइट होना चाहिए ना कि इसमें किस तरह से है"): this is the ONLY crypto page. The dashboard, hedge, auto
bot, gold and silver, and Demo pages are gone; what stood only there is in the folded parts here. Every running trade stands once on top with its profit or loss large, warnings right under
it, then the sums; how a rule works is folded below."""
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
KIND = {7: "हेज", 8: "ऑटो", 9: "शनि-रवि", 10: "हेज", 11: "ऑटो", 12: "हेज", 13: "ऑटो", 14: "हेज", 15: "हेज", 16: "रुझान", 17: "2 गुना"}   # short names of the fixed rule numbers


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
            return rows + [self.t("चालू: DEMO (नकली पैसा) • LIVE (असली पैसा): बंद, ताला लगा, अलग फ़ैसले के बाद ही", 12, c["MUTED"]),
                           self.t("हर कॉइन पर एक नियम: उसका पैसा, बटन और दिन की सीमा अलग • सीमा सिर्फ़ नए सौदे रोकती है, खुले सौदे का स्टॉप Delta पर रहता है", 12, c["MUTED"])] + \
                self.safe_list(self.keys_box, st) + (self.safe_list(delta_rules_page.rows, self, rs, st, "table") if rs.get("ok") else []) + \
                ([self.fold("events", "Demo की घटनाएँ", [self.t(x, 12, c["MUTED"]) for x in reversed(ev[-10:])])] if ev else [])
        if coin != "SOL" and coin not in DEMO_PART:
            return rows
        if coin != "SOL":
            return rows + self.safe_list(delta_rules_page.rows, self, rs, st, DEMO_PART[coin])
        if not st.get("sides"):
            return rows + [self.t("Demo का हाल अभी नहीं आया: %s" % (st.get("reason") or "डेटा आ रहा है"), 13, c["MUTED"])]
        return rows + self.sol_rows(st)


class OnePanel(CryptoPanel):
    def __init__(self, ft, page, gw, colors, visible, log_error=None, cache=None, demo_cache=None, hold=None):
        CryptoPanel.__init__(self, ft, page, gw, colors, visible, log_error, cache, "dash", hold=hold)   # "dash": all five coins, the coins' own bots and the auto bot in one answer
        self.settings_host.visible, self.settings_built, self.general = False, True, None
        self.demo = DemoPart(ft, page, gw, colors, visible, log_error, demo_cache, hold=hold)
        self.demo_head = ft.Container()
        self.control = ft.Column([self.live, self.demo_head, self.demo.control], spacing=4)
        self.fresh = False
        self.pick(self.coin(), paint=False)
        self.demo.told = self.demo_came

    def demo_came(self):
        """New Demo figures: the running trades on top and the table of all coins show them too."""
        if (self.state or {}).get("coins") and not self.fresh:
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

    def pick_open(self, coin, demo):
        """A running trade pressed in the list of all: its coin, with the Demo's part open when the trade is the Demo's."""
        self.pick(coin)
        if demo and not self.is_open("demo"):
            self.flip("demo")

    def flip(self, k):
        o = [x for x in self.cache.get("one_open") or () if x != k]
        self.cache["one_open"] = o if self.is_open(k) else o + [k]
        if k == "general":   # opened again: the boxes show the settings in force, not what was typed and left
            self.general = None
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

    def open_trades(self, st, coin=None):
        """Every paper trade that runs now, once: [(coin, rule number, {"L": [(P&L, word)], "S": [...]}, money in)]."""
        out, wk = [], {}
        for p in (st.get("weekend") or {}).get("pos") or [] if isinstance(st.get("weekend"), dict) else []:
            if p.get("kind") == "hand":   # the tool's own line is record only
                wk.setdefault(p.get("coin"), {"L": [], "S": []})["L" if p.get("side") == "L" else "S"].append((num(p.get("pnl")), ""))
        for r in st.get("coins") or []:
            k = r.get("coin")
            if coin not in (None, k) or k not in RULE:
                continue
            mine, au = r.get("mine") or {}, self.sides_of(r, "filter_bot")
            for no, books in ((RULE[k][0], [(mine, ""), ({s: self.pol_side(r, s) for s in ("L", "S")}, "नया")]), (RULE[k][1], [(au, "")])):
                got = {s: [(num((b.get(s) or {}).get("upnl")), w, num((b.get(s) or {}).get("margin"))) for b, w in books if (b.get(s) or {}).get("open")] for s in ("L", "S")}
                if got["L"] or got["S"]:
                    out.append((k, no, {s: [x[:2] for x in v] for s, v in got.items()}, sum(x[2] for v in got.values() for x in v)))
            if k in wk:
                out.append((k, 9, wk[k], sum(num(p.get("size")) for p in st["weekend"]["pos"] if p.get("kind") == "hand" and p.get("coin") == k)))
        return out

    def open_demo(self, coin=None):
        """The same for the Demo (play money, in no paper sum)."""
        out = []
        for k, _n in COINS:
            if coin in (None, k) and RULE[k][2]:
                pos = demo_now(k, self.demo.state, self.demo.rules)[4]
                if pos:
                    out.append((k, RULE[k][2], {s: [(run, "") for name, _w, run in pos if name == side] for s, side in (("L", "LONG"), ("S", "SHORT"))}, 0.0))
        return out

    def run_box(self, title, rows, coin, demo=False):
        """B735: the running trades, one line per coin and rule: LONG and SHORT with the profit or loss large and coloured, nothing about how."""
        ft, c = self.ft, self.c
        tot = sum(x[0] for r in rows for v in r[2].values() for x in v)
        n, used = sum(len(v) for r in rows for v in r[2].values()), sum(r[3] for r in rows)
        out = [self.row([self.t(title, 14, c["GOLD"], True), self.t("%d खुले%s" % (n, " • लगी $%.0f" % used if used else ""), 11, c["MUTED"])] if rows else [self.t(title, 14, c["GOLD"], True)],
                        [self.t(_m(tot), 22, self.col(tot), True)] if rows else [self.t("कोई खुला नहीं", 13, c["MUTED"])])]

        def cell(s, v):
            if not v:
                return ft.Container(content=self.t("–", 13, c["MUTED"]), expand=1, alignment=ft.alignment.center)
            hue = c["CALL"] if s == "L" else c["PUT"]
            return ft.Container(content=ft.Column([ft.Row([self.t(("LONG" if s == "L" else "SHORT") + (" " + w if w else ""), 10, hue, True), self.t(_m(x), 18, self.col(x), True)],
                                                          alignment=ft.MainAxisAlignment.SPACE_BETWEEN, spacing=2) for x, w in v], spacing=0),
                                expand=1, padding=ft.padding.symmetric(horizontal=6, vertical=3), bgcolor=c["PANEL2"], border_radius=8)
        for k, no, by, _m_in in rows:
            name = ft.Column([self.t(NAME[k], 15, c["WHITE"], True), self.t("%d %s" % (no, KIND[no]), 10, c["MUTED"])], spacing=0)
            out.append(ft.Container(content=ft.Row([ft.Container(content=name, width=62), cell("L", by["L"]), cell("S", by["S"])], spacing=5, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                                    on_click=None if coin else lambda e, k=k: self.pick_open(k, demo)))
        return ft.Container(content=ft.Column(out, spacing=5), bgcolor=c["PANEL"], border_radius=8, padding=8, border=ft.border.all(*((2, c["GOLD"]) if demo else (1, c["BORDER"]))))

    def on_top(self, st, coin=None):
        """The running trades (paper, then Demo) and every warning right under them."""
        c, demo, r = self.c, self.open_demo(coin), next((x for x in st["coins"] if x.get("coin") == coin), None)
        out = [self.run_box("चल रहे सौदे • पेपर", self.open_trades(st, coin), coin)] + ([self.run_box("चल रहे सौदे • Demo, नकली पैसा", demo, coin, True)] if demo else [])
        bad = self.demo_warnings(coin)
        if bad:
            out.append(self.ft.Container(content=self.ft.Column([self.t(x, 12, c["RED"], True) for x in bad], spacing=1), bgcolor=c["PANEL"], border_radius=8, padding=8, border=self.ft.border.all(1.5, c["RED"])))
        out += self.warn_box(dict(st, coins=[r]) if r else st, "mine")
        lim = [x for q in ([r] if r else st["coins"]) for x in self.limit_lines(q, bool(r))]
        return out + ([self.box(lim, pad=8)] if lim else [])

    def limit_lines(self, r, one):
        """A coin whose daily loss limit is full takes no new trade today: said with the warnings."""
        got = self.warn_lines(r, "mine", r.get("mine") or {})[0]
        return got if one or not got else [self.t(NAME.get(r["coin"], r["coin"]) + ": " + got[0].value, 12, self.c["RED"], True)]

    def demo_warnings(self, coin):
        """What the Demo itself warns of: a side better cut, money short, no stop on Delta, the service standing still."""
        st, rs, out = self.demo.state or {}, self.demo.rules or {}, []
        for k, sides in (("SOL", st.get("sides") or {}), ("ETH", (rs.get("eth") or {}).get("sides") or {})):
            for s, name in (("L", "LONG"), ("S", "SHORT")) if coin in (None, k) else ():
                d = sides.get(s) or {}
                if d.get("open") and (d.get("warn") or {}).get("why"):
                    out.append("⚠ Demo %s %s: काट देना बेहतर, बटन नीचे Demo के अंदर" % (k, name))
                pol, bal = d.get("pol") if isinstance(d.get("pol"), dict) else {}, d.get("bal") or {}
                if d.get("open") and pol.get("frozen") and not pol.get("hold"):
                    out.append("⚠ Demo %s %s: नियम की चेतावनी, औसत रुके हैं" % (k, name))
                if d.get("open") and d.get("liq_pct") is not None and num(d["liq_pct"]) < 5:
                    out.append("⚠ Demo %s %s: liq सिर्फ़ %s%% दूर" % (k, name, d["liq_pct"]))
                left = num(bal.get("total")) - self.demo.rule_now(d)[2] if bal.get("total") is not None else 0
                if left <= -1 and not d.get("short") and not d.get("liq_stop"):
                    out.append("⚠ Demo %s %s: सारे औसत के लिए खाते में $%.0f कम" % (k, name, -left))
                if d.get("liq_stop") or d.get("short"):
                    out.append("⚠ Demo %s %s: पैसा कम, %s" % (k, name, "स्टॉप liq से पहले %s पर" % _px(d.get("stop")) if d.get("liq_stop") else "स्टॉप से पहले liq आ सकता है"))
        for k, key in (("BTC", "btc"), ("GOLD", "gold")):
            po = (rs.get(key) or {}).get("pos")
            if coin in (None, k) and po and not po.get("stop"):
                out.append("⚠ Demo %s: Delta पर स्टॉप नहीं है, सर्वर फिर लगा रहा है" % NAME[k])
        if coin in (None, "SOL"):
            out += ["⚠ Demo SOL: " + str(x) for x in st.get("safety") or []]
        for name, x, ks in (("SOL", st, ("SOL",)), ("के नियम", rs, ("ETH", "BTC", "GOLD"))):
            if not x.get("stale_reason") and num(x.get("age")) > 60 and (coin is None or coin in ks):
                out.append("⚠ Demo %s की सेवा रुकी है, अंक %s पुराने • लगे स्टॉप और TP Delta पर रहते हैं" % (name, delta_rules_page.old_word(x["age"])))
        return out

    def pick_view(self, k):
        """The sums' boxes were switches on the old dashboard; here they only show."""

    def closed(self, st, coin=None):
        mt = {r.get("coin"): (r.get("mine") or {}).get("track") for r in st.get("coins") or []}
        got = [y for y in st.get("recent") or [] if y.get("track") in (mt.get(y.get("coin")), "policy", "filter_bot") and coin in (None, y.get("coin"))]
        rows = [self.trade_line(x, True) for x in list(reversed(got))[:20 if coin is None else None]]
        return self.box(rows + [self.t("घुसने की फ़ीस सौदा खुलते ही कटती है: वह नेट में है, इन लाइनों में नहीं", 11, self.c["MUTED"])] if rows else
                        [self.t("हाल की सूची में कोई बंद सौदा नहीं", 12, self.c["MUTED"])], pad=8)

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
        booked = self.pnl_parts(st)[1]
        return self.on_top(st) + [self.box([self.row([self.t("कुल हिसाब • पेपर", 15, c["GOLD"], True)], [self.t(_m(s[0] + s[1]), 17, self.col(s[0] + s[1]), True)]),
                          ft.Row([tile("फ़ंड", "$" + "{:,.0f}".format(self.fund(st)[0])), tile("अभी लगी", "$%.0f" % s[2]), tile("अब तक कटे", _m(booked), self.col(booked)), tile("आज कटे", _m(s[4]), self.col(s[4]))], spacing=4),
                          self.t("हेज %s • ऑटो बोट %s • भाव %s पुराना • बोट %s" % (_m(s[0]), _m(s[1]), "%ss" % age if age is not None else "—", "चालू" if on else "रुका"), 11,
                                 c["MUTED"] if on and age is not None and age <= 20 else c["GOLD"])], pad=8),
                self.box(table, pad=8),
                self.drop("closed", "कटे सौदे", "हेज और ऑटो साथ", lambda: self.closed(st)),
                self.drop("weekend", "9  शनिवार-रविवार टूल", "चालू" if wk.get("on") else "बंद", lambda: self.weekend_box(st)),
                self.drop("pnl", "लाभ-हानि का पूरा हिसाब", "टारगेट, स्टॉप, फ़ीस", lambda: self.pnl_detail(st)),
                self.drop("capital", "पूँजी और लीवरेज की जाँच", "", lambda: self.capital_box(st)),
                self.drop("records", "तुलना और सिर्फ़ रिकॉर्ड", "कोई सौदा नहीं", lambda: [self.box([self.t("5 तरीकों की तुलना", 14, c["GOLD"], True)] + self.track_rows(st, main), pad=8), self.best_worst(st), self.f3_line(st), self.votes_box(st)]),
                self.drop("general", "सामान्य सेटिंग", "वॉलेट, फ़ीस, तुलना वाले तरीके", lambda: self.general_box(st)),
                self.drop("bot", "पेपर बोट: चालू, रोकें, सब बंद", "पूछकर ही", lambda: self.box([self.t("यह पाँचों कॉइन के पेपर सौदों पर लगेगा, Demo पर नहीं", 12, c["MUTED"]), ft.Row(
                    [stop("पेपर START", c["GREEN"], "start"), stop("पेपर STOP", c["RED"], "stop"), stop("पेपर सब बंद", c["RED"], "close_all")], spacing=4),
                    ft.OutlinedButton("क्रिप्टो की छोटी रिपोर्ट कॉपी करें", height=36, on_click=lambda e: self.copy())], pad=8))]

    def pnl_detail(self, st):
        """B735: what stood only on the old dashboard, hedge and metal pages: where the fund comes from, targets, stops and fees of both bots, and the hedge apart for the coins and for gold and silver."""
        c, (_f0, start, refill), (_tot, booked, run) = self.c, self.fund(st), self.pnl_parts(st)
        top = [self.t("पक्का %s • अभी खुला %s • शुरू से अब तक, फ़ीस-funding कटकर" % (_m(booked), _m(run)), 12, c["WHITE"], True)]
        if start:
            top.append(self.t("फ़ंड = शुरू के $%s + कुल लाभ-हानि" % "{:,.0f}".format(start) + (" • liquidation के बाद $%s फिर डाले गए, फ़ंड में नहीं गिने" % _f(refill) if refill >= 0.01 else ""), 11, c["MUTED"]))
        return [self.box(top, pad=8)] + self.split_pnl(st, "mine").controls[:2] + [self.hedge_pnl(self.page_state(st, k), k) for k in ("hedge", "metal")]

    def general_box(self, st):
        """The settings of all coins together; made once while the part is open, so a repaint never touches what is being typed."""
        if not st.get("settings"):
            return self.t("सेटिंग सर्वर से अभी नहीं आई", 12, self.c["MUTED"])
        if self.general is None:
            self.general = self.box(self.settings_parts(st["settings"]), pad=8)
        return self.general

    def votes_box(self, st):
        sh, ram, up = st.get("shadow") or {}, st.get("ram") or {}, [r.get("lean") for r in st.get("coins") or []]
        a, b, n = up.count("UP"), up.count("DOWN"), len(up) or 1
        return self.box([self.t("ट्रेंड मीटर: %s • सेवा: %s • RAM %s MB, खाली %s MB" % ("%d%% ऊपर" % round(100 * a / n) if a > b else "%d%% नीचे" % round(100 * b / n) if b > a else "दायरा",
                                                                                 self.mode_name(st), ram.get("rss", "—"), ram.get("avail", "—")), 12),
                         self.t("वोट कितने सही: " + (" • ".join("%s %s%%/%s" % (k, v.get("pct") if v.get("pct") is not None else "—", v.get("n")) for k, v in sh.items()) or "अभी नमूना नहीं"), 12),
                         self.t("घटनाएँ: " + " | ".join((st.get("events") or [])[-6:]), 11, self.c["MUTED"])], pad=8)

    def one_coin(self, r, st):
        ft, c, k = self.ft, self.c, r["coin"]
        hedge, auto, money, opens, today = self.figures(r)
        pa = None if r.get("px_age") is None else int(r["px_age"]) + max(0, int(st.get("age") or 0))
        nh, na = RULE[k][:2]
        mine, au, pol = r.get("mine") or {}, self.sides_of(r, "filter_bot"), {s: self.pol_side(r, s) for s in ("L", "S")}
        warned = any(p.get("open") and p.get("frozen") for p in pol.values())   # the new rule's warning: its cut button stands open
        cf = self.ccfg(st, k, "filter_bot")
        pwords = "दोनों तरफ़ चालू" if all(self.pol_cfg(k, s).get("on") for s in ("L", "S")) else "एक तरफ़ चालू" if any(self.pol_cfg(k, s).get("on") for s in ("L", "S")) else "बंद"
        out = [self.box([self.row([self.t(NAME[k], 16, None, True), self.price_text(k, r.get("px"), pa, 15)], [])], pad=8)] + self.on_top(st, k)
        out.append(self.box([self.row([self.t("%s का कुल • पेपर" % NAME[k], 14, c["GOLD"], True)], [self.t(_m(hedge + auto), 17, self.col(hedge + auto), True)]),
                             self.t("कटे और चल रहे साथ • आज कटे %s • लगी $%s" % (_m(today), _f(money, 0)), 11, c["MUTED"])], pad=8))
        out.append(self.box([self.row([self.tag(nh), self.t(rule_list.NAMES[nh], 14, c["WHITE"], True)], [self.t(_m(hedge), 14, self.col(hedge), True)]),
            self.drop("detail", "सौदे का ब्योरा", "औसत, टारगेट, स्टॉप, वोट", lambda: self.hedge_detail(r, st, mine, pol)),
            self.drop("hset", "रेंज, लीवरेज, औसत की सेटिंग", "और LONG / SHORT रोकें", lambda: self.coin_bot_box(r, "mine", st)),
            self.drop("policy", "नया नियम", pwords, lambda: self.policy_box(r, st), force=warned)], pad=8))
        out.append(self.box([self.row([self.tag(na), self.t(rule_list.NAMES[na], 14, c["WHITE"], True)], [self.t(_m(auto), 14, self.col(auto), True)]),
                             self.drop("auto", "वोट, सेटिंग और रोकें", "चालू" if cf.get("on", True) else "रुका", lambda: self.auto_detail(r, st, au, cf))], pad=8))
        out.append(self.drop("closed", "%s के कटे सौदे" % NAME[k], "हेज और ऑटो", lambda: self.closed(st, k)))
        if k == "GOLD":
            out.append(self.drop("gold", "सोने का अपना नियम", "सिर्फ़ रिकॉर्ड", lambda: self.gold_box(st)))
        return out

    def hedge_detail(self, r, st, mine, pol):
        """B735: how the hedge stands: averages, prices, each side's own total, then direction, votes and every average."""
        ft, c = self.ft, self.c
        sides = ft.Row([self.side_box(mine.get(s) or {}, s, r, "mine", pol[s]) for s in ("L", "S")], spacing=5, vertical_alignment=ft.CrossAxisAlignment.START)
        note, k = [], r["coin"]
        for s, name in (("L", "LONG"), ("S", "SHORT")):   # average price, target and stop of what runs, as in the picture
            d = pol[s] if pol[s].get("open") and not (mine.get(s) or {}).get("open") else mine.get(s) or {}
            if d.get("open"):
                sp, first = num((self.ccfg(st, k, "mine", s) or {}).get("stop_pct")), num(d.get("first"))
                at = d.get("pull") or d.get("stop") or (first * (1 - sp / 100 if s == "L" else 1 + sp / 100) if sp and first else None)
                note.append(self.t("%s: औसत भाव %s • टारगेट %s%s" % (name, _px(d.get("avg")), _px(d.get("tp")), " • स्टॉप %s" % _px(at) if at else ""), 11, c["MUTED"]))
        each = [self.side_line(st, k, vw, s, d, False) for s in ("L", "S") for vw, d in (("mine", mine.get(s) or {}), ("policy", pol[s])) if vw == "mine" or d.get("open") or d.get("cycles")]
        return [self.box([sides] + note + each, pad=8), self.coin_detail(r, "mine", st, boxes=False, last=False)]

    def auto_detail(self, r, st, au, cf):
        ft, c = self.ft, self.c
        run = [(s, au.get(s) or {}) for s in ("L", "S") if (au.get(s) or {}).get("open")]
        top = [ft.Row([self.side_box(d, s, r, "filter_bot") for s, d in run], spacing=5)] if run else \
            [self.t("%s • $%s, %sx" % ("खाली, चारों वोट एक तरफ़ होने का इंतज़ार" if cf.get("on", True) else "रुका", _f(cf.get("base"), 0), cf.get("lev", "—")), 12, c["MUTED"])]
        each = [self.side_line(st, r["coin"], "filter_bot", s, au.get(s) or {}, False) for s in ("L", "S")]
        return self.no_oi_line(st) + [self.box(top + each, pad=8), self.coin_detail(r, "filter_bot", st, last=False)]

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
            ok, on, bk, run, _pos = demo_now(k, self.demo.state, self.demo.rules)
            rows = [self.row([badge, self.tag(no), self.t(rule_list.NAMES[no].replace("Demo ", ""), 13, c["WHITE"], True)], [self.t(_m(bk + run) if ok else "—", 14, self.col(bk + run) if ok else c["MUTED"], True), arrow]),
                    self.t("%s • कटे सौदे %s • पेपर के कुल में नहीं जुड़ता" % ("चालू" if on else "बंद", _m(bk)) if ok else "हाल अभी नहीं आया", 11, c["MUTED"])]
        self.demo_head.content = ft.Column(rows, spacing=2)
        self.demo_head.border, self.demo_head.border_radius, self.demo_head.padding = ft.border.all(2, c["GOLD"]), 8, 8
        self.demo_head.on_click = None if k == "SILVER" else lambda e: self.flip("demo")

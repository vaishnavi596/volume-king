"""B677 (owner 24 Dec "10x, 15%"): the Demo page - SOL hedge on the Delta TESTNET (play money), its own swipe page.

Looks different from the paper pages at a glance (thick white frame, "DEMO • नक़ली पैसा" on top), so nobody presses a button here
thinking it is paper. Numbers come from Delta (balance, position, orders); the server's Demo service does the work. The owner:
  * turns the Demo on/off, closes a side or everything (each after a "पक्का?" question),
  * picks leverage 5/10/15x, range 5-35 % and the number of averages per side; before applying sees the money needed, the loss at
    the stop ($ and Rs) and the liquidation distance; a pair where liquidation comes before the stop is red and cannot be applied,
  * on a running trade sees what changes now and what only from the next trade, and confirms,
  * chooses how a side is cut on a one-way warning: by hand (default) or automatically; the stop on Delta stays in both,
  * types each testnet key once into a hidden box; it goes over the HTTPS link and is never shown again.
Paper pages and totals are separate; nothing here is added to the paper numbers."""
import asyncio
import json
import time

INR = 85   # Delta India's own rupee rate
LEVS = (5, 10, 15)
RANGES = (5, 10, 15, 20, 25, 30, 35)
AVGS = (5, 6, 7, 8, 9, 10, 12, 15)
MAINT = 0.005
# B677 (24 Dec): money the worst period of the last 2 years needed, both sides together (5-minute SOL prices, funding counted;
# plan file section 10). Only for the settings that were tested; others say "not tested".
WORST_NEED = {(15, 10, 10): 2100, (15, 10, 15): 4100, (10, 15, 10): 2244, (10, 15, 15): 2991, (5, 30, 10): 663, (5, 30, 15): 1201}


def _m(x, nd=2, dash="—"):
    try:
        x = round(float(x), nd)
    except (TypeError, ValueError):
        return dash
    return ("+" if x > 0 else "-" if x < 0 else "") + "$" + ("%." + str(nd) + "f") % abs(x)


def _p(x):
    """B704 (Doc list): a price rounded for the eye (the SOL LONG average showed every digit)"""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return "{:,.0f}".format(v) if v >= 10000 else "%.2f" % v if v >= 100 else "%.3f" % v


def _n0(x):
    try:
        return "%.0f" % float(x)
    except (TypeError, ValueError):
        return "—"


def _r(x):
    try:
        return "₹{:,.0f}".format(abs(float(x)) * INR)
    except (TypeError, ValueError):
        return "—"


def ladder_cap(cf, n=None):
    n = int(cf.get("max_avg", 10)) if n is None else int(n)
    return float(cf.get("base", 10)) + sum(float(cf.get("avg", 7.5)) * float(cf.get("mult", 1.1)) ** i for i in range(n))


def plan(cf):
    """same walk as the server (delta_demo.plan_check): money for all averages, loss at the stop, liquidation distance, safe?"""
    lev, base, am, mult, n, rng = float(cf["lev"]), float(cf.get("base", 10)), float(cf.get("avg", 7.5)), float(cf.get("mult", 1.1)), int(cf["max_avg"]), float(cf["range"])
    st = rng / (n + 0.5)

    def walk(lv):
        q, cost, mg, last, filled = base * lv / 100.0, base * lv, base, 100.0, 0
        for i in range(n):
            trig = last * (1 - st / 100)
            liq = (cost - mg) / ((1 - MAINT) * q)
            if liq >= trig:
                return False, round(100 - liq, 1), mg, filled, cost, q
            m = am * mult ** i
            q, cost, mg, last, filled = q + m * lv / trig, cost + m * lv, mg + m, trig, filled + 1
        liq = (cost - mg) / ((1 - MAINT) * q)
        return liq < 100 - rng, round(100 - liq, 1), mg, filled, cost, q
    safe, liqd, mg, filled, cost, q = walk(lev)
    loss = (cost - q * (100 - rng) + cost * 0.001) if safe else mg
    return {"need": ladder_cap(cf), "loss": loss, "liq": liqd, "safe": safe, "filled": filled,
            "ok_levs": [lv for lv in LEVS if lv != int(lev) and walk(float(lv))[0]]}


def ladder_loss(cf):
    """B681: same as the server (delta_demo.ladder_loss): loss at the stop with every average filled, the margin the position must
    hold there, and the money needed = the larger of the order margins and that hold (spare money is added as margin)."""
    lev, base, am, mult, n, rng = float(cf["lev"]), float(cf.get("base", 10)), float(cf.get("avg", 7.5)), float(cf.get("mult", 1.1)), int(cf["max_avg"]), float(cf["range"])
    st = rng / (n + 0.5)
    q, cost, mg, last = base * lev / 100.0, base * lev, base, 100.0
    for i in range(n):
        p = last * (1 - st / 100)
        m = am * mult ** i
        q, cost, mg, last = q + m * lev / p, cost + m * lev, mg + m, p
    stop = 100 - rng
    loss = cost - q * stop + (cost + q * stop) * 0.0005
    hold = loss + MAINT * q * stop
    return {"loss": loss, "extra": max(0.0, hold - mg), "need": max(mg, hold), "orders": mg}


class DemoPanel:
    def __init__(self, ft, page, gw, colors, visible, log_error=None, cache=None, hold=None, on_fold=None):
        self.ft, self.page, self.gw, self.c = ft, page, gw, colors
        colors.setdefault("CALL", "#35C9C0")
        colors.setdefault("PUT", "#C792FF")
        self.visible = visible
        self.log_error = log_error or (lambda *_a: None)
        self.cache = cache if isinstance(cache, dict) else {}
        self.state = self.cache.get("demo_state") or {}
        self.rules = self.cache.get("rules_state") or {}   # B693: the one-rule-per-coin part (its own server service)
        self.rules_n = 0
        self.last_sig, self.fresh_ref = None, None   # B704: repaint only when the server's numbers changed (the 0.6-1.9 s stalls)
        self.live = ft.Column(spacing=5, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.frame = ft.Container(content=self.live, border=ft.border.all(3, colors["WHITE"]), border_radius=10, padding=6)
        self.control = ft.Column([self.frame], spacing=6)
        self.running, self.every = False, 5
        self.draft = self.cache.setdefault("demo_draft", {})
        self.key_fields = {}
        self.hold = hold or (lambda: False)   # B685: True while text is selected or the page is being scrolled - no repaint then
        self.on_fold = on_fold                # B685: fold open/closed kept over an app restart (main saves it in prefs)
        self.last_ok = 0.0                    # B685: monotonic time of the last good answer, shown as "अंक X सेकंड पुराने"
        self.revived = 0
        self.folds = {}   # B681 (owner 24 Dec "पेज रुक नहीं रहा ... बार बार हिडन"): folds are made once; a repaint never closes them
        self.key_focus = False
        self._keys_status = None
        self._keys_box = None

    # ---------- small helpers
    def t(self, text, size=13, color=None, bold=False):
        size = max(9, size + int(self.c.get("SCALE", 0) or 0))
        return self.ft.Text(str(text), size=size, color=color or self.c["WHITE"], weight=self.ft.FontWeight.BOLD if bold else None)

    def fold(self, name, title, controls, default_open=False):
        """one ExpansionTile per name, made ONCE: a repaint only changes its contents, and its open state is kept in the cache,
        so the 5-s repaint never closes it, never drops what is typed in it and never moves the page"""
        ft = self.ft
        tile = self.folds.get(name)
        if tile is None:
            key = "demo_fold_" + name
            if key not in self.cache:
                self.cache[key] = bool(default_open)

            def remember(e, k=key):
                self.cache[k] = str(getattr(e, "data", "")).lower() == "true"
                if self.on_fold:
                    try:
                        self.on_fold(k, self.cache[k])
                    except Exception:
                        pass
            tile = ft.ExpansionTile(title=self.t(title, 14, self.c["GOLD"], True), controls=controls, tile_padding=0, initially_expanded=bool(self.cache[key]),
                                    maintain_state=True, on_change=remember)
            self.folds[name] = tile
        else:
            tile.controls = controls
            tile.initially_expanded = bool(self.cache["demo_fold_" + name])   # B735: a fold inside a card is put on the screen anew with its card: it comes back as it was left
        return tile

    def sig(self):
        """B704: what the screen shows from the server - the same signature means a repaint would draw the same page (a full repaint
        of this long page every 5 s was the 0.6-1.9 s stall). A stopped service still shows up: its age in minutes is part of it."""
        st, rs = self.state or {}, self.rules or {}
        old = lambda x: int(float(x.get("age") or 0) // 60) if float(x.get("age") or 0) > 60 else 0
        return (st.get("at"), st.get("stale_reason"), st.get("reason"), old(st), len(st.get("pressed") or []), repr((st.get("pressed") or [])[-1:]),
                rs.get("at"), rs.get("stale_reason"), rs.get("reason"), old(rs), repr((rs.get("pressed") or [])[-1:]), bool(getattr(self.gw, "connected", False)))

    def page_text(self):
        """B685: every text line on the page, top to bottom - never what is typed in the key or secret boxes (those are TextFields)"""
        out = []

        def walk(ctrl):
            if isinstance(ctrl, self.ft.Text):
                if ctrl.value:
                    out.append(str(ctrl.value))
                return
            if isinstance(ctrl, self.ft.TextField):
                return
            for k in ctrl._get_children():
                walk(k)
        walk(self.live)
        return "\n".join(x for x in out if x != "पेज कॉपी करें")

    def copy_page(self):
        try:
            self.page.set_clipboard(self.page_text())
            self.snack("पूरा पेज कॉपी हुआ (key नहीं)")
        except Exception as exc:
            self.log_error("demo_copy", exc)

    def keys_editing(self):
        """a key field has focus or holds text: that part of the page is not rebuilt"""
        return self.key_focus or any((f.value or "") for pair in self.key_fields.values() for f in pair)

    def safe(self, fn, *a):
        """B677 hotfix: one card that cannot be built never takes the page with it - a small fixed-height line instead"""
        try:
            return fn(*a)
        except Exception:
            return self.ft.Container(content=self.t("यह हिस्सा नहीं दिख पाया", 12, self.c["GOLD"]), height=24)

    def safe_list(self, fn, *a):
        try:
            return list(fn(*a))
        except Exception:
            return [self.safe(lambda: 1 / 0)]

    def box(self, controls, pad=6, border=None):
        return self.ft.Container(content=self.ft.Column(controls, spacing=2), bgcolor=self.c["PANEL"], border_radius=8, padding=pad,
                                 border=self.ft.border.all(*(border or (1, self.c["BORDER"]))))

    def btn(self, label, fn, strong=False, color=None, expand=True):
        ft, c = self.ft, self.c
        return ft.Container(content=self.t(label, 14, color or (c["BG"] if strong else c["WHITE"]), True), alignment=ft.alignment.center,
                            bgcolor=(color and None) or (c["WHITE"] if strong else c["PANEL2"]), border=ft.border.all(2, color or c["WHITE"]),
                            border_radius=8, padding=ft.padding.symmetric(horizontal=10, vertical=8), on_click=lambda _e: fn(), expand=expand or None)   # B677 hotfix: expand only inside a plain Row (in a Column or a wrap it draws the grey error box)

    def chip(self, label, on, fn, bad=False):
        ft, c = self.ft, self.c
        col = c["RED"] if bad else (c["GOLD"] if on else c["PANEL2"])
        return ft.Container(content=self.t(label, 13, c["BG"] if on else (c["RED"] if bad else c["WHITE"]), on), bgcolor=col if on else c["PANEL2"],
                            border=ft.border.all(1, c["RED"] if bad else c["BORDER"]), border_radius=12,
                            padding=ft.padding.symmetric(horizontal=9, vertical=5), on_click=lambda _e: fn())

    def snack(self, text):
        try:
            self.page.open(self.ft.SnackBar(content=self.ft.Text(text)))
        except Exception:
            pass

    def confirm(self, title, text, fn):
        ft = self.ft
        dlg = ft.AlertDialog(modal=True, title=ft.Text(title), content=ft.Text(text))

        def go(_e):
            self.page.close(dlg)
            fn()
        dlg.actions = [ft.TextButton("नहीं", on_click=lambda _e: self.page.close(dlg)), ft.TextButton("हाँ, पक्का", on_click=go)]
        self.page.open(dlg)

    # ---------- life cycle
    def start(self):
        try:
            self.paint()
        except Exception as exc:
            self.log_error("demo_paint_first", exc)
        if not self.running:
            self.running = True
            self.page.run_task(self.loop)
        return self.control

    def revive(self):
        """B685: the 5-s loop had stopped while this page is on screen (slow page build, app back from the background): start it again"""
        if self.running or not self.visible():
            return False
        self.running = True
        self.revived += 1
        self.page.run_task(self.loop)
        return True

    async def loop(self):
        try:
            for _ in range(600):   # B685: the app marks the page as shown only after building it - wait up to 60 s (5 s was too short on a slow phone)
                if self.visible():
                    break
                await asyncio.sleep(0.1)
            while self.visible():
                try:
                    await self.refresh()
                except Exception as exc:   # B685: one bad round never ends the loop
                    self.log_error("demo_loop", exc)
                for n in range(60):   # B727: self.every = seconds between two looks (5 here; longer while the Demo part of the one crypto page is closed)
                    await asyncio.sleep(1)
                    if n + 1 >= self.every or not self.visible():
                        break
        finally:
            self.running = False
            if not self.visible():   # left the page: typed key text is not kept
                for pair in self.key_fields.values():
                    for f in pair:
                        f.value = ""

    async def refresh(self):
        if not getattr(self.gw, "connected", False):
            new = {"reason": "DISCONNECTED"}
        else:
            try:
                new = await asyncio.to_thread(self.gw.demo_state) or {}
            except Exception as exc:
                self.log_error("demo_state", exc)
                new = {"reason": type(exc).__name__}
        if getattr(self.gw, "connected", False) and self.rules_n % 2 == 0:   # B693: the rules part every second round (10 s)
            try:
                rs = await asyncio.to_thread(self.gw.rules_state) or {}
            except Exception as exc:   # B694: a failed call shows its reason on the row, never "डेटा आ रहा है" for ever
                self.log_error("rules_state", exc)
                rs = {"ok": False, "reason": type(exc).__name__}
            if rs.get("ok"):
                self.rules = rs
                self.cache["rules_state"] = rs
            elif self.rules.get("ok"):   # keep the last good numbers, marked old
                self.rules = dict(self.rules, stale_reason=rs.get("reason") or "NO_REPLY")
            else:
                self.rules = {"ok": False, "reason": rs.get("reason") or "NO_REPLY"}
        self.rules_n += 1
        if new.get("sides"):
            self.cache["demo_state"] = new
            self.state = new
            self.last_ok = time.monotonic()
        elif (self.state or {}).get("sides"):
            self.state = dict(self.state, stale_reason=new.get("reason") or "NO_REPLY", keys=new.get("keys") or self.state.get("keys"))
        else:
            self.state = new
        if self.hold():   # B685: text selected / scrolling - keep the screen as it is (the data is kept for the next paint)
            return
        sig = self.sig()
        if sig == self.last_sig and self.fresh_ref is not None:   # B704: nothing new from the server - only the small age line changes
            age = int(time.monotonic() - self.last_ok) if self.last_ok else None
            self.fresh_ref.value = "फ़ोन पर अंक %s" % ("%d सेकंड पुराने" % age if age is not None else "अभी नहीं आए")
            self.fresh_ref.color = self.c["MUTED"] if age is not None and age <= 20 else self.c["GOLD"]
            try:
                self.fresh_ref.update()
            except Exception:
                pass
            return
        self.last_sig = sig
        try:
            self.paint()
        except Exception as exc:
            self.log_error("demo_paint", exc)
            self.live.controls = [self.t("Demo पेज बनाने में गड़बड़: %s" % type(exc).__name__, 13, self.c["RED"], True)]
        try:
            self.control.update()
        except Exception:
            pass

    # ---------- the page
    def paint(self):
        ft, c, st = self.ft, self.c, self.state or {}
        head = ft.Row([self.t("DEMO • SOL हेज", 18, c["WHITE"], True), self.t("नक़ली पैसा (Delta testnet)", 12, c["GOLD"], True)],
                      alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)
        # B677: the mode row - Demo is the only mode this page can run; Live is shown locked (no key box, no switch, no real address)
        mode = ft.Row([self.t("चालू: DEMO (नक़ली पैसा)", 12, c["WHITE"], True),
                       self.t("LIVE (असली पैसा): बंद, ताला लगा • अलग फ़ैसले के बाद ही", 12, c["MUTED"])],
                      alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)
        safety = st.get("safety")
        age = int(time.monotonic() - self.last_ok) if self.last_ok else None
        fresh = self.t("फ़ोन पर अंक %s" % ("%d सेकंड पुराने" % age if age is not None else "अभी नहीं आए"), 11,
                       c["MUTED"] if age is not None and age <= 20 else c["GOLD"])
        self.fresh_ref = fresh
        rows = [head, mode, ft.Row([self.btn("पेज कॉपी करें", self.copy_page, expand=False), fresh], spacing=8, wrap=True)]
        if st.get("sides") is not None and safety is not None:   # B681: one line - safe, or what is wrong
            rows.append(self.t("सुरक्षित ✓" if not safety else "⚠ " + " • ".join(safety), 13, c["GREEN"] if not safety else c["RED"], True))
        if not st.get("sides"):
            why = st.get("reason") or "डेटा आ रहा है"
            msg = {"DISCONNECTED": "सर्वर से जुड़ा नहीं • Settings में जोड़ें", "DEMO_NOT_RUNNING": "Demo सेवा अभी शुरू नहीं हुई • आज रात के सर्वर अपडेट के बाद",
                   "HTTP_404": "सर्वर पर Demo अभी नहीं पहुँचा • आज रात के अपडेट के बाद"}.get(why, "Demo: " + str(why))
            rows += [self.t(msg, 14, c["MUTED"])] + self.safe_list(self.keys_box, st)
            self.live.controls = rows
            return
        on = bool(st.get("demo_on"))
        age = st.get("age")
        if not st.get("stale_reason") and (age or 0) > 60:   # B700: the service writes every 3-30 s
            import delta_rules_page as rp
            rows.append(self.t("⚠ Demo सेवा रुकी है: नीचे के अंक %s पुराने • लगे स्टॉप और TP Delta पर रहते हैं" % rp.old_word(age), 13, c["RED"], True))
        rows.append(self.t("अंक Delta से • %ss पुराना • Delta तक %s ms • %s" % (age if age is not None else "—", st.get("ms") or "—",
                                                                              "Demo चालू" if on else "Demo बंद"), 12, c["GREEN"] if on else c["MUTED"]))
        if st.get("stale_reason"):
            rows.append(self.t("सर्वर का ताज़ा जवाब नहीं आया (%s) • पुराने अंक" % st["stale_reason"], 12, c["GOLD"]))
        if st.get("err") and st.get("err") != "NO_KEY":
            rows.append(self.t("Delta से गड़बड़: %s" % st["err"], 12, c["RED"]))
        rows += self.safe_list(self.pressed_rows, st)   # B700: the answer to each press
        rows.append(self.safe(self.total_line, st))   # B687 (owner 22:21 "डेमो पेज का ऊपर प्रॉफिट एंड लॉस नहीं दिख रहा"): both sides added, at the top
        rows.append(self.safe(self.money_box, st))
        rows.append(self.safe(self.mode_row, st))
        for s in ("L", "S"):
            rows.append(self.safe(self.side_card, st, s))
        rows.append(self.safe(self.compare_line, st))
        rows.append(self.safe(self.p5_line, st))
        day = st.get("day") or {}
        dsum = float(day.get("L") or 0) + float(day.get("S") or 0)
        lim = (st.get("settings") or {}).get("day_loss", 40)
        rows.append(self.t("आज का पक्का %s / घाटा सीमा $%.0f%s" % (_m(dsum), lim, " • सीमा पूरी, आज नया सौदा नहीं" if st.get("day_hit") else ""), 13,
                           c["RED"] if st.get("day_hit") else c["WHITE"]))
        rows.append(ft.Row([self.btn("Demo बंद करो" if on else "Demo चालू करो", self.ask_onoff),
                            self.btn("सब बंद करो", self.ask_close_all, strong=True)], spacing=6))
        rows += self.safe_list(self.rules_rows, st)   # B693: ETH / BTC / gold rules and the record table, apart from the SOL hedge
        rows += self.safe_list(self.settings_box, st)
        rows += self.safe_list(self.keys_box, st)
        ev = st.get("events") or []
        if ev:
            rows.append(self.fold("events", "Demo की घटनाएँ", [self.t(x, 12, c["MUTED"]) for x in reversed(ev[-10:])]))   # B685: made once, stays open
        self.live.controls = rows

    def pressed_rows(self, st):
        import delta_rules_page as rp
        out = []
        rp.pressed(self, st, out)
        return out

    def rules_rows(self, st):
        import delta_rules_page
        return delta_rules_page.rows(self, self.rules or {}, st)

    def key_name(self, s):
        if s in ("L", "S"):
            return "LONG" if s == "L" else "SHORT"
        import delta_rules_page
        return delta_rules_page.KEY_NAMES[s]

    @staticmethod
    def rule_now(d):
        """B713: the rule this side stands on: the running trade's own, else the next trade's. Returns (new rule?, its numbers, money it needs)"""
        p = d.get("pol") if isinstance(d.get("pol"), dict) else {}
        new = bool(p) and (p.get("rule") == "new" if d.get("open") else bool(p.get("on")))
        return new, p, float((p.get("need") if new else d.get("need")) or 0)

    def money_box(self, st):
        ft, c = self.ft, self.c
        sides = st.get("sides") or {}
        tot = sum(float((sides.get(s) or {}).get("bal", {}).get("total") or 0) for s in ("L", "S") if (sides.get(s) or {}).get("bal"))
        on_ = [(sides.get(s) or {}) for s in ("L", "S") if (sides.get(s) or {}).get("open") or ((sides.get(s) or {}).get("cf") or {}).get("on", True)]
        need = sum(self.rule_now(d)[2] for d in on_) if on_ else float(st.get("need_total") or 0)   # B713: the running trade's own rule, not the next one's
        new = any(self.rule_now(d)[0] for d in on_)
        spare = tot - need
        ceil = float((st.get("settings") or {}).get("ceiling") or 0)

        def tile(label, value, sub, col=None):
            return ft.Container(content=ft.Column([self.t(label, 12, c["MUTED"]), self.t(value, 20, col or c["WHITE"], True), self.t(sub, 12, c["MUTED"])], spacing=0),
                                bgcolor=c["PANEL2"], border_radius=8, padding=6, expand=True)
        cfs = [((st.get("settings") or {}).get("sides") or {}).get(s) or {} for s in ("L", "S")]
        keys = {(int(cf.get("lev", 0)), int(cf.get("range", 0)), int(cf.get("max_avg", 0))) for cf in cfs}
        worst = WORST_NEED.get(next(iter(keys))) if len(keys) == 1 and not new else None
        if worst and cfs[0]:   # the test ran the Anmol sizes ($15 start, $11 average); smaller sizes need that much less
            worst = worst * ladder_cap(cfs[0]) / ladder_cap(dict(cfs[0], base=15, avg=11))
        rows = [ft.Row([tile("खाते में (Delta)", "$%.0f" % tot, _r(tot)), tile("औसत भरने को चाहिए", "$%.0f" % need, _r(need))], spacing=6),
                self.t(("बुरे दौर के लिए (2 साल की परख, दोनों तरफ़): करीब $%.0f (%s)" % (worst, _r(worst))) if worst else
                       "बुरे दौर का पैसा: नए नियम की 2 साल की परख हो चुकी, ज़रूरत और स्टॉप का घाटा हर तरफ़ के कार्ड में" if new else
                       "बुरे दौर का पैसा: इस सेटिंग की परख नहीं हुई", 12, c["GOLD"]),
                self.t(("ख़ाली बचा %s (%s)" % (_m(spare), _r(spare))) if spare >= 0 else ("कमी %s (%s) • पैसा डालें, तब तक नया सौदा नहीं" % (_m(spare), _r(spare))), 14,
                       c["GREEN"] if spare >= 0 else c["RED"], True),
                self.t("आपकी सीमा $%.0f तक%s" % (ceil, " • ⚠ ज़रूरत सीमा से ज़्यादा" if need > ceil else ""), 12, c["RED"] if need > ceil else c["MUTED"])]
        return self.box(rows)

    def mode_row(self, st):
        ft, c = self.ft, self.c
        auto = st.get("close_mode") == "auto"
        return self.box([ft.Row([self.t("एक तरफ़ भागने पर काटना", 14, c["GOLD"], True),
                                 ft.Row([self.chip("हाथ से", not auto, lambda: self.ask_mode("manual")), self.chip("अपने-आप", auto, lambda: self.ask_mode("auto"))], spacing=4)],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
                         self.t("अभी चालू: %s • Delta पर लगा स्टॉप दोनों में रहता है" % ("अपने-आप (चेतावनी 1 मिनट रहे तो बोट काटेगा)" if auto else "हाथ से (ऐप बताएगा, काटेंगे आप)"),
                                12, c["MUTED"])])

    def total_line(self, st):
        """B687: one tile with both sides added - total = booked (closed trades, fees and funding taken off) + open now (fees paid so far and the fee to close taken off)"""
        ft, c = self.ft, self.c
        sides = st.get("sides") or {}
        f = lambda s, k: float((sides.get(s) or {}).get(k) or 0)
        booked = f("L", "pnl") + f("S", "pnl")
        opn = sum(f(s, "open_net") if (sides.get(s) or {}).get("open") else 0.0 for s in ("L", "S"))
        day = st.get("day") or {}
        today = float(day.get("L") or 0) + float(day.get("S") or 0)
        tot = booked + opn
        g = lambda x: c["GREEN"] if x > 0 else c["RED"] if x < 0 else c["WHITE"]
        return ft.Container(content=ft.Column([
            ft.Row([self.t("दोनों तरफ़ कुल (पक्का + खुला)", 12, c["MUTED"]), self.t("%s (%s)" % (_m(tot), _r(tot)), 20, g(tot), True)], spacing=6, wrap=True),
            ft.Row([self.t("पक्का (बंद सौदे) %s" % _m(booked), 12, g(booked)), self.t("अभी खुला %s" % _m(opn), 12, g(opn)),
                    self.t("आज का पक्का %s" % _m(today), 12, g(today))], spacing=10, wrap=True),
            self.t("फ़ीस कटकर, Delta के अपने fills से (funding नहीं गिना; पैसा डालना/निकालना मुनाफ़ा नहीं) • खुला = अभी काटें तो", 11, c["MUTED"])], spacing=2),
            border=ft.border.all(1, c["MUTED"]), border_radius=8, padding=6)

    def side_card(self, st, s):
        ft, c = self.ft, self.c
        d = (st.get("sides") or {}).get(s) or {}
        cf = d.get("cf") or {}
        name = "LONG" if s == "L" else "SHORT"
        col = c["CALL"] if s == "L" else c["PUT"]
        g = lambda x: c["GREEN"] if (x or 0) >= 0 else c["RED"]
        bal = d.get("bal") or {}
        new, pl, need = self.rule_now(d)
        spare = float(bal.get("total") or 0) - need if bal else None
        head = "नया नियम • %sx • स्टॉप %s%% • %s औसत" % (pl.get("lev", "—"), _n0(pl.get("stop_pct")), pl.get("max", "—")) if new else \
            "%sx • रेंज %s%% • %s औसत" % (cf.get("lev", "—"), cf.get("range", "—"), cf.get("max_avg", "—"))
        # B735 (owner 31 Dec 21:25, on this page): the running trade's profit or loss is what stands out; how the rule works is folded under it
        rows = [ft.Row([ft.Row([ft.Container(content=self.t(name, 12, c["BG"], True), bgcolor=col, border_radius=12, padding=ft.padding.symmetric(horizontal=7, vertical=3)),
                                self.t(_m(d.get("open_net", d.get("upnl"))) if d.get("open") else "खुला नहीं", 22 if d.get("open") else 14,
                                       g(d.get("open_net", d.get("upnl"))) if d.get("open") else c["MUTED"], True)], spacing=8, tight=True),
                        ft.Row([self.t("पक्का", 11, c["MUTED"]), self.t(_m(d.get("pnl")), 14, g(d.get("pnl")), True)], spacing=5, tight=True)],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)]
        how = [self.t(head, 13, None, True), self.t("खाते में $%.0f • चाहिए $%.0f • %s" % (float(bal.get("total") or 0), need,
                                                         ("ख़ाली " + _m(spare)) if (spare or 0) >= 0 else ("कमी " + _m(spare))), 12,
                       c["MUTED"] if (spare or 0) >= 0 else c["RED"])]
        if d.get("open"):
            lp = d.get("liq_pct")
            how.append(self.t("औसत %s/%s • भाव %s • TP %s • स्टॉप %s" % (d.get("n", 0), d.get("max", 0), _p(d.get("avg")), _p(d.get("tp")), _p(d.get("stop"))),
                               12, c["WHITE"]))
            how.append(self.t("liq %s (%s) • स्टॉप पर घाटा %s (%s)" % (_p(d.get("liq")), ("%s%% दूर" % lp) if lp is not None else "Delta ने नहीं बताया",
                                                                     _m(d.get("at_stop")), _r(d.get("at_stop"))), 12, c["GOLD"] if (lp or 99) < 5 else c["MUTED"]))   # B704 (Doc list)
            if d.get("avg_why"):
                rows.append(self.t("अगला औसत क्यों नहीं: " + str(d["avg_why"]), 12, c["GOLD"]))
            how.append(self.t("Delta पर लगे ऑर्डर: %s • स्टॉप और TP हमेशा" % d.get("orders", 0), 12, c["MUTED"]))
        if d.get("open") and (d.get("widened") or d.get("margin_added")):
            how.append(self.t("चलते सौदे में: %sx • रेंज %s%% • रेंज बढ़ाई %d बार • margin जोड़ा $%.2f" % (d.get("run_lev"), d.get("run_range"), d.get("widened", 0), d.get("margin_added", 0)), 12, c["WHITE"]))
        if d.get("liq_stop"):   # B732
            rows.append(self.t("पैसा कम: स्टॉप liq से पहले %s पर • नए औसत रुके • पैसा डालने पर अपने-आप वापस" % _p(d.get("stop")), 13, c["RED"], True))
        elif d.get("short"):
            rows.append(self.t("पैसा कम: $%.0f • स्टॉप से पहले liq आ सकता है • पैसा डालें या रेंज घटाएँ" % d["short"], 13, c["RED"], True))
        if d.get("hold_why"):
            rows.append(self.t(d["hold_why"], 12, c["GOLD"]))
        if d.get("unfunded") and not d.get("avg_why"):
            rows.append(self.t("पैसा कम: औसत %s Delta पर नहीं लगे • स्टॉप और TP लगे हैं • पैसा डालें या औसत घटाएँ" % ", ".join(str(x) for x in d["unfunded"]), 12, c["RED"]))
        for k in ("mismatch", "block"):
            if d.get(k) and (k == "mismatch" or st.get("demo_on")):
                rows.append(self.t(("⚠ हिसाब नहीं मिल रहा: " if k == "mismatch" else "नया सौदा नहीं: ") + str(d[k]), 12, c["RED"]))
        w = d.get("warn") or {}
        if d.get("open") and w.get("why"):
            extra = ladder_cap(cf) - ladder_cap(cf, d.get("n", 0)) if cf else 0
            rows.append(ft.Container(content=ft.Column([
                self.t("⚠ %s: पैसा मत डालें, काट देना बेहतर" % name, 15, c["RED"], True),
                self.t("क्यों: " + " • ".join(w["why"]), 12, c["WHITE"]),
                self.t("अभी काटें तो %s (%s) • स्टॉप तक रुकें तो %s (%s)" % (_m(d.get("upnl")), _r(d.get("upnl")), _m(d.get("at_stop")), _r(d.get("at_stop"))), 13, c["WHITE"], True),
                self.t("चलाते रहने में और बँधेगा: $%.0f (%s)" % (extra, _r(extra)), 12, c["MUTED"]),
                self.btn("यह तरफ़ अभी काटो", lambda s=s: self.ask_close(s), color=c["RED"], expand=False)], spacing=3),
                border=ft.border.all(2, c["RED"]), border_radius=8, padding=6))
        how += self.pol_rows(d, s, "")
        return self.box(rows + [self.fold("side_" + s, "%s का नियम, औसत और काटने के बटन" % name, how)], border=(2, col))

    def sol_rows(self, st):
        """B735: the SOL Demo on the one crypto page: both sides' profit or loss first, then what is wrong, then the buttons; money, limits, comparison and settings folded."""
        c, on, day, bad = self.c, bool(st.get("demo_on")), st.get("day") or {}, st.get("safety")
        f = lambda s: float(day.get(s) or 0)   # noqa: E731
        rows = self.safe_list(self.pressed_rows, st) + [self.safe(self.total_line, st)] + [self.safe(self.side_card, st, s) for s in ("L", "S")]
        if bad is not None:
            rows.append(self.t("सुरक्षित ✓" if not bad else "⚠ " + " • ".join(bad), 13, c["GREEN"] if not bad else c["RED"], True))
        if st.get("stale_reason"):
            rows.append(self.t("सर्वर का ताज़ा जवाब नहीं आया (%s) • पुराने अंक" % st["stale_reason"], 12, c["GOLD"]))
        if st.get("err") and st.get("err") != "NO_KEY":
            rows.append(self.t("Delta से गड़बड़: %s" % st["err"], 12, c["RED"]))
        rows.append(self.t("आज का पक्का %s / घाटा सीमा $%.0f%s" % (_m(f("L") + f("S")), float((st.get("settings") or {}).get("day_loss") or 40), " • सीमा पूरी, आज नया सौदा नहीं" if st.get("day_hit") else ""), 13,
                           c["RED"] if st.get("day_hit") else c["WHITE"]))
        rows.append(self.ft.Row([self.btn("DEMO SOL बंद करो" if on else "DEMO SOL चालू करो", self.ask_onoff), self.btn("DEMO SOL सब काटो", self.ask_close_all, strong=True)], spacing=6))
        age = st.get("age")
        rows.append(self.fold("sol_money", "खाते का पैसा और काटने का तरीका", [
            self.safe(self.money_box, st), self.safe(self.mode_row, st), self.t("सीमा पूरी होने पर भी पहले से Delta पर लगे औसत भर सकते हैं; स्टॉप वहीं रहता है", 12, c["MUTED"]),
            self.t("अंक Delta से • %ss पुराना • Delta तक %s ms • %s" % (age if age is not None else "—", st.get("ms") or "—", "Demo चालू" if on else "Demo बंद"), 12, c["MUTED"])]))
        rows.append(self.fold("sol_cmp", "पेपर से तुलना", [self.safe(self.compare_line, st), self.safe(self.p5_line, st)]))
        return rows + self.safe_list(self.settings_box, st)

    def pol_rows(self, d, s, pre):
        """B704: the one hedge policy on this side - its own switch (OFF at start, only your press), 3 main numbers, and Hold / end /
        averages again / cut with the money check. pre = "" for SOL, "eth_" for the ETH hedge."""
        ft, c = self.ft, self.c
        p = d.get("pol")
        if not isinstance(p, dict):
            return []
        name = ("ETH " if pre else "") + ("LONG" if s == "L" else "SHORT")
        on = bool(p.get("on"))
        rows = [ft.Row([self.t("नया नियम (एक नीति) • %s: %s" % (name, "चालू" if on else "बंद"), 13, c["GOLD"], True),
                        self.btn("बंद करो" if on else "चालू करो", lambda: self.ask_pol(pre, s, "off" if on else "on", d), expand=False)],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
                self.t("%s औसत • हर ऑर्डर $%s • %sx • स्टॉप %s%% • सब भरें तो चाहिए $%s, स्टॉप पर घाटा $%s" % (
                    p.get("max", "—"), _n0(p.get("size")), p.get("lev", "—"), _n0(p.get("stop_pct")), _n0(p.get("need")), _n0(p.get("loss"))), 11, c["MUTED"])]
        if p.get("rule") == "new":
            rows.append(self.t("औसत %s/%s • लक्ष्य %s%% • स्टॉप %s%%%s" % (d.get("n", 0), p.get("max", "—"), p.get("tgt_pct", "—"), _n0(p.get("stop_pct")),
                                                                       " • होल्ड पर" if p.get("hold") else " • चेतावनी: औसत रुके" if p.get("frozen") else ""), 13, c["WHITE"], True))
            acts = [self.btn("होल्ड हटाओ" if p.get("hold") else "होल्ड (65%)", lambda: self.ask_pol(pre, s, "end" if p.get("hold") else "hold", d), color=c["GOLD"])]
            if p.get("frozen") and not p.get("hold"):
                acts.append(self.btn("औसत फिर चालू", lambda: self.ask_pol(pre, s, "resume", d)))
            acts.append(self.btn("अभी काटो", lambda: self.ask_pol(pre, s, "cut", d), color=c["RED"]))
            rows.append(ft.Row(acts, spacing=6))
        elif d.get("open") and on:
            rows.append(self.t("चलता सौदा पुराने नियम पर पूरा होगा, नया नियम अगले सौदे से", 12, c["MUTED"]))
        if p.get("cycles"):
            rows.append(self.t("नए नियम का पक्का %s (%s सौदे, अलग गिना)" % (_m(p.get("pnl")), p.get("cycles")), 12, c["GREEN"] if (p.get("pnl") or 0) >= 0 else c["RED"]))
        return [self.box(rows, border=(1, c["GOLD"]))]

    def ask_pol(self, pre, s, what, d):
        name = ("ETH " if pre else "SOL ") + ("LONG" if s == "L" else "SHORT")
        p = d.get("pol") or {}
        if what == "cut":
            act = (pre + "close_" + s) if pre else ("close_" + s)
            title, text = "%s अभी काटें?" % name, "सौदा अभी बाज़ार भाव पर बंद होगा, बचे ऑर्डर हटेंगे, फिर यह तरफ़ 30 मिनट रुकेगी।"
        elif what == "hold":
            have = float((d.get("bal") or {}).get("total") or 0) if d.get("bal") else None
            need = p.get("hold_need")
            title = "%s होल्ड करें?" % name
            text = "औसत रुकेंगे, स्टॉप पहली एंट्री से 65%% पर जाएगा और liq उससे आगे रखने को खाते का पैसा position में जाएगा.\nचाहिए $%s • है $%s" % (_n0(need), _n0(have))
            if need is not None and have is not None and have < float(need):
                text += "\n\n⚠ कमी $%s: सर्वर होल्ड नहीं करेगा" % _n0(float(need) - have)
            act = pre + "pol_hold_" + s
        elif what == "end":
            title, text, act = "%s होल्ड हटाएँ?" % name, "स्टॉप वापस नियम के % पर। भाव उससे आगे है तो सौदा अभी कट जाएगा।", pre + "pol_end_" + s
        elif what == "resume":
            title, text, act = "%s के औसत फिर चालू करें?" % name, "चेतावनी इस सौदे में फिर औसत नहीं रोकेगी।", pre + "pol_resume_" + s
        elif what == "on":
            title, text, act = "%s पर नया नियम चालू करें?" % name, "Demo (नक़ली पैसा) में इस तरफ़ का अगला सौदा नए नियम से खुलेगा; चलता सौदा पुराने नियम पर पूरा होगा।", pre + "pol_on_" + s
        else:
            title, text, act = "%s पर नया नियम बंद करें?" % name, "अगला सौदा पुराने नियम से। नए नियम का खुला सौदा अपने नियम पर पूरा होगा।", pre + "pol_off_" + s
        if pre:
            import delta_rules_page as rp
            self.confirm(title, text, lambda: self.page.run_task(rp.send, self, act, title.rstrip("?")))
        else:
            self.confirm(title, text, lambda: self.page.run_task(self.send, act, title.rstrip("?")))

    def compare_line(self, st):
        c = self.c
        sd = lambda s: (st.get("sides") or {}).get(s) or {}   # B698: the same open figure as the head (after fees), not the bare price gain
        demo = sum(float(sd(s).get("pnl") or 0) + (float(sd(s).get("open_net", sd(s).get("upnl")) or 0) if sd(s).get("open") else 0.0) for s in ("L", "S"))
        cmp = st.get("cmp") or {}
        paper = sum(float((cmp.get(s) or {}).get("net") or 0) for s in ("L", "S"))
        if not st.get("started_at"):
            return self.t("paper से तुलना: Demo चालू होने के बाद, उसी समय से, उन्हीं सेटिंग पर", 12, c["MUTED"])
        since = time.strftime("%d %b %H:%M", time.localtime(st["started_at"]))
        new = [n for s, n in (("L", "LONG"), ("S", "SHORT")) if self.rule_now(sd(s))[0] or ((sd(s).get("pol") or {}).get("cycles"))]
        words = ("Demo %s नए नियम पर, paper पुराने पर, इसलिए बराबरी की तुलना नहीं" % " और ".join(new)) if new else "वही सेटिंग"   # B713
        return self.t("paper से तुलना (%s से, %s): Demo %s • paper %s • फ़र्क़ %s (फ़ीस, फिसलन, testnet भाव)" % (since, words, _m(demo), _m(paper), _m(demo - paper)), 12, c["WHITE"])

    def p5_line(self, st):
        """B677: record-only paper line 5x / 30 % / 10 averages, both sides (fees, spread, funding counted)"""
        c, p = self.c, st.get("p5") or {}
        if not p.get("since") or "net" not in p:
            return self.t("paper 5x/30%: शुरू होने का इंतज़ार (असली SOL भाव पर, सिर्फ़ रिकॉर्ड)", 12, c["MUTED"])
        since = time.strftime("%d %b %H:%M", time.localtime(p["since"]))
        return self.t("paper 5x/30%%/10 (%s से, दोनों तरफ़): कुल %s • खुले में बँधा $%.0f • सबसे बुरी गिरावट %s • TP %d स्टॉप %d (फ़ीस $%.1f, funding %s)" % (
            since, _m(p["net"]), p.get("open_margin", 0), _m(p.get("worst", 0)), p.get("tp", 0), p.get("stops", 0), p.get("fees", 0), _m(p.get("fund", 0))),
            12, c["WHITE"])

    # ---------- settings with the before-apply check
    def settings_box(self, st):
        ft, c = self.ft, self.c
        cur = (st.get("settings") or {})
        sides_cur = cur.get("sides") or {}
        if not self.draft.get("sides"):
            self.draft.update({"sides": {s: dict(sides_cur.get(s) or {"lev": 15, "range": 10, "max_avg": 10}) for s in ("L", "S")},
                               "rest_avg": cur.get("rest_avg", 2), "day_loss": cur.get("day_loss", 40), "ceiling": cur.get("ceiling", 600),
                               "trade_loss_cap": cur.get("trade_loss_cap", 150), "total_loss": cur.get("total_loss", 200)})
        out = []
        for s in ("L", "S"):
            cf = self.draft["sides"][s]
            p = plan(cf)
            name = "LONG" if s == "L" else "SHORT"
            row = [self.t("%s की सेटिंग (बदलें, फिर नीचे लगाओ)" % name, 13, c["GOLD"], True),
                   ft.Row([self.t("लीवरेज", 12, c["MUTED"])] + [self.chip("%dx" % lv, cf.get("lev") == lv, lambda s=s, lv=lv: self.set_draft(s, "lev", lv)) for lv in LEVS], wrap=True, spacing=4),
                   ft.Row([self.t("रेंज", 12, c["MUTED"])] + [self.chip("%d%%" % x, cf.get("range") == x, lambda s=s, x=x: self.set_draft(s, "range", x),
                                                                       bad=self.money(st, s) < ladder_loss(dict(cf, range=x))["need"]) for x in RANGES], wrap=True, spacing=4),
                   ft.Row([self.t("औसत", 12, c["MUTED"])] + [self.chip(str(n), cf.get("max_avg") == n, lambda s=s, n=n: self.set_draft(s, "max_avg", n)) for n in AVGS], wrap=True, spacing=4)]
            ll, have = ladder_loss(cf), self.money(st, s)
            row.append(self.t("औसत भरने को $%.0f • स्टॉप पर घाटा $%.0f (%s) • चाहिए कुल $%.0f%s • खाते में $%.0f" % (
                ll["orders"], ll["loss"], _r(ll["loss"]), ll["need"], (" (margin +$%.0f जुड़ेगा)" % ll["extra"]) if ll["extra"] > 0.5 else "", have), 12, c["WHITE"]))
            if have < ll["need"]:
                row.append(self.t("पैसा कम: $%.0f • यह रेंज अभी नहीं लगेगी" % (ll["need"] - have), 12, c["RED"], True))
            if ll["loss"] > float(self.draft.get("trade_loss_cap") or 150):
                row.append(self.t("स्टॉप घाटा आपकी सौदा-सीमा $%.0f से ज़्यादा: लगाने पर दूसरी बार पूछेगा" % float(self.draft.get("trade_loss_cap") or 150), 12, c["GOLD"]))
            row += self.plan_rows(st, s, cf)
            out.append(self.box(row))
        more = ft.Row([self.t("Delta पर पहले से औसत", 12, c["MUTED"])] + [self.chip(str(k), self.draft.get("rest_avg") == k, lambda k=k: self.set_top("rest_avg", k)) for k in (1, 2, 3)],
                      wrap=True, spacing=4)
        dl = ft.Row([self.t("रोज़ घाटा सीमा", 12, c["MUTED"])] + [self.chip("$%d" % k, self.draft.get("day_loss") == k, lambda k=k: self.set_top("day_loss", k)) for k in (20, 40, 60, 100)],
                    wrap=True, spacing=4)
        cl = ft.Row([self.t("कुल पैसे की सीमा", 12, c["MUTED"])] + [self.chip("$%d" % k, self.draft.get("ceiling") == k, lambda k=k: self.set_top("ceiling", k)) for k in (400, 600, 800, 1000, 1500)],
                    wrap=True, spacing=4)
        tc = ft.Row([self.t("एक सौदे की घाटा सीमा", 12, c["MUTED"])] + [self.chip("$%d" % k, self.draft.get("trade_loss_cap") == k, lambda k=k: self.set_top("trade_loss_cap", k)) for k in (100, 150, 250, 400, 600)],
                    wrap=True, spacing=4)
        tl = ft.Row([self.t("कुल घाटा सीमा", 12, c["MUTED"])] + [self.chip("$%d" % k, self.draft.get("total_loss") == k, lambda k=k: self.set_top("total_loss", k)) for k in (100, 200, 400, 800)],
                    wrap=True, spacing=4)
        changed = self.changes(st)
        out.append(self.box([more, dl, cl, tc, tl] + [self.t(x, 12, c["GOLD"]) for x in changed] +
                            self.pending_lines(st) +
                            [ft.Row([self.btn("बदलाव लगाओ", self.ask_apply), self.btn("वापस पहले जैसा", self.reset_draft)], spacing=6)]))
        if "demo_fold_settings" not in self.cache and "demo_set_open" in self.cache:
            self.cache["demo_fold_settings"] = bool(self.cache.get("demo_set_open"))
        new = [n for x, n in (("L", "LONG"), ("S", "SHORT")) if ((((st.get("sides") or {}).get(x) or {}).get("pol") or {}).get("on"))]
        if new and out:   # B713
            out.insert(0, self.t("%s में नया नियम चालू है: वहाँ का अगला सौदा यह लीवरेज, रेंज और औसत नहीं पढ़ता • नीचे की घाटा-सीमाएँ सब पर लागू" % " और ".join(new), 12, c["GOLD"]))
        return [self.fold("settings", "सेटिंग: लीवरेज, रेंज, औसत, सीमाएँ", out)]

    def plan_rows(self, st, s, cf):
        """B682 (owner 24 Dec 15:09-15:10): a wider range on a RUNNING side - four ways, each with its money; a way the money cannot
        carry is greyed out with how much is short. A choice is sent only on its own button and a confirm with its figures."""
        ft, c = self.ft, self.c
        d = (st.get("sides") or {}).get(s) or {}
        ch = (d.get("choices") or {}).get(str(cf.get("range")))
        if not d.get("open") or not ch:
            return []
        name = "LONG" if s == "L" else "SHORT"
        rows = [self.t("%s चलता सौदा: दायरा %s%% → %s%% • चार रास्ते" % (name, d.get("run_range"), cf.get("range")), 13, c["GOLD"], True)]
        titles = {"A": "A • जैसा है", "B": "B • कम पैसे में", "C": "C • 5 और औसत", "D": "D • कुछ हिस्सा काटकर आगे"}
        for k in ("A", "B", "C", "D"):
            x = ch.get(k) or {}
            if x.get("na"):
                rows.append(self.t("%s: %s" % (titles[k], x["na"]), 12, c["MUTED"]))
                continue
            line = "%s: %s • चाहिए $%.0f • खाते में $%.0f • स्टॉप पर घाटा $%.0f • नया औसत %s • बराबर होने को %s%%" % (
                titles[k], x.get("text", ""), x["need"], x["money"], x["loss"], x["avg"], x.get("be_pct"))
            if k == "D":
                line += " • अभी पक्का घाटा %s • %d contract रहेंगे" % (_m(x.get("booked")), x.get("keep", 0))
            ok = bool(x.get("fits"))
            rows.append(self.t(line + ("" if ok else " • पैसा कम: $%.0f" % x.get("short", 0)), 12, c["WHITE"] if ok else c["MUTED"]))
            if ok:
                rows.append(self.btn("%s चुनें" % titles[k].split(" • ")[0], lambda k=k, x=x: self.ask_plan(s, int(cf["range"]), k, x), expand=False))
        return [self.box(rows)]

    def ask_plan(self, s, rng, k, x):
        name = "LONG" if s == "L" else "SHORT"
        text = "%s: दायरा %d%% • %s\nचाहिए $%.0f, खाते में $%.0f • स्टॉप पर घाटा $%.0f • नया औसत %s" % (name, rng, x.get("text", ""), x["need"], x["money"], x["loss"], x["avg"])
        act = "plan_%s_%d_%s" % (s, rng, k) + ("_%d" % int(x.get("part") or 0) if k == "D" else "")
        if k == "D":
            text += "\nपहले %d%% हिस्सा market पर कटेगा: अभी पक्का घाटा %s। फिर नया स्टॉप, फिर पुराना हटेगा।" % (x.get("part", 0), _m(x.get("booked")))
        cap = float(((self.state or {}).get("settings") or {}).get("trade_loss_cap") or 150)
        if x.get("loss", 0) > cap:
            self.confirm("Demo: दायरा-योजना %s?" % k, text, lambda: self.confirm(
                "दूसरी हाँ: घाटा सीमा से ऊपर", "स्टॉप पर घाटा $%.0f आपकी सौदा-सीमा $%.0f से ज़्यादा होगा। फिर भी?" % (x["loss"], cap),
                lambda: self.page.run_task(self.send, act + "_cap", "योजना भेजी")))
            return
        self.confirm("Demo: दायरा-योजना %s?" % k, text, lambda: self.page.run_task(self.send, act, "योजना भेजी"))

    def pending_lines(self, st):
        """B685: a chip that differs from what is applied says so beside the button, per side, so it is not missed"""
        cur = (st.get("settings") or {}).get("sides") or {}
        out = [self.t(self.apply_note, 12, self.c["RED"], True)] if getattr(self, "apply_note", "") else []
        for s in ("L", "S"):
            a, b = cur.get(s) or {}, (self.draft.get("sides") or {}).get(s) or {}
            if not a or not b:
                continue
            diff = ["%s %s, अभी लगा %s" % (lbl, fmt % b.get(k), fmt % a.get(k)) for k, lbl, fmt in
                    (("lev", "लीवरेज चुना", "%sx"), ("range", "रेंज चुनी", "%s%%"), ("max_avg", "औसत चुने", "%s")) if a.get(k) != b.get(k)]
            if diff:
                out.append(self.t("%s: %s • बदलाव लगाओ दबाएँ" % ("LONG" if s == "L" else "SHORT", " • ".join(diff)), 12, self.c["GOLD"], True))
        return out

    def changes(self, st):
        """what the change does: now (running trade) and from the next trade"""
        cur = (st.get("settings") or {}).get("sides") or {}
        rows = []
        for s in ("L", "S"):
            a, b = cur.get(s) or {}, self.draft["sides"][s]
            d = (st.get("sides") or {}).get(s) or {}
            name = "LONG" if s == "L" else "SHORT"
            if not a:
                continue
            now, nxt = [], []
            if a.get("range") != b.get("range"):
                (now if d.get("open") else nxt).append("स्टॉप %s%% → %s%% (पहली entry से)" % (a.get("range"), b.get("range")))
                if d.get("open") and d.get("first") and st.get("px"):
                    f, px = float(d["first"]), float(st["px"])
                    newstop = f * (1 - b["range"] / 100.0) if s == "L" else f * (1 + b["range"] / 100.0)
                    if (s == "L" and px <= newstop) or (s == "S" and px >= newstop):
                        now.append("⚠ भाव नया स्टॉप पार कर चुका: यह तरफ़ तुरंत कटेगी")
            if a.get("max_avg") != b.get("max_avg"):
                (now if d.get("open") else nxt).append("औसत %s → %s" % (a.get("max_avg"), b.get("max_avg")))
            if a.get("lev") != b.get("lev"):
                nxt.append("लीवरेज %sx → %sx (खुला सौदा अपना रखेगा)" % (a.get("lev"), b.get("lev")))
            if now:
                rows.append("%s अभी से: %s" % (name, " • ".join(now)))
            if nxt:
                rows.append("%s अगले सौदे से: %s" % (name, " • ".join(nxt)))
        return rows

    def set_draft(self, s, k, v):
        self.draft["sides"][s][k] = v
        self.paint()
        self._update()

    def set_top(self, k, v):
        self.draft[k] = v
        self.paint()
        self._update()

    def reset_draft(self):
        self.draft.clear()
        self.paint()
        self._update()

    def _update(self):
        try:
            self.control.update()
        except Exception:
            pass

    def money(self, st, s):
        """B681: money in that side's Delta account (what a range must fit in)"""
        try:
            return float((((st.get("sides") or {}).get(s) or {}).get("bal") or {}).get("total") or 0)
        except (TypeError, ValueError):
            return 0.0

    def ask_apply(self):
        st = self.state or {}
        short = [("LONG" if s == "L" else "SHORT") for s in ("L", "S")
                 if (st.get("sides") or {}).get(s, {}).get("key") and self.money(st, s) < ladder_loss(self.draft["sides"][s])["need"]]
        if short:
            self.apply_note = "नहीं लगा: %s में पैसा कम • पैसा डालें या रेंज/औसत घटाएँ" % ", ".join(short)   # B685: the reason stays on the page
            self.snack(self.apply_note)
            self.paint()
            self._update()
            return
        self.apply_note = ""
        cap = float(self.draft.get("trade_loss_cap") or 150)
        over = [("LONG" if s == "L" else "SHORT") for s in ("L", "S") if ladder_loss(self.draft["sides"][s])["loss"] > cap]
        self.draft["cap_ok"] = False
        if over:
            def second():
                self.draft["cap_ok"] = True
                self.confirm("दूसरी हाँ: घाटा सीमा से ऊपर", "%s: स्टॉप पर घाटा आपकी सौदा-सीमा $%.0f से ज़्यादा होगा। फिर भी लगाएँ?" % (", ".join(over), cap),
                             lambda: self.page.run_task(self.save_settings))
            self.confirm("Demo सेटिंग लगाएँ?", "\n".join(self.changes(st) or ["कोई बड़ा बदलाव नहीं"]), second)
            return
        need = sum(ladder_loss(self.draft["sides"][s])["need"] for s in ("L", "S"))
        lines = self.changes(self.state or {}) or ["कोई बड़ा बदलाव नहीं"]
        text = "\n".join(lines) + "\n\nदोनों तरफ़ सारे औसत पर चाहिए: $%.0f (%s)%s" % (need, _r(need), " • ⚠ आपकी सीमा से ज़्यादा" if need > float(self.draft.get("ceiling") or 0) else "")
        self.confirm("Demo सेटिंग लगाएँ?", text, lambda: self.page.run_task(self.save_settings))

    async def save_settings(self):
        body = {"sides": self.draft["sides"], "rest_avg": self.draft.get("rest_avg", 2), "day_loss": self.draft.get("day_loss", 40),
                "ceiling": self.draft.get("ceiling", 600), "close_mode": (self.state or {}).get("close_mode", "manual"),
                "trade_loss_cap": self.draft.get("trade_loss_cap", 150), "total_loss": self.draft.get("total_loss", 200), "cap_ok": bool(self.draft.get("cap_ok"))}
        out = await asyncio.to_thread(self.gw.demo_settings_save, body)
        self.snack("सेटिंग लग गई" if out.get("ok") else "सेटिंग नहीं लगी: %s" % (out.get("reason") or "?"))
        self.apply_note = "" if out.get("ok") else "सेटिंग नहीं लगी: %s" % (out.get("reason") or out.get("detail") or "?")
        if out.get("ok"):
            # B685: the chips keep what was just applied (a refresh right after the save could still carry the old settings and the
            # chips went back to them); the page's "applied" values follow the server's own answer
            saved = out.get("settings") if isinstance(out.get("settings"), dict) else body
            self.draft.clear()
            self.draft.update(json.loads(json.dumps(saved)))
            st = dict(self.state or {})
            st["settings"] = dict(st.get("settings") or {}, **json.loads(json.dumps(saved)))
            self.state = st
        await self.refresh()

    # ---------- the owner's buttons
    async def send(self, action, ok_text):
        out = await asyncio.to_thread(self.gw.demo_cmd, action)
        self.snack(ok_text if out.get("ok") else "नहीं हुआ: %s" % (out.get("reason") or "?"))
        await self.refresh()

    def ask_onoff(self):
        on = bool((self.state or {}).get("demo_on"))
        if on:
            self.confirm("Demo बंद करें?", "नया सौदा नहीं खुलेगा। खुले सौदों के स्टॉप और TP Delta पर लगे रहेंगे।",
                         lambda: self.page.run_task(self.send, "demo_off", "Demo बंद"))
        else:
            self.confirm("Demo चालू करें?", "यह Delta के Demo (testnet) खाते में नक़ली पैसे से सौदे खोलेगा। असली पैसा नहीं लगेगा।",
                         lambda: self.page.run_task(self.send, "demo_on", "Demo चालू"))

    def ask_close_all(self):
        self.confirm("सब बंद करें?", "दोनों तरफ़ के सौदे अभी बंद, सारे ऑर्डर हटेंगे, और Demo बंद हो जाएगा।",
                     lambda: self.page.run_task(self.send, "close_all", "सब बंद"))

    def ask_close(self, s):
        name = "LONG" if s == "L" else "SHORT"
        self.confirm("%s अभी काटें?" % name, "%s का सौदा अभी बाज़ार भाव पर बंद होगा और उसके बचे ऑर्डर हटेंगे। उसके बाद यह तरफ़ 30 मिनट रुकेगी।" % name,
                     lambda: self.page.run_task(self.send, "close_" + s, "%s बंद करने को भेजा" % name))

    def ask_mode(self, mode):
        if mode == (self.state or {}).get("close_mode", "manual"):
            return
        text = ("चेतावनी 1 मिनट बनी रहे तो बोट उस तरफ़ को अपने-आप काट देगा। Delta पर लगा स्टॉप भी रहेगा।" if mode == "auto"
                else "चेतावनी पर ऐप सिर्फ़ बताएगा, काटेंगे आप। Delta पर लगा स्टॉप रहेगा।")
        self.confirm("काटने का तरीका: %s?" % ("अपने-आप" if mode == "auto" else "हाथ से"), text,
                     lambda: self.page.run_task(self.send, "mode_" + mode, "तरीका बदला"))

    # ---------- keys: typed once, hidden, sent over HTTPS, never shown again
    def keys_box(self, st):
        """B681: built once (fields, buttons, the fold); a repaint only changes the status lines, and not even those while a key field
        has focus or holds text - so pasting a key is never interrupted"""
        ft, c = self.ft, self.c
        status = [self.t("Demo खाते की key (हर तरफ़ अलग सब-अकाउंट, या अलग Demo खाता)", 13, c["GOLD"], True),
                  *[self.t("%s key: %s" % ("LONG" if x == "L" else "SHORT", self.key_word(st, x)), 13,
                           c["GREEN"] if self.key_word(st, x).startswith("चल रही") else (c["RED"] if "नहीं मान" in self.key_word(st, x) else c["WHITE"]), True)
                    for x in ("L", "S")],
                  *[self.t("%s key: Delta खाता id %s" % ("LONG" if x == "L" else "SHORT", u), 12, c["MUTED"])
                    for x, u in ((x, ((st.get("sides") or {}).get(x) or {}).get("uid")) for x in ("L", "S"))
                    if u and ((st.get("sides") or {}).get(x) or {}).get("key_state", "ok") == "ok"],
                  *[self.t("%s key: %s" % ("LONG" if x == "L" else "SHORT", e), 12, c["RED"], True)
                    for x, e in ((x, ((st.get("sides") or {}).get(x) or {}).get("key_err")) for x in ("L", "S")) if e],
                  self.t("नए नियमों के 3 खाते (ETH LONG, ETH SHORT, BTC + सोना): हर एक अलग सब-अकाउंट, SOL वाले दोनों से अलग", 12, c["GOLD"], True),
                  *[self.t("%s key: %s" % (self.key_name(x), self.rule_key_word(x)), 12, c["GREEN"] if self.rule_key_word(x).startswith("चल रही") else
                           (c["RED"] if "नहीं मान" in self.rule_key_word(x) else c["WHITE"]), True) for x in ("A", "B", "C")],
                  self.t("key और secret सिर्फ़ यहीं डालें, चैट में कभी नहीं। भेजने के बाद ये फ़ोन पर नहीं रहतीं और वापस नहीं दिखतीं।", 11, c["MUTED"])]
        if self._keys_box is None:
            self._keys_status = ft.Column(status, spacing=2)
            rows = [self._keys_status]
            for s in ("L", "S", "A", "B", "C"):
                f = self.key_fields.get(s)
                if f is None:
                    mk = lambda label: ft.TextField(label=label, password=True, can_reveal_password=False, dense=True, autocorrect=False,
                                                    enable_suggestions=False, color=c["WHITE"], border_color=c["BORDER"],
                                                    on_focus=lambda _e: setattr(self, "key_focus", True), on_blur=lambda _e: setattr(self, "key_focus", False))
                    name = self.key_name(s)
                    f = (mk("%s key" % name), mk("%s secret" % name))
                    self.key_fields[s] = f
                rows += [f[0], f[1], ft.Row([self.btn("%s key भेजें" % self.key_name(s), lambda s=s: self.ask_keys(s)),
                                             self.btn("key हटाओ", lambda s=s: self.ask_remove_key(s), color=c["RED"])], spacing=6)]
            self._keys_box = self.box(rows)
        elif not self.keys_editing():
            self._keys_status.controls = status
        return [self.fold("keys", "Demo key जोड़ें", [self._keys_box])]   # B692 (owner 25 Dec): always closed at start - the first paint has no state yet and read as "no key"

    def rule_key_word(self, s):
        import delta_rules_page
        rs = self.rules or {}
        if rs.get("keys") is None and (self.state or {}).get("keys") is not None:   # the SOL Demo's answer carries the same key flags
            rs = dict(rs, keys=(self.state or {}).get("keys"))
        return delta_rules_page.key_word(rs, s)

    def key_word(self, st, s):
        """B685: the real state of one side's key - from the Demo service when it reports it, else from the saved-key flag"""
        sd = (st.get("sides") or {}).get(s) or {}
        ks = sd.get("key_state")
        saved = bool((st.get("keys") or {}).get(s))
        if ks is None and st.get("keys") is None:
            return "देख रहा है…"   # B692: no server state yet - not "no key"
        if ks is None:
            ks = ("refused" if sd.get("key_err") else "wait") if saved else "none"
        if not saved and ks != "none" and st.get("keys") is not None:
            ks = "none"   # the key file has no key for this side any more
        return {"ok": "चल रही ✓ (Delta जवाब दे रहा है)", "refused": "सहेजी है, पर Delta नहीं मान रहा",
                "wait": "सहेजी है, Delta के जवाब का इंतज़ार", "none": "नहीं"}[ks]

    def ask_remove_key(self, s):
        sd = ((self.state or {}).get("sides") or {}).get(s) or {}
        name = self.key_name(s)
        if s in ("A", "B"):   # B693
            sd = (((self.rules or {}).get("eth") or {}).get("sides") or {}).get("L" if s == "A" else "S") or {}
        elif s == "C":
            sd = {"open": any(((self.rules or {}).get(k) or {}).get("pos") for k in ("btc", "gold"))}
        if sd.get("open") or int(sd.get("orders") or 0) > 0:
            self.snack("%s पर Demo सौदा या ऑर्डर खुला है: पहले उसे बंद करें, फिर key हटेगी" % name)
            return
        self.confirm("%s key हटाएँ?" % name, "सर्वर से यह key मिट जाएगी। Delta पर आपकी key वैसी ही रहती है; वहाँ भी हटाना हो तो Delta में हटाएँ।",
                     lambda: self.page.run_task(self.remove_key, s))

    async def remove_key(self, s):
        out = await asyncio.to_thread(self.gw.demo_keys_remove, s)
        if out.get("ok"):
            self.snack("key हटा दी • कुछ सेकंड में 'नहीं' दिखेगा")
        elif out.get("reason") == "OPEN_TRADE":
            self.snack("उस तरफ़ सौदा या ऑर्डर खुला है: key नहीं हटी")
        else:
            self.snack("key नहीं हटी: %s" % (out.get("reason") or out.get("detail") or "?"))
        await self.refresh()

    def ask_keys(self, s):
        k, sec = self.key_fields[s][0].value or "", self.key_fields[s][1].value or ""
        if len(k.strip()) < 8 or len(sec.strip()) < 8:
            self.snack("key और secret दोनों डालें")
            return
        self.confirm("%s key भेजें?" % self.key_name(s),
                     "यह key Delta के Demo (testnet) सब-अकाउंट की होनी चाहिए, असली खाते की नहीं। यह ताले वाले (https) रास्ते से सर्वर पर एक बार जाएगी।",
                     lambda: self.page.run_task(self.send_keys, s))

    async def send_keys(self, s):
        f = self.key_fields[s]
        k, sec = (f[0].value or "").strip(), (f[1].value or "").strip()
        f[0].value = f[1].value = ""
        self._update()
        out = await asyncio.to_thread(self.gw.demo_keys, s, k, sec)
        del k, sec
        self.snack("key भेज दी • कुछ सेकंड में 'जुड़ी ✓' दिखेगा" if out.get("ok") else "key नहीं गई: %s" % (out.get("reason") or out.get("detail") or "?"))
        await self.refresh()

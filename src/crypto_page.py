"""B623 (owner 19 Dec): the crypto segment page on Home ("NSE | क्रिप्टो" switch). Delta public data, PAPER ONLY.

Shows the crypto service's state from the server (never talks to Delta or Dhan itself): mode/RAM, the 4 paper tracks, the 5 coins'
direction, each coin's LONG | SHORT ladder of the main track, closed trades folded away, and an editable settings fold.
Buttons: START / STOP / close all (paper, with a confirm). The live part repaints in place every 10 s; the settings fold is built once."""
import asyncio
import time

TRACK_NAMES = {"anmol_stop": "Anmol • -35% स्टॉप", "anmol_nostop": "Anmol • बिना स्टॉप", "anmol_guard": "Anmol • ट्रेंड गार्ड", "safe30_stop": "30% सुरक्षित • -35% स्टॉप", "safe30_nostop": "30% सुरक्षित • बिना स्टॉप"}
MODE_NAMES = {"FULL": "पूरा", "LIGHT": "हल्का (NSE समय)", "PAUSED": "रुका (RAM कम)", "RESUME": "फिर शुरू", "START": "शुरू हो रहा"}
WHY = {"tp": "TP", "half": "आधा TP", "stop": "स्टॉप", "liq": "liq", "manual": "हाथ से"}
PRESET_FIELDS = [("base", "शुरू USDT"), ("avg", "औसत USDT"), ("mult", "गुणा"), ("max_avg", "अधिकतम औसत"), ("steps", "गिरावट % (कॉमा)"),
                 ("tp_floor", "TP नीचे %"), ("tp_target", "TP लक्ष्य %"), ("part_tp", "आधा TP % (0=बंद)"), ("lev", "लीवरेज"), ("cooldown", "रुकें s")]


def _f(x, nd=2, dash="—"):
    try:
        return ("%." + str(nd) + "f") % float(x)
    except (TypeError, ValueError):
        return dash


def _px(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "—"
    return "%.2f" % x if x >= 100 else ("%.3f" % x if x >= 1 else "%.5f" % x)


class CryptoPanel:
    def __init__(self, ft, page, gw, colors, visible, log_error=None, cache=None):
        self.ft, self.page, self.gw, self.c = ft, page, gw, colors
        self.visible = visible   # callable: is THIS panel still the one on screen
        self.log_error = log_error or (lambda *_a: None)
        self.cache = cache if isinstance(cache, dict) else {}
        self.state = self.cache.get("state") or {}
        self.live = ft.Column(spacing=4)
        self.settings_host = ft.Container()
        self.control = ft.Column([self.live, self.settings_host], spacing=6)
        self.running = False
        self.settings_built = False

    # ---------- small helpers
    def t(self, text, size=11, color=None, bold=False):
        return self.ft.Text(str(text), size=size, color=color or self.c["WHITE"], weight=self.ft.FontWeight.BOLD if bold else None)   # B625: no own selection - the app's "select all" covers the whole page

    def box(self, controls, pad=6):
        return self.ft.Container(content=self.ft.Column(controls, spacing=2), bgcolor=self.c["PANEL"], border_radius=8, padding=pad,
                                 border=self.ft.border.all(1, self.c["BORDER"]))

    def snack(self, text):
        try:
            self.page.open(self.ft.SnackBar(content=self.ft.Text(text)))
        except Exception:
            pass

    # ---------- life cycle
    def start(self):
        self.paint()
        if not self.running:
            self.running = True
            self.page.run_task(self.loop)
        return self.control

    async def loop(self):
        try:
            while self.visible():
                await self.refresh()
                for _ in range(10):
                    await asyncio.sleep(1)
                    if not self.visible():
                        break
        finally:
            self.running = False

    async def refresh(self):
        if not getattr(self.gw, "connected", False):
            self.state = {"reason": "DISCONNECTED"}
        else:
            try:
                self.state = await asyncio.to_thread(self.gw.crypto_state) or {}
                if self.state.get("coins"):
                    self.cache["state"] = self.state   # the next Home paint starts from the last data at once
            except Exception as exc:
                self.log_error("crypto_state", exc)
                self.state = {"reason": type(exc).__name__}
        self.paint()
        try:
            self.control.update()
        except Exception:
            pass

    # ---------- the live part
    def paint(self):
        ft, c, st = self.ft, self.c, self.state or {}
        if not st.get("coins"):
            why = st.get("reason") or st.get("detail") or "डेटा आ रहा है"
            msg = {"DISCONNECTED": "सर्वर से जुड़ा नहीं • Settings में जोड़ें", "CRYPTO_NOT_RUNNING": "क्रिप्टो सेवा अभी शुरू नहीं हुई • सर्वर अपडेट के बाद अपने-आप चलेगी",
                   "HTTP_404": "सर्वर पर क्रिप्टो अभी नहीं पहुँचा • आज रात के अपडेट के बाद"}.get(why, "क्रिप्टो: " + str(why))
            self.live.controls = [self.box([self.t("क्रिप्टो (Delta) • सिर्फ़ paper", 13, c["GOLD"], True), self.t(msg, 11, c["MUTED"])])]
            return
        ram = st.get("ram") or {}
        mode = st.get("mode")
        mcol = c["GREEN"] if mode == "FULL" else (c["RED"] if mode == "PAUSED" else c["GOLD"])
        mname = MODE_NAMES.get(mode, mode)
        pz = st.get("pause") or {}
        if mode == "PAUSED" and pz.get("at"):   # B624: say when and at how much free RAM it paused, and when it comes back
            mname = "रुका: %s पर खाली RAM %s MB थी • %s MB 2 मिनट रहने पर चालू" % (time.strftime("%H:%M", time.gmtime(pz["at"] + 19800)), pz.get("free"),
                                                                              (st.get("settings") or {}).get("ram_resume_mb", 180))
        head = ft.Row([self.t("क्रिप्टो • paper", 13, c["GOLD"], True), self.t(mname, 11, mcol, True),
                       self.t("बोट %s" % ("चालू" if st.get("running") else "रुका"), 11, c["GREEN"] if st.get("running") else c["RED"]),
                       self.t("RAM %s MB • खाली %s MB • डेटा %ss पुराना" % (ram.get("rss", "—"), ram.get("avail", "—"), st.get("feed_age", "—")), 10, c["MUTED"])],
                      wrap=True, spacing=8)
        btn = lambda label, col, fn: ft.Container(content=ft.ElevatedButton(label, bgcolor=col, color=c["BG"], height=34, style=ft.ButtonStyle(padding=4),
                                                                           on_click=fn), expand=1)
        buttons = ft.Row([btn("START", c["GREEN"], lambda e: self.ask("start")), btn("STOP", c["RED"], lambda e: self.ask("stop")),
                          btn("सब बंद", c["GOLD"], lambda e: self.ask("close_all")),
                          ft.Container(content=ft.OutlinedButton(content=ft.Text("रिपोर्ट", size=12, no_wrap=True), height=34,
                                                                 style=ft.ButtonStyle(padding=ft.padding.symmetric(horizontal=2, vertical=0)),
                                                                 tooltip="क्रिप्टो रिपोर्ट कॉपी करें", on_click=lambda e: self.copy()), expand=1)], spacing=4)
        main = st.get("main_track")
        tr = st.get("tracks") or {}
        rows = []
        for k in TRACK_NAMES:
            v = tr.get(k) or {}
            col = c["GREEN"] if (v.get("net") or 0) >= 0 else c["RED"]
            rows.append(ft.Row([self.t(("★ " if k == main else "") + TRACK_NAMES[k], 10, c["GOLD"] if k == main else c["WHITE"], k == main),
                                self.t("नेट %s$" % _f(v.get("net")), 10, col, True), self.t("खुले %s • TP %s • स्टॉप %s • liq %s" % (
                                    v.get("open", 0), v.get("tp", 0), v.get("stops", 0), v.get("liq", 0)), 10, c["MUTED"]),
                                self.t("फ़ीस %s funding %s • गिरावट %s" % (_f(v.get("fees")), _f(v.get("fund")), _f(v.get("maxdd"))), 10, c["MUTED"])], wrap=True, spacing=6))
        tracks = self.box([self.t("%d paper ट्रैक (★ = सेटिंग वाला)" % len(TRACK_NAMES), 11, c["GOLD"], True)] + rows)
        # coins table
        hdr = ft.Row([self.t(x, 10, c["MUTED"]) for x in ("कॉइन", "भाव", "1h%", "funding", "दिशा", "ADX")], spacing=0,
                     alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        crow = [hdr]
        for r in st.get("coins") or []:
            ln = r.get("lean") or "—"
            lc = c["GREEN"] if ln == "UP" else (c["RED"] if ln == "DOWN" else c["GOLD"])
            ch = r.get("chg1h")
            crow.append(ft.Row([self.t(r["coin"] + ("" if r.get("on", True) else " (बंद)"), 11, None, True), self.t(_px(r.get("px")), 11),
                                self.t(_f(ch), 11, c["GREEN"] if (ch or 0) >= 0 else c["RED"]), self.t(_f(r.get("fund"), 3), 11),
                                self.t("%s %s%%%s" % ({"UP": "ऊपर", "DOWN": "नीचे", "RANGE": "दायरा"}.get(ln, ln), r.get("conf", ""), " ✱" if r.get("strong") else ""), 11, lc, True),
                                self.t(_f(r.get("adx"), 0), 11)], spacing=0, alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
        coins = self.box([self.t("5 कॉइन • दिशा हर 5 मिनट (✱ = मज़बूत ट्रेंड)", 11, c["GOLD"], True)] + crow)
        view = self.cache.get("view") if self.cache.get("view") in TRACK_NAMES else main
        chips = ft.Row([ft.Container(content=self.t(("★ " if k == main else "") + TRACK_NAMES[k], 10, c["BG"] if k == view else c["WHITE"], k == view),
                                     bgcolor=c["GOLD"] if k == view else c["PANEL2"], border_radius=10, padding=ft.padding.symmetric(horizontal=6, vertical=3),
                                     on_click=lambda e, k=k: self.pick_view(k)) for k in TRACK_NAMES], wrap=True, spacing=4, run_spacing=4)
        cards = []
        for r in st.get("coins") or []:
            sides = (r.get("tracks") or {}).get(view) or r.get("sides") or {}
            halves = []
            for s, name, col in (("L", "LONG", c["GREEN"]), ("S", "SHORT", c["RED"])):
                d = sides.get(s) or {}
                if d.get("open"):
                    up = d.get("upnl") or 0
                    body = [self.t("%s • औसत %s/%s" % (name, d.get("n", 0), d.get("max", 0)), 10, col, True),
                            self.t("औसत भाव %s • P&L %s$" % (_px(d.get("avg")), _f(up)), 10, c["GREEN"] if up >= 0 else c["RED"]),
                            self.t("अगला औसत %s • TP %s" % (_px(d.get("next")), _px(d.get("tp"))), 10, c["MUTED"])]
                    lp = d.get("liq_pct")
                    if d.get("liq"):   # B627: how far liquidation is; red under 10 %
                        body.append(self.t("liq %s • %s%% दूर" % (_px(d.get("liq")), _f(lp, 1)), 10, c["RED"] if lp is not None and lp < 10 else c["MUTED"], lp is not None and lp < 10))
                else:
                    body = [self.t("%s • खाली" % name, 10, col, True), self.t("चक्र %s • कुल %s$" % (d.get("cycles", 0), _f(d.get("pnl"))), 10, c["MUTED"])]
                body += self.ladder_lines(d)   # B625: average prices, the 25 / 35 % marks and the wallet each needs
                halves.append(ft.Container(content=ft.Column(body, spacing=1), expand=1, padding=4, border_radius=6, bgcolor=c["PANEL2"]))
            cards.append(ft.Column([self.t("%s  %s" % (r["coin"], _px(r.get("px"))), 11, c["WHITE"], True), ft.Row(halves, spacing=4)], spacing=2))
        ladders = self.box([self.t("हेज: हर कॉइन LONG | SHORT • ट्रैक चुनें (★ = सेटिंग वाला)", 11, c["GOLD"], True), chips] + cards)
        closed = [self.t("%s • %s %s • %s • %s$%s" % (time.strftime("%d %H:%M", time.gmtime((x.get("t") or 0) + 19800)), x.get("coin"), "L" if x.get("side") == "L" else "S",
                                                     WHY.get(x.get("why"), x.get("why")), _f(x.get("pnl")), " (गैप)" if x.get("gap") else ""), 10,
                         c["GREEN"] if (x.get("pnl") or 0) >= 0 else c["RED"]) for x in list(reversed([y for y in (st.get("recent") or []) if y.get("track") in (None, view)]))[:15]]
        sh = st.get("shadow") or {}
        acc = " • ".join("%s %s%%/%s" % (k, v.get("pct") if v.get("pct") is not None else "—", v.get("n")) for k, v in sh.items()) or "अभी नमूना नहीं (60 मिनट बाद)"
        folds = ft.ExpansionTile(title=self.t("बंद सौदे (चुना ट्रैक) और फ़िल्टर जाँच", 11, c["GOLD"], True), controls=[
            self.box(closed or [self.t("अभी कोई बंद सौदा नहीं", 10, c["MUTED"])]),
            self.box([self.t("फ़िल्टर सही % (शैडो): " + acc, 10), self.t("घटनाएँ: " + " | ".join((st.get("events") or [])[-6:]), 10, c["MUTED"])])],
            collapsed_text_color=c["GOLD"], text_color=c["GOLD"], initially_expanded=False, tile_padding=0)
        self.live.controls = [self.box([head, buttons]), self.pnl_box(st, view), tracks, coins, ladders, folds]
        if not self.settings_built and st.get("settings"):
            self.settings_host.content = self.settings_fold(st["settings"])
            self.settings_built = True

    def pnl_box(self, st, view):
        """B626 (owner 19 Dec "अभी बनाओ"): total profit/loss of the chosen track on top - closed (already net of fees and funding) +
        running, overall and one line per coin."""
        ft, c = self.ft, self.c
        rows, tc, tu = [], 0.0, 0.0
        for r in st.get("coins") or []:
            sides = (r.get("tracks") or {}).get(view) or {}
            up = sum(float((sides.get(x) or {}).get("upnl") or 0) for x in ("L", "S"))
            nt = sum(float((sides.get(x) or {}).get("net", (sides.get(x) or {}).get("pnl")) or 0) for x in ("L", "S"))
            cl = nt - up   # B627: closed = true net minus the running part (every fee, funding and slippage already inside)
            tc, tu = tc + cl, tu + up
            col = c["GREEN"] if cl + up >= 0 else c["RED"]
            rows.append(ft.Row([self.t(r["coin"], 11, None, True), self.t("बंद %s$" % _f(cl), 10, c["MUTED"]), self.t("चल %s$" % _f(up), 10, c["MUTED"]),
                                self.t("नेट %s$" % _f(cl + up), 11, col, True)], spacing=0, alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
        tv = (st.get("tracks") or {}).get(view) or {}
        net = tc + tu
        top = ft.Row([self.t("कुल लाभ-हानि • " + TRACK_NAMES.get(view, view), 11, c["GOLD"], True),
                      self.t("नेट %s$" % _f(net), 13, c["GREEN"] if net >= 0 else c["RED"], True)], wrap=True, spacing=8,
                     alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        sub = self.t("बंद %s$ + चल रहे %s$ • फ़ीस %s$, funding %s$ और फिसलन %s$ नेट में कट चुके" % (
            _f(tc), _f(tu), _f(tv.get("fees")), _f(tv.get("fund")), _f(tv.get("slip"))), 10, c["MUTED"])
        dd = self.t("अब तक सबसे बड़ी गिरावट %s$ (सबसे अच्छे नेट %s$ से)" % (_f(tv.get("maxdd")), _f(tv.get("peak"))), 10, c["RED"] if (tv.get("maxdd") or 0) < 0 else c["MUTED"])
        return self.box([top, sub, dd] + rows)

    def ladder_lines(self, d):
        c = self.c
        lv = d.get("levels") or []
        if not lv:
            return []
        done = int(d.get("n") or 0) if d.get("open") else 0
        steps = " ".join(("✓" if i < done else "") + _px(x) for i, x in enumerate(lv))
        mk = d.get("marks") or {}
        w = d.get("wallet") or 0
        out = [self.t("सीढ़ी: " + steps, 9, c["MUTED"])]
        for k in ("25", "35"):
            need = d.get("need" + k)
            ok = need is not None and w >= need
            out.append(self.t("%s%%: %s • चाहिए $%s (%s औसत) • वॉलेट $%s %s" % (k, _px(mk.get(k)), _f(need, 0), d.get("fills" + k, "—"), _f(w, 0), "काफ़ी" if ok else "कम"),
                              9, c["GREEN"] if ok else c["RED"]))
        return out

    # ---------- actions
    def pick_view(self, k):
        self.cache["view"] = k
        self.paint()
        try:
            self.control.update()
        except Exception:
            pass

    def ask(self, action):
        ft = self.ft
        text = {"start": "क्रिप्टो paper बोट चालू करें?", "stop": "क्रिप्टो paper बोट रोकें? (खुले सौदे चलते रहेंगे, नए नहीं खुलेंगे)",
                "close_all": "सारे क्रिप्टो paper सौदे अभी के भाव पर बंद करें और बोट रोकें?"}[action]
        dlg = ft.AlertDialog(modal=True, title=ft.Text("पुष्टि करें"), content=ft.Text(text))

        def go(e):
            self.page.close(dlg)
            self.page.run_task(self.send_cmd, action)
        dlg.actions = [ft.TextButton("नहीं", on_click=lambda e: self.page.close(dlg)), ft.TextButton("हाँ", on_click=go)]
        self.page.open(dlg)

    async def send_cmd(self, action):
        try:
            out = await asyncio.to_thread(self.gw.crypto_cmd, action)
            self.snack("भेजा: %s • 5-15 s में दिखेगा" % action if out.get("ok") else "नहीं भेज सके: %s" % out.get("reason"))
        except Exception as exc:
            self.log_error("crypto_cmd", exc)
            self.snack("नहीं भेज सके: " + type(exc).__name__)
        await asyncio.sleep(6)
        await self.refresh()

    def copy(self):
        st = self.state or {}
        lines = st.get("lines") or ["CR|क्रिप्टो डेटा नहीं"]
        txt = "BOT KING क्रिप्टो रिपोर्ट • %s\n%s" % (time.strftime("%d %b %H:%M", time.gmtime(time.time() + 19800)), "\n".join(lines))
        self.page.set_clipboard(txt)
        self.snack("क्रिप्टो रिपोर्ट कॉपी हो गई (%d अक्षर)" % len(txt))

    # ---------- settings (built once, saved with one button)
    def settings_fold(self, s):
        ft, c = self.ft, self.c
        fld = lambda label, val, w=92: ft.TextField(label=label, value=str(val), dense=True, width=w, text_size=11, content_padding=ft.padding.symmetric(horizontal=6, vertical=4),
                                                   border_color=c["BORDER"], color=c["WHITE"], bgcolor=c["PANEL2"])
        mode = ft.Dropdown(label="तरीका", value=s.get("mode", "hedge"), dense=True, width=150, text_size=11,
                           options=[ft.dropdown.Option("hedge", "हेज (दोनों)"), ft.dropdown.Option("long", "सिर्फ़ Buy"), ft.dropdown.Option("short", "सिर्फ़ Sell")])
        main = ft.Dropdown(label="कार्ड वाला ट्रैक", value=s.get("main_track", "anmol_stop"), dense=True, width=210, text_size=11,
                           options=[ft.dropdown.Option(k, v) for k, v in TRACK_NAMES.items()])
        wallet = fld("हर तरफ़ वॉलेट $", s.get("wallet_side"))
        stop = fld("स्टॉप % (पहली एंट्री से)", s.get("stop_pct"), 130)
        fee = fld("फ़ीस %", s.get("fee_pct"))
        coins = {k: ft.Checkbox(label=k, value=bool(v), scale=0.9) for k, v in (s.get("coins") or {}).items()}
        pfs = {}
        blocks = []
        for pk, pv in (s.get("presets") or {}).items():
            pfs[pk] = {k: fld(lbl, ",".join(str(x) for x in pv.get(k)) if isinstance(pv.get(k), list) else pv.get(k)) for k, lbl in PRESET_FIELDS}
            pfs[pk]["guard"] = ft.Checkbox(label="ट्रेंड गार्ड", value=bool(pv.get("guard")), scale=0.9)
            blocks.append(self.box([self.t("preset: " + str(pv.get("name", pk)), 11, c["GOLD"], True), ft.Row(list(pfs[pk].values()), wrap=True, spacing=4, run_spacing=4)]))

        async def save_async():
            new = {"running": (self.state or {}).get("running", True), "mode": mode.value, "main_track": main.value, "wallet_side": wallet.value,
                   "stop_pct": stop.value, "fee_pct": fee.value, "coins": {k: cb.value for k, cb in coins.items()}, "presets": {}}
            for pk, fields in pfs.items():
                d = {}
                for k, w in fields.items():
                    if k == "guard":
                        d[k] = w.value
                    elif k == "steps":
                        d[k] = [x.strip() for x in str(w.value).split(",") if x.strip()]
                    else:
                        d[k] = w.value
                new["presets"][pk] = d
            try:
                out = await asyncio.to_thread(self.gw.crypto_settings_save, new)
                self.snack("सेटिंग सहेजी • सर्वर ने ग़लत नंबर डिफ़ॉल्ट पर रखे" if out.get("ok") else "सहेज नहीं सके: %s" % out.get("reason"))
            except Exception as exc:
                self.log_error("crypto_settings", exc)
                self.snack("सहेज नहीं सके: " + type(exc).__name__)
        save = ft.ElevatedButton("सेटिंग सहेजें", icon=ft.Icons.SAVE, bgcolor=c["GREEN"], color=c["BG"], height=30, on_click=lambda e: self.page.run_task(save_async))
        return ft.ExpansionTile(title=self.t("क्रिप्टो सेटिंग (सब बदल सकते हैं)", 11, c["GOLD"], True), initially_expanded=False, tile_padding=0,
                                controls=[self.box([ft.Row([mode, main], wrap=True, spacing=4), ft.Row([wallet, stop, fee], wrap=True, spacing=4),
                                                    ft.Row(list(coins.values()), wrap=True, spacing=0)])] + blocks + [save])

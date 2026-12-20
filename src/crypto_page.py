"""B623 (owner 19 Dec): the crypto segment page on Home ("NSE | क्रिप्टो" switch). Delta public data, PAPER ONLY.

Shows the crypto service's state from the server (never talks to Delta or Dhan itself): mode/RAM, the 4 paper tracks, the 5 coins'
direction, each coin's LONG | SHORT ladder of the main track, closed trades folded away, and an editable settings fold.
Buttons: START / STOP / close all (paper, with a confirm). The live part repaints in place every 10 s; the settings fold is built once."""
import asyncio
import time

TRACK_NAMES = {"anmol_stop": "Anmol • -35% स्टॉप", "anmol_nostop": "Anmol • बिना स्टॉप", "anmol_guard": "Anmol • ट्रेंड गार्ड", "safe30_stop": "30% सुरक्षित • -35% स्टॉप", "safe30_nostop": "30% सुरक्षित • बिना स्टॉप", "filter_bot": "फ़िल्टर बोट (4 वर्ग)"}
MODE_NAMES = {"FULL": "पूरा", "LIGHT": "हल्का (NSE समय)", "LOW": "कम RAM • भाव चालू", "PAUSED": "कम RAM • भाव चालू", "RESUME": "फिर शुरू", "START": "शुरू हो रहा"}
VOTE_NAMES = {"T1": "1 घंटा ट्रेंड", "T4": "4 घंटा ट्रेंड", "M15": "15 मिनट रफ़्तार", "ADX": "ADX ताक़त", "BTC": "BTC साथ", "FUND": "funding", "OI": "OI", "VOL": "वॉल्यूम"}
WHY = {"tp": "TP", "half": "आधा TP", "stop": "स्टॉप", "liq": "liq", "manual": "हाथ से", "trail": "ट्रेल स्टॉप", "flip": "वर्ग उलटे"}
GROUP_NAMES = {"T": "T ट्रेंड", "C": "C रफ़्तार", "F": "F ताक़त", "O": "O पैसा"}
PRESET_FIELDS = [("base", "शुरू $"), ("avg", "औसत $"), ("mult", "गुणा"), ("max_avg", "अधि. औसत"), ("lev", "लीवरेज"), ("cooldown", "रुकें s"),
                 ("tp_floor", "TP नीचे %"), ("tp_target", "TP लक्ष्य %"), ("part_tp", "आधा TP %"), ("steps", "गिरावट % (कॉमा)")]   # B631: short captions
HEDGE = ["anmol_stop", "anmol_nostop", "anmol_guard", "safe30_stop", "safe30_nostop"]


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
        self.folds = {}
        self.px_seen = {}
        self.flash_due = False

    # ---------- small helpers
    def fold(self, name, title, controls):
        """B629 (owner 20 Dec "खुलते ही बंद"): the page repaints every 5 s; a fold is made ONCE and only its title/contents change,
        and its open/closed state is kept in the cache, so a repaint (or a new panel) never closes it."""
        ft = self.ft
        tile = self.folds.get(name)
        if tile is None:
            def remember(e, n=name):
                self.cache["fold_" + n] = str(getattr(e, "data", "")).lower() == "true"
            tile = ft.ExpansionTile(title=title, controls=controls, initially_expanded=bool(self.cache.get("fold_" + name)), maintain_state=True,
                                    collapsed_text_color=self.c["GOLD"], text_color=self.c["GOLD"], tile_padding=0, on_change=remember)
            self.folds[name] = tile
        else:
            tile.title = title
            tile.controls = controls
        return tile

    def price_text(self, coin, px, age, size=15):
        """B629 (owner 20 Dec): live price = bold light blue, flashes green (up) / red (down) ~1 s on change; old price = grey."""
        c = self.c
        if px is None:
            return self.t("—", size, c["MUTED"])
        if age is None or age > 20:   # B630: old price in its own dark grey (the brighter B629 note grey looked white)
            return self.t(_px(px) + " • पुराना", size - 1, c.get("STALE", "#6F7D8A"))
        now = time.monotonic()
        last = self.px_seen.get(coin)
        if last is None:
            self.px_seen[coin] = (px, 0.0, 0)
        elif last[0] != px:
            self.px_seen[coin] = (px, now, 1 if px > last[0] else -1)
            self.flash_soon()
        _v, at, d = self.px_seen[coin]
        col = (c["GREEN"] if d > 0 else c["RED"]) if at and now - at < 1.2 else c.get("LIVE", "#7FD1FF")
        return self.t("● " + _px(px), size, col, True)

    def flash_soon(self):
        if self.flash_due:
            return
        self.flash_due = True

        async def unflash():
            await asyncio.sleep(1.3)
            self.flash_due = False
            if self.visible():
                self.paint()
                try:
                    self.control.update()
                except Exception:
                    pass
        try:
            self.page.run_task(unflash)
        except Exception:
            self.flash_due = False

    def t(self, text, size=13, color=None, bold=False):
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
                for _ in range(5):   # B628: every 5 s while the tab is open
                    await asyncio.sleep(1)
                    if not self.visible():
                        break
        finally:
            self.running = False

    async def refresh(self):
        if not getattr(self.gw, "connected", False):
            new = {"reason": "DISCONNECTED"}
        else:
            try:
                new = await asyncio.to_thread(self.gw.crypto_state) or {}
            except Exception as exc:
                self.log_error("crypto_state", exc)
                new = {"reason": type(exc).__name__}
        if new.get("coins"):
            self.cache["state"] = new   # the next paint starts from the last data at once
            self.cache["state_ok_at"] = time.monotonic()
            self.state = new
        elif (self.state or {}).get("coins") or (self.cache.get("state") or {}).get("coins"):
            # B633 (owner 20 Dec "गायब हो रहा है"): one missed reply (server restart / RAM dip) keeps the last data with a yellow line
            last = self.state if (self.state or {}).get("coins") else self.cache["state"]
            self.state = dict(last, stale_reason=new.get("reason") or new.get("detail") or "NO_REPLY")
        else:
            self.state = new
        self.paint()
        try:
            self.control.update()
        except Exception:
            pass

    # ---------- the live part
    def paint(self):
        """B628 (owner 20 Dec): bigger text, one row per coin; a tap on a coin opens its full detail (live price, direction, votes,
        both sides, ladder, last trades) right under it. Track compare, closed trades and settings stay folded."""
        ft, c, st = self.ft, self.c, self.state or {}
        if not st.get("coins"):
            why = st.get("reason") or st.get("detail") or "डेटा आ रहा है"
            msg = {"DISCONNECTED": "सर्वर से जुड़ा नहीं • Settings में जोड़ें", "CRYPTO_NOT_RUNNING": "क्रिप्टो सेवा अभी शुरू नहीं हुई • सर्वर अपडेट के बाद अपने-आप चलेगी",
                   "HTTP_404": "सर्वर पर क्रिप्टो अभी नहीं पहुँचा • आज रात के अपडेट के बाद"}.get(why, "क्रिप्टो: " + str(why))
            self.live.controls = [self.box([self.t("क्रिप्टो (Delta) • सिर्फ़ paper", 16, c["GOLD"], True), self.t(msg, 14, c["MUTED"])])]
            return
        ram = st.get("ram") or {}
        mode = st.get("mode")
        mcol = c["GREEN"] if mode in ("FULL", "LIGHT") else c["GOLD"]
        mname = MODE_NAMES.get(mode, mode)
        pz = st.get("pause") or {}
        if mode in ("LOW", "PAUSED") and pz.get("at"):   # B628: low RAM now only waits the hourly history; prices keep coming
            mname = "कम RAM (%s पर खाली RAM %s MB) • भाव चालू" % (time.strftime("%H:%M", time.gmtime(pz["at"] + 19800)), pz.get("free"))
        age = self.price_age(st)
        acol = c["GREEN"] if age is not None and age <= 20 else c["RED"]
        head = ft.Row([self.t("क्रिप्टो • paper", 16, c["GOLD"], True), self.t(mname, 13, mcol, True),
                       self.t("बोट %s" % ("चालू" if st.get("running") else "रुका"), 13, c["GREEN"] if st.get("running") else c["RED"], True),
                       self.t("भाव %s पुराना" % ("%ss" % age if age is not None else "—"), 13, acol, True),
                       self.t("RAM %s MB • खाली %s MB" % (ram.get("rss", "—"), ram.get("avail", "—")), 12, c["MUTED"])], wrap=True, spacing=10)
        btn = lambda label, col, fn: ft.Container(content=ft.ElevatedButton(content=ft.Text(label, size=14, weight=ft.FontWeight.BOLD, no_wrap=True), bgcolor=col,
                                                                           color=c["BG"], height=40, style=ft.ButtonStyle(padding=4), on_click=fn), expand=1)
        buttons = ft.Row([btn("START", c["GREEN"], lambda e: self.ask("start")), btn("STOP", c["RED"], lambda e: self.ask("stop")),
                          btn("सब बंद", c["GOLD"], lambda e: self.ask("close_all")),
                          ft.Container(content=ft.OutlinedButton(content=ft.Text("रिपोर्ट", size=14, no_wrap=True), height=40,
                                                                 style=ft.ButtonStyle(padding=ft.padding.symmetric(horizontal=2, vertical=0)),
                                                                 tooltip="क्रिप्टो रिपोर्ट कॉपी करें", on_click=lambda e: self.copy()), expand=1)], spacing=4)
        main = st.get("main_track")
        view = self.cache.get("view") if self.cache.get("view") in TRACK_NAMES else main
        chips = ft.Row([ft.Container(content=self.t(("★ " if k == main else "") + TRACK_NAMES[k], 12, c["BG"] if k == view else c["WHITE"], k == view),
                                     bgcolor=c["GOLD"] if k == view else c["PANEL2"], border_radius=12, padding=ft.padding.symmetric(horizontal=8, vertical=5),
                                     on_click=lambda e, k=k: self.pick_view(k)) for k in TRACK_NAMES], wrap=True, spacing=4, run_spacing=4)
        opened = self.cache.get("open_coin")
        crows = [self.t("कॉइन • टैप करें = पूरी जानकारी", 14, c["GOLD"], True)]
        for r in st.get("coins") or []:
            crows.append(self.coin_row(r, view, r["coin"] == opened))
            if r["coin"] == opened:
                crows.append(self.coin_detail(r, view, st))
        coins = self.box(crows, pad=8)
        tr = st.get("tracks") or {}
        rows = []
        for k in TRACK_NAMES:
            v = tr.get(k) or {}
            col = c["GREEN"] if (v.get("net") or 0) >= 0 else c["RED"]
            rows.append(ft.Column([ft.Row([self.t(("★ " if k == main else "") + TRACK_NAMES[k], 13, c["GOLD"] if k == main else c["WHITE"], True),
                                           self.t("नेट %s$" % _f(v.get("net")), 14, col, True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                   self.t("खुले %s • TP %s • स्टॉप %s • liq %s • फ़ीस %s$ • funding %s$ • गिरावट %s$" % (
                                       v.get("open", 0), v.get("tp", 0), v.get("stops", 0), v.get("liq", 0), _f(v.get("fees")), _f(v.get("fund")), _f(v.get("maxdd"))), 12, c["MUTED"])],
                                  spacing=1))
        tracks = self.fold("tracks", self.t("%d ट्रैक की तुलना" % len(TRACK_NAMES), 14, c["GOLD"], True), [self.box(rows, pad=8)])
        closed = [self.trade_line(x) for x in list(reversed([y for y in (st.get("recent") or []) if y.get("track") in (None, view)]))[:15]]
        sh = st.get("shadow") or {}
        acc = " • ".join("%s %s%%/%s" % (k, v.get("pct") if v.get("pct") is not None else "—", v.get("n")) for k, v in sh.items()) or "अभी नमूना नहीं (60 मिनट बाद)"
        folds = self.fold("closed", self.t("बंद सौदे (चुना ट्रैक) और फ़िल्टर जाँच", 14, c["GOLD"], True), [
            self.box(closed or [self.t("अभी कोई बंद सौदा नहीं", 13, c["MUTED"])], pad=8),
            self.box([self.t("फ़िल्टर सही % (शैडो): " + acc, 13), self.t("घटनाएँ: " + " | ".join((st.get("events") or [])[-6:]), 12, c["MUTED"])], pad=8)])
        top = [head, buttons]
        if st.get("stale_reason"):
            ok = self.cache.get("state_ok_at")
            ago = int(time.monotonic() - ok) if ok else None
            top.insert(1, self.t("पिछला डेटा • सर्वर से जवाब नहीं%s • अपने-आप फिर कोशिश" % (" (%ss)" % ago if ago is not None else ""), 13, c["GOLD"], True))
        self.live.controls = [self.box(top, pad=8), self.split_pnl(st, view), self.box([self.t("कॉइन के लिए ट्रैक चुनें (★ = सेटिंग वाला)", 12, c["MUTED"]), chips], pad=8),
                              coins, tracks, folds]
        if not self.settings_built and st.get("settings"):
            self.settings_host.content = self.settings_fold(st["settings"])
            self.settings_built = True

    def price_age(self, st):
        """Seconds since the server last got a price: the engine's own feed age + how old the state file was when the phone read it."""
        fa = st.get("feed_age")
        if fa is None:
            return None
        try:
            return int(fa) + max(0, int(st.get("age") or 0))
        except (TypeError, ValueError):
            return None

    def coin_row(self, r, view, opened):
        ft, c = self.ft, self.c
        ln = r.get("lean") or "—"
        lc = c["GREEN"] if ln == "UP" else (c["RED"] if ln == "DOWN" else c["GOLD"])
        ch = r.get("chg1h")
        sides = (r.get("tracks") or {}).get(view) or r.get("sides") or {}
        nl = float((sides.get("L") or {}).get("net") or 0)
        ns = float((sides.get("S") or {}).get("net") or 0)
        ul = float((sides.get("L") or {}).get("upnl") or 0)
        us = float((sides.get("S") or {}).get("upnl") or 0)
        g = lambda x: c["GREEN"] if x >= 0 else c["RED"]
        pa = r.get("px_age")
        pa = None if pa is None else int(pa) + max(0, int((self.state or {}).get("age") or 0))
        top = ft.Row([self.t(r["coin"] + ("" if r.get("on", True) else " (बंद)"), 15, None, True), self.price_text(r["coin"], r.get("px"), pa, 15),
                      self.t("%s%%" % _f(ch), 13, g(ch or 0)),
                      self.t("%s %s%%%s" % ({"UP": "ऊपर", "DOWN": "नीचे", "RANGE": "दायरा"}.get(ln, ln), r.get("conf", ""), " ✱" if r.get("strong") else ""), 13, lc, True),
                      self.t("▾" if opened else "›", 16, c["GOLD"], True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        bot = ft.Row([self.t("नेट %s$" % _f(nl + ns), 13, g(nl + ns), True)], alignment=ft.MainAxisAlignment.END)
        sl = [self.side_line(sides.get(x) or {}, x, r.get("px"), view) for x in ("L", "S")]
        return ft.Container(content=ft.Column([top] + sl + [bot], spacing=2), padding=ft.padding.symmetric(horizontal=6, vertical=6), border_radius=8,
                            bgcolor=c["PANEL2"], on_click=lambda e, k=r["coin"]: self.toggle_coin(k))

    def side_line(self, d, s, px, view):
        """B633 (owner 20 Dec): each side says loss/profit in colour, averages done and how far the next average is."""
        c = self.c
        name = "LONG" if s == "L" else "SHORT"
        if not d.get("open"):
            return self.t("%s • खाली" % name, 12, c["MUTED"])
        up = float(d.get("upnl") or 0)
        word = "लाभ" if up >= 0 else "घाटा"
        parts = ["%s %s%s$ (%s)" % (name, "+" if up >= 0 else "", _f(up), word)]
        if view == "filter_bot":
            parts.append(d.get("why") or "फ़िल्टर सौदा")
        else:
            parts.append("औसत किए %s/%s" % (d.get("n", 0), d.get("max", 0)))
            try:
                nx = float(d.get("next"))
                parts.append("अगला औसत %.1f%% दूर" % abs((nx / float(px) - 1) * 100))
            except (TypeError, ValueError, ZeroDivisionError):
                if d.get("n", 0) >= d.get("max", 0) and d.get("max"):
                    parts.append("सब औसत हो चुके")
        return self.t(" • ".join(parts), 12, c["GREEN"] if up >= 0 else c["RED"], True)

    def coin_detail(self, r, view, st):
        ft, c = self.ft, self.c
        pa = r.get("px_age")
        if pa is not None:
            pa = int(pa) + max(0, int(st.get("age") or 0))
        out = [ft.Row([self.t("%s  %s" % (r["coin"], _px(r.get("px"))), 16, c["WHITE"], True),
                       self.t("भाव %s पुराना" % ("%ss" % pa if pa is not None else "—"), 13, c["GREEN"] if pa is not None and pa <= 20 else c["RED"], True)],
                      wrap=True, spacing=10),
               self.t("1 घंटा %s%% • 24 घंटे %s%% • funding %s • OI %s" % (_f(r.get("chg1h")), _f(r.get("chg24")), _f(r.get("fund"), 4), _f(r.get("oi"), 0)), 13),
               self.t("दिशा: %s %s%% • ADX %s • ATR %s%%" % ({"UP": "ऊपर", "DOWN": "नीचे", "RANGE": "दायरा"}.get(r.get("lean"), r.get("lean") or "—"), r.get("conf", "—"),
                                                          _f(r.get("adx"), 0), _f(r.get("atr"))), 13)]
        sh = st.get("shadow") or {}
        vv = r.get("votes") or {}
        vl = []
        for f, name in VOTE_NAMES.items():
            x = vv.get(f)
            word, col = ("ऊपर", c["GREEN"]) if x == 1 else (("नीचे", c["RED"]) if x == -1 else ("—", c["MUTED"]))
            pct = (sh.get(f) or {}).get("pct")
            vl.append(self.t("%s: %s • सही %s" % (name, word, ("%s%%" % pct) if pct is not None else "—"), 12, col))
        out.append(self.box([self.t("फ़िल्टर वोट (सही % = अब तक)", 13, c["GOLD"], True)] + vl, pad=6))
        gr = r.get("groups") or {}
        if gr.get("g"):   # B630: the filter bot's 4 groups (3 the same way = a trade)
            gw = lambda x: "ऊपर" if x > 0 else ("नीचे" if x < 0 else "—")
            sig = {"UP": "LONG ले सकता है", "DOWN": "SHORT ले सकता है"}.get(gr.get("sig"), "सौदा नहीं (3/4 चाहिए)")
            out.append(self.t("फ़िल्टर बोट वर्ग: " + " • ".join("%s %s" % (GROUP_NAMES[k], gw(gr["g"].get(k, 0))) for k in GROUP_NAMES)
                              + " → ऊपर %s/4, नीचे %s/4 • %s" % (gr.get("up", 0), gr.get("dn", 0), sig), 12, c["GOLD"], True))
        sides = (r.get("tracks") or {}).get(view) or r.get("sides") or {}
        for s, name, col in (("L", "LONG", c["GREEN"]), ("S", "SHORT", c["RED"])):
            d = sides.get(s) or {}
            if d.get("open") and view == "filter_bot":   # B630: one filter trade - why, stop, target (no ladder)
                up = d.get("upnl") or 0
                body = [self.t("%s • %s" % (name, d.get("why") or "फ़िल्टर सौदा"), 14, col, True),
                        self.t("एंट्री %s • P&L %s$" % (_px(d.get("avg")), _f(up)), 13, c["GREEN"] if up >= 0 else c["RED"]),
                        self.t("स्टॉप %s • लक्ष्य %s" % (_px(d.get("stop")), _px(d.get("tp"))), 13, c["MUTED"])]
            elif d.get("open"):
                up = d.get("upnl") or 0
                body = [self.t("%s • औसत किए %s/%s" % (name, d.get("n", 0), d.get("max", 0)), 14, col, True),
                        self.t("एंट्री/औसत भाव %s • P&L %s$" % (_px(d.get("avg")), _f(up)), 13, c["GREEN"] if up >= 0 else c["RED"]),
                        self.t("वॉलेट $%s • अगला औसत %s • TP %s" % (_f(d.get("wallet"), 0), _px(d.get("next")), _px(d.get("tp"))), 13, c["MUTED"]),
                        self.liq_line(d)]
            else:
                body = [self.t("%s • खाली (अगला सौदा जल्द)" % name, 14, col, True), self.t("चक्र %s • कुल %s$" % (d.get("cycles", 0), _f(d.get("pnl"))), 13, c["MUTED"])]
            body += self.ladder_lines(d)
            out.append(ft.Container(content=ft.Column(body, spacing=2), padding=6, border_radius=6, bgcolor=c["PANEL2"]))
        last = [y for y in (st.get("recent") or []) if y.get("coin") == r["coin"] and y.get("track") in (None, view)]
        out.append(self.t("आख़िरी 5 बंद सौदे", 13, c["GOLD"], True))
        out += [self.trade_line(x) for x in list(reversed(last))[:5]] or [self.t("अभी कोई नहीं", 12, c["MUTED"])]
        return ft.Container(content=ft.Column(out, spacing=4), padding=6, border_radius=8, border=self.ft.border.all(1, c["GOLD"]))

    def liq_line(self, d):
        c = self.c
        lp = d.get("liq_pct")
        if not d.get("liq"):
            return self.t("liquidation: नहीं (वॉलेट काफ़ी)", 13, c["GREEN"])
        if lp is not None and lp > 100:
            return self.t("liquidation: बहुत दूर (>100%%) • %s" % _px(d.get("liq")), 13, c["GREEN"])
        red = lp is not None and lp < 10
        return self.t("liquidation %s • %s%% दूर" % (_px(d.get("liq")), _f(lp, 1)), 13, c["RED"] if red else c["MUTED"], red)

    def trade_line(self, x):
        c = self.c
        return self.t("%s • %s %s • %s • %s$%s" % (time.strftime("%d %H:%M", time.gmtime((x.get("t") or 0) + 19800)), x.get("coin"), "L" if x.get("side") == "L" else "S",
                                                 WHY.get(x.get("why"), x.get("why")), _f(x.get("pnl")), " (गैप)" if x.get("gap") else ""), 12,
                      c["GREEN"] if (x.get("pnl") or 0) >= 0 else c["RED"])

    def toggle_coin(self, k):
        self.cache["open_coin"] = None if self.cache.get("open_coin") == k else k   # one coin open at a time
        self.paint()
        try:
            self.control.update()
        except Exception:
            pass

    def split_pnl(self, st, view):
        """B631 (owner 20 Dec "अलग अलग दिखना चाहिए"): hedge bots, the filter bot and the crypto total each in their own box.
        A tap on the hedge or filter box shows that bot in the coin rows below."""
        ft, c = self.ft, self.c
        tr = st.get("tracks") or {}
        g = lambda x: c["GREEN"] if (x or 0) >= 0 else c["RED"]
        hn = sum(float((tr.get(k) or {}).get("net") or 0) for k in HEDGE)
        lines = [ft.Row([self.t(("★ " if k == st.get("main_track") else "") + TRACK_NAMES[k], 12, c["WHITE"]),
                         self.t("%s$" % _f((tr.get(k) or {}).get("net")), 12, g((tr.get(k) or {}).get("net")), True)],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN) for k in HEDGE]
        on = lambda k: ft.border.all(2 if k else 1, c["GOLD"] if k else c["BORDER"])
        hedge = ft.Container(content=ft.Column([ft.Row([self.t("हेज बोट (5 ट्रैक)", 14, c["GOLD"], True), self.t("नेट %s$" % _f(hn), 16, g(hn), True)],
                                                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN)] + lines, spacing=2),
                             bgcolor=c["PANEL"], border_radius=8, padding=8, border=on(view in HEDGE),
                             on_click=lambda e: self.pick_view(view if view in HEDGE else (st.get("main_track") if st.get("main_track") in HEDGE else HEDGE[0])))
        fb = tr.get("filter_bot") or {}
        fn = float(fb.get("net") or 0)
        done = (fb.get("tp") or 0) + (fb.get("stops") or 0)
        win = ("%d%%" % round(100.0 * (fb.get("tp") or 0) / done)) if done else "—"
        fbox = ft.Container(content=ft.Column([ft.Row([self.t("फ़िल्टर बोट (4 वर्ग)", 14, c["GOLD"], True), self.t("नेट %s$" % _f(fn), 16, g(fn), True)],
                                                      alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                               self.t("खुले %s • TP %s • स्टॉप %s • जीत %s • फ़ीस %s$ • गिरावट %s$" % (fb.get("open", 0), fb.get("tp", 0), fb.get("stops", 0), win,
                                                                                                      _f(fb.get("fees")), _f(fb.get("maxdd"))), 12, c["MUTED"])], spacing=2),
                            bgcolor=c["PANEL"], border_radius=8, padding=8, border=on(view == "filter_bot"), on_click=lambda e: self.pick_view("filter_bot"))
        tot = hn + fn
        total = self.box([ft.Row([self.t("कुल क्रिप्टो (paper)", 14, c["GOLD"], True), self.t("नेट %s$" % _f(tot), 18, g(tot), True)],
                                 alignment=ft.MainAxisAlignment.SPACE_BETWEEN), self.t("हेज %s$ + फ़िल्टर बोट %s$ • खाने पर टैप = नीचे उसी बोट के कॉइन" % (_f(hn), _f(fn)), 12, c["MUTED"])], pad=8)
        return ft.Column([hedge, fbox, total], spacing=6)

    def pnl_box(self, st, view, chips=None):
        """B626: total profit/loss of the chosen track on top (closed + running). B628: bigger, track picker inside, per-coin lines moved to the coin rows."""
        ft, c = self.ft, self.c
        tc, tu = 0.0, 0.0
        for r in st.get("coins") or []:
            sides = (r.get("tracks") or {}).get(view) or {}
            up = sum(float((sides.get(x) or {}).get("upnl") or 0) for x in ("L", "S"))
            nt = sum(float((sides.get(x) or {}).get("net", (sides.get(x) or {}).get("pnl")) or 0) for x in ("L", "S"))
            tc, tu = tc + nt - up, tu + up   # closed = true net minus the running part
        tv = (st.get("tracks") or {}).get(view) or {}
        net = tc + tu
        top = ft.Row([self.t("कुल लाभ-हानि • " + TRACK_NAMES.get(view, view), 14, c["GOLD"], True),
                      self.t("नेट %s$" % _f(net), 18, c["GREEN"] if net >= 0 else c["RED"], True)], wrap=True, spacing=8,
                     alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        sub = self.t("बंद %s$ + चल रहे %s$ • फ़ीस %s$, funding %s$ और फिसलन %s$ नेट में कट चुके" % (
            _f(tc), _f(tu), _f(tv.get("fees")), _f(tv.get("fund")), _f(tv.get("slip"), 3)), 12, c["MUTED"])
        dd = self.t("अब तक सबसे बड़ी गिरावट %s$ (सबसे अच्छे नेट %s$ से)" % (_f(tv.get("maxdd")), _f(tv.get("peak"))), 12, c["RED"] if (tv.get("maxdd") or 0) < 0 else c["MUTED"])
        return self.box([top, sub, dd] + ([self.t("ट्रैक चुनें (★ = सेटिंग वाला)", 12, c["MUTED"]), chips] if chips is not None else []), pad=8)

    def ladder_lines(self, d):
        c = self.c
        lv = d.get("levels") or []
        if not lv:
            return []
        done = int(d.get("n") or 0) if d.get("open") else 0
        steps = " ".join(("✓" if i < done else "") + _px(x) for i, x in enumerate(lv))
        mk = d.get("marks") or {}
        w = d.get("wallet") or 0
        out = [self.t("सीढ़ी: " + steps, 12, c["MUTED"])]
        for k in ("25", "35"):
            need = d.get("need" + k)
            ok = need is not None and w >= need
            out.append(self.t("%s%%: %s • चाहिए $%s (%s औसत) • वॉलेट $%s %s" % (k, _px(mk.get(k)), _f(need, 0), d.get("fills" + k, "—"), _f(w, 0), "काफ़ी" if ok else "कम"),
                              12, c["GREEN"] if ok else c["RED"]))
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
        fld = lambda label, val, w=None: ft.TextField(label=label, value=str(val), dense=True, text_size=13, content_padding=ft.padding.symmetric(horizontal=6, vertical=6),
                                                     border_color=c["BORDER"], color=c["WHITE"], bgcolor=c["PANEL2"], col={"xs": 4})   # B631: 3 boxes per row (ResponsiveRow)
        grid = lambda ctrls: ft.ResponsiveRow(ctrls, spacing=4, run_spacing=6)
        mode = ft.Dropdown(label="तरीका", value=s.get("mode", "hedge"), dense=True, text_size=13, col={"xs": 6},
                           options=[ft.dropdown.Option("hedge", "हेज (दोनों)"), ft.dropdown.Option("long", "सिर्फ़ Buy"), ft.dropdown.Option("short", "सिर्फ़ Sell")])
        main = ft.Dropdown(label="★ ट्रैक", value=s.get("main_track", "anmol_stop"), dense=True, text_size=13, col={"xs": 6},
                           options=[ft.dropdown.Option(k, v) for k, v in TRACK_NAMES.items()])
        wallet = fld("वॉलेट $", s.get("wallet_side"))
        stop = fld("स्टॉप %", s.get("stop_pct"))
        fee = fld("फ़ीस %", s.get("fee_pct"))
        coins = {k: ft.Checkbox(label=k, value=bool(v), scale=0.9, col={"xs": 4}) for k, v in (s.get("coins") or {}).items()}
        pfs = {}
        blocks = []
        for pk, pv in (s.get("presets") or {}).items():
            pfs[pk] = {k: fld(lbl, ",".join(str(x) for x in pv.get(k)) if isinstance(pv.get(k), list) else pv.get(k)) for k, lbl in PRESET_FIELDS}
            pfs[pk]["steps"].col = {"xs": 8}
            pfs[pk]["guard"] = ft.Checkbox(label="ट्रेंड गार्ड", value=bool(pv.get("guard")), scale=0.9, col={"xs": 4})
            blocks.append(self.box([self.t("preset: " + str(pv.get("name", pk)), 13, c["GOLD"], True), grid(list(pfs[pk].values()))]))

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
        return self.fold("settings", self.t("क्रिप्टो सेटिंग (सब बदल सकते हैं)", 14, c["GOLD"], True),
                                [self.box([grid([mode, main]), grid([wallet, stop, fee]), grid(list(coins.values()))])] + blocks + [save])

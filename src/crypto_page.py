"""B623 (owner 19 Dec): the crypto segment page on Home ("NSE | क्रिप्टो" switch). Delta public data, PAPER ONLY.

Shows the crypto service's state from the server (never talks to Delta or Dhan itself): mode/RAM, the 4 paper tracks, the 5 coins'
direction, each coin's LONG | SHORT ladder of the main track, closed trades folded away, and an editable settings fold.
Buttons: START / STOP / close all (paper, with a confirm). The live part repaints in place every 10 s; the settings fold is built once."""
import asyncio
import time
import fold_mark

TRACK_NAMES = {"anmol_stop": "Anmol • स्टॉप के साथ", "anmol_nostop": "Anmol • बिना स्टॉप", "anmol_guard": "Anmol • ट्रेंड गार्ड", "safe30_stop": "30% सुरक्षित • -35% स्टॉप", "safe30_nostop": "30% सुरक्षित • बिना स्टॉप", "filter_bot": "फ़िल्टर बोट (4 वर्ग)"}
MODE_NAMES = {"FULL": "पूरा", "LIGHT": "हल्का (NSE समय)", "LOW": "कम RAM • भाव चालू", "PAUSED": "कम RAM • भाव चालू", "RESUME": "फिर शुरू", "START": "शुरू हो रहा"}
VOTE_NAMES = {"T1": "1 घंटा ट्रेंड", "T4": "4 घंटा ट्रेंड", "M15": "15 मिनट रफ़्तार", "ADX": "ADX ताक़त", "BTC": "BTC साथ", "FUND": "funding", "OI": "OI", "VOL": "वॉल्यूम"}
WHY = {"tp": "TP", "half": "आधा TP", "stop": "स्टॉप", "liq": "liq", "liq_stop": "liq से पहले स्टॉप", "manual": "हाथ से", "trail": "ट्रेल स्टॉप", "flip": "वर्ग उलटे", "near": "लक्ष्य के पास", "hold_stop": "होल्ड का स्टॉप"}
GROUP_NAMES = {"T": "T ट्रेंड", "C": "C रफ़्तार", "F": "F ताक़त", "O": "O पैसा"}
PRESET_FIELDS = [("base", "शुरू $"), ("avg", "औसत $"), ("mult", "गुणा"), ("max_avg", "अधि. औसत"), ("lev", "लीवरेज"), ("cooldown", "रुकें s"),
                 ("tp_floor", "TP नीचे %"), ("tp_target", "TP लक्ष्य %"), ("part_tp", "आधा TP %"), ("steps", "गिरावट % (कॉमा)")]   # B631: short captions
KINDS = ("all", "dash", "hedge", "filter", "hset", "pnl", "metal")   # B681: + "metal" = the gold and silver page   # B637 (owner 20 Dec): the app shows 3 - dash | hedge | filter (auto bot)
METALS = ("GOLD", "SILVER")   # B681 (owner 24 Dec "हाँ, दोनों कर दो"): gold and silver have their own page; the hedge page keeps BTC, ETH, SOL
KIND_TITLES = {"metal": "सोना-चाँदी", "dash": "क्रिप्टो डैशबोर्ड", "hedge": "हेज बोट", "filter": "ऑटो बोट", "hset": "हेज सेटिंग", "pnl": "क्रिप्टो लाभ-हानि"}
COIN_FIELDS = [("lev", "लीवरेज"), ("base", "शुरू $"), ("avg", "औसत $"), ("mult", "गुणा"), ("max_avg", "अधि. औसत"), ("steps", "गिरावट % (कॉमा)"),
               ("tp_floor", "TP नीचे %"), ("tp_target", "TP लक्ष्य %"), ("stop_pct", "स्टॉप % (0=नहीं)"), ("part_tp", "आधा TP %"), ("cooldown", "रुकें s")]
FB_FIELDS = [("base", "शुरू $"), ("lev", "लीवरेज"), ("atr_mult", "स्टॉप x ATR"), ("rr", "लक्ष्य x स्टॉप"), ("day_loss", "रोज़ घाटा-सीमा $")]
RANGES = (5, 10, 15, 20, 25, 30, 35)   # B660 (owner 22 Dec): one tap sets the stop at -X % and spreads the averages inside it
INR = 85.0   # rough rupees per dollar, only for the capital line (B713: Delta India's own 85, the same as the Demo page)
POL_BANDS = [b + x for b in range(5, 65, 5) for x in (1.25, 2.5, 3.75)]   # B704: +1.25 / +2.5 / +3.75 inside each 5 % band (same as the server)
POL_TP_STEPS = (4, 7, 10, 13)
POL_FIELDS = [("size", "हर ऑर्डर $"), ("lev", "लीवरेज"), ("stop", "स्टॉप %"), ("first4", "पहले 4 औसत % (कॉमा)"), ("tp", "लक्ष्य % 4/7/10/13/16 पर (कॉमा)")]


GR_FIELDS = [("stop", "स्टॉप %"), ("tgt", "टारगेट %"), ("lo", "RSI नीचे"), ("hi", "RSI ऊपर"), ("size", "सौदा $")]   # B707: gold's own rule (record only)
GR_WHY = {"tp": "टारगेट", "stop": "स्टॉप", "time": "5 दिन पूरे"}


WK_COINS_P = ("BTC", "ETH", "SOL")   # B708: the weekend tool's coins (gold lost every time in the study)
WK_SEEN = {"BTC": "33-39%", "ETH": "57-58%", "SOL": "67%"}   # study 26 Dec, target 1.5 / stop 3, 2025 / 2026
WK_WHY = {"tp": "लक्ष्य", "stop": "स्टॉप", "sun": "रविवार रात", "hand": "हाथ से"}


def wk_money(tgt, stop, size):
    """B708: the server's sums (fees as in the study): win at the target, loss at the stop, % of targets needed to break even"""
    win, loss = size * (tgt - 0.07 - 0.02) / 100, size * (stop + 0.07 + 0.08) / 100
    return round(win, 2), round(loss, 2), round(100 * loss / (win + loss))


def _when(t):
    return time.strftime("%d %b %H:%M", time.gmtime((t or 0) + 19800)) if t else "—"


def pol_levels(p):
    """B704: % against the first entry where each average sits (the server's rule)"""
    try:
        st = float(p.get("stop") or 0)
        return [x for x in [float(y) for y in p.get("first4") or []] + POL_BANDS if x < st]
    except (TypeError, ValueError):
        return []


def pol_tgt(p, n):
    tp = p.get("tp") or []
    i = next((k for k, lim in enumerate(POL_TP_STEPS) if n <= lim), len(POL_TP_STEPS))
    return tp[i] if i < len(tp) else None


def ladder_cap(cf):
    """B660: money one side locks when every average is filled (start + all averages), in $."""
    try:
        base, am, mult, n = float(cf.get("base") or 0), float(cf.get("avg") or 0), float(cf.get("mult") or 1), int(float(cf.get("max_avg") or 0))
    except (TypeError, ValueError):
        return None
    return base + sum(am * mult ** i for i in range(n))


def range_safe(x, cf, maint=0.005):
    """B660: with isolated margin (like Delta), do all averages fill and does the stop at -x % come before liquidation?"""
    try:
        lev, base, am, mult, n = float(cf["lev"]), float(cf["base"]), float(cf["avg"]), float(cf["mult"]), int(float(cf["max_avg"]))
    except (KeyError, TypeError, ValueError):
        return True
    step = x / (n + 0.5) if n else x
    q, cost, mg, last = base * lev / 100.0, base * lev, base, 100.0
    for i in range(n):
        trig = last * (1 - step / 100)
        a = cost / q
        if (a * q - mg) / ((1 - maint) * q) >= trig:
            return False
        m = am * mult ** i
        q, cost, mg, last = q + m * lev / trig, cost + m * lev, mg + m, trig
    a = cost / q
    return (a * q - mg) / ((1 - maint) * q) < 100 - x


def liq_kind(x, cf, maint=0.005):
    """B728 (31 Dec 06:30: ETH and BTC SHORT were cut by liq at 15x, the page had warned of silver only): (kind, liq % from the first price).
    "all" = even with every average filled liq comes before the stop; "held" = only when the trend guard holds the averages back (the first ones
    are in, the rest never come); None = the stop comes first. The averages' real distance counts, not the one the range button would set."""
    try:
        lev, base, am, mult, n = float(cf["lev"]), float(cf["base"]), float(cf["avg"]), float(cf["mult"]), int(float(cf["max_avg"]))
        st = [float(y) for y in cf.get("steps") or []] if x == float(cf.get("stop_pct") or 0) else []
    except (KeyError, TypeError, ValueError):
        return None, 0
    q, cost, mg, last, away = base * lev / 100.0, base * lev, base, 100.0, []
    for i in range(n + 1):
        away.append(100 - max(0.0, (cost - mg) / ((1 - maint) * q)))
        if i == n:
            break
        last *= 1 - (st[min(i, len(st) - 1)] if st else x / (n + 0.5)) / 100
        if 100 - last >= min(x, away[-1]):   # the stop or liq is there before this average
            break
        m = am * mult ** i
        q, cost, mg = q + m * lev / last, cost + m * lev, mg + m
    if away[-1] <= x:
        return "all", away[-1]
    return ("held", min(away)) if cf.get("guard") and min(away) <= x else (None, away[-1])


HEDGE = ["anmol_stop", "anmol_nostop", "anmol_guard", "safe30_stop", "safe30_nostop"]


def _f(x, nd=2, dash="—"):
    try:
        return ("%." + str(nd) + "f") % float(x)
    except (TypeError, ValueError):
        return dash


def _m(x, nd=2, dash="—"):
    """B663: signed money, one form on every page: +$1.20 / -$1.20 / $0.00."""
    try:
        x = round(float(x), nd)
    except (TypeError, ValueError):
        return dash
    return ("+" if x > 0 else "-" if x < 0 else "") + "$" + ("%." + str(nd) + "f") % abs(x)


def _num_s(x):
    try:
        return round(float(x), 6)
    except (TypeError, ValueError):
        return str(x)


def _px(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "—"
    return "%.2f" % x if x >= 100 else ("%.3f" % x if x >= 1 else "%.5f" % x)


class CryptoPanel:
    def __init__(self, ft, page, gw, colors, visible, log_error=None, cache=None, kind="all", hold=None):
        self.ft, self.page, self.gw, self.c = ft, page, gw, colors
        for k, v in (("CALL", "#35C9C0"), ("PUT", "#C792FF")):   # B663: LONG / up = teal, SHORT / down = violet; green / red only for profit / loss
            colors.setdefault(k, v)
        self.visible = visible   # callable: is THIS panel still the one on screen
        self.log_error = log_error or (lambda *_a: None)
        self.cache = cache if isinstance(cache, dict) else {}
        self.state = self.cache.get("state") or {}
        self.live = ft.Column(spacing=4, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)   # B663: every box full width
        self.settings_host = ft.Container()
        self.control = ft.Column([self.live, self.settings_host], spacing=6)
        self.running = False
        self.settings_built = False
        self.hold = hold or (lambda: False)   # B685: True while text is selected or the page is scrolled - no repaint then
        self.revived = 0
        self.failed = False
        self.kind = kind if kind in KINDS else "all"   # B634 (owner 20 Dec): one crypto page per swipe page - dash / hedge / hset / filter / pnl
        self.settings_host.visible = self.kind in ("all", "hset", "dash")
        self.forms = {}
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
            tile = ft.ExpansionTile(title=title, controls=controls, initially_expanded=bool(self.cache.get("fold_" + name)) or (self.kind == "hset" and name == "settings"), maintain_state=True,
                                    collapsed_text_color=self.c["GOLD"], text_color=self.c["GOLD"], tile_padding=0, on_change=remember, expanded_cross_axis_alignment=ft.CrossAxisAlignment.STRETCH)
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
        size = max(9, size + int(self.c.get("SCALE", 0) or 0))   # B634: the app's S/M/L/XL text size
        return self.ft.Text(str(text), size=size, color=color or self.c["WHITE"], weight=self.ft.FontWeight.BOLD if bold else None)   # B625: no own selection - the app's "select all" covers the whole page

    def box(self, controls, pad=6):
        return self.ft.Container(content=self.ft.Column(controls, spacing=2), bgcolor=self.c["PANEL"], border_radius=8, padding=pad,
                                 border=self.ft.border.all(1, self.c["BORDER"]))

    def snack(self, text):
        try:
            self.page.open(self.ft.SnackBar(content=self.ft.Text(text)))
        except Exception:
            pass

    def set_live(self, new):
        """B636 (owner 20 Dec page 11 freeze 2.2 s): same shape -> copy only the changed numbers onto the shown controls,
        so a 5 s repaint sends a few values instead of the whole page."""
        try:
            import v3_tree_patch

            class _W:
                pass
            a, b = _W(), _W()
            a.controls, b.controls = list(self.live.controls or []), list(new)
            seen = tuple(id(f["ctl"]) for f in self.forms.values())
            fresh, self.forms_seen = seen != getattr(self, "forms_seen", ()), seen
            if a.controls and not fresh:   # B713: a form built anew must be the one on the screen (its values were copied onto the old boxes, and Save then read boxes nobody saw)
                done, _n = v3_tree_patch.patch(a, b)
                if done:
                    return
        except Exception as exc:
            self.log_error("crypto_patch", exc)
        self.live.controls = new

    def cur_view(self, main=None):
        main = main or (self.state or self.cache.get("state") or {}).get("main_track") or self.cache.get("main") or HEDGE[0]
        if self.kind == "filter":
            return "filter_bot"
        if self.kind in ("hedge", "dash", "metal"):
            return "mine"   # B637: every coin's own hedge bot (its own settings and ladder)
        view = self.cache.get("view") if self.cache.get("view") in TRACK_NAMES else main
        return view

    def sides_of(self, r, view):
        if view == "mine":
            return r.get("mine") or {}
        return (r.get("tracks") or {}).get(view) or {}

    def pol_side(self, r, s):
        """B713: one side of the new rule as the other boxes read it (its money in the trade and its leverage included)"""
        d = dict(((r or {}).get("policy") or {}).get(s) or {})
        if not d:
            return d
        p = self.pol_cfg(r.get("coin"), s)
        d["lev"] = d.get("lev") or p.get("lev")
        if d.get("open") and not d.get("margin"):   # an older server does not send the margin
            try:
                d["margin"] = float(d["avg"]) * float(d["qty"]) / float(d["lev"])
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                pass
        if d.get("open") and d.get("liq_pct") is None:
            try:
                d["liq_pct"] = abs(float(d["liq"]) / float(r["px"]) - 1) * 100
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                pass
        return d

    def pol_cfg(self, coin, s):
        return ((((self.state or {}).get("settings") or {}).get("policy") or {}).get(coin) or {}).get(s) or {}

    def pol_net(self, st, key="net"):
        """B713: the new rule's trades on this page's coins (they were in no total)"""
        return sum(float((((r.get("policy") or {}).get(s)) or {}).get(key) or 0) for r in st.get("coins") or [] for s in ("L", "S"))

    def stop_words(self, st, coin):
        """B713: the coin's real stop, not the comparison line's 35 %"""
        a, b = [float((self.ccfg(st, coin, "mine", s) or {}).get("stop_pct") or 0) for s in ("L", "S")]
        w = lambda x: "%g%%" % x if x else "नहीं"
        return "स्टॉप " + (w(a) if a == b else "LONG %s, SHORT %s" % (w(a), w(b)))

    def ccfg(self, st, coin, view, side=None):
        """B637: the settings that drive this coin on this page (its own hedge bot, its own auto bot, or a compared preset).
        B638: the hedge bot has its own numbers per side (side = "L" / "S")."""
        s = st.get("settings") or {}
        if view == "mine":
            cc = (s.get("coin_cfg") or {}).get(coin) or {}
            if side:
                return cc.get(side) if isinstance(cc.get(side), dict) else cc
            return cc
        if view == "filter_bot":
            return (s.get("coin_fb") or {}).get(coin) or {}
        return (s.get("presets") or {}).get(str(view).split("_")[0]) or {}

    # ---------- life cycle
    def start(self):
        try:
            self.paint()
        except Exception as exc:   # B635
            self.log_error("crypto_paint_first", exc)
        if not self.running:
            self.running = True
            self.page.run_task(self.loop)
        return self.control

    def revive(self):
        """B685: the loop had stopped while this page is on screen: start it again"""
        if self.running or not self.visible():
            return False
        self.running = True
        self.revived += 1
        self.page.run_task(self.loop)
        return True

    async def loop(self):
        try:
            for _ in range(600):   # B635: the app marks the page as shown only AFTER building it; B685: wait up to 60 s (5 s was too short on a slow phone)
                if self.visible():
                    break
                await asyncio.sleep(0.1)
            while self.visible():
                try:
                    await self.refresh()
                except Exception as exc:   # B685: one bad round never ends the loop
                    self.log_error("crypto_loop", exc)
                for _ in range(15 if self.failed else 5):   # B628: every 5 s while the tab is open; B636: 15 s after a failed call
                    await asyncio.sleep(1)
                    await asyncio.sleep(1)
                    if not self.visible():
                        break
        finally:
            self.running = False

    async def refresh(self):
        now = time.monotonic()
        busy = self.cache.get("busy_at")
        if busy and now - busy < 15:
            # B636 (owner 20 Dec URLError): the last call has not answered yet - do not stack a second one, repaint what we hold
            new = self.cache.get("state") or {}
            if not new.get("coins"):
                return
        elif not getattr(self.gw, "connected", False):
            new = {"reason": "DISCONNECTED"}
        else:
            self.cache["busy_at"] = now
            try:
                view = self.cur_view()
                view = "mine" if view in ("mine", "filter_bot") else view   # B637: each coin's own bot + the auto bot
                try:   # B636: only the track on screen (~8 KB instead of ~32 KB every 5 s)
                    new = await asyncio.to_thread(self.gw.crypto_state, view) or {}
                except TypeError:
                    new = await asyncio.to_thread(self.gw.crypto_state) or {}
            except Exception as exc:
                self.log_error("crypto_state", exc)
                new = {"reason": type(exc).__name__}
            finally:
                self.cache.pop("busy_at", None)
            self.failed = not new.get("coins")
            if new.get("main_track"):
                self.cache["main"] = new.get("main_track")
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
        if self.hold():   # B685: text selected / scrolling - the screen stays as it is, the data waits for the next paint
            return
        try:
            self.paint()
        except Exception as exc:   # B635: a paint error shows its name instead of leaving the page stuck on "डेटा आ रहा है"
            self.log_error("crypto_paint", exc)
            self.live.controls = [self.box([self.t("क्रिप्टो पेज बनाने में गड़बड़: %s" % type(exc).__name__, 13, self.c["RED"], True),
                                            self.t(str(exc)[:160], 12, self.c["MUTED"])])]
        try:
            self.control.update()
        except Exception:
            pass

    # ---------- the live part
    def page_state(self, st, kind=None):
        """B681: the hedge page shows BTC, ETH, SOL and the metal page GOLD, SILVER - same data, every trade kept; the dashboard counts all"""
        kind = kind or self.kind   # B735: the one page asks for both parts
        if kind not in ("hedge", "metal") or not st.get("coins"):
            return st
        keep = (lambda c: c in METALS) if kind == "metal" else (lambda c: c not in METALS)
        out = dict(st)
        out["coins"] = [r for r in st.get("coins") or [] if keep(r.get("coin"))]
        out["recent"] = [x for x in st.get("recent") or [] if keep((x or {}).get("coin"))]
        return out

    def paint(self):
        """B628 (owner 20 Dec): bigger text, one row per coin; a tap on a coin opens its full detail (live price, direction, votes,
        both sides, ladder, last trades) right under it. Track compare, closed trades and settings stay folded."""
        ft, c, st = self.ft, self.c, self.page_state(self.state or {})
        if not st.get("coins"):
            why = st.get("reason") or st.get("detail") or "डेटा आ रहा है"
            msg = {"DISCONNECTED": "सर्वर से जुड़ा नहीं • Settings में जोड़ें", "CRYPTO_NOT_RUNNING": "क्रिप्टो सेवा अभी शुरू नहीं हुई • सर्वर अपडेट के बाद अपने-आप चलेगी",
                   "HTTP_404": "सर्वर पर क्रिप्टो अभी नहीं पहुँचा • आज रात के अपडेट के बाद"}.get(why, "क्रिप्टो: " + str(why))
            self.live.controls = [self.box([self.t("क्रिप्टो (Delta) • सिर्फ़ paper", 16, c["GOLD"], True), self.t(msg, 14, c["MUTED"])])]
            return
        ram = st.get("ram") or {}
        mode = st.get("mode")
        mcol = c["GREEN"] if mode in ("FULL", "LIGHT") else c["GOLD"]
        mname = self.mode_name(st)
        age = self.price_age(st)
        acol = c["GREEN"] if age is not None and age <= 20 else c["RED"]
        head = ft.Row([self.t("क्रिप्टो • paper", 16, c["GOLD"], True), self.t(mname, 13, mcol, True),
                       self.t("बोट %s" % ("चालू" if st.get("running") else "रुका"), 13, c["GREEN"] if st.get("running") else c["RED"], True),
                       self.t("भाव %s पुराना" % ("%ss" % age if age is not None else "—"), 13, acol, True),
                       self.t("RAM %s MB • खाली %s MB" % (ram.get("rss", "—"), ram.get("avail", "—")), 12, c["MUTED"])], wrap=True, spacing=10)
        btn = lambda label, col, fn: ft.Container(content=ft.ElevatedButton(content=ft.Text(label, size=14, weight=ft.FontWeight.BOLD, no_wrap=True, color=c["BG"]), bgcolor=col,
                                                                           color=c["BG"], height=40, style=ft.ButtonStyle(padding=4), on_click=fn), expand=1)
        buttons = ft.Row([btn("START", c["GREEN"], lambda e: self.ask("start")), btn("STOP", c["RED"], lambda e: self.ask("stop")),
                          ft.Container(content=ft.OutlinedButton(content=ft.Text("सब बंद", size=14, weight=ft.FontWeight.BOLD, no_wrap=True, color=c["RED"]), height=40, on_click=lambda e: self.ask("close_all"),
                                                                 style=ft.ButtonStyle(color=c["RED"], side=ft.BorderSide(1.5, c["RED"]), padding=ft.padding.symmetric(horizontal=2, vertical=0))), expand=1),   # B663: always red outlined (it turned green like START)
                          ft.Container(content=ft.OutlinedButton(content=ft.Text("रिपोर्ट", size=14, no_wrap=True), height=40,
                                                                 style=ft.ButtonStyle(padding=ft.padding.symmetric(horizontal=2, vertical=0)),
                                                                 tooltip="क्रिप्टो रिपोर्ट कॉपी करें", on_click=lambda e: self.copy()), expand=1)], spacing=4)
        main = st.get("main_track")
        view = self.cur_view(main)
        chips = ft.Row([ft.Container(content=self.t(("★ " if k == main else "") + TRACK_NAMES[k], 12, c["BG"] if k == view else c["WHITE"], k == view),
                                     bgcolor=c["GOLD"] if k == view else c["PANEL2"], border_radius=12, padding=ft.padding.symmetric(horizontal=8, vertical=5),
                                     on_click=lambda e, k=k: self.pick_view(k)) for k in TRACK_NAMES], wrap=True, spacing=4, run_spacing=4)
        for w, kk in zip(chips.controls, TRACK_NAMES):
            w._k = kk
        opened = self.cache.get("open_coin")
        crows = [ft.Row([self.t("कॉइन", 14, c["GOLD"], True), self.t("टैप करें = बोट, सेटिंग और पूरी जानकारी", 12, c["MUTED"])], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)]
        for r in st.get("coins") or []:
            crows.append(self.coin_row(r, view, r["coin"] == opened))
            if r["coin"] == opened:
                crows.append(self.coin_detail(r, view, st))
        coins = self.box(crows, pad=8)
        tr, rows = st.get("tracks") or {}, self.track_rows(st, main)
        tracks = self.fold("tracks", self.t("%d ट्रैक की तुलना" % len(TRACK_NAMES), 14, c["GOLD"], True), [self.box(rows, pad=8)])
        mt = {r.get("coin"): (r.get("mine") or {}).get("track") for r in st.get("coins") or []}
        if self.kind == "dash":   # B638: dashboard - both bots, each line says which
            pick = lambda y: y.get("track") in (mt.get(y.get("coin")), "policy", "filter_bot")   # B713: + the new rule
        elif view == "mine":   # hedge page - only the coin's own hedge bot
            pick = lambda y: y.get("track") in (mt.get(y.get("coin")), "policy")
        else:
            pick = lambda y: y.get("track") == view
        closed = [self.trade_line(x, self.kind == "dash") for x in list(reversed([y for y in (st.get("recent") or []) if pick(y)]))[:15]]
        if not closed:   # B684: nothing in the short list is not the same as nothing closed
            _cy = lambda vw: sum(int(((self.sides_of(r, vw) or {}).get(x) or {}).get("cycles") or 0) for r in st.get("coins") or [] for x in ("L", "S"))   # this page's coins only
            _n = _cy("mine") + int(self.pol_net(st, "cycles")) if self.kind in ("hedge", "metal") else int((tr.get("filter_bot") or {}).get("cycles") or 0) if view == "filter_bot" else \
                int((st.get("mine") or {}).get("cycles") or 0) + int(self.pol_net(st, "cycles")) + int((tr.get("filter_bot") or {}).get("cycles") or 0) if self.kind == "dash" else int((tr.get(view) or {}).get("cycles") or 0)
            closed = [self.t("हाल की सूची में नहीं • कुल %d सौदे बंद हुए" % _n if _n else "अभी कोई बंद सौदा नहीं", 13, c["MUTED"])]
        sh = st.get("shadow") or {}
        acc = " • ".join("%s %s%%/%s" % (k, v.get("pct") if v.get("pct") is not None else "—", v.get("n")) for k, v in sh.items()) or "अभी नमूना नहीं (60 मिनट बाद)"
        own = self.kind in ("hedge", "metal", "filter")   # B713: the filter scores and the event list stand on the dashboard only (they were on 4 pages)
        note = [self.t("घुसने की फ़ीस सौदा खुलते ही कटती है: वह नेट में है, इन लाइनों में नहीं", 11, c["MUTED"])]
        folds = self.fold("closed", self.t({"dash": "बंद सौदे (हेज + ऑटो) और फ़िल्टर जाँच", "hedge": "बंद सौदे (हेज बोट)", "metal": "बंद सौदे (सोना-चाँदी)",
                                            "filter": "बंद सौदे (ऑटो बोट)"}.get(self.kind, "बंद सौदे और फ़िल्टर जाँच"), 14, c["GOLD"], True), [
            self.box(closed + note, pad=8)] if own else [self.box(closed + note, pad=8),
            self.box([self.t("फ़िल्टर सही % (शैडो): " + acc, 13), self.t("घटनाएँ: " + " | ".join((st.get("events") or [])[-6:]), 12, c["MUTED"])], pad=8)])
        top = [head, buttons]
        stale = []
        if st.get("stale_reason"):
            ok = self.cache.get("state_ok_at")
            ago = int(time.monotonic() - ok) if ok else None
            stale = [self.t("पिछला डेटा • सर्वर से जवाब नहीं%s • अपने-आप फिर कोशिश" % (" (%ss)" % ago if ago is not None else ""), 13, c["GOLD"], True)]
            top.insert(1, stale[0])
        k = self.kind
        if k == "dash":   # B637: dashboard - your bots on top, the P&L page and the 5-method comparison folded at the bottom
            pnl = self.fold("pnl", self.t("लाभ-हानि • हेज, ऑटो बोट, कुल और 5 तरीकों की तुलना", 14, c["GOLD"], True),
                            [self.split_pnl(st, view), self.best_worst(st), self.box([self.t("5 तरीकों की तुलना (पीछे चलती है)", 14, c["GOLD"], True)] + rows, pad=8)])
            new = [self.box(top, pad=8), self.dash_tiles(st, view)] + self.capital_box(st) + [self.bot_rows(st, view), pnl, folds]   # B670
        elif k in ("hedge", "metal"):   # B637: one row per coin; a tap opens that coin's own bot (settings, run/stop, averaging boxes)
            new = ([self.box(stale, pad=8)] if stale else []) + ([self.gold_box(st)] if k == "metal" else []) + [self.hedge_pnl(st)] + self.warn_box(st, view) + [coins] + ([self.weekend_box(st)] if k == "hedge" else []) + [folds]   # B708   # B663: warnings once for all coins
        elif k == "hset":
            new = [self.box([self.t("हेज सेटिंग • बोट चलते हुए भी बदल सकते हैं", 14, c["GOLD"], True),
                                            self.t("बदलाव अगले ऑर्डर से लागू होगा। लीवरेज सिर्फ़ नई पोज़िशन पर लगेगा, खुली पोज़िशन अपना लीवरेज रखेगी।", 12, c["MUTED"])] + stale, pad=8)]
        elif k == "filter":
            new = ([self.box(stale, pad=8)] if stale else []) + [self.split_pnl(st, "filter_bot").controls[1]] + self.no_oi_line(st) + [self.f3_line(st), coins, folds]
        elif k == "pnl":
            new = [self.split_pnl(st, view), self.best_worst(st), self.box([self.t("6 तरीकों की तुलना", 14, c["GOLD"], True)] + rows, pad=8), folds]
        else:
            new = [self.box(top, pad=8), self.split_pnl(st, view), self.box([self.t("कॉइन के लिए ट्रैक चुनें (★ = सेटिंग वाला)", 12, c["MUTED"]), chips], pad=8),
                                  coins, tracks, folds]
        self.set_live(new)
        if not self.settings_built and st.get("settings"):
            self.settings_host.content = self.settings_fold(st["settings"])
            self.settings_built = True

    def mode_name(self, st):
        mode, pz = st.get("mode"), st.get("pause") or {}
        if mode in ("LOW", "PAUSED") and pz.get("at"):   # B628: low RAM now only waits the hourly history; prices keep coming
            return "कम RAM (%s पर खाली RAM %s MB) • भाव चालू" % (time.strftime("%H:%M", time.gmtime(pz["at"] + 19800)), pz.get("free"))
        return MODE_NAMES.get(mode, mode)

    def track_rows(self, st, main):
        """The compared methods, one row each (B727: its own function, the one crypto page shows it too)."""
        ft, c = self.ft, self.c
        tr = st.get("tracks") or {}
        rows = []
        twin = bool(tr.get("safe30_stop")) and tr.get("safe30_stop") == tr.get("safe30_nostop")   # B713: the stop was never hit: one line, not two
        for k in TRACK_NAMES:
            if twin and k == "safe30_nostop":
                continue
            v = tr.get(k) or {}
            col = c["GREEN"] if (v.get("net") or 0) >= 0 else c["RED"]
            rows.append(ft.Column([ft.Row([self.t(("★ " if k == main else "") + (TRACK_NAMES[k] if not (twin and k == "safe30_stop") else "30% सुरक्षित • स्टॉप हो या न हो"), 13, c["GOLD"] if k == main else c["WHITE"], True),
                                           self.t("नेट %s" % _m(v.get("net")), 14, col, True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                   self.t("खुले %s • TP %s • स्टॉप %s • liq %s • फ़ीस $%s • funding %s • गिरावट %s" % (
                                       v.get("open", 0), v.get("tp", 0), v.get("stops", 0), v.get("liq", 0), _f(v.get("fees")), _m(v.get("fund")), _m(v.get("maxdd"))), 12, c["MUTED"])],
                                  spacing=1))
        return rows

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
        lc = c["CALL"] if ln == "UP" else (c["PUT"] if ln == "DOWN" else c["MUTED"])   # B663: direction has its own colours
        ch = r.get("chg1h")
        sides = self.sides_of(r, view)
        nl = float((sides.get("L") or {}).get("net") or 0)
        ns = float((sides.get("S") or {}).get("net") or 0)
        pol = {x: self.pol_side(r, x) for x in ("L", "S")} if view == "mine" else {}
        nl, ns = nl + float((pol.get("L") or {}).get("net") or 0), ns + float((pol.get("S") or {}).get("net") or 0)   # B713: the new rule's trades are this coin's too
        g = lambda x: c["GREEN"] if x > 0 else (c["RED"] if x < 0 else c["MUTED"])
        pa = r.get("px_age")
        pa = None if pa is None else int(pa) + max(0, int((self.state or {}).get("age") or 0))
        cf = self.ccfg(self.state or {}, r["coin"], view)
        on = cf.get("on", r.get("on", True)) if view in ("mine", "filter_bot") else r.get("on", True)
        try:
            chs = "%+.2f%%" % float(ch)
        except (TypeError, ValueError):
            chs = "—"
        top = ft.Row([ft.Row([self.t(r["coin"] + ("" if on else " (बंद)"), 15, None, True), self.price_text(r["coin"], r.get("px"), pa, 15), self.t(chs, 12, g(ch or 0)),
                              self.t("%s%s" % ({"UP": "ऊपर", "DOWN": "नीचे", "RANGE": "दायरा"}.get(ln, ln), " ✱" if r.get("strong") else ""), 12, lc, True)],
                             spacing=6, wrap=True, run_spacing=0, expand=True),
                      self.t(_m(nl + ns), 14, g(nl + ns), True), fold_mark.mark(ft, opened or None, c["GOLD"], 26)], spacing=6)
        own = "$%s • %sx" % (_f(cf.get("base"), 0), cf.get("lev", "—")) if view == "filter_bot" else ""
        if view == "filter_bot" and not any((sides.get(x) or {}).get("open") for x in ("L", "S")):
            sl = [self.t("LONG / SHORT खाली • संकेत का इंतज़ार • " + own, 12, c["MUTED"])]   # one line while the auto bot has nothing open
        else:
            sl = [ft.Row([self.side_box(sides.get(x) or {}, x, r, view, pol.get(x)) for x in ("L", "S")], spacing=5, vertical_alignment=ft.CrossAxisAlignment.START)]
            if own:
                sl.append(self.t(own, 12, c["MUTED"]))
        sl += self.warn_lines(r, view, sides)[0]
        return ft.Container(content=ft.Column([top] + sl, spacing=3), padding=ft.padding.symmetric(horizontal=6, vertical=5), border_radius=8,
                            bgcolor=c["PANEL2"], on_click=lambda e, k=r["coin"]: self.toggle_coin(k))

    def side_box(self, d, s, r, view, pol=None):
        """B663: LONG and SHORT next to each other - badge and running profit / loss, under it the averages done and how far the next one is."""
        ft, c = self.ft, self.c
        badge = ft.Container(content=self.t("LONG" if s == "L" else "SHORT", 11, c["BG"], True), bgcolor=c["CALL"] if s == "L" else c["PUT"], border_radius=8,
                             padding=ft.padding.symmetric(horizontal=6, vertical=1))
        new = bool(pol and pol.get("open") and not d.get("open"))   # B713: this side runs on the new rule now (its card said "empty")
        if new:
            d = pol
        if d.get("open"):
            up = float(d.get("upnl") or 0)
            head = self.t(_m(up), 13, c["GREEN"] if up > 0 else (c["RED"] if up < 0 else c["MUTED"]), True)
            if view == "filter_bot":
                low = [str(d.get("why") or "फ़िल्टर सौदा"), ""]
            else:
                low = [("नया नियम %s/%s" if new else "औसत %s/%s") % (d.get("n", 0), d.get("max", 0)), ""]
                try:
                    low[1] = "अगला %.1f%%" % abs((float(d.get("next")) / float(r.get("px")) - 1) * 100)
                except (TypeError, ValueError, ZeroDivisionError):
                    if d.get("max") and d.get("n", 0) >= d.get("max", 0):
                        low[1] = "सब हो चुके"
        else:   # B638: say why it is empty
            head = self.t("खाली", 12, c["MUTED"])
            low = ["संकेत का इंतज़ार" if view == "filter_bot" else ("अगला नए नियम से" if pol and pol.get("on") else "रुका" if d.get("on") is False else "अगला सौदा जल्द"), ""]
        return ft.Container(content=ft.Column([ft.Row([badge, head], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                               ft.Row([self.t(low[0], 11, c["MUTED"]), self.t(low[1], 11, c["MUTED"])], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)], spacing=1),
                            expand=1, padding=5, border_radius=7, bgcolor=c["PANEL"])

    def warn_lines(self, r, view, sides):
        """B660 (owner 22 Dec): a warning when a small range (5-10 %) meets a big move, when the range is unsafe at this leverage, and the
        daily loss limit. B663: returns (lines for the coin row, limit line for the coin's detail, range warnings) - the range warnings are
        shown once for all coins on top of the page (warn_box)."""
        c, row, info, warn = self.c, [], [], []
        dy = r.get("day") or {}
        bot = "mine" if view == "mine" else ("auto" if view == "filter_bot" else None)
        if bot:
            lim = float((self.ccfg(self.state or {}, r["coin"], view) or {}).get("day_loss") or 0)
            if dy.get(bot + "_hit"):
                row.append(self.t("⛔ आज घाटा-सीमा पूरी (%s / $%s) • नए सौदे कल से" % (_m(dy.get(bot)), _f(lim, 0)), 12, c["RED"], True))
            elif lim:
                info.append(self.t("आज %s • घाटा-सीमा $%s" % (_m(dy.get(bot)), _f(lim, 0)), 12, c["MUTED"]))
        if view != "mine":
            return row, info, warn
        for s, name in (("L", "LONG"), ("S", "SHORT")):
            cf = self.ccfg(self.state or {}, r["coin"], view, s) or {}
            x = float(cf.get("stop_pct") or 0)
            d = sides.get(s) or {}
            if not d.get("open") and self.pol_side(r, s).get("on"):
                continue   # B728: this side's next trade goes by the new rule, whose stop always comes before liq
            kind = liq_kind(x, cf)[0] if x else None
            if kind:
                warn.append(("liq" if kind == "all" else "held", str(cf.get("lev")), x, max([y for y in RANGES if not liq_kind(y, cf)[0]] or [0]), r["coin"], name))
                continue
            if not (x and x <= 10 and d.get("open")):
                continue
            try:
                mv = (float(r.get("px")) / float(d.get("first")) - 1) * 100 * (1 if s == "L" else -1)
            except (TypeError, ValueError, ZeroDivisionError):
                mv = 0
            against = r.get("strong") and r.get("lean") == ("DOWN" if s == "L" else "UP")
            big = abs(float(r.get("chg24") or 0)) > x / 2
            if mv <= -0.6 * x or against or big:
                warn.append(("move", "", x, 0, r["coin"], name))
        return row, info, warn

    def warn_box(self, st, view):
        """B663: one box for the whole page instead of the same two red lines under every coin."""
        ft, c = self.ft, self.c
        rows = [r for r in st.get("coins") or [] if (self.ccfg(st, r["coin"], view) or {}).get("on", True)]
        groups = {}
        for r in rows:
            for kind, lev, x, safe, coin, name in self.warn_lines(r, view, self.sides_of(r, view))[2]:
                groups.setdefault((kind, lev, x, safe), {}).setdefault(coin, []).append(name)
        if not groups:
            return []
        out, held = [], [(k, w) for k, w in groups.items() if k[0] == "held"]
        if held:   # B728: one line for all of them, and under it what is open now
            out.append(self.t("⚠ औसत रुक जाएँ तो liq स्टॉप से पहले: " + " • ".join("%s %sx/%g%%" % (", ".join(k + ("" if len(v) == 2 else " " + v[0]) for k, v in w.items()), key[1], key[2]) for key, w in held), 13, c["GOLD"], True))
            out.append(self.t("तेज़ चाल में गार्ड औसत रोकता है, तब सौदा स्टॉप पर नहीं, %s कटता है • लीवरेज कम करें या नया नियम लगाएँ" % ("liq से थोड़ा पहले" if "funds" in st else "liq पर"), 12, c["MUTED"]))
            now = sorted((w for r in rows for w in self.liq_now(st, r, view) if any(w[1] in v.get(r["coin"], ()) for _k, v in held)), key=lambda w: w[4])[:2]
            if now:   # the two nearest to it
                out.append(self.t("सबसे पास: " + " • ".join("%s %s liq %s (%.1f%% दूर), स्टॉप %s" % (a, b, _px(lq), far, _px(sp)) for a, b, lq, sp, far in now), 12, c["GOLD"]))
        for (kind, lev, x, safe), who in groups.items():
            if kind == "held":
                continue
            both = all(len(v) == 2 for v in who.values())
            names = ("सभी %d कॉइन" % len(who)) if (both and len(who) == len(rows) and len(who) > 1) else ", ".join(k + ("" if len(v) == 2 else " " + v[0]) for k, v in who.items())
            if kind == "liq":
                out.append(self.t("⚠ %s: %sx पर liq %g%% स्टॉप से पहले आएगा, यानी सौदा स्टॉप पर नहीं, %s कटेगा" % (names, lev, x, "liq से थोड़ा पहले" if "funds" in st else "liq पर"), 13, c["GOLD"], True))   # B732
                out.append(self.t("लीवरेज कम करें" + (" या स्टॉप %d%% रखें" % safe if safe else "") + " • कॉइन टैप करके बदलें", 12, c["MUTED"]))
            else:
                out.append(self.t("⚠ %s: बड़ी चाल, रेंज %g%% छोटी है" % (names, x), 13, c["GOLD"], True))
                out.append(self.t("स्टॉप जल्दी लग सकता है • हमारी 2 साल की परख में चौड़ी रेंज से हर कॉइन में फ़ायदा नहीं हुआ • बदलना हो तो कॉइन टैप करें", 12, c["MUTED"]))
        return [ft.Container(content=ft.Column(out, spacing=1), bgcolor=c["PANEL"], border_radius=8, padding=8, border=ft.border.all(1.5, c["GOLD"]))]

    def liq_now(self, st, r, view):
        """B728: [(coin, side, liq, stop, % away)] of the open sides whose liq, as they stand now, comes before their stop."""
        out = []
        for s, name in (("L", "LONG"), ("S", "SHORT")):
            d = self.sides_of(r, view).get(s) or {}
            try:
                x = float((self.ccfg(st, r["coin"], view, s) or {}).get("stop_pct") or 0)
                lq, stop = float(d["liq"]), float(d["first"]) * (1 - x / 100 if s == "L" else 1 + x / 100)
            except (KeyError, TypeError, ValueError):
                continue
            if d.get("open") and x and (lq >= stop if s == "L" else lq <= stop):
                out.append((r["coin"], name, lq, stop, float(d["liq_pct"]) if d.get("liq_pct") is not None else 99.0))
        return out

    def track_words(self, st, coin, cf):
        k = (cf or {}).get("track")
        return "Anmol • " + self.stop_words(st, coin) if k == "anmol_stop" else TRACK_NAMES.get(k, "—")

    def coin_facts(self, r, view, st):
        """B663: what left the coin row - the method with each side's leverage, and the day's result against the daily limit."""
        c, out = self.c, []
        if view == "mine":   # B637: the coin's own method and leverage; B638: per side
            cf = self.ccfg(st, r["coin"], view)
            a, b = self.ccfg(st, r["coin"], view, "L"), self.ccfg(st, r["coin"], view, "S")
            out.append(self.t("%s • LONG %sx%s • SHORT %sx%s" % (self.track_words(st, r["coin"], cf), a.get("lev", "—"), "" if a.get("on", True) else " रुका",
                                                                b.get("lev", "—"), "" if b.get("on", True) else " रुका"), 12, c["MUTED"]))
        return out + self.warn_lines(r, view, self.sides_of(r, view))[1]

    def coin_detail(self, r, view, st, boxes=True, last=True):   # B735: last=False = without the last closed trades (they stand in the coin's own list)
        # B727: boxes=False = without the settings and the new rule's box
        ft, c = self.ft, self.c
        pa = r.get("px_age")
        if pa is not None:
            pa = int(pa) + max(0, int(st.get("age") or 0))
        out = ([self.coin_bot_box(r, view, st)] if boxes and view in ("mine", "filter_bot") else []) + ([self.policy_box(r, st)] if boxes and view == "mine" else []) + [ft.Row([self.t("%s  %s" % (r["coin"], _px(r.get("px"))), 16, c["WHITE"], True),
                       self.t("भाव %s पुराना" % ("%ss" % pa if pa is not None else "—"), 13, c["GREEN"] if pa is not None and pa <= 20 else c["RED"], True)],
                      wrap=True, spacing=10),
               *self.coin_facts(r, view, st),
               self.t("1 घंटा %s%% • 24 घंटे %s%% • funding %s • OI %s" % (_f(r.get("chg1h")), _f(r.get("chg24")), _f(r.get("fund"), 4), _f(r.get("oi"), 0)), 13),
               self.t("दिशा: %s %s%% • ADX %s • ATR %s%%" % ({"UP": "ऊपर", "DOWN": "नीचे", "RANGE": "दायरा"}.get(r.get("lean"), r.get("lean") or "—"), r.get("conf", "—"),
                                                          _f(r.get("adx"), 0), _f(r.get("atr"))), 13)]
        sh = st.get("shadow") or {}
        vv, au = dict(r.get("votes") or {}), r.get("auto") or {}
        if au:   # B714: the OI vote of the auto bot, over a full hour
            vv["OI"], sh = au.get("oi"), dict(sh, OI=sh.get("OI60") or {})
        vl = []
        for f, name in VOTE_NAMES.items():
            if f == "BTC" and r["coin"] not in ("ETH", "SOL"):   # B713: the server counts this vote only for ETH and SOL
                continue
            x = vv.get(f)
            word, col = ("ऊपर", c["CALL"]) if x == 1 else (("नीचे", c["PUT"]) if x == -1 else ("—", c["MUTED"]))
            pct = (sh.get(f) or {}).get("pct")
            vl.append(self.t("%s: %s • %s" % (name, word, ("सही %s%%" % pct) if pct is not None else "अब तक एक भी वोट नहीं"), 12, col))
        out.append(self.box([self.t("फ़िल्टर वोट (सही % = अब तक)", 13, c["GOLD"], True)] + vl, pad=6))
        gr = au or r.get("groups") or {}
        if gr.get("g"):   # B630: the filter bot's 4 groups (3 the same way = a trade)
            gw = lambda x: "ऊपर" if x > 0 else ("नीचे" if x < 0 else "—")
            sig = {"UP": "LONG ले सकता है", "DOWN": "SHORT ले सकता है"}.get(gr.get("sig"), "सौदा नहीं (चारों चाहिए)")
            out.append(self.t("फ़िल्टर बोट वर्ग: " + " • ".join("%s %s" % (GROUP_NAMES[k], gw(gr["g"].get(k, 0))) for k in GROUP_NAMES)
                              + " → ऊपर %s/4, नीचे %s/4 • %s" % (gr.get("up", 0), gr.get("dn", 0), sig), 12, c["GOLD"], True))
        sides = self.sides_of(r, view)
        for s, name, col in (("L", "LONG", c["CALL"]), ("S", "SHORT", c["PUT"])):
            d = sides.get(s) or {}
            if d.get("open") and view == "filter_bot":   # B630: one filter trade - why, stop, target (no ladder)
                up = d.get("upnl") or 0
                body = [self.t("%s • %s" % (name, d.get("why") or "फ़िल्टर सौदा"), 14, col, True),
                        self.t("एंट्री %s • P&L %s" % (_px(d.get("avg")), _m(up)), 13, c["GREEN"] if up >= 0 else c["RED"]),
                        self.t("स्टॉप %s • लक्ष्य %s" % (_px(d.get("stop")), _px(d.get("tp"))), 13, c["MUTED"])]
            elif d.get("open"):
                up = d.get("upnl") or 0
                body = [self.t("%s • औसत किए %s/%s" % (name, d.get("n", 0), d.get("max", 0)), 14, col, True),
                        self.t("एंट्री/औसत भाव %s • P&L %s" % (_px(d.get("avg")), _m(up)), 13, c["GREEN"] if up >= 0 else c["RED"]),
                        self.t("वॉलेट $%s • अगला औसत %s • TP %s" % (_f(d.get("wallet"), 0), _px(d.get("next")), _px(d.get("tp"))), 13, c["MUTED"])]
                sp_ = float((self.ccfg(st, r["coin"], view, s) or {}).get("stop_pct") or 0)
                if view == "mine" and sp_ and d.get("first"):   # B713: at which price the stop sits (it was nowhere)
                    at = float(d["first"]) * (1 - sp_ / 100 if s == "L" else 1 + sp_ / 100)
                    body.append(self.t("स्टॉप %s पर (पहली एंट्री %s से %g%% उल्टा)" % (_px(at), _px(d.get("first")), sp_), 13, c["WHITE"], True))
                body.append(self.liq_line(d))
            else:
                why = "संकेत का इंतज़ार (चारों वर्ग एक तरफ़ चाहिए)" if view == "filter_bot" else ("रुका" if d.get("on") is False else "अगला सौदा जल्द")   # B638
                body = [self.t("%s • खाली • %s" % (name, why), 14, col, True), self.t("चक्र %s • कुल %s" % (d.get("cycles", 0), _m(d.get("pnl"))), 13, c["MUTED"])]
            pv = self.pol_side(r, s) if view == "mine" else {}
            if not d.get("open") and (pv.get("open") or pv.get("on")):   # B713: this side follows the new rule (its own box above); the old ladder's boxes would be about trades that never come
                out.append(ft.Container(content=ft.Column([self.t("%s • नए नियम पर (ऊपर का खाना)" % name, 14, col, True),
                                                           self.t("पुराने नियम के सौदे: चक्र %s • कुल %s" % (d.get("cycles", 0), _m(d.get("pnl"))), 13, c["MUTED"])], spacing=2),
                                        padding=6, border_radius=6, bgcolor=c["PANEL2"]))
                continue
            pr = self.ccfg(st, r["coin"], view, s) or {}
            sp = float(pr.get("stop_pct") or 0) if view == "mine" else 0
            if view != "mine":   # B713: the own bot's averages stand in the boxes below, counted from the last real fill; the old line and its 25 % / 35 % marks said other prices
                body += self.ladder_lines(d, bool(sp and liq_kind(sp, pr)[0]), sp)
            if view != "filter_bot":
                body.append(self.avg_boxes(d, s, r.get("px"), view, st, r["coin"]))
            out.append(ft.Container(content=ft.Column(body, spacing=2), padding=6, border_radius=6, bgcolor=c["PANEL2"]))
        if not last:
            return ft.Container(content=ft.Column(out, spacing=4), padding=6, border_radius=8, border=self.ft.border.all(1, c["GOLD"]))
        vt = sides.get("track") if view == "mine" else view
        last = [y for y in (st.get("recent") or []) if y.get("coin") == r["coin"] and y.get("track") in ((None, vt, "policy") if view == "mine" else (None, vt))]
        out.append(self.t("आख़िरी 5 बंद सौदे", 13, c["GOLD"], True))
        out += [self.trade_line(x) for x in list(reversed(last))[:5]] or [self.t("हाल की सूची में नहीं" if any((d or {}).get("cycles") for d in sides.values() if isinstance(d, dict)) else "अभी कोई नहीं", 12, c["MUTED"])]
        return ft.Container(content=ft.Column(out, spacing=4), padding=6, border_radius=8, border=self.ft.border.all(1, c["GOLD"]))

    def avg_boxes(self, d, s, px, view, st, coin=None):
        """B634 (owner 20 Dec): one box per average (as many as "अधिकतम औसत"): its price, $ amount, the new average price, the
        liquidation price and the real leverage after it fills; done ones get a tick. Worked out on the phone from the settings."""
        ft, c = self.ft, self.c
        pr = self.ccfg(st, coin, view, s)   # B637: this coin's own numbers; B638: this side's
        try:
            lev, base, am, mult, mx = float(pr["lev"]), float(pr["base"]), float(pr["avg"]), float(pr["mult"]), int(pr["max_avg"])
            steps = [float(x) for x in pr["steps"]] or [3.3]
            w = float(d.get("wallet") or (st.get("settings") or {}).get("wallet_side") or 650)
        except (KeyError, TypeError, ValueError):
            return self.t("औसत के खाने: सेटिंग नहीं मिली", 12, c["MUTED"])
        if d.get("open") and d.get("qty") and d.get("avg"):
            qty, n = float(d["qty"]), int(d.get("n") or 0)
            cost = float(d["avg"]) * qty
            last = float(d.get("last") or d["avg"])
            mg = float(d.get("margin") or cost / lev)
        elif px:
            qty, cost, last, n = base * lev / float(px), base * lev, float(px), 0
            mg = base
        else:
            return self.t("औसत के खाने: भाव आने पर", 12, c["MUTED"])
        sgn = -1 if s == "L" else 1
        lv = d.get("levels") or []
        cells, past = [], None
        try:
            sp = float(pr.get("stop_pct") or 0) if view == "mine" else 0.0
            edge = (float(d["first"]) if d.get("open") else float(px)) * (1 + sgn * sp / 100) if sp else None
        except (KeyError, TypeError, ValueError):
            edge = None
        for i in range(mx):
            if i < n:
                cells.append(self.box([self.t("#%d औसत ✅" % (i + 1), 12, None, True), self.t("लगा ~%s" % _px(lv[i] if i < len(lv) else None), 12, c["MUTED"])], pad=4))
                continue
            trig = last * (1 + sgn * steps[min(i, len(steps) - 1)] / 100)
            if edge and (trig - edge) * sgn >= 0:   # B713: past the stop these averages can never fill
                past = i
                break
            m = am * mult ** i
            qty += m * lev / trig
            cost += m * lev
            mg += m
            last = trig
            a = cost / qty
            lq = (a * qty - mg) / (0.995 * qty) if s == "L" else (mg + a * qty) / (1.005 * qty)   # B638: isolated margin, like Delta
            el = qty * trig / w if w else 0
            cells.append(self.box([self.t("#%d • %s पर • $%s" % (i + 1, _px(trig), _f(m, 1)), 12, c["WHITE"], True),
                                   self.t("नया औसत %s" % _px(a), 12, c["MUTED"]),
                                   self.t("liq %s" % (_px(lq) if lq > 0 else "नहीं"), 12, c["GOLD"] if lq > 0 and abs(lq / trig - 1) < 0.1 else c["MUTED"]),
                                   self.t("असली लीवरेज %.1fx" % el, 12, c["MUTED"])], pad=4))
        for x in cells:
            x.col = {"xs": 6}
        return ft.Column([self.t("औसत के खाने (%d) • हिसाब मौजूदा सेटिंग से • liq सिर्फ़ इस सौदे में लगे पैसे पर (Delta जैसा)" % mx, 12, c["GOLD"], True),
                          ft.ResponsiveRow(cells, spacing=4, run_spacing=4)]
                         + ([self.t("#%d से आगे के औसत स्टॉप (%s) के पार पड़ते हैं, लगेंगे नहीं" % (past + 1, _px(edge)), 12, c["GOLD"])] if past is not None else []), spacing=2)

    def dash_tiles(self, st, view):
        """B670 (owner 23 Dec, picture v2 "ऐसा ही"): two big numbers - fund and total P&L; the capital account follows."""
        ft, c = self.ft, self.c
        tv = (st.get("mine") or {}) if view == "mine" else ((st.get("tracks") or {}).get(view) or {})
        fb = (st.get("tracks") or {}).get("filter_bot") or {}
        net = float(tv.get("net") or 0) + (float(fb.get("net") or 0) + self.pol_net(st) if view == "mine" else 0)   # B713: + the new rule
        ups = sum(1 for r in st.get("coins") or [] if r.get("lean") == "UP")
        dns = sum(1 for r in st.get("coins") or [] if r.get("lean") == "DOWN")
        n = len(st.get("coins") or []) or 1
        meter = ("%d%% ऊपर" % round(100 * ups / n)) if ups > dns else (("%d%% नीचे" % round(100 * dns / n)) if dns > ups else "दायरा")
        tile = lambda a, b, col: ft.Container(content=ft.Column([self.t(a, 14, c["MUTED"]), self.t(b, 24, col, True)], spacing=2), expand=1, padding=10,
                                              bgcolor=c["PANEL"], border_radius=10, border=ft.border.all(1, c["BORDER"]))
        extra = []
        if view == "mine":   # B670: the top total = booked + running now
            _t, booked, run = self.pnl_parts(st)
            extra = [self.t("पक्का %s • अभी खुला %s • शुरू से अब तक, फ़ीस-funding कटकर" % (_m(booked), _m(run)), 14, c["WHITE"], True)]
            start, refill = self.fund(st)[1:]
            if start:
                extra.append(self.t("फ़ंड = शुरू के $%s + कुल लाभ-हानि" % "{:,.0f}".format(start) + (" • liquidation के बाद $%s फिर डाले गए, फ़ंड में नहीं गिने" % _f(refill) if refill >= 0.5 else ""), 12, c["MUTED"]))
        return ft.Column([ft.Row([tile("कुल फ़ंड", "$%s" % "{:,.0f}".format(self.fund(st)[0] if view == "mine" else float(tv.get("equity") or 0)), c["WHITE"]),
                                  tile("कुल लाभ-हानि", _m(net), c["GREEN"] if net >= 0 else c["RED"])], spacing=6)] + extra +
                         [self.t("ट्रेंड मीटर: " + meter, 12, c["MUTED"])], spacing=4)

    def fund(self, st):
        """B713: (fund, start, refill). Fund = the start + every bot's net, so the two big numbers always agree; money the paper book put back
        after a liquidation is told apart, never counted as fund."""
        m = st.get("mine") or {}
        eq, start = float(m.get("equity") or 0), float(m.get("start") or 0)
        if not start:
            return eq, 0.0, 0.0
        net = float(m.get("net") or 0)
        return start + net + float(((st.get("tracks") or {}).get("filter_bot") or {}).get("net") or 0) + self.pol_net(st), start, max(0.0, eq - start - net)

    def capital(self, st):
        """B670: money in the trades now, money if every ladder fills to max averages, what stays free after that, and the same at
        10x / 15x for the same trade size. Worked out on the phone from each side's settings and margin (no server change)."""
        fund = self.fund(st)[0]
        now = full = notional_now = notional_full = auto = pnow = pnew = 0.0
        levs = []
        for r in st.get("coins") or []:
            for s in ("L", "S"):
                cf = self.ccfg(st, r["coin"], "mine", s) or {}
                d = (r.get("mine") or {}).get(s) or {}
                lev = float(d.get("lev") or cf.get("lev") or 15)
                m = float(d.get("margin") or 0) if d.get("open") else 0.0
                cap = ladder_cap(cf) or 0.0
                p, v = self.pol_cfg(r["coin"], s), self.pol_side(r, s)
                newr = bool(v.get("open") or (v.get("on") and not d.get("open")))   # B713: this side's next (or running) trade is the new rule's, not the ladder's
                if newr:
                    try:   # own size and leverage: counted as it is, like the auto bot
                        pnew += float(p["size"]) * (len(pol_levels(p)) + 1) / float(p["lev"])
                    except (KeyError, TypeError, ValueError, ZeroDivisionError):
                        pass
                    pnow += float(v.get("margin") or 0) if v.get("open") else 0.0
                if d.get("open") or (cf.get("on", True) and not newr):
                    full += cap
                    notional_full += cap * lev
                    levs.append(lev)
                now += m
                notional_now += m * lev
            d = ((r.get("tracks") or {}).get("filter_bot") or {})
            for s in ("L", "S"):
                x = d.get(s) or {}
                if x.get("open"):   # the auto bot keeps its own leverage - counted as it is, not scaled in the table
                    auto += float(x.get("margin") or 0)
        cur = max(set(levs), key=levs.count) if levs else 15
        return {"fund": fund, "now": now + auto + pnow, "full": full + auto + pnew, "free": fund - full - auto - pnew, "nn": notional_now, "nf": notional_full, "lev": cur, "auto": auto, "pnow": pnow, "pnew": pnew}

    def capital_box(self, st):
        ft, c = self.ft, self.c
        k = self.capital(st)
        inr = lambda x: "करीब ₹" + "{:,}".format(int(round(x * INR, -2)))
        line = lambda a, b, col=None, small="": ft.Row([ft.Column([self.t(a, 15, c["WHITE"]), self.t(small, 11, c["MUTED"])] if small else [self.t(a, 15, c["WHITE"])], spacing=0, expand=True),
                                                       self.t(b, 22, col or c["WHITE"], True)], vertical_alignment=ft.CrossAxisAlignment.CENTER)
        rows = [self.t("पूँजी का हिसाब • आपका प्लान %gx" % k["lev"], 16, c["GOLD"], True),
                line("अभी लगी", "$%s" % "{:,.0f}".format(k["now"]), small=inr(k["now"])),
                line("हर सौदे के सारे औसत लगें तो लगेगी", "$%s" % "{:,.0f}".format(k["full"]), small="हर कॉइन की दोनों तरफ़, अपनी-अपनी सेटिंग से • ऑटो बोट +$15 हर सौदा" + (" • इसमें नया नियम $%s" % "{:,.0f}".format(k["pnew"]) if k["pnew"] else "")),
                line("उतनी अलग रखने के बाद ख़ाली", "$%s" % "{:,.0f}".format(k["free"]), c["GREEN"] if k["free"] >= 0 else c["RED"])]
        if k["free"] < 0:
            rows.append(self.t("⚠ फ़ंड $%s कम है • लीवरेज बढ़ाएँ या औसत घटाएँ" % "{:,.0f}".format(-k["free"]), 15, c["RED"], True))
        # leverage check - same trade size, only the margin changes
        cols = [("लीवरेज", 2), ("अभी लगी", 3), ("सब औसत पर", 3), ("ख़ाली", 3), ("liq दूरी", 2)]
        head = ft.ResponsiveRow([ft.Container(content=self.t(h, 13, c["GOLD"], True), col={"xs": w}) for h, w in cols], spacing=2)
        table = [head]
        levs = sorted({10.0, 15.0, float(k["lev"])})
        for L in levs:
            nw, fl = k["nn"] / L + k["auto"] + k["pnow"], k["nf"] / L + k["auto"] + k["pnew"]
            vals = ["%gx%s" % (L, " ★" if L == k["lev"] else ""), "$%s" % "{:,.0f}".format(nw), "$%s" % "{:,.0f}".format(fl),
                    "$%s" % "{:,.0f}".format(k["fund"] - fl), "~%.1f%%" % max(0.0, 100.0 / L - 0.5)]
            table.append(ft.ResponsiveRow([ft.Container(content=self.t(v, 16, c["RED"] if i == 3 and k["fund"] - fl < 0 else c["WHITE"], True), col={"xs": w})
                                           for i, (v, (_h, w)) in enumerate(zip(vals, cols))], spacing=2))
        other = 10.0 if k["lev"] != 10 else 15.0
        dn, df = k["nn"] / other - k["nn"] / k["lev"], k["nf"] / other - k["nf"] / k["lev"]
        word = "और लगेगी" if dn >= 0 else "छूट जाएगी"
        table.append(self.t("%gx से %gx करें: अभी $%s %s, सारे औसत पर $%s %s" % (k["lev"], other, "{:,.0f}".format(abs(dn)), word, "{:,.0f}".format(abs(df)), word), 14, c["GOLD"], True))
        table.append(self.t("हेज बोट का लीवरेज बदलकर, सौदे का आकार वही" + (" (नया नियम अपने लीवरेज पर)" if k["pnew"] else "") + " • liq दूरी औसत भाव से • यह सिर्फ़ हिसाब है, कोई सौदा नहीं बदलता", 11, c["MUTED"]))
        lev_fold = self.fold("levcheck", self.t("लीवरेज बदलें तो?", 15, c["GOLD"], True), [self.box(table, pad=8)])
        return [self.box(rows, pad=10), lev_fold]

    def bot_rows(self, st, view):
        """B634: running bots. B670 (owner 23 Dec "ऊपर लाभ, नीचे घाटा" / "ओवरऑल प्रॉफिट है तो प्रॉफिट ही दिखे"): outside, ONE big line per
        coin - "SOL हेज • कुल ±$" (both sides' true net since the start, closed + running, costs paid), money in now, ⚠ if a side is near
        liquidation. A tap opens it: LONG and SHORT apart, each with "अब तक कुल" (that side's net) and "अभी खुला" (running P&L), money in,
        money at full averages, closes, averages, liquidation. Open coins are kept in the cache, so the 5 s repaint never closes them.
        The auto bot is one more such line. Coin totals + the auto bot add up to the top number."""
        ft, c = self.ft, self.c
        rows = [self.t("चलते बोट • टैप = LONG/SHORT अलग", 16, c["GOLD"], True)]
        g = lambda x: c["GREEN"] if x >= 0 else c["RED"]
        opened = self.cache.setdefault("dash_open", [])
        groups = [(r, "mine", "हेज") for r in st.get("coins") or []] if view == "mine" else [(r, view, "") for r in st.get("coins") or []]
        if view == "mine":
            groups.append((None, "filter_bot", "ऑटो बोट"))
        for r, vw, tag in groups:
            if r is None:   # the auto bot: one total over all coins
                tot = float(((st.get("tracks") or {}).get("filter_bot") or {}).get("net") or 0)
                items = [(x["coin"], s, (x.get("tracks") or {}).get("filter_bot", {}).get(s) or {}) for x in st.get("coins") or [] for s in ("L", "S")]
                key, title = "_auto", "ऑटो बोट • सारे कॉइन"
            else:
                sides = self.sides_of(r, vw)
                items = [(r["coin"], s, sides.get(s) or {}) for s in ("L", "S")]
                if vw == "mine":   # B713: the new rule's trades are part of the coin
                    items += [(r["coin"], s, dict(self.pol_side(r, s), new=True)) for s in ("L", "S") if self.pol_side(r, s).get("open") or self.pol_side(r, s).get("cycles")]
                tot = sum(float(d.get("net") or 0) for _c, _s, d in items)
                key, title = r["coin"], "%s%s" % (r["coin"], (" " + tag) if tag else "")
            live = [it for it in items if it[2].get("open")]
            used = sum(float(d.get("margin") or 0) for _c, _s, d in live)
            near = any(d.get("liq_pct") is not None and d.get("liq_pct") < 5 for _c, _s, d in live)
            is_open = key in opened
            head = ft.Container(content=ft.Row([
                ft.Column([self.t(("▾ " if is_open else "▸ ") + title + (" ⚠" if near else ""), 18, c["GOLD"] if near else None, True),
                           self.t(("लगी $%s • %s खुले" % (_f(used, 0), len(live))) if live else "अभी कोई सौदा खुला नहीं", 12, c["MUTED"])], spacing=0, expand=True),
                ft.Column([self.t("कुल", 11, c["MUTED"]), self.t(_m(tot), 20, g(tot), True)], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.END)]),
                on_click=lambda e, k=key: self.toggle_dash(k))
            lines = [head]
            if is_open:
                for coin, s, d in items:
                    if r is not None or d.get("open") or float(d.get("net") or 0):
                        lines.append(self.side_line(st, coin, "policy" if d.get("new") else vw, s, d, r is None))
            rows.append(ft.Container(content=ft.Column(lines, spacing=3), padding=8, border_radius=10, bgcolor=c["PANEL2"]))
        return self.box(rows, pad=8)

    def side_line(self, st, coin, vw, s, d, show_coin):
        """B670: one side inside an opened coin - its own total and its running P&L, then money and ladder facts."""
        ft, c = self.ft, self.c
        g = lambda x: c["GREEN"] if x >= 0 else c["RED"]
        cf = (self.pol_cfg(coin, s) if vw == "policy" else self.ccfg(st, coin, vw, s)) or {}
        net, up, opn = float(d.get("net") or 0), float(d.get("upnl") or 0), bool(d.get("open"))
        badge = ft.Container(content=self.t("LONG" if s == "L" else "SHORT", 12, c["BG"], True), bgcolor=c["CALL"] if s == "L" else c["PUT"],
                             border_radius=12, padding=ft.padding.symmetric(horizontal=7, vertical=3))
        lev = d.get("lev") or cf.get("lev", "—")
        top = ft.Row([badge, self.t("%s%s%sx" % ("नया नियम " if vw == "policy" else "", (coin + " ") if show_coin else "", lev), 14, None, True), ft.Container(expand=True),
                      self.t("कुल", 11, c["MUTED"]), self.t(_m(net), 15, g(net), True),
                      self.t("अभी खुला", 11, c["MUTED"]), self.t(_m(up) if opn else "—", 15, g(up) if opn else c["MUTED"], True)], spacing=5)
        if not opn:
            return ft.Container(content=ft.Column([top, self.t("अभी बंद • कटा %s बार" % d.get("cycles", 0), 12, c["MUTED"])], spacing=1),
                                padding=ft.padding.only(left=6, top=2, bottom=2))
        lp = d.get("liq_pct")
        mine = vw == "mine"
        l2 = ["लगी $%s" % _f(float(d.get("margin") or 0), 0)] + (["पूरे %s/%s पर $%s" % (d.get("max", 0), d.get("max", 0), _f(ladder_cap(cf), 0))] if mine else [])
        l3 = ["कटा %s बार" % d.get("cycles", 0)] + (["जुड़ा %s/%s" % (d.get("n", 0), d.get("max", 0))] if mine or vw == "policy" else [])
        l3.append(("liq %s%% दूर" % _f(lp, 1)) if lp is not None and lp <= 100 else "liq बहुत दूर")
        warn = lp is not None and lp < 5
        return ft.Container(content=ft.Column([top, self.t(" • ".join(l2 + l3) + (" ⚠" if warn else ""), 12, c["GOLD"] if warn else c["MUTED"])], spacing=1),
                            padding=ft.padding.only(left=6, top=2, bottom=2))

    def toggle_dash(self, k):
        """B670: open/close one coin on the dashboard; several may be open; kept in the cache so a repaint keeps it open."""
        o = self.cache.setdefault("dash_open", [])
        if k in o:
            o.remove(k)
        else:
            o.append(k)
        self.paint()
        try:
            self.control.update()
        except Exception:
            pass

    def pnl_parts(self, st):
        """B670: the top total split into closed (booked, costs paid) and running (open trades now). closed + running = total."""
        tot = run = 0.0
        for r in st.get("coins") or []:
            for vw in ("mine", "filter_bot"):
                sides = self.sides_of(r, vw)
                for s in ("L", "S"):
                    d = sides.get(s) or {}
                    tot += float(d.get("net") or 0)
                    run += float(d.get("upnl") or 0) if d.get("open") else 0.0
            for s in ("L", "S"):   # B713
                d = self.pol_side(r, s)
                tot += float(d.get("net") or 0)
                run += float(d.get("upnl") or 0) if d.get("open") else 0.0
        return tot, tot - run, run

    def best_worst(self, st):
        c = self.c
        tr = st.get("tracks") or {}
        ks = [k for k in HEDGE if k in tr]
        if not ks:
            return self.t("", 12)
        b = max(ks, key=lambda k: float(tr[k].get("net") or 0))
        w = min(ks, key=lambda k: float(tr[k].get("net") or 0))
        return self.box([self.t("सबसे अच्छा: %s %s • सबसे ख़राब: %s %s" % (TRACK_NAMES[b], _m(tr[b].get("net")), TRACK_NAMES[w], _m(tr[w].get("net"))), 13, c["WHITE"], True),
                         self.t("हर तरीका अपने अलग $%s प्रति तरफ़ वॉलेट से चलता है, इसलिए इनका जोड़ नहीं दिखाते" % _f((st.get("settings") or {}).get("wallet_side"), 0), 11, c["MUTED"])], pad=8)

    def liq_line(self, d):
        c = self.c
        lp = d.get("liq_pct")
        if not d.get("liq"):
            return self.t("liquidation: नहीं (वॉलेट काफ़ी)", 13, c["MUTED"])
        if lp is not None and lp > 100:
            return self.t("liquidation: बहुत दूर (>100%%) • %s" % _px(d.get("liq")), 13, c["MUTED"])
        red = lp is not None and lp < 10
        return self.t("liquidation %s • %s%% दूर%s" % (_px(d.get("liq")), _f(lp, 1), " • उससे पहले %s पर कटेगा" % _px(d["pull"]) if d.get("pull") else ""), 13, c["GOLD"] if red else c["MUTED"], red)

    def trade_line(self, x, tag=False):
        c = self.c
        who = (("ऑटो • " if x.get("track") == "filter_bot" else "हेज • ") if tag else "") + ("नया नियम • " if x.get("track") == "policy" else "")   # B638
        return self.t("%s • %s%s %s • %s • %s%s" % (time.strftime("%d %H:%M", time.gmtime((x.get("t") or 0) + 19800)), who, x.get("coin"), "L" if x.get("side") == "L" else "S",
                                                 WHY.get(x.get("why"), x.get("why")), _m(x.get("pnl")), " (गैप)" if x.get("gap") else ""), 12,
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
        mine = st.get("mine")
        hn = float(mine.get("net") or 0) + self.pol_net(st) if isinstance(mine, dict) else sum(float((tr.get(k) or {}).get("net") or 0) for k in HEDGE)
        on = lambda k: ft.border.all(2 if k else 1, c["GOLD"] if k else c["BORDER"])
        htitle = "आपका हेज बोट (हर कॉइन अपनी सेटिंग)" if isinstance(mine, dict) else "हेज बोट (5 ट्रैक)"
        hsub = [self.t("खुले %s • TP %s • स्टॉप %s • फ़ीस $%s • चालू कॉइन %s/5" % (mine.get("open", 0), mine.get("tp", 0), mine.get("stops", 0), _f(mine.get("fees")), mine.get("on", 0)),
                       12, c["MUTED"])] if isinstance(mine, dict) else []   # B713: the 5-method list stands once, in its own box
        pt = st.get("policy") or {}
        if isinstance(mine, dict) and (pt.get("on") or pt.get("cycles") or pt.get("open")):
            hsub.append(self.t("इसमें नया नियम: नेट %s • खुले %s • TP %s • स्टॉप %s • %s तरफ़ चालू" % (_m(self.pol_net(st)), pt.get("open", 0), pt.get("tp", 0), pt.get("stops", 0), pt.get("on", 0)), 12, c["MUTED"]))
        hedge = ft.Container(content=ft.Column([ft.Row([self.t(htitle, 14, c["GOLD"], True), self.t("नेट %s" % _m(hn), 16, g(hn), True)],
                                                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN)] + hsub, spacing=2),
                             bgcolor=c["PANEL"], border_radius=8, padding=8, border=on(view in HEDGE),
                             on_click=lambda e: self.pick_view(view if view in HEDGE else (st.get("main_track") if st.get("main_track") in HEDGE else HEDGE[0])))
        fb = tr.get("filter_bot") or {}
        fn = float(fb.get("net") or 0)
        done = (fb.get("tp") or 0) + (fb.get("stops") or 0)
        win = ("%d%%" % round(100.0 * (fb.get("tp") or 0) / done)) if done else "—"
        fbox = ft.Container(content=ft.Column([ft.Row([self.t("ऑटो बोट (4 वर्ग फ़िल्टर)", 14, c["GOLD"], True), self.t("नेट %s" % _m(fn), 16, g(fn), True)],
                                                      alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                               self.t("खुले %s • लक्ष्य या ट्रेल %s • स्टॉप या वर्ग उलटे %s • जीत %s • फ़ीस $%s • गिरावट %s" % (fb.get("open", 0), fb.get("tp", 0), fb.get("stops", 0), win,
                                                                                                      _f(fb.get("fees")), _m(fb.get("maxdd"))), 12, c["MUTED"])], spacing=2),
                            bgcolor=c["PANEL"], border_radius=8, padding=8, border=on(view == "filter_bot"), on_click=lambda e: self.pick_view("filter_bot"))
        tot = hn + fn
        total = self.box([ft.Row([self.t("कुल क्रिप्टो (paper)", 14, c["GOLD"], True), self.t("नेट %s" % _m(tot), 18, g(tot), True)],
                                 alignment=ft.MainAxisAlignment.SPACE_BETWEEN), self.t("हेज %s • ऑटो बोट %s" % (_m(hn), _m(fn)), 12, c["MUTED"])], pad=8)
        return ft.Column([hedge, fbox, total], spacing=6)

    def no_oi_line(self, st):
        """B713: the auto bot needs all 4 groups; while the OI vote never comes it cannot trade, so the page says that instead of only "waiting".
        B714: the vote comes now, an hour after each start of the crypto engine; until then the page says how long it still takes."""
        au = [x["auto"] for x in st.get("coins") or [] if isinstance(x.get("auto"), dict)]
        if au:
            left = 60 - max(int(a.get("min") or 0) for a in au)
            return [self.box([self.t("OI का 1 घंटे का इतिहास बन रहा है: करीब %d मिनट बाद ऑटो बोट सौदा ले सकेगा" % left, 12, self.c["GOLD"], True)], pad=8)] if left > 0 else []
        sh = st.get("shadow") or {}
        if not sh or (sh.get("OI") or {}).get("n"):
            return []
        return [self.box([self.t("नया सौदा क्यों नहीं: चारों वर्ग एक तरफ़ चाहिए, पर OI का वोट अब तक एक बार भी नहीं आया", 12, self.c["GOLD"], True)], pad=8)]

    def f3_line(self, st):
        """B681: the auto bot's record-only twin that opens when 3 of 4 groups agree (own book; not in any total)"""
        f = st.get("filter3") or {}
        if not f:
            return self.t("रिकॉर्ड (4 में से 3 वर्ग): सर्वर अपडेट के बाद", 12, self.c["MUTED"])
        since = time.strftime("%d %b %H:%M", time.gmtime((f.get("since") or 0) + 19800)) if f.get("since") else "—"
        n = float(f.get("net") or 0)
        old = self.box([self.t("रिकॉर्ड • 4 में से 3 वर्ग एक तरफ़ हों तो (असली ऑटो बोट 4 में से 4 पर ही चलता है)", 13, self.c["GOLD"], True),
                         self.t("%s से: नेट %s • सौदे %s • TP %s • स्टॉप %s • खुले %s • फ़ीस $%s • funding %s • किसी कुल में नहीं जुड़ता" % (
                             since, _m(n), f.get("cycles", 0), f.get("tp", 0), f.get("stops", 0), f.get("open", 0), _f(f.get("fees")), _m(f.get("fund"))),
                                12, self.c["GREEN"] if n >= 0 else self.c["RED"])], pad=8)
        return self.ft.Column([old, self.lines_box(st)], spacing=4)

    def lines_box(self, st):
        """B690 (owner 25 Dec "दोनों शुरू करो"): two paper lines beside the auto bot - 3 of 4, no early trail, target 2x / 3x the stop;
        own books, in no total"""
        ln = st.get("fb_lines") or {}
        if not ln:
            return self.t("नई paper लाइनें (लक्ष्य 2 गुना / 3 गुना): सर्वर अपडेट के बाद", 12, self.c["MUTED"])
        since = next((v.get("since") for v in ln.values() if v.get("since")), None)
        rows = [self.t("नई paper लाइनें • 4 में से 3 वर्ग, बिना trail%s • किसी कुल में नहीं" % (
            time.strftime(" • %d %b %H:%M से", time.gmtime(since + 19800)) if since else ""), 12, self.c["GOLD"], True)]
        for k, name in (("f3_rr2", "लक्ष्य 2 गुना"), ("f3_rr3", "लक्ष्य 3 गुना")):
            v = ln.get(k) or {}
            n = float(v.get("net") or 0)
            rows.append(self.t("%s: नेट %s • सौदे %s • TP %s • स्टॉप %s • खुले %s • फ़ीस $%s" % (
                name, _m(n), v.get("cycles", 0), v.get("tp", 0), v.get("stops", 0), v.get("open", 0), _f(v.get("fees"))), 12,
                self.c["GREEN"] if n > 0 else self.c["RED"] if n < 0 else self.c["MUTED"]))
        return self.box(rows, pad=6)

    def hedge_pnl(self, st, kind=None):
        """B638 (owner 20 Dec): the hedge page's own net P&L box on top, like the auto bot page.
        B681: on the hedge and the metal page the box counts only that page's coins."""
        ft, c, kind = self.ft, self.c, kind or self.kind
        if kind in ("hedge", "metal"):
            net = cyc = opn = 0
            fund = 0.0
            for r in st.get("coins") or []:
                for s_ in ("L", "S"):
                    d = (r.get("mine") or {}).get(s_) or {}
                    net += float(d.get("net") or 0)
                    cyc += int(d.get("cycles") or 0)
                    opn += 1 if d.get("open") else 0
                    fund += float(d.get("wallet") or 0) + (float(d.get("upnl") or 0) if d.get("open") else 0.0)
            pn, po = self.pol_net(st), int(self.pol_net(st, "open"))   # B713: the new rule's trades belong to this page's sum
            net, cyc, opn, fund = net + pn, cyc + int(self.pol_net(st, "cycles")), opn + po, fund + pn
            title = "सोना-चाँदी • paper • नेट" if kind == "metal" else "आपका हेज बोट (BTC, ETH, SOL) • नेट"
            rows = [ft.Row([self.t(title, 14, c["GOLD"], True), self.t(_m(net), 18, c["GREEN"] if net >= 0 else c["RED"], True)],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    self.t("फ़ंड $%s • खुले %s • बंद सौदे %s • ऊपर के कुल में सब कॉइन" % (_f(fund, 0), opn, cyc), 12, c["MUTED"])]
            if po or pn:
                rows.append(self.t("इसमें नया नियम: नेट %s • खुले %s" % (_m(pn), po), 12, c["MUTED"]))
            if kind == "metal":
                gp = [self.pol_cfg("GOLD", s_) for s_ in ("L", "S")]
                gl = [self.ccfg(st, "GOLD", "mine", s_) or {} for s_ in ("L", "S")]
                if all(p.get("on") for p in gp):
                    nxt = "सोने का अगला सौदा नए नियम से: %sx, हर ऑर्डर $%s" % (gp[0].get("lev", "—"), _f(gp[0].get("size"), 0))
                else:
                    nxt = "सोने की अपनी सेटिंग: LONG %sx, रेंज %s%% • SHORT %sx, रेंज %s%%" % (gl[0].get("lev", "—"), _f(gl[0].get("stop_pct"), 0), gl[1].get("lev", "—"), _f(gl[1].get("stop_pct"), 0))
                rows.append(self.t("धीमी चाल: सोना आम दिन ~1.6% चलता है, SOL ~5.3% • " + nxt, 12, c["WHITE"]))
                rows.append(self.t("चाँदी: Delta पर 9 Dec से ही भाव, परख के लिए डेटा कम • सेटिंग जैसी थी", 12, c["MUTED"]))
            return self.box(rows, pad=8)
        m = st.get("mine") or {}
        n = float(m.get("net") or 0)
        return self.box([ft.Row([self.t("आपका हेज बोट • नेट", 14, c["GOLD"], True), self.t(_m(n), 18, c["GREEN"] if n >= 0 else c["RED"], True)],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                         self.t("फ़ंड $%s • खुले %s • TP %s • स्टॉप %s • liq %s • फ़ीस $%s • funding %s" % (_f(m.get("equity"), 0), m.get("open", 0), m.get("tp", 0),
                                                                                          m.get("stops", 0), m.get("liq", 0), _f(m.get("fees")), _m(m.get("fund"))), 12, c["MUTED"])], pad=8)

    def pnl_box(self, st, view, chips=None):
        """B626: total profit/loss of the chosen track on top (closed + running). B628: bigger, track picker inside, per-coin lines moved to the coin rows."""
        ft, c = self.ft, self.c
        tc, tu = 0.0, 0.0
        for r in st.get("coins") or []:
            sides = self.sides_of(r, view)
            up = sum(float((sides.get(x) or {}).get("upnl") or 0) for x in ("L", "S"))
            nt = sum(float((sides.get(x) or {}).get("net", (sides.get(x) or {}).get("pnl")) or 0) for x in ("L", "S"))
            tc, tu = tc + nt - up, tu + up   # closed = true net minus the running part
        tv = (st.get("tracks") or {}).get(view) or {}
        net = tc + tu
        top = ft.Row([self.t("कुल लाभ-हानि • " + TRACK_NAMES.get(view, view), 14, c["GOLD"], True),
                      self.t("नेट %s" % _m(net), 18, c["GREEN"] if net >= 0 else c["RED"], True)], wrap=True, spacing=8,
                     alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        sub = self.t("बंद %s + चल रहे %s • फ़ीस $%s, funding %s और फिसलन $%s नेट में कट चुके" % (
            _m(tc), _m(tu), _f(tv.get("fees")), _m(tv.get("fund")), _f(tv.get("slip"), 3)), 12, c["MUTED"])
        dd = self.t("अब तक सबसे बड़ी गिरावट %s (सबसे अच्छे नेट %s से)" % (_m(tv.get("maxdd")), _m(tv.get("peak"))), 12, c["RED"] if (tv.get("maxdd") or 0) < 0 else c["MUTED"])
        return self.box([top, sub, dd] + ([self.t("ट्रैक चुनें (★ = सेटिंग वाला)", 12, c["MUTED"]), chips] if chips is not None else []), pad=8)

    def ladder_lines(self, d, liq_first=False, stop=0):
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
            out.append(self.t("%s%%: %s • चाहिए $%s (%s औसत) • वॉलेट $%s %s" % (k, _px(mk.get(k)), _f(need, 0), d.get("fills" + k, "—"), _f(w, 0), "काफ़ी" if ok else "कम")
                              + (" • पर liq पहले" if ok and liq_first and float(k) >= stop - 0.01 else ""),   # B663: "enough" was green while the box above said liquidation comes first
                              12, c["GOLD"] if (ok and liq_first and float(k) >= stop - 0.01) else (c["MUTED"] if ok else c["RED"])))
        return out

    # ---------- actions
    def pick_view(self, k):
        self.cache["view"] = k
        try:   # B636: the server now sends only the track on screen - fetch the new one at once
            self.page.run_task(self.refresh)
        except Exception:
            pass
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

    # ---------- B637: one coin's own bot
    def coin_bot_box(self, r, view, st):
        """B637: one coin's own bot. B638 (owner 20 Dec): the hedge bot has LONG and SHORT settings and run/stop of their own."""
        ft, c = self.ft, self.c
        coin = r["coin"]
        hedge = view == "mine"
        cf = self.ccfg(st, coin, view)
        if not cf:
            return self.t("इस कॉइन की अपनी सेटिंग सर्वर अपडेट के बाद दिखेगी", 12, c["MUTED"])
        key = (view, coin)
        sig = repr(cf)
        form = self.forms.get(key)
        fld = lambda lbl, val: ft.TextField(label=lbl, value=",".join(str(x) for x in val) if isinstance(val, list) else str(val), dense=True, text_size=13,
                                            content_padding=ft.padding.only(left=6, right=6, top=10, bottom=6), border_color=c["BORDER"], color=c["WHITE"],
                                            bgcolor=c["PANEL2"], col={"xs": 4})
        grid = lambda ctrls: ft.ResponsiveRow(ctrls, spacing=4, run_spacing=16)   # B638: room for each floating caption (they ran into the row above)
        if form is None or form["sig"] != sig:   # built once; a 5 s repaint never touches what you are typing
            fields = {}
            parts = []
            if hedge:
                fields["track"] = ft.Dropdown(label="तरीका (दोनों तरफ़)", value=cf.get("track"), dense=True, text_size=13, col={"xs": 12},
                                              options=[ft.dropdown.Option(k, TRACK_NAMES[k]) for k in HEDGE])
                parts.append(ft.Container(content=grid([fields["track"]]), padding=ft.padding.only(top=8)))
                for sd, name, col in (("L", "LONG", c["CALL"]), ("S", "SHORT", c["PUT"])):
                    one = cf.get(sd) if isinstance(cf.get(sd), dict) else cf
                    fs = {k: fld(lbl, one.get(k, "")) for k, lbl in COIN_FIELDS}
                    fs["steps"].col = {"xs": 8}
                    fs["guard"] = ft.Checkbox(label="ट्रेंड गार्ड", value=bool(one.get("guard")), scale=0.9, col={"xs": 4})
                    fields[sd] = fs
                    chips = []
                    for x in RANGES:   # B660: green = safe at this leverage, red = liquidation before the stop
                        ok = not liq_kind(x, one)[0]
                        on = int(one.get("range") or 0) == x
                        chips.append(ft.Container(content=self.t("%d%%" % x, 13, c["BG"] if on else (c["GREEN"] if ok else c["RED"]), True),
                                                  bgcolor=(c["GREEN"] if ok else c["RED"]) if on else c["PANEL2"], border_radius=12,
                                                  border=ft.border.all(1, c["GREEN"] if ok else c["RED"]), padding=ft.padding.symmetric(horizontal=8, vertical=4),
                                                  on_click=lambda e, k=key, sd=sd, x=x: self.ask_range(k, sd, x)))
                    cap = ladder_cap(one)
                    capline = self.t("सारे %s औसत भरने पर इस तरफ़ $%s (करीब ₹%s) लगेंगे • %sx" % (one.get("max_avg", "—"), _f(cap, 0),
                                                                                            "{:,}".format(int(round((cap or 0) * INR, -2))), one.get("lev", "—")), 12, c["MUTED"])
                    parts.append(ft.Container(content=ft.Column([self.t("%s की सेटिंग" % name, 13, col, True),
                                                                 self.t("रेंज (स्टॉप %) • हरा = इस लीवरेज पर सुरक्षित, लाल = liq स्टॉप से पहले आ सकता है", 12, c["MUTED"]),
                                                                 ft.Row(chips, wrap=True, spacing=4, run_spacing=4), capline,
                                                                 grid(list(fs.values()))], spacing=8),
                                              padding=ft.padding.only(top=6)))
                fields["day_loss"] = fld("रोज़ घाटा-सीमा $ (दोनों तरफ़, 0 = नहीं)", cf.get("day_loss", 40))
                fields["day_loss"].col = {"xs": 12}
                parts.append(ft.Container(content=grid([fields["day_loss"]]), padding=ft.padding.only(top=8)))
            else:
                fields = {k: fld(lbl, cf.get(k, "")) for k, lbl in FB_FIELDS}
                parts.append(ft.Container(content=grid(list(fields.values())), padding=ft.padding.only(top=8)))
            save = ft.ElevatedButton("%s की सेटिंग सहेजें" % coin, icon=ft.Icons.SAVE, bgcolor=c["GREEN"], color=c["BG"], height=36,
                                     on_click=lambda e, k=key: self.ask_coin_save(k))
            form = {"sig": sig, "fields": fields, "ctl": ft.Column(parts + [save], spacing=6),
                    "start": {k: ({a: w.value for a, w in v.items()} if isinstance(v, dict) else v.value) for k, v in fields.items()}}
            self.forms[key] = form
        if hedge:
            runs = []
            for sd, name in (("L", "LONG"), ("S", "SHORT")):
                on = bool((cf.get(sd) or {}).get("on", True)) if isinstance(cf.get(sd), dict) else bool(cf.get("on", True))
                runs.append(ft.Container(content=ft.ElevatedButton("■ %s रोकें" % name if on else "▶ %s चालू" % name, bgcolor=c["RED"] if on else c["GREEN"],
                                                                   color=c["BG"], height=36, on_click=lambda e, k=key, v=not on, sd=sd: self.ask_coin_run(k, v, sd)), expand=1))
            run = ft.Row(runs, spacing=6)
            what = "%s का अपना हेज बोट • %s" % (coin, self.track_words(st, coin, cf))
            state = " / ".join("%s %s" % (n, "चालू" if (cf.get(sd) or {}).get("on", True) else "रुका") for sd, n in (("L", "LONG"), ("S", "SHORT")))
            scol = c["GREEN"] if cf.get("on", True) else c["RED"]
        else:
            on = bool(cf.get("on", True))
            run = ft.ElevatedButton("■ %s रोकें" % coin if on else "▶ %s चालू करें" % coin, bgcolor=c["RED"] if on else c["GREEN"], color=c["BG"], height=36,
                                    on_click=lambda e, k=key, v=not on: self.ask_coin_run(k, v))
            what, state, scol = "%s का ऑटो बोट" % coin, ("चालू" if on else "रुका"), (c["GREEN"] if on else c["RED"])
        return self.box([ft.Row([self.t(what, 14, c["GOLD"], True), self.t(state, 13, scol, True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
                         run, form["ctl"], self.t("बदलाव अगले ऑर्डर से लागू। लीवरेज सिर्फ़ नई पोज़िशन पर, खुली पोज़िशन अपना रखेगी।", 11, c["MUTED"])], pad=6)

    # ---------- B707 (owner 26 Dec "गोल्ड वाला भी"): gold's own section on top of the gold and silver page - RECORD ONLY
    def gold_box(self, st):
        """price, direction (200 hours), RSI (15 minutes), what it waits for, the open record trade, totals; closed trades and settings folded.
        The gold hedge, silver and the Demo gold rule are not part of it."""
        ft, c = self.ft, self.c
        g = st.get("gold_rule")
        head = ft.Row([self.t("गोल्ड • अपना सिस्टम", 16, c["GOLD"], True), self.t("सिर्फ़ रिकॉर्ड, पैसा नहीं", 12, c["MUTED"])], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)
        if not isinstance(g, dict):
            return self.box([head, self.t("सर्वर अपडेट के बाद दिखेगा", 12, c["MUTED"])], pad=8)
        cfg, tot, po = g.get("cfg") or {}, g.get("tot") or {}, g.get("pos")
        r = next((x for x in st.get("coins") or [] if x.get("coin") == "GOLD"), {})
        nx = g.get("next")
        rows = [head, ft.Row([self.price_text("GOLD_RULE", r.get("px"), r.get("px_age"), 20), self.t("24 घंटे %s%%" % _f(r.get("chg24")), 12, c["MUTED"]),
                              self.t("अगली जाँच %s" % (time.strftime("%H:%M", time.gmtime(nx + 19800)) if nx else "—"), 12, c["MUTED"])],
                             alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)]
        tile = lambda cap, val, sub, col: ft.Container(content=ft.Column([self.t(cap, 11, c["MUTED"]), self.t(val, 16, col, True), self.t(sub, 11, c["MUTED"])], spacing=0),
                                                       padding=5, border_radius=6, bgcolor=c["PANEL2"], expand=1)
        num = lambda x: "%g" % x if isinstance(x, (int, float)) else "—"
        up = g.get("dir") == "UP"
        dcol = c["CALL"] if up else c["PUT"]
        ready = bool(g.get("ready") and g.get("dir"))
        if not ready:
            rows.append(self.t("तैयार हो रहा है%s" % (" • " + str(g["err"]) if g.get("err") else ""), 13, c["MUTED"]))
        else:
            rows.append(ft.Row([tile("दिशा (200 घंटे)", "ऊपर" if up else "नीचे", "औसत " + _px(g.get("ema")), dcol),
                                tile("RSI (15 मिनट)", _f(g.get("rsi"), 1), "%s / %s" % (num(cfg.get("lo")), num(cfg.get("hi"))), c["WHITE"]),
                                tile("अभी मौका", "सिर्फ़ LONG" if up else "सिर्फ़ SHORT", "SHORT बंद" if up else "LONG बंद", dcol)], spacing=4))
        if po:
            long_ = po.get("side") == "L"
            pn = po.get("pnl")
            left = max(0, int((po.get("end") or 0) - (st.get("at") or 0)))
            two = lambda a, b, a2, b2: ft.Row([ft.Row([self.t(a, 12, c["MUTED"]), self.t(b, 13, c["WHITE"], True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, expand=1),
                                               ft.Row([self.t(a2, 12, c["MUTED"]), self.t(b2, 13, c["WHITE"], True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, expand=1)], spacing=14)
            rows.append(ft.Container(content=ft.Column([
                ft.Row([self.t("%s • रिकॉर्ड सौदा" % ("LONG" if long_ else "SHORT"), 14, c["CALL"] if long_ else c["PUT"], True),
                        self.t("%s (%s%%)" % (_m(pn), _f(po.get("net"))), 16, c["MUTED"] if pn is None else c["GREEN"] if pn >= 0 else c["RED"], True)],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                two("घुसा", _px(po.get("px")), "कब", _when(po.get("t"))), two("स्टॉप", _px(po.get("stop")), "टारगेट", _px(po.get("tgt"))),
                two("अभी", _px(r.get("px")), "समय बचा", "%d दिन %d घंटे" % (left // 86400, left % 86400 // 3600)),
                ft.Row([self.t("स्टॉप", 11, c["MUTED"]), ft.Container(content=ft.ProgressBar(value=self.gold_way(po, r.get("px")), color=c["GOLD"], bgcolor=c["BORDER"], height=6), expand=1),
                        self.t("टारगेट", 11, c["MUTED"])], spacing=6)], spacing=2),
                padding=6, border_radius=6, bgcolor=c["PANEL2"]))
        elif ready:
            rows.append(self.t(("इंतज़ार: " + str(g.get("wait_text") or "—")) if cfg.get("on") else "नियम बंद है, नया सौदा नहीं लिखा जाएगा", 13, c["WHITE"] if cfg.get("on") else c["RED"], True))
        if ready and g.get("err"):
            rows.append(self.t("आख़िरी जाँच में गड़बड़: %s • अपने-आप फिर कोशिश" % g["err"], 11, c["GOLD"]))
        n, net = int(tot.get("n") or 0), float(tot.get("net") or 0)
        rows.append(ft.Row([tile("सौदे", str(n), "TP %s • स्टॉप %s" % (tot.get("tp", 0), tot.get("stops", 0)), c["WHITE"]),
                            tile("जीते", "%d%%" % round(100.0 * (tot.get("win") or 0) / n) if n else "—", "%s सौदे" % (tot.get("win") or 0), c["WHITE"]),
                            tile("नेट", _m(net), "$%s के सौदे" % num(cfg.get("size")), c["GREEN"] if net > 0 else c["RED"] if net < 0 else c["WHITE"]),
                            tile("सबसे बुरा", _m(tot.get("worst")), "एक सौदा", c["WHITE"])], spacing=4))
        rows.append(self.t("रिकॉर्ड %s से • ख़र्च 0.14%% हर सौदे में कटा हुआ" % _when(g.get("since")), 11, c["MUTED"]))
        old = [self.t("%s %s %s → %s %s • %s %s" % (_when(x.get("t0")), "LONG" if x.get("side") == "L" else "SHORT", _px(x.get("px")), _when(x.get("t")), _px(x.get("exit")),
                                                   GR_WHY.get(x.get("why"), x.get("why")), _m(x.get("pnl"))), 12, c["GREEN"] if (x.get("pnl") or 0) > 0 else c["RED"]) for x in reversed(g.get("recent") or [])]
        rows.append(self.fold("gr_closed", self.t("बंद सौदे (%d)" % n, 13, c["GOLD"], True), old or [self.t("अभी कोई बंद सौदा नहीं", 12, c["MUTED"])]))
        rows.append(self.fold("gr_set", self.t("गोल्ड नियम की सेटिंग", 13, c["GOLD"], True), [self.gold_form(cfg)]))
        return ft.Container(content=ft.Column(rows, spacing=4), padding=8, border_radius=8, bgcolor=c["PANEL"], border=ft.border.all(1, c["GOLD"]))

    @staticmethod
    def gold_way(po, px):
        """0 = at the stop, 1 = at the target"""
        try:
            return max(0.0, min(1.0, (float(px) - po["stop"]) / (po["tgt"] - po["stop"])))
        except (TypeError, ValueError, KeyError, ZeroDivisionError):
            return 0.0

    def gold_form(self, cfg):
        ft, c = self.ft, self.c
        sig = repr(sorted(cfg.items()))
        form = self.forms.get("gold_rule")
        if form is not None and form["sig"] == sig:
            return form["ctl"]
        fs = {k: ft.TextField(label=lbl, value="%g" % cfg[k] if isinstance(cfg.get(k), (int, float)) else "", dense=True, text_size=13, border_color=c["BORDER"], color=c["WHITE"],
                              bgcolor=c["PANEL2"], content_padding=ft.padding.only(left=6, right=6, top=10, bottom=6), col={"xs": 4}) for k, lbl in GR_FIELDS}
        on = bool(cfg.get("on"))
        btns = ft.Row([ft.Container(content=ft.ElevatedButton("सहेजें", icon=ft.Icons.SAVE, bgcolor=c["GREEN"], color=c["BG"], height=36, on_click=lambda e: self.ask_gold_save()), expand=1),
                       ft.Container(content=ft.ElevatedButton("■ नियम रोकें" if on else "▶ नियम चालू", bgcolor=c["RED"] if on else c["GREEN"], color=c["BG"], height=36,
                                                              on_click=lambda e, v=not on: self.ask_gold_switch(v)), expand=1)], spacing=6)
        ctl = ft.Column([ft.ResponsiveRow(list(fs.values()), spacing=4, run_spacing=16),
                         self.t("दिशा 200 घंटे के औसत से, सौदा ज़्यादा से ज़्यादा 5 दिन, ख़र्च 0.14%। सौदे का $ सिर्फ़ हिसाब दिखाने को है, % वही रहता है। बदलाव अगले सौदे से; खुला सौदा अपना स्टॉप और टारगेट रखता है।", 11, c["MUTED"]), btns], spacing=6)
        self.forms["gold_rule"] = {"sig": sig, "fields": fs, "ctl": ctl}
        return ctl

    def ask_gold_switch(self, value):
        self.confirm("गोल्ड का रिकॉर्ड नियम चालू करें? सिर्फ़ रिकॉर्ड, कोई ऑर्डर नहीं।" if value else "गोल्ड का रिकॉर्ड नियम रोकें? खुला सौदा पूरा होगा, नया नहीं लिखा जाएगा।",
                     lambda: self.page.run_task(self.patch_many, [("gold_rule.on", bool(value))], "गोल्ड नियम"))

    def ask_gold_save(self):
        form, cfg = self.forms.get("gold_rule"), ((self.state or {}).get("gold_rule") or {}).get("cfg") or {}
        if not form:
            return
        pairs = []
        for k, w in form["fields"].items():
            v = str(w.value or "").strip()
            try:
                x = float(v)
            except ValueError:
                self.snack("%s में अंक लिखें" % dict(GR_FIELDS)[k])
                return
            if x != cfg.get(k):
                pairs.append(("gold_rule." + k, x))
        if not pairs:
            self.snack("कुछ नहीं बदला")
            return
        self.confirm("गोल्ड नियम में %d बदलाव सहेजें? अगले सौदे से लागू। पुराना रिकॉर्ड वैसा ही रहेगा।" % len(pairs), lambda: self.page.run_task(self.patch_many, pairs, "गोल्ड नियम"))

    # ---------- B708 (owner 26 Dec "हाँ, पेपर पर बनाओ"): "शनिवार-रविवार" - a hand tool on the hedge page, PAPER ONLY, its own book and total
    def wk_chip(self, text, on, fn, col=None):
        ft, c = self.ft, self.c
        return ft.Container(content=self.t(text, 13, c["BG"] if on else c["WHITE"], True), bgcolor=(col or c["GOLD"]) if on else c["PANEL2"], padding=ft.padding.symmetric(horizontal=9, vertical=5),
                            border_radius=6, border=ft.border.all(1, (col or c["GOLD"]) if on else c["BORDER"]), on_click=lambda e: fn())

    def wk_pick(self, coin, sug):
        p = self.cache.setdefault("wk_pick", {}).setdefault(coin, {})
        return {"m": p.get("m") or sug or "L", "t": p.get("t", 1.5), "s": p.get("s", 3.0), "z": p.get("z", 100.0)}

    def wk_set(self, coin, key, value):
        self.cache.setdefault("wk_pick", {}).setdefault(coin, {})[key] = value
        self.paint()
        try:
            self.control.update()
        except Exception:
            pass

    def weekend_box(self, st):
        ft, c = self.ft, self.c
        w = st.get("weekend")
        on = bool(isinstance(w, dict) and w.get("on"))
        head = ft.Row([self.t("शनिवार-रविवार", 16, c["GOLD"], True), self.t("स्विच: " + ("चालू" if on else "बंद"), 13, c["GREEN"] if on else c["MUTED"], True)],
                      alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        if not isinstance(w, dict):
            return self.box([head, self.t("सर्वर अपडेट के बाद दिखेगा", 12, c["MUTED"])], pad=8)
        hm = lambda x: _when(x) if x else "—"
        rows = [head, self.t("काग़ज़ी, अपनी अलग किताब • हेज बोट, Demo और रोज़ की सीमा से अलग", 11, c["MUTED"]),
                self.t(("खिड़की खुली • रविवार 23:55 पर जो खुला है, अपने-आप बंद" if w.get("inside") else "खिड़की %s को खुलेगी (सोमवार 00:00 तक)" % hm(w.get("start"))), 13, c["WHITE"], True),
                self.t("परख में शनिवार सुबह 09:00 पर घुसना सबसे ठीक रहा • कुछ सौदे लक्ष्य या स्टॉप से पहले रविवार रात बंद हुए, इसलिए नीचे का % कम दिखता है", 11, c["MUTED"]),
                ft.Row([ft.ElevatedButton("बंद करें" if on else "चालू करें", bgcolor=c["RED"] if on else c["GREEN"], color=c["BG"], height=34,
                                          on_click=lambda e, v=not on: self.ask_wk_switch(v))])]
        if w.get("last", {}).get("text") and not w["last"].get("ok"):
            rows.append(self.t("आख़िरी दबाव %s: %s" % (hm(w["last"].get("t")), w["last"]["text"]), 12, c["RED"]))
        for coin in WK_COINS_P:
            rows.append(self.wk_card(coin, (w.get("coins") or {}).get(coin) or {}, on, w))
        hand = [p for p in w.get("pos") or [] if p.get("kind") == "hand"]
        rows.append(self.t("खुले सौदे (%d)" % len(hand), 14, c["GOLD"], True))
        for p in hand:
            long_ = p.get("side") == "L"
            pn = p.get("pnl")
            rows.append(ft.Container(content=ft.Column([
                ft.Row([self.t("%s %s $%g @ %s" % (p.get("coin"), "LONG" if long_ else "SHORT", p.get("size") or 0, _px(p.get("px"))), 13, c["CALL"] if long_ else c["PUT"], True),
                        self.t("अभी %s" % _m(pn), 14, c["MUTED"] if pn is None else c["GREEN"] if pn >= 0 else c["RED"], True)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
                ft.Row([self.t("लक्ष्य %s • स्टॉप %s • %s से" % (_px(p.get("tgt")), _px(p.get("stop")), _when(p.get("t"))), 12, c["MUTED"]),
                        ft.ElevatedButton("अभी काटें", bgcolor=c["RED"], color=c["BG"], height=32, on_click=lambda e, q=p: self.ask_wk_cut(q))],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)], spacing=2), padding=6, border_radius=6, bgcolor=c["PANEL2"]))
        if not hand:
            rows.append(self.t("कोई खुला सौदा नहीं", 12, c["MUTED"]))
        tot, th = w.get("tot") or {}, w.get("this") or {}
        net = float(tot.get("net") or 0)
        rows.append(ft.Container(content=ft.Column([
            self.t("शनिवार-रविवार का अपना कुल (हेज बोट से अलग)", 12, c["MUTED"]),
            self.t("इस वीकेंड %s बंद • %s खुला • अब तक %s (%s वीकेंड, %s सौदे, जीते %s)" % (_m(th.get("closed")), _m(th.get("open")), _m(net), tot.get("wks", 0), tot.get("n", 0), tot.get("win", 0)),
                   14, c["GREEN"] if net > 0 else c["RED"] if net < 0 else c["WHITE"], True),
            self.t("लक्ष्य %s • स्टॉप %s • रविवार रात बंद %s%s" % (tot.get("tp", 0), tot.get("stops", 0), tot.get("sun", 0), " (देर से %s)" % tot["late"] if tot.get("late") else ""), 11, c["MUTED"])],
            spacing=1), padding=6, border_radius=6, bgcolor=c["PANEL2"]))
        ru = w.get("rule") or {}
        rpos = [p for p in w.get("pos") or [] if p.get("kind") == "rule"]
        rl = [self.t("सिर्फ़ रिकॉर्ड: शनिवार 09:00, 200 घंटे की दिशा, लक्ष्य 1.5%, स्टॉप 3%, $100। कोई सौदा नहीं, बस हिसाब, ताकि 6-8 वीकेंड में पता चले।", 11, c["MUTED"])]
        rl += [self.t("खुला: %s %s @ %s • अभी %s" % (p.get("coin"), "LONG" if p.get("side") == "L" else "SHORT", _px(p.get("px")), _m(p.get("pnl"))), 12, c["WHITE"]) for p in rpos]
        rl += [self.t("%s %s %s → %s • %s" % (_when(x.get("t0")), x.get("coin"), "LONG" if x.get("side") == "L" else "SHORT", WK_WHY.get(x.get("why"), x.get("why")), _m(x.get("pnl"))), 12,
                      c["GREEN"] if (x.get("pnl") or 0) > 0 else c["RED"]) for x in reversed(ru.get("recent") or [])]
        rows.append(self.fold("wk_rule", self.t("नियम की रिकॉर्ड लाइन: खुले %d • बंद %s • नेट %s • छूटे %s" % (len(rpos), ru.get("n", 0), _m(ru.get("net")), ru.get("miss", 0)), 13, c["GOLD"], True), rl))
        old = [self.t("%s %s %s %s → %s • %s%s" % (_when(x.get("t0")), x.get("coin"), "LONG" if x.get("side") == "L" else "SHORT", _px(x.get("px")), WK_WHY.get(x.get("why"), x.get("why")),
                                               _m(x.get("pnl")), " (देर से)" if x.get("late") else ""), 12, c["GREEN"] if (x.get("pnl") or 0) > 0 else c["RED"]) for x in reversed(w.get("recent") or [])]
        rows.append(self.fold("wk_closed", self.t("बंद सौदे (%d)" % int(tot.get("n") or 0), 13, c["GOLD"], True), old or [self.t("अभी कोई बंद सौदा नहीं", 12, c["MUTED"])]))
        if w.get("err"):
            rows.append(self.t("गड़बड़: %s • अपने-आप फिर कोशिश" % w["err"], 11, c["GOLD"]))
        return ft.Container(content=ft.Column(rows, spacing=4), padding=8, border_radius=8, bgcolor=c["PANEL"], border=ft.border.all(1, c["GOLD"]))

    def wk_card(self, coin, v, on, w):
        ft, c = self.ft, self.c
        sug = v.get("sug")
        pk = self.wk_pick(coin, sug)
        mode, tgt, stop, size = pk["m"], pk["t"], pk["s"], pk["z"]
        win, loss, need = wk_money(tgt, stop, size)
        top = ft.Row([self.t(coin, 15, c["WHITE"], True), self.t(_px(v.get("px")), 14, c.get("LIVE", "#7FD1FF"), True),
                      self.t(("200 घंटे की औसत %s: भाव %s, सुझाव %s" % (_px(v.get("ma")), "ऊपर" if sug == "L" else "नीचे", "LONG" if sug == "L" else "SHORT")) if sug else "200 घंटे की औसत अभी नहीं", 12, c["MUTED"])],
                     spacing=8, wrap=True)
        modes = ft.Row([self.wk_chip(lbl, mode == m, lambda m=m: self.wk_set(coin, "m", m), c["CALL"] if m == "L" else c["PUT"] if m == "S" else None) for m, lbl in (("H", "हेज"), ("L", "LONG"), ("S", "SHORT"))]
                       + ([self.t("परख में हेज दोनों साल घाटे में", 11, c["RED"])] if mode == "H" else []), spacing=5, wrap=True)
        nums = ft.Row([self.t("लक्ष्य", 12, c["MUTED"])] + [self.wk_chip("%g%%" % x, tgt == x, lambda x=x: self.wk_set(coin, "t", x)) for x in (1.0, 1.5)]
                      + [self.t("स्टॉप", 12, c["MUTED"])] + [self.wk_chip("%g%%" % x, stop == x, lambda x=x: self.wk_set(coin, "s", x)) for x in (2.0, 2.5, 3.0)], spacing=5, wrap=True)
        sizes = ft.Row([self.t("हर ऑर्डर", 12, c["MUTED"])] + [self.wk_chip("$%g" % x, size == x, lambda x=x: self.wk_set(coin, "z", x)) for x in (50.0, 100.0, 200.0, 500.0)], spacing=5, wrap=True)
        seen = ("परख में आया %s (शनिवार 09:00, 200 घंटे की दिशा)" % WK_SEEN[coin]) if (tgt, stop) == (1.5, 3.0) and mode == sug else "इस चुनाव पर लक्ष्य कितनी बार आया, परख में नहीं देखा"
        lines = [self.t("लक्ष्य पर %s • स्टॉप पर %s (fees कटकर)%s" % (_m(win), _m(-loss), " • दोनों तरफ़" if mode == "H" else ""), 13, c["WHITE"], True),
                 self.t("बराबरी को लक्ष्य %d%% बार आना चाहिए • %s" % (need, seen), 11, c["MUTED"])]
        go = ft.Row([ft.ElevatedButton("खोलें", bgcolor=c["GREEN"] if on and w.get("inside") else c["PANEL2"], color=c["BG"] if on and w.get("inside") else c["MUTED"], height=34,
                                       on_click=lambda e: self.ask_wk_open(coin, mode, tgt, stop, size, w))], alignment=ft.MainAxisAlignment.END)
        return ft.Container(content=ft.Column([top, modes, nums, sizes] + lines + [go], spacing=3), padding=6, border_radius=6, bgcolor=c["PANEL2"], border=ft.border.all(1, c["BORDER"]))

    def ask_wk_switch(self, value):
        self.confirm("शनिवार-रविवार का स्विच चालू करें? सिर्फ़ काग़ज़, अपनी अलग किताब, कोई असली ऑर्डर नहीं।" if value else
                     "शनिवार-रविवार का स्विच बंद करें? खुले सौदे अपने लक्ष्य, स्टॉप या रविवार 23:55 तक चलेंगे; नया नहीं खुलेगा।",
                     lambda: self.page.run_task(self.patch_many, [("weekend.on", bool(value))], "शनिवार-रविवार स्विच"))

    def ask_wk_open(self, coin, mode, tgt, stop, size, w):
        if not w.get("on"):
            self.snack('पहले ऊपर "चालू करें" दबाएँ')
            return
        if not w.get("inside"):
            self.snack("खिड़की %s को खुलेगी" % _when(w.get("start")))
            return
        win, loss, _n = wk_money(tgt, stop, size)
        name = {"H": "हेज (LONG और SHORT दोनों)", "L": "LONG", "S": "SHORT"}[mode]
        key = "%x" % time.time_ns()   # the same press sent twice opens once (the server keeps this key)
        text = "%s %s $%g काग़ज़ पर खोलें?\nलक्ष्य %g%% पर %s • स्टॉप %g%% पर %s%s\nरविवार 23:55 तक न लक्ष्य न स्टॉप, तो उसी भाव पर बंद।" % (
            coin, name, size, tgt, _m(win), stop, _m(-loss), " (हर तरफ़)" if mode == "H" else "")
        if mode == "H":
            text += "\nपरख में हेज जोड़ी दोनों साल घाटे में रही।"
        self.confirm(text, lambda: self.page.run_task(self.send_wk, coin, mode, "open:%g:%g:%g:%s" % (tgt, stop, size, key)))

    def ask_wk_cut(self, p):
        self.confirm("%s %s अभी हाथ से काटें? अभी %s पक्का होगा (काग़ज़)।" % (p.get("coin"), "LONG" if p.get("side") == "L" else "SHORT", _m(p.get("pnl"))),
                     lambda: self.page.run_task(self.send_wk, p.get("coin"), p.get("side"), "cut"))

    async def send_wk(self, coin, side, what):
        try:
            out = await asyncio.to_thread(self.gw.crypto_wk_cmd, coin, side, what)
            self.snack("भेजा • 10 सेकंड में दिखेगा" if out.get("ok") else "नहीं हुआ: %s" % (out.get("detail") or out.get("reason") or "—"))
        except Exception as exc:
            self.log_error("crypto_wk_cmd", exc)
            self.snack("नहीं हुआ: " + type(exc).__name__)

    def policy_box(self, r, st):
        """B704 (owner 26 Dec "पूरे क्रिप्टो का एक ही पॉलिसी"): the new hedge rule for this coin - each side's switch (starts OFF), the
        3 main numbers, one line on what happens next, Hold / end Hold / cut / averages again, and its own settings folded away."""
        ft, c = self.ft, self.c
        coin = r["coin"]
        pol = ((st.get("settings") or {}).get("policy") or {}).get(coin)
        if not isinstance(pol, dict):
            return self.t("नया नियम सर्वर अपडेट के बाद दिखेगा", 12, c["MUTED"])
        view = r.get("policy") or {}
        body = [self.t("नया नियम (सभी कॉइन की एक नीति) • %s" % coin, 14, c["GOLD"], True),
                self.t("चलते सौदे पुराने नियम पर पूरे होंगे; नया नियम हर तरफ़ के अगले सौदे से • काग़ज़ी", 11, c["MUTED"])]
        for sd, name, col in (("L", "LONG", c["CALL"]), ("S", "SHORT", c["PUT"])):
            p = pol.get(sd) or {}
            v = view.get(sd) or {}
            on = bool(p.get("on"))
            sw = ft.ElevatedButton("■ बंद करें" if on else "▶ चालू करें", bgcolor=c["RED"] if on else c["GREEN"], color=c["BG"], height=32,
                                   on_click=lambda e, sd=sd, v2=not on: self.ask_pol_switch(coin, sd, v2))
            rows = [ft.Row([self.t("%s • %s" % (name, "चालू" if on else "बंद"), 13, col, True), sw], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)]
            if v.get("open"):
                up = v.get("upnl") or 0
                rows.append(self.t("औसत %s/%s • लक्ष्य %s%% (%s) • स्टॉप %s%% (%s)" % (v.get("n", 0), v.get("max", 0), _f(v.get("tgt_pct"), 1), _px(v.get("tp")),
                                                                             _f(v.get("stop_pct"), 0), _m(-abs(float(v.get("stop_loss") or 0)))), 13, c["WHITE"], True))
                rows.append(self.t("औसत भाव %s • P&L %s • liq %s" % (_px(v.get("avg")), _m(up), _px(v.get("liq"))), 12, c["GREEN"] if up >= 0 else c["RED"]))
                if v.get("pull"):   # B732
                    rows.append(self.t("पैसा कम: स्टॉप liq से पहले %s पर" % _px(v["pull"]), 12, c["RED"], True))
                if v.get("hold"):
                    rows.append(self.t("होल्ड पर %s दिन • औसत रुके • स्टॉप 65%%" % _f(v.get("days_hold"), 1), 12, c["GOLD"], True))
                elif v.get("frozen"):
                    rows.append(self.t("⚠ चेतावनी: 10%% उल्टा और 7 दिन का दायरा टूटा, औसत रुके", 12, c["GOLD"], True))
                btn = lambda txt, what, colr: ft.Container(content=ft.ElevatedButton(txt, bgcolor=colr, color=c["BG"], height=32,
                                                                                     on_click=lambda e, sd=sd, w=what: self.ask_pol(coin, sd, w)), expand=1)
                acts = [btn("होल्ड हटाएँ", "end_hold", c["GREEN"])] if v.get("hold") else [btn("होल्ड (65%)", "hold", c["GOLD"])]
                if v.get("frozen") and not v.get("hold"):
                    acts.append(btn("औसत फिर चालू", "resume", c["GREEN"]))
                acts.append(btn("हाथ से काटें", "cut", c["RED"]))
                rows.append(ft.Row(acts, spacing=4))
            else:
                rows.append(self.t("खाली • कुल %s • TP %s • स्टॉप %s" % (_m(v.get("pnl")), v.get("tp_n", 0), v.get("stops", 0)), 12, c["MUTED"]))
            if v.get("line"):   # B731 (owner's page 31 Dec, GOLD LONG): while the old rule's trade runs on this side, nothing opens on the next move
                wait = on and not v.get("open") and ((r.get("mine") or {}).get(sd) or {}).get("open")
                rows.append(self.t("पुराने नियम का सौदा चल रहा है, उसके कटने के बाद अगला सौदा इस नियम से खुलेगा" if wait else v["line"], 12, c["MUTED"]))
            lv = pol_levels(p)
            rows.append(self.t("%d औसत • हर ऑर्डर $%s • %sx • स्टॉप %s%% • चेतावनी %s • सारे भरने पर करीब $%s" % (
                len(lv), _f(p.get("size"), 0), p.get("lev", "—"), _f(p.get("stop"), 0), "चालू" if p.get("warn") else "बंद", _f(v.get("full_need"), 0)), 11, c["MUTED"]))
            body.append(ft.Container(content=ft.Column(rows, spacing=2), padding=6, border_radius=6, bgcolor=c["PANEL2"]))
        body.append(self.fold("pol_" + coin, self.t("नए नियम की सेटिंग और हर औसत की तालिका", 13, c["GOLD"], True), [self.pol_form(coin, pol)]))
        return ft.Container(content=ft.Column(body, spacing=4), padding=6, border_radius=8, border=ft.border.all(1, c["GOLD"]))

    def pol_form(self, coin, pol):
        ft, c = self.ft, self.c
        key = ("pol", coin)
        sig = repr(pol)
        form = self.forms.get(key)
        if form is not None and form["sig"] == sig:
            return form["ctl"]
        fld = lambda lbl, val, w=4: ft.TextField(label=lbl, value=",".join(str(x) for x in val) if isinstance(val, list) else str(val), dense=True, text_size=13,
                                                 content_padding=ft.padding.only(left=6, right=6, top=10, bottom=6), border_color=c["BORDER"], color=c["WHITE"],
                                                 bgcolor=c["PANEL2"], col={"xs": w})
        fields, parts = {}, []
        for sd, name, col in (("L", "LONG", c["CALL"]), ("S", "SHORT", c["PUT"])):
            p = pol.get(sd) or {}
            fs = {k: fld(lbl, p.get(k, ""), 12 if k in ("first4", "tp") else 4) for k, lbl in POL_FIELDS}
            fs["warn"] = ft.Checkbox(label="चेतावनी पर औसत रोकें", value=bool(p.get("warn")), scale=0.9, col={"xs": 6})
            fs["near_on"] = ft.Checkbox(label="लक्ष्य के पास लौटे तो बुक", value=bool(p.get("near_on")), scale=0.9, col={"xs": 6})
            fields[sd] = fs
            lv = pol_levels(p)
            table = [self.t("औसत  |  उल्टा %  |  लक्ष्य %", 12, c["GOLD"], True)]
            table += [self.t("%2d  |  %s%%  |  %s%%" % (i + 1, _f(x, 2), _f(pol_tgt(p, i + 1), 1)), 12, c["MUTED"]) for i, x in enumerate(lv)]
            parts.append(ft.Container(content=ft.Column([self.t("%s की सेटिंग" % name, 13, col, True), ft.ResponsiveRow(list(fs.values()), spacing=4, run_spacing=16),
                                                         self.t("लक्ष्य के पास बुक: 2 साल की जाँच में फ़ायदा नहीं दिखा, इसलिए बंद रखें", 11, c["MUTED"]),
                                                         ft.Column(table, spacing=0)], spacing=6), padding=ft.padding.only(top=6)))
        save = ft.ElevatedButton("%s के नए नियम की सेटिंग सहेजें" % coin, icon=ft.Icons.SAVE, bgcolor=c["GREEN"], color=c["BG"], height=36,
                                 on_click=lambda e: self.ask_pol_save(coin))
        form = {"sig": sig, "fields": fields, "ctl": ft.Column(parts + [save], spacing=6)}
        self.forms[key] = form
        return form["ctl"]

    def ask_pol_switch(self, coin, sd, value):
        name = "LONG" if sd == "L" else "SHORT"
        text = ("%s %s पर नया नियम चालू करें? चलता सौदा पुराने नियम पर पूरा होगा, उसके बाद का सौदा नए नियम से। काग़ज़ी, असली पैसा नहीं।" % (coin, name)) if value \
            else ("%s %s पर नया नियम बंद करें? खुला सौदा अपने नियम पर चलता रहेगा, नया नहीं खुलेगा।" % (coin, name))
        self.confirm(text, lambda: self.page.run_task(self.patch_many, [("policy.%s.%s.on" % (coin, sd), bool(value))], "%s %s" % (coin, name)))

    def ask_pol(self, coin, sd, what):
        name = "LONG" if sd == "L" else "SHORT"
        v = ((next((r for r in (self.state or {}).get("coins") or [] if r.get("coin") == coin), {}).get("policy") or {}).get(sd)) or {}
        if what == "hold":
            need, have = v.get("hold_need"), v.get("wallet")
            text = "%s %s होल्ड करें? औसत रुकेंगे और स्टॉप 65%% पर जाएगा।\nचाहिए $%s • है $%s" % (coin, name, _f(need, 0), _f(have, 0))
            try:
                short = float(need) - float(have)
            except (TypeError, ValueError):
                short = 0
            if short > 0:
                text += "\n\n⚠ कमी $%s: सर्वर होल्ड नहीं करेगा। पहले पैसा जोड़ें।" % _f(short, 0)
        elif what == "end_hold":
            text = "%s %s का होल्ड हटाएँ? स्टॉप वापस %s%% पर, और अगर भाव उससे आगे है तो सौदा अभी कट जाएगा।" % (coin, name, _f(((((self.state or {}).get("settings") or {}).get("policy") or {}).get(coin) or {}).get(sd, {}).get("stop"), 0))
        elif what == "resume":
            text = "%s %s के औसत फिर चालू करें? चेतावनी हटेगी।" % (coin, name)
        else:
            text = "%s %s का सौदा अभी हाथ से काटें? P&L %s पक्का होगा।" % (coin, name, _m(v.get("upnl")))
        self.confirm(text, lambda: self.page.run_task(self.send_pol, coin, sd, what))

    async def send_pol(self, coin, sd, what):
        try:
            out = await asyncio.to_thread(self.gw.crypto_pol_cmd, coin, sd, what)
            self.snack("भेजा • 10 सेकंड में दिखेगा" if out.get("ok") else "नहीं हुआ: %s" % (out.get("detail") or out.get("reason") or "—"))
        except Exception as exc:
            self.log_error("crypto_pol_cmd", exc)
            self.snack("नहीं हुआ: " + type(exc).__name__)

    def ask_pol_save(self, coin):
        form = self.forms.get(("pol", coin))
        pol = ((((self.state or {}).get("settings") or {}).get("policy") or {}).get(coin)) or {}
        if not form or not pol:
            return
        pairs = []
        for sd, fs in form["fields"].items():
            old = pol.get(sd) or {}
            for k, w in fs.items():
                v = w.value
                if k in ("first4", "tp"):
                    v = [x.strip() for x in str(v).split(",") if x.strip()]
                    same = [str(x) for x in v] == [str(x) for x in old.get(k) or []] or [_num_s(x) for x in v] == [_num_s(x) for x in old.get(k) or []]
                elif k in ("warn", "near_on"):
                    v = bool(v)
                    same = v == bool(old.get(k))
                else:
                    same = _num_s(v) == _num_s(old.get(k))
                if not same:
                    pairs.append(("policy.%s.%s.%s" % (coin, sd, k), v))
        if not pairs:
            self.snack("कुछ नहीं बदला")
            return
        self.confirm("%s के नए नियम में %d बदलाव सहेजें? चलते नए-नियम सौदे पर भी लागू (स्टॉप, लक्ष्य, औसत), और Demo भी यही अंक लेता है।" % (coin, len(pairs)), lambda: self.page.run_task(self.patch_many, pairs, coin))

    async def patch_many(self, pairs, what):
        """B704: send only what changed, one setting at a time; the server merges it into its own copy (no more lost saves)."""
        out = {}
        try:
            for path, value in pairs:
                out = await asyncio.to_thread(self.gw.crypto_settings_patch, path, value)
                if not out.get("ok"):
                    break
            if out.get("ok"):
                if isinstance(out.get("settings"), dict):
                    self.state = dict(self.state or {}, settings=out["settings"])
                    self.cache["state"] = self.state
                self.snack("%s सहेजा" % what)
                self.paint()
                try:
                    self.control.update()
                except Exception:
                    pass
            else:
                self.snack("सहेज नहीं सके: %s" % (out.get("detail") or out.get("reason") or "—"))
            return out
        except Exception as exc:
            self.log_error("crypto_settings_patch", exc)
            self.snack("सहेज नहीं सके: " + type(exc).__name__)
            return {"ok": False}

    def confirm(self, text, fn):
        ft = self.ft
        dlg = ft.AlertDialog(modal=True, title=ft.Text("पुष्टि करें"), content=ft.Text(text))

        def go(_e):
            self.page.close(dlg)
            fn()
        dlg.actions = [ft.TextButton("नहीं", on_click=lambda _e: self.page.close(dlg)), ft.TextButton("हाँ", on_click=go)]
        self.page.open(dlg)

    def ask_coin_run(self, key, value, side=None):
        view, coin = key
        bot = ("हेज बोट का " + ("LONG" if side == "L" else "SHORT")) if side else ("हेज बोट" if view == "mine" else "ऑटो बोट")
        text = ("%s का %s चालू करें?" % (coin, bot)) if value else ("%s का %s रोकें? खुला सौदा चलता रहेगा, नया नहीं खुलेगा।" % (coin, bot))
        if side:   # B638: one side only
            cur = dict(self.ccfg(self.state or {}, coin, view, side) or {})
            cur["on"] = value
            upd = {side: cur}
        else:
            upd = {"on": value}
        self.confirm(text, lambda: self.page.run_task(self.save_coin, key, upd))

    def ask_range(self, key, side, x):
        """B660: one tap - stop at -x % from the first entry, the averages spread evenly inside it (running trade too)."""
        view, coin = key
        cur = dict(self.ccfg(self.state or {}, coin, view, side) or {})
        if not cur:
            return
        n = int(float(cur.get("max_avg") or 10)) or 10
        cur.update(range=x, stop_pct=x, steps=[round(x / (n + 0.5), 3)])
        name = "LONG" if side == "L" else "SHORT"
        text = "%s %s की रेंज %d%% करें? स्टॉप पहली एंट्री से -%d%% पर, %d औसत हर %.2f%% पर।" % (coin, name, x, x, n, x / (n + 0.5))
        row = next((r for r in (self.state or {}).get("coins") or [] if r.get("coin") == coin), {})
        d = (row.get("mine") or {}).get(side) or {}
        try:
            mv = (float(row.get("px")) / float(d.get("first")) - 1) * 100 * (1 if side == "L" else -1)
        except (TypeError, ValueError, ZeroDivisionError):
            mv = None
        if d.get("open") and mv is not None and mv <= -x:
            text += "\n\n⚠ भाव पहले ही %.1f%% उल्टा है: बदलते ही यह सौदा स्टॉप पर बंद हो जाएगा।" % abs(mv)
        elif d.get("open"):
            text += "\n\nचलता सौदा: लगे हुए औसत वैसे ही रहेंगे, बाकी नए फ़ासले पर।"
        kind = liq_kind(x, cur)[0]
        if kind:
            text += "\n\n⚠ %sx पर %sliquidation स्टॉप से पहले आएगा। लीवरेज कम करें।" % (cur.get("lev"), "" if kind == "all" else "औसत रुक जाएँ तो ")
        self.confirm(text, lambda: self.page.run_task(self.save_coin, key, {side: cur}))

    def ask_coin_save(self, key):
        form = self.forms.get(key)
        if not form:
            return
        start = form.get("start") or {}

        def read(fields, was):
            """B713: only the boxes changed by hand; an untouched box can never bring an old number back"""
            out = {}
            for k, w in fields.items():
                if k in was and _num_s(w.value) == _num_s(was[k]):
                    continue
                out[k] = [x.strip() for x in str(w.value).split(",") if x.strip()] if k == "steps" else w.value
            return out
        f, extra = form["fields"], []
        if "L" in f:   # B638: hedge - method + LONG + SHORT, each side keeps its own on/off
            upd = read({k: f[k] for k in ("track", "day_loss")}, start)
            for sd, name in (("L", "LONG"), ("S", "SHORT")):
                one = read(f[sd], start.get(sd) or {})
                old = self.ccfg(self.state or {}, key[1], key[0], sd) or {}
                try:
                    rng, n = float(old.get("range") or 0), int(float(one.get("max_avg") or 0))
                except (TypeError, ValueError):
                    rng, n = 0.0, 0
                if "steps" in one or "stop_pct" in one:
                    one["range"] = 0   # typed stop / steps by hand = no range button
                elif rng and n > 0:   # B713: another number of averages inside the same range = a new gap, else they all fill early or run past the stop
                    one["steps"] = [round(rng / (n + 0.5), 3)]
                    extra.append("%s: %d औसत अब रेंज %g%% के भीतर हर %.2f%% पर लगेंगे।" % (name, n, rng, rng / (n + 0.5)))
                if one:
                    upd[sd] = one
        else:
            upd = read(f, start)
        if not upd:
            self.snack("कुछ नहीं बदला")
            return
        self.confirm("%s की सेटिंग बदलें? बदलाव अगले ऑर्डर से लागू होगा।" % key[1] + "".join("\n\n" + x for x in extra), lambda: self.page.run_task(self.save_coin, key, upd))

    async def save_coin(self, key, upd):
        import json as _json
        view, coin = key
        s = _json.loads(_json.dumps((self.state or {}).get("settings") or {}))
        if not s:
            self.snack("सेटिंग अभी नहीं आई • थोड़ी देर बाद")
            return
        part = "coin_cfg" if view == "mine" else "coin_fb"
        s.setdefault(part, {})
        cur = dict(s[part].get(coin) or {})
        pairs = []   # B704: only what changed goes to the server, which merges it (two quick saves used to wipe each other)
        for k, v in upd.items():
            if isinstance(v, dict) and isinstance(cur.get(k), dict):
                pairs += [("%s.%s.%s.%s" % (part, coin, k, k2), v2) for k2, v2 in v.items() if _num_s(v2) != _num_s(cur[k].get(k2)) and repr(v2) != repr(cur[k].get(k2))]
            elif _num_s(v) != _num_s(cur.get(k)) and repr(v) != repr(cur.get(k)):
                pairs.append(("%s.%s.%s" % (part, coin, k), v))
        if not pairs:
            self.snack("कुछ नहीं बदला")
            return
        if hasattr(self.gw, "crypto_settings_patch"):
            out = await self.patch_many(pairs, coin)
            if out.get("ok"):
                self.forms.pop(key, None)
                return
            if "404" not in str(out.get("reason") or ""):
                return
        for k, v in upd.items():   # an older server without the one-setting route: the old whole save
            cur[k] = dict(cur[k], **v) if isinstance(v, dict) and isinstance(cur.get(k), dict) else v
        s[part][coin] = cur
        try:
            out = await asyncio.to_thread(self.gw.crypto_settings_save, s)
            if out.get("ok"):
                if isinstance(out.get("settings"), dict):
                    self.state = dict(self.state or {}, settings=out["settings"])
                    self.cache["state"] = self.state
                self.forms.pop(key, None)
                self.snack("%s सहेजा • अगले ऑर्डर से लागू" % coin)
                self.paint()
                try:
                    self.control.update()
                except Exception:
                    pass
            else:
                self.snack("सहेज नहीं सके: %s" % out.get("reason"))
        except Exception as exc:
            self.log_error("crypto_coin_save", exc)
            self.snack("सहेज नहीं सके: " + type(exc).__name__)

    # ---------- settings (built once, saved with one button)
    def settings_fold(self, s):
        return self.fold("settings", self.t("सामान्य सेटिंग • वॉलेट, फ़ीस और तुलना वाले तरीके", 14, self.c["GOLD"], True), self.settings_parts(s))

    def settings_parts(self, s):
        ft, c = self.ft, self.c
        fld = lambda label, val, w=None: ft.TextField(label=label, value=str(val), dense=True, text_size=13, content_padding=ft.padding.symmetric(horizontal=6, vertical=6),
                                                     border_color=c["BORDER"], color=c["WHITE"], bgcolor=c["PANEL2"], col={"xs": 4})   # B631: 3 boxes per row (ResponsiveRow)
        grid = lambda ctrls: ft.Container(content=ft.ResponsiveRow(ctrls, spacing=4, run_spacing=16), padding=ft.padding.only(top=8))   # B638: captions no longer run into the row above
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
            blocks.append(self.box([self.t("तुलना वाला preset: " + str(pv.get("name", pk)), 13, c["GOLD"], True), grid(list(pfs[pk].values()))]))

        async def save_async():
            new = dict((self.state or {}).get("settings") or {})   # B637: keep every coin's own settings
            new.update({"running": (self.state or {}).get("running", True), "mode": mode.value, "main_track": main.value, "wallet_side": wallet.value,
                   "stop_pct": stop.value, "fee_pct": fee.value, "coins": {k: cb.value for k, cb in coins.items()}, "presets": {}})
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
                self.snack("सेटिंग सहेजी • सीमा से बाहर का अंक हो तो सर्वर अपनी सीमा का रखता है" if out.get("ok") else "सहेज नहीं सके: %s" % out.get("reason"))
            except Exception as exc:
                self.log_error("crypto_settings", exc)
                self.snack("सहेज नहीं सके: " + type(exc).__name__)
        def ask_save(e):   # B634 (owner 20 Dec): changing a running bot asks once
            dlg = ft.AlertDialog(modal=True, title=ft.Text("पुष्टि करें"), content=ft.Text("चलते बोट की सेटिंग बदलें? बदलाव अगले ऑर्डर से लागू होगा।"))

            def go(_e):
                self.page.close(dlg)
                self.page.run_task(save_async)
            dlg.actions = [ft.TextButton("नहीं", on_click=lambda _e: self.page.close(dlg)), ft.TextButton("हाँ", on_click=go)]
            self.page.open(dlg)
        save = ft.ElevatedButton("सेटिंग सहेजें", icon=ft.Icons.SAVE, bgcolor=c["GREEN"], color=c["BG"], height=36, on_click=ask_save)
        return [self.box([grid([mode, main]), grid([wallet, stop, fee]), grid(list(coins.values()))])] + blocks + [save]

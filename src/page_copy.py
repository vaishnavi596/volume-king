"""B731 (owner 31 Dec 12:24 "सिलेक्ट ऑल मार के कॉपी करे तो अंदर जितना चीज़ है जो कि ऑलरेडी हिडन है वो सब भी कॉपी हो जाना चाहिए"): a whole page as plain text, folded parts too.

The screen's own copy takes only what is drawn, and a folded part is not drawn. Here the page is built once more, all parts open, on another thread and never shown, and its words are read in
lines a person can follow. Only what the phone already holds is used: nothing is asked from the server. Never in the text: what stands in a field (keys, secrets, PINs), button names, account ids."""
import re
import time

INPUTS = {"TextField", "Dropdown", "Checkbox", "Switch", "Slider", "Radio", "RadioGroup", "SearchBar", "AutoComplete", "CupertinoTextField", "CupertinoSwitch"}
BUTTONS = {"ElevatedButton", "OutlinedButton", "TextButton", "IconButton", "FilledButton", "FilledTonalButton", "FloatingActionButton", "PopupMenuButton", "CupertinoButton"}
SIGNS = {"▴", "▾", "▸", "›", "‹", "●", "•", "|", "🤖", "✋"}
EMPTY = "(इसमें सिर्फ़ भरने के खाने या बटन हैं)"
WIDE = 120      # a row up to this long stays one line
PAUSE = 0.01    # the screen's own thread gets its turn between two parts
_kind = {}


def kind(c):
    t = type(c)
    if t not in _kind:
        names = {x.__name__ for x in t.__mro__}
        _kind[t] = "skip" if names & INPUTS or names & BUTTONS else "fold" if "ExpansionTile" in names else "row" if names & {"Row", "ResponsiveRow"} else "text" if "Text" in names else "box"
    return _kind[t]


def words(c):
    v = getattr(c, "value", None)
    if not v:
        v = "".join(str(getattr(s, "text", "") or "") for s in getattr(c, "spans", None) or [])
    return [x.strip() for x in str(v or "").split("\n") if x.strip() and x.strip() not in SIGNS and x.strip()[-1] not in "▴▾"]   # a word with an arrow only opens or shuts


def tap_word(c):
    """A chip or link: one short word that only does something when it is pressed."""
    k = getattr(c, "content", None)
    return getattr(c, "on_click", None) is not None and k is not None and kind(k) == "text" and len(" ".join(words(k))) <= 30


def short(ls):
    """One cell of a row as one piece, or None when it is a whole block."""
    if len(ls) > 6 or sum(len(x) for x in ls) > 160:
        return None
    return (" " if len(ls) < 3 else " • ").join(x.replace(" | ", " ") for x in ls)


def lines(c):
    """The words of a control and all it holds, top to bottom, folded or not."""
    if c is None or getattr(c, "visible", None) is False:
        return []
    k = kind(c)
    if k == "skip" or (k == "box" and tap_word(c)):
        return []
    if k == "text":
        return words(c)
    if k == "fold":
        head = [x for part in (getattr(c, "title", None), getattr(c, "subtitle", None)) for x in lines(part)]
        return (["▸ " + " • ".join(head).lstrip("▸ ")] if head else []) + ([x for y in list(getattr(c, "controls", None) or []) for x in lines(y)] or [EMPTY])
    kids = [lines(x) for x in list(c._get_children())]
    if k != "row":
        return [x for y in kids for x in y]
    kids = [x for x in kids if x]
    cells = [short(x) for x in kids]
    if None not in cells and len(" | ".join(cells)) <= WIDE:
        return [" | ".join(cells)] if cells else []
    return [y for x, one in zip(kids, cells) for y in ([one] if one is not None else x)]


def clean(text):
    """Account ids, long numbers and anything shaped like a key or an address never leave the app."""
    text = re.sub(r"(?i)\b((?:u|client\s*|account\s*)?id)\b\s*[:#]?\s*\w*\d\w*", r"\1 (कॉपी में नहीं)", text)
    text = re.sub(r"(?<![\w.])(?=[A-Za-z_\-]*\d)(?=[\d_\-]*[A-Za-z])[A-Za-z0-9_\-]{20,}", "•••", text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "•••", text)
    return re.sub(r"(?<![\d.,])\d{8,}(?![\d.])", "•••", text)


def whole(raw):
    """Is this selection the result of "Select all"? It runs from the app's name in the header to this app's own copy button at the bottom, which stands on the page
    only while something is selected; a selection made by hand never has both."""
    raw = str(raw or "").strip()
    return raw.startswith("BOT KING") and "कॉपी करें" in raw[-40:]


def join(name, body, now=None, note=""):
    """The finished text: which page, when, and its lines."""
    at = time.strftime("%d-%m-%Y %H:%M", time.gmtime((time.time() if now is None else now) + 19800))
    return clean("\n".join(["BOT KING • पूरा पेज: %s • %s" % (name, at)] + ([note] if note else []) + (list(body) or ["इस पेज का कोई डेटा अभी फ़ोन पर नहीं है"])))


def page(roots):
    out = []
    for r in list(roots):
        out += lines(r)
        time.sleep(PAUSE)
    return out


# ---- crypto and Demo: their pages build a part only when it is opened, so a second, never shown copy of the panel builds them all ----
def sets(fields, cf):
    val = lambda x: ",".join("%g" % y if isinstance(y, float) else str(y) for y in x) if isinstance(x, list) else "%g" % x if isinstance(x, float) else str(x)   # noqa: E731
    out = []
    for k, name in fields:
        if cf.get(k) not in (None, ""):
            name = name.split(" (")[0]
            out.append(name + val(cf[k]) if name.endswith("$") else "%s %s%%" % (name[:-2], val(cf[k])) if name.endswith(" %") else "%s %s" % (name, val(cf[k])))
    return " • ".join(out)


def demo_settings(p, st):
    """The Demo's settings in force, in place of the page's chips and buttons."""
    cur, out = st.get("settings") or {}, []
    for s, name in (("L", "LONG"), ("S", "SHORT")):
        cf = (cur.get("sides") or {}).get(s) or {}
        if cf:
            out.append(p.t("%s की सेटिंग: %sx • रेंज %s%% • %s औसत" % (name, cf.get("lev", "—"), cf.get("range", "—"), cf.get("max_avg", "—"))))
    lim = sets((("day_loss", "रोज़ घाटा सीमा $"), ("trade_loss_cap", "एक सौदे की घाटा सीमा $"), ("total_loss", "कुल घाटा सीमा $"), ("ceiling", "कुल पैसे की सीमा $"), ("rest_avg", "Delta पर पहले से औसत")), cur)
    return out + ([p.t(lim)] if lim else [])


def panel_of(ft, gw, colors, cache, demo_cache, log=lambda *a: None):
    import crypto_page as cp
    from crypto_one import OnePanel

    class Whole(OnePanel):
        """OnePanel with everything open and the settings as words; it is never on the screen, so the page the owner sees is not touched."""
        leave = ()

        def is_open(self, k):
            return True

        def drop(self, key, title, small, body, force=False):
            if key in self.leave:
                return self.ft.Column([])
            try:
                got = body()
            except Exception as exc:
                self.log_error("page_copy_" + key, exc)
                got = self.t("यह हिस्सा नहीं बना: " + type(exc).__name__)
            return self.ft.Column([self.t("▸ " + title + (" • " + small if small else ""))] + (got if isinstance(got, list) else [got]))

        def coin_detail(self, r, view, st, boxes=True, last=True):
            """The coin's price, direction and votes stand in the hedge's part; the auto bot's part says only what is its own."""
            got = lines(OnePanel.coin_detail(self, r, view, st, boxes, last))
            if view == "mine":
                self.told = (r["coin"], set(got))
            elif getattr(self, "told", (None,))[0] == r["coin"]:
                top = next((i for i, x in enumerate(got) if x.startswith(("LONG •", "SHORT •"))), 0)
                got = [x for x in got[:top] if x not in self.told[1]] + got[top:]
            return self.ft.Column([self.t(x) for x in got])

        def coin_bot_box(self, r, view, st):
            coin, cf = r["coin"], self.ccfg(st, r["coin"], view)
            if not cf:
                return self.t("सेटिंग: सर्वर से नहीं आई")
            if view != "mine":
                return self.t("सेटिंग: %s • %s" % ("चालू" if cf.get("on", True) else "रुका", sets(cp.FB_FIELDS, cf)))
            out = [self.t("तरीका: %s • रोज़ घाटा-सीमा $%s" % (self.track_words(st, coin, cf), cf.get("day_loss", "—")))]
            for sd, name in (("L", "LONG"), ("S", "SHORT")):
                one = cf.get(sd) if isinstance(cf.get(sd), dict) else cf
                out.append(self.t("%s (पुराना नियम) %s • %s • ट्रेंड गार्ड %s • सारे औसत भरने पर $%s" % (
                    name, "चालू" if one.get("on", True) else "रुका", sets(cp.COIN_FIELDS, one), "चालू" if one.get("guard") else "बंद", cp._f(cp.ladder_cap(one), 0))))
            return self.ft.Column(out)

        def pol_form(self, coin, pol):
            out = []
            for sd, name in (("L", "LONG"), ("S", "SHORT")):
                p = pol.get(sd) or {}
                out.append(self.t("%s: %s • चेतावनी पर औसत रोकें %s • लक्ष्य के पास बुक %s" % (name, sets(cp.POL_FIELDS, p), "चालू" if p.get("warn") else "बंद", "चालू" if p.get("near_on") else "बंद")))
                lv = cp.pol_levels(p)
                out.append(self.t("%s के औसत (उल्टा %% / लक्ष्य %%): %s" % (name, ", ".join("%d) %s/%s" % (i + 1, cp._f(x, 2), cp._f(cp.pol_tgt(p, i + 1), 1)) for i, x in enumerate(lv)) or "कोई नहीं")))
            return self.ft.Column(out)

        def wk_chip(self, text, on, fn, col=None):
            return self.t("[%s]" % text) if on else self.ft.Column([])

        def gold_form(self, cfg):
            return self.t("सेटिंग: %s • %s" % ("चालू" if cfg.get("on") else "बंद", sets(cp.GR_FIELDS, cfg)))

        def general_box(self, st):
            """B735: the general settings as words, in place of the boxes and the save button."""
            s_ = st.get("settings") or {}
            out = [self.t("तरीका: %s • मुख्य ट्रैक: %s • कॉइन: %s" % ({"hedge": "हेज (दोनों)", "long": "सिर्फ़ Buy", "short": "सिर्फ़ Sell"}.get(s_.get("mode"), s_.get("mode") or "—"), cp.TRACK_NAMES.get(s_.get("main_track"), s_.get("main_track") or "—"),
                                                                       ", ".join(k for k, v in (s_.get("coins") or {}).items() if v) or "—")),
                   self.t(sets((("wallet_side", "वॉलेट $"), ("stop_pct", "स्टॉप %"), ("fee_pct", "फ़ीस %")), s_))]
            for v in (s_.get("presets") or {}).values():
                out.append(self.t("तुलना वाला preset %s: %s" % (v.get("name", ""), sets(cp.PRESET_FIELDS, v))))
            return self.ft.Column(out)

    p = Whole(ft, None, gw, dict(colors), lambda: False, log, dict(cache), dict(demo_cache))
    p.demo.told = lambda: None
    p.demo.settings_box = lambda st: demo_settings(p.demo, st)
    return p


def crypto(ft, gw, colors, cache, demo_cache, log=lambda *a: None, only=None):
    """All five coins (only = some of them): sums, hedge, new rule, averages, target, stop, liq, auto bot, closed trades and Demo."""
    from crypto_one import COINS
    st = cache.get("state") or {}
    if not st.get("coins"):
        return ["क्रिप्टो का डेटा अभी फ़ोन पर नहीं है: %s" % (st.get("reason") or "पेज एक बार खुलने पर सर्वर से आता है")]
    p = panel_of(ft, gw, colors, cache, demo_cache, log)
    out = []
    at = cache.get("state_ok_at")
    if at:
        out.append("क्रिप्टो का डेटा %d सेकंड पुराना" % max(0, time.monotonic() - at))

    def demo(k):
        p.cache["one_coin"] = k
        p.demo.show(k, k != "SILVER")
        p.demo.paint()
        p.paint_demo()
        return lines(p.demo_head) + lines(p.demo.control)

    def part(title, make):
        out.extend(["", "== %s ==" % title])
        try:
            out.extend(make())
        except Exception as exc:
            log("page_copy_crypto", exc)
            out.append("यह हिस्सा नहीं बना: " + type(exc).__name__)
        time.sleep(PAUSE)
    if only is None:
        p.leave = ("closed", "bot")   # each coin below has its own closed trades; the bot part is three buttons
        p.cache["one_coin"] = None
        part("सब कॉइन", lambda: [x for c in p.all_coins(st) for x in lines(c)] + demo(None))
    p.leave = ("weekend",) if only is None else ()   # said once, above
    for k, name in COINS:
        if only is not None and k not in only:
            continue
        r = next((x for x in st["coins"] if x.get("coin") == k), None)
        if r is None:
            out.extend(["", "== %s ==" % name, "इस कॉइन का डेटा सर्वर से नहीं आया"])
            continue

        def one(r=r, k=k):
            p.cache["one_coin"] = k
            return [x for c in p.one_coin(r, st) for x in lines(c)] + demo(k)
        part("%s (%s)" % (name, k) if name != k else k, one)
    return out

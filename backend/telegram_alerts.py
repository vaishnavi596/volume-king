"""B305: Telegram updates from the server (display only; never touches orders).
Config lives in a PRIVATE file (token + chat id + interval + on/off), never in git or in chat. The server sends
- a short Hindi market line every `interval_s` seconds while the market is open (30/60/120 s are sensible; Telegram refuses faster),
- an instant message when a paper trade closes (stop-loss / target / by hand)."""
import json
import os
import time
import urllib.request

MIN_INTERVAL_S = 20
ALLOWED = (20, 30, 60, 120, 300)
NAMES = ("NIFTY", "BANKNIFTY", "SENSEX")


def load_cfg(path):
    try:
        with open(path, encoding="utf-8") as fh:
            c = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(c, dict) or not c.get("token") or not c.get("chat_id"):
        return None
    try:
        iv = int(c.get("interval_s", 60))
    except (TypeError, ValueError):
        iv = 60
    c["interval_s"] = max(MIN_INTERVAL_S, iv)
    c["on"] = bool(c.get("on", True))
    return c


def _num(v):
    return type(v) in (int, float) and v == v


def market_line(quotes, cards_text=None, now=None):
    """'NIFTY 25,812 (+0.4%) • BANKNIFTY ... • सौदे: ...' from quotes-latest.json; None when nothing to say."""
    rows = (quotes or {}).get("rows") or {}
    bits = []
    for n in NAMES:
        r = rows.get(n)
        if r and _num(r.get("ltp")):
            ch = r.get("chg")
            bits.append("%s %s%s" % (n, format(r["ltp"], ",.0f"), (" (%+.2f%%)" % ch) if _num(ch) else ""))
    if not bits:
        return None
    t = time.strftime("%H:%M", time.gmtime((now or time.time()) + 19800))
    out = "बाज़ार %s • " % t + " • ".join(bits)
    if cards_text:
        out += " • " + cards_text
    return out


def trades_text(cards):
    """One short phrase about running trades from the server-built dashboard cards."""
    try:
        for c in (cards or {}).get("cards") or []:
            if c.get("id") == "live":
                head = (c.get("lines") or [{}])[0].get("t", "")
                n = sum(1 for ln in c["lines"][1:] if "खुला" in str(ln.get("t", "")))
                if n:
                    return "%d सौदा चल रहा" % n
                return "कोई सौदा नहीं चल रहा" if head else None
    except Exception:
        return None
    return None


def open_trades_lines(book):
    """B310: one line per RUNNING paper trade with price and profit/loss, from /paper/book. [] when nothing is running."""
    out = []
    for o in (book or {}).get("orders") or []:
        if not isinstance(o, dict) or o.get("status") != "OPEN":
            continue
        fp, px, en = o.get("floating_pnl"), o.get("ltp"), o.get("entry")
        if _num(fp):
            res = "%s ₹%s" % ("मुनाफ़ा" if fp >= 0 else "नुकसान", format(abs(fp), ",.0f"))
        else:
            res = "भाव का इंतज़ार"
        out.append("%s %s×%s • एंट्री %s • अभी %s • %s" % (o.get("symbol", ""), o.get("side", ""), o.get("qty", ""),
                                                           ("%g" % en) if _num(en) else "-", ("%g" % px) if _num(px) else "-", res))
    return out


def event_text(ev):
    """Message for one closed paper trade (dict from the paper engine events)."""
    if not isinstance(ev, dict):
        return None
    why = {"STOP_LOSS": "स्टॉप-लॉस लगा", "TARGET": "टार्गेट मिला"}.get(ev.get("reason"), "सौदा बंद हुआ")
    pnl = ev.get("pnl")
    return "%s: %s %s • निकास %s%s" % (why, ev.get("symbol", ""), ev.get("side", ""), ev.get("exit", "-"),
                                       (" • %s ₹%s" % ("मुनाफ़ा" if pnl >= 0 else "नुकसान", format(abs(pnl), ",.0f"))) if _num(pnl) else "")


def send(cfg, text, opener=None):
    """Plain text message. Returns (ok, reason). Never raises."""
    try:
        body = json.dumps({"chat_id": cfg["chat_id"], "text": text[:3500]}).encode()
        req = urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % cfg["token"], data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        with (opener or urllib.request.urlopen)(req, timeout=15) as resp:
            ok = json.loads(resp.read(100000)).get("ok") is True
        return ok, "" if ok else "telegram ने मना किया"
    except Exception as exc:   # no token, no network, 429 ... : say the exception name only (the URL holds the token)
        _c = getattr(exc, "code", None)   # B486: the HTTP status number only (401 token, 400 chat id, 429 rate) - never the URL
        return False, type(exc).__name__ + (" %s" % _c if isinstance(_c, int) else "")


def summary_line(cfg_path):
    c = load_cfg(cfg_path)
    if not c:
        return "टेलीग्राम: जुड़ा नहीं (सेटअप बाकी)"
    out = "टेलीग्राम: %s • हर %d सेकंड" % ("चालू" if c["on"] else "बंद", c["interval_s"])
    try:   # last send result written by the runner (error NAME only)
        with open(os.path.join(os.path.dirname(cfg_path), "telegram-status.json"), encoding="utf-8") as fh:
            st = json.load(fh)
        ago = int(time.time() - st.get("at", 0))
        out += " • पिछला भेजना %s %d सेकंड पहले%s" % ("ठीक" if st.get("ok") else "फेल", ago, "" if st.get("ok") else " (%s)" % st.get("err", "")[:40])
    except Exception:
        out += " • अभी कुछ भेजा नहीं"
    return out


def _save_cfg(path, cfg):
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh)
    os.replace(tmp, path)


def handle_text(path, text):
    """Commands typed to the bot: /stop /start /20 /30 /60 /120 /300 /status. Returns the reply or None (other text is ignored)."""
    c = load_cfg(path)
    if not c:
        return None
    t = (text or "").strip().lower().split("@")[0]
    if t in ("/stop", "stop", "बंद"):
        c["on"] = False
        reply = "ठीक है, बाज़ार की लाइन बंद। सौदा कटने की सूचना भी बंद। फिर चालू करने को /start लिखें।"
    elif t in ("/start", "start", "चालू"):
        c["on"] = True
        reply = "चालू ✅ हर %d सेकंड में बाज़ार की लाइन (मार्केट के समय)। बदलने को /30 /60 /120 लिखें।" % c["interval_s"]
    elif t.startswith("/") and t[1:].isdigit() and int(t[1:]) in ALLOWED:
        c["interval_s"] = int(t[1:])
        reply = "अंतराल अब हर %d सेकंड।" % c["interval_s"]
    elif t in ("/status", "status"):
        reply = "टेलीग्राम: %s • हर %d सेकंड" % ("चालू" if c["on"] else "बंद", c["interval_s"])
    else:
        return None
    _save_cfg(path, {k: c[k] for k in ("token", "chat_id", "interval_s", "on")})
    return reply


def poll_commands(cfg, offset, opener=None):
    """One getUpdates call (no waiting). Returns (next_offset, [texts from the owner's chat only]). Never raises."""
    try:
        url = "https://api.telegram.org/bot%s/getUpdates?timeout=0%s" % (cfg["token"], ("&offset=%d" % offset) if offset else "")
        with (opener or urllib.request.urlopen)(urllib.request.Request(url), timeout=10) as resp:
            res = json.loads(resp.read(500000)).get("result") or []
    except Exception:
        return offset, []
    texts = []
    for u in res:
        offset = max(offset or 0, int(u.get("update_id", 0)) + 1)
        m = u.get("message") or {}
        if str((m.get("chat") or {}).get("id")) == str(cfg["chat_id"]) and m.get("text"):
            texts.append(m["text"])
    return offset, texts

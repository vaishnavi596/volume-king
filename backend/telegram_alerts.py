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
        return False, type(exc).__name__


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

"""DhanHQ read-only adapter. Never submits trading orders or logs credentials.

This module is intentionally independent of the existing Angel One gateway.
Only use it on a trusted server with credentials supplied through a secure channel.
Market-data entitlement is checked by the provider; errors do not fall back to
fabricated quotes. A provider token's expiry cannot be extended by this client.
"""
import contextvars
import json
import logging
import re
from contextlib import nullcontext
import threading
import time
import urllib.error
import urllib.request
import os


# B586 S5 (owner 15 Dec): one count of every REAL Dhan REST call per lane (q quote, c candles/history, ch chain) and its 429s, plus the
# requests answered from live ticks (wq), per IST day - written to the private dir about every 30 s for the report's DH line.
# Only the gateway writes it (BOTKING_PAPER_POLL=1 or BOTKING_DHAN_COUNT_FILE). Counts only: no symbol, body or key.
_COUNT_LOCK = threading.Lock()
_COUNT = {"day": "", "n": {}, "e": {}, "first429": "", "last429": "", "peak": {}, "em": {}}
_COUNT_SAVED = [0.0]

# B603 (owner 17 Dec, one pipe): who asked for a Dhan call. The gateway marks each request (runner / phone) and each own job
# (hand / bot / plan); the count also keeps lane@job, and a phone request never reaches Dhan in market hours.
_JOB = contextvars.ContextVar("botking_dhan_job", default="")
PHONE_DHAN_BLOCK = os.environ.get("BOTKING_PHONE_DHAN_BLOCK", "1") != "0"


def set_job(job):
    """Mark the current request/thread; returns a token for reset_job."""
    return _JOB.set(str(job or ""))


def reset_job(token):
    try:
        _JOB.reset(token)
    except Exception:
        _JOB.set("")


def job():
    return _JOB.get()


def market_hours_ist(now=None):
    """09:15-15:30 IST on a weekday (holidays are not checked: then nothing asks Dhan anyway)."""
    t = time.gmtime((now or time.time()) + 19800)
    return t.tm_wday < 5 and 9 * 60 + 15 <= t.tm_hour * 60 + t.tm_min < 15 * 60 + 30


def _count_path():
    p = os.environ.get("BOTKING_DHAN_COUNT_FILE")
    if p:
        return p
    if os.environ.get("BOTKING_PAPER_POLL") == "1":
        return os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "dhan-count.json")
    return None


def _count_seed(day):
    """B592 (owner 16 Dec, DH reset to 0 after the 10:17 update): today's counts from the saved file, so a restart keeps the day total."""
    try:
        path = _count_path()
        if not path or not os.path.exists(path):
            return {}
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("day") != day:
            return {}
        out = {"n": {k: int(v) for k, v in (d.get("n") or {}).items()}, "e": {k: int(v) for k, v in (d.get("e") or {}).items()},
               "first429": str(d.get("first429") or ""), "last429": str(d.get("last429") or ""), "peak": {},
               "em": {str(k): int(v) for k, v in (d.get("em") or {}).items()},   # B595: 429s per minute
               "ec": {str(k): int(v) for k, v in (d.get("ec") or {}).items()},   # B648
               "c4": [list(x)[:4] for x in (d.get("c4") or []) if isinstance(x, (list, tuple))][-12:]}   # B662
        pm = d.get("peak_min")
        if isinstance(pm, (list, tuple)) and len(pm) == 2:
            out["peak"] = {str(pm[0]): int(pm[1])}
        return out
    except Exception:
        return {}


_HIST_SENDS = []   # B648: send times of the last history (candle) calls, to see if a chain 429 comes with a candle burst
_CHAIN_LAST_SEND = [0.0]
CHAIN_LABEL = threading.local()   # B662: .name = the underlying of the chain call this thread is making (the gateway sets it)


def note_chain_429(gap, expiry=None, now=None, name=None):
    """B662: every chain 429 keeps its time, name, expiry and the exact gap to the previous chain send (last 12 of the day); never raises."""
    try:
        now = now or time.time()
        with _COUNT_LOCK:
            lst = _COUNT.setdefault("c4", [])
            lst.append([time.strftime("%H:%M:%S", time.gmtime(now + 19800)), str(name or getattr(CHAIN_LABEL, "name", None) or "?")[:12],
                        str(expiry or "")[:10], round(gap, 1) if isinstance(gap, (int, float)) else None])
            del lst[:-12]
    except Exception:
        pass


def count(lane, is429=False, now=None, why=None):
    """Add one call (or one 429) to today's count; never raises. why = (Dhan error code, gap bucket, candle-burst bucket) for a 429 (B648)."""
    try:
        now = now or time.time()
        ist = time.gmtime(now + 19800)
        day = time.strftime("%Y-%m-%d", ist)
        hm = time.strftime("%H:%M", ist)
        with _COUNT_LOCK:
            if _COUNT["day"] != day:
                _COUNT.update(day=day, n={}, e={}, first429="", last429="", peak={}, em={}, ec={}, c4=[])
                if not _COUNT.get("seeded"):   # B592: a gateway restart (update) went back to 0 - carry today's saved counts on
                    _COUNT["seeded"] = 1
                    _COUNT.update(_count_seed(day))
            if is429:
                _COUNT["e"][lane] = _COUNT["e"].get(lane, 0) + 1
                _COUNT["first429"] = _COUNT["first429"] or hm
                _COUNT["last429"] = hm
                _em = _COUNT.setdefault("em", {})   # B595: which minutes had 429s (the report matches them with the bot's waits)
                _em[hm] = _em.get(hm, 0) + 1
                if why:   # B648 (owner 21 Dec, 429 not gone after B643): Dhan's own error code + what was around the refused call
                    for _wk in why:
                        if _wk:
                            _ec = _COUNT.setdefault("ec", {})
                            _ec[str(_wk)[:24]] = _ec.get(str(_wk)[:24], 0) + 1
            else:
                _COUNT["n"][lane] = _COUNT["n"].get(lane, 0) + 1
                if lane in ("q", "c", "ch"):   # B603: the same call by who asked (runner / phone / srv / hand / bot / plan)
                    _jk = "%s@%s" % (lane, _JOB.get() or "srv")
                    _COUNT["n"][_jk] = _COUNT["n"].get(_jk, 0) + 1
                if lane in ("q", "c", "ch"):
                    _COUNT["peak"][hm] = _COUNT["peak"].get(hm, 0) + 1
                    if len(_COUNT["peak"]) > 500:
                        _COUNT["peak"].pop(min(_COUNT["peak"]))
            due = now - _COUNT_SAVED[0] >= 30
            if due:
                _COUNT_SAVED[0] = now
                snap = json.dumps(dict(_COUNT, peak_min=max(_COUNT["peak"].items(), key=lambda kv: kv[1]) if _COUNT["peak"] else None,
                                       peak=None, at=int(now)), separators=(",", ":"))
        if due:
            path = _count_path()
            if path:
                with open(path + ".tmp", "w", encoding="utf-8") as fh:
                    fh.write(snap + "\n")
                os.replace(path + ".tmp", path)
    except Exception:
        pass


# B702 (26 Dec): Dhan's OWN answer per lane (q prices, c candles, ch chain). On 25 Dec every call failed for days and the log only said "502".
# Kept beside the day's count (dhan-state.json: times, HTTP status, Dhan error code; never a symbol, body, message or key) and one log line
# when a lane starts failing, when the code changes (once a minute at most), every 30 minutes while it lasts and when it is well again.
_LANE_LOCK = threading.Lock()
_LANE = {}
_LANE_META = {"seeded": False, "saved": 0.0}
STATE_LOG = logging.getLogger("botking.dhan.state")
DOWN_AFTER_S, DOWN_AFTER_N, DOWN_FORGET_S = 120, 3, 3600


def lane_of(endpoint):
    return "q" if endpoint.startswith("/marketfeed/") else "ch" if endpoint.startswith("/optionchain") else "c"


def error_code(http=None, body=None):
    """'HTTP 502 DH-905': the status and Dhan's own code only; a body may hold anything, so just the known code shapes are taken."""
    code = ""
    try:
        d = json.loads(body.decode("utf-8", "replace")) if isinstance(body, (bytes, bytearray)) else body
        if isinstance(d, dict):
            for v in [d.get("errorCode"), d.get("error_code")] + (list(d["data"]) if isinstance(d.get("data"), dict) else []):
                if isinstance(v, (str, int)) and re.fullmatch(r"DH-\d{3}|\d{3}", str(v)):
                    code = str(v)
                    break
    except Exception:
        code = ""
    return " ".join(x for x in ("HTTP %d" % http if isinstance(http, int) else "", code) if x)


def _state_path():
    p = _count_path()
    return os.path.join(os.path.dirname(p) or ".", "dhan-state.json") if p else None


def note_answer(lane, kind="", code="", now=None):
    """One finished Dhan call: kind '' = a good answer, down = Dhan's side (5xx, no connection, broken answer), refused = Dhan says no (4xx),
    auth = token / plan. A 429 is not noted here (it has its own count). Never raises."""
    try:
        now = now or time.time()
        path = _state_path()
        said = None
        with _LANE_LOCK:
            if not _LANE_META["seeded"]:   # a restart must not forget since when it fails
                _LANE_META["seeded"] = True
                if path and os.path.exists(path):
                    with open(path, encoding="utf-8") as fh:
                        for k, v in (json.load(fh).get("lanes") or {}).items():
                            if k in ("q", "c", "ch") and isinstance(v, dict):
                                _LANE[k] = {x: v[x] for x in ("ok", "at", "since", "n", "kind", "code", "said") if x in v}
            r = _LANE.setdefault(lane, {})
            change = False
            if not kind:
                if r.get("n"):
                    change = True
                    if r["n"] >= DOWN_AFTER_N:
                        said = "dhan_lane %s well again after %d s (%d failed calls, last %s)" % (lane, now - r.get("since", now), r["n"], r.get("code") or r.get("kind"))
                    for x in ("at", "since", "n", "kind", "code"):
                        r.pop(x, None)
                r["ok"] = int(now)
            else:
                change = r.get("code") != code or r.get("kind") != kind
                r.update(at=int(now), since=r.get("since") or int(now), n=int(r.get("n") or 0) + 1, kind=kind, code=code)
                if now - (r.get("said") or 0) >= (60 if change else 1800):
                    r["said"] = int(now)
                    said = "dhan_lane %s failing kind=%s code=%s failed=%d since=%s" % (
                        lane, kind, code or "-", r["n"], time.strftime("%d %b %H:%M", time.gmtime(r["since"] + 19800)))
            due = path and now - _LANE_META["saved"] >= (5 if change else 60)
            if due:
                _LANE_META["saved"] = now
                snap = json.dumps({"at": int(now), "lanes": _LANE}, separators=(",", ":"))
        if said:
            STATE_LOG.warning(said)
        if due:
            tmp = "%s.%d.tmp" % (path, threading.get_ident())
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(snap + "\n")
            os.replace(tmp, path)
    except Exception:
        pass


def state_verdict(state, now):
    """None = Dhan answers (or nothing was asked lately), else {"kind","code","since","ok"}: the price lane fails, or both candles and chains do."""
    try:
        lanes = (state or {}).get("lanes") or {}
        bad = {}
        for k, r in lanes.items():
            if (isinstance(r, dict) and int(r.get("n") or 0) >= DOWN_AFTER_N and now - r["since"] >= DOWN_AFTER_S and 0 <= now - r["at"] <= DOWN_FORGET_S):
                bad[k] = r
        r = bad.get("q") or (bad.get("ch") if "ch" in bad and "c" in bad else None)
        return {"kind": str(r.get("kind")), "code": str(r.get("code") or ""), "since": int(r["since"]), "ok": lanes[("q" if "q" in bad else "ch")].get("ok")} if r else None
    except Exception:
        return None


def state_read(base):
    try:
        with open(os.path.join(str(base), "dhan-state.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def verdict_words(v, now):
    """Hindi, one short sentence for Home, the report and the Doctor."""
    if not v:
        return ""
    h = max(0, int(now - v["since"])) / 3600.0
    age = "%d घंटे से" % h if h >= 1 else "%d मिनट से" % (h * 60)
    code = " (%s)" % v["code"] if v.get("code") else ""
    return {"down": "Dhan ख़ुद जवाब नहीं दे रहा%s, %s" % (code, age), "refused": "Dhan मना कर रहा है%s, %s" % (code, age),
            "auth": "Dhan टोकन या डेटा प्लान नहीं मान रहा%s, %s" % (code, age)}.get(v.get("kind"), "")


class RejectDhanRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the Dhan access-token/client-id headers to a redirect."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def direct_dhan_https_opener():
    """TLS-verified, direct Dhan API transport; ignore proxy variables."""
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), RejectDhanRedirect())


class DhanFeedError(RuntimeError):
    pass


class DhanRateLimitError(DhanFeedError):
    """Provider throttled requests; callers must not retry immediately."""


class DhanLocalPacingError(DhanRateLimitError):
    """Local option pacing, not an upstream quota rejection."""
    def __init__(self, remaining):
        super().__init__("Dhan option requests paced")
        self.retry_seconds = max(1, int(remaining + 0.999999))


class DhanCooldownError(DhanRateLimitError):
    """An already-active quota cooldown; do not extend it on each caller."""
    def __init__(self, remaining):
        super().__init__("Dhan rate limit cooldown active")
        self.retry_seconds = max(1, int(remaining + 0.999999))


class DhanPhoneBlocked(DhanFeedError):
    """B603: in market hours a phone request is answered from the server's bank, never by a new Dhan call."""
    category = "upstream_error"


class DhanUpstreamError(DhanFeedError):
    """Allowlisted upstream classification; never store raw HTTP/body/token."""
    CATEGORIES = frozenset(("upstream_http_4xx", "upstream_http_5xx",
                            "upstream_transport", "upstream_rejection",
                            "upstream_payload"))
    def __init__(self, category, message="Dhan market data unavailable", detail=""):
        if category not in self.CATEGORIES:
            raise ValueError("Unsafe upstream error category")
        super().__init__(message)
        self.category = category
        self.detail = safe_detail(detail)   # B309: HTTP status + Dhan errorCode/message only; never token or raw body


_SECRET_LIKE = re.compile(r"(eyJ[A-Za-z0-9_\-\.]{10,}|[A-Za-z0-9_\-]{32,})")


def safe_detail(text, limit=160):
    """Short diagnostic for the owner: keeps codes and words, drops anything that looks like a token or a long id."""
    try:
        t = _SECRET_LIKE.sub("***", str(text or ""))
    except Exception:
        return ""
    return " ".join(t.split())[:limit]


def _error_fields(raw):
    """errorCode/errorMessage/errorType from a Dhan error body; '' when it is not JSON."""
    try:
        d = json.loads(raw.decode("utf-8")) if isinstance(raw, (bytes, bytearray)) else raw
        if isinstance(d, dict):
            return " ".join(str(d.get(k)) for k in ("errorType", "errorCode", "errorMessage") if d.get(k))
    except Exception:
        pass
    return ""


class DhanFeed:
    _rate_lock = threading.Lock()
    # Dhan Market Quote API is limited to one upstream request/second.
    # Shared across instances so index, fixed 51 and selected equity calls
    # cannot independently race on the same server process.
    _quote_lock = threading.Lock()
    _quote_next_allowed = 0.0
    # B596 (owner 16 Dec, 426 of 3227 quote calls were 429): Dhan counts a call when it ARRIVES; 1.05 s between sends left only 50 ms
    # for network jitter. 1.25 s, and after a slow answer the next call waits 0.25 s past the answer too (one clock: the gateway reads this).
    QUOTE_MIN_INTERVAL_SECONDS = float(os.environ.get("BOTKING_QUOTE_GAP_S", "1.25"))
    QUOTE_AFTER_REPLY_SECONDS = 0.25
    # Independent provider-owned historical lane shared across instances in
    # this worker. App refreshers and two phones cannot bypass this per process.
    _history_lock = threading.Lock()
    _history_next_allowed = 0.0
    # B268: Dhan's published limit for Data APIs is 5 requests/second (support page, Nov 2026); the old 1.1 s floor was
    # for the 1/s Quote API. 0.35 s (about 3/s) keeps a wide margin; any 429 still starts the 30 s cooldown.
    # B553 (owner 13 Dec, "data faster"): 0.7 -> 0.45 (about 2.2/s). Dhan's own 429 count was 0 for days at 0.7, and chain (1/3 s)
    # + candles stay under the 5/s Data window. Any real 429 still starts the 12 s cooldown.
    HISTORY_MIN_INTERVAL_SECONDS = 0.45
    _retry_after = 0.0
    _history_retry_after = 0.0   # B353: a 429 on the candle lane must not freeze the price (quote) lane - they are separate Dhan limits
    _chain_retry_after = 0.0   # B309: a 429 on the option-chain lane (1 call / 3 s) must not freeze index/stock quotes and candles
    _option_next_allowed = 0.0
    OPTION_CHAIN_INTERVAL_SECONDS = float(os.environ.get("BOTKING_CHAIN_GAP_S", "3.5"))   # B603: 3.5 s (54 of 3844 chain calls were 429 on 17 Dec; each costs a 12 s lane cooldown). B596: was 3.0 (88 of 4584 chain calls were 429 on 16 Dec)
    RATE_LIMIT_COOLDOWN_SECONDS = 12   # B421 (was 30): the 12:36 report showed 20 real Dhan 429 in 10 min = 20 x 30 s = the whole window blocked (229 of 249 refusals were our own wait)
    ROOT = "https://api.dhan.co/v2"

    def __init__(self, client_id, access_token, opener=None):
        self.client_id = str(client_id or "").strip()
        self._token = str(access_token or "").strip()
        self._opener = opener if opener is not None else direct_dhan_https_opener().open
        if not self.client_id or not self._token:
            raise DhanFeedError("Dhan credentials are not configured")

    URGENT_RETRY_SECONDS = 2.0
    _urgent = threading.local()   # B352: open-trade option prices and hand orders may pass a running quote cooldown (one paced call)

    def urgent_quote(self, instruments):
        """B352: same read-only quote call, but it is not refused by the shared 30 s cooldown and a 429 on it does not extend that cooldown."""
        DhanFeed._urgent.on = True
        try:
            try:
                return self.batch_quote(instruments)
            except DhanRateLimitError:   # B378: Dhan's own 1 req/s window was hit by another caller; one order may wait 1.3 s and try once more
                time.sleep(self.URGENT_RETRY_SECONDS)   # B596: was 1.3 s - right after a 429 Dhan's window was often still full
                return self.batch_quote(instruments)
        finally:
            DhanFeed._urgent.on = False

    def _post(self, endpoint, payload):
        _urg = bool(getattr(DhanFeed._urgent, "on", False)) and endpoint in ("/marketfeed/ltp", "/marketfeed/quote")
        if endpoint not in ("/marketfeed/ltp", "/marketfeed/quote", "/charts/intraday", "/charts/historical", "/optionchain", "/optionchain/expirylist", "/charts/rollingoption"):
            raise DhanFeedError("Unsupported read-only endpoint")
        if PHONE_DHAN_BLOCK and _JOB.get() == "phone" and market_hours_ist():
            count("blk")   # B603: a phone request that would have asked Dhan in market hours
            raise DhanPhoneBlocked("बाज़ार में फ़ोन Dhan से नहीं पूछता: सर्वर बैंक का भाव ही मिलेगा")
        is_chain = endpoint in ("/optionchain", "/optionchain/expirylist")
        with self._rate_lock:
            _is_hist = endpoint in ("/charts/intraday", "/charts/historical", "/charts/rollingoption")
            _until = (DhanFeed._chain_retry_after if is_chain   # B662: a 429 on the PRICE lane no longer holds the 4 chains back (22 Dec 14:10) - Dhan counts them apart
                      else max(self._retry_after, DhanFeed._history_retry_after) if _is_hist else self._retry_after)
            if time.monotonic() < _until and not _urg:
                raise DhanCooldownError(_until - time.monotonic())
        _gap_send = None   # B648
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = urllib.request.Request(
            self.ROOT + endpoint,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "client-id": self.client_id,
                "access-token": self._token,
            },
            method="POST",
        )
        try:
            is_quote = endpoint in ("/marketfeed/ltp", "/marketfeed/quote")
            is_history = endpoint in ("/charts/intraday", "/charts/historical", "/charts/rollingoption")
            gate = self._quote_lock if is_quote else self._history_lock if is_history else nullcontext()
            with gate:
                if is_quote or is_history:
                    # Serialize the *entire* outbound quote exchange, including
                    # network latency. A 1.05s floor protects the documented
                    # 1 request/second quota from clock jitter.
                    next_allowed = (type(self)._quote_next_allowed if is_quote
                                    else type(self)._history_next_allowed)
                    remaining = next_allowed - time.monotonic()
                    if remaining > 0:
                        time.sleep(remaining)
                    with self._rate_lock:
                        _lane_until = max(self._retry_after, DhanFeed._history_retry_after) if is_history else self._retry_after
                        if time.monotonic() < _lane_until and not _urg:
                            raise DhanCooldownError(_lane_until - time.monotonic())
                    if is_quote:
                        type(self)._quote_next_allowed = (
                            time.monotonic() + self.QUOTE_MIN_INTERVAL_SECONDS)
                    else:
                        type(self)._history_next_allowed = (
                            time.monotonic() + self.HISTORY_MIN_INTERVAL_SECONDS)
                count("q" if is_quote else "c" if is_history else "ch" if is_chain else "x")   # B586 S5
                _tsend = time.monotonic()
                if is_history:   # B648
                    _HIST_SENDS.append(_tsend)
                    del _HIST_SENDS[:-20]
                _gap_send = (_tsend - _CHAIN_LAST_SEND[0]) if is_chain else None
                if is_chain:
                    _CHAIN_LAST_SEND[0] = _tsend
                with self._opener(request, timeout=12) as response:
                    raw = response.read(2_000_001)
                if is_quote:   # B596: the next quote call also waits a little past this answer
                    type(self)._quote_next_allowed = max(type(self)._quote_next_allowed, time.monotonic() + self.QUOTE_AFTER_REPLY_SECONDS)
            if len(raw) > 2_000_000:
                raise DhanFeedError("Dhan response exceeds size limit")
            result = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                try:
                    _raw = exc.read(2000)
                except Exception:
                    _raw = b""
                note_answer(lane_of(endpoint), "auth", error_code(exc.code, _raw))
                raise DhanFeedError("Dhan token expired or data access not entitled") from None
            if exc.code == 429:
                _why = None
                try:   # B648: Dhan's error code (e.g. DH-904) and, for a chain, the gap since the previous chain send and candle calls in the last 1 s
                    _b = json.loads(exc.read(400).decode("utf-8", "replace") or "{}")
                    _code = str(_b.get("errorCode") or _b.get("error_code") or _b.get("status") or "?")[:12]
                except Exception:
                    _code = "?"
                try:
                    if is_chain:
                        _g = _gap_send
                        _gb = "gap?" if _g is None else ("gap<3.5" if _g < 3.5 else "gap<5" if _g < 5 else "gap<8" if _g < 8 else "gap8+")
                        _nh = sum(1 for x in _HIST_SENDS if time.monotonic() - x <= 1.0)
                        _why = ("code:" + _code, _gb, "c1s:%d" % min(_nh, 5))
                    else:
                        _why = ("code:" + _code,)
                except Exception:
                    _why = ("code:" + _code,)
                if is_chain:
                    note_chain_429(_gap_send, payload.get("Expiry") if isinstance(payload, dict) else None)   # B662
                count("q" if endpoint in ("/marketfeed/ltp", "/marketfeed/quote") else "ch" if is_chain else "c", is429=True, why=_why)   # B586 S5
            if exc.code == 429 and _urg:
                raise DhanRateLimitError("Dhan rate limit reached") from None   # B352: an urgent call never lengthens the shared cooldown
            if exc.code == 429:
                with self._rate_lock:
                    if is_chain:
                        DhanFeed._chain_retry_after = max(DhanFeed._chain_retry_after, time.monotonic() + self.RATE_LIMIT_COOLDOWN_SECONDS)
                    elif endpoint in ("/charts/intraday", "/charts/historical", "/charts/rollingoption"):
                        DhanFeed._history_retry_after = max(DhanFeed._history_retry_after, time.monotonic() + self.RATE_LIMIT_COOLDOWN_SECONDS)
                    else:
                        DhanFeed._retry_after = max(DhanFeed._retry_after, time.monotonic() + self.RATE_LIMIT_COOLDOWN_SECONDS)
                _rl = DhanRateLimitError("Dhan rate limit reached")
                if is_chain:
                    _rl.lane = "chain"   # B310: the gateway cools only the chain lane
                raise _rl from None
            category = ("upstream_http_5xx" if 500 <= exc.code < 600
                        else "upstream_http_4xx")
            _raw = b""
            try:
                _raw = exc.read(2000)
                body_detail = _error_fields(_raw)
            except Exception:
                body_detail = ""
            note_answer(lane_of(endpoint), "down" if exc.code >= 500 else "refused", error_code(exc.code, _raw))   # B702
            raise DhanUpstreamError(category, detail="HTTP %s %s" % (exc.code, body_detail)) from None
        except (urllib.error.URLError, TimeoutError):
            note_answer(lane_of(endpoint), "down", "कनेक्शन नहीं")   # B702
            raise DhanUpstreamError("upstream_transport", "Dhan market data request failed") from None
        except (ValueError, UnicodeError):
            note_answer(lane_of(endpoint), "down", "अधूरा जवाब")   # B702
            raise DhanUpstreamError("upstream_payload", "Dhan market data request failed") from None
        if not isinstance(result, dict):
            note_answer(lane_of(endpoint), "down", "अधूरा जवाब")
            raise DhanUpstreamError("upstream_payload", "Invalid Dhan response")
        if result.get("errorCode") or result.get("errorType"):
            note_answer(lane_of(endpoint), "refused", error_code(None, result))   # B702
            raise DhanUpstreamError("upstream_rejection",
                                    "Dhan rejected market data request; check entitlement and instrument",
                                    detail=_error_fields(result))
        note_answer(lane_of(endpoint))   # B702
        return result

    def batch_ltp(self, instruments):
        return self._batch_market_quote(instruments, "/marketfeed/ltp")

    def batch_quote(self, instruments):
        return self._batch_market_quote(instruments, "/marketfeed/quote")

    def _batch_market_quote(self, instruments, endpoint):
        """Fetch multiple instruments in one read-only request.

        Accepts an iterable of (exchange_segment, security_id) pairs.
        Callers must inspect the returned provider data for missing quotes and
        timestamps; a successful HTTP response is not proof of live pricing.
        """
        allowed = {"IDX_I", "NSE_EQ", "NSE_FNO", "BSE_EQ", "BSE_FNO", "BSE_I", "MCX_COMM"}
        if isinstance(instruments, (str, bytes, dict)):
            raise DhanFeedError("Instrument pairs required")
        payload = {}
        total = 0
        try:
            iterator = iter(instruments)
        except TypeError:
            raise DhanFeedError("Instrument pairs required") from None
        for instrument in iterator:
            if not isinstance(instrument, (tuple, list)) or len(instrument) != 2:
                raise DhanFeedError("Instrument pair required")
            segment, security_id = instrument
            if segment not in allowed:
                raise DhanFeedError("Exchange segment required")
            if isinstance(security_id, bool) or not (
                isinstance(security_id, int) or
                (isinstance(security_id, str) and security_id.isascii() and security_id.isdecimal())
            ):
                raise DhanFeedError("Valid Dhan security ID required")
            sid = int(security_id)
            if sid <= 0:
                raise DhanFeedError("Valid Dhan security ID required")
            ids = payload.setdefault(segment, [])
            if sid not in ids:
                ids.append(sid)
                total += 1
            if total > 1000:
                raise DhanFeedError("Too many instruments in one LTP request")
        if not total:
            raise DhanFeedError("At least one instrument required")
        return self._post(endpoint, payload)

    def ltp(self, exchange_segment, security_id):
        return self.batch_ltp([(exchange_segment, security_id)])

    def intraday(self, payload):
        if not isinstance(payload, dict) or not payload.get("securityId"):
            raise DhanFeedError("Dhan instrument mapping required")
        return self._post("/charts/intraday", payload)

    def historical(self, payload):
        if not isinstance(payload, dict) or not payload.get("securityId"):
            raise DhanFeedError("Dhan instrument mapping required")
        return self._post("/charts/historical", payload)

    OPTION_WAIT_MAX_SECONDS = 3.5
    OPTION_AFTER_REPLY_SECONDS = float(os.environ.get("BOTKING_CHAIN_AFTER_REPLY_S", "1.0"))   # B643: 3.0; B648: 1.0 - the 3 s wait did not lower the 429 share (3.7% -> 4.5%) and slowed the chains
    _option_inflight = 0
    _option_reply_ok_at = 0.0
    _option_last_start = 0.0

    def _option_slot(self):
        """B553: reserve the next 1-per-3 s option slot and wait for it (outside the lock) when it is <= 3.5 s away.
        Before, a call 1 s early raised DhanLocalPacingError at once, the gateway answered 429 and the runner slept 14 s."""
        with self._rate_lock:
            now = time.monotonic()
            wait = self._option_next_allowed - now
            if wait > self.OPTION_WAIT_MAX_SECONDS:
                raise DhanLocalPacingError(wait)
            type(self)._option_next_allowed = max(now, self._option_next_allowed) + self.OPTION_CHAIN_INTERVAL_SECONDS
        if wait > 0:
            time.sleep(wait)
        # B643 (owner 21 Dec "429 अभी ठीक करो": 51 chain 429s 09:19-11:19 at a 3.5 s send-to-send gap). Dhan counts a call when it
        # ARRIVES, and a slow answer or network jitter could put two arrivals < 3 s apart although we SENT them 3.5 s apart. Now one
        # chain/expiry call is in flight at a time, and the next also waits until OPTION_AFTER_REPLY_SECONDS after the last answer.
        t_ready = now + max(wait, 0)
        for _i in range(40):   # bounded by count, not by the clock (max ~10 s while another call is still out)
            with self._rate_lock:
                if DhanFeed._option_inflight <= 0 or time.monotonic() - DhanFeed._option_last_start > 30:
                    if _i:
                        t_ready = time.monotonic()
                    extra = DhanFeed._option_reply_ok_at - t_ready
                    DhanFeed._option_inflight = 1
                    DhanFeed._option_last_start = time.monotonic()
                    break
            time.sleep(0.25)
        else:
            raise DhanLocalPacingError(1.0)
        if extra > 0:
            time.sleep(min(extra, self.OPTION_AFTER_REPLY_SECONDS))

    def _option_done(self):
        with self._rate_lock:
            DhanFeed._option_inflight = 0
            DhanFeed._option_reply_ok_at = max(DhanFeed._option_reply_ok_at, time.monotonic() + self.OPTION_AFTER_REPLY_SECONDS)

    def option_expiries(self, underlying_segment, underlying_security_id):
        """Read-only broker-listed expiry dates, not guessed calendar expiries."""
        from datetime import date
        if underlying_segment not in ("IDX_I", "NSE_EQ", "BSE_I", "BSE_EQ"):
            raise DhanFeedError("Verified underlying segment required")
        if (type(underlying_security_id) is not int or underlying_security_id <= 0):
            raise DhanFeedError("Verified underlying security ID required")
        self._option_slot()
        try:
            response = self._post("/optionchain/expirylist", {
                "UnderlyingScrip": underlying_security_id,
                "UnderlyingSeg": underlying_segment,
            })
        finally:
            self._option_done()
        dates = response.get("data")
        if response.get("status") != "success" or not isinstance(dates,list):
            raise DhanFeedError("Dhan expiry list unavailable")
        parsed=[]
        for item in dates:
            if not isinstance(item,str):
                raise DhanFeedError("Invalid Dhan listed expiry")
            try: value=date.fromisoformat(item)
            except ValueError: raise DhanFeedError("Invalid Dhan listed expiry") from None
            if value.isoformat()!=item:raise DhanFeedError("Noncanonical Dhan expiry")
            if value >= date.today():parsed.append(item)
        return sorted(set(parsed))

    def option_chain(self, underlying_segment, underlying_security_id, expiry):
        """Read-only Dhan option-chain request; no broker fallback or order routing.

        Caller must verify the underlying against the instrument master and
        validate the returned chain before computing OI, PCR or max pain.
        """
        from datetime import date
        if underlying_segment not in ("IDX_I", "NSE_EQ", "BSE_I", "BSE_EQ"):
            raise DhanFeedError("Verified underlying segment required")
        if isinstance(underlying_security_id, bool) or not (
            isinstance(underlying_security_id, int) or
            (isinstance(underlying_security_id, str) and underlying_security_id.isascii()
             and underlying_security_id.isdecimal())
        ) or int(underlying_security_id) <= 0:
            raise DhanFeedError("Verified underlying security ID required")
        try:
            expiry_date = date.fromisoformat(expiry)
        except (TypeError, ValueError):
            raise DhanFeedError("Valid ISO expiry date required") from None
        if expiry_date < date.today():
            raise DhanFeedError("Expired option chain requested")
        # Dhan option-chain quota is stricter than LTP. Reject rapid requests
        # across instances rather than blocking the server worker or sleeping.
        self._option_slot()
        try:
            return self._post("/optionchain", {
                "UnderlyingScrip": int(underlying_security_id),
                "UnderlyingSeg": underlying_segment,
                "Expiry": expiry_date.isoformat(),
            })
        finally:
            self._option_done()

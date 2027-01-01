"""Separate B2 clone-only Oracle login gateway, SSK authenticated and read-only.

Never reuse/deploy the old V2 pilot or modify the running V1 service.
Owner operates this on 127.0.0.1:8002 behind a reviewed HTTPS proxy. No
market quote/candle endpoints or broker trading orders are added here.
"""
from __future__ import annotations
import hashlib

import hmac
import secrets
import tempfile
import urllib.parse
import urllib.request
import urllib.error
import json
import logging
import math
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone
import os
import stat
from pathlib import Path
from typing import Any, List, Optional
from pydantic import BaseModel
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse, Response

KEY_ENV = "BOTKING_CLONE_V2_SSK_FILE"
PROTOCOL = "botking-clone-v2"
DIAGNOSTIC_LOGGER = logging.getLogger("botking.clone.market")


def observed_trade_timestamp(value, *, now):
    """Dhan quote wall-clock IST; reject placeholders/future values, not old HIST.
    A trade timestamp is not a verified candle or independent LIVE vote.
    """
    if not isinstance(value, str):
        return None
    # Official quote examples use DD/MM/YYYY; retain legacy ISO wall time.
    # Neither the HTTP arrival time nor a placeholder is a trade timestamp.
    if type(now) not in (int,float) or not math.isfinite(now):
        return None
    for fmt, pattern in (
        ("%d/%m/%Y %H:%M:%S", r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}"),
        ("%Y-%m-%d %H:%M:%S", r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}"),
    ):
        if not re.fullmatch(pattern, value, flags=re.ASCII):
            continue
        try:
            stamp = datetime.strptime(value, fmt).replace(
                tzinfo=timezone(timedelta(hours=5, minutes=30))).timestamp()
            return stamp if 946684800 <= stamp <= now else None
        except (ValueError, OverflowError, OSError):
            return None
    return None


def private_ssk(path):
    """Load an operator-protected key without exposing bytes in logs."""
    if (type(path) is not str or not path.startswith("/home/opc/")
            or not Path(path).is_absolute() or ".." in Path(path).parts):
        raise ValueError("Clone V2 private SSK path required")
    p = Path(path)
    if (p.is_symlink() or not p.is_file() or p.parent.is_symlink()
            or stat.S_IMODE(p.parent.stat().st_mode) & 0o077
            or stat.S_IMODE(p.stat().st_mode) & 0o077
            or p.stat().st_size < 32 or p.stat().st_size > 1024):
        raise ValueError("Clone V2 private SSK missing or unprotected")
    key = p.read_bytes().strip()
    if len(key) < 32 or len(key) > 512 or any(c < 33 or c > 126 for c in key):
        raise ValueError("Clone V2 SSK format invalid")
    return key




class MarketCandles(BaseModel):
    symbol: str
    interval: int
    from_date: date
    to_date: date


class MarketUnderlying(BaseModel):
    symbol: str


class MarketOptionChain(BaseModel):
    symbol: str
    expiry: date


class MarketFuturesContext(BaseModel):
    symbol: str
    expiry: date


class MarketRequest(BaseModel):
    symbols: list


def load_equity_registry(path):
    """Validate independently; never trust app-supplied security IDs."""
    try:
        target = Path(path)
        if target.is_symlink() or target.stat().st_size > 4_000_000:
            return {}
        obj = json.loads(target.read_text(encoding="utf-8"))
        entries = obj["equities"]
        if (obj.get("schema_version") != 1 or obj.get("source") != "dhan_instrument_master"
                or not isinstance(entries, dict) or not 300 <= len(entries) <= 10000
                or obj.get("equity_count") != len(entries)):
            return {}
        out, used = {}, set()
        for symbol, row in entries.items():
            sid = row.get("security_id") if isinstance(row, dict) else None
            if (not isinstance(symbol, str) or not re.fullmatch(r"[A-Z0-9&_-]{1,32}", symbol)
                    or row.get("segment") != "NSE_EQ" or row.get("instrument") != "EQUITY"
                    or type(sid) is not int or sid <= 0 or sid in used):
                return {}
            used.add(sid)
            out[symbol] = ("NSE_EQ", sid)
        return out
    except (OSError, ValueError, TypeError, KeyError, UnicodeError):
        return {}


try:   # B661: the server knows the NSE holidays too (the installer puts the calendar beside this file)
    from v3_equity_session_calendar import known_trading_holiday
except ImportError:
    known_trading_holiday = None


def morning_price_warning(now, at, verdict_text="", holiday=None):
    """B702 (26 Dec): one line for Home from 08:30 to 15:45 of a trading day when the server's share prices are old (closed cadence is 5 minutes,
    so more than 15 minutes = they do not come; after 09:20 more than 3 minutes), else "". Shown only: nothing restarts, no order rule changes."""
    ist = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
    m = ist.hour * 60 + ist.minute
    holiday = known_trading_holiday if holiday is None else holiday
    if ist.weekday() >= 5 or not 8 * 60 + 30 <= m < 15 * 60 + 45 or (holiday is not None and holiday(ist)):
        return ""
    age = now - at if isinstance(at, (int, float)) and at > 0 else None
    if age is not None and age <= (180 if 9 * 60 + 20 <= m < 15 * 60 + 30 else 900):
        return ""
    old = ("%d घंटे" % (age / 3600) if age >= 3600 else "%d मिनट" % (age / 60)) if age is not None else ""
    return "⚠ शेयर भाव " + (old + " पुराने" if old else "नहीं आए") + (" • " + verdict_text if verdict_text else "")


_QUOTES_AT = {"m": None, "at": None}


def quotes_at(base):
    """The time written in quotes-latest.json; the file is read again only when it changed."""
    p = os.path.join(base, "quotes-latest.json")
    try:
        m = os.stat(p).st_mtime
        if _QUOTES_AT["m"] != (p, m):
            with open(p, encoding="utf-8") as fh:
                _QUOTES_AT.update(at=json.load(fh).get("at"), m=(p, m))
        return _QUOTES_AT["at"]
    except (OSError, ValueError, AttributeError):
        return None


def regular_session_now():
    """True during NSE regular hours (IST weekdays 09:15-15:35, never on a listed NSE holiday)."""
    ist = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    if ist.weekday() >= 5 or not (9, 15) <= (ist.hour, ist.minute) < (15, 35):
        return False
    try:
        return not (known_trading_holiday is not None and known_trading_holiday(ist))
    except (TypeError, ValueError):
        return True


def option_levels_expiry(now=None):
    """Epoch of today's 15:30 IST: unfilled averaging levels lapse at the close."""
    ist = timezone(timedelta(hours=5, minutes=30))
    cur = datetime.now(ist) if now is None else now.astimezone(ist)
    return cur.replace(hour=15, minute=30, second=0, microsecond=0).timestamp()


GATEWAY_MAX_RSS_MB = 380   # B454: the 945 MB server grew the gateway past 260 MB within minutes; systemd (Restart=on-failure) brings it back clean


def _rss_mb():
    try:
        with open("/proc/self/status", encoding="utf-8") as f:
            for ln in f:
                if ln.startswith("VmRSS:"):
                    return int(ln.split()[1]) / 1024.0
    except Exception:
        pass
    return 0.0


def _exit_mark(why):
    """B594 (owner 16 Dec): one line in exits.jsonl before the gateway stops on its own, so the report's RS line can say WHY it restarted
    (rss = its own RAM guard, stop = a normal systemd stop/restart). No line + a higher kernel oom_kill count = the kernel killed it."""
    try:
        import json as _j
        path = os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "exits.jsonl")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(_j.dumps({"t": int(time.time()), "s": "gw", "why": str(why)[:16]}, separators=(",", ":")) + "\n")
    except Exception:
        pass


def _start_rss_guard():
    try:   # B594: a normal stop (systemd restart / install) runs atexit; the RAM guard below uses os._exit and writes its own line
        import atexit
        atexit.register(_exit_mark, "stop")
    except Exception:
        pass

    def _loop():
        started = time.time()
        while True:
            time.sleep(60)
            try:
                _r = _rss_mb()
                if time.time() - started > 120 and _r > GATEWAY_MAX_RSS_MB:
                    _exit_mark("rss%d" % _r)
                    os._exit(3)   # non-zero exit -> systemd restarts only the gateway (a few seconds)
            except Exception:
                pass
    threading.Thread(target=_loop, name="rss-guard", daemon=True).start()


def _start_mem_profile():
    """B458 (owner 08 Dec): find the gateway memory leak without commands - every 10 min write the 5 biggest GROWING allocation sites (file:line) next to the RSS; the server report prints them."""
    if os.environ.get("BOTKING_MEMPROF", "0") != "1":   # B466: OFF by default - tracemalloc + snapshots ate ~500 MB on the 945 MB server (HTTP 504)
        return
    import json as _j
    import tracemalloc

    def _loop():
        tracemalloc.start(1)
        prev = None
        path = os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "mem-profile.json")
        while True:
            time.sleep(600)
            try:
                snap = tracemalloc.take_snapshot().filter_traces((tracemalloc.Filter(False, tracemalloc.__file__),))
                cur, _peak = tracemalloc.get_traced_memory()
                top = snap.compare_to(prev, "lineno")[:5] if prev is not None else snap.statistics("lineno")[:5]
                rows = [{"at": str(st.traceback[0].filename).split("/")[-1] + ":" + str(st.traceback[0].lineno), "kb": round(st.size / 1024.0),
                         "grow_kb": round(getattr(st, "size_diff", st.size) / 1024.0), "n": st.count} for st in top]
                with open(path, "w", encoding="utf-8") as f:
                    _j.dump({"at": int(time.time()), "rss_mb": round(_rss_mb()), "traced_mb": round(cur / 1048576.0, 1), "top": rows}, f)
                prev = snap
            except Exception:
                pass
    threading.Thread(target=_loop, name="mem-profile", daemon=True).start()


def create_app(*, key_bytes=None, market_feed_factory=None, market_registry=None,
               consent_config_factory=None, futures_master_factory=None):
    """Fail closed at startup if owner has not provisioned a protected key."""
    _real_server = key_bytes is None
    if key_bytes is None:
        key_bytes = private_ssk(os.environ.get(KEY_ENV))
        _start_rss_guard()   # B454: only the real server (key from the environment), never in tests
        _start_mem_profile()   # B458
    if (type(key_bytes) is not bytes or not 32 <= len(key_bytes) <= 512
            or any(c < 33 or c > 126 for c in key_bytes)):
        raise ValueError("Approved Clone V2 SSK required")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    try:   # B603 (owner 17 Dec, one pipe): mark who asked, so a phone request never reaches Dhan in market hours and DH splits by job
        try:
            from . import dhan_feed as _djob
        except ImportError:
            import dhan_feed as _djob

        @app.middleware("http")
        async def _mark_dhan_job(request, call_next):
            _tok = _djob.set_job("runner" if (request.headers.get("x-botking-lane", "") == "server") else "phone")
            try:
                return await call_next(request)
            finally:
                _djob.reset_job(_tok)
    except Exception:
        _djob = None


    indices = {"NIFTY": ("IDX_I", 13), "BANKNIFTY": ("IDX_I", 25),
               "SENSEX": ("IDX_I", 51)}
    registry = (market_registry if market_registry is not None else
                load_equity_registry(os.environ.get("BOTKING_CLONE_DHAN_REGISTRY",
                "/opt/bot-king-backups/registry-audit/dhan_equity_registry.json")))
    known = dict(registry)
    known.update(indices)
    _vix_id = 21   # B318: India VIX, read-only risk control for the paper auto-bot (not a dashboard index); the runner writes the real id from the scrip master
    try:
        _vd = json.loads(read_private_text("BOTKING_VIX_ID_FILE", "/home/opc/botking-clone-v2-private/vix-id.json", 4096))
        if isinstance(_vd.get("id"), int) and _vd["id"] > 0:
            _vix_id = _vd["id"]
    except Exception:
        pass
    known["INDIAVIX"] = ("IDX_I", _vix_id)
    # FINNIFTY is an options underlying (Dhan IDX_I/27), not a fourth
    # dashboard index. Keep it out of the three-index quote/candle lanes.
    option_known = dict(known)
    option_known["FINNIFTY"] = ("IDX_I", 27)
    market_lock = threading.Lock()
    market_cache = {}
    last_request = [0.0]
    merge_hook = {"fn": None, "take": None}   # B596: set by the paper engine - its next call's instruments ride in the quote batch
    QUOTE_GAP = float(os.environ.get("BOTKING_QUOTE_GAP_S", "1.25"))   # B596: same gap as the feed's own quote clock (was a separate 1.05 s)
    provider_cooldown_until = [0.0]
    chain_cooldown_until = [0.0]   # B310: a 429 on the option-chain/expiry lane only pauses that lane; quotes and candles keep flowing
    candles_cooldown_until = [0.0]   # B325: same for the candle (Data API) lane: a candle 429 no longer blocks quotes and paper entries
    quota_lock = threading.Lock()

    def quota_remaining(lane=None):
        with quota_lock:
            if lane == "chain":
                until = chain_cooldown_until[0]   # B662: only a chain 429 holds the chains; a price 429 holds only the prices
            elif lane == "candles":
                until = max(provider_cooldown_until[0], candles_cooldown_until[0])
            else:
                until = provider_cooldown_until[0]
            return max(0.0, until - time.monotonic())

    def quota_start(seconds=30, lane=None):
        with quota_lock:
            if lane == "chain":
                chain_cooldown_until[0] = max(chain_cooldown_until[0], time.monotonic() + seconds)
            elif lane == "candles":
                candles_cooldown_until[0] = max(candles_cooldown_until[0], time.monotonic() + seconds)
            else:
                provider_cooldown_until[0] = max(
                    provider_cooldown_until[0], time.monotonic() + seconds)

    def quota_guard(lane=None):
        remaining = quota_remaining(lane)
        if remaining > 0:
            raise HTTPException(429, "Clone Dhan provider cooldown",
                headers={"Retry-After": str(max(1, math.ceil(remaining))),
                         "X-BotKing-429-Stage": "PROVIDER_COOLDOWN"})

    def quota_error(exc):
        try:
            from .dhan_feed import DhanLocalPacingError, DhanCooldownError
        except ImportError:
            from dhan_feed import DhanLocalPacingError, DhanCooldownError
        if isinstance(exc, DhanLocalPacingError):
            stage, seconds = "LOCAL_PACING", exc.retry_seconds
        elif isinstance(exc, DhanCooldownError):
            stage, seconds = "PROVIDER_COOLDOWN", exc.retry_seconds
        else:
            quota_start(12, getattr(exc, "lane", None))
            stage, seconds = "PROVIDER_QUOTA", 12
        raise HTTPException(429, "Clone Dhan request deferred",
            headers={"Retry-After": str(seconds),
                     "X-BotKing-429-Stage": stage}) from None
    # Clone-owned candle single-flight and validated, date-scoped history cache.
    # Kept independent of V1 server and files; only successful nonempty bars.
    candle_cache = {}
    candle_cache_lock = threading.RLock()
    candle_miss_locks = tuple(threading.RLock() for _ in range(32))
    candle_cache_ttl_seconds = 180
    candle_cache_max_entries = 100

    def candle_cache_current(entry, interval, to_date, now=None):
        """During regular hours a cached response is reusable only while it
        still holds the newest CLOSED bar (live qualification needs the last
        completed bar <=90 s old). Outside hours the plain TTL applies."""
        now = time.time() if now is None else now
        ist = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
        if len(entry) < 3 or to_date != ist.date() or ist.weekday() > 4:
            return True
        opening = ist.replace(hour=9, minute=15, second=0, microsecond=0).timestamp()
        if not opening <= now < opening + 6 * 3600 + 20 * 60:
            return True
        width = int(interval) * 60
        grace = 4
        boundary = opening + ((now - opening) // width) * width
        if now - boundary < grace:
            boundary -= width
        if entry[2] < boundary + grace:
            return False
        last = entry[1].get("last_candle_timestamp")
        if (type(last) in (int, float) and last < boundary - width
                and now - entry[2] >= 5):
            return False
        return True

    def market_diagnostic(route, symbol, stage, category):
        """Fixed-enum diagnostics for mapped symbols; no payloads or credentials."""
        if (route not in ("quotes", "candles", "option_expiries", "option_chain")
                or symbol not in option_known
                or stage not in ("provider", "shape", "mapping", "validation", "cooldown")
                or category not in ("missing_segment", "missing_security_id",
                                    "invalid_price", "invalid_shape", "invalid_bars",
                                    "rate_limited", "auth_unavailable", "upstream_error",
                                    "upstream_http_4xx", "upstream_http_5xx",
                                    "upstream_transport", "upstream_payload",
                                    "upstream_rejection")):
            return
        DIAGNOSTIC_LOGGER.warning(
            "clone_market_diagnostic route=%s symbol=%s stage=%s category=%s",
            route, symbol, stage, category)

    # Clone-owned, optional browser-consent flow; NEVER borrow V1's HTTP auth.
    # Server must have a separately approved Dhan callback pointing here.
    consent_lock = threading.RLock()
    consent_pending = {"until": 0.0, "active": False}
    consent_cooldown_until = [0.0]

    def clone_oauth_config():
        if consent_config_factory is not None:
            return consent_config_factory()
        # Owner has retired V1 as a target app. Reuse its registered Dhan OAuth
        # redirect under an EXPLICIT Clone-only cutover setting. Changing the
        # broker developer-app callback or generating another app is unnecessary.
        if os.environ.get("BOTKING_CLONE_DHAN_CALLBACK_APPROVED") != "1":
            raise HTTPException(503, "Clone Dhan callback handoff not approved")
        callback = os.environ.get("BOTKING_CLONE_DHAN_CALLBACK_URL", "")
        expected = "https://botkingrajesh.duckdns.org/dhan/callback"
        if callback != expected:
            raise HTTPException(503, "Registered V1 callback handoff not configured")
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        app_id = os.environ.get("BOTKING_CLONE_DHAN_APP_ID", "").strip()
        secret = os.environ.get("BOTKING_CLONE_DHAN_APP_SECRET", "").strip()
        location = os.environ.get("BOTKING_CLONE_DHAN_TOKEN_FILE", "")
        if (not client or not app_id or not secret or
                not location.startswith("/home/opc/")):
            raise HTTPException(503, "Clone Dhan browser authorization not configured")
        return client, app_id, secret, Path(location)

    def clone_token_path(target):
        if (target.is_symlink() or not target.is_file() or
                stat.S_IMODE(target.stat().st_mode) & 0o077 or
                target.stat().st_uid != os.geteuid()):
            raise HTTPException(503, "Clone token storage is not secure")

    class NoBrokerRedirect(urllib.request.HTTPRedirectHandler):
        # Never forward any broker app secret or access token through a redirect.
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    def broker_json(request):
        try:
            with urllib.request.build_opener(
                urllib.request.ProxyHandler({}),
                urllib.request.HTTPSHandler(),
                NoBrokerRedirect()
            ).open(request, timeout=15) as response:
                if response.status != 200:
                    raise ValueError("Bad broker response")
                payload = response.read(100001)
            if len(payload) > 100000:
                raise ValueError("Oversized broker response")
            data = json.loads(payload)
            if not isinstance(data, dict):
                raise ValueError("Invalid broker response")
            return data
        except (urllib.error.URLError, OSError, ValueError, UnicodeError):
            raise HTTPException(502, "Dhan browser authorization unavailable") from None

    @app.post("/clone-v2/dhan/start")
    def clone_dhan_start(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        client, app_id, secret, target = clone_oauth_config()
        clone_token_path(target)
        with consent_lock:
            now = time.monotonic()
            if consent_pending["active"] and now < consent_pending["until"]:
                raise HTTPException(409, "Clone Dhan login already pending")
            if now < consent_cooldown_until[0]:
                raise HTTPException(429, "Clone consent request paced")
            consent_cooldown_until[0] = now + 8
            request = urllib.request.Request(
                "https://auth.dhan.co/app/generate-consent?"+
                urllib.parse.urlencode({"client_id": client}),
                headers={"app_id": app_id, "app_secret": secret,
                         "Accept": "application/json"},
                data=b"", method="POST")
            result = broker_json(request)
            consent = result.get("consentAppId")
            if not isinstance(consent, str) or not 1 <= len(consent) <= 200:
                raise HTTPException(502, "Dhan consent ID unavailable")
            consent_pending.update(active=True, until=time.monotonic()+300)
        login_url = ("https://auth.dhan.co/login/consentApp-login?"+
                     urllib.parse.urlencode({"consentAppId": consent}))
        return JSONResponse(
            {"login_url": login_url, "expires_in": 300,
             "live_orders_enabled": False}, headers={"Cache-Control": "no-store"})

    # Exact legacy Dhan redirect accepted by Clone only after HTTPS cutover.
    # Nginx exact-match /dhan/callback must route here, NOT V1 port 8000.
    @app.get("/dhan/callback", response_class=HTMLResponse)
    @app.get("/clone-v2/dhan/callback", response_class=HTMLResponse)
    def clone_dhan_callback(tokenId: Optional[str] = None):
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
        with consent_lock:
            now=time.monotonic()
            if not consent_pending["active"] or now >= consent_pending["until"]:
                raise HTTPException(403, "No active Clone Dhan authorization")
            # Single use, including failure: never replay tokenIds.
            consent_pending.update(active=False, until=0.0)
            if not isinstance(tokenId, str) or not 1 <= len(tokenId) <= 2048:
                raise HTTPException(400, "Invalid Dhan callback")
            client, app_id, secret, target = clone_oauth_config()
            clone_token_path(target)
            url=("https://auth.dhan.co/app/consumeApp-consent?"+
                 urllib.parse.urlencode({"tokenId": tokenId}))
            request=urllib.request.Request(url, headers={
                "app_id":app_id, "app_secret":secret, "Accept":"application/json"
            }, method="GET")
            result=broker_json(request)
            new_token=result.get("accessToken")
            expiry=result.get("expiryTime")
            if (not isinstance(new_token, str) or len(new_token) < 20
                    or str(result.get("dhanClientId")) != client):
                raise HTTPException(502, "Dhan authenticated account mismatch")
            try:
                from zoneinfo import ZoneInfo
                dt=datetime.fromisoformat(str(expiry).replace("Z","+00:00"))
                if dt.tzinfo is None:
                    dt=dt.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
                if dt.astimezone(timezone.utc) <= datetime.now(timezone.utc):
                    raise ValueError()
            except (ValueError, TypeError, OverflowError):
                raise HTTPException(502, "Dhan token expiry not verified") from None
            # Dhan callback success alone is not verified market permission.
            # Validate the new token against the official profile before replacing.
            verified=broker_json(urllib.request.Request(
                "https://api.dhan.co/v2/profile",
                headers={"access-token":new_token, "Accept":"application/json"},
                method="GET"))
            if str(verified.get("dhanClientId")) != client:
                raise HTTPException(502,"New Dhan token profile/account unverified")
            if str(verified.get("dataPlan","")).lower() != "active":
                raise HTTPException(424,"Dhan market-data subscription not active")
            # Atomic clone-private write; V1 token and V1 OAuth are untouched.
            temp=None
            st=target.stat()
            try:
                fd,temp=tempfile.mkstemp(prefix=".clone-dhan-token-", dir=str(target.parent))
                os.fchmod(fd, 0o600)
                os.fchown(fd, st.st_uid, st.st_gid)
                with os.fdopen(fd,"w",encoding="utf-8") as out:
                    out.write(new_token+chr(10))
                    out.flush()
                    os.fsync(out.fileno())
                os.replace(temp,target)
                temp=None
                directory_fd=os.open(str(target.parent),os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                raise HTTPException(503,"Clone private Dhan session could not be saved") from None
            finally:
                if temp is not None:
                    Path(temp).unlink(missing_ok=True)
        return HTMLResponse(
            "<!doctype html><html><head><meta name='referrer' content='no-referrer'></head>"+
            "<body><h2>BOT KING Clone: Dhan login successful</h2>"+
            "<p>Return to BOT KING Clone and press Connect Clone V2 (SSK). "+
            "Trading orders remain disabled.</p></body></html>",
            headers=headers)


    try:
        from .device_registry import DeviceRegistry, DeviceDisabled, RedeemLocked
    except ImportError:
        from device_registry import DeviceRegistry, DeviceDisabled, RedeemLocked
    devices = DeviceRegistry(os.environ.get("BOTKING_CLONE_DEVICES_FILE",
                                            "/home/opc/botking-clone-v2-private/devices.json"))

    try:
        from .pin_login import PinVault, PinLocked, PinInvalid
    except ImportError:
        from pin_login import PinVault, PinLocked, PinInvalid
    pin_vault = PinVault(os.environ.get("BOTKING_PIN_FILE",
                                        "/home/opc/botking-clone-v2-private/pin-vault.json"))

    def authorized(key):
        """Master key (SSK), a PIN-login session (master role) or an ENABLED per-device key passes. Returns the role."""
        if (isinstance(key, str) and len(key) <= 1024
                and hmac.compare_digest(key.encode("utf-8"), key_bytes)):
            return "master"
        if pin_vault.check(key) is not None:
            return "master"
        try:
            if devices.check(key) is not None:
                return "device"
        except DeviceDisabled:
            raise HTTPException(403, "DEVICE_DISABLED") from None
        raise HTTPException(403, "Clone V2 server access denied")

    def master_only(key):
        if authorized(key) != "master":
            raise HTTPException(403, "Master key required")

    class DeviceCodeBody(BaseModel):
        name: str = "Clone"
    globals()['DeviceCodeBody'] = DeviceCodeBody   # B256: FastAPI resolves string annotations from module globals

    class DeviceRedeemBody(BaseModel):
        code: str
    globals()['DeviceRedeemBody'] = DeviceRedeemBody   # B256: FastAPI resolves string annotations from module globals

    class DeviceSetBody(BaseModel):
        id: str
        enabled: Optional[bool] = None
        delete: bool = False
    globals()['DeviceSetBody'] = DeviceSetBody   # B256: FastAPI resolves string annotations from module globals

    @app.get("/clone-v2/whoami")
    def whoami(x_botking_key: Optional[str] = Header(default=None)):
        role = authorized(x_botking_key)
        return JSONResponse({"role": role, "live_orders_enabled": False}, headers={"Cache-Control": "no-store"})

    class PinSetBody(BaseModel):
        mobile: str
        pin: str
    globals()['PinSetBody'] = PinSetBody

    class PinLoginBody(BaseModel):
        mobile: str
        pin: str
        name: str = "Phone"
    globals()['PinLoginBody'] = PinLoginBody

    class PinRevokeBody(BaseModel):
        id: Optional[str] = None
        mobile: Optional[str] = None
    globals()['PinRevokeBody'] = PinRevokeBody

    @app.post("/clone-v2/pin/set")
    def pin_set(body: PinSetBody, x_botking_key: Optional[str] = Header(default=None)):
        """B287: master only. First time: SSK + mobile + new 6-digit PIN. Setting again resets the PIN and signs that mobile out."""
        master_only(x_botking_key)
        try:
            return JSONResponse(dict(pin_vault.set_pin(body.mobile, body.pin), ok=True), headers={"Cache-Control": "no-store"})
        except PinInvalid as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post("/clone-v2/pin/login")
    def pin_login(body: PinLoginBody):
        """B287: mobile + PIN -> revocable session key. Never returns the SSK."""
        try:
            out = pin_vault.login(body.mobile, body.pin, body.name)
        except PinLocked as exc:
            raise HTTPException(429, "Locked; try again in %d minutes" % max(1, (exc.seconds + 59) // 60),
                                headers={"Retry-After": str(exc.seconds)}) from None
        if out is None:
            raise HTTPException(403, "Mobile or PIN wrong")
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

    @app.get("/clone-v2/pin/sessions")
    def pin_sessions(x_botking_key: Optional[str] = Header(default=None)):
        master_only(x_botking_key)
        return JSONResponse(pin_vault.listing(), headers={"Cache-Control": "no-store"})

    @app.post("/clone-v2/pin/revoke")
    def pin_revoke(body: PinRevokeBody, x_botking_key: Optional[str] = Header(default=None)):
        """B287: master only. Sign one session out (lost phone) or remove a mobile and all its sessions."""
        master_only(x_botking_key)
        try:
            if body.id:
                pin_vault.revoke(body.id)
            elif body.mobile:
                pin_vault.remove_mobile(body.mobile)
            else:
                raise HTTPException(422, "id or mobile required")
        except KeyError:
            raise HTTPException(404, "Not found") from None
        return JSONResponse(pin_vault.listing(), headers={"Cache-Control": "no-store"})

    @app.post("/clone-v2/devices/code")
    def device_code(body: DeviceCodeBody, x_botking_key: Optional[str] = Header(default=None)):
        master_only(x_botking_key)
        try:
            return JSONResponse(devices.create_code(body.name), headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.post("/clone-v2/devices/redeem")
    def device_redeem(body: DeviceRedeemBody):
        try:
            out = devices.redeem(body.code)
        except RedeemLocked:
            raise HTTPException(429, "Too many wrong codes; wait 10 minutes") from None
        if out is None:
            raise HTTPException(403, "Code invalid or expired")
        return JSONResponse(out, headers={"Cache-Control": "no-store"})

    @app.get("/clone-v2/devices")
    def device_list(x_botking_key: Optional[str] = Header(default=None)):
        master_only(x_botking_key)
        return JSONResponse({"devices": devices.listing()}, headers={"Cache-Control": "no-store"})

    @app.post("/clone-v2/devices/set")
    def device_set(body: DeviceSetBody, x_botking_key: Optional[str] = Header(default=None)):
        master_only(x_botking_key)
        try:
            if body.delete:
                devices.delete(body.id)
            elif body.enabled is not None:
                devices.set_enabled(body.id, body.enabled)
            else:
                raise HTTPException(422, "enabled or delete required")
        except KeyError:
            raise HTTPException(404, "Device not found") from None
        return JSONResponse({"devices": devices.listing()}, headers={"Cache-Control": "no-store"})

    SERVER_ACTIONS = ("status", "update_now", "restart_runner", "restart_gateway", "restart_all",
                      "log_runner", "log_gateway", "log_updater", "replay_now")

    class ServerActionBody(BaseModel):
        action: str
    globals()['ServerActionBody'] = ServerActionBody

    def server_action_running(base):
        """B289: the updater writes server-action-running.json while it runs an action or an install (a stale marker older than 30 min is ignored)."""
        path = os.path.join(base, "server-action-running.json")
        try:
            if time.time() - os.path.getmtime(path) > 1800:
                return None
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {"action": "काम"}
        except (OSError, ValueError):
            return None

    @app.post("/clone-v2/server-action")
    def server_action(body: ServerActionBody, x_botking_key: Optional[str] = Header(default=None)):
        """B279: master-only, FIXED list of server actions. Only a request file is written; the root updater runs the whitelisted command. No shell, no orders, no keys."""
        master_only(x_botking_key)
        if body.action not in SERVER_ACTIONS:
            raise HTTPException(422, "Unknown action")
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        rid = "%d" % int(time.time() * 1000)
        target = os.path.join(base, "server-action-request.json")
        # B289: one job at a time - a second press must not overwrite the first or run beside a restart/update
        if os.path.exists(target) and time.time() - os.path.getmtime(target) < 1200:      # an untouched request older than 20 min is dead: allow a new one
            raise HTTPException(409, "BUSY_PENDING")
        busy = server_action_running(base)
        if busy:
            raise HTTPException(409, "BUSY_RUNNING:%s" % str(busy.get("action", ""))[:30])
        try:
            with open(target + ".tmp", "w", encoding="utf-8") as fh:
                json.dump({"id": rid, "action": body.action}, fh)
            os.replace(target + ".tmp", target)
        except OSError:
            raise HTTPException(503, "Request file not writable") from None
        return paper_json({"id": rid, "action": body.action, "queued": True, "note": "runs within about a minute"})

    @app.get("/clone-v2/server-action/result")
    def server_action_result(x_botking_key: Optional[str] = Header(default=None)):
        master_only(x_botking_key)
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        raw = read_private_text("BOTKING_ACTION_RESULT_FILE", os.path.join(base, "server-action-result.json"), 8192)
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            data = {"id": "", "action": "", "ok": False, "text": ""}
        pending = os.path.exists(os.path.join(base, "server-action-request.json"))
        data["pending"] = pending
        run = server_action_running(base)
        data["running"] = bool(run)
        if run:
            data["running_action"] = str(run.get("action", ""))[:40]
            data["running_since"] = run.get("since")
        return paper_json(data)

    def provider():
        if market_feed_factory is not None:
            return market_feed_factory()
        from dhan_feed import DhanFeed
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        location = os.environ.get("BOTKING_CLONE_DHAN_TOKEN_FILE", "")
        if not client or not location.startswith("/home/opc/"):
            raise HTTPException(503, "Clone Dhan credentials unavailable")
        target = Path(location)
        if (target.is_symlink() or not target.is_file()
                or stat.S_IMODE(target.stat().st_mode) & 0o077):
            raise HTTPException(503, "Clone Dhan token file unavailable")
        token = target.read_text(encoding="utf-8").strip()
        if not token:
            raise HTTPException(503, "Clone Dhan token unavailable")
        return DhanFeed(client, token)

    @app.get("/clone-v2/status")
    def status(x_botking_key: Optional[str] = Header(default=None)):
        # B292: the connect handshake accepts the master key, a PIN session AND an enabled per-device key (a CLONE phone's own key);
        # a disabled device gets DEVICE_DISABLED so the app can say so. Unknown or malformed keys: 403.
        authorized(x_botking_key)
        return JSONResponse(
            {"protocol": PROTOCOL, "authenticated": True, "read_only": True,
             "live_orders_enabled": False, "pipeline": "dhan-oracle-clone",
             "status": "ready"},
            headers={"Cache-Control": "no-store"})

    @app.get("/clone-v2/renewal-health")
    def renewal_health(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        # Explicitly provisioned metadata only. No token read, Dhan request,
        # timer execution, credential mutation or inference of renewal success.
        try:
            from .dhan_renewal_health import renewal_health_report
        except ImportError:
            from dhan_renewal_health import renewal_health_report
        rep = renewal_health_report(
            os.environ.get("BOTKING_CLONE_RENEWAL_EXPIRY_FILE") or "/home/opc/botking-clone-v2-private/dhan-expiry-view.json")   # B490: the mirrored expiry file (same trusted format) when the env is not set
        if rep.get("state") != "VALID" and os.environ.get("BOTKING_RENEWAL_FROM_KEEPER", "1") != "0":
            rep = keeper_renewal_view(rep)
        return JSONResponse(rep, headers={"Cache-Control": "no-store"})

    def keeper_renewal_view(rep, now=None):
        """B544 (owner 12 Dec): the B531 token keeper asks Dhan's own profile every 10 min and writes its verdict
        (dhan-token-health.json, no token in it). The old mirrored expiry stamp is no longer refreshed, so the doctor
        kept showing UNVERIFIED. A fresh keeper verdict with a future expiry is the real answer. Same contract keys."""
        now = time.time() if now is None else now
        path = os.environ.get("BOTKING_TOKEN_HEALTH_FILE", "/home/opc/botking-clone-v2-private/dhan-token-health.json")
        try:
            with open(path, "r", encoding="utf-8") as fh:
                kh = json.loads(fh.read(8193)[:8192])
            fresh = isinstance(kh.get("checked_at"), (int, float)) and 0 <= now - kh["checked_at"] < 45 * 60
            exp = datetime.fromisoformat(str(kh.get("expires_at"))).timestamp()
        except (OSError, ValueError, TypeError, AttributeError):
            return rep
        if not (fresh and kh.get("profile_ok") is True):
            return rep
        if exp <= now:
            return dict(rep, state="EXPIRED", metadata_verified=True)
        return dict(rep, state="VALID", metadata_verified=True)

    @app.get("/clone-v2/health")
    def health():
        # Health is not proof of authorization or live market data.
        return JSONResponse(
            {"status": "gateway_process_ready", "live_data_verified": False,
             "live_orders_enabled": False},
            headers={"Cache-Control": "no-store"})


    @app.post("/clone-v2/market/quotes")
    def market_quotes(body: MarketRequest,
                      x_botking_key: Optional[str] = Header(default=None),
                      x_botking_lane: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        symbols = body.symbols
        if (not isinstance(symbols, list) or not 1 <= len(symbols) <= 73
                or len(symbols) != len(set(s for s in symbols if isinstance(s, str)))
                or any(not isinstance(s, str) or s not in known for s in symbols)
                or sum(s not in indices for s in symbols) > 70):
            raise HTTPException(422, "Invalid or duplicate clone selection")
        selection = tuple(sorted(symbols))
        _ws_part = {}   # B586 S2: names already priced from live ticks when only the rest go to Dhan
        try:   # B440: every asked name has a live tick -> answered from the feed, no Dhan call (the runner's quote lane too)
            if regular_session_now() and ws_feed["obj"] is not None:
                # B586 S2 (owner 15 Dec): while the feed itself is live (a packet in the last 5 s) a name's last tick counts up to
                # WS_QUOTE_QUIET_S old - a share with no trade for a few seconds still has that price. Before, ONE of 57 names without a
                # tick in 3 s sent the whole batch to Dhan every 3 s (the quote lane's 429s). Feed not live -> the old 3 s rule.
                _alive = _ws_alive(ws_feed["obj"], time.time())
                _age = WS_QUOTE_QUIET_S if _alive else 3.0
                _qs, _miss = {}, []
                for _s in symbols:
                    _seg, _sid = known[_s]
                    _px = ws_px(_seg, _sid, _age)
                    if not _px:
                        _miss.append(_s)
                        continue
                    _q = {"symbol": _s, "ltp": float(_px), "source": "dhan", "freshness": "unverified"}
                    _row = ws_feed["obj"].row(str(_seg), str(_sid)) or {}
                    _pc = _row.get("pc")
                    if _pc:
                        _q["change_pct"] = round((_px / _pc - 1) * 100, 2)
                    if type(_row.get("t")) in (int, float):   # B586: when the tick arrived (a tick comes with a trade) - the table's trade-time field
                        _q.update(exchange_trade_timestamp=int(_row["t"]), timestamp_origin="DHAN_WS_TICK")
                    _qs[_s] = _q
                if _qs and not _miss:
                    dhan_count("wq")
                    return JSONResponse({"source": "dhan", "quotes": _qs, "unavailable": [], "freshness": "unverified",
                                         "live_orders_enabled": False, "feed": "ws"}, headers={"Cache-Control": "no-store"})
                if _qs and _alive and len(_miss) <= max(3, len(symbols) // 5):
                    # B586 S2: only the few names without a tick go to Dhan, at most once per WS_MISS_EVERY_S and never into a cooldown;
                    # otherwise they are listed unavailable and the runner keeps their last row.
                    dhan_count("wq")
                    _nw = time.monotonic()
                    if _nw - ws_miss_last[0] < WS_MISS_EVERY_S or quota_remaining() > 0:
                        return JSONResponse({"source": "dhan", "quotes": _qs, "unavailable": _miss, "freshness": "unverified",
                                             "live_orders_enabled": False, "feed": "ws"}, headers={"Cache-Control": "no-store"})
                    ws_miss_last[0] = _nw
                    _ws_part = _qs
                    symbols = _miss
                    selection = tuple(sorted(symbols))
        except Exception:
            _ws_part = {}
            symbols = body.symbols
            selection = tuple(sorted(symbols))   # any doubt -> the normal paths below

        def _with_ws(payload):
            if not _ws_part:
                return payload
            _all = dict(_ws_part)
            _all.update(payload.get("quotes") or {})
            return dict(payload, quotes=_all, unavailable=[x for x in body.symbols if x not in _all], feed="ws+rest")
        # B378: the phone's own quote polling (45 of 139 calls were Dhan 429s in 10 min, each one starting a 30 s cooldown for EVERY lane) is answered from the
        # server's own quote table when that table is <=4 s old and has every asked name - no extra Dhan call, same ltp / change / trade-time fields.
        try:
            if regular_session_now() and x_botking_lane != "server":
                _qp = os.environ.get("BOTKING_QUOTES_FILE", "/home/opc/botking-clone-v2-private/quotes-latest.json")
                _mt = os.stat(_qp).st_mtime
                if quote_cache["mt"] != _mt:
                    quote_cache["data"] = json.loads(read_private_text("BOTKING_QUOTES_FILE", _qp, 65536))
                    quote_cache["mt"] = _mt
                _qd = quote_cache["data"]
                if _qd.get("market_open") and 0 <= time.time() - float(_qd["at"]) <= 45:   # B396: was 8 s; the live table is 20-34 s old in market hours (owner report 11:52), so 8 s never hit and 96 of 185 phone quote calls were Dhan 429s that froze every lane for 30 s
                    _rows = _qd.get("rows") or {}
                    _qs = {}
                    for _s in symbols:
                        _r = _rows.get(_s)
                        if not isinstance(_r, dict) or type(_r.get("ltp")) not in (int, float) or not _r["ltp"] > 0 or carried_old(_r, 45):   # B587 33c
                            _qs = None
                            break
                        _q = {"symbol": _s, "ltp": float(_r["ltp"]), "source": "dhan", "freshness": "unverified"}
                        if type(_r.get("chg")) in (int, float):
                            _q["change_pct"] = _r["chg"]
                        if type(_r.get("ts")) in (int, float):
                            _q.update(exchange_trade_timestamp=_r["ts"], timestamp_origin="DHAN_QUOTE_LAST_TRADE_TIME")
                        _qs[_s] = _q
                    if _qs:
                        return JSONResponse(_with_ws({"source": "dhan", "quotes": _qs, "unavailable": [],
                                             "freshness": "unverified", "live_orders_enabled": False}),
                                            headers={"Cache-Control": "no-store"})
        except Exception:
            pass   # any doubt -> the normal Dhan path below
        with market_lock:
            now = time.monotonic()
            cache = market_cache.get(selection)
            # Only a COMPLETE three-index batch gets V1-parity 60s reuse.
            # Incomplete SENSEX/BANKNIFTY/NIFTY batches keep 20s recovery.
            full_index_batch = selection == tuple(sorted(indices))
            cache_ttl = (60 if full_index_batch and cache
                         and not cache[1].get("unavailable") else 20)
            # Regular hours: live qualification needs a last-trade stamp no
            # older than the newest completed bar, so reuse is capped at 10 s.
            if full_index_batch and regular_session_now():
                cache_ttl = min(cache_ttl, 10)
            # B263: the full roster batch (server quote lane, phones) is reused for 2 s in regular hours, not 20 s.
            if len(selection) >= 30 and regular_session_now():   # B604: roster batch is 39 now
                cache_ttl = min(cache_ttl, 2)
            if cache and 0 <= now - cache[0] < cache_ttl:
                return JSONResponse(_with_ws(cache[1]), headers={"Cache-Control": "no-store"})
            if quota_remaining() > 0:
                for sym in symbols:
                    market_diagnostic("quotes", sym, "cooldown", "rate_limited")
                quota_guard()
            # Queue legitimate authenticated quote selections inside the
            # existing server-wide lock instead of returning a spurious 429
            # when two phones/index/equity lanes arrive within 1.05 seconds.
            # Still issue at most one upstream batch per 1.05s and keep the
            # independent provider quota 429/30s cooldown fail-closed.
            spacing_remaining=QUOTE_GAP-(now-last_request[0])
            if 0 < spacing_remaining <= QUOTE_GAP:
                time.sleep(spacing_remaining)
                now=time.monotonic()
                quota_guard()
            last_request[0] = now
            try:
                feed = provider()
                # One request, same quota gate. Legacy injected feeds remain LTP-only.
                quote_reader = getattr(feed, "batch_quote", None)
                _mx, _mf = [], {}
                try:   # B596: open-trade options + live futures the paper poll needs ride in THIS call (one Dhan call, not two)
                    if callable(quote_reader) and merge_hook["fn"] is not None and regular_session_now():
                        _mx, _mf = merge_hook["fn"]([known[s] for s in symbols])
                except Exception:
                    _mx, _mf = [], {}
                dhan_count("qmq")
                try:
                    result = (quote_reader if callable(quote_reader) else feed.batch_ltp)([known[s] for s in symbols] + list(_mx))
                except Exception as _mex:
                    if _mx and type(_mex).__name__ not in ("DhanRateLimitError", "DhanCooldownError", "DhanLocalPacingError"):
                        merge_off[0] = time.monotonic() + 600   # the extras may have broken the call: no merging for 10 minutes
                    raise
                if _mx and merge_hook["take"] is not None:
                    merge_hook["take"](result, _mx, _mf)
            except HTTPException:
                raise
            except Exception as exc:
                try:
                    from .dhan_feed import DhanRateLimitError, DhanFeedError
                except ImportError:
                    from dhan_feed import DhanRateLimitError, DhanFeedError
                if (isinstance(exc, DhanFeedError) and
                        "token expired or data access not entitled" in str(exc)):
                    category="auth_unavailable"
                elif isinstance(exc, DhanRateLimitError):
                    category="rate_limited"
                else:
                    category=getattr(exc, "category", "upstream_error")
                    if category not in ("upstream_http_4xx", "upstream_http_5xx",
                                        "upstream_transport", "upstream_payload",
                                        "upstream_rejection", "upstream_error"):
                        category="upstream_error"
                for sym in symbols:
                    market_diagnostic("quotes", sym, "provider", category)
                if category=="auth_unavailable":
                    raise HTTPException(
                        424, "Dhan browser authorization or data permission required") from None
                if category=="rate_limited":
                    quota_error(exc)
                raise HTTPException(502, "Clone read-only Dhan quote unavailable",
                                    headers={"X-BotKing-Quote-Failure-Stage": "PROVIDER"}) from None
            if not isinstance(result, dict) or result.get("status") != "success" or not isinstance(result.get("data"), dict):
                for sym in symbols:
                    market_diagnostic("quotes", sym, "shape", "invalid_shape")
                raise HTTPException(502, "Invalid clone Dhan quote response",
                                    headers={"X-BotKing-Quote-Failure-Stage": "RESPONSE"})
            quotes = {}
            for symbol in symbols:
                seg, sid = known[symbol]
                segment_data=result["data"].get(seg)
                if not isinstance(segment_data, dict):
                    market_diagnostic("quotes", symbol, "mapping", "missing_segment")
                elif not isinstance(segment_data.get(str(sid)), dict):
                    market_diagnostic("quotes", symbol, "mapping", "missing_security_id")
                try:
                    raw = result["data"][seg][str(sid)]["last_price"]
                    if type(raw) not in (int, float) or not math.isfinite(raw) or raw <= 0:
                        market_diagnostic("quotes", symbol, "validation", "invalid_price")
                        continue
                    quotes[symbol] = {"symbol": symbol, "ltp": float(raw),
                                      "source": "dhan", "freshness": "unverified"}
                    if callable(quote_reader):
                        # B248: day change % from Dhan quote net_change (prev close = ltp - net_change).
                        nc = result["data"][seg][str(sid)].get("net_change")
                        if type(nc) in (int, float) and math.isfinite(nc):
                            prev = float(raw) - float(nc)
                            if prev > 0 and abs(nc / prev * 100) <= 50:
                                quotes[symbol]["change_pct"] = round(nc / prev * 100, 4)
                        stamp = observed_trade_timestamp(result["data"][seg][str(sid)].get("last_trade_time"), now=time.time())
                        if stamp is not None:
                            quotes[symbol].update(exchange_trade_timestamp=stamp,
                                timestamp_origin="DHAN_QUOTE_LAST_TRADE_TIME")
                except (KeyError, TypeError, ValueError, OverflowError):
                    if isinstance(segment_data, dict) and isinstance(segment_data.get(str(sid)), dict):
                        market_diagnostic("quotes", symbol, "validation", "invalid_price")
            if not quotes:
                # An HTTP-success Dhan payload containing empty segment objects
                # is not valid quote proof. Bound repeated upstream retries.
                # Do not substitute last-good/HIST prices or fabricated LIVE data.
                empty_segments = all(
                    isinstance(result["data"].get(known[sym][0]), dict)
                    and not result["data"][known[sym][0]]
                    for sym in symbols
                )
                if empty_segments:
                    quota_start()
                    raise HTTPException(502, "No validated clone quotes",
                                        headers={"Retry-After": "30",
                                                 "X-BotKing-Quote-Failure-Stage": "RESPONSE",
                                                 "X-BotKing-Quote-Response-State": "EMPTY_SEGMENTS"})
                raise HTTPException(502, "No validated clone quotes",
                                    headers={"X-BotKing-Quote-Failure-Stage": "RESPONSE"})
            payload = {"source": "dhan", "quotes": quotes,
                       "unavailable": [s for s in symbols if s not in quotes],
                       "freshness": "unverified", "live_orders_enabled": False}
            market_cache[selection] = (time.monotonic(), payload)
            # Share repeated selections across 1–4 phones, bounded by demand.
            if len(market_cache) > 16:
                market_cache.pop(min(market_cache, key=lambda k: market_cache[k][0]))
            return JSONResponse(_with_ws(payload), headers={"Cache-Control": "no-store"})


    @app.post("/clone-v2/market/verify")
    def market_verify(body: MarketUnderlying,
                      x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        if body.symbol not in registry:
            raise HTTPException(422, "Clone equity mapping not verified")
        return JSONResponse({"symbol": body.symbol, "source": "dhan_registry",
                             "verified": True, "live_orders_enabled": False},
                            headers={"Cache-Control": "no-store"})

    def provider_read_error(exc, unavailable_message):
        """Classify provider throttling without exposing credentials or responses."""
        try:
            from .dhan_feed import DhanRateLimitError, DhanFeedError
        except ImportError:
            from dhan_feed import DhanRateLimitError, DhanFeedError
        if isinstance(exc, DhanRateLimitError):
            quota_error(exc)
        if (isinstance(exc, DhanFeedError) and
                "token expired or data access not entitled" in str(exc)):
            raise HTTPException(
                424, "Dhan browser authorization or data permission required") from None
        extra = str(getattr(exc, "detail", "") or "")[:140]   # B309: Dhan's HTTP status/errorCode only (already stripped of token-like text)
        if extra:
            unavailable_message = unavailable_message + " [" + extra + "]"
        raise HTTPException(502, unavailable_message) from None


    @app.post("/clone-v2/market/candles")
    def market_candles(body: MarketCandles,
                       x_botking_key: Optional[str] = Header(default=None),
                       x_botking_lane: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        if (body.symbol not in known or body.interval not in (1, 5, 15, 25, 60)
                or body.from_date > body.to_date
                or (body.to_date - body.from_date).days > 5
                or body.to_date > datetime.now(timezone(timedelta(hours=5, minutes=30))).date()):
            raise HTTPException(422, "Invalid Clone Dhan candle selection")
        # B392 (owner 04 Dec 09:52): the phone no longer talks to Dhan for 1-minute candles. In market hours they come from the server's own candle file
        # (written by the signal runner, <=240 s old). Only when that file is stale / lacks the name does the old Dhan path below run.
        if (x_botking_lane != "server" and body.interval == 1 and os.environ.get("BOTKING_PHONE_DHAN", "0") != "1"
                and regular_session_now()):
            try:
                _cd = advice_file("BOTKING_CANDLES_FILE", "/home/opc/botking-clone-v2-private/candles-latest.json.gz", True)
                _at = _cd.get("at")
                _rows = (_cd.get("bars") or {}).get(body.symbol)
                # B395: the FILE may be fresh while this one name is not (share candles are fetched every 2nd sweep) - the name's own last bar must be <=180 s old, else the old Dhan path
                if (isinstance(_at, (int, float)) and 0 <= time.time() - _at <= 240 and isinstance(_rows, list) and _rows
                        and 0 <= time.time() - _rows[-1][0] <= 180):
                    _ist = timezone(timedelta(hours=5, minutes=30))
                    _bars = []
                    for _b in _rows:
                        _d = datetime.fromtimestamp(_b[0], _ist).date()
                        if body.from_date <= _d <= body.to_date:
                            _bars.append([int(_b[0]), float(_b[1]), float(_b[2]), float(_b[3]), float(_b[4]), float(_b[5])])
                    if _bars:
                        return JSONResponse({
                            "source": "dhan", "symbol": body.symbol, "interval": "1m", "bars": _bars,
                            "candle_origin": "DHAN_INTRADAY_TIMESTAMP", "last_candle_timestamp": _bars[-1][0],
                            "normalized_bars_sha256": hashlib.sha256(json.dumps(_bars, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest(),
                            "freshness": "historical_unverified", "served_from": "server_candles",
                            "live_orders_enabled": False}, headers={"Cache-Control": "no-store"})
            except Exception:
                pass   # any doubt -> the normal Dhan path below
        cache_key = (body.symbol, body.interval, body.from_date, body.to_date)
        # A lock stripe coalesces concurrent same-request misses across 1–4 phones.
        # Recheck inside lock so only one provider fetch runs for a matching key.
        miss_lock = candle_miss_locks[hash(cache_key) % len(candle_miss_locks)]
        with miss_lock:
            with candle_cache_lock:
                cached = candle_cache.get(cache_key)
                if (cached and 0 <= time.monotonic() - cached[0] < candle_cache_ttl_seconds
                        and candle_cache_current(cached, body.interval, body.to_date)):
                    return JSONResponse(cached[1], headers={"Cache-Control": "no-store"})
            segment, sid = known[body.symbol]
            instrument = "INDEX" if body.symbol in indices else "EQUITY"
            args = {"securityId": str(sid), "exchangeSegment": segment,
                    "instrument": instrument, "interval": str(body.interval),
                    "fromDate": body.from_date.isoformat() + " 09:15:00",
                    "toDate": (body.to_date + timedelta(days=1)).isoformat() + " 00:00:00"}
            try:
                quota_guard("candles")
                result = provider().intraday(args)
            except HTTPException:
                raise
            except Exception as exc:
                if getattr(exc, "lane", None) is None and type(exc).__name__ == "DhanRateLimitError":
                    quota_start(12, "candles")   # B325: only the candle lane waits
                    market_diagnostic("candles", body.symbol, "provider", "rate_limited")
                    raise HTTPException(429, "Clone Dhan request deferred",
                        headers={"Retry-After": "12", "X-BotKing-429-Stage": "PROVIDER_QUOTA"}) from None
                try:
                    from .dhan_feed import DhanRateLimitError, DhanFeedError
                except ImportError:
                    from dhan_feed import DhanRateLimitError, DhanFeedError
                category=("rate_limited" if isinstance(exc, DhanRateLimitError)
                          else "auth_unavailable" if isinstance(exc, DhanFeedError)
                          and "token expired or data access not entitled" in str(exc)
                          else getattr(exc, "category", "upstream_error"))
                if category not in ("rate_limited", "auth_unavailable",
                                    "upstream_http_4xx", "upstream_http_5xx",
                                    "upstream_transport", "upstream_payload",
                                    "upstream_rejection", "upstream_error"):
                    category="upstream_error"
                market_diagnostic("candles", body.symbol, "provider", category)
                provider_read_error(exc, "Clone Dhan candles unavailable")
            try:
                fields = ["timestamp", "open", "high", "low", "close", "volume"]
                arrays = [result[key] for key in fields]
                if (result.get("status") == "failure" or
                        any(not isinstance(v, list) for v in arrays) or
                        any(len(a) != len(arrays[0]) for a in arrays) or
                        len(arrays[0]) > 5000):
                    raise ValueError()
                bars = []
                for ts, op, high, low, close, vol in zip(*arrays):
                    if any(type(v) not in (int, float) for v in (ts, op, high, low, close, vol)):
                        raise ValueError()
                    vals = (float(ts), float(op), float(high), float(low), float(close), float(vol))
                    if (not all(math.isfinite(v) for v in vals) or ts <= 0
                            or min(op, high, low, close) <= 0 or vol < 0
                            or high < max(op, low, close) or low > min(op, high, close)):
                        raise ValueError()
                    bars.append([int(ts), float(op), float(high), float(low),
                                 float(close), float(vol)])
                if any(bars[i][0] >= bars[i + 1][0] for i in range(len(bars)-1)):
                    raise ValueError()
            except (KeyError, TypeError, ValueError, OverflowError):
                market_diagnostic("candles", body.symbol, "validation", "invalid_bars")
                raise HTTPException(502, "Clone Dhan candle response invalid") from None
            payload = {
                "source": "dhan", "symbol": body.symbol,
                "interval": str(body.interval) + "m", "bars": bars,
                "candle_origin": "DHAN_INTRADAY_TIMESTAMP",
                "last_candle_timestamp": bars[-1][0] if bars else None,
                # Hash of normalized broker OHLCV after shape validation.
                # It verifies transport equality only, never exchange freshness.
                "normalized_bars_sha256": hashlib.sha256(
                    json.dumps(bars, separators=(",",":"), allow_nan=False).encode("utf-8")
                ).hexdigest(),
                "freshness": "historical_unverified" if bars else "no_candles_available",
                "live_orders_enabled": False}
            if bars:
                with candle_cache_lock:
                    candle_cache[cache_key] = (time.monotonic(), payload, time.time())
                    if len(candle_cache) > candle_cache_max_entries:
                        candle_cache.pop(min(candle_cache, key=lambda k: candle_cache[k][0]))
            return JSONResponse(payload, headers={"Cache-Control": "no-store"})

    @app.post("/clone-v2/market/daily")
    def market_daily(body: MarketCandles,
                     x_botking_key: Optional[str] = Header(default=None)):
        """B255: read-only daily candles (up to ~1 year) for next-day scoring. interval is ignored."""
        authorized(x_botking_key)
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        if (body.symbol not in known or body.from_date > body.to_date
                or (body.to_date - body.from_date).days > 400 or body.to_date > today):
            raise HTTPException(422, "Invalid Clone Dhan daily selection")
        cache_key = ("daily", body.symbol, body.from_date, body.to_date)
        with candle_cache_lock:
            cached = candle_cache.get(cache_key)
            if cached and 0 <= time.monotonic() - cached[0] < 3600:
                return JSONResponse(cached[1], headers={"Cache-Control": "no-store"})
        segment, sid = known[body.symbol]
        args = {"securityId": str(sid), "exchangeSegment": segment,
                "instrument": "INDEX" if body.symbol in indices else "EQUITY",
                "expiryCode": 0, "fromDate": body.from_date.isoformat(),
                "toDate": body.to_date.isoformat()}
        try:
            quota_guard()
            result = provider().historical(args)
        except HTTPException:
            raise
        except Exception as exc:
            market_diagnostic("candles", body.symbol, "provider", "upstream_error")
            provider_read_error(exc, "Clone Dhan daily candles unavailable")
        try:
            fields = ["timestamp", "open", "high", "low", "close", "volume"]
            arrays = [result[key] for key in fields]
            if (any(not isinstance(v, list) for v in arrays)
                    or any(len(a) != len(arrays[0]) for a in arrays) or len(arrays[0]) > 600):
                raise ValueError()
            bars = []
            for ts, op, high, low, close, vol in zip(*arrays):
                vals = (float(ts), float(op), float(high), float(low), float(close), float(vol))
                if (not all(math.isfinite(v) for v in vals) or ts <= 0
                        or min(op, high, low, close) <= 0 or vol < 0):
                    raise ValueError()
                bars.append([int(ts), float(op), float(high), float(low), float(close), float(vol)])
            if any(bars[i][0] >= bars[i + 1][0] for i in range(len(bars) - 1)):
                raise ValueError()
        except (KeyError, TypeError, ValueError, OverflowError):
            market_diagnostic("candles", body.symbol, "validation", "invalid_bars")
            raise HTTPException(502, "Clone Dhan daily response invalid") from None
        payload = {"source": "dhan", "symbol": body.symbol, "interval": "1d", "bars": bars,
                   "freshness": "historical_unverified" if bars else "no_candles_available",
                   "live_orders_enabled": False}
        if bars:
            with candle_cache_lock:
                candle_cache[cache_key] = (time.monotonic(), payload, time.time())
        return JSONResponse(payload, headers={"Cache-Control": "no-store"})

    # ---- momentum shares, PAPER ONLY (owner 23 Dec): evening-only share prices for backend/momentum_paper.py; no order route ----
    class EqIds(BaseModel):
        ids: list = []
    globals()['EqIds'] = EqIds

    def _eq_evening(ids, most):
        """Security ids of NSE shares, and never on a weekday 08:45-15:45: the four traded names own the Dhan budget then."""
        n = datetime.now(timezone(timedelta(hours=5, minutes=30)))
        if n.weekday() < 5 and 8 * 60 + 45 <= n.hour * 60 + n.minute < 15 * 60 + 45:
            raise HTTPException(423, "Evening only")
        out = [str(x) for x in ids]
        if not 1 <= len(out) <= most or len(set(out)) != len(out) or any(not (x.isascii() and x.isdecimal() and 0 < int(x) < 10 ** 9) for x in out):
            raise HTTPException(422, "Invalid share ids")
        return out

    @app.post("/clone-v2/market/eq-quotes")
    def market_eq_quotes(body: EqIds, x_botking_key: Optional[str] = Header(default=None)):
        """Up to 1000 NSE shares in one quote call -> {id: [price, volume, open, high, low]}."""
        authorized(x_botking_key)
        ids = _eq_evening(body.ids, 1000)
        with market_lock:
            quota_guard()
            remain = QUOTE_GAP - (time.monotonic() - last_request[0])
            if 0 < remain <= QUOTE_GAP:
                time.sleep(remain)
            last_request[0] = time.monotonic()
            dhan_count("qeq")
            try:
                raw = provider().batch_quote([("NSE_EQ", int(x)) for x in ids])
            except HTTPException:
                raise
            except Exception as exc:
                provider_read_error(exc, "Share quotes unavailable")
        rows = ((raw or {}).get("data") or {}).get("NSE_EQ") if isinstance(raw, dict) and isinstance(raw.get("data"), dict) else None
        out = {}
        for x in ids:
            r = rows.get(x) if isinstance(rows, dict) else None
            if not isinstance(r, dict):
                continue
            o = r.get("ohlc") if isinstance(r.get("ohlc"), dict) else {}
            v = [r.get("last_price"), r.get("volume"), o.get("open"), o.get("high"), o.get("low")]
            v = [float(q) if type(q) in (int, float) and math.isfinite(q) and q >= 0 else 0.0 for q in v]
            if v[0] > 0:
                out[x] = v
        return paper_json({"quotes": out})

    @app.post("/clone-v2/market/eq-daily")
    def market_eq_daily(body: EqIds, x_botking_key: Optional[str] = Header(default=None)):
        """About one year of daily bars of one NSE share by security id (Dhan's daily list is adjusted for splits and bonuses). Not cached."""
        authorized(x_botking_key)
        sid = _eq_evening(body.ids, 1)[0]
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        quota_guard()
        try:
            r = provider().historical({"securityId": sid, "exchangeSegment": "NSE_EQ", "instrument": "EQUITY", "expiryCode": 0,
                                       "fromDate": (today - timedelta(days=399)).isoformat(), "toDate": (today + timedelta(days=1)).isoformat()})
        except HTTPException:
            raise
        except Exception as exc:
            provider_read_error(exc, "Share history unavailable")
        try:
            cols = [r[k] for k in ("timestamp", "open", "high", "low", "close", "volume")]
            if any(not isinstance(c, list) or len(c) != len(cols[0]) for c in cols) or len(cols[0]) > 600:
                raise ValueError()
            by = {}
            for b in zip(*cols):   # a day without a price, or the same day twice (the later one counts), must not cost the whole share
                q = [float(x) for x in b[1:]] if all(type(x) in (int, float) and math.isfinite(x) for x in b) else [0.0]
                if len(q) == 5 and min(q[:4]) > 0 and q[4] >= 0:
                    by[int(b[0])] = q
            bars = [[k] + by[k] for k in sorted(by)]
            if len(bars) < 0.95 * len(cols[0]):
                raise ValueError()
        except (KeyError, TypeError, ValueError, OverflowError):
            raise HTTPException(502, "Share history invalid") from None
        return paper_json({"bars": bars})

    @app.post("/clone-v2/market/futures/context")
    def market_futures_context(body: MarketFuturesContext,
                               x_botking_key: Optional[str] = Header(default=None)):
        """Mapped read-only NSE_FNO LTP. This is context, never a directional vote."""
        authorized(x_botking_key)
        ist_today=datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
        if body.symbol not in known or body.expiry < ist_today:
            raise HTTPException(422,"Unknown or expired futures underlying")
        # No operator-validated Dhan futures master means NO provider call.
        if futures_master_factory is None:
            raise HTTPException(503,"Dhan futures instrument master not provisioned")
        try:
            try:
                from .futures_context import select_verified_future, normalize_futures_ltp
            except ImportError:
                from futures_context import select_verified_future, normalize_futures_ltp
            rows=futures_master_factory()
            mapped=select_verified_future(rows,body.symbol,body.expiry)
        except (TypeError,ValueError,KeyError):
            mapped=None
        if mapped is None:
            raise HTTPException(422,"Unique verified Dhan futures contract unavailable")
        with market_lock:
            now=time.monotonic()
            quota_guard()
            remain=QUOTE_GAP-(now-last_request[0])
            if 0 < remain <= QUOTE_GAP:
                time.sleep(remain)
                quota_guard()
            last_request[0]=time.monotonic()
            dhan_count("qfu")   # B596
            try:
                raw=provider().ltp("NSE_FNO",mapped["security_id"])
            except HTTPException:
                raise
            except Exception as exc:
                try:
                    from .dhan_feed import DhanRateLimitError
                except ImportError:
                    from dhan_feed import DhanRateLimitError
                if isinstance(exc,DhanRateLimitError):
                    quota_error(exc)
                raise HTTPException(502,"Dhan futures quote unavailable") from None
        context=normalize_futures_ltp(raw,mapped)
        if context is None:
            raise HTTPException(502,"Dhan futures quote shape unverified")
        return JSONResponse(context,headers={"Cache-Control":"no-store"})

    # B596: the same chain / expiry list asked again soon is answered from memory (option lane = 1 call per 3.3 s); small and bounded
    CHAIN_CACHE_S = float(os.environ.get("BOTKING_CHAIN_CACHE_S", "20"))
    EXPIRY_CACHE_S = float(os.environ.get("BOTKING_EXPIRY_CACHE_S", "1800"))
    chain_memo = {}   # key -> (monotonic, payload dict)

    def chain_memo_get(key, ttl):
        hit = chain_memo.get(key)
        if hit and 0 <= time.monotonic() - hit[0] < ttl:
            dhan_count("cm")   # report: chain/expiry answered from memory
            return hit[1]
        return None

    def chain_memo_put(key, payload):
        _now = time.monotonic()
        chain_memo[key] = (_now, payload)
        if len(chain_memo) > 60:   # RAM: an old chain is useless after CHAIN_CACHE_S - drop those first
            for _k in [k for k, v in list(chain_memo.items()) if k[0] == "ch" and _now - v[0] >= CHAIN_CACHE_S]:
                chain_memo.pop(_k, None)
        if len(chain_memo) > 300:
            for _k in sorted(chain_memo, key=lambda k: chain_memo[k][0])[:100]:
                chain_memo.pop(_k, None)

    def chain_label(name):
        try:
            try:
                from . import dhan_feed as _df
            except ImportError:
                import dhan_feed as _df
            _df.CHAIN_LABEL.name = name
        except Exception:
            pass

    @app.post("/clone-v2/market/options/expiries")
    def market_option_expiries(body: MarketUnderlying,
                               x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        if body.symbol not in option_known or option_known[body.symbol][0] not in ("IDX_I", "BSE_I", "NSE_EQ"):
            raise HTTPException(422, "Unmapped Clone option underlying")
        _memo = chain_memo_get(("exp", body.symbol, datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()), EXPIRY_CACHE_S)
        if _memo is not None:
            return JSONResponse(_memo, headers={"Cache-Control": "no-store"})
        try:
            quota_guard("chain")
            chain_label(body.symbol)   # B662
            dates = provider().option_expiries(*option_known[body.symbol])
        except HTTPException:
            raise
        except Exception as exc:
            provider_read_error(exc, "Clone Dhan option expiry unavailable")
        if not isinstance(dates, list) or not dates:
            raise HTTPException(422, "No verified Clone listed expiry")
        _pay = {"source": "dhan", "symbol": body.symbol, "expiries": dates, "live_orders_enabled": False}
        chain_memo_put(("exp", body.symbol, datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()), _pay)
        return JSONResponse(_pay, headers={"Cache-Control": "no-store"})

    @app.post("/clone-v2/market/options/chain")
    def market_option_chain(body: MarketOptionChain,
                            x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        if (body.symbol not in option_known or
                option_known[body.symbol][0] not in ("IDX_I", "BSE_I", "NSE_EQ") or
                body.expiry < datetime.now(timezone(timedelta(hours=5, minutes=30))).date()):
            raise HTTPException(422, "Invalid Clone option underlying or expiry")
        _memo = chain_memo_get(("ch", body.symbol, body.expiry.isoformat()), CHAIN_CACHE_S)
        if _memo is not None:
            return JSONResponse(_memo, headers={"Cache-Control": "no-store"})
        try:
            try:
                from .dhan_option_metrics import (calculate_option_metrics, listed_atm_window,
                                                  OptionMetricsUnavailable)
            except ImportError:
                from dhan_option_metrics import (calculate_option_metrics, listed_atm_window,
                                                 OptionMetricsUnavailable)
            quota_guard("chain")
            chain_label(body.symbol)   # B662: a 429 on this call is recorded with its name
            raw = provider().option_chain(*option_known[body.symbol], body.expiry.isoformat())
            _got_at = time.time()
            metrics = calculate_option_metrics(raw)
            raw_data = raw.get("data", {})
            spot = raw_data.get("last_price") if isinstance(raw_data, dict) else None
            window, window_status = None, "underlying_spot_unavailable"
            if type(spot) in (int, float) and math.isfinite(spot) and spot > 0:
                window_status = "listed_window_unavailable"
                try:
                    window = listed_atm_window(raw, spot=spot, wings=10)
                    window_status = "available"
                except OptionMetricsUnavailable:
                    pass
        except HTTPException:
            raise
        except Exception as exc:
            provider_read_error(exc, "Clone Dhan option chain unavailable")
        _pay = {"source": "dhan", "symbol": body.symbol,
                "expiry": body.expiry.isoformat(), **metrics,
                "atm_window": window, "atm_window_status": window_status,
                "fetched_at": round(_got_at, 1),   # B662: when DHAN answered - a copy from memory keeps its true age
                "live_orders_enabled": False}
        chain_memo_put(("ch", body.symbol, body.expiry.isoformat()), _pay)
        return JSONResponse(_pay, headers={"Cache-Control": "no-store"})

    # ---- B252: read-only index-FUTURE 1m/5m candles (analysis only; no orders) ----
    class MarketFuturesCandles(BaseModel):
        underlying: str
        interval: int
        from_date: date
        to_date: date
    globals()['MarketFuturesCandles'] = MarketFuturesCandles   # B256: FastAPI resolves string annotations from module globals

    futures_file_cache = {"mtime": None, "data": {}}

    def future_contract(underlying):
        path = os.environ.get("BOTKING_FUTURES_CONTRACTS",
                              "/home/opc/botking-clone-v2-private/futures-contracts.json")
        try:
            mtime = os.stat(path).st_mtime
            if futures_file_cache["mtime"] != mtime:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                futures_file_cache["data"] = data.get("futures", {}) if isinstance(data, dict) else {}
                futures_file_cache["mtime"] = mtime
        except (OSError, ValueError):
            return None
        row = futures_file_cache["data"].get(underlying)
        if (isinstance(row, list) and len(row) == 4 and isinstance(row[0], str)
                and type(row[1]) is int and isinstance(row[3], str)):
            return {"seg": row[0], "sid": row[1], "lot": row[2], "expiry": row[3]}
        return None

    @app.post("/clone-v2/market/futures/candles")
    def market_futures_candles(body: MarketFuturesCandles,
                               x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        if (not re.fullmatch(r"[A-Z0-9&-]{1,20}", body.underlying) or body.interval not in (1, 5)   # B260: roster shares too; the contract list decides
                or body.from_date > body.to_date or (body.to_date - body.from_date).days > 5
                or body.to_date > datetime.now(timezone(timedelta(hours=5, minutes=30))).date()):
            raise HTTPException(422, "Invalid futures candle selection")
        contract = future_contract(body.underlying)
        if contract is None:
            raise HTTPException(422, "Futures contract not in server list yet")
        args = {"securityId": str(contract["sid"]), "exchangeSegment": contract["seg"],
                "instrument": "FUTIDX" if body.underlying in ("NIFTY", "BANKNIFTY", "SENSEX") else "FUTSTK",
                "interval": str(body.interval),
                "fromDate": body.from_date.isoformat() + " 09:15:00",
                "toDate": (body.to_date + timedelta(days=1)).isoformat() + " 00:00:00"}
        try:
            quota_guard("candles")   # B564: futures candles are the Data API lane - a quote/chain cooldown no longer blocks them
            try:
                result = provider().intraday(dict(args, oi=True))   # B253: ask for open interest too
            except HTTPException:
                raise
            except Exception as _e1:
                if type(_e1).__name__ in ("DhanRateLimitError", "DhanCooldownError", "DhanLocalPacingError"):
                    raise
                result = provider().intraday(args)                  # provider refused the OI flag: plain candles
        except HTTPException:
            raise
        except Exception as exc:
            if getattr(exc, "lane", None) is None and type(exc).__name__ == "DhanRateLimitError":
                quota_start(12, "candles")   # B564: a futures-candle 429 pauses only the candle lane (was the 12 s global pause for quotes, chains and paper prices too)
                raise HTTPException(429, "Clone Dhan request deferred",
                    headers={"Retry-After": "12", "X-BotKing-429-Stage": "PROVIDER_QUOTA"}) from None
            provider_read_error(exc, "Clone Dhan futures candles unavailable")
        oi_series = None
        try:
            raw_oi = result.get("open_interest")
            if (isinstance(raw_oi, list) and len(raw_oi) == len(result.get("timestamp") or ())
                    and all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in raw_oi)):
                oi_series = [float(v) for v in raw_oi]
        except Exception:
            oi_series = None
        try:
            fields = ["timestamp", "open", "high", "low", "close", "volume"]
            arrays = [result[k] for k in fields]
            if (result.get("status") == "failure" or any(not isinstance(v, list) for v in arrays)
                    or any(len(a) != len(arrays[0]) for a in arrays) or len(arrays[0]) > 5000):
                raise ValueError()
            bars = []
            for ts, op, high, low, close, vol in zip(*arrays):
                vals = (ts, op, high, low, close, vol)
                if (any(type(v) not in (int, float) for v in vals)
                        or not all(math.isfinite(v) for v in vals) or ts <= 0
                        or min(op, high, low, close) <= 0 or vol < 0
                        or high < max(op, low, close) or low > min(op, high, close)):
                    raise ValueError()
                bars.append([int(ts), float(op), float(high), float(low), float(close), float(vol)])
            if any(bars[i][0] >= bars[i + 1][0] for i in range(len(bars) - 1)):
                raise ValueError()
        except (KeyError, TypeError, ValueError, OverflowError):
            raise HTTPException(502, "Clone Dhan futures candle response invalid") from None
        return JSONResponse({"source": "dhan", "underlying": body.underlying, "expiry": contract["expiry"],
                             "interval": body.interval, "bars": bars, "oi": oi_series, "live_orders_enabled": False},
                            headers={"Cache-Control": "no-store"})

    # ---- B244: server-side PAPER position manager (no orders of any kind) ----
    try:
        from .server_paper_positions import LIVE_ORDERS_ENABLED, PaperBooks, PaperEngine, scenarios as paper_scenarios
        from . import morning_pick as mpick
        from . import night_five as nfive   # B712
        from . import one_way_day as oneway   # B721
        from . import side_share as sideshare   # B729
        from . import today_move as todaymove   # B739
        from . import rules_book as rbook   # B724
        from . import hold_all as holdall   # B726
    except ImportError:
        from server_paper_positions import LIVE_ORDERS_ENABLED, PaperBooks, PaperEngine, scenarios as paper_scenarios
        import morning_pick as mpick
        import night_five as nfive
        import one_way_day as oneway
        import side_share as sideshare
        import today_move as todaymove
        import rules_book as rbook
        import hold_all as holdall
    paper = PaperEngine(os.environ.get("BOTKING_PAPER_STATE_FILE"))
    # B667 (owner 23 Dec 12:59 "हाँ, जोड़ दो"): the 09:31 version trades in a paper book of its own, beside the old four-name bot. Two books, so an open
    # trade, a limit or a loss of one never stops the other, and the two results never mix. Hand trades and board taps are in the first book as always.
    paper_m9 = PaperEngine((os.environ["BOTKING_PAPER_STATE_FILE"] + ".m931.json") if os.environ.get("BOTKING_PAPER_STATE_FILE") else None)
    paper_five = PaperEngine((os.environ["BOTKING_PAPER_STATE_FILE"] + ".top5.json") if os.environ.get("BOTKING_PAPER_STATE_FILE") else None)   # B675: the five shares of every day, a third book for the same reason
    paper_strict = PaperEngine((os.environ["BOTKING_PAPER_STATE_FILE"] + ".strict.json") if os.environ.get("BOTKING_PAPER_STATE_FILE") else None)   # B723: the 09:31 shares that pass both conditions
    books = PaperBooks(paper, paper_m9, paper_five, paper_strict)
    m9 = {"bot": None, "five": None, "strict": None, "ow": None, "ss": None, "tm": None}

    def m9_base():
        return os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")

    class PaperOpen(BaseModel):
        symbol: str
        side: str
        qty: int
        entry: float
        stop: float
        target: Optional[float] = None
    globals()['PaperOpen'] = PaperOpen   # B256: FastAPI resolves string annotations from module globals

    class PaperClose(BaseModel):
        id: str
        price: Optional[float] = None
    globals()['PaperClose'] = PaperClose   # B256: FastAPI resolves string annotations from module globals

    def paper_json(payload):
        payload = dict(payload)
        payload["live_orders_enabled"] = False
        return JSONResponse(payload, headers={"Cache-Control": "no-store"})

    @app.get("/clone-v2/paper/heartbeat")
    def paper_heartbeat(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        return paper_json(paper.heartbeat())

    @app.get("/clone-v2/paper/report")
    def paper_report(days: int = 5, period: str = "day", mode: Optional[str] = None, x_botking_key: Optional[str] = Header(default=None)):
        """B271/B272: paper trade summary per day / week / month (wins, losses, stop-loss/target, net P&L); mode=PAPER or LIVE."""
        authorized(x_botking_key)
        return paper_json(paper.report(days, period, mode if mode in ("PAPER", "LIVE") else None))

    @app.get("/clone-v2/paper/book")
    def paper_book(day: Optional[str] = None, x_botking_key: Optional[str] = Header(default=None)):
        """B272: the order book for one IST day (default today) plus every open order, each with its status."""
        authorized(x_botking_key)
        book = paper.orders(day)
        try:   # B347: every order says whether the auto-bot or the owner's hand placed it (phone shows them apart)
            _ids = set(app.state.auto_bot.taken_ids())   # B644: never waits > 2 s for the bot's lock (phone TIMEOUTs 10:49-12:09)
            _steps = app.state.auto_bot.step_ids()   # B710: which of them the 1-3-6 rule took with 3 or 6 lots
            for _o in (book.get("orders") or []):
                if isinstance(_o, dict):
                    _o["bot"] = _o.get("id") in _ids
                    _o["step"] = _steps.get(_o.get("id"), 0)
            book["bot_day"] = app.state.auto_bot.hold_view()   # B710: the stop button of Home's top card
        except Exception:
            pass
        return paper_json(book)

    @app.get("/clone-v2/paper/review")
    def paper_review(id: Optional[str] = None, limit: int = 30, x_botking_key: Optional[str] = Header(default=None)):
        """B312: why each closed paper trade won or lost + which entry signals were right/wrong + a scoreboard (display only)."""
        authorized(x_botking_key)
        b = getattr(app.state, "brain_memory", None)
        if b is None:
            return paper_json({"ok": False, "reason": "NO_MEMORY_BANK"})
        try:
            try:
                from . import trade_review as tr
            except ImportError:
                import trade_review as tr
            rows = b.closed_rows(limit=max(1, min(int(limit), 200)), pid=id)
            reviews = [r for r in (tr.review_row(x) for x in rows) if r]
            allrows = b.closed_rows(limit=200)
            return paper_json({"ok": True, "reviews": reviews[:30], "scoreboard": tr.scoreboard([tr.review_row(x) for x in allrows]),
                               "min_sample": tr.MIN_SAMPLE})
        except Exception as exc:
            return paper_json({"ok": False, "reason": type(exc).__name__})

    @app.get("/clone-v2/paper/cards")
    def paper_cards(x_botking_key: Optional[str] = Header(default=None)):
        """B304: server-built dashboard blocks (display only); the phone paints them as they are."""
        authorized(x_botking_key)
        try:
            from . import server_cards as _sc
        except ImportError:
            import server_cards as _sc
        try:
            _bot_ids = app.state.auto_bot.taken_ids()   # B644
        except Exception:
            _bot_ids = []
        _od = paper.orders()
        payload = _sc.build(_od, time.time(), paper.price_age(), _bot_ids)
        try:   # B327: the live pool board rides along with the cards the phone already fetches (no new route, no new poller)
            payload["board"] = app.state.auto_bot.board()
        except Exception:
            pass
        try:   # B712: today's five names (or why the old four), each one's day, and tomorrow's list
            payload["night5"] = app.state.auto_bot.night_view()
        except Exception:
            pass
        try:   # B346: the 11-name pick board (display); the one-tap trade is POST /clone-v2/auto/take
            payload["picks"] = app.state.auto_bot.picks_payload()
        except Exception:
            pass
        try:   # B721: the separate paper line "एक तरफ़ा दिन"
            if m9["ow"] is not None:
                payload["oneway"] = m9["ow"].view()
        except Exception:
            pass
        try:   # B729: rule 18, the separate paper line "60-70% जिस तरफ़"
            if m9["ss"] is not None:
                payload["side70"] = m9["ss"].view()
        except Exception:
            pass
        try:   # B739: rule 19, the separate paper line "आज की चाल"
            if m9["tm"] is not None:
                payload["today"] = m9["tm"].view()
        except Exception:
            pass
        try:   # B667: the 09:31 version's page (chosen names, tomorrow's list, hedge record, paper check)
            if m9["bot"] is not None:
                payload["morning"] = m9["bot"].view()
        except Exception:
            pass
        try:   # B724: every rule with its fixed number, today, total and what is open - one count for Home, the report and the crypto page
            payload["rules"] = rules_payload(_bot_ids, _od)
        except Exception:
            pass
        return paper_json(payload)

    hold_all = holdall.HoldAll(m9_base())   # B726: one button over every new paper trade; off until the owner presses
    app.state.hold_all = hold_all

    class HoldAllIn(BaseModel):
        on: bool
    globals()['HoldAllIn'] = HoldAllIn

    @app.post("/clone-v2/rules/hold")
    def rules_hold(body: HoldAllIn, x_botking_key: Optional[str] = Header(default=None)):
        """B726: no new paper trade of any rule / let them trade again. Open trades, records, Demo, the shares held and trades by hand are not touched."""
        authorized(x_botking_key)
        try:
            got = hold_all.set(body.on)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        if got["on"]:
            try:
                app.state.auto_bot.drop_waiting()
            except Exception:
                pass
        return paper_json(got)

    _rules_svc = {"at": 0.0, "rows": None, "fund": None}
    RULES_SVC_S = 10.0   # the services' files (hold, crypto, Demo) are read again at most this often; only the finished rows stay in memory, never a parsed file

    def rules_payload(ids=None, orders=None, full=False):
        """B724: rules_book.collect with what this process already holds; the crypto / Demo services and the shares-held book come from their own state files. Read only."""
        now, au = time.time(), app.state.auto_bot
        base, inp = m9_base(), {}
        if full or _rules_svc["rows"] is None or not 0 <= now - _rules_svc["at"] < RULES_SVC_S:
            src = {"hold": mpick.read_json(os.path.join(base, "momentum-paper.json")), "crypto": mpick.read_json(os.path.join(base, "crypto", "state.json")),
                   "demo": mpick.read_json(os.path.join(base, "delta-demo", "state.json")), "delta": mpick.read_json(os.path.join(base, "delta-rules", "state.json"))}
            _rules_svc.update(at=now, rows=rbook.service_rows(src, now), fund=rbook._fund_safe(src, now))   # B732
            if full:
                inp.update(src)
        inp["svc"], inp["fund"] = _rules_svc["rows"], _rules_svc["fund"]
        inp["stop"] = hold_all.view()
        nv = au.night_view()
        inp["main"] = {"on": au.cfg.get("enabled"), "ids": au.taken_ids() if ids is None else ids, "taps": au.tap_ids(), "orders": (orders or paper.orders())["orders"], "duel": au.state.get("duel"), "held": au.held(),
                       "l136": (au.duel() or {}).get("l136") or au._step_view(now), "names": nv.get("names"), "old4": not nv.get("five"), "why": nv.get("why"), "next": {k: (nv.get("next") or {}).get(k) for k in ("for", "names", "why")} if nv.get("next") else None,
                       "sw": au.switches(), "run": au.loss_run(now), "shut": au.side_shut(now), "unm": nfive.unmeasured(auto_night5(), mpick.day_of(now))}
        for key, slot in (("strict", "strict"), ("five", "five"), ("m931", "bot"), ("oneway", "ow"), ("side70", "ss"), ("today", "tm")):
            inp[key] = m9[slot].s if m9[slot] is not None else None
        out = rbook.collect(inp, now, full)
        for r in out["rows"]:   # a line that this server does not run at all is not "on"
            if r["k"] in ("strict", "five", "m931", "oneway", "side70", "today") and inp.get(r["k"]) is None:
                r.update(on=False, off_srv=1)
        if full:   # the report and Home's "सिर्फ़ रिकॉर्ड" list
            try:
                from . import auto_bot as _ab
            except ImportError:
                import auto_bot as _ab
            day0 = datetime.fromtimestamp(now, rbook.IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
            js, du = [j for j in list(au.state.get("journal") or []) if (j.get("t") or 0) >= day0], au.state.get("duel")
            out["recs"] = rbook.records(inp, now, _ab.duel_view(dict(du, tot=dict(du["tot"]))) if isinstance(du, dict) and du.get("tot") else None,
                                        _ab.kind_stats(list(au.state.get("twins") or []), js, day0), " ".join(_ab.loss_c_lines(js)))
        return out

    @app.get("/clone-v2/snapshot/rules")
    def rules_all(x_botking_key: Optional[str] = Header(default=None)):
        """B724: the same list as in the cards, whole: today's closed trades and every record-only line (asked only when the owner opens that list)."""
        authorized(x_botking_key)
        return paper_json(dict(rules_payload(full=True), ok=True))

    class MorningSkipIn(BaseModel):
        name: str
        on: bool = True
    globals()['MorningSkipIn'] = MorningSkipIn

    @app.get("/clone-v2/morning/status")
    def morning_status(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        return paper_json({"morning": m9["bot"].view() if m9["bot"] is not None else None})

    @app.post("/clone-v2/morning/skip")
    def morning_skip(body: MorningSkipIn, x_botking_key: Optional[str] = Header(default=None)):
        """B667: the owner takes one name off (or back on) the ready list of the coming morning."""
        authorized(x_botking_key)
        if m9["bot"] is None:
            raise HTTPException(409, "MORNING_OFF")
        try:
            return paper_json({"skip": m9["bot"].set_skip(body.name, body.on), "morning": m9["bot"].view()})
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.get("/clone-v2/paper/study")
    def paper_study(x_botking_key: Optional[str] = Header(default=None)):
        """B305: the nightly move study (swing sizes, how often a swing reached X points) for the ticket hints. Read-only file."""
        authorized(x_botking_key)
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        try:
            with open(os.path.join(base, "move-study.json"), encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            doc = {}
        syms = {k: {"swings": (v or {}).get("swings"), "slots": (v or {}).get("slots")}
                for k, v in (doc.get("symbols") or {}).items() if isinstance(v, dict)}
        return paper_json({"v": doc.get("v"), "at": doc.get("at"), "symbols": syms})

    @app.get("/clone-v2/paper/events")
    def paper_events(since: float = 0.0, x_botking_key: Optional[str] = Header(default=None)):
        """B271: positions closed after `since` (stop-loss / target hits) for an instant alert on the phone."""
        authorized(x_botking_key)
        return paper_json({"events": paper.events(since)})

    @app.get("/clone-v2/paper/state")
    def paper_state(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        _st = paper.state()
        try:   # B552 (owner 13 Dec): one-line ARM machine status for the Home caption (latest result only)
            try:
                from . import arm_watch as _aw
            except ImportError:
                import arm_watch as _aw
            _st["arm"] = _aw.cached()
        except Exception:
            pass
        try:   # B569 (owner 14 Dec): Home line - F/O data age of the names that matter + entries held by old data (15 min)
            _st["data_age"] = data_age_line(time.time())
        except Exception:
            pass
        try:   # B629 (owner 20 Dec): Home connection strip - server <-> Dhan (token keeper verdict + live feed), market open or not
            _st["conn"] = conn_status(time.time())
        except Exception:
            pass
        return paper_json(_st)

    def conn_status(now):
        out = {"token": None, "token_age": None, "feed": None, "feed_down": None, "market": None}
        try:
            path = os.environ.get("BOTKING_TOKEN_HEALTH_FILE", "/home/opc/botking-clone-v2-private/dhan-token-health.json")
            with open(path, "r", encoding="utf-8") as fh:
                kh = json.loads(fh.read(8193)[:8192])
            ca = kh.get("checked_at")
            if isinstance(ca, (int, float)):
                out["token_age"] = int(max(0, now - ca))
                out["token"] = bool(kh.get("profile_ok") is True and now - ca < 45 * 60)
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        try:
            out["market"] = bool(dhan_ws.core_hours(now))
            _f = ws_feed["obj"]
            if _f is not None:
                _ds = (getattr(_f, "st", None) or {}).get("down_since")
                out["feed"] = _ds is None
                out["feed_down"] = int(now - _ds) if _ds is not None else None
        except Exception:
            pass
        try:   # B702: 15:30-15:45 the strip says that F&O still trades
            from v3_equity_session_calendar import fno_tail
            out["fno"] = bool(fno_tail(datetime.fromtimestamp(now, timezone.utc)))
        except Exception:
            pass
        try:   # B702: Dhan's own state and the 08:30 warning for old share prices (words are made here, the phone only shows them)
            try:
                from . import dhan_feed as _dfs
            except ImportError:
                import dhan_feed as _dfs
            _bs = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
            _vd = _dfs.state_verdict(_dfs.state_read(_bs), now)
            if _vd:
                out["dhan"] = dict(_vd, text=_dfs.verdict_words(_vd, now))
            _wn = morning_price_warning(now, quotes_at(_bs), _dfs.verdict_words(_vd, now))
            if _wn:
                out["warn"] = _wn
        except Exception:
            pass
        try:   # B640 (owner 21 Dec): the Home connection strip also shows the server's free RAM (like the crypto page line)
            mi = {}
            with open("/proc/meminfo") as fh:
                for ln in fh:
                    k, v = ln.split(":", 1)
                    if k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                        mi[k] = int(v.split()[0]) // 1024
            rss = None
            with open("/proc/self/status") as fh:
                for ln in fh:
                    if ln.startswith("VmRSS:"):
                        rss = int(ln.split()[1]) // 1024
            out["ram"] = {"avail": mi.get("MemAvailable"), "total": mi.get("MemTotal"), "gw": rss,
                          "swap": (mi.get("SwapTotal", 0) - mi.get("SwapFree", 0)) if "SwapTotal" in mi else None}
        except Exception:
            pass
        return out

    def data_age_line(now):
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        _o, _p = mflow.read_priority(os.path.join(base, "flow-priority.json"), now)
        names = list(dict.fromkeys(list(_o) + list(_p)))[:15]
        fs, os_, worst = [], [], None
        for n in names:
            fa, oa = auto_fresh(n)
            if fa is not None:
                fs.append(fa)
            if oa is not None:
                os_.append(oa)
            for b, a, lim in (("F", fa, 60), ("O", oa, 120)):
                if a is not None and a > lim and (worst is None or a - lim > worst[2] - worst[3]):
                    worst = (n, b, a, lim)
        held, hn = auto.stale_holds(now) if hasattr(auto, "stale_holds") else (0, 0)
        feed = None
        try:   # B572: red Home line while the live feed has been down > 10 s in 09:15-15:30
            for _lab, _f in (("लाइव फ़ीड", ws_feed["obj"]), ("ऑप्शन फ़ीड", ws_feed.get("opt"))):
                _st = getattr(_f, "st", None) or {}
                _ds = _st.get("down_since")
                if _f is not None and _ds is not None and now - _ds > 10 and dhan_ws.core_hours(now):
                    feed = "%s %d s से रुकी है - दोबारा जोड़ रहा हूँ, तब तक O/भाव पुराने रास्ते (चेन/REST) से" % (_lab, now - _ds)
                    break
        except Exception:
            feed = None
        if not names:
            return {"line": None, "warn": False, "feed": feed} if feed else None
        line = "डेटा (%d नाम): F ताज़ा %d/%d • O ताज़ा %d/%d" % (len(names), sum(1 for a in fs if a <= 60), len(fs), sum(1 for a in os_ if a <= 120), len(os_))
        if worst:
            line += " • सबसे पुराना %s %s %d से." % (worst[0], worst[1], worst[2])
        line += " • 15 मि में पुराने डेटा से रुके %d (%d नाम)" % (held, hn)
        return {"line": line, "warn": bool(worst or held), "feed": feed}

    class PaperSettings(BaseModel):
        daily_loss: float
        square_off: bool
    globals()['PaperSettings'] = PaperSettings

    @app.get("/clone-v2/paper/settings")
    def paper_settings_get(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        return paper_json(paper.get_settings())

    @app.post("/clone-v2/paper/settings")
    def paper_settings_set(body: PaperSettings, x_botking_key: Optional[str] = Header(default=None)):
        """B298: paper-only limits (daily loss, 15:15 square-off). Cannot touch live orders (permanently OFF)."""
        authorized(x_botking_key)
        try:
            return paper_json(paper.set_settings(body.daily_loss, body.square_off))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    try:   # B301: count every request the gateway serves (path + status only) for the server report
        try:
            from . import call_stats as _cs
        except ImportError:
            import call_stats as _cs

        @app.middleware("http")
        async def _count_calls(request, call_next):
            resp = await call_next(request)
            try:
                _cs.record(request.url.path, resp.status_code, lane=request.headers.get("x-botking-lane", ""), stage=resp.headers.get("x-botking-429-stage", ""))
            except Exception:
                pass
            return resp
    except Exception:
        pass

    class AppBeat(BaseModel):
        id: str
        role: str = ""
        ver: str = ""
        server: bool = False
        phone_dhan: bool = False
        watch: str = ""
        table_ok: bool = False
        market: bool = False
        errors: list = []
    globals()['AppBeat'] = AppBeat

    @app.post("/clone-v2/app/heartbeat")
    def app_heartbeat(body: AppBeat, x_botking_key: Optional[str] = Header(default=None)):
        """B300: a phone app posts its tiny status slip; shown in the server report. Display only."""
        authorized(x_botking_key)
        try:
            from . import app_status as ast
        except ImportError:
            import app_status as ast
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        try:
            return paper_json(ast.record(os.path.join(base, "app-status.json"), body.dict()))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    class AppPrefs(BaseModel):
        prefs: dict = {}
    globals()['AppPrefs'] = AppPrefs

    def _app_prefs_mod():
        try:
            from . import app_prefs as ap
        except ImportError:
            import app_prefs as ap
        return ap

    def _app_prefs_path():
        return os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "app-prefs.json")

    @app.get("/clone-v2/app/prefs")
    def app_prefs_get(x_botking_key: Optional[str] = Header(default=None)):
        """B550: the phone's own settings (no keys or PINs), so a clean install refills them after login."""
        authorized(x_botking_key)
        return paper_json(_app_prefs_mod().read(_app_prefs_path()))

    @app.post("/clone-v2/app/prefs")
    def app_prefs_post(body: AppPrefs, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        try:
            return paper_json(_app_prefs_mod().save(_app_prefs_path(), body.prefs))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    # B623 (owner 19 Dec): crypto segment (Delta, PAPER ONLY) - the gateway only reads the crypto service's state file and writes its
    # settings / command file; the crypto service itself runs apart (own unit, RAM-capped) so the NSE side is never touched.
    def _crypto_mod():
        try:
            from . import crypto_engine as ce
        except ImportError:
            import crypto_engine as ce
        return ce

    def _crypto_dir():
        d = os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "crypto")
        os.makedirs(d, exist_ok=True)
        return d

    class CryptoSettings(BaseModel):
        settings: dict = {}
    globals()['CryptoSettings'] = CryptoSettings

    class CryptoCmd(BaseModel):
        action: str = ""
        coin: str = ""
        side: str = ""
        what: str = ""
    globals()['CryptoCmd'] = CryptoCmd

    class CryptoPatch(BaseModel):
        path: str = ""
        value: Any = None
    globals()['CryptoPatch'] = CryptoPatch

    def _settings_log(folder, old, new, who):
        """B681 (owner 24 Dec: paper range changed, no record of when): every settings save adds one line - time, what changed,
        old and new value - to an append-only settings-log.jsonl beside settings.json (never trimmed, in the nightly backup)."""
        def flat(x, pre=""):
            out = {}
            if isinstance(x, dict):
                for k, v in x.items():
                    out.update(flat(v, "%s%s." % (pre, k)))
            else:
                out[pre[:-1]] = x
            return out
        try:
            a, b = flat(old if isinstance(old, dict) else {}), flat(new if isinstance(new, dict) else {})
            ch = {k: [a.get(k), b.get(k)] for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}
            if not ch:
                return
            with open(os.path.join(folder, "settings-log.jsonl"), "a") as fh:
                fh.write(json.dumps({"t": int(time.time()), "at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()), "who": who,
                                     "changed": ch}, ensure_ascii=False, separators=(",", ":")) + "\n")
        except Exception:
            pass   # the log never blocks a save

    @app.get("/clone-v2/crypto/state")
    def crypto_state(track: Optional[str] = None, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        st = _crypto_mod()._read(os.path.join(_crypto_dir(), "state.json"))
        if not isinstance(st, dict):
            return paper_json({"ok": False, "reason": "CRYPTO_NOT_RUNNING"})
        if track:   # B636 (owner 20 Dec URLError): the phone asks only for the track on screen (~8 KB instead of ~32 KB)
            st = _crypto_mod().trim_state(st, track)
        st["ok"] = True
        st["age"] = int(time.time() - (st.get("at") or 0))
        return paper_json(st)

    @app.post("/clone-v2/crypto/settings")
    def crypto_settings(body: CryptoSettings, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        ce = _crypto_mod()
        clean = ce.clean_settings(body.settings)
        _settings_log(_crypto_dir(), ce._read(os.path.join(_crypto_dir(), "settings.json")), clean, "phone")
        ce._write(os.path.join(_crypto_dir(), "settings.json"), clean)
        return paper_json({"ok": True, "settings": clean})

    @app.post("/clone-v2/crypto/cmd")
    def crypto_cmd(body: CryptoCmd, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        ce = _crypto_mod()
        try:
            cmd = ce.clean_cmd({"action": body.action, "coin": body.coin, "side": body.side, "what": body.what})
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        ce.push_cmd(_crypto_dir(), cmd)   # B700: a queue - a quick second press waits its turn
        return paper_json({"ok": True, "cmd": cmd})

    @app.post("/clone-v2/crypto/settings-patch")
    def crypto_settings_patch(body: CryptoPatch, x_botking_key: Optional[str] = Header(default=None)):
        """B704: one changed setting from the phone, merged into the settings saved on the server"""
        authorized(x_botking_key)
        ce = _crypto_mod()
        folder = _crypto_dir()
        saved = ce._read(os.path.join(folder, "settings.json")) or {}
        try:
            clean = ce.patch_settings(saved, body.path, body.value)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        _settings_log(folder, saved, clean, "phone (one setting)")
        ce._write(os.path.join(folder, "settings.json"), clean)
        return paper_json({"ok": True, "settings": clean})

    # B677 (owner 24 Dec "10x, 15%"): SOL hedge on the Delta TESTNET (Demo account, play money). The gateway only reads the Demo
    # service's state file and writes its settings / command file; keys go once into an inbox file (600) that a root-only helper
    # moves into a root-only file at once. A key is never echoed back, logged or kept in any state.
    def _demo_mod():
        try:
            from . import delta_demo as dm
        except ImportError:
            import delta_demo as dm
        return dm

    def _demo_dir():
        d = os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "delta-demo")
        os.makedirs(d, mode=0o700, exist_ok=True)
        return d

    class DemoSettings(BaseModel):
        settings: dict = {}
    globals()['DemoSettings'] = DemoSettings

    class DemoCmd(BaseModel):
        action: str = ""
    globals()['DemoCmd'] = DemoCmd

    class DemoKeys(BaseModel):
        side: str = ""
        key: str = ""
        secret: str = ""

        def __repr__(self):
            return "DemoKeys(side=%s)" % self.side
    globals()['DemoKeys'] = DemoKeys
    demo_key_calls = []

    @app.get("/clone-v2/delta-demo/state")
    def demo_state(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        st = _crypto_mod()._read(os.path.join(_demo_dir(), "state.json"))
        flags = _crypto_mod()._read(os.path.join(_demo_dir(), "keys-flag.json")) or {}
        if not isinstance(st, dict):
            return paper_json({"ok": False, "reason": "DEMO_NOT_RUNNING", "keys": {k: bool(flags.get(k)) for k in ("L", "S", "A", "B", "C")}})
        st["ok"] = True
        st["age"] = int(time.time() - (st.get("at") or 0))
        st["keys"] = {k: bool(flags.get(k)) for k in ("L", "S", "A", "B", "C")}   # B693: A / B / C = the rules' accounts
        try:   # B685 (owner 24 Dec "एक को 10 दूसरे को 15 करने से ये नहीं हो रहा"): the settings as saved, not the engine's copy from its last loop
            saved = _demo_mod()._read(os.path.join(_demo_dir(), "settings.json"))
            if isinstance(saved, dict) and saved.get("sides"):
                st["settings"] = _demo_mod().clean_settings(saved)
        except Exception:
            pass
        return paper_json(st)

    @app.post("/clone-v2/delta-demo/settings")
    def demo_settings(body: DemoSettings, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        dm = _demo_mod()
        clean = dm.clean_settings(body.settings)
        _settings_log(_demo_dir(), dm._read(os.path.join(_demo_dir(), "settings.json")), clean, "phone")
        dm._write(os.path.join(_demo_dir(), "settings.json"), clean)
        return paper_json({"ok": True, "settings": clean})

    @app.post("/clone-v2/delta-demo/cmd")
    def demo_cmd(body: DemoCmd, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        dm = _demo_mod()
        try:
            cmd = dm.clean_cmd({"action": body.action})
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        _crypto_mod().push_cmd(_demo_dir(), cmd)   # B700
        return paper_json({"ok": True, "cmd": cmd})

    @app.post("/clone-v2/delta-demo/keys")
    def demo_keys(body: DemoKeys, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        now = time.time()
        demo_key_calls[:] = [t for t in demo_key_calls if now - t < 3600]
        if len(demo_key_calls) >= 6:
            raise HTTPException(429, "too many key sends - try again in an hour")
        demo_key_calls.append(now)
        side = str(body.side or "")
        key, secret = str(body.key or "").strip(), str(body.secret or "").strip()
        ok = lambda v: 8 <= len(v) <= 200 and all(ch.isalnum() or ch in "-_" for ch in v)
        if side not in ("L", "S", "A", "B", "C") or not ok(key) or not ok(secret):   # B693: A / B / C = the rules' own sub-accounts
            raise HTTPException(422, "key or secret does not look right")
        p = os.path.join(_demo_dir(), "inbox-%s.json" % side)
        fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"side": side, "key": key, "secret": secret, "at": int(now)}, f)
        os.replace(p + ".tmp", p)
        del key, secret
        return paper_json({"ok": True, "side": side, "saved": True})

    @app.post("/clone-v2/delta-demo/keys-remove")
    def demo_keys_remove(body: DemoCmd, x_botking_key: Optional[str] = Header(default=None)):
        """B685 (owner 24 Dec "दोनों की डिलीट कर दी है, तब भी दोनों की दिखा रहा है"): remove one side's saved key from the server
        (the root helper takes it out of the key file), refused while that side has an open Demo trade or an order on Delta"""
        authorized(x_botking_key)
        side = str(body.action or "")
        if side not in ("L", "S", "A", "B", "C"):
            raise HTTPException(422, "side must be L, S, A, B or C")
        if side in ("L", "S"):
            st = _crypto_mod()._read(os.path.join(_demo_dir(), "state.json")) or {}
            sd = (st.get("sides") or {}).get(side) or {}
            if sd.get("open") or int(sd.get("orders") or 0) > 0:
                return paper_json({"ok": False, "reason": "OPEN_TRADE", "side": side})
        else:   # B693: a rules account's key stays while its rule has a trade open
            rs = _crypto_mod()._read(os.path.join(_rules_dir(), "state.json")) or {}
            busy = ((rs.get("eth") or {}).get("sides") or {}).get({"A": "L", "B": "S"}.get(side, "-"), {}).get("open") if side in ("A", "B") else \
                any((rs.get(k) or {}).get("pos") for k in ("btc", "gold"))
            if busy:
                return paper_json({"ok": False, "reason": "OPEN_TRADE", "side": side})
        p = os.path.join(_demo_dir(), "inbox-%s.json" % side)
        fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"side": side, "remove": True, "at": int(time.time())}, f)
        os.replace(p + ".tmp", p)
        return paper_json({"ok": True, "side": side, "removed": True})

    # B693 (owner 25 Dec "हाँ, बनाओ"): one rule per coin in the Demo - ETH 3 + 2 hedge, BTC 4-hour trend, gold 2x line - in three
    # sub-accounts of their own (keys A / B / C through the same key path as the SOL Demo). The gateway only reads the rules service's
    # state file and writes its command file; each rule's switch is pressed only by the owner on the phone.
    def _rules_dir():
        d = os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "delta-rules")
        os.makedirs(d, mode=0o700, exist_ok=True)
        return d

    def _rules_mod():
        try:
            from . import delta_rules as dr
        except ImportError:
            import delta_rules as dr
        return dr

    @app.get("/clone-v2/delta-rules/state")
    def rules_state(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        st = _crypto_mod()._read(os.path.join(_rules_dir(), "state.json"))
        flags = _crypto_mod()._read(os.path.join(_demo_dir(), "keys-flag.json")) or {}
        keys = {k: bool(flags.get(k)) for k in ("A", "B", "C")}
        if not isinstance(st, dict):
            return paper_json({"ok": False, "reason": "RULES_NOT_RUNNING", "keys": keys})
        st["ok"], st["keys"] = True, keys
        st["age"] = int(time.time() - (st.get("at") or 0))
        return paper_json(st)

    @app.post("/clone-v2/delta-rules/cmd")
    def rules_cmd(body: DemoCmd, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        try:
            cmd = _rules_mod().clean_cmd({"action": body.action})
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        _crypto_mod().push_cmd(_rules_dir(), cmd)   # B700
        return paper_json({"ok": True, "cmd": cmd})

    @app.post("/clone-v2/paper/open")
    def paper_open(body: PaperOpen, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        if body.symbol not in known:
            raise HTTPException(422, "Unknown symbol")
        entry, meta = body.entry, {"entry_source": "PHONE", "phone_entry": body.entry}
        fill = server_quote_price(body.symbol)       # B270: the SERVER price fills the order when it is fresh
        if fill:
            ltp, at = fill
            if abs(body.entry - ltp) / ltp > PAPER_MAX_PHONE_GAP:
                raise HTTPException(422, "Phone price differs from the server price by more than 1.5%; refresh and try again")
            entry, meta = ltp, {"entry_source": "SERVER_QUOTE", "entry_price_at": at, "phone_entry": body.entry}
        try:
            pos = paper.open(body.symbol, body.side, body.qty, entry,
                             body.stop, body.target, meta)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        return paper_json({"position": pos})

    @app.post("/clone-v2/paper/close")
    def paper_close(body: PaperClose, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        try:
            pos = books.of(body.id).close(body.id, body.price)   # B667: also a 09:31 trade closed by hand
        except KeyError:
            raise HTTPException(404, "Open paper position not found") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        return paper_json({"position": pos})

    # ---- B249: paper BUY of one option contract with owner-typed averaging levels ----
    class PaperLevel(BaseModel):
        price: float
        lots: int
    globals()['PaperLevel'] = PaperLevel   # B256: FastAPI resolves string annotations from module globals

    class PaperOpenOption(BaseModel):
        underlying: str
        expiry: date
        strike: float
        side: str
        lots: int
        stop: Optional[float] = None
        target: Optional[float] = None
        levels: List[PaperLevel] = []
        target_avg: Optional[float] = None
        stop_avg: Optional[float] = None
        limit: Optional[float] = None   # B303: waiting entry premium (empty = buy now)
        partial_pct: Optional[float] = None   # B304: book the smaller half of the lots at this % of the way to the target (empty = off)
    globals()['PaperOpenOption'] = PaperOpenOption   # B256: FastAPI resolves string annotations from module globals

    contract_cache = {"mtime": None, "data": {}}

    def option_contract(underlying, expiry_iso, strike, side):
        path = os.environ.get("BOTKING_OPTION_CONTRACTS",
                              "/home/opc/botking-clone-v2-private/option-contracts.json")
        try:
            mtime = os.stat(path).st_mtime
            if contract_cache["mtime"] != mtime:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                contract_cache["data"] = data.get("contracts", {}) if isinstance(data, dict) else {}
                contract_cache["mtime"] = mtime
        except (OSError, ValueError):
            return None
        key = "%s|%s|%s|%s" % (underlying, expiry_iso, ("%g" % strike), side)
        row = contract_cache["data"].get(key)
        if (isinstance(row, list) and len(row) == 3 and isinstance(row[0], str)
                and type(row[1]) is int and type(row[2]) is int):
            return {"seg": row[0], "sid": row[1], "lot": row[2]}
        return None

    opt_px_seen = {}   # B347: (seg, sid) -> (price, monotonic time) of the last option price any Dhan call returned
    px_src_seen = {}   # B553: paper symbol -> ("tick" | "rest", epoch) of the last price the paper engine got for it

    def opt_px_recent(seg, sid, max_age):
        hit = opt_px_seen.get((seg, str(sid)))
        return hit[0] if hit and time.monotonic() - hit[1] <= max_age else None

    BANK_MAX_AGE_S = float(os.environ.get("BOTKING_BANK_MAX_AGE_S", "60"))   # B603 (owner 17 Dec): a bank price up to 1 minute old is valid
    bank_want = {}   # B603: (seg, sid) -> until; a strike the bank had no price for goes on the options connection for 10 minutes
    quote_mode = threading.local()   # B603: "plan" (bot board / plan) | "bot" (bot entry) | "" (hand order from the phone)
    bank_st = {"hit": 0, "miss_plan": 0, "rest": 0, "gate": 0, "gate_why": ""}
    entry_px_meta = {}   # B603: (seg, sid) -> (price age s, tier) of the last entry price - the report shows it per trade

    def bank_px(seg, sid, max_age=None):
        """B603: (price, age s) from the live bank (WS tick, else the last REST price) no older than max_age; None if the bank has none."""
        max_age = BANK_MAX_AGE_S if max_age is None else max_age
        now = time.time()
        for f in (ws_feed.get("obj"), ws_feed.get("opt")):
            try:
                r = f.row(str(seg), str(sid)) if f is not None else None
                if r and r.get("ltp") and now - r.get("t", 0) <= max_age:
                    return float(r["ltp"]), now - r.get("t", 0)
            except Exception:
                pass
        hit = opt_px_seen.get((seg, str(sid)))
        if hit and time.monotonic() - hit[1] <= max_age:
            return hit[0], time.monotonic() - hit[1]
        return None

    def quote_one(seg, sid):
        """B603 (owner 17 Dec, one pipe): the entry/plan price comes from the server's live bank (<= 60 s old). A plan never asks Dhan:
        with no bank price it is refused and the strike is put on the live feed. A hand order or a bot entry may make ONE normal
        paced call (the shared cooldown is respected - no urgent bypass)."""
        mode = getattr(quote_mode, "v", "") or ""
        _b = bank_px(seg, sid)
        if _b:
            bank_st["hit"] += 1
            entry_px_meta[(seg, str(sid))] = (int(_b[1]), "bank")
            return _b[0]
        bank_want[(str(seg), str(sid))] = time.time() + 600
        if mode == "plan":
            bank_st["miss_plan"] += 1
            raise HTTPException(503, "भाव बैंक में नहीं (स्ट्राइक लाइव फ़ीड पर जोड़ी)")
        if quota_remaining() > 0:
            raise HTTPException(503, "Dhan cooldown: भाव बैंक में नहीं, थोड़ी देर बाद")
        _tok = None
        try:
            _tok = _djob.set_job("bot" if mode == "bot" else "hand") if _djob is not None else None
        except Exception:
            _tok = None
        try:
            with market_lock:
                wait = QUOTE_GAP - (time.monotonic() - last_request[0])
                if 0 < wait <= QUOTE_GAP:
                    time.sleep(wait)
                last_request[0] = time.monotonic()
                feed = provider()
                dhan_count("qho" if mode != "bot" else "qbe")   # B596/B603: a hand order's / a bot entry's own price call
                bank_st["rest"] += 1
                try:
                    result = feed.batch_ltp([(seg, sid)])
                except Exception as exc:
                    if "429" in str(exc) or type(exc).__name__ in ("DhanRateLimitError", "DhanCooldownError"):
                        quota_start()
                    raise HTTPException(503, "Option quote unavailable") from None
        finally:
            if _tok is not None:
                _djob.reset_job(_tok)
        try:
            px = float(result["data"][seg][str(sid)]["last_price"])
        except (KeyError, TypeError, ValueError):
            raise HTTPException(503, "Option quote missing") from None
        if not (math.isfinite(px) and px > 0):
            raise HTTPException(503, "Option quote invalid")
        opt_px_seen[(seg, str(sid))] = (px, time.monotonic())
        entry_px_meta[(seg, str(sid))] = (0, "rest")
        return px

    class PaperPreviewOption(BaseModel):
        underlying: str
        expiry: date
        strike: float
        side: str
        lots: int
        entry: float
        stop: float
        target: float
        levels: List[PaperLevel] = []
        target_avg: Optional[float] = None
        stop_avg: Optional[float] = None
    globals()['PaperPreviewOption'] = PaperPreviewOption   # B256: FastAPI resolves string annotations from module globals

    @app.post("/clone-v2/paper/preview-option")
    def paper_preview_option(body: PaperPreviewOption, x_botking_key: Optional[str] = Header(default=None)):
        """Rupee view from the SAME server maths the engine uses; no quote, no order."""
        authorized(x_botking_key)
        contract = option_contract(body.underlying, body.expiry.isoformat(), body.strike, body.side)
        if contract is None:
            raise HTTPException(422, NO_CONTRACT)
        result = paper_scenarios(body.entry, body.lots, contract["lot"],
                                 [lv.dict() for lv in body.levels], body.stop, body.target, body.target_avg, body.stop_avg)
        return paper_json(dict(result, lot_size=contract["lot"], source="server"))

    class PaperEdit(BaseModel):
        id: str
        stop: Optional[float] = None
        target: Optional[float] = None
        stop_if_averaged: Optional[float] = None
        target_if_averaged: Optional[float] = None
        levels: Optional[List[PaperLevel]] = None
        clear: List[str] = []
    globals()['PaperEdit'] = PaperEdit   # B256: FastAPI resolves string annotations from module globals

    @app.post("/clone-v2/paper/edit")
    def paper_edit(body: PaperEdit, x_botking_key: Optional[str] = Header(default=None)):
        """B255: edit stop/target/averaging of an OPEN paper position; the trade itself is never editable."""
        authorized(x_botking_key)
        changes = {k: getattr(body, k) for k in ("stop", "target", "stop_if_averaged", "target_if_averaged")
                   if getattr(body, k) is not None}
        for k in body.clear:
            if k in ("target", "stop_if_averaged", "target_if_averaged"):
                changes[k] = None
        if body.levels is not None:
            changes["levels"] = [lv.dict() for lv in body.levels]
        try:
            pos = paper.edit_levels(body.id, changes)
        except KeyError:
            raise HTTPException(404, "Open paper position not found") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        return paper_json({"position": pos})

    class PaperCarry(BaseModel):
        id: str
        carry: Optional[bool] = None
        guard: Optional[bool] = None
        set_guard: bool = False
    globals()['PaperCarry'] = PaperCarry

    @app.post("/clone-v2/paper/carry")
    def paper_carry(body: PaperCarry, x_botking_key: Optional[str] = Header(default=None)):
        """B397: this trade stays overnight (carry true) or is cut at 15:15 (carry false); null = follow the global setting."""
        authorized(x_botking_key)
        try:
            pos = paper.set_guard(body.id, body.guard) if body.set_guard else paper.set_carry(body.id, body.carry)
        except KeyError:
            raise HTTPException(404, "Open paper position not found") from None
        return paper_json({"position": pos})

    NO_CONTRACT = "यह स्ट्राइक या एक्सपायरी सर्वर की सूची में नहीं • नाम, एक्सपायरी और स्ट्राइक देखें"

    def strike_refusal(underlying, strike, side, label):
        """B684 (owner 24 Dec "हाँ, जोड़ दो"): Hindi reason when a hand / board order's strike is more than STRIKE_MAX_PCT from the name's price, else None.
        The bot's own entries are never checked, and neither is one more buy of a contract that is already open (averaging)."""
        try:
            pct = float(os.environ.get("BOTKING_STRIKE_MAX_PCT", "15"))   # 0 = off
        except ValueError:
            pct = 15.0
        if not pct > 0 or (getattr(quote_mode, "v", "") == "bot" and not getattr(quote_mode, "tap", False)):
            return None
        if any(p.get("symbol") == label for p in paper.open_positions()):
            return None
        px = (server_quote_price(underlying, 120) or (None,))[0]
        if px is None and underlying not in known and underlying in option_known:   # FINNIFTY has no lane of its own: one paced price call, never a guess
            _k = option_known[underlying]
            try:
                px = quote_one(*_k)
            except HTTPException:
                px = None
            bank_want.pop((str(_k[0]), str(_k[1])), None)   # an index is not an option strike: keep it off the options connection
        if type(px) not in (int, float) or not math.isfinite(px) or px <= 0:
            return "%s का ताज़ा भाव सर्वर पर अभी नहीं है, स्ट्राइक जाँची नहीं जा सकी • कुछ सेकंड बाद फिर दबाएँ" % underlying
        off = abs(float(strike) / px - 1.0) * 100.0
        if off <= pct + 1e-9:
            return None
        return "%s %g %s मना: भाव ₹%s है, स्ट्राइक %.1f%% दूर (सीमा %g%%) • पास का स्ट्राइक चुनें" % (
            underlying, strike, side, format(px, ",.0f" if px >= 100 else ",.2f"), off, pct)

    @app.post("/clone-v2/paper/open-option")
    def paper_open_option(body: PaperOpenOption, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        if not (body.underlying in ("NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY") or body.underlying in known) or body.side not in ("CE", "PE"):
            raise HTTPException(422, "Unsupported option underlying or side")   # B324: roster shares too (their contracts are in the server list)
        if not regular_session_now():
            raise HTTPException(409, "Market closed: option paper entry needs a live premium")
        contract = option_contract(body.underlying, body.expiry.isoformat(), body.strike, body.side)
        if contract is None:
            raise HTTPException(422, NO_CONTRACT)
        label = "%s %g %s %s" % (body.underlying, body.strike, body.side, body.expiry.strftime("%d%b%y"))
        _far = strike_refusal(body.underlying, body.strike, body.side, label)   # B684: before any price call
        if _far:
            raise HTTPException(422, _far)
        entry = quote_one(contract["seg"], contract["sid"])
        pending = body.limit is not None
        if pending:   # B303: waiting entry; the price must be BELOW the current premium, otherwise it would simply be a buy-now
            if not (type(body.limit) in (int, float) and math.isfinite(body.limit) and 0 < body.limit < entry):
                raise HTTPException(422, "प्रतीक्षा-भाव मौजूदा प्रीमियम (%.2f) से नीचे रखें; तुरंत खरीदना हो तो खाली छोड़ें" % entry)
            entry = float(body.limit)
        try:
            pos = paper.open_option(label, {"seg": contract["seg"], "sid": contract["sid"]},
                                    contract["lot"], body.lots, entry, body.stop, body.target,
                                    [lv.dict() for lv in body.levels], body.target_avg,
                                    option_levels_expiry(), body.stop_avg, pending, body.partial_pct)
        except ValueError as exc:
            raise HTTPException(422, "%s (server entry premium %.2f)" % (exc, entry)) from None
        try:   # B603 item 14: how old the entry price was and the name's data tier (report EP line); record only
            _m = entry_px_meta.get((contract["seg"], str(contract["sid"]))) or (None, "?")
            _base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
            _po, _pp = mflow.read_priority(os.path.join(_base, "flow-priority.json"), time.time())
            _tier = "t2" if (body.underlying in ATM_INDEXES or body.underlying in list(_po) + list(_pp)) else "t3"
            with open(os.path.join(_base, "entry-px.jsonl"), "a", encoding="utf-8") as _fh:
                _fh.write(json.dumps({"t": int(time.time()), "n": body.underlying, "k": body.strike, "s": body.side, "age": _m[0], "src": _m[1],
                                      "tier": _tier, "bot": bool(getattr(quote_mode, "v", "") == "bot"), "wait": bool(pending)}, separators=(",", ":")) + "\n")
        except Exception:
            pass
        return paper_json({"position": pos, "entry_source": ("waiting limit entry" if pending else "server LTP at open")})

    def read_private_text(env_name, default, limit):
        path = os.environ.get(env_name, default)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return fh.read(limit + 1)[:limit]
        except OSError:
            return ""

    @app.get("/clone-v2/signals/latest")
    def signals_latest(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        raw = read_private_text("BOTKING_SIGNALS_FILE",
            "/home/opc/botking-clone-v2-private/signals-latest.json", 65536)
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            data = {"available": False, "reason": "NO_SERVER_SIGNAL_FILE"}
        return paper_json(data)

    @app.get("/clone-v2/snapshot/boxes")
    def snapshot_boxes(x_botking_key: Optional[str] = Header(default=None)):
        """B261: the server box table (T/C/M/F/N/O for the indices and roster shares) in ONE read-only call."""
        authorized(x_botking_key)
        raw = read_private_text("BOTKING_BOXES_FILE",
            "/home/opc/botking-clone-v2-private/boxes-latest.json", 262144)
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            data = {"available": False, "reason": "NO_SERVER_BOX_TABLE"}
        if os.environ.get("BOTKING_BOX_VOTE_FIELDS", "1") != "0":   # B541 kill switch
            try:
                add_vote_fields(data)
            except Exception:
                pass   # the vote fields are display only; the table itself always goes out
        return paper_json(data)

    def add_vote_fields(data):
        """B541 (owner 12 Dec): each row carries the bot's OWN numbers, so the phone shows exactly what the bot votes with.
        V = box vote (the boxes in BOTKING_BOXES, needs MIN_BOXES), FV = 5m filter vote, S = shadow weighted vote (on = counts)."""
        rows = data.get("rows") if isinstance(data, dict) else None
        if not isinstance(rows, dict):
            return
        try:
            from . import auto_bot as _ab
        except ImportError:
            import auto_bot as _ab
        scan = advice_file("BOTKING_SCANNER_FILE", "/home/opc/botking-clone-v2-private/scanner-latest.json").get("rows") or {}
        for name, row in rows.items():
            if not isinstance(row, dict):
                continue
            d, p, n = _ab.box_confidence(row)
            row["V"] = {"d": d, "p": p, "n": n, "need": _ab.MIN_BOXES}
            fd, fp, fn = _ab.filter_confidence(scan.get(name) if isinstance(scan, dict) else None)
            row["FV"] = {"d": fd, "p": fp, "n": fn, "need": _ab.MIN_VOTES}
            sd, sp = _ab.weighted_vote(row)
            row["S"] = {"d": sd, "p": sp, "on": bool(sd) and sp >= _ab.SHADOW_MIN}
        data["vote_boxes"] = list(_ab.BOXES)
        data["shadow_w"] = dict(_ab.SHADOW_W)
        data["shadow_min"] = _ab.SHADOW_MIN

    @app.get("/clone-v2/snapshot/quotes")
    def snapshot_quotes(since: Optional[float] = None, x_botking_key: Optional[str] = Header(default=None)):
        """B263/B268: all 54 prices from the server quote lane (about every 3 s in regular hours) in ONE read-only call.
        With ?since=<t> only the names whose price changed after that second come back (full=false)."""
        authorized(x_botking_key)
        raw = read_private_text("BOTKING_QUOTES_FILE",
            "/home/opc/botking-clone-v2-private/quotes-latest.json", 65536)
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            data = {"available": False, "reason": "NO_SERVER_QUOTES"}
        rows = data.get("rows")
        if since is not None and isinstance(rows, dict):
            changed = {k: v for k, v in rows.items() if isinstance(v, dict) and type(v.get("t")) in (int, float) and v["t"] > since}
            data = dict(data, rows=changed, count=len(changed), full=False, since=since)
        else:
            data = dict(data, full=True)
        return paper_json(data)

    @app.get("/clone-v2/snapshot/chains")
    def snapshot_chains(symbol: Optional[str] = None, x_botking_key: Optional[str] = Header(default=None)):
        """B268: option-chain summaries (PCR, max pain, OI totals, 7 listed strikes) for the indices and shares, kept on the
        server so phones do not ask Dhan for them. ?symbol=SBIN returns one name."""
        authorized(x_botking_key)
        raw = read_private_text("BOTKING_CHAINS_FILE",
            "/home/opc/botking-clone-v2-private/chains-latest.json", 6_000_000)   # B317: ATM+-10 windows for 55 names are bigger than the old 256 KB cap (cut JSON = no chain for anyone)
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            data = {"available": False, "reason": "NO_SERVER_CHAINS"}
        rows = data.get("rows")
        if symbol is not None and isinstance(rows, dict):
            data = dict(data, rows={symbol: rows[symbol]} if symbol in rows else {})
            try:   # B662: a fast name's strikes near the price carry the live OI / premium (the chain itself is up to ~33 s old)
                data["rows"] = {k: live_chain_row(k, v) for k, v in data["rows"].items()}
                data["slow"] = bool(SLOW_ON and symbol not in FAST_NAMES and symbol not in ATM_INDEXES)   # its full chain is read once, in the evening
            except Exception:
                pass
            if len(symbol) <= 20 and symbol.replace("-", "").replace("&", "").isalnum():
                # B310: the runner refreshes the chain a phone is looking at every other call (see clone_signal_runner.oi_focus)
                try:
                    fbase = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
                    ftmp = os.path.join(fbase, "chain-focus.json.tmp")
                    with open(ftmp, "w", encoding="utf-8") as fh:
                        json.dump({"symbol": symbol, "at": time.time()}, fh)
                    os.replace(ftmp, os.path.join(fbase, "chain-focus.json"))
                except OSError:
                    pass
        return paper_json(data)

    @app.get("/clone-v2/snapshot/filter18")
    def snapshot_filter18(key: Optional[str] = Header(default=None, alias="X-BotKing-Key")):
        """B299: today's 9:20 18-filter lock for NIFTY/BANKNIFTY/SENSEX. Display only - not a vote."""
        authorized(key)
        try:
            from . import filter18 as f18
        except ImportError:
            import filter18 as f18
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        out = f18.Filter18Lock(os.path.join(base, "filter18-lock.json")).snapshot()
        week = []
        for d in (out["hist"] + ([out["cur"]] if out["cur"].get("day") else []))[-6:]:
            h, n = f18.score(d)
            week.append({"day": d.get("day"), "hits": h, "total": n})
        return paper_json({"day": out["cur"], "week": week, "labels": [[k, v] for k, v in f18.INDICATORS]})

    @app.get("/clone-v2/snapshot/digest")
    def snapshot_digest(key: Optional[str] = Header(default=None, alias="X-BotKing-Key")):
        """B553: the compact coded digest (last line + the day's half-hourly lines + the code key) for the phone's copy button."""
        authorized(key)
        try:
            from . import data_digest as _dd
        except ImportError:
            import data_digest as _dd
        digest_at[0] = 0.0
        digest_write()   # always the newest numbers when the owner presses copy
        return paper_json(_dd.read(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")))

    @app.get("/clone-v2/snapshot/momentum")
    def snapshot_momentum(key: Optional[str] = Header(default=None, alias="X-BotKing-Key")):
        """The momentum card: holdings, value against NIFTY, how the list was made. Display only."""
        authorized(key)
        try:
            try:
                from . import momentum_paper as _mp
            except ImportError:
                import momentum_paper as _mp
        except ImportError:
            return paper_json({"ok": False, "reason": "NOT_INSTALLED"})
        st = _mp.load()
        return paper_json(_mp.view(st) if st else {"ok": False, "reason": "NOT_STARTED"})

    @app.get("/clone-v2/snapshot/shadow")
    def snapshot_shadow(key: Optional[str] = Header(default=None, alias="X-BotKing-Key")):
        """B512: today's shadow-measurement lines (ADX, time, strength vs NIFTY, gap, sector, VIX, OI, rank) for the phone card. Display only - never a vote."""
        authorized(key)
        try:
            from . import auto_bot as _ab
        except ImportError:
            import auto_bot as _ab
        try:
            tape = list(getattr(auto, "tape", None) or [])
        except NameError:
            tape = []
        day0 = datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        return paper_json({"lines": _ab.shadow_lines(tape, day0), "rows": len(tape)})

    @app.get("/clone-v2/snapshot/oi-lock")
    def snapshot_oi_lock(key: Optional[str] = Header(default=None, alias="X-BotKing-Key")):
        """B294: today's OI lock (9:15 / 9:20 / 9:25) for the 3 indices + 51 shares, and a compact week score. Display only - not a vote."""
        authorized(key)
        try:
            from . import oi_lock as ol
        except ImportError:
            import oi_lock as ol
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        vault = ol.OiLock(os.path.join(base, "oi-lock.json"))
        day = vault.snapshot()
        week = []
        for d in (vault.history() + ([day] if day.get("day") else []))[-6:]:
            h, n, z = ol.score(d)
            week.append({"day": d.get("day"), "hits": h, "total": n, "no_lean": z})
        now_px = {}
        try:
            q = json.loads(read_private_text("BOTKING_QUOTES_FILE", os.path.join(base, "quotes-latest.json"), 65536))
            for k, v in ((q or {}).get("rows") or {}).items():
                if isinstance(v, dict) and type(v.get("ltp")) in (int, float):
                    now_px[k] = v["ltp"]
        except (ValueError, TypeError, AttributeError):
            pass
        return paper_json({"available": bool(day.get("day")), "day": day, "week": week, "now": now_px, "vote": False})

    @app.get("/clone-v2/snapshot/history-bank")
    def snapshot_history_bank(day: Optional[str] = None, candles: bool = False, key: Optional[str] = Header(default=None, alias="X-BotKing-Key")):
        """B297: the history bank. No day -> the list of days kept; ?day=YYYY-MM-DD -> that day's snapshots (&candles=true -> its 1m candles)."""
        authorized(key)
        try:
            from . import history_bank as hb
        except ImportError:
            import history_bank as hb
        bank = hb.HistoryBank(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"))
        if not day:
            return paper_json({"stats": bank.stats(), "days": bank.days()[-400:]})
        data = bank.get(day, candles=bool(candles))
        if data is None:
            raise HTTPException(404, "NO_SUCH_DAY")
        return paper_json(data)

    @app.get("/clone-v2/snapshot/scanner")
    def snapshot_scanner(x_botking_key: Optional[str] = Header(default=None)):
        """B269: the Scanner table (17 owner filters on 1m and 5m candles for every name) and the Super Five ranking, read-only."""
        authorized(x_botking_key)
        raw = read_private_text("BOTKING_SCANNER_FILE",
            "/home/opc/botking-clone-v2-private/scanner-latest.json", 262144)
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            data = {"available": False, "reason": "NO_SERVER_SCANNER"}
        return paper_json(data)

    @app.get("/clone-v2/snapshot/candles")
    def snapshot_candles(x_botking_key: Optional[str] = Header(default=None)):
        """B268: two sessions of 1m candles for every name, gzip-compressed JSON, in ONE read-only call."""
        authorized(x_botking_key)
        path = os.environ.get("BOTKING_CANDLES_FILE", "/home/opc/botking-clone-v2-private/candles-latest.json.gz")
        try:
            with open(path, "rb") as fh:
                data = fh.read(4_000_001)
        except OSError:
            data = b""
        if not data or len(data) > 4_000_000:
            return paper_json({"available": False, "reason": "NO_SERVER_CANDLES"})
        return Response(content=data, media_type="application/json",
                        headers={"Content-Encoding": "gzip", "Cache-Control": "no-store"})

    @app.get("/clone-v2/signals/journal")
    def signals_journal(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        raw = read_private_text("BOTKING_SIGNALS_JOURNAL",
            "/home/opc/botking-clone-v2-private/signals-journal.jsonl", 65536)
        events = []
        for line in raw.splitlines()[-60:]:
            try:
                row = json.loads(line)
                if isinstance(row, dict):
                    events.append(row)
            except ValueError:
                continue
        return paper_json({"events": events})

    # ---- B274: trade advisor (opinions only; never places or changes an order) ----
    try:
        from . import trade_advisor as advisor
    except ImportError:
        import trade_advisor as advisor
    try:
        from . import market_flow as mflow
    except ImportError:
        import market_flow as mflow
    # ---- B440: Dhan live tick feed (WebSocket). Prices / OI pushed by Dhan; every reader falls back to the old REST path when it has nothing fresh ----
    ws_feed = {"obj": None, "opt": None, "opt35": None}   # B662: opt35 = the slow connection of the other shares, never part of bank_gate
    # B662 (owner 23 Dec "4 + 35 का हिसाब अलग अलग रहे"): fast = the names the bot trades (live O every 5 s, +-10 strikes, REST chains);
    # slow = every other share of the table (live O once a minute from its own connection, thread and file, no REST chain in market hours).
    _AST = os.environ.get("BOTKING_ACTIVE_STOCKS", "BSE").strip()
    ACTIVE_STOCKS = [x.strip() for x in _AST.split(",") if x.strip()] if _AST.upper() != "ALL" else []
    FAST_NAMES = ["NIFTY", "BANKNIFTY", "SENSEX"] + ACTIVE_STOCKS   # B712: both lists follow the day's five names (fast_follow changes them in place)
    BASE_STOCKS = tuple(ACTIVE_STOCKS)
    leg_win = {"names": {}, "plan": {}, "key": None, "obj": None}   # B712: the options the names would be bought in tomorrow, where that is not the nearest month
    SLOW_ON = _AST.upper() != "ALL" and os.environ.get("BOTKING_WS_OPT35", "1") != "0"
    slow_win = {"names": {}, "es": {}, "es_day": None, "at": 0.0, "roster": [], "roster_at": 0.0}
    slow_st = {"names": 0, "ok": 0, "at": None, "why": {}, "off": None}
    delta_fut = {}   # B608: name -> (seg, sid) of the future whose ticks are counted as buy / sell volume
    opt_win = {"at": 0.0, "names": {}}   # B572: name -> (expiry, atm, [(strike, CE pair, PE pair) x 7]) for the options connection
    app_post_watch = {}   # B518: pos_id -> (seg, sid, until) for the 60-minute premium watch after an exit
    try:
        try:
            from . import dhan_ws
        except ImportError:
            import dhan_ws

        def _ws_creds():
            client = os.environ.get("DHAN_CLIENT_ID", "").strip()
            location = os.environ.get("BOTKING_CLONE_DHAN_TOKEN_FILE", "")
            if not client or not location.startswith("/home/opc/"):
                raise RuntimeError("no Dhan credentials")
            return client, Path(location).read_text(encoding="utf-8").strip()

        post_watch = app_post_watch   # B518
        def _ws_wants():
            pairs = [v for k, v in known.items() if isinstance(v, tuple) and len(v) == 2]
            _dk = {}
            for n in list(known):
                try:
                    c = future_contract(n)
                except Exception:
                    c = None
                if c:
                    pairs.append((c["seg"], c["sid"]))
                    _dk[n] = (str(c["seg"]), str(c["sid"]))
            try:   # B608 (owner 17 Dec, shadow only): count buy / sell volume (delta) on these futures only - no options
                delta_fut.clear()
                delta_fut.update(_dk)
                if ws_feed.get("obj") is not None:
                    ws_feed["obj"].dkeys = set(_dk.values())
            except Exception:
                pass
            try:
                pairs.extend(books.open_instruments().values())
            except Exception:
                pass
            try:   # B518: keep ticking the option of a just-closed bot trade for 60 minutes (premium path after the exit; read-only)
                _nw = time.time()
                for _k in [k for k, v in post_watch.items() if v[2] < _nw]:
                    post_watch.pop(_k, None)
                pairs.extend((v[0], v[1]) for v in post_watch.values())
            except Exception:
                pass
            return list(dict.fromkeys((str(a), str(b)) for a, b in pairs))

        def _ws_opt_wants():   # B572: the 7 ATM strikes (CE + PE) of every name in the live-O window list
            out = [p for w in list(opt_win["names"].values()) for _k, ce, pe in w[2] for p in (ce, pe)]
            out += [p for w in list((opt_win.get("wide") or {}).values()) for _k, ce, pe in w[2] for p in (ce, pe)]   # B603 item 10: index +-10
            try:   # B603 item 4: strikes the bank was asked for and did not have (10 minutes)
                _nw = time.time()
                for _k in [k for k, v in list(bank_want.items()) if v < _nw]:
                    bank_want.pop(_k, None)
                out += list(bank_want)
            except Exception:
                pass
            return list(dict.fromkeys((str(a), str(b)) for a, b in out))

        def _ws_opt35_wants():   # B662
            return list(dict.fromkeys((str(a), str(b)) for w in list(slow_win["names"].values()) + list(leg_win["names"].values()) for _k, ce, pe in w[2] for a, b in (ce, pe)))

        if os.environ.get("BOTKING_PAPER_POLL") == "1" and market_feed_factory is None:
            ws_feed["obj"] = dhan_ws.LiveFeed(_ws_creds, _ws_wants, off_file=os.path.join(
                os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "ws-off"))
            if os.environ.get("BOTKING_WS_OPT", "1") != "0":   # B572: options on their own connection (BOTKING_WS_OPT=0 switches it off)
                ws_feed["opt"] = dhan_ws.LiveFeed(_ws_creds, _ws_opt_wants, off_file=os.path.join(
                    os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "ws-off"), label="opt")
                if SLOW_ON:   # B662: the slow shares' own connection; ws35-off = switched off by hand, ws35-auto-off = switched off for low memory
                    _pb = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
                    ws_feed["opt35"] = dhan_ws.LiveFeed(_ws_creds, _ws_opt35_wants, off_file=os.path.join(_pb, "ws-off"), label="opt35", slow=True,
                                                        off_extra=(os.path.join(_pb, "ws35-off"), os.path.join(_pb, "ws35-auto-off")))
    except Exception:
        ws_feed["obj"] = None
        ws_feed["opt"] = None
        ws_feed["opt35"] = None

    WS_QUOTE_QUIET_S = float(os.environ.get("BOTKING_WS_QUOTE_QUIET_S", "60"))   # B586 S2: a share's last tick counts this long while the feed is live
    WS_MISS_EVERY_S = float(os.environ.get("BOTKING_WS_MISS_EVERY_S", "15"))     # B586 S2: names without a tick go to Dhan at most this often
    ws_miss_last = [0.0]

    def dhan_count(lane):
        """B586 S5: count a request answered from live ticks (the report's DH line); never raises."""
        try:
            try:
                from . import dhan_feed as _df
            except ImportError:
                import dhan_feed as _df
            _df.count(lane)
        except Exception:
            pass

    def ws_px(seg, sid, max_age=5.0):
        f = ws_feed["obj"]
        hit = f.fresh(str(seg), str(sid), max_age) if f is not None else None
        if hit is None and ws_feed.get("opt") is not None:   # B572: an option the main connection has no fresh tick for may be on the options connection
            hit = ws_feed["opt"].fresh(str(seg), str(sid), max_age)
        return hit
    # ---- B286: memory bank (records trades, advice and outcomes; never touches an order) ----
    brain = None
    if os.environ.get("BOTKING_PAPER_POLL") == "1" or os.environ.get("BOTKING_BRAIN_FILE"):
        try:
            try:
                from . import brain_memory
            except ImportError:
                import brain_memory
            brain = brain_memory.BrainMemory(os.environ.get("BOTKING_BRAIN_FILE") or os.path.join(
                os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "brain-memory.sqlite3"))
        except Exception:   # the memory bank is optional: the paper engine and the advisor must run without it
            brain = None
    advice_cache = {"mt": {}, "data": {}}
    advice_state = {"last": {}, "changes": []}

    def advice_file(env_name, default, gz=False):
        path = os.environ.get(env_name, default)
        try:
            mt = os.stat(path).st_mtime
            if advice_cache["mt"].get(path) != mt:
                raw = open(path, "rb").read(8_000_000)
                if gz:
                    import gzip
                    raw = gzip.decompress(raw)
                advice_cache["data"][path] = json.loads(raw)
                advice_cache["mt"][path] = mt
            return advice_cache["data"].get(path) or {}
        except (OSError, ValueError, EOFError):
            return {}

    def advice_context(name):
        base = "/home/opc/botking-clone-v2-private/"
        bars = (advice_file("BOTKING_CANDLES_FILE", base + "candles-latest.json.gz", True).get("bars") or {}).get(name)
        daily = (advice_file("BOTKING_DAILY_FILE", base + "daily-latest.json").get("bars") or {}).get(name)
        box = (advice_file("BOTKING_BOXES_FILE", base + "boxes-latest.json").get("rows") or {}).get(name)
        scan = (advice_file("BOTKING_SCANNER_FILE", base + "scanner-latest.json").get("rows") or {}).get(name)
        tone = (box or {}).get("news_tone")
        return advisor.build_context(bars, daily, box, scan, tone, time.time()) if bars else None

    def advise_all():
        now = time.time()
        items = []
        with paper.lock:
            open_now = [dict(p) for p in paper.open_positions()]
        for pos in open_now:
            name = str(pos["symbol"]).split()[0] if pos.get("kind") == "OPTION" else pos["symbol"]
            ctx = advice_context(name)
            if not ctx:
                items.append({"id": pos["id"], "symbol": pos["symbol"], "action": "NO_DATA", "level": "watch",
                              "title": "इस नाम का कैंडल इतिहास अभी उपलब्ध नहीं", "reasons": []})
                continue
            item = advisor.assess(pos, ctx, now, paper.last_price.get(pos["symbol"]))
            items.append(item)
            try:   # B387: the owner's hand-placed trades get the same automatic protection as the bot's (never an exit)
                bot_ids = set()
                _ab = getattr(app.state, "auto_bot", None)
                _known = True
                if _ab is not None:
                    _l = _ab.taken_ids(strict=True)   # B644: never blocks the advice call > 2 s; a busy bot = skip this protect round
                    _known = _l is not None
                    bot_ids = set(_l or [])
                ch = advisor.auto_protect_changes(pos, item) if (_known and pos["id"] not in bot_ids and os.environ.get("BOTKING_MANUAL_AUTOPROTECT", "1") != "0") else {}
                if ch:
                    paper.edit_levels(pos["id"], ch)
                    what = " • ".join(("स्टॉप %s → %s" % (pos.get("stop"), ch["stop"])) if k == "stop" else ("टारगेट %s → %s" % (pos.get("target"), ch["target"])) for k in ch)
                    item["auto_applied"] = what
                    advice_state["changes"] = (advice_state["changes"] + [{"at": int(now), "id": pos["id"], "symbol": pos["symbol"], "action": "AUTO_PROTECT",
                                                                           "title": "ऑटो-सुधार: " + what, "new_stop": ch.get("stop"), "new_target": ch.get("target")}])[-100:]
            except Exception as exc:
                paper.last_error = type(exc).__name__
            try:   # B402: the owner's hand-placed option trades: money against the trade -> warning 1, 2, then exit on 3 (one count per recorder row, >= 3 min apart)
                if pos.get("kind") == "OPTION" and pos.get("status") == "OPEN" and pos.get("guard") is not False:
                    _ab2 = getattr(app.state, "auto_bot", None)
                    _bot_ids2 = set()
                    _known2 = True
                    if _ab2 is not None:
                        _l2 = _ab2.taken_ids(strict=True)   # B644: busy bot = skip this guard round (counted again next round)
                        _known2 = _l2 is not None
                        _bot_ids2 = set(_l2 or [])
                    if _known2 and pos["id"] not in _bot_ids2:
                        _gs = advice_state.setdefault("guard", {})
                        _g = _gs.setdefault(pos["id"], {"n": 0, "t": 0})
                        _ev = mflow.flow(auto_flow(name), now)
                        _fv = mflow.trade_view(_ev, 1 if "CE" in str(pos.get("symbol", "")).split() else -1)
                        if _fv is None or _fv["state"] != "ADVERSE":
                            _g["n"] = 0
                        elif _fv["t"] - _g["t"] >= 120:   # B405: one warning per 2 minutes of the money staying against the trade (a 'score -3' picture counts double)
                            _g["t"] = _fv["t"]
                            _g["n"] = min(3, _g["n"] + (2 if _fv["s"] <= -3 else 1))
                            _why = "फ्यूचर्स %s • कॉल %s • पुट %s" % (_ev.get("fut_state") or "-", _ev.get("cl") or "-", _ev.get("pl") or "-")
                            if _g["n"] >= 3 and os.environ.get("BOTKING_MANUAL_FLOW_EXIT") == "1":   # B456: warning only by default
                                _px = paper.last_price.get(pos["symbol"])
                                if isinstance(_px, (int, float)) and _px > 0:
                                    paper.close(pos["id"], _px, "FLOW_EXIT")
                                    _title = "पैसे ने 3 बार दिशा बदली → सौदा बंद (%s)" % _why
                                else:
                                    _title = None
                            else:
                                _title = "⚠ चेतावनी %d/3: पैसा आपके सौदे के उलटा चल रहा है (%s)" % (_g["n"], _why)
                            if _title:
                                advice_state["changes"] = (advice_state["changes"] + [{"at": int(now), "id": pos["id"], "symbol": pos["symbol"],
                                                                                       "action": "FLOW_WARN" if _g["n"] < 3 else "FLOW_EXIT", "title": _title}])[-100:]
                        if _g["n"] and _fv is not None and _fv["state"] == "ADVERSE" and _g["n"] < 3:
                            item["title"] = "⚠ चेतावनी %d/3: पैसा उलटा • %s" % (_g["n"], item.get("title", ""))
                            item["flow_warn"] = _g["n"]
            except Exception as exc:
                paper.last_error = type(exc).__name__
            if brain is not None:
                try:
                    brain.record_advice(item, now)
                except Exception as exc:
                    brain.last_error = type(exc).__name__
            if advice_state["last"].get(pos["id"]) not in (None, item["action"]) and item["action"] != "HOLD":
                ev = {"at": int(now), "id": pos["id"], "symbol": pos["symbol"], "action": item["action"], "title": item["title"],
                      "new_stop": item.get("new_stop"), "new_target": item.get("new_target")}
                advice_state["changes"] = (advice_state["changes"] + [ev])[-100:]
                try:
                    jpath = os.environ.get("BOTKING_ADVICE_JOURNAL", "/home/opc/botking-clone-v2-private/advice-journal.jsonl")
                    if os.path.exists(jpath) and os.path.getsize(jpath) > 400_000:   # B277: keep the last ~1500 lines
                        with open(jpath) as fh:
                            tail = fh.read().splitlines()[-1500:]
                        with open(jpath, "w") as fh:
                            fh.write("\n".join(tail) + "\n")
                    with open(jpath, "a") as fh:
                        fh.write(json.dumps(ev, separators=(",", ":")) + "\n")
                except OSError:
                    pass
            advice_state["last"][pos["id"]] = item["action"]
        return items

    @app.get("/clone-v2/paper/advice")
    def paper_advice(x_botking_key: Optional[str] = Header(default=None)):
        """B274: a live opinion on every open order (HOLD / RAISE_STOP / EXTEND_TARGET / AVERAGE_OK / AVERAGE_NO / REVIEW / EXIT)."""
        authorized(x_botking_key)
        return paper_json({"at": int(time.time()), "items": advise_all(), "changes": advice_state["changes"][-30:]})

    @app.get("/clone-v2/paper/suggest")
    def paper_suggest(symbol: str, side: str = "BUY", x_botking_key: Optional[str] = Header(default=None)):
        """B274: suggested stop-loss and target before the order, with the reasons and a plain verdict."""
        authorized(x_botking_key)
        if symbol not in known or side not in ("BUY", "SELL"):
            raise HTTPException(422, "Unknown symbol or side")
        ctx = advice_context(symbol)
        if not ctx:
            return paper_json({"ok": False, "reason": "इस नाम का कैंडल इतिहास अभी उपलब्ध नहीं"})
        return paper_json(advisor.suggest(side, ctx))

    @app.get("/clone-v2/paper/option-entry")
    def paper_option_entry(underlying: str, expiry: date, strike: float, side: str, premium: Optional[float] = None,
                           x_botking_key: Optional[str] = Header(default=None)):
        """B275: for BUYING one option contract: buy now (and the most worth paying), wait for a dip (with the premium to wait for) or avoid.
        `premium` is optional; without it the server reads the contract's LTP itself."""
        authorized(x_botking_key)
        index_name = underlying in ("NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY")
        # B284: a share's option plan is allowed when the caller passes the premium (advice only; no contract lookup, no order)
        # B324: ...or when the share's contract is in the server list (the premium is then read from Dhan like an index option)
        stock_contract = (not index_name and underlying in known and premium is None
                          and side in ("CE", "PE") and option_contract(underlying, expiry.isoformat(), strike, side) is not None)
        use_contract = index_name or stock_contract
        if side not in ("CE", "PE") or not (index_name or (underlying in known and (premium is not None or stock_contract))):
            raise HTTPException(422, "Unsupported option underlying or side")
        contract = option_contract(underlying, expiry.isoformat(), strike, side) if use_contract else None
        if use_contract and contract is None:
            raise HTTPException(422, NO_CONTRACT)
        ctx = advice_context(underlying)
        if not ctx:
            return paper_json({"ok": False, "reason": "अंडरलाइंग का कैंडल इतिहास अभी उपलब्ध नहीं"})
        if premium is None:
            if not regular_session_now():
                raise HTTPException(409, "Market closed: the plan needs a live premium (pass premium= to test)")
            premium = quote_one(contract["seg"], contract["sid"])
        if not (math.isfinite(premium) and premium > 0):
            raise HTTPException(422, "premium invalid")
        spot = ctx["price"]
        quote = server_quote_price(underlying)
        if quote:
            spot = quote[0]
        expiry_ts = datetime(expiry.year, expiry.month, expiry.day, 15, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))).timestamp()
        plan = advisor.option_entry(side == "CE", spot, strike, expiry_ts, premium, ctx, time.time())
        if brain is not None:
            try:
                brain.record_plan(underlying, expiry.isoformat(), strike, side, premium, plan)
            except Exception as exc:
                brain.last_error = type(exc).__name__
        if isinstance(plan, dict) and contract:   # B383: the bot needs the lot size (costs) and the expiry (option re-pricing)
            try:
                plan["lot_size"] = contract["lot"]
            except (KeyError, TypeError):
                pass
        return paper_json(plan)

    _rep_jobs = {}

    def _rules_try(orders):
        try:
            return rules_payload(orders=orders, full=True)
        except Exception as exc:   # the rest of the report still comes; its COV line then names every rule as missing
            return {"rows": [], "tot": [], "recs": [], "err": type(exc).__name__}

    @app.get("/clone-v2/server-report")
    def server_report(kind: str = "health", fresh: int = 0, x_botking_key: Optional[str] = Header(default=None)):
        """B276: a plain-text server report (versions, ages, counts, token hours, paper engine, auto checks) for the phone's copy button."""
        authorized(x_botking_key)
        try:
            from . import server_report as srep
        except ImportError:
            import server_report as srep
        _light = kind == "checks"   # B603 (owner 17 Dec): the phone Doctor's 5-minute check asks "checks" = the last health build up to 10 min old
        kind = kind if kind in ("health", "market", "orders", "code", "brief") else "health"   # B582: "code" = the one-button coded report
        # B495 (owner 10 Dec): in market hours the report took >20 s and the proxy answered 504. Now the report is built in a background thread;
        # this call waits at most 14 s for it, and a still-running build answers "pending" (the phone asks again). A report < 60 s old is reused.
        job = _rep_jobs.setdefault(kind, {"running": False, "out": None, "at": 0.0})
        # B603: a health build is reused for REPORT_REUSE_S (10 min) when the Doctor asks ("checks"), and in market hours also when an old
        # app asks "health" without fresh=1 (22 builds on 17 Dec came from the Doctor, 2 from the owner's button); the button asks fresh=1.
        _reuse = int(os.environ.get("BOTKING_REPORT_REUSE_S", "600")) if (kind == "health" and (_light or (not fresh and regular_session_now()))) else 60
        fresh = job["out"] is not None and time.time() - job["at"] < _reuse
        low_ram, _av = False, None
        try:   # B577: below ~50 MB free a forked report child (+190 MB) risks the OOM killer / 504; keep the last report (max 10 min old) instead
            _av = next(int(l.split()[1]) // 1024 for l in open("/proc/meminfo") if l.startswith("MemAvailable:"))
            # B607 (owner 17 Dec): in market hours keep 250 MB free - the 11:58 report build took free RAM down to 38 MB
            _min_av = int(os.environ.get("BOTKING_REPORT_MIN_AV_MARKET_MB", "250")) if regular_session_now() else int(os.environ.get("BOTKING_REPORT_MIN_AV_MB", "50"))
            low_ram = _av < _min_av and job["out"] is not None and time.time() - job["at"] < 600
        except Exception:
            low_ram = False
        if low_ram and not job["running"]:
            return paper_json(dict(job["out"], note="पुरानी रिपोर्ट (RAM कम, नई नहीं बनी)"))
        # B728 (31 Dec): a full build takes 150-170 MB, and the guard above only worked with a report of the last 10 minutes at hand - the first press
        # of the day built it whatever was free. In market hours that press now waits too, and says why.
        if not fresh and not job["running"] and kind in ("brief", "code", "market", "orders", "health") and regular_session_now():
            # B736: the check the phone's Doctor asks for by itself (12 s after the app opens, then every 5 minutes) was free of this guard and weighs as much as a
            # full report: 7 dips in market on 31 Dec, the lowest 60 MB free. It needs less now (only today's tape rows are read), so its limit is lower.
            _need = int(os.environ.get("BOTKING_CHECK_FIRST_AV_MB", "180") if kind == "health" else os.environ.get("BOTKING_REPORT_FIRST_AV_MB", "230"))
            if _av is not None and _av < _need:
                if kind == "health":   # no old fault goes along (the Doctor acts on faults); only the last good word on the token, so a wait is not read as a dead token
                    _tok = [c for c in ((job["out"] or {}).get("checks") or []) if c.get("name") == "token" and c.get("ok")] if time.time() - job["at"] < 3600 else []
                    return paper_json({"kind": kind, "text": "", "checks": _tok, "wait": "LOW_RAM", "free": _av, "need": _need, "reason": "सर्वर की मेमोरी अभी कम है (खाली %d MB, चाहिए %d) • जाँच रुकी है, सौदे चल रहे हैं • 2-3 मिनट बाद फिर होगी" % (_av, _need)})
                return paper_json({"kind": kind, "text": "", "wait": "LOW_RAM", "free": _av, "need": _need, "reason": "सर्वर की मेमोरी अभी कम है (खाली %d MB, चाहिए %d) • सौदों पर असर न हो, इसलिए रिपोर्ट नहीं बनाई • 2-3 मिनट बाद फिर दबाएँ" % (_av, _need)})
        if not fresh and not job["running"]:
            job["running"] = True

            def _work(job=job, kind=kind):
                try:
                    base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
                    orders = paper.orders() if kind in ("orders", "market", "code", "brief") else None
                    rep = paper.report(5) if kind in ("orders", "market", "code", "brief") else None
                    job["out"] = srep.build_isolated(base, time.time(), regular_session_now(), paper.heartbeat(), orders, rep, kind,
                                                     memory=(brain.summary() if brain is not None else None), guard=guard_report_lines(base),
                                                     **({"rules": _rules_try(orders)} if kind == "brief" else {}))
                    job["at"] = time.time()
                except Exception as exc:   # noqa: BLE001
                    job["out"] = {"text": "रिपोर्ट बनाने में गड़बड़: %s" % type(exc).__name__, "checks": [], "kind": kind, "at": int(time.time())}
                    job["at"] = time.time()
                finally:
                    job["running"] = False
                    try:   # B452: give the report's memory back to the OS
                        import gc
                        import ctypes
                        gc.collect()
                        ctypes.CDLL("libc.so.6").malloc_trim(0)
                    except Exception:
                        pass
            threading.Thread(target=_work, daemon=True).start()
        waited = 0.0
        while job["running"] and waited < 14.0 and not (job["out"] is not None and time.time() - job["at"] < _reuse):
            time.sleep(0.5)
            waited += 0.5
        if job["out"] is not None and not job["running"]:
            return paper_json(job["out"])
        # B589 (owner 16 Dec): a first press in market hours answered with a report hours old (15 Dec 22:46 at 09:24), which hid the live state.
        # An older report is now served only while it is at most REPORT_MAX_OLD_S (10 min) old; otherwise "pending", so the phone asks again.
        if job["out"] is not None and time.time() - job["at"] <= int(os.environ.get("BOTKING_REPORT_MAX_OLD_S", "600")):
            return paper_json(dict(job["out"], note="पुरानी रिपोर्ट (नई बन रही है)"))
        return paper_json({"pending": True, "text": "", "kind": kind})

    def guard_report_lines(base):
        """B408: for the server report - recorder health, the bot's trades, and every hand-placed option trade with its warning count."""
        out = []
        try:
            now = time.time()
            fp = os.path.join(base, "market-flow.jsonl")
            fa = (now - os.stat(fp).st_mtime) if os.path.exists(fp) else None
            pp = os.path.join(base, "flow-priority.json")
            pa = (now - os.stat(pp).st_mtime) if os.path.exists(pp) else None
            out.append("  रिकॉर्डर: फ़ाइल %s पुरानी • प्राथमिकता-सूची %s पुरानी" % (
                ("%d सेकंड" % fa) if fa is not None else "नहीं बनी", ("%d सेकंड" % pa) if pa is not None else "नहीं बनी"))
            _ab = getattr(app.state, "auto_bot", None)
            if _ab is not None:
                out.extend(_ab.guard_lines(now))
                bot_ids = set(_ab.taken_ids())   # B644 (display only)
            else:
                bot_ids = set()
            with paper.lock:
                mine = [dict(p) for p in paper.open_positions() if p.get("id") not in bot_ids]
            for p in mine:
                nm = str(p["symbol"]).split()[0] if p.get("kind") == "OPTION" else p["symbol"]
                if p.get("kind") != "OPTION":
                    out.append("  हाथ का सौदा %s: शेयर/फ्यूचर — पैसे की निगरानी सिर्फ़ ऑप्शन पर" % p["symbol"])
                    continue
                g = (advice_state.get("guard") or {}).get(p["id"]) or {}
                ev = mflow.flow(auto_flow(nm), now)
                fv = mflow.trade_view(ev, 1 if "CE" in str(p.get("symbol", "")).split() else -1)
                out.append("  हाथ का सौदा %s • निगरानी %s • चेतावनी %s/3 • पैसा: %s" % (
                    p["symbol"], "बंद" if p.get("guard") is False else "चालू", g.get("n", 0),
                    ("%s (स्कोर %+d)" % (fv["state"], fv["s"])) if fv else "डेटा नहीं (ताज़ा रिकॉर्ड नहीं)"))
        except Exception as exc:
            out.append("  निगरानी की रिपोर्ट नहीं बनी (%s)" % type(exc).__name__)
        return out

    def brain_snapshot(pos):
        name = str(pos["symbol"]).split()[0] if pos.get("kind") == "OPTION" else pos["symbol"]
        d = (1 if "CE" in str(pos.get("symbol", "")).split() else -1) if pos.get("kind") == "OPTION" else (1 if pos.get("side") == "BUY" else -1)
        try:
            from . import brain_memory as bm
        except ImportError:
            import brain_memory as bm
        return bm.entry_snapshot(advice_context(name), advisor.agreement, d)

    def brain_sync():
        """Every 10 s (also outside market hours): first sight of a trade -> entry context; closed -> outcome; daily backup after 16:00 IST."""
        if brain is None:
            return
        try:
            with paper.lock:
                rows = [dict(p) for p in paper.positions[-300:]]
            brain.sync(rows, brain_snapshot, time.time())
            brain.backup_daily(time.time())
        except Exception as exc:
            brain.last_error = type(exc).__name__

    def advice_loop():
        while True:
            time.sleep(10)
            try:
                if regular_session_now():
                    advise_all()
            except Exception as exc:
                paper.last_error = type(exc).__name__
            brain_sync()

    def oi_backtest_loop():
        """B293: once a day after the close (or on a weekend) read last week's rolling-option OI and compare 9:20 OI change with the day and the next day.
        Read-only analysis; the result lands in oi-backtest.json/.txt and in the server report. Never touches orders or advice."""
        try:
            from . import oi_backtest as ob
        except ImportError:
            import oi_backtest as ob
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        while True:
            time.sleep(1800)
            try:
                ist = datetime.now(timezone(timedelta(hours=5, minutes=30)))
                if ist.weekday() >= 5 or ist.hour >= 16:
                    ob.maybe_run(os.path.join(base, "oi-backtest.json"), os.path.join(base, "oi-backtest.txt"), provider, path_window=os.path.join(base, "oi-window.txt"))
            except Exception as exc:
                paper.last_error = type(exc).__name__

    PAPER_MAX_PHONE_GAP = 0.015

    quote_cache = {"mt": None, "data": {}}

    def carried_old(row, max_age):
        """B587 (33c, owner 15 Dec): a row the runner CARRIED over (the name had no price this turn) is as old as its "c" time, not the file's."""
        c = row.get("c") if isinstance(row, dict) else None
        return type(c) in (int, float) and time.time() - c > max_age

    def server_quote_price(symbol, max_age=10):
        """B270: (price, table time) from the server quote lane when the market is open and the table is fresh, else None."""
        if symbol in known:   # B440: a live tick first
            _t = ws_px(known[symbol][0], known[symbol][1], min(5.0, max_age))
            if _t:
                return _t, time.time()
        path = os.environ.get("BOTKING_QUOTES_FILE", "/home/opc/botking-clone-v2-private/quotes-latest.json")
        try:
            mt = os.stat(path).st_mtime
            if quote_cache["mt"] != mt:   # B277: parse the file once per change, not once per symbol
                quote_cache["data"] = json.loads(read_private_text("BOTKING_QUOTES_FILE", path, 65536))
                quote_cache["mt"] = mt
            data = quote_cache["data"]
            row = data["rows"][symbol]
            ltp, at = float(row["ltp"]), float(data["at"])
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if not data.get("market_open") or not ltp > 0 or time.time() - at > max_age or carried_old(row, max_age):
            return None
        return ltp, at

    def paper_fast_once():
        """B270: stop-loss / target check from the server quote lane (about every 3 s), no extra Dhan call.
        B440: with the live tick feed every second, options too (their tick price), and the live futures (money flow) from ticks."""
        opt_inst = {}
        try:
            opt_inst = books.open_instruments()
        except Exception:
            pass
        symbols = [x for x in books.open_symbols() if x in known or x in opt_inst]
        prices = {}
        for sym in symbols:
            if sym in opt_inst:
                _t = ws_px(opt_inst[sym][0], opt_inst[sym][1], 5.0)
                if _t:
                    prices[sym] = _t
                    opt_px_seen[(opt_inst[sym][0], str(opt_inst[sym][1]))] = (_t, time.monotonic())
                    px_src_seen[sym] = ("tick", time.time())
                continue
            hit = server_quote_price(sym)
            if hit:
                prices[sym] = hit[0]
        try:
            f = ws_feed["obj"]
            if f is not None:
                now = time.time()
                _added = False
                _alive = _ws_alive(f, now)
                _busy = {str(s).split()[0] for s in opt_inst}
                for n, (seg, sid) in live_fut_targets(opt_inst).items():
                    if fut_slow(n, _busy):   # B662: a slow share's sample every 20 s is enough for its once-a-minute F
                        if now - slow_fut_at.get(n, 0) < SLOW_FUT_S:
                            continue
                        slow_fut_at[n] = now
                    r = f.row(str(seg), str(sid))
                    if r and r.get("ltp") and r.get("oi") and now - r.get("t", 0) <= (LIVE_FUT_QUIET_S if _alive else 10):
                        if live_fut["obj"] is None:
                            live_fut["obj"] = mflow.LiveFut(os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), mflow.LIVE_FILE_NAME))
                        live_fut["obj"].add(n, now, r["ltp"], r["oi"])
                        _added = True
                if _added:
                    live_fut["obj"].flush(now)
                tick_bars_feed(f, now)
        except Exception:
            pass
        lows = pending_lows(opt_inst)
        return books.observe(prices, lows) if (prices or lows) else []

    def pending_lows(opt_inst):
        """B651 (owner 21 Dec): the lowest live tick of each WAITING option since the previous 1 s check, only ticks after the order was placed,
        so a dip to the order price between two checks still fills it."""
        out = {}
        try:
            for p in books.pending_positions():
                sym = p.get("symbol")
                if sym not in opt_inst:
                    continue
                seg, sid = opt_inst[sym]
                for f in (ws_feed.get("obj"), ws_feed.get("opt")):
                    tl = getattr(f, "take_low", None) if f is not None else None
                    got = tl(str(seg), str(sid)) if tl else None
                    if got and got[0] and got[1] is not None and got[1] >= float(p.get("opened_at") or 0) - 0.5:
                        out[sym] = min(out.get(sym, got[0]), got[0])
        except Exception:
            pass
        return out

    tick_bars = {"obj": None}

    def tick_bars_feed(f, now):
        """B564: 1-minute candles from the live ticks for the indices + the names the runner fetches every sweep
        (open/waiting trades, shortlist, next batch); written every 5 s. The runner uses them between Data-API checks."""
        if not regular_session_now() or not _ws_alive(f, now):
            return
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        if tick_bars["obj"] is None:
            tick_bars["obj"] = mflow.TickBars(os.path.join(base, mflow.TICK_BARS_FILE))
        tb = tick_bars["obj"]
        if now - tick_bars.get("names_at", 0) > 30:
            _pf = os.path.join(base, "flow-priority.json")
            _o, _p = mflow.read_priority(_pf, now)
            tick_bars["names"] = [n for n in dict.fromkeys(["NIFTY", "BANKNIFTY", "SENSEX"] + list(_o) + list(_p) + list(mflow.read_batch(_pf, now))) if n in known]
            tick_bars["names_at"] = now
        for n in tick_bars.get("names") or []:
            seg, sid = known[n]
            r = f.row(str(seg), str(sid))
            if r and r.get("ltp") and now - r.get("t", 0) <= 2:
                tb.add(n, now, r["ltp"], r.get("vol"))
        tb.flush(now)

    def ws_status_write():
        f = ws_feed["obj"]
        if f is None:
            return
        try:
            p = os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "ws-status.json")
            tmp = p + ".tmp"
            extra = {"at": time.time(), "preopen": dict(ws_preopen), "lo": dict(live_oi_st)}   # B572
            try:   # B603 items 15/18: bank use, tier-1 tick age of each open trade, window sizes
                extra["bank"] = dict(bank_st, want=len(bank_want), win=len(opt_win.get("names") or {}), wide=len(opt_win.get("wide") or {}))
                _t1 = {}
                _nw = time.time()
                for _sym, (_sg, _sd) in list(books.open_instruments().items()):
                    _r = None
                    for _f in (f, ws_feed.get("opt")):
                        _r = (_f.row(str(_sg), str(_sd)) if _f is not None else None) or _r
                    _t1[_sym[:24]] = int(_nw - _r["t"]) if _r and _r.get("t") else None
                extra["t1"] = _t1
            except Exception:
                pass
            o = ws_feed.get("opt")
            if o is not None:
                os_ = o.status()
                extra["opt"] = {k: os_.get(k) for k in ("connected", "age", "subs", "fresh5", "connects", "errors", "drops_n", "down_s", "resubs", "silence", "error", "unsubs")}
            s35 = ws_feed.get("opt35")   # B662
            if s35 is not None:
                _s = s35.status()
                extra["opt35"] = dict({k: _s.get(k) for k in ("connected", "age", "subs", "connects", "errors", "drops_n", "down_s", "error", "packets", "conn_wait")},
                                      **{k: slow_st.get(k) for k in ("names", "ok", "at", "why", "off", "mem", "err")})
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(dict(f.status(), **extra), fh)
            os.replace(tmp, p)
        except Exception:
            pass

    ws_preopen = {}
    live_oi_st = {"names": 0, "ok": 0, "surges": 0, "at": None}
    surge_rec = {"obj": None}
    ATM_INDEXES = ("NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY")
    OPT_WIN_MAX = int(os.environ.get("BOTKING_OPT_WIN_MAX", "60"))   # B603: was 24
    IDX_WIDE = int(os.environ.get("BOTKING_IDX_WIDE", "10"))   # B603: index strikes each side on the live feed (PCR)

    def opt_window_refresh(now):
        """B572: every 30 s - which names get a live O window (indices + open trades + shortlist, at most 24) and their 7 ATM strikes
        around the spot price from the main connection. A name with no fresh spot keeps its last window."""
        if now - opt_win["at"] < 30:
            return
        opt_win["at"] = now
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        _o, _p = mflow.read_priority(os.path.join(base, "flow-priority.json"), now)
        # B603 item 9 (owner 17 Dec, tier 3): every option name gets its ATM+-3 window on the live feed (was the first 24), so every O is live
        # B662: option_known holds ~2,800 registry equities, so "+ sorted(option_known)" cut at OPT_WIN_MAX only added names without options and the
        # shares of the table never got a window. Now: the fast names first; the other shares have their own slow connection (slow_oi_loop).
        names = [n for n in dict.fromkeys(list(ATM_INDEXES) + list(ACTIVE_STOCKS) + list(_o) + list(_p) + ([] if SLOW_ON else slow_roster(now)))
                 if n in option_known][:OPT_WIN_MAX]
        f = ws_feed["obj"]
        new = {}
        wide = {}
        for n in names:
            try:
                seg, sid = option_known[n]
                r = f.row(str(seg), str(sid)) if f is not None else None
                spot = r.get("ltp") if r and now - r.get("t", 0) <= 300 else None
                if spot is None:
                    if n in opt_win["names"]:
                        new[n] = opt_win["names"][n]
                    continue
                _day = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).date().isoformat()
                _c = opt_win.setdefault("es", {}).get(n)
                if _c and _c[0] == _day:
                    es = _c[1]
                else:
                    es = auto_strikes(n, nearest=True)   # the chain call's expiry (the nearest listed one), so the two leans compare
                    opt_win["es"][n] = (_day, es)
                if not es:
                    continue
                w = mflow.atm_window_pairs(es[1], spot, lambda k, side, _n=n, _e=es[0]: option_contract(_n, _e, k, side))
                if w:
                    new[n] = (es[0], w[0], w[1])
                if (n in ATM_INDEXES or n in ACTIVE_STOCKS) and IDX_WIDE > 3:   # B662: the active share too   # B603 item 10: indices +-10 strikes for a live PCR (the O lean keeps its 7 strikes)
                    ww = mflow.atm_window_pairs(es[1], spot, lambda k, side, _n=n, _e=es[0]: option_contract(_n, _e, k, side), half=IDX_WIDE)
                    if ww:
                        wide[n] = (es[0], ww[0], ww[1])
            except Exception:
                continue
        opt_win["names"] = new
        opt_win["wide"] = wide

    prev_oi_day = {"day": None, "v": {}}

    def chain_prev_oi(name, exp, strike, side, day):
        """B581: previous-day OI of one option leg from the stored chain (it does not change in the day), cached per day."""
        if prev_oi_day["day"] != day:
            prev_oi_day.update(day=day, v={})
        key = (name, str(exp), float(strike), side)
        v = prev_oi_day["v"].get(key)
        if v is None and time.time() - prev_oi_day["v"].get((name, "_t"), 0) >= 60:   # a missing leg looks in the chain again at most once a minute
            prev_oi_day["v"][(name, "_t")] = time.time()
            c = auto_chain_rows(name)
            if c and str(c.get("expiry")) == str(exp):
                for r in c.get("rows") or []:
                    try:
                        for sd in ("ce", "pe"):
                            po = (r.get(sd) or {}).get("previous_oi")
                            if type(po) in (int, float):
                                prev_oi_day["v"][(name, str(exp), float(r.get("strike")), sd)] = po
                    except (TypeError, ValueError):
                        continue
            v = prev_oi_day["v"].get(key)
        return v

    def live_oi_write(now):
        """B572: every ~5 s in the session - one entry per window with every leg's OI / previous OI / premium (the runner makes the O lean),
        plus ATM spread and volume surges (record only). Nothing is written when the options connection is not live."""
        o = ws_feed.get("opt")
        if o is None:
            return
        try:
            _i = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
            if _i.weekday() < 5 and 9 * 60 + 10 <= _i.hour * 60 + _i.minute < 15 * 60 + 30:
                opt_window_refresh(now)   # from 09:10, so the options connection is subscribed (and checked) before the open
            if not regular_session_now():
                return
            if not _ws_alive(o, now):
                live_oi_st.update(ok=0, names=len(opt_win["names"]))
                return
            base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
            if surge_rec["obj"] is None:
                surge_rec["obj"] = mflow.SurgeRec(os.path.join(base, mflow.SURGE_FILE))
            day = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).date().isoformat()
            out, why, oa = {}, {}, {}
            for n, (exp, atm, pairs) in list(opt_win["names"].items()):
                e = mflow.live_oi_entry((atm, pairs), o.row, now, prev_oi=lambda k, side, _n=n, _x=exp: chain_prev_oi(_n, _x, k, side, day), why=why)
                if e:
                    e["exp"] = exp
                    out[n] = e
                    oa[n] = leg_age(o, pairs, now)[1]   # B662
                    surge_rec["obj"].add(n, now, e.get("vol"), e.get("spr"), day=day)
                    if m9["bot"] is not None and n in ACTIVE_STOCKS and now % 60 < 6 and gap_expiry(n, exp):   # B667: the usual buy / sell gap of the day
                        m9["bot"].note_spread(n, e.get("spr"), now)
            mflow.write_live_oi(os.path.join(base, mflow.LIVE_OI_FILE), out, now)
            live_oi_st.update(names=len(opt_win["names"]), ok=len(out), surges=surge_rec["obj"].n, at=int(now), why=why, oa=oa)
            try:   # B603 item 10: live PCR (put OI / call OI) over each index's +-10 strikes - report only, no vote
                pcr = {}
                for n, (exp, atm, pairs) in list((opt_win.get("wide") or {}).items()):
                    c = p_ = 0
                    for _k, ce, pe in pairs:
                        rc, rp = o.row(*ce), o.row(*pe)
                        c += (rc or {}).get("oi") or 0
                        p_ += (rp or {}).get("oi") or 0
                    if c > 0:
                        pcr[n] = round(p_ / float(c), 2)
                live_oi_st["pcr"] = pcr
                live_oi_st["pcr_at"] = int(now)
            except Exception:
                pass
        except Exception as exc:
            live_oi_st["err"] = type(exc).__name__

    def leg_age(feed, pairs, now):
        """B662: (newest, median) seconds since the last packet of a window's contracts - the true age of its OI; (None, None) without any."""
        a = sorted(now - r["oi_t"] for _k, ce, pe in pairs for r in (feed.row(*ce), feed.row(*pe)) if r and type(r.get("oi_t")) in (int, float))
        return (int(max(0, a[0])), int(max(0, a[len(a) // 2]))) if a else (None, None)

    def live_chain_row(name, crow, now=None):
        """B662: the stored chain row of a FAST name with the live OI, premium and day volume of its +-10 strikes put in, where the live packet is
        newer than the chain and at most 2 minutes old. IV, greeks, PCR and max pain stay the chain's. Any other row comes back as it is."""
        now = time.time() if now is None else now
        o = ws_feed.get("opt")
        win = (opt_win.get("wide") or {}).get(name) or (opt_win.get("names") or {}).get(name)
        if o is None or name not in FAST_NAMES or not isinstance(crow, dict) or not win or str(win[0]) != str(crow.get("expiry")) or not _ws_alive(o, now):
            return crow
        aw = (crow.get("metrics") or {}).get("atm_window")
        rows = aw.get("rows") if isinstance(aw, dict) else None
        if not isinstance(rows, list):
            return crow
        by = {float(k): (ce, pe) for k, ce, pe in win[2]}
        t0 = float(crow.get("t") or 0)
        out, n = [], 0
        for r in rows:
            q = by.get(float(r.get("strike") or 0)) if isinstance(r, dict) else None
            if q:
                r = dict(r)
                for side, pair in (("ce", q[0]), ("pe", q[1])):
                    x = o.row(*pair) or {}
                    if isinstance(r.get(side), dict) and x.get("ltp") and type(x.get("oi")) is int and t0 <= (x.get("oi_t") or 0) and now - x["oi_t"] <= 120:
                        r[side] = dict(r[side], oi=x["oi"], last_price=x["ltp"])
                        if type(x.get("vol")) is int and x["vol"] > 0:
                            r[side]["volume"] = x["vol"]
                        n += 1
            out.append(r)
        return dict(crow, metrics=dict(crow["metrics"], atm_window=dict(aw, rows=out)), live_legs=n) if n else crow

    # ---- B662: the slow shares - own connection (opt35), own thread, own file (live-oi35.json), once a minute ----
    SLOW_EVERY_S = 60.0
    SLOW_MEM_MB = int(os.environ.get("BOTKING_WS35_MIN_MB", "100"))   # 22 Dec market hours had 300-385 MB free
    SLOW_MEM_HITS = 6   # low six times in a row (one look every 10 s), so a short dip does not switch it off

    def slow_roster(now):
        """The table's shares that are not fast (from the runner's own table file, looked at every 5 minutes)."""
        if now - slow_win["roster_at"] >= 300 or not slow_win["roster"]:
            slow_win["roster_at"] = now
            try:
                rows = advice_file("BOTKING_BOXES_FILE", os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "boxes-latest.json")).get("rows") or {}
                got = sorted(n for n in rows if n in option_known and n not in FAST_NAMES and n not in ATM_INDEXES)
                if got:
                    slow_win["roster"] = got
            except Exception:
                pass
        return list(slow_win["roster"])

    def slow_strikes(day, names):
        """name -> (nearest listed expiry, its strikes), read from the contract file once a day in ONE pass (it has every strike of every name)."""
        if slow_win["es_day"] != day or not slow_win["es"]:
            option_contract("NIFTY", "2000-01-01", 0.0, "CE")   # loads the contract file into the cache
            want, by = set(names), {}
            for k in list(contract_cache["data"]):
                a = k.split("|")
                if len(a) == 4 and a[3] == "CE" and a[0] in want and a[1] >= day:
                    try:
                        by.setdefault(a[0], {}).setdefault(a[1], []).append(float(a[2]))
                    except ValueError:
                        continue
            slow_win["es"] = {n: (min(v), sorted(v[min(v)])) for n, v in by.items()}
            slow_win["es_day"] = day
        return slow_win["es"]

    def slow_window_refresh(now):
        """Each slow share's 7 strikes around its live price (main connection). No fresh price: the last window stays."""
        f = ws_feed["obj"]
        day = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        names = slow_roster(now)
        es = slow_strikes(day, names)
        new = {}
        for n in names:
            try:
                r = f.row(str(option_known[n][0]), str(option_known[n][1])) if f is not None else None
                spot = r.get("ltp") if r and now - r.get("t", 0) <= 300 else None
                old = slow_win["names"].get(n)
                if not es.get(n) or spot is None:
                    if old and es.get(n) and old[0] == es[n][0]:
                        new[n] = old
                    continue
                w = mflow.atm_window_pairs(es[n][1], spot, lambda k, side, _n=n, _e=es[n][0]: option_contract(_n, _e, k, side))
                if w:
                    new[n] = (es[n][0], w[0], w[1])
            except Exception:
                continue
        slow_win["names"] = new

    def slow_oi_write(now):
        """One pass over the slow shares: every leg's live OI and premium against yesterday's OI saved by the evening chain pass (prev-oi.json).
        A share without yesterday's OI stays empty - nothing here ever asks Dhan. Each entry's time is its newest packet, not the time of writing."""
        o = ws_feed.get("opt35")
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        path = os.path.join(base, mflow.LIVE_OI35_FILE)
        roster = slow_roster(now)
        if o is None or not _ws_alive(o, now):
            slow_st.update(ok=0, names=len(roster))
            return 0
        day = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        prev = mflow.prev_oi_read(os.path.join(base, mflow.PREV_OI_FILE), day)
        out, codes, why = {}, {}, {}
        for n in roster:
            w = slow_win["names"].get(n)
            if not w:
                codes[n] = "win"
                continue
            exp, atm, pairs = w
            p = prev.get(n)
            one = {}
            e = mflow.live_oi_entry((atm, pairs), o.row, now, prev_oi=mflow.prev_oi_of(p, exp), why=one)
            if not e:
                codes[n] = next(iter(one), "?")
                continue
            newest, mid = leg_age(o, pairs, now)
            if newest is None or newest > 600:
                codes[n] = "old"
                continue
            e.update(exp=exp, t=int(now - newest), oa=mid)
            out[n] = e
            if m9["bot"] is not None and gap_expiry(n, exp):   # B667
                m9["bot"].note_spread(n, e.get("spr"), now)
        for c in codes.values():
            why[c] = why.get(c, 0) + 1
        mflow.write_live_oi(path, out, now, extra={"why": codes})
        slow_st.update(ok=len(out), names=len(roster), at=int(now), why=why)
        return len(out)

    # ---- B712: the five names of the day ----
    def fast_follow(now):
        """The shares with fast live data today: the owner's (BSE) and the shares among today's five. Changed in place - every reader sees it at the next look - and written
        down for the runner, which reads the option chains."""
        if _AST.upper() == "ALL":
            return
        want = list(BASE_STOCKS) + [n for n in app.state.auto_bot.live_names() if n not in ATM_INDEXES and n not in BASE_STOCKS and n in option_known]
        if want != list(ACTIVE_STOCKS):
            ACTIVE_STOCKS[:] = want
            FAST_NAMES[:] = ["NIFTY", "BANKNIFTY", "SENSEX"] + want
            slow_win["roster_at"] = 0.0
        day = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        nfive.write_active(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), day, ["NIFTY", "BANKNIFTY", "SENSEX"] + want, now)

    def gap_expiry(name, exp):
        """Is this the option the 09:31 version buys tomorrow? In a month's last days it is the next month's, and the gap of the old one says nothing about it."""
        m = (leg_win["plan"].get(name) or {}).get("morn")
        return not m or str(m) == str(exp)

    def legs_tick(now):
        """Every minute of the session: each name's option of TOMORROW - where that is not the nearest month, three strikes of it join the slow connection - and one look at gap,
        premium and turnover every five minutes. Uses only the live feed, never a Dhan call."""
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        d = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
        day = d.date().isoformat()
        names = ["NIFTY", "BANKNIFTY", "SENSEX"] + sorted(set(slow_roster(now)) | set(ACTIVE_STOCKS))
        if leg_win["key"] != (day, names):
            nxt = next((x for x in (d + timedelta(days=k) for k in range(1, 12)) if m9_trading_day(x.timestamp())), d + timedelta(days=1))
            option_contract("NIFTY", "2000-01-01", 0.0, "CE")   # loads the contract file into the cache
            leg_win.update(key=(day, names), plan=nfive.plan(contract_cache["data"], names, day, nxt.date().isoformat(), mpick.ROLL_DAYS))
        if leg_win["obj"] is None:
            leg_win["obj"] = nfive.Legs(base)
        f, new = ws_feed["obj"], {}
        for n, p in leg_win["plan"].items():
            try:
                k = option_known.get(n)
                r = f.row(str(k[0]), str(k[1])) if f is not None and k else None
                spot = r.get("ltp") if r and now - r.get("t", 0) <= 300 else None
                if spot is None:
                    leg_win["obj"].missed(n, "price", now)   # B729
                    new.update({x: w for x, w in leg_win["names"].items() if x[0] == n})
                    continue
                for e in {p["near"], p["buy"], p["morn"]}:
                    w = mflow.atm_window_pairs(p["ks"][e], spot, lambda s_, side, _n=n, _e=e: option_contract(_n, _e, s_, side), half=1)
                    if not w:
                        if e == p["buy"]:
                            leg_win["obj"].missed(n, "hole", now)
                        continue
                    if e != p["near"]:
                        new[(n, e)] = (e, w[0], w[1])
                    elif n not in slow_win["names"] and n not in opt_win["names"]:
                        if e == p["buy"]:
                            leg_win["obj"].missed(n, "hole", now)   # B729: the 7 strikes around the price are not whole (one without its CALL or PUT), so the name has no live options at all - INFY, 30 Dec
                        continue
                    c = option_contract(n, e, w[0], "CE") or {}
                    if e == p["buy"] and now - leg_win["obj"].last.get((n, e), 0) > 1800:
                        leg_win["obj"].missed(n, "quote", now)
                    if leg_win["obj"].note(n, e, w[0], [(s_, m9_row(*ce), m9_row(*pe)) for s_, ce, pe in w[1]], c.get("lot"), now) and e == p["morn"] != p["near"] and m9["bot"] is not None and n not in ATM_INDEXES:
                        m9["bot"].note_spread(n, leg_win["obj"].rows[n][e]["g"][-1], now)
            except Exception:
                continue
        leg_win["names"] = new
        if now - leg_win["obj"].saved >= 290:
            leg_win["obj"].save(now, leg_win["plan"])

    def mem_avail_mb():
        try:
            return next(int(l.split()[1]) // 1024 for l in open("/proc/meminfo") if l.startswith("MemAvailable:"))
        except (OSError, ValueError, StopIteration):
            return None

    def slow_guard(now, avail):
        """Low memory six looks in a row: only the slow connection is switched off for the rest of the day (ws35-auto-off). The file is dated,
        so the next morning it is tried again. Never touches the fast connections."""
        base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
        p = os.path.join(base, "ws35-auto-off")
        day = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        slow_st["mem"] = avail
        slow_st["low"] = slow_st.get("low", 0) + 1 if type(avail) is int and avail < SLOW_MEM_MB else 0
        off = None
        if os.path.exists(os.path.join(base, "ws35-off")):
            off = "hand"
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as fh:
                    d = json.load(fh)
            except (OSError, ValueError):
                d = {}
            if d.get("day") != day:
                os.remove(p)
            else:
                off = off or "mem %sMB@%s" % (d.get("mb"), d.get("hm"))
        elif slow_st["low"] >= SLOW_MEM_HITS and regular_session_now():
            with open(p, "w", encoding="utf-8") as fh:
                json.dump({"day": day, "mb": avail, "hm": datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M")}, fh)
            off = off or "mem %sMB" % avail
        slow_st["off"] = off
        return off

    def slow_oi_loop():
        while True:
            time.sleep(10)
            try:
                now = time.time()
                _i = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
                hm = _i.hour * 60 + _i.minute
                if now - slow_win.get("follow", 0) >= 60:   # B712
                    slow_win["follow"] = now
                    fast_follow(now)
                if _i.weekday() >= 5 or not (9 * 60 + 5 <= hm < 15 * 60 + 31):
                    if slow_win["names"] and hm >= 15 * 60 + 31:
                        slow_win["names"] = {}   # the day is over: subscriptions and windows are dropped
                        leg_win["names"] = {}
                    continue
                if slow_guard(now, mem_avail_mb()):
                    slow_st["ok"] = 0
                    continue
                if now - slow_win["at"] >= SLOW_EVERY_S - 1:
                    slow_win["at"] = now
                    slow_window_refresh(now)
                    if regular_session_now():
                        try:   # B712
                            legs_tick(now)
                        except Exception as exc:
                            slow_st["legs_err"] = type(exc).__name__
                        slow_oi_write(now)
                slow_st["err"] = None
            except Exception as exc:
                slow_st["err"] = type(exc).__name__

    def ws_preopen_check(now):
        """B572: 09:10-09:14 - is each connection open with contracts subscribed and packets coming? If not, re-open it once
        (09:10 check) and look again at 09:14. The result goes to ws-status.json (report line)."""
        ist = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
        hm = ist.hour * 60 + ist.minute
        if ist.weekday() >= 5 or not (9 * 60 + 10 <= hm < 9 * 60 + 15):
            return
        day = ist.date().isoformat()
        if ws_preopen.get("day") != day:
            ws_preopen.clear()
            ws_preopen["day"] = day

        def ok(f):
            st = getattr(f, "st", None) or {}
            return bool(st.get("connected")) and len(getattr(f, "subs", ()) or ()) > 0 and st.get("last") is not None \
                and st.get("since") is not None and st["last"] >= st["since"]
        feeds = [("main", ws_feed["obj"]), ("opt", ws_feed.get("opt"))]
        if "first" not in ws_preopen:
            res = {k: ok(f) for k, f in feeds if f is not None}
            ws_preopen["first"] = res
            ws_preopen["kick"] = [k for k, v in res.items() if not v]
            for k, f in feeds:
                if f is not None and k in ws_preopen["kick"]:
                    f.reconnect()
        elif hm >= 9 * 60 + 14 and "last" not in ws_preopen:
            ws_preopen["last"] = {k: ok(f) for k, f in feeds if f is not None}

    digest_at = [0.0]

    def digest_write():
        """B553: the compact coded digest (digest.json) every ~10 minutes; never raises."""
        try:
            try:
                from . import data_digest as _dd
            except ImportError:
                import data_digest as _dd
            now = time.time()
            if now - digest_at[0] < _dd.WRITE_EVERY_S:
                return
            digest_at[0] = now
            trades = wins = None
            try:
                day = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30))).date().isoformat()
                tk = [t for t in (auto.state.get("taken") or []) if str(datetime.fromtimestamp(t.get("t") or 0, timezone(timedelta(hours=5, minutes=30))).date()) == day] if isinstance(auto.state.get("taken"), list) else None
                trades = len(tk) if tk is not None else None
                jr = [j for j in (auto.state.get("journal") or []) if isinstance(j.get("exit"), dict) and str(datetime.fromtimestamp(j["exit"].get("t") or 0, timezone(timedelta(hours=5, minutes=30))).date()) == day]
                wins = sum(1 for j in jr if type(j["exit"].get("pnl")) in (int, float) and j["exit"]["pnl"] > 0)
            except Exception:
                pass
            try:
                pnl = paper._today_net()
            except Exception:
                pnl = None
            try:
                try:
                    from . import arm_watch as _aw
                except ImportError:
                    import arm_watch as _aw
                arm = bool(_aw.cached(now).get("got"))
            except Exception:
                arm = None
            _dd.write(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), now, trades=trades, wins=wins, pnl=pnl, arm=arm)
        except Exception:
            pass

    def paper_fast_loop():
        k = 0
        while True:
            time.sleep(1 if ws_feed["obj"] is not None else 3)   # B440: every second when ticks arrive (no Dhan call in this loop)
            k += 1
            try:
                paper_fast_once()
            except Exception as exc:
                paper.last_error = type(exc).__name__
            if k % 5 == 0 and ws_feed["obj"] is not None:   # B572: live O windows (options connection) + the 09:10-09:14 check
                _n5 = time.time()
                live_oi_write(_n5)
                ws_preopen_check(_n5)
            if k % 10 == 0:
                ws_status_write()
                digest_write()

    live_fut = {"obj": None}
    live_fut_off = [0.0]
    LIVE_FUT_MAX = 60
    LIVE_FUT_QUIET_S = 90   # B564: a future with no trade for a while still has its last price - while the feed itself is live (a packet in the last 5 s) a row up to 90 s old counts (was 10 s: only the 11-13 busiest futures qualified)

    def _ws_alive(f, now):
        try:
            st = getattr(f, "st", None) or {}   # the plain state dict (status() would also count every row each second)
            return bool(st.get("connected")) and st.get("last") is not None and now - st["last"] <= 5
        except Exception:
            return False

    BANK_GATE = os.environ.get("BOTKING_BANK_GATE", "1") != "0"

    def bank_gate(now):
        """B603 items 4/13 (owner 17 Dec): '' when a new bot entry may go, else why not: the live feed is down (open trades still
        get their price from the normal paced REST lane) or it is the 09:15 start and the options bank has not filled yet."""
        if not BANK_GATE or not regular_session_now():
            return ""
        m, o = ws_feed.get("obj"), ws_feed.get("opt")
        if m is None:
            return ""   # no live feed configured (tests / WS switched off): the old REST path decides
        if not _ws_alive(m, now):
            return "ws-down"
        if o is not None and not _ws_alive(o, now):
            return "ws-opt-down"
        _i = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
        if _i.hour * 60 + _i.minute < 9 * 60 + 20 and o is not None and not live_oi_st.get("ok"):
            return "0915-fill"
        return ""

    # ---- B596 (owner 16 Dec "सब बनाओ": 426 of 3227 Dhan quote calls were 429) ----
    OPT_QUIET_S = float(os.environ.get("BOTKING_WS_OPT_QUIET_S", "60"))   # an option with no trade for a while: its last tick IS its price while the feed is live
    fut_rest_last = [0.0]   # the last time futures went to a REST call (any path)
    merge_off = [0.0]   # extras that broke a merged call pause for 10 minutes

    def ws_px_live(seg, sid, base=5.0):
        """B596: a tick <= base s old, or - while that connection is live (a packet in the last 5 s) - a tick <= OPT_QUIET_S old.
        A dead feed falls back to the plain 5 s rule, so REST takes over by itself."""
        px = ws_px(seg, sid, base)
        if px:
            return px
        now = time.time()
        for f in (ws_feed.get("obj"), ws_feed.get("opt")):
            try:
                if f is not None and _ws_alive(f, now):
                    hit = f.fresh(str(seg), str(sid), OPT_QUIET_S)
                    if hit:
                        return hit
            except Exception:
                pass
        return None

    def fut_rest_wants(opt_inst):
        """The futures (name -> pair) that still need a REST price: not live from ticks, and not fetched by REST in the last WS_MISS_EVERY_S."""
        _busy = {str(s).split()[0] for s in opt_inst}
        _futs = {n: p for n, p in live_fut_targets(opt_inst).items() if not fut_slow(n, _busy)}   # B662: no REST price call for a slow share's future
        _wsf = ws_feed["obj"]
        if _wsf is not None:   # B440: futures already live from ticks (price + OI) are not asked again
            _qa = LIVE_FUT_QUIET_S if _ws_alive(_wsf, time.time()) else 10.0   # B564: same quiet-future rule as the tick path
            _futs = {n: p for n, p in _futs.items() if not ((_wsf.row(str(p[0]), str(p[1])) or {}).get("oi") and ws_px(p[0], p[1], _qa))}
            if _futs and _ws_alive(_wsf, time.time()) and time.monotonic() - fut_rest_last[0] < WS_MISS_EVERY_S:
                _futs = {}   # B596: while the feed is live, the few quiet futures go to REST at most every WS_MISS_EVERY_S (was every 4-5 s)
        return _futs

    def merge_wants(base_pairs):
        """B596: the open-trade option prices and live futures the paper poll would fetch in its OWN call next ride in this call instead."""
        if paper is None or time.monotonic() < merge_off[0]:
            return [], {}
        have = set((str(a), str(b)) for a, b in base_pairs)
        opt_inst = books.open_instruments()
        pairs = []
        for seg, sid in opt_inst.values():
            k = (str(seg), str(sid))
            if k not in have and not ws_px_live(seg, sid) and not opt_px_recent(seg, sid, 3.0):
                have.add(k)
                pairs.append((seg, sid))
        futs = fut_rest_wants(opt_inst)
        for p in futs.values():
            k = (str(p[0]), str(p[1]))
            if k not in have:
                have.add(k)
                pairs.append(p)
        return pairs[:200], futs

    def merge_take(result, pairs, futs):
        """Keep the merged extras' prices where the paper poll looks first (never raises)."""
        try:
            now = time.monotonic()
            data = result.get("data") if isinstance(result, dict) else None
            for seg, sid in pairs:
                try:
                    px = float(data[seg][str(sid)]["last_price"])
                    if math.isfinite(px) and px > 0:
                        opt_px_seen[(seg, str(sid))] = (px, now)
                except (KeyError, TypeError, ValueError):
                    pass
            if futs:
                fut_rest_last[0] = now
                live_fut_take(futs, result)
        except Exception:
            pass

    merge_hook["fn"], merge_hook["take"] = merge_wants, merge_take

    fut_list = {"at": 0.0, "v": []}
    slow_fut_at = {}   # B662: slow share -> time of its last live futures sample
    SLOW_FUT_S = 20.0

    def fut_names(now):
        if now - fut_list["at"] >= 60 or not fut_list["v"]:
            slow = slow_roster(now)
            fut_list.update(at=now, v=[k for k in (slow or [x for x in known if x != "INDIAVIX"]) if future_contract(k)])   # the runner reads only the table's names
        return fut_list["v"]

    def fut_slow(n, busy=()):
        """B662: a table share the bot does not trade and nobody holds - its futures come only from the live feed, about once a minute."""
        return SLOW_ON and n not in FAST_NAMES and n not in ATM_INDEXES and n not in busy

    def live_fut_targets(opt_inst):
        """B414: name -> (segment, security id) of the futures of every name with an open/waiting option trade plus the bot's shortlist."""
        if time.monotonic() < live_fut_off[0]:
            return {}
        try:
            base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
            names = [str(s).split()[0] for s in opt_inst]
            _o, _p = mflow.read_priority(os.path.join(base, "flow-priority.json"), time.time())
            out = {}
            # B553 (owner 13 Dec): ALL names with futures (open/shortlist first), not just 24 - the runner turns these seconds-old ticks into
            # the F vote of every share. The WebSocket already carries every future, so this adds no Dhan call while ticks arrive.
            # B662: known holds ~2,800 equities, so the cut at LIVE_FUT_MAX kept mostly names WITHOUT futures (live=4 on 22 Dec, the indices' F up to
            # 5 minutes old). Now only names that have a future count, the fast ones and the table's shares first.
            _all = fut_names(time.time())
            for n in list(dict.fromkeys(names + list(_o) + list(_p) + list(FAST_NAMES) + _all))[:LIVE_FUT_MAX]:
                c = future_contract(n)
                if c:
                    out[n] = (c["seg"], c["sid"])
            return out
        except Exception:
            return {}

    def live_fut_take(futs, result):
        """Read price + OI of those futures out of the quote answer and publish their build-up state (never raises, never touches option prices)."""
        if not futs or not isinstance(result, dict) or not isinstance(result.get("data"), dict):
            return
        try:
            if live_fut["obj"] is None:
                live_fut["obj"] = mflow.LiveFut(os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), mflow.LIVE_FILE_NAME))
            now = time.time()
            for n, (seg, sid) in futs.items():
                row = (result["data"].get(seg) or {}).get(str(sid))
                if isinstance(row, dict):
                    live_fut["obj"].add(n, now, row.get("last_price"), row.get("oi"))
            live_fut["obj"].flush(now)
        except Exception:
            pass

    POLL_REST_GAP_S = float(os.environ.get("BOTKING_POLL_REST_GAP_S", "4"))
    poll_rest_last = [0.0]

    def paper_poll_once():
        """Quote only the symbols of OPEN paper positions, inside the shared
        spacing/quota gates. Returns closed positions. Read-only Dhan LTP."""
        opt_inst = books.open_instruments()
        _pre = {}   # B596: open options priced by a quiet live tick or by a merged call in the last 3 s need no call of their own
        for x in books.open_symbols():
            if x in opt_inst:
                _px = ws_px_live(opt_inst[x][0], opt_inst[x][1]) or opt_px_recent(opt_inst[x][0], opt_inst[x][1], 3.0)
                if _px:
                    _pre[x] = _px
        symbols = [x for x in books.open_symbols() if (x in known and not server_quote_price(x)) or (x in opt_inst and x not in _pre)]   # B440: ticks -> no REST call
        if time.monotonic() - poll_rest_last[0] < POLL_REST_GAP_S:   # B603 item 7: the 1 s tick check never makes more REST calls than the old 4 s poll
            return books.observe(_pre) if _pre else []
        _futs = fut_rest_wants(opt_inst)   # B414: the futures of the traded + shortlisted names ride in the SAME call (B423: also when no trade is open)
        # B352: open OPTION trades are first priority - their price may be fetched even while the shared cooldown runs (shares only when no cooldown)
        _has_opt = any(x in opt_inst for x in symbols)
        if not symbols and _futs and regular_session_now() and quota_remaining() <= 0:
            # B423: no trade open - the bot still needs the shortlist's money verdict (futures price + OI) fresh BEFORE it enters, so one futures-only quote call (never raises)
            try:
                with market_lock:
                    wait = QUOTE_GAP - (time.monotonic() - last_request[0])
                    if 0 < wait <= QUOTE_GAP:
                        time.sleep(wait)
                    last_request[0] = time.monotonic()
                    dhan_count("qpf")   # B596: who made the quote call (report DH line)
                    fut_rest_last[0] = time.monotonic()
                    _fr = provider().batch_quote(list(_futs.values()))
                live_fut_take(_futs, _fr)
            except Exception:
                pass
            return books.observe(_pre) if _pre else []
        if not symbols or not regular_session_now() or quota_remaining() > 0:   # B603 (owner 17 Dec): no cooldown bypass any more - open trades get their price from the bank; only a missing tick goes to the normal paced lane
            return books.observe(_pre) if _pre else []
        poll_rest_last[0] = time.monotonic()
        with market_lock:
            wait = QUOTE_GAP - (time.monotonic() - last_request[0])
            if 0 < wait <= QUOTE_GAP:
                time.sleep(wait)
            last_request[0] = time.monotonic()
            feed = provider()
            reader = getattr(feed, "batch_quote", None)   # B603: was the urgent (cooldown-skipping) reader for open options (B367)
            _pairs = [(known[x] if x in known else opt_inst[x]) for x in symbols]
            _extra = [p for p in _futs.values() if p not in _pairs]
            dhan_count("qpp")   # B596
            if _extra:
                fut_rest_last[0] = time.monotonic()
            try:
                result = (reader if callable(reader) else feed.batch_ltp)(_pairs + _extra)
            except Exception as _ex:
                if not _extra or type(_ex).__name__ in ("DhanRateLimitError", "DhanCooldownError", "DhanLocalPacingError"):
                    raise   # B419: a 429 / cooldown is not the futures' fault - do not switch live futures off for 10 minutes because of it
                live_fut_off[0] = time.monotonic() + 600   # the extra futures made the call fail: option prices come first, futures pause for 10 minutes
                result = (reader if callable(reader) else feed.batch_ltp)(_pairs)
                _futs = {}
        live_fut_take(_futs, result)
        prices = dict(_pre)
        if isinstance(result, dict) and isinstance(result.get("data"), dict):
            for sym in symbols:
                seg, sid = known[sym] if sym in known else opt_inst[sym]
                try:
                    prices[sym] = float(result["data"][seg][str(sid)]["last_price"])
                    opt_px_seen[(seg, str(sid))] = (prices[sym], time.monotonic())   # B347
                    px_src_seen[sym] = ("rest", time.time())   # B553
                except (KeyError, TypeError, ValueError):
                    pass
        return books.observe(prices)

    def paper_poll_loop():
        while True:
            try:   # B661: an expired contract gets no more prices, so its expiry is checked by the clock
                books.expire_due()
            except Exception:
                pass
            try:   # B390: while an option trade is open or waiting its premium is polled every 2 s (was 5 s) - stop/target/fill checks react 2.5x faster; the quote gate allows ~0.95 req/s, so 0.5/s here + the 0.33/s price lane still fits
                _hot = bool(books.open_instruments())
            except Exception:
                _hot = False
            time.sleep(4 if _hot else 5)   # B414; B603 item 7: the every-tick stop/target check is paper_fast_loop (1 s, live ticks); this loop is only the REST fallback   # B414: 4 s while an option trade is open (was 2 s = 30 Dhan calls a minute, B390); B310: option contracts of OPEN trades are not in the server quote file; one paced batch call (idle: every 5 s)
            try:
                paper_poll_once()
                paper.last_error = None if paper.last_error in ("DhanRateLimitError", "DhanCooldownError") else paper.last_error   # B369: a good poll clears an old transient 429 (only these transient names; real file errors stay) so the doctor reflects NOW
            except Exception as exc:  # keep the engine alive; never raise
                paper.last_error = type(exc).__name__
                try:
                    quota_start() if "429" in str(exc) else None
                except Exception:
                    pass

    # ---- B318: paper AUTO-BOT (rules set by the owner; paper only, never a live order) ----
    try:
        from .auto_bot import AutoBot
    except ImportError:
        from auto_bot import AutoBot
    own_key = key_bytes.decode("ascii")

    def auto_signals(name):
        base = "/home/opc/botking-clone-v2-private/"
        box = (advice_file("BOTKING_BOXES_FILE", base + "boxes-latest.json").get("rows") or {}).get(name)
        scan = (advice_file("BOTKING_SCANNER_FILE", base + "scanner-latest.json").get("rows") or {}).get(name)
        return box, scan

    def auto_age(name):
        """Seconds since the boxes / scanner table were last written (the older of the two)."""
        base = "/home/opc/botking-clone-v2-private/"
        ages = []
        for env, fname in (("BOTKING_BOXES_FILE", "boxes-latest.json"), ("BOTKING_SCANNER_FILE", "scanner-latest.json")):
            at = advice_file(env, base + fname).get("at")
            if isinstance(at, (int, float)):
                ages.append(time.time() - at)
        return max(ages) if ages else None

    _uni = {"at": 0.0, "names": []}

    def auto_universe():
        """Names that have option contracts AND a row in both the boxes and scanner tables (refreshed every 10 minutes)."""
        if time.time() - _uni["at"] < 600 and _uni["names"]:
            return list(_uni["names"])
        base = "/home/opc/botking-clone-v2-private/"
        boxes = advice_file("BOTKING_BOXES_FILE", base + "boxes-latest.json").get("rows") or {}
        scan = advice_file("BOTKING_SCANNER_FILE", base + "scanner-latest.json").get("rows") or {}
        try:
            option_contract("NIFTY", "2000-01-01", 0.0, "CE")   # loads the contract file into the cache
        except Exception:
            pass
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        has = set()
        for k in list(contract_cache["data"]):
            parts = k.split("|")
            if len(parts) == 4 and parts[3] == "CE" and parts[1] >= today:
                has.add(parts[0])
        names = sorted(n for n in boxes if n in scan and n in has)
        if names:
            _uni["at"], _uni["names"] = time.time(), names
        return names

    IDX_NEXT_EXP = os.environ.get("BOTKING_IDX_NEXT_EXP", "1") != "0"   # B568: BOTKING_IDX_NEXT_EXP=0 goes back to the nearest expiry
    BSE_NEXT_EXP = os.environ.get("BOTKING_BSE_NEXT_EXP", "1") != "0"   # B679 (scan of 24 Dec): the BSE share option follows the same last-two-days rule; B712: so does every share, since any share can be among the five; =0 keeps their nearest expiry

    def auto_strikes(name, nearest=False):
        option_contract(name, "2000-01-01", 0.0, "CE")   # loads the contract file into the cache
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        by_expiry = {}
        for k in list(contract_cache["data"]):
            parts = k.split("|")
            if len(parts) == 4 and parts[0] == name and parts[3] == "CE" and parts[1] >= today:
                try:
                    by_expiry.setdefault(parts[1], []).append(float(parts[2]))
                except ValueError:
                    pass
        if not by_expiry:
            return None
        exps = sorted(by_expiry)
        expiry = exps[0]
        if not nearest and IDX_NEXT_EXP and (name in ("NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY") or BSE_NEXT_EXP) and len(exps) > 1 \
                and (date.fromisoformat(expiry) - date.fromisoformat(today)).days <= 1:
            expiry = exps[1]   # B568 (owner 14 Dec item 13): index options with 0-1 day left won 44% (16 trades) vs 59% - take the next expiry
        return expiry, sorted(by_expiry[expiry])

    def auto_plan(name, expiry_iso, strike, side):
        quote_mode.v = "plan"   # B603: the bot's plans / board rows price only from the live bank, never a Dhan call
        try:
            res = paper_option_entry(name, date.fromisoformat(expiry_iso), strike, side, None, x_botking_key=own_key)
            return json.loads(res.body.decode("utf-8"))
        except HTTPException as exc:
            return {"ok": False, "reason": str(exc.detail)}
        finally:
            quote_mode.v = ""

    def auto_paper_only():
        """B709: True only while the bot's orders go to the paper engine and live orders are off in the code - the 1-3-6 lots need this word on every trade."""
        return LIVE_ORDERS_ENABLED is False and type(paper) is PaperEngine

    def auto_open(name, expiry_iso, strike, side, lots, stop, target, partial, limit=None, levels=None, target_avg=None):
        body = PaperOpenOption(underlying=name, expiry=date.fromisoformat(expiry_iso), strike=strike, side=side, lots=lots,
                               stop=stop, target=target, partial_pct=partial, limit=limit,
                               levels=[PaperLevel(price=x["price"], lots=x["lots"]) for x in (levels or [])], target_avg=(target_avg if levels else None))   # B377: bot averaging level
        _g = bank_gate(time.time())
        if _g:   # B603 items 4/13: no new bot entry while the live bank is not ready (WS down / 09:15 start)
            bank_st["gate"] += 1
            bank_st["gate_why"] = _g
            raise RuntimeError("भाव-बैंक तैयार नहीं: " + _g)
        if lots > 1 and not auto_paper_only():   # B709: more than one lot is for paper alone
            raise RuntimeError("एक से ज़्यादा लॉट सिर्फ़ पेपर पर")
        quote_mode.v = "bot"
        try:
            res = paper_open_option(body, x_botking_key=own_key)
        except HTTPException as exc:
            raise RuntimeError(str(exc.detail)) from None
        finally:
            quote_mode.v = ""
        return json.loads(res.body.decode("utf-8"))["position"]

    def auto_position(pos_id):
        with paper.lock:
            p = next((dict(x) for x in paper.open_positions() if x["id"] == pos_id), None)
            return p, (paper.last_price.get(p["symbol"]) if p else None)

    def auto_post_watch(pos_id):   # B518
        with paper.lock:
            p = next((x for x in paper.positions if x.get("id") == pos_id), None)
        ins = (p or {}).get("instrument")
        if isinstance(ins, dict) and ins.get("seg") is not None and ins.get("sid") is not None:
            app_post_watch[pos_id] = (str(ins["seg"]), str(ins["sid"]), time.time() + 3900)

    def auto_post_px(pos_id):   # B518
        w = app_post_watch.get(pos_id)
        return ws_px(w[0], w[1], 20.0) if w else None

    def auto_watch_raw(key, seg, sid, secs):   # B519: keep an extra option ticking (paper twin of an experiment trade)
        app_post_watch[key] = (str(seg), str(sid), time.time() + float(secs))

    def auto_px_raw(seg, sid):   # B519
        return ws_px(seg, sid, 20.0)

    def auto_flow(name):   # B402: the recorded money rows (futures build-up + call/put option money) of one name
        return mflow.recent(os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "market-flow.jsonl"), name)

    def auto_fresh(name):
        """B553: (age of F, age of O) in seconds from the boxes table row of this name; None for a box that has no time."""
        box = (advice_file("BOTKING_BOXES_FILE", "/home/opc/botking-clone-v2-private/boxes-latest.json").get("rows") or {}).get(name) or {}
        now = time.time()

        def _age(b):
            t = (box.get(b) or {}).get("t") if isinstance(box.get(b), dict) else None
            return (now - t) if type(t) in (int, float) else None
        return _age("F"), _age("O")

    def auto_want(name):   # B553: ask the data runner for this name's futures + chain right now
        return mflow.write_want(os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), mflow.WANT_FILE_NAME), name, time.time())

    def auto_px_src(pos_id):
        """B553: where the open trade's price came from: ("tick" | "rest", seconds ago) or None."""
        with paper.lock:
            p = next((x for x in paper.open_positions() if x.get("id") == pos_id), None)
        hit = px_src_seen.get(p["symbol"]) if p else None
        return (hit[0], round(time.time() - hit[1], 1)) if hit else None

    def auto_priority(open_names, pool_names, now, batch=None):   # B406: names the data runner should refresh first
        mflow.write_priority(os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "flow-priority.json"), open_names, pool_names, now, batch)

    def auto_advice(pos_id):
        """B346: the SAME live opinion the order book shows (advisor.assess) - the bot acts on it too."""
        with paper.lock:
            p = next((dict(x) for x in paper.open_positions() if x["id"] == pos_id), None)
        if not p:
            return None
        name = str(p["symbol"]).split()[0] if p.get("kind") == "OPTION" else p["symbol"]
        ctx = advice_context(name)
        if not ctx:
            return None
        return advisor.assess(p, ctx, time.time(), paper.last_price.get(p["symbol"]))

    def auto_tag(pos_id, tag):   # B498
        paper.set_tag(pos_id, tag)

    def auto_edit_stop(pos_id, stop):
        paper.edit_levels(pos_id, {"stop": stop})

    def auto_drop_levels(pos_id):
        paper.edit_levels(pos_id, {"levels": []})   # B377: the bot cancels its not-yet-filled averaging level when the picture turns

    _study_cache = {"t": 0.0, "doc": {}}

    def auto_study(name):   # B382: the nightly 26-day move study of one name (slot pullback / swing sizes in % of the underlying)
        if time.time() - _study_cache["t"] > 300:
            base = os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private")
            try:
                with open(os.path.join(base, "move-study.json"), encoding="utf-8") as fh:
                    _study_cache["doc"] = json.load(fh) or {}
            except (OSError, ValueError):
                pass
            _study_cache["t"] = time.time()
        return (((_study_cache["doc"].get("symbols") or {}).get(name) or {}).get("slots")) or None

    _chain_cache = {"mt": None, "rows": {}, "at": 0.0}

    def auto_chain_rows(name):   # B384: the stored ATM window of one name (volume / OI / IV / theta per strike), None when older than 10 minutes
        path = os.environ.get("BOTKING_CHAINS_FILE", "/home/opc/botking-clone-v2-private/chains-latest.json")
        try:
            mt = os.stat(path).st_mtime
            # B580: a full decode of this 6 MB file builds ~50 MB of Python objects; reloading it on every file change (during market, often) fragments the heap and the gateway grew to ~459 MB. The data is allowed to be 600 s old, so reload at most once per 45 s, then hand freed memory back to the OS.
            if _chain_cache["mt"] != mt and (time.time() - _chain_cache.get("at", 0.0) >= 45 or not _chain_cache["rows"]):
                _chain_cache["rows"] = (json.loads(read_private_text("BOTKING_CHAINS_FILE", path, 6_000_000)) or {}).get("rows") or {}
                _chain_cache["mt"] = mt
                _chain_cache["at"] = time.time()
                try:
                    import ctypes
                    ctypes.CDLL("libc.so.6").malloc_trim(0)
                except Exception:
                    pass
        except (OSError, ValueError):
            return None
        r = _chain_cache["rows"].get(name)
        if not isinstance(r, dict) or time.time() - (r.get("t") or 0) > 600:
            return None
        try:
            r = live_chain_row(name, r)   # B662: OI / premium of the strikes near the price from the live feed
        except Exception:
            pass
        win = ((r.get("metrics") or {}).get("atm_window") or {})
        rows = win.get("rows") if isinstance(win, dict) else None
        return {"expiry": r.get("expiry"), "rows": rows} if rows else None

    def auto_pending(pos_id):   # B383: a waiting order's own price and the live premium
        with paper.lock:
            p = next((x for x in paper.pending_positions() if x["id"] == pos_id), None)
            return ({"limit": p.get("limit"), "ltp": paper.last_price.get(p["symbol"])} if p else None)

    def auto_reprice(pos_id, limit):
        return paper.set_limit(pos_id, limit)

    def auto_close(pos_id, price, reason="MANUAL"):
        paper.close(pos_id, price, reason)

    def auto_vix():
        try:
            data = json.loads(read_private_text("BOTKING_VIX_FILE", "/home/opc/botking-clone-v2-private/vix-latest.json", 4096))
            if time.time() - float(data["at"]) <= 300 and float(data["ltp"]) > 0:
                return {"ltp": float(data["ltp"]), "chg": data.get("chg")}
        except (ValueError, KeyError, TypeError):
            pass
        return None

    def auto_result(pos_id):
        """Net P&L of a CLOSED paper position; None while it is still open/pending or unknown."""
        with paper.lock:
            p = next((x for x in paper.positions if x["id"] == pos_id), None)
            if not p or p.get("status") != "CLOSED":
                return None
            v = p.get("net_pnl") if isinstance(p.get("net_pnl"), (int, float)) else p.get("pnl")
            return float(v) if isinstance(v, (int, float)) else None

    def auto_night_inputs():
        """B485: the stored daily and 1-minute bars the report and the advisor already read (cached by file time) - for the pool engine's night mode."""
        base = "/home/opc/botking-clone-v2-private/"
        daily = advice_file("BOTKING_DAILY_FILE", base + "daily-latest.json").get("bars") or {}
        minute = advice_file("BOTKING_CANDLES_FILE", base + "candles-latest.json.gz", True).get("bars") or {}
        day = mpick.day_of(max([b[-1][0] for b in minute.values() if b] or [0]))
        return {n: mpick.daily_with_today(d, minute.get(n), day) for n, d in daily.items()}, minute   # B667: with today's bar (it was a day behind every evening)

    def auto_closed_info(pos_id):
        with paper.lock:
            p = next((x for x in paper.positions if x["id"] == pos_id), None)
            if not p or p.get("status") not in ("CLOSED", "CANCELLED"):
                return None
            v = p.get("net_pnl") if isinstance(p.get("net_pnl"), (int, float)) else p.get("pnl")
            return {"reason": p.get("reason"), "exit": p.get("exit"), "pnl": v, "closed_at": p.get("closed_at")}

    def auto_open_ids():
        with paper.lock:
            return {p["id"] for p in paper.positions if p.get("status") in ("OPEN", "PENDING")}

    def auto_last_price(name):
        """B328: last known price for the pool board when the quote lane is quiet (market closed): the quote table row (any age), else the last 1-minute close."""
        path = os.environ.get("BOTKING_QUOTES_FILE", "/home/opc/botking-clone-v2-private/quotes-latest.json")
        try:
            mt = os.stat(path).st_mtime
            if quote_cache["mt"] != mt:
                quote_cache["data"] = json.loads(read_private_text("BOTKING_QUOTES_FILE", path, 65536))
                quote_cache["mt"] = mt
            v = float(quote_cache["data"]["rows"][name]["ltp"])
            if v > 0:
                return v
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            bars = (advice_file("BOTKING_CANDLES_FILE", "/home/opc/botking-clone-v2-private/candles-latest.json.gz", True).get("bars") or {}).get(name)
            v = float(bars[-1][4])
            return v if v > 0 else None
        except (IndexError, KeyError, ValueError, TypeError):
            return None

    def auto_delta(name):
        """B608 (shadow only): the D box - {"lean", "d5", "v5", "cum", "px"} of the name's future from the live feed, or None."""
        f, k = ws_feed.get("obj"), delta_fut.get(name)
        if f is None or not k:
            return None
        try:
            return dhan_ws.delta_view(f.store.get(k), time.time())
        except Exception:
            return None

    def auto_night5():
        """B712: the evening's list of five names, read again only when the file changes."""
        return advice_file("BOTKING_NIGHT5_FILE", os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), nfive.LIST_FILE))

    def auto_day_total():
        """B710: the day's result counted as on Home: closed trades after costs + the running ones."""
        return sum((o.get("net_pnl") if isinstance(o.get("net_pnl"), (int, float)) else o.get("pnl") or 0) if o.get("status") == "CLOSED" else (o.get("floating_pnl") or 0)
                   for o in paper.orders().get("orders") or [] if o.get("status") in ("OPEN", "CLOSED"))

    _auto_path = os.environ.get("BOTKING_PAPER_STATE_FILE")
    auto = AutoBot((_auto_path + ".auto.json") if _auto_path else None,
                   {"signals": auto_signals, "strikes": auto_strikes, "spot": lambda n: (server_quote_price(n) or (None,))[0], "spot_loose": lambda n: (server_quote_price(n, 120) or (None,))[0], "last_px": auto_last_price,
                    "plan": auto_plan, "tag": auto_tag, "paper_only": auto_paper_only, "hold_all": hold_all.view, "day_total": auto_day_total, "open": auto_open, "open_ids": auto_open_ids, "position": auto_position, "post_watch": auto_post_watch, "watch_raw": auto_watch_raw, "px_raw": auto_px_raw, "contract": option_contract, "post_px": auto_post_px, "vix": auto_vix,
                    "edit_stop": auto_edit_stop, "edit_levels": lambda pid, ch: paper.edit_levels(pid, ch), "drop_levels": auto_drop_levels, "study": auto_study, "pending": auto_pending, "reprice": auto_reprice, "chain_rows": auto_chain_rows, "cancel_pending": paper.cancel_pending, "sig_px": paper.set_sig, "flow": auto_flow, "priority": auto_priority, "advice": auto_advice, "close": auto_close, "today_net": paper._today_net, "result": auto_result, "closed_info": auto_closed_info, "night_inputs": auto_night_inputs, "age": auto_age, "universe": auto_universe,
                    "fresh": auto_fresh, "want_fresh": auto_want, "night5": auto_night5, "px_src": auto_px_src, "delta": auto_delta,
                    "day_bars": lambda n: (advice_file("BOTKING_CANDLES_FILE", "/home/opc/botking-clone-v2-private/candles-latest.json.gz", True).get("bars") or {}).get(n)})

    class AutoRuleIn(BaseModel):
        name: str
        min_box: float = 70
        min_filter: float = 70
        lots: int = 1
        start: str
        end: str
    globals()['AutoRuleIn'] = AutoRuleIn

    class AutoConfigIn(BaseModel):
        enabled: bool
        max_day: int = 4
        max_open: int = 2
        rules: List[AutoRuleIn] = []
        carry: Optional[bool] = None
        lots136: Optional[bool] = None   # B709: 1-3-6 lots on / off; an app that does not know it changes nothing
        count136: Optional[bool] = None   # B712: every closed loss counts (True) or one raised trade at a time, as until B711
        night5: Optional[bool] = None   # B712: trade only the evening's five names
        stop3: Optional[bool] = None     # B711: no new trade today after a lost 1-3-6 chain
        oneway: Optional[bool] = None    # B721: the separate paper line; it is not the main bot's setting and never reaches it
        side70: Optional[bool] = None    # B729: rule 18, the same
        today: Optional[bool] = None     # B739: rule 19, the same
    globals()['AutoConfigIn'] = AutoConfigIn

    def with_oneway(cfg):
        cfg = dict(cfg, oneway=m9["ow"].s["on"]) if m9["ow"] is not None else cfg
        cfg = dict(cfg, side70=m9["ss"].s["on"]) if m9["ss"] is not None else cfg   # B729
        return dict(cfg, today=m9["tm"].s["on"]) if m9["tm"] is not None else cfg   # B739

    @app.get("/clone-v2/auto/config")
    def auto_config_get(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        return paper_json(with_oneway(auto.get_config()))

    @app.post("/clone-v2/auto/config")
    def auto_config_set(body: AutoConfigIn, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        try:
            got = auto.set_config(body.enabled, body.max_day, body.max_open, [r.dict() for r in body.rules], body.carry, body.lots136, body.count136, body.night5, body.stop3)
            if m9["ow"] is not None and body.oneway is not None:
                m9["ow"].set_on(body.oneway)
            if m9["ss"] is not None and body.side70 is not None:
                m9["ss"].set_on(body.side70)
            if m9["tm"] is not None and body.today is not None:
                m9["tm"].set_on(body.today)
            return paper_json(with_oneway(got))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    class AutoHoldIn(BaseModel):
        on: bool
    globals()['AutoHoldIn'] = AutoHoldIn

    @app.post("/clone-v2/auto/hold")
    def auto_hold(body: AutoHoldIn, x_botking_key: Optional[str] = Header(default=None)):
        """B710: no new automatic trade today / take trades again. Paper bot only; the open trades and the permanent switch are not touched."""
        authorized(x_botking_key)
        try:
            return paper_json(auto.set_hold(body.on))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    class AutoTakeIn(BaseModel):
        name: str
        mode: Optional[str] = None   # B435: "wait" = waiting order at the board's pull-back price, "now" = buy at once, None = follow the board's advice
    globals()['AutoTakeIn'] = AutoTakeIn

    @app.post("/clone-v2/auto/take")
    def auto_take(body: AutoTakeIn, x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        quote_mode.tap = True   # B684: a tap on the board is the owner's order (15% strike limit), though the bot sizes and opens it
        try:
            return paper_json(auto.take_pick(body.name, body.mode if body.mode in ("now", "wait") else None))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from None
        finally:
            quote_mode.tap = False

    # ---- B667: the 09:31 version (paper only) ----
    def m9_row(seg, sid):
        """The freshest full packet of one contract over the three connections."""
        best = None
        for f in (ws_feed.get("opt"), ws_feed.get("opt35"), ws_feed.get("obj")):
            r = f.row(str(seg), str(sid)) if f is not None else None
            if r and r.get("t") and (best is None or r["t"] > best["t"]):
                best = r
        return best

    def m9_stock(name):
        k = known.get(name)
        r = m9_row(*k) if k else None
        return {"ltp": r.get("ltp"), "vol": r.get("vol"), "open": (r.get("day") or (None,))[0], "t": r["t"]} if r else None

    _m9_ch = {"key": None, "by": {}}

    def m9_chain(name):
        option_contract("NIFTY", "2000-01-01", 0.0, "CE")   # loads the contract file into the cache
        names = sorted(m9["bot"].ready.get("rows") or {}) or [name]
        if _m9_ch["key"] != (contract_cache["mtime"], names):
            by = mpick.contracts_of(contract_cache["data"], names)
            _m9_ch.update(key=(contract_cache["mtime"], names), by={n: {e: sorted(ks) for e, ks in v.items()} for n, v in by.items()})
        return _m9_ch["by"].get(name)

    def m9_book(book, tag):
        """The three functions a morning version trades its own paper book with."""
        def open_(name, exp, strike, side, contract, entry, stop, ba):
            pos = book.open_option("%s %g %s %s" % (name, strike, side, date.fromisoformat(exp).strftime("%d%b%y")),
                                   {"seg": contract["seg"], "sid": contract["sid"]}, contract["lot"], 1, entry, stop, None)
            book.set_carry(pos["id"], False)   # if this module ever misses 15:14, the engine's own 15:15 square-off closes it
            book.mark(pos["id"], src=mpick.SRC, at_bid=True, ba=ba, tag=tag)
            return pos

        def position(pos_id):
            with book.lock:
                return next((dict(x) for x in book.positions if x["id"] == pos_id), None)
        return {"open": open_, "position": position, "close": book.close}

    def m9_index(name):
        k = known.get(name)
        f = ws_feed.get("obj")
        r = f.row(str(k[0]), str(k[1])) if k and f is not None else None
        now = time.time()
        if r and r.get("ltp") and r.get("pc") and now - r.get("t", 0) <= 86400 and regular_session_now():   # B714: only while the session runs
            return round(100.0 * (r["ltp"] / r["pc"] - 1.0), 2)
        if not regular_session_now():   # B715: never the table's own "chg" now - Dhan's quote answers 0 for an index after the close (29 Dec 22:23: 25223.45, 0.0%)
            try:
                bars = (advice_file("BOTKING_DAILY_FILE", "/home/opc/botking-clone-v2-private/daily-latest.json").get("bars") or {}).get(name)
                px = (r or {}).get("ltp")
                if not px:   # the feed runs 09:00-15:35 only: after an evening restart it has no row, the price table still has the last price
                    px = ((advice_file("BOTKING_QUOTES_FILE", "/home/opc/botking-clone-v2-private/quotes-latest.json").get("rows") or {}).get(name) or {}).get("ltp")
                day = mpick.last_session(now, m9_trading_day)
                before = mpick.last_session(datetime.strptime(day, "%Y-%m-%d").replace(hour=8, tzinfo=timezone(timedelta(hours=5, minutes=30))).timestamp(), m9_trading_day)
                return mpick.closed_change(bars, px, day, before)
            except Exception:
                return None
        try:
            return round(float(advice_file("BOTKING_QUOTES_FILE", "/home/opc/botking-clone-v2-private/quotes-latest.json")["rows"][name]["chg"]), 2)
        except (KeyError, TypeError, ValueError):
            return None

    def m9_trading_day(now):
        d = datetime.fromtimestamp(now, timezone(timedelta(hours=5, minutes=30)))
        return d.weekday() < 5 and not (known_trading_holiday is not None and known_trading_holiday(d))

    def m9_want(seg, sid):
        bank_want[(str(seg), str(sid))] = time.time() + 600

    paper.quote_fn = paper_m9.quote_fn = paper_five.quote_fn = paper_strict.quote_fn = m9_row
    auto.deps["quote_raw"] = m9_row   # B673: bid / ask / last / time of one contract, for the record that is sold after 5 minutes
    if os.environ.get("BOTKING_PAPER_POLL") == "1" and os.environ.get("BOTKING_M931", "1") != "0":
        _m9_deps = {"stock": m9_stock, "chain": m9_chain, "contract": option_contract, "quote": m9_row, "want": m9_want,
                    "alive": lambda now: ws_feed.get("obj") is not None and _ws_alive(ws_feed["obj"], now), "trading_day": m9_trading_day,
                    "index": m9_index, "vix": auto_vix, "duel": auto.duel, "held": hold_all.on}
        m9["bot"] = mpick.MorningBot(m9_base(), dict(_m9_deps, **m9_book(paper_m9, "सुबह 09:31")))
        if os.environ.get("BOTKING_TOP5", "1") != "0":   # B675 (owner 24 Dec): the five shares with the most volume, every day; BOTKING_TOP5=0 switches it off
            m9["five"] = mpick.FiveBot(m9_base(), dict(_m9_deps, **m9_book(paper_five, "रोज़ के 5")), m9["bot"])
        if os.environ.get("BOTKING_STRICT", "1") != "0":   # B723 (owner 30 Dec): 0 to 5 shares, volume above 3 times and the option Rs 80 or more; the five a day stay beside it as a record; BOTKING_STRICT=0 = as before
            m9["strict"] = mpick.StrictBot(m9_base(), dict(_m9_deps, **m9_book(paper_strict, "09:31")), m9["bot"])

    _ow_ch = {"mt": None, "by": {}}

    def ow_chain(name):
        """NIFTY's strikes of the expiries of the next 16 days, from the contract file the gateway has open anyway."""
        option_contract(name, "2000-01-01", 0.0, "CE")
        key, now = (contract_cache["mtime"], mpick.day_of(time.time())), time.time()
        if _ow_ch["mt"] != key:
            by = mpick.contracts_of(contract_cache["data"], [name]).get(name) or {}
            _ow_ch.update(mt=key, by={e: sorted(ks) for e, ks in by.items() if key[1] <= e <= mpick.day_of(now + 16 * 86400)})
        return _ow_ch["by"]

    def ow_bars():
        return (advice_file("BOTKING_CANDLES_FILE", "/home/opc/botking-clone-v2-private/candles-latest.json.gz", True).get("bars") or {}).get(oneway.NAME)

    def ow_regime(now):
        try:
            from . import auto_bot as _ab
        except ImportError:
            import auto_bot as _ab
        return _ab.day_regime(ow_bars(), now)

    if os.environ.get("BOTKING_PAPER_POLL") == "1" and os.environ.get("BOTKING_ONEWAY", "1") != "0":   # B721 (owner 30 Dec 13:20): BOTKING_ONEWAY=0 takes the whole line out
        m9["ow"] = oneway.OneWayBot(m9_base(), {"held": hold_all.on, "stock": m9_stock, "bars": ow_bars, "chain": ow_chain, "contract": option_contract, "quote": m9_row, "want": m9_want,
                                                "trading_day": m9_trading_day, "regime": ow_regime})

    _ss_ch = {"key": None, "by": {}}

    def ss_chain(name):
        """The strikes of rule 18's four names, from the contract file the gateway has open anyway: one pass a day, only the expiries that can be bought."""
        option_contract(name, "2000-01-01", 0.0, "CE")
        now = time.time()
        key = (contract_cache["mtime"], mpick.day_of(now))
        if _ss_ch["key"] != key:
            by = mpick.contracts_of(contract_cache["data"], list(sideshare.NAMES))
            _ss_ch.update(key=key, by={n: {e: sorted(v[e]) for e in [oneway.expiry_for(v.keys(), key[1])] if e} for n, v in by.items()})
        return _ss_ch["by"].get(name) or {}

    def ss_spot(name):
        r = m9_stock(name)
        return r["ltp"] if r and isinstance(r.get("ltp"), (int, float)) and r["ltp"] > 0 and time.time() - r["t"] <= 180 else None

    def ss_votes(name, now):
        """The bot's own nine votes of a name as they stand now, read and nothing else; None while the tables or the newest candle are old (the limits of the bot's own look)."""
        age = auto_age(name)
        if not isinstance(age, (int, float)) or age > 150:
            return None
        box, scan = auto_signals(name)
        lb = (box or {}).get("last_bar")
        if not box or (type(lb) in (int, float) and now - (lb + 60) > 300):
            return None
        return auto.votes_now(name, box, scan, now)

    if os.environ.get("BOTKING_PAPER_POLL") == "1" and os.environ.get("BOTKING_SIDE70", "1") != "0":   # B729 (owner 31 Dec 09:19): rule 18; BOTKING_SIDE70=0 takes the whole line out
        m9["ss"] = sideshare.SideShareBot(m9_base(), {"held": hold_all.on, "votes": ss_votes, "spot": ss_spot, "chain": ss_chain, "contract": option_contract, "quote": m9_row, "want": m9_want,
                                                      "trading_day": m9_trading_day})

    _tm_ch = {"key": None, "by": {}}

    def tm_names():
        """The names the main bot has today (the evening's five, or the old four on a day without a list)."""
        return auto.night_view()["names"]

    def tm_chain(name):
        """The strikes of rule 19's names, from the contract file the gateway has open anyway: one pass when the day or the names change, only the expiries that can be bought."""
        option_contract(name, "2000-01-01", 0.0, "CE")
        key = (contract_cache["mtime"], mpick.day_of(time.time()), tuple(m9["tm"].s["day"].get("nm") or [name]))
        if _tm_ch["key"] != key:
            by = mpick.contracts_of(contract_cache["data"], list(key[2]))
            _tm_ch.update(key=key, by={n: {e: sorted(v[e]) for e in [oneway.expiry_for(v.keys(), key[1])] if e} for n, v in by.items()})
        return _tm_ch["by"].get(name) or {}

    def tm_bars(name):
        return (advice_file("BOTKING_CANDLES_FILE", "/home/opc/botking-clone-v2-private/candles-latest.json.gz", True).get("bars") or {}).get(name)

    def tm_daily(name):
        return (advice_file("BOTKING_DAILY_FILE", "/home/opc/botking-clone-v2-private/daily-latest.json").get("bars") or {}).get(name)

    if os.environ.get("BOTKING_PAPER_POLL") == "1" and os.environ.get("BOTKING_TODAY", "1") != "0":   # B739 (owner 1 Jan 2027): rule 19; BOTKING_TODAY=0 takes the whole line out
        m9["tm"] = todaymove.TodayMoveBot(m9_base(), {"held": hold_all.on, "names": tm_names, "bars": tm_bars, "daily": tm_daily, "stock": m9_stock, "spot": ss_spot, "chain": tm_chain,
                                                      "contract": option_contract, "quote": m9_row, "want": m9_want, "trading_day": m9_trading_day})

    def m9_loop():
        while True:
            time.sleep(1)
            for b in (m9["bot"], m9["five"], m9["strict"], m9["ow"], m9["ss"], m9["tm"]):   # B675: the five a day read the morning's numbers right after the 3-times version has measured them
                try:
                    if b is not None:
                        b.step()
                except Exception as exc:
                    b.err = "%s %s" % (type(exc).__name__, datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %H:%M"))
                    time.sleep(2)

    @app.get("/clone-v2/snapshot/move-history")
    def snapshot_move_history(x_botking_key: Optional[str] = Header(default=None)):
        """B492: the nightly per-share move history for the watchlist card (read-only; every stored day + the night ranking row). B545: was the last 10 days."""
        authorized(x_botking_key)
        st = getattr(auto, "state", None) or {}
        mh = st.get("mhist") if isinstance(st.get("mhist"), dict) else {}
        night = st.get("night") if isinstance(st.get("night"), dict) else {}
        rows = night.get("rows") if isinstance(night.get("rows"), dict) else {}
        a_set, b_set = set(night.get("A") or []), set(night.get("B") or [])
        out = {}
        for name, h in mh.items():
            if not isinstance(h, dict):
                continue
            days = []
            for d in sorted(h)[-max(10, int(os.environ.get("BOTKING_MH_SEND", "400") or 400)):]:   # B545 kill switch: BOTKING_MH_SEND=10 sends the old 10 days
                r = h[d] if isinstance(h[d], dict) else {}
                days.append([d, r.get("ret"), r.get("rng"), r.get("src"), r.get("u30"), r.get("d30"), r.get("t30"), r.get("dir30"), r.get("up"), r.get("dn")])
            nr = rows.get(name) if isinstance(rows.get(name), dict) else {}
            out[name] = {"days": days, "atr": nr.get("atr"), "m15": nr.get("m15"), "w": nr.get("w"), "n": nr.get("n"), "net": nr.get("net"),
                         "list": "A" if name in a_set else ("B" if name in b_set else "")}
        return paper_json({"available": bool(out), "rows": out, "night_day": night.get("day"), "total": night.get("total"),
                           "covered": len(rows), "skipped": night.get("skipped") or []})

    @app.get("/clone-v2/auto/status")
    def auto_status(x_botking_key: Optional[str] = Header(default=None)):
        authorized(x_botking_key)
        return paper_json(auto.status())

    def auto_loop():
        while True:
            time.sleep(20)
            try:
                auto.step()
            except Exception:
                pass
            try:
                auto.picks_refresh()
            except Exception:
                pass

    def auto_fast_loop():
        """B391: the bot's management of its OPEN trades runs every 3 s (the full cycle with entry search stays at 20 s).
        B440: every second while the live tick feed is on (stop / averaging / lock / booking act on the newest tick)."""
        while True:
            time.sleep(1 if ws_feed["obj"] is not None else 3)
            try:
                auto.fast_manage()
            except Exception:
                pass
            try:
                auto.fresh_recheck()   # B570: a name held for fresh data is looked at again ~8 s after the ask
            except Exception:
                pass

    if os.environ.get("BOTKING_PAPER_POLL") == "1":
        threading.Thread(target=paper_poll_loop, name="paper-poll", daemon=True).start()
        threading.Thread(target=paper_fast_loop, name="paper-fast", daemon=True).start()
        if ws_feed["obj"] is not None:
            ws_feed["obj"].start()   # B440
            if ws_feed.get("opt") is not None:
                ws_feed["opt"].start()   # B572: options connection
            if ws_feed.get("opt35") is not None:   # B662: the slow shares' own connection and thread
                ws_feed["opt35"].start()
                threading.Thread(target=slow_oi_loop, name="slow-oi", daemon=True).start()
        threading.Thread(target=advice_loop, name="paper-advice", daemon=True).start()
        # B422: the OI-at-9:20 test is switched off - every run answered "Dhan token expired or data access not entitled" (rollingoption) and fed nothing to the bot
        threading.Thread(target=auto_loop, name="auto-bot", daemon=True).start()
        if m9["bot"] is not None or m9["ow"] is not None or m9["ss"] is not None or m9["tm"] is not None:
            threading.Thread(target=m9_loop, name="morning-0931", daemon=True).start()   # B667
        threading.Thread(target=auto_fast_loop, name="auto-fast", daemon=True).start()
    app.state.paper_engine = paper
    app.state.auto_bot = auto
    app.state.morning_bot = m9["bot"]
    app.state.paper_m9, app.state.books = paper_m9, books
    app.state.five_bot, app.state.paper_five = m9["five"], paper_five   # B675
    app.state.strict_bot, app.state.paper_strict = m9["strict"], paper_strict   # B723
    app.state.oneway = m9["ow"]   # B721
    app.state.side_share = m9["ss"]   # B729
    app.state.today_move = m9["tm"]   # B739
    app.state.brain_memory = brain
    app.state.paper_poll_once = paper_poll_once
    app.state.paper_fast_once = paper_fast_once

    def _mem_census():
        """B579: cheap size census (counts, never a heap walk) of the gateway's long-lived dicts, every 5 min, for the report - finds what grows toward the 380 MB RSS guard."""
        import json as _j
        path = os.path.join(os.environ.get("BOTKING_PRIVATE_DIR", "/home/opc/botking-clone-v2-private"), "mem-census.json")

        def _n(x):
            try:
                return len(x)
            except Exception:
                return -1

        def _bars(d):
            try:
                return sum(_n(v[1] if isinstance(v, tuple) and len(v) > 1 else v) for v in list(d.values())[:200])
            except Exception:
                return -1
        while True:
            time.sleep(300)
            try:
                rows = {"mkt": _n(market_cache), "cdl": _n(candle_cache), "cdlB": _bars(candle_cache), "optpx": _n(opt_px_seen), "pxsrc": _n(px_src_seen),
                        "post": _n(app_post_watch), "pre": _n(ws_preopen), "pos": _n(getattr(paper, "positions", None)),
                        "lp": _n(getattr(paper, "last_price", None)), "rep": _n(_rep_jobs)}
                with open(path, "w", encoding="utf-8") as f:
                    _j.dump({"at": int(time.time()), "rss_mb": round(_rss_mb()), "n": rows}, f)
            except Exception:
                pass
    if _real_server and os.environ.get("BOTKING_MEM_CENSUS", "1") == "1":   # never in tests
        threading.Thread(target=_mem_census, name="mem-census", daemon=True).start()
    return app

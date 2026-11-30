"""Single-file monolithic BOT KING gateway v2.3.0
- Extended 2-Hour Idle Session Timeout
- Dedicated Heartbeat / Ping Support
- Hardened Single-Owner Security
"""
import asyncio
import hmac
import json
import logging
import math
import os
import secrets
import threading
import time
import requests
import re
from urllib.parse import quote
from fastapi.responses import HTMLResponse
from collections import deque
from contextlib import asynccontextmanager, suppress
from functools import wraps
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Literal, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, SecretStr

try:
    from .market_feed import AngelFeed, FeedError, SessionExpired
except ImportError:
    try:
        from market_feed import AngelFeed, FeedError, SessionExpired
    except ImportError:
        from src.market_feed import AngelFeed, FeedError, SessionExpired
try:
    from .dhan_feed import DhanFeed, DhanFeedError, DhanRateLimitError
except ImportError:  # Direct execution on the Oracle backend directory
    from dhan_feed import DhanFeed, DhanFeedError, DhanRateLimitError
try:
    from .dhan_option_metrics import calculate_option_metrics, listed_atm_window, OptionMetricsUnavailable
except ImportError:
    from dhan_option_metrics import calculate_option_metrics, listed_atm_window, OptionMetricsUnavailable
try:
    from .assessment_filter_adapter import option_filter_rows, read_only_assessment
except ImportError:
    from assessment_filter_adapter import option_filter_rows, read_only_assessment
try:
    from .option_evidence_cache import OptionEvidenceCache
except ImportError:
    from option_evidence_cache import OptionEvidenceCache
from pathlib import Path
import hashlib
try:
    from .shared_quote_lane import SharedQuoteLane
except ImportError:
    from shared_quote_lane import SharedQuoteLane
try:
    from .dhan_registry import load_dynamic_instruments
except ImportError:
    from dhan_registry import load_dynamic_instruments
try:
    from .option_underlying_status import option_underlying_status
except ImportError:
    from option_underlying_status import option_underlying_status

_dhan_auth_logger = logging.getLogger("botking.dhan.auth")


class Login(BaseModel):
    api_key: SecretStr
    client_code: SecretStr
    pin: SecretStr
    totp: SecretStr


class Symbol(BaseModel):
    symbol: str = Field(min_length=1, max_length=32, pattern=r"^[A-Z0-9&_-]+$")


class History(Symbol):
    interval: Literal["1m", "3m", "5m", "15m", "30m", "1h", "1d"]
    period: Literal["1d", "5d", "7d", "1mo", "3mo"]


DHAN_VERIFIED_INSTRUMENTS = {
    "NIFTY": ("IDX_I", 13, "INDEX"),
    "BANKNIFTY": ("IDX_I", 25, "INDEX"),
    "SENSEX": ("BSE_I", 51, "INDEX"),
    "RELIANCE": ("NSE_EQ", 2885, "EQUITY"),
    "HDFCBANK": ("NSE_EQ", 1333, "EQUITY"),
    "ICICIBANK": ("NSE_EQ", 4963, "EQUITY"),
    "TCS": ("NSE_EQ", 11536, "EQUITY"),
    "INFY": ("NSE_EQ", 1594, "EQUITY"),
    "BHARTIARTL": ("NSE_EQ", 10604, "EQUITY"),
    "SBIN": ("NSE_EQ", 3045, "EQUITY"),
    "ITC": ("NSE_EQ", 1660, "EQUITY"),
    "LT": ("NSE_EQ", 11483, "EQUITY"),
    "AXISBANK": ("NSE_EQ", 5900, "EQUITY"),
    "KOTAKBANK": ("NSE_EQ", 1922, "EQUITY"),
    "HINDUNILVR": ("NSE_EQ", 1394, "EQUITY"),
    "BAJFINANCE": ("NSE_EQ", 317, "EQUITY"),
    "BAJAJFINSV": ("NSE_EQ", 16675, "EQUITY"),
    "MARUTI": ("NSE_EQ", 10999, "EQUITY"),
    "M&M": ("NSE_EQ", 2031, "EQUITY"),
    "TITAN": ("NSE_EQ", 3506, "EQUITY"),
    "SUNPHARMA": ("NSE_EQ", 3351, "EQUITY"),
    "ULTRACEMCO": ("NSE_EQ", 11532, "EQUITY"),
    "ASIANPAINT": ("NSE_EQ", 236, "EQUITY"),
    "NTPC": ("NSE_EQ", 11630, "EQUITY"),
    "POWERGRID": ("NSE_EQ", 14977, "EQUITY"),
    "TMPV": ("NSE_EQ", 3456, "EQUITY"),
    "TMCV": ("NSE_EQ", 759782, "EQUITY"),
    "TATASTEEL": ("NSE_EQ", 3499, "EQUITY"),
    "JSWSTEEL": ("NSE_EQ", 11723, "EQUITY"),
    "HCLTECH": ("NSE_EQ", 7229, "EQUITY"),
    "WIPRO": ("NSE_EQ", 3787, "EQUITY"),
    "TECHM": ("NSE_EQ", 13538, "EQUITY"),
    "NESTLEIND": ("NSE_EQ", 17963, "EQUITY"),
    "HINDALCO": ("NSE_EQ", 1363, "EQUITY"),
    "ONGC": ("NSE_EQ", 2475, "EQUITY"),
    "COALINDIA": ("NSE_EQ", 20374, "EQUITY"),
    "ADANIENT": ("NSE_EQ", 25, "EQUITY"),
    "ADANIPORTS": ("NSE_EQ", 15083, "EQUITY"),
    "BEL": ("NSE_EQ", 383, "EQUITY"),
    "TRENT": ("NSE_EQ", 1964, "EQUITY"),
    "EICHERMOT": ("NSE_EQ", 910, "EQUITY"),
    "GRASIM": ("NSE_EQ", 1232, "EQUITY"),
    "CIPLA": ("NSE_EQ", 694, "EQUITY"),
    "DRREDDY": ("NSE_EQ", 881, "EQUITY"),
    "APOLLOHOSP": ("NSE_EQ", 157, "EQUITY"),
    "DIVISLAB": ("NSE_EQ", 10940, "EQUITY"),
    "SBILIFE": ("NSE_EQ", 21808, "EQUITY"),
    "HDFCLIFE": ("NSE_EQ", 467, "EQUITY"),
    "BAJAJ-AUTO": ("NSE_EQ", 16669, "EQUITY"),
    "HEROMOTOCO": ("NSE_EQ", 1348, "EQUITY"),
    "BRITANNIA": ("NSE_EQ", 547, "EQUITY"),
    "INDUSINDBK": ("NSE_EQ", 5258, "EQUITY"),
    "SHRIRAMFIN": ("NSE_EQ", 4306, "EQUITY"),
    "BPCL": ("NSE_EQ", 526, "EQUITY"),
}

# Staged instrument-master catalogue supports resolving selected equities only.
# The legacy /dhan/ltp-batch remains bounded to 51 known symbols; never fan
# out 2,785 upstream LTP requests implicitly.
DYNAMIC_INSTRUMENTS = load_dynamic_instruments(DHAN_VERIFIED_INSTRUMENTS)


class DhanIntradayRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=32, pattern=r"^[A-Z0-9&_-]+$")
    interval: Literal[1, 5, 15, 25, 60]
    from_date: date
    to_date: date


class SelectedEquityBatchRequest(BaseModel):
    symbols: list[str]


class Options(Symbol):
    expiry: date
    spot: float = Field(gt=0)


class DhanOptionChainRequest(Symbol):
    expiry: date


class OptionHistory(Symbol):
    expiry: date
    strike: float = Field(gt=0)
    side: Literal["CE", "PE"]


def create_app(pairing_key=None, feed=None, clock=time.monotonic):
    pairing_key = pairing_key or os.environ.get("BOTKING_PAIRING_KEY", "")
    if len(pairing_key) < 32:
        raise RuntimeError("BOTKING_PAIRING_KEY must contain at least 32 characters")
    feed = feed or AngelFeed()
    lock = threading.RLock()
    state = {"token": "", "issued": 0.0, "last": 0.0}
    attempts = deque()
    dhan_pending = {"until": 0.0, "active": False}
    dhan_session = {"access_token": "", "expires_at": ""}
    dhan_session_file = os.environ.get("DHAN_SESSION_FILE", "").strip()

    def valid_dhan_expiry(expiry):
        try:
            expires = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
            return datetime.now(timezone.utc) < expires.astimezone(timezone.utc)
        except (AttributeError, TypeError, ValueError, OverflowError):
            return False

    def persist_dhan_session():
        """Optional owner-only storage; fail closed if durable storage fails."""
        if not dhan_session_file:
            return
        target = Path(dhan_session_file)
        if not target.is_absolute():
            raise OSError("DHAN_SESSION_FILE must be absolute")
        payload = json.dumps(dhan_session).encode("utf-8")
        temporary = target.with_name(target.name + ".tmp-" + secrets.token_hex(8))
        try:
            fd = os.open(str(temporary), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

    if dhan_session_file:
        try:
            session_path = Path(dhan_session_file)
            if not session_path.is_absolute():
                raise OSError("DHAN_SESSION_FILE must be absolute")
            stat = session_path.stat()
            if stat.st_mode & 0o077 or stat.st_uid != os.geteuid():
                raise OSError("Dhan session file has unsafe permissions or owner")
            restored = json.loads(session_path.read_text(encoding="utf-8"))
            if (isinstance(restored, dict) and isinstance(restored.get("access_token"), str)
                    and restored["access_token"] and valid_dhan_expiry(restored.get("expires_at"))):
                dhan_session.update(access_token=restored["access_token"],
                                    expires_at=restored["expires_at"])
        except (OSError, ValueError, TypeError):
            pass


    @asynccontextmanager
    async def lifespan(app):
        async def expire_idle():
            while True:
                await asyncio.sleep(60)
                if lock.acquire(blocking=False):
                    try:
                        # 2 Hours (7200s) idle timeout and 8 Hours total session limit
                        if state["token"] and (clock() - state["issued"] >= 8 * 3600 or clock() - state["last"] >= 7200):
                            clear()
                    finally:
                        lock.release()
        task = asyncio.create_task(expire_idle())
        # Opt-in 226 ingestion. Disabled until deployed and verified on Oracle.
        ingest_enabled = os.environ.get("BOTKING_226_INGEST_ENABLED", "0") == "1"
        try:
            ingest_interval = max(60, min(900, int(os.environ.get("BOTKING_226_INGEST_SECONDS", "90"))))
        except ValueError:
            ingest_interval = 90

        async def ingest_quotes():
            # One server-side batch request per interval; clients only read cache.
            await asyncio.sleep(5)
            while True:
                try:
                    await asyncio.to_thread(dhan_ltp_batch, pairing_key)
                except HTTPException as exc:
                    with snapshot_lock:
                        snapshot_cache["error"] = f"upstream_http_{exc.status_code}"
                    # Honor rate-limit cooldown rather than multiplying requests.
                    if exc.status_code == 429:
                        await asyncio.sleep(max(ingest_interval, 120))
                        continue
                except Exception:
                    logging.getLogger("botking.226.ingest").exception("Dhan snapshot ingest failed")
                    with snapshot_lock:
                        snapshot_cache["error"] = "ingest_unavailable"
                await asyncio.sleep(ingest_interval)

        ingest_task = asyncio.create_task(ingest_quotes()) if ingest_enabled else None
        try:
            yield
        finally:
            task.cancel()
            if ingest_task is not None:
                ingest_task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            if ingest_task is not None:
                with suppress(asyncio.CancelledError):
                    await ingest_task
            clear()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        return JSONResponse(status_code=422, content={"detail": "Invalid request fields"})

    @app.middleware("http")
    async def body_limit(request, call_next):
        try:
            length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid request"})
        if request.url.path.startswith(("/v1/", "/dhan/")):
            if length > 8192:
                return JSONResponse(status_code=413, content={"detail": "Request too large"})
            body = await request.body()
            if len(body) > 8192:
                return JSONResponse(status_code=413, content={"detail": "Request too large"})
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    def clear():
        state["token"] = ""
        feed.disconnect()
        feed.instruments = None
        getattr(feed, "resolved", {}).clear()

    def authorized(header):
        now = clock()
        if state["token"] and (now - state["issued"] >= 8 * 3600 or now - state["last"] >= 7200):
            clear()
        supplied = (header or "").removeprefix("Bearer ")
        if not state["token"] or not hmac.compare_digest(supplied.encode(), state["token"].encode()) or not (header or "").startswith("Bearer "):
            raise HTTPException(401, "Session expired; reconnect")
        state["last"] = now

    def run(header, method, *args):
        if not lock.acquire(blocking=False):
            raise HTTPException(429, "Server busy; retry later")
        try:
            authorized(header)
            if any(isinstance(v, float) and not math.isfinite(v) for v in args):
                raise HTTPException(422, "Invalid market value")
            try:
                return getattr(feed, method)(*args)
            except Exception as exc:
                # Packaging/test runners can load the same trusted adapter as
                # market_feed or src.market_feed. Distinct module identities
                # produce distinct SessionExpired classes. Fail closed on both
                # without relying on an attacker-supplied exception message.
                expired=(isinstance(exc, SessionExpired) or
                         (type(exc).__name__ == "SessionExpired"
                          and type(exc).__module__ in ("market_feed", "src.market_feed")
                          and isinstance(exc, RuntimeError)))
                if expired:
                    clear()
                    raise HTTPException(401, "Broker session expired; reconnect") from None
                raise HTTPException(502, "Market data unavailable; verify session and listed contract") from None
        finally:
            lock.release()

    def dhan_credentials():
        vals = tuple(os.environ.get(n, "").strip() for n in
                     ("DHAN_CLIENT_ID", "DHAN_API_KEY", "DHAN_API_SECRET"))
        if not all(vals):
            raise HTTPException(503, "Dhan credentials not configured")
        return vals

    @app.post("/dhan/start")
    def dhan_start(x_botking_key: Optional[str] = Header(default=None)):
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        client, key, secret = dhan_credentials()
        with lock:
            if dhan_pending["active"] and clock() < dhan_pending["until"]:
                raise HTTPException(409, "Dhan login already pending")
            dhan_pending.update(active=False, until=0.0)
            try:
                response = requests.post(
                    "https://auth.dhan.co/app/generate-consent",
                    params={"client_id": client},
                    headers={"app_id": key, "app_secret": secret},
                    timeout=12, allow_redirects=False,
                )
                response.raise_for_status()
                consent = response.json().get("consentAppId")
                if not isinstance(consent, str) or not consent or len(consent) > 200:
                    raise ValueError("Missing consent ID")
            except (requests.RequestException, ValueError):
                raise HTTPException(502, "Dhan consent request failed") from None
            dhan_pending.update(active=True, until=clock() + 300)
        return {"login_url": "https://auth.dhan.co/login/consentApp-login?consentAppId=" + quote(consent, safe=""),
                "expires_in": 300, "live_orders_enabled": False}

    @app.get("/dhan/callback", response_class=HTMLResponse)
    def dhan_callback(tokenId: Optional[str] = None):
        headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
        with lock:
            if not dhan_pending["active"] or clock() >= dhan_pending["until"]:
                raise HTTPException(403, "No pending Dhan login")
            dhan_pending.update(active=False, until=0.0)
            if not tokenId or len(tokenId) > 2048:
                raise HTTPException(400, "Invalid Dhan callback")
            client, key, secret = dhan_credentials()
            try:
                response = requests.get(
                    "https://auth.dhan.co/app/consumeApp-consent",
                    params={"tokenId": tokenId},
                    headers={"app_id": key, "app_secret": secret},
                    timeout=12, allow_redirects=False,
                )
                response.raise_for_status()
                result = response.json()
                token = result.get("accessToken")
                if (not isinstance(token, str) or not token
                        or str(result.get("dhanClientId")) != client):
                    raise ValueError("Invalid Dhan account or token")
            except requests.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else "unknown"
                _dhan_auth_logger.warning("Dhan token exchange rejected: HTTP status=%s; verify OAuth app key/secret pairing, callback registration, and single-use consent token (response body suppressed)", status)
                raise HTTPException(502, "Dhan authentication failed") from None
            except requests.Timeout:
                _dhan_auth_logger.warning("Dhan token exchange timed out")
                raise HTTPException(502, "Dhan authentication failed") from None
            except requests.ConnectionError:
                _dhan_auth_logger.warning("Dhan token exchange connection failed")
                raise HTTPException(502, "Dhan authentication failed") from None
            except requests.RequestException:
                _dhan_auth_logger.warning("Dhan token exchange request failed")
                raise HTTPException(502, "Dhan authentication failed") from None
            except (ValueError, TypeError, AttributeError):
                _dhan_auth_logger.warning("Dhan token exchange returned invalid JSON, token, or client ID")
                raise HTTPException(502, "Dhan authentication failed") from None
            expiry = str(result.get("expiryTime", ""))
            try:
                expiry_dt = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                if expiry_dt.tzinfo is None:
                    expiry_dt = expiry_dt.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
                if datetime.now(timezone.utc) >= expiry_dt.astimezone(timezone.utc):
                    raise ValueError("Expired token")
            except (TypeError, ValueError, OverflowError):
                raise HTTPException(502, "Dhan returned invalid token expiry") from None
            previous = dhan_session.copy()
            dhan_session.update(access_token=token, expires_at=expiry)
            try:
                persist_dhan_session()
            except OSError:
                dhan_session.update(previous)
                raise HTTPException(503, "Secure Dhan session storage unavailable") from None
        return HTMLResponse(
            "<!doctype html><html><head><meta name='referrer' content='no-referrer'></head>"
            "<body><h2>BOT KING: Dhan login successful</h2>"
            "<p>You may close this page. Trading remains disabled.</p></body></html>",
            headers=headers,
        )

    def dhan_market_token():
        """Use a non-expired consent token, otherwise a provisioned read-only token."""
        with lock:
            active = dhan_session["access_token"]
            expiry = dhan_session["expires_at"]
            if active and expiry:
                try:
                    expires = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                    if expires.tzinfo is None:
                        # Dhan documents OAuth expiryTime as an IST timestamp.
                        expires = expires.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
                    if datetime.now(timezone.utc) >= expires.astimezone(timezone.utc):
                        active = ""
                except (TypeError, ValueError, OverflowError):
                    active = ""
            elif active:
                # An unparseable/missing expiry cannot prove a token is still valid.
                active = ""
            if not active and dhan_session["access_token"]:
                dhan_session.update(access_token="", expires_at="")
        if active:
            return active
        try:
            return Path("/etc/bot-king/dhan-token").read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    @app.get("/dhan/status")
    def dhan_status(x_botking_key: Optional[str] = Header(default=None)):
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        # A manually provisioned read-only token may be usable even when the
        # interactive Dhan consent flow has not populated dhan_session.
        # Never expose token contents, paths or account credentials.
        token_configured = bool(dhan_market_token())
        market_data_configured = bool(os.environ.get("DHAN_CLIENT_ID", "").strip()) and token_configured
        with lock:
            # dhan_market_token() has already cleared an expired OAuth session.
            # A legacy token file is only configured, not authenticated.
            authenticated = bool(dhan_session["access_token"]) and valid_dhan_expiry(dhan_session["expires_at"])
            expiry_minutes = None
            if authenticated:
                parsed_expiry = datetime.fromisoformat(dhan_session["expires_at"].replace("Z", "+00:00"))
                if parsed_expiry.tzinfo is None:
                    parsed_expiry = parsed_expiry.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
                expiry_minutes = max(0, int((parsed_expiry.astimezone(timezone.utc) - datetime.now(timezone.utc)).total_seconds() / 60))
            return {"authenticated": authenticated,
                    "oauth_minutes_remaining": expiry_minutes,
                    "oauth_expiry_warning": authenticated and expiry_minutes <= 120,
                    "market_data_configured": market_data_configured,
                    "login_pending": bool(dhan_pending["active"] and clock() < dhan_pending["until"]),
                    "expires_at": dhan_session["expires_at"] if authenticated else "",
                    "token_source": "oauth_consent" if authenticated else ("provisioned_unverified" if token_configured else "none"),
                    "renewal_supported": False,
                    "reauthentication_required": not authenticated,
                    "token_validity": "expiry_checked" if authenticated else ("unverified" if token_configured else "missing"),
                    "live_orders_enabled": False}

    @app.get("/v2/instruments/search")
    def dhan_instrument_search(q: str = "", limit: int = 25,
                               x_botking_key: Optional[str] = Header(default=None)):
        """Search staged Dhan NSE equity mappings without requesting market data."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        query = q.strip().upper()
        if len(query) > 60 or type(limit) is not int or not 1 <= limit <= 50:
            raise HTTPException(422, "Invalid instrument search parameters")
        matches = sorted(symbol for symbol, instrument in DYNAMIC_INSTRUMENTS.items()
                         if instrument[0] == "NSE_EQ" and query in symbol)
        return {"source": "dhan_registry", "symbols": matches[:limit],
                "total_matching": len(matches), "live_orders_enabled": False}

    @app.get("/v2/option-underlying-status/{symbol}")
    def botking_option_underlying_status(symbol: str,
                                        x_botking_key: Optional[str] = Header(default=None)):
        """Mapping-only diagnostic. NO option-chain request or entitlement claim."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        if not re.fullmatch(r"[A-Z0-9&_-]{1,32}", symbol):
            raise HTTPException(422, "Invalid Dhan underlying symbol")
        return {**option_underlying_status(symbol, DYNAMIC_INSTRUMENTS),
                "source": "dhan_instrument_mapping",
                "live_orders_enabled": False}

    @app.post("/dhan/option-expiries")
    def dhan_option_expiries(body: Symbol,
                            x_botking_key: Optional[str] = Header(default=None)):
        """Authenticated, read-only broker-listed option expiries."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        instrument = DYNAMIC_INSTRUMENTS.get(body.symbol)
        if not instrument or instrument[0] not in ("IDX_I", "BSE_I", "NSE_EQ"):
            raise HTTPException(422, "Verified Dhan underlying mapping unavailable")
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        token = dhan_market_token()
        if not client or not token:
            raise HTTPException(503, "Dhan credentials not configured")
        try:
            dates = DhanFeed(client, token).option_expiries(instrument[0], instrument[1])
        except DhanRateLimitError:
            raise HTTPException(429, "Dhan option requests paced; retry later",
                                headers={"Retry-After": "30"}) from None
        except DhanFeedError:
            raise HTTPException(502, "Dhan listed expiries unavailable or not entitled") from None
        if not dates:
            raise HTTPException(422, "No Dhan listed option expiries for this underlying")
        return {"source": "dhan", "symbol": body.symbol, "expiries": dates,
                "live_orders_enabled": False}

    # In-process handoff: bounded, TTL-expiring evidence, no extra Dhan requests.
    option_evidence_cache = OptionEvidenceCache(ttl_seconds=120, max_entries=128)

    @app.post("/dhan/option-chain")
    def dhan_option_chain(body: DhanOptionChainRequest,
                          x_botking_key: Optional[str] = Header(default=None)):
        """Dhan-only read-only option metrics; never certify live trading signals."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        instrument = DYNAMIC_INSTRUMENTS.get(body.symbol)
        if not instrument or instrument[0] not in ("IDX_I", "BSE_I", "NSE_EQ"):
            raise HTTPException(422, "Verified Dhan option underlying mapping unavailable")
        if body.expiry < datetime.now(timezone(timedelta(hours=5, minutes=30))).date():
            raise HTTPException(422, "Option expiry has passed")
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        token = dhan_market_token()
        if not client or not token:
            raise HTTPException(503, "Dhan credentials not configured")
        try:
            raw = DhanFeed(client, token).option_chain(instrument[0], instrument[1],
                                                       body.expiry.isoformat())
            metrics = calculate_option_metrics(raw)
            # Read-only display rows; spot from Dhan chain is not independently
            # freshness-verified, so never promote these rows to a signal.
            chain_data = raw.get("data", {})
            underlying_spot = chain_data.get("last_price") if isinstance(chain_data, dict) else None
            window = None
            window_status = "underlying_spot_unavailable"
            if type(underlying_spot) in (int, float) and math.isfinite(underlying_spot) and underlying_spot > 0:
                window_status = "listed_window_unavailable"
                try:
                    window = listed_atm_window(raw, spot=underlying_spot, wings=10)
                    window_status = "available"
                except OptionMetricsUnavailable:
                    pass
        except DhanRateLimitError:
            raise HTTPException(429, "Dhan option chain rate limited; retry later",
                                headers={"Retry-After": "30"}) from None
        except OptionMetricsUnavailable:
            raise HTTPException(502, "Dhan option chain incomplete or unverified") from None
        except DhanFeedError:
            raise HTTPException(502, "Dhan option chain unavailable or not entitled") from None
        option_evidence_cache.put(body.symbol, body.expiry.isoformat(), metrics)
        return {"source": "dhan", "symbol": body.symbol,
                "expiry": body.expiry.isoformat(), **metrics,
                "assessment_filters": option_filter_rows(metrics),
                "atm_window": window,
                "atm_window_status": window_status,
                "live_orders_enabled": False}

    # Shared per-process quote lane across both phones. Redis/multiworker
    # deployment would need a distributed equivalent (currently one worker).
    shared_quote_lane = SharedQuoteLane(ttl_seconds=60, cooldown_seconds=30)

    @app.post("/dhan/index-ltp-batch")
    def dhan_index_ltp_batch(x_botking_key: Optional[str] = Header(default=None)):
        """One read-only provider request for three verified index instruments."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        symbols = ("NIFTY", "BANKNIFTY", "SENSEX")
        mappings = [DHAN_VERIFIED_INSTRUMENTS.get(symbol) for symbol in symbols]
        if any(not item or item[0] not in ("IDX_I", "BSE_I") for item in mappings):
            raise HTTPException(503, "Dhan index mappings not configured")
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        token = dhan_market_token()
        if not client or not token:
            raise HTTPException(503, "Dhan credentials not configured")
        try:
            data = shared_quote_lane.run(
                ("indices", client, hashlib.sha256(token.encode()).digest()),
                lambda: DhanFeed(client, token).batch_ltp(
                    [(segment, sid) for segment, sid, _ in mappings]),
                lambda row: isinstance(row, dict) and row.get("status") == "success"
                    and isinstance(row.get("data"), dict) and bool(row["data"]),
                rate_limit_error=DhanRateLimitError)
        except DhanRateLimitError:
            raise HTTPException(429, "Dhan market data rate limited; retry later",
                                headers={"Retry-After": "30"}) from None
        except DhanFeedError:
            raise HTTPException(502, "Dhan index market data unavailable") from None
        quotes = {}
        for symbol, (segment, sid, _) in zip(symbols, mappings):
            try:
                raw = data["data"][segment][str(sid)]["last_price"]
                if isinstance(raw, bool):
                    raise ValueError("Invalid index price")
                price = float(raw)
                if not math.isfinite(price) or price <= 0:
                    raise ValueError("Invalid index price")
            except (ValueError, TypeError, KeyError, OverflowError, AttributeError):
                continue
            quotes[symbol] = {"symbol": symbol, "source": "dhan",
                              "exchange_segment": segment, "security_id": str(sid),
                              "ltp": price, "freshness": "unverified"}
        if not quotes:
            raise HTTPException(502, "No valid Dhan index quotes")
        return {"source": "dhan", "quotes": quotes,
                "unavailable": [symbol for symbol in symbols if symbol not in quotes],
                "freshness": "unverified", "live_orders_enabled": False}

    @app.post("/dhan/ltp")
    def dhan_ltp(body: Symbol, x_botking_key: Optional[str] = Header(default=None)):
        """Read-only paired quotes for Dhan instrument-master-verified IDs."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        mapping = DYNAMIC_INSTRUMENTS
        if body.symbol not in mapping:
            raise HTTPException(422, "Dhan instrument mapping not verified")
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        token = dhan_market_token()
        if not client or not token:
            raise HTTPException(503, "Dhan credentials not configured")
        segment, sid, _instrument = mapping[body.symbol]
        try:
            data = DhanFeed(client, token).ltp(segment, sid)
            price = data["data"][segment][str(sid)]["last_price"]
            if data.get("status") != "success" or isinstance(price, bool):
                raise ValueError("Invalid quote")
            price = float(price)
            if not math.isfinite(price) or price <= 0:
                raise ValueError("Invalid price")
        except DhanRateLimitError:
            raise HTTPException(429, "Dhan market data rate limited; retry later", headers={"Retry-After": "30"}) from None
        except DhanFeedError:
            raise HTTPException(502, "Dhan market data unavailable or token expired") from None
        except (ValueError, TypeError, KeyError, OverflowError, AttributeError):
            raise HTTPException(502, "Invalid Dhan quote response") from None
        return {"symbol": body.symbol, "source": "dhan", "exchange_segment": segment,
                "security_id": str(sid), "ltp": price, "freshness": "unverified",
                "live_orders_enabled": False}

    # BOT KING 226: server-owned bounded snapshot cache, no Dhan calls per mobile read.
    # Cache is process-local until the persistent ingest worker is deployed.
    snapshot_lock = threading.RLock()
    snapshot_cache = {"quotes": {}, "unavailable": [], "observed_at": "", "updated_monotonic": 0.0, "error": "not_collected"}
    snapshot_refresh_lock = threading.Lock()

    try:
        snapshot_collection_interval = max(60, min(900, int(os.environ.get("BOTKING_226_INGEST_SECONDS", "90"))))
    except ValueError:
        snapshot_collection_interval = 90

    @app.post("/dhan/selected-ltp-batch")
    def dhan_selected_ltp_batch(body: SelectedEquityBatchRequest,
                                x_botking_key: Optional[str] = Header(default=None)):
        """One request for ONLY selected staged NSE equities (1..70, never the full registry)."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        symbols = body.symbols
        if (not 1 <= len(symbols) <= 70
                or len(symbols) != len(set(symbols))
                or any(not isinstance(sym, str) or not re.fullmatch(r"[A-Z0-9&_-]{1,32}", sym)
                       or DYNAMIC_INSTRUMENTS.get(sym, (None,))[0] != "NSE_EQ"
                       for sym in symbols)):
            raise HTTPException(422, "Unverified or excessive NSE equity selection")
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        token = dhan_market_token()
        if not client or not token:
            raise HTTPException(503, "Dhan credentials not configured")
        pairs = [(DYNAMIC_INSTRUMENTS[sym][0], DYNAMIC_INSTRUMENTS[sym][1])
                 for sym in symbols]
        try:
            response = shared_quote_lane.run(
                ("selected", client, hashlib.sha256(token.encode()).digest(),
                 tuple(sorted(symbols))),
                lambda: DhanFeed(client, token).batch_ltp(pairs),
                lambda row: isinstance(row, dict) and row.get("status") == "success"
                    and isinstance(row.get("data"), dict)
                    and isinstance(row["data"].get("NSE_EQ"), dict)
                    and bool(row["data"]["NSE_EQ"]),
                rate_limit_error=DhanRateLimitError)
        except DhanRateLimitError:
            raise HTTPException(429, "Dhan selected equity batch rate limited",
                                headers={"Retry-After": "30"}) from None
        except DhanFeedError:
            raise HTTPException(502, "Dhan selected equity quotes unavailable") from None
        entries = response.get("data", {}).get("NSE_EQ", {})
        if response.get("status") != "success" or not isinstance(entries, dict):
            raise HTTPException(502, "Invalid Dhan selected equity response")
        quotes, unavailable = {}, []
        for sym in symbols:
            try:
                raw = entries[str(DYNAMIC_INSTRUMENTS[sym][1])]["last_price"]
                if isinstance(raw, bool):
                    raise ValueError("Boolean LTP")
                price = float(raw)
                if not math.isfinite(price) or price <= 0:
                    raise ValueError("Invalid LTP")
                quotes[sym] = price
            except (KeyError, ValueError, TypeError, OverflowError, AttributeError):
                unavailable.append(sym)
        if not quotes:
            raise HTTPException(502, "No valid selected Dhan equity prices")
        return {"source": "dhan", "quotes": quotes, "unavailable": unavailable,
                "freshness": "unverified", "live_orders_enabled": False,
                "quote_timestamp": None}

    @app.get("/v2/assessment/{symbol}")
    def botking_read_only_assessment(symbol: str, expiry: Optional[str] = None,
                                     timeframe: Optional[str] = None,
                                     x_botking_key: Optional[str] = Header(default=None)):
        """Fail-closed four-factor evidence until an actual Oracle producer exists.

        This replaces a confusing 404 with an honest, bounded WAIT response.
        It does not request Dhan, infer option OI or manufacture votes.
        """
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        if (not isinstance(symbol, str) or not re.fullmatch(r"[A-Za-z0-9&-]{1,40}", symbol)):
            raise HTTPException(422, "Invalid assessment symbol")
        # Android supplies its selected candle interval as a query parameter.
        # Do not imply interval-specific candle evidence has been verified.
        if timeframe is not None and timeframe not in ("1m", "3m", "5m"):
            raise HTTPException(422, "Invalid assessment timeframe")
        if expiry is not None:
            try:
                if date.fromisoformat(expiry).isoformat() != expiry:
                    raise ValueError("non-canonical expiry")
            except ValueError:
                raise HTTPException(422, "Invalid assessment expiry") from None
        cached_metrics = option_evidence_cache.latest(symbol, expiry)
        if cached_metrics is not None:
            return {**read_only_assessment(symbol, cached_metrics),
                    "timeframe": timeframe}
        ids = ("oi_support", "oi_resistance", "max_pain", "pcr", "candle_trend")
        return {
            "protocol": 2,
            "symbol": symbol,
            "source": "dhan",
            "collection_status": "not_configured",
            "freshness": "unverified",
            "expiry": expiry,
            "timeframe": timeframe,
            "assessment_filters": [
                {"id": name, "status": "unavailable", "reason": "not_configured"}
                for name in ids
            ],
            "factors": {name: {"status": "unavailable", "bullish": None, "bearish": None}
                        for name in ("news", "futures", "options", "candle")},
            "bullish_score": None, "bearish_score": None,
            "signal_eligible": False, "live_orders_enabled": False,
        }

    @app.get("/v2/server-readiness")
    def botking_server_readiness(x_botking_key: Optional[str] = Header(default=None)):
        """Authenticated, sanitized Oracle collector readiness; orders remain OFF.

        Configuration presence is not evidence that Dhan collection is healthy.
        No OAuth credentials, pairing keys or account identifiers are returned.
        """
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        with snapshot_lock:
            age = (max(0.0, clock() - snapshot_cache["updated_monotonic"])
                   if snapshot_cache["updated_monotonic"] else None)
            collected = len(snapshot_cache["quotes"])
            error = snapshot_cache["error"]
        enabled = os.environ.get("BOTKING_226_INGEST_ENABLED", "0") == "1"
        # Report only booleans / bounded intervals / aggregate counts.
        status = ("disabled" if not enabled else
                  "not_collected" if age is None else
                  "upstream_error" if error is not None else
                  "recently_collected" if age <= min(120, snapshot_collection_interval + 15)
                  else "collection_overdue")
        return {
            "protocol": 2, "service": "BOT KING",
            "collector": {
                "configured_enabled": enabled,
                "status": status,
                "interval_seconds": snapshot_collection_interval,
                "last_success_age_seconds": round(age, 1) if age is not None else None,
                "equity_quote_count": collected,
            },
            "orders": {
                "broker_submission_allowed": False,
                "live_orders_enabled": False,
            },
            "live_orders_enabled": False,
        }

    @app.get("/v2/snapshot")
    def botking_snapshot(x_botking_key: Optional[str] = Header(default=None)):
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        with snapshot_lock:
            age = max(0.0, clock() - snapshot_cache["updated_monotonic"]) if snapshot_cache["updated_monotonic"] else None
            return {"protocol": 2, "source": "dhan", "quotes": dict(snapshot_cache["quotes"]),
                    "unavailable": list(snapshot_cache["unavailable"]), "observed_at": snapshot_cache["observed_at"],
                    "age_seconds": round(age, 1) if age is not None else None,
                    "freshness": "unverified" if age is not None and age <= min(120, snapshot_collection_interval + 15) else "stale_or_missing",
                    "collection_status": ("upstream_error" if snapshot_cache["error"] not in (None, "not_collected") else
                                          "not_collected" if age is None else
                                          "recently_collected" if age <= min(120, snapshot_collection_interval + 15) else
                                          "awaiting_next_collection" if age <= snapshot_collection_interval + 15 else
                                          "collection_overdue"),
                    "error": snapshot_cache["error"], "live_orders_enabled": False}

    @app.post("/dhan/ltp-batch")
    def dhan_ltp_batch(x_botking_key: Optional[str] = Header(default=None)):
        """One read-only Dhan request for the verified equity watchlist."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        token = dhan_market_token()
        if not client or not token:
            raise HTTPException(503, "Dhan credentials not configured")
        # Two phones use one server-owned response window, not two Dhan calls.
        # The lock covers cache recheck + upstream fetch + cache publication.
        # No stale or failed snapshot may be promoted to a fresh observation.
        with snapshot_refresh_lock:
            with snapshot_lock:
                checked_at = snapshot_cache["updated_monotonic"]
                elapsed = clock() - checked_at if checked_at else float("inf")
                if (snapshot_cache["error"] is None and snapshot_cache["quotes"]
                        and 0 <= elapsed < 60):
                    return {"source": "dhan", "quotes": dict(snapshot_cache["quotes"]),
                            "unavailable": list(snapshot_cache["unavailable"]),
                            "freshness": "unverified", "live_orders_enabled": False}
            ids = [sid for segment, sid, _ in DHAN_VERIFIED_INSTRUMENTS.values() if segment == "NSE_EQ"]
            try:
                data = DhanFeed(client, token)._post("/marketfeed/ltp", {"NSE_EQ": ids})
            except DhanRateLimitError:
                raise HTTPException(429, "Dhan market data rate limited; retry later", headers={"Retry-After": "30"}) from None
            except DhanFeedError as exc:
                # Classify safe adapter errors without exposing upstream bodies or tokens.
                reason = str(exc).lower()
                if "credentials are not configured" in reason:
                    raise HTTPException(503, "Dhan credentials not configured") from None
                if "token expired or data access not entitled" in reason:
                    raise HTTPException(502, "Dhan token expired or market data not entitled") from None
                if "rejected market data request" in reason:
                    raise HTTPException(502, "Dhan rejected batch quote request; check entitlement and instruments") from None
                if "response exceeds size limit" in reason or "invalid dhan response" in reason:
                    raise HTTPException(502, "Dhan batch response malformed or too large") from None
                if "market data request failed" in reason:
                    raise HTTPException(502, "Dhan batch network request failed") from None
                raise HTTPException(502, "Dhan batch market data unavailable") from None
            entries = data.get("data", {}).get("NSE_EQ", {})
            if data.get("status") != "success" or not isinstance(entries, dict):
                raise HTTPException(502, "Invalid Dhan batch quote response")
            if not entries:
                raise HTTPException(502, "Dhan returned no market data for verified NSE equities")
            quotes = {}
            unavailable = []
            for symbol, (segment, sid, _) in DHAN_VERIFIED_INSTRUMENTS.items():
                if segment != "NSE_EQ":
                    continue
                try:
                    raw = entries[str(sid)]["last_price"]
                    if isinstance(raw, bool):
                        raise ValueError("Boolean price")
                    price = float(raw)
                    if not math.isfinite(price) or price <= 0:
                        raise ValueError("Invalid price")
                    quotes[symbol] = price
                except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
                    unavailable.append(symbol)
            # Never publish a successful snapshot when every returned quote is invalid.
            # Preserve the last cache and let ingestion expose an upstream error.
            if not quotes:
                raise HTTPException(502, "Dhan returned no usable verified equity prices")
            with snapshot_lock:
                snapshot_cache.update(quotes=dict(quotes), unavailable=list(unavailable),
                                      observed_at=datetime.now(timezone.utc).isoformat(),
                                      updated_monotonic=clock(), error=None)
            return {"source": "dhan", "quotes": quotes, "unavailable": unavailable,
                    "freshness": "unverified", "live_orders_enabled": False}

    # Historical candles are cached only after provider validation succeeds.
    candle_cache = {}
    candle_lock = threading.RLock()
    # Bounded reentrant single-flight lanes for history misses in this worker.
    # Reentrancy is required by Oracle's derived 3m/30m nested history calls.
    history_miss_locks = tuple(threading.RLock() for _ in range(32))

    def history_singleflight(handler):
        @wraps(handler)
        def guarded(body: DhanIntradayRequest,
                    x_botking_key: Optional[str] = Header(default=None)):
            if (not x_botking_key or
                    not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode())):
                raise HTTPException(403, "Server access denied")
            stripe = hash((body.symbol, body.interval)) % len(history_miss_locks)
            with history_miss_locks[stripe]:
                # The handler rechecks its 180-second cache while this lock
                # is held; never hold candle_lock across a network call.
                return handler(body, x_botking_key=x_botking_key)
        return guarded
    candle_cache_max_entries = 100
    candle_cache_file = os.environ.get("BOTKING_CANDLE_CACHE_FILE", "").strip()

    # Persistence is opt-in; never trust or serve unvalidated disk contents.
    if candle_cache_file:
        try:
            disk_path = Path(candle_cache_file)
            if not disk_path.is_absolute() or disk_path.is_symlink():
                raise ValueError("Cache path must be an absolute regular path")
            if disk_path.is_file() and disk_path.stat().st_size <= 5_000_000:
                stored = json.loads(disk_path.read_text(encoding="utf-8"))
                if isinstance(stored, dict) and stored.get("version") == 1:
                    for item in stored.get("entries", [])[:candle_cache_max_entries]:
                        if not isinstance(item, dict):
                            continue
                        symbol, interval = item.get("symbol"), item.get("interval")
                        bars = item.get("bars")
                        if (symbol not in DYNAMIC_INSTRUMENTS or
                                interval not in ("1", "5", "15", "25", "60") or
                                not isinstance(bars, list) or not 0 < len(bars) <= 5000):
                            continue
                        try:
                            dates = (date.fromisoformat(item["from_date"]),
                                     date.fromisoformat(item["to_date"]))
                            observed = datetime.fromisoformat(item["observed_at"])
                            if dates[1] < dates[0] or observed.tzinfo is None:
                                continue
                            previous = 0
                            for bar in bars:
                                if not isinstance(bar, list) or len(bar) != 6:
                                    raise ValueError("Invalid candle")
                                ts, o, h, low, close, vol = bar
                                if (any(isinstance(v, bool) or not isinstance(v, (int, float))
                                        or not math.isfinite(v) for v in bar)
                                        or ts <= previous or min(o, h, low, close) <= 0
                                        or vol < 0 or h < max(o, low, close)
                                        or low > min(o, h, close)):
                                    raise ValueError("Invalid candle")
                                previous = ts
                        except (ValueError, TypeError, KeyError, OverflowError):
                            continue
                        candle_cache[(symbol, interval)] = {
                            "bars": [list(bar) for bar in bars],
                            "from_date": item["from_date"], "to_date": item["to_date"],
                            "observed_at": item["observed_at"]}
        except (OSError, ValueError, TypeError, UnicodeError):
            logging.getLogger(__name__).warning("Candle cache recovery unavailable")

    def persist_candle_cache():
        if not candle_cache_file:
            return
        target = Path(candle_cache_file)
        if not target.is_absolute() or target.is_symlink():
            return
        entries = [dict(symbol=symbol, interval=interval, **entry)
                   for (symbol, interval), entry in candle_cache.items()]
        payload = json.dumps({"version": 1, "entries": entries}, separators=(",", ":")).encode()
        if len(payload) > 5_000_000:
            return
        temporary = target.with_name(target.name + ".tmp-" + secrets.token_hex(8))
        try:
            fd = os.open(str(temporary), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as output:
                output.write(payload)
                output.flush()
                os.fsync(output.fileno())
            os.replace(str(temporary), str(target))
        except OSError:
            logging.getLogger(__name__).warning("Candle cache persistence unavailable")
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


    @app.get("/v2/candles/{symbol}/{interval}")
    def cached_candles(symbol: str, interval: str, x_botking_key: Optional[str] = Header(default=None)):
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        if symbol not in DYNAMIC_INSTRUMENTS or interval not in ("1", "5", "15", "25", "60"):
            raise HTTPException(422, "Unsupported candle instrument or interval")
        with candle_lock:
            entry = candle_cache.get((symbol, interval))
            if entry is None:
                return {"symbol": symbol, "interval": interval + "m", "bars": [],
                        "source": "dhan", "freshness": "stale_or_missing",
                        "observed_at": None, "from_date": None, "to_date": None,
                        "live_orders_enabled": False}
            return {"symbol": symbol, "interval": interval + "m",
                    "bars": [list(bar) for bar in entry["bars"]], "source": "dhan",
                    "freshness": "historical_unverified", "observed_at": entry["observed_at"],
                    "from_date": entry["from_date"], "to_date": entry["to_date"],
                    "live_orders_enabled": False}

    @app.post("/dhan/intraday")
    @history_singleflight
    def dhan_intraday(body: DhanIntradayRequest, x_botking_key: Optional[str] = Header(default=None)):
        """Read-only historical candles; reject unverifiable and malformed responses."""
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        if body.to_date < body.from_date or (body.to_date - body.from_date).days > 5:
            raise HTTPException(422, "Invalid Dhan date range")
        india_today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
        if body.to_date > india_today:
            raise HTTPException(422, "Future candles are unavailable")
        # Only reuse validated candles for an identical date window and interval.
        # A 3-minute validated historical cache prevents repeated scanner/chart
        # requests from exhausting the upstream candle quota. Candle freshness
        # remains historical_unverified, never a live trading signal.
        with candle_lock:
            cached = candle_cache.get((body.symbol, str(body.interval)))
            if (cached and cached.get("from_date") == body.from_date.isoformat()
                    and cached.get("to_date") == body.to_date.isoformat()):
                try:
                    observed = datetime.fromisoformat(cached["observed_at"])
                    age = (datetime.now(timezone.utc) - observed).total_seconds()
                except (ValueError, TypeError, KeyError):
                    age = float("inf")
                if 0 <= age < 180 and cached.get("bars"):
                    return {"symbol": body.symbol, "source": "dhan",
                            "interval": str(body.interval) + "m",
                            "bars": [list(bar) for bar in cached["bars"]],
                            "last_candle_timestamp": int(cached["bars"][-1][0]),
                            "freshness": "historical_unverified",
                            "live_orders_enabled": False}
        client = os.environ.get("DHAN_CLIENT_ID", "").strip()
        token = dhan_market_token()
        if not client or not token:
            raise HTTPException(503, "Dhan credentials not configured")
        if body.symbol not in DYNAMIC_INSTRUMENTS:
            raise HTTPException(422, "Dhan instrument mapping not verified")
        segment, sid, instrument = DYNAMIC_INSTRUMENTS[body.symbol]
        payload = {
            "securityId": str(sid), "exchangeSegment": segment, "instrument": instrument,
            "interval": str(body.interval),
            "fromDate": body.from_date.isoformat() + " 09:15:00",
            "toDate": (body.to_date + timedelta(days=1)).isoformat() + " 00:00:00",
        }
        try:
            result = DhanFeed(client, token).intraday(payload)
            keys = ("open", "high", "low", "close", "volume", "timestamp")
            if result.get("status") == "failure":
                raise ValueError("Provider failure")
            arrays = [result[k] for k in keys]
            if not all(isinstance(a, list) for a in arrays):
                raise ValueError("Malformed candles")
            n = len(arrays[0])
            if n == 0 and all(len(a) == 0 for a in arrays):
                return {"symbol": body.symbol, "source": "dhan",
                        "interval": str(body.interval) + "m", "bars": [],
                        "freshness": "no_candles_available",
                        "live_orders_enabled": False}
            if n > 5000 or any(len(a) != n for a in arrays):
                raise ValueError("Malformed candle lengths")
            bars = []
            for row in zip(*arrays):
                o, h, l, close, vol, ts = row
                if any(isinstance(v, bool) for v in row):
                    raise ValueError("Invalid candle values")
                o, h, l, close, vol, ts = map(float, row)
                if (not all(math.isfinite(v) for v in (o, h, l, close, vol, ts))
                        or min(o, h, l, close) <= 0 or vol < 0
                        or h < max(o, close, l) or l > min(o, close, h)
                        or ts <= 0):
                    raise ValueError("Invalid OHLC data")
                bars.append([int(ts), o, h, l, close, vol])
            if any(bars[i][0] >= bars[i + 1][0] for i in range(len(bars) - 1)):
                raise ValueError("Candles out of order")
        except DhanRateLimitError:
            raise HTTPException(429, "Dhan historical data rate limited; retry later",
                                headers={"Retry-After": "30"}) from None
        except DhanFeedError:
            raise HTTPException(502, "Dhan historical data unavailable or token expired") from None
        except (KeyError, ValueError, TypeError, OverflowError, AttributeError):
            raise HTTPException(502, "Invalid Dhan historical response") from None
        if bars:
            with candle_lock:
                key = (body.symbol, str(body.interval))
                # The cache holds the latest validated request window, not a merged history.
                candle_cache.pop(key, None)
                candle_cache[key] = {
                    "bars": [list(bar) for bar in bars],
                    "from_date": body.from_date.isoformat(),
                    "to_date": body.to_date.isoformat(),
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                }
                while len(candle_cache) > candle_cache_max_entries:
                    candle_cache.pop(next(iter(candle_cache)))
                persist_candle_cache()
        return {"symbol": body.symbol, "source": "dhan", "interval": str(body.interval) + "m",
                "bars": bars, "last_candle_timestamp": int(bars[-1][0]) if bars else None,
                "freshness": "historical_unverified",
                "live_orders_enabled": False}

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "service": "BOT KING",
            "protocol": 1,
            "broker_connected": bool(state["token"] and feed.connected
                                     and clock() - state["issued"] < 8 * 3600
                                     and clock() - state["last"] < 7200),
            "live_orders_enabled": False
        }

    @app.post("/v1/login")
    def login(body: Login, x_botking_key: Optional[str] = Header(default=None)):
        if not x_botking_key or not hmac.compare_digest(x_botking_key.encode(), pairing_key.encode()):
            raise HTTPException(403, "Server access denied")
        if not lock.acquire(blocking=False):
            raise HTTPException(429, "Server busy; retry later")
        try:
            now = clock()
            while attempts and now - attempts[0] >= 60:
                attempts.popleft()
            if len(attempts) >= 5:
                raise HTTPException(429, "Wait before reconnecting")
            attempts.append(now)
            values = [body.api_key.get_secret_value(), body.client_code.get_secret_value(),
                      body.pin.get_secret_value(), body.totp.get_secret_value()]
            if not all(0 < len(v) <= 256 for v in values) or not values[3].isdigit() or len(values[3]) != 6:
                raise HTTPException(422, "Invalid login fields")
            clear()
            try:
                feed.connect(*values)
            except Exception:
                clear()
                raise HTTPException(401, "Broker login failed; check credentials and current TOTP") from None
            finally:
                values.clear()
            state.update(token=secrets.token_urlsafe(32), issued=clock(), last=clock())
            return {"session": state["token"], "expires_in": 8 * 3600, "live_orders_enabled": False}
        finally:
            lock.release()

    @app.post("/v1/ping")
    def ping(authorization: Optional[str] = Header(default=None)):
        with lock:
            authorized(authorization)
        return {"status": "alive", "session_active": True}

    @app.post("/v1/logout")
    def logout(authorization: Optional[str] = Header(default=None)):
        with lock:
            authorized(authorization)
            clear()
        return {"status": "disconnected"}

    @app.post("/v1/history")
    def history(body: History, authorization: Optional[str] = Header(default=None)):
        return run(authorization, "history", body.symbol, body.interval, body.period)

    @app.post("/v1/expiries")
    def expiries(body: Symbol, authorization: Optional[str] = Header(default=None)):
        return run(authorization, "expiries", body.symbol)

    @app.post("/v1/options")
    def options(body: Options, authorization: Optional[str] = Header(default=None)):
        return run(authorization, "option_chain", body.symbol, body.expiry.isoformat(), body.spot)

    @app.post("/v1/option-history")
    def option_history(body: OptionHistory, authorization: Optional[str] = Header(default=None)):
        return run(authorization, "option_history", body.symbol, body.expiry.isoformat(), body.strike, body.side)

    return app

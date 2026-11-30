"""Optional owner-operated HTTPS transport for the read-only Angel adapter."""
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

from market_feed import AngelFeed, FeedError, SessionExpired
from refresh_coordinator import LaneCoordinator


def direct_https_opener():
    """Do not route BOT KING credentials through environment-configured proxies.

    Android/Python can inherit HTTP(S)_PROXY settings. The owner-controlled
    HTTPS origin is validated by server_origin before use. TLS certificate
    validation remains enabled; redirects are refused.
    """
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def checked_pairing_key(value):
    """Reject malformed HTTP-header keys before urllib raises UnicodeEncodeError.

    Credentials are opaque: do not normalize, transliterate, log, or silently
    modify them. A pasted Unicode dash/space is not a valid ASCII header key.
    """
    if not isinstance(value, str) or not value:
        raise FeedError("Server Access Key missing; enter the exact Oracle pairing key")
    if any(ord(char) < 33 or ord(char) > 126 for char in value):
        raise FeedError("Server Access Key contains non-ASCII or whitespace characters; re-enter the exact key using plain ASCII")
    return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward a credential or session to another URL.


def server_origin(value):
    value = value.strip().rstrip("/")
    try:
        url = urllib.parse.urlsplit(value)
        valid = (url.scheme == "https" and url.hostname and not url.username
                 and not url.password and url.port in (None, 443)
                 and not url.path and not url.query and not url.fragment)
    except ValueError:
        valid = False
    if not valid:
        raise FeedError("Use only your trusted server's HTTPS origin, without a path")
    return value


class ServerAngelFeed(AngelFeed):
    def __init__(self):
        super().__init__()
        self.server = ""

    @property
    def connected(self):
        return bool(self.token) if self.server else super().connected

    def _call(self, path, payload, pairing_key="", token=None, origin=None):
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if pairing_key:
            headers["X-BotKing-Key"] = pairing_key
        else:
            headers["Authorization"] = "Bearer " + (self.token if token is None else token)
        req = urllib.request.Request((origin or self.server) + path,
                                     data=json.dumps(payload, allow_nan=False).encode(),
                                     headers=headers, method="POST")
        try:
            with direct_https_opener().open(req, timeout=45) as response:
                raw = response.read(4 * 1024 * 1024 + 1)
                if len(raw) > 4 * 1024 * 1024:
                    raise FeedError("Server response too large")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            # Only expose a fixed, non-sensitive explanation; never echo server
            # response bodies, broker credentials, tokens or upstream traces.
            if exc.code == 401 and path != "/v1/login":
                self.disconnect()
                raise SessionExpired("Server session expired; reconnect") from None
            if exc.code == 401:
                raise FeedError("Angel One login rejected (HTTP 401): check Client Code, MPIN, API Key and current TOTP") from None
            if exc.code == 403:
                raise FeedError("Server access denied (HTTP 403): verify Server Access Key") from None
            if exc.code == 422:
                raise FeedError("Invalid login fields (HTTP 422): verify all required fields and 6-digit TOTP") from None
            if exc.code == 429:
                raise FeedError("Server busy or login rate limited (HTTP 429); wait before retrying") from None
            if exc.code in (502, 503, 504):
                raise FeedError("Gateway or upstream unavailable (HTTP " + str(exc.code) + ")") from None
            raise FeedError("Server rejected request (HTTP " + str(exc.code) + ")") from None
        except FeedError:
            raise
        except Exception:
            raise FeedError("Server connection failed; verify HTTPS and network") from None

    def connect(self, key, client, pin, totp, endpoint="", pairing_key=""):
        self.disconnect()
        if not endpoint.strip():
            self.server = ""
            return super().connect(key, client, pin, totp)
        origin = server_origin(endpoint)
        if not pairing_key.strip() or not all((key, client, pin, totp)):
            raise FeedError("Enter server access key and all Angel One login fields")
        generation = self.epoch
        result = self._call("/v1/login", {"api_key": key, "client_code": client,
                           "pin": pin, "totp": totp}, pairing_key=pairing_key.strip(), origin=origin)
        if generation != self.epoch:
            try:
                self._call("/v1/logout", {}, token=result.get("session", ""), origin=origin)
            except FeedError:
                pass
            raise FeedError("Connection cancelled")
        if not isinstance(result, dict) or not isinstance(result.get("session"), str) or not result["session"]:
            raise FeedError("Server did not return a valid session")
        self.server = origin
        self.token = result["session"]
        self.key = ""  # Broker API key/JWT stay on the server, never in the response.
        self.client = ""

    def revoke(self):
        """Use from a worker thread; local disconnect always completes."""
        try:
            if self.server and self.token:
                self._call("/v1/logout", {})
        finally:
            self.disconnect()

    def history(self, symbol, interval, period):
        if not self.server:
            return super().history(symbol, interval, period)
        return self._call("/v1/history", dict(symbol=symbol, interval=interval, period=period))

    def expiries(self, symbol):
        if not self.server:
            return super().expiries(symbol)
        return self._call("/v1/expiries", dict(symbol=symbol))

    def option_chain(self, symbol, expiry, spot):
        if not self.server:
            return super().option_chain(symbol, expiry, spot)
        return self._call("/v1/options", dict(symbol=symbol, expiry=expiry, spot=spot))

    def option_history(self, symbol, expiry, strike, side):
        if not self.server:
            return super().option_history(symbol, expiry, strike, side)
        return self._call("/v1/option-history", dict(symbol=symbol, expiry=expiry, strike=strike, side=side))


DHAN_VERIFIED_INDEX_SYMBOLS = frozenset(("NIFTY", "BANKNIFTY", "SENSEX"))

# One explicit shared 51-equity roster plus three indices: 54 unique symbols.
# Equity snapshot and index batch have separate provider lanes; do not treat
# these as a single market request or confuse exchange freshness with cache age.
DHAN_VERIFIED_EQUITY_SYMBOLS = frozenset((
    "RELIANCE", "HDFCBANK", "ICICIBANK", "TCS", "INFY", "BHARTIARTL", "SBIN", "ITC", "LT", "AXISBANK", "KOTAKBANK", "HINDUNILVR", "BAJFINANCE", "BAJAJFINSV", "MARUTI", "M&M", "TITAN", "SUNPHARMA", "ULTRACEMCO", "ASIANPAINT", "NTPC", "POWERGRID", "TMPV", "TMCV", "TATASTEEL", "JSWSTEEL", "HCLTECH", "WIPRO", "TECHM", "NESTLEIND", "HINDALCO", "ONGC", "COALINDIA", "ADANIENT", "ADANIPORTS", "BEL", "TRENT", "EICHERMOT", "GRASIM", "CIPLA", "DRREDDY", "APOLLOHOSP", "DIVISLAB", "SBILIFE", "HDFCLIFE", "BAJAJ-AUTO", "HEROMOTOCO", "BRITANNIA", "INDUSINDBK", "SHRIRAMFIN", "BPCL"
))
DHAN_VERIFIED_SYMBOLS = DHAN_VERIFIED_EQUITY_SYMBOLS | DHAN_VERIFIED_INDEX_SYMBOLS



def validated_login_index_batch(result):
    """Validate a read-only, last-known three-index Dhan response for login.

    This can recover a connected quote session when individual NIFTY LTP fails.
    It does not certify exchange-live timestamps or enable orders.
    """
    import math
    indexes = ("NIFTY", "BANKNIFTY", "SENSEX")
    if (not isinstance(result, dict) or result.get("source") != "dhan"
            or result.get("live_orders_enabled") is not False
            or result.get("freshness") != "unverified"
            or not isinstance(result.get("quotes"), dict)
            or not isinstance(result.get("unavailable"), list)):
        raise FeedError("Invalid read-only Dhan index batch for login")
    raw, unavailable = result["quotes"], result["unavailable"]
    if (any(sym not in indexes for sym in raw)
            or any(sym not in indexes for sym in unavailable)
            or len(unavailable) != len(set(unavailable))
            or set(raw).intersection(unavailable)
            or set(raw).union(unavailable) != set(indexes)):
        raise FeedError("Inconsistent Dhan index login availability")
    verified = {}
    for sym, row in raw.items():
        if not isinstance(row, dict):
            raise FeedError("Invalid Dhan index login row")
        price = row.get("ltp")
        if (row.get("symbol") != sym or row.get("source") != "dhan"
                or isinstance(price, bool) or not isinstance(price, (int, float))
                or not math.isfinite(price) or price <= 0):
            raise FeedError("Invalid Dhan index login price")
        verified[sym] = {"source": "dhan", "symbol": sym, "ltp": float(price),
                         "live_orders_enabled": False}
    if "NIFTY" not in verified:
        raise FeedError("Dhan NIFTY index login quote unavailable")
    return verified

class ServerDhanReadOnly:
    """Ephemeral, HTTPS-only Dhan gateway session; never persists pairing keys.

    Only explicitly mapped instruments are supported by the backend.
    All other symbols fail closed rather than showing fabricated broker quotes.
    """
    def __init__(self):
        self._origin = ""
        self._pairing_key = ""
        self._historical_only = False
        self._cooldown_until = {}
        self._global_cooldown_until = 0.0
        self._invalid_option_until = {}
        self._direct_equity_last_attempt = 0.0
        self._verified_dynamic_equities = set()  # Per-session registry evidence only
        self._selected_batch_missing = False  # Cache only explicit route 404 for this session
        # One Dhan HTTPS request at a time across quote polling, scanner,
        # chart and manual refresh tasks; prevents overlapping gateway calls.
        import threading
        self._request_lock = threading.Lock()
        self._lane_coordinator = LaneCoordinator(max_cached=8)

    @property
    def connected(self):
        return bool(self._origin and self._pairing_key)

    @property
    def historical_only(self):
        return self.connected and self._historical_only

    def disconnect(self):
        self._origin = ""
        self._pairing_key = ""
        self._historical_only = False
        self._cooldown_until = {}
        self._global_cooldown_until = 0.0
        self._invalid_option_until = {}
        self._direct_equity_last_attempt = 0.0
        self._verified_dynamic_equities = set()  # Per-session registry evidence only
        self._selected_batch_missing = False  # Cache only explicit route 404 for this session
        # Do not reuse Oracle readiness across reconnects / pairing-key changes.
        self._lane_coordinator = LaneCoordinator(max_cached=8)

    def _call(self, path, payload=None):
        with self._request_lock:
            return self._call_serialized(path, payload)

    def _call_serialized(self, path, payload=None):
        if not self.connected:
            raise FeedError("Dhan server not connected; use Connect / Check in Settings")
        assessment_path = path.startswith("/v2/assessment/") and path.count("/") == 3
        instrument_search = path.startswith("/v2/instruments/search?") and path.count("/") == 3
        if not assessment_path and not instrument_search and path not in ("/dhan/status", "/dhan/ltp", "/dhan/index-ltp-batch", "/dhan/ltp-batch", "/dhan/selected-ltp-batch", "/dhan/intraday", "/dhan/option-expiries", "/dhan/option-chain", "/v2/snapshot", "/v2/server-readiness"):
            raise FeedError("Unsupported Dhan read-only request")
        # A rejected contract must not block another selected symbol/expiry.
        option_key = None
        if path in ("/dhan/option-expiries", "/dhan/option-chain") and isinstance(payload, dict):
            symbol = payload.get("symbol")
            expiry = payload.get("expiry", "") if path == "/dhan/option-chain" else ""
            if isinstance(symbol, str) and isinstance(expiry, str) and symbol.strip():
                option_key = (path, symbol.strip().upper(), expiry.strip())
                wait = self._invalid_option_until.get(option_key, 0.0) - time.monotonic()
                if wait > 0:
                    raise FeedError(f"{path} HTTP 422; same contract retry in {int(wait) + 1}s")
        remaining = max(self._cooldown_until.get(path, 0.0), self._global_cooldown_until) - time.monotonic()
        if remaining > 0:
            raise FeedError(f"{path} cooldown: retry in {int(remaining) + 1}s (HTTP 429)")
        headers = {"X-BotKing-Key": checked_pairing_key(self._pairing_key), "Accept": "application/json"}
        if payload is None:
            req = urllib.request.Request(self._origin + path, headers=headers, method="GET")
        else:
            headers["Content-Type"] = "application/json"
            req = urllib.request.Request(
                self._origin + path, data=json.dumps(payload, allow_nan=False).encode("utf-8"),
                headers=headers, method="POST")
        try:
            with direct_https_opener().open(req, timeout=30 if path == "/dhan/ltp-batch" else 15) as response:
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise FeedError("Dhan server response too large")
                result = json.loads(raw)
        except urllib.error.HTTPError as exc:
            if exc.code == 403:
                self.disconnect()
                raise FeedError("Dhan server key rejected (HTTP 403); reconnect") from None
            if exc.code == 409 and path == "/dhan/option-chain":
                raise FeedError("Dhan option expiry list required (HTTP 409); refresh expiries") from None
            if exc.code == 422 and path in ("/dhan/option-chain", "/dhan/option-expiries"):
                if option_key is not None:
                    now = time.monotonic()
                    if len(self._invalid_option_until) >= 128:
                        expired = [k for k, until in self._invalid_option_until.items() if until <= now]
                        for k in expired:
                            del self._invalid_option_until[k]
                        if len(self._invalid_option_until) >= 128:
                            del self._invalid_option_until[min(
                                self._invalid_option_until, key=self._invalid_option_until.get)]
                    self._invalid_option_until[option_key] = now + 300
                kind = "expiry list" if path == "/dhan/option-expiries" else "option chain"
                raise FeedError(f"Dhan {kind}: symbol or expiry unavailable (HTTP 422); same contract paused 300s") from None
            if exc.code == 422:
                raise FeedError("Dhan instrument or timeframe not verified (HTTP 422)") from None
            if exc.code == 429:
                try:
                    wait = int(exc.headers.get("Retry-After", "30"))
                except (TypeError, ValueError, OverflowError):
                    wait = 30
                wait = max(1, min(wait, 120))
                self._cooldown_until[path] = time.monotonic() + wait
                # A Dhan 429 may reflect an account-wide quota, not just this route.
                # Pause all read-only data routes instead of letting the chart,
                # scanner and quote poller trigger successive rate-limit errors.
                self._global_cooldown_until = max(self._global_cooldown_until, time.monotonic() + wait)
                raise FeedError(f"{path} HTTP 429; retry after {wait}s") from None
            if exc.code in (502, 503, 504):
                # Read only the server's structured, allowlisted diagnostic.
                # Never expose arbitrary upstream error bodies or credentials.
                diagnostic = ""
                try:
                    body = json.loads(exc.read(4096))
                    if isinstance(body, dict):
                        detail = body.get("detail")
                        safe_details = {
                            "Dhan token expired or market data not entitled": "Dhan token expired or market-data permission missing",
                            "Dhan rejected batch quote request; check entitlement and instruments": "Dhan batch rejected; check entitlement and instrument mapping",
                            "Dhan batch response malformed or too large": "Dhan batch response invalid or too large",
                            "Dhan batch network request failed": "Dhan batch network request failed",
                            "Dhan credentials not configured": "Dhan server credentials not configured",
                            "Dhan returned no market data for verified NSE equities": "Dhan batch returned no NSE equity quotes",
                            "Invalid Dhan batch quote response": "Dhan batch response invalid",
                            "Dhan historical data unavailable or token expired": "Dhan historical endpoint unavailable or token expired",
                            "Invalid Dhan historical response": "Dhan historical candle response invalid",
                        }
                        diagnostic = safe_details.get(detail, "") if isinstance(detail, str) else ""
                except (ValueError, TypeError, UnicodeError, OSError):
                    pass
                if diagnostic:
                    raise FeedError(diagnostic + " (HTTP " + str(exc.code) + ")") from None
                raise FeedError("Dhan upstream unavailable or token expired (HTTP " + str(exc.code) + ")") from None
            raise FeedError("Dhan server HTTP " + str(exc.code)) from None
        except FeedError:
            raise
        except (urllib.error.URLError, TimeoutError, ValueError, UnicodeError):
            raise FeedError("Dhan HTTPS connection or response failed") from None
        if not isinstance(result, dict) or result.get("live_orders_enabled") is not False:
            raise FeedError("Unexpected Dhan read-only server response")
        return result

    def connect(self, endpoint, pairing_key):
        self.disconnect()
        origin = server_origin(endpoint)
        if not isinstance(pairing_key, str) or not pairing_key.strip():
            raise FeedError("Server Access Key required")
        self._origin, self._pairing_key = origin, pairing_key.strip()
        try:
            status = self._call("/dhan/status")
            if status.get("market_data_configured") is not True:
                raise FeedError("Dhan market-data token unavailable on server")
            if status.get("reauthentication_required") is True:
                raise FeedError("Dhan authentication expired; reconnect through Dhan")
            quote = self.quote("NIFTY")
        except Exception:
            self.disconnect()
            raise
        return quote

    def activate_verified(self, endpoint, pairing_key, quote):
        """Activate only after Settings has verified status and LTP over HTTPS.

        Avoids a second NIFTY LTP request that can fail after a valid first one.
        Credentials remain in memory and are never persisted.
        """
        import math
        origin = server_origin(endpoint)
        price = quote.get("ltp") if isinstance(quote, dict) else None
        if (not isinstance(pairing_key, str) or not pairing_key.strip()
                or not isinstance(quote, dict) or quote.get("source") != "dhan"
                or quote.get("symbol") != "NIFTY"
                or quote.get("live_orders_enabled") is not False
                or isinstance(price, bool) or not isinstance(price, (int, float))
                or not math.isfinite(price) or price <= 0):
            raise FeedError("Cannot activate unverified Dhan read-only quote")
        self.disconnect()
        self._origin, self._pairing_key = origin, pairing_key.strip()

    def activate_historical_verified(self, endpoint, pairing_key, candles):
        """Allow historical-only read access after an actual Dhan candle response.

        This is NOT a live-quote verification and must never enable orders.
        """
        import math
        origin = server_origin(endpoint)
        if (not isinstance(pairing_key, str) or not pairing_key.strip()
                or not isinstance(candles, dict)
                or candles.get("source") != "dhan"
                or candles.get("symbol") != "RELIANCE"
                or candles.get("live_orders_enabled") is not False
                or candles.get("freshness") != "historical_unverified"):
            raise FeedError("Cannot activate unverified Dhan historical feed")
        bars = candles.get("bars")
        if (not isinstance(bars, list) or not bars
                or not all(isinstance(row, list) and len(row) == 6
                           and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                   and math.isfinite(v) for v in row)
                           and row[0] > 0 and min(row[1:5]) > 0 and row[5] >= 0
                           for row in bars)
                or any(row[2] < max(row[1], row[4], row[3])
                       or row[3] > min(row[1], row[4], row[2])
                       for row in bars)
                or any(bars[i][0] >= bars[i + 1][0] for i in range(len(bars) - 1))):
            raise FeedError("Cannot activate empty or invalid Dhan candles")
        self.disconnect()
        self._origin, self._pairing_key = origin, pairing_key.strip()
        self._historical_only = True

    def index_batch_quotes(self):
        """Fetch three index prices with one serialized, authenticated request."""
        import math
        result = self._call("/dhan/index-ltp-batch", {})
        if (not isinstance(result, dict) or result.get("source") != "dhan"
                or result.get("live_orders_enabled") is not False
                or not isinstance(result.get("quotes"), dict)
                or any(symbol not in DHAN_VERIFIED_INDEX_SYMBOLS for symbol in result["quotes"])):
            raise FeedError("Invalid Dhan index batch response")
        quotes = {}
        for symbol in ("NIFTY", "BANKNIFTY", "SENSEX"):
            row = result["quotes"].get(symbol)
            if not isinstance(row, dict):
                continue
            price = row.get("ltp")
            if (row.get("symbol") == symbol and row.get("source") == "dhan"
                    and isinstance(price, (int, float)) and not isinstance(price, bool)
                    and math.isfinite(price) and price > 0):
                quotes[symbol] = {"symbol": symbol, "price": float(price),
                                  "source": "Dhan", "quote_timestamp": None,
                                  "freshness": "unverified"}
        unavailable = result.get("unavailable")
        if (not isinstance(unavailable, list)
                or any(symbol not in DHAN_VERIFIED_INDEX_SYMBOLS for symbol in unavailable)
                or len(unavailable) != len(set(unavailable))
                or set(unavailable).intersection(quotes)
                or set(unavailable).union(quotes) != DHAN_VERIFIED_INDEX_SYMBOLS):
            raise FeedError("Inconsistent Dhan index availability response")
        # A structurally valid all-unavailable batch is not a transport failure.
        # Let the app attempt independent /dhan/ltp for missing index symbols.
        # Never synthesize a price or mark an unavailable quote live.
        return quotes

    def verified_equity_symbol(self, symbol):
        """Authenticate a custom stock against the Oracle registry, without broker LTP."""
        import re
        if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z0-9&_-]{1,32}",symbol):
            raise FeedError("Invalid NSE stock symbol")
        path = "/v2/instruments/search?q=" + urllib.parse.quote(symbol, safe="") + "&limit=50"
        result = self._call(path)
        if not isinstance(result, dict):
            raise FeedError("NSE symbol not verified in Oracle Dhan registry")
        names = result.get("symbols")
        if (result.get("source") != "dhan_registry"
                # Oracle S14 watchlist_api search predates the live_orders_enabled
                # metadata field. Only explicit true is unacceptable; search is
                # read-only, authenticated, and checked for the exact symbol.
                or result.get("live_orders_enabled") is True
                or not isinstance(names, list)
                or not all(isinstance(x, str) for x in names)
                or len(names) > 50 or symbol not in names):
            raise FeedError("NSE symbol not verified in Oracle Dhan registry")
        self._verified_dynamic_equities.add(symbol)
        return True

    def selected_equity_quotes(self, symbols):
        """One bounded read-only Dhan batch for user-selected dynamic equities."""
        import re
        import math
        if (not isinstance(symbols, (list, tuple)) or not 1 <= len(symbols) <= 70
                or any(not isinstance(sym, str)
                       or not re.fullmatch(r"[A-Z0-9&_-]{1,32}", sym)
                       for sym in symbols)
                or len(symbols) != len(set(symbols))):
            raise FeedError("Invalid selected NSE equity list")
        result = self._call("/dhan/selected-ltp-batch", {"symbols": list(symbols)})
        if not isinstance(result, dict):
            raise FeedError("Inconsistent selected Dhan equity response")
        raw, unavailable = result.get("quotes"), result.get("unavailable")
        if (result.get("source") != "dhan"
                or result.get("live_orders_enabled") is not False
                or result.get("freshness") != "unverified"
                or result.get("quote_timestamp") is not None
                or not isinstance(raw, dict) or not isinstance(unavailable, list)
                or any(not isinstance(sym, str) for sym in unavailable)
                or len(unavailable) != len(set(unavailable))
                or set(raw).intersection(unavailable)
                or set(raw).union(unavailable) != set(symbols)):
            raise FeedError("Inconsistent selected Dhan equity response")
        output = {}
        for sym, price in raw.items():
            if (type(price) not in (int, float) or not math.isfinite(price)
                    or price <= 0):
                raise FeedError("Invalid selected NSE equity quote")
            output[sym] = {"symbol": sym, "price": price, "source": "Dhan",
                           "freshness": "unverified", "quote_timestamp": None,
                           "live_verified": False}
        return output

    def quote(self, symbol):
        if symbol not in DHAN_VERIFIED_SYMBOLS:
            raise FeedError("Dhan instrument mapping not verified for " + str(symbol)[:32])
        result = self._call("/dhan/ltp", {"symbol": symbol})
        price = result.get("ltp")
        import math
        if (result.get("source") != "dhan" or result.get("symbol") != symbol
                or isinstance(price, bool) or not isinstance(price, (int, float))
                or not math.isfinite(price) or price <= 0):
            raise FeedError("Invalid Dhan quote; cannot use for signals")
        # The provider endpoint has no exchange timestamp: do not mark this live.
        return {"symbol": symbol, "price": price, "source": "Dhan",
                "quote_timestamp": None, "freshness": "unverified"}

    def cooldown_remaining(self, path):
        """Seconds left before a rate-limited read-only endpoint may be retried."""
        if path not in ("/v2/snapshot", "/dhan/ltp-batch", "/dhan/selected-ltp-batch", "/dhan/index-ltp-batch", "/dhan/intraday", "/dhan/option-expiries", "/dhan/option-chain"):
            return 0
        return max(0, int(max(self._cooldown_until.get(path, 0.0),
                              self._global_cooldown_until) - time.monotonic() + 0.999))

    def batch_quotes(self):
        """Read the Oracle-owned 51-equity snapshot without a new Dhan API call.

        A recently collected server snapshot is not exchange-timestamp verified.
        Fail closed on missing, overdue, partial or invalid snapshots.
        """
        import math
        result = self._call("/v2/snapshot")
        if not isinstance(result, dict):
            raise FeedError("Oracle Dhan snapshot response is not an object")
        raw = result.get("quotes")
        unavailable = result.get("unavailable")
        age = result.get("age_seconds")
        if (result.get("protocol") != 2 or result.get("source") != "dhan"
                or result.get("live_orders_enabled") is not False
                or result.get("error") is not None
                or result.get("collection_status") != "recently_collected"
                or result.get("live_verified") is True
                or isinstance(age, bool) or not isinstance(age, (int, float))
                or not math.isfinite(age) or age < 0 or age > 120
                or not isinstance(raw, dict) or not isinstance(unavailable, list)
                or result.get("freshness") != "unverified"
                or result.get("quote_timestamp") is not None
                or any(not isinstance(symbol, str) or symbol not in DHAN_VERIFIED_EQUITY_SYMBOLS
                       for symbol in unavailable)
                or len(unavailable) != len(set(unavailable))
                or set(raw).intersection(unavailable)
                or len(raw) + len(unavailable) > 51):
            raise FeedError("Oracle Dhan snapshot missing, stale or invalid")
        if not raw:
            raise FeedError("Oracle Dhan snapshot contains no quotes")
        if any(type(symbol) is not str for symbol in raw):
            raise FeedError("Oracle Dhan snapshot contains invalid symbol keys")
        # Partial quotes are usable, but must not imply complete coverage.
        # Missing symbols remain absent from returned quotes, never synthesized.
        quotes = {}
        for symbol, price in raw.items():
            if (symbol not in DHAN_VERIFIED_EQUITY_SYMBOLS
                    or isinstance(price, bool) or not isinstance(price, (int, float))
                    or not math.isfinite(price) or price <= 0):
                raise FeedError("Invalid Oracle Dhan snapshot quote")
            quotes[symbol] = {"symbol": symbol, "price": price, "source": "Dhan",
                              "quote_timestamp": None, "freshness": "unverified",
                              "snapshot_age_seconds": age, "live_verified": False,
                              "quote_collection": "oracle_snapshot"}
        return quotes

    def equity_quotes_for_watchlist(self, symbols):
        """Quote only user-selected equities; safely recover if old Oracle lacks route.

        The preexisting 51-equity snapshot fallback is used only after explicit
        HTTP 404, never after a Dhan 429, invalid data, or other provider error.
        """
        # Validate each member before hashing/deduplication: malformed
        # saved data must raise a controlled FeedError, not TypeError.
        import re
        if (not isinstance(symbols, (tuple, list)) or len(symbols) > 70
                or any(not isinstance(sym, str)
                       or sym in DHAN_VERIFIED_INDEX_SYMBOLS
                       or not re.fullmatch(r"[A-Z0-9&_-]{1,32}", sym)
                       for sym in symbols)
                or len(symbols) != len(set(symbols))):
            raise FeedError("Invalid selected watchlist equity roster")
        if not symbols:
            return {}
        if not self._selected_batch_missing:
            try:
                return self.selected_equity_quotes(symbols)
            except FeedError as exc:
                if "Dhan server HTTP 404" not in str(exc):
                    raise
                self._selected_batch_missing = True
        cached = self.equity_quotes_with_bootstrap()
        # Never return unselected equities or fabricate missing dynamic prices.
        return {sym: cached[sym] for sym in symbols if sym in cached}

    def equity_quotes_with_bootstrap(self):
        """Use cached Oracle quotes first; bounded read-only recovery if no valid snapshot.

        The Oracle-owned 51-equity ingester is opt-in. When not provisioned or
        overdue, the phone needs a first authenticated price observation without
        pretending an old local cache is live. Only the fixed 51-stock Dhan
        backend batch is permitted; never use Yahoo or per-symbol fanout.
        """
        try:
            # Coalesce validated Oracle snapshot reads across login/resume
            # consumers for two seconds. No new Dhan requests or LIVE claims.
            # Invalid snapshots are never cached by this coordinator.
            # An Oracle snapshot already near its 120s age limit must
            # expire before the full two-second local cache TTL.
            import math  # Define before closure; later bootstrap also uses math.
            def still_within_source_age(rows, elapsed):
                return (isinstance(rows, dict) and bool(rows)
                        and all(isinstance(row, dict)
                                and type(row.get("snapshot_age_seconds")) in (int, float)
                                and math.isfinite(row["snapshot_age_seconds"])
                                and 0 <= row["snapshot_age_seconds"] + elapsed <= 120
                                for row in rows.values()))
            return self._lane_coordinator.run(
                "quotes", "equity-snapshot", self.batch_quotes,
                ttl_seconds=2, reuse_if=still_within_source_age)
        except FeedError as exc:
            # Do not retry network/auth/422/429 failures or malformed prices.
            if str(exc) not in (
                    "Oracle Dhan snapshot missing, stale or invalid",
                    "Oracle Dhan snapshot contains no quotes"):
                raise
            if not self.connected:
                raise
            now = time.monotonic()
            # One fixed-equity direct bootstrap in at most 180 seconds, even
            # when UI login/page/resume and auto poll all request recovery.
            if self._direct_equity_last_attempt and now-self._direct_equity_last_attempt < 180:
                raise
            if max(self.cooldown_remaining("/v2/snapshot"),
                   self.cooldown_remaining("/dhan/ltp-batch")) > 0:
                raise
            self._direct_equity_last_attempt = now
            result = self._call("/dhan/ltp-batch", {})
            import math
            expected = DHAN_VERIFIED_SYMBOLS - DHAN_VERIFIED_INDEX_SYMBOLS
            raw, unavailable = result.get("quotes"), result.get("unavailable")
            if (result.get("source") != "dhan"
                    or result.get("live_orders_enabled") is not False
                    or result.get("freshness") != "unverified"
                    or not isinstance(raw, dict) or not raw
                    or not isinstance(unavailable, list)
                    or len(unavailable) != len(set(unavailable))
                    or set(raw).intersection(unavailable)
                    or set(raw).union(unavailable) != expected):
                raise FeedError("Invalid read-only Dhan direct equity bootstrap")
            checked = {}
            for sym, price in raw.items():
                if (type(price) not in (int, float) or not math.isfinite(price)
                        or price <= 0):
                    raise FeedError("Invalid read-only Dhan direct equity bootstrap price")
                checked[sym] = {"symbol": sym, "price": float(price),
                                "source": "Dhan", "freshness": "unverified",
                                "quote_timestamp": None, "live_verified": False,
                                "snapshot_age_seconds": None,
                                "quote_collection": "direct_dhan_batch"}
            return checked

    def intraday(self, symbol, interval, from_date, to_date):
        if interval not in (1, 5, 15, 25, 60):
            raise FeedError("Dhan candle instrument or interval not verified")
        if symbol not in DHAN_VERIFIED_SYMBOLS and symbol not in self._verified_dynamic_equities:
            # Allow selected registry-backed equities after exact-symbol evidence,
            # once per active session; reject unknown symbols without Dhan history.
            self.verified_equity_symbol(symbol)
        result = self._call("/dhan/intraday", {
            "symbol": symbol, "interval": interval,
            "from_date": str(from_date), "to_date": str(to_date)})
        if (result.get("source") != "dhan" or result.get("symbol") != symbol
                or not isinstance(result.get("bars"), list)):
            raise FeedError("Invalid Dhan candle response")
        return result

    def assessment(self, symbol, *, timeframe=None, expiry=None):
        """Read matching Oracle evidence; never fetch new Dhan market data."""
        if (not isinstance(symbol, str) or not symbol or len(symbol) > 40
                or any(not (c.isascii() and (c.isalnum() or c in "-&")) for c in symbol)):
            raise FeedError("Invalid Dhan assessment symbol")
        if timeframe is not None and timeframe not in ("1m", "3m", "5m"):
            raise FeedError("Unsupported Oracle assessment timeframe")
        if expiry is not None:
            from datetime import date
            try:
                if (not isinstance(expiry, str)
                        or date.fromisoformat(expiry).isoformat() != expiry):
                    raise ValueError("Invalid date")
            except (ValueError, TypeError):
                raise FeedError("Invalid Oracle assessment expiry") from None
        params = {}
        if timeframe is not None:
            params["timeframe"] = timeframe
        if expiry is not None:
            params["expiry"] = expiry
        path = "/v2/assessment/" + symbol
        if params:
            path += "?" + urllib.parse.urlencode(params)
        result = self._call(path)
        if not isinstance(result, dict):
            raise FeedError("Invalid or unsafe Dhan assessment response")
        # An echoed selection must match the request: never silently relabel
        # another candle timeframe or option expiry as the selected context.
        # Older Oracle WAIT responses may omit these fields until deployment.
        if ((timeframe is not None and "timeframe" in result
                 and result["timeframe"] != timeframe)
                or (expiry is not None and "expiry" in result
                    and result["expiry"] != expiry)):
            raise FeedError("Oracle assessment selection mismatch")
        filters = result.get("assessment_filters")
        factors = result.get("factors")
        expected = {"oi_support", "oi_resistance", "max_pain", "pcr", "candle_trend"}
        # Legacy Oracle may omit selector echoes in an all-WAIT response.
        # If any factor/filter carries context, missing requested selectors
        # cannot establish its provenance: reject rather than mislabel it.
        evidence_present = (
            isinstance(factors, dict)
            and any(isinstance(row, dict) and row.get("status") in
                    ("available", "direction_available")
                    for row in factors.values())
        ) or (
            isinstance(filters, list)
            and any(isinstance(row, dict) and row.get("status") == "available"
                    for row in filters)
        )
        if evidence_present and (
            (timeframe is not None and "timeframe" not in result)
            or (expiry is not None and "expiry" not in result)
        ):
            raise FeedError("Unscoped Oracle assessment evidence")
        if (result.get("symbol") != symbol
                or result.get("live_orders_enabled") is not False
                or result.get("signal_eligible") is not False
                or result.get("bullish_score") is not None
                or result.get("bearish_score") is not None
                or not isinstance(factors, dict)
                or set(factors) != {"news", "futures", "options", "candle"}
                or any(not isinstance(row, dict)
                       or row.get("status") not in (
                           ("available", "unavailable", "direction_available")
                           if kind == "candle" else ("available", "unavailable"))
                       for kind, row in factors.items())
                or not isinstance(filters, list) or len(filters) != 5
                or any(not isinstance(f, dict)
                       or not isinstance(f.get("id"), str)
                       or f["id"] not in expected
                       or f.get("status") not in ("available", "unavailable") for f in filters)
                or {f["id"] for f in filters} != expected
                or (result.get("collection_status") == "not_configured"
                    and (any(row["status"] != "unavailable" for row in factors.values())
                         or any(row["status"] != "unavailable" for row in filters)))):
            raise FeedError("Invalid or unsafe Dhan assessment response")
        return result

    def server_readiness(self):
        """Share a validated, read-only Oracle readiness result for 10 seconds.

        This never caches unsafe payloads, never contacts Dhan, and resets on
        disconnect/reconnect. Market quotes/candles/options are unchanged.
        """
        if not self.connected:
            raise FeedError("Dhan server not connected; use Connect / Check in Settings")

        def fetch_and_validate():
            result = self._call("/v2/server-readiness")
            if not isinstance(result, dict):
                raise FeedError("Invalid Dhan readiness response")
            orders = result.get("orders")
            if (not isinstance(orders, dict)
                    or orders.get("broker_submission_allowed") is not False
                    or orders.get("live_orders_enabled") is not False
                    or result.get("live_orders_enabled") is not False):
                raise FeedError("Unsafe Dhan readiness response")
            return result

        return self._lane_coordinator.run(
            "context", "server-readiness", fetch_and_validate, ttl_seconds=10)

    def option_expiries(self, symbol):
        """Broker-listed expiries from the Oracle Dhan read-only route."""
        if symbol not in DHAN_VERIFIED_SYMBOLS:
            raise FeedError("Verified Dhan option underlying mapping unavailable")
        result = self._call("/dhan/option-expiries", {"symbol": symbol})
        dates = result.get("expiries")
        from datetime import date
        if (result.get("source") != "dhan" or result.get("symbol") != symbol
                or not isinstance(dates, list) or not dates
                or any(not isinstance(d, str) or len(d) != 10 for d in dates)):
            raise FeedError("Invalid Dhan option expiry list")
        try:
            parsed = [date.fromisoformat(d) for d in dates]
        except ValueError:
            raise FeedError("Invalid Dhan option expiry date") from None
        if parsed != sorted(set(parsed)):
            raise FeedError("Unsorted or duplicate Dhan expiries")
        return dates

    def option_chain_metrics(self, symbol, expiry):
        """Unverified OI metrics only; never a live trading signal."""
        from datetime import date
        import math
        if symbol not in DHAN_VERIFIED_SYMBOLS:
            raise FeedError("Verified Dhan option underlying mapping unavailable")
        try:
            if date.fromisoformat(expiry).isoformat() != expiry:
                raise ValueError("noncanonical date")
        except (TypeError, ValueError):
            raise FeedError("Invalid option expiry date") from None
        result = self._call("/dhan/option-chain", {"symbol": symbol, "expiry": expiry})
        pcr, pain = result.get("pcr"), result.get("max_pain")
        if (result.get("source") != "dhan" or result.get("symbol") != symbol
                or result.get("expiry") != expiry
                or result.get("freshness") != "unverified"
                or result.get("signal_eligible") is not False
                or isinstance(pcr, bool) or not isinstance(pcr, (int, float))
                or not math.isfinite(pcr) or pcr < 0
                or isinstance(pain, bool) or not isinstance(pain, (int, float))
                or not math.isfinite(pain) or pain <= 0):
            raise FeedError("Invalid or unverified Dhan option metrics")
        window = result.get("atm_window")
        window_status = result.get("atm_window_status")
        if window_status is not None:
            if window_status not in ("available", "underlying_spot_unavailable", "listed_window_unavailable"):
                raise FeedError("Invalid Dhan ATM window diagnostic status")
            if (window_status == "available") != (window is not None):
                raise FeedError("Inconsistent Dhan ATM window diagnostic status")
        if window is not None:
            rows = window.get("rows") if isinstance(window, dict) else None
            if (not isinstance(window, dict) or window.get("source") != "dhan"
                    or window.get("freshness") != "unverified"
                    or window.get("signal_eligible") is not False
                    or not isinstance(rows, (list, tuple)) or not 7 <= len(rows) <= 21 or len(rows) % 2 == 0):
                raise FeedError("Invalid Dhan option strike display window")
            strikes = []
            for row in rows:
                strike = row.get("strike") if isinstance(row, dict) else None
                if (type(strike) not in (int, float) or not math.isfinite(strike) or strike <= 0):
                    raise FeedError("Invalid Dhan option listed strike")
                strikes.append(strike)
                for side in ("ce", "pe"):
                    leg = row.get(side)
                    oi = leg.get("oi") if isinstance(leg, dict) else None
                    if type(oi) not in (int, float) or not math.isfinite(oi) or oi < 0:
                        raise FeedError("Invalid Dhan option leg OI")
                    for field in ("volume", "last_price", "previous_oi"):
                        value = leg.get(field)
                        if value is not None and (type(value) not in (int, float)
                                                  or not math.isfinite(value) or value < 0):
                            raise FeedError("Invalid Dhan option leg " + field)
            if strikes != sorted(set(strikes)) or window.get("atm") != strikes[len(strikes) // 2]:
                raise FeedError("Unsorted or mismatched Dhan ATM strike window")
        return result

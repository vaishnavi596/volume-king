"""Clone-only B2: fail-closed, key-authenticated Oracle gateway connection probe.

This is a NEW clone V2 endpoint contract, not an alias of legacy /dhan routes
or any previous V2 pilot. No Dhan token or trading order is handled by phone.
The server must independently implement and authorize /clone-v2/status before
the clone may claim it is connected. No fallback to original V1 server paths.
"""
from __future__ import annotations
import time

import json
import math
import urllib.error
from urllib.error import HTTPError, URLError
from urllib.request import Request

from server_feed import FeedError, server_origin, checked_pairing_key, direct_https_opener
from collections import deque
PU_LOG = deque(maxlen=80)   # B595: (time, paper path, error kind) of each PAPER_UNAVAILABLE
def net_reason(exc):
    """B636 (owner 20 Dec): a short cause for a failed phone->server call - TIMEOUT / REFUSED / DNS / RESET / SSL / NO_NET or the error name."""
    import socket,ssl
    r=getattr(exc,"reason",exc)
    if isinstance(r,str):
        low=r.lower()
        return "TIMEOUT" if "timed out" in low else ("DNS" if "name" in low and "resolv" in low else r[:12].upper().replace(" ","_"))
    if isinstance(r,(socket.timeout,TimeoutError)):return "TIMEOUT"
    if isinstance(r,socket.gaierror):return "DNS"
    if isinstance(r,ConnectionRefusedError):return "REFUSED"
    if isinstance(r,(ConnectionResetError,ConnectionAbortedError,BrokenPipeError)):return "RESET"
    if isinstance(r,ssl.SSLError):return "SSL"
    if isinstance(r,OSError) and getattr(r,"errno",None) in (101,113,65,51):return "NO_NET"
    return type(r).__name__[:12]

STATUS_PATH = "/clone-v2/status"
EXPECTED_PROTOCOL = "botking-clone-v2"
MAX_STATUS_BYTES = 2048


class CloneV2Gateway:
    """One validated read-only handshake; key stays in memory, not preferences."""

    def __init__(self, *, opener=None):
        self._opener = opener
        self._origin = ""
        self._key = ""

    @property
    def connected(self):
        return bool(self._origin and self._key)

    def disconnect(self):
        self._origin = ""
        self._key = ""



    def renewal_health(self):
        """Authenticated metadata-only read; old deployments remain unverified."""
        if not self.connected:
            return {"state":"UNVERIFIED","reason":"DISCONNECTED"}
        origin,key=self._origin,self._key
        url=origin+"/clone-v2/renewal-health"
        request=Request(url,method="GET",headers={"X-BotKing-Key":key,
            "Accept":"application/json","Cache-Control":"no-store"})
        try:
            with (self._opener or direct_https_opener()).open(request,timeout=8) as response:
                if (response.status!=200 or response.geturl()!=url
                        or response.headers.get_content_type()!="application/json"):
                    raise ValueError("Untrusted renewal response")
                raw=response.read(2049)
                if len(raw)>2048:raise ValueError("Oversized renewal response")
                data=json.loads(raw.decode("utf-8"))
            if (self._origin,self._key)!=(origin,key):
                raise ValueError("Connection changed")
            if (not isinstance(data,dict) or set(data)!={"protocol","state","metadata_verified",
                    "renewal_observed","timer_verified","provider_requests","orders_sent"}
                    or data["protocol"]!="clone-renewal-health-v1"
                    or data["state"] not in ("UNVERIFIED","VALID","RENEWAL_DUE","EXPIRED")
                    or data["metadata_verified"] is not (data["state"]!="UNVERIFIED")
                    or data["renewal_observed"] is not False or data["timer_verified"] is not False
                    or type(data["provider_requests"]) is not int or data["provider_requests"]!=0
                    or type(data["orders_sent"]) is not int or data["orders_sent"]!=0):
                raise ValueError("Invalid renewal contract")
            if data["state"]=="UNVERIFIED":
                return dict(data,reason="SERVER_METADATA_UNVERIFIED")
            return data
        except HTTPError as exc:
            reason={401:"RENEWAL_ROUTE_AUTH_REJECTED",403:"RENEWAL_ROUTE_AUTH_REJECTED",404:"RENEWAL_ROUTE_NOT_DEPLOYED",405:"RENEWAL_ROUTE_NOT_DEPLOYED",502:"RENEWAL_GATEWAY_UNAVAILABLE",503:"RENEWAL_GATEWAY_UNAVAILABLE",504:"RENEWAL_GATEWAY_UNAVAILABLE"}.get(exc.code,"RENEWAL_ROUTE_HTTP_ERROR")
            return {"state":"UNVERIFIED","reason":reason}
        except (OSError,URLError,ValueError,UnicodeError,RecursionError):
            return {"state":"UNVERIFIED","reason":"ROUTE_OR_METADATA_UNAVAILABLE"}

    def paper_heartbeat(self):
        """B244: read-only server paper-engine heartbeat (no orders, no Dhan call)."""
        if not self.connected:
            return {"reachable":False,"reason":"DISCONNECTED"}
        origin,key=self._origin,self._key
        url=origin+"/clone-v2/paper/heartbeat"
        request=Request(url,method="GET",headers={"X-BotKing-Key":key,
            "Accept":"application/json","Cache-Control":"no-store"})
        try:
            with (self._opener or direct_https_opener()).open(request,timeout=8) as response:
                if (response.status!=200 or response.geturl()!=url
                        or response.headers.get_content_type()!="application/json"):
                    raise ValueError("Untrusted heartbeat response")
                raw=response.read(4097)
                if len(raw)>4096:raise ValueError("Oversized heartbeat")
                data=json.loads(raw.decode("utf-8"))
            if (not isinstance(data,dict) or data.get("mode")!="PAPER"
                    or data.get("live_orders_enabled") is not False):
                raise ValueError("Invalid heartbeat contract")
            keep=("mode","features","uptime_seconds","last_eval_age_seconds","open_count","closed_count","open_symbols","last_error")   # B310: "features" was dropped here, so the waiting-order guard never saw limit_entry
            return dict({k:data.get(k) for k in keep},reachable=True,live_orders_enabled=False)
        except HTTPError as exc:
            return {"reachable":False,"reason":"HEARTBEAT_ROUTE_HTTP_"+str(exc.code)}
        except (OSError,URLError,ValueError,UnicodeError,RecursionError):
            return {"reachable":False,"reason":"HEARTBEAT_UNAVAILABLE"}

    _READ_ONLY_EXTRA=("snapshot/momentum","snapshot/rules","snapshot/oi-lock","snapshot/shadow","snapshot/digest","snapshot/scanner","snapshot/move-history","snapshot/chains","advice","suggest","option-entry","book","report","events","server-report","server-action/result","review")
    _ACTIONS=("status","update_now","restart_runner","restart_gateway","restart_all","log_runner","log_gateway","log_updater","replay_now")

    def _paper_call(self, method, path, body=None, params=None, limit=65536, timeout=10):
        """B244/B245/B278: read/write the server PAPER engine only; never an order route."""
        if not self.connected:
            return {"ok":False,"reason":"DISCONNECTED"}
        if path not in ("state","open","close","edit","carry","open-option","preview-option","signals/latest","signals/journal","snapshot/boxes","snapshot/quotes","server-action","settings","snapshot/filter18","app/heartbeat","app/prefs","cards","study","auto/config","auto/status","auto/take","auto/hold","rules/hold","morning/skip","crypto/state","crypto/settings","crypto/cmd","crypto/settings-patch","delta-demo/state","delta-demo/settings","delta-demo/cmd","delta-demo/keys","delta-demo/keys-remove","delta-rules/state","delta-rules/cmd")+self._READ_ONLY_EXTRA:   # B623: crypto paper segment; B677: Delta TESTNET demo; B693: Delta rules
            raise ValueError("Unsupported paper path")
        if path in self._READ_ONLY_EXTRA and method!="GET":
            raise ValueError("Read-only server path")
        origin,key=self._origin,self._key
        if path in ("server-report","server-action","app/prefs","server-action/result","app/heartbeat"):   # B332: the heartbeat route lives at /clone-v2/app/heartbeat (not under /paper/): every slip was a 404
            url=origin+"/clone-v2/"+path
        elif path.startswith(("crypto/","delta-demo/","delta-rules/","rules/")):   # B623: /clone-v2/crypto/...; B677: /clone-v2/delta-demo/...; B693: /clone-v2/delta-rules/...
            url=origin+"/clone-v2/"+path
        else:
            url=origin+"/clone-v2/"+(path if path.startswith(("signals/","snapshot/","auto/","morning/")) else "paper/"+path)
        if params:
            from urllib.parse import urlencode
            url=url+"?"+urlencode({str(k):str(v) for k,v in params.items() if v is not None})
        data=None if body is None else json.dumps(body).encode("utf-8")
        headers={"X-BotKing-Key":key,"Accept":"application/json","Cache-Control":"no-store"}
        if data is not None:headers["Content-Type"]="application/json"
        request=Request(url,data=data,method=method,headers=headers)
        try:
            with (self._opener or direct_https_opener()).open(request,timeout=timeout) as response:
                if (response.status!=200 or response.geturl()!=url
                        or response.headers.get_content_type()!="application/json"):
                    raise ValueError("Untrusted paper response")
                raw=response.read(limit+1)
                if len(raw)>limit:raise ValueError("Oversized paper response")
                out=json.loads(raw.decode("utf-8"))
            if not isinstance(out,dict) or out.get("live_orders_enabled") is not False:
                raise ValueError("Invalid paper contract")
            if path.startswith(("delta-demo/","delta-rules/")) and out.get("ok") is False:
                return dict(out)   # B694: the server's own "no" (rules not running, a key kept for an open trade) stays a no on the phone
            return dict(out,ok=True)
        except HTTPError as exc:
            detail=""
            try:detail=json.loads(exc.read(2048).decode("utf-8")).get("detail","")
            except Exception:pass
            return {"ok":False,"reason":"HTTP_"+str(exc.code),"detail":str(detail)[:120]}
        except (OSError,URLError,ValueError,UnicodeError,RecursionError) as exc:
            try:   # B595 (owner 16 Dec): the coded report's PU line - when and on which call the phone could not reach the paper engine
                PU_LOG.append((time.time(),str(path)[:20],net_reason(exc)))   # B636: the real cause, not just "URLError"
            except Exception:pass
            return {"ok":False,"reason":"PAPER_UNAVAILABLE"}

    # ---- B256: device control (master) and enrolment (clone) ----
    def _device_call(self, method, path, body=None, *, origin=None, key=None):
        """Allowlisted device-registry routes only. Returns {"ok":..} and never raises."""
        if path not in ("whoami","devices","devices/code","devices/set","devices/redeem","pin/set","pin/login","pin/sessions","pin/revoke"):
            raise ValueError("Unsupported device path")
        origin=origin or self._origin
        key=self._key if key is None else key
        if not origin or (path not in ("devices/redeem","pin/login") and not key):
            return {"ok":False,"reason":"DISCONNECTED"}
        url=origin+"/clone-v2/"+path
        data=None if body is None else json.dumps(body).encode("utf-8")
        headers={"Accept":"application/json","Cache-Control":"no-store"}
        if path not in ("devices/redeem","pin/login"):headers["X-BotKing-Key"]=key
        if data is not None:headers["Content-Type"]="application/json"
        try:
            with (self._opener or direct_https_opener()).open(Request(url,data=data,method=method,headers=headers),timeout=10) as response:
                if (response.status!=200 or response.geturl()!=url
                        or response.headers.get_content_type()!="application/json"):
                    raise ValueError("Untrusted device response")
                raw=response.read(16385)
                if len(raw)>16384:raise ValueError("Oversized device response")
                out=json.loads(raw.decode("utf-8"))
            return dict(out,ok=True) if isinstance(out,dict) else {"ok":False,"reason":"BAD_SHAPE"}
        except HTTPError as exc:
            detail=""
            try:detail=json.loads(exc.read(512).decode("utf-8")).get("detail","")
            except Exception:pass
            return {"ok":False,"reason":"HTTP_"+str(exc.code),"detail":str(detail)[:120]}
        except (OSError,URLError,ValueError,UnicodeError,RecursionError):
            return {"ok":False,"reason":"DEVICE_UNAVAILABLE"}

    def whoami(self):
        return self._device_call("GET","whoami")

    def device_list(self):
        return self._device_call("GET","devices")

    def device_new_code(self, name):
        return self._device_call("POST","devices/code",{"name":str(name)[:24]})

    def device_set(self, device_id, enabled=None, delete=False):
        body={"id":str(device_id)}
        if delete:body["delete"]=True
        elif enabled is not None:body["enabled"]=bool(enabled)
        return self._device_call("POST","devices/set",body)

    def redeem_device_code(self, endpoint, code):
        """Clone first login: one-time code -> this phone's own device key (never the master key)."""
        origin=server_origin(endpoint)
        return self._device_call("POST","devices/redeem",{"code":str(code).strip().upper()[:16]},origin=origin,key="-")

    def pin_sessions(self):
        """B298 (master): phones signed in with mobile + PIN."""
        return self._device_call("GET","pin/sessions")

    def pin_revoke(self, session_id):
        return self._device_call("POST","pin/revoke",{"id":str(session_id)})

    def pin_login(self, endpoint, mobile, pin, name="Phone"):
        """B290: mobile + 6-digit PIN -> a revocable session key (master role). The server never returns the SSK."""
        origin=server_origin(endpoint)
        return self._device_call("POST","pin/login",{"mobile":str(mobile).strip()[:20],"pin":str(pin).strip()[:12],"name":str(name)[:24]},origin=origin,key="-")

    def pin_set(self, endpoint, ssk, mobile, pin):
        """B290: MASTER only. First time: SSK + mobile + new PIN (setting again resets the PIN)."""
        origin=server_origin(endpoint)
        return self._device_call("POST","pin/set",{"mobile":str(mobile).strip()[:20],"pin":str(pin).strip()[:12]},origin=origin,key=ssk)

    def server_signals(self):
        """B246: what the server saw while the phone was away (read-only files)."""
        latest=self._paper_call("GET","signals/latest")
        journal=self._paper_call("GET","signals/journal")
        return {"latest":latest if latest.get("ok") else None,
                "events":journal.get("events",[]) if journal.get("ok") else [],
                "ok":bool(latest.get("ok") or journal.get("ok"))}

    def server_boxes(self):
        """B265: the server box table (T/C/M/F/N/O for 3 indices + 51 shares) in one read-only call."""
        out=self._paper_call("GET","snapshot/boxes")
        rows=out.get("rows") if out.get("ok") else None
        return out if isinstance(rows,dict) and rows else None

    def server_oi_lock(self):
        """B295: today's OI lock (9:15/9:20/9:25) for 54 names; display only, never a vote."""
        out=self._paper_call("GET","snapshot/oi-lock",limit=262144)
        return out if out.get("ok") and isinstance(out.get("day"),dict) else None

    def server_shadow(self):
        """B512: today's shadow-measurement lines (display only, never a vote)."""
        out=self._paper_call("GET","snapshot/shadow",limit=65536)
        return out if out.get("ok") and isinstance(out.get("lines"),list) else None

    def server_momentum(self):
        """Momentum shares card (paper only, read only): one small answer per evening; a server without it answers NOT_INSTALLED / 404."""
        out=self._paper_call("GET","snapshot/momentum",limit=65536)
        if out.get("reason")=="HTTP_404":return {"reason":"NOT_INSTALLED"}
        return out if isinstance(out.get("rows"),list) or out.get("reason") in ("NOT_STARTED","NOT_INSTALLED") else None

    def server_rules(self):
        """B725: every rule whole and the record-only lines; asked only when the owner opens that list on Home."""
        return self._paper_call("GET","snapshot/rules",limit=131072,timeout=20)

    def server_digest(self):
        """B553: the compact coded digest (BK1 ... line + the day's half-hourly lines); never a key or token."""
        out=self._paper_call("GET","snapshot/digest",limit=65536,timeout=15)
        return out if out.get("ok") and (out.get("line") or out.get("day")) else out

    def app_heartbeat(self, payload):
        """B300: tiny status slip for the server report (no keys, PINs or URLs)."""
        return self._paper_call("POST","app/heartbeat",body=dict(payload))

    def app_prefs_get(self):
        """B550: the phone settings the server keeps for a clean install (never keys or PINs)."""
        out=self._paper_call("GET","app/prefs")
        return out if out.get("ok") and isinstance(out.get("prefs"),dict) else None

    def app_prefs_save(self, prefs):
        return self._paper_call("POST","app/prefs",body={"prefs":dict(prefs or {})},timeout=15)

    def crypto_state(self, track=None):
        """B623: crypto segment state (Delta public data, paper ladders) - read only. B636: track= trims to the track on screen."""
        return self._paper_call("GET","crypto/state",params={"track":str(track)[:20]} if track else None,limit=262144,timeout=12)

    def crypto_settings_save(self, settings):
        return self._paper_call("POST","crypto/settings",body={"settings":dict(settings or {})},timeout=15)

    def crypto_cmd(self, action):
        """B623: start / stop / close_all / reset of the PAPER crypto bot only (never an order)."""
        return self._paper_call("POST","crypto/cmd",body={"action":str(action)},timeout=15)

    def crypto_pol_cmd(self, coin, side, what):
        """B704: hold / end_hold / cut / resume on one side of the new hedge rule (PAPER only)."""
        return self._paper_call("POST","crypto/cmd",body={"action":"pol","coin":str(coin),"side":str(side),"what":str(what)},timeout=15)

    def crypto_wk_cmd(self, coin, side, what):
        """B708: open / cut in the weekend tool (PAPER only, its own book)."""
        return self._paper_call("POST","crypto/cmd",body={"action":"wk","coin":str(coin),"side":str(side),"what":str(what)},timeout=15)

    def crypto_settings_patch(self, path, value):
        """B704: one changed setting; the server merges it into what it has (two quick saves no longer wipe each other)."""
        return self._paper_call("POST","crypto/settings-patch",body={"path":str(path),"value":value},timeout=15)

    def demo_state(self):
        """B677: the Delta TESTNET demo (SOL hedge, play money) - read only."""
        return self._paper_call("GET","delta-demo/state",limit=131072,timeout=12)

    def demo_settings_save(self, settings):
        return self._paper_call("POST","delta-demo/settings",body={"settings":dict(settings or {})},timeout=15)

    def demo_cmd(self, action):
        """B677: Demo on/off, close a side, close all, manual/auto - testnet only, the owner's own press."""
        return self._paper_call("POST","delta-demo/cmd",body={"action":str(action)},timeout=15)

    def demo_keys(self, side, key, secret):
        """B677: send one testnet sub-account key once over the HTTPS link (origin checked https, TLS verified, no proxy, no redirect).
        Nothing is kept on the phone; the server never sends it back."""
        if not str(self._origin).startswith("https://"):
            return {"ok":False,"reason":"NOT_HTTPS"}
        return self._paper_call("POST","delta-demo/keys",body={"side":str(side),"key":str(key),"secret":str(secret)},timeout=15)

    def rules_state(self):
        """B693: the Demo rules (ETH 3 + 2 hedge, BTC 4-hour trend, gold 2x line, record table) - read only."""
        return self._paper_call("GET","delta-rules/state",limit=131072,timeout=12)

    def rules_cmd(self, action):
        """B693: one rule's switch or close - testnet only, the owner's own press."""
        return self._paper_call("POST","delta-rules/cmd",body={"action":str(action)},timeout=15)

    def demo_keys_remove(self, side):
        """B685: remove one side's saved Demo key from the server (refused there while that side has a trade or order)."""
        return self._paper_call("POST","delta-demo/keys-remove",body={"action":str(side)},timeout=15)

    def server_filter18(self):
        """B299: today's 9:20 18-filter lock (3 indices); display only, never a vote."""
        out=self._paper_call("GET","snapshot/filter18",limit=131072)
        return out if out.get("ok") and isinstance(out.get("day"),dict) else None

    def server_quotes(self):
        """B265: all 54 server prices (refreshed about every 3 s in regular hours); display fallback only."""
        out=self._paper_call("GET","snapshot/quotes")
        rows=out.get("rows") if out.get("ok") else None
        return out if isinstance(rows,dict) and rows else None

    # ---- B278: everything the phone needs from the server, read-only ----
    def server_scanner(self):
        """Scanner table (17 filters, 1m/5m/15m) + Super Five with durability."""
        out=self._paper_call("GET","snapshot/scanner",limit=262144)
        return out if out.get("ok") and isinstance(out.get("rows"),dict) and out["rows"] else None

    def server_movehist(self):
        """B492: nightly move history per share (watchlist card)."""
        out=self._paper_call("GET","snapshot/move-history",limit=1048576)
        return out if out.get("ok") and isinstance(out.get("rows"),dict) and out["rows"] else None

    def server_chains(self, symbol=None):
        out=self._paper_call("GET","snapshot/chains",params={"symbol":symbol} if symbol else None,limit=262144)
        return out if out.get("ok") and isinstance(out.get("rows"),dict) and out["rows"] else None

    def server_quotes_since(self, since):
        """Only the prices that changed after `since` (the server's own change time)."""
        out=self._paper_call("GET","snapshot/quotes",params={"since":since})
        return out if out.get("ok") and isinstance(out.get("rows"),dict) else None

    def paper_advice(self):
        out=self._paper_call("GET","advice",limit=262144)
        return out if out.get("ok") and isinstance(out.get("items"),list) else None

    def paper_suggest(self, symbol, side):
        return self._paper_call("GET","suggest",params={"symbol":symbol,"side":side})

    def paper_option_entry(self, underlying, expiry, strike, side, premium=None):
        return self._paper_call("GET","option-entry",params={"underlying":underlying,"expiry":expiry,"strike":strike,"side":side,"premium":premium})

    def paper_settings(self, daily_loss=None, square_off=None):
        """B298: read (no args) or save the paper-only daily loss limit and 15:15 square-off."""
        if daily_loss is None or square_off is None:
            return self._paper_call("GET","settings")
        return self._paper_call("POST","settings",body={"daily_loss":float(daily_loss),"square_off":bool(square_off)})

    def auto_config(self, config=None):
        """B318: read (no args) or save the PAPER auto-bot rules (server side; paper only, never a live order)."""
        if config is None:
            return self._paper_call("GET","auto/config")
        return self._paper_call("POST","auto/config",body=config)

    def auto_take(self, name, mode=None):
        """B346: one tap on the pick board - the server bot opens that row's PAPER trade with its own lots / stop / target and manages the exit."""
        return self._paper_call("POST","auto/take",body=({"name":str(name),"mode":mode} if mode in ("now","wait") else {"name":str(name)}))

    def auto_hold(self, on):
        """B710: stop the bot's new PAPER trades for today, or let it take them again."""
        return self._paper_call("POST","auto/hold",body={"on":bool(on)})

    def rules_hold(self, on):
        """B726: Home's one button: no new PAPER trade of any rule, or let them trade again."""
        return self._paper_call("POST","rules/hold",body={"on":bool(on)})

    def morning_skip(self, name, on=True):
        """B667: take one name off (or back on) the ready list of the coming morning."""
        return self._paper_call("POST","morning/skip",body={"name":str(name),"on":bool(on)},limit=262144)

    def auto_status(self):
        """B318: today's auto-bot trades, per-name reason it is waiting, and its short log."""
        return self._paper_call("GET","auto/status")

    def paper_cards(self):
        """B304: server-built dashboard blocks (display only)."""
        return self._paper_call("GET","cards",limit=262144)

    def paper_study(self):
        """B305: nightly move study (swing sizes) for the ticket hints (read-only)."""
        return self._paper_call("GET","study",limit=262144)

    def paper_book(self, day=None):
        return self._paper_call("GET","book",params={"day":day} if day else None,limit=262144)

    def paper_report(self, period="day", days=5, mode=None):
        return self._paper_call("GET","report",params={"period":period,"days":days,"mode":mode})

    def server_review(self, id=None):
        return self._paper_call("GET","review",params={"id":id,"limit":20})

    def paper_events(self, since=0):
        return self._paper_call("GET","events",params={"since":since})

    def server_candles(self):
        """B279: ALL names' recent 1m candles in one gzip call (read-only). Returns the decoded dict or None."""
        if not self.connected:
            return None
        import v3_server_candles
        url=self._origin+"/clone-v2/snapshot/candles"
        headers={"X-BotKing-Key":self._key,"Accept":"application/json","Cache-Control":"no-store"}
        try:
            with (self._opener or direct_https_opener()).open(Request(url,method="GET",headers=headers),timeout=20) as response:
                if response.status!=200 or response.geturl()!=url:
                    return None
                raw=response.read(v3_server_candles.MAX_COMPRESSED+1)
        except (OSError,URLError,ValueError,UnicodeError):
            return None
        return v3_server_candles.decode(raw)

    def server_action(self, action):
        """B279: ask the server to run ONE whitelisted action (master key only; the server refuses a clone key)."""
        if action not in self._ACTIONS:
            raise ValueError("Unsupported server action")
        return self._paper_call("POST","server-action",{"action":action})

    def server_action_result(self):
        return self._paper_call("GET","server-action/result")

    def server_report(self, kind="health"):
        """Plain-text server report for the copy button (never contains a key or token)."""
        res=None
        for _ in range(8):   # B495: the server builds the report in the background and answers "pending" until it is ready (a 504 in market hours before)
            _pr={"kind":kind} if kind=="checks" else {"kind":kind,"fresh":1}   # B603: the Doctor's "checks" may get a 10-min-old build; a button press is fresh
            res=self._paper_call("GET","server-report",params=_pr,limit=262144,timeout=30)
            if not (isinstance(res,dict) and res.get("pending")):
                return res
            time.sleep(2)
        return {"ok":False,"reason":"REPORT_STILL_BUILDING - एक मिनट बाद फिर दबाएँ"}

    def paper_open_option(self, underlying, expiry, strike, side, lots, stop, target, levels=None, target_avg=None, stop_avg=None, limit=None, partial_pct=None):
        """B249: server paper BUY of one option contract; the server uses its OWN live premium as entry."""
        body={"underlying":str(underlying),"expiry":str(expiry),"strike":float(strike),"side":str(side),
              "lots":int(lots),"stop":float(stop),"target":float(target),
              "levels":[{"price":float(x["price"]),"lots":int(x["lots"])} for x in (levels or [])]}
        if target_avg is not None:body["target_avg"]=float(target_avg)
        if stop_avg is not None:body["stop_avg"]=float(stop_avg)
        if limit is not None:body["limit"]=float(limit)   # B303: waiting entry premium
        if partial_pct is not None:body["partial_pct"]=float(partial_pct)   # B304: partial profit booking
        return self._paper_call("POST","open-option",body)

    def paper_preview_option(self, underlying, expiry, strike, side, lots, entry, stop, target, levels=None, target_avg=None, stop_avg=None):
        """B250: rupee view computed by the server's own engine maths (no quote, no order)."""
        body={"underlying":str(underlying),"expiry":str(expiry),"strike":float(strike),"side":str(side),
              "lots":int(lots),"entry":float(entry),"stop":float(stop),"target":float(target),
              "levels":[{"price":float(x["price"]),"lots":int(x["lots"])} for x in (levels or [])]}
        if target_avg is not None:body["target_avg"]=float(target_avg)
        if stop_avg is not None:body["stop_avg"]=float(stop_avg)
        return self._paper_call("POST","preview-option",body)

    def paper_state(self):
        return self._paper_call("GET","state",limit=524288)   # B515: the last-100-positions payload outgrew the 64 KB default -> 'Oversized paper response' -> PAPER_UNAVAILABLE and a false 'engine not reachable' alarm

    def paper_open(self, symbol, side, qty, entry, stop, target):
        return self._paper_call("POST","open",{"symbol":symbol,"side":side,"qty":int(qty),
            "entry":float(entry),"stop":float(stop),"target":float(target)})

    def paper_edit(self, pos_id, **fields):
        """B255: edit protection levels of an OPEN paper position (never the trade itself)."""
        body={"id":str(pos_id)}
        for k in ("stop","target","stop_if_averaged","target_if_averaged"):
            if fields.get(k) is not None:body[k]=float(fields[k])
        if fields.get("clear"):body["clear"]=[str(c) for c in fields["clear"]]
        return self._paper_call("POST","edit",body)

    def paper_carry(self, pos_id, carry):
        """B397: True = this trade stays overnight, False = cut at 15:15, None = follow the server's global setting."""
        return self._paper_call("POST","carry",{"id":str(pos_id),"carry":(None if carry is None else bool(carry))})

    def paper_guard(self, pos_id, guard):
        """B402: per-trade switch of the money guard on a hand-placed trade (False = no warnings / no automatic exit for this trade)."""
        return self._paper_call("POST","carry",{"id":str(pos_id),"set_guard":True,"guard":(None if guard is None else bool(guard))})

    def paper_close(self, pos_id, price=None):
        body={"id":str(pos_id)}
        if price is not None:body["price"]=float(price)
        return self._paper_call("POST","close",body)

    def start_dhan_browser_login(self, endpoint, access_key):
        """Request Clone-only browser consent; return trusted official Dhan URL."""
        from urllib.parse import urlsplit, parse_qs
        origin = server_origin(endpoint)
        key = checked_pairing_key(access_key)
        url = origin + "/clone-v2/dhan/start"
        request = Request(url, data=b"", method="POST",
                          headers={"X-BotKing-Key": key,
                                   "Accept": "application/json",
                                   "Cache-Control": "no-store"})
        try:
            with (self._opener or direct_https_opener()).open(request, timeout=16) as response:
                if (response.status != 200 or response.geturl() != url or
                        response.headers.get_content_type() != "application/json"):
                    raise FeedError("Clone Dhan consent response not trusted")
                raw = response.read(8193)
                if len(raw) > 8192:
                    raise FeedError("Clone Dhan consent response too large")
                result = json.loads(raw.decode("utf-8"))
        except HTTPError as exc:
            if exc.code in (401, 403):
                raise FeedError("Clone SSK access denied; check server key") from None
            if exc.code == 409:
                raise FeedError("Clone Dhan browser login already pending") from None
            if exc.code == 429:
                raise FeedError("Clone Dhan consent cooldown; retry later") from None
            if exc.code == 503:
                raise FeedError("Clone Dhan browser login not configured on Oracle") from None
            raise FeedError("Clone Dhan browser login HTTP " + str(exc.code)) from None
        except (OSError, URLError, TimeoutError, ValueError, UnicodeError):
            raise FeedError("Clone Dhan browser authorization unavailable") from None
        if not isinstance(result, dict) or result.get("live_orders_enabled") is not False:
            raise FeedError("Clone Dhan browser response invalid")
        link = result.get("login_url")
        if not isinstance(link, str) or len(link) > 1000:
            raise FeedError("Clone Dhan login link invalid")
        parsed = urlsplit(link)
        params = parse_qs(parsed.query)
        if (parsed.scheme != "https" or parsed.hostname != "auth.dhan.co" or
                parsed.path != "/login/consentApp-login" or parsed.username or
                parsed.password or parsed.port or parsed.fragment or
                set(params) != {"consentAppId"} or len(params["consentAppId"]) != 1):
            raise FeedError("Clone Dhan login link not trusted")
        return link

    def post_market(self, route, selection):
        if not self.connected:
            raise FeedError("Clone SSK connection required")
        if route not in ("candles", "verify", "options/expiries", "options/chain",
                         "futures/context"):
            raise FeedError("Unsupported Clone Dhan read-only route")
        url = self._origin + "/clone-v2/market/" + route
        req = Request(url, data=json.dumps(selection, allow_nan=False).encode("utf-8"),
                      headers={"X-BotKing-Key": self._key,
                               "Content-Type": "application/json",
                               "Accept": "application/json",
                               "Cache-Control": "no-store"}, method="POST")
        try:
            with (self._opener or direct_https_opener()).open(req, timeout=25) as resp:
                if (resp.status != 200 or resp.geturl() != url or
                        resp.headers.get_content_type() != "application/json"):
                    raise FeedError("Clone market route response untrusted")
                content = resp.read(2000001)
                if len(content) > 2000000:
                    raise FeedError("Clone market response too large")
                output = json.loads(content.decode("utf-8"))
        except HTTPError as exc:
            if exc.code in (401, 403):
                self.disconnect()
                raise FeedError("Clone SSK authorization expired (HTTP " + str(exc.code) + ")") from None
            if exc.code == 424:
                raise FeedError("Clone Dhan authorization required (HTTP 424)") from None
            if exc.code == 429:
                raise FeedError("Clone Dhan rate limit; retry later (HTTP 429)") from None
            if exc.code in (502, 503, 504):
                raise FeedError("Clone Dhan upstream or gateway unavailable (HTTP " + str(exc.code) + ")") from None
            raise FeedError("Clone market " + route + " HTTP " + str(exc.code)) from None
        except (TimeoutError,):
            raise FeedError("Clone Dhan " + route + " transport timeout") from None
        except (ValueError, UnicodeError):
            raise FeedError("Clone Dhan " + route + " invalid response encoding or JSON") from None
        except (OSError, URLError):
            raise FeedError("Clone Dhan " + route + " transport unavailable") from None
        if (not isinstance(output, dict) or output.get("live_orders_enabled") is not False):
            raise FeedError("Unsafe Clone Dhan response")
        return output

    def market_quotes(self, symbols):
        """Phone→Clone→Dhan read-only request; never accepts fake broker quotes."""
        if not self.connected:
            raise FeedError("Clone SSK connection required")
        if (not isinstance(symbols, list) or not 1 <= len(symbols) <= 73
                or any(not isinstance(s, str) or not s or len(s) > 32 for s in symbols)
                or len(set(symbols)) != len(symbols)):
            raise FeedError("Invalid Clone market symbol selection")
        url = self._origin + "/clone-v2/market/quotes"
        req = Request(url, data=json.dumps({"symbols": symbols}).encode("utf-8"),
                      headers={"X-BotKing-Key": self._key,
                               "Accept": "application/json",
                               "Content-Type": "application/json",
                               "Cache-Control": "no-store"}, method="POST")
        try:
            with (self._opener or direct_https_opener()).open(req, timeout=20) as response:
                if response.status != 200 or response.geturl() != url:
                    raise FeedError("Clone market response not trusted")
                if response.headers.get_content_type() != "application/json":
                    raise FeedError("Clone market response type invalid")
                raw = response.read(1000001)
                if len(raw) > 1000000:
                    raise FeedError("Clone market response too large")
                payload = json.loads(raw.decode("utf-8"))
        except HTTPError as exc:
            if exc.code in (401, 403):
                self.disconnect()
                raise FeedError("Clone market session rejected; reconnect") from None
            if exc.code == 424:
                raise FeedError("Dhan authorization required. Use Authorize Dhan in Browser (Clone), then SSK Connect") from None
            if exc.code == 429:
                # Accept only a tiny, fixed enum supplied by our Clone gateway.
                # Never surface arbitrary upstream bodies or untrusted headers.
                headers=getattr(exc,"headers",None)
                stage=headers.get("X-BotKing-429-Stage","") if headers is not None else ""
                if stage=="GATEWAY_PACING":
                    raise FeedError("Clone Dhan quote lane paced; retry later") from None
                if stage in ("PROVIDER_QUOTA","PROVIDER_COOLDOWN"):
                    raise FeedError("Clone Dhan provider rate limit; retry later") from None
                raise FeedError("Clone Dhan quote rate limit; retry later") from None
            if exc.code in (502, 503, 504):
                # A proxy-generated 502 may not have reached FastAPI at all.
                # Only our own fixed gateway stage header can distinguish it.
                stage=(exc.headers.get("X-BotKing-Quote-Failure-Stage", "")
                       if getattr(exc, "headers", None) is not None else "")
                state=(exc.headers.get("X-BotKing-Quote-Response-State", "")
                       if getattr(exc, "headers", None) is not None else "")
                if stage=="RESPONSE" and state=="EMPTY_SEGMENTS":
                    raise FeedError("Clone Dhan quote provider data empty; retry later") from None
                if stage in ("PROVIDER", "RESPONSE"):
                    raise FeedError("Clone Dhan quote upstream " + stage.lower() +
                                    " failed (HTTP " + str(exc.code) + ")") from None
                raise FeedError("Clone Oracle/quote route HTTP " + str(exc.code) +
                                " • failure stage unverified; check gateway and proxy logs") from None
            raise FeedError("Clone market route not ready (HTTP " + str(exc.code) + ")") from None
        except (URLError, OSError, TimeoutError, ValueError, UnicodeError):
            raise FeedError("Clone market data unavailable") from None
        if (not isinstance(payload, dict) or payload.get("source") != "dhan"
                or payload.get("live_orders_enabled") is not False
                or payload.get("freshness") != "unverified"
                or not isinstance(payload.get("quotes"), dict)
                or not isinstance(payload.get("unavailable"), list)):
            raise FeedError("Clone market contract invalid")
        validated = QuotePriceBatch()
        for name, item in payload["quotes"].items():
            if (name not in symbols or not isinstance(item, dict)
                    or item.get("symbol") != name or item.get("source") != "dhan"
                    or item.get("freshness") != "unverified"):
                raise FeedError("Clone market symbol/source mismatch")
            price = item.get("ltp")
            if type(price) not in (int, float) or not math.isfinite(price) or price <= 0:
                raise FeedError("Clone market invalid quote")
            validated[name] = float(price)
            change_pct = item.get("change_pct")
            if type(change_pct) in (int, float) and math.isfinite(change_pct) and abs(change_pct) <= 50:
                validated.change_pcts[name] = float(change_pct)
            stamp = item.get("exchange_trade_timestamp")
            if (item.get("timestamp_origin")=="DHAN_QUOTE_LAST_TRADE_TIME"
                    and type(stamp) in (int,float) and math.isfinite(stamp)
                    and 946684800<=stamp<=time.time()):
                validated.trade_timestamps[name]=stamp
        # Validate element types before hashing untrusted response values.
        # Existing FeedError reporting must receive a bounded, redacted error.
        if any(not isinstance(x, str) or x not in symbols for x in payload["unavailable"]):
            raise FeedError("BK-QUOTE-001: Clone market no validated quotes; invalid unavailable symbol")
        if (not validated or len(payload["unavailable"]) != len(set(payload["unavailable"]))
                or set(validated).intersection(payload["unavailable"])
                or set(validated).union(payload["unavailable"]) != set(symbols)):
            raise FeedError("Clone market no validated quotes")
        return validated

    def connect(self, endpoint, access_key):
        """Fail closed unless the NEW gateway proves its authenticated contract.

        An HTTP 200 from /health or /dhan/status never establishes clone-V2
        authorization. No market-data read, fallback or auto-login occurs here.
        """
        self.disconnect()
        origin = server_origin(endpoint)
        key = checked_pairing_key(access_key)
        url = origin + STATUS_PATH
        request = Request(url, method="GET", headers={
            "X-BotKing-Key": key,
            "Accept": "application/json",
            "Cache-Control": "no-store",
        })
        try:
            with (self._opener or direct_https_opener()).open(request, timeout=12) as response:
                if response.status != 200 or response.geturl() != url:
                    raise FeedError("Clone V2 gateway response not trusted")
                if response.headers.get_content_type() != "application/json":
                    raise FeedError("Clone V2 gateway response type invalid")
                raw = response.read(MAX_STATUS_BYTES + 1)
                if len(raw) > MAX_STATUS_BYTES:
                    raise FeedError("Clone V2 gateway response too large")
                status = json.loads(raw.decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 404:
                raise FeedError("Clone V2 gateway not deployed (HTTP 404)") from None
            if exc.code in (401, 403):
                try:
                    disabled = b"DEVICE_DISABLED" in exc.read(512)
                except Exception:
                    disabled = False
                if disabled:
                    raise FeedError("DEVICE_DISABLED: मालिक ने इस ऐप को बंद किया है") from None
                raise FeedError("Clone V2 server access denied") from None
            if exc.code == 429:
                raise FeedError("Clone V2 gateway rate limited; do not retry immediately") from None
            raise FeedError("Clone V2 gateway unavailable") from None
        except (URLError, OSError, TimeoutError, ValueError, UnicodeError):
            raise FeedError("Clone V2 gateway connection failed") from None
        if (type(status) is not dict or
                set(status) != {"protocol", "authenticated", "read_only",
                                "live_orders_enabled", "pipeline", "status"} or
                status["protocol"] != EXPECTED_PROTOCOL or
                status["authenticated"] is not True or
                status["read_only"] is not True or
                status["live_orders_enabled"] is not False or
                status["pipeline"] != "dhan-oracle-clone" or
                status["status"] != "ready"):
            raise FeedError("Clone V2 gateway authorization not verified")
        self._origin, self._key = origin, key
        return {"status": "connected_read_only", "live_market_data_verified": False}


class QuotePriceBatch(dict):
    """Keep the established symbol→float contract with per-response metadata."""
    def __init__(self):
        super().__init__()
        self.trade_timestamps = {}
        self.change_pcts = {}


def observed_quote_fields(prices, symbol):
    timestamps = getattr(prices, "trade_timestamps", {})
    stamp = timestamps.get(symbol) if isinstance(timestamps, dict) and symbol in prices else None
    if not (type(stamp) in (int,float) and math.isfinite(stamp)
            and 946684800 <= stamp <= time.time()):
        stamp = None
    changes = getattr(prices, "change_pcts", {})
    change = changes.get(symbol) if isinstance(changes, dict) else None
    return {"quote_timestamp": stamp, "freshness": "unverified",
            "change": change if type(change) in (int, float) and math.isfinite(change) else None,
            "live_verified": False,
            "timestamp_origin": "DHAN_QUOTE_LAST_TRADE_TIME" if stamp is not None else None}


def server_row_stamp(row):
    """B713: the trade time the server's price file carries for this name, in the shape of observed_quote_fields. Without it the phone's
    "never older over newer" rule kept the price of the login for the whole session."""
    stamp = row.get("ts") if isinstance(row, dict) else None
    if type(stamp) not in (int, float) or not math.isfinite(stamp) or not 946684800 <= stamp <= time.time() + 86400:
        return {}
    stamp = min(stamp, time.time())   # a phone clock that runs late must not freeze the price again
    return {"quote_timestamp": stamp, "freshness": "unverified", "live_verified": False, "timestamp_origin": "DHAN_QUOTE_LAST_TRADE_TIME"}


class ServerOnlyError(FeedError):
    """B310: the phone must not call Dhan (through the gateway) while the server's own tables are fresh; the server owns that lane."""


class CloneDhanReadOnly:
    """B3 market-data bridge. No legacy /dhan or /v2 endpoint ever contacted."""

    def __init__(self, gateway):
        self.gateway = gateway
        self._verified_dynamic_equities = set()
        self._selected_batch_missing = False
        self._historical_only = False
        self._cooldowns = {}
        # All phone quote lanes share one serialized gate. Oracle needs >=1.05s
        # between provider misses; allow headroom without increasing fanout.
        import threading
        self._quote_lane_lock = threading.Lock()
        self._quote_lane_last_attempt = 0.0
        self.server_only = None   # B310: set by the app: callable -> True while the server tables are fresh

    def _guard_server_only(self):
        fn = self.server_only
        try:
            blocked = bool(fn()) if callable(fn) else False
        except Exception:
            blocked = False
        if blocked:
            raise ServerOnlyError("सर्वर-ही मोड: फ़ोन Dhan को नहीं छूता")

    @property
    def connected(self):
        return self.gateway.connected and getattr(self, "_market_verified", False)

    @property
    def historical_only(self):
        return self.connected and self._historical_only

    def disconnect(self):
        self._market_verified = False
        self.gateway.disconnect()

    def activate_with_quote(self, quote):
        if (not self.gateway.connected or not isinstance(quote,dict) or not quote
                or any(not isinstance(symbol,str) or not symbol.strip()
                       or type(price) not in (int,float) or not math.isfinite(price) or price<=0
                       for symbol,price in quote.items())):
            self._market_verified=False
            raise FeedError("Clone Dhan quote proof missing")
        self._market_verified = True

    def cooldown_remaining(self, path):
        import time
        return max(0, self._cooldowns.get(path, 0.0) - time.monotonic())

    def paced_market_quotes(self, symbols):
        """One Dhan-only phone quote lane, including initial SSK login proof.

        A status-authenticated gateway is sufficient for the first quote proof;
        no verified market session is asserted until caller validates response.
        """
        if not self.gateway.connected:
            raise FeedError("Clone SSK connection required")
        return self._fetch(symbols, guard=False)   # B310: the login proof is the one phone call that is always allowed

    def _fetch(self, symbols, guard=True):
        import time
        if guard:
            self._guard_server_only()
        # Serialize index/equity/individual quotes within this phone, including
        # asyncio.to_thread callers. Never launch a queued request during a
        # previously observed provider-wide 429 cooldown.
        with self._quote_lane_lock:
            cooldown = max((self.cooldown_remaining(route) for route in
                ("/dhan/selected-ltp-batch", "/dhan/index-ltp-batch")), default=0)
            if cooldown > 0:
                raise FeedError("Clone Dhan quote cooldown active; retry later")
            delay = 1.15 - (time.monotonic() - self._quote_lane_last_attempt)
            if self._quote_lane_last_attempt > 0 and delay > 0:
                time.sleep(delay)
            self._quote_lane_last_attempt = time.monotonic()
            try:
                return self.gateway.market_quotes(list(symbols))
            except FeedError as exc:
                if ("paced" in str(exc) or "rate limit" in str(exc)
                        or "provider data empty" in str(exc)):
                    # Only local gateway pacing uses 2s. Actual or unknown
                    # provider quota failures retain the full 30s safety floor.
                    cooldown_seconds = 2 if "quote lane paced" in str(exc) else 30
                    until = time.monotonic() + cooldown_seconds
                    for route in ("/dhan/selected-ltp-batch", "/dhan/index-ltp-batch"):
                        self._cooldowns[route] = max(self._cooldowns.get(route, 0.0), until)
                raise

    def quote(self, symbol):
        result = self._fetch([symbol])
        if symbol not in result:
            raise FeedError("Verified Clone Dhan symbol unavailable")
        return {"symbol": symbol, "price": result[symbol],
                "source": "Dhan", **observed_quote_fields(result, symbol)}

    def index_batch_quotes(self):
        names = ("NIFTY", "BANKNIFTY", "SENSEX")
        prices = self._fetch(names)
        return {s: {"symbol": s, "price": p, "source": "Dhan",
                    **observed_quote_fields(prices, s)}
                for s, p in prices.items() if s in names}

    def selected_equity_quotes(self, symbols):
        if (not isinstance(symbols, (list, tuple)) or not 1 <= len(symbols) <= 70
                or any(not isinstance(x, str) or x in ("NIFTY", "BANKNIFTY", "SENSEX")
                       for x in symbols) or len(set(symbols)) != len(symbols)):
            raise FeedError("Invalid Clone selected equity symbols")
        prices = self._fetch(symbols)
        return {s: {"symbol": s, "price": p, "source": "Dhan",
                    **observed_quote_fields(prices, s)}
                for s, p in prices.items()}

    def equity_quotes_for_watchlist(self, symbols):
        if not symbols:
            return {}
        # B310: the server price file first (fresh <=20 s, market open, every name present); Dhan route only if not.
        try:
            table = self.gateway.server_quotes() if hasattr(self.gateway, "server_quotes") else None
            rows = (table or {}).get("rows")
            at = (table or {}).get("at")
            if (isinstance(rows, dict) and table.get("market_open") and type(at) in (int, float)
                    and 0 <= time.time() - at <= 20):
                out = {}
                for n in symbols:
                    r = rows.get(n)
                    p = r.get("ltp") if isinstance(r, dict) else None
                    if type(p) not in (int, float) or isinstance(p, bool) or not math.isfinite(p) or p <= 0:
                        out = None
                        break
                    out[n] = {"symbol": n, "price": float(p), "source": "Dhan", **server_row_stamp(r)}   # B713
                if out:
                    return out
        except Exception:
            pass
        return self.selected_equity_quotes(symbols)

    def verified_equity_symbol(self, symbol):
        # Dynamic symbols MUST be established by a separate trusted registry
        # endpoint; do not claim verification merely from local app spelling.
        if not isinstance(symbol, str):
            raise FeedError("Invalid Clone equity symbol")
        result = self.gateway.post_market("verify", {"symbol": symbol})
        if (result.get("source") != "dhan_registry" or
                result.get("symbol") != symbol or result.get("verified") is not True):
            raise FeedError("Clone equity symbol registry unverified")
        self._verified_dynamic_equities.add(symbol)
        return True

    def batch_quotes(self):
        from server_feed import DHAN_VERIFIED_EQUITY_SYMBOLS
        return self.selected_equity_quotes(sorted(DHAN_VERIFIED_EQUITY_SYMBOLS))

    def equity_quotes_with_bootstrap(self):
        return self.batch_quotes()

    def _call(self, path, payload=None):
        # Hard stop: no Clone B3 request may fall back to V1 or old pilot.
        raise FeedError("Unsupported Clone B3 market request")

    def intraday(self, symbol, interval, from_date, to_date):
        if interval not in (1, 5, 15, 25, 60):
            raise FeedError("Clone unsupported candle interval")
        self._guard_server_only()   # B324: 789 phone candle calls in 10 min caused 429s for the server too; candles come from the server's own cache
        response = self.gateway.post_market("candles", {
            "symbol": symbol, "interval": interval,
            "from_date": str(from_date), "to_date": str(to_date)})
        if (response.get("source") != "dhan" or response.get("symbol") != symbol or
                response.get("interval") != str(interval) + "m" or
                not isinstance(response.get("bars"), list) or
                response.get("freshness") not in ("historical_unverified", "no_candles_available")):
            raise FeedError("Clone candle response not verified")
        # An optional digest from the updated Clone Gateway verifies that
        # normalized OHLCV arrived unchanged. Old deployments without this
        # field remain supported, but transport parity stays unverified.
        import hashlib
        digest=response.get("normalized_bars_sha256")
        if digest is not None:
            expected=hashlib.sha256(json.dumps(
                response["bars"], separators=(",",":"), allow_nan=False
            ).encode("utf-8")).hexdigest()
            if type(digest) is not str or digest != expected:
                raise FeedError("Clone candle normalized transport digest mismatch")
            response["normalized_transport_integrity"]="SHA256_MATCH"
        else:
            response["normalized_transport_integrity"]="NOT_PROVIDED"
        return response

    def assessment(self, symbol, *, timeframe=None, expiry=None):
        import re
        if (not isinstance(symbol, str) or not re.fullmatch(r"[A-Z0-9&-]{1,40}", symbol)
                or timeframe not in (None, "1m", "3m", "5m")):
            raise FeedError("Invalid Clone assessment selection")
        if expiry is not None:
            from datetime import date
            try:
                if date.fromisoformat(expiry).isoformat() != expiry:
                    raise ValueError()
            except (ValueError, TypeError):
                raise FeedError("Invalid Clone assessment expiry") from None
        # No directional score until independent time/expiry evidence is verified.
        return {
            "symbol": symbol, "source": "dhan", "timeframe": timeframe,
            "expiry": expiry, "collection_status": "not_configured",
            "freshness": "unverified", "assessment_filters": [
                {"id": key, "status": "unavailable", "reason": "not_configured"}
                for key in ("oi_support", "oi_resistance", "max_pain", "pcr", "candle_trend")],
            "factors": {key: {"status": "unavailable", "bullish": None, "bearish": None}
                        for key in ("news", "futures", "options", "candle")},
            "bullish_score": None, "bearish_score": None,
            "signal_eligible": False, "live_orders_enabled": False}

    def option_expiries(self, symbol):
        self._guard_server_only()
        response = self.gateway.post_market("options/expiries", {"symbol": symbol})
        dates = response.get("expiries")
        if (response.get("source") != "dhan" or response.get("symbol") != symbol or
                not isinstance(dates, list) or not dates or
                any(not isinstance(d, str) or len(d) != 10 for d in dates) or
                dates != sorted(set(dates))):
            raise FeedError("Clone listed option expiries invalid")
        return dates

    def option_chain_metrics(self, symbol, expiry):
        self._guard_server_only()
        response = self.gateway.post_market("options/chain", {
            "symbol": symbol, "expiry": expiry})
        if (response.get("source") != "dhan" or response.get("symbol") != symbol or
                response.get("expiry") != expiry or
                response.get("freshness") != "unverified" or
                response.get("signal_eligible") is not False or
                any(type(response.get(k)) not in (int, float) for k in ("pcr", "max_pain")) or
                not math.isfinite(response["pcr"]) or response["pcr"] < 0 or
                not math.isfinite(response["max_pain"]) or response["max_pain"] <= 0):
            raise FeedError("Clone option evidence unavailable")
        return response

    def futures_context(self, symbol, expiry):
        """Read mapped Dhan NSE_FNO context; never certify a directional vote.

        Server mapping is operator-controlled. The phone supplies only the
        requested underlying and expiry, never a security ID.
        """
        self._guard_server_only()
        from datetime import date
        if (not isinstance(symbol,str) or not symbol
                or not isinstance(expiry,str)):
            raise FeedError("Exact futures symbol and expiry required")
        try:
            parsed=date.fromisoformat(expiry)
        except ValueError:
            raise FeedError("Invalid futures expiry") from None
        if parsed.isoformat()!=expiry:
            raise FeedError("Invalid futures expiry")
        response=self.gateway.post_market("futures/context", {
            "symbol":symbol,"expiry":expiry})
        price=response.get("ltp")
        contract=response.get("contract")
        if (response.get("source")!="dhan"
                or response.get("symbol")!=symbol
                or response.get("underlying")!=symbol
                or response.get("expiry")!=expiry
                or response.get("exchange_segment")!="NSE_FNO"
                or response.get("mapping_verified") is not True
                or not isinstance(contract,str) or not contract.strip()
                or type(price) not in (int,float) or not math.isfinite(price)
                or price<=0
                or response.get("freshness")!="unverified"
                or response.get("direction_verified") is not False
                or response.get("signal_eligible") is not False
                or response.get("live_orders_enabled") is not False
                or response.get("direction") is not None):
            raise FeedError("Clone futures context provenance unavailable")
        return response

    def server_readiness(self):
        return {"orders": {"broker_submission_allowed": False,
                           "live_orders_enabled": False},
                "live_orders_enabled": False}

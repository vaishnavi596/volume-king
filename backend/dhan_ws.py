"""B440: Dhan Live Market Feed (WebSocket v2) - tick prices pushed by Dhan, no polling, no 429.

Read-only market data. Standard library only (Python 3.9): a small RFC 6455 client over ssl.
One background thread keeps one connection open in market hours, subscribes the instruments the
gateway asks for (underlyings, their futures, the options of open/waiting paper trades) and keeps
the last price / open interest / volume of each with the time it ARRIVED here.

Everything that reads prices asks `fresh(seg, sid, max_age)` first and falls back to the old REST
path when the feed has nothing fresh, so a feed problem can never stop the bot.
"""
import base64
import json
import os
import socket
import ssl
import struct
import threading
import time
from datetime import datetime, timedelta, timezone

HOST = "api-feed.dhan.co"
IST = timezone(timedelta(hours=5, minutes=30))
SEG_CODE = {"IDX_I": 0, "NSE_EQ": 1, "NSE_FNO": 2, "NSE_CURRENCY": 3, "BSE_EQ": 4, "MCX_COMM": 5, "BSE_CURRENCY": 7, "BSE_FNO": 8}
SEG_NAME = {v: k for k, v in SEG_CODE.items()}
REQ_TICKER, REQ_QUOTE, REQ_FULL = 15, 17, 21
MAX_PER_MSG = 100
MAX_INSTRUMENTS = 4900
UNSUB_HOLD_S = float(os.environ.get("BOTKING_WS_UNSUB_HOLD_S", "300"))   # B603
# B572 (owner 14 Dec, item 4): a dropped feed comes back in 1-15 s (was 5 s doubling to 120 s); 10 s with no message in
# 09:15-15:30 counts as a drop (was 30 s); a subscribed contract with no tick for 60 s is asked for again (every 30 s, at most 200).
BACK_MIN_S = float(os.environ.get("BOTKING_WS_BACK_MIN_S", "1"))
BACK_MAX_S = float(os.environ.get("BOTKING_WS_BACK_MAX_S", "15"))
SILENCE_S = float(os.environ.get("BOTKING_WS_SILENCE_S", "10"))
SILENCE_EDGE_S = 60.0          # 09:00-09:15 and 15:30-15:35: few ticks, so only a long silence is a drop
STALE_RESUB_S = 60.0
RESUB_EVERY_S = 30.0
RESUB_CAP = 200
DROPS_KEEP = 20
# B662 (owner 23 Dec "4 + 35 का हिसाब अलग अलग रहे"): Dhan blocks a client id for a while after more than 10 connects a minute, so every
# connection of this process shares one budget; the slow (35 shares) connection may only use it while the two fast ones have plenty left.
CONN_PER_MIN = int(os.environ.get("BOTKING_WS_CONN_PER_MIN", "8"))
CONN_SLOW_ROOM = 4
_CONN_AT = []
_CONN_LOCK = threading.Lock()


def conn_slot(slow=False, now=None):
    """True (and counted) when one more connect attempt fits the shared per-minute budget."""
    now = time.monotonic() if now is None else now
    with _CONN_LOCK:
        _CONN_AT[:] = [t for t in _CONN_AT if 0 <= now - t < 60.0]
        if len(_CONN_AT) >= (min(CONN_SLOW_ROOM, CONN_PER_MIN) if slow else CONN_PER_MIN):
            return False
        _CONN_AT.append(now)
        return True


# ---------------- packet parsing (little-endian, Dhan v2) ----------------
def parse_packets(buf, now, store, dkeys=None):
    """Parse one binary WebSocket message (one or more Dhan packets) into `store`; returns the number of packets read.
    B608: for a key in `dkeys` (the futures of the 39 names) each full packet's new volume is counted as buy or sell (delta)."""
    n = 0
    i = 0
    while i + 8 <= len(buf):
        code, length, seg, sid = struct.unpack_from("<BHBI", buf, i)
        size = length if length >= 8 else 8
        if i + size > len(buf):
            size = len(buf) - i
        pkt = buf[i:i + size]
        key = (SEG_NAME.get(seg, str(seg)), str(sid))
        row = store.get(key)
        if row is None:
            row = store[key] = {}
        try:
            if code == 2 and len(pkt) >= 16:                     # ticker: ltp, ltt
                ltp, _ltt = struct.unpack_from("<fI", pkt, 8)
                _set_px(row, ltp, now)
            elif code == 4 and len(pkt) >= 50:                   # quote
                ltp, _q, _ltt, _atp, vol, _ts, _tb, o, c, h, l = struct.unpack_from("<fHIfIIIffff", pkt, 8)
                _set_px(row, ltp, now)
                row["vol"] = vol
                row["day"] = (o, h, l)
            elif code == 5 and len(pkt) >= 12:                   # open interest
                row["oi"] = struct.unpack_from("<I", pkt, 8)[0]
                row["oi_t"] = now
            elif code == 6 and len(pkt) >= 16:                   # previous close (+ previous OI)
                pc, poi = struct.unpack_from("<fI", pkt, 8)
                if pc > 0:
                    row["pc"] = round(pc, 2)
                row["poi"] = poi
            elif code == 8 and len(pkt) >= 62:                   # full: quote + OI (+ 5-level depth)
                ltp, _q, _ltt, _atp, vol, _ts, _tb, oi, _hoi, _loi, o, c, h, l = struct.unpack_from("<fHIfIIIIIIffff", pkt, 8)
                if dkeys and key in dkeys:
                    try:
                        delta_tick(row, ltp, vol, now)
                    except Exception:
                        pass
                _set_px(row, ltp, now)
                row["vol"] = vol
                row["oi"] = oi
                row["oi_t"] = now
                row["day"] = (o, h, l)
                if len(pkt) >= 82:                               # B572: best bid / ask (level 1 of the depth) - recorded only
                    bq, aq, _bo, _ao, bid, ask = struct.unpack_from("<iiHHff", pkt, 62)
                    if bid > 0 and ask > 0 and bid == bid and ask == ask:
                        row["bid"], row["ask"], row["bq"], row["aq"] = round(bid, 2), round(ask, 2), bq, aq
            elif code == 50:                                     # server asks us to disconnect
                reason = struct.unpack_from("<H", pkt, 8)[0] if len(pkt) >= 10 else 0
                raise FeedDisconnect("Dhan disconnect code %s" % reason)
        except struct.error:
            pass
        n += 1
        i += size
    return n


DELTA_GAP_S = 30.0   # B608: volume that arrives after this long without a packet is not counted
DELTA_MINS = 30   # B608: 1-minute deltas kept per future (counters only, no raw ticks)


def delta_tick(row, ltp, vol, now):
    """B608 (owner 17 Dec, shadow only): classify the volume traded since the last full packet as buy (price at/above the previous ask)
    or sell (at/below the previous bid); otherwise the tick rule against the previous price (same price keeps the last side).
    Keeps in row["dl"]: pv last day volume, sd last side, m current minute, cur [delta, volume] of that minute,
    mins [[minute, delta, volume], ...] (last 30 whole minutes), cum day delta, day (IST day number). Called before the row's price / bid / ask change."""
    if not (ltp and ltp > 0 and ltp == ltp) or not isinstance(vol, int):
        return
    day = int((now + 19800) // 86400)
    d = row.get("dl")
    if not isinstance(d, dict) or d.get("day") != day:
        d = row["dl"] = {"day": day, "pv": vol, "lt": now, "sd": 0, "m": int(now // 60), "cur": [0, 0], "mins": [], "cum": 0}
        return
    m = int(now // 60)
    if m != d["m"]:
        if d["cur"][1] > 0:
            d["mins"].append([d["m"], d["cur"][0], d["cur"][1]])
            del d["mins"][:-DELTA_MINS]
        d["m"], d["cur"] = m, [0, 0]
    dv = vol - d["pv"] if d["pv"] is not None and vol >= d["pv"] else 0
    gap = now - d.get("lt", now)
    d["pv"], d["lt"] = vol, now
    if dv <= 0 or gap > DELTA_GAP_S:   # after a feed gap the missed volume cannot be sided - skip it
        return
    bid, ask, lp = row.get("bid"), row.get("ask"), row.get("ltp")
    side = 0
    if ask and ltp >= ask - 1e-6:
        side = 1
    elif bid and ltp <= bid + 1e-6:
        side = -1
    elif lp:
        side = 1 if ltp > lp + 1e-6 else (-1 if ltp < lp - 1e-6 else d.get("sd", 0))
    if not side:
        return
    d["sd"] = side
    d["cur"][0] += side * dv
    d["cur"][1] += dv
    d["cum"] += side * dv


DELTA_LEAN_MIN = 0.10   # B608: the last 5 minutes' delta must be at least 10% of their volume to lean


def delta_view(row, now, mins=5, max_age=120.0):
    """B608: {"lean": +1/-1/0, "d5": delta of the last `mins` minutes (whole ones + the current), "v5": their volume, "cum": day delta}
    or None when the future has no recent counted volume."""
    d = (row or {}).get("dl")
    if not isinstance(d, dict) or not isinstance(row.get("t"), (int, float)) or now - row["t"] > max_age:
        return None
    m = int(now // 60)
    parts = [x for x in d.get("mins") or [] if m - mins < x[0] < m]
    if isinstance(d.get("m"), int) and m - mins < d["m"] <= m:   # the minute still being counted (not yet in mins)
        parts = parts + [[d["m"], d["cur"][0], d["cur"][1]]]
    v5 = sum(x[2] for x in parts)
    if v5 <= 0:
        return None
    d5 = sum(x[1] for x in parts)
    lean = (1 if d5 > 0 else -1) if abs(d5) >= DELTA_LEAN_MIN * v5 else 0
    return {"lean": lean, "d5": d5, "v5": v5, "cum": d.get("cum", 0), "px": row.get("ltp")}


def _set_px(row, ltp, now):
    if ltp and ltp > 0 and ltp == ltp:
        row["ltp"] = round(float(ltp), 2)
        row["t"] = now
        if row.get("lo") is None or row["ltp"] < row["lo"]:   # B651: the lowest tick since the last take_low (a waiting order fills on a dip between two 1 s checks)
            row["lo"] = row["ltp"]
        if row.get("lo_t") is None:
            row["lo_t"] = now


class FeedDisconnect(Exception):
    pass


# ---------------- minimal websocket client ----------------
class WS:
    def __init__(self, host, path, timeout=15):
        raw = socket.create_connection((host, 443), timeout=timeout)
        self.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = ("GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n") % (path, host, key)
        self.sock.sendall(req.encode("ascii"))
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(1024)
            if not chunk:
                raise FeedDisconnect("handshake closed")
            head += chunk
            if len(head) > 16384:
                raise FeedDisconnect("handshake too long")
        line = head.split(b"\r\n", 1)[0].decode("latin-1")
        if " 101 " not in line + " ":
            raise FeedDisconnect("handshake refused: %s" % line[:60])
        self.buf = head.split(b"\r\n\r\n", 1)[1]
        self.lock = threading.Lock()

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise FeedDisconnect("socket closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, payload, opcode=0x1):
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        head = bytes([0x80 | opcode])
        n = len(payload)
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        body = bytes(b ^ mask[k % 4] for k, b in enumerate(payload))
        with self.lock:
            self.sock.sendall(head + mask + body)

    def recv(self):
        """Next data message (bytes or str). Answers pings itself; raises FeedDisconnect on close."""
        parts, first_op = [], None
        while True:
            b0, b1 = self._read(2)
            fin, op = b0 & 0x80, b0 & 0x0F
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if b1 & 0x80 else None
            data = self._read(n)
            if mask:
                data = bytes(b ^ mask[k % 4] for k, b in enumerate(data))
            if op == 0x9:
                self.send(data, 0xA)
                continue
            if op == 0xA:
                continue
            if op == 0x8:
                raise FeedDisconnect("closed by server")
            if op in (0x1, 0x2):
                first_op = op
            parts.append(data)
            if fin:
                msg = b"".join(parts)
                return msg.decode("utf-8", "replace") if first_op == 0x1 else msg

    def close(self):
        try:
            self.send(b"", 0x8)
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass


# ---------------- the feed ----------------
try:
    from v3_equity_session_calendar import known_trading_holiday   # B661
except ImportError:
    known_trading_holiday = None


def _holiday(ist):
    return bool(known_trading_holiday is not None and known_trading_holiday(ist))


def market_hours(now):
    ist = datetime.fromtimestamp(now, IST)
    hm = ist.hour * 60 + ist.minute
    return not _holiday(ist) and ist.weekday() < 5 and 9 * 60 <= hm <= 15 * 60 + 35


def core_hours(now):
    """09:15-15:30 IST on a weekday: the part of the day when a 10 s silence means the feed is broken."""
    ist = datetime.fromtimestamp(now, IST)
    hm = ist.hour * 60 + ist.minute
    return not _holiday(ist) and ist.weekday() < 5 and 9 * 60 + 15 <= hm < 15 * 60 + 30


def silence_limit(now):
    return SILENCE_S if core_hours(now) else SILENCE_EDGE_S


def stale_subs(subs, sub_at, store, now, age=STALE_RESUB_S, cap=RESUB_CAP):
    """B572: subscribed contracts with no tick for `age` s (or none since they were subscribed `age` s ago), oldest first, at most `cap`."""
    out = []
    for p in subs:
        r = store.get(p) or {}
        sa = sub_at.get(p, now)
        last = r.get("t") if r.get("t") is not None else sa
        if now - last >= age and now - sa >= age:
            out.append((last, p))
    out.sort()
    return [p for _t, p in out[:cap]]


class LiveFeed:
    """wants() -> iterable of (seg, sid) to keep subscribed; creds() -> (client_id, token)."""

    def __init__(self, creds, wants, off_file=None, clock=time.time, label="main", slow=False, off_extra=()):
        self.creds, self.wants, self.off_file, self.clock, self.label = creds, wants, off_file, clock, label
        # B662: slow = the 35 shares' own connection: it re-connects at most once a minute, waits longer before it calls a silence a drop,
        # asks a quiet contract again only after 5 minutes, and frees its rows when it is switched off (off_extra = more off files).
        self.slow, self.off_extra = bool(slow), tuple(off_extra or ())
        self.back_min, self.back_max = (60.0, 60.0) if slow else (BACK_MIN_S, BACK_MAX_S)
        self.store = {}
        self.dkeys = set()   # B608: keys whose full packets are counted as buy / sell volume (delta)
        self.subs = set()
        self.sub_at = {}
        self.ws = None
        self.st = {"connected": False, "since": None, "msgs": 0, "packets": 0, "last": None, "error": None, "errors": 0, "subs": 0, "connects": 0,
                   "drops": [], "drops_n": 0, "down_since": None, "resubs": 0, "silence": 0}
        self._thread = None
        self._kick = False

    def reconnect(self):
        """B572: ask the loop to drop and re-open the connection (the 09:10-09:14 check uses it); never blocks."""
        self._kick = True

    # -- readers --
    def fresh(self, seg, sid, max_age=5.0):
        """Last price of one instrument if it arrived within max_age seconds, else None."""
        row = self.store.get((seg, str(sid)))
        if row and row.get("ltp") and self.clock() - row.get("t", 0) <= max_age:
            return row["ltp"]
        return None

    def row(self, seg, sid):
        r = self.store.get((seg, str(sid)))
        return dict(r) if r else None

    def take_low(self, seg, sid):
        """B651: (lowest tick, since when) of one instrument since the previous call; the window restarts at the last price."""
        r = self.store.get((seg, str(sid)))
        if not r or r.get("lo") is None:
            return None
        out = (r["lo"], r.get("lo_t"))
        r["lo"], r["lo_t"] = r.get("ltp"), self.clock()
        return out

    def status(self):
        s = dict(self.st)
        s["subs"] = len(self.subs)
        s["age"] = round(self.clock() - s["last"], 1) if s.get("last") else None
        s["fresh5"] = sum(1 for r in list(self.store.values()) if r.get("t") and self.clock() - r["t"] <= 5)
        s["drops"] = list(s.get("drops") or [])[-DROPS_KEEP:]
        s["down_s"] = round(self.clock() - s["down_since"], 1) if s.get("down_since") else None
        s["label"] = self.label
        return s

    # -- loop --
    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="dhan-ws" if self.label == "main" else "dhan-ws-" + self.label, daemon=True)
            self._thread.start()

    def _off(self):
        return any(bool(p) and os.path.exists(p) for p in (self.off_file,) + self.off_extra)

    def _silence(self, now):
        return max(60.0, silence_limit(now)) if self.slow else silence_limit(now)

    def _subscribe(self, pairs):
        pairs = [p for p in pairs if p not in self.subs][:max(0, MAX_INSTRUMENTS - len(self.subs))]
        for code in (REQ_TICKER, REQ_FULL):
            group = [p for p in pairs if (p[0] == "IDX_I") == (code == REQ_TICKER)]
            for k in range(0, len(group), MAX_PER_MSG):
                part = group[k:k + MAX_PER_MSG]
                self.ws.send(json.dumps({"RequestCode": code, "InstrumentCount": len(part),
                                         "InstrumentList": [{"ExchangeSegment": s, "SecurityId": str(i)} for s, i in part]}))
                self.subs.update(part)
                _t = self.clock()
                for p in part:
                    self.sub_at[p] = _t

    def _prune(self, wanted, now):
        """B603 (owner 17 Dec): an instrument no longer wanted for UNSUB_HOLD_S (5 min) is unsubscribed and its row dropped, so the
        list no longer grows all day as the ATM moves. The hold stops a strike that flips in and out from being dropped and re-added."""
        want = set(wanted)
        gone = getattr(self, "_unwanted", None)
        if gone is None:
            gone = self._unwanted = {}
        for p in list(gone):
            if p in want or p not in self.subs:
                gone.pop(p, None)
        drop = []
        for p in self.subs:
            if p in want:
                continue
            t0 = gone.setdefault(p, now)
            if now - t0 >= UNSUB_HOLD_S:
                drop.append(p)
        if not drop:
            return []
        if self.ws is not None:
            for code in (REQ_TICKER, REQ_FULL):
                group = [p for p in drop if (p[0] == "IDX_I") == (code == REQ_TICKER)]
                for k in range(0, len(group), MAX_PER_MSG):
                    part = group[k:k + MAX_PER_MSG]
                    body = [{"ExchangeSegment": s, "SecurityId": str(i)} for s, i in part]
                    self.ws.send(json.dumps({"RequestCode": code + 1, "InstrumentCount": len(part), "InstrumentList": body}))
        for p in drop:
            self.subs.discard(p)
            self.sub_at.pop(p, None)
            self.store.pop(p, None)
            gone.pop(p, None)
        self.st["unsubs"] = self.st.get("unsubs", 0) + len(drop)
        return drop

    def _resubscribe(self, pairs):
        """B572: unsubscribe + subscribe again the given (already subscribed) contracts so Dhan sends them afresh."""
        for code in (REQ_TICKER, REQ_FULL):
            group = [p for p in pairs if (p[0] == "IDX_I") == (code == REQ_TICKER)]
            for k in range(0, len(group), MAX_PER_MSG):
                part = group[k:k + MAX_PER_MSG]
                body = [{"ExchangeSegment": s, "SecurityId": str(i)} for s, i in part]
                self.ws.send(json.dumps({"RequestCode": code + 1, "InstrumentCount": len(part), "InstrumentList": body}))
                self.ws.send(json.dumps({"RequestCode": code, "InstrumentCount": len(part), "InstrumentList": body}))
        _t = self.clock()
        for p in pairs:
            self.sub_at[p] = _t
        self.st["resubs"] += len(pairs)

    def _note_down(self, why):
        if self.st.get("down_since") is None and market_hours(self.clock()):
            self.st["down_since"] = self.clock()
            self.st["down_why"] = str(why)[:60]

    def _note_up(self):
        t0 = self.st.get("down_since")
        if t0 is not None:
            d = self.st.setdefault("drops", [])
            d.append({"at": round(t0, 1), "s": round(self.clock() - t0, 1), "why": self.st.get("down_why")})
            del d[:-DROPS_KEEP]
            self.st["drops_n"] += 1
        self.st["down_since"] = None

    def _run(self):
        back = self.back_min
        while True:
            now = self.clock()
            if self._off() or not market_hours(now):
                if self.slow and self.store:
                    self.store = {}   # B662: switched off (or the day is over): its rows go back to the memory
                self.st["connected"] = False
                self.st["down_since"] = None
                self._kick = False
                time.sleep(20)
                continue
            try:   # B572: nothing to subscribe yet (the options connection before its first ATM windows) - no connection, no drop
                _has = bool(self.wants())
            except Exception:
                _has = True
            if not _has:
                self.st["connected"] = False
                self.st["down_since"] = None
                time.sleep(5)
                continue
            if not conn_slot(self.slow):   # B662: never more than CONN_PER_MIN connect attempts a minute from all connections together
                self.st["conn_wait"] = self.st.get("conn_wait", 0) + 1
                time.sleep(5 if self.slow else 2)
                continue
            try:
                client, token = self.creds()
                self.ws = WS(HOST, "/?version=2&token=%s&clientId=%s&authType=2" % (token, client))
                self.subs = set()
                self.sub_at = {}
                self._kick = False
                self.st.update(connected=True, since=self.clock(), error=None)
                self.st["connects"] += 1
                self._note_up()
                lim = self._silence(self.clock())
                self.ws.sock.settimeout(lim)
                back = self.back_min
                next_sub = 0.0
                next_resub = self.clock() + RESUB_EVERY_S
                while market_hours(self.clock()) and not self._off():
                    if self._kick:
                        raise FeedDisconnect("reconnect asked")
                    t = self.clock()
                    if t >= next_sub:
                        try:
                            _w = [(s, str(i)) for s, i in (self.wants() or ())]
                            self._subscribe(_w)
                            if _w:   # an empty list (a wants() hiccup) never empties the subscriptions
                                self._prune(_w, t)   # B603 (owner 17 Dec): strikes that left the window are dropped after UNSUB_HOLD_S
                        except FeedDisconnect:
                            raise
                        except Exception as exc:   # a bad 'wants' list never kills the feed
                            self.st["error"] = "wants: %s" % type(exc).__name__
                        next_sub = t + 5
                        _l = self._silence(t)
                        if _l != lim:
                            lim = _l
                            self.ws.sock.settimeout(lim)
                    if t >= next_resub:
                        next_resub = t + RESUB_EVERY_S
                        if core_hours(t):
                            _st = stale_subs(self.subs, self.sub_at, self.store, t, age=300.0 if self.slow else STALE_RESUB_S)
                            if _st:
                                self._resubscribe(_st)
                    try:
                        msg = self.ws.recv()
                    except socket.timeout:
                        self.st["silence"] += 1
                        raise FeedDisconnect("no message for %d s" % lim)
                    t = self.clock()
                    self.st["msgs"] += 1
                    self.st["last"] = t
                    if isinstance(msg, bytes):
                        self.st["packets"] += parse_packets(msg, t, self.store, self.dkeys)
            except Exception as exc:
                self.st.update(connected=False, error=("%s: %s" % (type(exc).__name__, exc))[:120])
                self.st["errors"] += 1
                self._note_down(self.st["error"])
                if self.ws is not None:
                    self.ws.close()
                    self.ws = None
                time.sleep(back)
                back = min(self.back_max, back * 2)
            finally:
                if self.ws is not None:
                    self.ws.close()
                    self.ws = None
                self.st["connected"] = False

    def snapshot(self):
        """Small JSON for the runner / report: status + every fresh row."""
        now = self.clock()
        rows = {}
        for (seg, sid), r in list(self.store.items()):
            if r.get("ltp") and now - r.get("t", 0) <= 60:
                rows["%s:%s" % (seg, sid)] = [r["ltp"], round(r["t"], 1), r.get("oi"), r.get("vol"), r.get("pc")]
        return {"at": round(now, 1), "status": self.status(), "rows": rows}

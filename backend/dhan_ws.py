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


# ---------------- packet parsing (little-endian, Dhan v2) ----------------
def parse_packets(buf, now, store):
    """Parse one binary WebSocket message (one or more Dhan packets) into `store`; returns the number of packets read."""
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
            elif code == 8 and len(pkt) >= 62:                   # full: quote + OI
                ltp, _q, _ltt, _atp, vol, _ts, _tb, oi, _hoi, _loi, o, c, h, l = struct.unpack_from("<fHIfIIIIIIffff", pkt, 8)
                _set_px(row, ltp, now)
                row["vol"] = vol
                row["oi"] = oi
                row["oi_t"] = now
                row["day"] = (o, h, l)
            elif code == 50:                                     # server asks us to disconnect
                reason = struct.unpack_from("<H", pkt, 8)[0] if len(pkt) >= 10 else 0
                raise FeedDisconnect("Dhan disconnect code %s" % reason)
        except struct.error:
            pass
        n += 1
        i += size
    return n


def _set_px(row, ltp, now):
    if ltp and ltp > 0 and ltp == ltp:
        row["ltp"] = round(float(ltp), 2)
        row["t"] = now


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
def market_hours(now):
    ist = datetime.fromtimestamp(now, IST)
    hm = ist.hour * 60 + ist.minute
    return ist.weekday() < 5 and 9 * 60 <= hm <= 15 * 60 + 35


class LiveFeed:
    """wants() -> iterable of (seg, sid) to keep subscribed; creds() -> (client_id, token)."""

    def __init__(self, creds, wants, off_file=None, clock=time.time):
        self.creds, self.wants, self.off_file, self.clock = creds, wants, off_file, clock
        self.store = {}
        self.subs = set()
        self.ws = None
        self.st = {"connected": False, "since": None, "msgs": 0, "packets": 0, "last": None, "error": None, "errors": 0, "subs": 0, "connects": 0}
        self._thread = None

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

    def status(self):
        s = dict(self.st)
        s["subs"] = len(self.subs)
        s["age"] = round(self.clock() - s["last"], 1) if s.get("last") else None
        s["fresh5"] = sum(1 for r in list(self.store.values()) if r.get("t") and self.clock() - r["t"] <= 5)
        return s

    # -- loop --
    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="dhan-ws", daemon=True)
            self._thread.start()

    def _off(self):
        return bool(self.off_file and os.path.exists(self.off_file))

    def _subscribe(self, pairs):
        pairs = [p for p in pairs if p not in self.subs][:max(0, MAX_INSTRUMENTS - len(self.subs))]
        for code in (REQ_TICKER, REQ_FULL):
            group = [p for p in pairs if (p[0] == "IDX_I") == (code == REQ_TICKER)]
            for k in range(0, len(group), MAX_PER_MSG):
                part = group[k:k + MAX_PER_MSG]
                self.ws.send(json.dumps({"RequestCode": code, "InstrumentCount": len(part),
                                         "InstrumentList": [{"ExchangeSegment": s, "SecurityId": str(i)} for s, i in part]}))
                self.subs.update(part)

    def _run(self):
        back = 5
        while True:
            now = self.clock()
            if self._off() or not market_hours(now):
                self.st["connected"] = False
                time.sleep(20)
                continue
            try:
                client, token = self.creds()
                self.ws = WS(HOST, "/?version=2&token=%s&clientId=%s&authType=2" % (token, client))
                self.subs = set()
                self.st.update(connected=True, since=self.clock(), error=None)
                self.st["connects"] += 1
                self.ws.sock.settimeout(30)
                back = 5
                next_sub = 0.0
                while market_hours(self.clock()) and not self._off():
                    if self.clock() >= next_sub:
                        try:
                            self._subscribe([(s, str(i)) for s, i in (self.wants() or ())])
                        except FeedDisconnect:
                            raise
                        except Exception as exc:   # a bad 'wants' list never kills the feed
                            self.st["error"] = "wants: %s" % type(exc).__name__
                        next_sub = self.clock() + 5
                    msg = self.ws.recv()
                    t = self.clock()
                    self.st["msgs"] += 1
                    self.st["last"] = t
                    if isinstance(msg, bytes):
                        self.st["packets"] += parse_packets(msg, t, self.store)
            except Exception as exc:
                self.st.update(connected=False, error=("%s: %s" % (type(exc).__name__, exc))[:120])
                self.st["errors"] += 1
                time.sleep(back)
                back = min(120, back * 2)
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

import socket, struct, sys, threading, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")


def _ws():
    p = str(ROOT / "backend")
    if p not in sys.path:
        sys.path.append(p)
    import dhan_ws
    return dhan_ws


class B440LiveTicks(unittest.TestCase):
    def test_parse_ticker_quote_full_oi_prevclose(self):
        w = _ws()
        store = {}
        tick = struct.pack("<BHBIfI", 2, 16, 0, 13, 26123.5, 0)                       # NIFTY index ticker
        full = struct.pack("<BHBIfHIfIIIIIIffff", 8, 162, 2, 52175, 151.25, 75, 0, 150.0, 1000, 5, 6, 123456, 0, 0, 140.0, 139.0, 155.0, 138.0) + b"\0" * 100
        pc = struct.pack("<BHBIfI", 6, 16, 1, 2885, 1400.0, 0)
        quote = struct.pack("<BHBIfHIfIIIffff", 4, 50, 1, 2885, 1414.0, 1, 0, 1410.0, 99, 0, 0, 1401.0, 1400.0, 1415.0, 1399.0)
        n = w.parse_packets(tick + full + pc + quote, 100.0, store)
        self.assertEqual(n, 4)
        self.assertEqual(store[("IDX_I", "13")]["ltp"], 26123.5)
        self.assertEqual(store[("NSE_FNO", "52175")]["oi"], 123456)
        self.assertEqual(store[("NSE_FNO", "52175")]["ltp"], 151.25)
        self.assertEqual(store[("NSE_EQ", "2885")]["pc"], 1400.0)
        self.assertEqual(store[("NSE_EQ", "2885")]["ltp"], 1414.0)

    def test_fresh_needs_a_recent_tick(self):
        w = _ws()
        now = [1000.0]
        f = w.LiveFeed(lambda: ("c", "t"), lambda: [], clock=lambda: now[0])
        w.parse_packets(struct.pack("<BHBIfI", 2, 16, 2, 7, 10.5, 0), now[0], f.store)
        self.assertEqual(f.fresh("NSE_FNO", 7, 5), 10.5)
        now[0] += 6
        self.assertIsNone(f.fresh("NSE_FNO", 7, 5))

    def test_websocket_frames_and_ping(self):
        w = _ws()
        a, b = socket.socketpair()
        ws = w.WS.__new__(w.WS)
        ws.sock, ws.buf, ws.lock = a, b"", threading.Lock()
        payload = struct.pack("<BHBIfI", 2, 16, 0, 13, 1.5, 0)
        b.sendall(bytes([0x89, 2]) + b"hi" + bytes([0x82, len(payload)]) + payload)   # a ping, then one binary message
        self.assertEqual(ws.recv(), payload)
        got = b.recv(64)                                       # our pong (masked)
        self.assertEqual(got[0], 0x8A)
        mask = got[2:6]
        self.assertEqual(bytes(x ^ mask[k % 4] for k, x in enumerate(got[6:8])), b"hi")
        a.close(); b.close()

    def test_gateway_reads_ticks_first_and_falls_back(self):
        self.assertIn("_b = bank_px(seg, sid)", GW)                         # entry fill (B603: the live bank, <= 60 s)
        self.assertIn("B440: a live tick first", GW)                     # spot for the bot
        self.assertIn('"feed": "ws"', GW)                                # quote lane answered from ticks
        self.assertIn("live_fut[\"obj\"].add(n, now, r[\"ltp\"], r[\"oi\"])", GW)   # money flow from ticks
        self.assertIn('ws_feed["obj"].start()', GW)


if __name__ == "__main__":
    unittest.main()


class B441ScannerTabHidden(unittest.TestCase):
    def test_scanner_tab_hidden_by_default(self):
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("NAV_ORDER=(0,1,4,2,12,7,8,11,9,10)", src)   # B681 + gold/silver page. B677 + Demo page. B601: Scanner tab not in the bar
        self.assertIn('if current[0] not in (0,1,2,4,7,8,9,10,11,12):current[0]=0', src)   # B685: + Demo (10), gold/silver (11)

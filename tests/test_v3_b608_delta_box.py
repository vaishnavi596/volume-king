"""B608 (owner 17 Dec "ओके"): shadow-only D (delta) box - buy / sell volume of the 39 names' futures from the live feed,
measured like the other boxes (X / HX / शैडो जाँच), C7 delta-disagree count and the DU U-turn warning. Never votes."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in ("backend", "src"):
    if str(ROOT / _p) not in sys.path:
        sys.path.insert(0, str(ROOT / _p))

import auto_bot as ab
import dhan_ws
import server_report as sr

GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
AB = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")


def full(sid, ltp, vol, bid, ask):
    head = struct.pack("<BHBIfHIfIIIIIIffff", 8, 162, 2, sid, ltp, 75, 0, ltp, vol, 5, 6, 1000, 0, 0, ltp, ltp, ltp, ltp)
    return head + struct.pack("<iiHHff", 300, 450, 3, 4, bid, ask) + b"\0" * 80


class DeltaCount(unittest.TestCase):
    def test_only_tracked_futures_are_counted(self):
        store = {}
        t0 = 60 * 1000 + 1
        dhan_ws.parse_packets(full(7, 100.0, 1000, 99.9, 100.1), t0, store, {("NSE_FNO", "7")})
        dhan_ws.parse_packets(full(7, 100.1, 1100, 100.0, 100.2), t0 + 2, store, {("NSE_FNO", "7")})   # at the old ask: buy 100
        dhan_ws.parse_packets(full(7, 100.0, 1160, 99.9, 100.1), t0 + 4, store, {("NSE_FNO", "7")})    # at the old bid: sell 60
        dhan_ws.parse_packets(full(8, 50.0, 10, 49.9, 50.1), t0, store, {("NSE_FNO", "7")})
        dhan_ws.parse_packets(full(8, 50.1, 20, 50.0, 50.2), t0 + 2, store, {("NSE_FNO", "7")})
        d = store[("NSE_FNO", "7")]["dl"]
        self.assertEqual((d["cum"], d["cur"]), (40, [40, 160]))
        self.assertNotIn("dl", store[("NSE_FNO", "8")])
        v = dhan_ws.delta_view(store[("NSE_FNO", "7")], t0 + 5)
        self.assertEqual((v["lean"], v["d5"], v["v5"]), (1, 40, 160))

    def test_tick_rule_minutes_gap_and_flat(self):
        row = {}
        t = 60 * 2000.0
        dhan_ws.delta_tick(row, 10.0, 100, t)
        row.update(ltp=10.0, t=t)
        dhan_ws.delta_tick(row, 10.05, 150, t + 1)          # no bid/ask: up-tick = buy 50
        row.update(ltp=10.05, t=t + 1)
        dhan_ws.delta_tick(row, 10.05, 170, t + 61)          # gap 60 s: not counted
        row.update(t=t + 61)
        dhan_ws.delta_tick(row, 10.05, 200, t + 62)          # same price keeps the last side: buy 30
        row.update(t=t + 62)
        d = row["dl"]
        self.assertEqual(d["mins"], [[2000, 50, 50]])
        self.assertEqual((d["cum"], d["cur"]), (80, [30, 30]))
        self.assertIsNone(dhan_ws.delta_view(row, t + 62 + 200))   # price too old
        row2 = {"ltp": 1.0, "t": 0.0, "dl": {"m": 0, "cur": [5, 100], "mins": [], "cum": 5}}
        self.assertEqual(dhan_ws.delta_view(row2, 30.0)["lean"], 0)   # 5% of volume: too small to lean
        self.assertEqual(dhan_ws.LiveFeed(lambda: ("c", "t"), lambda: []).dkeys, set())


class Gateway(unittest.TestCase):
    def test_futures_only_and_dep(self):
        self.assertIn('ws_feed["obj"].dkeys = set(_dk.values())', GW)
        self.assertIn('"delta": auto_delta', GW)
        self.assertIn("dhan_ws.delta_view(f.store.get(k), time.time())", GW)
        self.assertNotIn("dkeys", GW.split("def _ws_opt_wants")[1].split("if os.environ")[0])


class Shadow(unittest.TestCase):
    def bot(self, view):
        return ab.AutoBot(None, {"delta": lambda n: view})

    def test_d_joins_measure_only(self):
        b = self.bot({"lean": -1, "d5": -50, "v5": 200, "cum": -10, "px": 100.0})
        self.assertEqual(b._bx_with_d({"T": 1}, "A"), {"T": 1, "D": -1})
        self.assertEqual(self.bot(None)._bx_with_d({"T": 1}, "A"), {"T": 1})
        self.assertEqual(ab.box_hits([{"o15": 0.2, "bx": {"T": 1, "D": -1}}]), {"T": [1, 1], "D": [1, 0]})
        self.assertNotIn('"D"', AB.split("def box_confidence")[1].split("\ndef ")[0])   # D never votes
        self.assertIn('"bx": self._bx_with_d(box_leans(box_row), name)', AB)

    def test_c7_flag(self):
        j = {"side": "CE", "bx": {"T": 1, "C": 1, "M": 1, "F": 1, "O": 1, "D": -1}, "entry": 100.0, "stop": 90.0, "target": 120.0}
        self.assertTrue(ab.shadow_flags(j)["C7"])
        j["bx"]["D"] = 0
        self.assertFalse(ab.shadow_flags(j)["C7"])
        del j["bx"]["D"]
        self.assertIsNone(ab.shadow_flags(j)["C7"])

    def test_uturn_warning_and_lines(self):
        view = {"lean": 1, "px": 100.0}
        b = ab.AutoBot(None, {"delta": lambda n: dict(view)})
        j = {"name": "A", "side": "CE", "entry": 50.0, "path": []}
        b._du_tick(j, 50.0, 1000)
        view.update(px=101.0, lean=1)
        b._du_tick(j, 55.0, 1010)                 # new high, delta with us: no warning
        self.assertNotIn("w", j["du"])
        view.update(px=102.0, lean=-1)
        b._du_tick(j, 58.0, 1020)                 # new high while delta sells: warning at 58
        view.update(px=103.0, lean=-1)
        b._du_tick(j, 59.0, 1030)                 # only the first one counts
        self.assertEqual(j["du"]["w"], [1020, 58.0])
        j.update(exit={"px": 45.0, "pnl": -400.0, "t": 1100}, qty=75)
        dec = [{"k": "d", "bx": {"T": 1, "D": 1}}, {"k": "d", "bx": {"T": 1}}, {"k": "d", "bx": {"D": 0}}]
        out = ab.delta_lines([j, {"name": "B", "du": {"hi": 1, "lo": 1}}], dec)
        self.assertEqual(out[0], "DF|2/3|+1 -0 =1")
        self.assertTrue(out[1].startswith("DU|चेतावनी 1/2|वहाँ +16.0% असल -10.0%|बंद 1 ≈₹+550 बनाम -400|बेहतर 1"), out[1])

    def test_hx_has_d(self):
        src = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('"HX|दिन|T|C|M|F|O|D (सही%/नमूने)"', src)
        self.assertIn("DU यू-टर्न", src)
        self.assertTrue(callable(sr.build))


if __name__ == "__main__":
    unittest.main()

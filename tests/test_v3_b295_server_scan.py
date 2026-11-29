"""B295: Watchlist/Scanner filled from the server scanner table; paced local scan stays as fallback."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import v3_server_scan as s  # noqa: E402


def table(at=1000, n=54):
    rows = {"S%d" % i: {"5m": {"bias": "BULL", "score": 80, "count": 13, "ts": at - 60, "price": 10.0 + i,
                               "votes": [["RSI 14", 1], ["MACD", -1], ["OI Support", None]]}} for i in range(n)}
    return {"at": at, "rows": rows}


class Scan(unittest.TestCase):
    def test_ready_rules(self):
        self.assertTrue(s.table_ready(table(), 1100, True))
        self.assertFalse(s.table_ready(table(), 1000 + 601, True))          # stale while market open
        self.assertTrue(s.table_ready(table(), 1000 + 86400, False))        # last table still good after close
        self.assertFalse(s.table_ready(table(n=10), 1100, True))            # too few names
        self.assertFalse(s.table_ready(None, 1100, True))
        self.assertFalse(s.table_ready({"rows": table()["rows"]}, 1100, True))

    def test_rows_are_historical_never_live(self):
        r = s.rows_for(table(), ["S1", "NOPE"])
        self.assertEqual(list(r), ["S1"])
        x = r["S1"]
        self.assertTrue(x["historical"] and x["from_server"])
        self.assertFalse(x["live_verified"])
        self.assertEqual(x["freshness"], "unverified")
        self.assertEqual([v["vote"] for v in x["votes"]], [1, -1, None])
        self.assertEqual(x["timestamp"], 940)

    def test_missing_frame_skipped(self):
        t = table()
        t["rows"]["S2"] = {"1m": {}}
        self.assertNotIn("S2", s.rows_for(t, ["S2"]))

    def test_status_text(self):
        self.assertEqual(s.status_text(table(), 1012, 54), "सर्वर से 54/54 नाम • ताज़ा 12 सेकंड पहले")

    def test_wiring(self):
        m = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn("server_scan_apply(table)", m)
        self.assertLess(m.index("v3_server_scan.table_ready(desk_cache.get(\"scanner\")"), m.index("Error diagnostics are scoped to each scan cycle"))
        self.assertIn("get_market_data,sym,\"5m\",\"2d\"", m)       # fallback path still present


if __name__ == "__main__":
    unittest.main()

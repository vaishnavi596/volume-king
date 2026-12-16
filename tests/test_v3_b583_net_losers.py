"""B583 (15 Dec): losing trades' net P&L was counted GROSS (_num rejects negatives), so day net / BK1 pnl / daily-loss check missed the costs of every loser."""
import os
import sys
import time
import unittest

sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "backend")]
import server_paper_positions as spp  # noqa: E402
import server_report as sr  # noqa: E402


class NetWithLosers(unittest.TestCase):
    def test_day_net_is_gross_minus_costs(self):
        now = time.time()
        e = spp.PaperEngine(clock=lambda: now)
        e.positions = [
            {"id": "a", "status": "CLOSED", "closed_at": now - 60, "symbol": "A", "pnl": 500.0, "costs": 50.0, "net_pnl": 450.0},
            {"id": "b", "status": "CLOSED", "closed_at": now - 50, "symbol": "B", "pnl": -800.0, "costs": 50.0, "net_pnl": -850.0},
            {"id": "c", "status": "CLOSED", "closed_at": now - 40, "symbol": "C", "pnl": 20.0, "costs": 50.0, "net_pnl": -30.0},
        ]
        self.assertEqual(e._today_net(), -430.0)
        d = e.report(5)["days"][0]
        self.assertEqual(d["pnl"], -280.0)
        self.assertEqual(d["costs"], 150.0)
        self.assertEqual(d["net"], round(d["pnl"] - d["costs"], 2))


class CodeReportTrim(unittest.TestCase):
    def test_night_lines_trimmed_and_or_zero(self):
        dg = {"line": "BK1 d=1215-1852 tr=20/9", "day": ["BK1 d=1215-0001 tr=0/0", "BK1 d=1215-0941 tr=0/0", "BK1 d=1215-1539 tr=20/9", "BK1 d=1215-1714 tr=20/9"]}
        t = sr.code_text("/nonexistent", time.time(), False, {}, dg, [], [], None, None, [])
        self.assertIn("BK1 d=1215-0941", t)
        self.assertIn("BK1 d=1215-1539", t)
        self.assertNotIn("d=1215-0001", t)
        self.assertNotIn("d=1215-1714", t)
        self.assertIn("बाज़ार-बंद की 2 छोड़ीं", t)   # B595 wording
        self.assertIn("OR|0", t)


if __name__ == "__main__":
    unittest.main()

"""B667: the runner's part - two expiries per share, a chain pace that more names never speed up, the evening read of the daily candles, the report lines."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src")]
import clone_signal_runner as rn   # noqa: E402
import morning_pick as mp          # noqa: E402
import server_report as sr         # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
HEAD = "SEM_EXM_EXCH_ID,SEM_SMST_SECURITY_ID,SEM_INSTRUMENT_NAME,SEM_TRADING_SYMBOL,SEM_LOT_UNITS,SEM_EXPIRY_DATE,SEM_STRIKE_PRICE,SEM_OPTION_TYPE\n"


def ts(*a):
    return datetime(*a, tzinfo=IST).timestamp()


class Runner(unittest.TestCase):
    def test_a_share_keeps_two_expiries(self):
        rows = [HEAD] + ["NSE,%d,OPTSTK,BSE-%s-2500-CE,375,%s 14:30:00,2500,CE\n" % (i, m, d) for i, (m, d) in
                         enumerate((("Dec2026", "2026-12-29"), ("Jan2027", "2027-01-28"), ("Feb2027", "2027-02-23")), 1)]
        got = rn.parse_option_contracts(rows, "2026-12-23")
        self.assertEqual(sorted(got), ["BSE|2026-12-29|2500|CE", "BSE|2027-01-28|2500|CE"])

    def test_more_names_never_make_the_chain_calls_faster(self):
        with tempfile.TemporaryDirectory() as d:
            p = rn.ChainPace(Path(d) / "pace.json")
            four = p.gap(ts(2026, 12, 24, 10, 0), ["A", "B", "C", "D"])
            self.assertEqual(four, 33.0 / 4)
            self.assertEqual(p.gap(ts(2026, 12, 24, 10, 0), ["N%d" % i for i in range(9)]), four)
            self.assertEqual(p.gap(ts(2026, 12, 24, 10, 0), ["A"]), 33.0)

    def test_daily_candles_are_read_again_after_1900(self):
        old = ts(2026, 12, 23, 16, 30)
        self.assertFalse(rn.daily_evening_due(ts(2026, 12, 23, 18, 59), old))
        self.assertTrue(rn.daily_evening_due(ts(2026, 12, 23, 19, 1), old))
        self.assertFalse(rn.daily_evening_due(ts(2026, 12, 23, 20, 0), ts(2026, 12, 23, 19, 2)))
        self.assertFalse(rn.daily_evening_due(ts(2026, 12, 25, 20, 0), old))   # holiday

    def test_the_0931_trades_get_no_extra_candle_calls(self):
        book = {"orders": [{"status": "OPEN", "symbol": "TCS 4000 CE 29Dec26"}], "lane": ["NIFTY"]}
        with mock.patch.object(rn, "gateway_get", lambda *a, **k: book):
            self.assertEqual(rn.open_order_names("k", {"TCS", "NIFTY"}), ["NIFTY"])
        book.pop("lane")
        with mock.patch.object(rn, "gateway_get", lambda *a, **k: book):
            self.assertEqual(rn.open_order_names("k", {"TCS", "NIFTY"}), ["TCS"])   # an older gateway

    def test_the_contract_list_is_marked_for_two_expiries(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertEqual(rn.STOCK_EXPIRIES, 2)
        self.assertIn('json.dumps({"stocks": STOCK_EXPIRIES,', src)
        self.assertIn("target=morning_ready_loop", src)

    def test_report_lines(self):
        with tempfile.TemporaryDirectory() as d:
            base, rt = Path(d) / "priv", Path(d) / "botking-clone-v2-runtime"
            base.mkdir()
            rt.mkdir()
            now = ts(2026, 12, 24, 16, 0)
            self.assertEqual(sr._m9_lines(base, now)[0], "M9|09:31 वाला रूप: अभी सूची नहीं बनी")
            mp.write_json(str(base / mp.READY_FILE), {"for": "2026-12-24", "data": "2026-12-23", "made": ts(2026, 12, 23, 19, 10), "n": [36, 35, 31], "rows": {}})
            (rt / "paper_state.json.rec.json").write_text(json.dumps({"positions": [{"status": "CLOSED", "closed_at": now, "net_pnl": -200.0, "spread_cost": 40.0}]}))
            out = sr._m9_lines(base, now)
            self.assertIn("तैयार 31/35/36", out[0])
            self.assertIn("M9R|रिकॉर्ड-किताब आज n1 w0 नेट -200|भाव-फ़र्क़ का खर्च औसत ₹40 (1 नापे)", out)


if __name__ == "__main__":
    unittest.main()

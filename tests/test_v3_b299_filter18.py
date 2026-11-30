import os, re, tempfile, unittest
from datetime import datetime, timedelta, timezone
import filter18 as f
import v3_f18_ui as ui

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ts(day, h, m):
    return datetime(2026, 11, day, h, m, tzinfo=IST).timestamp()


def bars():
    out = []
    for i in range(375):                       # previous session 27 Nov: 100..110, closes 105
        t = ts(27, 9, 15) + 60 * i
        out.append([t, 104, 110 if i == 5 else 106, 100 if i == 9 else 103, 105, 10])
    for i in range(6):                         # today 30 Nov 9:15..9:20 climbing from 106
        out.append([ts(30, 9, 15) + 60 * i, 106 + i * 0.1, 107, 106, 106.5 + i * 0.1, 10])
    return out


METRICS = {"pcr": 1.3, "atm_window": {"rows": [
    {"strike": s, "ce": {"oi": 100, "previous_oi": 100}, "pe": {"oi": 130, "previous_oi": 100}} for s in range(1, 8)]}}


class F18(unittest.TestCase):
    def test_compute_bull(self):
        r = f.compute({"bullish": 70}, METRICS, bars(), 107.0, ts(30, 9, 20))
        self.assertEqual(r["ind"]["oi"], 1)
        self.assertEqual(r["ind"]["pcr"], 1)
        self.assertEqual(r["ind"]["oichg"], 1)
        self.assertEqual(r["ind"]["pivot"], 1)
        self.assertEqual(r["lean"], "BULL")
        for k in ("volume", "vix", "iv", "theta", "smc", "vwap_spot", "depth"):
            self.assertIsNone(r["ind"][k])            # never invented
        self.assertEqual(r["computed"], 9)

    def test_no_data_is_none_lean(self):
        r = f.compute(None, None, [], None, ts(30, 9, 20))
        self.assertEqual((r["computed"], r["lean"], r["grade"]), (0, "NONE", "NONE"))

    def test_lock_first_reading_only_and_window(self):
        d = tempfile.mkdtemp()
        L = f.Filter18Lock(os.path.join(d, "f.json"))
        self.assertFalse(L.update("NIFTY", {"bullish": 70}, METRICS, bars(), 107.0, ts(30, 9, 19)))   # too early
        self.assertTrue(L.update("NIFTY", {"bullish": 70}, METRICS, bars(), 107.0, ts(30, 9, 21)))
        self.assertFalse(L.update("NIFTY", {"bullish": 20}, METRICS, bars(), 100.0, ts(30, 9, 22)))   # already locked
        self.assertFalse(L.update("SBIN", {"bullish": 70}, METRICS, bars(), 107.0, ts(30, 9, 21)))    # only 3 indices
        L.update("NIFTY", None, None, None, 108.0, ts(30, 15, 25))
        snap = L2 = f.Filter18Lock(os.path.join(d, "f.json")).snapshot()
        self.assertEqual(snap["cur"]["lock"]["NIFTY"]["lean"], "BULL")
        self.assertEqual(f.score(snap["cur"]), (1, 1))

    def test_saturday_ignored(self):
        L = f.Filter18Lock(os.path.join(tempfile.mkdtemp(), "f.json"))
        self.assertFalse(L.update("NIFTY", {"bullish": 70}, METRICS, bars(), 107.0, ts(28, 9, 21)))

    def test_ui_text(self):
        r = f.compute({"bullish": 70}, METRICS, bars(), 107.0, ts(30, 9, 20))
        self.assertIn("/18 पास", ui.head_line("NIFTY", r))
        self.assertIn("डेटा नहीं", ui.mark_line(r, list(f.INDICATORS)))
        self.assertIn("अभी नहीं", ui.head_line("SENSEX", None))

    def test_isolated_from_votes(self):
        bad = []
        for d in ("backend", "src"):
            for fn in os.listdir(os.path.join(ROOT, d)):
                if fn.endswith(".py") and fn not in ("filter18.py", "clone_signal_runner.py", "clone_v2_gateway.py", "main.py", "v3_f18_ui.py", "server_report.py"):
                    if re.search(r"filter18|F18\b|v3_f18_ui", open(os.path.join(ROOT, d, fn), encoding="utf-8").read()):
                        bad.append(fn)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()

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
        for k in ("volume", "vix", "iv"):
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
        self.assertIn("/12 पास", ui.head_line("NIFTY", r))
        self.assertEqual(len(f.INDICATORS), 12)
        self.assertEqual(r["total"], 12)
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


class F18VolumeIvVixB332(unittest.TestCase):
    """B332: Volume / IV / VIX filled from data the server already reads; theta stays None (no honest direction)."""

    def metrics(self, ce_vol=100, pe_vol=150, ce_iv=14.0, pe_iv=15.5):
        rows = [{"strike": s, "ce": {"oi": 100, "volume": ce_vol, "iv": ce_iv, "theta": -5.0}, "pe": {"oi": 130, "volume": pe_vol, "iv": pe_iv, "theta": -4.0}} for s in range(1, 8)]
        return {"pcr": 1.0, "atm_window": {"atm": 4, "rows": rows}}

    def test_volume_iv_vix_votes(self):
        r = f.compute({"bullish": 70}, self.metrics(), bars(), 107.0, ts(30, 9, 20), {"ltp": 16, "chg": -3.0})
        self.assertEqual(r["ind"]["volume"], 1)             # put volume 1.5x call volume
        self.assertEqual(r["ind"]["iv"], -1)                # put IV 1.5 points above call IV = fear
        self.assertEqual(r["ind"]["vix"], 1)                # VIX -3% on the day
        self.assertNotIn("theta", r["ind"])      # B339: removed from the 12-filter list
        r2 = f.compute({"bullish": 70}, self.metrics(150, 100, 15.5, 14.0), bars(), 107.0, ts(30, 9, 20), {"ltp": 16, "chg": 2.5})
        self.assertEqual((r2["ind"]["volume"], r2["ind"]["iv"], r2["ind"]["vix"]), (-1, 1, -1))
        r3 = f.compute({"bullish": 70}, self.metrics(100, 105, 14.0, 14.4), bars(), 107.0, ts(30, 9, 20), {"ltp": 16, "chg": 0.5})
        self.assertEqual((r3["ind"]["volume"], r3["ind"]["iv"], r3["ind"]["vix"]), (0, 0, 0))

    def test_missing_fields_stay_none(self):
        m = self.metrics()
        for r_ in m["atm_window"]["rows"]:
            r_["ce"].pop("volume"); r_["pe"].pop("iv")
        r = f.compute({"bullish": 70}, m, bars(), 107.0, ts(30, 9, 20), {"ltp": 16})
        self.assertIsNone(r["ind"]["volume"])
        self.assertIsNone(r["ind"]["iv"])
        self.assertIsNone(r["ind"]["vix"])

    def test_atm_window_carries_iv_and_theta_when_present(self):
        import dhan_option_metrics as dm
        chain = {"status": "success", "data": {"last_price": 100.0, "oc": {
            "%d.0" % k: {"ce": {"oi": 10, "last_price": 1, "volume": 5, "implied_volatility": 14.5, "greeks": {"theta": -3.2}},
                         "pe": {"oi": 12, "last_price": 1, "volume": 6}} for k in range(95, 106)}}}
        w = dm.listed_atm_window(chain, spot=100.0, wings=3)
        row = w["rows"][3]
        self.assertEqual((row["ce"]["iv"], row["ce"]["theta"]), (14.5, -3.2))
        self.assertNotIn("iv", row["pe"])

    def test_runner_passes_the_vix_reading(self):
        src = open(os.path.join(ROOT, "backend", "clone_signal_runner.py"), encoding="utf-8").read()
        self.assertIn("now, _read_vix())", src)

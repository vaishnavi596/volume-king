"""B318 filter lab: categories, ORB / PDHL / ADX signals, journal outcome and summary (shadow only)."""
import os, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import filter_lab as fl  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def day_bars(y, m, d, start_price, drift, n=375, open_min=9 * 60 + 15):
    out, px = [], start_price
    for i in range(n):
        t = datetime(y, m, d, 0, 0, tzinfo=IST).timestamp() + (open_min + i) * 60
        o, px = px, px + drift
        out.append([t, o, max(o, px) + 0.5, min(o, px) - 0.5, px, 1000.0])
    return out


class LabTests(unittest.TestCase):
    def test_category_agreement(self):
        up = [["Supertrend", 1], ["MACD", 1], ["SMC Structure", 1], ["VWAP", -1], ["Pivot Points", -1], ["Order Block", -1]]
        d, n, sign = fl.category_agreement(up)
        self.assertEqual((d, n), (1, 3))
        self.assertEqual(sign["level"], -1)
        self.assertEqual(fl.category_agreement([["Supertrend", 1], ["MACD", -1]])[0], 0)

    def test_orb_and_pdhl(self):
        prev = day_bars(2026, 11, 30, 24000, 0.0)
        today = day_bars(2026, 12, 1, 24000, 0.0, n=40)
        for b in today[30:]:
            b[1:5] = [24010, 24012, 24009, 24011]            # breaks out above the first 15-minute range
        bars = prev + today
        self.assertEqual(fl.orb_vote(bars, 0), 1)
        self.assertEqual(fl.pdhl_vote(bars), 1)
        self.assertIsNone(fl.orb_vote(prev[:5], 0))
        self.assertIsNone(fl.pdhl_vote(today))                # no previous day in the data

    def test_adx_trend_vs_flat(self):
        trend = fl.resample5(day_bars(2026, 12, 1, 24000, 1.0))
        flat = fl.resample5(day_bars(2026, 12, 1, 24000, 0.0))
        self.assertGreater(fl.adx(trend), 25)
        self.assertLess(fl.adx(flat), 20)
        self.assertIsNone(fl.adx(trend[:10]))

    def test_journal_resolves_and_summarises(self):
        path = os.path.join(tempfile.mkdtemp(), "lab.json")
        lab = fl.Lab(path)
        bars = day_bars(2026, 12, 1, 24000, 0.0, n=60)
        now = bars[-1][0] + 60
        votes = [["Supertrend", 1], ["MACD", 1], ["SMC Structure", 1], ["VWAP", 1]]
        self.assertTrue(lab.step("NIFTY", votes, bars, now))
        self.assertFalse(lab.step("NIFTY", votes, bars, now + 60))           # one sample per 5 minutes
        lab.resolve({"NIFTY": 24020.0}, now + 1000)
        self.assertEqual(lab.rows[0]["o"], 1)
        text = "\n".join(lab.summary())
        self.assertIn("Supertrend", text)
        self.assertIn("सही 100%", text)
        self.assertEqual(fl.Lab(path).rows[0]["o"], 1)                        # persisted


class FlipDebounceTests(unittest.TestCase):
    def test_flicker_is_not_journalled_but_a_held_flip_is(self):
        import importlib
        runner = importlib.import_module("clone_signal_runner")
        def cyc(bias):
            return {"market_open": True, "symbols": {"NIFTY": {"1m": {"bias": bias, "state": "LIVE_VERIFIED", "bullish": 5, "bearish": 5}}}}
        state, prev, events = {}, cyc("BULLISH"), []
        for i, b in enumerate(["BULLISH", "BEARISH", "BULLISH", "BEARISH", "BEARISH", "BULLISH", "BEARISH", "BEARISH", "BEARISH"]):
            out = cyc(b)
            events += runner.change_events(prev, out, 1000 + i * 60, state)
            prev = out
        self.assertEqual(len(events), 1)                       # only the last three BEARISH in a row
        self.assertEqual((events[0]["from"], events[0]["to"], events[0]["flip"]), ("BULLISH", "BEARISH", True))
        # without a state the old behaviour (every change) is unchanged
        self.assertEqual(len(runner.change_events(cyc("BULLISH"), cyc("BEARISH"), 1)), 1)


if __name__ == "__main__":
    unittest.main()

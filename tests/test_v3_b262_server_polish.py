import json, os, sys, tempfile, unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import box_table  # noqa: E402
import clone_signal_runner as runner  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def quiet_bars():
    start = datetime(2026, 11, 27, 9, 15, tzinfo=IST).timestamp()
    bars = []
    price = 100.0
    for i in range(60):
        ts = start + 60 * i
        if i >= 52:          # last 8 candles: flat (no direction)
            o = c = price
        else:
            o = price
            c = price + (0.1 if i % 3 else -0.05)
        price = c
        bars.append([ts, o, max(o, c) + 0.05, min(o, c) - 0.05, c, 100])
    return bars


class WiderCandle(unittest.TestCase):
    def test_flat_last_eight_falls_back_to_wider_sample(self):
        bars = quiet_bars()
        now = bars[-1][0] + 120
        self.assertIsNone(box_table.completed_timeframe_candle_balance(
            {"source": "Dhan", "_scanner_timeframe": "1m", "bars": bars}, "1m", now=now))
        out = box_table.candle_box(bars, now)
        self.assertIsNotNone(out)
        self.assertIn(out.get("wide"), (12, 16, 20))
        self.assertEqual(out["b"] + out["s"], 100)

    def test_too_little_history_stays_empty(self):
        bars = quiet_bars()[50:]
        self.assertIsNone(box_table.candle_box(bars, bars[-1][0] + 120))


class StockStatePersist(unittest.TestCase):
    def test_round_trip_and_unknown_names_dropped(self):
        with tempfile.TemporaryDirectory() as d:
            old = (runner.STOCK_FILE, dict(runner.STOCK_STATE))
            try:
                runner.STOCK_FILE = Path(d) / "stock-state.json"
                runner.STOCK_STATE["fut"] = {"INFY": {"bullish": 60, "bearish": 40}, "NIFTY": {"bullish": 55, "bearish": 45}}
                runner.STOCK_STATE["news"] = {"SBIN": {"bullish": 70, "bearish": 30}}
                runner.stock_state_save()
                data = json.loads(runner.STOCK_FILE.read_text())
                data["fut"]["BOGUS"] = {"bullish": 1}
                runner.STOCK_FILE.write_text(json.dumps(data))
                runner.STOCK_STATE["fut"] = {}
                runner.STOCK_STATE["news"] = {}
                runner.stock_state_load()
                self.assertEqual(set(runner.STOCK_STATE["fut"]), {"INFY", "NIFTY"})
                self.assertEqual(runner.STOCK_STATE["news"]["SBIN"]["bullish"], 70)
            finally:
                runner.STOCK_FILE = old[0]
                runner.STOCK_STATE.clear(); runner.STOCK_STATE.update(old[1])

    def test_missing_file_is_harmless(self):
        old = runner.STOCK_FILE
        try:
            runner.STOCK_FILE = Path("/nonexistent/x.json")
            runner.stock_state_load()
        finally:
            runner.STOCK_FILE = old

    def test_indices_join_the_rotation(self):
        src = Path(runner.__file__).read_text()
        self.assertIn("tuple(STOCK_ROSTER) + SYMBOLS", src)


if __name__ == "__main__":
    unittest.main()

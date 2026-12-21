import gzip, json, sys, tempfile, unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as runner  # noqa: E402
runner.CHAIN_STOCKS = ()   # B649: whole-roster chain order
from dhan_feed import DhanFeed  # noqa: E402

GATEWAY = (ROOT / "backend" / "clone_v2_gateway.py").read_text()


class NewsTone(unittest.TestCase):
    def test_colour_words(self):
        self.assertEqual(runner.news_tone({"bullish": 80}), "GOOD")
        self.assertEqual(runner.news_tone({"bullish": 20}), "BAD")
        self.assertEqual(runner.news_tone({"bullish": 50}), "NEUTRAL")
        self.assertEqual(runner.news_tone({"n": 12}), "NEUTRAL")     # headlines without direction: yellow
        self.assertEqual(runner.news_tone(None), "NEUTRAL")


class QuoteDelta(unittest.TestCase):
    def test_row_time_moves_only_when_price_changes(self):
        runner.QUOTE_PREV.clear()
        a = runner.quote_table({"quotes": {"SBIN": {"ltp": 1326.0}, "TITAN": {"ltp": 300.0}}}, 1000, True)
        b = runner.quote_table({"quotes": {"SBIN": {"ltp": 1327.0}, "TITAN": {"ltp": 300.0}}}, 1003, True)
        self.assertEqual((a["rows"]["SBIN"]["t"], a["rows"]["TITAN"]["t"]), (1000, 1000))
        self.assertEqual((b["rows"]["SBIN"]["t"], b["rows"]["TITAN"]["t"]), (1003, 1000))   # ITC unchanged keeps its old time
        runner.QUOTE_PREV.clear()

    def test_gateway_since_filter(self):
        self.assertIn("since: Optional[float] = None", GATEWAY)
        self.assertIn('v["t"] > since', GATEWAY)
        self.assertIn("full=False", GATEWAY)


class OiNames(unittest.TestCase):
    def test_indices_return_between_share_blocks_and_every_share_appears_once(self):
        names = runner.oi_names()
        for idx in runner.SYMBOLS:
            self.assertGreaterEqual(names.count(idx), 4)
        shares = [n for n in names if n not in runner.SYMBOLS]
        self.assertEqual(sorted(shares), sorted(runner.STOCK_ROSTER))


class Stores(unittest.TestCase):
    def test_candle_store_is_gzip_json_with_bounded_bars(self):
        with tempfile.TemporaryDirectory() as d:
            old = (runner.CANDLES_FILE, dict(runner.BOX_STATE["bars"]))
            try:
                runner.CANDLES_FILE = Path(d) / "c.json.gz"
                runner.BOX_STATE["bars"] = {"SBIN": [[i, 1, 2, 0.5, 1.5, 10] for i in range(2000)]}
                runner.candles_save()
                data = json.loads(gzip.decompress(runner.CANDLES_FILE.read_bytes()))
                self.assertEqual(len(data["bars"]["SBIN"]), runner.CANDLE_KEEP_BARS)
                self.assertEqual(data["interval"], 1)
            finally:
                runner.CANDLES_FILE, runner.BOX_STATE["bars"] = old[0], old[1]

    def test_chain_store_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            old = (runner.CHAINS_FILE, dict(runner.BOX_STATE["chains"]))
            try:
                runner.CHAINS_FILE = Path(d) / "chains.json"
                runner.BOX_STATE["chains"] = {"SBIN": {"t": 1, "expiry": "2026-12-29", "metrics": {"pcr": 1.1}}}
                runner.chains_save()
                data = json.loads(runner.CHAINS_FILE.read_text())
                self.assertEqual(data["rows"]["SBIN"]["metrics"]["pcr"], 1.1)
            finally:
                runner.CHAINS_FILE, runner.BOX_STATE["chains"] = old[0], old[1]

    def test_box_publish_carries_news_tone_and_missing_lists(self):
        with tempfile.TemporaryDirectory() as d:
            old = (runner.BOX_FILE, dict(runner.BOX_STATE["rows"]), dict(runner.STOCK_STATE["news"]), runner.BOX_STATE["last_out"])
            try:
                runner.BOX_FILE = Path(d) / "b.json"
                runner.BOX_STATE["rows"] = {"SBIN": {"t": 1, "bars": 5, "T": {"b": 60, "s": 40, "n": 5}}}
                runner.STOCK_STATE["news"] = {"SBIN": {"bullish": 85, "bearish": 15, "n": 6}}
                runner.BOX_STATE["last_out"] = {"market_open": False}
                with mock.patch.object(runner, "NEWS_ON", True):   # B542: news is off by default; the tone still works when it is brought back
                    runner.box_publish(1000)
                table = json.loads(runner.BOX_FILE.read_text())
                self.assertEqual(table["rows"]["SBIN"]["news_tone"], "GOOD")
                self.assertEqual(table["rows"]["TITAN"]["news_tone"], "NEUTRAL")
                self.assertIn("SBIN", table["missing"]["C"])
                self.assertNotIn("SBIN", table["missing"]["T"])
            finally:
                runner.BOX_FILE = old[0]
                runner.BOX_STATE["rows"] = old[1]; runner.STOCK_STATE["news"] = old[2]; runner.BOX_STATE["last_out"] = old[3]


class Wiring(unittest.TestCase):
    def test_routes_and_threads(self):
        for text in ('"/clone-v2/snapshot/chains"', '"/clone-v2/snapshot/candles"', '"Content-Encoding": "gzip"'):
            self.assertIn(text, GATEWAY)
        src = Path(runner.__file__).read_text()
        for text in ("target=box_fetch_loop", "target=oi_loop", "target=quote_loop"):
            self.assertIn(text, src)

    def test_box_refresh_does_no_network_work(self):
        src = Path(runner.__file__).read_text()
        block = src[src.index("def box_refresh"):src.index("def news_tone")]
        self.assertNotIn("post(", block)

    def test_history_floor_follows_data_api_limit(self):
        self.assertEqual(DhanFeed.HISTORY_MIN_INTERVAL_SECONDS, 0.45)   # B553: Data APIs 5 requests/s
        self.assertEqual(DhanFeed.QUOTE_MIN_INTERVAL_SECONDS, 1.25)     # Quote API stays at 1/s (B596: 1.25 s margin)
        self.assertEqual(DhanFeed.OPTION_CHAIN_INTERVAL_SECONDS, 3.5)   # option chain 1 per 3 s (B596: 3.3; B603: 3.5 s margin)


if __name__ == "__main__":
    unittest.main()


class RestartSafety(unittest.TestCase):
    def test_empty_bars_never_overwrite_and_load_restores(self):
        with tempfile.TemporaryDirectory() as d:
            old = (runner.CANDLES_FILE, dict(runner.BOX_STATE["bars"]), dict(runner.BOX_STATE["rows"]))
            try:
                runner.CANDLES_FILE = Path(d) / "c.json.gz"
                runner.BOX_STATE["bars"] = {"SBIN": [[1_800_000_000 + i * 60, 1, 2, 0.5, 1.5, 10] for i in range(40)]}
                runner.candles_save()
                size = runner.CANDLES_FILE.stat().st_size
                runner.BOX_STATE["bars"] = {}
                runner.candles_save()                                  # empty set must not overwrite
                self.assertEqual(runner.CANDLES_FILE.stat().st_size, size)
                runner.candles_load()
                self.assertEqual(len(runner.BOX_STATE["bars"]["SBIN"]), 40)
            finally:
                runner.CANDLES_FILE = old[0]; runner.BOX_STATE["bars"] = old[1]; runner.BOX_STATE["rows"] = old[2]

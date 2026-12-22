"""B655 (owner 22 Dec 11:12): no new entry while the name's F or O box is older than 5 minutes (BSE PE 10:34 entered on O 1322 s old)."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402

RULE = {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}


class HardStale(unittest.TestCase):
    def run_bot(self, ages):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0])
        asked = []
        bot.deps.update({"fresh": lambda n: ages, "want_fresh": lambda n: asked.append(n)})
        bot.set_config(True, 4, 2, [RULE])
        for _ in range(16):
            bot.step(); t[0] += 20
        return bot, opened, asked

    def test_old_chain_blocks_entry(self):
        bot, opened, asked = self.run_bot((20.0, 1322.0))
        self.assertEqual(opened, [])
        self.assertIn("O 1322 से.", bot.state["status"]["NIFTY"]["why"])   # the old wait and the new hard floor take turns; neither trades
        self.assertTrue(asked)
        self.assertTrue(bot.state["fstat"].get("stale_block"))

    def test_fresh_or_missing_data_trades(self):
        for ages in ((20.0, 100.0), (None, None)):
            _bot, opened, _ = self.run_bot(ages)
            self.assertEqual(len(opened), 1, ages)

    def test_limit(self):
        self.assertEqual(ab.HARD_STALE_S, 300)


if __name__ == "__main__":
    unittest.main()

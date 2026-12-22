"""B658 (owner 22 Dec 12:34 "60% करो"): vote share 60%, no re-entry block (rr counted), board never shows/places the pull-back price,
phone Home cache hashing off the UI thread."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
import wv_engine as wv  # noqa: E402
from test_b318_auto_bot import ts  # noqa: E402


class B658(unittest.TestCase):
    def test_settings(self):
        self.assertEqual(wv.WV_SHARE, 60.0)
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn('DIR_RECENT_BLOCK = os.environ.get("BOTKING_DIR_RECENT", "0") == "1"', src)   # live default: off
        self.assertIn('NO_DEEP_WAIT = os.environ.get("BOTKING_NO_DEEP_WAIT", "1") != "0"', src)   # live default: on

    def test_report_lines(self):
        js = [{"t": ts(10, 0), "wv": 65.0, "exit": {"pnl": 400.0}}, {"t": ts(10, 30), "wv": 80.0, "rr": 1, "exit": {"pnl": -200.0}},
              {"t": ts(10, 40), "wv": 62.0, "rr": 1}]
        lines = ab.compact_lines(js, [], [], ts(9, 0))
        self.assertIn("WB|60-70 सौदे2|बंद1|जीते1|+400", lines)
        self.assertIn("RR|दोबारा सौदे2|बंद1|जीते0|-200", lines)

    def test_code(self):
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn('_want_wait = False if (NO_DEEP_WAIT or SIG_LIMIT) else', src)
        self.assertIn('w0 = None if (NO_DEEP_WAIT or SIG_LIMIT) else', src)
        self.assertIn('if _rr and DIR_RECENT_BLOCK:', src)
        self.assertIn('("सलाह कमज़ोर (%d%%)" % pct) if NO_DEEP_WAIT', src)
        mn = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn("sig,ok=await asyncio.to_thread(_work)", mn)
        self.assertIn("await asyncio.sleep(30)   # B658", mn)


if __name__ == "__main__":
    unittest.main()

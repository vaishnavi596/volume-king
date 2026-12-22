"""B656: a fresh chain with no measurable OI direction clears the old O lean (BSE showed O 1322 s old at 10:34 although its chain had just been read)."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as r  # noqa: E402


class OFlat(unittest.TestCase):
    def test_fresh_flat_chain_clears_old_lean(self):
        st = {"oi": {"BSE": {"bullish": 70, "bearish": 30, "t": 100}}}
        self.assertFalse(r.oi_result_apply(st, "BSE", {"reason": "OI change too small to measure direction"}, True, 1400))
        self.assertNotIn("BSE", st["oi"])
        self.assertEqual(st["oi_flat_t"], 1400)

    def test_failed_fetch_keeps_old_lean(self):
        st = {"oi": {"BSE": {"bullish": 70, "bearish": 30, "t": 100}}}
        self.assertFalse(r.oi_result_apply(st, "BSE", None, False, 1400))
        self.assertEqual(st["oi"]["BSE"]["t"], 100)

    def test_new_lean_stored(self):
        st = {"oi": {}, "oi_why": {"BSE": "OI"}}
        self.assertTrue(r.oi_result_apply(st, "BSE", {"bullish": 40, "bearish": 60}, True, 1500))
        self.assertEqual((st["oi"]["BSE"]["bullish"], st["oi"]["BSE"]["t"], st["oi_ok_t"]), (40, 1500, 1500))
        self.assertNotIn("BSE", st["oi_why"])

    def test_loop_uses_helper(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertIn('if oi_result_apply(BOX_STATE, name, snap, sink.get("metrics") is not None, got):', src)   # B662: got = when Dhan answered


if __name__ == "__main__":
    unittest.main()

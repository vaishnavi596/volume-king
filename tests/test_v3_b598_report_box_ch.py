"""B598 (owner 16 Dec "रिपोर्ट सुधार बनाओ"): report only - M box measured from its h30 lean (still not a vote), 5-day HX box table,
CH line shows the oldest index chain during today's market (runner's 5-minute sample)."""
import json
import pathlib
import tempfile
import unittest

import auto_bot
import server_report as sr

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
DAY0 = 1797186600   # Mon 14 Dec 2026 00:00 IST


class B598(unittest.TestCase):
    def test_m_measured_not_voted(self):
        row = {"T": {"b": 60, "s": 40}, "C": {"b": 40, "s": 60}, "F": {"b": 55, "s": 45}, "O": {"b": 52, "s": 48},
               "M": {"h30": {"b": 30, "s": 70, "lean": "bear"}, "h60": {"b": 60, "s": 40}}}
        self.assertEqual(auto_bot.box_leans(row)["M"], -1)
        d, pct, n = auto_bot.box_confidence(row)
        self.assertEqual(n, 4)   # M still not counted in the vote

    def test_box_hits(self):
        dec = [{"k": "d", "t": DAY0 + 1, "o15": 0.1, "bx": {"M": 1, "O": -1}}, {"k": "d", "t": DAY0 + 2, "o15": -0.2, "bx": {"M": -1, "O": -1}},
               {"k": "d", "t": DAY0 + 3, "o15": 0.01, "bx": {"M": 1}}]
        self.assertEqual(auto_bot.box_hits_day(dec, DAY0), {"M": [2, 2], "O": [2, 1]})

    def test_hx_table(self):
        with tempfile.TemporaryDirectory() as d:
            out = sr._days_update(d, "2026-12-17", {}, {"X": {"T": [100, 54], "M": [50, 21], "O": [200, 114]}})
            self.assertIn("HX|दिन|T|C|M|F|O|D (सही%/नमूने)", out)   # B608: D (delta) added
            self.assertIn("HX|12-17|54/100|-|42/50|-|57/200|-", out)

    def test_hx_absent_without_data(self):
        with tempfile.TemporaryDirectory() as d:
            out = sr._days_update(d, "2026-12-17", {}, {})
            self.assertFalse(any(l.startswith("HX|") for l in out))

    def test_ch_market_max(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            rows = [{"t": DAY0 + 10 * 3600, "ch": [40, 90, None]}, {"t": DAY0 + 10 * 3600 + 300, "ch": [120, 60, 30]}, {"t": DAY0 + 11 * 3600, "av": 300}]
            (p / "ram-hist.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            (p / "chains-latest.json").write_text(json.dumps({"rows": {"NIFTY": {"t": DAY0 + 19 * 3600}}}))
            line = sr._ch_line(d, DAY0 + 19 * 3600 + 30)
            self.assertEqual(line, "CH|NF 30s|BN -|SX -|बाज़ार max NF 120s@10:05 BN 90s@10:00 SX 30s@10:05")

    def test_ch_without_samples_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sr._ch_line(d, DAY0 + 3600), "CH|NF -|BN -|SX -")

    def test_runner_samples_chain_ages(self):
        self.assertIn('row["ch"] = [int(now - c["t"])', RUN)
        self.assertIn('555 <= _d.hour * 60 + _d.minute <= 930', RUN)


if __name__ == "__main__":
    unittest.main()

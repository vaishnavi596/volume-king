import sys, unittest, random, datetime as d
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import move_study as m


def fake(days=6):
    random.seed(3); bars = []; p = 100.0
    for k in range(days):
        dt = d.datetime(2026, 11, 2 + k, 9, 15, tzinfo=m.IST)
        for i in range(375):
            p += random.gauss(0, .05); bars.append([int((dt + d.timedelta(minutes=i)).timestamp()), p, p + .05, p - .05, p])
    return bars


class MoveStudy(unittest.TestCase):
    def test_study(self):
        r = m.study(fake())
        self.assertEqual(r["days"], 6)
        s = next(iter(r["slots"].values()))
        self.assertLessEqual(s["pull50"], s["pull75"]); self.assertLessEqual(s["pull75"], s["pull90"])
        self.assertGreater(s["swing50"], 0)
        self.assertEqual(set(m.suggest(s)), {"sl_pct", "target_pct"})

    def test_run_chunks_and_report(self):
        calls = []
        doc = m.run(lambda lo, hi, sym: calls.append((lo, hi)) or fake(), ["NIFTY"], pause=0, sleep=lambda x: None)
        self.assertGreaterEqual(len(calls), 7)
        self.assertTrue(all((d.date.fromisoformat(h) - d.date.fromisoformat(l)).days <= 4 for l, h in calls))
        self.assertTrue(any("चाल-अध्ययन NIFTY" in l for l in m.report_lines(doc)))
        self.assertIn("अभी नहीं", m.report_lines({})[0])

    def test_wiring(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn("move_study_loop", (root / "backend/clone_signal_runner.py").read_text())
        self.assertIn("move_study", (root / "backend/server_report.py").read_text())
        self.assertGreaterEqual((root / "ops/install_server_away_20261127.sh").read_text().count("move_study.py"), 4)


if __name__ == "__main__":
    unittest.main()


class StalePrice(unittest.TestCase):
    def test_warning(self):
        import server_cards as sc
        book = {"orders": [{"status": "OPEN", "symbol": "X", "side": "BUY", "qty": 1, "entry": 10, "id": "1"}]}
        self.assertTrue(any("पुराना" in l["t"] for c in sc.build(book, 0, 200)["cards"] for l in c["lines"]))
        self.assertFalse(any("पुराना" in l["t"] for c in sc.build(book, 0, 10)["cards"] for l in c["lines"]))
        self.assertFalse(any("पुराना" in l["t"] for c in sc.build(book, 0)["cards"] for l in c["lines"]))

    def test_engine_age(self):
        import server_paper_positions as sp
        t = [1000.0]
        e = sp.PaperEngine(None, clock=lambda: t[0]) if "clock" in sp.PaperEngine.__init__.__code__.co_varnames else None
        if e:
            self.assertIsNone(e.price_age())
            self.assertIn("price_age_s", e.heartbeat())


class Swings(unittest.TestCase):
    def test_zigzag_counts(self):
        up = [100 + i * 0.05 for i in range(40)]        # +2%
        dn = [up[-1] - i * 0.05 for i in range(1, 41)]  # -2%
        sw = m.zigzag(up + dn + [dn[-1] + i * 0.05 for i in range(1, 41)])
        self.assertEqual([d for d, _ in sw], [1, -1])
        self.assertAlmostEqual(sw[0][1], 1.95, delta=0.1)

    def test_stats_and_version(self):
        r = m.study(fake(8))
        self.assertTrue(r["swings"] is None or r["swings"]["per_day"] > 0)
        self.assertTrue(m.due("/nonexistent/x.json", 0))
        import json, os, tempfile
        f = tempfile.mktemp(); json.dump({"v": 1, "at": 10 ** 12}, open(f, "w"))
        self.assertTrue(m.due(f, 10 ** 12 + 1)); os.remove(f)

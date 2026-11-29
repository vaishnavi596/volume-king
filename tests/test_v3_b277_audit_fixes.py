import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as r  # noqa: E402
from server_paper_positions import PaperEngine  # noqa: E402

GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text()


class AuditFixes(unittest.TestCase):
    def test_advice_covers_every_open_order_not_just_the_last_hundred(self):
        e = PaperEngine()
        ids = [e.open("S%d" % i, "BUY", 1, 100.0, 95.0, 110.0)["id"] for i in range(100)]
        for pid in ids[80:]:
            e.close(pid, 100.0)
        for i in range(20):
            e.open("N%d" % i, "BUY", 1, 100.0, 95.0, 110.0)
        in_state = sum(1 for p in e.state()["positions"] if p["status"] == "OPEN")
        self.assertEqual(len(e.open_positions()), 100)
        self.assertLess(in_state, 100)                               # state() is capped at 100 rows and misses open orders...
        seg = GW[GW.index("def advise_all"):GW.index('@app.get("/clone-v2/paper/advice")')]
        self.assertIn("paper.open_positions()", seg)
        self.assertNotIn('paper.state()["positions"]', seg)

    def test_quote_file_is_parsed_once_per_change(self):
        seg = GW[GW.index("def server_quote_price"):GW.index("def paper_fast_once")]
        self.assertIn('quote_cache["mt"] != mt', seg)

    def test_advice_journal_is_bounded(self):
        self.assertIn("400_000", GW)
        self.assertIn("[-1500:]", GW)

    def test_copy_survives_a_dict_being_changed_by_another_thread(self):
        class Flaky(dict):
            calls = 0
            def keys(self):
                return super().keys()
            def __iter__(self):
                Flaky.calls += 1
                if Flaky.calls < 3:
                    raise RuntimeError("dictionary changed size during iteration")
                return super().__iter__()
        d = Flaky(a=1)
        self.assertEqual(r._copy(d), {"a": 1})


if __name__ == "__main__":
    unittest.main()

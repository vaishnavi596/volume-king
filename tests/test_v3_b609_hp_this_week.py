"""B609 (owner 18 Dec "ओके"): the HP line showed 4 weeks / 4 months added up and the gross P&L (n288 -77754 for both);
now it is only this week / this month, net after fees - the same basis as HS."""
import pathlib
import sys
import unittest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "backend"))
SRC = (R / "src" / "main.py").read_text(encoding="utf-8")


class HpThisWeek(unittest.TestCase):
    def test_phone_asks_one_bucket_and_uses_net(self):
        self.assertIn('desk_fetch("paper_report",_per,1,desk_cache.get("mode"))', SRC)
        self.assertNotIn('desk_fetch("paper_report",_per,4,', SRC)
        self.assertIn('"%s %s n%d w%d l%d नेट %+.0f"', SRC)

    def test_server_newest_bucket_first_with_net(self):
        from server_paper_positions import PaperEngine as PaperPositions
        import inspect
        src = inspect.getsource(PaperPositions.report)
        self.assertIn("sorted(out, reverse=True)[:days]", src)
        self.assertIn('d["net"] = round(d["net"]', src)


if __name__ == "__main__":
    unittest.main()

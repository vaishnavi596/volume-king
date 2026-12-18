import pathlib, unittest
SRC = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")


class WatchFold(unittest.TestCase):
    def test_watch_cards_use_one_open_fold_not_remembered(self):
        self.assertIn("watch_open=[None]", SRC)
        self.assertIn("watch_open[0]=None if watch_open[0]==s else s", SRC)
        self.assertIn("visible=(watch_open[0]==sym or (watch_all[0] and sym not in watch_shut))", SRC)   # B612: open-all
        self.assertEqual(SRC.count("watch_fold_tile(sym,"), 3)
        self.assertNotIn('ft.ExpansionTile(title=ft.Text("T C F O M S • चाल"', SRC)
        self.assertIn("watch_row_cells.clear();pulse_bars.clear();watch_fold.clear()", SRC)

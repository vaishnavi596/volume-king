"""Batch 4: fixed market index cards belong to Dashboard, not equity Watchlist."""
import pathlib
import unittest

SOURCE = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")

class IndexPlacementTest(unittest.TestCase):
    # B315: removed — guarded code deleted (old phone-fed Home index panels)

    def test_watchlist_no_longer_renders_fixed_indices(self):
        watch = SOURCE.split("    def watchlist():", 1)[1].split("    symbol=ft.Dropdown(", 1)[0]
        self.assertNotIn("index_cards", watch)
        self.assertNotIn("index_symbols=", watch)
        self.assertIn("watch_list]", watch)

if __name__ == "__main__":
    unittest.main()

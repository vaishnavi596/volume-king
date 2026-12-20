import pathlib, unittest
SRC = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()

class CompactUiContract(unittest.TestCase):
    def test_dense_layout_always_on(self):   # B601 (owner 16 Dec): dense always, switch removed
        self.assertNotIn('prefs.get("compact_ui",True)', SRC)
        self.assertIn('"bot_position","compact_ui"}', SRC)   # an old saved value still loads harmlessly

    def test_four_text_sizes_and_no_switch(self):
        self.assertIn("return (12 if size<=11 else 14 if size<=14 else 15 if size<=18 else 19)+TEXT_SCALES", SRC)
        self.assertNotIn("max(12,round(size*0.88))", SRC)
        self.assertNotIn("Compact view (smaller text, tighter spacing)", SRC)

class NewsHistCueContract(unittest.TestCase):
    def test_news_cue_is_hist_and_not_voted(self):
        self.assertIn('"N HIST B"', SRC)
        self.assertIn("headline cue • not voted", SRC)

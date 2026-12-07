import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from server_paper_positions import PaperEngine, LIVE_ORDERS_ENABLED  # noqa: E402

GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text()


class Audit(unittest.TestCase):
    def test_entry_source_is_kept_on_the_position(self):
        e = PaperEngine()
        p = e.open("SBIN", "BUY", 10, 1327.0, 1300.0, 1400.0,
                   {"entry_source": "SERVER_QUOTE", "entry_price_at": 1795880000.0, "phone_entry": 1326.5, "junk": 1})
        self.assertEqual(p["entry_source"], "SERVER_QUOTE")
        self.assertEqual(p["phone_entry"], 1326.5)
        self.assertNotIn("junk", p)
        self.assertEqual(p["entry"], 1327.0)

    def test_open_without_meta_still_works_and_live_is_off(self):
        e = PaperEngine()
        self.assertNotIn("entry_source", e.open("ITC", "SELL", 1, 100.0, 105.0, 90.0))
        self.assertFalse(LIVE_ORDERS_ENABLED)


class Wiring(unittest.TestCase):
    def test_server_price_fills_and_gap_is_checked(self):
        for text in ("def server_quote_price", "PAPER_MAX_PHONE_GAP = 0.015", '"entry_source": "SERVER_QUOTE"',
                     "more than 1.5%", "if not data.get(\"market_open\")", "time.time() - at > max_age"):
            self.assertIn(text, GW)

    def test_fast_check_uses_server_quotes_not_dhan(self):
        block = GW[GW.index("def paper_fast_once"):GW.index("def paper_fast_loop")]
        self.assertNotIn("batch_quote", block)
        self.assertNotIn("provider()", block)
        self.assertIn("time.sleep(1 if ws_feed[\"obj\"] is not None else 3)", GW[GW.index("def paper_fast_loop"):GW.index("def paper_poll_once")])   # B440: 1 s with live ticks
        self.assertIn('target=paper_fast_loop', GW)

    def test_slow_dhan_poll_skips_names_the_server_prices(self):
        self.assertIn("x in known and not server_quote_price(x)", GW)


if __name__ == "__main__":
    unittest.main()

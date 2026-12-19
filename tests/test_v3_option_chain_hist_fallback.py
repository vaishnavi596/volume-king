import re
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")


class OptionChainHistFallbackContract(unittest.TestCase):
    def setUp(self):
        i = SRC.index("def option_chain_preview")
        self.body = SRC[i:i + 6000]

    def test_uses_exact_symbol_expiry_last_good(self):
        self.assertIn('market_store.get("option_context_last_good","Dhan",chain_symbol.value,preview_expiry)', self.body)

    def test_hist_label_is_not_live_and_signals_wait(self):
        self.assertIn("पुरानी चेन • Dhan की आख़िरी सेव", self.body)
        self.assertIn("लाइव नहीं • संकेत: रुकें", self.body)   # B622e: Hindi

    def test_saved_chain_must_match_symbol_expiry_and_be_available(self):
        self.assertIn('saved.get("symbol") == chain_symbol.value', self.body)
        self.assertIn('saved.get("expiry") == preview_expiry', self.body)
        self.assertIn('saved_context.get("available")', self.body)

    def test_live_path_still_requires_connection(self):
        self.assertIn("dhan_feed.connected", self.body)


if __name__ == "__main__":
    unittest.main()


class ClosedMarketMessageContract(unittest.TestCase):
    def test_closed_market_refresh_message_is_not_a_login_error(self):
        self.assertIn("REFRESH BLOCKED • market closed: HIST cache only", SRC)
        self.assertIn("current Dhan login required.", SRC)  # open-market wording kept

    def test_quote_check_button_is_labelled_test_only(self):
        self.assertIn("Check Clone B3 Dhan Quotes (test only)", SRC)
        self.assertIn("does not switch the app to LIVE", SRC)


class RememberedExpiryContract(unittest.TestCase):
    def test_blank_expiry_uses_remembered_unexpired_listed_expiry(self):
        i = SRC.index("def matching_option_context_for_symbol")
        body = SRC[i:i + 4500]
        self.assertIn('prefs.get("option_expiry")', body)
        self.assertIn("remembered>=", body)
        self.assertIn('saved.get("expiry")==listed', body)


class OptionChainAutoLoadContract(unittest.TestCase):
    def test_opening_options_tab_triggers_paced_refresh(self):
        i = SRC.index("    def render_page(i):")
        body = SRC[i:i + 4500]
        self.assertIn("changed and i==1", body)
        self.assertIn("page.run_task(refresh_selected_options)", body)
        self.assertIn("not option_feed_busy[0]", body)

    def test_preview_uses_remembered_expiry_when_control_blank(self):
        i = SRC.index("def option_chain_preview")
        self.assertIn("preview_expiry", SRC[i:i + 3500])

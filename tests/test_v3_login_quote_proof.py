import unittest
from types import SimpleNamespace
from pathlib import Path
import sys
# B621: the phone-side gateway lives in src/; a test run in the same process may have put backend/ first (backend has its own
# clone_v2_gateway.py), so load the src one explicitly - shard contents change when a test file is added.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
if not hasattr(sys.modules.get("clone_v2_gateway"), "CloneDhanReadOnly"):
    sys.modules.pop("clone_v2_gateway", None)
from clone_v2_gateway import CloneDhanReadOnly, QuotePriceBatch, observed_quote_fields
from server_feed import FeedError

class LoginQuoteProofTests(unittest.TestCase):
    def test_actual_quote_batch_subclass_accepted(self):
        gateway=SimpleNamespace(connected=True)
        feed=CloneDhanReadOnly(gateway)
        proof=QuotePriceBatch()
        proof["NIFTY"]=25000.0
        import time
        proof.trade_timestamps["NIFTY"]=time.time()-1
        feed.activate_with_quote(proof)
        self.assertTrue(feed.connected)
        self.assertEqual(observed_quote_fields(proof,"NIFTY")["timestamp_origin"],"DHAN_QUOTE_LAST_TRADE_TIME")
        for invalid in ({}, {"NIFTY":True},{"NIFTY":float("nan")},{"NIFTY":-1},{"":20}):
            with self.assertRaises(FeedError):
                feed.activate_with_quote(invalid)
            self.assertFalse(feed.connected)
        gateway.connected=False
        with self.assertRaises(FeedError):
            feed.activate_with_quote(proof)
    def test_login_timestamp_wiring(self):
        source=(Path(__file__).resolve().parents[1]/"src/main.py").read_text()
        self.assertIn("**observed_quote_fields(proof,symbol)",source)
        self.assertIn("BK-LOGIN-QUOTE-001",source)

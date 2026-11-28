import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from snapshot_store import SnapshotStore  # noqa: E402
import clone_v2_gateway as gw  # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


class SnapshotKind(unittest.TestCase):
    def test_server_boxes_record_rules(self):
        ok = {"at": 1795880108, "rows": {"SBIN": {"T": {"b": 50, "s": 50}}}}
        self.assertTrue(SnapshotStore.valid("server_boxes", ok))
        self.assertFalse(SnapshotStore.valid("server_boxes", {"at": 1, "rows": {}}))
        self.assertFalse(SnapshotStore.valid("server_boxes", {"at": "x", "rows": {"A": {}}}))
        self.assertFalse(SnapshotStore.valid("server_boxes", {"rows": {"A": {}}}))
        self.assertFalse(SnapshotStore.valid("server_boxes", {"at": 1, "rows": {str(i): {} for i in range(81)}}))


class ClientMethods(unittest.TestCase):
    def make(self, reply):
        client = gw.CloneV2Gateway.__new__(gw.CloneV2Gateway) if hasattr(gw, "CloneV2Gateway") else None
        self.assertIsNotNone(client)
        client._paper_call = lambda method, path, body=None: reply
        return client

    def test_boxes_and_quotes_return_only_real_tables(self):
        good = {"ok": True, "rows": {"SBIN": {}}, "at": 1}
        c = self.make(good)
        self.assertEqual(c.server_boxes(), good)
        self.assertEqual(c.server_quotes(), good)
        for bad in ({"ok": False, "reason": "X"}, {"ok": True, "rows": {}}, {"ok": True}):
            c = self.make(bad)
            self.assertIsNone(c.server_boxes())
            self.assertIsNone(c.server_quotes())

    def test_paths_are_read_only_snapshots(self):
        src = (ROOT / "src" / "clone_v2_gateway.py").read_text()
        self.assertIn('"snapshot/boxes","snapshot/quotes"', src)
        self.assertIn('path.startswith(("signals/","snapshot/"))', src)


class AppContract(unittest.TestCase):
    def test_server_only_fills_empty_boxes(self):
        block = MAIN[MAIN.index("# B265: the phone's own number always wins"):MAIN.index("# A missing engine remains WAIT regardless")]
        self.assertIn("not valid", block)                       # own valid value is never replaced
        self.assertIn('label.startswith(short+" WAIT")', block)
        self.assertIn("srv_tag()", block)                       # every server number carries 'सर्वर HH:MM'
        self.assertIn('market_display_mode")!="LIVE_ONLY"', block)

    def test_stale_server_table_is_not_used(self):
        self.assertIn("age<=(300 if t.get(\"market_open\") else 21600)", MAIN)

    def test_m_box_uses_server_only_when_empty(self):
        self.assertIn('if m_text=="6  —"', MAIN)

    def test_pollers_started_and_cached_on_phone(self):
        self.assertIn("page.run_task(server_boxes_poll)", MAIN)
        self.assertIn("page.run_task(server_quotes_poll)", MAIN)
        self.assertIn('market_store.put,"server_boxes",("latest",)', MAIN)
        self.assertIn('market_store.get,"server_boxes","latest"', MAIN)

    def test_price_is_fallback_only(self):
        self.assertIn('(srv_price(sym) or "—")', MAIN)
        self.assertIn("0<=time.time()-at<=(30 if q.get(\"market_open\") else 21600)", MAIN)

    def test_doctor_reports_server_table(self):
        self.assertIn('"server_table":srv_table_summary()', MAIN)
        self.assertIn('"code":"BK-DOC-SRVTBL-001"', MAIN)

    def test_no_order_path_added(self):
        block = MAIN[MAIN.index("async def server_boxes_poll"):MAIN.index("async def paper_heartbeat_poll")]
        self.assertNotIn("paper_open", block)
        self.assertNotIn("order", block.lower())


if __name__ == "__main__":
    unittest.main()

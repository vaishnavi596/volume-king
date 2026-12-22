import pathlib, tempfile, unittest, sys
R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "src"))
SRC = (R / "src" / "main.py").read_text(encoding="utf-8")
GW = (R / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
from snapshot_store import SnapshotStore

class OpenWithLastData(unittest.TestCase):
    def test_phone_keeps_and_restores_last_desk_copy(self):
        self.assertIn("page.run_task(desk_disk_keeper)", SRC)
        self.assertIn('market_store.put("desk_last",("latest",)', SRC)   # B658: the put runs inside the off-thread _work
        self.assertIn('desk_cache["from_disk"]=float(saved["saved"])', SRC)
        self.assertIn('desk_host("disk_age",disk_age_note)', SRC)
        self.assertIn("पिछला डेटा • %s का • ताज़ा हो रहा है", SRC)
        self.assertEqual(SRC.count("if desk_old("), 2)   # B622d: picks no longer use the phone-copy exemption

    def test_first_prices_without_60s_wait(self):
        self.assertIn('await asyncio.sleep(1.5 if _quick else (4 if q.get("market_open") else 60))', SRC)

    def test_store_accepts_only_the_desk_shape(self):
        with tempfile.TemporaryDirectory() as d:
            st = SnapshotStore(pathlib.Path(d) / "c.json")
            self.assertTrue(st.put("desk_last", ("latest",), {"saved": 1.0, "data": {"cards": {"version": 1}, "quotes": {"rows": {}}}}))
            self.assertFalse(st.put("desk_last", ("latest",), {"saved": 1.0, "data": {"other": {}}}))
            self.assertEqual(st.get("desk_last", "latest")["data"]["cards"]["version"], 1)

    def test_server_report_keeps_250mb_in_market(self):
        self.assertIn('"BOTKING_REPORT_MIN_AV_MARKET_MB", "250")) if regular_session_now()', GW)

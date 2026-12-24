import json
import os
import tempfile
import time
import unittest

import arm_watch


class ArmWatchTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_created_wins(self):
        with open(os.path.join(self.d, "arm-created.json"), "w") as f:
            json.dump({"id": "ocid1.instance.x", "ocpus": 1, "mem": 6, "at": int(time.time())}, f)
        st = arm_watch.status(home=self.d, journal=lambda: "should not be read")
        self.assertTrue(st["got"])
        self.assertIn("मिल गई", st["line"])
        self.assertNotIn("ocid1", st["line"])

    def test_last_file_fresh(self):
        now = time.time()
        with open(os.path.join(self.d, "arm-last.json"), "w") as f:
            json.dump({"at": int(now) - 100, "msg": "try 1 - no capacity (1x6)"}, f)
        st = arm_watch.status(now=now, home=self.d, journal=lambda: "")
        self.assertFalse(st["got"])
        self.assertIn("no capacity", st["line"])

    def test_old_last_file_falls_back_to_journal(self):
        now = 1797253200   # B672: a fixed Monday 18:30 IST - with the real clock this failed whenever the gate ran in market hours
        with open(os.path.join(self.d, "arm-last.json"), "w") as f:
            json.dump({"at": int(now) - 3600, "msg": "old"}, f)
        st = arm_watch.status(now=now, home=self.d, journal=lambda: "13 Dec 17:01:02 try 1 - no capacity (1x3)")
        self.assertIn("1x3", st["line"])
        self.assertNotIn("old", st["line"])

    def test_nothing_seen(self):
        st = arm_watch.status(now=1797253200, home=self.d, journal=lambda: "")   # B591: a Monday 18:30 IST, outside the market-hours pause
        self.assertFalse(st["got"])
        self.assertIn("कोई कोशिश नहीं", st["line"])

    def test_ids_hidden(self):
        self.assertEqual(arm_watch.clean("CREATED ocid1.instance.oc1.ap-mumbai-1.abc - 1 OCPU"), "CREATED [id] - 1 OCPU")

    def test_journal_runner_failure_is_quiet(self):
        def boom(*a, **k):
            raise FileNotFoundError("journalctl")
        self.assertEqual(arm_watch._journal_last(boom), "")

    def test_installer_and_gateway_wired(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        inst = open(os.path.join(root, "ops", "install_server_away_20261127.sh"), encoding="utf-8").read()
        self.assertIn('backend/arm_watch.py" -o', inst)
        self.assertIn('install -m 640 "$WORK/arm_watch.py"', inst)
        gw = open(os.path.join(root, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('_st["arm"] = _aw.cached()', gw)
        app = open(os.path.join(root, "src", "main.py"), encoding="utf-8").read()
        self.assertNotIn('arm.get("line")', app)   # B619 (owner 18 Dec): no always-on ARM line on Home; B671 (owner 23 Dec): only made / stopped / fault


if __name__ == "__main__":
    unittest.main()

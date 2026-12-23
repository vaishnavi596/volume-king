"""B671 (owner 23 Dec): the ARM ask shows on Home only when the machine is made, asking has stopped or there is a fault;
its counts are readable from the server; it never asks for a second machine. No Oracle call is made here (a fake oci module)."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import arm_watch as aw  # noqa: E402

FAKE = textwrap.dedent('''
    import os, types
    class ServiceError(Exception):
        def __init__(s, status, message): s.status, s.message = status, message
    exceptions = types.SimpleNamespace(ServiceError=ServiceError)
    config = types.SimpleNamespace(from_file=lambda p: {"tenancy": "t"})
    W = os.environ["FAKE_ARM"]
    def note(x): open(os.environ["FAKE_LOG"], "a").write(x + "\\n")
    R = lambda d: types.SimpleNamespace(data=d)
    class Compute:
        def __init__(s, c): pass
        def list_images(s, *a, **k):
            if W == "badkey": raise ServiceError(401, "NotAuthenticated")
            return R([types.SimpleNamespace(id="i", display_name="OL9", operating_system_version="9.6")])
        def list_instances(s, *a, **k):
            return R([types.SimpleNamespace(id="ocid1.instance.old", lifecycle_state="RUNNING", shape_config=types.SimpleNamespace(ocpus=1.0, memory_in_gbs=6.0))] if W == "already" else
                     [types.SimpleNamespace(id="x", lifecycle_state="TERMINATED")])
        def launch_instance(s, d):
            note("launch")
            if W == "full": raise ServiceError(500, "Out of host capacity.")
            if W == "busy": raise ServiceError(429, "Too many requests")
            if W == "denied": raise ServiceError(404, "NotAuthorizedOrNotFound")
            return R(types.SimpleNamespace(id="ocid1.instance.new"))
    class Net:
        def __init__(s, c): pass
        def list_subnets(s, c): return R([types.SimpleNamespace(id="s", display_name="pub", prohibit_public_ip_on_vnic=False, lifecycle_state="AVAILABLE")])
    class M:
        def __getattr__(s, n): return lambda **k: types.SimpleNamespace(**k)
    core = types.SimpleNamespace(ComputeClient=Compute, VirtualNetworkClient=Net, models=M())
''')


def ist(*a):
    return datetime(*a, tzinfo=aw.IST).timestamp()


class Script(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.mkdir(self.d + "/lib")
        Path(self.d, "lib", "oci.py").write_text(FAKE)
        Path(self.d, "k.pub").write_text("ssh-rsa x")

    def go(self, what):
        env = dict(os.environ, HOME=self.d, PYTHONPATH=self.d + "/lib", FAKE_ARM=what, FAKE_LOG=self.d + "/log", BOTKING_ARM_MARKET_PAUSE="0")
        return subprocess.run([sys.executable, str(ROOT / "ops" / "oci_arm_retry.py"), "--ssh-pub", self.d + "/k.pub", "--once"], env=env, capture_output=True, text=True, timeout=60)

    def j(self, n):
        return json.loads(Path(self.d, n).read_text())

    def launches(self):
        p = Path(self.d, "log")
        return p.read_text().count("launch") if p.exists() else 0

    def test_full_pool_is_counted(self):
        self.go("full"); self.go("full"); self.go("busy")
        tot = {}
        for r in self.j("arm-stats.json")["h"].values():
            for k, v in r.items():
                tot[k] = tot.get(k, 0) + v
        self.assertEqual(tot, {"cap": 2, "busy": 1})
        self.assertEqual(self.j("arm-last.json")["kind"], "busy")
        self.assertTrue(self.j("arm-stats.json")["bad_since"])
        self.go("full")
        self.assertIsNone(self.j("arm-stats.json")["bad_since"])

    def test_never_a_second_machine(self):
        self.assertEqual(self.go("ok").returncode, 0)
        self.assertEqual(self.launches(), 1)
        self.assertEqual(self.go("ok").returncode, 0)
        self.assertEqual(self.launches(), 1)
        self.assertEqual(self.j("arm-last.json")["kind"], "made")

    def test_machine_whose_answer_was_lost_is_found(self):
        self.go("already")
        self.assertEqual(self.launches(), 0)
        self.assertEqual(self.j("arm-created.json")["ocpus"], 1.0)

    def test_key_fault_before_the_ask_is_written(self):
        self.assertEqual(self.go("badkey").returncode, 4)
        self.assertEqual(self.j("arm-last.json")["kind"], "auth")
        self.assertEqual(self.j("arm-stats.json")["h"].popitem()[1], {"auth": 1})
        self.assertEqual(self.go("denied").returncode, 4)


class HomeLine(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def put(self, name, **k):
        Path(self.d, name).write_text(json.dumps(k))

    def st(self, now):
        return aw.status(now, home=self.d, journal=lambda: "")

    def test_normal_no_capacity_shows_nothing_but_report_has_counts(self):
        t = ist(2026, 12, 23, 18, 0)
        self.put("arm-last.json", at=t - 60, msg="try 1 - no capacity (1x6)", kind="cap")
        self.put("arm-stats.json", h={str(int(t) // 3600): {"cap": 9, "busy": 1}, str(int(t) // 3600 - 30): {"cap": 99}}, bad_since=None)
        s = self.st(t)
        self.assertEqual((s["home"], s["state"]), ("", "ok"))
        self.assertIn("24 घंटे में 10 कोशिश: जगह नहीं 9, 429 1", s["line"])

    def test_market_pause_is_silent_even_with_old_answer(self):
        self.put("arm-last.json", at=ist(2026, 12, 23, 9, 7), msg="try 1 - error 401 x", kind="auth")
        for h, m in ((9, 12), (12, 0), (15, 29)):
            self.assertEqual(self.st(ist(2026, 12, 23, h, m))["home"], "")
        self.put("arm-last.json", at=ist(2026, 12, 23, 9, 7), msg="try 1 - no capacity (1x6)", kind="cap")
        self.assertEqual(self.st(ist(2026, 12, 23, 15, 31))["home"], "")
        self.assertEqual(self.st(ist(2026, 12, 23, 16, 25))["home"], "")

    def test_stopped_after_an_hour_outside_the_pause(self):
        self.put("arm-last.json", at=ist(2026, 12, 23, 9, 7), msg="try 1 - no capacity (1x6)", kind="cap")
        s = self.st(ist(2026, 12, 23, 16, 35))
        self.assertEqual(s["state"], "stopped")
        self.assertIn("रुक गया", s["home"])
        self.assertIn("23 Dec 09:07", s["home"])

    def test_server_that_never_asked_is_silent(self):
        self.assertEqual(self.st(ist(2026, 12, 23, 18, 0))["home"], "")

    def test_faults(self):
        t = ist(2026, 12, 23, 20, 0)
        self.put("arm-last.json", at=t - 60, msg="try 1 - error 404 NotAuthorized")   # an older script without the kind word
        self.assertIn("इजाज़त नहीं", self.st(t)["home"])
        self.put("arm-last.json", at=t - 60, msg="try 1 - too many requests, waiting longer", kind="busy")
        self.put("arm-stats.json", h={}, bad_since=t - 1800)
        self.assertEqual(self.st(t)["home"], "")
        self.put("arm-stats.json", h={}, bad_since=t - 3 * 3600)
        self.assertIn("गड़बड़", self.st(t)["home"])
        t2 = ist(2026, 12, 23, 16, 0)   # the pause itself does not count as two bad hours
        self.put("arm-last.json", at=t2 - 60, msg="x", kind="net")
        self.put("arm-stats.json", h={}, bad_since=ist(2026, 12, 23, 9, 0))
        self.assertEqual(self.st(t2)["home"], "")

    def test_made(self):
        self.put("arm-created.json", id="ocid1.instance.x", ocpus=1, mem=6, at=ist(2026, 12, 23, 11, 0))
        s = self.st(ist(2026, 12, 23, 12, 0))
        self.assertTrue(s["got"])
        self.assertIn("मिल गई", s["home"])
        self.assertNotIn("ocid1", s["home"])


class Wired(unittest.TestCase):
    def test_action_is_read_only_and_masked(self):
        sh = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")
        a = sh[sh.index("  arm_status)"):sh.index("  disk_ram)")]
        for bad in (" start ", " enable ", " restart ", "daemon-reload", ".oci", "systemctl cat"):
            self.assertNotIn(bad, a)
        self.assertIn("ocid1", a)

    def test_home_uses_only_the_home_word(self):
        app = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn('arm.get("home")', app)
        self.assertNotIn('arm.get("line")', app)


if __name__ == "__main__":
    unittest.main()

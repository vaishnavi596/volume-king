"""B550 (owner 12 Dec): fresh APK 2.4.0 - the app reopens itself after an OTA, phone settings kept on the server."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import v3_native
import v3_prefs_sync
import app_prefs


def _read(*parts):
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


class PrefsSyncB550(unittest.TestCase):
    def test_payload_drops_secrets_and_private_marks(self):
        prefs = {"language": "hi", "paper_capital": 100000, "risk_pct": 2.0, "compact_watch": True,
                 "custom_watch": ["RELIANCE", "TCS"], "api_key": "x", "api_url": "https://s", "access_token": "t",
                 "pin": "123456", "_prefs_revision": 9, "_prefs_sync_done": 1, "server_access_key": "k", "obj": object()}
        out = v3_prefs_sync.payload(prefs)
        self.assertEqual(out, {"language": "hi", "paper_capital": 100000, "risk_pct": 2.0, "compact_watch": True,
                               "custom_watch": ["RELIANCE", "TCS"]})

    def test_restore_flag_and_digest(self):
        self.assertTrue(v3_prefs_sync.needs_restore_check({}))
        self.assertFalse(v3_prefs_sync.needs_restore_check({v3_prefs_sync.DONE_FLAG: 1}))
        self.assertEqual(v3_prefs_sync.digest({"a": 1, "b": 2}), v3_prefs_sync.digest({"b": 2, "a": 1}))
        self.assertEqual(v3_prefs_sync.restore_updates({"language": "hi", "dhan_token": "z"}), {"language": "hi"})
        self.assertEqual(v3_prefs_sync.restore_updates(None), {})

    def test_status_lines(self):
        self.assertIn("सर्वर पर रखी", v3_prefs_sync.status_line({"at": "12 Dec 21:40"}))
        self.assertIn("वापस", v3_prefs_sync.status_line({"restored": "21:41"}))


class ServerPrefsB550(unittest.TestCase):
    def test_clean_save_read(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "app-prefs.json")
        res = app_prefs.save(path, {"language": "hi", "ssk": "s", "secret_x": 1, "_r": 1, "watch": ["A"] * 400,
                                    "nested": {"a": 1, "token": "t"}}, now=100)
        self.assertTrue(res["saved"])
        back = app_prefs.read(path)
        self.assertEqual(back["t"], 100)
        self.assertEqual(back["prefs"]["language"], "hi")
        self.assertNotIn("ssk", back["prefs"]); self.assertNotIn("secret_x", back["prefs"]); self.assertNotIn("_r", back["prefs"])
        self.assertEqual(len(back["prefs"]["watch"]), 300)
        self.assertEqual(back["prefs"]["nested"], {"a": 1})

    def test_too_big_and_missing(self):
        with self.assertRaises(ValueError):
            app_prefs.clean({"k%d" % i: "x" * 500 for i in range(200)})
        self.assertEqual(app_prefs.read("/nonexistent/x.json"), {"prefs": {}, "t": 0})

    def test_routes_and_installer(self):
        gw = _read("backend", "clone_v2_gateway.py")
        self.assertIn('@app.get("/clone-v2/app/prefs")', gw)
        self.assertIn('@app.post("/clone-v2/app/prefs")', gw)
        inst = _read("ops", "install_server_away_20261127.sh")
        self.assertIn("backend/app_prefs.py", inst)
        self.assertIn('install -m 640 "$WORK/app_prefs.py" "$ROOT/app_prefs.py"', inst)
        client = _read("src", "clone_v2_gateway.py")
        self.assertIn('"app/prefs"', client)
        self.assertIn("def app_prefs_get", client); self.assertIn("def app_prefs_save", client)


class RestartB550(unittest.TestCase):
    def test_restart_version_gate(self):
        self.assertFalse(v3_native.restart_ok("2.3.345"))
        self.assertTrue(v3_native.restart_ok("2.4.0"))
        self.assertTrue(v3_native.restart_ok("2.4.1"))
        self.assertFalse(v3_native.restart_ok(""))

    def test_app_wiring(self):
        m = _read("src", "main.py")
        for k in ("def ota_resume_apply", "ota_resume_apply()   # B550", "async def prefs_sync_loop", "page.run_task(prefs_sync_loop)",
                  "b.restart_app()", "v3_prefs_sync.status_line(prefs_sync_state)"):
            self.assertIn(k, m)
        # the self-reopen is tried before the plain close
        self.assertLess(m.index("b.restart_app()"), m.index("try:b.exit_app();return"))

    def test_native_helper_files(self):
        base = ("flutter_ext", "botking_installer")
        dart = _read(*base, "lib", "src", "installer.dart")
        self.assertIn('case "restart":', dart); self.assertIn('MethodChannel("botking_restart")', dart)
        pub = _read(*base, "pubspec.yaml")
        self.assertIn("pluginClass: BotkingRestartPlugin", pub)
        java = _read(*base, "android", "src", "main", "java", "com", "botking", "installer", "BotkingPhoenixActivity.java")
        self.assertIn("killProcess", java); self.assertIn("FLAG_ACTIVITY_CLEAR_TASK", java)
        man = _read(*base, "android", "src", "main", "AndroidManifest.xml")
        self.assertIn('android:process=":phoenix"', man)

    def test_apk_workflow(self):
        wf = _read(".github", "workflows", "v3-b550-master-apk.yml")
        self.assertIn("--build-number 400 --build-version 2.4.0", wf)
        self.assertIn('TAG="master-v2.4.0"', wf)
        self.assertIn("B3_EXACT_SHA_PASS", wf)
        self.assertIn("botking_owner", wf)


if __name__ == "__main__":
    unittest.main()

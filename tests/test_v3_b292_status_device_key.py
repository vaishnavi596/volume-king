"""B292: /clone-v2/status (the app's connect handshake) accepts a CLONE phone's own device key; before, only the master key passed,
so a clone showed 'Clone V2 server access denied' even with a valid key."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "backend")]
try:
    from fastapi.testclient import TestClient
except Exception:  # pragma: no cover
    TestClient = None

MASTER = "M" * 40


class Wiring(unittest.TestCase):
    def test_status_uses_authorized(self):
        with open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8") as fh:
            g = fh.read()
        i = g.index('@app.get("/clone-v2/status")')
        seg = g[i:i + 900]
        self.assertIn("authorized(x_botking_key)", seg)
        self.assertNotIn("hmac.compare_digest", seg)


@unittest.skipIf(TestClient is None, "fastapi not installed")
class Routes(unittest.TestCase):
    def test_device_key_connects_and_disabled_is_named(self):
        d = tempfile.mkdtemp()
        os.environ["BOTKING_CLONE_DEVICES_FILE"] = os.path.join(d, "d.json")
        os.environ["BOTKING_PIN_FILE"] = os.path.join(d, "pin.json")
        import importlib.util
        spec = importlib.util.spec_from_file_location("backend_gateway_b292", os.path.join(ROOT, "backend", "clone_v2_gateway.py"))
        g = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = g
        spec.loader.exec_module(g)
        c = TestClient(g.create_app(key_bytes=MASTER.encode()))
        H = {"X-BotKing-Key": MASTER}
        self.assertEqual(c.get("/clone-v2/status").status_code, 403)
        self.assertEqual(c.get("/clone-v2/status", headers={"X-BotKing-Key": "q" * 40}).status_code, 403)
        self.assertEqual(c.get("/clone-v2/status", headers=H).status_code, 200)
        code = c.post("/clone-v2/devices/code", json={"name": "Bhai"}, headers=H).json()["code"]
        dev = c.post("/clone-v2/devices/redeem", json={"code": code}).json()
        D = {"X-BotKing-Key": dev["device_key"]}
        r = c.get("/clone-v2/status", headers=D)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["authenticated"])
        c.post("/clone-v2/devices/set", json={"id": dev["device_id"], "enabled": False}, headers=H)
        r = c.get("/clone-v2/status", headers=D)
        self.assertEqual((r.status_code, r.json()["detail"]), (403, "DEVICE_DISABLED"))


if __name__ == "__main__":
    unittest.main()

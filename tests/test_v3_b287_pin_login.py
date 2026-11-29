"""B287 mobile + 6-digit PIN login: hashed PIN, revocable master-role session, lockout, SSK never returned."""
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
import pin_login as pl  # noqa: E402

MASTER = "M" * 40
MOB = "9876543210"


def vault(t):
    return pl.PinVault(os.path.join(tempfile.mkdtemp(), "pin.json"), clock=lambda: t[0])


class Vault(unittest.TestCase):
    def setUp(self):
        self.t = [1_800_000_000.0]
        self.v = vault(self.t)

    def test_rules_for_mobile_and_pin(self):
        for bad in ("12345", "1234567", "abcdef", "111111", "123456", ""):
            with self.assertRaises(pl.PinInvalid):
                self.v.set_pin(MOB, bad)
        with self.assertRaises(pl.PinInvalid):
            self.v.set_pin("12345", "482913")
        self.assertEqual(pl.clean_mobile("+91 98765-43210"), MOB)
        self.assertEqual(pl.clean_mobile("098765 43210"), MOB)

    def test_login_ok_wrong_and_hashes_only(self):
        self.v.set_pin(MOB, "482913")
        out = self.v.login("+91 9876543210", "482913", "Redmi")
        self.assertTrue(out["key"].startswith("bks_"))
        self.assertEqual(out["role"], "master")
        self.assertIsNotNone(self.v.check(out["key"]))
        self.assertIsNone(self.v.login(MOB, "000111"))
        self.assertIsNone(self.v.login("9000000000", "482913"))          # unknown mobile = same answer
        raw = open(self.v.path).read()
        for secret in ("482913", out["key"], MOB):
            self.assertNotIn(secret, raw)

    def test_lockout_doubles_and_clears(self):
        self.v.set_pin(MOB, "482913")
        for _ in range(5):
            self.assertIsNone(self.v.login(MOB, "111222"))
        with self.assertRaises(pl.PinLocked) as e:
            self.v.login(MOB, "482913")                                  # even the right PIN is refused while locked
        self.assertEqual(e.exception.seconds, 1800)
        self.t[0] += 1801
        for _ in range(5):
            self.assertIsNone(self.v.login(MOB, "111222"))
        with self.assertRaises(pl.PinLocked) as e:
            self.v.login(MOB, "482913")
        self.assertEqual(e.exception.seconds, 3600)
        self.t[0] += 3601
        self.assertIsNotNone(self.v.login(MOB, "482913"))
        for _ in range(5):
            self.assertIsNone(self.v.login(MOB, "111222"))
        with self.assertRaises(pl.PinLocked) as e:
            self.v.login(MOB, "482913")
        self.assertEqual(e.exception.seconds, 1800)                      # success reset the doubling

    def test_global_limit_across_mobiles(self):
        for i in range(pl.GLOBAL_MAX_FAILS):
            self.v.login("90000000%02d" % i, "482913")
        with self.assertRaises(pl.PinLocked):
            self.v.login(MOB, "482913")

    def test_reset_revoke_remove_and_restart(self):
        self.v.set_pin(MOB, "482913")
        a = self.v.login(MOB, "482913", "A")
        b = self.v.login(MOB, "482913", "B")
        v2 = pl.PinVault(self.v.path, clock=lambda: self.t[0])           # survives restart
        self.assertIsNotNone(v2.check(a["key"]))
        v2.revoke(a["session_id"])
        self.assertIsNone(v2.check(a["key"]))
        self.assertIsNotNone(v2.check(b["key"]))
        v2.set_pin(MOB, "735018")                                         # reset signs the mobile out
        self.assertIsNone(v2.check(b["key"]))
        self.assertIsNotNone(v2.login(MOB, "735018"))
        v2.remove_mobile(MOB)
        self.assertIsNone(v2.login(MOB, "735018"))

    def test_limits(self):
        for i in range(pl.MAX_MOBILES):
            self.v.set_pin("98765432%02d" % i, "482913")
        with self.assertRaises(pl.PinInvalid):
            self.v.set_pin("9111111111", "482913")
        k = [self.v.login("9876543200", "482913") for _ in range(pl.MAX_SESSIONS + 3)]
        self.assertEqual(len(self.v.listing()["sessions"]), pl.MAX_SESSIONS)
        self.assertIsNone(self.v.check(k[0]["key"]))
        self.assertIsNotNone(self.v.check(k[-1]["key"]))

    def test_no_order_or_network_code(self):
        src = open(os.path.join(ROOT, "backend", "pin_login.py"), encoding="utf-8").read()
        for word in ("requests", "urllib", "socket", "subprocess", "place_order", "LIVE_ORDERS"):
            self.assertNotIn(word, src)


@unittest.skipIf(TestClient is None, "fastapi not installed")
class Routes(unittest.TestCase):
    def test_flow(self):
        d = tempfile.mkdtemp()
        os.environ["BOTKING_CLONE_DEVICES_FILE"] = os.path.join(d, "d.json")
        os.environ["BOTKING_PIN_FILE"] = os.path.join(d, "pin.json")
        import importlib.util
        spec = importlib.util.spec_from_file_location("backend_gateway_b287", os.path.join(ROOT, "backend", "clone_v2_gateway.py"))
        g = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = g
        spec.loader.exec_module(g)
        c = TestClient(g.create_app(key_bytes=MASTER.encode()))
        H = {"X-BotKing-Key": MASTER}
        body = {"mobile": MOB, "pin": "482913"}
        self.assertEqual(c.post("/clone-v2/pin/set", json=body).status_code, 403)          # needs master key
        self.assertEqual(c.post("/clone-v2/pin/set", json=dict(body, pin="123456"), headers=H).status_code, 422)
        self.assertEqual(c.post("/clone-v2/pin/set", json=body, headers=H).status_code, 200)
        self.assertEqual(c.post("/clone-v2/pin/login", json={"mobile": MOB, "pin": "000111"}).status_code, 403)
        r = c.post("/clone-v2/pin/login", json=dict(body, name="Redmi"))
        self.assertEqual(r.status_code, 200, r.text)
        out = r.json()
        self.assertNotIn(MASTER, r.text)
        S = {"X-BotKing-Key": out["key"]}
        self.assertEqual(c.get("/clone-v2/whoami", headers=S).json()["role"], "master")
        self.assertEqual(c.get("/clone-v2/status", headers=S).status_code, 200)
        self.assertEqual(c.get("/clone-v2/devices", headers=S).status_code, 200)            # master powers
        self.assertEqual(len(c.get("/clone-v2/pin/sessions", headers=H).json()["sessions"]), 1)
        self.assertEqual(c.post("/clone-v2/pin/revoke", json={"id": out["session_id"]}, headers=H).status_code, 200)
        self.assertEqual(c.get("/clone-v2/whoami", headers=S).status_code, 403)
        for _ in range(5):
            c.post("/clone-v2/pin/login", json={"mobile": MOB, "pin": "000111"})
        r = c.post("/clone-v2/pin/login", json=body)
        self.assertEqual(r.status_code, 429)
        self.assertIn("Retry-After", r.headers)


class Wiring(unittest.TestCase):
    def test_installer_and_gateway(self):
        inst = open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8").read()
        self.assertIn('py_compile "$WORK/pin_login.py"', inst)
        self.assertIn("brain_memory.py pin_login.py oi_backtest.py oi_lock.py history_bank.py; do", inst)
        g = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn("pin_vault.check(key)", g)


if __name__ == "__main__":
    unittest.main()

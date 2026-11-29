"""B290: login screen - server-address field gone, mobile + 6-digit PIN login, SSK never kept after PIN creation."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import v3_pin_ui as pu  # noqa: E402


class Pure(unittest.TestCase):
    def test_inputs(self):
        self.assertIsNone(pu.check_inputs("98765 43210", "482913"))
        self.assertIsNone(pu.check_inputs("+91 9876543210", "482913"))
        self.assertIn("10 अंक", pu.check_inputs("12345", "482913"))
        for bad in ("1234", "1234567", "12345a", ""):
            self.assertIn("6 अंक", pu.check_inputs("9876543210", bad))

    def test_reasons(self):
        self.assertIn("ग़लत", pu.why({"reason": "HTTP_403"}))
        self.assertIn("30 मिनट", pu.why({"reason": "HTTP_429", "detail": "Locked; try again in 30 minutes"}))
        self.assertIn("आसान", pu.why({"reason": "HTTP_422", "detail": "PIN too easy"}))
        self.assertIn("अधिकतम 3", pu.why({"reason": "HTTP_422", "detail": "mobile limit reached"}))
        self.assertIn("नेटवर्क", pu.why({"reason": "DEVICE_UNAVAILABLE"}))


class Wiring(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8") as fh:
            self.m = fh.read()
        with open(os.path.join(ROOT, "src", "clone_v2_gateway.py"), encoding="utf-8") as fh:
            self.g = fh.read()

    def test_server_address_field_is_hidden_and_fixed(self):
        self.assertNotIn("My BOT KING server HTTPS address", self.m)
        self.assertIn('api_url=ft.TextField(label="server",value=DEFAULT_SERVER,visible=False)', self.m)

    def test_connect_never_uses_the_field_value(self):
        # B291 hotfix: a saved empty "api_url" blanked the hidden field and login failed with "Use only your trusted server's HTTPS origin"
        self.assertNotIn('(api_url.value or "").strip()', self.m)
        self.assertNotIn('(api_url,"api_url")', self.m)
        self.assertGreaterEqual(self.m.count("DEFAULT_SERVER"), 6)

    def test_pin_flow(self):
        self.assertIn("clone_v2_gateway.pin_login,DEFAULT_SERVER,pin_mobile.value,pin_code.value", self.m)
        self.assertIn("clone_v2_gateway.pin_set,DEFAULT_SERVER,ssk,pin_mobile.value,pin_code.value", self.m)
        i = self.m.index("async def pin_create_run")
        seg = self.m[i:i + 1800]
        self.assertLess(seg.index("pin_set"), seg.index("pin_connect()"))      # PIN created first, then sign in with it (SSK not kept)
        self.assertIn("server_access.value=res[\"key\"]", self.m)
        self.assertIn("मोबाइल + पिन से जुड़ें", self.m)

    def test_client_routes_allowlisted_and_pin_login_sends_no_key(self):
        self.assertIn('"pin/set","pin/login"', self.g)
        self.assertIn('path not in ("devices/redeem","pin/login")', self.g)
        self.assertNotIn("pin/revoke", self.g)       # session management stays on the server side for now

    def test_clone_build_untouched(self):
        self.assertIn('pin_mobile=ft.TextField(label="मोबाइल नंबर"', self.m)
        self.assertIn('visible=(BUILD_ROLE=="master"))', self.m[self.m.index("pin_mobile=ft.TextField"):self.m.index("pin_mobile=ft.TextField") + 300])


if __name__ == "__main__":
    unittest.main()

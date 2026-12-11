"""B531: Dhan token keeper - offline tests with a fake Dhan (no network, no real secrets)."""
import io
import json
import os
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from backend import dhan_totp_keeper as k
from backend.dhan_expiry_store import load_expiry_metadata, save_expiry_metadata
from backend.dhan_renewal_policy import renewal_decision

ROOT = Path(__file__).resolve().parents[1]
IST = ZoneInfo("Asia/Kolkata")
SECRET = "JBSWY3DPEHPK3PXP"
PIN = "246810"
CID = "1100223344"
OLD = "OLD" + "a" * 60
NEW = "NEW" + "b" * 60


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeDhan:
    def __init__(self, valid=(), validity_hours=24, gen_ok=True, gen_code=200, profile_down=False, now=None):
        self.valid = set(valid)
        self.now = now or time.time()
        self.validity_hours = validity_hours
        self.gen_ok, self.gen_code, self.profile_down = gen_ok, gen_code, profile_down
        self.calls = []

    def _validity(self, hours):
        t = datetime.fromtimestamp(self.now, IST) + timedelta(hours=hours)
        return t.strftime("%d/%m/%Y %H:%M")

    def open(self, req, timeout=None):
        url = req.full_url
        self.calls.append((req.get_method(), url.split("?")[0], req.data))
        if url.startswith(k.PROFILE_URL):
            if self.profile_down:
                raise urllib.error.URLError("down")
            tok = req.get_header("Access-token")
            if tok not in self.valid:
                raise urllib.error.HTTPError(url, 401, "x", {}, io.BytesIO(b'{"errorCode":"DH-901"}'))
            hours = self.validity_hours if tok == OLD else 24
            return _Resp(json.dumps({"dhanClientId": CID, "tokenValidity": self._validity(hours), "dataPlan": "Active"}).encode())
        if url.startswith(k.GENERATE_URL):
            q = dict(urllib.parse.parse_qsl(url.split("?", 1)[1]))
            assert not req.data, "values must go only as query parameters (B531b)"
            assert q["dhanClientId"] == CID and q["pin"] == PIN and len(q["totp"]) == 6
            if not self.gen_ok:
                raise urllib.error.HTTPError(url, self.gen_code, "x", {}, io.BytesIO(
                    ('{"errorMessage":"Invalid pin %s"}' % PIN).encode()))
            self.valid.add(NEW)
            return _Resp(json.dumps({"accessToken": NEW, "dhanClientId": CID}).encode())
        raise AssertionError("unexpected url " + url)


class KeeperTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cfg = {"token_file": os.path.join(self.d, "dhan-token"), "expiry_file": os.path.join(self.d, "expiry.json"),
                    "state_file": os.path.join(self.d, "state"), "secrets_file": os.path.join(self.d, "secrets.env"),
                    "client_id": CID, "pin": PIN, "totp_secret": SECRET}
        Path(self.cfg["token_file"]).write_text(OLD + "\n")
        os.chmod(self.cfg["token_file"], 0o600)
        Path(self.cfg["secrets_file"]).write_text("x")
        self.now = time.time() // 30 * 30 + 10   # mid-window, no roll-over wait

    def run_keeper(self, dhan, force=False):
        return k.run_once(self.cfg, opener=dhan, now=self.now, force=force, sleep=lambda s: None)

    def test_totp_rfc6238_vector(self):
        # RFC 6238 SHA1 test secret "12345678901234567890", T=59 -> 94287082 (8 digits)
        import base64
        secret = base64.b32encode(b"12345678901234567890").decode()
        self.assertEqual(k.totp_code(secret, at=59, digits=8), "94287082")
        self.assertEqual(len(k.totp_code(SECRET.lower(), at=self.now)), 6)
        with self.assertRaises(ValueError):
            k.totp_code("not base32 !!")

    def test_working_token_is_kept_and_stamp_comes_from_dhan(self):
        dhan = FakeDhan(valid={OLD}, validity_hours=20, now=self.now)
        code, h = self.run_keeper(dhan)
        self.assertEqual(code, 0)
        self.assertTrue(h["profile_ok"])
        self.assertEqual(h["action"], "none")
        self.assertAlmostEqual(h["hours_left"], 20, delta=0.1)
        self.assertEqual(Path(self.cfg["token_file"]).read_text().strip(), OLD)
        self.assertEqual(load_expiry_metadata(self.cfg["expiry_file"])["source"], "totp_generated")
        self.assertFalse(any(c[1] == k.GENERATE_URL for c in dhan.calls))

    def test_invalid_token_gets_a_fresh_verified_one(self):
        dhan = FakeDhan(valid=set(), now=self.now)
        code, h = self.run_keeper(dhan)
        self.assertEqual(code, 0)
        self.assertEqual(h["action"], "generated")
        self.assertTrue(h["profile_ok"])
        self.assertEqual(Path(self.cfg["token_file"]).read_text().strip(), NEW)
        self.assertEqual(os.stat(self.cfg["token_file"]).st_mode & 0o777, 0o600)
        self.assertGreater(h["hours_left"], 23)
        blob = json.dumps(h) + Path(self.cfg["state_file"]).read_text()
        for secret in (NEW, OLD, PIN, SECRET):
            self.assertNotIn(secret, blob)

    def test_low_hours_triggers_generate(self):
        dhan = FakeDhan(valid={OLD}, validity_hours=1, now=self.now)
        code, h = self.run_keeper(dhan)
        self.assertEqual(h["action"], "generated")

    def test_network_trouble_never_generates(self):
        dhan = FakeDhan(profile_down=True, now=self.now)
        code, h = self.run_keeper(dhan)
        self.assertEqual(h["action"], "unreachable")
        self.assertFalse(any(c[1] == k.GENERATE_URL for c in dhan.calls))
        self.assertEqual(Path(self.cfg["token_file"]).read_text().strip(), OLD)

    def test_refused_pin_holds_until_installer_rerun(self):
        dhan = FakeDhan(valid=set(), gen_ok=False, gen_code=400, now=self.now)
        code, h = self.run_keeper(dhan)
        self.assertEqual(code, 1)
        self.assertTrue(h["hold"])
        self.assertNotIn(PIN, json.dumps(h))
        self.assertIn("Invalid pin", h["detail"])
        self.assertEqual(Path(self.cfg["token_file"]).read_text().strip(), OLD)
        n = len(dhan.calls)
        self.now += 3 * 3600
        code, h = self.run_keeper(dhan)
        self.assertEqual((code, h["action"]), (3, "hold"))
        self.assertFalse(any(c[1] == k.GENERATE_URL for c in dhan.calls[n:]))
        # owner re-runs the installer -> secrets file changes -> one new attempt
        time.sleep(0.01)
        Path(self.cfg["secrets_file"]).write_text("xy")
        dhan.gen_ok = True
        code, h = self.run_keeper(dhan)
        self.assertEqual(h["action"], "generated")

    def test_cooldown_between_attempts(self):
        dhan = FakeDhan(valid=set(), gen_ok=False, gen_code=500, now=self.now)
        self.run_keeper(dhan)
        self.now += 120
        code, h = self.run_keeper(dhan)
        self.assertEqual(h["action"], "cooldown")

    def test_policy_and_store_accept_keeper_source_only(self):
        exp = datetime.now(timezone.utc) + timedelta(hours=10)
        r = renewal_decision("totp_generated", exp)
        self.assertEqual(r["state"], "valid")
        self.assertFalse(r["renew_token_allowed"])
        with self.assertRaises(ValueError):
            save_expiry_metadata(self.cfg["expiry_file"], exp.isoformat(), source="oauth_consent")

    def test_installer_and_service_keep_secrets_off_screen(self):
        sh = (ROOT / "ops/install_dhan_totp_keeper.sh").read_text()
        self.assertIn("read -rs PIN", sh)
        self.assertIn("read -rs SEC", sh)
        self.assertNotIn("echo \"$PIN", sh)
        self.assertNotIn("echo \"$SEC", sh)
        self.assertNotIn("xargs", sh)
        self.assertIn("chmod 600", sh)
        self.assertIn("EnvironmentFile=$SECRETS", sh)
        self.assertIn("disable --now botking-dhan-renewal.timer", sh)
        src = (ROOT / "backend/dhan_totp_keeper.py").read_text()
        import re
        self.assertIsNone(re.search(r"\bprint\((cfg|token|new|pin|secret)\b", src))
        upd = (ROOT / "ops/botking_autoupdate.sh").read_text()
        self.assertIn("token_health)", upd)
        self.assertIn("token_check_now)", upd)

    def test_report_uses_dhan_answer_when_fresh(self):
        rep = (ROOT / "backend/server_report.py").read_text()
        self.assertIn("dhan-token-health.json", rep)
        self.assertIn('dhan_profile_ok=%s', rep)


if __name__ == "__main__":
    unittest.main()

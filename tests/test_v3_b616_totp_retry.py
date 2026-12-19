"""B616 (owner 18 Dec): one "Invalid TOTP" at 09:10 held the token keeper all day (the token ran out ~11:05, data went
stale); the retry at 13:00 with the same secrets worked. A TOTP-only refusal is now tried again after the cooldown with a
fresh code (at most 3 per IST day); a PIN refusal still holds at once. The TK report line shows the last new token."""
import io
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend import dhan_totp_keeper as k
from tests.test_b531_dhan_totp_keeper import CID, OLD, PIN, SECRET, FakeDhan, _Resp

IST = ZoneInfo("Asia/Kolkata")


def frozen_store_clock(ts):
    """B622: the expiry store checks 'expiry is in the future' with the real clock; these tests run on a fixed 18 Dec 2026 day,
    so the store's clock is pinned to the test's own time (no change to the keeper or the store)."""
    import sys as _sys
    from datetime import datetime as _dt, timezone as _tz
    from unittest import mock as _mock
    mod = _sys.modules[k.save_expiry_metadata.__module__]
    class _Fixed(_dt):
        @classmethod
        def now(cls, tz=None):
            return _dt.fromtimestamp(ts[0] if isinstance(ts, list) else ts, tz or _tz.utc)
    return _mock.patch.object(mod, "datetime", _Fixed)


class TotpDhan(FakeDhan):
    """Answers HTTP 200 {"message": "Invalid TOTP"} to the first `bad` generate calls, like Dhan did on 18 Dec."""
    def __init__(self, bad, **kw):
        super().__init__(**kw)
        self.bad = bad

    def open(self, req, timeout=None):
        if req.full_url.startswith(k.GENERATE_URL) and self.bad > 0:
            self.bad -= 1
            self.calls.append((req.get_method(), k.GENERATE_URL, req.data))
            return _Resp(json.dumps({"message": "Invalid TOTP", "status": "error"}).encode())
        return super().open(req, timeout)


class TotpRetry(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cfg = {"token_file": os.path.join(self.d, "dhan-token"), "expiry_file": os.path.join(self.d, "expiry.json"),
                    "state_file": os.path.join(self.d, "state"), "secrets_file": os.path.join(self.d, "secrets.env"),
                    "client_id": CID, "pin": PIN, "totp_secret": SECRET}
        Path(self.cfg["token_file"]).write_text(OLD + "\n")
        Path(self.cfg["secrets_file"]).write_text("x")
        self.now = datetime(2026, 12, 18, 9, 10, 10, tzinfo=IST).timestamp()

    def run_keeper(self, dhan):
        dhan.now = self.now
        with frozen_store_clock(self.now):
            return k.run_once(self.cfg, opener=dhan, now=self.now, sleep=lambda s: None)

    def test_classifier(self):
        self.assertTrue(k.totp_only_refusal('{"message": "Invalid TOTP", "status": "error"}'))
        self.assertFalse(k.totp_only_refusal('{"errorMessage":"Invalid pin"}'))
        self.assertFalse(k.totp_only_refusal("Invalid PIN or TOTP"))
        self.assertFalse(k.totp_only_refusal(None))

    def test_one_bad_code_is_retried_after_cooldown(self):
        dhan = TotpDhan(bad=1, valid={OLD}, validity_hours=1.9)
        code, h = self.run_keeper(dhan)
        self.assertEqual((code, h["action"], h["hold"]), (1, "generate_failed", False))
        self.assertIn("TOTP 1/3", h["detail"])
        self.assertNotIn(PIN, json.dumps(h))
        self.now += 120
        self.assertEqual(self.run_keeper(dhan)[1]["action"], "cooldown")
        self.now += 600
        code, h = self.run_keeper(dhan)
        self.assertEqual(h["action"], "generated")
        self.assertNotIn("totp_refusals", json.loads(Path(self.cfg["state_file"]).read_text()))

    def test_third_bad_code_in_a_day_holds(self):
        dhan = TotpDhan(bad=5, valid={OLD}, validity_hours=1.9)
        for i in range(3):
            code, h = self.run_keeper(dhan)
            self.now += 660
        self.assertTrue(h["hold"])
        self.assertEqual(self.run_keeper(dhan)[1]["action"], "hold")

    def test_pin_refusal_still_holds_at_once(self):
        dhan = FakeDhan(valid=set(), gen_ok=False, gen_code=400, now=self.now)
        code, h = self.run_keeper(dhan)
        self.assertTrue(h["hold"])

    def test_tk_line_shows_last_new_token(self):
        from backend import server_report as sr
        base = Path(self.d)
        at = datetime(2026, 12, 18, 13, 0, 35, tzinfo=IST).timestamp()
        (base / "dhan-token-health.json").write_text(json.dumps({
            "checked_at": at, "profile_ok": True, "hours_left": 23.99, "action": "generated", "hold": False,
            "last_generate_result": {"at": at, "ok": True}}))
        line = sr._tk_line(str(base), time.time())
        self.assertIn("|नया 18 Dec 13:00 ok", line)
        (base / "dhan-token-health.json").write_text(json.dumps({
            "checked_at": at, "profile_ok": False, "action": "hold", "hold": True,
            "last_generate_result": {"at": at, "ok": False}}))
        self.assertTrue(sr._tk_line(str(base), time.time()).endswith("फेल|रुका"))


if __name__ == "__main__":
    unittest.main()

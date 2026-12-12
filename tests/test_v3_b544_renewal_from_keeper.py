"""B544: /clone-v2/renewal-health takes the token keeper's fresh Dhan-profile verdict when the old expiry stamp is stale/missing."""
import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient
from backend.clone_v2_gateway import create_app

KEYS = {"protocol", "state", "metadata_verified", "renewal_observed", "timer_verified", "provider_requests", "orders_sent"}


class RenewalFromKeeper(unittest.TestCase):
    def setUp(self):
        self.key = b"k" * 32
        self.d = tempfile.TemporaryDirectory()
        self.health = Path(self.d.name) / "health.json"
        self.env = mock.patch.dict(os.environ, {"BOTKING_CLONE_RENEWAL_EXPIRY_FILE": str(Path(self.d.name) / "none.json"),
                                                "BOTKING_TOKEN_HEALTH_FILE": str(self.health)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.d.cleanup()

    def get(self):
        r = TestClient(create_app(key_bytes=self.key)).get("/clone-v2/renewal-health", headers={"X-BotKing-Key": self.key.decode()})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(set(data), KEYS)            # the phone's strict contract stays the same
        self.assertIs(data["renewal_observed"], False)
        self.assertEqual(data["provider_requests"], 0)
        return data

    def write(self, checked_ago, hours_left, ok=True):
        exp = (datetime.now(timezone.utc) + timedelta(hours=hours_left)).isoformat()
        self.health.write_text(json.dumps({"checked_at": int(time.time() - checked_ago), "profile_ok": ok, "expires_at": exp}))

    def test_fresh_keeper_verdict_is_valid(self):
        self.write(300, 20)
        d = self.get()
        self.assertEqual(d["state"], "VALID")
        self.assertIs(d["metadata_verified"], True)

    def test_stale_or_failed_keeper_stays_unverified(self):
        self.write(3 * 3600, 20)
        self.assertEqual(self.get()["state"], "UNVERIFIED")
        self.write(60, 20, ok=False)
        self.assertEqual(self.get()["state"], "UNVERIFIED")

    def test_kill_switch(self):
        self.write(60, 20)
        with mock.patch.dict(os.environ, {"BOTKING_RENEWAL_FROM_KEEPER": "0"}):
            self.assertEqual(self.get()["state"], "UNVERIFIED")


if __name__ == "__main__":
    unittest.main()

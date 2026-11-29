"""B290: server buttons - one job at a time, pressed button highlighted, waiting stages with time, no 2-minute give-up, result on open."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import v3_server_ctl as sc  # noqa: E402


class Pure(unittest.TestCase):
    def test_phase(self):
        self.assertEqual(sc.phase({}, "1"), "unknown")
        self.assertEqual(sc.phase({"id": "0", "ok": True, "pending": True}, "1"), "queued")
        self.assertEqual(sc.phase({"id": "0", "ok": True, "pending": False}, "1"), "running")      # old result, request already taken
        self.assertEqual(sc.phase({"id": "1", "ok": True, "pending": False, "running": True}, "1"), "done")   # our result is final even if the install goes on
        self.assertEqual(sc.phase({"id": "1", "ok": False, "pending": False}, "1"), "done")

    def test_waiting_text_has_time_and_long_hint(self):
        a = sc.waiting_text("restart_runner", "queued", 80)
        self.assertIn("रनर रीस्टार्ट", a)
        self.assertIn("1:20", a)
        self.assertNotIn("5–25 मिनट", a)
        b = sc.waiting_text("restart_runner", "running", 300, {"running_action": "update"})
        self.assertIn("5:00", b)
        self.assertIn("5–25 मिनट", b)
        self.assertIn("दूसरा बटन बंद", b)
        self.assertIn("सर्वर अभी", b)
        self.assertIn("संपर्क", sc.waiting_text("status", "unknown", 5))

    def test_refusals(self):
        t, busy = sc.refusal_text({"reason": "HTTP_409", "detail": "BUSY_RUNNING:restart_all"})
        self.assertTrue(busy)
        self.assertIn("दोनों रीस्टार्ट", t)
        t, busy = sc.refusal_text({"reason": "HTTP_409", "detail": "BUSY_PENDING"})
        self.assertTrue(busy)
        self.assertEqual(sc.refusal_text({"reason": "HTTP_403"})[1], False)
        self.assertIn("MASTER", sc.refusal_text({"reason": "HTTP_403"})[0])
        self.assertIn("PAPER_UNAVAILABLE", sc.refusal_text({"reason": "PAPER_UNAVAILABLE"})[0])

    def test_last_result_and_busy(self):
        got = {"id": "9", "action": "log_runner", "ok": True, "text": "line", "at": 1_800_000_000, "pending": False, "running": False}
        t = sc.last_text(got)
        self.assertIn("पिछला नतीजा", t)
        self.assertIn("IST", t)
        self.assertIn("✅ रनर लॉग", t)
        self.assertEqual(sc.last_text({"id": "", "action": "", "ok": False, "text": ""}), "")
        self.assertFalse(sc.busy_now(got))
        self.assertTrue(sc.busy_now(dict(got, running=True)))
        self.assertTrue(sc.busy_now(dict(got, pending=True)))

    def test_wait_is_long_enough_for_a_25_minute_replay(self):
        self.assertGreaterEqual(sc.MAX_WAIT_SECONDS, 30 * 60)


class Wiring(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8") as fh:
            self.m = fh.read()

    def test_no_two_minute_giveup_and_locking(self):
        self.assertNotIn("for _ in range(24)", self.m)
        self.assertNotIn("सर्वर का जवाब अभी नहीं आया • थोड़ी देर", self.m)
        i = self.m.index("async def server_action_run(action):")
        seg = self.m[i:i + 1500]
        self.assertIn('sc_state["busy"]', seg)
        self.assertIn("v3_server_ctl.refusal_text", seg)

    def test_buttons_highlight_and_lock(self):
        i = self.m.index("def sc_refresh_buttons():")
        seg = self.m[i:i + 700]
        self.assertIn("b.disabled=", seg)
        self.assertIn("bgcolor=GOLD", seg)
        self.assertIn("sc_make_buttons()", self.m)

    def test_open_shows_last_or_running(self):
        self.assertIn("async def sc_sync_on_open", self.m)
        self.assertIn("v3_server_ctl.last_text(got)", self.m)
        self.assertIn("import v3_server_ctl", self.m)


if __name__ == "__main__":
    unittest.main()

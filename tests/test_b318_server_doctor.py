"""B318 server doctor: detects stale data, repairs via the whitelisted request file with limits, logs, recovers."""
import json, os, sys, tempfile, unittest
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import server_doctor as sd  # noqa: E402


def put(base, name, at):
    with open(os.path.join(base, name), "w") as fh:
        json.dump({"at": at}, fh)


class DoctorTests(unittest.TestCase):
    def setUp(self):
        sd.RESTART_ON_STALE = True   # B416: the repair MECHANISM is still tested (production runs with it OFF)
        self.addCleanup(setattr, sd, "RESTART_ON_STALE", False)
        self.base = tempfile.mkdtemp()
        self.t = [1_800_000_000.0]
        self.doc = sd.Doctor(self.base, now_fn=lambda: self.t[0])

    def fresh(self, skip=()):
        for n in ("quotes-latest.json", "boxes-latest.json", "scanner-latest.json", "vix-latest.json"):
            if n not in skip:
                put(self.base, n, self.t[0] - 5)

    def req(self):
        p = os.path.join(self.base, "server-action-request.json")
        if not os.path.exists(p):
            return None
        with open(p) as fh:
            return json.load(fh)["action"]

    def test_all_fresh_no_problem(self):
        self.fresh()
        self.assertEqual(self.doc.step(True), [])
        self.assertIsNone(self.req())

    def test_stale_quotes_requests_runner_restart_then_escalates_with_limits(self):
        self.fresh(skip=("quotes-latest.json",))
        put(self.base, "quotes-latest.json", self.t[0] - 300)
        self.doc.step(True)
        self.assertEqual(self.req(), "restart_runner")
        os.remove(os.path.join(self.base, "server-action-request.json"))     # the updater consumed it
        self.t[0] += 60
        self.fresh(skip=("quotes-latest.json",)); put(self.base, "quotes-latest.json", self.t[0] - 300)
        self.doc.step(True)
        self.assertIsNone(self.req())                                         # 10-minute gap respected
        self.t[0] += 700
        self.fresh(skip=("quotes-latest.json",)); put(self.base, "quotes-latest.json", self.t[0] - 300)
        self.doc.step(True)
        self.assertEqual(self.req(), "restart_all")                           # escalated

    def test_no_repair_in_the_first_minutes_after_open(self):
        self.t[0] = 1_800_000_000.0 - 254 * 60        # 09:16 IST: the quote lane is still on its slow pre-open cadence
        self.fresh(skip=("quotes-latest.json",))
        put(self.base, "quotes-latest.json", self.t[0] - 300)
        self.assertEqual(self.doc.step(True), [])
        self.assertIsNone(self.req())
        self.t[0] += 3 * 60                           # 09:19 IST: normal rules again
        self.doc.step(True)
        self.assertEqual(self.req(), "restart_runner")

    def test_gives_up_after_three_and_logs_recovery(self):
        for _ in range(5):
            self.fresh(skip=("quotes-latest.json",)); put(self.base, "quotes-latest.json", self.t[0] - 300)
            self.doc.step(True)
            if os.path.exists(os.path.join(self.base, "server-action-request.json")):
                os.remove(os.path.join(self.base, "server-action-request.json"))
            self.t[0] += 700
        text = "\n".join(self.doc.state["log"])
        self.assertIn("आपका ध्यान चाहिए", text)
        self.assertEqual(self.doc.state["fixes"]["quotes"], 4)                # 3 repairs + the marker
        self.fresh(); self.doc.step(True)
        self.assertIn("quotes ठीक हो गया", "\n".join(self.doc.state["log"]))
        self.assertEqual(self.doc.state["bad"], {})

    def test_market_closed_never_repairs_and_failed_updater_asks_update(self):
        put(self.base, "quotes-latest.json", self.t[0] - 99999)
        self.doc.step(False)
        self.assertIsNone(self.req())
        with open(os.path.join(self.base, "autoupdate-status.json"), "w") as fh:
            json.dump({"result": "FAILED_RETRY_IN_10_MIN", "sha": "abc"}, fh)
        self.doc.step(False)
        self.assertEqual(self.req(), "update_now")

    def test_vix_is_info_only_and_lines_render(self):
        self.fresh(skip=("vix-latest.json",))
        self.assertEqual(self.doc.step(True), [])
        self.assertIsNone(self.req())
        self.assertTrue(any("vix" in l for l in self.doc.state["log"]))
        self.assertIn("सर्वर-डॉक्टर", self.doc.lines()[0])
        self.assertEqual(sd.Doctor(self.base, now_fn=lambda: self.t[0]).state["last_check"], int(self.t[0]))   # persisted


if __name__ == "__main__":
    unittest.main()


class NoRestartOnStale(unittest.TestCase):
    def test_b416_old_data_is_only_logged(self):
        assert sd.RESTART_ON_STALE is False
        base = tempfile.mkdtemp()
        t = [1_800_000_000.0]
        d = sd.Doctor(base, now_fn=lambda: t[0])
        reqs = []
        d._request = lambda a, n: reqs.append(a) or True
        t[0] = 1_800_000_000.0 - (1_800_000_000 % 86400) + 5 * 3600 + 3600   # a time inside the session (IST) on a weekday-agnostic basis
        d.step(True)
        self.assertEqual([r for r in reqs if r.startswith("restart")], [])

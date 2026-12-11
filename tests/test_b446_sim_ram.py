"""B446: while the nightly simulator runs, the doctor does not restart the runner for low RAM."""
import json, os, sys, tempfile, time, unittest
from unittest import mock
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))
import server_doctor as sd  # noqa: E402

LOW = {"total_mb": 945, "avail_pct": 5.7, "avail_mb": 53, "disk_pct": 10}


class SimRam(unittest.TestCase):
    def run_step(self, sim, n=3):
        d = tempfile.mkdtemp()
        now = time.time()
        if sim:
            json.dump({"started": int(now) - 60}, open(os.path.join(d, "sim-running.json"), "w"))
        doc = sd.Doctor(d, now_fn=lambda: now)
        with mock.patch.object(sd, "ram_info", return_value=LOW):
            for _ in range(n):
                doc.step(False)
        return "ram" in doc.state["bad"]

    def test_skipped_while_simulator_runs(self):
        self.assertFalse(self.run_step(True))

    def test_restart_without_simulator(self):
        self.assertTrue(self.run_step(False))

    def test_one_minute_dip_is_ignored(self):   # B521: report-build fork spike
        self.assertFalse(self.run_step(False, n=1))


if __name__ == "__main__":
    unittest.main()

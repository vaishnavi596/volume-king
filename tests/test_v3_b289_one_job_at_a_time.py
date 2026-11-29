"""B289: server-control buttons run ONE job at a time: busy refusal while a request is waiting or a job runs; the phone can see 'running' and the last result."""
import os
import subprocess
import tempfile
import unittest
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
        return fh.read()


class OneJob(unittest.TestCase):
    def test_gateway_refuses_second_job_and_reports_running(self):
        g = rd("backend", "clone_v2_gateway.py")
        i = g.index('def server_action(body')
        seg = g[i:i + 2200]
        self.assertIn("HTTPException(409", seg)
        self.assertIn("server_action_running(base)", seg)
        self.assertLess(seg.index("HTTPException(409"), seg.index("json.dump({\"id\": rid"))
        j = g.index('def server_action_result')
        self.assertIn('data["running"]', g[j:j + 1500])
        self.assertIn("server-action-running.json", g)

    def test_updater_marks_running_and_always_clears(self):
        u = rd("ops", "botking_autoupdate.sh")
        self.assertIn("mark_running update", u)
        self.assertIn('trap \'rm -f "$RUNF"\' EXIT', u)
        self.assertIn('trap \'rm -rf "$W"; rm -f "$RUNF"\' EXIT', u)
        self.assertLess(u.index("mark_running update"), u.index("install_server_away_20261127.sh"))
        self.assertIn("LIVE_ORDERS_ENABLED = False", u)

    def test_marker_function_writes_valid_json(self):
        u = rd("ops", "botking_autoupdate.sh")
        fn = re.search(r"^mark_running\(\)\{.*\}$", u, re.M).group(0)
        d = tempfile.mkdtemp()
        out = subprocess.run(["bash", "-c", 'RUNF="%s/r.json"; %s; mark_running restart_runner; cat "$RUNF"' % (d, fn)],
                             capture_output=True, text=True, check=True).stdout
        import json
        data = json.loads(out)
        self.assertEqual(data["action"], "restart_runner")
        self.assertIsInstance(data["since"], int)


if __name__ == "__main__":
    unittest.main()

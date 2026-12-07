import os, sys, tempfile, time, json, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import call_stats as cs
import server_doctor as sd


class B411(unittest.TestCase):
    def test_call_stats_splits_runner_and_phone(self):
        cs.EVENTS.clear()
        now = time.time()
        cs.record("/clone-v2/market/candles", 200, now, lane="server")
        cs.record("/clone-v2/market/candles", 429, now, lane="")
        cs.record("/clone-v2/market/candles", 429, now, lane="")
        txt = "\n".join(cs.summary_lines(now))
        self.assertIn("रनर 1 (429: 0)", txt)
        self.assertIn("फ़ोन/बाकी 2 (429: 2)", txt)

    def test_doctor_does_not_restart_when_rate_limited(self):
        base = tempfile.mkdtemp()
        reqs = []
        from datetime import datetime, timezone, timedelta
        t = datetime(2026, 12, 7, 10, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))).timestamp()
        d = sd.Doctor(base, now_fn=lambda: t)
        d._request = lambda action, now: reqs.append(action) or True
        # no data files at all = every check is "old"; during 429 nothing is restarted
        d.step(True, False)
        self.assertTrue([r for r in reqs if r.startswith("restart")])   # without 429 the doctor restarts, as before
        reqs.clear(); d2 = sd.Doctor(tempfile.mkdtemp(), now_fn=lambda: t); d2._request = lambda a, n: reqs.append(a) or True
        d2.step(True, True)
        self.assertEqual([r for r in reqs if r.startswith("restart")], [])


if __name__ == "__main__":
    unittest.main()

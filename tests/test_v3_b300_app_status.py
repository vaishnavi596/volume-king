import os, tempfile, unittest
import app_status as a
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class AppStatus(unittest.TestCase):
    def test_record_and_lines(self):
        p = os.path.join(tempfile.mkdtemp(), "a.json")
        a.record(p, {"id": "ab12", "role": "master", "ver": "2.3.273", "server": True, "watch": "server", "errors": ["FeedError x" * 30]}, now=1000)
        out = a.summary_lines(p, now=1120)
        self.assertIn("master v2.3.273", out[1])
        self.assertIn("2 मिनट पहले", out[1])
        self.assertLessEqual(len(a.load(p)["ab12"]["errors"][0]), 90)

    def test_prune_cap_and_no_id(self):
        p = os.path.join(tempfile.mkdtemp(), "a.json")
        for i in range(15):
            a.record(p, {"id": "id%d" % i}, now=1000 + i)
        self.assertEqual(len(a.load(p)), a.MAX_APPS)
        a.record(p, {"id": "late"}, now=1000 + 3 * 86400)
        self.assertEqual(list(a.load(p)), ["late"])
        with self.assertRaises(ValueError):
            a.record(p, {}, now=1)

    def test_empty(self):
        self.assertIn("अभी किसी ऐप", a.summary_lines(os.path.join(tempfile.mkdtemp(), "none.json"))[0])

    def test_installed_in_gateway_and_runner_lists(self):
        inst = open(os.path.join(ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8").read()
        self.assertGreaterEqual(inst.count("for f in oi_timeline.py telegram_alerts.py move_study.py server_cards.py call_stats.py app_status.py filter18.py "), 3)


if __name__ == "__main__":
    unittest.main()

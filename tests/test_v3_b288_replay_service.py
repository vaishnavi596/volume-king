"""B288: the history replay runs as its own service so the updater (and the phone's server-control buttons) is never blocked for minutes."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
        return fh.read()


class ReplayService(unittest.TestCase):
    def test_updater_starts_service_without_waiting(self):
        u = rd("ops", "botking_autoupdate.sh")
        self.assertIn("sudo systemctl start --no-block botking-replay.service", u)
        self.assertIn("LIVE_ORDERS_ENABLED = False", u)        # the guard that the installer greps stays
        self.assertEqual(u.count("timeout 900 python3.9 clone_replay.py"), 1)   # only the old-server fallback remains

    def test_installer_defines_unit_and_never_replays_inline(self):
        i = rd("ops", "install_server_away_20261127.sh")
        self.assertIn("/etc/systemd/system/botking-replay.service", i)
        self.assertIn("Type=oneshot", i)
        self.assertIn("User=opc", i)
        self.assertIn('sudo systemctl start --no-block botking-replay.service || echo "REPLAY_SKIPPED"', i)
        self.assertNotIn("timeout 600 python3.9 clone_replay.py", i)
        self.assertLess(i.index("botking-replay.service >/dev/null"), i.index("start --no-block botking-replay.service"))

    def test_actions_still_whitelisted(self):
        u = rd("ops", "botking_autoupdate.sh")
        for a in ("status", "restart_runner", "restart_gateway", "restart_all", "log_runner", "log_gateway", "log_updater", "replay_now", "update_now"):
            self.assertIn("  %s)" % a, u)


if __name__ == "__main__":
    unittest.main()

"""B406: names that matter (open / waiting trades, the chosen shortlist) get their futures and option chains refreshed first."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import market_flow as mf  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


class Helpers(unittest.TestCase):
    def test_due_oldest_first_and_limited(self):
        last = {"A": 100, "B": 10, "C": 990}
        self.assertEqual(mf.due(["A", "B", "C", "D"], last, 1000, 30, 2), ["D", "B"])   # never fetched first, then the oldest; C is fresh
        self.assertEqual(mf.due(["C"], last, 1000, 30, 3), [])

    def test_priority_file_roundtrip_and_age(self):
        p = os.path.join(tempfile.mkdtemp(), "flow-priority.json")
        mf.write_priority(p, ["TCS"], ["INFY", "NIFTY"], 1000)
        self.assertEqual(mf.read_priority(p, 1100), (["TCS"], ["INFY", "NIFTY"]))
        self.assertEqual(mf.read_priority(p, 5000), ([], []))      # an old file (bot stopped) is ignored
        self.assertEqual(mf.read_priority(p + "x", 1100), ([], []))


class BotPublishes(unittest.TestCase):
    def test_bot_publishes_open_and_pool_names(self):
        t = [ts(11, 0)]
        bot, _o, live = make(lambda: t[0])
        got = []
        bot.deps["priority"] = lambda op, pool, now: got.append((op, pool))
        bot.deps["position"] = lambda i: ({"entry": 100.0, "fills": [{"price": 100.0}], "stop": 80.0}, 101.0)
        bot.set_config(True, 4, 2, [])
        live.add("x1"); bot.state["day"] = "2026-12-02"
        bot.state["pool"] = {"extras": ["TCS", "INFY"]}
        bot.state["taken"] = [{"id": "x1", "name": "TCS", "t": int(t[0]) - 900, "side": "CE", "strike": 4000, "exit_by": None, "filled": True}]
        bot.fast_manage()
        self.assertEqual(got[0][0], ["TCS"])
        self.assertEqual(got[0][1], ["INFY", "NIFTY", "BANKNIFTY", "SENSEX"])
        n = len(got); bot.fast_manage()
        self.assertEqual(len(got), n)                                # unchanged list is not rewritten every 3 s


class Wiring(unittest.TestCase):
    def test_runner_and_gateway(self):
        r = open(os.path.join(ROOT, "backend", "clone_signal_runner.py"), encoding="utf-8").read()
        self.assertIn("def fut_refresh_name(", r)
        self.assertIn("read_priority(PRIORITY_FILE", r)
        self.assertIn("market_flow.due(", r)
        g = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('"priority": auto_priority', g)


if __name__ == "__main__":
    unittest.main()

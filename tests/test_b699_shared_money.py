"""B699: the money check of a cross / portfolio account counts the loss at the stop once (ladder need = max(orders' margin,
loss at the stop + maintenance)), so a shared ETH account with enough money reaches 9 averages."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("backend", "tests"):
    sys.path.append(os.path.join(ROOT, d))
import delta_demo as dd  # noqa: E402
import delta_rules as dr  # noqa: E402
from test_b677_delta_demo import Clock  # noqa: E402


def eth(money, mode="portfolio", budget=None):
    tmp = tempfile.mkdtemp()
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        json.dump(dr.ETH_SETTINGS, f)
    d = dd.Demo(tmp, {}, now=Clock(), coin="ETH", staged={"max": 9}, budget=budget)
    d.mode["S"] = mode
    d.bal["S"] = {"total": money, "avail": money}
    return d


def walk(d):
    """fill every average of each stage in turn; returns how many averages the ladder reached"""
    base = dict(d.cf("S"))
    sd = d.sides["S"]
    sd.update(stage=0)
    while True:
        cur = d.stage_cf(sd, base)
        sd["n"] = int(cur["max_avg"])
        nxt = d.stage_up("S", sd, base, cur)
        if nxt is cur:
            return int(cur["max_avg"]), sd.get("stage_hold") or ""


class SharedMoney(unittest.TestCase):
    def test_need_counts_the_loss_once(self):
        d = eth(200.0)
        full = d.stage_cf({"stage": 3}, dict(d.cf("S")))
        ll = dd.ladder_loss(full)
        self.assertGreaterEqual(ll["need"], ll["loss"])
        self.assertEqual(d.shared_short("S", full), "")
        d.bal["S"] = {"total": ll["need"] - 1, "avail": ll["need"] - 1}
        self.assertIn("$%.0f चाहिए" % ll["need"], d.shared_short("S", full))

    def test_shared_eth_account_with_enough_money_reaches_9_averages(self):
        n, hold = walk(eth(180.0, budget=184.32))
        self.assertEqual(n, 9)

    def test_shared_eth_account_with_150_stops_at_7(self):
        n, hold = walk(eth(150.0))
        self.assertEqual(n, 7)
        self.assertIn("Portfolio खाता", hold)

    def test_isolated_account_is_not_checked_this_way(self):
        n, hold = walk(eth(10.0, mode=None))
        self.assertEqual(n, 9)


if __name__ == "__main__":
    unittest.main()

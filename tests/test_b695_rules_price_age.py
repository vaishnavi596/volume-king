"""B695: the Demo rules service and a price seen this very second (age 0 seconds).

The crypto paper engine writes each coin's price age in whole seconds, so a price that has just arrived has age 0. Such a
price is the freshest there is: the record table must fill from it, and the gold rule must be able to open on it.
A price with no age, or one older than 120 seconds, must still be taken as too old."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "tests"))
import delta_demo as dd  # noqa: E402
import delta_rules as dr  # noqa: E402
from test_b677_delta_demo import Clock  # noqa: E402
from test_b693_demo_rules import Fake  # noqa: E402

COINS = ("SOL", "BTC", "ETH", "GOLD")


def write_state(tmp, age, at):
    """the crypto engine's state file with every coin's price at the given age (seconds; None = no age)"""
    p = os.path.join(tmp, "state.json")
    rows = []
    for c in COINS:
        row = {"coin": c, "px": 3600.0 if c == "GOLD" else 100.0, "px_age": age, "fund": 0.01}
        if c == "GOLD":
            row.update({"adx": 25.0, "atr": 0.5, "groups": {"up": 3, "dn": 0}})
        rows.append(row)
    with open(p, "w") as f:
        json.dump({"at": at, "coins": rows, "settings": {"coin_fb": {"GOLD": {"base": 15.0, "lev": 10}}},
                   "fb_lines": {"f3_rr2": {"since": 1, "coins": {"SOL": 1.5, "GOLD": -0.5}}}}, f)
    return p


class PriceAge(unittest.TestCase):
    def run_rules(self, tmp, age, gold_on, loops=3):
        clock = Clock()
        pf = write_state(tmp, age, clock.t)
        r = dr.Rules(os.path.join(tmp, "rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(tmp, "h4.json"))
        g, b = Fake(px=3600.0, cv="0.001"), Fake(px=50000.0, cv="0.001")
        r.c = {"btc": b, "gold": g}
        dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": False, "gold": gold_on}})
        for _ in range(loops):
            clock.t += 10
            write_state(tmp, age, clock.t)
            r.tick()
        with open(os.path.join(r.dir, "state.json")) as f:
            st = json.load(f)
        return r, st

    def test_record_table_fills_from_a_price_of_age_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, st = self.run_rules(tmp, 0, gold_on=False)
            rows = st["table"]["rows"]
            for coin in COINS:
                got = sorted(k for k in rows[coin] if k != "f3")
                self.assertEqual(got, ["h32", "h8", "trend"],
                                 "record table for %s: expected the hedge 8, hedge 3+2 and 4-hour lines to be filled from a price "
                                 "seen 0 seconds ago, but the row only had %s" % (coin, got or "nothing"))

    def test_gold_rule_opens_on_a_price_of_age_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, st = self.run_rules(tmp, 0, gold_on=True, loops=1)
            self.assertIsNotNone(r.m["gold"]["pos"],
                                 "gold rule switched on, 3 of 4 votes UP, ADX 25, price seen 0 seconds ago: expected a LONG to open, "
                                 "but no trade opened and the rule said: %r" % r.m["gold"].get("note"))

    def test_gold_rule_opens_on_a_price_of_age_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, st = self.run_rules(tmp, 1, gold_on=True, loops=1)
            self.assertIsNotNone(r.m["gold"]["pos"], "price 1 second old: expected the gold LONG to open")

    def test_no_age_and_age_121_stay_too_old(self):
        for age in (None, 121):
            with tempfile.TemporaryDirectory() as tmp:
                r, st = self.run_rules(tmp, age, gold_on=True)
                rows = st["table"]["rows"]
                for coin in COINS:
                    got = sorted(k for k in rows[coin] if k != "f3")
                    self.assertEqual(got, [], "price age %r: expected no record-table line for %s, but got %s" % (age, coin, got))
                self.assertIsNone(r.m["gold"]["pos"], "price age %r: expected the gold rule to open nothing" % (age,))
                self.assertIn("पुराना", r.m["gold"].get("note") or "",
                              "price age %r: expected the gold rule to say the price is old" % (age,))


if __name__ == "__main__":
    unittest.main()

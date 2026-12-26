"""B702 (owner 26 Dec 12:13 idea, 12:24 "आप रुके नहीं, ये सबको लागू करें"): a record line beside the old bot - the same trades, stop 7% and target 5%,
and once the option is 3% up, out as soon as it falls 0.5 points (of the entry) from its best. Record only: the real bot's trades never change."""
import json
import os
import sys
import unittest

sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T   # noqa: E402
import test_v3_b667_reversed as R   # noqa: E402

ab = T.ab
MON = (2026, 12, 28)


class Base(unittest.TestCase):
    setUp, tearDown, enter, end_real = R.Reversed.setUp, R.Reversed.tearDown, R.Reversed.enter, R.Reversed.end_real


class Lock(Base):
    def setUp(self):
        Base.setUp(self)
        self.t[0] = T.ts(10, 0, MON)

    def lock(self):
        self.enter()
        w = next(x for x in self.bot.state["twins"] if x["kind"] == "L3")
        self.assertEqual((w["side"], w["entry"], w["stop"], w["target"]), ("CE", 100.0, round(100.0 * (1 - ab.SIMPLE_STOP_PCT / 100.0), 2), 105.0))
        return w

    def go(self, px, s=3):
        self.px["CE"] = px
        self.t[0] += s
        self.bot.fast_manage()

    def test_out_half_a_point_below_the_best_after_three_percent(self):
        w = self.lock()
        self.go(102.9)
        self.go(102.0)                       # not armed yet: nothing happens below 3%
        self.assertIsNone(w.get("exit"))
        self.go(104.2)
        self.assertEqual(w["arm"][1], 104.2)
        self.go(103.8)                       # 0.4 back: still in
        self.assertIsNone(w.get("exit"))
        self.go(103.6)                       # 0.6 back: out at the price seen
        self.assertEqual((w["exit"]["reason"], w["exit"]["px"], w["exit"]["pnl"]), ("LOCK", 103.6, round(3.6 * 75 - 50, 2)))
        d = self.bot.duel()
        self.assertEqual((d["lk"]["n"], d["lk"]["w"], d["lk"]["net"], d["lk"]["from"]), (1, 1, 220, "2026-12-28"))
        self.assertEqual(self.bot.state["journal"][-1]["l3"]["x"][2], "LOCK")
        self.assertEqual(len(self.opened), 1)                         # nothing traded for the record
        with open(os.path.join(self.bot.deep.folder, "duel-days.jsonl"), encoding="utf-8") as fh:
            r = [x for x in map(json.loads, fh) if x["kind"] == "L3"]
        self.assertEqual([(x["rid"], x["x"][2], x["arm"][1]) for x in r], [("p1", "LOCK", 104.2)])

    def test_target_and_stop_as_the_real_trades(self):
        w = self.lock()
        self.go(105.3)
        self.assertEqual((w["exit"]["reason"], w["exit"]["pnl"]), ("TARGET", 325.0))

    def test_stop_before_three_percent(self):
        w = self.lock()
        self.go(101.0)
        self.go(90.0)
        self.assertEqual((w["exit"]["reason"], w["exit"]["px"]), ("STOP_LOSS", 90.0))

    def test_a_drop_from_high_to_the_stop_is_booked_as_the_stop(self):
        w = self.lock()
        self.go(104.0)
        self.go(90.0)
        self.assertEqual(w["exit"]["reason"], "STOP_LOSS")

    def test_ends_at_1515(self):
        w = self.lock()
        self.go(102.0)
        self.t[0] = T.ts(15, 15, MON)
        self.go(101.0, 1)
        self.assertEqual(w["exit"]["reason"], "BOT_SQUARE_OFF")


class Before(Base):
    def test_no_lock_record_before_28_dec(self):
        self.enter()
        self.assertFalse([x for x in self.bot.state["twins"] if x["kind"] == "L3"])
        self.assertEqual(self.bot.duel()["lk"]["n"], 0)


class Report(unittest.TestCase):
    def test_lock_days_line(self):
        import tempfile
        import server_report as sr
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("अभी कोई दिन नहीं", sr._lock_days(d))
            with open(os.path.join(d, "duel-days.jsonl"), "w", encoding="utf-8") as fh:
                for day, pnl, why in (("2026-12-28", 220.0, "LOCK"), ("2026-12-28", -575.0, "STOP_LOSS"), ("2026-12-29", 325.0, "TARGET")):
                    fh.write(json.dumps({"d": day, "kind": "L3", "x": [1, 2, why, pnl]}, ensure_ascii=False) + "\n")
                fh.write(json.dumps({"d": "2026-12-29", "kind": "S10", "x": [1, 2, "TARGET", 999]}) + "\n")
            self.assertEqual(sr._lock_days(d), "M9L|ताला3/0.5|29-12 n1 w1 नेट +325 ताले0|28-12 n2 w1 नेट -355 ताले1")


if __name__ == "__main__":
    unittest.main()


import test_v3_b667_phone_page as ph   # noqa: E402


class Phone(ph.Phone):
    def test_line_beside_the_others_and_in_the_past_table(self):
        t = self.home()
        live = t.split("पीछे का हिसाब")[0]
        self.assertIn("3% पर चालू, 0.5% लौटे", live)
        self.assertLess(live.index("स्टॉप 10 / टारगेट 7"), live.index("3% पर चालू, 0.5% लौटे"))
        self.assertIn("सबसे ऊँचे से 0.5% लौटते ही निकलना", live)
        self.assertIn("-₹12,371", t.split("पीछे का हिसाब")[1])
        both = dict(ph.V["both"], lk={"n": 2, "open": 0, "w": 1, "l": 1, "net": -355, "tn": 2, "tw": 1, "tnet": -355, "from": "2026-12-28"})
        self.assertIn("-₹355", self.home(both=both).split("पीछे का हिसाब")[0])

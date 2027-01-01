"""B738 (owner 1 Jan 12:02): Home warns when the main bot has closed 3 trading days in a row at a loss after costs. It only tells."""
import sys
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import auto_bot as ab   # noqa: E402
import brief_report as br   # noqa: E402
import rules_book as rb   # noqa: E402
import rules_home as rh   # noqa: E402
from screen_map_b733 import place   # noqa: E402
from test_v3_b725_rules_home import cards, ui   # noqa: E402


def at(d, h=11, m=0):
    return datetime(2026, 12, d, h, m, tzinfo=ab.IST).timestamp()


def tr(d, net, **k):
    return dict({"id": "%d%s" % (d, net), "t": at(d, 10), "exit": {"t": at(d, 10, 30), "pnl": net / 3.0, "all": net}}, **k)


def run(journal, now):
    got = ab.AutoBot.loss_run(NS(state={"journal": journal}, clock=lambda: now), now)
    return (got or {}).get("n", 0), (got or {}).get("net")


OLD = [tr(18, 3746.0), tr(21, -4452.0), tr(22, -2848.0)]


class Days(unittest.TestCase):
    def test_days_in_a_row_with_the_real_money(self):
        self.assertEqual(run(OLD + [tr(23, 500.0), tr(23, -8972.0)], at(24)), (3, -15772))
        self.assertEqual(run(OLD, at(23)), (2, -7300))

    def test_a_day_in_profit_ends_it_and_an_even_one_too(self):
        self.assertEqual(run(OLD + [tr(23, -9.0), tr(24, 647.0)], at(28)), (0, None))
        self.assertEqual(run(OLD + [tr(23, 0.0)], at(28)), (0, None))

    def test_a_day_without_a_closed_trade_neither_counts_nor_breaks(self):
        never = {"id": "n", "t": at(23), "exit": {"t": at(23), "pnl": None}}   # a waiting order that never filled
        self.assertEqual(run(OLD + [never, tr(28, -100.0)], at(29)), (3, -7400))

    def test_today_only_when_it_is_over(self):
        j = OLD + [tr(23, -100.0)]
        self.assertEqual(run(j, at(23, 12)), (2, -7300))
        self.assertEqual(run(j, at(23, 15, 20)), (3, -7400))
        self.assertEqual(run(j + [dict(tr(23, 0), exit=None)], at(23, 15, 25)), (2, -7300), "one still open")
        self.assertEqual(run(OLD + [tr(23, -1.0), tr(24, 900.0)], at(24, 12)), (3, -7301), "today's profit counts at the close")
        self.assertEqual(run(OLD + [tr(23, -1.0), tr(24, 900.0)], at(24, 16)), (0, None))

    def test_the_owners_own_taps_are_not_the_bots(self):
        self.assertEqual(run(OLD + [tr(23, 9000.0, label="हाथ से चुना (बोर्ड)")], at(24)), (2, -7300))

    def test_changes_nothing(self):
        j = OLD + [tr(23, -9.0)]
        keep = repr(j)
        run(j, at(24))
        self.assertEqual(repr(j), keep)
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("loss_run"), 1, "no trade decision reads it")


RUN = {"n": 3, "net": -12604, "days": [["2026-12-29", -5284], ["2026-12-30", -4032], ["2026-12-31", -3288]]}


class Shown(unittest.TestCase):
    def home(self, r):
        v = rh.data(cards(run=r))
        u, _ = ui()
        return u.main(rh.row_of(v, "main"), v["at"], [u.p.txt("INSIDE")], [u.p.txt("OPEN"), u.p.txt("NAMES")]).text()

    def test_home_warns_from_three_under_the_open_trades_and_the_names(self):
        t = self.home(RUN)
        for s in ("⚠ मुख्य बोट लगातार 3 दिन घाटे में: कुल -₹12,604", "29 दिसं -₹5,284 • 30 दिसं -₹4,032 • 31 दिसं -₹3,288"):
            self.assertIn(s, t)
        self.assertTrue(t.index("OPEN") < t.index("NAMES") < t.index("लगातार") < t.index("रात के 5 नाम") < t.index("INSIDE"))
        self.assertIn("आख़िरी 3 दिन: 29 दिसं", self.home(dict(RUN, n=7)))

    def test_quiet_below_three_and_with_an_older_server(self):
        for r in (None, dict(RUN, n=2), {}, {"n": "3"}):
            self.assertNotIn("लगातार", self.home(r))

    def test_in_the_full_report(self):
        line = lambda r: br.rule_line(rb.main_row({"main": {"on": True, "run": r}}, 1798707600.0))   # noqa: E731
        t = line(RUN)
        self.assertIn("|loss days 3 -12604 WARN", t)
        t = line(dict(RUN, n=1, net=-5))
        self.assertIn("|loss days 1 -5", t)
        self.assertNotIn("WARN", t)
        self.assertNotIn("loss days", line(None))
        for s in ("⚠ मुख्य बोट लगातार 3 दिन घाटे में: कुल -₹12,604", "29 दिसं -₹5,284 • 30 दिसं -₹4,032", "आख़िरी 5 दिन: 29 दिसं -₹5,284 • 30 दिसं -₹4,032"):
            self.assertTrue(place(s), s)

    def test_the_server_sends_it(self):
        self.assertIn('"run": au.loss_run(now)', (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8"))
        self.assertIsNone(rb.main_row({"main": {}}, 1798707600.0)["run"])


if __name__ == "__main__":
    unittest.main()

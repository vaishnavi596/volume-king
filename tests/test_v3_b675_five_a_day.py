"""B675 (owner 24 Dec "5 शेयर चुनेंगे जिसमें सबसे ज़्यादा हो और उसी में अपना वो ट्रेड करे"): five shares every day, paper only, beside the 3-times rule."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import test_v3_b667_morning_pick as M   # noqa: E402
import test_v3_b667_phone_page as P     # noqa: E402

mp, D0, D1, ts = M.mp, M.D0, M.D1, M.ts


class Two(M.Market):
    """The tiny live feed with both versions on it, each with a paper book of its own."""

    def __init__(self, base, names):
        M.Market.__init__(self, base, names)
        self.book5 = M.PaperEngine(clock=lambda: self.now)
        self.book5.quote_fn = self.quote
        self.books = M.PaperBooks(self.paper, self.m9book, self.book5)

        def open_(n, exp, k, s, c, entry, stop, ba):
            pos = self.book5.open_option("%s %g %s %s" % (n, k, s, exp), {"seg": c["seg"], "sid": c["sid"]}, c["lot"], 1, entry, stop, None)
            self.book5.set_carry(pos["id"], False)
            self.book5.mark(pos["id"], src=mp.SRC, at_bid=True, ba=ba)
            return pos
        deps = dict(self.bot.deps, open=open_, close=self.book5.close, position=lambda i: next((dict(p) for p in self.book5.positions if p["id"] == i), None))
        self.five = mp.FiveBot(base, deps, self.bot, clock=lambda: self.now)

    def at(self, h, m, s=0):
        self.now = ts(D1, h, m, s)
        self.books.observe({k: self.quote(*v)["ltp"] for k, v in self.books.open_instruments().items() if self.quote(*v)})
        self.bot.step()
        self.five.step()

    def got(self):
        return [t["n"] for t in self.five.s["day"]["trades"] if t.get("id")]


class Five(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.names = ["N%02d" % i for i in range(12)]
        rows = {n: {"ok": True, "why": [], "v16": 10000, "rng": 2.0} for n in self.names}
        rows["N11"] = {"ok": False, "why": ["bars"], "v16": 10000}      # B688: only a share without clean data (or without any option) stays out
        mp.write_json(os.path.join(self.dir.name, mp.READY_FILE), {"v": 1, "for": D1, "data": D0, "made": ts(D0, 19, 10), "rows": rows, "top": self.names[:5], "n": [12, 12, 11], "whole": True})
        self.m = Two(self.dir.name, self.names)
        for i, n in enumerate(self.names):                  # N00 0.5 times ... N10 1.5 times, N11 (its candles were not whole) 9 times; all up
            self.move(n, 0.5 + 0.1 * i, 1.0 + 0.01 * i)
        self.move("N11", 9.0, 2.0)

    def move(self, n, x, pct):
        self.m.stock[n].update(vol=int(round(10000 * x)), ltp=1000.0 * (1 + pct / 100.0))

    def go(self):
        for h, mi in ((9, 5), (9, 10), (9, 15), (9, 21), (9, 28), (9, 30)):
            self.m.at(h, mi)
        self.assertEqual(self.m.five.s["day"]["trades"], [])
        self.m.at(9, 31, 1)
        self.m.at(9, 31, 3)

    def test_five_every_day_whatever_the_volume(self):
        """A day like 24 Dec: nobody above 3 times. The old rule buys nothing, this one its five - all CALL, more than 3 on one side."""
        self.go()
        self.assertEqual(self.m.bot.s["day"]["st"], "picked")             # N11 is above 3 times but has no usable option: only a record there
        self.assertEqual(self.m.paper.positions, [])
        self.assertEqual(self.m.got(), ["N10", "N09", "N08", "N07", "N06"])
        self.assertEqual(len(self.m.book5.open_positions()), 5)
        b = self.m.five.block()
        self.assertEqual((b["split"], b["left"], b["today"]["n"], b["of"]), ([5, 0], [["N11", 8.99, "कैंडल अधूरी"]], 5, 5))
        self.m.at(12, 0)
        self.m.at(15, 14, 1)
        self.m.at(15, 15, 5)
        self.assertEqual((self.m.book5.open_positions(), self.m.five.s["day"]["st"]), ([], "done"))
        self.assertEqual((self.m.five.totals()["m"]["n"], self.m.five.totals()["hedge"]["n"], self.m.bot.totals()["m"]["n"]), (5, 5, 0))
        self.assertEqual({t["why"] for t in self.m.five.s["day"]["trades"]}, {"TIME_1514"})
        with open(os.path.join(self.dir.name, "top5-days.jsonl"), encoding="utf-8") as fh:
            r = json.loads(fh.readline())
        self.assertEqual((r["d"], len(r["rank"]), len(r["trades"])), (D1, 11, 5))

    def test_a_share_in_both_versions_is_counted_once_in_each(self):
        self.move("N03", 4.0, -1.5)
        self.go()
        self.assertEqual(self.m.got()[0], "N03")
        t5, t3 = self.m.five.s["day"]["trades"][0], self.m.trade("N03")
        self.assertEqual((t5["sid"], t5["s"]), (t3["sid"], "PE"))
        self.assertNotEqual(t5["id"], t3["id"])
        self.m.q[t3["sid"]] = (29.0, 29.6, 29.5)
        self.m.at(10, 30)
        self.assertEqual((t5["why"], t3["why"], t5["net"], t3["net"]), ("STOP_LOSS", "STOP_LOSS", t3["net"], t3["net"]))
        self.assertEqual((self.m.bot.totals()["m"]["n"], self.m.five.totals()["m"]["n"]), (1, 1))
        v = self.m.bot.view()
        self.assertEqual((v["both"]["m"]["n"], v["five"]["today"]["n"], v["five"]["split"]), (1, 5, [4, 1]))

    def test_a_name_that_cannot_be_bought_makes_room_for_the_next(self):
        sid = self.m.con["N10|2026-12-29|1020|CE"][1]
        self.m.q[sid] = (38.0, 41.0)                                      # a gap of 7%
        self.go()
        self.assertEqual(self.m.got(), ["N09", "N08", "N07", "N06"])
        self.m.at(9, 33, 2)
        self.m.at(9, 33, 4)
        self.assertEqual(self.m.got(), ["N09", "N08", "N07", "N06", "N05"])
        self.assertEqual(self.m.five.block()["miss"], [["N10", "ख़रीद-बिक्री का फ़र्क़ बड़ा"]])
        self.m.at(9, 50)
        self.assertEqual(len(self.m.five.s["day"]["trades"]), 6)

    def test_no_place_is_filled_after_0938(self):
        self.m.q = {row[1]: None for row in self.m.con.values()}          # no option has a price
        self.go()
        for mi in range(32, 50):
            self.m.at(9, mi, 30)
        self.assertEqual(self.m.got(), [])
        self.assertTrue(all(t["st"] == "miss" for t in self.m.five.s["day"]["trades"]))
        self.assertLessEqual(len(self.m.five.s["day"]["trades"]), 20)

    def test_skip_flat_and_missing_names_are_passed_over(self):
        self.m.now = ts(D0, 21, 0)
        self.m.bot.set_skip("N10", True)
        self.move("N09", 1.4, 0.0)
        self.m.stock.pop("N08")
        self.go()
        self.assertEqual(self.m.got(), ["N07", "N06", "N05", "N04", "N03"])
        self.assertEqual({n: w for n, _x, w in self.m.five.s["day"]["left"]}, {"N10": "skip", "N09": "flat", "N11": "bars"})

    def test_no_list_no_data_and_a_server_that_was_off_buy_nothing(self):
        d = mp.read_json(os.path.join(self.dir.name, mp.READY_FILE))
        mp.write_json(os.path.join(self.dir.name, mp.READY_FILE), dict(d, **{"for": D0}))
        self.m.at(9, 31, 1)
        self.assertEqual((self.m.five.s["day"]["st"], self.m.five.s["day"]["trades"]), ("noready", []))
        mp.write_json(os.path.join(self.dir.name, mp.READY_FILE), d)
        for f in (mp.STATE_FILE, "top5-state.json"):
            os.remove(os.path.join(self.dir.name, f))
        m = Two(self.dir.name, self.names)
        m.stock = self.m.stock
        m.at(11, 0)
        self.assertEqual((m.bot.s["day"]["st"], m.five.s["day"]["st"], m.book5.positions, m.paper.positions), ("nodata", "nodata", [], []))

    def test_restart_keeps_the_five(self):
        self.go()
        b = mp.FiveBot(self.dir.name, self.m.five.deps, self.m.bot, clock=lambda: self.m.now)
        b.step()
        b.step()
        self.assertEqual((len(self.m.book5.open_positions()), len(b.s["day"]["trades"])), (5, 5))

    def test_a_stop_gives_a_second_try_only_as_a_record(self):
        self.go()
        t = self.m.five.s["day"]["trades"][0]
        self.m.q[t["sid"]] = (29.0, 29.6, 29.5)
        self.m.at(10, 30)
        self.m.at(10, 35, 1)
        self.m.at(10, 35, 3)
        two = self.m.five.s["day"]["trades"][-1]
        self.assertEqual((two["two"], two["st"], two.get("id")), (1, "open", None))
        self.assertEqual(len(self.m.book5.positions), 5)
        self.assertEqual(self.m.five.block()["today"]["n"], 5)

    def test_a_weak_start_is_shown_but_stops_nothing(self):
        self.m.five.s["closed"] = [{"d": D0, "s": "CE", "real": True, "in": 40.0, "lot": 250, "net": -900, "cost": 90, "low": -900}] * 60
        self.assertEqual((self.m.five.check()["n"], self.m.five.check()["paused"]), (60, False))
        self.go()
        self.assertEqual(len(self.m.got()), 5)

    def test_report_lines(self):
        self.assertEqual(mp.five_lines(self.dir.name), ["M5|रोज़ के 5: अभी शुरू नहीं"])
        self.move("N03", 4.0, -1.5)
        self.go()
        self.m.at(15, 14, 1)
        self.m.at(15, 15, 5)
        o = mp.five_lines(self.dir.name)
        self.assertIn("सौदे 5 (CALL 4 PUT 1)", o[0])
        self.assertIn("N11 x8.99:bars", o[0])
        self.assertEqual(len([x for x in o if x.startswith("M5T|")]), 5)
        self.assertRegex(o[-1], r"कुल n5 .*3 गुना से ऊपर n1 .*नीचे n4 .*CALL n4 .*PUT n1 ")

    def test_the_phone_shows_the_servers_own_block(self):
        self.go()
        v = dict(P.V, five=self.m.five.block())
        t = P.page().home(v, D1, {"go_watch": None, "ask_skip": None, "ask_close": None}).text()
        for s in ("आज के 5 नाम", "N10", "N06", "दिशा: CALL 5, PUT 0", "वॉल्यूम ज़्यादा था पर नहीं लिए: N11 (कैंडल अधूरी)", "3 गुना वाला नियम, अलग हिसाब: आज 1 सौदे", "आज के चुने नाम: 1", "BSE",
                  "रोज़ के 5 (09:31)", "3 गुना वाला (09:31)", "रोज़ के 5 की पहली जाँच 60 सौदों पर", "सबसे ज़्यादा, रोज़ पक्के 5", "नहीं तो अगला नाम", "पुराना बोट"):
            self.assertIn(s, t)
        self.assertNotIn("सुबह 09:31 | ", t)
        self.m.five.s["day"] = {}
        t = P.page().home(dict(v, five=self.m.five.block()), D1, {"go_watch": None, "ask_skip": None, "ask_close": None}).text()
        self.assertIn("सुबह 09:31 पर चुने जाएँगे, रोज़ पक्के 5", t)


class Backup(unittest.TestCase):
    """The installer's own patch of the nightly backup script, run on the script the first installer writes."""

    def test_new_files_and_one_more_try(self):
        read = lambda n: open(os.path.join(M.ROOT, "ops", n), encoding="utf-8").read()
        patch = re.search(r"<<'PYC'.*?\n(.*?)\nPYC\n", read("install_server_away_20261127.sh"), re.S).group(1)
        full = re.search(r"<<'PYEOF'\n(.*?)\nPYEOF\n", read("install_journal_backup_20261209.sh"), re.S).group(1) + "\n"
        old = re.sub(r"    if c == 409:.*?\n.*?\n", "", full).replace('("top5-state.json", PRIV), ("top5-days.jsonl", PRIV), ("paper_state.json.top5.json", RUNTIME), ', "")
        self.assertNotIn("B675", old)
        with tempfile.TemporaryDirectory() as d:
            p, q = os.path.join(d, "bk.py"), os.path.join(d, "patch.py")
            for f, s in ((p, old), (q, patch)):
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(s)
            subprocess.run([sys.executable, q, p], check=True)
            new = open(p, encoding="utf-8").read()
        compile(new, "bk", "exec")
        self.assertEqual((new.count("B675"), new.count('"top5-state.json"'), new.count('"paper_state.json.top5.json"'), new.count('api("PUT"')), (1, 1, 1, 2))
        self.assertIn('("paper_state.json", RUNTIME)', new)


if __name__ == "__main__":
    unittest.main()

"""B723 (owner 30 Dec "ज़रूरी नहीं कि हम लोग 5 ही शेयर रखें, 3 भी रख सकते हैं, 2 भी रख सकते हैं ... जैसा मार्केट हो"): the 09:31 shares, 0 to 5 a day - volume above 3
times AND an option of Rs 80 or more. The old way (always five) goes on untouched as a record; the main bot is not touched at all."""
import importlib.util
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import test_v3_b667_morning_pick as M   # noqa: E402
import test_v3_b667_phone_page as P     # noqa: E402
import test_v3_b675_five_a_day as F     # noqa: E402

mp, D0, D1, ts = M.mp, M.D0, M.D1, M.ts
ACT = {"go_watch": None, "ask_skip": None, "ask_close": lambda *a: None}


class Three(F.Two):
    """The tiny live feed with all three 09:31 lines; every option costs what the test says (40 when it says nothing)."""

    def __init__(self, base, names, with_strict=True):
        F.Two.__init__(self, base, names)
        self.px, self.name_of = {}, {row[1]: key.split("|")[0] for key, row in self.con.items()}
        self.book6 = M.PaperEngine(clock=lambda: self.now)
        self.book6.quote_fn = self.quote
        self.books = M.PaperBooks(self.paper, self.m9book, self.book5, self.book6)

        def open_(n, exp, k, s, c, entry, stop, ba):
            pos = self.book6.open_option("%s %g %s %s" % (n, k, s, exp), {"seg": c["seg"], "sid": c["sid"]}, c["lot"], 1, entry, stop, None)
            self.book6.set_carry(pos["id"], False)
            self.book6.mark(pos["id"], src=mp.SRC, at_bid=True, ba=ba)
            return pos
        deps = dict(self.bot.deps, open=open_, close=self.book6.close, position=lambda i: next((dict(p) for p in self.book6.positions if p["id"] == i), None))
        self.strict = mp.StrictBot(base, deps, self.bot, clock=lambda: self.now) if with_strict else None

    def quote(self, seg, sid):
        n = self.name_of.get(sid)
        if n in self.px:
            p = self.px[n]
            return None if p is None else {"bid": round(p * 0.996, 2), "ask": p, "ltp": p, "t": self.now}
        return F.Two.quote(self, seg, sid)

    def at(self, h, m, s=0):
        F.Two.at(self, h, m, s)
        if self.strict:
            self.strict.step()

    def bought(self):
        return [t["n"] for t in self.strict.s["day"]["trades"] if t.get("id")]


class Strict(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.names = ["N%02d" % i for i in range(12)]
        rows = {n: {"ok": True, "why": [], "v16": 10000, "rng": 2.0} for n in self.names}
        mp.write_json(os.path.join(self.dir.name, mp.READY_FILE), {"v": 1, "for": D1, "data": D0, "made": ts(D0, 19, 10), "rows": rows, "top": self.names[:5], "n": [12, 12, 12], "whole": True})
        self.m = Three(self.dir.name, self.names)
        self.quiet(self.m)

    def quiet(self, m):
        for i, n in enumerate(self.names):                      # nobody above 3 times: N00 0.5 ... N11 1.6
            m.stock[n].update(vol=int(round(10000 * (0.5 + 0.1 * i))), ltp=1000.0 * (1.01 + 0.0001 * i))

    def move(self, n, x, pct=1.0, px=None, m=None):
        m = m or self.m
        m.stock[n].update(vol=int(round(10000 * x)), ltp=1000.0 * (1 + pct / 100.0))
        if px is not None:
            m.px[n] = px or None

    def go(self, m=None, last=33):
        m = m or self.m
        for h, mi in ((9, 5), (9, 10), (9, 15), (9, 21), (9, 28), (9, 30)):
            m.at(h, mi)
        for mi in range(31, last + 1):
            for s in (1, 3, 30):
                m.at(9, mi, s)

    def close(self, m=None):
        m = m or self.m
        m.at(15, 14, 1)
        m.at(15, 15, 5)

    def test_as_many_as_the_market_gives(self):
        for x in ((), ("N03",), ("N03", "N05"), ("N03", "N05", "N07"), tuple("N%02d" % i for i in range(7))):
            with tempfile.TemporaryDirectory() as d:
                mp.write_json(os.path.join(d, mp.READY_FILE), mp.read_json(os.path.join(self.dir.name, mp.READY_FILE)))
                m = Three(d, self.names)
                self.quiet(m)
                for i, n in enumerate(x):
                    self.move(n, 9.0 - i, 1.0 if i % 2 else -1.0, 90.0, m)
                self.go(m)
                self.assertEqual(m.bought(), list(x[:5]))                 # most volume first, never more than five
                self.assertEqual(len(m.got()), 5)                         # the old way: five on each of these days
                self.close(m)
                self.assertEqual((m.book6.open_positions(), m.strict.s["day"]["st"], m.strict.totals()["m"]["n"]), ([], "done", len(x[:5])))

    def test_both_conditions_and_the_edges(self):
        self.move("N01", 3.0, px=200.0)                          # exactly 3 times is not above 3 times
        self.move("N02", 3.02, px=80.0)                          # exactly Rs 80 is enough
        self.move("N03", 8.0, px=79.95)
        self.move("N04", 6.0, px=0)                              # no price at all
        self.go()
        self.assertEqual(self.m.bought(), ["N02"])
        b = self.m.strict.block()
        self.assertEqual([[x[0], round(x[1], 1) if x[1] > 4 else x[1], x[2]] for x in b["over"]], [["N03", 8.0, "ऑप्शन ₹80 से सस्ता"], ["N04", 6.0, "ऑप्शन का भाव नहीं मिला"], ["N02", 3.02, None]])
        self.assertEqual((b["over"][0][3], b["top"][0], b["prem"], b["vol_x"]), (79.95, "N03", 80.0, 3.0))
        self.assertIn("N03", self.m.got())                       # the old way still buys the cheap one

    def test_a_day_without_a_trade_says_how_near_it_was(self):
        self.go()
        b = self.m.strict.block()
        self.assertEqual((b["st"], b["over"], b["top"], b["today"]["n"], b["since"]), ("none", [], ["N11", 1.6], 0, D1))
        self.close()
        b = self.m.strict.block()
        self.assertEqual((b["st"], b["top"]), ("done", ["N11", 1.6]))
        with open(os.path.join(self.dir.name, "strict-days.jsonl"), encoding="utf-8") as fh:
            r = json.loads(fh.readline())
        self.assertEqual((r["d"], r["trades"], r["top"]), (D1, [], ["N11", 1.6]))
        self.assertEqual(b["old"]["n"], 5)

    def test_stop_close_hedge_and_equal_money(self):
        self.move("N03", 5.0, px=100.0)
        self.move("N05", 4.0, px=100.0)
        self.go()
        a, b = self.m.strict.s["day"]["trades"]
        self.assertEqual((a["stop"], a["money"], a["in"]), (75.0, 100 * a["lot"], 100.0))
        self.m.px["N03"] = 74.0
        self.m.at(11, 0)
        self.assertEqual((a["st"], a["why"]), ("out", "STOP_LOSS"))
        self.m.px["N05"] = 130.0
        self.close()
        self.assertEqual((b["st"], b["why"]), ("out", "TIME_1514"))
        for t in (a, b):
            self.assertAlmostEqual(t["eq"], (t["net"] + 50.0) / (100.0 * t["lot"]) * 15000 - 50, delta=1)
        c = self.m.strict.s["closed"]
        self.assertEqual([x["eq"] for x in c if x["real"]], [a["eq"], b["eq"]])
        tot = self.m.strict.totals()
        self.assertEqual((tot["m"]["n"], tot["eq"]["sum"], tot["hedge"]["n"]), (2, a["eq"] + b["eq"], 2))
        o = "\n".join(mp.strict_lines(self.dir.name))
        for s in ("K5|", "सौदे 2", "K5T|N03 CE", "K5T|N05 CE", "बराबर पैसा %s" % a["eq"], "K5S|", "उन्हीं दिनों पुराना तरीका n5"):
            self.assertIn(s, o)
        self.assertEqual(mp.strict_lines("/nowhere"), ["K5|09:31 दोनों शर्त वाले: अभी शुरू नहीं"])

    def test_the_other_lines_do_not_notice_it(self):
        """The same busy day with and without the new rule: the 3-times rule and the five a day end with the same state and the same trades, field by field."""
        out = []
        for on in (True, False):
            with tempfile.TemporaryDirectory() as d:
                mp.write_json(os.path.join(d, mp.READY_FILE), mp.read_json(os.path.join(self.dir.name, mp.READY_FILE)))
                m = Three(d, self.names, on)
                self.quiet(m)
                for i, n in enumerate(("N02", "N03", "N05", "N06", "N08")):
                    self.move(n, 8.0 - i, 1.5 if i % 2 else -1.2, (30.0, 90.0, 120.0, 0, 95.0)[i], m)
                self.go(m, 39)
                m.px["N03"] = 60.0
                m.at(10, 30)
                m.at(10, 36)
                m.at(10, 36, 5)
                self.close(m)
                v = m.bot.view()
                v.pop("strict", None)
                bare = lambda s: json.loads(json.dumps(s), object_hook=lambda o: {k: x for k, x in o.items() if k != "id"})      # ids are random
                out.append(bare([m.bot.s, m.five.s, v, mp.report_lines(d, m.now), mp.five_lines(d)]))
        self.assertEqual(out[0], out[1])
        self.assertGreater(len(out[0][1]["closed"]), 4)

    def test_the_main_bot_never_reads_these_picks(self):
        """The main bot trades the evening's list from the first book; this module has no way into either."""
        root = M.ROOT

        def read(*n):
            with open(os.path.join(root, *n), encoding="utf-8") as fh:
                return fh.read()
        for f in ("auto_bot.py", "night_five.py", "clone_signal_runner.py"):
            for word in ("StrictBot", "FiveBot", "strict-state", "top5-state", 'm9["'):
                self.assertNotIn(word, read("backend", f), f)
        gw = read("backend", "clone_v2_gateway.py")
        self.assertIn('**m9_book(paper_strict, "09:31")), m9["bot"])', gw)
        self.assertIn('PaperBooks(paper, paper_m9, paper_five, paper_strict)', gw)
        self.assertNotIn("night", inspect.getsource(mp.StrictBot).split('"""')[2])
        self.move("N03", 5.0, px=100.0)
        self.go()
        ids = {t["id"] for t in self.m.strict.s["day"]["trades"] if t.get("id")}
        self.assertEqual({p["id"] for p in self.m.book6.positions}, ids)
        for b in (self.m.paper, self.m.m9book, self.m.book5):
            self.assertFalse(ids & {p["id"] for p in b.positions})

    def test_a_restart_and_a_late_server(self):
        self.move("N03", 5.0, px=100.0)
        self.go()
        b = mp.StrictBot(self.dir.name, self.m.strict.deps, self.m.bot, clock=lambda: self.m.now)
        b.step()
        b.step()
        self.assertEqual((len(self.m.book6.open_positions()), len(b.s["day"]["trades"])), (1, 1))
        with tempfile.TemporaryDirectory() as d:
            mp.write_json(os.path.join(d, mp.READY_FILE), mp.read_json(os.path.join(self.dir.name, mp.READY_FILE)))
            m = Three(d, self.names)
            m.stock = self.m.stock
            m.at(11, 0)
            self.assertEqual((m.strict.s["day"]["st"], m.book6.positions, m.strict.block()["over"]), ("nodata", [], []))

    def test_no_dear_lot_no_wide_gap_and_a_name_taken_off(self):
        self.m.now = ts(D0, 21, 0)
        self.m.bot.set_skip("N02", True)
        self.move("N02", 7.0, px=100.0)
        self.move("N03", 6.0, px=5000.0)
        self.move("N04", 5.0, px=100.0)
        self.go()
        self.assertEqual(self.m.bought(), ["N04"])
        self.assertEqual([x[2] for x in self.m.strict.block()["over"]], ["आपने हटाया", "लॉट महँगा", None])


class RecordedDays(unittest.TestCase):
    """28 to 30 Dec 2026 as the server wrote them down: the volume of each of the 15 names bought (and 3 passed over) and what its option cost at 09:31."""
    DAYS = {"28": (("DRREDDY", 3.91, 57.9), ("JIOFIN", 1.03, 5.86), ("BAJAJFINSV", 0.93, 42.0), ("SBIN", 0.75, 29.2), ("HDFCLIFE", 0.71, 15.8), ("TECHM", 0.68, 32.85)),
            "29": (("TATACONSUM", 11.91, 29.8), ("BAJAJ-AUTO", 2.23, 309.85), ("DIVISLAB", 1.89, 516.1), ("DRREDDY", 1.37, 48.0), ("INDIGO", 1.13, 147.6), ("MARUTI", 1.02, 317.95), ("MAXHEALTH", 0.93, 28.05)),
            "30": (("BAJAJFINSV", 4.51, 49.85), ("DIVISLAB", 2.32, 381.55), ("JIOFIN", 1.95, 6.13), ("INDIGO", 1.78, 180.0), ("BAJFINANCE", 1.19, 32.7))}

    def test_none_of_the_three_days_had_a_trade_and_the_card_says_why(self):
        want = {"28": "DRREDDY, 3.9 गुना: ऑप्शन ₹80 से सस्ता (₹57.9)", "29": "TATACONSUM, 11.9 गुना: ऑप्शन ₹80 से सस्ता (₹29.8)", "30": "BAJAJFINSV, 4.5 गुना: ऑप्शन ₹80 से सस्ता (₹49.9)"}
        for d, names in self.DAYS.items():
            with tempfile.TemporaryDirectory() as base:
                all_ = [n for n, _x, _p in names]
                rows = {n: {"ok": True, "why": [], "v16": 10000, "rng": 2.0} for n in all_}
                mp.write_json(os.path.join(base, mp.READY_FILE), {"v": 1, "for": D1, "data": D0, "made": ts(D0, 19, 10), "rows": rows, "top": all_[:5], "n": [len(all_)] * 3, "whole": True})
                m = Three(base, all_)
                for n, x, p in names:
                    m.stock[n].update(vol=int(round(10000 * x)), ltp=1010.0)
                    m.px[n] = p
                Strict.go(self, m)
                self.assertEqual((m.bought(), len(m.strict.block()["over"])), ([], 1), d)
                self.assertGreater(len(m.got()), 0)                  # (the lots here are not the real ones, so not all of the five)
                k = m.strict.block()
                a, _b, why = P.mpg.strict_words(k)
                self.assertEqual((a, why), ("आज सौदा नहीं: 1 शेयर 3 गुना से ऊपर था, पर दोनों शर्तें पूरी नहीं हुईं", [want[d]]))


class Phone(Strict):
    def block(self):
        v = self.m.bot.view()
        return dict(P.V, five=v["five"], strict=v["strict"], ready=v["ready"], at=v["at"])

    def text(self, v=None, act=ACT):
        return P.whole(v or self.block(), D1, act)

    def test_card(self):
        self.move("N03", 5.0, px=100.0)
        self.move("N05", 4.0, px=50.0)
        self.m.now = ts(D1, 9, 0)
        t = self.text()
        for s in ("09:31 वाले शेयर, पेपर | 09:31 पर", "सुबह 09:31 पर चुने जाएँगे, 0 से 5 शेयर", "वॉल्यूम आम दिन से 3 गुना से ज़्यादा और ऑप्शन ₹80 या उससे महँगा, दोनों हों तभी सौदा", "0 से 5, जैसा बाज़ार हो",
                  "ऑप्शन ₹80 या उससे महँगा, 1 लॉट ₹40,000 तक", "रोज़ पक्के 5 (पुराना तरीका) साथ में, अपने अलग पेपर हिसाब में"):
            self.assertIn(s, t)
        self.go()
        t = self.text()
        for s in ("09:31 वाले शेयर: आज 1", "2 शेयर 3 गुना से ऊपर, 1 में सौदा", "N05, 4.0 गुना: ऑप्शन ₹80 से सस्ता (₹50.0)", "हेज जोड़ी के साथ", "हर सौदे में ₹15,000", "पुराना तरीका, रोज़ 5",
                  "रोज़ पक्के 5 (पुराना तरीका), अलग पेपर हिसाब: आज", "09:31, दोनों शर्त", "रोज़ पक्के 5, पुराना तरीका", "09:31, दोनों शर्त: पहली जाँच 60 सौदों पर", "पुराना तरीका, रोज़ पक्के 5: हेज का रिकॉर्ड"):
            self.assertIn(s, t)
        self.close()
        self.assertIn("कुल, %s से" % P.mpg.short_day(D1), self.text())

    def test_card_on_a_day_without_a_trade(self):
        self.go()
        t = self.text()
        for s in ("09:31 वाले शेयर, पेपर | आज 0 सौदे", "आज सौदा नहीं: किसी शेयर का वॉल्यूम 3 गुना से ऊपर नहीं गया", "सबसे ऊपर N11, 1.6 गुना"):
            self.assertIn(s, t)

    def test_an_older_server_keeps_the_old_card(self):
        self.go()
        v = self.block()
        v.pop("strict")
        t = self.text(v)
        self.assertIn("रोज़ के 5 शेयर (09:31), रिकॉर्ड", t)
        self.assertNotIn("दोनों शर्त", t)

    def test_never_rounded_up_to_the_limit(self):
        self.assertEqual((P.mpg.times(2.98), P.mpg.times(3.0), P.mpg.times(3.91), P.mpg.times(None)), ("2.9", "3.0", "3.9", "–"))


for _n in [k for k in dir(Strict) if k.startswith("test_") and k not in Phone.__dict__]:      # only its helpers are wanted here
    setattr(Phone, _n, None)


class Backup(unittest.TestCase):
    def test_patch(self):
        sp = importlib.util.spec_from_file_location("b723", os.path.join(M.ROOT, "ops", "backup_b723_patch.py"))
        b = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(b)
        old = 'PRIV, RUNTIME = "p", "r"\nFILES = [("top5-state.json", PRIV)]\n' + b.ANCHOR + "    if _x not in FILES: FILES.append(_x)\n"
        new = b.patch(old)
        env = {}
        exec(new, env)
        for x in (("strict-state.json", "p"), ("strict-days.jsonl", "p"), ("paper_state.json.strict.json", "r"), ("top5-state.json", "p")):
            self.assertIn(x, env["FILES"])
        self.assertIsNone(b.patch(new))
        self.assertIsNone(b.patch("x"))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bk.py")
            with open(p, "w") as fh:
                fh.write(old)
            r = [subprocess.run([sys.executable, os.path.join(M.ROOT, "ops", "backup_b723_patch.py"), p], capture_output=True, text=True).stdout.strip() for _ in (1, 2)]
            self.assertEqual(r, ["BACKUP_B723 ok", "BACKUP_B723 already"])
        with open(os.path.join(M.ROOT, "ops", "install_server_away_20261127.sh"), encoding="utf-8") as fh:
            inst = fh.read()
        self.assertIn("! grep -q 'B723 strict five' \"$_bk\"", inst)
        self.assertIn("morning_pick.StrictBot", inst)


if __name__ == "__main__":
    unittest.main()

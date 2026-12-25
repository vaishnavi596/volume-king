"""B690 (owner 25 Dec "दोनों शुरू करो"): two paper lines beside the crypto auto bot (3 of 4, no early trail, target 2x / 3x),
every trade recorded whole (votes, groups, stop, target, best/worst price, 5-minute path), signal changes and per-day filter counts,
all append-only and in the nightly backup. The old auto bot, the hedge and the Demo are untouched."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))
sys.path.append(os.path.join(ROOT, "ops"))
import crypto_engine as ce  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tests"))
import test_b623_crypto as t623  # noqa: E402


def fake(path, params=None, timeout=15):
    return t623.EngineTests.fake(None, path, params, timeout)


def rows(d, name):
    p = os.path.join(d, name)
    return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []


class B690Lines(unittest.TestCase):
    def engine(self, d, t):
        ce.mem_avail_mb = lambda: 400
        return ce.Engine(base=d, now=lambda: t[0], fetch=fake)

    def setup_sig(self, e, up=3):
        e.fsig["BTC"] = (None, up, 0)
        e.fgroups["BTC"] = {"T": 1, "C": 1, "F": 1, "O": 0}
        e.votes["BTC"] = {"T1": 1, "T4": 1, "M15": 1, "ADX": 1}
        e.regime["BTC"] = {"adx": 30.0, "atr": 1.0}

    def test_both_lines_open_on_three_of_four_and_the_real_bot_waits(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            self.setup_sig(e)
            e.work("BTC", 100.0, t[0])
            self.assertEqual(e.sides["filter_bot|BTC|L"]["qty"], 0.0)
            for k in ce.NEW_LINES:
                sd = e.sides["%s|BTC|L" % k]
                self.assertGreater(sd["qty"], 0)
            # stop 1.5 % (1.5 x ATR 1.0), target 2x / 3x
            self.assertAlmostEqual(e.sides["f3_rr2|BTC|L"]["ftgt"] / e.sides["f3_rr2|BTC|L"]["first"], 1.03, places=3)
            self.assertAlmostEqual(e.sides["f3_rr3|BTC|L"]["ftgt"] / e.sides["f3_rr3|BTC|L"]["first"], 1.045, places=3)

    def test_no_early_trail_on_the_new_lines_the_twin_still_trails(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            self.setup_sig(e)
            e.work("BTC", 100.0, t[0])
            for i, px in enumerate((101.4, 102.0, 100.4)):   # up 2 %, then back to +0.4 %
                t[0] += 300
                e.work("BTC", px, t[0])
            self.assertEqual(e.sides["%s|BTC|L" % ce.F3_TRACK]["qty"], 0.0)   # the twin's trail closed it
            for k in ce.NEW_LINES:
                self.assertGreater(e.sides["%s|BTC|L" % k]["qty"], 0)           # the new lines hold for stop or target

    def test_every_close_writes_one_whole_record(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            self.setup_sig(e)
            e.work("BTC", 100.0, t[0])
            for px in (100.6, 99.4, 101.0):
                t[0] += 300
                e.work("BTC", px, t[0])
            t[0] += 300
            out = e.work("BTC", 103.5, t[0])   # target of the 2x line (3 %), 3x waits
            r = [x for x in rows(d, "lines.jsonl") if x["track"] == "f3_rr2"]
            self.assertEqual(len(r), 1)
            x = r[0]
            for k in ("coin", "side", "why", "pnl", "votes", "groups", "adx", "atr", "stop", "tgt", "px0", "exit", "hi", "lo", "path", "fee_in", "fund", "t0", "t"):
                self.assertIn(k, x)
            self.assertEqual(x["why"], "tp")
            self.assertEqual(x["votes"]["T1"], 1)
            self.assertEqual(x["path"][0], 100.0)
            self.assertGreaterEqual(len(x["path"]), 4)
            self.assertEqual(x["lo"], 99.4)
            self.assertNotIn("rec", e.sides["f3_rr2|BTC|L"])   # handed over, not kept twice
            self.assertIn("rec", e.sides["f3_rr3|BTC|L"])
            self.assertTrue(any(o["track"] == "f3_rr2" for o in out))
            led = rows(d, "ledger.jsonl")
            self.assertTrue(any(o["track"] == "f3_rr2" for o in led))   # the ledger still gets its line

    def test_lines_have_their_own_books_and_survive_a_restart(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            self.setup_sig(e)
            e.work("BTC", 100.0, t[0])
            t[0] += 300
            e.work("BTC", 98.0, t[0])   # the stop of all three 3-of-4 books
            e.save()
            st = json.load(open(os.path.join(d, "state.json")))
            for k in ce.NEW_LINES:
                self.assertEqual(st["fb_lines"][k]["cycles"], 1)
                self.assertEqual(st["fb_lines"][k]["stops"], 1)
                self.assertLess(st["fb_lines"][k]["net"], 0)
                self.assertNotIn(k, st["tracks"])   # never in the totals
            e2 = self.engine(d, t)
            self.assertEqual(e2.lines_since, st["fb_lines"]["f3_rr2"]["since"])

    def test_old_auto_bot_unchanged(self):
        """the 4-of-4 bot keeps its trail at +1 % and its own target"""
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            self.setup_sig(e, up=4)
            e.fsig["BTC"] = ("UP", 4, 0)
            e.work("BTC", 100.0, t[0])
            sd = e.sides["filter_bot|BTC|L"]
            self.assertAlmostEqual(sd["ftgt"] / sd["first"], 1.03, places=3)
            for px in (101.4, 102.0, 100.4):
                t[0] += 300
                e.work("BTC", px, t[0])
            self.assertEqual(sd["qty"], 0.0)   # trailed out as before

    def test_signal_changes_and_the_price_after_1_and_4_hours(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            e.tick["BTC"] = {"px": 100.0}
            self.setup_sig(e, up=2)
            e.rec_signals(t[0])            # first look: nothing to compare yet
            self.setup_sig(e, up=3)
            e.rec_signals(t[0] + 300)      # 3 of 4 up: one row
            e.tick["BTC"]["px"] = 101.0
            e.rec_signals(t[0] + 300 + 3600)
            e.tick["BTC"]["px"] = 99.0
            e.rec_signals(t[0] + 300 + 4 * 3600)
            r = rows(d, "signals.jsonl")
            self.assertEqual([x["kind"] for x in r], ["signal", "after", "after"])
            self.assertEqual(r[0]["sig3"], "UP")
            self.assertEqual(r[0]["votes"]["T1"], 1)
            self.assertEqual([x["h"] for x in r[1:]], [1, 4])
            self.assertEqual([x["mv"] for x in r[1:]], [1.0, -1.0])
            self.assertEqual(e.sig_wait, [])

    def test_shadow_counts_per_day_go_whole_to_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1766140000.0]
            e = self.engine(d, t)
            e.shadow_add(t[0], "BTC", "T1", True)
            e.shadow_add(t[0], "BTC", "T1", False)
            e.shadow_add(t[0] + 86400, "ETH", "ADX", True)
            r = rows(d, "shadow-days.jsonl")
            self.assertEqual(len(r), 1)
            self.assertEqual(r[0]["k"]["BTC|T1"], [2, 1])
            self.assertEqual(e.shadow_day["k"], {"ETH|ADX": [1, 1]})
            e.save()
            self.assertEqual(self.engine(d, t).shadow_day["k"], {"ETH|ADX": [1, 1]})

    def test_records_are_appended_never_rewritten(self):
        with tempfile.TemporaryDirectory() as d:
            ce._append_lines(os.path.join(d, "x.jsonl"), [{"a": 1}])
            ce._append_lines(os.path.join(d, "x.jsonl"), [{"a": 2}])
            self.assertEqual([x["a"] for x in rows(d, "x.jsonl")], [1, 2])


class B690Backup(unittest.TestCase):
    def test_patch_adds_the_three_files_once(self):
        keep = list(sys.path)   # the B686 test module puts ops/ first on the path; give the path back after the import
        try:
            import backup_b690_patch as b
            import test_v3_b686_backup_count as t686
        finally:
            sys.path[:] = keep
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bk.py")
            open(p, "w").write(t686.fresh())
            outs = t686.install(p)
            s = open(p).read()
            self.assertIn("BACKUP_B690 ok", outs[0])
            self.assertNotIn("B690 not changed", "".join(outs))
            self.assertEqual(s.count("# B690 crypto lines"), 1)
            for f in ("crypto/lines.jsonl", "crypto/signals.jsonl", "crypto/shadow-days.jsonl"):
                self.assertIn(f, s)
            compile(s, p, "exec")
            self.assertIsNone(b.patch(s))   # second time: no change


class B690Page(unittest.TestCase):
    def test_lines_show_small_on_the_auto_bot_page(self):
        import crypto_page
        _ft, p, st = t623.B629Tests()._panel({})
        st = dict(st, filter3={"net": -0.19, "cycles": 4, "tp": 3, "stops": 1, "open": 0, "fees": 1.15, "fund": -0.05, "since": 1798124171},
                  fb_lines={"f3_rr2": {"net": 1.5, "cycles": 2, "tp": 1, "stops": 1, "open": 1, "fees": 0.7, "since": 1798200000},
                         "f3_rr3": {"net": -0.4, "cycles": 1, "tp": 0, "stops": 1, "open": 0, "fees": 0.35, "since": 1798200000}})
        texts = []

        def walk(c):
            if c is None:
                return
            v = getattr(c, "value", None)
            if isinstance(v, str):
                texts.append(v)
            for k in ("controls", "content"):
                x = getattr(c, k, None)
                for y in (x if isinstance(x, list) else [x] if x is not None else []):
                    walk(y)
        walk(p.f3_line(st))
        j = " | ".join(texts)
        self.assertIn("लक्ष्य 2 गुना: नेट +$1.50 • सौदे 2", j)
        self.assertIn("लक्ष्य 3 गुना: नेट -$0.40", j)
        self.assertIn("किसी कुल में नहीं", j)
        walk(p.f3_line(dict(st, fb_lines={})))
        self.assertIn("सर्वर अपडेट के बाद", " ".join(texts))

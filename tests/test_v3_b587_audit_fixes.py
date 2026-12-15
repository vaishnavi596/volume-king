"""B587 (owner 15 Dec "हाँ, तीनों लगाओ"): audit fixes 33c (a carried-over quote row is as old as its own time),
33e (daily loss limit line DL + engine refusal count), 33f (what a "refresh" wait would meet next: tape nx / RF line)."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

import auto_bot as ab
import clone_signal_runner as R
import server_report

ROOT = Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
AB = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")


class C33CarriedRow(unittest.TestCase):
    def setUp(self):
        R.QUOTE_LAST_ROWS.clear()
        R.QUOTE_PREV.clear()

    def test_carried_row_has_its_own_time_and_store_is_not_changed(self):
        R.quote_table({"quotes": {"A": {"ltp": 10.0}, "B": {"ltp": 20.0}}}, 1000, True)
        t = R.quote_table({"quotes": {"A": {"ltp": 11.0}}, "unavailable": ["B"]}, 1100, True)
        self.assertEqual(t["rows"]["B"]["c"], 1000)
        self.assertNotIn("c", t["rows"]["A"])
        self.assertNotIn("c", R.QUOTE_LAST_ROWS["B"][0])   # the stored row stays clean

    def test_gateway_readers_check_the_row_time(self):
        self.assertIn("def carried_old(row, max_age):", GW)
        self.assertIn("time.time() - at > max_age or carried_old(row, max_age)", GW)
        self.assertIn("carried_old(_r, 45)", GW)


class E33Refusals(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(ab.AutoBot._code("रुका: DAILY_LOSS_LIMIT"), "refused")
        self.assertEqual(ab.AutoBot._code("त्रुटि: KeyError"), "error")
        self.assertEqual(ab.AutoBot._code("सौदा लिया"), "taken")

    def test_refusal_counted(self):
        self.assertEqual(AB.count('self._fstat("refused")'), 2)

    def _base(self, settings):
        root = Path(tempfile.mkdtemp())
        base = root / "botking-clone-v2-private"
        rt = root / "botking-clone-v2-runtime"
        base.mkdir(); rt.mkdir()
        if settings is not None:
            (rt / "paper_state.json.settings.json").write_text(json.dumps(settings), encoding="utf-8")
        return base

    def test_dl_line(self):
        now = time.time()
        today = server_report.datetime.fromtimestamp(now, server_report.IST).date().isoformat()
        rep = {"days": [{"day": today, "net": -4069}]}
        self.assertEqual(server_report._dl_line(self._base({"daily_loss": 5000, "square_off": True}), now, rep), "DL|सीमा 5000|आज नेट -4069|बचा 931")
        self.assertTrue(server_report._dl_line(self._base({"daily_loss": 3000}), now, rep).endswith("|रुका"))
        self.assertEqual(server_report._dl_line(self._base({"daily_loss": 0}), now, rep), "DL|सीमा नहीं|आज नेट -4069")
        old = os.environ.pop("BOTKING_PAPER_DAILY_LOSS", None)
        try:
            self.assertEqual(server_report._dl_line(self._base(None), now, {}), "DL|सीमा नहीं")
        finally:
            if old is not None:
                os.environ["BOTKING_PAPER_DAILY_LOSS"] = old
        self.assertIn("DL दैनिक घाटा-सीमा", server_report.CODE_KEY)


class F33AfterRefresh(unittest.TestCase):
    def test_post_fresh_remembers_next_gate(self):
        bot = ab.AutoBot(os.path.join(tempfile.mkdtemp(), "a.json"), {}, clock=lambda: 1000.0)
        st = {"_pf": 1000, "why": "अंडरलाइंग VWAP से 3.4 ATR आगे निकल चुका (सीमा 3) — देर हो चुकी, सौदा नहीं"}
        bot._post_fresh(st, 1000.0, False)
        self.assertEqual(st["pfc"], "ext")
        self.assertNotIn("_pf", st)
        st2 = {"_pf": 1000, "why": "प्रीमियम ₹40.00 < ₹80 (14:00 से पहले) - सस्ते"}
        bot._post_fresh(st2, 1000.0, False)
        self.assertEqual(st2["pfc"], "prem")
        st3 = {"_pf": 990, "why": "x"}   # an older mark: not this turn
        bot._post_fresh(st3, 1000.0, False)
        self.assertNotIn("pfc", st3)

    def test_rf_line(self):
        tape = [{"k": "d", "t": 100, "n": "A", "c": "refresh", "nx": "ext"}, {"k": "d", "t": 101, "n": "A", "c": "refresh", "nx": "ext"},
                {"k": "d", "t": 102, "n": "B", "c": "refresh", "nx": "taken"}, {"k": "d", "t": 103, "n": "B", "c": "refresh"}]
        out = ab.compact_lines([], [], tape, 0)
        self.assertIn("RF|ext:2,taken:1", out)

    def test_mark_after_fresh_gate(self):
        i_gate = AB.index('for _k in ("fw", "fw_at", "fa0", "oa0"):')
        i_mark = AB.index('st["_pf"] = int(now)')
        i_side = AB.index('side = "CE" if bd > 0 else "PE"\n        gside = side')
        self.assertTrue(i_gate < i_mark < i_side)


if __name__ == "__main__":
    unittest.main()

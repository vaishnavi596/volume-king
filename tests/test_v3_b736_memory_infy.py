"""B736 (owner 1 Jan 2027 "हाँ, बना दो"): a server check or report reads only today's rows of the decision tape and the phone's own check waits when memory is low in
market hours; a strike listed without its CALL or PUT no longer takes the whole name's live options away (INFY, 30 and 31 Dec)."""
import ast
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src")]
import auto_bot as ab   # noqa: E402
import market_flow as mf   # noqa: E402
import server_report as sr   # noqa: E402
import v3_doctor_summary as ds   # noqa: E402

GATE = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
DAY0 = 1798741800   # 1 Jan 2027 00:00 IST
NAMES = ("NIFTY", "BANKNIFTY", "INFY")


def tape(days, per=120):
    """Rows as the bot writes them: a decision a minute for each name, `days` days, the last one is today."""
    out = []
    for d in range(days):
        for m in range(per):
            for j, n in enumerate(NAMES):
                out.append({"k": "d", "t": DAY0 - 86400 * (days - 1 - d) + 34200 + 60 * m, "n": n, "s": 100.0 + j + m / 10.0, "c": "taken" if m % 30 == 0 else "प्रीमियम ₹%d" % m if m % 7 == 0 else "time",
                            "bd": 1 if m % 2 else -1, "fd": None, "o15": 0.2 if m % 3 else -0.1, "mx": 0.3, "mn": -0.2, "x": '],"{[\\'})
    return out


class TapeToday(unittest.TestCase):
    def put(self, text):
        fd, p = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        self.addCleanup(os.unlink, p)
        Path(p).write_text(text, encoding="utf-8")
        return p

    def test_same_rows_as_the_whole_file_whatever_the_piece(self):
        rows = tape(3)
        want = [r for r in rows if r["t"] >= DAY0]
        for text in (json.dumps(rows), json.dumps(rows, separators=(",", ":"), ensure_ascii=False), json.dumps(rows, indent=1)):
            p = self.put(text)
            for step in (7, 1000, 65536):
                self.assertEqual(sr._rows_since(p, DAY0, step), want)
            self.assertEqual(Path(p).read_text(encoding="utf-8"), text)   # the record stays whole

    def test_every_line_of_the_report_is_the_same_with_todays_rows_only(self):
        rows = tape(3)
        new = sr._rows_since(self.put(json.dumps(rows)), DAY0)
        night = {"rows": {n: {"atr": 1.0} for n in NAMES}}
        for f in (lambda t: ab.tape_summary(t, DAY0), lambda t: ab.missed_lines(t, DAY0), lambda t: ab.activity_lines(night, t, DAY0), lambda t: ab.compact_lines([], [], t, DAY0, {}),
                  lambda t: ab.compact_extra([], t, DAY0), lambda t: ab.q429_line(t, DAY0, {}, 0), lambda t: ab.box_hits_day(t, DAY0), lambda t: ab.wv_report_lines([], t, DAY0)):
            self.assertEqual(f(new), f(rows))

    def test_a_broken_or_missing_file_gives_no_rows(self):
        whole = json.dumps(tape(1))
        for text in ("", "{}", "null", whole[:-1], whole[: len(whole) // 2], "[1, 2"):
            self.assertEqual(sr._rows_since(self.put(text), DAY0), [])
        self.assertEqual(sr._rows_since(self.put("[]"), DAY0), [])
        self.assertEqual(sr._rows_since("/nowhere/tape.json", DAY0), [])

    def test_the_report_uses_it(self):
        src = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('tape = _rows_since(Path(base).parent / "botking-clone-v2-runtime" / "paper_state.json.auto.json.tape.json", day0)', src)
        self.assertNotIn('_json(Path(base).parent / "botking-clone-v2-runtime" / "paper_state.json.auto.json.tape.json")', src)


class CheckWaits(unittest.TestCase):
    def guard(self, free, open_=True, out=None, at=0.0, fresh=False, kind="health"):
        i = GATE.index('        if not fresh and not job["running"] and kind in (')
        body = GATE[i:GATE.index('        if not fresh and not job["running"]:\n', i)]
        src = "def f(kind, _av, fresh, job, regular_session_now):\n" + body + "        return None\n"
        ast.parse(src)
        env = {"os": os, "time": time, "paper_json": lambda d: d}
        exec(src, env)
        return env["f"](kind, free, fresh, {"running": False, "out": out, "at": at}, lambda: open_)

    def test_only_in_market_and_only_when_low(self):
        self.assertEqual(self.guard(179)["wait"], "LOW_RAM")
        for r in (self.guard(180), self.guard(90, open_=False), self.guard(90, fresh=True), self.guard(None)):
            self.assertIsNone(r)
        self.assertEqual(self.guard(200, kind="brief")["need"], 230)   # the full report's own limit stays

    def test_a_wait_is_no_fault_on_the_phone(self):
        old = {"checks": [{"name": "token", "ok": True, "detail": "20 h"}, {"name": "boxes_fresh", "ok": False, "detail": "900 s"}]}
        r = self.guard(100, out=old, at=time.time() - 1200)
        self.assertEqual([c["name"] for c in r["checks"]], ["token"])
        got = ds.server_findings(r["checks"], True)
        self.assertEqual(got[0], [])
        self.assertEqual(self.guard(100, out=old, at=time.time() - 7200)["checks"], [])
        self.assertEqual(self.guard(100)["checks"], [])


class WholeStrikes(unittest.TestCase):
    KS = [1000.0 + 10 * i for i in range(20)]

    def pairs(self, torn, spot, half=3):
        return mf.atm_window_pairs(self.KS, spot, lambda k, s: None if (k, s) in torn else {"seg": "NSE_FNO", "sid": int(k) * 2 + (s == "PE")}, half=half)

    def test_one_torn_strike_near_the_price_is_passed_over(self):
        atm, got = self.pairs({(1100.0, "PE")}, 1086.4)
        self.assertEqual((atm, [x[0] for x in got]), (1090.0, [1060.0, 1070.0, 1080.0, 1090.0, 1110.0, 1120.0, 1130.0]))
        atm, got = self.pairs({(1090.0, "CE")}, 1089.0, half=1)   # the price's own strike: the next whole one
        self.assertEqual((atm, [x[0] for x in got]), (1080.0, [1070.0, 1080.0, 1100.0]))

    def test_a_whole_list_gives_what_it_gave(self):
        atm, got = self.pairs(set(), 1086.4)
        self.assertEqual((atm, [x[0] for x in got]), (1090.0, [1060.0, 1070.0, 1080.0, 1090.0, 1100.0, 1110.0, 1120.0]))
        self.assertEqual(self.pairs({(1180.0, "PE")}, 1086.4), (atm, got))   # a torn strike far away changes nothing

    def test_too_many_torn_strikes_still_give_nothing(self):
        self.assertIsNone(self.pairs({(1060.0 + 10 * i, "PE") for i in range(4)}, 1086.4))
        self.assertIsNone(self.pairs({(k, "CE") for k in self.KS}, 1086.4))
        self.assertIsNone(mf.atm_window_pairs(self.KS, None, lambda k, s: {"seg": "F", "sid": 1}))


if __name__ == "__main__":
    unittest.main()

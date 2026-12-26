"""B592 (owner 16 Dec, "हाँ, बनाओ"): report-only codes - UP installs, RS restart reasons, DH kept over a restart, S|ram docMin,
T data ages / box leans / fill slip, RE re-entries, CH chain ages, TK token, ER error kinds, live_futures negative age."""
import json
import os
import pathlib
import tempfile
import time
import unittest

import auto_bot
import dhan_feed
import server_report as sr

ROOT = pathlib.Path(__file__).resolve().parents[1]
UPD = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")
SRT = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
DOC = (ROOT / "backend" / "server_doctor.py").read_text(encoding="utf-8")
DAY0 = 1797186600   # Mon 14 Dec 2026 00:00 IST


class B592(unittest.TestCase):
    def test_updater_logs_install_history(self):
        self.assertIn('status "$SHA" "UPDATED_OK"; uphist; if [ "$MARKET" = 0 ]; then replay now; fi', UPD)
        self.assertIn('autoupdate-history.jsonl', UPD)
        self.assertIn('HOW=force', UPD)
        self.assertIn('"${RID:-}"', UPD)

    def test_up_and_rs_lines(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            t_up = DAY0 + 10 * 3600 + 17 * 60
            (p / "autoupdate-history.jsonl").write_text(json.dumps({"at": t_up, "sha": "bbdd8101234", "how": "force", "rid": "abc12", "gh": ""}) + "\n")
            (p / "doctor-log.json").write_text(json.dumps({"log": ["11:42:00 🔧 ram: restart_runner माँगा (कोशिश 1)"]}))
            self.assertEqual(sr._up_line(d, t_up + 60, DAY0), "UP|10:17 bbdd810 force phone")
            rows = [{"t": t_up - 200, "gp": 1, "rp": 2}, {"t": t_up + 100, "gp": 3, "rp": 4},
                    {"t": DAY0 + 11 * 3600 + 40 * 60, "gp": 3, "rp": 4}, {"t": DAY0 + 11 * 3600 + 45 * 60, "gp": 3, "rp": 5},
                    {"t": DAY0 + 13 * 3600, "gp": 3, "rp": 5}, {"t": DAY0 + 13 * 3600 + 300, "gp": 9, "rp": 5}]
            line = sr._rs_line(d, rows, DAY0)
            self.assertIn("gw@10:18 upd", line)
            self.assertIn("rn@11:45 doc", line)
            self.assertIn("gw@13:05 ?", line)

    def test_ch_tk_er_lines(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            now = DAY0 + 11 * 3600
            (p / "chains-latest.json").write_text(json.dumps({"rows": {"NIFTY": {"t": now - 40}, "SENSEX": {"t": now - 900}}}))
            self.assertEqual(sr._ch_line(d, now), "CH|NF 40s|BN -|SX 900s")
            (p / "dhan-token-health.json").write_text(json.dumps({"checked_at": now - 300, "profile_ok": True, "hours_left": 20.5, "action": "ok"}))
            self.assertTrue(sr._tk_line(d, now).startswith("TK|ok|बचे 20.5 घं|जाँच 10:55"))
            (p / "boxes-latest.json").write_text(json.dumps({"diag": {"cy_err": "Timeout"}}))
            (p / "dhan-count.json").write_text(json.dumps({"day": "2026-12-14", "e": {"q": 37, "c": 0}}))
            er = sr._er_line(d, now)
            self.assertIn("cy Timeout", er)
            self.assertIn("429 q37", er)
            self.assertEqual(sr._er_line(tempfile.gettempdir() + "/none-b592", now), "ER|सर्वर|कोई नहीं")

    def test_dhan_count_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "dhan-count.json")
            now = DAY0 + 10 * 3600
            with open(f, "w") as fh:
                json.dump({"day": "2026-12-14", "n": {"q": 500, "c": 40}, "e": {"q": 37}, "first429": "09:20", "last429": "10:05", "peak_min": ["09:16", 80]}, fh)
            os.environ["BOTKING_DHAN_COUNT_FILE"] = f
            saved = dict(dhan_feed._COUNT)
            try:
                dhan_feed._COUNT.update(day="", n={}, e={}, first429="", last429="", peak={})
                dhan_feed._COUNT.pop("seeded", None)
                dhan_feed.count("q", now=now)
                self.assertEqual(dhan_feed._COUNT["n"]["q"], 501)
                self.assertEqual(dhan_feed._COUNT["e"]["q"], 37)
                self.assertEqual(dhan_feed._COUNT["first429"], "09:20")
            finally:
                os.environ.pop("BOTKING_DHAN_COUNT_FILE", None)
                dhan_feed._COUNT.clear()
                dhan_feed._COUNT.update(saved)

    def test_doctor_keeps_ram_min_and_report_shows_it(self):
        self.assertIn('"ram_min": {}}', DOC)
        self.assertIn('st["ram_min"] = {"day": _d, "mb": int(ri["avail_mb"]), "t": int(now)}', DOC)
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            t = DAY0 + 10 * 3600
            (p / "ram-hist.jsonl").write_text(json.dumps({"t": t, "av": 120, "gp": 1, "rp": 2}) + "\n")
            (p / "doctor-log.json").write_text(json.dumps({"ram_min": {"day": "2026-12-14", "mb": 33, "t": t + 120}}))
            out, _ = sr._sys_hist(d, t + 300, DAY0)
            self.assertIn("|docMin 33MB@10:02", out[0])

    def test_live_futures_negative_age_is_fresh(self):
        self.assertIn('-120 <= now - v["t"] <= 60', SRT)
        self.assertNotIn('and 0 <= now - v["t"] <= 60)', SRT)

    def test_t_line_extras_re_and_bot_errors(self):
        now = DAY0 + 10 * 3600
        j1 = {"name": "BAJAJ-AUTO", "side": "CE", "strike": 9000, "t": now, "entry": 100.0, "fill": 102.0, "lots": 1,
              "da": {"F": 12, "O": 40, "R": 8}, "bx": {"F": 1, "O": -1, "T": 0},
              "exit": {"t": now + 300, "reason": "STOP_LOSS", "pnl": -500}}
        j2 = {"name": "BAJAJ-AUTO", "side": "CE", "strike": 9000, "t": now + 600, "entry": 90.0, "lots": 1, "exit": {"t": now + 900, "reason": "TARGET", "pnl": 300}}
        tape = [{"k": "d", "t": now, "n": "X", "c": "refused", "ew": "daily loss"}, {"k": "d", "t": now, "n": "Y", "c": "refused", "ew": "daily loss"}]
        out = auto_bot.compact_lines([j1, j2], [], tape, DAY0)
        t1 = next(l for l in out if l.startswith("T|BAJAJ-AUTO") and "0950" not in l and "|da " in l)
        self.assertIn("|da F12 O40 R8", t1)
        self.assertIn("|bx F+O-T=", t1)
        self.assertIn("|sl+2.0%", t1)
        self.assertIn("RE|BAJAJ-AUTO n2 sl15→1 -200", out)
        self.assertIn("ER|बोट|daily loss:2", out)


if __name__ == "__main__":
    unittest.main()

"""B595 (owner 16 Dec): 14 more points in the coded report (Telegram left out - removed on 09 Dec). Report only, no trade rule changes."""
import json
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

import auto_bot as ab
import server_report as sr
import v3_report_codes as rc

IST = ab.IST
D0 = datetime(2026, 12, 16, 0, 0, tzinfo=IST).timestamp()


def at(hhmm):
    return D0 + int(hhmm[:2]) * 3600 + int(hhmm[2:]) * 60


class ServerSide(unittest.TestCase):
    def test_da_line_names_old_data(self):
        js = [{"name": "TITAN", "t": at("1400"), "da": {"T": 5, "O": 1052, "F": 9, "R": 3}},
              {"name": "SBIN", "t": at("1000"), "da": {"T": 2, "O": 40}}]
        line = ab.da_line(js)
        self.assertTrue(line.startswith("DA|>300s|n1/2"))
        self.assertIn("TITAN@1400 O1052", line)
        self.assertIsNone(ab.da_line([{"name": "X", "t": at("1000")}]))

    def test_r_and_n_top8_rest_one_line(self):
        tape = [{"k": "d", "t": at("1000") + i, "c": "c%02d" % (i % 12), "n": "N%02d" % (i % 11)} for i in range(240)]
        lines = ab.compact_lines([], [], tape, D0)
        r = [l for l in lines if l.startswith("R|")]
        self.assertEqual(len(r), 9)
        self.assertTrue(r[-1].startswith("R|बाकी|4 कोड|"))
        n = [l for l in ab.compact_extra([], tape, D0) if l.startswith("N|")]
        self.assertEqual(len(n), 9)
        self.assertTrue(n[-1].startswith("N|बाकी|3 नाम|"))

    def test_m_lines_bn_sx_vix(self):
        tape = [{"n": "NIFTY", "t": at("0920"), "s": 26000.0}, {"n": "NIFTY", "t": at("1500"), "s": 26100.0},
                {"n": "BANKNIFTY", "t": at("0920"), "s": 59000.0}, {"n": "BANKNIFTY", "t": at("1500"), "s": 58800.0}]
        out = ab.compact_extra([], tape, D0, vix={"ltp": 11.2, "chg": -2.1, "at": at("1530")})
        self.assertTrue(any(l.startswith("M|NIFTY|") for l in out))
        self.assertTrue(any(l.startswith("M|BN|o59000") for l in out))
        self.assertIn("M|SX|टेप में नहीं", out)
        self.assertIn("M|VIX|11.2|chg-2.1%|@1530", out)

    def test_q429_matches_minutes(self):
        tape = [{"k": "d", "t": at("1018") + 5, "c": "refresh", "bd": 1, "o15": 0.2},
                {"k": "d", "t": at("1018") + 9, "c": "taken"},
                {"k": "d", "t": at("1100"), "c": "refresh"},
                {"t": at("1018") + 20, "ew": "boom"}]
        line = ab.q429_line(tape, D0, {"10:18": 4})
        self.assertIn("429 मिनट 1 (4 बार)", line)
        self.assertIn("ताज़ा-डेटा रुके 1/2", line)
        self.assertIn("सही-दिशा वाले रुके 1/1", line)
        self.assertIn("सौदे लिए 1", line)
        self.assertIn("बोट-त्रुटि 1", line)
        self.assertIn("429 मिनट 0", ab.q429_line(tape, D0, None))

    def test_dhan_count_keeps_429_minutes(self):
        import dhan_feed as df
        df._COUNT.update(day="", n={}, e={}, first429="", last429="", peak={}, em={})
        t = at("1018")
        df.count("q", True, now=t)
        df.count("q", True, now=t + 10)
        self.assertEqual(df._COUNT["em"], {"10:18": 2})

    def test_tb_stats_and_h_table_vs_tb(self):
        j = [{"t": at("1000"), "exit": {"pnl": -100}, "mc": {"m15": 0.2, "r": 0.5}}]
        tb = ab.tb_stats(j, D0)
        if tb is not None:
            self.assertEqual(tb[0], 1)
        with tempfile.TemporaryDirectory() as d:
            tab = sr._days_update(d, "2026-12-16", {"AS": [27, 16, 3499], "VS": [27, 21, 12416]}, {"ramMin": 21, "bank": 1, "TB": [9, 3, -469]})
        self.assertIn("|VS|LF|LI|SB|PG|TB|", tab[0])   # B646: LF column
        self.assertIn("27/21/+12416|-|-|-|-|9/3/-469|21|1", tab[-1])

    def test_bk1_five_lines(self):
        day = ["BK1 d=1216-%s tr=1/1" % h for h in ("0900", "0930", "1000", "1030", "1100", "1130", "1200", "1230", "1300", "1330", "1400", "1430", "1500", "1530", "2100")]
        pick, night, n = sr._bk1_pick(day)
        self.assertEqual(night, 1)
        self.assertEqual(n, 14)
        self.assertEqual([p.split("-")[1][:4] for p in pick], ["0930", "1100", "1300", "1500", "1530"])

    def test_keys_only_when_changed(self):
        with tempfile.TemporaryDirectory() as d:
            first = sr._keys_once(d, time.time(), ["कुंजी: a", "कुंजी2: b"])
            self.assertEqual(len(first), 3)
            again = sr._keys_once(d, time.time(), ["कुंजी: a", "कुंजी2: b"])
            self.assertEqual(len(again), 1)
            self.assertIn("वही", again[0])
            changed = sr._keys_once(d, time.time(), ["कुंजी: a2", "कुंजी2: b"])
            self.assertEqual(len(changed), 3)

    def test_nt_ac_rp_lines(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "replay-latest.json").write_text(json.dumps({"at": "2026-12-16 16:05 IST", "days": ["a", "b"], "m_hit": {"30m": {"n": 40, "hit_rate": 55.0}},
                                                                 "box_hit": {"T": {"30m": {"n": 10, "hit_rate": 61.0}}}, "engine": {"errors": 0}}))
            nt = sr._nt_line(d, time.time())
            self.assertIn("rp 12-16 16:05|d2|M30 55.0/40|T61|err0", nt)
            Path(d, "action-history.jsonl").write_text(json.dumps({"at": at("1405"), "action": "update_now", "ok": True}) + "\n")
            self.assertIn("update_now ok", sr._ac_line(d, D0))
            sr._rp_record(d, at("1100"), "code")
            sr._rp_record(d, at("2000"), "health")
            rp = sr._rp_line(d, D0)
            self.assertTrue(rp.startswith("RP|आज 2 (बाज़ार में 1)"))

    def test_no_telegram_line_in_reports(self):
        src = Path(sr.__file__).read_text(encoding="utf-8")
        self.assertNotIn("_ta.summary_line", src)
        self.assertNotIn("टेलीग्राम:", src)

    def test_updater_keeps_action_history(self):
        sh = Path(__file__).resolve().parents[1].joinpath("ops", "botking_autoupdate.sh").read_text(encoding="utf-8")
        self.assertIn("action-history.jsonl", sh)


class PhoneSide(unittest.TestCase):
    def test_dr_top3(self):
        diag = ["16 Dec 10:0%d:00 IST dhan_options: FeedError [429]" % i for i in range(5)] + ["16 Dec 11:00:00 IST chart: KeyError"] * 2 + ["11:00:01 SLOW page.update 2.1s page=0"]
        out = rc.dr_lines("10:00", [{"level": "warn", "area": "ऐप", "what": "हाल की त्रुटियाँ 30"}], diag)
        self.assertEqual(out[0], "DR|10:00|1")
        self.assertTrue(out[1].startswith("DR|top|dhan_options:FeedError x5|chart:KeyError x2|SLOW page.update x1"))
        out2 = rc.dr_lines("x", [], diag, {"a:B": 40, "c:D": 3})
        self.assertIn("a:B x40", out2[1])

    def test_pu_af_ot(self):
        now = at("1500")
        self.assertEqual(rc.pu_line([], now), "PU|आज 0")
        pu = rc.pu_line([(at("1419"), "state", "URLError"), (at("1420"), "orders", "timeout")], now)
        self.assertIn("PU|आज 2|14:19-14:20", pu)
        af = rc.af_line([{"at": at("1405"), "action": "update_now", "auto": True, "approved": True, "result": "भेजा"}], now)
        self.assertIn("14:05 update_now auto भेजा", af)
        ot = rc.ot_line({"active": True, "ota": 812, "sha": "abcdef123"}, "2.5.0", 815)
        self.assertEqual(ot, "OT|कोड812 abcdef1|ऐप 2.5.0|नया कोड815 तैयार - ऐप दोबारा खोलें")

    def test_sh_codes(self):
        lines = ["हर बॉक्स अकेले 15 मिनट बाद सही: C 50% (10 में) • T 60% (20 में)",
                 "नाम की 15-मिनट औसत चाल के हिसाब से झुकाव सही (अपनी चाल कम = ±5% तक पहुँचना मुश्किल): 0.15-0.30% 52% (40 में) • <0.15% 48% (30 में)",
                 "समय के हिसाब से झुकाव सही: बाद(14+) 55% (20 में) • सुबह(<11) 60% (10 में)",
                 "OI बदलाव की दिशा (पुट OI बढ़ा=तेज़ी) सही: 57% (21 में)",
                 "क्रम: इंडेक्स से सबसे ज़्यादा आगे/पीछे वाले टॉप-3 नाम सही: 61% (33 में)",
                 "गैप की दिशा आगे चली (गैप-अप=तेज़ी): 40% (5 में)"]
        out = rc.sh_codes(lines)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0], "SH|mv 0.15-0.30:52/40 <0.15:48/30|tm pm:55/20 am:60/10")
        self.assertEqual(out[1], "SH|oi 57/21|top3 61/33|gap 40/5")
        self.assertEqual(rc.sh_codes([]), ["SH|आज का नमूना नहीं"])

    def test_gateway_logs_paper_unavailable(self):
        import clone_v2_gateway as g
        self.assertTrue(hasattr(g, "PU_LOG"))
        src = Path(g.__file__).read_text(encoding="utf-8")
        self.assertIn("PU_LOG.append", src)

    def test_main_uses_codes(self):
        src = Path(__file__).resolve().parents[1].joinpath("src", "main.py").read_text(encoding="utf-8")
        self.assertIn("_rc.dr_lines(", src)
        self.assertIn("err_tally", src)


if __name__ == "__main__":
    unittest.main()

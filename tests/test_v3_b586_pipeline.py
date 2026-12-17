"""B586 (owner 15 Dec, "पूरा S1-S8"): one data pipeline - market-hours install gate, staged 09:15 start, live-tick quotes with a small
REST budget, tick candles, Dhan call count, report child RAM order."""
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import clone_signal_runner as R
import dhan_feed
import server_report

ROOT = Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
UPD = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")
INST = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")


def ist(y, mo, d, h, mi, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=R.IST).timestamp()


class S1UpdateGate(unittest.TestCase):
    def test_market_hours_wait_after_ci_gate(self):
        i_ci = UPD.index('[ "$GATE_STATE" = "CI_PASS" ] || {')
        i_wait = UPD.index('"WAITING_FOR_MARKET_CLOSE"; exit 0; fi')
        i_inst = UPD.index('OUT="$(bash "$W/i.sh" "$SHA" 2>&1)"')
        self.assertTrue(i_ci < i_wait < i_inst)
        self.assertIn('[ "$ARG" != "--force" ] && [ "$MARKET" = 1 ] && [ "$(cat "$LIVEOKF" 2>/dev/null)" != "$SHA" ]', UPD)


class S6Stages(unittest.TestCase):
    def test_lanes_start_one_after_another(self):
        tue = (2026, 12, 15)
        self.assertEqual(R.stage_wait(ist(*tue, 9, 15, 0), "quote"), 0)
        self.assertEqual(R.stage_wait(ist(*tue, 9, 15, 10), "chain"), R.STAGE_S["chain"] - 10)
        self.assertGreater(R.stage_wait(ist(*tue, 9, 15, 10), "candles"), 0)
        self.assertEqual(R.stage_wait(ist(*tue, 9, 16, 30), "candles"), 0)
        self.assertEqual(R.stage_wait(ist(*tue, 9, 14, 59), "candles"), 0)
        self.assertEqual(R.stage_wait(ist(2026, 12, 19, 9, 15, 5), "chain"), 0)   # Saturday


class S2QuoteCarry(unittest.TestCase):
    def setUp(self):
        R.QUOTE_LAST_ROWS.clear()
        R.QUOTE_PREV.clear()

    def test_unavailable_name_keeps_last_row(self):
        R.quote_table({"quotes": {"A": {"ltp": 10.0}, "B": {"ltp": 20.0}}}, 1000, True)
        t = R.quote_table({"quotes": {"A": {"ltp": 11.0}}, "unavailable": ["B"]}, 1010, True)
        self.assertEqual(t["rows"]["B"]["ltp"], 20.0)
        self.assertEqual(t["rows"]["A"]["ltp"], 11.0)

    def test_not_listed_or_too_old_is_dropped(self):
        R.quote_table({"quotes": {"A": {"ltp": 10.0}, "B": {"ltp": 20.0}}}, 1000, True)
        self.assertNotIn("B", R.quote_table({"quotes": {"A": {"ltp": 11.0}}}, 1010, True)["rows"])
        self.assertNotIn("B", R.quote_table({"quotes": {"A": {"ltp": 11.0}}, "unavailable": ["B"]}, 1000 + R.QUOTE_KEEP_S + 5, True)["rows"])

    def test_gateway_live_tick_rule(self):
        self.assertIn("_age = WS_QUOTE_QUIET_S if _alive else 3.0", GW)
        self.assertIn("len(_miss) <= max(3, len(symbols) // 5)", GW)
        self.assertIn("return JSONResponse(_with_ws(payload)", GW)
        self.assertIn("return JSONResponse(_with_ws(cache[1])", GW)
        self.assertIn('timestamp_origin="DHAN_WS_TICK"', GW)


class S4S7Runner(unittest.TestCase):
    def test_tick_check_every_15_min(self):
        self.assertEqual(R.TICK_API_CHECK_S, 900)

    def test_daily_file_not_refetched_in_session(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertIn("fresh = (age_ok or (in_session(time.time()) and DAILY_FILE.exists()))", src)


class S5Count(unittest.TestCase):
    def test_count_file_and_report_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "dhan-count.json")
            os.environ["BOTKING_DHAN_COUNT_FILE"] = p
            try:
                dhan_feed._COUNT.update(day="", n={}, e={}, first429="", last429="", peak={})
                dhan_feed._COUNT_SAVED[0] = 0
                now = ist(2026, 12, 16, 9, 20)
                dhan_feed.count("q", now=now - 60)
                dhan_feed.count("q", is429=True, now=now - 50)
                dhan_feed.count("wq", now=now - 40)
                dhan_feed._COUNT_SAVED[0] = 0
                dhan_feed.count("c", now=now)
                data = json.loads(Path(p).read_text())
                self.assertEqual(data["n"], {"q": 1, "q@srv": 1, "wq": 1, "c": 1, "c@srv": 1})   # B603: lane@job split
                self.assertEqual(data["e"], {"q": 1})
                line = server_report._dh_line(d, now)
                self.assertTrue(line.startswith("DH|q 1/1|c 1/0|ch 0/0|ws 1|"), line)
                self.assertIn("429 09:19-09:19", line)
            finally:
                os.environ.pop("BOTKING_DHAN_COUNT_FILE", None)

    def test_no_file_no_crash(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(server_report._dh_line(d, 0), "DH|गिनती अभी नहीं")


class S7S8Ram(unittest.TestCase):
    def test_report_child_dies_first_and_no_in_market_fallback(self):
        src = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('fh.write("1000")', src)
        self.assertIn('raise RuntimeError("report child stopped (RAM)")', src)

    def test_installer_ram_order(self):
        self.assertIn("botking-clone-v2.service:-300:600M botking-clone-signal-runner.service:-200:260M", INST)   # B594 adds the soft RAM limit
        self.assertIn("OOMScoreAdjust=500", INST)


if __name__ == "__main__":
    unittest.main()

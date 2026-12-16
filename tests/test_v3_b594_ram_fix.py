"""B594 (owner 16 Dec, "हाँ, 15:45 के बाद"): server RAM - the report child is a fresh small process (not a copy of the gateway),
RS shows the real restart cause (rss / term / stop / err / oom), S|ram shows oom kills and each service's real RAM, soft per-service
RAM limits + MALLOC_ARENA_MAX=2 in the same B586 drop-in file."""
import json
import os
import pathlib
import tempfile
import unittest

import clone_signal_runner as csr
import server_report as sr

ROOT = pathlib.Path(__file__).resolve().parents[1]
INST = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
DAY0 = 1797186600   # Mon 14 Dec 2026 00:00 IST


class B594(unittest.TestCase):
    def test_report_child_is_fresh_process(self):
        with tempfile.TemporaryDirectory() as d:
            args = (d, DAY0 + 11 * 3600, False, None, None, None, "health")
            got = sr._build_spawned(args, {"memory": None, "guard": ["x"]})
            self.assertIsNotNone(got)
            self.assertEqual(got[0], "ok", got)
            self.assertEqual(got[1]["kind"], sr.build(*args, memory=None, guard=["x"])["kind"])
            self.assertEqual(sr._build_isolated(*args, memory=None, guard=["x"])["kind"], got[1]["kind"])

    def test_child_unpicklable_falls_back(self):
        self.assertIsNone(sr._build_spawned((lambda: 1,), {}))

    def test_rs_causes(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            t = DAY0 + 11 * 3600
            (p / "exits.jsonl").write_text("\n".join(json.dumps(x) for x in (
                {"t": t + 100, "s": "gw", "why": "rss412"}, {"t": t + 700, "s": "rn", "why": "err:KeyError"})) + "\n")
            rows = [{"t": t, "gp": 1, "rp": 2, "ok": 5}, {"t": t + 300, "gp": 3, "rp": 2, "ok": 5},
                    {"t": t + 600, "gp": 3, "rp": 2, "ok": 5}, {"t": t + 900, "gp": 3, "rp": 4, "ok": 5},
                    {"t": t + 1200, "gp": 3, "rp": 4, "ok": 5}, {"t": t + 1500, "gp": 3, "rp": 6, "ok": 6},
                    {"t": t + 1800, "gp": 3, "rp": 6, "ok": 6}, {"t": t + 2100, "gp": 3, "rp": 7, "ok": 6}]
            line = sr._rs_line(d, rows, DAY0)
            self.assertIn("gw@11:05 rss", line)
            self.assertIn("rn@11:15 err:KeyErr", line)
            self.assertIn("rn@11:25 oom", line)
            self.assertIn("rn@11:35 ?", line)

    def test_sample_has_oom_count(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p / "meminfo").write_text("MemAvailable: 204800 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n")
            (p / "vmstat").write_text("nr_free_pages 1\noom_kill 7\n")
            (p / "self").mkdir()
            (p / "self" / "status").write_text("VmRSS: 102400 kB\n")
            r = csr.ram_hist_sample(DAY0, proc=d)
            self.assertEqual(r["ok"], 7)
            self.assertEqual(r["av"], 200)

    def test_exit_marks_and_limits(self):
        self.assertIn('_exit_mark("rss%d" % _r)', GW)
        self.assertIn('atexit.register(_exit_mark, "stop")', GW)
        self.assertIn("Environment=MALLOC_ARENA_MAX=2", INST)
        self.assertIn("MemoryHigh=%s", INST)
        self.assertIn("botking-clone-v2.service:-300:600M", INST)
        self.assertIn("botking-clone-signal-runner.service:-200:260M", INST)
        self.assertIn("MemoryMax=300M", INST)
        self.assertNotIn("MemoryMax=", INST.split("botking-replay.service")[0])   # never a hard limit on the gateway/runner
        with tempfile.TemporaryDirectory() as d:
            old = csr.OUT_FILE
            try:
                csr.OUT_FILE = pathlib.Path(d) / "signals-latest.json"
                csr.exit_mark("term")
                self.assertEqual(json.loads((pathlib.Path(d) / "exits.jsonl").read_text())["why"], "term")
            finally:
                csr.OUT_FILE = old


if __name__ == "__main__":
    unittest.main()

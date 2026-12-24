"""B676 (owner 24 Dec "रिपोर्ट रहे ... पीछे से हटे नहीं, बैकअप रहे"): rows cut from a capped list go to append-only keep files first,
the backup retries, never puts a much smaller file over a good copy, sends the records that were missing, and writes backup-last.json."""
import gzip
import json
import os
import pathlib
import re
import sys
import tempfile
import time
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "ops"))
import auto_bot as ab  # noqa: E402
import backup_b676_patch as bp  # noqa: E402
import filter_lab  # noqa: E402

AWAY = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
FRESH = (ROOT / "ops" / "install_journal_backup_20261209.sh").read_text(encoding="utf-8")


def server_script():
    """The backup script as the server holds it before B676: the fresh one, B668's deep lines and B675's 409 try."""
    s = FRESH.split("<<'PYEOF'\n", 1)[1].split("\nPYEOF\n", 1)[0] + "\n"
    if "import glob as _g" not in s:
        s = s.replace("for f, d in FILES:", "import glob as _g\nFILES += []\nfor f, d in FILES:", 1)
    put = '    c, _ = api("PUT", path, body)\n'
    if "B675" not in s:
        s = s.replace(put, put + '    if c == 409:   # B675\n        time.sleep(4); g, j = api("GET", path); body.update({"sha": j["sha"]} if g == 200 else {}); c, _ = api("PUT", path, body)\n', 1)
    return s


class KeepRows(unittest.TestCase):
    def test_cut_rows_are_appended_never_rewritten(self):
        with tempfile.TemporaryDirectory() as d:
            base = os.path.join(d, "paper_state.json.auto.json")
            now = time.mktime((2026, 12, 24, 12, 0, 0, 0, 0, -1))
            self.assertEqual(ab.keep_rows(base, "journal", [{"id": 1}, {"id": 2}], now), 2)
            self.assertEqual(ab.keep_rows(base, "journal", [{"id": 3}], now), 1)
            self.assertEqual(ab.keep_rows(base, "journal", [], now), 0)
            fn = os.path.join(d, "keep", "journal-202612.jsonl")
            self.assertEqual([json.loads(x)["id"] for x in open(fn)], [1, 2, 3])
            self.assertEqual(ab.keep_rows(None, "journal", [{"id": 4}], now), 0)
            self.assertEqual(ab.keep_rows("/proc/x/y", "journal", [{"id": 4}], now), 0)   # never raises

    def test_journal_cut_goes_to_keep_before_the_cut(self):
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        i = src.index('del self.state["journal"][:-600]')
        self.assertIn('keep_rows(self.path, "journal", self.state["journal"][:-600], now)', src[i - 200:i])

    def test_filter_votes_cut_go_to_keep(self):
        with tempfile.TemporaryDirectory() as d:
            lab = filter_lab.Lab(os.path.join(d, "filter-lab.json"))
            old = filter_lab.KEEP
            try:
                filter_lab.KEEP = 3
                lab.rows = [{"t": i, "n": "NIFTY"} for i in range(5)]
                now = time.mktime((2026, 12, 24, 12, 0, 0, 0, 0, -1))
                bars = [[now - 60 * k, 1, 1, 1, 100.0, 1] for k in range(30, 0, -1)]
                lab.step("NIFTY", [("C", 1)], bars, now)
            finally:
                filter_lab.KEEP = old
            self.assertEqual(len(lab.rows), 3)
            kept = [json.loads(x) for x in open(os.path.join(d, "keep", "filter-lab-202612.jsonl"))]
            self.assertEqual([r["t"] for r in kept], [0, 1, 2])

    def test_morning_spread_day_and_closed_rows_are_kept(self):
        src = (ROOT / "backend" / "morning_pick.py").read_text(encoding="utf-8")
        self.assertIn('self._keep("morning-spread-days.jsonl"', src)
        self.assertIn('"%s-closed-%s.jsonl" % (self.state_file.split("-")[0]', src)
        import morning_pick as mp
        with tempfile.TemporaryDirectory() as d:
            o = types.SimpleNamespace(base=d, path=lambda n: os.path.join(d, n))
            mp.MorningBot._keep(o, os.path.join("keep", "top5-closed-202612.jsonl"), [{"a": 1}])
            mp.MorningBot._keep(o, os.path.join("keep", "top5-closed-202612.jsonl"), [{"a": 2}])
            self.assertEqual(len(open(os.path.join(d, "keep", "top5-closed-202612.jsonl")).readlines()), 2)


class BackupPatch(unittest.TestCase):
    def test_patch_applies_once_and_compiles(self):
        s = server_script()
        new = bp.patch(s)
        self.assertIsNotNone(new)
        compile(new, "b", "exec")
        self.assertIn("B676", new)
        self.assertNotIn("# B675", new.split("def put(", 1)[1].split("\ndef ", 1)[0].split("RES", 1)[0])
        self.assertIsNone(bp.patch(new))   # second run changes nothing
        self.assertIsNone(bp.patch("print(1)\n"))   # unknown shape: nothing changes
        self.assertIn('"top5-state.json"', AWAY)   # B675's book is in the list (its block runs before ours)
        self.assertLess(AWAY.index("grep -q 'B675'"), AWAY.index("grep -q 'B676'"))
        self.assertIn("backup_b676_patch.py", AWAY)
        self.assertIn('cp -p "$_bk" "$_bk.rollback-$TS"', AWAY.split("! grep -q 'B676' \"$_bk\"; then curl", 1)[1].split("\n", 1)[0])

    def _put(self, replies, sizes=None):
        calls = []

        def api(method, path, body=None):
            calls.append((method, path))
            r = replies.pop(0) if replies else (200, {})
            return r
        g = {"gzip": gzip, "base64": __import__("base64"), "time": types.SimpleNamespace(sleep=lambda s: None, strftime=time.strftime), "api": api}
        exec(bp.NEW_PUT, g)
        return g, calls

    def test_retry_after_a_refused_save(self):
        g, calls = self._put([(200, {"sha": "a", "size": 10}), (409, {}), (200, {"sha": "b", "size": 10}), (201, {})])
        self.assertTrue(g["put"]("paper_state.json", b"x" * 100))
        self.assertEqual([c[0] for c in calls], ["GET", "PUT", "GET", "PUT"])
        self.assertEqual(g["RES"]["ok"], 1)

    def test_three_failures_are_counted(self):
        g, calls = self._put([(500, {})] * 9)
        self.assertFalse(g["put"]("x.json", b"1"))
        self.assertEqual(g["RES"]["fail"], ["x.json"])

    def test_much_smaller_file_does_not_replace_the_good_copy(self):
        g, calls = self._put([(200, {"sha": "a", "size": 200000}), (404, {}), (201, {})])
        self.assertFalse(g["put"]("paper_state.json.auto.json", b"{}"))
        self.assertEqual(g["RES"]["held"], ["paper_state.json.auto.json"])
        self.assertEqual(calls[-1], ("PUT", "server-backup/held/paper_state.json.auto.json.gz"))
        self.assertNotIn(("PUT", "server-backup/paper_state.json.auto.json.gz"), calls)

    def test_once_skips_what_the_backup_has_and_gz_goes_as_is(self):
        g, calls = self._put([(200, {"sha": "a", "size": 5})])
        self.assertTrue(g["put"]("flow-archive/2026-12-22.jsonl.gz", b"zz", once=True))
        self.assertEqual(calls, [("GET", "server-backup/flow-archive/2026-12-22.jsonl.gz")])
        self.assertEqual(g["RES"]["same"], 1)

    def test_whole_script_runs_and_writes_backup_last(self):
        with tempfile.TemporaryDirectory() as d:
            priv, rt = os.path.join(d, "p"), os.path.join(d, "r")
            for x in (priv, rt, os.path.join(rt, "keep"), os.path.join(priv, "flow-archive")):
                os.makedirs(x)
            open(os.path.join(rt, "paper_state.json"), "w").write("{}")
            open(os.path.join(rt, "keep", "journal-202612.jsonl"), "w").write('{"id":1}\n')
            open(os.path.join(priv, "filter-lab.json"), "w").write('{"rows":[]}')
            for day in ("2026-12-21", "2026-12-22"):
                open(os.path.join(priv, "flow-archive", day + ".jsonl.gz"), "wb").write(gzip.compress(b"{}"))
            for day in ("20261222", "20261223", "20261224"):
                open(os.path.join(rt, "paper_state.json.auto.json.tape-%s.json" % day), "w").write("[]")
            s = bp.patch(server_script())
            s = re.sub(r"^TOK = .*$", 'TOK = "x"', s, flags=re.M).replace('RUNTIME = "/home/opc/botking-clone-v2-runtime"', "RUNTIME = %r" % rt)
            s = s.replace("PRIV = os.environ.get(", "PRIV = %r or os.environ.get(" % priv, 1)
            s = s.replace("\ndef put(", "\napi = FAKE\ndef put(", 1)
            sent = []

            def fake(method, path, body=None):
                if method == "PUT":
                    sent.append(path)
                    return 201, {}
                return 404, {}
            exec(compile(s, "backup", "exec"), {"FAKE": fake, "__name__": "backup"})
            names = {p.split("server-backup/", 1)[1] for p in sent}
            for want in ("paper_state.json.gz", "keep/journal-202612.jsonl.gz", "filter-lab.json.gz", "flow-archive/2026-12-21.jsonl.gz",
                         "paper_state.json.auto.json.tape-20261224.json.gz", "paper_state.json.auto.json.tape-20261222.json.gz", "backup-last.json.gz"):
                self.assertIn(want, names)
            st = json.load(open(os.path.join(priv, "backup-last.json")))
            self.assertIn("paper_state.json.auto.json", st["missing"])
            self.assertEqual(st["fail"], [])
            self.assertIsNotNone(st["good_at"])
            self.assertIsNotNone(st["disk_free_gb"])
            self.assertIn("paper_state.json.auto.json.tape-20261222.json", json.load(open(os.path.join(priv, "backup-sent.json"))))


class ReportLine(unittest.TestCase):
    def test_bg_line_reads_backup_last(self):
        import server_report as sr
        with tempfile.TemporaryDirectory() as d:
            json.dump({"at": 1798134000, "ok": 24, "fail": [], "held": ["tape.json"], "missing": ["morning-card.json", "paper_state.json.top5.json"], "good_at": 1798134000,
                       "disk_free_gb": 31.2, "mem_avail_mb": 410}, open(os.path.join(d, "backup-last.json"), "w"))
            import subprocess
            real = subprocess.run
            out = "ExecMainExitTimestamp=Thu 2026-12-24 18:13:00 UTC\nExecMainStatus=0\nResult=success\nLoadState=loaded\n"
            subprocess.run = lambda *a, **k: types.SimpleNamespace(stdout=out if "systemctl" in a[0] else "OK a 1\nOK b 2\n")
            try:
                line = sr._bg_line(d)
            finally:
                subprocess.run = real
            self.assertTrue(line.startswith("BG|24Dec 23:43|ok|2 फ़ाइल|good=24Dec"), line)
            self.assertIn("|ok24|fail0|held1|miss2|disk31.2G|mem410M|H:tape.json,M:morning-card,M:ps.top5", line)
        src = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('"backup-last.json"', src)


if __name__ == "__main__":
    unittest.main()

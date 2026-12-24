"""B686 (owner 24 Dec "हाँ, तीनों भेज दो"): the nightly backup's count.

The 19:08 backup sent every file three times and counted ok 0 / fail 20+: B676 had replaced put() and its "B675" mark, a later
install ran the B675 step again, and its 409 lines landed inside B676's loop at the wrong indent. These tests run the away
script's real backup steps (lines with the backup script path) through bash, twice, on a clean script and on the broken one,
then run the patched backup with a fake GitHub and read backup-last.json: ok, same, fail, held and missing."""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops"))
sys.path.insert(0, str(ROOT / "tests"))
import backup_b676_patch as b676  # noqa: E402
import backup_b677_patch as b677  # noqa: E402
import backup_b681_patch as b681  # noqa: E402
import backup_b686_patch as b686  # noqa: E402
from test_v3_b676_keep import FRESH  # noqa: E402

AWAY = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
BK = "/usr/local/bin/botking-journal-backup.py"


def fresh():
    s = FRESH.split("<<'PYEOF'\n", 1)[1].split("\nPYEOF\n", 1)[0] + "\n"
    if "import glob as _g" not in s:
        s = s.replace("for f, d in FILES:", "import glob as _g\nFILES += []\nfor f, d in FILES:", 1)
    return s


def b675_step():
    """The B675 python step exactly as the away script holds it."""
    return AWAY.split("<<'PYC' && echo \"BACKUP_LIST_B675 ok\"", 1)[1].split("\n", 1)[1].split("\nPYC\n", 1)[0] + "\n"


def run_py_step(code, path):
    subprocess.run([sys.executable, "-", path], input=code, text=True, check=True, capture_output=True)


def broken():
    """What the server held at 19:08: B675, then B676/B677/B681, then the B675 step once more."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "bk.py")
        open(p, "w").write(fresh())
        run_py_step(b675_step(), p)
        s = open(p).read()
        for m in (b676, b677, b681):
            s = m.patch(s)
        open(p, "w").write(s)
        run_py_step(b675_step(), p)
        return open(p).read()


def away_backup_steps():
    """Every away-script line that changes the backup script (B66x sed lines, B668, B675, B676, B677, B681, B686), in order."""
    lines, out, n = AWAY.split("\n"), [], 0
    while n < len(lines):
        l = lines[n]
        n += 1
        if not l.startswith("_bk=" + BK):
            continue
        out.append(l)
        m = re.search(r"<<'(\w+)'", l)
        if m:
            while lines[n] != m.group(1):
                out.append(lines[n]); n += 1
            out.append(lines[n]); n += 1
            while not lines[n].startswith("fi"):
                out.append(lines[n]); n += 1
            out.append(lines[n]); n += 1
    return "\n".join(out) + "\n"


def install(path, times=2):
    with tempfile.TemporaryDirectory() as work:
        sh = away_backup_steps().replace(BK, path).replace("sudo -n /usr/bin/python3.9", sys.executable).replace("sudo -n ", "")
        env = dict(os.environ, ROOT=work, SIG=work, PRIV=work, BASE="file://" + str(ROOT.parent), SRC=ROOT.name, WORK=work, TS="t")
        outs = []
        for _ in range(times):
            r = subprocess.run(["bash", "-c", sh], env=env, text=True, capture_output=True)
            outs.append(r.stdout + r.stderr)
        return outs


def run_backup(s, priv, rt, fail=(), big=()):
    s = re.sub(r"^TOK = .*$", 'TOK = "x"', s, flags=re.M).replace('RUNTIME = "/home/opc/botking-clone-v2-runtime"', "RUNTIME = %r" % rt)
    s = s.replace("PRIV = os.environ.get(", "PRIV = %r or os.environ.get(" % priv, 1)
    s = s.replace("\ndef put(", "\napi = FAKE\ndef put(", 1)
    sent = []

    def fake(method, path, body=None):
        name = path.split("server-backup/", 1)[1]
        if method == "PUT":
            sent.append(name)
            return (500, {}) if any(name.startswith(f) for f in fail) else (201, {})
        if any(name.startswith(b) for b in big):
            return 200, {"size": 10 ** 6, "sha": "s"}
        return 404, {}
    g = {"FAKE": fake, "__name__": "backup"}
    g["time"] = __import__("time")
    exec(compile(s, "backup", "exec"), g)
    g["time"].sleep = lambda *_: None
    st = json.load(open(os.path.join(priv, "backup-last.json")))
    st["all_missing"] = g["RES"]["missing"]   # the file keeps the first 20 names
    return sent, st


def records(d):
    priv, rt = os.path.join(d, "p"), os.path.join(d, "r")
    for x in (priv, rt, os.path.join(priv, "flow-archive")):
        os.makedirs(x)
    open(os.path.join(rt, "paper_state.json"), "w").write("{}")
    open(os.path.join(priv, "filter-lab.json"), "w").write('{"rows":[]}')
    open(os.path.join(priv, "signals-journal.jsonl"), "w").write("x" * 10)
    open(os.path.join(priv, "flow-archive", "2026-12-21.jsonl.gz"), "wb").write(gzip.compress(b"{}"))
    return priv, rt


def put_body(s):
    return re.search(r"\ndef put\(name, raw, once=False\):\n((?:[ \t][^\n]*\n|\n)*)", s).group(1)


class Repair(unittest.TestCase):
    def setUp(self):
        import time
        self._sleep = time.sleep
        time.sleep = lambda *_: None

    def tearDown(self):
        import time
        time.sleep = self._sleep

    def test_broken_script_is_what_the_server_showed(self):
        s = broken()
        self.assertIn("# B675", put_body(s))
        with tempfile.TemporaryDirectory() as d:
            priv, rt = records(d)
            sent, st = run_backup(s, priv, rt)
        self.assertEqual(st["ok"], 0)
        self.assertGreater(len(st["fail"]), 0)
        self.assertEqual(sent.count("paper_state.json.gz"), 3)

    def test_install_twice_on_the_broken_script(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bk.py")
            open(p, "w").write(broken())
            outs = install(p)
            s = open(p).read()
            self.assertIn("BACKUP_B686 ok", outs[0])
            self.assertNotIn("B686", outs[1])          # second run: nothing left to do
            self.assertNotIn("BACKUP_LIST_B675", "".join(outs))
            self.assertNotIn("B675", put_body(s))
            self.assertEqual(s.count("# B686 count repair"), 1)
            self.assertTrue(os.path.exists(p + ".rollback86-t"))
            compile(s, p, "exec")
            self._counts(s)

    def test_install_twice_on_a_clean_script(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bk.py")
            open(p, "w").write(fresh())
            outs = install(p)
            s = open(p).read()
            self.assertIn("BACKUP_B676 ok", outs[0])
            self.assertIn("BACKUP_B686 ok", outs[0])
            self.assertNotIn("NOTE", "".join(outs))
            self.assertNotIn("BACKUP_LIST_B675", outs[1])
            self.assertNotIn("B675", put_body(s))
            for m in ("# B676", "# B677 demo records", "# B681 settings logs", "# B686 count repair", '"top5-state.json"'):
                self.assertEqual(s.count(m) >= 1, True, m)
            self._counts(s)

    def _counts(self, s):
        with tempfile.TemporaryDirectory() as d:
            priv, rt = records(d)
            sent, st = run_backup(s, priv, rt)
            self.assertEqual(st["fail"], [])
            self.assertEqual(st["held"], [])
            self.assertEqual(st["ok"], 4)   # paper_state, filter-lab, signals-journal is missing, the day file once, backup-last
            self.assertEqual(sent.count("paper_state.json.gz"), 1)
            self.assertIn("delta-demo/trades.jsonl", st["all_missing"])
            self.assertIn("morning-card.json", st["all_missing"])
        with tempfile.TemporaryDirectory() as d:     # one real failure, one held, one already-sent day file
            priv, rt = records(d)
            open(os.path.join(rt, "deep-20261221.jsonl.gz"), "wb").write(gzip.compress(b"{}"))
            sent, st = run_backup(s, priv, rt, fail=("filter-lab.json",), big=("signals-journal.jsonl", "deep-20261221"))
            self.assertEqual(st["fail"], ["filter-lab.json"])
            self.assertEqual(sent.count("filter-lab.json.gz"), 3)
            self.assertEqual(st["held"], ["signals-journal.jsonl"])
            self.assertEqual(st["same"], 1)
            self.assertGreaterEqual(st["ok"], 3)

    def test_patch_leaves_other_shapes_alone(self):
        self.assertIsNone(b686.patch(fresh()))
        once = b686.patch(broken())
        self.assertIsNone(b686.patch(once))

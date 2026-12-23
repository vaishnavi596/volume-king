"""B668 (owner 23 Dec "हाँ, इसको लगा दे"): no shadow result lost when the list is full, candle bank saved first in the replay,
decision tape / RAM / chain-stall logs and the deep record in the nightly backup."""
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402

INSTALL = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")


class TwinKeep(unittest.TestCase):
    def test_pushed_out_shadow_goes_to_deep_record(self):
        t = [ts(10, 0)]
        bot, _o, _l = make(lambda: t[0])
        rows = []
        bot.deep.write = lambda kind, rec, now=None: rows.append((kind, rec)) or True
        old = ab.TWIN_KEEP
        try:
            ab.TWIN_KEEP = 3
            for i in range(5):
                bot._twin_add({"id": "x%d" % i, "kind": "P5", "name": "NIFTY", "side": "CE", "t": t[0], "seg": "s", "sid": "1"})
            bot.state["twins"][0]["exit"] = {"t": t[0], "px": 1, "reason": "TARGET", "pnl": 5}
            bot._twin_add({"id": "x5", "kind": "P5", "name": "NIFTY", "side": "CE", "t": t[0], "seg": "s", "sid": "1"})
        finally:
            ab.TWIN_KEEP = old
        self.assertEqual(len(bot.state["twins"]), 3)
        ids = [r["id"] for k, r in rows if k == "twin"]
        self.assertEqual(ids, ["x0", "x1", "x2"])   # every pushed-out shadow written once, open ones too
        self.assertTrue(all(r.get("cut") == 1 and "seg" not in r for k, r in rows))
        self.assertGreaterEqual(ab.TWIN_KEEP, 1200)


class Bank(unittest.TestCase):
    def test_bank_fetch_first_and_dedup(self):
        import clone_replay as cr
        calls = []

        def fake_post(path, body, key, timeout=60):
            calls.append(body["symbol"])
            return {"bars": [[1798000000, 1, 2, 0, 1.5, 9], [1798000060, 1, 2, 0, 1.6, 9]]}
        old = (cr.post, cr.with_integrity)
        try:
            cr.post, cr.with_integrity = fake_post, (lambda r: r)
            got = cr.bank_fetch("k", date(2026, 12, 23), ("NIFTY", "BSE"), windows=2, sleep=0)
        finally:
            cr.post, cr.with_integrity = old
        self.assertEqual(calls, ["NIFTY", "NIFTY", "BSE", "BSE"])
        self.assertEqual(len(got["BSE"][0]), 2)
        self.assertIsNone(got["NIFTY"][1])
        src = (ROOT / "backend" / "clone_replay.py").read_text(encoding="utf-8")
        self.assertLess(src.index("pre = bank_fetch("), src.index("if constituents:"))   # saved before the heavy part


class Backup(unittest.TestCase):
    def _patch(self, files_line):
        m = re.search(r"<<'PYB'.*?\n(.*?)\nPYB\n", INSTALL, re.S)
        with tempfile.TemporaryDirectory() as d:
            bk = pathlib.Path(d) / "bk.py"
            bk.write_text("import os\nPRIV='p'\nRUNTIME='r'\n" + files_line + "\nfor f, d in FILES:\n    pass\n")
            py = pathlib.Path(d) / "patch.py"
            py.write_text(m.group(1))
            subprocess.run([sys.executable, str(py), str(bk)], check=True)
            return bk.read_text()

    def test_patch_adds_files_and_deep_glob(self):
        out = self._patch('FILES = [("paper_state.json", RUNTIME), ("digest.json", PRIV), ("candles-idx.json", PRIV), ("morning-state.json", PRIV)]')
        for f in ('("paper_state.json.auto.json.tape.json", RUNTIME)', '("ram-hist.jsonl", PRIV)', '("chain-stalls.jsonl", PRIV)', '("morning-state.json", PRIV)'):
            self.assertIn(f, out)
        self.assertEqual(out.count('("candles-idx.json", PRIV)'), 1)
        self.assertIn("deep-*.jsonl", out)
        compile(out, "bk", "exec")

    def test_patch_when_candle_line_never_landed(self):
        out = self._patch('FILES = [("paper_state.json", RUNTIME), ("digest.json", PRIV)]')
        self.assertIn('("candles-idx.json", PRIV)', out)

    def test_fresh_install_lists_them(self):
        jb = (ROOT / "ops" / "install_journal_backup_20261209.sh").read_text(encoding="utf-8")
        self.assertIn('("paper_state.json.auto.json.tape.json", RUNTIME)', jb)
        self.assertIn("deep-*.jsonl", jb)
        self.assertIn("! grep -q 'B668'", INSTALL)


if __name__ == "__main__":
    unittest.main()

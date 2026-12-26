"""B659 (owner 22 Dec "ओके"): 1-minute candle bank of the 4 traded names, N1/N2 shadow twins (5-minute move), Doctor quiet until the
first fetch after the app comes back, no replay in market hours, freeze log names the busy thread."""
import pathlib
import sys
import tempfile
import unittest
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


def bars(n=40, start=25000.0, step=0.0002, t0=None):
    t0 = t0 or ts(9, 40)
    out, p = [], start
    for i in range(n):
        q = p * (1 + step)
        out.append([t0 + 60 * i, p, max(p, q), min(p, q), q, 100])
        p = q
    return out


class Bank(unittest.TestCase):
    def test_merge_dedup_keep_days(self):
        import clone_replay as cr
        day = 86400
        old = {"NIFTY": [[ts(9, 15) - k * day, 1, 2, 0.5, 1.5, 10] for k in range(35)]}
        new = {"NIFTY": [[ts(9, 15), 9, 9, 9, 9, 9], [ts(9, 16), 1, 2, 0.5, 1.5]], "BSE": [["bad"]]}
        m = cr.candle_bank_merge(old, new, keep_days=30)
        days = {datetime.fromtimestamp(b[0], cr.IST).date() for b in m["NIFTY"]}
        self.assertEqual(len(days), 30)
        self.assertEqual([b for b in m["NIFTY"] if b[0] == ts(9, 15)][0][1], 9.0)   # newest copy wins
        self.assertEqual(m["BSE"], [])
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "c.json"
            self.assertEqual(cr.candle_bank_save(new, p)["NIFTY"], 2)
            self.assertEqual(cr.candle_bank_save({"NIFTY": [[ts(9, 17), 1, 1, 1, 1, 1]]}, p)["NIFTY"], 3)
        self.assertIn("BSE", cr.BANK_NAMES)


class NTwins(unittest.TestCase):
    def setUp(self):
        self._old = (ab.SIG_LIMIT, ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.PLAIN_EXITS, ab.SIMPLE_STOP_PCT)
        ab.SIG_LIMIT, ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.PLAIN_EXITS, ab.SIMPLE_STOP_PCT = False, True, "2026-12-01", True, True, 7.0

    def tearDown(self):
        ab.SIG_LIMIT, ab.INVERT_SIGNALS, ab.ALT_FROM, ab.REAL_STRAIGHT, ab.PLAIN_EXITS, ab.SIMPLE_STOP_PCT = self._old

    def test_m5_and_twins(self):
        b = bars()
        self.assertAlmostEqual(ab.move_ctx(b, "CE")["m5"], 0.1, places=2)
        self.assertAlmostEqual(ab.move_ctx(b, "PE")["m5"], -0.1, places=2)
        t = [ts(10, 0)]
        bot, _o, live = make(lambda: t[0])

        def do_open(name, expiry, strike, side, lots, stop, target, partial, limit=None, **kw):
            live.add("p1")
            return {"id": "p1", "qty": 75, "entry": 100.0}
        bot.deps.update({"open": do_open, "cancel_pending": lambda *a: True, "contract": lambda *a: {"seg": "NSE_FNO", "sid": "1"},
                         "watch_raw": lambda *a: None, "px_raw": lambda *a: 100.0, "day_bars": lambda n: b})
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}])
        for _ in range(3):
            bot.step(); t[0] += 20
        side = (bot.state["taken"] or [{}])[0].get("side")
        self.assertIn(side, ("CE", "PE"))
        kinds = {w["kind"]: w for w in bot.state.get("twins") or []}
        if side == "CE":
            self.assertEqual((kinds["N1"]["spct"], kinds["N1"]["tpct"]), (7.0, 5.0))
            self.assertIn("N2", kinds)
        else:
            self.assertNotIn("N1", kinds)
            self.assertNotIn("N2", kinds)


class DoctorAndOps(unittest.TestCase):
    def test_doctor_quiet_until_first_fetch(self):
        import v3_doctor_summary as ds
        master = {"server_overview": {"server_table": {"boxes_received": True, "usable_now": False, "table_age_seconds": 2193.1, "count": 39}}}
        keys = lambda ctx: [f.get("key") for f in ds.phone_findings(master, {}, ctx)[0]]   # noqa: E731
        self.assertNotIn("srv_tbl_old", keys({"market_open": True, "srv_not_fetched": True}))
        self.assertIn("srv_tbl_old", keys({"market_open": True, "srv_not_fetched": False}))

    def test_no_replay_in_market_and_backup_file(self):
        up = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")
        self.assertIn('uphist; if [ "$MARKET" = 0 ]; then replay now; fi', up)
        inst = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        self.assertIn('("candles-idx.json", PRIV)', inst)
        self.assertIn('("candles-idx.json", PRIV)', (ROOT / "ops" / "install_journal_backup_20261209.sh").read_text(encoding="utf-8"))

    def test_freeze_names_thread_and_report_kinds(self):
        src = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        self.assertIn('where="धागा "+" | ".join(_busy[:2])', src)   # B666: the busy thread is now the stall's place, written by the beat after it
        self.assertIn('fetched=time.monotonic()', src)
        self.assertIn('"P8", "N1", "N2")', (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

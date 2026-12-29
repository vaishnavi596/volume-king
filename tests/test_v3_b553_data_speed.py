"""B553 (owner 13 Dec): faster, fresher data + fewer off-hours calls + coded digest."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import clone_signal_runner as runner  # noqa: E402
import market_flow as mf  # noqa: E402
import data_digest as dd  # noqa: E402
import auto_bot as ab  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402


def ist(*a):
    return datetime(*a, tzinfo=runner.IST).timestamp()


def src(*p):
    with open(os.path.join(str(ROOT), *p), encoding="utf-8") as fh:
        return fh.read()


class Quiet(unittest.TestCase):
    def test_weekend_skips_data_fetched_after_friday_close(self):
        sat = ist(2026, 12, 12, 12, 0)   # Saturday
        self.assertTrue(runner.data_quiet(sat))
        self.assertEqual(runner.last_close_end(sat), ist(2026, 12, 11, 15, 45))
        self.assertTrue(runner.quiet_skip(ist(2026, 12, 11, 15, 50), sat))
        self.assertFalse(runner.quiet_skip(ist(2026, 12, 11, 15, 30), sat))   # older than the close: fetch once more
        self.assertFalse(runner.quiet_skip(None, sat))

    def test_market_hours_never_skip(self):
        wed = ist(2026, 12, 9, 11, 0)
        self.assertFalse(runner.data_quiet(wed))
        self.assertFalse(runner.quiet_skip(wed - 5, wed))

    def test_evening_skips_only_after_close(self):
        eve = ist(2026, 12, 9, 20, 0)
        self.assertTrue(runner.data_quiet(eve))
        self.assertTrue(runner.quiet_skip(ist(2026, 12, 9, 15, 46), eve))
        self.assertFalse(runner.quiet_skip(ist(2026, 12, 9, 15, 0), eve))

    def test_loops_use_the_skip(self):
        s = src("backend", "clone_signal_runner.py")
        self.assertIn('quiet_skip(BOX_STATE.setdefault("c_t", {}).get(name), now)', s)
        self.assertIn('quiet_skip((STOCK_STATE["fut"].get(name) or {}).get("t"), now)', s)
        self.assertIn('quiet_skip((BOX_STATE["chains"].get(name) or {}).get("t"), now)', s)


class RecentRam(unittest.TestCase):
    def setUp(self):
        mf._rc.update(sig=None, pos=0, part=b"", names={}, path=None)
        self.p = Path(tempfile.mkdtemp()) / "market-flow.jsonl"

    def _add(self, rows):
        with open(self.p, "a", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")

    def test_only_asked_names_kept_and_new_rows_read_incrementally(self):
        self._add([{"n": "SBIN", "t": 1000 + k * 60, "px": k} for k in range(5)] + [{"n": "TCS", "t": 1000, "px": 1}])
        self.assertEqual(len(mf.recent(self.p, "SBIN")), 5)
        self.assertEqual(set(mf._rc["names"]), {"SBIN"})          # TCS never parsed
        self._add([{"n": "SBIN", "t": 1400, "px": 9}])
        rows = mf.recent(self.p, "SBIN")
        self.assertEqual(rows[-1]["px"], 9)
        self.assertEqual(len(mf.recent(self.p, "TCS")), 1)

    def test_old_rows_dropped_and_trim_resets(self):
        self._add([{"n": "SBIN", "t": 1000, "px": 1}, {"n": "SBIN", "t": 1000 + mf.RECENT_KEEP_S + 60, "px": 2}])
        self.assertEqual([r["px"] for r in mf.recent(self.p, "SBIN")], [2])
        self.p.write_text(json.dumps({"n": "SBIN", "t": 5000, "px": 7}) + "\n", encoding="utf-8")   # file rewritten (hourly trim)
        self.assertEqual([r["px"] for r in mf.recent(self.p, "SBIN")], [7])

    def test_flow_still_works_on_recent_rows(self):
        self._add([{"n": "SBIN", "t": 1000, "bu": "LONG_BUILDUP", "ft": 1000}])
        self.assertIsNotNone(mf.flow(mf.recent(self.p, "SBIN"), now=1010))


class Want(unittest.TestCase):
    def test_write_read_and_expiry(self):
        p = Path(tempfile.mkdtemp()) / mf.WANT_FILE_NAME
        mf.write_want(p, "SBIN", 1000)
        mf.write_want(p, "TCS", 1100)
        self.assertEqual(set(mf.read_want(p, 1110)), {"SBIN", "TCS"})
        self.assertEqual(set(mf.read_want(p, 1200)), {"TCS"})


class LiveF(unittest.TestCase):
    def setUp(self):
        runner.FUT_TAIL.clear()
        runner.STOCK_STATE["fut"].pop("SBIN", None)
        self.t0 = ist(2026, 12, 9, 11, 0)
        bars = [[self.t0 - (40 - k) * 60, 100 + k, 100.5 + k, 99.5 + k, 100 + k, 10] for k in range(40)]
        runner.FUT_TAIL["SBIN"] = {"day": "2026-12-09", "expiry": "2026-12-29", "bars": bars, "oi": [1000 + 10 * k for k in range(40)]}

    def test_live_tick_refreshes_f_with_same_maths(self):
        ok = runner.fut_live_update("SBIN", {"t": self.t0 + 5, "px": 141.0, "oi": 1500}, self.t0 + 6)
        self.assertTrue(ok)
        row = runner.STOCK_STATE["fut"]["SBIN"]
        self.assertEqual((row["src"], row["t"]), ("live", int(self.t0 + 5)))
        self.assertGreater(row["bullish"], 50)
        self.assertEqual(len(runner.FUT_TAIL["SBIN"]["bars"]), 41)
        runner.fut_live_update("SBIN", {"t": self.t0 + 20, "px": 142.0, "oi": 1510}, self.t0 + 21)   # same minute: updated, not appended
        self.assertEqual(len(runner.FUT_TAIL["SBIN"]["bars"]), 41)
        self.assertEqual(runner.FUT_TAIL["SBIN"]["bars"][-1][4], 142.0)

    def test_other_day_or_gap_is_refused(self):
        self.assertFalse(runner.fut_live_update("SBIN", {"t": self.t0 + 86400, "px": 141.0, "oi": 1}, self.t0 + 86400))
        self.assertFalse(runner.fut_live_update("SBIN", {"t": self.t0 + 1200, "px": 141.0, "oi": 1}, self.t0 + 1200))
        self.assertFalse(runner.fut_live_update("TCS", {"t": self.t0, "px": 1.0, "oi": 1}, self.t0))

    def test_publish_carries_times_and_newer_row_wins(self):
        s = src("backend", "clone_signal_runner.py")
        self.assertIn('"day": futs[name].get("day"), "t": futs[name].get("t")}', s)
        self.assertIn('"pcr": o.get("pcr"), "t": o.get("t")}', s)
        self.assertIn("the newer row wins", s)
        g = src("backend", "clone_v2_gateway.py")
        self.assertIn("LIVE_FUT_MAX = 60", g)


class Lanes(unittest.TestCase):
    def test_faster_lanes(self):
        from backend.dhan_feed import DhanFeed
        self.assertEqual(DhanFeed.HISTORY_MIN_INTERVAL_SECONDS, 0.45)
        self.assertEqual(DhanFeed.OPTION_WAIT_MAX_SECONDS, 3.5)
        s = src("backend", "clone_signal_runner.py")
        self.assertIn("_last, now, 15, 1)", s)    # open trades' chains every 15 s
        self.assertIn("_last, now, OI_POOL_DUE_S, 1)", s)    # shortlist every 60 s (B564: 45 s)
        self.assertIn("_want if x in names and x not in _lv], _last, now, 20, 1)", s)   # B572: names with a fresh live O are checked by the chain only every ~2 min


class Gate(unittest.TestCase):
    def rule(self):
        return {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 2, "start": "09:20", "end": "14:30"}

    def test_old_data_waits_for_fresh_then_trades(self):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0])
        ages = {"f": 200.0, "o": 30.0}
        wants = []
        bot.deps["fresh"] = lambda n: (ages["f"], ages["o"])
        bot.deps["want_fresh"] = lambda n: wants.append(n)
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(opened, [])
        self.assertEqual(wants, ["NIFTY"])
        self.assertIn("ताज़ा डेटा मँगाया", bot.state["status"]["NIFTY"]["why"])
        self.assertEqual(ab.AutoBot._code(bot.state["status"]["NIFTY"]["why"]), "refresh")
        ages["f"] = 10.0
        t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)

    def test_outage_does_not_block_forever(self):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0])
        bot.deps["fresh"] = lambda n: (200.0, 200.0)   # B655: older than 300 s is now a hard block (owner 22 Dec); 200 s still trades after the waits
        bot.set_config(True, 4, 2, [self.rule()])
        for _ in range(2 + ab.FRESH_MAX_WAITS):
            bot.step(); t[0] += 20
        self.assertEqual(len(opened), 1)

    def test_no_time_is_no_wait(self):
        t = [ts(10, 0)]
        bot, opened, _ = make(lambda: t[0])
        bot.deps["fresh"] = lambda n: (None, None)
        bot.set_config(True, 4, 2, [self.rule()])
        bot.step(); t[0] += 20; bot.step()
        self.assertEqual(len(opened), 1)

    def test_deep_minute_records_price_source(self):
        s = src("backend", "auto_bot.py")
        self.assertIn('_mrow["src"], _mrow["sa"] = _src[0], _src[1]', s)
        g = src("backend", "clone_v2_gateway.py")
        self.assertIn('px_src_seen[sym] = ("tick", time.time())', g)
        self.assertIn('px_src_seen[sym] = ("rest", time.time())', g)
        self.assertIn('"fresh": auto_fresh, "want_fresh": auto_want, "night5": auto_night5, "px_src": auto_px_src', g)


class Digest(unittest.TestCase):
    def test_line_ages_and_day_list(self):
        base = Path(tempfile.mkdtemp())
        now = ist(2026, 12, 14, 10, 0)
        rows = {"SBIN": {"F": {"t": now - 10}, "O": {"t": now - 40}}, "TCS": {"F": {"t": now - 30}, "O": {"t": now - 100}}}
        (base / "boxes-latest.json").write_text(json.dumps({"at": now - 2, "rows": rows, "c_t": {"SBIN": now - 20, "TCS": now - 60},
                                                            "live_n": 51, "sweep_s": [20, 30, 25], "quiet": False}), encoding="utf-8")
        (base / "ws-status.json").write_text(json.dumps({"at": now, "connected": True, "age": 1, "subs": 160}), encoding="utf-8")
        (base / "quotes-latest.json").write_text(json.dumps({"at": now - 3}), encoding="utf-8")
        ln = dd.write(base, now, trades=3, wins=2, pnl=1250.5, arm=False)
        self.assertTrue(ln.startswith("BK1 d=1214-1000 tr=3/2 pnl=+1250 ws=1:1 F=10/30 O=40/100 C=20/60 q=3 live=51 sw=25"))
        self.assertLess(len(ln), 260)
        dd.write(base, now + 600)
        d = dd.read(base)
        self.assertEqual(len(d["day"]), 1)        # one line per half hour
        dd.write(base, now + 1900)
        self.assertEqual(len(dd.read(base)["day"]), 2)
        self.assertIn("F 10/30 s", dd.age_line(base, now))

    def test_wiring(self):
        g = src("backend", "clone_v2_gateway.py")
        self.assertIn('@app.get("/clone-v2/snapshot/digest")', g)
        self.assertIn("digest_write()", g)
        r = src("backend", "server_report.py")
        self.assertIn("छोटी रिपोर्ट: %s", r)
        self.assertIn("_dd.age_line(base, now)", r)
        a = src("src", "clone_v2_gateway.py")
        self.assertIn('"snapshot/digest"', a)
        m = src("src", "main.py")
        self.assertNotIn("async def copy_digest():", m)   # B582: one button - the short-code button is gone, its lines are inside the full coded report
        self.assertIn('desk_fetch("server_report","code")', m)
        i = src("ops", "install_server_away_20261127.sh")
        self.assertIn('"$BASE/$SRC/backend/data_digest.py"', i)
        self.assertIn('install -m 640 "$WORK/data_digest.py" "$ROOT/data_digest.py"', i)
        self.assertIn('("digest.json", PRIV)', i)
        self.assertIn('("digest.json", PRIV)', src("ops", "install_journal_backup_20261209.sh"))


if __name__ == "__main__":
    unittest.main()

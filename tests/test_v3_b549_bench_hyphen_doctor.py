import io, os, sys, unittest
from datetime import datetime
sys.path[:0] = ["src", "backend"]
import clone_signal_runner as r
import auto_bot as ab
import v3_doctor_summary as ds

HEAD = "SEM_INSTRUMENT_NAME,SEM_TRADING_SYMBOL,SEM_EXM_EXCH_ID,SEM_EXPIRY_DATE,SEM_SMST_SECURITY_ID,SEM_LOT_UNITS,SEM_STRIKE_PRICE,SEM_OPTION_TYPE\n"


class HyphenNames(unittest.TestCase):
    def test_bajaj_auto_futures_and_options_are_found(self):
        rows = HEAD + ("FUTSTK,BAJAJ-AUTO-Dec2026-FUT,NSE,2026-12-30,201,75,,\n"
                       "OPTSTK,BAJAJ-AUTO-Dec2026-9000-CE,NSE,2026-12-30 14:30:00,202,75,9000,CE\n"
                       "FUTSTK,BAJAJFINSV-Dec2026-FUT,NSE,2026-12-30,203,250,,\n"
                       "FUTSTK,M&M-Dec2026-FUT,NSE,2026-12-30,204,200,,\n")
        fut = r.parse_future_contracts(io.StringIO(rows), "2026-12-12")
        self.assertIn("BAJAJ-AUTO", fut)
        self.assertNotIn("BAJAJ", fut)
        self.assertIn("BAJAJFINSV", fut)
        self.assertIn("M&M", fut)
        opt = r.parse_option_contracts(io.StringIO(rows), "2026-12-12")
        self.assertIn("BAJAJ-AUTO|2026-12-30|9000|CE", opt)
        self.assertEqual(r.parse_lot_sizes(io.StringIO(rows)).get("BAJAJ-AUTO"), 75)

    def test_plain_names_unchanged(self):
        self.assertEqual(r.fno_name("NIFTY-Dec2026-24000-CE"), "NIFTY")
        self.assertEqual(r.fno_name("TMCV-Dec2026-FUT"), "TMCV")


class BenchPool(unittest.TestCase):
    def test_benched_till_17_dec(self):
        mon = datetime(2026, 12, 14, 10, 0, tzinfo=ab.IST).timestamp()
        thu = datetime(2026, 12, 17, 10, 0, tzinfo=ab.IST).timestamp()
        for n in ("TECHM", "SHRIRAMFIN", "HEROMOTOCO"):
            self.assertTrue(ab.benched(n, mon))
            self.assertFalse(ab.benched(n, thu))
        self.assertFalse(ab.benched("TCS", mon))

    def test_night_lines_mark_benched(self):
        mon = datetime(2026, 12, 13, 0, 40, tzinfo=ab.IST).timestamp()
        row = {"atr": 2.0, "m15": 0.3, "w": 1, "n": 2, "net": 100}
        doc = {"at": mon, "day": "2026-12-11", "rows": {"TECHM": row, "TCS": row}, "A": ["TECHM", "TCS"], "B": [], "rest": []}
        line = [x for x in ab.night_lines(doc) if "A-सूची" in x][0]
        self.assertIn("TECHM(", line)
        self.assertEqual(line.count("बाहर"), 1)

    def test_pool_source_skips_benched(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "auto_bot.py"), encoding="utf-8").read()
        self.assertIn("order = [n for n in order if not benched(n, now)]", src)
        self.assertIn('BOTKING_BENCH_POOL', src)


class DoctorOptionsHidden(unittest.TestCase):
    def test_empty_chain_cache_is_fine_when_options_hidden(self):
        master = {"segments": {"OPTIONS_NEWS_FUTURES": {"option_context_cache_entries": 0}}}
        f, ok = ds.phone_findings(master, {}, {"options_hidden": True})
        self.assertFalse([x for x in f if x["key"] == "opt_ctx"])
        f, ok = ds.phone_findings(master, {}, {"options_hidden": False})
        self.assertTrue([x for x in f if x["key"] == "opt_ctx"])


if __name__ == "__main__":
    unittest.main()


class PoolSkipsNoVoteAndBenched(unittest.TestCase):
    def test_no_vote_and_benched_names_get_no_slot(self):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from unittest import mock
        from test_b318_auto_bot import make, ts
        shares = ["S%02d" % i for i in range(51)]
        t = [ts(9, 21)]
        moves = {"S05": 0.03, "S07": 0.03}
        bot, _o, _l = make(lambda: t[0])
        bot.cfg["pool"] = {"enabled": True, "extras": 8, "trade_stocks": False}
        bot.deps["universe"] = lambda: shares + ["NIFTY", "BANKNIFTY", "SENSEX"]
        bot.deps["spot"] = lambda n: 100.0 * (1 + moves.get(n, 0.0))
        base = bot.deps["signals"]

        def sig(n):
            box, scan = base(n)
            if n == "S05" and isinstance(box, dict):
                box = {k: v for k, v in box.items() if k == "T"}   # one box left, whatever BOXES a shard has set
            return box, scan
        bot.deps["signals"] = sig
        bot.set_config(True, 4, 2, [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "14:30"}])
        bot._pool_open = {n: 100.0 for n in shares}
        with mock.patch.object(ab, "BENCH", {"S07"}), mock.patch.object(ab, "BENCH_UNTIL", "2099-01-01"):
            bot.step()
        pool = bot.state["pool"]
        self.assertEqual(len(pool["extras"]), 8)
        self.assertNotIn("S07", pool["extras"])
        if ab.box_confidence(base("S05")[0])[2] >= ab.MIN_BOXES:   # only meaningful when the fake table really has 4+ boxes
            self.assertNotIn("S05", pool["extras"])
            self.assertIn("S05", pool.get("no_vote") or [])


class DoctorSignalCacheRow(unittest.TestCase):
    def test_error_report_row_is_ok_when_phone_scan_off(self):
        active = {"error_report": [{"point": "WATCHLIST_SIGNAL_CACHE", "reason": "existing signal entries only, not candle validation"}]}
        f, ok = ds.phone_findings({}, active, {"phone_scan_off": True, "server_connected": True})
        self.assertFalse(f)
        f, ok = ds.phone_findings({}, active, {"phone_scan_off": False, "server_connected": True})
        self.assertTrue(f)


class CopyReportDedup(unittest.TestCase):
    def test_copy_report_dedups_and_fetches_shadow(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        body = src.split("    async def copy_full_report():", 1)[1].split("    def reports():", 1)[0]
        self.assertIn("seen_lines", body)
        self.assertIn('desk_fetch("server_shadow")', body)

    def test_compact_watch_card(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "main.py"), encoding="utf-8").read()
        self.assertIn('prefs.get("compact_watch",True)', src)
        self.assertIn("overflow=ft.TextOverflow.ELLIPSIS", src)

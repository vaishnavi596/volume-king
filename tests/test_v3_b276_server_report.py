import gzip, json, sys, tempfile, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import server_report as sr  # noqa: E402


def lay(d, now, good=True):
    d = Path(d)
    (d / "autoupdate-status.json").write_text(json.dumps({"result": "UP_TO_DATE", "sha": "a" * 40, "applied_at": "x", "at": "y"}))
    (d / "quotes-latest.json").write_text(json.dumps({"at": int(now) - 2, "count": 54}))
    rows = {"S%d" % i: {"news_tone": "NEUTRAL"} for i in range(54)}
    (d / "boxes-latest.json").write_text(json.dumps({"at": int(now) - 5, "count": 54, "rows": rows, "missing": {"T": [], "C": ["X"], "M": []}, "oi_stats": {"ok": 1}}))
    (d / "scanner-latest.json").write_text(json.dumps({"at": int(now) - 5, "count": 54 if good else 3, "filters": list(range(17)),
                                                       "super5": [{"symbol": "SBIN", "horizon": "2h"}]}))
    (d / "chains-latest.json").write_text(json.dumps({"rows": {"S%d" % i: {} for i in range(50)}}))
    (d / "candles-latest.json.gz").write_bytes(gzip.compress(json.dumps({"bars": {"S%d" % i: [[1, 1, 1, 1, 1, 1]] for i in range(54)}}).encode()))
    (d / "daily-latest.json").write_text(json.dumps({"bars": {"S%d" % i: [] for i in range(54)}}))
    (d / "dhan-expiry-view.json").write_text(json.dumps({"expires_at": datetime_iso(now + 20 * 3600)}))


def datetime_iso(ts):
    from datetime import datetime, timezone, timedelta
    return datetime.fromtimestamp(ts, timezone(timedelta(hours=5, minutes=30))).isoformat()


class Report(unittest.TestCase):
    def test_healthy_report_and_no_secrets(self):
        # The holiday-list warning is date-driven (it starts 1 Dec 2026 on purpose); this test is about the other checks,
        # so the 2027 list is stubbed as "present" here. A separate test below pins the warning itself.
        import unittest.mock as _m
        sys.path.insert(0, str(ROOT / "src"))
        import v3_equity_session_calendar as _cal
        _p = _m.patch.object(_cal, "EQUITY_HOLIDAYS_2027", frozenset(), create=True)
        _p.start()
        self.addCleanup(_p.stop)
        now = time.time()
        with tempfile.TemporaryDirectory() as d:
            lay(d, now)
            (Path(d) / "dhan-token").write_text("SECRET-TOKEN-VALUE")
            out = sr.build(d, now, True, {"open_count": 2, "closed_count": 5, "last_eval_age_seconds": 3, "last_error": None})
        self.assertIn("सब ठीक", out["text"])
        self.assertNotIn("SECRET", json.dumps(out))
        self.assertTrue(all(c["ok"] for c in out["checks"]))

    def test_autobot_lines_do_not_crash_when_rules_exist(self):
        now = time.time()
        with tempfile.TemporaryDirectory() as root:
            base = Path(root) / "priv"; base.mkdir()
            rt = Path(root) / "botking-clone-v2-runtime"; rt.mkdir()
            lay(base, now)
            cfg = {"enabled": True, "max_day": 30, "max_open": 2, "pool": {"enabled": True},
                   "rules": [{"name": "NIFTY", "min_box": 70, "min_filter": 70, "start": "09:20", "end": "14:30", "lots": 1}]}
            (rt / "paper_state.json.auto.json").write_text(json.dumps({"cfg": cfg, "state": {"taken": [], "status": {}, "log": []}}))
            out = sr.build(str(base), now, True, {"open_count": 0, "closed_count": 0, "last_eval_age_seconds": 3, "last_error": None})
        self.assertIn("एक साथ ≤5", out["text"])
        self.assertNotIn("UnboundLocalError", out["text"])

    def test_problems_are_named(self):
        now = time.time()
        with tempfile.TemporaryDirectory() as d:
            lay(d, now, good=False)
            out = sr.build(d, now, True)
        bad = {c["name"] for c in out["checks"] if not c["ok"]}
        self.assertIn("scanner_ok", bad)
        self.assertIn("ध्यान दें", out["text"])

    def test_empty_directory_never_crashes(self):
        with tempfile.TemporaryDirectory() as d:
            out = sr.build(d, time.time(), False, None, None, None, "market")
        self.assertIn("जाँच:", out["text"])

    def test_route_and_installer(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text()
        self.assertIn('"/clone-v2/server-report"', gw)
        self.assertIn("server_report.py", (ROOT / "ops" / "install_server_away_20261127.sh").read_text())


if __name__ == "__main__":
    unittest.main()


class HolidayWarning(unittest.TestCase):
    def test_missing_2027_list_is_reported_from_december(self):
        import datetime as _dt
        sys.path.insert(0, str(ROOT / "src"))
        import v3_equity_session_calendar as _cal
        if hasattr(_cal, "EQUITY_HOLIDAYS_2027"):
            self.skipTest("2027 list added")
        ist = _dt.timezone(_dt.timedelta(hours=5, minutes=30))
        now = _dt.datetime(2026, 12, 2, 11, 0, tzinfo=ist).timestamp()
        with tempfile.TemporaryDirectory() as d:
            lay(d, now)
            out = sr.build(d, now, True, {"open_count": 0, "closed_count": 0, "last_eval_age_seconds": 3, "last_error": None})
        self.assertTrue(any(c["name"] == "holiday_calendar" and not c["ok"] for c in out["checks"]))

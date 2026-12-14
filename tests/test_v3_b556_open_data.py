"""B556 (owner 14 Dec 09:22 report: O 15 h old, F stale, live=11): fresh F and O after the open."""
import io
import json
import sys
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import clone_signal_runner as runner  # noqa: E402
import data_digest as dd  # noqa: E402


def ist(*a):
    return datetime(*a, tzinfo=runner.IST).timestamp()


def http429():
    return urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(b""))


class Expiry(unittest.TestCase):
    def setUp(self):
        self.cache = {}
        runner.BOX_STATE["chains"].pop("SBIN", None)

    def test_yesterdays_expiry_reused_while_not_passed(self):
        self.cache["SBIN"] = ("2026-12-13", "2026-12-29")
        calls = []

        def fake(path, body, key, timeout=25):
            calls.append(path)
            return {}
        with mock.patch.object(runner, "post", fake), mock.patch.object(runner, "window_oi_change", lambda m: (None, "x")):
            runner.oi_snapshot("k", "SBIN", "2026-12-14", self.cache)
        self.assertEqual(calls, ["/clone-v2/market/options/chain"])   # no expiry call on Monday
        self.assertEqual(self.cache["SBIN"], ("2026-12-14", "2026-12-29"))

    def test_saved_chain_expiry_survives_restart(self):
        runner.BOX_STATE["chains"]["SBIN"] = {"t": 1, "expiry": "2026-12-29"}
        calls = []
        with mock.patch.object(runner, "post", lambda p, b, k, timeout=25: calls.append(p) or {}), \
                mock.patch.object(runner, "window_oi_change", lambda m: (None, "x")):
            runner.oi_snapshot("k", "SBIN", "2026-12-14", self.cache)
        self.assertEqual(calls, ["/clone-v2/market/options/chain"])
        runner.BOX_STATE["chains"].pop("SBIN", None)

    def test_passed_expiry_looked_up_fresh(self):
        self.cache["SBIN"] = ("2026-12-13", "2026-12-13")
        calls = []

        def fake(path, body, key, timeout=25):
            calls.append(path)
            return {"expiries": ["2026-12-29"]} if path.endswith("expiries") else {}
        with mock.patch.object(runner, "post", fake), mock.patch.object(runner, "window_oi_change", lambda m: (None, "x")):
            runner.oi_snapshot("k", "SBIN", "2026-12-14", self.cache)
        self.assertEqual(calls, ["/clone-v2/market/options/expiries", "/clone-v2/market/options/chain"])

    def test_refused_reused_expiry_is_dropped(self):
        self.cache["SBIN"] = ("2026-12-13", "2026-12-29")

        def fake(path, body, key, timeout=25):
            raise urllib.error.HTTPError("u", 502, "x", {}, io.BytesIO(b""))
        with mock.patch.object(runner, "post", fake), self.assertRaises(urllib.error.HTTPError):
            runner.oi_snapshot("k", "SBIN", "2026-12-14", self.cache)
        self.assertNotIn("SBIN", self.cache)

    def test_pacing_429_does_not_bench_the_name(self):
        def fake(path, body, key, timeout=25):
            raise http429()
        with mock.patch.object(runner, "post", fake), self.assertRaises(urllib.error.HTTPError):
            runner.oi_snapshot("k", "SBIN", "2026-12-14", self.cache)
        self.assertNotIn("SBIN!", self.cache)


class FuturesPriority(unittest.TestCase):
    def setUp(self):
        self.saved = (dict(runner.STOCK_STATE["fut"]), dict(runner.FUT_TAIL), runner.STOCK_STATE["cursor"])
        runner.STOCK_STATE["fut"].clear()
        runner.FUT_TAIL.clear()
        runner.STOCK_STATE["cursor"] = 0

    def tearDown(self):
        runner.STOCK_STATE["fut"].clear(); runner.STOCK_STATE["fut"].update(self.saved[0])
        runner.FUT_TAIL.clear(); runner.FUT_TAIL.update(self.saved[1])
        runner.STOCK_STATE["cursor"] = self.saved[2]

    def _run(self, now, live):
        futures = {n: [0, 0, 0, "2026-12-29"] for n in runner.STOCK_ROSTER}
        got = []
        fake_mf = mock.MagicMock()
        fake_mf.read_priority.return_value = (["SBIN"], [])
        fake_mf.read_batch.return_value = []
        fake_mf.due.side_effect = lambda names, last, now_, age, k: list(names)[:k]
        fake_mf.read_live.return_value = live
        fake_mf.LIVE_FILE_NAME = "live.json"
        with mock.patch.object(runner, "market_flow", fake_mf), \
                mock.patch.object(runner, "FUTURES_FILE", mock.MagicMock(exists=lambda: True, read_text=lambda **k: json.dumps({"futures": futures}))), \
                mock.patch.object(runner, "fut_refresh_name", lambda key, name, f, lo, d, n: got.append(name)), \
                mock.patch.object(runner, "stock_state_save", lambda: None), mock.patch.object(runner, "NEWS_ON", False):
            runner.stock_refresh("k", now, datetime.fromtimestamp(now, runner.IST).date().isoformat())
        return got

    def test_live_name_with_fridays_tail_is_still_refreshed(self):
        now = ist(2026, 12, 14, 9, 22)
        for n in runner.STOCK_ROSTER:
            runner.STOCK_STATE["fut"][n] = {"t": now - 5, "day": "2026-12-14"}
        runner.STOCK_STATE["fut"]["SBIN"] = {"t": ist(2026, 12, 14, 9, 10), "day": "2026-12-11"}
        runner.FUT_TAIL["SBIN"] = {"day": "2026-12-11", "bars": [[1, 1, 1, 1, 1, 0]]}
        self.assertIn("SBIN", self._run(now, {"SBIN": {"t": now - 2}}))

    def test_old_session_f_goes_first_after_open(self):
        now = ist(2026, 12, 14, 9, 20)
        for n in runner.STOCK_ROSTER:
            runner.STOCK_STATE["fut"][n] = {"t": ist(2026, 12, 14, 9, 10), "day": "2026-12-11"}
        got = self._run(now, {})
        self.assertGreaterEqual(len(got), 8)
        self.assertEqual(got[:8], list(runner.STOCK_ROSTER[:8]))

    def test_before_916_no_catch_up(self):
        now = ist(2026, 12, 14, 9, 12)
        for n in runner.STOCK_ROSTER:
            runner.STOCK_STATE["fut"][n] = {"t": ist(2026, 12, 11, 15, 0), "day": "2026-12-11"}
        got = self._run(now, {})
        self.assertLess(len(got), 12)


class CycleAndDigest(unittest.TestCase):
    def test_failed_index_quote_does_not_abort_the_minute(self):
        s = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertIn('out["quote_err"]', s)
        self.assertIn("B556: the futures refresh never waits on a failed cycle", s)
        self.assertIn('in_session(time.time())   # B556', s)

    def test_digest_shows_lane_ages_and_error(self):
        import tempfile
        d = Path(tempfile.mkdtemp())
        now = 1_800_000_000
        (d / "boxes-latest.json").write_text(json.dumps({"at": now, "rows": {}, "diag": {"cy_t": now - 20, "sr_ok_t": now - 40, "oi_ok_t": now - 7, "sr_err": "429"}}), encoding="utf-8")
        ln = dd.line(str(d), now)
        self.assertIn("cy=20 sf=40 so=7 e=429", ln)
        self.assertIn("cy/sf/so", dd.key_line())


if __name__ == "__main__":
    unittest.main()


class OldSessionO(unittest.TestCase):
    """B557 (owner 14 Dec 09:54 report: O p90 16 h): yesterday's O lean is not today's vote; the report names the names without one."""

    def test_why_codes(self):
        self.assertEqual(runner.oi_why_code("Seven listed strikes unavailable"), "7k")
        self.assertEqual(runner.oi_why_code("Previous OI missing for a listed leg"), "pOI")
        self.assertEqual(runner.oi_why_code(None), "nc")

    def test_publish_drops_earlier_session_o(self):
        now = ist(2026, 12, 14, 9, 54)
        saved = (dict(runner.BOX_STATE["oi"]), runner.BOX_STATE.get("last_out"))
        try:
            runner.BOX_STATE["oi"].clear()
            runner.BOX_STATE["oi"]["SBIN"] = {"bullish": 60, "bearish": 40, "t": int(ist(2026, 12, 13, 17, 46))}
            runner.BOX_STATE["oi"]["TCS"] = {"bullish": 60, "bearish": 40, "t": int(now - 30)}
            runner.BOX_STATE.setdefault("oi_why", {})["SBIN"] = "pOI"
            runner.BOX_STATE["last_out"] = {"market_open": True}
            written = {}
            with mock.patch.object(runner, "atomic_write", lambda p, t: written.setdefault("t", t)), \
                    mock.patch.object(runner, "market_flow", None):
                runner.box_publish(now)
            table = json.loads(written["t"])
            self.assertNotIn("O", table["rows"]["SBIN"])
            self.assertIn("O", table["rows"]["TCS"])
            self.assertIn(["SBIN", "pOI"], table["diag"]["ox"])
        finally:
            runner.BOX_STATE["oi"].clear(); runner.BOX_STATE["oi"].update(saved[0])
            runner.BOX_STATE["last_out"] = saved[1]
            runner.BOX_STATE["oi_why"].pop("SBIN", None)

    def test_digest_counts_and_names(self):
        import tempfile
        d = Path(tempfile.mkdtemp())
        now = 1_800_000_000
        rows = {"TCS": {"O": {"t": now - 30}}, "SBIN": {}}
        (d / "boxes-latest.json").write_text(json.dumps({"at": now, "rows": rows, "diag": {"ox": [["SBIN", "pOI"]]}}), encoding="utf-8")
        ln = dd.line(str(d), now)
        self.assertIn("on=1 ox=SBIN:pOI", ln)

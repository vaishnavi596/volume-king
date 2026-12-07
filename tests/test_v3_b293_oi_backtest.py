"""B293: OI-at-9:20 backtest maths (both sides), report text, daily runner, safety (read-only endpoint, no orders)."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
import oi_backtest as ob  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ts(day, h, m):
    return int(datetime(2026, 11, day, h, m, tzinfo=IST).timestamp())


STRIKE_OF = {"ATM-3": 24850, "ATM-2": 24900, "ATM-1": 24950, "ATM": 25000, "ATM+1": 25050, "ATM+2": 25100, "ATM+3": 25150}
# day -> (spot 9:15, spot 9:20, spot close, oi_920_ce, oi_920_pe, oi_close)
PLAN = {23: (25000, 25000, 25000, 1000, 1000, 1000),
        24: (25000, 25000, 25100, 1100, 1300, 1200),     # CE +10%/+... PE up more  -> CE reads bearish, PE bullish
        25: (25100, 25100, 25050, 1300, 1100, 1300),     # CE up (bearish), PE down (bearish) -> both bearish, day down
        26: (25050, 25050, 25200, 1200, 1500, 1300)}


def fake_post(endpoint, payload):
    assert endpoint == "/charts/rollingoption"
    assert payload["exchangeSegment"] == "NSE_FNO" and payload["instrument"] == "OPTIDX"
    key = "ce" if payload["drvOptionType"] == "CALL" else "pe"
    strike = STRIKE_OF[payload["strike"]]
    t, oi, spot, st = [], [], [], []
    for day, (s15, s20, sc, ce920, pe920, oic) in PLAN.items():
        o920 = ce920 if key == "ce" else pe920
        for (h, m, sp, o) in ((9, 15, s15, o920), (9, 20, s20, o920), (15, 29, sc, oic)):
            t.append(ts(day, h, m)); oi.append(o); spot.append(sp); st.append(strike)
    return {"data": {key: {"timestamp": t, "oi": oi, "spot": spot, "strike": st}}}


class Maths(unittest.TestCase):
    def test_run_and_judge(self):
        res = ob.run(fake_post, now=ts(27, 18, 0), sleep=lambda s: None)
        u = res["underlyings"][0]
        self.assertTrue(u["ok"])
        rows = {r["date"][8:]: r for r in u["table"]}
        # day 24: CE 9:20 OI 1100 vs prev close 1000 (+10%), PE 1300 vs 1000 (+30%)
        self.assertAlmostEqual(rows["24"]["ce"]["pct"], 10.0)
        self.assertAlmostEqual(rows["24"]["pe"]["pct"], 30.0)
        self.assertEqual((rows["24"]["ce_dir"], rows["24"]["pe_dir"], rows["24"]["both"]), (-1, 1, None))
        self.assertEqual(rows["24"]["day_move"], 1)                      # 25000 -> 25100
        # day 25: CE 1300 vs 1200 (+8.3% bearish), PE 1100 vs 1200 (-8.3% bearish) -> both bearish; day fell
        self.assertEqual((rows["25"]["ce_dir"], rows["25"]["pe_dir"], rows["25"]["both"]), (-1, -1, -1))
        self.assertEqual(rows["25"]["day_move"], -1)
        # next day of 25 (close 25050 -> 25200) is up
        self.assertEqual(rows["25"]["next_move"], 1)
        st = u["stats"]
        self.assertEqual(st["both_day"], [2, 2])                          # day 25 (both bearish, day fell) and day 26 (both bullish, day rose) -> 2 hits
        self.assertEqual(st["both_next"], [0, 1])                         # but the next day went up -> miss
        self.assertEqual(st["pe_day"][1], 3)                              # days 24, 25, 26 have a put reading
        self.assertFalse(rows["23"]["ce"])                                # first day has no previous close -> no reading

    def test_render_has_both_sides_and_note(self):
        res = ob.run(fake_post, now=ts(27, 18, 0), sleep=lambda s: None)
        text = "\n".join(ob.render(res))
        self.assertIn("कॉल ΔOI", text)
        self.assertIn("पुट ΔOI", text)
        self.assertIn("अगला दिन", text)
        self.assertIn("सबूत नहीं", text)

    def test_api_refusal_is_reported_not_invented(self):
        def bad(endpoint, payload):
            return {"status": "failure", "data": {"805": "Too many requests"}}
        res = ob.run(bad, now=ts(27, 18, 0), sleep=lambda s: None)
        self.assertTrue(all(not u["ok"] for u in res["underlyings"]))
        self.assertIn("डेटा नहीं", "\n".join(ob.render(res)))

    def test_missing_oi_field_named(self):
        def noi(endpoint, payload):
            r = fake_post(endpoint, payload)
            for leg in r["data"].values():
                leg.pop("oi")
            return r
        res = ob.run(noi, now=ts(27, 18, 0), sleep=lambda s: None)
        self.assertIn("OI नहीं आया", res["underlyings"][0]["reason"])


class Runner(unittest.TestCase):
    def test_once_a_day_and_files(self):
        d = tempfile.mkdtemp()
        pj, pt = os.path.join(d, "oi.json"), os.path.join(d, "oi.txt")

        class Feed:
            _post = staticmethod(fake_post)
        orig = ob.run
        ob.run = lambda post, now=None, **k: orig(post, now, sleep=lambda s: None)
        try:
            lines = ob.maybe_run(pj, pt, lambda: Feed(), now=ts(27, 18, 0))
            self.assertTrue(lines)
            self.assertTrue(os.path.exists(pj) and os.path.exists(pt))
            self.assertIsNone(ob.maybe_run(pj, pt, lambda: Feed(), now=ts(27, 18, 0) + 3600))     # not again within 20 h
            self.assertIn("OI परीक्षण", open(pt, encoding="utf-8").read())
            json.loads(open(pj, encoding="utf-8").read())
        finally:
            ob.run = orig

    def test_factory_failure_is_written_as_reason(self):
        d = tempfile.mkdtemp()
        pj, pt = os.path.join(d, "oi.json"), os.path.join(d, "oi.txt")

        def boom():
            raise RuntimeError("no token")
        lines = ob.maybe_run(pj, pt, boom, now=ts(27, 18, 0))
        self.assertIn("RuntimeError", lines[0])


class Safety(unittest.TestCase):
    def rd(self, *p):
        with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
            return fh.read()

    def test_read_only_wiring(self):
        feed = self.rd("backend", "dhan_feed.py")
        self.assertIn('"/charts/rollingoption"', feed)
        src = self.rd("backend", "oi_backtest.py")
        for word in ("place_order", "LIVE_ORDERS", "orders/"):
            self.assertNotIn(word, src)
        g = self.rd("backend", "clone_v2_gateway.py")
        self.assertIn("oi_backtest_loop", g)
        self.assertNotIn('name="oi-backtest"', g)   # B422: switched off - every run answered "token expired or data access not entitled"
        inst = self.rd("ops", "install_server_away_20261127.sh")
        self.assertIn("oi_backtest.py oi_lock.py history_bank.py; do", inst)
        self.assertNotIn("oi-backtest.txt", self.rd("backend", "server_report.py"))


if __name__ == "__main__":
    unittest.main()


class Window25(unittest.TestCase):
    def test_one_day_per_call_weekdays_only_and_string_params(self):
        """B309: Dhan docs: one day per call. Every call spans exactly 1 day, no weekend start, ids and expiry code are strings."""
        import datetime as d
        calls, payloads = [], []

        def post(path, payload):
            a = d.date.fromisoformat(payload["fromDate"]); b = d.date.fromisoformat(payload["toDate"])
            calls.append((b - a).days)
            payloads.append(payload)
            if (b - a).days > 1:
                raise RuntimeError("range too big")
            return {"data": {"ce": {"timestamp": [1795405500], "oi": [1], "spot": [1.0], "strike": [1.0], "open": [1], "close": [1], "volume": [1]},
                             "pe": {"timestamp": [1795405500], "oi": [1], "spot": [1.0], "strike": [1.0], "open": [1], "close": [1], "volume": [1]}}}
        ob.run(post, now=1795500000, sleep=lambda s: None)
        self.assertTrue(calls and set(calls) == {1})
        self.assertTrue(all(d.date.fromisoformat(p["fromDate"]).weekday() < 5 for p in payloads))
        self.assertTrue(all(type(p["securityId"]) is str and p["expiryCode"] == "1" for p in payloads))
        self.assertEqual(ob.WINDOWS, (1,))

    def test_merge(self):
        self.assertEqual(ob.merge_legs({"oi": [1]}, {"oi": [2]})["oi"], [1, 2])
        self.assertEqual(ob.merge_legs(None, {"oi": [2]}), {"oi": [2]})


class WindowStudyB328(unittest.TestCase):
    """B328: 10/20/30-minute OI-change window study on the same 1-minute series."""

    def _per(self):
        # one day, minute rows 9:15..15:00; put OI grows 1%/min on 3 strikes, call OI flat; spot rises 1 point/min
        per = {"ce": {}, "pe": {}}
        for k, lab in enumerate(("ATM-1", "ATM", "ATM+1")):
            rows_ce, rows_pe = [], []
            for m in range(9 * 60 + 15, 15 * 60 + 1):
                rows_ce.append((m, 1000.0, 25000.0 + (m - 555), 24950 + 50 * k))
                rows_pe.append((m, 1000.0 * (1.01 ** (m - 555)), 25000.0 + (m - 555), 24950 + 50 * k))
            per["ce"][lab] = {"2026-11-24": rows_ce}
            per["pe"][lab] = {"2026-11-24": rows_pe}
        return per

    def test_put_build_up_before_rising_spot_is_counted_right(self):
        st = ob.intraday(self._per())
        self.assertEqual(st["base"]["10"][0], st["base"]["10"][1])           # spot only rose -> base 100% up
        c = st["counts"]["pe|10|10"]
        self.assertEqual((c[1], c[3]), (c[0], 0))                              # always said up, always right, never said down
        self.assertNotIn("ce|10|10", st["counts"])                             # call OI flat -> no reading
        e = ob.intraday_edges(st)[("pe", 10, 10)]
        self.assertEqual(e[0], 100)
        self.assertEqual(e[1], 0)                                              # right every time, but base rate was 100% too -> no edge
        for w in (10, 20, 30):
            for h in (10, 20, 30):
                self.assertIn("pe|%d|%d" % (w, h), st["counts"])

    def test_needs_three_strikes_and_never_crashes_on_empty(self):
        self.assertEqual(ob.intraday({"ce": {}, "pe": {}}), {"base": {"10": [0, 0], "20": [0, 0], "30": [0, 0]}, "counts": {}})
        per = self._per()
        for side in per:
            for lab in ("ATM", "ATM+1"):
                per[side].pop(lab)
        self.assertEqual(ob.intraday(per)["counts"], {})

    def test_lines_and_runner_file(self):
        res = ob.run(fake_post, now=ts(27, 18, 0), sleep=lambda s: None)
        self.assertTrue(res["underlyings"][0].get("intraday") is not None)
        lines = ob.intraday_lines({"ok": True, "at": "x", "underlyings": [{"name": "NIFTY", "ok": True, "intraday": ob.intraday(self._per())}]})
        txt = "\n".join(lines)
        self.assertIn("NIFTY", txt)
        self.assertIn("आधार", txt)
        d = tempfile.mkdtemp()
        pj, pt, pw = (os.path.join(d, n) for n in ("a.json", "a.txt", "w.txt"))

        class Feed:
            _post = staticmethod(fake_post)
        orig = ob.run
        ob.run = lambda post, now=None, **k: orig(post, now, sleep=lambda s: None)
        try:
            ob.maybe_run(pj, pt, lambda: Feed(), now=ts(27, 18, 0), path_window=pw)
            self.assertTrue(os.path.exists(pw))
        finally:
            ob.run = orig

    def test_report_and_gateway_wiring(self):
        gw = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        self.assertIn('path_window=os.path.join(base, "oi-window.txt")', gw)
        rep = open(os.path.join(ROOT, "backend", "server_report.py"), encoding="utf-8").read()
        self.assertNotIn("oi-window.txt", rep)   # B422: the OI test is switched off, its report lines removed

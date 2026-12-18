"""B603 (owner 17 Dec): one pipe to Dhan, 3 data tiers, WS unsubscribe, report lines, shadow C1-C6, preference backoff."""
import asyncio
import json
import os
import re
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")

import dhan_feed as df
import dhan_ws
import market_flow as mf
import auto_bot as ab
import server_report as sr
from preference_store import PreferenceWriter


class FakeWS:
    def __init__(self):
        self.sent = []

    def send(self, payload):
        self.sent.append(json.loads(payload))


class WsUnsubscribe(unittest.TestCase):
    def test_left_window_dropped_after_hold(self):
        f = dhan_ws.LiveFeed(lambda: ("c", "t"), lambda: [])
        f.ws = FakeWS()
        f._subscribe([("NSE_FNO", "1"), ("NSE_FNO", "2"), ("IDX_I", "13")])
        f.store[("NSE_FNO", "2")] = {"ltp": 5, "t": 0}
        self.assertEqual(f._prune([("NSE_FNO", "1"), ("IDX_I", "13")], 1000), [])   # first seen unwanted: hold starts
        self.assertEqual(f._prune([("NSE_FNO", "1"), ("IDX_I", "13")], 1000 + dhan_ws.UNSUB_HOLD_S - 1), [])
        self.assertEqual(f._prune([("NSE_FNO", "1"), ("IDX_I", "13")], 1000 + dhan_ws.UNSUB_HOLD_S), [("NSE_FNO", "2")])
        self.assertNotIn(("NSE_FNO", "2"), f.subs)
        self.assertNotIn(("NSE_FNO", "2"), f.store)
        self.assertEqual(f.ws.sent[-1]["RequestCode"], dhan_ws.REQ_FULL + 1)
        self.assertEqual(f.st["unsubs"], 1)

    def test_back_in_window_resets_hold(self):
        f = dhan_ws.LiveFeed(lambda: ("c", "t"), lambda: [])
        f.ws = FakeWS()
        f._subscribe([("NSE_FNO", "1"), ("NSE_FNO", "2")])
        f._prune([("NSE_FNO", "1")], 0)
        f._prune([("NSE_FNO", "1"), ("NSE_FNO", "2")], 200)   # came back
        self.assertEqual(f._prune([("NSE_FNO", "1")], 400), [])
        self.assertIn("if _w:", (ROOT / "backend" / "dhan_ws.py").read_text(encoding="utf-8"))


class OnePipe(unittest.TestCase):
    def test_phone_blocked_in_market_hours_only(self):
        f = df.DhanFeed.__new__(df.DhanFeed)
        tok = df.set_job("phone")
        try:
            orig = df.market_hours_ist
            df.market_hours_ist = lambda now=None: True
            with self.assertRaises(df.DhanPhoneBlocked):
                f._post("/marketfeed/ltp", {})
            df.market_hours_ist = lambda now=None: False
            with self.assertRaises(Exception) as cm:
                f._post("/nope", {})
            self.assertNotIsInstance(cm.exception, df.DhanPhoneBlocked)
        finally:
            df.market_hours_ist = orig
            df.reset_job(tok)

    def test_market_hours(self):
        # 2026-12-17 is a Thursday; 10:00 IST = 04:30 UTC
        t = 1797481800  # 2026-12-17 04:30 UTC
        self.assertTrue(df.market_hours_ist(t))
        self.assertFalse(df.market_hours_ist(t - 4 * 3600))

    def test_job_split_count(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["BOTKING_DHAN_COUNT_FILE"] = os.path.join(d, "c.json")
            try:
                df._COUNT.update(day="", n={}, e={})
                tok = df.set_job("runner")
                df.count("ch")
                df.reset_job(tok)
                df.count("q")
                self.assertEqual(df._COUNT["n"].get("ch@runner"), 1)
                self.assertEqual(df._COUNT["n"].get("q@srv"), 1)
            finally:
                os.environ.pop("BOTKING_DHAN_COUNT_FILE", None)

    def test_only_dhan_feed_calls_market_endpoints(self):
        """No new back door: market-data endpoints appear only in dhan_feed (the gateway only calls /profile for the token)."""
        pat = re.compile(r"api\.dhan\.co/v2/(marketfeed|charts|optionchain)")
        for p in list((ROOT / "backend").glob("*.py")) + list((ROOT / "src").glob("*.py")):
            if p.name in ("dhan_feed.py", "audit-dhan-oauth-readonly.py"):
                continue
            self.assertIsNone(pat.search(p.read_text(encoding="utf-8", errors="replace")), p.name)
        self.assertNotIn("api.dhan.co/v2/marketfeed", (ROOT / "src" / "main.py").read_text(encoding="utf-8"))

    def test_gateway_wiring(self):
        for s in ('_djob.set_job("runner" if (request.headers.get("x-botking-lane", "") == "server") else "phone")',
                  'quote_mode.v = "plan"', 'quote_mode.v = "bot"', 'if mode == "plan":', 'raise HTTPException(503, "भाव बैंक में नहीं',
                  "bank_want[(str(seg), str(sid))] = time.time() + 600", "out += list(bank_want)", "result = feed.batch_ltp([(seg, sid)])",
                  'reader = getattr(feed, "batch_quote", None)   # B603', "def bank_gate(now):", '_g = bank_gate(time.time())',
                  "poll_rest_last[0] = time.monotonic()", '"entry-px.jsonl"'):
            self.assertIn(s, GW)
        qo = GW[GW.index("    def quote_one(seg, sid):"):GW.index("    class PaperPreviewOption(BaseModel):")]
        self.assertNotIn("urgent_quote", qo)   # no cooldown bypass for plans or entries
        poll = GW[GW.index("    def paper_poll_once():"):GW.index("    def paper_poll_loop():")]
        self.assertNotIn("urgent_quote", poll)
        runner = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertEqual(runner.count('"X-BotKing-Lane": "server"'), 2)


class Tiers(unittest.TestCase):
    def test_index_wide_window(self):
        ks = [float(x) for x in range(100, 140)]
        w = mf.atm_window_pairs(ks, 120.2, lambda k, s: {"seg": "F", "sid": int(k) * (1 if s == "CE" else -1)}, half=10)
        self.assertEqual(w[0], 120.0)
        self.assertEqual(len(w[1]), 21)
        self.assertEqual(len(mf.atm_window_pairs(ks, 120.2, lambda k, s: {"seg": "F", "sid": 1})[1]), 7)   # O lean keeps 7

    def test_tier2_names(self):
        import clone_signal_runner as cr
        names = ["NIFTY", "BANKNIFTY", "SENSEX"] + ["S%d" % i for i in range(20)]
        t2 = cr.tier2_names(["S5"], ["S%d" % i for i in range(12)], names)
        self.assertEqual(t2[:4], ["NIFTY", "BANKNIFTY", "SENSEX", "S5"])
        self.assertEqual(len(t2), 11)
        self.assertEqual(cr.OI_CALL_GAP_S, 4.0)
        self.assertEqual(df.DhanFeed.OPTION_CHAIN_INTERVAL_SECONDS, 3.5)

    def test_chain_stall_note(self):
        import clone_signal_runner as cr
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "cs.jsonl")
            orig = cr.in_session
            cr.in_session = lambda now: True
            try:
                cr.BOX_STATE.pop("chain_stall", None)
                cr.chain_stall_note(1000, True, path=p)
                cr.chain_stall_note(1050, path=p)
                self.assertFalse(os.path.exists(p))
                cr.chain_stall_note(1000 + cr.OI_STALL_S, path=p)
                cr.chain_stall_note(1500, True, path=p)
            finally:
                cr.in_session = orig
            rows = [json.loads(x) for x in open(p)]
            self.assertTrue(rows[0]["start"])
            self.assertEqual(rows[1]["s"], 500)

    def test_tick_bar_compare_on_b564_rows(self):
        rows = [[60, 100, 102, 99, 99, 0.0], [120, 101, 101, 101, 101, 0.0]]
        n, ok, gap = mf.tick_bar_compare(rows, [[60, 0, 0, 0, 99, 0], [120, 0, 0, 0, 101.5, 0]])
        self.assertEqual((n, ok), (2, 1))
        self.assertFalse(hasattr(mf, "TickBars") and mf.TickBars.__doc__.startswith("B603"))   # the B564 class stays the only one


class Shadow(unittest.TestCase):
    def j(self, **kw):
        base = {"name": "A", "side": "CE", "t": 1000, "entry": 100.0, "stop": 90.0, "target": 120.0, "exit": {"pnl": -100, "reason": "STOP_LOSS", "t": 1200},
                "da": {"F": 10, "O": 20}, "bx": {"T": 1, "C": 1, "M": 1, "F": 1, "O": 1}, "mc": {"pos": 0.9, "day": 0.5}}
        base.update(kw)
        return base

    def test_flags(self):
        f = ab.shadow_flags(self.j(da={"F": 90}, mc={"pos": 0.5, "day": -0.5}, bx={"T": 1, "C": -1, "M": 1, "F": 1, "O": 1}, target=105.0))
        self.assertEqual([f[c] for c in ("C1", "C2", "C3", "C4", "C5", "C6")], [True, False, True, True, True, True])
        f = ab.shadow_flags(self.j())
        self.assertFalse(any(f.values()))
        self.assertTrue(ab.shadow_flags(self.j(t=1300), prev=self.j())["C2"])
        self.assertIsNone(ab.shadow_flags(self.j(mc={}, bx={}))["C4"])

    def test_lines(self):
        js = [self.j(), self.j(name="B", t=2000, da={"O": 120}, exit={"pnl": 300, "reason": "TARGET", "t": 2100})]
        out = ab.loss_c_lines(js)
        self.assertTrue(out[0].startswith("L|हार n1 -100"))
        self.assertIn("SH|नेट +200|C1 रोकता n1 +300→नेट -100", out[1])
        self.assertEqual(ab.loss_c_lines([]), [])
        self.assertIn("out.extend(loss_c_lines(js))", (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8"))


class ReportLines(unittest.TestCase):
    def test_lines_from_files(self):
        now = time.time()
        with tempfile.TemporaryDirectory() as d:
            b = Path(d)
            (b / "ws-status.json").write_text(json.dumps({"at": now, "connected": True, "subs": 300, "connects": 2, "unsubs": 4,
                                                           "opt": {"connected": True, "subs": 800, "connects": 1},
                                                           "bank": {"hit": 50, "miss_plan": 3, "rest": 1, "gate": 2, "gate_why": "ws-down", "win": 54, "wide": 4},
                                                           "t1": {"X": 1}, "lo": {"ok": 50, "names": 54, "pcr": {"NIFTY": 0.91}, "pcr_at": now}}))
            (b / "chains-latest.json").write_text(json.dumps({"rows": {"NIFTY": {"t": now - 30}, "TCS": {"t": now - 600}}}))
            (b / "chain-stalls.jsonl").write_text(json.dumps({"t": now, "end": 1, "from": now - 1080, "s": 1080}) + "\n")
            (b / "entry-px.jsonl").write_text(json.dumps({"t": now, "n": "NIFTY", "k": 1, "s": "CE", "age": 4, "src": "bank", "tier": "t2"}) + "\n")
            lines = sr._b603_lines(b, now)
            ws = next(l for l in lines if l.startswith("WS|"))
            self.assertIn("subs300", ws)
            self.assertIn("hटा4", ws)
            self.assertIn("रोक2(ws-down)", ws)
            self.assertIn("T3 liveO 50/54", next(l for l in lines if l.startswith("TR|")))
            self.assertIn(" 18m", next(l for l in lines if l.startswith("CS|n1")))
            self.assertIn("NIFTY 4s t2", next(l for l in lines if l.startswith("EP|n1")))
            self.assertIn("PC|NIFT 0.91", "\n".join(lines))
        src = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn("out.extend(_b603_lines(base, now))", src)
        self.assertIn('"|⚠gw>%d" % RAM_WARN_MB', src)


class DoctorLight(unittest.TestCase):
    def test_wiring(self):
        self.assertIn('_light = kind == "checks"', GW)
        self.assertIn('BOTKING_REPORT_REUSE_S", "600"', GW)
        src = (ROOT / "src" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertIn('_pr={"kind":kind} if kind=="checks" else {"kind":kind,"fresh":1}', src)
        self.assertIn('desk_fetch("server_report","checks")', (ROOT / "src" / "main.py").read_text(encoding="utf-8"))


class PrefBackoff(unittest.TestCase):
    def test_timeout_retries_and_logs_once(self):
        async def run(path):
            calls, errors = [], []

            class Storage:
                async def set_async(self, key, value):
                    calls.append(value["v"])
                    if len(calls) < 3:
                        raise TimeoutError("slow bridge")
                    return True

            class Page:
                client_storage = Storage()

                def run_task(self, fn, *a):
                    return asyncio.create_task(fn(*a))
            w = PreferenceWriter(Page(), path, on_error=errors.append)
            w.BACKOFF_S = 0.01
            w.DEBOUNCE_S = 0.0
            w.save({"v": 1})
            await asyncio.sleep(0.2)
            self.assertEqual(calls, [1, 1, 1])   # retried the same values until it went
            self.assertEqual(len(errors), 1)     # one log line, not one per try
            self.assertEqual(w.status, "Preferences saved")
        with tempfile.TemporaryDirectory() as d:
            asyncio.run(run(Path(d) / "p.json"))


if __name__ == "__main__":
    unittest.main()

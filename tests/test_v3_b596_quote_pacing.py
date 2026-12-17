"""B596 (owner 16 Dec "सब बनाओ"): Dhan quote 429s - wider quote gap with one clock, merged calls, quieter WS rule, slower urgent retry, chain memo."""
import json, re, time, unittest, tempfile, subprocess
from pathlib import Path
from unittest import mock
from backend import dhan_feed as df

ROOT = Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")


class _Resp:
    def __init__(self, body): self.b = body
    def read(self, n=-1): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False


class FeedPacing(unittest.TestCase):
    def tearDown(self):
        df.DhanFeed._retry_after = 0.0
        df.DhanFeed._quote_next_allowed = 0.0

    def test_constants(self):
        self.assertEqual(df.DhanFeed.QUOTE_MIN_INTERVAL_SECONDS, 1.25)
        self.assertEqual(df.DhanFeed.OPTION_CHAIN_INTERVAL_SECONDS, 3.5)   # B603
        self.assertEqual(df.DhanFeed.URGENT_RETRY_SECONDS, 2.0)

    def test_next_call_waits_past_the_answer(self):
        ok = json.dumps({"status": "success", "data": {"NSE_EQ": {"1": {"last_price": 5.0}}}}).encode()
        f = df.DhanFeed("c", "t", opener=lambda req, timeout=0: _Resp(ok))
        df.DhanFeed._quote_next_allowed = 0.0
        f.batch_quote([("NSE_EQ", 1)])
        self.assertGreaterEqual(df.DhanFeed._quote_next_allowed - time.monotonic(), 1.0)

    def test_urgent_retry_waits_two_seconds(self):
        calls = []
        f = df.DhanFeed("c", "t", opener=lambda req, timeout=0: _Resp(b"{}"))
        def bq(inst):
            calls.append(1)
            if len(calls) == 1:
                raise df.DhanRateLimitError("x")
            return {"ok": 1}
        with mock.patch.object(f, "batch_quote", side_effect=bq), mock.patch.object(df.time, "sleep") as sl:
            self.assertEqual(f.urgent_quote([("NSE_EQ", 1)]), {"ok": 1})
        sl.assert_called_with(2.0)


class GatewayWiring(unittest.TestCase):
    def test_one_clock(self):
        self.assertIn('QUOTE_GAP = float(os.environ.get("BOTKING_QUOTE_GAP_S", "1.25"))', GW)
        self.assertNotRegex(GW, r"=\s*1\.05\s*-")
        self.assertGreaterEqual(GW.count("QUOTE_GAP - (time.monotonic() - last_request[0])"), 3)

    def test_merge_and_ws_rules(self):
        for s in ('merge_hook["fn"], merge_hook["take"] = merge_wants, merge_take', "def ws_px_live(", "def fut_rest_wants(",
                  'dhan_count("qmq")', 'dhan_count("qpp")', 'dhan_count("qpf")', 'dhan_count("qho" if mode != "bot" else "qbe")', "merge_off[0] = time.monotonic() + 600",
                  "prices = dict(_pre)", 'BOTKING_WS_OPT_QUIET_S'):
            self.assertIn(s, GW)

    def test_chain_memo(self):
        for s in ("def chain_memo_get(", 'chain_memo_put(("ch", body.symbol', 'chain_memo_put(("exp", body.symbol', "len(chain_memo) > 300"):
            self.assertIn(s, GW)

    def test_installer_accepts_new_feed(self):
        sh = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        feed = (ROOT / "backend" / "dhan_feed.py").read_text(encoding="utf-8")
        for pat in re.findall(r"grep -q '(QUOTE_MIN[^']+|OPTION_CHAIN[^']+)'", sh):
            self.assertIn(pat, feed)
        self.assertEqual(len(re.findall(r"grep -q '(QUOTE_MIN[^']+|OPTION_CHAIN[^']+)'", sh)), 2)


class ReportLine(unittest.TestCase):
    def test_dh_who(self):
        from backend import server_report as sr
        with tempfile.TemporaryDirectory() as d:
            now = time.time()
            day = time.strftime("%Y-%m-%d", time.gmtime(now + 19800))
            Path(d, "dhan-count.json").write_text(json.dumps({"day": day, "n": {"q": 9, "qmq": 4, "qpp": 3, "qpf": 1, "qho": 1, "cm": 7}, "e": {}, "at": now}))
            line = sr._dh_line(d, now)
        self.assertIn("|qकौन mq4 pp3 pf1 ho1 be0 fu0|cm 7", line)


if __name__ == "__main__":
    unittest.main()


class ChainMemoLive(unittest.TestCase):
    def test_same_chain_and_expiry_list_reach_dhan_once(self):
        from datetime import datetime, timedelta, timezone
        from fastapi.testclient import TestClient
        from backend.clone_v2_gateway import create_app
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        calls = {"exp": 0, "ch": 0}
        class FakeProvider:
            def option_expiries(self, segment, sid):
                calls["exp"] += 1
                return [today]
            def option_chain(self, segment, sid, expiry):
                calls["ch"] += 1
                rows = {str(n): {"ce": {"oi": 1000, "volume": 100}, "pe": {"oi": 1000, "volume": 100}} for n in range(90, 120, 5)}
                return {"status": "success", "data": {"last_price": 102.0, "oc": rows}}
        key = b"k" * 40
        http = TestClient(create_app(key_bytes=key, market_feed_factory=FakeProvider, market_registry={"RELIANCE": ("NSE_EQ", 2885)}))
        h = {"X-BotKing-Key": key.decode()}
        for _ in range(2):
            self.assertEqual(http.post("/clone-v2/market/options/expiries", headers=h, json={"symbol": "NIFTY"}).json()["expiries"], [today])
            r = http.post("/clone-v2/market/options/chain", headers=h, json={"symbol": "NIFTY", "expiry": today})
            self.assertEqual(r.status_code, 200)
            self.assertIs(r.json()["live_orders_enabled"], False)
        self.assertEqual(calls, {"exp": 1, "ch": 1})

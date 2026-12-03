import io, json, time, unittest, urllib.error
from backend import dhan_feed as df


class _Resp:
    def __init__(self, body): self.b = body
    def read(self, n=-1): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False


class UrgentQuoteB352(unittest.TestCase):
    def setUp(self):
        df.DhanFeed._retry_after = 0.0
        df.DhanFeed._quote_next_allowed = 0.0

    def tearDown(self):   # the class-level cooldown must never leak into other tests
        df.DhanFeed._retry_after = 0.0
        df.DhanFeed._quote_next_allowed = 0.0

    def _feed(self, opener):
        return df.DhanFeed("cid", "tok", opener=opener)

    def test_urgent_passes_cooldown_and_normal_does_not(self):
        ok = json.dumps({"status": "success", "data": {"NSE_FNO": {"1": {"last_price": 10.0}}}}).encode()
        f = self._feed(lambda req, timeout=0: _Resp(ok))
        df.DhanFeed._retry_after = time.monotonic() + 30
        with self.assertRaises(df.DhanCooldownError):
            f.batch_quote([("NSE_FNO", 1)])
        self.assertEqual(f.urgent_quote([("NSE_FNO", 1)])["data"]["NSE_FNO"]["1"]["last_price"], 10.0)

    def test_urgent_429_does_not_extend_cooldown(self):
        def boom(req, timeout=0):
            raise urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(b""))
        f = self._feed(boom)
        until = time.monotonic() + 5
        df.DhanFeed._retry_after = until
        with self.assertRaises(df.DhanRateLimitError):
            f.urgent_quote([("NSE_FNO", 1)])
        self.assertEqual(df.DhanFeed._retry_after, until)
        self.assertFalse(getattr(df.DhanFeed._urgent, "on", False))


if __name__ == "__main__":
    unittest.main()


class CandleCooldownDoesNotFreezeQuotesB353(unittest.TestCase):
    def tearDown(self):
        df.DhanFeed._retry_after = 0.0
        df.DhanFeed._history_retry_after = 0.0
        df.DhanFeed._quote_next_allowed = 0.0
        df.DhanFeed._history_next_allowed = 0.0

    def test_history_429_leaves_quotes_running(self):
        ok = json.dumps({"status": "success", "data": {"NSE_EQ": {"1": {"last_price": 5.0}}}}).encode()
        f = df.DhanFeed("c", "t", opener=lambda req, timeout=0: _Resp(ok))
        df.DhanFeed._history_retry_after = time.monotonic() + 30
        self.assertEqual(f.batch_quote([("NSE_EQ", 1)])["data"]["NSE_EQ"]["1"]["last_price"], 5.0)
        with self.assertRaises(df.DhanCooldownError):
            f._post("/charts/intraday", {})

    def test_quote_429_still_blocks_candles(self):
        f = df.DhanFeed("c", "t", opener=lambda req, timeout=0: _Resp(b"{}"))
        df.DhanFeed._retry_after = time.monotonic() + 30
        with self.assertRaises(df.DhanCooldownError):
            f._post("/charts/intraday", {})

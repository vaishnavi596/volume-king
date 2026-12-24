"""The three gateway reads of the momentum card, on the real app with a made-up feed (no network)."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend import clone_v2_gateway as gw

IST = timezone(timedelta(hours=5, minutes=30))


def clock(text):
    fixed = datetime.fromisoformat(text).replace(tzinfo=IST)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed.astimezone(tz) if tz else fixed.replace(tzinfo=None)
    return patch.object(gw, "datetime", Clock)


class Feed:
    def __init__(self):
        self.asked = []

    def batch_quote(self, items):
        self.asked.append(list(items))
        return {"status": "success", "data": {"NSE_EQ": {"11": {"last_price": 101.5, "volume": 9000, "ohlc": {"open": 100, "high": 103, "low": 99, "close": 98}},
                                                         "12": {"last_price": 0, "volume": 0}}}}

    def historical(self, args):
        self.asked.append(args)
        return {"timestamp": [100, 200], "open": [1, 2], "high": [3, 3], "low": [1, 1], "close": [2, 2.5], "volume": [10, 20]}


class Routes(unittest.TestCase):
    KEY = b"k" * 40

    def setUp(self):
        self.feed = Feed()
        self.client = TestClient(gw.create_app(key_bytes=self.KEY, market_feed_factory=lambda: self.feed, market_registry={"RELIANCE": ("NSE_EQ", 2885)}))

    def post(self, path, ids, key=None):
        return self.client.post("/clone-v2/market/" + path, headers={"X-BotKing-Key": (key or self.KEY).decode()}, json={"ids": ids})

    def test_evening_reads(self):
        with clock("2026-12-28T16:30:00"):
            r = self.post("eq-quotes", ["11", "12", "13"])
            self.assertEqual((r.status_code, r.json()["quotes"]), (200, {"11": [101.5, 9000.0, 100.0, 103.0, 99.0]}))
            self.assertIs(r.json()["live_orders_enabled"], False)
            r = self.post("eq-daily", ["11"])
            self.assertEqual((r.status_code, r.json()["bars"]), (200, [[100, 1, 3, 1, 2, 10], [200, 2, 3, 1, 2.5, 20]]))
            self.assertEqual(self.feed.asked[1]["toDate"], "2026-12-29")

    def test_one_bad_day_does_not_cost_the_share(self):
        n = 40
        rows = {"timestamp": [100 + i for i in range(n)], "open": [5.0] * n, "high": [6.0] * n, "low": [4.0] * n, "close": [5.0] * n, "volume": [10] * n}
        rows["open"][3] = 0
        rows["timestamp"][-1] = rows["timestamp"][-2]
        rows["close"][-1] = 5.5
        self.feed.historical = lambda args: rows
        with clock("2026-12-28T16:30:00"):
            r = self.post("eq-daily", ["11"])
            self.assertEqual((r.status_code, len(r.json()["bars"]), r.json()["bars"][-1][4]), (200, 38, 5.5))
            rows["low"][5:15] = [0] * 10
            self.assertEqual(self.post("eq-daily", ["11"]).status_code, 502)

    def test_refused(self):
        with clock("2026-12-28T11:00:00"):
            self.assertEqual([self.post("eq-quotes", ["11"]).status_code, self.post("eq-daily", ["11"]).status_code], [423, 423])
        with clock("2026-12-28T16:30:00"):
            for ids in ([], ["x"], ["11", "11"], ["-5"], [str(i + 1) for i in range(1001)]):
                self.assertEqual(self.post("eq-quotes", ids).status_code, 422)
            self.assertEqual(self.post("eq-daily", ["11", "12"]).status_code, 422)
            self.assertIn(self.post("eq-quotes", ["11"], key=b"z" * 40).status_code, (401, 403))
        self.assertEqual(self.feed.asked, [])

    def test_card(self):
        d = tempfile.mkdtemp()
        with patch.dict(os.environ, {"BOTKING_PRIVATE_DIR": d}):
            get = lambda: self.client.get("/clone-v2/snapshot/momentum", headers={"X-BotKing-Key": self.KEY.decode()}).json()  # noqa: E731
            self.assertEqual(get()["reason"], "NOT_STARTED")
            from backend import momentum_paper as mp
            mp.save(mp.new_state(0))
            self.assertEqual((get()["ok"], get()["rows"], get()["cap"]), (True, [], 100000.0))
            self.assertTrue(json.dumps(get()))


if __name__ == "__main__":
    unittest.main()

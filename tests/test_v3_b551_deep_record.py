"""B551 (owner 12 Dec "जोड़ दें"): the deep record - entry / exit / every minute / every shadow, written to disk, record only."""
import gzip
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "backend"))

import deep_record
from dhan_option_metrics import listed_atm_window


def _read(*parts):
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


class DeepRecordB551(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.now = 1765600000.0   # a fixed moment

    def _rows(self, rec):
        day = datetime.fromtimestamp(self.now, deep_record.IST).strftime("%Y%m%d")
        with open(os.path.join(self.tmp, "deep-%s.jsonl" % day), encoding="utf-8") as fh:
            return [json.loads(x) for x in fh]

    def test_write_appends_clean_rows(self):
        rec = deep_record.DeepRecord(self.tmp)
        self.assertTrue(rec.write("entry", {"id": "a1", "box": 72.123456, "bad": float("nan"), "s": "x" * 500,
                                            "leans": list(range(100))}, self.now))
        self.assertTrue(rec.write("exit", {"id": "a1"}, self.now))
        rows = self._rows(rec)
        self.assertEqual([r["k"] for r in rows], ["entry", "exit"])
        self.assertEqual(rows[0]["box"], 72.1235)
        self.assertIsNone(rows[0]["bad"])
        self.assertEqual(len(rows[0]["s"]), 200)
        self.assertEqual(len(rows[0]["leans"]), 60)
        self.assertEqual(rows[0]["t"], int(self.now))

    def test_minute_once_per_55_seconds(self):
        rec = deep_record.DeepRecord(self.tmp)
        self.assertTrue(rec.minute("a1", {"px": 10}, self.now))
        self.assertFalse(rec.minute("a1", {"px": 11}, self.now + 30))
        self.assertTrue(rec.minute("a2", {"px": 5}, self.now + 30))
        self.assertTrue(rec.minute("a1", {"px": 12}, self.now + 60))
        self.assertEqual([r["k"] for r in self._rows(rec)], ["p", "p", "p"])

    def test_tidy_gzips_and_removes_old_files(self):
        today = datetime.fromtimestamp(self.now, deep_record.IST)
        old = (today - timedelta(days=3)).strftime("%Y%m%d")
        ancient = (today - timedelta(days=95)).strftime("%Y%m%d")
        for d in (old, ancient):
            with open(os.path.join(self.tmp, "deep-%s.jsonl" % d), "w") as fh:
                fh.write('{"k":"entry"}\n')
        deep_record.DeepRecord(self.tmp).write("entry", {"id": "x"}, self.now)
        names = sorted(os.listdir(self.tmp))
        self.assertIn("deep-%s.jsonl.gz" % old, names)
        self.assertNotIn("deep-%s.jsonl" % old, names)
        self.assertFalse(any(ancient in n for n in names))
        with gzip.open(os.path.join(self.tmp, "deep-%s.jsonl.gz" % old), "rt") as fh:
            self.assertEqual(fh.read(), '{"k":"entry"}\n')

    def test_status_line_counts_and_never_raises(self):
        rec = deep_record.DeepRecord(self.tmp)
        for k in ("entry", "exit", "twin", "twin"):
            rec.write(k, {"id": "z"}, self.now)
        line = rec.status_line(self.now)
        self.assertIn("प्रवेश 1", line); self.assertIn("निकास 1", line); self.assertIn("शैडो 2", line)
        self.assertIn("सिर्फ़ दर्ज", line)
        self.assertIn("गहरा रिकॉर्ड", deep_record.DeepRecord("/nonexistent/x").status_line(self.now))
        self.assertFalse(deep_record.DeepRecord(None).write("entry", {}, self.now))

    def test_write_failure_is_swallowed(self):
        path = os.path.join(self.tmp, "afile")
        open(path, "w").close()
        rec = deep_record.DeepRecord(os.path.join(path, "sub"))   # a folder under a file: cannot be made
        self.assertFalse(rec.write("entry", {"id": "q"}, self.now))
        self.assertTrue(rec.last_error)

    def test_leg_quote_and_votes(self):
        chain = {"rows": [{"strike": 100.0, "ce": {"last_price": 12.5, "oi": 900, "iv": 14.2, "bid": 12.4, "ask": 12.6},
                           "pe": {"last_price": 9.0, "oi": 400}}]}
        self.assertEqual(deep_record.leg_quote(chain, 100, "CE"), {"ltp": 12.5, "oi": 900, "iv": 14.2, "bid": 12.4, "ask": 12.6})
        self.assertEqual(deep_record.leg_quote(chain, 100, "PE")["bid"], None)
        self.assertIsNone(deep_record.leg_quote(chain, 105, "CE"))
        self.assertIsNone(deep_record.leg_quote(None, 100, "CE"))
        row = {"5m": {"votes": [["VWAP", 1], ["RSI 14", -1], ["bad"], ["X", 5]]}}
        self.assertEqual(deep_record.votes_by_filter(row), {"VWAP": 1, "RSI 14": -1})
        self.assertEqual(deep_record.votes_by_filter(None), {})


class BidAskB551(unittest.TestCase):
    def test_listed_window_keeps_bid_ask_when_present(self):
        chain = {str(k): {"ce": {"oi": 100, "last_price": 12.5, "top_bid_price": 12.4, "top_ask_price": 12.6},
                          "pe": {"oi": 150, "last_price": 13.5, "top_bid_price": 0, "top_ask_price": None}}
                 for k in range(90, 111, 2)}
        out = listed_atm_window({"status": "success", "data": {"oc": chain}}, spot=100)
        atm = out["rows"][3]
        self.assertEqual((atm["ce"]["bid"], atm["ce"]["ask"]), (12.4, 12.6))
        self.assertNotIn("bid", atm["pe"]); self.assertNotIn("ask", atm["pe"])


class WiringB551(unittest.TestCase):
    def test_auto_bot_writes_the_deep_record(self):
        src = _read("backend", "auto_bot.py")
        for s in ("deep_record.DeepRecord(", 'self.deep.write("entry"', 'self.deep.write("exit"', 'self.deep.write("twin"',
                  "self.deep.minute(", "def _deep_quote", '"o30"', '"benched"', '"no_wait"', '"ext"'):
            self.assertIn(s, src)

    def test_report_and_installer(self):
        self.assertIn("status_line(now)", _read("backend", "server_report.py"))
        inst = _read("ops", "install_server_away_20261127.sh")
        self.assertIn("backend/deep_record.py", inst)
        self.assertIn('grep -q "class DeepRecord"', inst)
        self.assertIn('install -m 640 "$WORK/deep_record.py" "$ROOT/deep_record.py"', inst)


if __name__ == "__main__":
    unittest.main()

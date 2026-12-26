import io
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone

ROOT = os.path.join(os.path.dirname(__file__), "..")
for p in ("backend", "src"):
    sys.path.insert(0, os.path.join(ROOT, p))

import dhan_feed as df
import v3_doctor_summary as doc

IST = timezone(timedelta(hours=5, minutes=30))
SECRET = "eyJhbGciOiJIUzUxMiJ9.secretsecretsecret"


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class DhanState(unittest.TestCase):
    """B702: on 25 Dec Dhan failed for days and the log only said 502; now its own code is kept, told and never blamed on the runner."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.old = os.environ.get("BOTKING_DHAN_COUNT_FILE")
        os.environ["BOTKING_DHAN_COUNT_FILE"] = os.path.join(self.dir, "dhan-count.json")
        self.fresh()

    def tearDown(self):
        os.environ.pop("BOTKING_DHAN_COUNT_FILE", None)
        if self.old is not None:
            os.environ["BOTKING_DHAN_COUNT_FILE"] = self.old
        self.fresh()

    def fresh(self):
        df._LANE.clear()
        df._LANE_META.update(seeded=False, saved=0.0)

    def feed(self, answer):
        def opener(request, timeout=0):
            if isinstance(answer, Exception):
                raise answer
            return Resp(answer)
        f = df.DhanFeed("client", SECRET, opener=opener)
        df.DhanFeed._quote_next_allowed = df.DhanFeed._retry_after = df.DhanFeed._chain_retry_after = 0.0
        return f

    def http(self, code, body):
        return urllib.error.HTTPError("https://api.dhan.co/v2/x", code, "no", {}, io.BytesIO(json.dumps(body).encode()))

    def ask(self, answer):
        try:
            self.feed(answer)._post("/marketfeed/quote", {"IDX_I": [13]})
        except df.DhanFeedError:
            pass

    def test_own_code_is_logged_without_body_or_token(self):
        with self.assertLogs("botking.dhan.state", "WARNING") as got:
            self.ask(self.http(502, {"errorType": "x", "errorCode": "DH-908", "errorMessage": "token " + SECRET}))
        self.assertEqual(len(got.output), 1)
        self.assertIn("kind=down code=HTTP 502 DH-908", got.output[0])
        self.assertNotIn("eyJ", got.output[0])
        self.assertNotIn("token", open(os.path.join(self.dir, "dhan-state.json"), encoding="utf-8").read())

    def test_kinds(self):
        for answer, kind, code in ((self.http(400, {"errorCode": "DH-905"}), "refused", "HTTP 400 DH-905"), (self.http(401, {"errorCode": "DH-901"}), "auth", "HTTP 401 DH-901"),
                                   (self.http(403, {"status": "failed", "data": {"806": "x"}}), "auth", "HTTP 403 806"), (urllib.error.URLError("away"), "down", "कनेक्शन नहीं"),
                                   (b"<html>", "down", "अधूरा जवाब"), (json.dumps({"errorCode": "DH-902", "errorType": "x"}).encode(), "refused", "DH-902")):
            self.fresh()
            self.ask(answer)
            self.assertEqual((df._LANE["q"]["kind"], df._LANE["q"]["code"]), (kind, code))
        self.fresh()
        self.ask(self.http(429, {"errorCode": "DH-904"}))
        self.assertEqual(df._LANE, {})   # a pace refusal is no outage
        df.DhanFeed._retry_after = 0.0

    def test_verdict_restart_and_recovery(self):
        t0 = 1798164000.0
        for i in range(5):
            df.note_answer("q", "down", "HTTP 502", now=t0 + 60 * i)
        self.assertIsNone(df.state_verdict(df.state_read(self.dir), t0 + 30))
        df._LANE.clear(); df._LANE_META.update(seeded=False, saved=0.0)   # the service restarts: "since" survives
        df.note_answer("q", "down", "HTTP 502", now=t0 + 300)
        v = df.state_verdict(df.state_read(self.dir), t0 + 7300 - 3700)
        self.assertEqual((v["kind"], v["code"], v["since"]), ("down", "HTTP 502", int(t0)))
        self.assertIn("Dhan ख़ुद जवाब नहीं दे रहा (HTTP 502), 1 घंटे से", df.verdict_words(v, t0 + 3700))
        self.assertIsNone(df.state_verdict(df.state_read(self.dir), t0 + 300 + 3601))   # nothing asked lately: no claim
        df.note_answer("q", now=t0 + 400)
        self.assertIsNone(df.state_verdict(df.state_read(self.dir), t0 + 401))

    def test_one_bad_share_is_no_outage(self):
        for i in range(9):
            df.note_answer("c", "refused", "HTTP 400 DH-905", now=1000.0 + 60 * i)
        self.assertIsNone(df.state_verdict({"lanes": df._LANE}, 1500.0))
        for i in range(9):
            df.note_answer("ch", "down", "HTTP 500", now=1000.0 + 60 * i)
        self.assertEqual(df.state_verdict({"lanes": df._LANE}, 1500.0)["code"], "HTTP 500")

    def test_log_does_not_flood(self):
        with self.assertLogs("botking.dhan.state", "WARNING") as got:
            for i in range(1200):   # 20 minutes, one call a second, the code changing every time
                df.note_answer("q", "down", "HTTP 50%d" % (i % 2), now=5000.0 + i)
        self.assertLessEqual(len(got.output), 21)


class DoctorWords(unittest.TestCase):
    def build(self, dhan, errs=()):
        checks = [{"name": "quotes_fresh", "ok": False, "detail": "age=90881"}, {"name": "boxes_fresh", "ok": False, "detail": "age=900"},
                  {"name": "paper_error", "ok": False, "detail": "x"}]
        if dhan:
            checks[0]["dhan"] = dhan
        master = {"segments": {"DASHBOARD_INDICES": {"quotes_present": {"NIFTY": False}},
                               "ERRORS_COORDINATION": {"recent_error_count": len(doc.real_errors(errs))}}}
        return doc.build(master, {}, checks, {"market_open": True, "recent_errors": list(errs)}, "x")

    def test_dhan_down_names_dhan_and_never_a_restart(self):
        r = self.build({"kind": "down", "code": "HTTP 502", "since": 1, "text": "Dhan ख़ुद जवाब नहीं दे रहा (HTTP 502), 26 घंटे से"})
        for f in r["errors"] + r["warnings"]:
            if f["key"] == "srv_paper_error":
                self.assertEqual(f["fix"], "server:restart_gateway")   # another fault keeps its own repair
                continue
            self.assertIsNone(f["fix"], f)
            self.assertIn("Dhan", f["why"])
            self.assertIn("इंतज़ार", f["todo"])
            self.assertNotIn("दोबारा चालू करें", f["todo"])
        self.assertEqual(len(r["errors"] + r["warnings"]), 4)

    def test_refusal_does_not_say_wait(self):
        r = self.build({"kind": "refused", "code": "DH-902", "since": 1, "text": "Dhan मना कर रहा है (DH-902), 2 घंटे से"})
        f = [x for x in r["errors"] if x["key"] == "srv_quotes_fresh"][0]
        self.assertNotIn("इंतज़ार", f["todo"])
        self.assertIsNone(f["fix"])

    def test_dhan_well_keeps_the_old_repair(self):
        f = [x for x in self.build(None)["errors"] if x["key"] == "srv_quotes_fresh"][0]
        self.assertEqual(f["fix"], "server:restart_runner")

    def test_background_and_return_are_no_errors(self):
        life = ["09:0%d:00 जीवनचक्र: %s (सक्रिय=True, पीछे=False)" % (i, s) for i, s in enumerate(("inactive", "hide", "pause", "restart", "show", "resume"))]
        real = ["09:01:00 SLOW page.update 0.9s page=10", "09:02:00 closed_index_snapshot: FeedError", "09:03:00 SLOW select 0->1 total 1.0s"]
        self.assertEqual(doc.real_errors(life + real + ["09:04:00 नया कोड 1468: ऐप लौटते ही खुद दोबारा खुल रहा है"]), real)
        self.assertNotIn("हाल की त्रुटियाँ", str([x["what"] for x in self.build(None, life + real)["warnings"]]))
        r = self.build(None, life + real + ["09:05:00 loop: ValueError"])
        w = [x for x in r["warnings"] if "हाल की त्रुटियाँ 4" in x["what"]]
        self.assertEqual(len(w), 1)
        self.assertNotIn("जीवनचक्र", w[0]["why"])

    def test_phone_counts_with_the_same_filter(self):
        s = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn('"recent_error_count":len(doctor_sum.real_errors(diagnostics[-30:]))', s)
        self.assertIn('for x in doctor_sum.real_errors(diagnostics)[-5:]]', s)
        self.assertIn('recent_errors=doctor_sum.real_errors(diagnostics)[-5:]', s)


class ReportLine(unittest.TestCase):
    def test_report_and_check_carry_dhans_word(self):
        import server_report as sr
        d = tempfile.mkdtemp()
        now = time.time()
        json.dump({"at": int(now - 90000), "count": 54}, open(os.path.join(d, "quotes-latest.json"), "w"))
        json.dump({"at": int(now), "lanes": {"q": {"ok": int(now - 90000), "at": int(now - 60), "since": int(now - 89000), "n": 700, "kind": "down", "code": "HTTP 502 DH-908"}}},
                  open(os.path.join(d, "dhan-state.json"), "w"))
        v = sr._dhan_verdict(d, now)
        self.assertEqual(v["code"], "HTTP 502 DH-908")
        self.assertIn("24 घंटे से", v["text"])
        json.dump({"day": datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d"), "n": {"q": 5}, "at": int(now)}, open(os.path.join(d, "dhan-count.json"), "w"))
        self.assertIn("|जवाब down HTTP 502 DH-908 ", sr._dh_line(d, now))
        os.remove(os.path.join(d, "dhan-state.json"))
        self.assertIsNone(sr._dhan_verdict(d, now))


if __name__ == "__main__":
    unittest.main()

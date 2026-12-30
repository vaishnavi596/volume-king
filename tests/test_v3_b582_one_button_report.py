"""B582 (owner 15 Dec): one copy button, one coded report (server included), no keys or tokens."""
import json
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path[:0] = [os.path.join(ROOT, "backend")]
import server_report as sr  # noqa: E402


def src(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


class CodeReport(unittest.TestCase):
    def setUp(self):
        os.environ["BOTKING_REPORT_FORK"] = "0"
        self.d = tempfile.mkdtemp()
        json.dump({"result": "UP_TO_DATE", "sha": "cc006f6abc", "applied_at": "18:11", "at": "18:20"}, open(os.path.join(self.d, "autoupdate-status.json"), "w"))

    def test_code_report_lines(self):
        orders = {"orders": [{"symbol": "TCS", "side": "PE", "qty": 1, "status": "OPEN", "floating_pnl": 12},
                             {"symbol": "LT", "side": "CE", "qty": 1, "status": "CLOSED", "exit": 5, "pnl": 55}]}
        rep = {"days": [{"day": "2026-12-15", "trades": 19, "wins": 9, "losses": 10, "pnl": -3119.6, "costs": 950, "net": -3569.6}]}
        r = sr.build(self.d, time.time(), False, None, orders, rep, "code")
        self.assertEqual(r["kind"], "code")
        t = r["text"]
        self.assertTrue(t.startswith("BK0|"))
        self.assertIn("SV|upd UP_TO_DATE|sha cc006f6|लगा 18:11", t)
        self.assertIn("SV|gw ", t)
        self.assertIn("HS|2026-12-15|n19 w9 l10|कुल -3119.6|ख़र्च 950|नेट -3569.6", t)
        self.assertIn("OR|TCS|PE|1|OPEN|12", t)
        self.assertNotIn("OR|LT", t)
        self.assertIn("CK|", t)
        self.assertIn("कुंजी2:", t)
        self.assertNotIn("सुस्ती", t)   # the long word tables stay in the Reports tab folds

    def test_health_unchanged(self):
        r = sr.build(self.d, time.time(), False, None, None, None, "health")
        self.assertEqual(r["kind"], "health")
        self.assertTrue(r["text"].startswith("BOT KING सर्वर रिपोर्ट (health)"))

    def test_secret_filter(self):
        self.assertEqual(sr.safe_line("BK1 tr=20/9 pnl=-3570"), "BK1 tr=20/9 pnl=-3570")
        self.assertIn("छिपाई", sr.safe_line("api_key=abc"))
        self.assertIn("छिपाई", sr.safe_line("x ocid1.instance.oc1.ap"))
        self.assertIn("छिपाई", sr.safe_line("PIN: 1234"))
        self.assertNotIn("eyJhbGciOiJIUzI1NiJ9abc", sr.safe_line("t eyJhbGciOiJIUzI1NiJ9abc.def"))
        self.assertIn("***", sr.safe_line("x " + "a1" * 20))

    def test_wiring(self):
        g = src("backend", "clone_v2_gateway.py")
        self.assertIn('("health", "market", "orders", "code", "brief")', g)
        self.assertIn('paper.orders() if kind in ("orders", "market", "code", "brief")', g)
        m = src("src", "main.py")
        body = m.split("    async def copy_full_report(long=False):", 1)[1].split("    def reports():", 1)[0]
        self.assertIn('desk_fetch("server_report","code")', body)
        self.assertIn('"DR|%s|%d"', body)
        self.assertIn('"SH|"', body)
        self.assertNotIn("छोटी रिपोर्ट (कोड) कॉपी", m)
        self.assertEqual(m.count("पूरी रिपोर्ट कॉपी करें"), 1)


class AppButton(unittest.TestCase):
    def test_copy_uses_the_coded_report(self):
        import asyncio
        import types
        from test_audit import start
        page, v = start({"scanner_live": False})
        copied = []
        page.set_clipboard = lambda t: copied.append(t)
        page.open = lambda *a, **k: None
        calls = []

        async def fake_fetch(name, kind=None):
            calls.append((name, kind))
            if name == "server_report":
                return {"kind": "code", "text": "BK0|x\nSV|y"}
            return {"lines": ["C 51%"]}
        cl = v["copy_full_report"]
        fn = types.FunctionType(cl.__code__, dict(cl.__globals__), cl.__name__, cl.__defaults__, cl.__closure__)
        cell = cl.__closure__[cl.__code__.co_freevars.index("desk_fetch")]
        old = cell.cell_contents
        cell.cell_contents = fake_fetch
        try:
            asyncio.run(fn())
        finally:
            cell.cell_contents = old
        self.assertEqual([c for c in calls if c[0] == "server_report"], [("server_report", "brief"), ("server_report", "code")])   # B725: the short report first; this server only knows the long one
        self.assertIn("पूरी रिपोर्ट (कोड)", copied[0])
        self.assertIn("BK0|x\nSV|y", copied[0])
        self.assertIn("DR|", copied[0])


if __name__ == "__main__":
    unittest.main()

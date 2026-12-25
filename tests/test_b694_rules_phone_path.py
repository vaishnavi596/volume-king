"""B694: the phone's own gateway client against the real server routes for the Demo rules (B693's rules part stayed on
"डेटा आ रहा है" because the phone client did not allow the delta-rules paths). No hand-filled cache: state, every command, keys and
keys-remove for A / B / C go the whole way, and a failed call shows its reason on the page."""
import asyncio
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))
sys.path.append(str(ROOT / "tests"))

KEY = "k" * 40


def phone_client(app):
    from fastapi.testclient import TestClient
    tc = TestClient(app)
    spec = importlib.util.spec_from_file_location("phone_gw_b694", ROOT / "src" / "clone_v2_gateway.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    class Resp:
        def __init__(self, r, url):
            self.status, self.url, self.b = r.status_code, url, io.BytesIO(r.content)
            ct = r.headers.get("content-type", "").split(";")[0]
            self.headers = type("H", (), {"get_content_type": lambda _s: ct})()

        def geturl(self):
            return self.url

        def read(self, n=-1):
            return self.b.read(n)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Op:
        calls = []

        def open(self, req, timeout=0):
            u = urlsplit(req.full_url)
            path = u.path + ("?" + u.query if u.query else "")
            Op.calls.append((req.get_method(), u.path))
            r = tc.request(req.get_method(), path, content=req.data, headers=dict(req.header_items()))
            if r.status_code != 200:
                raise HTTPError(req.full_url, r.status_code, "x", {}, io.BytesIO(r.content))
            return Resp(r, req.full_url)
    g = mod.CloneV2Gateway(opener=Op())
    g._origin, g._key = "https://x.example", KEY
    return g, Op


class RulesPhonePath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = os.environ.get("BOTKING_PRIVATE_DIR")
        os.environ["BOTKING_PRIVATE_DIR"] = self.tmp
        from backend.clone_v2_gateway import create_app
        self.app = create_app(key_bytes=KEY.encode())

    def tearDown(self):
        if self.old is None:
            os.environ.pop("BOTKING_PRIVATE_DIR", None)
        else:
            os.environ["BOTKING_PRIVATE_DIR"] = self.old

    def run_rules(self):
        """the real rules service writes its real state file where the server route reads it"""
        import delta_demo as dd
        import delta_rules as dr
        from test_b693_demo_rules import Fake, Clock, crypto_state
        clock = Clock()
        os.makedirs(os.path.join(self.tmp, "crypto"), exist_ok=True)
        pf = crypto_state(os.path.join(self.tmp, "crypto"), at=clock.t)
        r = dr.Rules(os.path.join(self.tmp, "delta-rules"), {}, now=clock, price_file=pf, h4_file=os.path.join(self.tmp, "crypto", "h4.json"))
        r.c = {"btc": Fake(px=50000.0, cv="0.001"), "gold": Fake(px=3600.0, cv="0.001")}
        dd._write(os.path.join(r.dir, "settings.json"), {"on": {"btc": False, "gold": True}})
        for _ in range(3):
            clock.t += 10
            crypto_state(os.path.join(self.tmp, "crypto"), at=clock.t)
            r.tick()
        return r

    def test_not_running_gives_a_reason(self):
        g, _op = phone_client(self.app)
        out = g.rules_state()
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "RULES_NOT_RUNNING")

    def test_state_reaches_the_phone_and_fits(self):
        r = self.run_rules()
        g, op = phone_client(self.app)
        out = g.rules_state()
        self.assertTrue(out["ok"], out)
        self.assertIn(("GET", "/clone-v2/delta-rules/state"), op.calls)
        for k in ("eth", "btc", "gold", "table", "keys"):
            self.assertIn(k, out)
        self.assertIsNotNone(out["gold"]["pos"])   # the gold rule that opened on the fake is what the phone sees
        size = len(open(os.path.join(r.dir, "state.json"), "rb").read())
        self.assertLess(size * 3, 131072)   # room for three times today's state under the phone's read limit

    def test_every_command_goes_through(self):
        import delta_rules as dr
        g, op = phone_client(self.app)
        for a in dr.CMDS:
            out = g.rules_cmd(a)
            self.assertTrue(out["ok"], (a, out))
            self.assertEqual(json.load(open(os.path.join(self.tmp, "delta-rules", "cmd.json")))["action"], a)
        self.assertFalse(g.rules_cmd("live_on")["ok"])   # refused by the server (422), never written
        self.assertIn(("POST", "/clone-v2/delta-rules/cmd"), op.calls)

    def test_keys_and_remove_for_the_rule_accounts(self):
        g, op = phone_client(self.app)
        for s in ("A", "B", "C"):
            out = g.demo_keys(s, "key" + s * 10, "sec" + s * 10)
            self.assertTrue(out["ok"], out)
            inbox = json.load(open(os.path.join(self.tmp, "delta-demo", "inbox-%s.json" % s)))
            self.assertEqual(inbox["side"], s)
        self.run_rules()   # gold has a trade open on account C
        self.assertTrue(g.demo_keys_remove("A")["ok"])
        out = g.demo_keys_remove("C")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "OPEN_TRADE")

    def test_demo_state_carries_the_rule_key_flags(self):
        with open(os.path.join(self.tmp, "delta-demo", "keys-flag.json") if os.path.isdir(os.path.join(self.tmp, "delta-demo")) else
                  self._mk(), "w") as f:
            json.dump({"L": True, "S": True, "A": True, "B": False, "C": True}, f)
        g, _op = phone_client(self.app)
        out = g.demo_state()
        self.assertEqual(out["keys"], {"L": True, "S": True, "A": True, "B": False, "C": True})
        self.assertEqual(g.rules_state()["keys"], {"A": True, "B": False, "C": True})

    def _mk(self):
        os.makedirs(os.path.join(self.tmp, "delta-demo"), exist_ok=True)
        return os.path.join(self.tmp, "delta-demo", "keys-flag.json")

    def test_page_shows_the_rules_through_the_real_client_and_a_reason_when_it_fails(self):
        sys.path.insert(0, str(ROOT / "src"))
        import flet as ft
        import delta_demo_page as dp
        from test_b677_delta_demo import B677HotfixPageStates
        self.run_rules()
        g, _op = phone_client(self.app)
        sol = B677HotfixPageStates("test_no_key_page_reaches_the_short_card_and_key_box")._states()["no_key"]
        g.demo_state = lambda: sol

        class P:
            def run_task(self, *a):
                pass

            def open(self, *a):
                pass
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "CALL", "PUT")}
        p = dp.DemoPanel(ft, P(), g, cols, lambda: False, cache={})
        p.control.update = lambda: None
        asyncio.run(p.refresh())
        text = p.page_text()
        self.assertIn("सोना • लक्ष्य 2 गुना", text)
        self.assertNotIn("डेटा आ रहा है", text)

        def boom():
            raise ValueError("Unsupported paper path")
        p2 = dp.DemoPanel(ft, P(), g, cols, lambda: False, cache={})
        p2.control.update = lambda: None
        g.rules_state = boom
        asyncio.run(p2.refresh())
        t2 = p2.page_text()
        self.assertIn("नियम: ValueError", t2)
        self.assertNotIn("डेटा आ रहा है", t2)

"""B677: SOL hedge on the Delta TESTNET (Demo) - testnet only, orders resting on Delta, stop always on, paper untouched."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "backend"))   # appended: never shadow the phone modules of the same name
import delta_demo as dd  # noqa: E402


class FakeDelta:
    """a tiny Delta: one product, one account, market orders fill at the price, limits/stops fill when the price crosses"""
    def __init__(self, side, px=100.0, bal=1000.0):
        self.side, self.px, self.bal = side, px, bal
        self.size, self.cost, self.orders_, self.oid, self.fills = 0, 0.0, [], 0, []
        self.fail_stop = False

    def ok(self):
        return True

    last_ms = 5

    def product(self):
        return {"id": 7, "contract_value": "1", "tick_size": "0.01"}

    def ticker(self):
        return {"mark_price": str(self.px)}

    lev, added, margin_calls = 10, 0.0, 0
    model_margin = False

    def position(self, pid):
        mg = (self.cost / self.lev + self.added) if (self.size and self.model_margin) else 0
        return {"size": self.size, "entry": (self.cost / abs(self.size)) if self.size else None, "liq": None, "margin": mg}

    def change_margin(self, pid, delta):
        self.added += float(delta)
        self.bal -= 0   # the money stays in the account, only moves into the position
        self.margin_calls += 1
        return {}

    def orders(self, pid):
        return [dict(o) for o in self.orders_]

    def balance(self):
        return {"total": self.bal, "avail": self.bal, "asset": "USD"}

    def set_leverage(self, pid, lev):
        self.lev = lev

    def _fill(self, side, size, px):
        sgn = 1 if side == "buy" else -1
        if self.size and (self.size > 0) != (sgn > 0):   # reducing
            q = min(abs(self.size), size)
            avg = self.cost / abs(self.size)
            self.bal += (px - avg) * q * (1 if self.size > 0 else -1) - px * q * 0.0005
            self.cost -= avg * q
            self.size += sgn * q
        else:
            self.cost += px * size
            self.size += sgn * size
            self.bal -= px * size * 0.0005
        self.fills.append((side, size, px))

    strict_ids = True   # B685: like Delta, an order id may be used once
    partial = False     # B685: a resting average fills in two halves

    def place(self, pid, size, side, order_type="limit_order", limit_price=None, stop_price=None, stop_type=None, reduce_only=False, tag=""):
        if stop_type and self.fail_stop:
            raise dd.DeltaError("HTTP_400 invalid_stop_price")
        if tag and self.strict_ids:
            used = self.__dict__.setdefault("used_ids", set())
            if tag in used:
                raise dd.DeltaError("HTTP_400 duplicate_client_order_id")
            used.add(tag)
        if order_type == "market_order" and not stop_type:
            self._fill(side, size if not reduce_only else min(size, abs(self.size)), self.px)
            return {}
        self.oid += 1
        o = {"id": self.oid, "size": size, "side": side, "order_type": order_type, "reduce_only": reduce_only, "client_order_id": tag}
        if limit_price is not None:
            o["limit_price"] = str(limit_price)
        if stop_type:
            o.update(stop_order_type=stop_type, stop_price=str(stop_price))
        self.orders_.append(o)
        if self.auto_trim and reduce_only and order_type == "limit_order" and not stop_type:   # B689: Delta removes an older reduce-only limit
            ro = [x for x in self.orders_ if x.get("reduce_only") and x.get("order_type") == "limit_order" and not x.get("stop_order_type")]
            while sum(int(x["size"]) for x in ro) > abs(self.size) and len(ro) > 1:
                self.orders_.remove(ro.pop(0))
        return o

    auto_trim = False      # B689: like Delta, a new reduce-only limit pushes out an older one that no longer fits the position
    strict_cancel = False  # B689: cancelling an order Delta no longer has answers open_order_not_found

    def cancel(self, pid, oid):
        if self.strict_cancel and not any(o["id"] == oid for o in self.orders_):
            raise dd.DeltaError("HTTP_400 open_order_not_found")
        self.orders_ = [o for o in self.orders_ if o["id"] != oid]

    def cancel_all(self, pid):
        self.orders_ = []

    def move(self, px):
        self.px = px
        for o in list(self.orders_):
            if o not in self.orders_:
                continue
            buy = o["side"] == "buy"
            if o.get("stop_order_type"):
                sp = float(o["stop_price"])
                hit = (px >= sp) if buy else (px <= sp)
                if hit and self.size:
                    self.orders_.remove(o)
                    self._fill(o["side"], min(int(o["size"]), abs(self.size)), px)
            else:
                lp = float(o["limit_price"])
                hit = (px <= lp) if buy else (px >= lp)
                if hit:
                    if o["reduce_only"] and not self.size:
                        continue
                    if self.partial and not o["reduce_only"] and int(o["size"]) > 1 and not o.get("half"):
                        q = int(o["size"]) // 2
                        o["size"], o["half"] = int(o["size"]) - q, True
                        self._fill(o["side"], q, lp)
                        continue
                    self.orders_.remove(o)
                    self._fill(o["side"], int(o["size"]), lp)


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


def make(tmp, cfg=None):
    clock = Clock()
    L, S = FakeDelta("L"), FakeDelta("S")
    settings = {"sides": {"L": dict(lev=10, range=15, max_avg=10), "S": dict(lev=10, range=15, max_avg=10)}, "ceiling": 600}
    settings.update(cfg or {})
    with open(os.path.join(tmp, "settings.json"), "w") as f:
        json.dump(settings, f)
    d = dd.Demo(tmp, {"L": L, "S": S}, now=clock)
    return d, L, S, clock


def cmd(tmp, action):
    with open(os.path.join(tmp, "cmd.json"), "w") as f:
        json.dump({"action": action}, f)


def both(d, L, S, px):
    L.move(px)
    S.move(px)
    d.tick()


class B677DemoTests(unittest.TestCase):
    def test_only_testnet(self):
        with self.assertRaises(dd.DeltaError):
            dd.Client("k", "s", base="https://api.india.delta.exchange")
        c = dd.Client("k", "s")
        self.assertEqual(c.base, "https://cdn-ind.testnet.deltaex.org")
        self.assertNotIn("s", repr(c).replace("set", "").replace("testnet", "").replace("Client", "").replace("key", ""))
        self.assertTrue(dd.DEMO_ONLY)

    def test_signature_and_headers(self):
        seen = {}

        class R:
            def __init__(self, body):
                self.b = body

            def read(self):
                return self.b

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(req, timeout=8):
            seen["url"], seen["h"], seen["data"] = req.full_url, dict(req.header_items()), req.data
            return R(b'{"success":true,"result":[]}')
        c = dd.Client("KEY123", "SECRET456", opener=opener)
        c.request("GET", "/v2/orders", {"product_ids": 7, "states": "open,pending"})
        self.assertTrue(seen["url"].startswith(dd.TESTNET + "/v2/orders?product_ids=7"))
        h = {k.lower(): v for k, v in seen["h"].items()}
        self.assertEqual(h["api-key"], "KEY123")
        import hashlib
        import hmac
        msg = "GET" + h["timestamp"] + "/v2/orders" + "?product_ids=7&states=open%2Cpending"
        self.assertEqual(h["signature"], hmac.new(b"SECRET456", msg.encode(), hashlib.sha256).hexdigest())
        self.assertNotIn("SECRET456", json.dumps(h))

    def test_settings_cannot_turn_demo_on(self):
        self.assertFalse(dd.clean_settings({"demo_on": True})["demo_on"])
        with self.assertRaises(ValueError):
            dd.clean_cmd({"action": "go_live"})

    def test_plan_check(self):
        cf = dd.clean_side({"lev": 10, "range": 15, "max_avg": 10})
        p = dd.plan_check(cf)
        self.assertTrue(p["safe"])
        self.assertAlmostEqual(p["need"], 129.5, places=1)          # B677 default sizes $10 / $7.5 (2/3 of Anmol)
        self.assertAlmostEqual(p["stop_loss"], 143 * 129.5 / 190.3, delta=3)
        anm = dd.plan_check(dd.clean_side({"lev": 10, "range": 15, "max_avg": 10, "base": 15, "avg": 11}))
        self.assertAlmostEqual(anm["need"], 190.3, places=1)
        bad = dd.plan_check(dd.clean_side({"lev": 15, "range": 20, "max_avg": 10}))
        self.assertFalse(bad["safe"])
        self.assertIn(5, bad["safe_levs"])
        self.assertAlmostEqual(dd.ladder_cap(dd.clean_side({"max_avg": 15, "base": 15, "avg": 11})), 364.5, places=1)

    def test_off_means_no_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            d.tick()
            self.assertEqual((L.size, S.size, L.orders_, S.orders_), (0, 0, [], []))
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertEqual(st["sides"]["L"]["block"], "Demo बंद")
            self.assertTrue(st["demo_only"])

    def test_open_puts_stop_tp_and_next_two_averages_on_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertGreater(L.size, 0)
            self.assertLess(S.size, 0)
            for fk, sgn in ((L, 1), (S, -1)):
                stops = [o for o in fk.orders_ if o.get("stop_order_type") == "stop_loss_order"]
                tps = [o for o in fk.orders_ if o["reduce_only"] and not o.get("stop_order_type")]
                avgs = [o for o in fk.orders_ if not o["reduce_only"]]
                self.assertEqual(len(stops), 1)
                self.assertEqual(int(stops[0]["size"]), abs(fk.size))
                self.assertAlmostEqual(float(stops[0]["stop_price"]), 100 * (1 - sgn * 0.15), places=2)
                self.assertEqual(len(tps), 1)
                self.assertAlmostEqual(float(tps[0]["limit_price"]), 100 * (1 + sgn * 0.016), places=2)
                self.assertEqual(len(avgs), 2)

    def test_average_fill_resizes_stop_and_tp(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            n0 = L.size
            clock.t += 5
            both(d, L, S, 98.5)   # one LONG level (step 15/10.5 = 1.43 %)
            self.assertGreater(L.size, n0)
            self.assertEqual(d.sides["L"]["n"], 1)
            stops = [o for o in L.orders_ if o.get("stop_order_type")]
            tps = [o for o in L.orders_ if o["reduce_only"] and not o.get("stop_order_type")]
            self.assertEqual(len(stops), 1)
            self.assertEqual(int(stops[0]["size"]), L.size)
            self.assertAlmostEqual(float(stops[0]["stop_price"]), 85.0, places=2)   # fixed from the first entry
            avg = L.cost / L.size
            self.assertAlmostEqual(float(tps[0]["limit_price"]), round(avg * 1.016, 2), places=2)
            self.assertEqual(len([o for o in L.orders_ if not o["reduce_only"]]), 2)   # levels 2 and 3 now

    def test_tp_close_cancels_leftovers_and_books(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            clock.t += 5
            both(d, L, S, 98.3)   # SHORT reaches its TP (1.6 % below)
            self.assertEqual(S.size, 0)
            self.assertEqual(S.orders_, [])
            self.assertEqual(d.sides["S"]["tp"], 1)
            self.assertGreater(d.sides["S"]["pnl"], 0)
            clock.t += 30
            d.tick()   # after the cooldown the SHORT opens again
            self.assertLess(S.size, 0)

    def test_stop_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            px = 100.0
            while px > 84:
                px -= 1.0
                clock.t += 4
                both(d, L, S, px)
                if d.sides["L"]["stops"]:
                    break
            self.assertEqual(d.sides["L"]["stops"], 1)
            self.assertLess(d.sides["L"]["pnl"], 0)
            self.assertEqual([o for o in L.orders_ if not o["reduce_only"] and o.get("side") == "buy" and d.sides["L"]["open"] is False], [])

    def test_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"ceiling": 100})
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(L.size, 0)
            self.assertIn("सीमा", d.sides["L"]["block"])
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=15, range=20), "S": dict(lev=15, range=20)}})
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(L.size, 0)
            self.assertIn("घाटा", d.sides["L"]["block"])   # B681: 15x/20% is no longer refused for liquidation, only for the loss cap
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            L.bal = S.bal = 100.0   # less than the $190 the 10 averages need
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(L.size, 0)
            self.assertIn("पैसा कम", d.sides["L"]["block"])

    def test_warning_manual_does_not_close_auto_does(self):
        for mode, closes in (("mode_manual", False), ("mode_auto", True)):
            with tempfile.TemporaryDirectory() as tmp:
                d, L, S, clock = make(tmp, {"rest_avg": 1})
                cmd(tmp, "demo_on")
                d.tick()
                cmd(tmp, mode)
                d.tick()
                px = 100.0
                for _ in range(13):
                    px = max(px - 1.0, 90.0)   # 10 % of the 15 % range = 67 % used, then it stays there
                    clock.t += 30
                    both(d, L, S, px)
                w = d.sides["L"].get("warn") or {}
                if closes:
                    self.assertEqual(L.size, 0)
                else:
                    self.assertTrue(w.get("why"))
                    self.assertGreater(L.size, 0)

    def test_close_all_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            cmd(tmp, "close_all")
            d.tick()
            self.assertEqual((L.size, S.size, L.orders_, S.orders_), (0, 0, [], []))
            self.assertFalse(d.demo_on)

    def test_compare_line_uses_shared_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            pf = os.path.join(tmp, "crypto_state.json")
            json.dump({"coins": [{"coin": "SOL", "px": 60.0}]}, open(pf, "w"))
            clock = Clock()
            L, S = FakeDelta("L"), FakeDelta("S")
            d = dd.Demo(tmp, {"L": L, "S": S}, now=clock, price_file=pf)
            cmd(tmp, "demo_on")
            d.tick()
            self.assertTrue(d.cmp["L"]["qty"] > 0 and d.cmp["S"]["qty"] > 0)
            json.dump({"coins": [{"coin": "SOL", "px": 59.0}]}, open(pf, "w"))   # SHORT +1.67 % -> fixed TP books
            clock.t += 5
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertEqual(st["cmp"]["S"]["tp"], 1)

    def test_p5_paper_line_runs_without_demo_and_counts_funding(self):
        with tempfile.TemporaryDirectory() as tmp:
            pf = os.path.join(tmp, "crypto_state.json")
            json.dump({"coins": [{"coin": "SOL", "px": 60.0, "fund": 0.01, "spread": 0.02}]}, open(pf, "w"))
            clock = Clock()
            d = dd.Demo(tmp, {"L": None, "S": None}, now=clock, price_file=pf)
            d.tick()                                   # Demo off, no keys: the 5x/30 line still opens both sides
            self.assertTrue(d.p5["L"]["qty"] > 0 and d.p5["S"]["qty"] > 0)
            self.assertEqual(d.cmp, {})                # the Demo comparison line waits for the Demo
            clock.t += 8 * 3600
            d.tick()                                   # next 8-hour slot: long pays, short receives
            self.assertLess(d.p5["L"]["fund"], 0)
            self.assertGreater(d.p5["S"]["fund"], 0)
            json.dump({"coins": [{"coin": "SOL", "px": 58.0, "fund": 0.01}]}, open(pf, "w"))
            clock.t += 5
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            p = st["p5"]
            self.assertEqual(p["cf"]["lev"], 5)
            self.assertGreaterEqual(p["tp"], 1)
            self.assertLessEqual(p["worst"], 0)
            self.assertGreater(p["fees"], 0)
            self.assertIn("open_margin", p)
            book = [json.loads(x) for x in open(os.path.join(tmp, "trades.jsonl"))]   # append-only book of every close
            self.assertTrue(any(r["line"] == "p5" for r in book))
            d2 = dd.Demo(tmp, {"L": None, "S": None}, now=clock, price_file=pf)   # kept across a restart
            self.assertEqual(d2.p5_since, p["since"])

    def test_backup_patch_adds_records_never_keys(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ops"))
        import backup_b676_patch as b6
        import backup_b677_patch as b7
        base = ('import glob as _g\nFILES = []\nPRIV = "/p"\nRUNTIME = "/r"\n'
                'def put(name, raw):\n    c = 200\n    data = raw\n    print(("OK " if c in (200, 201) else "FAIL %s " % c) + name, len(data))\n'
                'for f, d in FILES:\n    p = os.path.join(d, f)\n    if os.path.isfile(p): put(f, open(p, "rb").read())\n    else: print("MISSING", p)\n')
        s6 = b6.patch(base)
        self.assertIsNotNone(s6)
        s7 = b7.patch(s6)
        self.assertIn("delta-demo/trades.jsonl", s7)
        self.assertNotIn("keys", s7.split(b7.MARK)[1].split("\n")[1])
        self.assertNotIn("inbox", s7)
        compile(s7, "x", "exec")
        self.assertIsNone(b7.patch(s7))          # applied once
        self.assertIsNone(b7.patch(base))        # unknown shape: no change

    def test_key_problems_in_hindi_and_one_bad_side_does_not_stop_the_other(self):
        self.assertIn("IP", dd.key_problem("ip_not_whitelisted_for_api_key"))
        self.assertIn("ग़लत", dd.key_problem("HTTP_401 invalid_api_key"))
        self.assertIn("Trading", dd.key_problem("HTTP_403 UnauthorizedApiAccess"))
        self.assertIn("secret", dd.key_problem("Signature Mismatch"))
        self.assertIn("secret", dd.key_problem("HTTP_401 Signature Mismatch"))   # B681: the 401 no longer hides a wrong secret
        self.assertIn("नहीं पहचानता", dd.key_problem("HTTP_401 invalid_api_key"))
        self.assertIn("घड़ी", dd.key_problem("HTTP_401 expired_signature"))
        self.assertIn("ग़लत", dd.key_problem("HTTP_401"))
        self.assertIsNone(dd.key_problem("insufficient_margin"))
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)

            def bad(*a, **k):
                raise dd.DeltaError("HTTP_401 invalid_api_key")
            L.position = bad
            cmd(tmp, "demo_on")
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertIn("ग़लत", st["sides"]["L"]["key_err"])
            self.assertIsNone(st["sides"]["S"]["key_err"])
            self.assertNotEqual(S.size, 0)         # SHORT still opened

    def test_same_key_on_both_sides_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            L._key = S._key = "samekey123"
            cmd(tmp, "demo_on")
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertIn("एक ही key", st["sides"]["L"]["key_err"])
            self.assertEqual((L.size, S.size), (0, 0))

    def test_inr_wallet_is_read_in_usd(self):
        c = dd.Client("k1234567", "s1234567")
        c.request = lambda *a, **k: [{"asset_symbol": "INR", "balance": "12750", "available_balance": "8500"}]
        b = c.balance()
        self.assertAlmostEqual(b["total"], 150.0, places=2)
        self.assertAlmostEqual(b["avail"], 100.0, places=2)
        c.request = lambda *a, **k: [{"asset_symbol": "USD", "balance": "150", "available_balance": "100"}]
        self.assertAlmostEqual(c.balance()["total"], 150.0)

    def test_two_keys_of_one_account_are_refused_before_any_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            bl, bs = L.balance, S.balance
            L.balance = lambda: dict(bl(), uid="555")
            S.balance = lambda: dict(bs(), uid="555")
            cmd(tmp, "demo_on")
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertIn("एक ही खाते (id 555)", st["sides"]["L"]["key_err"])
            self.assertEqual((L.size, S.size, L.orders_, S.orders_), (0, 0, [], []))
            S.balance = lambda: dict(bs(), uid="777")
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertEqual(st["sides"]["S"]["uid"], "777")
            self.assertIsNone(st["sides"]["L"]["key_err"])

    # ---------- B681: range on a running trade + safety
    def test_b681_money_based_wide_range_adds_margin(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=15, range=20), "S": dict(lev=15, range=20, on=False)}, "trade_loss_cap": 500})
            L.model_margin, L.lev = True, 15
            cmd(tmp, "demo_on")
            d.tick()
            self.assertGreater(L.size, 0)                       # $1000 in the account carries 15x / 20 %
            for px in (98, 96, 94, 92, 90, 88, 86, 84):
                clock.t += 5
                both(d, L, S, px)
            self.assertGreater(L.margin_calls, 0)               # spare money moved into the position so the stop comes first
            self.assertGreater(d.sides["L"]["margin_added"], 0)
            self.assertTrue(any(o.get("stop_order_type") for o in L.orders_))

    def test_b681_range_change_on_running_trade(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=15), "S": dict(lev=10, range=15, on=False)}, "trade_loss_cap": 500})
            cmd(tmp, "demo_on")
            d.tick()
            n0 = L.size
            settings = json.load(open(os.path.join(tmp, "settings.json")))
            settings["sides"]["L"].update(range=25, lev=15)     # wider range and a new leverage while the trade runs
            json.dump(settings, open(os.path.join(tmp, "settings.json"), "w"))
            clock.t += 5
            both(d, L, S, 100)
            stops = [o for o in L.orders_ if o.get("stop_order_type")]
            self.assertEqual(len(stops), 1)
            self.assertAlmostEqual(float(stops[0]["stop_price"]), 75.0, places=2)   # new stop from the first entry, one only
            self.assertEqual(d.sides["L"]["lev"], 10)            # leverage of the running trade unchanged
            self.assertEqual(d.sides["L"]["widened"], 1)
            self.assertEqual(L.size, n0)
            # narrowing past the price: the owner confirmed on the page, the side closes at once
            settings["sides"]["L"].update(range=5)
            json.dump(settings, open(os.path.join(tmp, "settings.json"), "w"))
            clock.t += 5
            both(d, L, S, 94)
            clock.t += 5
            both(d, L, S, 94)
            self.assertEqual(L.size, 0)

    def test_b681_widening_past_the_loss_cap_waits_for_second_yes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=10), "S": dict(lev=10, range=10, on=False)}, "trade_loss_cap": 100})
            cmd(tmp, "demo_on")
            d.tick()
            settings = json.load(open(os.path.join(tmp, "settings.json")))
            settings["sides"]["L"].update(range=30)
            json.dump(settings, open(os.path.join(tmp, "settings.json"), "w"))
            clock.t += 5
            both(d, L, S, 100)
            self.assertEqual(d.sides["L"]["range_now"], 10)
            self.assertIn("दूसरी हाँ", d.sides["L"]["hold_why"])
            settings["cap_ok"] = True
            json.dump(settings, open(os.path.join(tmp, "settings.json"), "w"))
            clock.t += 5
            both(d, L, S, 100)
            self.assertEqual(d.sides["L"]["range_now"], 30)

    def test_b681_stop_that_cannot_be_placed_closes_the_side(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            L.fail_stop = True
            cmd(tmp, "demo_on")
            d.tick()
            clock.t += 5
            both(d, L, S, 100)
            self.assertEqual(L.size, 0)
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertTrue(any("स्टॉप नहीं लगा" in e[1] if isinstance(e, (list, tuple)) else "स्टॉप नहीं लगा" in str(e) for e in st["events"]))

    def test_b681_doubled_stop_is_removed_and_stale_price_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            st0 = [o for o in L.orders_ if o.get("stop_order_type")][0]
            L.orders_.append(dict(st0, id=999))
            clock.t += 5
            both(d, L, S, 100)
            self.assertEqual(len([o for o in L.orders_ if o.get("stop_order_type")]), 1)
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            L.ticker = S.ticker = lambda: {"mark_price": "100", "timestamp": str(int((clock.t - 600) * 1e6))}
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual(L.size, 0)
            self.assertIn("पुराना", d.sides["L"]["block"])

    def test_b681_total_loss_limit_stops_new_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"total_loss": 50})
            d.sides["L"]["pnl"], d.sides["S"]["pnl"] = -30.0, -25.0
            cmd(tmp, "demo_on")
            d.tick()
            self.assertEqual((L.size, S.size), (0, 0))
            self.assertIn("कुल घाटा", d.sides["L"]["block"])

    def test_b681_ladder_loss_numbers(self):
        anm = dd.clean_side({"lev": 15, "range": 35, "max_avg": 10, "base": 15, "avg": 11})
        self.assertAlmostEqual(dd.ladder_loss(anm)["loss"], 587, delta=3)
        self.assertGreater(dd.ladder_loss(anm)["extra"], 0)
        self.assertEqual(dd.ladder_loss(dd.clean_side({"lev": 15, "range": 10, "max_avg": 10}))["extra"], 0)

    def test_b681_paper_topup_keeps_stop_before_liquidation(self):
        import crypto_engine as ce
        cfg = {"lev": 15, "base": 15.0, "avg": 11.0, "mult": 1.1, "max_avg": 10, "steps": [30 / 10.5], "tp_floor": 1.6, "tp_target": 1.6,
               "part_tp": 0.0, "cooldown": 15, "guard": False, "stop_pct": 30, "fee_pct": 0.059, "wallet_side": 650.0, "fixed_tp": True}
        res = {}
        for topup in (False, True):
            sd, t = ce.new_side("L", 650.0), 1000
            out = []
            for i in range(400):
                px = 100 * (1 - 0.29 * i / 399)
                ce.step_side(sd, px, t, dict(cfg, topup=topup), {"may_open": i == 0, "slip": 0.0}, out, "SOL", "x")
                t += 60
            res[topup] = (sd["liq"], sd.get("topup", 0.0))
        self.assertEqual(res[False][0], 1)        # without: liquidated before the 30 % stop
        self.assertEqual(res[True][0], 0)         # with spare money moved in: still open, the stop decides
        self.assertGreater(res[True][1], 0)

    def test_b681_settings_change_log(self):
        import re
        import textwrap
        import time as _time
        src = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
        m = re.search(r"\n(    def _settings_log\(.*?)\n    @app\.get", src, re.S)
        ns = {"os": os, "json": json, "time": _time}
        exec(textwrap.dedent(m.group(1)), ns)
        self.assertEqual(src.count("_settings_log(_crypto_dir()"), 1)
        self.assertEqual(src.count("_settings_log(_demo_dir()"), 1)
        with tempfile.TemporaryDirectory() as tmp:
            old = {"coin_cfg": {"SOL": {"L": {"stop_pct": 10, "lev": 15}}}}
            new = {"coin_cfg": {"SOL": {"L": {"stop_pct": 15, "lev": 15}}}}
            ns["_settings_log"](tmp, old, new, "phone")
            ns["_settings_log"](tmp, new, new, "phone")            # nothing changed: no line
            ns["_settings_log"](tmp, new, old, "phone")
            rows = [json.loads(x) for x in open(os.path.join(tmp, "settings-log.jsonl"))]
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["changed"], {"coin_cfg.SOL.L.stop_pct": [10, 15]})
            self.assertIn("at", rows[0])

    def test_b681_backup_chain_adds_settings_logs(self):
        sys.path.insert(0, os.path.join(ROOT, "ops"))
        import backup_b676_patch as b6
        import backup_b677_patch as b7
        import backup_b681_patch as b9
        base = ('import glob as _g\nFILES = []\nPRIV = "/p"\nRUNTIME = "/r"\n'
                'def put(name, raw):\n    c = 200\n    data = raw\n    print(("OK " if c in (200, 201) else "FAIL %s " % c) + name, len(data))\n'
                'for f, d in FILES:\n    p = os.path.join(d, f)\n    if os.path.isfile(p): put(f, open(p, "rb").read())\n    else: print("MISSING", p)\n')
        s = b9.patch(b7.patch(b6.patch(base)))
        self.assertIn("crypto/settings-log.jsonl", s)
        self.assertIn("delta-demo/settings-log.jsonl", s)
        self.assertIn("delta-demo/trades.jsonl", s)
        compile(s, "x", "exec")
        self.assertIsNone(b9.patch(s))

    # ---------- B682: four ways to widen a running side
    def test_b681_choice_numbers_at_demo_size(self):
        cf = dd.clean_side({"lev": 15, "range": 10, "max_avg": 10})
        # all 10 averages filled at the 10 % spacing, SOL at 100 -> price now 91, widen to 35 %
        q, cost, last = 0.0, 0.0, 100.0
        st = 10 / 10.5
        q, cost = 10 * 15 / 100.0, 10 * 15.0
        for i in range(10):
            p = last * (1 - st / 100)
            m = 7.5 * 1.1 ** i
            q, cost, last = q + m * 15 / p, cost + m * 15, p
        pos = {"side": "L", "contracts": q, "cv": 1.0, "avg": cost / q, "first": 100.0, "n": 10, "lev": 15, "placed_margin": 130.0}
        ch = dd.range_choices(pos, cf, 91.0, 1000.0, 35, cap=150)
        self.assertAlmostEqual(ch["A"]["need"], 616, delta=15)       # coordinator guessed ~$400: it is ~$610
        self.assertIn("na", ch["B"])                                  # all filled: B cannot lower it
        self.assertGreater(ch["C"]["need"], ch["A"]["need"])          # 5 more averages need more
        self.assertTrue(ch["D"]["fits"] and ch["D"]["part"] == 5)     # $1000 already carries it: smallest part
        tight = dd.range_choices(pos, cf, 91.0, 300.0, 35, cap=150)
        self.assertFalse(tight["A"]["fits"])
        self.assertGreater(tight["A"]["short"], 250)
        self.assertTrue(tight["D"]["fits"])
        self.assertLess(tight["D"]["keep"], q)
        self.assertLess(tight["D"]["booked"], 0)                      # a loss booked now
        self.assertTrue(tight["A"]["over_cap"])

    def test_b681_b_fewer_averages_fit_the_money(self):
        cf = dd.clean_side({"lev": 15, "range": 10, "max_avg": 10})
        pos = {"side": "L", "contracts": 4, "cv": 1.0, "avg": 99.0, "first": 100.0, "n": 3, "lev": 15, "placed_margin": 27.0}
        ch = dd.range_choices(pos, cf, 97.0, 170.0, 35)
        self.assertFalse(ch["A"]["fits"])
        self.assertTrue(ch["B"]["fits"])
        self.assertLess(ch["B"]["avgs"], 10)
        self.assertIn("na", ch["C"])                                  # C only when all are filled

    def test_b681_part_close_reduces_first_and_failure_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=10), "S": dict(lev=10, range=10, on=False)}, "trade_loss_cap": 5000})
            cmd(tmp, "demo_on")
            d.tick()
            for px in (99, 98, 97, 96, 95, 94, 93, 92.5):
                clock.t += 5
                both(d, L, S, px)
            size0 = L.size
            self.assertGreater(size0, 2)
            ch = d.choices_for("L")
            self.assertIn(35, ch)
            # a broken reduce: nothing changes, the old stop stays
            real = L.place

            def bad(pid, size, side, order_type="limit_order", **k):
                if str(k.get("tag") or "").startswith("bkpa"):   # B685: own id per order
                    raise dd.DeltaError("HTTP_400 reduce_failed")
                return real(pid, size, side, order_type=order_type, **k)
            L.place = bad
            cmd(tmp, "plan_L_35_D_50")
            clock.t += 5
            both(d, L, S, 92.5)
            self.assertEqual(L.size, size0)
            self.assertEqual(json.load(open(os.path.join(tmp, "settings.json")))["sides"]["L"]["range"], 10)
            self.assertAlmostEqual(float([o for o in L.orders_ if o.get("stop_order_type")][0]["stop_price"]), 90.0, places=1)
            # working reduce: smaller size first, then one stop for the new size at the new range, then the averages
            L.place = real
            cmd(tmp, "plan_L_35_D_50")
            clock.t += 5
            both(d, L, S, 92.5)
            clock.t += 5
            both(d, L, S, 92.5)
            self.assertLess(L.size, size0)
            stops = [o for o in L.orders_ if o.get("stop_order_type")]
            self.assertEqual(len(stops), 1)
            self.assertEqual(int(stops[0]["size"]), L.size)
            self.assertAlmostEqual(float(stops[0]["stop_price"]), 65.0, places=1)
            self.assertFalse([o for o in L.orders_ if not o.get("reduce_only") and not o.get("stop_order_type")])   # no new averages
            log = [json.loads(x) for x in open(os.path.join(tmp, "settings-log.jsonl"))]
            self.assertEqual(log[-1]["plan"], "D")

    def test_b681_plan_command_is_validated(self):
        self.assertEqual(dd.clean_cmd({"action": "plan_S_30_B"})["action"], "plan_S_30_B")
        self.assertEqual(dd.clean_cmd({"action": "plan_L_35_D_25_cap"})["action"], "plan_L_35_D_25_cap")
        for bad in ("plan_L_40_A", "plan_X_30_A", "plan_L_30_E", "plan_L_30_A;rm"):
            with self.assertRaises(ValueError):
                dd.clean_cmd({"action": bad})

    def test_no_key_never_crashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = dd.Demo(tmp, {"L": None, "S": None})
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertEqual(st["err"], "NO_KEY")
            self.assertFalse(st["sides"]["L"]["key"])


if __name__ == "__main__":
    unittest.main()


class B677PageTests(unittest.TestCase):
    def _page_texts(self, st, draft=None):
        sys.path.insert(0, os.path.join(ROOT, "src"))
        import flet as ft
        import delta_demo_page as dp

        class Page:
            def run_task(self, *a):
                pass

            def open(self, *a):
                pass

        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER")}
        cache = {"demo_state": st}
        if draft:
            cache["demo_draft"] = draft
        p = dp.DemoPanel(ft, Page(), object(), cols, lambda: False, cache=cache)
        p.paint()
        texts, fields = [], []

        def walk(c):
            if isinstance(c, ft.Text):
                texts.append(c.value)
            if isinstance(c, ft.TextField):
                fields.append(c)
            for ch in c._get_children():
                walk(ch)
        walk(p.control)
        return " | ".join(x for x in texts if x), fields, p

    def _state(self, auto=False):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp, {"rest_avg": 1})
            cmd(tmp, "demo_on")
            d.tick()
            px = 100.0
            for _ in range(13):
                px = max(px - 1.0, 90.0)
                clock.t += 30
                both(d, L, S, px)
            st = json.load(open(os.path.join(tmp, "state.json")))
        st["keys"] = {"L": True, "S": False}
        st["age"] = 2
        return st

    def test_page_shows_money_warning_and_hidden_key_boxes(self):
        st = self._state()
        j, fields, p = self._page_texts(st)
        for w in ("DEMO • SOL हेज", "नक़ली पैसा", "खाते में (Delta)", "औसत भरने को चाहिए", "बुरे दौर", "paper 5x/30%", "चालू: DEMO (नक़ली पैसा)", "LIVE (असली पैसा): बंद, ताला लगा", "पैसा मत डालें, काट देना बेहतर", "अभी काटें तो",
                  "स्टॉप तक रुकें तो", "यह तरफ़ अभी काटो", "हाथ से", "अपने-आप", "LONG key: चल रही ✓", "SHORT key: नहीं", "key हटाओ", "paper से तुलना",
                  "सुरक्षित ✓", "एक सौदे की घाटा सीमा", "कुल घाटा सीमा"):
            self.assertIn(w, j)
        self.assertTrue(fields and all(f.password for f in fields))

    def test_b681_page_shows_four_ways_and_greys_the_short_one(self):
        st = self._state()
        st["sides"]["L"]["open"] = True
        st["sides"]["L"]["run_range"] = 15
        st["sides"]["L"]["choices"] = {"35": {
            "A": {"need": 616, "money": 300, "short": 316, "loss": 609, "avg": 94.6, "be_pct": 3.9, "fits": False, "text": "सारे बचे 0 औसत"},
            "B": {"na": "सारे औसत भर चुके: बदलाव से पैसा नहीं घटता, D देखें"},
            "C": {"need": 869, "money": 300, "short": 569, "loss": 854, "avg": 84.2, "be_pct": -7.4, "fits": False, "text": "5 और औसत"},
            "D": {"need": 280, "money": 290, "short": 0, "loss": 275, "avg": 94.6, "be_pct": 3.9, "fits": True, "part": 55, "keep": 5, "booked": -9.5,
                  "text": "55% काटें (6 contract), 5 रखें"}}}
        draft = {"sides": {"L": {"lev": 10, "range": 35, "max_avg": 10}, "S": {"lev": 10, "range": 15, "max_avg": 10}}, "rest_avg": 2, "day_loss": 40, "ceiling": 600}
        j, _f, p = self._page_texts(st, draft)
        self.assertIn("चार रास्ते", j)
        self.assertIn("A • जैसा है", j)
        self.assertIn("पैसा कम: $316", j)
        self.assertIn("सारे औसत भर चुके", j)
        self.assertIn("D • कुछ हिस्सा काटकर आगे", j)
        self.assertIn("अभी पक्का घाटा -$9.50", j)
        self.assertIn("D चुनें", j)
        self.assertNotIn("A चुनें", j)

    def test_range_the_account_cannot_carry_is_red(self):
        st = self._state()
        st["sides"]["L"]["bal"] = {"total": 150.0, "avail": 150.0}
        draft = {"sides": {"L": {"lev": 15, "range": 30, "max_avg": 10}, "S": {"lev": 10, "range": 15, "max_avg": 10}}, "rest_avg": 2, "day_loss": 40, "ceiling": 600}
        j, _f, p = self._page_texts(st, draft)
        self.assertIn("पैसा कम: $187", j)

    def test_wide_pair_shows_money_margin_and_cap(self):
        st = self._state()
        draft = {"sides": {"L": {"lev": 15, "range": 20, "max_avg": 10}, "S": {"lev": 10, "range": 15, "max_avg": 10}}, "rest_avg": 2, "day_loss": 40, "ceiling": 600}
        j, _f, p = self._page_texts(st, draft)
        self.assertIn("margin +$83 जुड़ेगा", j)               # B681: 15x/20% runs when the account carries it
        self.assertIn("दूसरी बार पूछेगा", j)                  # loss at the stop above the per-trade cap
        self.assertIn("लीवरेज 10x → 15x (खुला सौदा अपना रखेगा)", j)
        self.assertIn("LONG अभी से: स्टॉप 15% → 20% (पहली entry से)", j)


def _layout_faults(ft, ctrl):
    """Flutter draws its grey error box (no end, in a release build) when an expanding child sits in a Column or a wrapping Row.
    Expand is only safe as a direct child of a plain (non-wrapping) Row."""
    out = []

    def walk(c, path):
        is_row = isinstance(c, ft.Row)
        wrap = is_row and bool(getattr(c, "wrap", False))
        for k in c._get_children():
            if getattr(k, "expand", None) and (not is_row or wrap):
                out.append("%s/%s%s>%s" % (path, type(c).__name__, "(wrap)" if wrap else "", type(k).__name__))
            walk(k, path + "/" + type(c).__name__)
    walk(ctrl, "")
    return out


class B677HotfixPageStates(B677PageTests):
    """B677 hotfix (24 Dec, phone 1385): the LONG card drew one endless grey block with no key and no trade."""

    def _panel(self, st, draft=None):
        sys.path.insert(0, os.path.join(ROOT, "src"))
        import flet as ft
        import delta_demo_page as dp

        class Page:
            def run_task(self, *a):
                pass

            def open(self, *a):
                pass
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "CALL", "PUT")}
        cache = {"demo_state": st}
        if draft:
            cache["demo_draft"] = draft
        p = dp.DemoPanel(ft, Page(), object(), cols, lambda: False, cache=cache)
        p.paint()
        return ft, p

    def _states(self):
        side = lambda **k: dict({"cf": {"lev": 15, "range": 10, "max_avg": 10}, "bal": {"total": 0}, "need": 129.5, "spare": -129.5, "open": False}, **k)
        nokey = {"demo_on": False, "keys": {"L": False, "S": False}, "age": 7, "err": "NO_KEY", "settings": {}, "sides": {"L": side(), "S": side()}}
        one = json.loads(json.dumps(nokey)); one["keys"]["L"] = True; one["sides"]["L"]["bal"] = {"total": 100.0}
        both_k = json.loads(json.dumps(nokey)); both_k["keys"] = {"L": True, "S": True}; both_k["demo_on"] = True
        open_one = self._state()
        stale = {"sides": {"L": {"cf": None, "bal": None, "need": None, "spare": None, "open": True, "n": None, "warn": {"why": ["x"]}}, "S": None}, "stale_reason": "timeout"}
        return {"empty": {}, "reason_only": {"reason": "DEMO_NOT_RUNNING"}, "no_key": nokey, "one_key": one, "keys_no_trade": both_k,
                "one_side_open_with_warning": open_one, "stale_or_missing_fields": stale}

    def test_no_card_can_draw_the_endless_grey_box(self):
        wide = {"sides": {"L": {"lev": 15, "range": 35, "max_avg": 10}, "S": {"lev": 10, "range": 5, "max_avg": 12}}, "rest_avg": 2, "day_loss": 40, "ceiling": 600,
                "trade_loss_cap": 100, "total_loss": 100}
        four = self._state()
        four["sides"]["L"].update({"open": True, "run_range": 15, "choices": {"35": {
            "A": {"need": 616, "money": 300, "short": 316, "loss": 609, "avg": 94.6, "be_pct": 3.9, "fits": False, "text": "a"},
            "B": {"na": "x"}, "C": {"need": 869, "money": 300, "short": 569, "loss": 854, "avg": 84.2, "be_pct": -7.4, "fits": False, "text": "c"},
            "D": {"need": 280, "money": 290, "short": 0, "loss": 275, "avg": 94.6, "be_pct": 3.9, "fits": True, "part": 55, "keep": 5, "booked": -9.5, "text": "d"}}},
            "widened": 1, "margin_added": 20.0, "short": 15.0, "hold_why": "x"})
        cases = [(n, st, None) for n, st in self._states().items()] + [(n + "+wide_draft", st, wide) for n, st in self._states().items()] + [("b682_four_ways", four, wide)]
        for name, st, draft in cases:
            ft, p = self._panel(st, draft)
            self.assertEqual(_layout_faults(ft, p.control), [], name)

    def test_no_key_page_reaches_the_short_card_and_key_box(self):
        st = self._states()["no_key"]
        j, fields, _p = self._page_texts(st)
        for w in ("LONG", "SHORT", "खुला नहीं", "Demo key जोड़ें", "LONG key भेजें", "SHORT key भेजें", "Demo चालू करो"):
            self.assertIn(w, j)
        self.assertEqual(len(fields), 10)   # B693: 2 SOL keys + the 3 rule accounts' keys, key and secret each

    def test_a_card_that_fails_shows_one_small_line(self):
        st = self._states()["no_key"]
        ft, p = self._panel(st)
        p.side_card = lambda *_a: (_ for _ in ()).throw(ValueError("x"))
        p.paint()
        texts = []

        def walk(c):
            if isinstance(c, ft.Text):
                texts.append(c.value)
            for k in c._get_children():
                walk(k)
        walk(p.control)
        self.assertEqual(texts.count("यह हिस्सा नहीं दिख पाया"), 2)
        self.assertIn("Demo key जोड़ें", texts)


class B681KeyBoxStaysOpen(B677HotfixPageStates):
    """B681 (owner 24 Dec 19:52 "पेज रुक नहीं रहा है ... बार बार हिडन हो जा रहा है"): the key fold closed at every 5-s repaint once both keys were attached"""

    def test_open_type_half_a_key_three_repaints(self):
        st = self._states()["keys_no_trade"]
        ft, p = self._panel(st)
        tile = p.folds["keys"]
        self.assertFalse(tile.initially_expanded)   # both keys attached: starts closed
        tile.on_change(type("E", (), {"data": "true"})())   # the user opens it
        f = p.key_fields["S"][0]
        f.on_focus(None)
        f.value = "abc123"   # half a key
        status = p._keys_status.controls
        st2 = json.loads(json.dumps(st)); st2["sides"]["S"]["key_err"] = "नई गड़बड़"
        for _ in range(3):
            p.state = st2
            p.paint()
        self.assertIs(p.folds["keys"], tile)
        self.assertIn(tile, p.live.controls)
        self.assertTrue(p.cache["demo_fold_keys"])
        self.assertIs(p.key_fields["S"][0], f)
        self.assertEqual(f.value, "abc123")
        self.assertTrue(p.key_focus)
        self.assertIs(p._keys_status.controls, status)   # not rebuilt while typing
        f.on_blur(None)
        f.value = ""
        p.paint()
        self.assertTrue(any("नई गड़बड़" in (getattr(x, "value", "") or "") for x in p._keys_status.controls))

    def test_settings_fold_is_made_once_and_remembers(self):
        st = self._states()["keys_no_trade"]
        ft, p = self._panel(st)
        tile = p.folds["settings"]
        tile.on_change(type("E", (), {"data": "true"})())
        for _ in range(3):
            p.paint()
        self.assertIs(p.folds["settings"], tile)
        self.assertTrue(p.cache["demo_fold_settings"])
        # a new panel (page opened again) opens it the same way
        import delta_demo_page as dp
        p2 = dp.DemoPanel(ft, p.page, object(), p.c, lambda: False, cache=p.cache)
        p2.paint()
        self.assertTrue(p2.folds["settings"].initially_expanded)


class B685KeyState(unittest.TestCase):
    """B685 (owner 24 Dec 20:23 "दोनों की डिलीट कर दी है, तब भी दोनों की दिखा रहा है"): the page shows each key's real state"""

    def test_refused_key_drops_old_id_and_money(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            bl = L.balance
            L.balance = lambda: dict(bl(), uid="555")
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertEqual((st["sides"]["L"]["key_state"], st["sides"]["L"]["uid"]), ("ok", "555"))
            def gone():
                raise dd.DeltaError("HTTP_401 invalid_api_key")   # the user deleted the key on Delta
            L.balance = gone
            clock.t += 10
            d.tick()
            st = json.load(open(os.path.join(tmp, "state.json")))
            self.assertEqual(st["sides"]["L"]["key_state"], "refused")
            self.assertIsNone(st["sides"]["L"]["uid"])
            self.assertIsNone(st["sides"]["L"]["bal"])
            self.assertEqual(st["sides"]["S"]["key_state"], "ok")

    def test_no_key_and_silent_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            d.clients["S"] = None
            d.tick()
            self.assertEqual((d.key_state("L"), d.key_state("S")), ("ok", "none"))
            clock.t += 300   # no answer for 5 minutes
            self.assertEqual(d.key_state("L"), "wait")

    def test_page_words(self):
        sys.path.insert(0, os.path.join(ROOT, "src"))
        import delta_demo_page as dp
        w = dp.DemoPanel.key_word
        st = {"keys": {"L": True, "S": False}, "sides": {"L": {"key_state": "refused"}, "S": {"key_state": "ok"}}}
        self.assertEqual(w(None, st, "L"), "सहेजी है, पर Delta नहीं मान रहा")
        self.assertEqual(w(None, st, "S"), "नहीं")   # key file has none any more
        self.assertTrue(w(None, {"keys": {"L": True}, "sides": {"L": {"key_state": "ok"}}}, "L").startswith("चल रही ✓"))
        self.assertEqual(w(None, {"keys": {"L": True}, "sides": {"L": {}}}, "L"), "सहेजी है, Delta के जवाब का इंतज़ार")

    def test_key_helper_removes_one_side_only(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("keymove", os.path.join(ROOT, "ops", "delta_demo_keymove.py"))
        km = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(km)
        with tempfile.TemporaryDirectory() as tmp:
            km.INBOX, km.ETC = tmp, os.path.join(tmp, "etc")
            km.ENV = os.path.join(km.ETC, "keys.env")
            os.makedirs(km.ETC)
            with open(km.ENV, "w") as f:
                f.write("DELTA_DEMO_L_KEY=aaaaaaaa1\nDELTA_DEMO_L_SECRET=bbbbbbbb1\nDELTA_DEMO_S_KEY=cccccccc1\nDELTA_DEMO_S_SECRET=dddddddd1\n")
            with open(os.path.join(tmp, "inbox-L.json"), "w") as f:
                json.dump({"side": "L", "remove": True}, f)
            calls = []
            real_chown, real_run = km.os.chown, km.subprocess.run
            km.os.chown = lambda *a: None
            km.subprocess.run = lambda *a, **k: calls.append(a)
            try:
                km.main()
            finally:
                km.os.chown, km.subprocess.run = real_chown, real_run
            env = open(km.ENV).read()
            self.assertNotIn("DELTA_DEMO_L_", env)
            self.assertIn("DELTA_DEMO_S_KEY=cccccccc1", env)
            self.assertFalse(os.path.exists(os.path.join(tmp, "inbox-L.json")))
            self.assertEqual(json.load(open(os.path.join(tmp, "keys-flag.json")))["L"], False)
            self.assertTrue(calls)   # Demo service restarted so it drops the key


class B685PageKeepsGoing(B677HotfixPageStates):
    """B685 (owner 24 Dec 20:28 "डेमो पेज बार बार हिडन हो जा रहा है और पेज अप टू डेट नहीं हो रहा है"): the 5-s loop must not die, must restart
    when it did, must hold still while text is selected, and the open parts must survive an app restart"""

    def _run(self, p, coro_fn, seconds=0.5):
        import asyncio as aio
        import delta_demo_page as dp
        real = dp.asyncio

        class Fast:
            to_thread = staticmethod(aio.to_thread)

            @staticmethod
            async def sleep(_t):
                await real.sleep(0.001)
        tasks = []
        p.page.run_task = lambda fn, *a: tasks.append(aio.ensure_future(fn(*a)))

        async def main():
            await coro_fn()
            await real.sleep(seconds)
            for t in tasks:
                t.cancel()
        dp.asyncio = Fast
        try:
            real.run(main())
        finally:
            dp.asyncio = real

    def _gw(self, st, fail_first=0):
        class GW:
            connected = True
            calls = 0

            def demo_state(self):
                GW.calls += 1
                if GW.calls <= fail_first:
                    raise RuntimeError("drop")
                return json.loads(json.dumps(st))
        return GW()

    def test_loop_waits_for_a_slow_page_build_and_survives_errors(self):
        st = self._states()["keys_no_trade"]
        ft, p = self._panel(st)
        shown = {"v": False}
        p.visible = lambda: shown["v"]
        p.gw = self._gw(st, fail_first=2)
        p.paint = lambda real=p.paint: real()
        orig_refresh = p.refresh
        boom = {"n": 0}

        async def flaky():
            boom["n"] += 1
            if boom["n"] == 1:
                raise ValueError("one bad round")
            await orig_refresh()
        p.refresh = flaky

        async def go():
            p.running = True
            p.page.run_task(p.loop)
            import asyncio as aio
            await aio.sleep(0.05)
            shown["v"] = True   # the page counts as shown only now (slow build)
        self._run(p, go)
        self.assertGreater(boom["n"], 3)   # went on after the error
        self.assertGreater(p.last_ok, 0)

    def test_revive_restarts_a_stopped_loop_once(self):
        st = self._states()["keys_no_trade"]
        ft, p = self._panel(st)
        p.visible = lambda: True
        p.gw = self._gw(st)

        async def go():
            self.assertTrue(p.revive())
            self.assertFalse(p.revive())   # already running: no second loop
        self._run(p, go, 0.2)
        self.assertEqual(p.revived, 1)
        p.running = False
        p.visible = lambda: False
        self.assertFalse(p.revive())   # not on screen: nothing to start

    def test_selected_text_holds_the_screen(self):
        st = self._states()["keys_no_trade"]
        ft, p = self._panel(st)
        held = {"v": True}
        p.hold = lambda: held["v"]
        p.gw = self._gw(dict(st, age=99))
        before = list(p.live.controls)

        async def go():
            await p.refresh()
        self._run(p, go, 0.01)
        self.assertEqual(p.live.controls, before)   # not repainted while text is selected
        self.assertEqual(p.state.get("age"), 99)    # but the data is kept
        held["v"] = False
        self._run(p, go, 0.01)
        self.assertNotEqual(p.live.controls, before)

    def test_copy_page_has_text_but_never_keys(self):
        st = self._states()["no_key"]
        ft, p = self._panel(st)
        p.key_fields["L"][0].value = "SECRETKEY123"
        got = {}
        p.page.set_clipboard = lambda t: got.setdefault("t", t)
        p.snack = lambda *_a: None
        p.copy_page()
        self.assertIn("DEMO • SOL हेज", got["t"])
        self.assertIn("SHORT", got["t"])
        self.assertNotIn("SECRETKEY123", got["t"])

    def test_open_parts_saved_for_an_app_restart(self):
        st = self._states()["keys_no_trade"]
        ft, p = self._panel(st)
        saved = {}
        p.on_fold = lambda k, v: saved.__setitem__(k, v)
        p.folds["keys"].on_change(type("E", (), {"data": "true"})())
        self.assertEqual(saved, {"demo_fold_keys": True})
        import delta_demo_page as dp
        p2 = dp.DemoPanel(ft, p.page, object(), p.c, lambda: False, cache=dict(saved))   # main seeds the cache from prefs
        p2.paint()
        self.assertTrue(p2.folds["keys"].initially_expanded)

    def test_main_wires_restart_resume_and_ota(self):
        src = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        self.assertIn("if current[0] not in (0,1,2,4,CRYPTO_PAGE):current[0]=0", src)
        self.assertIn("crypto_watch(True)", src)
        self.assertIn("page.run_task(crypto_watch_loop)", src)
        self.assertIn('if current[0]==CRYPTO_PAGE and "demo" in (crypto_cache.get("one_open") or ()):', src)   # B735: while the Demo part is open
        self.assertIn("demo_cache,hold=screen_hold)", src)   # B687: no open state kept over an app restart
        self.assertIn('prefs.pop("demo_folds",None)', src)


class B685RestartWithOpenTrade(unittest.TestCase):
    def test_service_restart_keeps_the_open_trade_and_its_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            d, L, S, clock = make(tmp)
            cmd(tmp, "demo_on")
            d.tick()
            for px in (99.0, 98.0, 97.5):
                clock.t += 30
                both(d, L, S, px)
            size, orders = L.size, sorted(o["id"] for o in L.orders_)
            self.assertTrue(size > 0 and orders)
            d2 = dd.Demo(tmp, {"L": L, "S": S}, now=clock)   # the install restarts the service
            clock.t += 5
            d2.tick()
            self.assertEqual(L.size, size)
            self.assertTrue(set(orders) & {o["id"] for o in L.orders_})   # the resting stop / TP / averages are kept, not all redone
            self.assertEqual(sum(1 for o in L.orders_ if o.get("stop_order_type")), 1)   # still exactly one stop
            self.assertTrue(d2.demo_on)


class B685OrderIds(unittest.TestCase):
    """B685 (24 Dec 20:41, Demo page: "HTTP_400 duplicate_client_order_id"; LONG 3 orders, SHORT never opened)"""

    def _run(self, path, cfg=None, partial=False):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, dict({"sides": {"L": dict(lev=15, range=10, max_avg=8), "S": dict(lev=15, range=10, max_avg=8)}, "rest_avg": 2}, **(cfg or {})))
        L.partial = S.partial = partial
        cmd(tmp, "demo_on")
        d.tick()
        seen = []
        for px in path:
            clock.t += 30
            both(d, L, S, px)
            seen.append(self._check(d, L))
        return d, L, S, clock, tmp, seen

    def _check(self, d, L):
        stops = [o for o in L.orders_ if o.get("stop_order_type")]
        if L.size:
            self.assertEqual(len(stops), 1, "exactly one stop")
            self.assertEqual(int(stops[0]["size"]), abs(L.size), "the stop covers the whole position")
        ids = [o["client_order_id"] for o in L.orders_]
        self.assertEqual(len(ids), len(set(ids)))
        return d.sides["L"]["n"]

    def test_fills_of_one_two_and_eight_averages_keep_one_full_stop(self):
        d, L, S, clock, tmp, seen = self._run([99.5, 98.8, 98.0, 97.6, 96.5, 95.3, 94.2, 93.1, 92.0, 90.9])
        self.assertGreaterEqual(max(seen), 1)
        self.assertIn(1, seen)
        self.assertIn(2, seen)
        self.assertEqual(max(seen), 8)
        self.assertTrue(S.size < 0)   # SHORT opened in the very first loop too
        self.assertFalse(d.sides["L"].get("order_err"))

    def test_partial_fills(self):
        d, L, S, clock, tmp, seen = self._run([98.8, 98.8, 97.6, 97.6, 96.5, 96.5], partial=True)
        self.assertGreaterEqual(max(seen), 2)
        levels = sorted(float(o["limit_price"]) for o in L.orders_ if not o.get("reduce_only") and not o.get("stop_order_type"))
        self.assertEqual(len(levels), len(set(levels)))   # never two orders on one level (no overfill)

    def test_tp_then_a_new_trade_gets_new_ids(self):
        d, L, S, clock, tmp, seen = self._run([99.3, 101.5, 102.5])
        self.assertGreaterEqual(d.sides["L"]["tp"], 1)
        clock.t += 400   # past the cooldown
        both(d, L, S, 102.5)
        clock.t += 30
        both(d, L, S, 102.4)
        self.assertTrue(L.size > 0)   # the second trade opened (its open order had its own id)
        self._check(d, L)

    def test_one_refused_average_never_stops_the_rest_or_the_other_side(self):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=15, range=10, max_avg=8), "S": dict(lev=15, range=10, max_avg=8)}, "rest_avg": 2})
        real = L.place
        n = {"k": 0}

        def picky(pid, size, side, order_type="limit_order", limit_price=None, **k):
            if limit_price is not None and not k.get("reduce_only") and not k.get("stop_type"):
                n["k"] += 1
                if n["k"] == 1:
                    raise dd.DeltaError("HTTP_400 some_order_error")
            return real(pid, size, side, order_type=order_type, limit_price=limit_price, **k)
        L.place = picky
        cmd(tmp, "demo_on")
        d.tick()
        self.assertTrue(L.size > 0 and S.size < 0)
        self.assertEqual(sum(1 for o in L.orders_ if o.get("stop_order_type")), 1)
        self.assertTrue(any("औसत" in e and "नहीं लगा" in e for e in d.events))
        clock.t += 30
        both(d, L, S, 100.0)
        self.assertEqual(len([o for o in L.orders_ if not o.get("reduce_only") and not o.get("stop_order_type")]), 2)   # retried next loop

    def test_refused_bigger_stop_keeps_the_old_one_and_adds_no_average(self):
        d, L, S, clock, tmp, seen = self._run([99.3])
        size0 = L.size
        L.fail_stop = True
        clock.t += 30
        both(d, L, S, 98.6)   # an average fills: the bigger stop is refused
        stops = [o for o in L.orders_ if o.get("stop_order_type")]
        self.assertEqual(len(stops), 1)
        self.assertLess(int(stops[0]["size"]), L.size)   # the old one stays
        self.assertIn("नया औसत नहीं", d.sides["L"]["stop_part"])
        self.assertTrue(L.size > size0)
        st = json.load(open(os.path.join(tmp, "state.json")))
        self.assertEqual(L.size, abs(L.size))
        L.fail_stop = False
        clock.t += 30
        both(d, L, S, 98.6)
        self._check(d, L)
        self.assertEqual(d.sides["L"]["stop_part"], "")

    def test_install_takes_over_an_open_trade_from_the_old_ids(self):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=15, range=10, max_avg=8), "S": dict(lev=15, range=10, max_avg=8)}, "rest_avg": 2})
        L.strict_ids = S.strict_ids = False
        cmd(tmp, "demo_on")
        d.tick()
        for o in L.orders_:   # the orders the released build left on Delta: one id per kind
            o["client_order_id"] = {"stop_loss_order": "bk-stop"}.get(o.get("stop_order_type"), "bk-tp" if o.get("reduce_only") else "bk-avg")
        L.orders_ = [o for o in L.orders_ if o["client_order_id"] != "bk-avg"][:2] + [o for o in L.orders_ if o["client_order_id"] == "bk-avg"][:1]
        L.used_ids = {"bk-open", "bk-stop", "bk-tp", "bk-avg"}
        L.strict_ids = S.strict_ids = True
        size = L.size
        d2 = dd.Demo(tmp, {"L": L, "S": S}, now=clock)   # the new build starts
        clock.t += 5
        both(d2, L, S, 100.0)
        self.assertEqual(L.size, size)   # not closed
        self._check(d2, L)
        self.assertEqual(len([o for o in L.orders_ if not o.get("reduce_only") and not o.get("stop_order_type")]), 2)   # the missing average added



class B685EveryFoldStaysOpen(B677HotfixPageStates):
    def test_every_demo_fold_open_three_repaints(self):
        st = self._state()   # has events, an open side
        ft, p = self._panel(st)
        names = sorted(p.folds)
        self.assertEqual(names, ["events", "keys", "settings", "side_L", "side_S"])
        for n in names:
            p.folds[n].on_change(type("E", (), {"data": "true"})())
        tiles = dict(p.folds)
        for _ in range(3):
            p.paint()
        for n in names:
            self.assertIs(p.folds[n], tiles[n], n)
            self.assertIn(tiles[n], [x for x in p.live.controls] + [y for x in p.live.controls for y in getattr(getattr(x, "content", None), "controls", None) or []], n)   # B735: the sides' folds stand inside their cards
            self.assertTrue(p.cache["demo_fold_" + n], n)
            self.assertTrue(tiles[n].initially_expanded or not n.startswith("side_"), n)
        src = open(os.path.join(ROOT, "src", "delta_demo_page.py"), encoding="utf-8").read()
        self.assertEqual(src.count("ExpansionTile("), 1)   # only inside fold()

    def test_every_crypto_fold_open_three_repaints(self):
        import flet as ft
        import crypto_page
        import test_b623_crypto as t623
        _ft, _p, st = t623.B629Tests()._panel({})
        cols = {k: "#000000" for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE")}
        for kind in ("dash", "hedge", "filter", "metal"):
            cache = {"state": st}
            p = crypto_page.CryptoPanel(ft, object(), object(), cols, lambda: False, cache=cache, kind=kind)
            p.paint()
            for n, tile in list(p.folds.items()):
                tile.on_change(type("E", (), {"data": "true"})())
            tiles = dict(p.folds)
            for _ in range(3):
                p.paint()
            for n, tile in tiles.items():
                self.assertIs(p.folds[n], tile, (kind, n))
                self.assertTrue(cache.get("fold_" + n), (kind, n))
        src = open(os.path.join(ROOT, "src", "crypto_page.py"), encoding="utf-8").read()
        self.assertEqual(src.count("ExpansionTile("), 1)   # only inside fold()



class B685LeverageChip(B677HotfixPageStates):
    """B685 (owner 24 Dec 21:25 "सेटिंग में जाकर लीवरेज बदल रहा हूँ ... 15 का 15 ही रह रहा है"): after a close, Demo off, tap 10x on both sides, apply"""

    def test_tap_10x_shows_and_is_saved(self):
        import asyncio as aio
        st = self._states()["keys_no_trade"]
        st = json.loads(json.dumps(st))
        st["demo_on"] = False
        for s in ("L", "S"):
            st["sides"][s].update(bal={"total": 99.6, "avail": 99.6}, key=True, cf={"on": True, "lev": 15, "range": 10, "max_avg": 8})
        st["settings"] = {"sides": {s: {"on": True, "lev": 15, "range": 10, "max_avg": 8} for s in ("L", "S")}, "rest_avg": 2, "day_loss": 40, "ceiling": 800}
        ft, p = self._panel(st)
        tile = p.folds["settings"]
        saved, msgs = {}, []

        class GW:
            connected = True

            def demo_settings_save(self, body):
                saved["b"] = body
                return {"ok": True}

            def demo_state(self):
                return st
        p.gw = GW()
        p.page.run_task = lambda fn, *a: aio.run(fn(*a))
        p.snack = msgs.append
        p.confirm = lambda title, text, fn: fn()

        def chips(ctrl, out):
            if isinstance(ctrl, ft.Container) and isinstance(ctrl.content, ft.Text) and ctrl.on_click:
                out.append(ctrl)
            for k in ctrl._get_children():
                chips(k, out)
        cs = []
        chips(tile, cs)
        for c in [c for c in cs if c.content.value == "10x"]:
            c.on_click(None)
        cs = []
        chips(p.folds["settings"], cs)
        self.assertIs(p.folds["settings"], tile)
        self.assertEqual([c.content.weight for c in cs if c.content.value == "10x"], [ft.FontWeight.BOLD] * 2)   # the chip shows it inside the fold
        p.ask_apply()
        self.assertEqual([saved["b"]["sides"][s]["lev"] for s in ("L", "S")], [10, 10])
        self.assertIn("सेटिंग लग गई", msgs)


    def test_mixed_leverage_per_side_through_a_stale_refresh(self):
        """owner 24 Dec 21:28: LONG 10x with SHORT 15x did not stay; a refresh right after the save carried the engine's old settings"""
        import asyncio as aio
        st = self._states()["keys_no_trade"]
        st = json.loads(json.dumps(st))
        old = {"sides": {s: {"on": True, "lev": 15, "range": 10, "max_avg": 8} for s in ("L", "S")}, "rest_avg": 2, "day_loss": 40, "ceiling": 800}
        st["settings"] = old
        for s in ("L", "S"):
            st["sides"][s].update(bal={"total": 300.0, "avail": 300.0}, key=True)
        ft, p = self._panel(st)

        files = {}

        class GW:
            connected = True

            def demo_settings_save(self, body):
                files["settings.json"] = dd.clean_settings(body)
                return {"ok": True, "settings": files["settings.json"]}

            def demo_state(self):
                out = json.loads(json.dumps(st))   # the engine has not run yet: its state still holds the old settings
                if files.get("settings.json"):
                    out["settings"] = files["settings.json"]   # B685: the gateway answers with the settings file as saved
                return out
        p.gw = GW()
        p.page.run_task = lambda fn, *a: aio.run(fn(*a))
        p.snack = lambda *_a: None
        p.confirm = lambda title, text, fn: fn()
        p.set_draft("L", "lev", 10)
        p.set_draft("S", "range", 15)
        p.paint()   # a repaint between the taps
        p.set_draft("S", "max_avg", 7)
        j = " | ".join(x.value for x in self._texts(ft, p.control))
        self.assertIn("LONG: लीवरेज चुना 10x, अभी लगा 15x • बदलाव लगाओ दबाएँ", j)
        self.assertIn("SHORT: रेंज चुनी 15%, अभी लगा 10% • औसत चुने 7, अभी लगा 8", j)
        p.ask_apply()
        self.assertEqual((p.draft["sides"]["L"]["lev"], p.draft["sides"]["S"]["lev"]), (10, 15))
        self.assertEqual((p.draft["sides"]["S"]["range"], p.draft["sides"]["S"]["max_avg"]), (15, 7))
        self.assertEqual(p.state["settings"]["sides"]["L"]["lev"], 10)
        j = " | ".join(x.value for x in self._texts(ft, p.control))
        self.assertNotIn("बदलाव लगाओ दबाएँ", j)

    def _texts(self, ft, c, out=None):
        out = [] if out is None else out
        if isinstance(c, ft.Text) and c.value:
            out.append(c)
        for k in c._get_children():
            self._texts(ft, k, out)
        return out



class B687FreshStartAllClosed(B677HotfixPageStates):
    """B687 (owner 24 Dec 22:19): on a fresh app start every Demo part is closed, key boxes empty; during the run they stay as left"""

    def test_fresh_start_closed_running_kept(self):
        st = self._states()["keys_no_trade"]
        ft, p = self._panel(st)
        self.assertEqual({n: t.initially_expanded for n, t in p.folds.items()}, {"keys": False, "settings": False, "side_L": False, "side_S": False})
        p.folds["keys"].on_change(type("E", (), {"data": "true"})())
        p.key_fields["L"][0].value = "abc"
        import delta_demo_page as dp
        same_run = dp.DemoPanel(ft, p.page, object(), p.c, lambda: False, cache=p.cache)   # page change / back in the same run
        same_run.paint()
        self.assertTrue(same_run.folds["keys"].initially_expanded)
        fresh = dp.DemoPanel(ft, p.page, object(), p.c, lambda: False, cache={"demo_state": st})   # a fresh app start: empty cache
        fresh.paint()
        self.assertFalse(any(t.initially_expanded for t in fresh.folds.values()))
        self.assertTrue(all(not f.value for pair in fresh.key_fields.values() for f in pair))


class B687NoMomentWithoutStop(unittest.TestCase):
    def test_first_average_fill_never_leaves_the_position_without_a_stop(self):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=10, max_avg=8), "S": dict(lev=10, range=10, max_avg=8)}, "rest_avg": 2})
        real_cancel, gaps = L.cancel, []

        def watch(pid, oid):
            real_cancel(pid, oid)
            if L.size and not any(o.get("stop_order_type") for o in L.orders_):
                gaps.append(oid)   # a stop was removed and none was left
        L.cancel = watch
        cmd(tmp, "demo_on")
        d.tick()
        size0 = L.size
        for px in (99.5, 98.8, 98.8, 97.6):
            clock.t += 30
            both(d, L, S, px)
        self.assertGreater(L.size, size0)   # averages filled
        self.assertEqual(gaps, [])
        stops = [o for o in L.orders_ if o.get("stop_order_type")]
        self.assertEqual([int(o["size"]) for o in stops], [L.size])


class B687TotalAtTop(B677HotfixPageStates):
    def test_top_tile_adds_both_sides(self):
        st = self._states()["keys_no_trade"]
        st["sides"]["L"].update(pnl=-0.08, open=True, open_net=-0.07, upnl=-0.05)
        st["sides"]["S"].update(pnl=0.0, open=True, open_net=0.04, upnl=0.06)
        st["day"] = {"L": -0.08, "S": 0.0}
        j, _f, _p = self._page_texts(st)
        self.assertIn("दोनों तरफ़ कुल (पक्का + खुला)", j)
        self.assertIn("-$0.11", j)                     # -0.08 + -0.07 + 0.04
        self.assertIn("पक्का (बंद सौदे) -$0.08", j)
        self.assertIn("अभी खुला -$0.03", j)
        self.assertIn("आज का पक्का -$0.08", j)
        self.assertLess(j.index("दोनों तरफ़ कुल"), j.index("खाते में"))   # above the money tiles
        ft, p = self._panel(st)
        self.assertEqual(_layout_faults(ft, p.control), [])

    def test_engine_open_part_is_net_of_fees(self):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=10, max_avg=8), "S": dict(lev=10, range=10, max_avg=8)}})
        cmd(tmp, "demo_on")
        d.tick()
        clock.t += 30
        both(d, L, S, 101.0)
        r = d.state()["sides"]["L"]
        self.assertTrue(r["open"])
        self.assertLess(r["open_net"], r["upnl"])   # the fee to close (and any fee already paid) comes off



class B689TpGoneOnDelta(unittest.TestCase):
    """B689 (Demo events 24 Dec 23:23 and 25 Dec 00:05: "LONG TP नहीं लगा (HTTP_400 open_order_not_found)"): the new TP was placed,
    Delta had already removed the old one, and the cancel's refusal was shown as if the TP had failed"""

    def run_avg_fill(self, trim, strict):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=10, max_avg=8), "S": dict(lev=10, range=10, max_avg=8)}, "rest_avg": 2})
        for f in (L, S):
            f.auto_trim, f.strict_cancel = trim, strict
        cmd(tmp, "demo_on")
        d.tick()
        size0 = L.size
        for px in (99.5, 98.8, 98.8, 98.8):
            clock.t += 30
            both(d, L, S, px)
        return d, L, S, size0

    def test_old_tp_already_gone_is_not_an_error_and_one_tp_stays(self):
        d, L, S, size0 = self.run_avg_fill(True, True)
        self.assertGreater(L.size, size0)   # an average filled, so the TP moved
        ev = " ".join(d.events if hasattr(d, "events") else [])
        self.assertNotIn("open_order_not_found", json.dumps(d.state(), ensure_ascii=False))
        for f in (L, S):
            tps = [o for o in f.orders_ if o["reduce_only"] and o["order_type"] == "limit_order" and not o.get("stop_order_type")]
            stops = [o for o in f.orders_ if o.get("stop_order_type")]
            if f.size:
                self.assertEqual([int(o["size"]) for o in tps], [abs(f.size)])
                self.assertEqual([int(o["size"]) for o in stops], [abs(f.size)])
        self.assertTrue(d.state()["sides"]["L"]["orders"] >= 3)   # stop, TP and the resting averages

    def test_tp_lost_after_the_change_is_placed_again_once(self):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=10, max_avg=8), "S": dict(lev=10, range=10, max_avg=8)}, "rest_avg": 2})
        L.strict_cancel = True
        cmd(tmp, "demo_on")
        d.tick()
        real_place = L.place
        lost = {"n": 0}

        def place(pid, size, side, **k):   # the new TP is accepted, then Delta drops it at once (the worst case)
            o = real_place(pid, size, side, **k)
            if k.get("reduce_only") and k.get("order_type", "limit_order") == "limit_order" and not k.get("stop_type") and lost["n"] == 0 and L.size > size0:
                lost["n"] += 1
                L.orders_.remove(o)
            return o
        L.place = place
        size0 = L.size
        for px in (99.5, 98.8, 98.8, 98.8):
            clock.t += 30
            both(d, L, S, px)
        tps = [o for o in L.orders_ if o["reduce_only"] and o["order_type"] == "limit_order" and not o.get("stop_order_type")]
        self.assertEqual(lost["n"], 1)
        self.assertEqual([int(o["size"]) for o in tps], [L.size])

    def test_a_doubled_stop_already_gone_does_not_stop_tp_and_averages(self):
        tmp = tempfile.mkdtemp()
        d, L, S, clock = make(tmp, {"sides": {"L": dict(lev=10, range=10, max_avg=8), "S": dict(lev=10, range=10, max_avg=8)}, "rest_avg": 2})
        L.strict_cancel = True
        cmd(tmp, "demo_on")
        d.tick()
        st = [o for o in L.orders_ if o.get("stop_order_type")][0]
        ghost = dict(st, id=999)   # Delta lists a second stop that is gone by the time we cancel it
        real_orders = L.orders
        L.orders = lambda pid: real_orders(pid) + [ghost]
        clock.t += 30
        both(d, L, S, 100.0)
        self.assertFalse(d.sides["L"].get("order_err"))
        L.orders = real_orders
        kinds = sorted("stop" if o.get("stop_order_type") else "tp" if o["reduce_only"] else "avg" for o in L.orders_)
        self.assertEqual(kinds.count("stop"), 1)
        self.assertEqual(kinds.count("tp"), 1)
        self.assertGreaterEqual(kinds.count("avg"), 1)


class B692KeyFoldClosed(B677HotfixPageStates):
    """B692 (owner 25 Dec): on every fresh start the "Demo key जोड़ें" section opened by itself - the first paint has no state yet and
    counted as "no key". It starts closed always, and until the server's state arrives both keys read "देख रहा है…", never "नहीं"."""

    def _texts(self, ctrl):
        out = []

        def walk(c):
            if hasattr(c, "value") and isinstance(getattr(c, "value", None), str):
                out.append(c.value)
            for k in c._get_children():
                walk(k)
        walk(ctrl)
        return " | ".join(out)

    def test_first_paint_empty_then_both_keys_stays_closed(self):
        ft, p = self._panel({})
        self.assertFalse(p.folds["keys"].initially_expanded)
        j = self._texts(p.folds["keys"])
        self.assertIn("LONG key: देख रहा है…", j)
        self.assertIn("SHORT key: देख रहा है…", j)
        self.assertNotIn("LONG key: नहीं", j)
        both_k = self._states()["keys_no_trade"]
        p.state = both_k
        p.paint()
        self.assertFalse(p.folds["keys"].initially_expanded)
        self.assertNotIn("देख रहा है", self._texts(p.folds["keys"]))

    def test_loaded_state_without_keys_is_closed_and_says_no(self):
        ft, p = self._panel(self._states()["no_key"])
        self.assertFalse(p.folds["keys"].initially_expanded)
        j = self._texts(p.folds["keys"])
        self.assertIn("LONG key: नहीं", j)
        self.assertIn("SHORT key: नहीं", j)

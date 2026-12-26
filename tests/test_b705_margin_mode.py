"""B705: Delta refuses the gold order in a portfolio account: Demo account C is put on isolated margin, at most once an hour."""
import tempfile
import unittest

import delta_demo as dd
import delta_rules as dr


class Acct:
    def __init__(self, ok=True, uid="777"):
        self.calls, self.ok_, self.uid = [], ok, uid

    def ok(self):
        return True

    def balance(self):
        return {"total": 100.0, "avail": 100.0, "uid": self.uid}

    def set_leverage(self, pid, lev):
        pass

    def place(self, *a, **k):
        raise dd.DeltaError("HTTP_400 trading_not_allowed_on_current_margin_mode")

    def set_margin_mode(self, uid, mode="isolated"):
        self.calls.append((uid, mode))
        if not self.ok_:
            raise dd.DeltaError("HTTP_400 open_positions_exist")


def rules(tmp, acct):
    clock = [100000.0]
    r = dr.Rules(tmp, now=lambda: clock[0])
    r.c["gold"], r.products["gold"], r.px["gold"] = acct, {"id": 1, "contract_value": 0.001}, 4000.0
    r.mode_c = None
    return r, clock


class Mode(unittest.TestCase):
    def test_refused_order_switches_once_an_hour(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Acct()
            r, clock = rules(tmp, a)
            for _ in range(2):
                with self.assertRaises(dd.DeltaError):
                    r.open("gold", 1, 1, None)
            self.assertEqual(a.calls, [("777", "isolated")])
            self.assertEqual(r.mode_c, "isolated")
            self.assertIn("Isolated", r.events[-1])
            clock[0] += 3601
            with self.assertRaises(dd.DeltaError):
                r.open("gold", 1, 1, None)
            self.assertEqual(len(a.calls), 2)

    def test_refused_switch_is_written_down(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, _ = rules(tmp, Acct(ok=False))
            with self.assertRaises(dd.DeltaError) as got:
                r.open("gold", 1, 1, None)
            self.assertIn("trading_not_allowed", str(got.exception))
            self.assertIn("हाथ से", r.events[-1])

    def test_request_shape(self):
        c = dd.Client("k", "s")
        seen = []
        c.request = lambda *a, **k: seen.append((a, k))
        c.set_margin_mode("777")
        self.assertEqual(seen, [(("PUT", "/v2/users/margin_mode"), {"body": {"margin_mode": "isolated", "subaccount_user_id": "777"}})])


if __name__ == "__main__":
    unittest.main()

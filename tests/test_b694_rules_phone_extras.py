"""B694 extras (Delta thread): the server's own "no" stays a no on the phone for Demo paths, and a failed rules call shows its reason
on the page instead of "डेटा आ रहा है" for ever."""
import asyncio
import os
import sys
import unittest

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
import test_b694_rules_phone_path as base  # noqa: E402

phone_client, ROOT = base.phone_client, base.ROOT


class RulesPhoneExtras(base.RulesPhonePath):
    def test_state_reaches_the_phone_and_fits(self):   # the base class's own tests run once, in their own file
        pass

    def test_every_command_goes_through(self):
        pass

    def test_keys_and_remove_for_the_rule_accounts(self):
        pass

    def test_demo_state_carries_the_rule_key_flags(self):
        pass

    def test_key_kept_while_a_rule_trade_is_open(self):
        g, _op = phone_client(self.app)
        g.demo_keys("C", "keyC" * 4, "secC" * 4)
        self.run_rules()   # gold has a trade open on account C
        out = g.demo_keys_remove("C")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "OPEN_TRADE")
    def test_not_running_gives_a_reason(self):
        g, _op = phone_client(self.app)
        out = g.rules_state()
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "RULES_NOT_RUNNING")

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


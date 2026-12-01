"""B283: advice sits under each ticket field and follows the order after it is placed (pure maths + wiring)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import v3_inline_advice as ia  # noqa: E402

RES = {"ok": True, "plan": "NOW", "text": "अभी लगा सकते हैं, पर 110.00 से ऊपर नहीं", "premium": 100.0, "iv": 0.18, "delta": 0.5,
       "stop_premium": 85.0, "target_premium": 140.0, "rr_now": 2.67, "max_pay": 110.0, "wait": [{"underlying": 24900.0, "premium": 90.0, "rr": 5.0}],
       "agree_pct": 66, "verdict": "लें", "yes": 4, "no": 1, "underlying_stop": 24850.0, "underlying_target": 25100.0, "days_to_expiry": 2.5,
       "notes": ["एक्सपायरी का दिन"]}


def texts(lines):
    return " | ".join(x["text"] for x in lines)


class Before(unittest.TestCase):
    def test_entry_inside_and_above_limit(self):
        self.assertIn("सीमा", texts(ia.entry_lines(RES, 100)))
        self.assertEqual(ia.entry_lines(RES, 100)[2]["tone"], "good")
        self.assertEqual(ia.entry_lines(RES, 120)[2]["tone"], "bad")
        self.assertIn("डेल्टा 0.50", texts(ia.entry_lines(RES, 100)))
        self.assertIn("एक्सपायरी का दिन", texts(ia.entry_lines(RES, 100)))

    def test_entry_without_advice_is_quiet(self):
        out = ia.entry_lines({"ok": False, "reason": "X"}, 100)
        self.assertEqual(len(out), 1)
        self.assertIsNone(out[0]["chip"])

    def test_sl_tight_loose_and_fill_chip(self):
        self.assertIsNone(ia.sl_lines(RES, 100, 85, 65, 100000, 1)[0]["chip"])          # near advice
        tight = ia.sl_lines(RES, 100, 96, 65)
        self.assertEqual(tight[0]["tone"], "warn")
        self.assertEqual(tight[0]["chip"]["set"], {"sl_price": 85.0})
        loose = ia.sl_lines(RES, 100, 50, 65)
        self.assertIn("दूर", loose[0]["text"])
        empty = ia.sl_lines(RES, 100, None, 65)
        self.assertEqual(empty[0]["chip"]["set"], {"sl_price": 85.0})
        wrong = ia.sl_lines(RES, 100, 105, 65)
        self.assertEqual(wrong[0]["tone"], "bad")

    def test_sl_loss_against_risk_limit(self):
        out = ia.sl_lines(RES, 100, 85, 65, 100000, 0.5)          # loss 975 > limit 500
        self.assertEqual(out[-1]["tone"], "bad")
        self.assertIn("सीमा से ऊपर", out[-1]["text"])
        ok = ia.sl_lines(RES, 100, 85, 65, 1000000, 1)
        self.assertNotIn("सीमा से ऊपर", texts(ok))

    def test_target_vs_advice_and_ratio(self):
        far = ia.tg_lines(RES, 100, 85, 200, 65)
        self.assertIn("दूर", far[0]["text"])
        near = ia.tg_lines(RES, 100, 85, 140, 65)
        self.assertEqual(near[0]["tone"], "good")
        self.assertIn("1:2.7", texts(near))
        self.assertIn("ब्रेक-ईवन", texts(near))
        empty = ia.tg_lines(RES, 100, 85, None, 65)
        self.assertEqual(empty[0]["chip"]["set"], {"tg_price": 140.0})
        self.assertEqual(ia.tg_lines(RES, 100, 85, 95, 65)[0]["tone"], "bad")

    def test_breakeven_percent(self):
        txt_ = texts(ia.tg_lines(RES, 100, 90, 120, 65))            # rr 2 -> need 33%
        self.assertIn("33", txt_)

    def test_average_levels_and_risk(self):
        rows = [{"label": "औसत नहीं", "loss_at_stop": 975.0, "avg": 100.0}, {"label": "स्तर 1 के बाद", "loss_at_stop": 2000.0, "avg": 95.0}]
        out = ia.avg_lines(RES, 100, None, rows, 100000, 1, RES["wait"])
        self.assertEqual(out[0]["chip"]["set"]["lv"], 0)
        self.assertEqual(out[0]["chip"]["set"]["price"], 90.0)
        self.assertTrue(any(x["tone"] == "bad" for x in out))          # 2000 > 1000 limit
        self.assertIn("सपोर्ट पर टिके", out[-1]["text"])
        self.assertIn("नहीं", ia.avg_lines(RES, 100, None, [], 1e5, 1, [])[0]["text"])

    def test_lots_chip_and_overlimit(self):
        sz = {"lots": 3, "by_risk": 3, "by_cash": 9, "risk_money": 1000, "loss_at_stop": 900.0, "invested": 5000.0, "limited_by": "जोखिम %"}
        over = ia.lots_lines(sz, 5, 100000, 1)
        self.assertEqual(over[0]["tone"], "bad")
        self.assertEqual(over[0]["chip"]["set"], {"lots": 3})
        self.assertIsNone(ia.lots_lines(sz, 3, 100000, 1)[0]["chip"])
        self.assertEqual(ia.lots_lines(None, 3), [])
        zero = ia.lots_lines(dict(sz, lots=0), 1, 100000, 1)
        self.assertEqual(zero[0]["tone"], "bad")


class WhileRunning(unittest.TestCase):
    def order(self, ltp, stop=90.0, target=120.0):
        return {"id": "p1", "side": "BUY", "qty": 65, "entry": 100.0, "stop": stop, "target": target, "ltp": ltp, "floating_pnl": (ltp - 100) * 65,
                "to_stop_pct": 10.0, "to_target_pct": 20.0}

    def test_status_ladder(self):
        self.assertEqual(ia.status(self.order(101))[2], "ok")
        self.assertEqual(ia.status(self.order(95))[1], "warn")
        self.assertEqual(ia.status(self.order(91))[2], "stop_near")
        self.assertEqual(ia.status(self.order(112))[2], "profit")
        self.assertEqual(ia.status(self.order(118))[2], "target_near")
        self.assertEqual(ia.status(self.order(100, stop=None))[2], "no_stop")
        self.assertEqual(ia.status({"side": "BUY", "entry": 100})[2], "no_price")
        self.assertEqual(ia.status(self.order(101), {"level": "act"})[2], "act")

    def test_sell_side_progress(self):
        o = {"side": "SELL", "entry": 100.0, "stop": 110.0, "target": 80.0, "ltp": 90.0}
        t, s = ia.progress(o)
        self.assertAlmostEqual(t, 0.5)
        self.assertAlmostEqual(s, -1.0)

    def test_stop_up_chip_from_advisor_and_breakeven(self):
        L = ia.order_lines(self.order(112), {"new_stop": 105.0, "reasons": ["मुनाफ़ा बचाएँ"], "agree_pct": 61})
        chips = [x["chip"]["set"] for x in L["sl"] if x["chip"]]
        self.assertEqual(chips, [{"stop": 105.0}])
        L2 = ia.order_lines(self.order(112), None)             # no advice yet -> breakeven suggestion
        self.assertEqual([x["chip"]["set"] for x in L2["sl"] if x["chip"]], [{"stop": 100.0}])
        self.assertIn("टारगेट की तरफ़", texts(L["head"]))

    def test_never_lowers_stop(self):
        L = ia.order_lines(self.order(101), {"new_stop": 85.0})     # below current stop 90 -> no chip
        self.assertEqual([x for x in L["sl"] if x["chip"]], [])

    def test_target_chip_and_levels(self):
        o = self.order(101)
        o["levels"] = [{"price": 95.0, "lots": 1}]
        L = ia.order_lines(o, {"new_target": 125.0})
        self.assertEqual([x["chip"]["set"] for x in L["tg"] if x["chip"]], [{"target": 125.0}])
        self.assertIn("औसत बाक़ी", texts(L["avg"]))
        self.assertIn("15:30", texts(L["avg"]))

    def test_stop_missing_is_flagged(self):
        L = ia.order_lines(self.order(101, stop=None), None)
        self.assertEqual(L["sl"][0]["tone"], "bad")


class AfterClose(unittest.TestCase):
    def test_result_lines(self):
        self.assertIn("टारगेट लगा", ia.closed_lines({"pnl": 500.0, "reason": "TARGET"})[0]["text"])
        self.assertEqual(ia.closed_lines({"pnl": -300.0, "reason": "STOP"})[0]["tone"], "bad")
        self.assertEqual(ia.closed_lines({})[0]["text"], "बंद")


class Wiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8") as fh:
            cls.src = fh.read()

    def test_captions_under_each_field_in_order(self):
        s = self.src
        a = s.index("def ticket_card():")
        seg = s[s.index("return section(", a):a + 6000]
        # B305 order: waiting price -> lots -> average 1, 2 -> target -> stop-loss LAST -> summary -> cash
        order = ("tk_cap_entry", "tk_cap_wait", "tk_lots,tk_unit],spacing=10),tk_cap_lots", "tk_lv1_price", "tk_lv2_lots],spacing=10),tk_cap_avg", "tk_sla_price",   # B318: averaged target/SL sit inside the collapsed "औसत 1/2" tile
                 "tk_tg_price,tk_tg_pct],spacing=10),tk_cap_tg", "tk_sl_price,tk_sl_pct],spacing=10),tk_cap_sl", "tk_stat_profit", "tk_result", "tk_cap_cash")
        pos = [seg.index(x) for x in order]
        self.assertEqual(pos, sorted(pos))
        self.assertNotIn("tk_adv_col", s)

    def test_separate_pre_order_tile_is_gone(self):
        self.assertNotIn('desk_tile("ask"', self.src)
        self.assertNotIn("desk_ask_body", self.src)
        self.assertIn('desk_tile("orders"', self.src)

    def test_chips_only_on_tap_and_recalc_on_keystroke(self):
        s = self.src
        self.assertIn("tk_caps_render()", s[s.index("def tk_recalc"):s.index("async def tk_srv_preview")])
        seg = s[s.index("def tk_chip_apply"):s.index("def adv_controls")]
        self.assertIn("def run(e):", seg)          # every fill happens inside a tap handler
        self.assertNotIn("paper_edit(", seg)

    def test_order_card_uses_same_captions_and_apply(self):
        s = self.src
        seg = s[s.index("def position_live_col"):s.index("def position_live_host")]
        for t in ("inadv.order_lines", "apply_edit", 'val("stop","SL")', 'val("target","टारगेट")'):
            self.assertIn(t, seg)
        self.assertEqual(s.count("paper_edit("), 2 if "paper_edit(" in s[s.index("def paper_edit_dialog"):s.index("def server_paper_section")] else 1)

    def test_no_order_placing_in_module(self):
        with open(os.path.join(ROOT, "src", "v3_inline_advice.py"), encoding="utf-8") as fh:
            m = fh.read()
        for bad in ("LIVE_ORDERS_ENABLED", "requests", "urllib", "place_order", "post("):
            self.assertNotIn(bad, m)


if __name__ == "__main__":
    unittest.main()


class FailedAdvisorAnswer(unittest.TestCase):
    """B284: the gateway wrapper turns any 200 into ok=True, so a failed advisor answer must still show its reason."""
    BAD = {"ok": True, "reason": "प्रीमियम से अस्थिरता (IV) नहीं निकल सकी"}

    def test_failed_answer_is_not_usable_and_shows_reason(self):
        self.assertFalse(ia.usable(self.BAD))
        self.assertFalse(ia.usable(None))
        self.assertTrue(ia.usable(RES))
        out = ia.entry_lines(self.BAD, 100)
        self.assertIn("IV", out[0]["text"])
        self.assertEqual(ia.sl_lines(self.BAD, 100, 90, 65), [])

    def test_no_fixed_percentage_rule_only_neutral_facts(self):
        self.assertFalse(hasattr(ia, "generic_lines"))
        g = ia.facts_lines(200, None, None, 309, 100000, 1)
        self.assertIsNone(g["sl"][0]["chip"])                          # never a suggested level
        g2 = ia.facts_lines(200, 150, 300, 309, 100000, 1)           # loss 15450 > 1000 limit
        self.assertTrue(any(x["tone"] == "bad" for x in g2["sl"]))
        self.assertIn("1:2.0", texts(g2["tg"]))
        self.assertTrue(all(x["chip"] is None for x in g2["sl"] + g2["tg"]))
        self.assertEqual(ia.facts_lines(None, None, None, 1), {"sl": [], "tg": [], "lots": []})
        src = open(ia.__file__, encoding="utf-8").read()
        self.assertNotIn("GENERIC_SL_PCT", src)

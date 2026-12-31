"""B725: Home by rules and the one short report on the phone. The numbers on Home, in the phone's own list and on the server are one and the same."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import rule_list   # noqa: E402
import rules_book as rb   # noqa: E402
import rules_home as rh   # noqa: E402
import v3_report_codes as rc   # noqa: E402
import test_v3_b667_phone_page as P   # noqa: E402
from test_v3_b724_rules_book import NOW, crypto, order   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


def cards(**main):
    o = [order("a"), order("h", net=-40.0, tag="हाथ")]
    return {"rules": rb.collect({"crypto": crypto(), "main": dict({"on": True, "ids": ["a"], "taps": ["h"], "orders": o, "duel": {"since": "2026-12-24", "tot": {"a": [78, 50, 2176.0]}}}, **main)}, NOW)}


def ui(opened=(), bodies=None):
    acts = []
    act = {"opened": lambda k: k in opened, "flip": acts.append, "go": acts.append, "bodies": bodies or {}, "pages": {"c_hedge": 8}}
    return rh.Rules(P.page(), act), acts


class Numbers(unittest.TestCase):
    def test_phone_and_server_have_the_same_list(self):
        self.assertEqual(rule_list.NAMES, {r[0]: r[2] for r in rb.RULES})
        self.assertEqual(set(rh.WHAT), {r[1] for r in rb.RULES}, "a rule without its words on Home")
        self.assertEqual(set(rh.SHORT), {g[0] for g in rb.GROUPS})

    def test_every_rule_is_on_home_once_with_its_number(self):
        v = rh.data(cards())
        u, _ = ui()
        whole = u.main(rh.row_of(v, "main"), v["at"], []).text() + " | " + u.shares(v).text() + "".join(" | " + u.group(v, g, t).text() for g, t in rh.CARDS)
        parts = whole.split(" | ")
        for no, name in rule_list.NAMES.items():
            self.assertEqual(parts.count(name), 1, name)
            self.assertIn(str(no), parts)
        self.assertNotIn("सिर्फ़ रिकॉर्ड", whole)

    def test_records_have_their_own_numbers(self):
        v = rh.data(cards())
        u, acts = ui()
        self.assertIn("शेयर 52 • क्रिप्टो 12 | KEYBOARD_ARROW_DOWN", u.records(v, None).text())
        u, _ = ui(("recs",))
        self.assertIn("सूची आ रही है", u.records(v, None, True).text())
        t = u.records(v, rb.records({}, NOW, None, {"I": [3, 0, -5587]}, "")).text()
        for no, *_x in rb.RECORDS:
            self.assertIn("R%d " % no, t)


class Cards(unittest.TestCase):
    def test_older_server_keeps_the_old_home(self):
        for c in (None, {}, {"rules": None}, {"rules": {"v": 2, "rows": [1]}}, {"rules": {"v": 1, "rows": []}}):
            self.assertIsNone(rh.data(c))
        self.assertIn("if rules_on():return rules_home_page()", MAIN)
        body = MAIN[MAIN.index("    def rules_home_page():"):]
        order = [body.index(x) for x in ("update_bar()", 'desk_host("conn"', "desk_positions_card()", 'desk_host("alerts"', '"r_total"', "report_button_row()", '"r_shares"', "rules_home.CARDS", '"r_records"', "doctor_home_strip()")]
        self.assertEqual(order, sorted(order))                                  # B730: the main bot stands first, the sum and all other rules under it; nothing left out
        self.assertIn('return [update_bar(),desk_host("conn",conn_strip),report_button_row(),desk_positions_card(),desk_host("alerts",desk_alert_card),desk_host("morning",morning_home)', MAIN)

    def test_hand_trades_are_shown_apart_in_number_1(self):
        v = rh.data(cards())
        t = ui()[0].main(rh.row_of(v, "main"), v["at"], []).text()
        self.assertIn("आपके अपने सौदे: आज 1 कटे", t)
        self.assertIn("-₹40", t)

    def test_open_trades_stand_first_in_the_main_bots_block(self):
        """B732 (owner 31 Dec 12:35): under the rule's own row, over its caption and everything else."""
        v = rh.data(cards())
        t = ui()[0].main(rh.row_of(v, "main"), v["at"], [P.C("चार खाने")], [P.C("खुला सौदा")]).text()
        at = [t.index(x) for x in (rule_list.NAMES[1], "खुला सौदा", rh.WHAT["main"], "चार खाने")]
        self.assertEqual(at, sorted(at))
        self.assertIn("return home_account(ft.Column(rows,spacing=3),top_)", MAIN)

    def test_a_tap_opens_the_part_or_the_page(self):
        v = rh.data(cards())
        u, _ = ui(("rule5",), {"five": lambda: P.C("पुराना हिस्सा"), "hold": lambda: 1 / 0})
        self.assertIn("पुराना हिस्सा", u.shares(v).text())
        u, _ = ui(("rule4",), {"hold": lambda: 1 / 0})
        t = u.shares(v).text()
        self.assertIn("यह हिस्सा नहीं बना: ZeroDivisionError", t)
        self.assertIn("रोज़ पक्के 5", t, "a fault in one part must not take the others")

    def test_missing_state_is_said_in_red_words(self):
        v = rh.data({"rules": rb.collect({}, NOW)})
        self.assertIn("हाल", ui()[0].group(v, "CR", "क").text())
        self.assertIn("कुल हिसाब", ui()[0].total(v).text())

    def test_a_card_is_built_again_only_when_it_would_look_different(self):
        shut, v, w = (lambda k: False), rh.data(cards()), rh.data(cards())
        w["at"] += 30
        for part in ("r_total", "r_shares", "r_cr", "r_go", "r_demo", "r_records"):
            self.assertEqual(rh.sig(v, part, shut, 1), rh.sig(w, part, shut, 2), part)
        rh.row_of(w, "c_hedge")["d"] = 77.0
        self.assertNotEqual(rh.sig(v, "r_cr", shut), rh.sig(w, "r_cr", shut))
        self.assertEqual(rh.sig(v, "r_shares", shut), rh.sig(w, "r_shares", shut))
        w["at"] += 3600
        self.assertNotEqual(rh.sig(v, "r_go", shut), rh.sig(w, "r_go", shut), "the words on an old figure must come")
        op = lambda k: k == "rule5"   # noqa: E731
        self.assertNotEqual(rh.sig(v, "r_shares", shut), rh.sig(v, "r_shares", op))
        self.assertNotEqual(rh.sig(v, "r_shares", op, 1), rh.sig(v, "r_shares", op, 2))

    def test_money(self):
        self.assertEqual([rh.money(x) for x in (3032, -4450.4, 0.2, None, True)], ["+₹3,032", "-₹4,450", "₹0", "–", "–"])
        self.assertEqual([rh.money(x, "$") for x in (-1.656, 209.4, 0)], ["-$1.66", "+$209", "$0"])


class Report(unittest.TestCase):
    CTX = {"ver": "2.4.0", "ota": {"active": True, "ota": 1500, "sha": "fee609fabc"}, "next": None, "doctor_at": "30 Dec 20:00", "tally": {"_day": "x", "ap": 4}, "pu": [], "ap": {}, "guard": [], "hp": [("wk", None)],
           "findings": [{"level": "error", "area": "टोकन", "what": "पुराना", "why": "समय निकला", "todo": "नया बनाएँ"}], "fz": (2, ["20:01 1.9 सेकंड"]), "ds": {"saves": 3, "fail": 0, "age": 1500}, "ol": [], "now": NOW}

    def test_phone_lines(self):
        t = "\n".join(rc.brief_lines(self.CTX))
        for s in ("PH|app2.4.0 ota1500 fee609f", "opened with 25m old", "frz2", "FZ|20:01", "DR1|30 Dec 20:00|ERR ap x4", "DR|error|टोकन: पुराना|क्यों: समय निकला|करें: नया बनाएँ", "HP|wk -"):
            self.assertIn(s, t)

    def test_a_broken_part_says_so_and_the_rest_comes(self):
        t = "\n".join(rc.brief_lines(dict(self.CTX, findings=[{"level": "error"}], ds=dict(self.CTX["ds"], saves="x"))))
        self.assertIn("PH|ERR", t)
        self.assertIn("DR", t)

    def test_join_keeps_the_check_at_the_end(self):
        t = rc.brief_join("BKR|x\n#4 SERVER\nSV|a\nCOV|rules 17/17|rec 64/64|miss -", ["PH|1", "DR0|x"])
        self.assertEqual(t.split("\n"), ["BKR|x", "#4 SERVER", "SV|a", "PH|1", "DR0|x", "COV|rules 17/17|rec 64/64|miss -", "END|7 lines"])

    def test_one_button_on_home_and_the_long_one_in_settings(self):
        body = MAIN.split("    async def copy_full_report(long=False):", 1)[1].split("    def reports():", 1)[0]
        self.assertIn("if await copy_brief_report():return", body)
        self.assertIn('desk_fetch("server_report","brief")', MAIN)
        self.assertIn('page.run_task(copy_full_report,True)', MAIN)
        self.assertIn("([] if rules_on() else [   # B725: the doctor's", MAIN)


class OldCopy(unittest.TestCase):
    def test_an_old_copy_never_gets_todays_time(self):
        self.assertIn('_when=float(desk_cache.get("from_disk") or time.time())', MAIN)
        self.assertIn('{"saved":_when,"data":data}', MAIN)
        self.assertNotIn('{"saved":time.time(),"data":data}', MAIN)


if __name__ == "__main__":
    unittest.main()

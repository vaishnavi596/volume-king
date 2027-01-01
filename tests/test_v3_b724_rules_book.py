"""B724: the one list of rules. Red when a rule or a record line of the code is missing from the list, a number is given twice or changed, or the report leaves one out."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import auto_bot as ab   # noqa: E402
import brief_report as br   # noqa: E402
import crypto_engine as ce   # noqa: E402
import rules_book as rb   # noqa: E402
import server_report as sr   # noqa: E402

NOW = 1798636800.0   # 30 Dec 2026, 18:50 IST
# The owner's numbers of 30 Dec 2026, 20:56. FOR EVER: never edit a line here; a new rule is added below with the next free number.
FIXED = {1: "मुख्य बोट", 2: "09:31 वाले शेयर", 3: "एक तरफ़ा दिन", 4: "शेयर रखो", 5: "रोज़ पक्के 5", 6: "3 गुना वाला (पुराना)", 7: "क्रिप्टो हेज", 8: "क्रिप्टो ऑटो बोट", 9: "शनिवार-रविवार टूल", 10: "सोना हेज",
         11: "सोना ऑटो बोट", 12: "चाँदी हेज", 13: "चाँदी ऑटो बोट", 14: "Demo SOL हेज", 15: "Demo ETH हेज", 16: "Demo BTC रुझान", 17: "Demo सोना 2 गुना"}


def order(i, st="CLOSED", tag="सीधा", net=100.0, sym="BSE 4150 PE"):
    return {"id": i, "symbol": sym, "status": st, "tag": tag, "entry": 100.0, "exit": 105.0, "ltp": 101.0, "lots": 1, "opened_at": NOW - 9000, "closed_at": NOW - 8000 if st == "CLOSED" else None,
            "net_pnl": net if st == "CLOSED" else None, "floating_pnl": None if st == "CLOSED" else 40.0, "invested": 2000.0, "reason": "TARGET"}


def coin(name, **kw):
    sd = lambda o: {"open": o, "n": 2, "net": 5.0, "upnl": -3.0, "margin": 20.0, "cycles": 4, "avg": 1.0}
    c = {"coin": name, "px": 1.0, "tracks": {"filter_bot": {"L": sd(True), "S": sd(False)}}, "mine": {"L": sd(True), "S": sd(True), "track": "anmol_stop"},
         "policy": {"L": {"on": False, "open": False, "net": 0.0}, "S": {"on": False, "open": False, "net": 0.0}}, "day": {"mine": 1.5, "auto": -0.5}}
    return dict(c, **kw)


def crypto():
    return {"at": NOW, "running": True, "settings": {}, "coins": [coin(c) for c in ("BTC", "ETH", "SOL", "GOLD", "SILVER")], "tracks": {t: {"net": 1.0, "cycles": 3} for t in ce.TRACKS},
            "filter3": {"net": -2.0, "cycles": 5}, "fb_lines": {k: {"net": 1.0, "cycles": 2} for k in ce.NEW_LINES}, "recent": [{"t": NOW - 60, "coin": "BTC", "track": "filter_bot", "pnl": -1.0}],
            "gold_rule": {"tot": {"n": 0, "win": 0, "net": 0}}, "weekend": {"on": True, "tot": {"n": 0, "net": 0}, "this": {}, "rule": {"n": 0, "win": 0, "net": 0}}}


class TheList(unittest.TestCase):
    def test_numbers_never_change_and_never_repeat(self):
        nos = [r[0] for r in rb.RULES]
        self.assertEqual(len(nos), len(set(nos)), "a number was given twice")
        self.assertEqual(len({r[1] for r in rb.RULES}), len(nos))
        self.assertEqual({r[0]: r[2] for r in rb.RULES if r[0] <= 17}, FIXED, "a fixed number or name was changed")
        self.assertEqual(sorted(nos), list(range(1, len(nos) + 1)), "the next free number was skipped")
        self.assertTrue(set(rb.STOPPED) <= set(nos), "a stopped rule stays in the list, so nobody gets its number")
        rec = [r[0] for r in rb.RECORDS]
        self.assertEqual(rec, list(range(1, len(rec) + 1)))
        self.assertEqual([(r[0], r[2]) for r in rb.RECORDS if r[0] in (1, 16, 38, 48, 55, 64)], [(1, "o"), (16, "I"), (38, "C1"), (48, "anmol_nostop"), (55, "gold_rule"), (64, "miss")])

    def test_every_record_line_of_the_code_is_in_the_list(self):
        src = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        kinds = set(re.findall(r'"kind": "([A-Z][A-Z0-9]*)"', src)) | set(ab.PLAIN_KINDS)
        for tup in re.findall(r'for (?:_nk|_k|kind|_kk|k), \w+ in \((\(.*?\))\):', src):   # kinds given by a loop: ("P5", 5.0), ("BO", d_old) ...
            kinds |= {k for k in re.findall(r'"([A-Z][A-Z0-9]?)"', tup)}
        kinds |= {"N1", "N2", "BO", "BW", "P5", "P8", "RD", "RX"}
        have = {r[2] for r in rb.RECORDS if r[1] == "kind"} | set(rb.KIND_OF_DUEL)
        line = re.search(r'for k in \(("S", "I".*?)\):', src).group(1)
        kinds |= set(re.findall(r'"([A-Z0-9]+)"', line))
        self.assertEqual(kinds - have - {"CE", "PE"}, set(), "a paper twin of auto_bot has no R number")
        self.assertEqual(set(ab.DUEL_KEYS) - {"a"}, {r[2] for r in rb.RECORDS if r[1] == "duel"})
        self.assertEqual({c for c, _ in ab.SHADOW_CODES} | {"BE"}, {r[2] for r in rb.RECORDS if r[1] == "mark"})

    def test_every_crypto_book_is_a_rule_or_a_record(self):
        books = set(ce.TRACKS) | set(ce.NEW_LINES) | {ce.F3_TRACK, ce.POLICY_TRACK}
        self.assertEqual(books, set(rb.MAIN_TRACKS) | {r[2] for r in rb.RECORDS if r[1] == "track"})
        self.assertEqual(set(ce.COINS), {c for cs in rb.COINS.values() for c in cs})
        drs = (ROOT / "backend" / "delta_rules.py").read_text(encoding="utf-8")
        self.assertEqual(set(re.search(r'"on": \{([^}]*)\}', drs).group(1).replace('"', "").replace(" ", "").replace(":False", "").replace(":True", "").split(",")), {"btc", "gold"}, "a new Demo rule needs a number")

    def test_every_paper_book_of_the_gateway_is_a_rule(self):
        gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"^    (paper\w*) = PaperEngine\(", gw, re.M)), {"paper", "paper_m9", "paper_five", "paper_strict"}, "a new paper book needs a number in rules_book")
        self.assertEqual(set(re.search(r'm9 = \{(.*?)\}', gw).group(1).replace('"', "").replace(": None", "").replace(" ", "").split(",")), {"bot", "five", "strict", "ow", "ss", "tm"})


class TheFigures(unittest.TestCase):
    def test_an_empty_server_still_names_every_rule(self):
        got = rb.collect({}, NOW)
        self.assertEqual(rb.missing(got), [])
        self.assertEqual([r["no"] for r in got["rows"]], sorted(FIXED) + [18, 19])
        cut = dict(got, rows=got["rows"][:-1])
        self.assertEqual(rb.missing(cut), [19])

    def test_one_broken_state_takes_only_its_own_rule(self):
        got = rb.collect({"five": {"v": 1, "day": {"trades": [{"id": 1, "st": "open", "net": 5}]}, "closed": 7}, "crypto": crypto()}, NOW)
        r = {x["k"]: x for x in got["rows"]}
        self.assertEqual(r["five"]["err"], "TypeError")
        self.assertEqual((r["c_hedge"]["op"], r["c_hedge"]["d"], r["c_auto"]["n"]), (6, 4.5, 1))
        self.assertEqual((r["g_hedge"]["op"], r["s_auto"]["op"]), (2, 1))

    def test_hand_trades_stay_apart_inside_number_1(self):
        od = [order("a"), order("b", net=-50.0), order("t", tag="सीधा", net=30.0), order("h", tag=None, net=-500.0), order("o", "OPEN"), order("p", "OPEN", tag=None)]
        du = {"since": "2026-12-23", "d": "2026-12-30", "a": {"a": 100.0, "b": -50.0, "o": None}, "o": {}, "tot": {"a": [10, 6, 1000.0], "o": [10, 6, 900.0]}}
        got = rb.collect({"main": {"on": True, "ids": ["a", "b", "t", "o"], "taps": ["t"], "orders": od, "duel": du}}, NOW, full=True)
        m, eq = got["rows"][0], got["tot"][0]
        self.assertEqual((m["n"], m["w"], m["d"], m["op"], m["u"], m["t"], m["tn"], m["tw"]), (2, 1, 50, 1, 40, 1090, 12, 7))
        self.assertEqual((m["hand"]["n"], m["hand"]["d"], m["hand"]["op"], m["hand"]["u"]), (2, -470, 1, 40))
        self.assertEqual((eq["d"], eq["op"], eq["t"]), (-420, 2, 1090 - 470 + 40))
        self.assertEqual(len(m["done"]), 2)
        self.assertNotIn("done", rb.collect({"main": {"on": True, "ids": ["a"], "orders": od, "duel": du}}, NOW)["rows"][0])

    def test_demo_total_counts_the_running_trades_too(self):
        demo = {"at": NOW, "demo_on": True, "sides": {"L": {"open": True, "open_net": -25.96, "pnl": 7.48, "n": 6}, "S": {"open": True, "open_net": 0.82, "pnl": 15.13}}, "day": {"d": "2026-12-30", "L": 1.0, "S": 0.5}}
        r = next(x for x in rb.collect({"demo": demo}, NOW)["rows"] if x["no"] == 14)
        self.assertEqual((r["on"], r["op"], r["d"], r["u"], r["t"]), (True, 2, 1.5, -25.14, -2.53))
        demo["day"]["d"] = "2026-12-29"
        self.assertEqual(next(x for x in rb.collect({"demo": demo}, NOW)["rows"] if x["no"] == 14)["d"], 0)


class TheReport(unittest.TestCase):
    LONG = "\n".join(["BK0|30 Dec 16:46 IST|बाज़ार बंद", "SV|upd UP_TO_DATE|sha 768121e|लगा 2026-12-30 16:37 IST|जाँच 2026-12-30 16:44 IST",
                      "SV|gw active rn failed tm active|up 56d05h|load 0.04|av 192MB@30 Dec 16:42:20|avR 125MB|swap 205MB|disk 39%", "S|ram|n202|minAv 95MB@30 Dec 09:35:25|nowAv 192MB|x",
                      "T|BSE|PE 4150.0|1620-1636|pk+4.6 lo-3.7|TARGET|+1256", "K|I|n3|w0|-5587|-7.2%", "QQ|कोई नई लाइन|7", "GP|आज नहीं", "R|chase|487|59%/426"])

    def full(self):
        inp = {"crypto": crypto(), "main": {"on": True, "ids": ["a"], "orders": [order("a")], "duel": {"since": "x", "d": "2026-12-30", "a": {"a": 100.0}, "tot": {"a": [1, 1, 9.0]}}}}
        out = rb.collect(inp, NOW, full=True)
        out["recs"] = rb.records(inp, NOW, None, {"I": [3, 0, -5587]}, "C4 रोकता n2 +1610→नेट +1422")
        return out

    def test_every_rule_and_record_is_in_the_report(self):
        t = br.text(NOW, False, self.LONG, self.full(), [{"name": "x", "ok": True}])
        lines = t.split("\n")
        for no in FIXED:
            self.assertTrue(any(l.startswith("%d|" % no) for l in lines), "rule %d is not in the report" % no)
        named = " ".join(l for l in lines if re.match(r"R\d* |R- ", l)).replace("|", " ")
        for r in rb.RECORDS:
            self.assertRegex(named, r"(?:^|\s)R?%d!?(?=\s|$)" % r[0], "record R%d is not in the report" % r[0])
        self.assertIn("COV|rules 19/19|rec %d/%d|miss -" % (len(rb.RECORDS), len(rb.RECORDS)), t)
        self.assertIn("SV|ok 768121e 16:37|gw+ rn!failed tm+", t)
        self.assertIn("RAM|now192 min95@09:35", t)
        self.assertIn("R16 3/0-5587", t)
        self.assertIn("NEW|QQ|कोई नई लाइन|7", t, "an unknown line of the long report must never vanish")
        self.assertIn("GP|आज नहीं", t, "a line in another shape comes through as it is")

    def test_a_missing_rule_is_named(self):
        r = self.full()
        r["rows"] = [x for x in r["rows"] if x["no"] not in (4, 12)]
        r["recs"] = r["recs"][:-1]
        self.assertIn("|miss 4 12 R64", br.text(NOW, False, "", r, []))
        self.assertIn("COV|rules 0/19", br.text(NOW, False, "", {}, []))

    def test_every_code_of_the_long_report_has_its_place(self):
        src = "".join((ROOT / "backend" / f).read_text(encoding="utf-8") for f in ("server_report.py", "auto_bot.py", "morning_pick.py", "one_way_day.py", "crypto_engine.py"))
        codes = set(re.findall(r'(?:append\(|return |out = \[|lines = \[|\+ \[|, )"([A-Z][A-Z0-9]{0,4})\|', src)) - {"C"}
        self.assertGreater(len(codes), 45)
        self.assertEqual(sorted(codes - set(br.PLACED)), [], "a line of the long report has no place in the short one (PLACED)")

    def test_the_bots_comparison_line_is_read_from_its_real_place(self):
        with tempfile.TemporaryDirectory() as d:
            base, rt = Path(d) / "p", Path(d) / "botking-clone-v2-runtime"
            base.mkdir(), rt.mkdir()
            (rt / "paper_state.json.auto.json").write_text(json.dumps({"cfg": {}, "state": {"duel": {"since": "2026-12-24", "d": "2026-12-30", "o": {"a": 5.0}, "tot": {"o": [2, 1, 10.0]}}}}), encoding="utf-8")
            self.assertTrue(any(l.startswith("M9D|12-30|") for l in sr._m9_lines(base, NOW)))

    def test_the_installer_brings_both_files(self):
        sh = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        for m in ("rules_book", "brief_report"):
            self.assertEqual(sh.count("%s.py download/compile failed" % m), 1)
            self.assertIn('install -m "${_d##*:}" "$WORK/%s.py"' % m, sh)
            self.assertIn("runtime %s import smoke test failed" % m, sh)


if __name__ == "__main__":
    unittest.main()

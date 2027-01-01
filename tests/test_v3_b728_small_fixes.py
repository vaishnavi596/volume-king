"""B728 (owner 31 Dec 09:10 "वो बहुत छोटा है, उसको थोड़ा बड़ा करने की जरूरत है" and the small faults of that morning's report): bigger arrows, the liq warning where
the averages can be held back, the watchlist's last good O while the market is closed, two report lines, and a first report that waits for memory."""
import ast
import sys
import textwrap
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import brief_report as br   # noqa: E402
import clone_signal_runner as R   # noqa: E402
import crypto_engine as ce   # noqa: E402
import crypto_page as cp   # noqa: E402
import fold_mark   # noqa: E402
import test_v3_b667_phone_page as P   # noqa: E402
import v3_tree_patch as tp   # noqa: E402

SRC = {n: (ROOT / "src" / (n + ".py")).read_text(encoding="utf-8") for n in ("main", "crypto_one", "rules_home", "v3_morning_page", "crypto_page")}
RUN = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
GATE = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
LADDER = {"lev": 15, "base": 15.0, "avg": 11.0, "mult": 1.1, "max_avg": 8, "steps": [0.952], "guard": True, "stop_pct": 10.0, "on": True}


class Arrow(unittest.TestCase):
    def test_three_pictures_and_big_enough(self):
        ft = P.FT()
        self.assertEqual([fold_mark.mark(ft, x, "g").a[0] for x in (True, False, None)], ["KEYBOARD_ARROW_UP", "KEYBOARD_ARROW_DOWN", "CHEVRON_RIGHT"])
        b = fold_mark.button(ft, False, "g", "p")
        self.assertGreaterEqual(b.k["width"], 36)
        self.assertGreaterEqual(b.k["content"].k["size"], 26)
        for n in ("crypto_one", "rules_home", "v3_morning_page"):
            self.assertNotIn("▾", SRC[n], n)   # no small letter arrow left on these pages
        self.assertEqual(SRC["crypto_one"].count("fold_mark.button("), 2)

    def test_a_repaint_in_place_turns_the_arrow(self):
        class Icon:
            def __init__(self, name):
                self.name = name
        a = Icon("KEYBOARD_ARROW_DOWN")
        self.assertEqual(tp.patch(a, Icon("KEYBOARD_ARROW_UP")), (True, 1))
        self.assertEqual(a.name, "KEYBOARD_ARROW_UP")


class Liq(unittest.TestCase):
    def test_the_held_average_is_seen(self):
        self.assertTrue(cp.range_safe(10, LADDER))   # what the page went by until now
        self.assertEqual(cp.liq_kind(10.0, LADDER)[0], "held")
        self.assertEqual(cp.liq_kind(10.0, dict(LADDER, guard=False))[0], None)
        self.assertEqual(cp.liq_kind(10.0, dict(LADDER, max_avg=5))[0], "all")   # five averages, all within 4.8 %: liq 8.5 % away
        self.assertEqual(cp.liq_kind(10.0, dict(LADDER, lev=8)), (None, cp.liq_kind(10.0, dict(LADDER, lev=8))[1]))
        self.assertEqual(cp.liq_kind(10.0, {}), (None, 0))

    def test_same_as_the_engine(self):
        """The engine's own liquidation price of a filled ladder says the same distance."""
        for lev, n in ((15, 5), (15, 8), (10, 5), (8, 3)):
            cf = dict(LADDER, lev=lev, max_avg=n, guard=False, stop_pct=60.0)   # the stop far away, so every average comes
            sd = {"side": "L", "qty": 0.0, "cost": 0.0, "margin": 0.0}
            px, first = 100.0, 100.0
            sizes = [cf["base"]] + [cf["avg"] * cf["mult"] ** i for i in range(n)]
            for i, m in enumerate(sizes):
                px = px * (1 - 0.952 / 100) if i else px
                sd["qty"] += m * lev / px
                sd["cost"] += m * lev
                sd["margin"] += m
            liq = ce.liq_price(sd, lev=lev)
            self.assertAlmostEqual(cp.liq_kind(60.0, cf)[1], 100 - liq / first * 100, places=2)

    def panel(self, coins, cfg):
        c = {k: k for k in ("BG", "PANEL", "PANEL2", "GOLD", "GREEN", "RED", "WHITE", "MUTED", "BORDER", "LIVE", "STALE", "CALL", "PUT")}
        p = cp.CryptoPanel(P.FT(), None, None, c, lambda: True)
        p.state = {"coins": coins, "settings": {"coin_cfg": cfg}}
        p.t = lambda x, *a: P.C(str(x))
        return p, " | ".join(b.text() for b in p.warn_box(p.state, "mine"))

    def test_every_coin_it_can_hit_is_named_and_the_open_one_with_its_prices(self):
        side = {"open": True, "first": 58.5, "liq": 63.8, "liq_pct": 3.7, "n": 6}
        coins = [{"coin": "BTC", "mine": {"L": {}, "S": {}}}, {"coin": "ETH", "mine": {"L": {}, "S": {}}}, {"coin": "SOL", "mine": {"L": {}, "S": side}}]
        both = lambda **k: {"L": dict(LADDER, **k), "S": dict(LADDER, **k), "on": True}   # noqa: E731
        p, t = self.panel(coins, {"BTC": both(max_avg=5), "ETH": both(), "SOL": both()})
        self.assertIn("औसत रुक जाएँ तो liq स्टॉप से पहले: ETH, SOL 15x/10%", t)
        self.assertIn("BTC: 15x पर liq 10% स्टॉप से पहले आएगा", t)
        self.assertIn("SOL SHORT liq 63.800 (3.7% दूर), स्टॉप 64.350", t)
        coins[1]["policy"] = {"L": {"on": True}, "S": {"on": True}}   # the new rule takes the next trade there: its stop is always first
        p.state["settings"]["policy"] = {"ETH": {"L": {"on": True}, "S": {"on": True}}}
        self.assertNotIn("ETH", " | ".join(b.text() for b in p.warn_box(p.state, "mine")))
        self.assertEqual(self.panel(coins[:1], {"BTC": both(lev=8)})[1], "")


class ClosedO(unittest.TestCase):
    good = {"bullish": 30, "bearish": 70, "reason": "OK", "t": 100}
    flat = {"reason": "OI change balanced", "t": 200, "closed": True}

    def test_the_last_good_one_stays_until_a_new_good_one(self):
        k = R.closed_lean(self.good, self.flat)
        self.assertEqual((k["bullish"], k["t"], k["flat"]), (30, 100, self.flat))
        later = dict(self.flat, t=300)
        self.assertEqual(R.closed_lean(k, later)["flat"], later)
        self.assertNotIn("flat", R.closed_lean(k, later)["flat"])
        new = {"bullish": 60, "bearish": 40, "t": 400}
        self.assertIs(R.closed_lean(k, new), new)
        self.assertIs(R.closed_lean(None, self.flat), self.flat)

    def test_the_open_market_gets_what_it_always_got(self):
        """Before: the plain reading without a side. The open cycle is given exactly that one again."""
        self.assertIs(R.open_lean(R.closed_lean(self.good, self.flat)), self.flat)
        self.assertIs(R.open_lean(self.good), self.good)
        i = RUN.index("def cycle(")
        body = RUN[i:RUN.index("\ndef ", i + 10)]
        self.assertLess(body.index("return out"), body.index("open_lean(v)"))
        self.assertLess(body.index("open_lean(v)"), body.index("quotes = post("))   # before anything of the open market reads it

    def test_cycle_closed_then_open(self):
        old = {n: getattr(R, n) for n in ("oi_snapshot", "regular_equity_hours")}
        try:
            R.regular_equity_hours = lambda d: False
            R.oi_snapshot = lambda key, s, day, cache, **k: {"reason": "OI change balanced", "expiry": "2027-01-05"}
            out = R.cycle("k", 1798600000, 0, {"oi_lean": {s: dict(self.good) for s in R.SYMBOLS}})
            self.assertTrue(all(out["oi_lean"][s]["bullish"] == 30 and out["oi_lean"][s]["flat"]["closed"] for s in R.SYMBOLS))
        finally:
            for n, v in old.items():
                setattr(R, n, v)

    def test_balanced_is_told_from_missing(self):
        R.BOX_STATE.setdefault("oi_why", {}).update({"AAA": "OI", "BBB": "nc"})
        try:
            self.assertTrue(R.o_flat("X", self.flat))
            self.assertTrue(R.o_flat("AAA", None))
            self.assertFalse(R.o_flat("BBB", None))
            self.assertFalse(R.o_flat("X", {"reason": "Previous OI missing for a listed leg"}))
        finally:
            for n in ("AAA", "BBB"):
                R.BOX_STATE["oi_why"].pop(n, None)
        self.assertEqual(R.oi_why_code("OI change balanced"), "OI")

    def test_no_vote_reads_the_new_mark(self):
        for f in (ROOT / "backend").glob("*.py"):
            self.assertNotIn('"oeq"', f.read_text(encoding="utf-8").replace('row["oeq"] = 1', "") if f.name == "clone_signal_runner.py" else f.read_text(encoding="utf-8"), f.name)

    def test_the_watchlist_line_says_balanced(self):
        i = SRC["main"].index("    def watch_box_line(sym):")
        body = SRC["main"][i:SRC["main"].index("    board_full=set()", i)]
        env = {"txt": lambda x, *a: x, "ctxt": lambda parts, *a: "".join(x[0] for x in parts), "undecided_text": lambda *a: "", "MUTED": 0, "CALL": 1, "PUT": 2,
               "ft": types.SimpleNamespace(Row=lambda c, **k: c, Container=lambda content=None, **k: content)}
        for o0, word in ((1, "O बराबर"), (0, "O —")):
            env["srv_box_row"] = lambda s, o0=o0: {"T": {"b": 60, "s": 40}, "C": {"b": 40, "s": 60}, "F": {"b": 70, "s": 30}, **({"oeq": 1} if o0 else {})}
            exec(textwrap.dedent(body), env)
            self.assertIn(word, env["watch_box_line"]("BANKNIFTY")[0])


class Report(unittest.TestCase):
    LONG = "\n".join(["CR|FULL|चालू|rss 60MB|free 200MB|pause 122|gap 9min/0 सौदे|feed 2s|err 0",
                      "BG|30Dec 23:45|ok|58 files|good=30Dec 23:45|ok58|fail0|held0|miss9|disk20G|mem200M|" + ",".join("M:one-way-file-number-%d" % i for i in range(9))])

    def test_low_memory_has_its_own_word_and_every_missing_file_its_name(self):
        out = "\n".join(br.server_lines(self.LONG.split("\n"), []) if hasattr(br, "server_lines") else [br.text(1798600000, False, self.LONG, {}, [])])
        self.assertIn("low122", out)
        self.assertNotIn("pause122", out)
        self.assertIn("M:one-way-file-number-8", out)
        self.assertNotIn("[:160]", (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")[slice(*(lambda s: (s.index("backup-last.json"), s.index("backup-last.json") + 1800))((ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")))])

    def guard(self, kind, free, open_, fresh=False, running=False):
        """The gateway's own lines, cut out and run."""
        i = GATE.index("        if not fresh and not job[\"running\"] and kind in (")
        body = GATE[i:GATE.index("        if not fresh and not job[\"running\"]:\n", i)]
        env = {"os": __import__("os"), "time": __import__("time"), "paper_json": lambda d: d}
        src = "def f(kind, _av, fresh, job, regular_session_now):\n" + body + "        return None\n"
        ast.parse(src)
        exec(src, env)
        return env["f"](kind, free, fresh, {"running": running, "out": None, "at": 0.0}, lambda: open_)

    def test_the_first_press_waits_in_the_open_market_only(self):
        r = self.guard("brief", 180, True)
        self.assertEqual((r["wait"], r["text"]), ("LOW_RAM", ""))
        self.assertIn("मेमोरी", r["reason"])
        self.assertIsNone(self.guard("brief", 260, True))
        self.assertIsNone(self.guard("brief", 90, False))
        self.assertIsNone(self.guard("brief", 90, True, fresh=True))
        self.assertEqual(self.guard("health", 90, True)["wait"], "LOW_RAM")   # B736: the doctor's own check waits too, at a lower limit
        self.assertIsNone(self.guard("brief", None, True))

    def test_the_phone_says_it_and_does_not_ask_again(self):
        m = SRC["main"]
        i = m.index("async def copy_brief_report")
        self.assertIn('got.get("wait")=="LOW_RAM"', m[i:i + 900])
        self.assertLess(m.index("return True", i), m.index('got.get("kind")=="brief"', i))
        j = m.index('code=await desk_fetch("server_report","code")')
        self.assertIn('code.get("wait")=="LOW_RAM"', m[j:j + 500])


class SavedTime(unittest.TestCase):
    def test_an_old_copy_keeps_its_own_time(self):
        """The "19:55 का" fault: fixed in B725, held here."""
        m = SRC["main"]
        i = m.index("async def desk_save_now")
        self.assertIn('_when=float(desk_cache.get("from_disk") or time.time())', m[i:i + 900])


if __name__ == "__main__":
    unittest.main()

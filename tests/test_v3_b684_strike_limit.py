"""B684 (owner 24 Dec "हाँ, जोड़ दो"): a hand or board order's strike must be within 15 % of the name's price; the ticket's strike goes when the
name or expiry changes; every crypto method keeps its own last 15 closed trades; a 2-2 filter vote reads as a tie. Paper only."""
import json
import math
import os
import sys
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for _p in ("backend", "tests", "src"):
    sys.path.insert(0, str(ROOT / _p))
import auto_bot as ab  # noqa: E402
import crypto_engine as ce  # noqa: E402
import option_ticket as ot  # noqa: E402
from test_b318_auto_bot import make, ts  # noqa: E402

SRC = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")


class Http(Exception):
    def __init__(self, status_code, detail=""):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


class Paper:
    def __init__(self):
        self.pos, self.opened = [], []

    def open_positions(self):
        return [p for p in self.pos if p["status"] == "OPEN"]

    def open_option(self, label, inst, lot, lots, entry, *a):
        self.opened.append(label)
        self.pos.append({"symbol": label, "status": "OPEN"})
        return {"symbol": label, "entry": entry}


class Levels:
    def __init__(self, **k):
        self.levels, self.target_avg, self.stop_avg, self.limit, self.partial_pct = [], None, None, None, None
        self.lots, self.stop, self.target, self.expiry = 1, 5.0, 20.0, date(2026, 12, 29)
        self.__dict__.update(k)


def gateway(price, listed=True, fin=None):
    """The real order route and its strike check, cut out of the gateway (fastapi is not needed)."""
    cut = SRC[SRC.index('    NO_CONTRACT = "'):SRC.index("    def read_private_text(env_name")]
    cut = "\n".join(x[4:] for x in cut.splitlines()).replace('@app.post("/clone-v2/paper/open-option")\n', "")
    calls = []

    def quote_one(seg, sid):
        calls.append((seg, sid))
        if (seg, sid) == ("IDX_I", 27):
            if fin is None:
                raise Http(503, "none")
            return fin
        return 10.0
    known = {"NIFTY": ("IDX_I", 13), "BSE": ("NSE_EQ", 19585)}
    ns = {"os": os, "math": math, "json": json, "time": __import__("time"), "Optional": __import__("typing").Optional, "Header": lambda default=None: default,
          "HTTPException": Http, "PaperOpenOption": Levels, "authorized": lambda k: None, "known": known,
          "option_known": dict(known, FINNIFTY=("IDX_I", 27)), "bank_want": {("IDX_I", "27"): 1}, "quote_mode": threading.local(), "paper": Paper(),
          "server_quote_price": lambda n, age=10: (price, 0) if price and age == 120 and n in known else None, "quote_one": quote_one,
          "regular_session_now": lambda: True, "option_contract": lambda *a: {"seg": "NSE_FNO", "sid": 1, "lot": 200} if listed else None,
          "option_levels_expiry": lambda: 9e9, "entry_px_meta": {}, "paper_json": lambda d: d}
    exec(cut, ns)
    ns["calls"] = calls
    return ns


def order(ns, name="BSE", strike=4300, side="PE"):
    try:
        ns["paper_open_option"](Levels(underlying=name, strike=strike, side=side))
        return None
    except Http as e:
        return e.detail


class StrikeLimit(unittest.TestCase):
    def test_far_strike_is_refused_with_the_reason_before_any_price_call(self):
        ns = gateway(4246.0)
        why = order(ns, strike=5500)
        self.assertEqual(why, "BSE 5500 PE मना: भाव ₹4,246 है, स्ट्राइक 29.5% दूर (सीमा 15%) • पास का स्ट्राइक चुनें")
        self.assertEqual((ns["calls"], ns["paper"].opened), ([], []))
        self.assertIn("मना", order(ns, strike=3000))   # below as well

    def test_edge_near_and_index(self):
        self.assertIsNone(order(gateway(4000.0), strike=4600))      # exactly 15 %
        self.assertIsNone(order(gateway(4000.0), strike=3400))
        self.assertIn("15.1%", order(gateway(4000.0), strike=4605))   # never "15% away, limit 15%"
        self.assertIsNone(order(gateway(25280.0), "NIFTY", 25500, "CE"))

    def test_no_fresh_price_says_so_and_opens_nothing(self):
        ns = gateway(None)
        why = order(ns)
        self.assertIn("BSE का ताज़ा भाव सर्वर पर अभी नहीं है", why)
        self.assertEqual((ns["calls"], ns["paper"].opened), ([], []))

    def test_finnifty_asks_one_live_price(self):
        ns = gateway(None, fin=27000.0)
        self.assertIsNone(order(ns, "FINNIFTY", 27000, "CE"))
        self.assertEqual(ns["calls"][0], ("IDX_I", 27))
        self.assertEqual(ns["bank_want"], {})   # the index itself does not go on the options connection
        self.assertIn("मना", order(gateway(None, fin=27000.0), "FINNIFTY", 35000, "CE"))
        self.assertIn("ताज़ा भाव", order(gateway(None), "FINNIFTY", 27000, "CE"))

    def test_one_more_buy_of_an_open_contract_is_never_refused(self):
        for px in (4246.0, None):
            ns = gateway(px)
            ns["paper"].pos.append({"symbol": "BSE 5500 PE 29Dec26", "status": "OPEN"})
            self.assertIsNone(order(ns, strike=5500))
            self.assertIsNotNone(order(ns, strike=5600))

    def test_the_bot_is_untouched_but_a_board_tap_is_checked(self):
        ns = gateway(None)
        ns["quote_mode"].v = "bot"
        self.assertIsNone(order(ns, strike=5500))
        ns["quote_mode"].tap = True
        self.assertIsNotNone(order(ns, strike=5600))
        tap = SRC[SRC.index("    def auto_take(body"):SRC.index("# ---- B667: the 09:31 version")]
        self.assertLess(tap.index("quote_mode.tap = True"), tap.index("auto.take_pick("))
        self.assertIn("finally:\n            quote_mode.tap = False", tap)

    def test_switch_off_and_not_listed(self):
        with mock.patch.dict(os.environ, {"BOTKING_STRIKE_MAX_PCT": "0"}):
            self.assertIsNone(order(gateway(None), strike=9000))
        self.assertIn("सर्वर की सूची में नहीं", order(gateway(4246.0, listed=False)))

    def test_closing_editing_and_the_morning_bot_do_not_use_the_check(self):
        self.assertEqual(SRC.count("strike_refusal("), 2)   # the definition and the one hand / board order route

    def test_the_words_fit_the_phone(self):
        for ns, a in ((gateway(55246.0), ("NIFTY", 95500, "PE")), (gateway(None), ("FINNIFTY", 27000, "CE"))):
            why = order(ns, *a)
            self.assertLessEqual(len(why), 120)   # the phone cuts a refusal at 120 letters
            self.assertLess(len(json.dumps({"detail": why}, ensure_ascii=False).encode()), 512)   # an older phone reads 512 bytes
        self.assertIn('"नहीं लिया: "+str((res or {}).get("detail") or', MAIN)   # the board shows the words, not HTTP_422


class StrikeFollows(unittest.TestCase):
    def test_owner(self):
        o = ["BSE", "Nearest", "2026-12-29"]
        self.assertEqual(ot.strike_owner(o, "BSE", "Nearest", ""), (True, o))                      # a reload keeps strike and date
        self.assertTrue(ot.strike_owner(o, "BSE", "Manual", "2026-12-29")[0])                     # same date by another button
        for now in (("NIFTY", "Nearest", ""), ("BSE", "Next", ""), ("BSE", "Nearest", "2027-01-25"), ("BSE", "Manual", "2027-01-25")):
            self.assertFalse(ot.strike_owner(o, *now)[0], now)
        self.assertEqual(ot.strike_owner(["BSE", "Next", ""], "BSE", "Next", "2027-01-25"), (True, ["BSE", "Next", "2027-01-25"]))
        for bad in (None, "", [], ["BSE"], {"a": 1}):
            self.assertFalse(ot.strike_owner(bad, "BSE", "Nearest", "")[0])


def row(t, track, coin="SOL", why="TP"):
    return {"t": t, "coin": coin, "track": track, "side": "L", "why": why, "avg": 1, "px": 1, "qty": 1, "pnl": 1.0, "n": 1, "gap": False}


class CryptoRecent(unittest.TestCase):
    def test_a_quiet_method_keeps_its_own_15(self):
        rows = [row(i, "filter_bot") for i in range(20)] + [row(100 + i, "anmol_stop") for i in range(200)]
        out = ce.keep_recent(rows, 60)
        self.assertEqual([r["t"] for r in out if r["track"] == "filter_bot"], list(range(5, 20)))
        self.assertEqual(len(out), 75)
        self.assertEqual(out, sorted(out, key=lambda r: r["t"]))
        self.assertEqual(ce.keep_recent([], 60), [])
        st = {"coins": [{"coin": "SOL", "mine": {"track": "anmol_stop"}, "tracks": {}}], "recent": out}
        self.assertEqual(sum(1 for r in ce.trim_state(st, "mine")["recent"] if r["track"] == "filter_bot"), 15)
        self.assertEqual({r["track"] for r in ce.trim_state(st, "filter_bot")["recent"]}, {"filter_bot"})

    def test_gold_and_silver_have_their_own_15(self):
        rows = [row(i, "anmol_stop", "GOLD") for i in range(20)] + [row(100 + i, "anmol_stop") for i in range(200)]
        for out in (ce.keep_recent(rows, 60), ce.trim_state({"coins": [{"coin": c, "mine": {"track": "anmol_stop"}} for c in ("GOLD", "SOL")], "recent": ce.keep_recent(rows, 60)}, "mine")["recent"]):
            self.assertEqual([r["t"] for r in out if r["coin"] == "GOLD"], list(range(5, 20)))

    def test_start_fills_from_the_ledger_and_reads_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "ledger.jsonl")
            led = [row(i, "filter_bot") for i in range(30)] + [row(100 + i, "anmol_stop") for i in range(300)]
            with open(p, "w") as fh:
                fh.write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in led) + "{broken\n")
            before = open(p, "rb").read()
            out = ce.seed_recent(led[-120:], p)
            self.assertEqual([r["t"] for r in out][:15], list(range(15, 30)))
            self.assertEqual(len(out), 135)                                  # nothing twice
            self.assertEqual(ce.seed_recent(out, p), out)                    # the next start changes nothing
            self.assertEqual(open(p, "rb").read(), before)
            self.assertEqual(len(ce.seed_recent([], p, max_bytes=2000)), 15)   # a big file: only its end is read
        self.assertEqual(ce.seed_recent([row(1, "x")], "/nonexistent/ledger"), [row(1, "x")])


class TieWords(unittest.TestCase):
    def why(self, votes):
        t = [ts(10, 0)]
        bot, _o, _l = make(lambda: t[0])
        box = {"ok": True}
        sig = {"5m": {"votes": votes}}
        bot.deps["signals"] = lambda n: (box, sig)
        with mock.patch.object(ab, "box_confidence", lambda r: (1, 60.0, 5)):
            bot.state["status"] = {"BSE": {"at": t[0], "box_dir": 1, "box": 60, "filter_dir": 0, "filter": 0}}
            bot.state["pool"] = {"extras": ["BSE"]}
            bot.cfg["pool"] = dict(bot.cfg.get("pool") or {}, enabled=True)
            with mock.patch.object(ab.wv_engine, "on", lambda now: False):
                return next(r for r in bot.board()["rows"] if r["n"] == "BSE")["why"]

    def test_words(self):
        names = [k for k in ab.CATEGORY if k not in ab.VOTE_DROP][:5]
        v = lambda *d: [[names[i], x] for i, x in enumerate(d)]
        self.assertEqual(self.why(v(1, 1, -1, -1)), "बॉक्स ▲60% • फ़िल्टर बराबर (2 ऊपर, 2 नीचे)")
        self.assertEqual(self.why(v(1, 1, -1)), "बॉक्स ▲60% • फ़िल्टर =0% (सिर्फ़ 3 वोट, चाहिए 4)")
        self.assertEqual(self.why([]), "बॉक्स ▲60% • फ़िल्टर =0% (सिर्फ़ 0 वोट, चाहिए 4)")
        self.assertEqual(self.why(v(-1, -1, -1, 1)), "बॉक्स ▲60% • फ़िल्टर ▼75%")


if __name__ == "__main__":
    unittest.main()

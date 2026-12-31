"""B733 (owner 31 Dec 12:36 "पूरी रिपोर्ट आवे, कोई कैप्शन नहीं छूटे, कोई रिपोर्ट नहीं छूटे"): the one report carries what the pages show, in short codes; a part without data is named; no id, key or field goes out."""
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "src"), str(ROOT / "tests")]
import flet as ft   # noqa: E402
import page_copy as pc   # noqa: E402
import report_screens as rs   # noqa: E402
import v3_report_codes as codes   # noqa: E402
import test_v3_b727_crypto_one as t727   # noqa: E402
from screen_map_b733 import place   # noqa: E402
from test_v3_b731_page_copy import NoServer   # noqa: E402

MAIN = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
ID, KEY = "91827364", "aB3dE5fG7hJ9kL1mN3pQ5r"


def crypto_ctx():
    st = json.loads(json.dumps(t727.state()))
    g = next(x for x in st["coins"] if x["coin"] == "GOLD")
    g["mine"]["L"] = {"open": True, "on": True, "n": 3, "max": 10, "avg": 3580.22, "qty": 0.17, "first": 3647.79, "last": 3544.6, "margin": 40, "liq": 3358.33, "liq_pct": 5.8, "next": 3490.52, "tp": 3637.51, "upnl": 3.4,
                      "wallet": 649, "cycles": 2, "pnl": 17.29}
    sol = json.loads(json.dumps(t727.SOL))
    for d in (sol.get("sides") or {}).values():
        d["uid"], d["key_err"] = ID, "client id %s refused %s" % (ID, KEY)
    c, dc = {"state": st, "state_ok_at": time.monotonic()}, {"demo_state": sol, "rules_state": t727.RULES}
    return {"panel": pc.panel_of(ft, NoServer(), dict(t727.COLS), c, dc), "crypto": st, "demo": sol, "rules": t727.RULES}


NOW = 1798707600.0
SHARE = {
    "now": NOW, "healthy": 24, "bot": ["आज 5/200 सौदे • चालू", "NIFTY: बॉक्स 51.2% • फ़िल्टर 75.0% • वर्ग 2/4 • समय-सीमा के बाहर", "13:40:39 आज की चाल: सावधान"],
    "book": {"capital": {"now": 92250, "day_peak": 92250, "day_at": NOW, "all_peak": 269591, "all_day": "2026-12-04"}, "orders": [
        {"id": 1, "status": "OPEN", "symbol": "INDIGO 5350 PE 25Jan27", "qty": 450, "entry": 147.9, "ltp": 150.15, "stop": 137.55, "target": 155.3, "floating_pnl": 1012},
        {"id": 2, "status": "CLOSED", "symbol": "BSE 4150 PE 25Jan27", "net_pnl": 1256}]},
    "cap": {"capital": 100000, "free": 10782, "max_loss": 6456, "warnings": ["कुल जोखिम तय सीमा से ऊपर"]}, "advice": {"items": [{"id": 1, "action": "EXIT", "r": 0.22, "agree_pct": 29}]},
    "momentum": {"v": 90934, "cash": 56, "pct": -9.07, "nifty": -0.8, "guard": -9.07, "guard_on": True, "next": "2027-03", "leave": [], "rows": [{"s": "SBC", "g": -18.1}, {"s": "RUBICON", "g": 1.9}]},
    "review": {"ok": True, "scoreboard": [{"signal": "T", "right": 97, "total": 184}], "reviews": [{"symbol": "BSE 4150 PE 25Jan27", "pnl": 1422, "agree_pct": 67, "wrong": ["T", "C"], "right": ["5m"], "closed_at": NOW - 60, "why": ["मुनाफ़ा ₹1,422 • टारगेट मिला • 5 मिनट में", "कैसे: भाव सीधे टारगेट तक गया — दिशा सही थी।", "एंट्री पर 67% संकेत आपकी दिशा में (8 साथ, 4 विरुद्ध)।"]},
                                                                                               {"symbol": "NIFTY 25350 CE 05Jan27", "pnl": 605, "agree_pct": 75, "wrong": [], "closed_at": NOW - 3 * 86400}]},
    "shadow": {"ok": True, "lines": ["हर बॉक्स अकेले 15 मिनट बाद सही: C 58% (614 में) • T 61% (814 में)", "गैप की दिशा आगे चली (गैप-अप=तेज़ी): 32% (662 में)"]},
    "cards": {"morning": {"v": 1, "vol_x": 3.0, "picks": [], "sum": {}, "five": {"picks": [{"n": "JIOFIN", "s": "CE", "x": 1.95, "mv": 0.64, "low": -3692, "h": {"net": -1181}}], "sum": {"m": {"n": 15, "w": 5, "avg": -2233, "worst": -19100, "cost": 249}},
                          "check": {"n": 15, "of": 60}}, "both": {"eras": [{"from": "2026-12-24", "to": "2026-12-28", "m": "4o", "v": {"a": [40, 26, 647], "o": [40, 26, 300]}}]}}},
    "watch": [("NIFTY", "₹25710.9", {"V": {"d": 1, "p": 69}, "T": {"b": 88, "s": 0}, "C": {"b": 50, "s": 50}, "F": {}, "O": {"b": 0, "s": 61}}, {"n": 53, "w": 27, "net": -7212, "days": [["2026-12-30", 0, 0, 0, 0, 0, 0, 0, 0.7, -1.2]]})],
    "chain": "NIFTY 2027-01-05|maxpain 25600", "settings": "bot 200/day open10", "arm": {"home": "ARM: अभी कोई कोशिश नहीं दिखी"}, "age": {"line": "F ताज़ा 5/5"}, "alerts": []}


class Screens(unittest.TestCase):
    def setUp(self):
        self.ctx = dict(crypto_ctx(), **SHARE)
        self.out = rs.lines(self.ctx)
        self.t = "\n".join(self.out)

    def test_every_part_is_there(self):
        self.assertNotIn("|ERR", self.t)
        for w in ("KEY|", "#5 CRYPTO", "CQ|fund", "LW|", "BTC|", "ETH|", "SOL|", "GOLD|", "SILVER|", " L|old 3/10 @3580.2 u+3.4 tp3637.5", "lq3358.3(5.8%) nx3490.5", " set|", " new|", " auto|", "XC|", "#6 DEMO", "DM|SOL", "DM|ETH", "DK|", "#7 SCREENS",
                  "HM|used92250 peak92250", "CE 0/0+0 PE 1/0+1256", "AB|5/200 चालू|NF b51.2 f75 2/4", "LG|13:40:39", "OP|INDIGO 5350P q450 @147.9>150.15 sp137.55 tg155.3 u+1012|EXIT R0.22 yes29%", "HD|v90934", "SBC-18 RUBICON+2",
                  "PK5|JIOFINC 1.9x +0.6% low-3692 h-1181", "RV|T 97/184", "BSE 4150P +1422 T 5m direct yes67%(8-4) ok:5m bad:T,C", "NIFTY 25350C +605", "PC5|m n15 w5 avg-2233", "ERA|", "PST|11-24Dec|", "SHD|box C 58%/614 T 61%/814|gap 32%/662", "OC|", "SET|",
                  "WL|NF 25710.9 +69 T88 C= F? O-61 27/53-7212", "HL|NF 0.7/1.2", "ARM|", "AGE|", "OK24", "SCR|parts "):
            self.assertIn(w, self.t)
        self.assertEqual(self.t.count("SCR|"), 1)

    def test_no_id_key_or_field(self):
        for x in (ID, KEY, "secret", "130."):
            self.assertNotIn(x, self.t)

    def test_a_part_without_data_is_named(self):
        out = rs.lines({})
        last = out[-1]
        for c in ("CQ", "DM", "HM", "AB", "HD", "PK", "RV", "WL", "ARM"):
            self.assertIn("%s|no data" % c, out)
            self.assertIn(c, last)
        self.assertTrue(last.startswith("SCR|parts 0/"))

    def test_a_broken_part_takes_only_itself(self):
        out = rs.lines(dict(self.ctx, momentum={"rows": [5]}))
        self.assertTrue([x for x in out if x.startswith("HD|ERR")])
        self.assertTrue([x for x in out if x.startswith("WL|NF")])

    def test_another_part_of_the_app_adds_its_warning(self):
        rs.EXTRA.append(("MN", lambda ctx: "MN|SOL S need45 have30"))
        try:
            self.assertIn("MN|SOL S need45 have30", rs.lines(self.ctx))
        finally:
            rs.EXTRA.pop()

    def test_words_are_not_cut(self):
        why = "समय-सीमा के बाहर " * 8
        t = "\n".join(rs.lines(dict(SHARE, bot=["NIFTY: बॉक्स 51.2% • फ़िल्टर 75.0% • वर्ग 2/4 • " + why.strip()])))
        self.assertIn(why.strip(), t)

    def test_every_line_of_the_crypto_and_demo_pages_has_its_place(self):
        """A new caption on these pages fails here until it has a code in the report (or is left out on purpose in screen_map_b733)."""
        c, dc = {"state": self.ctx["crypto"], "state_ok_at": time.monotonic()}, {"demo_state": self.ctx["demo"], "rules_state": t727.RULES}
        page = pc.crypto(ft, NoServer(), dict(t727.COLS), c, dc) + pc.demo_page(ft, NoServer(), dict(t727.COLS), dc)
        lost = sorted({x for x in page if x.strip() and not place(x.strip())})
        self.assertEqual(lost, [])

    def test_the_crypto_money_card(self):
        """B734: with B732 on the server, its table and its nearer stop are in the report, and every line of the opened card has its place."""
        fund = {"rows": [], "tab": {"SOL": {"lev": 10, "stop": [25], "n": [4] * 7, "L": [59, 100, 140, 180, 220, 260, 300], "S": [58, 99, 139, 179, 219, 259, 299]}}}
        ctx = dict(self.ctx, fund=fund)
        ctx["crypto"]["coins"][0]["mine"]["S"] = {"open": True, "n": 1, "max": 5, "avg": 100.0, "first": 100.0, "liq": 106.0, "pull": 105.5}
        t = "\n".join(rs.lines(ctx))
        self.assertIn("FT|L/S $|SOL 10x stop25 5%:59/58 10%:100/99", t)
        self.assertIn("CUT BEFORE LIQ 105.5", t)

    def test_put_before_the_cover_line_and_counted_again(self):
        t = codes.brief_add("BKR|x\n#4 SERVER\nCOV|rules 18/18\nEND|4 lines", ["#5 CRYPTO", "CQ|1"]).split("\n")
        self.assertEqual(t, ["BKR|x", "#4 SERVER", "#5 CRYPTO", "CQ|1", "COV|rules 18/18", "END|6 lines"])
        self.assertEqual(codes.brief_add("BKR|x", ["A"]).split("\n")[-1], "END|3 lines")

    def test_the_button_reads_small_answers_only(self):
        a = MAIN.index("    async def report_screen_lines(doctor):")
        part = MAIN[a:MAIN.index("    async def copy_brief_report():")]
        for heavy in ("report_health", "full_report", "brief_report("):
            self.assertNotIn(heavy, part)
        self.assertIn("await asyncio.to_thread(build)", part)
        b = MAIN[MAIN.index("    async def copy_brief_report():"):]
        self.assertIn("v3_brief_put(text,await report_screen_lines(r))", b[:6000])


if __name__ == "__main__":
    unittest.main()

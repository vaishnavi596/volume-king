"""B712 (owner 29 Dec 2026 "तीनों बनाओ", picture home-clean-wireframe): the clean Home - today's names, the bot's account, one line each for the rest; every record moved to the Reports page; two switches; alerts."""
import importlib.util
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
import test_v3_b667_phone_page as P  # noqa: E402
import v3_morning_page as mp  # noqa: E402
import v3_server_desk as desk  # noqa: E402

SRC = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
DAY = "2026-12-31"
FIVE = {"on": True, "five": True, "d": DAY, "names": ["NIFTY", "SENSEX", "BANKNIFTY", "MARUTI", "TCS"], "why": None, "res": {"NIFTY": [2, 1, -732.0], "SENSEX": [1, 1, 0.0], "BSE": [1, 0, 90.0]},
        "other": ["BSE"], "next": {"for": "2027-01-01", "names": ["NIFTY", "BSE"]}}


def line(n, w, net, tn=None, tnet=None, **k):
    return dict({"n": n, "open": 0, "w": w, "l": n - w, "net": net, "tn": tn or n, "tw": w, "tnet": net if tnet is None else tnet}, **k)


def both(**k):
    b = {"m": line(5, 1, -300, 10, -5204), "a": line(5, 2, 1120, open=1), "o": line(5, 2, 640, open=1), "z": line(9, 4, -880, **{"from": DAY}), "s2": line(3, 2, 700, 9, 2479, lvl=500.0, loss=1000.0),
         "f2": line(2, 1, 300, 6, 2524), "r": line(4, 2, -848), "lk": line(4, 2, 5, 30, -6920), "p": line(4, 2, 5, 30, -1), "l136": {"on": True, "all": 1, "next": 3, "lost": 1}}
    b["era"] = {"from": DAY, "m": "5a", "a": {"n": 4, "net": 1033, "tn": 14, "tnet": 2044}, "o": {"n": 4, "net": 611, "tn": 14, "tnet": 777}}
    b["eras"] = [{"from": "2026-12-28", "to": "2026-12-30", "m": "4o", "v": {"a": [54, 27, -5932.0], "o": [54, 27, -5000.0]}}]
    b.update(k)
    return b


def home(n5=FIVE, opened=(), **k):
    act = {"n5": n5, "go_report": None, "ask_close": None, "opened": lambda x: x in opened, "flip": lambda x: None}
    return P.page().home(dict(P.V, **k), DAY, act).text()


class Home(unittest.TestCase):
    def test_todays_names_with_their_trades_and_tomorrows(self):
        t = home(both=both())
        for s in ("आज के 5 नाम", "रात में चुने • मुख्य बोट इन्हीं में", "MARUTI", "सौदे 2", "-₹732", "चल रहा", "सौदे –", "आज के बाकी सौदे: BSE +₹90", "1 जनवरी के लिए: NIFTY • BSE"):
            self.assertIn(s, t)
        self.assertNotIn("पुराने नाम", t)

    def test_without_a_list_the_old_four_and_the_reason(self):
        n5 = {"on": True, "five": False, "d": DAY, "names": ["NIFTY", "BANKNIFTY", "SENSEX", "BSE"], "why": "रात की सूची नहीं बनी", "res": {}, "other": [], "next": {"for": "2027-01-01", "names": [], "why": "कोई नाम पास नहीं हुआ"}}
        t = home(n5)
        for s in ("आज के 4 नाम", "पुराने नाम", "रात की सूची नहीं बनी, इसलिए बोट पुराने 4 नामों में ही सौदा लेता है", "5 नाम नहीं बने (कोई नाम पास नहीं हुआ): उस दिन पुराने 4 नाम"):
            self.assertIn(s, t)
        self.assertIn("शाम की छन्नी में 3 ही नाम पास हुए", home(dict(FIVE, names=["NIFTY", "TCS", "BSE"])))

    def test_one_account_from_one_day_over_closed_trades_only(self):
        t = home(both=both())
        for s in ("बोट का हिसाब", "सब 31 दिसं से • सिर्फ़ कटे सौदे", "मुख्य बोट", "1-3-6: 1 हार, अगला 3 लॉट", "+₹1,033", "+₹2,044", "हमेशा 1 लॉट पर", "+₹777", "पुराने 4 नाम", "₹500 / -₹1,000 पर रुकना",
                  "रोज़ पहले 2 सौदे", "उल्टा होता तो", "3% पर चालू, 0.5% लौटे", "पुराना नियम (28 दिसं से): मुख्य बोट -₹5,932, 54 सौदे", "रिपोर्ट पेज"):
            self.assertIn(s, t)
        self.assertNotIn("+₹1,120", t)   # the figure with the open trade in it
        for s in ("10/5", "15/5", "5 मिनट पर", "नियम ने रोके", "हेज का रिकॉर्ड", "पीछे का हिसाब •", "तैयार सूची"):
            self.assertNotIn(s, t)

    def test_line_4_opens_on_a_tap_and_the_rest_is_on_the_reports_page(self):
        self.assertNotIn("BSE | CALL", home(both=both()))
        self.assertIn("BSE | CALL", home(opened=("five931",), both=both()))
        t = P.page().records(dict(P.V, both=both()), DAY, {"ask_skip": None, "ask_close": None}).text()
        for s in ("दोनों बोट, अलग-अलग", "नियम बदलने से पहले के हिस्से", "28 दिसं", "-₹5,932", "पीछे का हिसाब", "हेज का रिकॉर्ड", "पेपर जाँच का हाल", "तैयार सूची"):
            self.assertIn(s, t)

    def test_an_older_server_or_a_half_answer_never_breaks_home(self):
        for n5 in (None, {}, {"names": []}, dict(FIVE, next=None, res=None, other=None)):
            for b in ({}, {"m": {}}, {"m": {}, "a": {}, "era": None}, both(era={}, eras=[]), both(era={"from": None}, eras=[{}])):
                self.assertIn("4", home(n5, both=b))

    @unittest.skipUnless(importlib.util.find_spec("flet"), "flet is not here")
    def test_with_the_real_flet_controls(self):
        import flet as ft
        ui = {k: "#111111" for k in ("WHITE", "GOLD", "GREEN", "RED", "MUTED", "BORDER", "PANEL", "PANEL2", "BG", "CALL", "PUT", "NAME", "ORANGE", "LIVE")}
        ui.update(txt=lambda s, size=14, color=None, bold=False: ft.Text(str(s), size=size, color=color), ctxt=lambda parts, size=12, bold=False: ft.Text(spans=[ft.TextSpan(str(x)) for x, _c in parts], size=size),
                  sgn_col=lambda v: "#00ff00", fold=lambda key, title, controls, default_open=False: ft.Column([ft.Text(title)] + list(controls)))
        p, v, act = mp.Page(ft, ui), dict(P.V, both=both()), {"n5": FIVE, "opened": lambda k: True, "flip": lambda k: None, "go_watch": None, "ask_skip": None, "ask_close": None}
        seen = []

        def walk(c, up=None):
            seen.append(c)
            if isinstance(up, ft.Column):
                self.assertFalse(getattr(c, "expand", None), "an expanding child in a column is a grey block on the phone")
            for x in ([c.content] if getattr(c, "content", None) is not None else []) + list(getattr(c, "controls", None) or []):
                walk(x, c)
        for c in (p.home(v, DAY, act), p.records(v, DAY, act), p.watch_line(v, act), p.line(5, "a", "b", "#111111", None, False)):
            c.before_update()
            walk(c)
        self.assertGreater(len(seen), 200)


class Wiring(unittest.TestCase):
    def test_home_order_and_what_left_it(self):
        d = SRC[SRC.index("    def dashboard():"):SRC.index('    search=ft.TextField(label="खोजें"')]
        order = [d.index(x) for x in ("update_bar()", 'desk_host("conn"', "report_button_row()", "desk_positions_card()", 'desk_host("alerts"', 'desk_host("morning",morning_home)', 'desk_host("momentum"', 'desk_host("mstrip"', "doctor_home_strip()")]
        self.assertEqual(order, sorted(order))
        self.assertNotIn("shadow_card", d)
        r = SRC[SRC.index("    def reports():"):]
        self.assertIn('remembered_fold("rep_records"', r[:9000])
        self.assertIn('fold("शैडो जाँच",[shadow_card()])', r[:9000])

    def test_two_switches_only_once_the_server_knows_them(self):
        for k in ("ab_c136", "ab_n5"):
            i = SRC.index("    %s=ft.Switch(" % k)
            self.assertIn("visible=False", SRC[i:i + 160])
        self.assertIn('for _sw,_k in ((ab_c136,"count136"),(ab_n5,"night5"),(ab_s3,"stop3"),(ab_ow,"oneway"),(ab_ss,"side70"),(ab_tm,"today")):\n                if isinstance(res.get(_k),bool):\n                    _sw.visible=True', SRC)
        self.assertIn('if _sw.visible:cfg[_k]=bool(_sw.value)', SRC)
        self.assertIn("ab_on,ab_n5,ab_136,ab_c136,", SRC)

    def test_a_changed_switch_stays_until_it_is_saved(self):
        """Pages audit of 29 Dec: some fields of this card sprang back within seconds when "सेव करें" was not pressed. The rule switches must not: run with the card's own code."""
        import asyncio
        import textwrap
        import time
        from types import SimpleNamespace as NS
        rule = {"name": "NIFTY", "min_box": 70, "min_filter": 70, "lots": 1, "start": "09:20", "end": "15:15"}
        srv = {"ok": True, "enabled": True, "max_day": 200, "max_open": 5, "lots136": True, "count136": True, "night5": True, "stop3": True, "rules": [rule, dict(rule, name="SENSEX")]}
        sent = []

        def config(cfg=None):
            if cfg is not None:
                sent.append(cfg)
                srv.update({k: v for k, v in cfg.items() if k != "rules"})
            return dict(srv)
        ctl = lambda *a, **k: NS(**dict({"value": a[0] if a else None, "visible": True, "expand": None, "controls": []}, **k))
        ft = NS(Switch=ctl, Dropdown=ctl, TextField=ctl, Text=ctl, Column=ctl, Container=ctl, dropdown=NS(Option=lambda x: x), KeyboardType=NS(NUMBER=1), TextOverflow=NS(ELLIPSIS=1))
        env = dict(ft=ft, asyncio=asyncio, time=time, MUTED="m", NAME_COL="n", GREEN="g", RED="r", GOLD="o", WHITE="w", note=lambda *a: a, txt=lambda *a: NS(), log_error=lambda *a: self.fail(a),
                   page=NS(update=lambda: None, run_task=lambda *a: None), clone_v2_gateway=NS(auto_config=config, auto_status=lambda: {"ok": True, "names": {}}), ab_strip_set=lambda: None, names_now=__import__("names_now"), desk_cache={}, desk_hosts_refresh=lambda *a: None)   # B713, B737
        exec(textwrap.dedent(SRC[SRC.index("    ab_on=ft.Switch("):SRC.index("    ab_last=[0.0]")]), env)
        load, save = lambda: asyncio.run(env["ab_load"]()), lambda: asyncio.run(env["ab_save"]())
        load()
        sw = [env[k] for k in ("ab_136", "ab_c136", "ab_n5", "ab_s3")]
        self.assertTrue(all(s.visible and s.value for s in sw))
        for s in sw:
            s.value = False
            s.on_change(None)
            load()
            env["ab_name"].value = "SENSEX"
            env["ab_name"].on_change(None)   # another name's fields come in, the switch stays
            load()
            self.assertFalse(s.value)
            self.assertIn("अभी लागू नहीं", env["ab_msg"].value)
        self.assertEqual(sent, [])
        save()
        self.assertEqual([sent[-1][k] for k in ("lots136", "count136", "night5", "stop3")], [False] * 4)
        srv["night5"] = True   # changed somewhere else after the save: the card follows the server again
        load()
        self.assertEqual([s.value for s in sw], [False, False, True, False])

    def test_only_hand_trades_need_an_act(self):
        self.assertIn('it.get("level")=="act" and it.get("id") in _hand', SRC)


class Alerts(unittest.TestCase):
    O = [{"id": "h", "symbol": "BSE 1 CE", "status": "OPEN", "bot": False}, {"id": "b", "symbol": "NIFTY 1 PE", "status": "OPEN", "bot": True}, {"id": "c", "symbol": "TCS 1 CE", "status": "CLOSED", "bot": False}]

    def test_only_the_owners_own_open_trades(self):
        ev = [{"id": i, "closed_at": 5, "symbol": i} for i in "hbc"]
        ch = [{"id": i, "at": 5, "symbol": i} for i in "hbcx"]
        e, c = desk.own_alerts(ev, ch, self.O)
        self.assertEqual(([x["id"] for x in e], [x["id"] for x in c]), (["h", "c"], ["h"]))
        self.assertEqual(desk.own_alerts(ev, ch, [{"id": "h"}]), (ev, ch))   # an older server: nothing is hidden
        self.assertEqual(desk.own_alerts(None, None, None), ([], []))

    def test_no_repeats_and_the_time_in_front(self):
        a = desk.add_alerts(None, [("सलाह • BSE 1 CE: स्टॉप ऊपर करें", "yellow")], "10:05")
        a = desk.add_alerts(a, [("सलाह • BSE 1 CE: स्टॉप ऊपर करें", "yellow"), ("TCS 1 CE: टारगेट लगा • +90.00", "green")], "10:20")
        self.assertEqual([m[0] for m in a], ["10:20 • सलाह • BSE 1 CE: स्टॉप ऊपर करें", "10:20 • TCS 1 CE: टारगेट लगा • +90.00"])
        self.assertEqual(desk.live_alerts(a, self.O), a)
        shut = [dict(self.O[0], status="CLOSED")] + self.O[1:]
        self.assertEqual([m[0] for m in desk.live_alerts(a, shut)], ["10:20 • TCS 1 CE: टारगेट लगा • +90.00"])


if __name__ == "__main__":
    unittest.main()

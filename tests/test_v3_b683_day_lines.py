"""B683 (owner 24 Dec "हाँ, डाल दो", picture approved; three more record lines the owner asked to try): "₹500 पर रुकता तो" and the others beside the old bot - its own trades, no NEW trade once the day's
closed net reaches the level, trades open at that moment with their real result; the bot itself trades on all day."""
import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import auto_bot as ab  # noqa: E402
import test_v3_b667_phone_page as ph  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ts(d, h, m):
    return datetime(2026, 12, d, h, m, tzinfo=IST).timestamp()


class Pick(unittest.TestCase):
    def test_stops_at_the_level_and_keeps_open_trades(self):
        tr = [(ts(24, 9, 20), ts(24, 9, 30), 300.0, "a"), (ts(24, 9, 25), ts(24, 9, 40), 250.0, "b"),   # 550 at 09:40 -> stop
              (ts(24, 9, 35), ts(24, 10, 30), -400.0, "c"),   # opened before the stop: stays, real result
              (ts(24, 9, 45), ts(24, 9, 50), 900.0, "d"), (ts(24, 11, 0), None, None, "e")]   # later: out
        keep, stop = ab.day_stop_pick(tr, 500)
        self.assertEqual([x[3] for x in keep], ["a", "b", "c"])
        self.assertEqual(stop, ts(24, 9, 40))

    def test_never_reached_keeps_every_trade(self):
        tr = [(1, 2, -100.0), (3, 4, 200.0), (5, None, None)]
        keep, stop = ab.day_stop_pick(tr, 500)
        self.assertEqual(len(keep), 3)
        self.assertIsNone(stop)
        self.assertEqual(ab.DAY_STOP_RS, 500.0)
        keep, stop = ab.day_stop_pick([(1, 2, -600.0), (3, 4, -500.0), (5, 6, 900.0)], 500, 1000)
        self.assertEqual((len(keep), stop), (2, 4))


def journal_row(i, d, h, m, xm, pnl, label="मज़बूत सीधा"):
    return {"id": i, "t": ts(d, h, m), "label": label, "entry": 100.0, "qty": 30,
            "exit": {"t": ts(d, h, xm), "pnl": pnl} if pnl is not None else None}


class Bot(unittest.TestCase):
    def today(self, js, o_map, d="2026-12-28"):
        o = types.SimpleNamespace(state={"journal": js})
        du = {"d": d, "o": o_map}
        run = dict.fromkeys(ab.DAY_KEYS, 0.0)
        ab.AutoBot._day_stop(o, du, run)
        return du, run

    def test_four_lines_from_the_bots_own_trades(self):
        js = [journal_row("a", 28, 9, 30, 34, 549.0), journal_row("b", 28, 9, 32, 50, -300.0), journal_row("c", 28, 10, 0, 20, -800.0),
              dict(journal_row("d", 28, 9, 33, 0, None), lp=110.0, fill=100.0)]
        du, run = self.today(js, {"a": 549.0, "b": -300.0, "c": -800.0, "d": None})
        self.assertEqual(du["s"], {"a": 549.0, "b": -300.0, "d": None})   # b and d were open at 09:34, c came after
        self.assertEqual(du["s_at"], int(ts(28, 9, 34)))
        self.assertEqual(du["s2"], du["s"])   # +500 came first
        self.assertEqual(du["f2"], {"a": 549.0, "b": -300.0})
        self.assertEqual(run["s"], (110.0 - 100.0) * 30 - 50.0)
        self.assertEqual(du["from"]["m4"], "2026-12-28")

    def test_loss_stop(self):
        js = [journal_row("a", 28, 9, 30, 34, -600.0), journal_row("b", 28, 9, 40, 45, -500.0), journal_row("c", 28, 10, 0, 20, 900.0)]
        du, run = self.today(js, {"a": -600.0, "b": -500.0, "c": 900.0})
        self.assertEqual(du["s2"], {"a": -600.0, "b": -500.0})   # -1,100 at 09:45: no new trade
        self.assertEqual(du["s"], {"a": -600.0, "b": -500.0, "c": 900.0})   # the +500 line never reached its level

    def test_lots_1_2_4(self):
        js = [journal_row("a", 28, 9, 20, 25, -600.0), journal_row("b", 28, 9, 30, 35, -500.0), journal_row("c", 28, 9, 40, 45, 400.0),
              journal_row("d", 28, 9, 50, 55, 300.0)]
        du, run = self.today(js, {"a": -600.0, "b": -500.0, "c": 400.0, "d": 300.0})
        self.assertEqual(du["m4"], {"a": -600.0, "b": -500.0 * 2 - 30.0, "c": 400.0 * 4 - 90.0, "d": 300.0})   # after c the day is still -120: d goes on at 1 lot
        js2 = [journal_row("a", 28, 9, 20, 25, -600.0), journal_row("b", 28, 9, 30, 35, -500.0), journal_row("c", 28, 9, 40, 45, -400.0),
               journal_row("d", 28, 9, 50, 55, 300.0)]
        du2, _ = self.today(js2, {"a": -600.0, "b": -500.0, "c": -400.0, "d": 300.0})
        self.assertEqual(sorted(du2["m4"]), ["a", "b", "c"])   # third straight loss: the day stops
        self.assertEqual(du2["m6"], {"a": -600.0, "b": -500.0 * 3 - 60.0, "c": -400.0 * 6 - 150.0})   # 1-3-6: same stops, bigger lots
        js3 = [journal_row("a", 28, 9, 20, 25, 300.0), journal_row("b", 28, 9, 30, 35, 300.0)]
        du3, _ = self.today(js3, {"a": 300.0, "b": 300.0})
        self.assertEqual(du3["m4"], {"a": 300.0})   # in profit: the day stops

    def test_overlapping_trades_get_lots_only_from_closed_ones(self):
        js = [journal_row("a", 28, 9, 20, 40, -600.0), journal_row("b", 28, 9, 30, 35, -500.0), journal_row("c", 28, 9, 38, 45, 200.0)]
        du, _ = self.today(js, {"a": -600.0, "b": -500.0, "c": 200.0})
        self.assertEqual(du["m4"]["b"], -500.0)   # a was still open at 09:30: 1 lot
        self.assertEqual(du["m4"]["c"], 200.0 * 2 - 30.0)   # at 09:38 only b had closed (one loss): 2 lots

    def test_before_the_first_day_nothing(self):
        js = [journal_row("a", 24, 9, 30, 34, 549.0)]
        du, run = self.today(js, {"a": 549.0}, d="2026-12-24")
        self.assertNotIn("s", du)

    def test_worst_day_and_view(self):
        o = types.SimpleNamespace(state={"journal": []})
        du = {"since": "2026-12-23", "d": "2026-12-28", "tot": {k: [0, 0, 0.0] for k in ab.DUEL_KEYS}}
        for k in ab.DUEL_KEYS:
            du[k] = {}
        du["s"], du["m4"] = {"a": -700.0, "b": 200.0}, {"a": 300.0}
        o.state["duel"] = du
        ab.AutoBot._duel_day(o, ts(29, 9, 0))
        self.assertEqual(du["worst"], {"s": -500.0, "m4": 300.0})
        du["s"] = {"c": -900.0}
        v = ab.duel_view(du)
        self.assertEqual((v["s"]["worst"], v["m4"]["worst"], v["f2"]["worst"]), (-900, 300, None))
        self.assertEqual((v["s"]["lvl"], v["s2"]["loss"]), (500.0, 1000.0))
        self.assertEqual(v["s"]["tn"], 3)   # two from the day before, one today
        self.assertEqual((ab.DAY_LOSS_RS, ab.DAY_FIRST_N, ab.DAY_LOTS, ab.DAY_LOTS6, ab.DAY_LINES_FROM), (1000.0, 2, (1, 2, 4), (1, 3, 6), "2026-12-28"))


class Phone(ph.Phone):
    def test_four_lines_under_the_old_bot(self):
        L = lambda n, w, net, tnet, worst, **k: dict({"n": n, "open": 0, "w": w, "l": n - w, "net": net, "tn": n, "tw": w, "tnet": tnet, "worst": worst, "from": "2026-12-28"}, **k)
        both = dict(ph.V["both"], s=L(1, 1, 549, 549, None, at=int(ts(28, 9, 34)), lvl=500.0), s2=L(2, 1, 249, 249, -1307, at=int(ts(28, 9, 50)), lvl=500.0, loss=1000.0),
                    f2=L(2, 2, 900, 900, -649), m4=L(3, 2, 1520, 1520, 170), m6=L(3, 2, 2100, 2100, 498))
        t = self.home(both=both)
        order = [t.index(x) for x in ("पुराना बोट", "₹500 पर रुकता तो", "₹500 / −₹1,000 पर रुकना", "रोज़ पहले 2 सौदे", "1-2-4, पहले फ़ायदे तक", "1-3-6, पहले फ़ायदे तक", "उल्टा होता तो")]
        self.assertEqual(order, sorted(order))
        for s in ("+₹549", "बुरा दिन -₹1,307", "बुरा दिन -₹649", "बुरा दिन +₹170", "बुरा दिन –", "+₹1,520", "आज 09:34 पर रुकता", "आज 09:50 पर रुकता",
                  "दिन का बंद फ़ायदा ₹500 होते ही आगे के नए सौदे नहीं", "पहले फ़ायदे या लगातार तीसरे घाटे पर दिन बंद", "+₹2,100", "बुरा दिन +₹498", "ये पाँच लाइनें", "गिनती 28/12 से, नियम 1-2 जनवरी तक तय"):
            self.assertIn(s, t)
        t0 = self.home().split("पीछे का हिसाब")[0]   # an older server without the lines (B691's past table below it names them on its own)
        self.assertNotIn("1-2-4, पहले फ़ायदे तक", t0)
        self.assertNotIn("बुरा दिन –", t0)


class BlockedPremium(unittest.TestCase):
    """B680 (data-gaps item 4): a stopped signal's ATM option price now and 15 / 30 minutes later, from the stored chain window, to the deep record."""

    def bot(self):
        px = {"CE": 100.0, "PE": 80.0}
        chain = lambda n: {"rows": [{"strike": 59900, "ce": {"last_price": 120.0}, "pe": {"last_price": 60.0}},
                                    {"strike": 60000, "ce": {"last_price": px["CE"], "bid": 99.5, "ask": 100.5}, "pe": {"last_price": px["PE"]}}]}
        rows = []
        o = types.SimpleNamespace(deps={"chain_rows": chain}, deep=types.SimpleNamespace(write=lambda k, r, now=None: rows.append((k, dict(r)))))
        return o, px, rows

    def test_now_15_and_30_minutes(self):
        o, px, rows = self.bot()
        t = ts(24, 10, 0)
        ab.AutoBot._blocked_prem(o, "BANKNIFTY", {"box_dir": 1}, "chase", 59990.0, t)
        ab.AutoBot._blocked_prem(o, "BANKNIFTY", {"box_dir": 0, "filter_dir": 0}, "wv_low", 59990.0, t)   # no direction: nothing
        self.assertEqual(len(o._bp), 1)
        self.assertEqual((o._bp[0]["side"], o._bp[0]["k"], o._bp[0]["p0"], o._bp[0]["b0"]), ("CE", 60000.0, 100.0, 99.5))
        px["CE"] = 112.0
        ab.AutoBot._bp_resolve(o, t + 905)
        self.assertEqual(o._bp[0]["p15"], 112.0)
        self.assertEqual(rows, [])
        px["CE"] = 90.0
        ab.AutoBot._bp_resolve(o, t + 1805)
        self.assertEqual(rows, [("bp", {"t0": int(t), "n": "BANKNIFTY", "c": "chase", "side": "CE", "k": 60000.0, "p0": 100.0, "b0": 99.5, "a0": 100.5, "p15": 112.0, "p30": 90.0})])
        self.assertEqual(o._bp, [])

    def test_put_side_and_no_chain(self):
        o, px, rows = self.bot()
        ab.AutoBot._blocked_prem(o, "NIFTY", {"filter_dir": -1}, "mid", 60010.0, ts(24, 10, 0))
        self.assertEqual((o._bp[0]["side"], o._bp[0]["p0"]), ("PE", 80.0))
        o2 = types.SimpleNamespace(deps={}, deep=None)
        ab.AutoBot._blocked_prem(o2, "NIFTY", {"filter_dir": -1}, "mid", 60010.0, ts(24, 10, 0))
        self.assertFalse(hasattr(o2, "_bp"))
        ab.AutoBot._bp_resolve(o2, ts(24, 11, 0))   # never raises

    def test_wired_after_the_tape_row(self):
        src = open(os.path.join(ROOT, "backend", "auto_bot.py"), encoding="utf-8").read()
        self.assertIn("self._blocked_prem(name, st, code, spot, now)", src)
        self.assertIn("self._bp_resolve(now)   # B680", src)


def _layout_faults(ft, ctrl):
    """As in test_b677_delta_demo: an expanding child is only safe as a direct child of a plain (non-wrapping) Row."""
    out = []

    def walk(c, path):
        is_row = isinstance(c, ft.Row)
        wrap = is_row and bool(getattr(c, "wrap", False))
        for k in c._get_children():
            if getattr(k, "expand", None) and (not is_row or wrap):
                out.append("%s/%s>%s" % (path, type(c).__name__, type(k).__name__))
            walk(k, path + "/" + type(c).__name__)
    walk(ctrl, "")
    return out


class RealLayout(unittest.TestCase):
    """B683: the table with the new lines built with real flet controls, in every state (empty, missing fields, all lines, old server) - no grey box."""

    def test_no_expanding_child_in_a_column(self):
        import flet as ft
        sys.path.insert(0, os.path.join(ROOT, "src"))
        import v3_morning_page as mpg
        ui = {k: "#000000" for k in ("WHITE", "GOLD", "GREEN", "RED", "MUTED", "BORDER", "PANEL", "PANEL2", "BG", "CALL", "PUT", "NAME", "ORANGE", "LIVE")}
        ui.update(txt=lambda s, size=12, color=None, bold=False, *a: ft.Text(str(s), size=size), ctrl=None,
                  ctxt=lambda parts, *a: ft.Text("".join(str(x) for x, _c in parts)), sgn_col=lambda v: "#000000",
                  fold=lambda key, title, controls, default_open=False: ft.Column([ft.Text(title)] + list(controls)))
        p = mpg.Page(ft, ui)
        L = {"n": 2, "open": 0, "w": 1, "l": 1, "net": 249, "tn": 2, "tw": 1, "tnet": 249, "worst": -1307, "at": 1798000000, "lvl": 500.0, "loss": 1000.0}
        full = dict(ph.V["both"], s=L, s2=L, f2=dict(L, worst=None), m4={}, m6={"n": 0})
        states = {"all": full, "old_server": ph.V["both"], "missing": {"m": {"n": 0}, "o": {"n": 1}, "s": {}, "s2": None, "f2": {"worst": "x"}}, "empty": {}}
        for name, both in states.items():
            ctrls = p.both(dict(ph.V, both=both))
            for c in ctrls:
                self.assertEqual(_layout_faults(ft, c), [], name)


class PastLines(ph.Phone):
    """B691 (owner 25 Dec): the same lines worked out on 11-24 Dec, a separate table under the live one."""

    def test_past_table_is_apart_and_readable(self):
        import v3_morning_page as mpg
        for name, n, won, lost, net, worst, est in mpg.PAST:
            self.assertEqual(won + lost, n, name)
        t = self.home()
        self.assertGreater(t.index("पीछे का हिसाब • 11-24 दिसं, 10 दिन"), t.index("दोनों बोट, अलग-अलग"))
        for s in ("पुराना बोट (असली)", "-₹18,486", "+₹12,125", "+₹9,718", "+₹6,974", "+₹5,088", "-₹2,754", "स्टॉप 10 / टारगेट 7 *", "-₹29,516", "-₹1,865",
                  "पीछे का डेटा नहीं", "ऊपर की गिनती में नहीं जुड़ते", "192 सौदों", "₹5,800 / ₹8,300"):
            self.assertIn(s, t)
        self.assertEqual(t.count("+₹12,125"), 1)   # never copied into the live table's own cells

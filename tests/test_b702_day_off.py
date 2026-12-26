import ast
import importlib.util
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest import mock

ROOT = os.path.join(os.path.dirname(__file__), "..")
for p in ("backend", "src"):
    sys.path.insert(0, os.path.join(ROOT, p))

import arm_watch
import auto_bot
import v3_equity_session_calendar as cal

IST = timezone(timedelta(hours=5, minutes=30))


def at(y, m, d, hh, mm):
    return datetime(y, m, d, hh, mm, tzinfo=IST)


HOLIDAY, SUNDAY, MONDAY = at(2026, 12, 25, 11, 0), at(2026, 12, 27, 11, 0), at(2026, 12, 28, 11, 0)


def load_arm():
    spec = importlib.util.spec_from_file_location("oci_arm_retry_t", os.path.join(ROOT, "ops", "oci_arm_retry.py"))
    m = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"oci": mock.MagicMock()}):
        spec.loader.exec_module(m)
    return m


def gateway_part(names):
    """The two pure functions of the gateway, without fastapi."""
    src = open(os.path.join(ROOT, "backend", "clone_v2_gateway.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    ns = {"datetime": datetime, "timezone": timezone, "timedelta": timedelta, "known_trading_holiday": cal.known_trading_holiday, "os": os, "json": json}
    for n in tree.body:
        if (isinstance(n, ast.FunctionDef) and n.name in names) or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in names):
            exec(compile(ast.Module([n], []), "gw", "exec"), ns)
    return ns


class OneDayOff(unittest.TestCase):
    """B702: one NSE holiday answer for the bot's step, the ARM ask and (next commit) the updater."""

    def test_the_answer(self):
        self.assertTrue(cal.nse_day_off(HOLIDAY))
        self.assertTrue(cal.nse_day_off(SUNDAY))
        self.assertFalse(cal.nse_day_off(MONDAY))
        self.assertTrue(cal.nse_day_off(at(2027, 1, 26, 11, 0)))
        self.assertFalse(cal.nse_day_off(at(2028, 1, 26, 11, 0)))   # no list for 2028: a weekday stays a trading day

    def test_arm_ask_and_home_line_agree(self):
        arm = load_arm()
        for d, paused in ((HOLIDAY, False), (SUNDAY, False), (MONDAY, True), (at(2026, 12, 28, 15, 31), False)):
            self.assertEqual(arm.market_pause_left(d.timestamp()) > 0, paused, d)
            self.assertEqual(arm_watch.market_paused(d.timestamp()), paused, d)

    def test_arm_ask_without_the_list_is_as_before(self):
        arm = load_arm()
        with mock.patch.object(arm, "CALENDARS", ("/nowhere",)):
            self.assertGreater(arm.market_pause_left(HOLIDAY.timestamp()), 0)
            self.assertEqual(arm.market_pause_left(SUNDAY.timestamp()), 0)

    def step(self, when):
        """One cycle of the bot, switched on: which parts were reached."""
        seen = []
        d = tempfile.mkdtemp()
        bot = auto_bot.AutoBot(os.path.join(d, "auto-bot.json"), {"open_ids": lambda: seen.append("open_ids") or [], "spot": lambda n: None}, clock=lambda: when.timestamp())
        bot.cfg["enabled"] = True
        for name in ("_scout_step", "_odr_tick", "_pool_step", "_ready_check", "_night_step"):
            setattr(bot, name, lambda *a, _n=name, **k: seen.append(_n))
        bot.step()
        return seen

    def test_bot_step_rests_on_a_holiday_like_on_a_sunday(self):
        self.assertEqual(self.step(HOLIDAY), self.step(SUNDAY))
        self.assertNotIn("_scout_step", self.step(HOLIDAY))
        self.assertIn("_scout_step", self.step(MONDAY))
        self.assertIn("_ready_check", self.step(MONDAY))

    def test_fno_words(self):
        self.assertIn("F&O 15:45 तक", cal.equity_session_closed_detail(at(2026, 12, 28, 15, 35)))
        for d in (at(2026, 12, 28, 15, 45), at(2026, 12, 28, 15, 29), at(2026, 12, 25, 15, 35), at(2026, 12, 27, 15, 35)):
            self.assertNotIn("15:45", cal.equity_session_closed_detail(d))
        self.assertFalse(cal.regular_equity_hours(at(2026, 12, 28, 15, 35)))   # words only: no hour of the bot moved


class MorningWarning(unittest.TestCase):
    def setUp(self):
        self.ns = gateway_part(("morning_price_warning", "quotes_at", "_QUOTES_AT"))
        self.w = self.ns["morning_price_warning"]

    def ask(self, d, age, words=""):
        return self.w(d.timestamp(), None if age is None else d.timestamp() - age, words)

    def test_from_0830_of_a_trading_day(self):
        old = 73 * 3600
        self.assertEqual(self.ask(at(2026, 12, 28, 8, 29), old), "")
        self.assertIn("73 घंटे पुराने", self.ask(at(2026, 12, 28, 8, 30), old))
        self.assertIn("73 घंटे पुराने • Dhan ख़ुद", self.ask(at(2026, 12, 28, 8, 30), old, "Dhan ख़ुद जवाब नहीं दे रहा"))
        self.assertIn("नहीं आए", self.ask(at(2026, 12, 28, 8, 30), None))
        for d in (at(2026, 12, 25, 9, 0), at(2026, 12, 27, 9, 0), at(2026, 12, 28, 15, 45)):
            self.assertEqual(self.ask(d, old), "")

    def test_fresh_prices_stay_silent(self):
        self.assertEqual(self.ask(at(2026, 12, 28, 8, 45), 600), "")    # the 5-minute cadence before the open
        self.assertEqual(self.ask(at(2026, 12, 28, 9, 16), 600), "")
        self.assertEqual(self.ask(at(2026, 12, 28, 11, 0), 20), "")
        self.assertIn("4 मिनट", self.ask(at(2026, 12, 28, 11, 0), 250))
        self.assertEqual(self.ask(at(2026, 12, 28, 15, 40), 700), "")   # after the close the prices rest

    def test_time_comes_from_the_file(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "quotes-latest.json")
        self.assertIsNone(self.ns["quotes_at"](d))
        json.dump({"at": 5}, open(p, "w"))
        self.assertEqual(self.ns["quotes_at"](d), 5)
        json.dump({"at": 77}, open(p, "w")); os.utime(p, (9, 9))
        self.assertEqual(self.ns["quotes_at"](d), 77)

    def test_home_shows_the_servers_words(self):
        s = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
        i = s.index("def conn_strip()")
        part = s[i:i + 4500]
        self.assertIn('cn.get("warn")', part)
        self.assertIn("txt(warn_,12,RED,True)", part)


class ShareCardRetry(unittest.TestCase):
    def pause_after(self, exc):
        import clone_signal_runner as r
        import momentum_paper as mp
        slept = []

        class Stop(Exception):
            pass

        def sleep(s):
            slept.append(s)
            raise Stop

        with mock.patch.object(mp, "quiet", lambda t: True), mock.patch.object(mp, "day_job", mock.Mock(side_effect=exc)), \
                mock.patch.object(r.time, "sleep", sleep), mock.patch("builtins.print"):
            with self.assertRaises(Stop):
                r.momentum_loop(b"k")
        return slept[0]

    def test_a_cut_connection_is_tried_again_after_a_minute(self):
        self.assertEqual(self.pause_after(urllib.error.URLError("refused")), 60)
        self.assertEqual(self.pause_after(ConnectionResetError()), 60)
        self.assertEqual(self.pause_after(TimeoutError()), 60)
        self.assertEqual(self.pause_after(urllib.error.HTTPError("u", 502, "x", {}, None)), 600)   # Dhan itself says no: the calm pace


if __name__ == "__main__":
    unittest.main()

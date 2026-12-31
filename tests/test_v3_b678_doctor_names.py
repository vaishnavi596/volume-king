import sys
import textwrap
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import v3_doctor_summary as s  # noqa: E402
import v3_smart_active_doctor as a  # noqa: E402

MAIN = (ROOT / "src/main.py").read_text(encoding="utf-8")
SYMS = ["S%d" % i for i in range(36)]
NOW = 1.79e9


def scan(quotes=36, hist=None, phone_scan_off=True, server=True, checks=(), recent=0):
    d = a.active_report(generation=1, symbols=SYMS, quote_present=SYMS[:quotes], index_present=["NIFTY", "BANKNIFTY", "SENSEX"],
                        connected={"Dhan": True, "Oracle": server}, signal_present=[], attempts={}, now_monotonic=1000.0, market_open=True, errors=[],
                        progress={}, performance={}, quote_attempt_age=5, candle_stamps={}, now_epoch=NOW,
                        quote_time_observation=a.quote_timestamp_observation(symbol="NIFTY", quote={"source": "Dhan", "symbol": "NIFTY"}, now=NOW),
                        historical_indicator_observation=hist or {}, historical_prewarm_observation={}, historical_equity_worker_observation={})
    ctx = dict(market_open=True, server_connected=server, phone_dhan=True, server_table_ok=True, scanner_hidden=True, phone_scan_off=phone_scan_off,
               options_hidden=True, recent_errors=["12:42:24 SLOW page.update 1.3s page=0"])
    return s.build({"segments": {"ERRORS_COORDINATION": {"recent_error_count": recent}}}, d, list(checks), ctx, "x")


class Doctor(unittest.TestCase):
    def test_healthy_market_day_has_no_warning(self):
        self.assertEqual(scan()["counts"][:2], (0, 0))

    def test_real_ones_stay(self):
        r = scan(quotes=30, recent=9, checks=[{"name": "quotes_fresh", "ok": False, "detail": "age=90"}, {"name": "candles", "ok": False}])
        text = " | ".join(n[1] for n in s.names(r))
        self.assertEqual(r["counts"][:2], (1, 3))
        for word in ("शेयरों के भाव: 30/36", "हाल की त्रुटियाँ 9", "भावों की फ़ाइल पुरानी"):
            self.assertIn(word, text)
        r = scan(hist={"generation": 1, "successes": 3, "last_error": "ValueError"})   # a true failure of the old calc still shows
        self.assertEqual(r["counts"][:2], (0, 1))

    def test_phone_scanning_itself_keeps_its_checks(self):
        self.assertGreaterEqual(scan(phone_scan_off=False)["counts"][1], 4)

    def test_names_count_what_they_cut(self):
        r = {"errors": [], "warnings": [{"level": "warn", "area": "ऐप", "what": "w%d" % i, "why": ""} for i in range(11)]}
        self.assertEqual(s.names(r)[-1][1], "और 3")
        self.assertEqual(s.names(None), [])


class HomeStrip(unittest.TestCase):
    def strip(self, cache, prefs):
        body = MAIN[MAIN.index("    def doctor_home_strip():"):MAIN.index("    def doctor_fix_run(fix):")]
        texts, ran = [], []

        def txt(t, *k):
            c = NS(t=t, value=t)
            texts.append(t)
            return c
        box = lambda *k, **kw: NS(args=k, **kw)   # noqa: E731
        ft = NS(Container=box, Row=box, Column=box, TextButton=box, ButtonStyle=box, VisualDensity=NS(COMPACT=0), TextOverflow=NS(ELLIPSIS=1), padding=NS(symmetric=lambda **k: 0), CrossAxisAlignment=NS(CENTER=0))
        env = dict(copying=lambda: False, txt=txt, ft=ft, doctor_status_text=lambda: ("⚠ 1 सावधानी", "g"), doctor_cache=cache, prefs=prefs, paper_hb_cache={}, doctor_sum=s,
                   doctor_scan="SCAN", page=NS(run_task=ran.append), desk_hosts_refresh=lambda *k: ran.append(k), desk_host=lambda n, b: b,
                   GOLD="g", RED="r", GREEN="n", MUTED="m", PANEL2="p", WHITE="w", morning_ui=lambda: NS(no=lambda n: NS()), one_way_on=lambda: False, rules_on=lambda: False,
                   fold_mark=NS(mark=lambda ft, op, col, size: txt("▴" if op else "▾", size, col)))
        exec(textwrap.dedent(body), env)
        build = env["doctor_home_strip"]()
        return build, texts, ran

    def test_tap_opens_and_closes_the_names(self):
        cache = {"result": scan(quotes=30), "at": "24 Dec 12:13 IST"}
        build, texts, ran = self.strip(cache, {})
        c = build()
        self.assertFalse([t for t in texts if "30/36" in t])
        self.assertTrue([t for t in texts if t.endswith("▾")])
        c.on_click(None)
        self.assertEqual(ran, [("doctor_strip",), "SCAN"])
        build()
        self.assertTrue([t for t in texts if "शेयरों के भाव: 30/36" in t])
        c.on_click(None)
        self.assertFalse(cache["home_open"])
        self.assertEqual(ran.count("SCAN"), 1)

    def test_names_survive_a_reopen_and_old_copy_is_safe(self):
        for kept, want in (([["warn", "ऐप: x", ""]], True), (None, False)):
            build, texts, _ = self.strip({"home_open": True}, {"doctor_last": {"e": 0, "w": 1, "at": "z", "n": kept}})
            build()
            self.assertEqual(bool([t for t in texts if "ऐप: x" in t]), want)


if __name__ == "__main__":
    unittest.main()

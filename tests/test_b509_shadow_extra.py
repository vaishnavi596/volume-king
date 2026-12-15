"""B509: ADX / strength vs NIFTY / gap are only recorded on the tape (never vote) and summarised in the report."""
import os, sys, unittest
sys.path[:0] = [os.path.dirname(__file__), os.path.join(os.path.dirname(__file__), "..", "backend")]
import test_b318_auto_bot as T
from datetime import datetime, timedelta


def _bars(day0, base, step, n=60):
    t0 = int(datetime(2026, 12, day0, 9, 15, tzinfo=T.ab.IST).timestamp())
    return [[t0 + 60 * i, base + step * i, base + step * i + 0.2, base + step * i - 0.2, base + step * i + 0.1, 1000] for i in range(n)]


class ShadowExtraTests(unittest.TestCase):
    def test_sector_moves(self):
        ab = T.ab
        self.assertEqual(sum(len(v) for v in ab.SECTORS.values()), len(ab.SECTOR_OF))
        for n in ("BAJAJ-AUTO", "TMCV", "LT", "SBIN"):
            self.assertIn(n, ab.SECTOR_OF)
        mv = ab.sector_moves(lambda n: _bars(10, 100.0, 0.1) if ab.SECTOR_OF.get(n) == "IT" else None)
        self.assertEqual(set(mv), {"IT"})
        self.assertEqual(len(mv["IT"]), 5)

    def test_gap_and_strength(self):
        ab = T.ab
        name = _bars(9, 100.0, 0.0) + _bars(10, 102.0, 0.05)      # gap up ~+2%
        idx = _bars(10, 1000.0, 0.0)
        sx = ab.shadow_extra(name, idx)
        self.assertGreater(sx["gap"], 1.5)
        self.assertGreater(sx["rs"], 0)
        self.assertEqual(ab.shadow_extra(None), {})
        chain = {"rows": [{"ce": {"oi": 100, "previous_oi": 90, "iv": 14.0, "theta": -2.0, "last_price": 40.0}, "pe": {"oi": 150, "previous_oi": 100}}] * 3}
        sx = ab.shadow_extra(name, idx, chain, 14.2)
        self.assertGreater(sx["mv15"], 0)
        self.assertEqual((sx["iv"], sx["th"], sx["vix"]), (14.0, 5.0, 14.2))
        self.assertGreater(sx["oi"], 0)

    def test_summary_lines(self):
        ab = T.ab
        base = int(datetime(2026, 12, 10, 10, 0, tzinfo=ab.IST).timestamp())
        rows = [{"k": "d", "t": base + i, "n": "X", "c": "taken", "bd": 1, "o15": 0.2 if i % 2 else -0.2, "sx": {"adx": 15, "rs": 0.5, "gap": 0.4, "mv15": 0.1, "vix": 14, "oi": 0.5, "sm": 0.4}} for i in range(4)]
        text = "\n".join(ab.tape_summary(rows))
        self.assertIn("ADX के हिसाब से", text)
        self.assertIn("समय के हिसाब से", text)
        self.assertIn("इंडेक्स से आगे", text)
        self.assertIn("गैप की दिशा", text)
        for k in ("सेक्टर के साथ", "15-मिनट औसत चाल", "VIX के हिसाब", "OI बदलाव", "क्रम: इंडेक्स"):
            self.assertIn(k, text)


class ShadowLinesTests(unittest.TestCase):
    def test_shadow_lines_only(self):
        ab = T.ab
        base = int(datetime(2026, 12, 10, 10, 0, tzinfo=ab.IST).timestamp())
        rows = [{"k": "d", "t": base + i, "n": "X", "c": "taken", "bd": 1, "o15": 0.2 if i % 2 else -0.2, "sx": {"adx": 15, "sm": 0.4}} for i in range(4)]
        lines = ab.shadow_lines(rows)
        self.assertTrue(any("ADX के हिसाब से" in l for l in lines))
        self.assertFalse(any("ऑटो-बोट टेप" in l for l in lines))
        self.assertEqual(ab.shadow_lines(None), [])


class ShadowPathTests(unittest.TestCase):
    def test_phone_may_read_the_shadow_route(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "clone_v2_gateway.py"), encoding="utf-8").read()
        line = [l for l in src.splitlines() if l.strip().startswith("_READ_ONLY_EXTRA=")][0]
        self.assertIn('"snapshot/shadow"', line)   # B512 first shipped without it: every phone call raised 'Unsupported paper path'


class FalseAlarmTests(unittest.TestCase):
    def test_waiting_for_ci_is_not_an_updater_failure(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "server_report.py"), encoding="utf-8").read()
        line = [l for l in src.splitlines() if 'check("updater"' in l][0]
        self.assertIn("WAITING_FOR_CI_STATUS", line)

    def test_paper_state_has_a_large_read_limit(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "src", "clone_v2_gateway.py"), encoding="utf-8").read()
        i = src.index("def paper_state(self)")
        self.assertIn("limit=524288", src[i:i + 200])

if __name__ == "__main__":
    unittest.main()


class ExperimentTargetTests(unittest.TestCase):
    def test_tagged_trade_skips_target_review(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "backend", "server_paper_positions.py"), encoding="utf-8").read()
        i = src.index("def _review_target")
        self.assertIn('p.get("tag") in', src[i:i + 700])


class PostExitReportTests(unittest.TestCase):
    def test_missed_and_postexit_lines(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        import auto_bot as ab
        rows = [{"k": "d", "t": 1000, "n": "X", "c": "low_conf", "bd": 1, "o10": 0.2, "o15": 0.3, "mx": 0.4, "mn": -0.1},
                {"k": "d", "t": 1001, "n": "Y", "c": "low_conf", "fd": -1, "o10": 0.1, "o15": 0.2, "mx": 0.3, "mn": -0.05}]
        out = "\n".join(ab.missed_lines(rows))
        self.assertIn("low_conf", out)
        self.assertIn("10 मि", out)
        j = [{"t": 1000, "name": "TRENT", "side": "CE", "entry": 100.0, "exit": {"t": 2000, "reason": "STOP_LOSS", "px": 95.0},
              "post2": {"p0": 95.0, "t": 2000, "hi": 99.0, "hi_t": 2600, "lo": 93.0, "lo_t": 2200, "end": 97.0}}]
        o = "\n".join(ab.postexit_premium_lines(j))
        self.assertIn("TRENT", o)
        self.assertIn("एंट्री तक नहीं लौटा", o)
        self.assertIn("60 मि पर", o)


T0 = 1_796_000_000 - (1_796_000_000 + 19800) % 86400 + 4 * 3600   # a morning time in IST


class TwinTests(unittest.TestCase):
    def _bot(self, px):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        import auto_bot as ab
        ab.EARLY_CUT_ON = True   # B559: early cut is off by default; these twin tests exercise it
        b = ab.AutoBot.__new__(ab.AutoBot)
        b.deps = {"px_raw": lambda seg, sid: px[0]}
        b.state = {"twins": [{"id": "a", "name": "X", "side": "PE", "real_side": "CE", "strike": 100, "t": T0, "kind": "S", "qty": 10, "seg": "NSE_FNO", "sid": "1", "exit": None}]}
        return ab, b

    def test_stop_target_cut_and_report(self):
        px = [100.0]
        ab, b = self._bot(px)
        b._twin_tick(T0 + 5)                 # first tick = entry at 100
        self.assertEqual(b.state["twins"][0]["entry"], 100.0)
        px[0] = 104.0; b._twin_tick(T0 + 60)
        self.assertIsNone(b.state["twins"][0]["exit"])
        px[0] = 105.2; b._twin_tick(T0 + 70)
        ex = b.state["twins"][0]["exit"]
        self.assertEqual(ex["reason"], "TARGET")
        self.assertAlmostEqual(ex["pnl"], 5.0 * 10 - 50.0)
        out = "\n".join(ab.twin_lines(b.state["twins"], [{"id": "a", "entry": 100.0, "exit": {"pnl": -80, "reason": "STOP_LOSS"}}]))
        self.assertIn("चार चाल", out)
        self.assertIn("-80", out)

    def test_early_cut(self):
        px = [100.0]
        ab, b = self._bot(px)
        b._twin_tick(T0 + 5)
        px[0] = 96.5
        b._twin_tick(T0 + 200)
        self.assertEqual(b.state["twins"][0]["exit"]["reason"], "BOT_EARLY_CUT5")   # B540: same 5-minute rule as the real trades

    def test_instant_shadows_open_both_sides_once(self):
        px = [100.0]
        ab, b = self._bot(px)
        b.state["twins"] = []
        b.deps.update({"contract": lambda n, e, s, side: {"seg": "NSE_FNO", "sid": 7 if side == "CE" else 8, "lot": 50},
                       "watch_raw": lambda *a: None, "strikes": lambda n: ("2026-12-29", [90, 100, 110]), "spot": lambda n: 101.0})
        b._shadow_instant("X", 1, T0)
        b._shadow_instant("X", 1, T0 + 30)      # same name+direction within 20 min: ignored
        kinds = sorted((w["kind"], w["side"]) for w in b.state["twins"])
        self.assertEqual(kinds, [("CI", "PE"), ("CS", "CE")])


    def test_trend_shadow_only_with_market_direction(self):   # B522
        px = [100.0]
        ab, b = self._bot(px)
        b.state["twins"] = []
        b.deps.update({"contract": lambda n, e, s, side: {"seg": "NSE_FNO", "sid": 7, "lot": 50}, "watch_raw": lambda *a: None,
                       "strikes": lambda n: ("2026-12-29", [90, 100, 110]), "spot": lambda n: 101.0})
        b._regime = lambda now: {"move_pct": 0.7}
        b._shadow_trend("X", -1, T0)             # signal down while market is up: nothing
        self.assertEqual(b.state["twins"], [])
        b._shadow_trend("X", 1, T0)              # same way: straight CE shadow
        b._shadow_trend("X", 1, T0 + 60)         # deduped
        self.assertEqual([(w["kind"], w["side"]) for w in b.state["twins"]], [("TR", "CE")])
        b._regime = lambda now: {"move_pct": 0.2}
        b._shadow_trend("Y", 1, T0)              # market move too small
        self.assertEqual(len(b.state["twins"]), 1)
        self.assertIn("रुझान-दिन", "\n".join(ab.twin_lines(b.state["twins"], [])))

    def test_pullback_entry_after_dip_and_bounce(self):   # B558
        px = [100.0]
        ab, b = self._bot(px)
        b.state["twins"] = []
        sp = [1000.0]
        b.deps.update({"contract": lambda n, e, s, side: {"seg": "NSE_FNO", "sid": 7, "lot": 50}, "watch_raw": lambda *a: None,
                       "strikes": lambda n: ("2026-12-29", [90, 100, 110]), "spot": lambda n: sp[0]})
        b._regime = lambda now: {"move_pct": 0.1}
        b._shadow_pullback("X", 1, T0)                 # signal noted at 1000
        sp[0] = 1000.5
        b._shadow_pullback("X", 1, T0 + 30)            # moved our way: no entry (no chase)
        self.assertEqual(b.state["twins"], [])
        sp[0] = 998.5
        b._shadow_pullback("X", 1, T0 + 60)            # dip -0.15% against: armed
        self.assertEqual(b.state["twins"], [])
        sp[0] = 999.1
        b._shadow_pullback("X", 1, T0 + 90)            # bounce +0.06% from the low: entry
        self.assertEqual([(w["kind"], w["side"]) for w in b.state["twins"]], [("PB", "CE")])
        b._shadow_pullback("X", 1, T0 + 120)           # 30-min dedupe
        self.assertEqual(len(b.state["twins"]), 1)

    def test_early_cut_off_by_default(self):   # B559
        px = [100.0]
        ab, b = self._bot(px)
        ab.EARLY_CUT_ON = False
        try:
            b._twin_tick(T0 + 5)
            px[0] = 96.5
            b._twin_tick(T0 + 200)
            self.assertIsNone(b.state["twins"][0]["exit"])      # -3.5% at 3 min: still open, only stop/target end it
            px[0] = 94.0
            b._twin_tick(T0 + 260)
            self.assertEqual(b.state["twins"][0]["exit"]["reason"], "STOP_LOSS")
        finally:
            ab.EARLY_CUT_ON = True

    def test_plain_twin_kind_ap_in_report(self):   # B560
        px = [100.0]
        ab, b = self._bot(px)
        b.state["twins"] = [{"id": "r1-AP", "kind": "AP", "name": "X", "side": "CE", "real_side": "CE", "strike": 100, "t": T0, "qty": 10, "seg": "NSE_FNO", "sid": "1", "exit": None}]
        b._twin_tick(T0 + 5)
        px[0] = 106.0
        b._twin_tick(T0 + 60)
        self.assertEqual(b.state["twins"][0]["exit"]["reason"], "TARGET")
        out = "\n".join(ab.twin_lines(b.state["twins"], []))
        self.assertIn("असली का पुराने-नियम वाला जुड़वाँ", out)   # B571: AP twin now records the old +3% rule
        self.assertIn("±5% + 3% पर स्टॉप एंट्री पर", out)

    def test_bk2_compact_block(self):   # B575
        ab = T.ab
        j = [{"name": "X", "side": "CE", "strike": 100, "t": T0, "entry": 100.0, "peak": 104.6, "trough": 99.4, "lots": 1, "exit": {"t": T0 + 120, "reason": "TARGET", "pnl": 514}}]
        tw = [{"kind": "I", "t": T0, "entry": 10.0, "qty": 50, "exit": {"pnl": -200}}]
        tp = [{"k": "d", "t": T0, "c": "refresh", "bd": 1, "o15": 0.2, "bx": {"T": 1, "F": -1}}]
        out = "\n".join(ab.compact_lines(j, tw, tp, T0 - 10))
        self.assertIn("T|X|CE 100|", out)
        self.assertIn("|TARGET|+514|", out)
        self.assertIn("K|I|n1|w0|-200|", out)
        self.assertIn("R|refresh|1|100%/1", out)
        self.assertIn("X|F0%/1|T100%/1", out)

    def test_report_builds_are_serialised(self):   # B523
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        import server_report as sr
        calls = []
        orig = sr._build_isolated
        sr._build_isolated = lambda *a, **k: calls.append(1) or "ok"
        try:
            self.assertEqual(sr.build_isolated(), "ok")
            self.assertEqual(sr.build_isolated(), "ok")
        finally:
            sr._build_isolated = orig
        self.assertEqual(len(calls), 2)



class WatchRestoreTests(unittest.TestCase):   # B524
    def test_missing_defaults_return_to_list(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
        from watchlist_policy import missing_defaults
        defaults = ["A", "B", "C", "D"]
        groups = [["A", "D"], ["X"], [], [], []]
        self.assertEqual(missing_defaults(groups, defaults, maximum=70), ["B", "C"])
        self.assertEqual(missing_defaults(groups, defaults, maximum=4), ["B"])   # capacity respected (3 held, room 1)
        self.assertEqual(missing_defaults([["A", "B", "C", "D"], [], [], [], []], defaults, maximum=70), [])


class MarketBucketTests(unittest.TestCase):   # B525
    def test_buckets_peak_and_after_exit(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        import auto_bot as ab
        mk = lambda kind, side, mv, pnl, hi: {"kind": kind, "side": side, "mv": mv, "t": T0, "entry": 100.0, "hi": hi, "qty": 1,
                                              "exit": {"t": T0 + 60, "px": 105.0, "reason": "TARGET", "pnl": pnl}, "pp": {"hi": 108.0, "lo": 104.0}}
        out = "\n".join(ab.twin_market_lines([mk("CS", "CE", 0.6, 100, 105.0), mk("CI", "PE", 0.6, -50, 102.0), mk("S", "PE", -0.5, 70, 106.0), mk("CS", "CE", 0.1, 5, 101.0)]))
        self.assertIn("सीधा तुरंत • तेज़ी में साथ: 1 • 1 • +100", out)
        self.assertIn("उल्टा तुरंत • तेज़ी में उल्टा: 1 • 0 • -50", out)
        self.assertIn("सीधा-जुड़वाँ • मंदी में साथ: 1 • 1 • +70", out)
        self.assertIn("बाज़ार सपाट", out)
        self.assertIn("शिखर", out)
        self.assertIn("TARGET के बाद 30 मिनट", out)


class ActivityTableTests(unittest.TestCase):   # B526
    def test_all_names_slowest_first(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        import auto_bot as ab
        doc = {"rows": {"SLOW": {"atr": 1.1, "m15": 0.05, "w": 0, "n": 1, "net": -10}, "FAST": {"atr": 3.5, "m15": 0.25, "w": 1, "n": 2, "net": 40}}}
        tape = [{"k": "d", "t": T0, "n": "FAST", "o15": 0.3, "bd": 1}, {"k": "d", "t": T0, "n": "FAST", "o15": -0.1, "bd": 1}]
        out = ab.activity_lines(doc, tape)
        self.assertIn("2 नामों", out[0])
        self.assertTrue(out[1].lstrip().startswith("SLOW"))
        self.assertIn("संकेत सही 1/2", out[2])
        self.assertIn("≥0.15% 50%", out[2])


class GridTests(unittest.TestCase):   # B527
    def test_grid_resolves_each_pair_independently(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
        import auto_bot as ab
        px = [100.0]
        b = ab.AutoBot.__new__(ab.AutoBot)
        b.deps = {"px_raw": lambda seg, sid: px[0]}
        b.state = {"twins": [{"id": "g", "name": "X", "side": "CE", "strike": 100, "t": T0, "kind": "CS", "qty": 10, "seg": "S", "sid": "1", "exit": None}]}
        b._twin_tick(T0 + 5)                       # entry 100
        px[0] = 103.4; b._twin_tick(T0 + 20)       # target 3% hit for every stop
        px[0] = 96.5; b._twin_tick(T0 + 40)        # stop 3% hit; target 4/5/6 pairs with stop 3 -> stopped
        g = b.state["twins"][0]["g"]
        self.assertEqual(g["3/3"][1], "T")
        self.assertEqual(g["3/4"][1], "S")
        px[0] = 100.0; b._twin_tick(T0 + 3700)     # 60 minutes: the rest end by time
        self.assertTrue(b.state["twins"][0].get("gd"))
        out = "\n".join(ab.grid_lines(b.state["twins"]))
        self.assertIn("जीते", out)

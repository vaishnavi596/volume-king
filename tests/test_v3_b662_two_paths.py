"""B662 (owner 23 Dec "4 + 35 का हिसाब अलग अलग रहे, 429 लौटे नहीं"): the 4 traded names get evenly paced chains, the 35 other shares no chain call
in market hours but their own live connection, yesterday's OI from one evening pass, and the report shows the real age of both groups."""
import collections
import io
import json
import os
import re
import tempfile
import textwrap
import time as real_time
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import clone_signal_runner as rn
import data_digest as dd
import dhan_feed as df
import dhan_ws
import market_flow as mf
import server_report as sr

ROOT = Path(__file__).resolve().parents[1]
GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
IST = timezone(timedelta(hours=5, minutes=30))


def ist(*a):
    return datetime(*a, tzinfo=IST).timestamp()


class Clock:
    """time module stand-in for the runner: sleep() moves the clock."""

    def __init__(self, t):
        self.t = t

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += max(0, s)

    def __getattr__(self, k):
        return getattr(real_time, k)


def chain(oi=1000.0, prev=900.0, at=None, base=100.0, n=21, ltp=10.0):
    rows = [{"strike": base + i, "ce": {"oi": oi + i, "previous_oi": prev, "last_price": ltp, "volume": 5},
             "pe": {"oi": oi + 50 + i, "previous_oi": prev, "last_price": ltp, "volume": 5}} for i in range(n)]
    d = {"source": "dhan", "freshness": "unverified", "signal_eligible": False, "pcr": 1.0, "max_pain": base, "atm_window": {
        "source": "dhan", "atm": rows[n // 2]["strike"], "freshness": "unverified", "signal_eligible": False, "rows": rows}}
    if at is not None:
        d["fetched_at"] = at
    return d


class RunnerCase(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.calls = []
        self.refuse = None
        self.exp = "2026-12-29"
        self.clock = Clock(ist(2026, 12, 23, 9, 10))
        self.saved = {k: dict(rn.BOX_STATE.get(k) or {}) for k in ("chains", "oi", "bars", "rows")}
        for k in ("chains", "oi", "bars", "rows"):
            rn.BOX_STATE[k].clear()
        for k in ("pv_chk", "grp", "grp_t", "pace_n"):
            rn.BOX_STATE.pop(k, None)
        rn.OI_EXPIRY_CACHE.clear()
        rn.SLOW_PASS.update(key=None, tries={}, e429=0)
        self.pace = rn.ChainPace(self.d / "chain-pace.json")
        four = ("BSE",)   # the server's default (the shared test settings switch every share's chain on)
        self.patches = [mock.patch.object(rn, "CHAIN_STOCKS", four), mock.patch.object(rn, "PACE_ON", True),
                        mock.patch.object(rn, "SLOW_NAMES", tuple(x for x in rn.STOCK_ROSTER if x not in four)), mock.patch.object(rn, "time", self.clock), mock.patch.object(rn, "post", self.post), mock.patch.object(rn, "CHAIN_PACE", self.pace),
                        mock.patch.object(rn, "PREV_OI_PATH", self.d / "prev-oi.json"), mock.patch.object(rn, "PREV_CHECK_FILE", self.d / "prev-oi-check.json"),
                        mock.patch.object(rn, "CHAINS_FILE", self.d / "chains-latest.json"), mock.patch.object(rn, "STOCK_FILE", self.d / "stock.json"),
                        mock.patch.object(rn, "GRP_FILE", self.d / "grp-ages.json"), mock.patch.object(rn, "OUT_FILE", self.d / "signals.json")]
        for p in self.patches:
            p.start()
        self.stats = {"ok": 0, "fail": 0, "none": 0, "last": ""}

    def tearDown(self):
        for p in self.patches:
            p.stop()
        for k, v in self.saved.items():
            rn.BOX_STATE[k].clear()
            rn.BOX_STATE[k].update(v)
        rn.OI_EXPIRY_CACHE.clear()

    def post(self, path, body, key, timeout=25):
        self.calls.append((self.clock.t, path.rsplit("/", 1)[1], body["symbol"], body.get("expiry")))
        self.clock.t += 0.4   # Dhan answers in ~0.4 s
        if self.refuse:
            stage = self.refuse(len(self.calls))
            if stage:
                raise urllib.error.HTTPError("u", 429, "x", {"X-BotKing-429-Stage": stage}, io.BytesIO(b"{}"))
        if path.endswith("expiries"):
            return {"expiries": [self.exp]}
        return chain(at=self.clock.t)

    def run_until(self, end):
        while self.clock.t < end:
            self.clock.sleep(rn.fast_chain_lap("k", self.clock.t, self.stats))


class FastLane(RunnerCase):
    def test_the_split(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertIn('PACE_ON = bool(CHAIN_STOCKS) and os.environ.get("BOTKING_CHAIN_PACE", "1") != "0"', src)
        self.assertIn("SLOW_NAMES = tuple(x for x in STOCK_ROSTER if x not in CHAIN_STOCKS) if CHAIN_STOCKS else ()", src)
        self.assertEqual(sorted(set(rn.oi_names())), ["BANKNIFTY", "BSE", "NIFTY", "SENSEX"])
        self.assertEqual(len(rn.SLOW_NAMES), 35)
        self.assertNotIn("BSE", rn.SLOW_NAMES)

    def test_a_whole_session_only_the_four_evenly_and_never_above_the_proven_pace(self):
        self.run_until(ist(2026, 12, 23, 15, 32))
        ch = [c for c in self.calls if c[1] == "chain"]
        self.assertEqual({c[2] for c in self.calls}, {"NIFTY", "BANKNIFTY", "SENSEX", "BSE"})
        gaps = [b[0] - a[0] for a, b in zip(self.calls, self.calls[1:])]   # the first lap with its expiry lists included
        self.assertGreaterEqual(min(gaps), 8.2)
        per_min = collections.Counter(int(c[0] // 60) for c in self.calls)
        self.assertLessEqual(max(per_min.values()), 8)
        self.assertLessEqual(len(ch) / ((15 * 60 + 32 - 9 * 60 - 10) * 1.0), 7.3)   # calls a minute over the day
        last = [c[0] for c in ch if c[2] == "SENSEX"]
        self.assertLessEqual(max(b - a for a, b in zip(last[2:], last[3:])), 33.5)
        self.assertEqual(self.pace.s["e"], 0)
        self.assertTrue(rn.ChainPace.clean_day(self.pace.s))
        g = self.pace.s["g"]["BSE"]
        self.assertEqual((round(g[1] / g[0]), g[2] <= 34), (33, True))

    def test_faster_only_after_a_clean_full_day_and_never_below_26(self):
        steps = []
        for day in (23, 24, 28, 29):   # 25 Dec is a holiday, 26-27 the weekend
            self.clock.t = ist(2026, 12, day, 9, 14)
            self.run_until(ist(2026, 12, day, 15, 32))
            steps.append(self.pace.s["step"])
        self.assertEqual(steps, [33.0, 30.0, 26.0, 26.0])
        self.assertEqual(len(self.pace.s["hist"]), 3)

    def test_a_half_day_does_not_count_as_clean(self):
        self.clock.t = ist(2026, 12, 23, 11, 0)
        self.run_until(ist(2026, 12, 23, 15, 32))
        self.assertFalse(rn.ChainPace.clean_day(self.pace.s))

    def test_one_429_waits_12_s_goes_back_to_33_and_stays_there(self):
        self.pace.s.update(day="2026-12-23", step=26.0, n=0, e=0, g={})
        self.clock.t = ist(2026, 12, 23, 10, 0)
        self.refuse = lambda n: "PROVIDER_QUOTA" if n == 20 else None
        self.run_until(ist(2026, 12, 23, 10, 20))
        s = self.pace.s
        self.assertEqual((s["step"], s["hold"], s["e"]), (33.0, True, 1))
        self.assertGreaterEqual(self.calls[20][0] - self.calls[19][0], 12.0)
        self.assertEqual(len(s["hit"]), 1)
        again = rn.ChainPace(self.d / "chain-pace.json")   # a restart carries it on
        self.assertEqual((again.s["step"], again.s["hold"], again.s["e"]), (33.0, True, 1))
        again.s.update(day="2026-12-23", n=3000, e=0, first="09:14", last="15:31")
        again.roll(ist(2026, 12, 24, 9, 14))
        self.assertEqual(again.s["step"], 33.0)   # never speeds up by itself again

    def test_our_own_pacing_refusal_is_not_a_429(self):
        self.clock.t = ist(2026, 12, 23, 10, 0)
        self.refuse = lambda n: "PROVIDER_COOLDOWN" if n == 3 else None
        self.run_until(ist(2026, 12, 23, 10, 2))
        self.assertEqual((self.pace.s["e"], self.pace.s["hold"]), (0, False))

    def test_chain_time_is_when_dhan_answered(self):
        self.clock.t = ist(2026, 12, 23, 10, 0)
        old = self.clock.t - 15
        with mock.patch.object(rn, "post", lambda *a, **k: chain(at=old) if a[0].endswith("chain") else {"expiries": [self.exp]}):
            rn.chain_turn("k", "NIFTY", self.clock.t, self.stats)
        self.assertEqual(rn.BOX_STATE["chains"]["NIFTY"]["t"], int(old))
        self.assertEqual(rn.BOX_STATE["oi"]["NIFTY"]["t"], int(old))


class SlowPass(RunnerCase):
    def job(self, *a):
        self.clock.t = ist(*a)
        return rn.slow_pass_job(self.clock.t)

    def test_windows(self):
        self.assertIsNone(self.job(2026, 12, 23, 10, 0))     # market open: never
        self.assertIsNone(self.job(2026, 12, 23, 15, 40))
        self.assertIsNone(self.job(2026, 12, 23, 17, 0))
        self.assertEqual(self.job(2026, 12, 23, 18, 31)[:2], ("e", "2026-12-24"))
        self.assertEqual(self.job(2026, 12, 24, 19, 0)[:2], ("e", "2026-12-28"))   # over Christmas and the weekend
        self.assertEqual(self.job(2026, 12, 23, 8, 20)[:2], ("m", "2026-12-23"))
        self.assertIsNone(self.job(2026, 12, 23, 8, 59))
        self.assertIsNone(self.job(2026, 12, 25, 19, 0))     # holiday
        self.assertIsNone(self.job(2026, 12, 26, 19, 0))     # weekend

    def run_pass(self):
        n = 0
        while True:
            j = rn.slow_pass_job(self.clock.t)
            if not j or n > 400:
                return n
            r = rn.slow_pass_turn("k", j, self.clock.t, self.stats)
            self.clock.sleep(60.0 if r == "429" else rn.SLOW_PASS_GAP_S)
            n += 1

    def test_first_morning_catches_up_all_names_before_the_open(self):
        """23 Dec: nothing was saved on the evening of the 22nd; 08:15 reads every name once, 12 s apart, long before 09:10."""
        self.clock.t = ist(2026, 12, 23, 8, 15)
        self.assertEqual(self.run_pass(), 39)
        self.assertLess(self.clock.t, ist(2026, 12, 23, 8, 35))
        gaps = [b[0] - a[0] for a, b in zip(self.calls, self.calls[1:])]
        self.assertGreaterEqual(min(gaps), 12.0)
        have = mf.prev_oi_read(self.d / "prev-oi.json", "2026-12-23")
        self.assertEqual(len(have), 39)
        self.assertEqual(have["SBIN"]["oi"]["100"], [1000.0, 1050.0])
        self.assertEqual(rn.BOX_STATE["chains"]["SBIN"]["t"], int(ist(2026, 12, 22, 15, 45)))   # the phone shows it as the last close, not as 08:15
        self.assertNotIn("NIFTY", rn.BOX_STATE["chains"])
        self.assertNotIn("SBIN", rn.BOX_STATE["oi"])

    def test_evening_takes_the_next_days_expiry(self):
        rn.BOX_STATE["chains"]["SBIN"] = {"t": 1, "expiry": "2026-12-29", "metrics": {}}
        self.exp = "2027-01-28"
        self.clock.t = ist(2026, 12, 29, 18, 30)   # expiry day: the 29 Dec contract is gone tomorrow
        rn.slow_pass_turn("k", ("e", "2026-12-30", "SBIN"), self.clock.t, self.stats)
        self.assertEqual([c[1:] for c in self.calls], [("expiries", "SBIN", None), ("chain", "SBIN", "2027-01-28")])
        self.assertGreaterEqual(self.calls[1][0] - self.calls[0][0], 12.0)
        self.assertEqual(mf.prev_oi_read(self.d / "prev-oi.json", "2026-12-30")["SBIN"]["exp"], "2027-01-28")

    def test_tries_are_limited_and_429s_end_the_pass(self):
        self.clock.t = ist(2026, 12, 23, 8, 15)
        self.refuse = lambda n: "PROVIDER_QUOTA"
        self.assertEqual(self.run_pass(), 4)
        self.assertGreaterEqual(self.calls[1][0] - self.calls[0][0], 60.0)

    def test_rolled_over_day_uses_previous_oi(self):
        self.assertEqual(mf.closing_oi(chain(oi=5, prev=900))["105"], [10, 60])
        rolled = chain(prev=900.0)
        for r in rolled["atm_window"]["rows"]:
            r["ce"]["oi"] = r["pe"]["oi"] = 0
        self.assertEqual(mf.closing_oi(rolled)["100"], [900.0, 900.0])
        self.assertIsNone(mf.closing_oi({"atm_window": None}))

    def test_saved_oi_against_dhan(self):
        e = {"for": "2026-12-23", "exp": "x", "oi": mf.closing_oi(chain())}
        good = chain()
        for i, r in enumerate(good["atm_window"]["rows"]):
            r["ce"]["previous_oi"], r["pe"]["previous_oi"] = 1000.0 + i, 1050.0 + i
        self.assertEqual(mf.prev_oi_check(e, good), (42, 42, 0.0))
        good["atm_window"]["rows"][0]["ce"]["previous_oi"] = 500.0
        self.assertEqual(mf.prev_oi_check(e, good), (42, 41, 50.0))


class SlowPublish(RunnerCase):
    def test_slow_o_and_live_index_f(self):
        now = self.clock.t = ist(2026, 12, 23, 11, 0)
        ent = {"t": int(now - 40), "atm": 103.0, "exp": self.exp, "rows": [{"strike": 100.0 + i, "ce": {"oi": 100, "previous_oi": 100, "last_price": 5},
                                                                          "pe": {"oi": 400, "previous_oi": 100, "last_price": 5}} for i in range(7)]}
        mf.write_live_oi(self.d / mf.LIVE_OI35_FILE, {"SBIN": ent, "TCS": dict(ent, t=int(now - 400)), "BSE": ent}, now, extra={"why": {"INFY": "poi"}})
        bars = [[now - 60 * (60 - i), 100, 101, 99, 100 + i * 0.1, 1] for i in range(60)]
        fut = rn.STOCK_STATE["fut"]
        keep, keep_t = dict(fut), dict(rn.FUT_TAIL)
        try:
            for n in ("NIFTY", "SBIN", "TCS"):
                rn.FUT_TAIL[n] = {"day": "2026-12-23", "expiry": "e", "bars": [list(b) for b in bars], "oi": [1000 + i * 10 for i in range(60)], "prev": None}
            fut.clear()
            fut["TCS"] = {"bullish": 60, "bearish": 40, "t": now - 30, "day": "2026-12-23"}
            (self.d / mf.LIVE_FILE_NAME).write_text(json.dumps({"at": now, "names": {n: {"t": now - 3, "px": 107.0, "oi": 2000} for n in ("NIFTY", "SBIN", "TCS")}}))
            rn.BOX_STATE["last_out"] = {"market_open": True}
            got = {}
            with mock.patch.object(rn, "atomic_write", lambda p, t: got.setdefault(Path(p).name, t)), mock.patch.object(rn, "FLOW_REC", mock.Mock()) as rec:
                rn.box_publish(now)
                rn.BOX_STATE["chains"].update(SBIN={"t": now - 5000}, NIFTY={"t": now - 20})
                chain_of = rec.tick.call_args[0][4]
                self.assertIsNone(chain_of("SBIN"))        # an old chain is never recorded as this minute's
                self.assertEqual(chain_of("NIFTY")["t"], now - 20)
            rows = json.loads(got[rn.BOX_FILE.name])["rows"]
            self.assertEqual((rows["SBIN"]["O"]["src"], rows["SBIN"]["O"]["t"]), ("live", int(now - 40)))
            self.assertGreater(rows["SBIN"]["O"]["b"], 60)
            self.assertNotIn("O", rows["TCS"])             # too old: blank, not stale
            self.assertNotIn("O", rows["BSE"])             # a fast name is never taken from the slow file
            self.assertEqual(rows["NIFTY"]["F"]["t"], now - 3)
            self.assertEqual(rows["SBIN"]["F"]["t"], now - 3)
            self.assertEqual(rows["TCS"]["F"]["t"], now - 30)   # a slow share's F once a minute
            grp = json.loads(got["grp-ages.json"])["s"][-1]
            self.assertEqual(grp[0], "11:00")
            self.assertEqual(grp[4:6], [40, 1])
        finally:
            fut.clear(); fut.update(keep)
            rn.FUT_TAIL.clear(); rn.FUT_TAIL.update(keep_t)

    def test_live_index_f_uses_the_same_basis_step(self):
        now = ist(2026, 12, 23, 11, 0)
        t0 = int(now // 60) * 60 - 60 * 59
        bars = [[t0 + 60 * i, 99.5 + i, 100.5 + i, 99.0 + i, 100.0 + i, 1] for i in range(60)]
        spot = [[t0 + 60 * i, 0, 0, 0, 90.0 + i * 1.5, 1] for i in range(60)]   # the premium shrinks while the price rises
        rn.BOX_STATE["bars"]["NIFTY"] = spot
        a = rn.fut_row(bars, None, "e", now, "2026-12-23", name="NIFTY")
        b = rn.fut_row(bars, None, "e", now, "2026-12-23", name="SBIN")
        self.assertFalse(a["basis_agrees"])
        self.assertEqual(a["bullish"], round((b["bullish"] + 50) / 2))
        self.assertNotIn("lb", a)
        self.assertNotIn("basis", b)


class Feed(unittest.TestCase):
    def setUp(self):
        dhan_ws._CONN_AT.clear()

    tearDown = setUp

    def test_connect_budget(self):
        self.assertEqual([dhan_ws.conn_slot(now=100 + i) for i in range(9)], [True] * 8 + [False])
        self.assertTrue(dhan_ws.conn_slot(now=161))
        dhan_ws._CONN_AT.clear()
        self.assertEqual([dhan_ws.conn_slot(slow=True, now=100 + i) for i in range(5)], [True] * 4 + [False])
        self.assertTrue(dhan_ws.conn_slot(now=105))   # the fast ones still have room

    def test_slow_feed_options(self):
        with tempfile.TemporaryDirectory() as d:
            p = [os.path.join(d, x) for x in ("a", "b", "c")]
            f = dhan_ws.LiveFeed(lambda: ("c", "t"), lambda: [], off_file=p[0], label="opt35", slow=True, off_extra=p[1:])
            self.assertFalse(f._off())
            Path(p[2]).write_text("x")
            self.assertTrue(f._off())
            self.assertEqual((f.back_min, f.back_max), (60.0, 60.0))
            self.assertEqual(f._silence(ist(2026, 12, 23, 11, 0)), 60.0)
            g = dhan_ws.LiveFeed(lambda: ("c", "t"), lambda: [], off_file=p[0])
            self.assertEqual((g.back_min, g.back_max, g._silence(ist(2026, 12, 23, 11, 0))), (dhan_ws.BACK_MIN_S, dhan_ws.BACK_MAX_S, dhan_ws.SILENCE_S))
            self.assertFalse(g._off())

    def test_price_429_does_not_hold_the_chain_and_chain_429_keeps_name_and_gap(self):
        f = df.DhanFeed("1", "t", opener=mock.Mock(side_effect=urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(b'{"errorCode":"DH-904"}'))))
        keep = {k: getattr(df.DhanFeed, k) for k in ("_retry_after", "_chain_retry_after")}
        cnt = dict(df._COUNT)
        try:
            df.DhanFeed._retry_after, df.DhanFeed._chain_retry_after = real_time.monotonic() + 30, 0.0
            df._CHAIN_LAST_SEND[0] = real_time.monotonic() - 8.3
            df.CHAIN_LABEL.name = "SENSEX"
            with self.assertRaises(df.DhanRateLimitError) as e:
                f._post("/optionchain", {"UnderlyingScrip": 51, "Expiry": "2026-12-24"})
            self.assertNotIsInstance(e.exception, df.DhanCooldownError)   # it was sent, not refused by the price lane's pause
            hit = df._COUNT["c4"][-1]
            self.assertEqual((hit[1], hit[2]), ("SENSEX", "2026-12-24"))
            self.assertAlmostEqual(hit[3], 8.3, delta=0.2)
            with self.assertRaises(df.DhanCooldownError):
                f._post("/marketfeed/ltp", {})
        finally:
            for k, v in keep.items():
                setattr(df.DhanFeed, k, v)
            df._COUNT.clear(); df._COUNT.update(cnt)
            df.CHAIN_LABEL.name = None
        self.assertIn('until = chain_cooldown_until[0]   # B662', GW)


def gateway_block(ns):
    """The slow-share functions of the gateway, run on their own (create_app needs the server's packages)."""
    a, b = GW.index("    def leg_age(feed, pairs, now):"), GW.index("    def ws_preopen_check(now):")
    exec(textwrap.dedent(GW[a:b]), ns)
    return ns


class FakeFeed:
    def __init__(self):
        self.store, self.st = {}, {}

    def row(self, seg, sid):
        r = self.store.get((seg, str(sid)))
        return dict(r) if r else None


class GatewaySlow(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.now = ist(2026, 12, 23, 11, 0)
        self.main, self.opt, self.o35 = FakeFeed(), FakeFeed(), FakeFeed()
        self.contracts = {}
        sid = 1000
        for n in ("SBIN", "TCS", "BSE", "NIFTY"):
            for exp in ("2026-12-29", "2027-01-28"):
                for i in range(41):
                    for side in ("CE", "PE"):
                        sid += 1
                        self.contracts["%s|%s|%g|%s" % (n, exp, 100 + i * 5, side)] = ["NSE_FNO", sid, 1]
        Path(self.d, "boxes-latest.json").write_text(json.dumps({"rows": {"SBIN": {}, "TCS": {}, "BSE": {}, "NIFTY": {}, "XX": {}}}))
        known = {"SBIN": ("NSE_EQ", 1), "TCS": ("NSE_EQ", 2), "BSE": ("NSE_EQ", 3), "NIFTY": ("IDX_I", 13)}

        def option_contract(n, e, k, side):
            r = self.contracts.get("%s|%s|%g|%s" % (n, e, k, side))
            return {"seg": r[0], "sid": r[1], "lot": r[2]} if r else None
        self.ns = gateway_block({
            "os": os, "json": json, "time": real_time, "datetime": datetime, "timezone": timezone, "timedelta": timedelta, "mflow": mf,
            "ws_feed": {"obj": self.main, "opt": self.opt, "opt35": self.o35}, "slow_win": {"names": {}, "es": {}, "es_day": None, "at": 0.0, "roster": [], "roster_at": 0.0},
            "slow_st": {"names": 0, "ok": 0, "why": {}}, "m9": {"bot": None}, "opt_win": {"names": {}, "wide": {}}, "FAST_NAMES": ("NIFTY", "BANKNIFTY", "SENSEX", "BSE"),
            "ATM_INDEXES": ("NIFTY",), "option_known": known, "contract_cache": {"data": self.contracts}, "option_contract": option_contract,
            "advice_file": lambda env, p: json.loads(Path(p).read_text()), "_ws_alive": lambda f, now: f.st.get("alive", True), "regular_session_now": lambda: True})
        self.env = mock.patch.dict(os.environ, {"BOTKING_PRIVATE_DIR": self.d})
        self.env.start()
        self.main.store = {("NSE_EQ", "1"): {"ltp": 201.0, "t": self.now - 5}, ("NSE_EQ", "2"): {"ltp": 180.0, "t": self.now - 5}}

    def tearDown(self):
        self.env.stop()

    def ticks(self, age=20):
        for w in self.ns["slow_win"]["names"].values():
            for _k, ce, pe in w[2]:
                self.o35.store[ce] = {"ltp": 4.0, "t": self.now - age, "oi": 1500, "oi_t": self.now - age, "vol": 10}
                self.o35.store[pe] = {"ltp": 6.0, "t": self.now - age, "oi": 900, "oi_t": self.now - age, "vol": 10}

    def prev(self, names=("SBIN",), day="2026-12-23", exp="2026-12-29"):
        oi = {"%g" % (100 + i * 5): [1000, 1000] for i in range(41)}
        Path(self.d, mf.PREV_OI_FILE).write_text(json.dumps({"names": {n: {"for": day, "exp": exp, "oi": oi} for n in names}}))

    def test_windows_only_for_the_slow_shares(self):
        self.ns["slow_window_refresh"](self.now)
        w = self.ns["slow_win"]["names"]
        self.assertEqual(sorted(w), ["SBIN", "TCS"])
        self.assertEqual((w["SBIN"][0], w["SBIN"][1], len(w["SBIN"][2])), ("2026-12-29", 200.0, 7))
        self.main.store.clear()   # no fresh price: the last window stays
        self.ns["slow_window_refresh"](self.now + 60)
        self.assertEqual(sorted(self.ns["slow_win"]["names"]), ["SBIN", "TCS"])

    def test_live_o_needs_yesterdays_oi_and_carries_the_packets_time(self):
        self.ns["slow_window_refresh"](self.now)
        self.ticks(age=20)
        self.prev()
        self.assertEqual(self.ns["slow_oi_write"](self.now), 1)
        d = mf.read_json(Path(self.d, mf.LIVE_OI35_FILE))
        self.assertEqual(sorted(d["names"]), ["SBIN"])
        self.assertEqual(d["names"]["SBIN"]["t"], int(self.now - 20))
        self.assertEqual(d["why"], {"TCS": "poi"})       # yesterday's OI missing: blank with a reason, and nothing asked Dhan
        self.assertEqual(self.ns["slow_st"]["why"], {"poi": 1})
        leg = d["names"]["SBIN"]["rows"][0]
        self.assertEqual((leg["ce"]["oi"], leg["ce"]["previous_oi"]), (1500, 1000))

    def test_wrong_day_or_expiry_is_never_used(self):
        self.ns["slow_window_refresh"](self.now)
        self.ticks()
        self.prev(("SBIN", "TCS"), day="2026-12-22")
        self.assertEqual(self.ns["slow_oi_write"](self.now), 0)
        self.prev(("SBIN", "TCS"), exp="2027-01-28")
        self.assertEqual(self.ns["slow_oi_write"](self.now), 0)
        self.prev(("SBIN", "TCS"))
        self.ticks(age=900)
        self.assertEqual(self.ns["slow_oi_write"](self.now), 0)
        self.assertEqual(self.ns["slow_st"]["why"], {"old": 2})

    def test_low_memory_switches_off_only_the_slow_connection_for_the_day(self):
        g = self.ns["slow_guard"]
        self.assertEqual([bool(g(self.now, 60)) for _ in range(5)], [False] * 5)
        self.assertIsNone(g(self.now, 320))                 # a short dip does not count
        for _ in range(5):
            g(self.now, 60)
        self.assertTrue(g(self.now, 60).startswith("mem"))
        self.assertTrue(os.path.exists(os.path.join(self.d, "ws35-auto-off")))
        self.assertIn("mem 60MB", g(self.now + 60, 400))     # stays off today
        self.assertIsNone(g(self.now + 86400, 400))          # tried again the next day
        self.assertFalse(os.path.exists(os.path.join(self.d, "ws35-auto-off")))
        Path(self.d, "ws35-off").write_text("")
        self.assertEqual(g(self.now, 400), "hand")
        self.assertFalse(os.path.exists(os.path.join(self.d, "ws-off")))
        s = GW[GW.index("    def bank_gate(now):"):GW.index("    # ---- B596 (owner 16 Dec")]
        self.assertNotIn("opt35", s)                        # the bot's data gate never looks at the slow connection

    def test_live_strikes_go_into_a_fast_names_chain_only(self):
        crow = {"t": self.now - 30, "expiry": "2026-12-29", "metrics": {"pcr": 1.1, "atm_window": {"rows": [
            {"strike": 100.0, "ce": {"oi": 1, "last_price": 1, "iv": 9, "volume": 1}, "pe": {"oi": 2, "last_price": 2}}, {"strike": 105.0, "ce": {"oi": 3}, "pe": {"oi": 4}}]}}}
        self.ns["opt_win"]["wide"]["BSE"] = ("2026-12-29", 100.0, [(100.0, ("F", "1"), ("F", "2"))])
        self.opt.store = {("F", "1"): {"ltp": 7.5, "oi": 50, "oi_t": self.now - 2, "vol": 99}, ("F", "2"): {"ltp": 8.5, "oi": 60, "oi_t": self.now - 300}}
        got = self.ns["live_chain_row"]("BSE", crow, self.now)
        ce, pe = got["metrics"]["atm_window"]["rows"][0]["ce"], got["metrics"]["atm_window"]["rows"][0]["pe"]
        self.assertEqual((ce["oi"], ce["last_price"], ce["volume"], ce["iv"]), (50, 7.5, 99, 9))
        self.assertEqual(pe["oi"], 2)                       # a packet older than the chain is not used
        self.assertEqual(crow["metrics"]["atm_window"]["rows"][0]["ce"]["oi"], 1)   # the stored chain is not changed
        self.assertIs(self.ns["live_chain_row"]("SBIN", crow, self.now), crow)
        self.assertIs(self.ns["live_chain_row"]("BSE", dict(crow, expiry="2027-01-28"), self.now)["metrics"], crow["metrics"])
        self.opt.st["alive"] = False
        self.assertIs(self.ns["live_chain_row"]("BSE", crow, self.now), crow)


class Wiring(unittest.TestCase):
    def test_gateway_text(self):
        for s in ('ws_feed["opt35"] = dhan_ws.LiveFeed(_ws_creds, _ws_opt35_wants', 'label="opt35", slow=True', 'os.path.join(_pb, "ws35-auto-off")',
                  'threading.Thread(target=slow_oi_loop, name="slow-oi", daemon=True).start()', '"fetched_at": round(_got_at, 1)', "if not fut_slow(n, _busy)}",
                  "list(ATM_INDEXES) + list(ACTIVE_STOCKS)", 'list(FAST_NAMES) + _all'):
            self.assertIn(s, GW)
        self.assertNotIn("sorted(option_known))", GW)

    def test_no_market_hours_chain_for_the_slow_ones_in_the_loop(self):
        s = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        loop = s[s.index("def oi_loop(key):"):s.index("def candles_save():")]
        self.assertLess(loop.index("if fast_chain_time(now):"), loop.index("fx = oi_focus(now, names)"))
        self.assertIn("continue", loop[loop.index("fast_chain_lap"):loop.index("_job = slow_pass_job(now)")])

    def test_phone_shows_the_dated_evening_chain_without_a_vote(self):
        s = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
        f = s[s.index("    async def server_chain_apply():"):s.index("    async def refresh_selected_options():")]
        self.assertIn('old_day=bool((got or {}).get("slow") is True and open_now and 300<age<=10*86400)', f)
        a = f[f.index("        if old_day:"):]
        a = a[:a.index("return True")]
        self.assertIn("पिछली शाम की चेन", a)
        self.assertNotIn("dhan_option_context_cache", a)
        self.assertNotIn("refresh_directional_vote_components", a)
        self.assertIn('data["slow"] = bool(SLOW_ON and symbol not in FAST_NAMES', GW)


    def test_loop_survives_an_error_and_hand_switch_exists(self):
        s = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        loop = s[s.index("def oi_loop(key):"):s.index("def candles_save():")]
        self.assertLess(loop.index("            try:\n                if fast_chain_time(now):"), loop.index('stats["last"] = "pace: %s"'))
        up = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")
        self.assertIn('ws35_off) touch "$PRIV/ws35-off"', up)
        self.assertIn('ws35_on) rm -f "$PRIV/ws35-off" "$PRIV/ws35-auto-off"', up)


class Report(unittest.TestCase):
    def test_lines(self):
        now = ist(2026, 12, 23, 15, 40)
        day = "2026-12-23"
        with tempfile.TemporaryDirectory() as d:
            def put(n, v):
                Path(d, n).write_text(json.dumps(v))
            self.assertIn("अभी नहीं", sr._gp_line(d, now))
            self.assertIn("अभी नहीं", sr._cv_line(d, now))
            self.assertIn("नहीं है", sr._w3_line(d, now))
            self.assertIn("सहेजा नहीं", sr._pv_line(d, now))
            put("grp-ages.json", {"day": day, "s": [["09:20", 30, 5, 9, 40, 30, 50, 35], ["11:00", 34, 6, 12, 45, 34, 55, 35], ["15:31", 33, 300, 8, 41, 34, 51, 35]]})
            self.assertEqual(sr._gp_line(d, now), "GP|4 नाम: चेन 33s max 34s@11:00|O 6s max 300s@15:31|F 9s max 12s@11:00|35 शेयर: O 41s max 45s@11:00 (34 नाम)|"
                                                  "F 51s max 55s@11:00 (35 नाम)|@15:31")
            put("chain-pace.json", {"day": day, "step": 33.0, "hold": True, "n": 2700, "e": 1, "first": "09:14", "last": "15:31", "g": {"NIFTY": [10, 330, 41]}})
            put("dhan-count.json", {"day": day, "c4": [["10:01:02", "SENSEX", "2026-12-24", 8.2]]})
            self.assertEqual(sr._cv_line(d, now), "CV|हर नाम 33s रुकी|कॉल 2700 (09:14-15:31)|429 1: 10:01:02 SENSEX 8.2s|असली दूरी औसत/max NIFT 33/41")
            put("ws-status.json", {"at": now, "lo": {}, "opt35": {"connected": True, "subs": 490, "ok": 34, "names": 35, "connects": 2, "packets": 9, "why": {"poi": 1}, "mem": 310, "off": None}})
            self.assertEqual(sr._w3_line(d, now), "W3|35 का कनेक्शन ON|कॉन्ट्रैक्ट 490|O 34/35|दोबारा जुड़ा 1|रुका 0|पैकेट 9|कमी कल का OI:1|RAM 310MB|चालू")
            put("prev-oi.json", {"names": {"SBIN": {"for": day, "src": "m"}, "TCS": {"for": day, "src": "e"}}})
            put("prev-oi-check.json", {"day": day, "v": {"NIFTY": [42, 40, 3.2], "BSE": "exp", "SENSEX": None}})
            self.assertEqual(sr._pv_line(d, now), "PV|12-23 के लिए पिछला OI 2 नाम (शाम 1, सुबह 1)|4 का Dhan से मेल BSE एक्सपायरी अलग NIFT 40/42 max 3.2% SENS नहीं")
            self.assertEqual(sum(1 for l in sr._b603_lines(d, now) if l[:3] in ("GP|", "CV|", "W3|", "PV|")), 4)
            put("boxes-latest.json", {"at": now, "rows": {}, "lo": {"n": 4, "n35": 34}})
            ln = dd.line(d, now)
            self.assertIn("w3=1:490:34/35:1", ln)
            self.assertIn("cp=33.0:2700:1", ln)
            self.assertIn("pv=BSE:exp,NIFT:40/42,SENS:-", ln)
            self.assertIn("w3=", dd.key_line())


if __name__ == "__main__":
    unittest.main()

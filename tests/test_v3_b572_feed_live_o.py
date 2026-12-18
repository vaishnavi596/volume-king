"""B572 (owner 14 Dec, item 4): faster feed recovery, options on their own connection, live O box, 09:10 check, red Home line."""
import json
import os
import struct
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "src"))
import dhan_ws  # noqa: E402
import market_flow as mf  # noqa: E402
import data_digest as dd  # noqa: E402
from v3_option_oi_flow import window_oi_change  # noqa: E402

GW = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
RUN = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
APP = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
UPD = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")


def ist(*a):
    return datetime(*a, tzinfo=dhan_ws.IST).timestamp()


class Feed(unittest.TestCase):
    def test_reconnect_and_silence_limits(self):
        self.assertEqual((dhan_ws.BACK_MIN_S, dhan_ws.BACK_MAX_S), (1.0, 15.0))
        self.assertEqual(dhan_ws.silence_limit(ist(2026, 12, 15, 10, 0)), 10.0)
        self.assertEqual(dhan_ws.silence_limit(ist(2026, 12, 15, 9, 5)), 60.0)    # pre-open: few ticks
        self.assertEqual(dhan_ws.silence_limit(ist(2026, 12, 15, 15, 32)), 60.0)
        self.assertFalse(dhan_ws.core_hours(ist(2026, 12, 19, 10, 0)))            # Saturday

    def test_best_bid_ask_from_full_packet(self):
        head = struct.pack("<BHBIfHIfIIIIIIffff", 8, 162, 2, 52175, 151.25, 75, 0, 150.0, 1000, 5, 6, 123456, 0, 0, 140.0, 139.0, 155.0, 138.0)
        depth = struct.pack("<iiHHff", 300, 450, 3, 4, 151.0, 151.5) + b"\0" * 80
        store = {}
        dhan_ws.parse_packets(head + depth, 5.0, store)
        r = store[("NSE_FNO", "52175")]
        self.assertEqual((r["bid"], r["ask"], r["bq"], r["aq"]), (151.0, 151.5, 300, 450))

    def test_stale_contracts_asked_again(self):
        subs = {("NSE_FNO", "1"), ("NSE_FNO", "2"), ("NSE_FNO", "3")}
        sub_at = {p: 0.0 for p in subs}
        store = {("NSE_FNO", "1"): {"t": 950.0}, ("NSE_FNO", "2"): {"t": 900.0}}
        out = dhan_ws.stale_subs(subs, sub_at, store, 1000.0)
        self.assertEqual(out, [("NSE_FNO", "3"), ("NSE_FNO", "2")])   # never ticked first, then oldest
        sub_at[("NSE_FNO", "3")] = 980.0                               # just asked again: wait another minute
        self.assertEqual(dhan_ws.stale_subs(subs, sub_at, store, 1000.0), [("NSE_FNO", "2")])

    def test_drop_is_timed_and_kept(self):
        clock = [ist(2026, 12, 15, 10, 0)]
        f = dhan_ws.LiveFeed(lambda: ("c", "t"), lambda: [], clock=lambda: clock[0], label="opt")
        f._note_down("socket closed")
        clock[0] += 7
        self.assertEqual(f.status()["down_s"], 7.0)
        f._note_up()
        s = f.status()
        self.assertEqual((s["drops_n"], s["drops"][-1]["s"], s["down_s"], s["label"]), (1, 7.0, None, "opt"))
        f.reconnect()
        self.assertTrue(f._kick)

    def test_gateway_wiring(self):
        self.assertIn('label="opt"', GW)
        self.assertIn('ws_feed["opt"].start()', GW)
        self.assertIn("hit = ws_feed[\"opt\"].fresh", GW)       # option price falls back to the options connection
        self.assertIn("ws_preopen_check(_n5)", GW)
        self.assertIn("live_oi_write(_n5)", GW)
        self.assertIn('"feed": feed', GW)
        self.assertIn('da.get("feed")', APP)
        self.assertIn('feed_t=txt(str(da.get("feed") or "")[:150],11,RED,True)', APP)   # B619: fixed slot


class LiveO(unittest.TestCase):
    def contract(self, k, side):
        return {"seg": "NSE_FNO", "sid": int(k * 10) + (1 if side == "CE" else 2)}

    def test_window_centres_on_spot(self):
        ks = [100 + 10 * i for i in range(15)]
        atm, pairs = mf.atm_window_pairs(ks, 163, self.contract)
        self.assertEqual(atm, 160.0)
        self.assertEqual([p[0] for p in pairs], [130.0, 140.0, 150.0, 160.0, 170.0, 180.0, 190.0])
        atm, pairs = mf.atm_window_pairs(ks, 90, self.contract)        # spot below the listed strikes: the lowest 7
        self.assertEqual(pairs[0][0], 100.0)
        self.assertIsNone(mf.atm_window_pairs(ks[:6], 120, self.contract))
        self.assertIsNone(mf.atm_window_pairs(ks, 163, lambda k, s: None))

    def test_entry_and_lean_match_the_chain_formula(self):
        ks = [100 + 10 * i for i in range(7)]
        w = mf.atm_window_pairs(ks, 130, self.contract)
        rows = {}
        for k, ce, pe in w[1]:
            rows[ce] = {"oi": 1000, "poi": 1500, "ltp": 5.0, "vol": 10}   # calls unwinding
            rows[pe] = {"oi": 2000, "poi": 1000, "ltp": 5.0, "vol": 20}   # puts writing -> bullish
        rows[w[1][3][1]].update(bid=4.9, ask=5.1)
        e = mf.live_oi_entry(w, lambda s, i: rows.get((s, i)), 1000.0)
        self.assertEqual((e["atm"], e["vol"], e["spr"]), (130.0, 30, 4.0))
        share, why = window_oi_change(mf.live_o_metrics(e))
        self.assertEqual(why, "OK")
        self.assertGreater(share[0], 50)
        rows[w[1][0][2]].pop("poi")                                     # one leg without previous OI: no live lean
        self.assertIsNone(mf.live_oi_entry(w, lambda s, i: rows.get((s, i)), 1000.0))

    def test_file_age_and_switch(self):
        d = Path(tempfile.mkdtemp())
        p = d / mf.LIVE_OI_FILE
        mf.write_live_oi(p, {"A": {"t": 1000}, "B": {"t": 970}}, 1000)
        self.assertEqual(set(mf.read_live_oi(p, 1005)), {"A"})
        self.assertTrue(mf.live_o_on(d))
        (d / mf.LIVE_O_OFF_FILE).write_text("")
        self.assertFalse(mf.live_o_on(d))
        os.remove(d / mf.LIVE_O_OFF_FILE)
        with mock.patch.dict(os.environ, {"BOTKING_LIVE_O": "0"}):
            self.assertFalse(mf.live_o_on(d))
        self.assertIn("live_o_off)", UPD)
        self.assertIn("live_o_on)", UPD)

    def test_surge_recorded_only(self):
        d = Path(tempfile.mkdtemp())
        s = mf.SurgeRec(d / mf.SURGE_FILE)
        v, t = 1000, 60_000
        s.add("X", t, v, day="d")
        for _ in range(6):                     # six quiet minutes of 100 each
            t += 60; v += 100; s.add("X", t, v, day="d")
        t += 60; v += 500; s.add("X", t, v, day="d")   # +500 in the last minute...
        t += 60; ev = s.add("X", t, v, 2.5, day="d")    # ...is closed out at the next minute
        self.assertEqual((ev["dv"], ev["x"], ev["spr"]), (500, 5.0, 2.5))
        self.assertEqual(s.n, 1)
        self.assertEqual(len((d / mf.SURGE_FILE).read_text().splitlines()), 1)

    def test_compare_counts_each_chain_once(self):
        c = mf.LiveOCompare()
        c.add("d", "X", 10, 60, 70)
        c.add("d", "X", 10, 60, 30)           # same chain sample again: ignored
        c.add("d", "Y", 11, 40, 70)
        self.assertEqual((c.n, c.same), (2, 1))
        c.add("e", "X", 12, 60, 70)           # new day starts again
        self.assertEqual((c.n, c.same), (1, 1))

    def test_runner_uses_live_o_and_keeps_chain_as_check(self):
        self.assertIn('"src": "live"', RUN)
        self.assertIn("market_flow.live_o_on(OUT_FILE.parent)", RUN)
        self.assertIn("market_flow.due([x for x in names if x in _lv], _last, now, 120, 1)", RUN)


class Report(unittest.TestCase):
    def test_feed_line_and_digest(self):
        d = Path(tempfile.mkdtemp())
        now = ist(2026, 12, 15, 11, 0)
        ws = {"at": now, "connected": True, "age": 0.3, "subs": 2900, "silence": 1, "resubs": 40,
              "drops": [{"at": now - 3600, "s": 4.2}, {"at": now - 86400 * 2, "s": 90}],
              "opt": {"connected": True, "age": 0.5, "subs": 280, "fresh5": 200, "drops_n": 0},
              "preopen": {"day": "2026-12-15", "first": {"main": False, "opt": True}, "last": {"main": True, "opt": True}},
              "lo": {"names": 14, "ok": 12, "surges": 3}}
        (d / "ws-status.json").write_text(json.dumps(ws), encoding="utf-8")
        (d / "boxes-latest.json").write_text(json.dumps({"at": now, "rows": {}, "lo": {"on": True, "n": 12, "cmp_n": 20, "cmp_same": 16}}), encoding="utf-8")
        ln = dd.feed_line(str(d), now)
        self.assertIn("आज रुकी 1 बार, सबसे लंबी 4 s", ln)
        self.assertIn("09:10/09:14 जाँच 0/1", ln)
        self.assertIn("16/20 एक ही तरफ़", ln)
        dg = dd.line(str(d), now)
        for tok in ("dr=1:4", "wo=1:0.5:280", "po=0/1", "lo=12:16/20", "su=3"):
            self.assertIn(tok, dg)
        b = json.loads((d / "boxes-latest.json").read_text())
        b["lo"] = {"on": False}
        (d / "boxes-latest.json").write_text(json.dumps(b), encoding="utf-8")
        self.assertIn("lo=off", dd.line(str(d), now))


if __name__ == "__main__":
    unittest.main()

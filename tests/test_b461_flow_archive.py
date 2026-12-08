import gzip, json, os, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "src"), str(ROOT / "backend")):
    if p not in sys.path:
        sys.path.append(p)
IST = timezone(timedelta(hours=5, minutes=30))


class B461(unittest.TestCase):
    def test_archive_and_load(self):
        import market_flow as mf
        d = tempfile.mkdtemp()
        f = os.path.join(d, "market-flow.jsonl")
        day = datetime(2026, 12, 7, 9, 15, tzinfo=IST)     # Monday
        rows = []
        for m in range(300):
            t = int(day.timestamp()) + 60 * m
            rows.append({"t": t, "n": "NIFTY", "px": 26000 + m, "w": [[26000, 100, 150.0 + m, 90, 140.0]]})
        today = datetime(2026, 12, 8, 10, 0, tzinfo=IST)
        for m in range(300):
            rows.append({"t": int(today.timestamp()) + 60 * m, "n": "NIFTY", "px": 26100})
        open(f, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        now = datetime(2026, 12, 8, 12, 0, tzinfo=IST).timestamp()
        got = mf.archive_days(f, os.path.join(d, "arch"), now)
        self.assertEqual(got, ["2026-12-07"])               # today is not finished yet
        self.assertEqual(mf.archive_days(f, os.path.join(d, "arch"), now), [])   # once only
        arc = mf.load_archive(os.path.join(d, "arch"))
        self.assertEqual(len(arc["2026-12-07"]["NIFTY"]), 300)
        late = datetime(2026, 12, 8, 15, 40, tzinfo=IST).timestamp()
        self.assertEqual(mf.archive_days(f, os.path.join(d, "arch"), late), ["2026-12-08"])

    def test_sim_uses_recorded_prices(self):
        import sim_bot as sb
        d = tempfile.mkdtemp()
        bars, p = [], 26000.0
        for m in range(375):
            t = int(datetime(2026, 12, 3, 9, 15, tzinfo=IST).timestamp()) + 60 * m
            bars.append([t, p, p + 2, p - 2, p, 1000.0])
        with gzip.open(os.path.join(d, "NIFTY.json.gz"), "wt") as fh:
            json.dump({"name": "NIFTY", "bars": bars, "fut": [], "oi": []}, fh)
        arch = os.path.join(d, "arch"); os.makedirs(arch)
        t0 = bars[60][0]
        row = {"t": t0, "n": "NIFTY", "px": 26000, "w": [[26000, 1, 123.0, 1, 111.0]]}
        with gzip.open(os.path.join(arch, "2026-12-03.jsonl.gz"), "wt") as fh:
            fh.write(json.dumps(row) + "\n")
        os.environ["BOTKING_FLOW_ARCHIVE"] = arch
        try:
            w = sb.World(sb.load(d, ["NIFTY"]), {"NIFTY": 65}, None, workdir=d)
        finally:
            del os.environ["BOTKING_FLOW_ARCHIVE"]
        w.now = t0 + 90
        self.assertEqual(w.real_premium("NIFTY", 26000, True), 123.0)
        self.assertEqual(w.real_premium("NIFTY", 26000, False), 111.0)
        self.assertIsNone(w.real_premium("NIFTY", 26050, True))      # not in the window -> Black-Scholes
        w.now = t0 + 400
        self.assertIsNone(w.real_premium("NIFTY", 26000, True))      # recording too old
        self.assertEqual(len(w.flow("NIFTY")), 1)                    # the recorded row is within the last 30 minutes: real rows are used
        w.now = t0 + 3600
        self.assertEqual(len(w.flow("NIFTY")), 0)                    # older than 30 minutes: not part of the window


if __name__ == "__main__":
    unittest.main()


class B463(unittest.TestCase):
    def test_row_carries_the_o_box_and_sim_rebuilds_it(self):
        import market_flow as mf
        r = mf.make_row("NIFTY", 1000, 26000, None, None, {"b": 62, "s": 38, "pcr": 1.1, "expiry": "2026-12-08"})
        self.assertEqual(r["ob"], [62, 38, 1.1, "2026-12-08"])
        self.assertNotIn("ob", mf.make_row("NIFTY", 1000, 26000, None, None, None))
        import sim_bot as sb
        d = tempfile.mkdtemp()
        bars = [[int(datetime(2026, 12, 3, 9, 15, tzinfo=IST).timestamp()) + 60 * m, 26000, 26002, 25998, 26000, 1000.0] for m in range(375)]
        with gzip.open(os.path.join(d, "NIFTY.json.gz"), "wt") as fh:
            json.dump({"name": "NIFTY", "bars": bars, "fut": [], "oi": []}, fh)
        arch = os.path.join(d, "arch"); os.makedirs(arch)
        with gzip.open(os.path.join(arch, "2026-12-03.jsonl.gz"), "wt") as fh:
            fh.write(json.dumps({"t": bars[60][0], "n": "NIFTY", "px": 26000, "ob": [62, 38, 1.1, "2026-12-08"]}) + "\n")
        os.environ["BOTKING_FLOW_ARCHIVE"] = arch
        try:
            w = sb.World(sb.load(d, ["NIFTY"]), {"NIFTY": 65}, None, workdir=d)
        finally:
            del os.environ["BOTKING_FLOW_ARCHIVE"]
        w.now = bars[60][0] + 120
        self.assertEqual(w.recorded_obox("NIFTY")["bullish"], 62)
        w.now = bars[60][0] + 900
        self.assertIsNone(w.recorded_obox("NIFTY"))

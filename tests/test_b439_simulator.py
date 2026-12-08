import gzip, json, os, random, sys, tempfile, unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))


def _load():
    for p in (str(ROOT / "src"), str(ROOT / "backend")):
        if p not in sys.path:
            sys.path.append(p)
    import sim_bot
    return sim_bot


class B439Simulator(unittest.TestCase):
    def test_option_model(self):
        sb = _load()
        c = sb.bs_premium(26000, 26000, 5 / 365, 0.13, True)
        p = sb.bs_premium(26000, 26000, 5 / 365, 0.13, False)
        self.assertTrue(100 < c < 250 and abs(c - p) < 1)                  # ATM weekly NIFTY ~ 150
        self.assertEqual(sb.bs_premium(26000, 25000, 0, 0.13, True), 1000)  # expiry: intrinsic
        self.assertEqual(sb.expiry_for("NIFTY", date(2026, 12, 3)), date(2026, 12, 8))      # weekly Tuesday
        self.assertEqual(sb.expiry_for("SENSEX", date(2026, 12, 3)), date(2026, 12, 3))     # weekly Thursday
        self.assertEqual(sb.expiry_for("RELIANCE", date(2026, 12, 3)), date(2026, 12, 29))  # monthly last Tuesday

    def test_one_day_replay_runs_the_real_bot_and_paper_engine(self):
        sb = _load()
        d = tempfile.mkdtemp()
        random.seed(3)
        bars, fut, oi, p, o_i = [], [], [], 26000.0, 1e6
        day = date(2026, 12, 1)
        while day <= date(2026, 12, 3):
            t0 = datetime(day.year, day.month, day.day, 9, 15, tzinfo=IST).timestamp()
            for m in range(375):
                drift = 0.00008 if (m // 40) % 2 == 0 else -0.00008
                o = p; p *= 1 + drift + random.gauss(0, 0.0003)
                bars.append([int(t0 + 60 * m), o, max(o, p) * 1.0002, min(o, p) * 0.9998, p, 1000.0])
                fut.append([int(t0 + 60 * m), o, max(o, p) * 1.0002, min(o, p) * 0.9998, p, 500.0])
                o_i *= 1 + 0.002 * random.random(); oi.append(o_i)
            day += timedelta(days=1)
        with gzip.open(os.path.join(d, "NIFTY.json.gz"), "wt") as fh:
            json.dump({"name": "NIFTY", "bars": bars, "fut": fut, "oi": oi}, fh)
        w = sb.World(sb.load(d, ["NIFTY"]), {"NIFTY": 65}, None, workdir=d)
        from unittest import mock   # B450: the B448 self-stop must not depend on the clock the CI runs at
        with mock.patch.object(sb, "market_window", lambda now=None: False), mock.patch.dict(os.environ, {"BOTKING_SIM_OLDPLAN": "1"}):   # B459: this test is about the replay machinery, the fixed old plan keeps it deterministic
            w.run_day(date(2026, 12, 3))
        res = sb.summarize(w, [date(2026, 12, 3)], 0)
        self.assertIn("by_reason", res)
        self.assertGreaterEqual(res["trades"], 1)
        self.assertTrue(all(t["reason"] for t in res["worst"]))

    def test_wired_into_runner_installer_and_report(self):
        run = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        ins = (ROOT / "ops" / "install_server_away_20261127.sh").read_text(encoding="utf-8")
        rep = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn("target=sim_loop", run)
        self.assertIn("os.nice(19)", run)
        self.assertIn('install -m 600 "$WORK/sim_bot.py" "$SIG/sim_bot.py"', ins)
        self.assertIn("सिम्युलेटर", rep)


if __name__ == "__main__":
    unittest.main()


class B459RealAdvisorPlan(unittest.TestCase):
    def test_plan_comes_from_the_real_advisor(self):
        sb = _load()
        d = tempfile.mkdtemp()
        random.seed(5)
        bars, p = [], 26000.0
        day = date(2026, 11, 20)
        while day <= date(2026, 12, 3):
            if day.weekday() < 5:
                t0 = datetime(day.year, day.month, day.day, 9, 15, tzinfo=IST).timestamp()
                for m in range(375):
                    o = p; p *= 1 + random.gauss(0.00002, 0.0004)
                    bars.append([int(t0 + 60 * m), o, max(o, p) * 1.0002, min(o, p) * 0.9998, p, 1000.0])
            day += timedelta(days=1)
        with gzip.open(os.path.join(d, "NIFTY.json.gz"), "wt") as fh:
            json.dump({"name": "NIFTY", "bars": bars, "fut": [], "oi": []}, fh)
        w = sb.World(sb.load(d, ["NIFTY"]), {"NIFTY": 65}, None, workdir=d)
        t = datetime(2026, 12, 3, 11, 0, tzinfo=IST).timestamp()
        w.now, w.minute_t0 = t, int(t)
        w.spot_now["NIFTY"] = float(w.data["NIFTY"]["bars"][w._upto("NIFTY", t) - 1][4])
        plan = w.plan("NIFTY", "2026-12-08", round(w.spot_now["NIFTY"] / 50) * 50, "CE")
        self.assertTrue(plan.get("ok"), plan)
        self.assertIn(plan["plan"], ("NOW", "WAIT", "AVOID"))
        self.assertIn("agree_pct", plan)
        self.assertEqual(plan["lot_size"], 65)
        self.assertNotEqual(plan.get("text"), "SIM")

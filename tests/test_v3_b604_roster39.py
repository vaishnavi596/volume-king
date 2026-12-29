import ast, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
NEW6 = {"BSE", "ETERNAL", "JIOFIN", "INDIGO", "MAXHEALTH", "TATACONSUM"}
# B712 (owner 29 Dec 12:15): Tata Steel is back, so 20 names stay out
GONE = {"ASIANPAINT", "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "GRASIM", "HEROMOTOCO", "HINDUNILVR", "ITC", "JSWSTEEL", "NESTLEIND",
        "NTPC", "ONGC", "POWERGRID", "SBILIFE", "SUNPHARMA", "TMCV", "TRENT", "ULTRACEMCO", "WIPRO"}


def _assign(path, name):
    for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return node.value
    raise AssertionError(name)


def test_runner_roster_is_37():
    r = ast.literal_eval(_assign("backend/clone_signal_runner.py", "STOCK_ROSTER"))
    assert len(r) == 37 == len(set(r)) and NEW6 | {"TATASTEEL"} <= set(r) and not (GONE & set(r))


def test_phone_roster_matches_server():
    r = set(ast.literal_eval(_assign("backend/clone_signal_runner.py", "STOCK_ROSTER")))
    v = _assign("src/server_feed.py", "DHAN_VERIFIED_EQUITY_SYMBOLS")
    assert set(ast.literal_eval(v.args[0])) == r


def test_sectors_only_roster_names():
    r = set(ast.literal_eval(_assign("backend/clone_signal_runner.py", "STOCK_ROSTER")))
    s = ast.literal_eval(_assign("backend/auto_bot.py", "SECTORS"))
    names = {n for v in s.values() for n in v}
    assert names <= r and NEW6 <= names


def test_report_counts_40_and_phone_migrates():
    assert 'b.get("count") == 40' in (ROOT / "backend/server_report.py").read_text(encoding="utf-8")
    m = (ROOT / "src/main.py").read_text(encoding="utf-8")
    assert 'prefs.get("roster_b604")' in m and '"TMCV","TRENT"' in m
    assert m.index('prefs["roster_b604"]=1') < m.index('prefs.get("roster_b712")')   # an old phone drops it with the 21 and gets it back at once


class RemovedNamesGone(unittest.TestCase):
    GONE = {"ASIANPAINT", "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "GRASIM", "HEROMOTOCO", "HINDUNILVR", "ITC", "JSWSTEEL", "NESTLEIND",
            "NTPC", "ONGC", "POWERGRID", "SBILIFE", "SUNPHARMA", "TMCV", "TRENT", "ULTRACEMCO", "WIPRO"}

    def test_active_lists_hold_no_removed_name(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        news = src.split("NEWS_NAMES = {", 1)[1].split("}", 1)[0]
        for g in self.GONE:
            self.assertNotIn('"%s"' % g, news)
        bot = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn('"BOTKING_BENCH", "TECHM,SHRIRAMFIN"', bot)
        legacy = (ROOT / "backend" / "server.py").read_text(encoding="utf-8")
        for g in self.GONE:
            self.assertNotIn('"%s": ("NSE_EQ"' % g, legacy)

    def test_stored_rows_of_removed_names_are_not_reloaded(self):
        src = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertIn('isinstance(v, dict) and (k in STOCK_ROSTER or k in SYMBOLS)', src)
        self.assertIn('not in BOX_STATE["bars"] and (name in STOCK_ROSTER or name in SYMBOLS)', src)
        bot = (ROOT / "backend" / "auto_bot.py").read_text(encoding="utf-8")
        self.assertIn('if not universe or n in universe]   # B604', bot)


class AfterFirstNightReport(unittest.TestCase):
    def test_chain_check_fits_39_and_roster_change_rereads_master(self):
        rep = (ROOT / "backend" / "server_report.py").read_text(encoding="utf-8")
        self.assertIn('check("chains", len(ch.get("rows") or {}) >= 33,', rep)
        run = (ROOT / "backend" / "clone_signal_runner.py").read_text(encoding="utf-8")
        self.assertIn('and cached.get("roster") == list(STOCK_ROSTER))', run)
        self.assertIn('"hyphen": 1, "roster": list(STOCK_ROSTER)}', run)


class PoolBoardDropsRemovedName(unittest.TestCase):
    def test_after_hours_step_drops_a_name_outside_the_universe(self):
        import sys
        sys.path.insert(0, str(ROOT / "backend"))
        import auto_bot as ab
        ab.ACTIVE_STOCKS = ()   # B649: whole-roster behaviour
        uni = ["S%d" % i for i in range(36)]

        class Fake:
            state = {"pool": {"extras": ["S1", "POWERGRID", "S2"]}}
            deps = {"universe": lambda: uni}
            saved = 0
            def _pool_cfg(self):
                return {"enabled": True}
            def _save(self):
                Fake.saved += 1
            _pool_last = 0.0
        f = Fake()
        ab.AutoBot._pool_step(f, 1e9, 22 * 60 + 5, [])   # 22:05: the re-rank itself does not run
        self.assertEqual(f.state["pool"]["extras"], ["S1", "S2"])
        self.assertEqual(Fake.saved, 1)

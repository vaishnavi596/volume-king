import ast, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
NEW6 = {"BSE", "ETERNAL", "JIOFIN", "INDIGO", "MAXHEALTH", "TATACONSUM"}
GONE = {"ASIANPAINT", "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "GRASIM", "HEROMOTOCO", "HINDUNILVR", "ITC", "JSWSTEEL", "NESTLEIND",
        "NTPC", "ONGC", "POWERGRID", "SBILIFE", "SUNPHARMA", "TATASTEEL", "TMCV", "TRENT", "ULTRACEMCO", "WIPRO"}


def _assign(path, name):
    for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return node.value
    raise AssertionError(name)


def test_runner_roster_is_36():
    r = ast.literal_eval(_assign("backend/clone_signal_runner.py", "STOCK_ROSTER"))
    assert len(r) == 36 == len(set(r)) and NEW6 <= set(r) and not (GONE & set(r))


def test_phone_roster_matches_server():
    r = set(ast.literal_eval(_assign("backend/clone_signal_runner.py", "STOCK_ROSTER")))
    v = _assign("src/server_feed.py", "DHAN_VERIFIED_EQUITY_SYMBOLS")
    assert set(ast.literal_eval(v.args[0])) == r


def test_sectors_only_roster_names():
    r = set(ast.literal_eval(_assign("backend/clone_signal_runner.py", "STOCK_ROSTER")))
    s = ast.literal_eval(_assign("backend/auto_bot.py", "SECTORS"))
    names = {n for v in s.values() for n in v}
    assert names <= r and NEW6 <= names


def test_report_counts_39_and_phone_migrates():
    assert 'b.get("count") == 39' in (ROOT / "backend/server_report.py").read_text(encoding="utf-8")
    m = (ROOT / "src/main.py").read_text(encoding="utf-8")
    assert 'prefs.get("roster_b604")' in m and '"TMCV","TRENT"' in m

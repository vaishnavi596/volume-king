import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
import trade_review as tr

def row(pnl, reason, ctx=None, **k):
    d = {"id": 1, "symbol": "NIFTY", "side": "CALL", "pnl": pnl, "reason": reason, "r_final": 1.0 if pnl > 0 else -1.0,
         "mfe_r": 0.2, "mae_r": -1.0, "hold_min": 12, "averaged": 0, "ctx": ctx}
    d.update(k); return d

CTX = {"agree": {"pct": 70, "n": 3, "yes": ["T", "C"], "no": ["O"]}}

def test_loss_marks_yes_wrong():
    rv = tr.review_row(row(-500, "STOP_LOSS", CTX))
    assert not rv["won"] and "T" in rv["wrong"] and "O" in rv["right"]

def test_win_marks_yes_right():
    rv = tr.review_row(row(500, "TARGET", CTX))
    assert rv["won"] and "T" in rv["right"] and "O" in rv["wrong"]

def test_scoreboard_needs_sample():
    sc = tr.scoreboard([tr.review_row(row(500, "TARGET", CTX))])
    assert sc and not sc[0]["enough"]

def test_wiring():
    root = pathlib.Path(__file__).resolve().parents[1]
    assert "/clone-v2/paper/review" in (root / "backend/clone_v2_gateway.py").read_text()
    assert "trade_review.py" in (root / "ops/install_server_away_20261127.sh").read_text()
    assert '"review"' in (root / "src/clone_v2_gateway.py").read_text()
    assert "server_review" in (root / "src/main.py").read_text()

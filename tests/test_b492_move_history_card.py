"""B492: the watchlist card shows the nightly move history from a read-only server endpoint."""
from pathlib import Path
R = Path(__file__).resolve().parents[1]


def test_server_endpoint_is_read_only_and_listed():
    gw = (R / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
    assert '@app.get("/clone-v2/snapshot/move-history")' in gw
    assert 'mhist' in gw and '"days"' in gw
    cli = (R / "src" / "clone_v2_gateway.py").read_text(encoding="utf-8")
    assert '"snapshot/move-history"' in cli and "def server_movehist" in cli
    assert cli.index('"snapshot/move-history"') < cli.index("_ACTIONS")


def test_card_shows_history_first_in_details():
    m = (R / "src" / "main.py").read_text(encoding="utf-8")
    assert "def move_hist_block(sym)" in m
    assert "controls=[move_hist_block(sym),five_cell" in m
    assert 'desk_fetch("server_movehist")' in m

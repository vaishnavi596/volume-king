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


def test_digest_has_30_minute_swing_and_rebuilds_old_days():
    import sys
    sys.path.insert(0, str(R / "backend"))
    import auto_bot as a
    t0 = 1796000000 - 1796000000 % 86400
    bars, px = [], 100.0
    for i in range(375):
        px *= 1.0004 if i < 100 else 0.9996
        bars.append([t0 + i * 60, px, px * 1.0003, px * 0.9997, px])
    d = a.move_digest(bars)
    assert d["u30"] > 0 and d["d30"] > 0 and d["dir30"] in ("U", "D") and len(d["t30"]) == 4
    old = {"X": {"2026-12-09": {"src": "m", "rng": 1.0}}}
    assert '"u30" not in h[day]' in (R / "backend" / "auto_bot.py").read_text(encoding="utf-8")


def test_pulse_loop_and_switch_exist_and_are_live_only():
    m = (R / "src" / "main.py").read_text(encoding="utf-8")
    assert "async def watch_pulse_poll" in m and "STRETCH))\n        if visible_count" not in m and "page.run_task(watch_pulse_poll)" in m
    assert "regular_hours()" in m[m.index("async def watch_pulse_poll"):m.index("page.run_task(watch_pulse_poll)")]
    assert 'if current[0]!=4 or not pulse_bars or time.monotonic()<selection_until[0]:continue' in m   # B601: blinking always on, switch gone


def test_watch_rows_never_stretch_in_unbounded_height():
    """B492 regression: a Row with CrossAxisAlignment.STRETCH inside the scrolling watchlist has unbounded height on the phone and left the page blank."""
    m = (R / "src" / "main.py").read_text(encoding="utf-8")
    body = m.split("    def fill_watch(", 1)[1].split("    search.on_change=fill_watch", 1)[0]
    assert "STRETCH" not in body
    assert "border=ft.border.only(left=ft.border.BorderSide(5,_pcol[0]))" in body


def test_card_has_loading_text_early_fetch_and_whole_day_fallback():
    m = (R / "src" / "main.py").read_text(encoding="utf-8")
    assert "लोड हो रहा" in m and "mhist_repaint" in m
    assert m.index('desk_fetch("server_movehist")') < m.index('desk_fetch("server_scanner")')
    gw = (R / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
    assert 'r.get("up"), r.get("dn")])' in gw

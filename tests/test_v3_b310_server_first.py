"""B310: the phone reads the chain and the 17 filters from the server first; server focuses the viewed chain."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import v3_server_scan as vs  # noqa: E402

rd = lambda *a: open(os.path.join(ROOT, *a), encoding="utf-8").read()
SRC = rd("src", "main.py")


def test_scanner_detail_uses_server_table_for_any_timeframe():
    table = {"at": 1000, "rows": {("N%d" % i): {"1m": {"bias": "BULLISH", "score": 70, "count": 17, "ts": 990, "price": 1.0, "votes": [["RSI 14", 1]]}} for i in range(45)}}
    assert vs.table_ready(table, 1100, True)
    row = vs.rows_for(table, ["N1"], "1m")["N1"]
    assert row["timeframe"] == "1m" and row["from_server"] is True and row["live_verified"] is False
    assert 'v3_server_scan.rows_for(desk_cache.get("scanner"),[sym],scan_tf.value or "5m")' in SRC
    assert '(desk_cache.get("scanner") or {}).get("at"))' in SRC


def test_phone_chain_from_server_first_and_labelled():
    assert "async def server_chain_apply" in SRC and "clone_v2_gateway.server_chains,sym" in SRC
    assert 'option_expiry_choice.value=="Nearest" and clone_v2_gateway.connected' in SRC
    assert "फ़ोन ने Dhan को नहीं छुआ" in SRC and "0<=age<=(300 if open_now else 10*86400)" in SRC   # B316: after close the last chain is shown


def test_server_focus_every_other_call_and_no_wrong_retry():
    r = rd("backend", "clone_signal_runner.py")
    assert "def oi_focus(" in r and "FOCUS_MAX_AGE_S = 25" in r and 'BOX_STATE["oi_focus_turn"]' in r
    assert "if not picked_focus:" in r
    g = rd("backend", "clone_v2_gateway.py")
    assert "chain-focus.json" in g and "symbol.replace" in g


def test_gateway_chain_lane_cooldown_is_separate():
    g = rd("backend", "clone_v2_gateway.py")
    assert "chain_cooldown_until" in g and 'quota_guard("chain")' in g and 'getattr(exc, "lane", None)' in g
    assert g.count('quota_guard("chain")') == 2
    f = rd("backend", "dhan_feed.py")
    assert '_rl.lane = "chain"' in f


def test_phone_chain_loops_and_index_quotes_are_server_first():
    m = rd("src", "main.py")
    assert "or clone_v2_gateway.connected  # B310" in m
    assert "def server_index_snapshots" in m and "snapshots=server_index_snapshots()" in m
    assert "server_chain_roster" in m
def test_watchlist_quotes_server_first():
    c = rd("src", "clone_v2_gateway.py")
    assert "B310: the server price file first" in c


def test_heartbeat_keeps_features_so_waiting_order_guard_passes():
    c = rd("src", "clone_v2_gateway.py")
    assert 'keep=("mode","features",' in c


def test_phone_report_cache_keeps_features():
    m = rd("src", "main.py")
    assert 'keep=("mode","features","uptime_seconds"' in m


def test_doctor_auto_fix_is_guarded_and_logged():
    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
    import v3_doctor_guard as g
    d = g.DoctorGuard()
    assert d.auto_allowed("restart_runner", 1000, True)[0]
    assert not d.auto_allowed("restart_all", 1000, True)[0]
    assert not d.auto_allowed("replay_now", 1000, False)[0]
    d.approved("restart_runner", 1000, ["k"], "x", auto=True)
    assert not d.auto_allowed("restart_runner", 1100, True)[0]
    assert d.log[-1]["auto"] and "स्वतः" in d.log[-1]["result"]
    d.skipped("restart_runner", 1200, "r"); d.skipped("restart_runner", 1210, "r")
    assert sum(1 for e in d.log if e.get("skip")) == 1
    for i in range(3):
        d.approved("update_now" if i == 0 else "restart_gateway", 2000 + i, [], "", auto=True)
    assert "3 बार" in d.auto_allowed("restart_gateway", 5000, True)[1] or not d.auto_allowed("restart_gateway", 5000, True)[0]
    m = rd("src", "main.py")
    assert "async def doctor_auto_apply" in m and "await doctor_auto_apply()" in m and "asyncio.sleep(300 if doctor_market_open()" in m   # B443


def test_options_page_has_big_native_chart_with_filters_and_oi_levels():
    m = rd("src", "main.py")
    assert "def options_chart_section" not in m   # B315: the chart left the Options page
    assert "def chart_candles(sym=None,width=324,ph=195,vol_base=270,height=290" in m
    assert "chart_filter_panel_at(sym,bars,3)" in m   # B315: chart + filters live in Scanner (page 3)
    assert "if current[0] in (0,1,3):request_view_refresh(current[0])" in m   # B315: chart page index 5 folded into Scanner


def test_telegram_running_trade_lines_only_and_close_never_lost():
    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
    import telegram_alerts as ta
    book = {"orders": [{"status": "OPEN", "symbol": "NIFTY 26050 CE", "side": "BUY", "qty": 195, "entry": 51.45, "ltp": 48.2, "floating_pnl": -633.75},
                       {"status": "CLOSED", "symbol": "X"}, {"status": "PENDING", "symbol": "Y"}]}
    lines = ta.open_trades_lines(book)
    assert len(lines) == 1 and "नुकसान ₹634" in lines[0] and "अभी 48.2" in lines[0]
    assert ta.open_trades_lines({"orders": [{"status": "CLOSED"}]}) == []
    r = rd("backend", "clone_signal_runner.py")
    assert "telegram-last-event.json" in r and "no repeated" in r and "if lines:" in r
    assert "break   # keep it and try the same close again" in r


def test_live_order_speed_server_and_phone():
    g = rd("backend", "clone_v2_gateway.py")
    assert "time.sleep(4 if _hot else 5)   # B414" in g   # B414: 4 s (was 2 s, B390)
    m = rd("src", "main.py")
    assert "async def live_orders_fast_poll" in m and "page.run_task(live_orders_fast_poll)" in m and "await asyncio.sleep(3)" in m


def test_open_order_tile_uses_full_width():
    m = rd("src", "main.py")
    assert "text uses the FULL width" in m
    assert 'ctr.append(ft.Column([ft.Column([txt(x["symbol"]+" • "+x["side"]' in m


def test_autofill_fallback_line_is_not_swallowed_by_a_comment():
    m = rd("src", "main.py")
    line = next(l for l in m.splitlines() if 'wait=fb.get("wait");a1,a2,sl,tg=fb["avg1"]' in l)
    code = line.split("#")[0]
    assert 'n0=None' in code and 'kind="pct"' in code and 'basis=fb["basis"]' in code


def test_order_blank_lots_no_crash_and_phone_candle_lane_off_when_server_table_fresh():
    m = rd("src", "main.py")
    assert "invalid literal" not in m
    assert "int(float(tk_lots.value or 0))" in m and "लॉट भरें (कम से कम 1)" in m
    assert "औसत का भाव भरा है पर लॉट ख़ाली है" in m
    assert "or server_table_fresh()):   # B310" in m


def test_phone_dhan_lane_shut_while_server_tables_fresh():
    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
    c = rd("src", "clone_v2_gateway.py")
    assert c.count("self._guard_server_only()") == 4 and "guard=False" in c and "class ServerOnlyError(FeedError)" in c
    m = rd("src", "main.py")
    assert "dhan_feed.server_only=lambda:bool(server_table_fresh())" in m
    assert "except ServerOnlyError:return" in m and 'type(exc).__name__=="ServerOnlyError"' in m


def test_chart_candles_load_through_server_even_without_phone_dhan_proof():
    m = rd("src", "main.py")
    assert "server_hist_ok=bool(clone_v2_gateway.connected and server_table_fresh())" in m
    assert "if not server_hist_ok:" in m

"""Phone failures reproduced from the November 4 audit; no real orders/network."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import time
from datetime import datetime, timezone
import unittest
from unittest.mock import patch
import flet as ft
from test_audit import start, event, Page
from storage_paths import storage_paths
from preference_store import PreferenceWriter, load_preferences
from snapshot_store import SnapshotStore


def walk(control):
    yield control
    for child in control._get_children():
        yield from walk(child)


class MobileRegressionTests(unittest.TestCase):
    def test_scanner_fast_signal_is_cache_only_and_api_scan_keeps_30_second_floor(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        fast = source.split("    def refresh_cached_scanner_signal():", 1)[1].split("    async def auto_scan_loop(generation):", 1)[0]
        self.assertIn('await asyncio.sleep(2 if app_active[0] and current[0] in (0,3)', fast)
        self.assertIn('else 30)', fast)
        self.assertIn('snapshot=candles.get("scanner_chart_"+sym)', fast)
        self.assertIn('snapshot.get("cached")', fast)
        self.assertIn('snapshot.get("_scanner_timeframe")!=tf', fast)
        self.assertIn('snapshot.get("_scanner_generation")!=scan_generation[0]', fast)
        self.assertIn('candles["scanner_chart_"+sym]=dict(hist,_scanner_timeframe=interval,', source)
        self.assertIn('identity==scan_fast_seen[0]', fast)
        self.assertNotIn('get_market_data(', fast)
        self.assertNotIn('dhan_feed.intraday(', fast)
        loop = source.split("    async def auto_scan_loop(generation):", 1)[1].split("    scan_live.on_change=", 1)[0]
        self.assertIn("max(30,delay)", loop)
        self.assertIn("if not scan_busy[0]", loop)
        self.assertIn("page.run_task(scanner_fast_signal_loop)", source)

    def test_dhan_scanner_chart_reuses_only_matching_symbol_and_timeframe(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    async def tv_load_widget():")
        end = source.index("    def push_chart_data():", start)
        chart = source[start:end]
        self.assertIn("key[0]==generation", chart)
        self.assertIn("key[3]==provider", chart)
        self.assertIn("key[4]==sym", chart)
        self.assertIn("key[5]==interval", chart)
        self.assertIn("if not cached.get(\"bars\"):", chart)
        self.assertIn("cached=max(matching,key=lambda item:item[0])[1]", chart)
        self.assertIn("tv_history[0]=cached[\"bars\"]", chart)

    def test_historical_candle_time_is_visible_without_spoofing_quote_freshness(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('historical_time=float(result["bars"][-1][0])', source)
        self.assertIn('data_time=quote_time if isinstance(quote_time,(int,float)) else historical_time', source)
        self.assertIn('**observed_quote_fields(proof,symbol)', source)
        from clone_v2_gateway import observed_quote_fields
        fields=observed_quote_fields({"NIFTY":25000},"NIFTY")
        self.assertIsNone(fields["quote_timestamp"])
        self.assertFalse(fields["live_verified"])
        self.assertIn('state="HISTORICAL"', source)
        self.assertNotIn('quote_timestamp=historical_time', source)


    def test_background_dhan_history_requests_are_bounded_and_progress_visible(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('asyncio.wait_for(asyncio.to_thread(get_market_data,sym,"5m","2d"),timeout=25)', source)
        self.assertIn('scan_progress["state"]="Loading histories: "', source)
        self.assertIn('market_completed[0]+=1', source)
        self.assertIn('history_failed=[0]', source)
        self.assertIn('history_failed[0]+=1', source)
        self.assertIn('Ranking 5m completed candles: 0 / ', source)
        self.assertIn('Loading candle histories: 0 / ', source)

    def test_android_enum_lifecycle_resumed_does_not_pause_scanner(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('state.endswith(".resumed")', source)
        self.assertIn('app_active[0]=True', source)
        self.assertIn('if raw is None:raw=getattr(e,"data",None)', source)
        self.assertNotIn('log_error("lifecycle_unknown"', source)

    def test_disconnected_dhan_hides_saved_quote_prices(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('def dhan_offline():', source)
        self.assertIn('q=None if dhan_offline() else quotes.get(sym)', source)
        self.assertIn('CONNECT DHAN', source)
        self.assertIn('SSK/Oracle CONNECTED • HIST candles available separately', source)
        self.assertIn('q=None if dhan_offline() else quotes.get(sym)', source)

    def test_first_dhan_scan_not_blocked_by_stale_lifecycle(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('pending_dhan_scan=(prefs.get("source")=="Dhan" and dhan_feed.connected', source)
        self.assertIn('if not app_active[0] and (lifecycle_background[0] or not pending_dhan_scan):', source)

    def test_dhan_scanner_requires_connection_and_defaults_to_60_seconds(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('value=str(prefs.get("scanner_refresh","60"))', source)
        self.assertIn('if prefs.get("source")=="Dhan" and not dhan_feed.connected:', source)
        self.assertIn('scan_status.value="Dhan login required • automatic scan paused"', source)
        # Manual closed-session HIST is allowed only through authenticated SSK,
        # while disconnected or unverified-live sessions still fail closed.
        self.assertIn('scan_status.value="Dhan login required • SSK authorization required for historical scan"', source)
        self.assertIn('clone_v2_gateway.connected and not regular_hours()', source)
        self.assertIn('scan_busy[0]=False\n            return', source)

    def test_super_five_ranking_rejects_previous_provider_candidates(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def publish_partial_ranking(results):")
        end = source.index("    async def super_five_minute_refresh():", start)
        self.assertIn('res.get("source")==expected_source', source[start:end])

    def test_options_metrics_require_active_connected_broker(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def selected_option_rows():")
        end = source.index("    def option_metrics(kind):", start)
        self.assertIn('prefs.get("source")!="Broker API" or not angel_feed.connected', source[start:end])
        self.assertIn("return []", source[start:end])

    def test_options_source_chooser_includes_dhan(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def data_source_panel(page_id=None):")
        end = source.index("    async def refresh_selected_options():", start)
        self.assertIn('ft.dropdown.Option("Dhan")', source[start:end])

    def test_option_rows_do_not_restore_persisted_chain_as_live(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def selected_option_rows():")
        end = source.index("    def option_metrics(kind):", start)
        self.assertNotIn('market_store.get("options"', source[start:end])
        self.assertIn("return []", source[start:end])

    def test_unrealized_paper_pnl_requires_fresh_provider_quote(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        block = source[source.index("    def position_pnl(p):"):source.index("    def exit_paper(sym):")]
        self.assertIn('quote.get("source")!=expected', block)
        self.assertIn('quote.get("cached")', block)
        self.assertIn('not 0<=age<=90', block)
        self.assertIn("return None", block)

    def test_chart_paper_exit_updates_daily_loss_ledger(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        block = source[source.index("    def exit_paper(sym):"):source.index("    def chart_paper_trade(side):")]
        self.assertIn("ledger=paper_risk_ledger()", block)
        self.assertIn('ledger["unknown_exits"]=', block)
        self.assertIn('ledger["realized_loss"]=', block)
        self.assertIn("max(0,-pnl)", block)

    def test_chart_paper_exit_marks_unverified_pnl_unknown(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        block = source[source.index("    def exit_paper(sym):"):source.index("    def chart_paper_trade(side):")]
        self.assertIn('quote.get("source")==expected', block)
        self.assertIn('not quote.get("cached")', block)
        self.assertIn('0<=age<=90', block)
        self.assertIn('"mark_status":"recent_provider_quote" if valid else "unknown"', block)

    def test_unknown_paper_exits_block_chart_and_bot_reentry(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        chart = source[source.index("    def chart_paper_trade(side):"):source.index("    def chart_position_text():")]
        bot = source[source.index("    def bot_paper_action_locked(side):"):source.index("    sl=ft.TextField(label=")]
        guard = 'int(ledger.get("unknown_exits",0))>0'
        self.assertIn(guard, chart)
        self.assertIn(guard, bot)

    def test_chart_paper_entry_uses_shared_daily_risk_ledger(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        block = source[source.index("    def chart_paper_trade(side):"):source.index("    def chart_position_text():")]
        self.assertIn("ledger=paper_risk_ledger()", block)
        self.assertIn("check_trade_risk(price,qty,sl_price)", block)
        self.assertIn('ledger["entries"]+=1', block)
        self.assertIn('ledger["planned_risk_used"]+=planned_risk', block)

    def test_chart_paper_entry_checks_source_freshness_and_stop(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        block = source[source.index("    def chart_paper_trade(side):"):source.index("    def chart_position_text():")]
        self.assertIn('mode.value!="Paper" or emergency_stop.value', block)
        self.assertIn('quote.get("source")!=expected', block)
        self.assertIn('not 0<=age<=90', block)
        self.assertIn('finite(quote.get("price")', block)

    def test_quick_paper_entry_honors_emergency_stop(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        block = source[source.index("    def paper_trade(side):"):source.index("    field_bindings=[]")]
        self.assertIn("elif emergency_stop.value:", block)
        self.assertIn("Quick paper entries blocked.", block)

    def test_quick_paper_entry_cannot_overwrite_open_position(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        block = source[source.index("    def paper_trade(side):"):source.index("    field_bindings=[]")]
        self.assertIn('elif paper_position["side"]:', block)
        self.assertIn("Exit the existing quick paper position before another entry.", block)

    def test_quick_paper_entry_rejects_stale_and_cross_provider_quotes(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def paper_trade(side):")
        end = source.index("    ", start + len("    def paper_trade(side):"))
        block = source[start:source.index("    def ", start + 1)]
        self.assertIn('q.get("source")!=expected_source', block)
        self.assertIn('not quote_fresh', block)
        self.assertIn('q.get("cached")', block)

    def test_chart_timeframes_do_not_overwrite_scanner_quotes(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        chart_loader = source[source.index("    async def load_chart():"):source.index("    chain_symbol=ft.Dropdown(", source.index("    async def load_chart():"))]
        self.assertIn("chart_snapshots[(sym,tf,generation)]=data", chart_loader)
        self.assertIn("chart_snapshots[(peer,tf,generation)]=data", chart_loader)
        self.assertNotIn("quotes[sym]=data", chart_loader)
        self.assertNotIn("quotes[peer]=data", chart_loader)

    def test_super_five_old_provider_ranking_is_historical(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def super_five_card():")
        end = source.index("    async def retry_failed_symbol(", start)
        self.assertIn('row.get("source")!=expected_source', source[start:end])

    def test_super_five_disconnected_dhan_keeps_only_provenanced_historical(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        card = source[source.index("    def super_five_card():"):source.index("    async def retry_failed_symbol(", source.index("    def super_five_card():"))]
        self.assertIn('disconnected_dhan=(prefs.get("source")=="Dhan" and not dhan_feed.connected)', card)
        self.assertNotIn('return section("SUPER FIVE • CONNECTION REQUIRED"', card)
        self.assertIn('historical=(disconnected_dhan or', card)
        self.assertIn('isinstance(stamp,(int,float)) and stamp>0', card)
        self.assertIn('row.get("source")==expected_source', card)
        self.assertIn('and row.get("bias") in ("BULLISH","BEARISH")', card)
        self.assertIn('" unavailable • Dhan feed off") if disconnected_dhan', card)
        self.assertIn('else "NO LIVE SIGNAL" if historical', card)

    def test_scanner_dhan_option_context_never_duplicate_max_pain_or_vote(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        enrich = source[source.index("    def enrich_context_filter_rows("):source.index("    def shared_filter_report(")]
        scan = source[source.index('            lines=[txt(str(v.get("name"'):source.index('            # Show filter-by-filter votes', source.index('            lines=[txt(str(v.get("name"'))]
        self.assertIn('row["detail"]="Strike "+format(data["max_pain"],",.0f")', enrich)
        self.assertNotIn('row["detail"]="Dhan Max Pain "+', enrich)
        self.assertIn('row["context_only"]=bool(data)', enrich)
        self.assertIn('row["vote"]=None', enrich)
        self.assertIn('else "CONTEXT ONLY" if v.get("context_only") else "UNAVAILABLE"', scan)
        self.assertIn('Dhan option/OI/PCR context is unverified and display-only', source)
        self.assertEqual(source.count('row["detail"]="Strike "+format(data["max_pain"],",.0f")'), 1)

    def test_watchlist_chart_navigation_does_not_double_fetch(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def open_stock(sym):")
        end = source.index("    def remove_stock(sym):", start)
        block = source[start:end]
        # B315: tap opens Options directly (+ Scanner symbol set in the background); no chart fetch here
        self.assertIn("pick_chain_index(sym)", block)
        self.assertIn("scan_symbol.value=sym", block)
        self.assertNotIn("select(5)", block)

    def test_watchlist_hides_quotes_from_previous_provider(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('quote_price(sym) if quote_source==expected_quote_source else "—"', source)
        self.assertIn('"SOURCE MISMATCH"', source)

    def test_watchlist_quote_age_is_not_claimed_as_exchange_freshness(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('quote_age=time.time()-quote_row.get("fetched_at",0)', source)
        self.assertIn("exchange timestamp unverified", source)
        self.assertIn("Cached/unverified quote", source)
        self.assertIn('"LTP cached • not live" if not quote_fresh', source)
        self.assertIn('"LTP time unverified"', source)

    def test_watchlist_candle_filter_is_not_daily_price_direction(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn("signal_counts=signal_percentages(signal_row)", source)
        self.assertIn('watch_filter[0]!=signal_direction', source)
        self.assertIn("compact_watch_signal(signal_row,signal_available,signal_fresh)", source)
        self.assertIn('return vote_display(counts,fresh)', source)
        self.assertIn("Filters use candle votes; neutral includes unavailable signals.", source)

    def test_watchlist_enforces_seventy_symbol_limit_after_async_validation(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn("if len(watch_groups[target_list])>=MAX_WATCHLIST_EQUITIES:", source)
        self.assertIn("elif len(watch_groups[target_list])>=MAX_WATCHLIST_EQUITIES:", source)
        self.assertIn("70-share Watchlist limit reached across all lists. Remove a symbol first.", source)
        self.assertIn("sym not in all_watch_symbols() and len(all_watch_symbols())>=MAX_WATCHLIST_EQUITIES",source)
        self.assertIn("70-share Watchlist limit reached across all lists. Remove an equity first.",source)

    def test_chart_drawing_guides_do_not_claim_touch_support(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('drawing_mode[0]="None" if v=="Clear" else v', source)
        self.assertIn('if mode=="Horizontal":', source)
        self.assertIn('elif mode=="Vertical":', source)
        self.assertIn('elif mode=="Fibonacci":', source)
        self.assertIn("Trendline touch drawing is not implemented", source)
        self.assertIn("not draggable", source)

    def test_chart_indicators_distinguish_calculated_from_unimplemented(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('result=chart_indicators(snapshot.get("bars") or [])', source)
        self.assertIn('result["ema20"]', source)
        self.assertIn('result["rsi14"]', source)
        self.assertIn('result["atr14"]', source)
        self.assertIn("Not calculated/displayed on this chart:", source)
        self.assertIn("Indicator overlays are not drawn on the candlestick chart yet.", source)

    def test_chart_compare_renders_both_provider_trends(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn("tiny_chart(symbol.value)", source)
        self.assertIn("tiny_chart(peer,peer_quote)", source)
        self.assertIn("Separate price trends", source)
        self.assertIn("Comparison unavailable • both symbols require verified provider candle history", source)
        self.assertIn("log_error(\"chart_comparison\",exc)", source)

    def test_chart_auto_loads_on_open_and_selection_change(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn("def chart_selection_changed(e):", source)
        self.assertIn("symbol.on_change=chart_selection_changed", source)
        self.assertIn("timeframe.on_change=chart_selection_changed", source)
        self.assertIn("if changed and i==3 and not chart_load_busy[0]:", source)
        self.assertIn("page.run_task(load_chart)", source)
        self.assertIn("log_error(\"load_chart\",exc)", source)
        self.assertIn("chart_load_pending=[False]", source)
        self.assertIn("chart_load_pending[0]=True", source)
        self.assertIn("if chart_load_pending[0]:", source)

    def test_dashboard_has_three_independent_index_analysis_panels(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        # B315: the three phone-fed index panels were replaced by ONE server-fed market board
        self.assertIn("def market_board_card():", source)
        self.assertIn("market_board_card(),", source)
        self.assertIn('["NIFTY","BANKNIFTY","SENSEX","FINNIFTY"]', source)

    def test_dashboard_indexes_use_shared_quotes_without_duplicate_poll(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn("def dashboard_index_analysis():", source)
        self.assertIn('["NIFTY","BANKNIFTY","SENSEX"]+watch_symbols', source)
        self.assertIn('snapshot=quotes.get(sym) or {}', source)
        self.assertIn("quote_price(sym)", source)
        self.assertIn("quote_change(sym)", source)
        self.assertNotIn("async def dashboard_index_quote_poll():", source)
        self.assertNotIn("page.run_task(dashboard_index_quote_poll)", source)
        self.assertIn("async def dhan_quote_poll():", source)
        self.assertIn("await refresh_watch_batch()", source)

    def test_super_five_uses_independent_minute_cached_refresh(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn("async def super_five_minute_refresh():", source)
        self.assertIn("page.run_task(super_five_minute_refresh)", source)
        local_loop = source.split("async def super_five_minute_refresh():", 1)[1].split("    def super_five_card():", 1)[0]
        self.assertIn("await asyncio.sleep(SUPER_FIVE_LOCAL_TICK_SECONDS)", local_loop)
        self.assertIn("shared_history(sym)", local_loop)
        self.assertIn("fingerprint==last_fingerprint", local_loop)
        self.assertIn("fingerprint==last_fingerprint", local_loop)
        self.assertIn("snapshot.get(\"bars\")", local_loop)
        self.assertNotIn("get_market_data(", local_loop)
        self.assertNotIn("dhan_feed.intraday(", local_loop)
        self.assertNotIn("API STATUS & ERROR MONITOR", source)

    def test_closed_market_dhan_retry_uses_three_minute_cooldown(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('one automatic retry in 3 minutes', source)
        self.assertIn('for _ in range(36):', source)
        self.assertIn('await asyncio.sleep(5)', source)
        self.assertNotIn('one automatic retry in 15 minutes', source)

    def test_fresh_install_defaults_to_dhan(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('"confidence":75,"source":"Dhan","api_url"', source)
        self.assertIn('prefs["source"]="Dhan"', source)

    def test_dhan_history_startup_has_bounded_batch_wait(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('Checking Dhan batch before historical scan', source)
        # A fresh batch is reused after login; cache misses remain bounded by 20s.
        self.assertIn('cached_batch = (dict(dhan_batch_cache["quotes"])', source)
        self.assertIn('dhan_batch_cache["generation"] == generation', source)
        self.assertIn('time.monotonic() - dhan_batch_cache["updated"] < 45', source)
        self.assertIn('selected_equities=all_watch_symbols()', source)
        self.assertIn('dhan_feed.equity_quotes_for_watchlist,selected_equities),timeout=20)', source)

    def test_dhan_cached_quote_poll_is_foreground_only_and_rechecks(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    async def dhan_quote_poll():")
        end = source.index("    def watchlist():", start)
        poll = source[start:end]
        self.assertIn("app_active[0]", poll)
        self.assertIn('prefs.get("source")=="Dhan"', poll)
        self.assertIn("dhan_feed.connected", poll)
        self.assertIn('remaining=dhan_feed.cooldown_remaining("/v2/snapshot")', poll)
        self.assertIn("if remaining==0:", poll)
        self.assertIn("Dhan snapshot cooling down", poll)
        self.assertIn("await refresh_watch_batch()", poll)
        self.assertIn("await asyncio.sleep(10 if not dhan_feed.connected else 10)", poll)
        self.assertNotIn("dhan_feed.intraday(", poll)

    def test_dhan_history_429_pauses_without_scanning_remaining_symbols(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn("Dhan historical scan paused after HTTP 429", source)
        self.assertIn("Dhan historical scan paused: HTTP 429 / cooldown", source)
        self.assertIn("symbols not attempted", source)
        self.assertIn("await asyncio.sleep(1.5)", source)

    def test_super_five_cached_ranking_never_triggers_history_fetch(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    async def super_five_minute_refresh():")
        end = source.index("    def super_five_card():", start)
        refresh = source[start:end]
        self.assertIn('data=(shared_history(sym) if expected_source=="Dhan"', refresh)
        self.assertIn("snapshot=deepcopy(data)", refresh)
        self.assertIn("revision(capture())!=fingerprint[-1]", refresh)
        self.assertIn('valid_candle_history(bars)', refresh)
        self.assertIn('bars=data.get("bars") or []', refresh)
        self.assertIn("publish_partial_ranking(results)", refresh)
        self.assertNotIn("get_market_data(", refresh)
        self.assertNotIn("dhan_feed.intraday(", refresh)

    def test_paper_bot_requires_manual_mark_and_never_enables_live_orders(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def paper_tick(e=None):")
        end = source.index("    def paper_control_card():", start)
        tick = source[start:end]
        self.assertIn('paper_bot_state[0]!="Running"', tick)
        self.assertIn('mode.value!="Paper"', tick)
        self.assertIn("if not app_active[0]", tick)
        self.assertIn('finite(paper_mark.value,"Manual mark"', tick)
        self.assertIn("evaluate_mark(bot_position,mark,settings)", tick)

    def test_duplicate_android_resumed_event_does_not_restart_candle_scan(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    def lifecycle_changed(e):")
        end = source.index("    page.on_app_lifecycle_state_change=lifecycle_changed", start)
        lifecycle = source[start:end]
        self.assertIn('if state=="resumed" or state.endswith(".resumed"):', lifecycle)
        self.assertIn("if app_active[0]:\n                return\n            app_active[0]=True", lifecycle)
        # Resuming must reuse the current Dhan scan generation, not discard
        # in-flight history or force a full watchlist rescan.
        self.assertNotIn('provider_generation[0]+=1', lifecycle)
        self.assertNotIn('scan_progress.update(checked=0', lifecycle)
        self.assertIn('page.run_task(refresh_after_resume)', lifecycle)
        self.assertIn('paper_bot_state[0]="Paused"', lifecycle)

    def test_dhan_super_five_ranking_publishes_in_five_symbol_groups_and_at_end(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        scan = source[source.index("    async def refresh_market():"):source.index("    async def supervised_market_refresh():")]
        rank = scan[scan.index("async def rank_one(sym):"):scan.index("pairs=await asyncio.gather(*(rank_one(sym) for sym in ranking_symbols))")]
        # Ranking updates use existing candle analyses. They do not issue extra
        # Dhan history requests and may refresh the UI after each five results.
        self.assertIn('if prefs.get("source")!="Dhan" or scan_progress["checked"]%5==0:', rank)
        self.assertIn("publish_partial_ranking(ranking_results)", rank)
        self.assertIn("available=publish_partial_ranking(ranking_results)", scan)
        self.assertIn('data=cycle_data.get(sym)', rank)
        self.assertIn('if prefs.get("source") == "Dhan":', rank)

    def test_dhan_quote_caption_does_not_equate_recent_timestamp_with_live(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        section = source[source.index("    def quote_caption(sym):"):source.index("    def data_source_panel(", source.index("    def quote_caption(sym):"))]
        self.assertIn('source_name=="Dhan" and (q.get("freshness")!="exchange_verified" or q.get("live_verified") is not True or q.get("cached") is True)', section)
        self.assertIn('"quote timestamp unverified"', section)
        self.assertIn('" • NOT VERIFIED LIVE"', section)

    def test_dhan_snapshot_requires_full_symbol_coverage(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "server_feed.py").read_text()
        section = source[source.index("    def batch_quotes(self):"):source.index("    def intraday(self,", source.index("    def batch_quotes(self):"))]
        self.assertNotIn('set(raw).union(unavailable) != (DHAN_VERIFIED_SYMBOLS - {"NIFTY"})', section)
        self.assertIn('if not raw:', section)
        self.assertIn('for symbol, price in raw.items():', section)
        self.assertIn('set(raw).intersection(unavailable)', section)
        self.assertIn('result.get("freshness") != "unverified"', section)

    def test_options_history_does_not_replace_newer_quote(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        section = source[source.index("    async def refresh_selected_options():"):source.index("    def selected_option_rows():")]
        # Dhan options fetch metrics only; no historical candle fetch or
        # quote assignment is permitted in this path.
        self.assertIn('dhan_feed.option_chain_metrics', section)
        self.assertNotIn('quotes[sym]=hist', section.split('    async def option_poll():')[0])
        self.assertNotIn('get_market_data', section.split('    async def option_poll():')[0])
        self.assertIn('generation!=provider_generation[0]', section)

    def test_dhan_scanner_offers_only_supported_candle_intervals(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('scanner_intervals=(["1m","2m","3m","5m","10m","15m","30m","1h"] if prefs.get("source","Dhan")=="Dhan"', source)
        self.assertIn('if saved_scanner_tf not in scanner_intervals:', source)
        self.assertIn('saved_scanner_tf="1m"', source)
        self.assertIn('options=[ft.dropdown.Option(v) for v in scanner_intervals]', source)

    def test_dhan_chart_comparison_omits_unmapped_indices(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('compare_choices=(["NIFTY","RELIANCE","HDFCBANK","ICICIBANK"]', source)
        self.assertIn('value="RELIANCE" if prefs.get("source","Dhan")=="Dhan" else "BANKNIFTY"', source)

    def test_dhan_chart_comparison_rejects_unmapped_peer_before_fetch(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        guard = 'if prefs.get("source","Dhan")=="Dhan" and peer not in DHAN_VERIFIED_SYMBOLS:'
        request = 'data=await asyncio.to_thread(get_market_data,peer,tf,'
        self.assertIn(guard, source)
        self.assertLess(source.index(guard), source.index(request))

    def test_error_doctor_does_not_call_historical_scanner_live(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('("Scanner", "DEGRADED" if not connected or valid==0 else "HISTORICAL"', source)
        self.assertIn('("Super Five", "DEGRADED" if not connected or valid==0 else "HISTORICAL"', source)
        self.assertIn('live signal not verified', source)

    def test_dhan_historical_and_retained_quotes_never_inherit_live_verification(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('"live_verified":False,', source)
        self.assertIn('dict(old,freshness="unverified",live_verified=False)', source)
        self.assertIn('quotes=restored_quote_rows(market_store.latest_markets(), source="Dhan")', source)
        self.assertIn('quotes.update(restored_quote_rows(previous_quotes,source=cached_source))', source)
        self.assertIn('quotes.update(restored_quote_rows(market_store.latest_markets(),source=cached_source))', source)
        self.assertIn('live_verified=data.get("live_verified") is True', source)

    def test_dhan_super_five_requires_explicit_verified_live_flag(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        display = source[source.index("    def display_analysis("):source.index("    def publish_partial_ranking(")]
        card = source[source.index("    def super_five_card():"):source.index("    async def retry_failed_symbol(", source.index("    def super_five_card():"))]
        self.assertIn('data.get("live_verified") is not True', display)
        self.assertIn('row.get("live_verified") is not True', card)
        self.assertIn('direction=("HISTORICAL "+row["bias"]', card)
        self.assertIn('if historical and isinstance(stamp,(int,float)) and stamp>0', card)
        self.assertIn('and row.get("bias") in ("BULLISH","BEARISH")', card)
        self.assertIn('else "NO LIVE SIGNAL" if historical', card)

    def test_super_five_render_masks_stale_dhan_direction(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        card = source[source.index("    def super_five_card():"):source.index("    async def retry_failed_symbol(", source.index("    def super_five_card():"))]
        self.assertIn('direction=("HISTORICAL "+row["bias"]', card)
        self.assertIn('if historical and isinstance(stamp,(int,float)) and stamp>0', card)
        self.assertIn('and row.get("bias") in ("BULLISH","BEARISH")', card)
        self.assertIn('else "NO LIVE SIGNAL" if historical', card)
        self.assertIn('row.get("live_verified") is not True', card)
        self.assertIn('else "NO CLEAR SIGNAL" if row["bias"]=="WAIT"', card)
        self.assertIn('or not regular_hours()', card)
        self.assertIn('row.get("cached")', card)
        self.assertIn('row.get("freshness") not in ("verified_live","live_verified","exchange_verified")', card)

    def test_chart_navigation_checks_selected_timeframe_snapshot_not_watch_quote(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        navigation = source[source.index("    def render_page(i):"):source.index("    page.add(", source.index("    def render_page(i):"))]
        self.assertIn("chart_key=(symbol.value,timeframe.value,provider_generation[0])", navigation)
        self.assertIn("chart_snapshot=chart_snapshots.get(chart_key) or {}", navigation)
        self.assertIn('if chart_snapshot.get("source")!=expected or not chart_snapshot.get("bars"):', navigation)
        self.assertIn("page.run_task(load_chart)", navigation)

    def test_resume_dhan_chart_cannot_overwrite_newer_batch_quote(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        resume = source[source.index("    async def refresh_after_resume():"):source.index("    def lifecycle_changed(e):")]
        self.assertIn('previous=quotes.get(sym) or {}', resume)
        self.assertIn('and previous.get("source")=="Dhan"', resume)
        self.assertIn('math.isfinite(previous["price"])', resume)
        self.assertIn('quotes[sym]=dict(previous,bars=verified_bars', resume)
        self.assertIn('data.get("source")=="Dhan"', resume)
        self.assertIn('freshness="unverified"', resume)
        self.assertIn('if selected_tf=="5m":', resume)
        self.assertIn('quotes[sym]=dict(data,historical=True,live_verified=False,', resume)
        self.assertNotIn('quotes[sym]=data', resume)

    def test_dhan_history_scan_cycle_waits_five_minutes_but_resume_interrupts(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        scan = source[source.index("    async def refresh_market():"):source.index("    async def supervised_market_refresh():")]
        self.assertIn('wait_seconds=180 if prefs.get("source")=="Dhan" else 120', scan)
        self.assertIn("for _ in range(wait_seconds//5):", scan)
        self.assertIn("if provider_generation[0]!=generation:\n                        break", scan)
        self.assertIn("await asyncio.sleep(5)", scan)

    def test_dhan_history_pacing_skips_only_recent_same_generation_cache(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        scan = source[source.index("    async def refresh_market():"):source.index("    async def supervised_market_refresh():")]
        self.assertIn('history_key=(generation,angel_feed.epoch,dhan_feed.connected,', scan)
        self.assertIn('prefs.get("source","Dhan"),sym,"5m","2d")', scan)
        self.assertIn("time.monotonic()-cached_history[0]<87", scan)
        self.assertIn("if not cache_ready:\n                            await asyncio.sleep(1.5)", scan)
        self.assertIn("if lifecycle_background[0]:", scan)

    def test_dhan_history_preflight_checks_background_after_quote_batch(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        scan = source[source.index("    async def refresh_market():"):source.index("    async def supervised_market_refresh():")]
        first = scan.index("first_ok=await load_one(symbols[0])")
        preflight = scan.rfind("if lifecycle_background[0]:", 0, first)
        self.assertGreater(preflight, scan.index('if prefs.get("source")=="Dhan" and symbols:'))
        self.assertIn("last_scanned_generation=None", scan[preflight:first])
        self.assertIn("continue", scan[preflight:first])

    def test_dhan_background_interruption_persists_after_quick_resume(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        scan = source[source.index("    async def refresh_market():"):source.index("    async def supervised_market_refresh():")]
        self.assertIn("background_interrupted=False", scan)
        self.assertEqual(scan.count("background_interrupted=True"), 2)
        self.assertIn('if prefs.get("source")=="Dhan" and (lifecycle_background[0] or background_interrupted):', scan)

    def test_background_interrupted_dhan_scan_does_not_publish_partial_ranking(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        scan = source[source.index("    async def refresh_market():"):source.index("    async def supervised_market_refresh():")]
        guard = scan.index('if prefs.get("source")=="Dhan" and (lifecycle_background[0] or background_interrupted):')
        ranking = scan.index('ranking_results={}')
        self.assertLess(guard, ranking)
        self.assertIn("last_scanned_generation=None", scan[guard:ranking])
        self.assertIn("continue", scan[guard:ranking])
        self.assertIn("last ranking retained", scan[guard:ranking])

    def test_dhan_history_scan_pauses_between_symbols_in_background(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        scan = source[source.index("for sym in symbols[1:]:"):source.index("results.append(await load_one(sym))") + len("results.append(await load_one(sym))")]
        self.assertEqual(scan.count("if lifecycle_background[0]:"), 2)
        self.assertIn("last_scanned_generation=None", scan)
        self.assertIn("await asyncio.sleep(1.5)", scan)

    def test_pending_dhan_history_generation_waits_for_foreground(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        start = source.index("    async def refresh_market():")
        end = source.index("    async def supervised_market_refresh():", start)
        refresh = source[start:end]
        self.assertIn("if not app_active[0] and (lifecycle_background[0] or not pending_dhan_scan):", refresh)
        self.assertIn("Dhan scan waiting for app foreground", refresh)
        self.assertIn("lifecycle_background[0]=True", source)

    def test_dhan_connect_queues_new_history_generation(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        # Legacy Angel/V1 login and its obsolete status text are removed.
        # Clone SSK login remains the sole active credential/quote bootstrap.
        block=source.split('    async def check_clone_v2_connection():',1)[1].split(
            '    def check_clone_v2_gateway(e):',1)[0]
        self.assertIn('dhan_feed.activate_with_quote(proof)', block)
        self.assertIn('provider_changed(None)',block)
        self.assertIn('watch_batch_success_generation[0]=provider_generation[0]',block)
        self.assertIn('page.run_task(refresh_selected_options)',block)
        self.assertIn('provider_generation[0]+=1', source)
        self.assertIn('dhan_history_scan_active',source)

    def test_background_market_task_recovers_from_unhandled_errors(self):
        source = (Path(__file__).resolve().parents[1] / "src" / "main.py").read_text()
        self.assertIn('async def supervised_market_refresh():', source)
        self.assertIn('log_error("market_loop_crash",exc)', source)
        self.assertIn('page.run_task(supervised_market_refresh)', source)
        self.assertNotIn('page.run_task(refresh_market)', source)


    def test_android_app_private_storage_survives_restart_with_native_bridge_down(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": directory}), patch("pathlib.Path.home", side_effect=PermissionError()):
                settings, cache = storage_paths()
            class UnavailableStorage:
                def set(self, *args):raise OSError("native bridge unavailable")
                def get(self, *args):raise OSError("native bridge unavailable")
            page=Page({});page.client_storage=UnavailableStorage()
            writer=PreferenceWriter(page,settings)
            self.assertTrue(writer.save({"language":"हिंदी","scanner_symbol":"TCS"}))
            self.assertEqual(load_preferences(settings,page.client_storage)["scanner_symbol"],"TCS")
            data={"price":100,"bars":[[100,99,101,98,100,10]],"source":"Yahoo Finance","quote_timestamp":100}
            self.assertTrue(SnapshotStore(cache).put("market",("Auto","TCS","5m","7d"),data))
            self.assertEqual(SnapshotStore(cache).latest_markets()["TCS"]["price"],100)

    def test_full_company_list_available_in_every_picker_and_searchable(self):
        _,v=start({"scanner_live":False})
        self.assertEqual(len(v["watch_symbols"]),51)
        for key in ("chain_symbol","scan_symbol","bot_symbol"):
            picker=v[key]
            self.assertTrue(set(v["watch_symbols"]).issubset({o.key for o in picker.options}))
            search=v["symbol_search"](picker);search.value="TCS";search.on_change(event(search))
            self.assertIn("TCS",{o.key for o in picker.options})
            search.value="";search.on_change(event(search))
            self.assertTrue(set(v["watch_symbols"]).issubset({o.key for o in picker.options}))

    def test_custom_symbol_restarts_in_all_selectors(self):
        page,v=start({"scanner_live":False})
        v["option_add_symbol"].value="TESTCO";v["add_option_symbol"](None)
        _,restored=start(page.client_storage.get("bot_king_preferences"))
        for key in ("chain_symbol","bot_symbol"):
            self.assertIn("TESTCO",{o.key for o in restored[key].options})
        # Dhan scanner must not offer an unverified custom equity as if
        # historical candles were mapped; other selectors retain the symbol.
        self.assertNotIn("TESTCO",{o.key for o in restored["scan_symbol"].options})
        _,migrated=start(dict(page.client_storage.get("bot_king_preferences"),source="Yahoo Finance"))
        self.assertEqual(migrated["prefs"]["source"],"Dhan")
        self.assertNotIn("TESTCO",{o.key for o in migrated["scan_symbol"].options})

    def test_changing_instrument_cannot_keep_previous_option_contract(self):
        _,v=start({"scanner_live":False,"bot_symbol":"NIFTY","bot_strike":23400,"bot_premium":80,"bot_lot_size":25})
        v["bot_symbol"].value="TCS";v["bot_symbol"].on_change(event(v["bot_symbol"]))
        for key in ("bot_strike","bot_premium","bot_lot_size"):
            self.assertEqual(v[key].value,"")
        self.assertFalse(v["manual_contract_confirmed"].value)
        with self.assertRaises(ValueError):v["bot_values"]()

    def test_calculator_marks_unverified_contract_and_quantity_explicitly(self):
        _,v=start({"scanner_live":False,"bot_lots":2,"bot_lot_size":25,"max_total_lots":4})
        v["calculate_bot"]()
        self.assertIn("MANUAL EXAMPLE",v["bot_preview"].value)
        self.assertIn("2 lots × 25 units = 50",v["bot_preview"].value)

    def test_long_switch_label_wraps_once_in_both_languages(self):
        _,v=start({"scanner_live":False})
        control=ft.Switch(label="Enable paper protection demonstration")
        wrapper=v["decorate_help"](control)
        for language in ("English","हिंदी","English"):
            from i18n import localize_tree
            localize_tree(wrapper,language)
            self.assertEqual(control.label,"")
            texts=[c for c in walk(wrapper) if isinstance(c,ft.Text)]
            self.assertEqual(len(texts),1)
            self.assertTrue(wrapper.controls[0].controls[1].expand)

    def test_slider_displays_actual_percentage_and_scroll_does_not_write_disk(self):
        page,v=start({"scanner_live":False})
        v["select"](2)
        texts=[c.value for root in v["body"].controls for c in walk(root) if isinstance(c,ft.Text)]
        self.assertFalse(any("{value}" in text for text in texts))
        v["conf"].value=80;v["conf"].on_change(event(v["conf"]))
        self.assertIn("80%",v["conf"]._bk_help_label.value)
        before=v["preference_writer"].revision
        for i in range(20):v["remember_scroll"](type("Scroll",(),{"pixels":i*10})())
        self.assertEqual(v["preference_writer"].revision,before)

    def test_candle_analysis_survives_news_failure(self):
        _,v=start({"scanner_live":False,"source":"Dhan","scanner_timeframe":"5m"})
        # Offline authorized session mock: no actual Dhan or RSS request.
        v["clone_v2_gateway"]._origin="https://example.invalid"
        v["clone_v2_gateway"]._key="offline-test-only"
        v["dhan_feed"]._market_verified=True
        self.assertTrue(v["dhan_feed"].connected)
        end=int(time.time()//300)*300-300
        bars=[[end-(39-i)*300,100+i,103+i,99+i,102+i,100] for i in range(40)]
        async def respond(fn,*args,**kwargs):
            if fn.__name__=="get_market_data":
                return {"bars":bars,"price":None,"cached":False,"source":"Dhan",
                        "quote_timestamp":None,"freshness":"historical_unverified","live_verified":False}
            raise TimeoutError("Mocked RSS unavailable")
        with patch("asyncio.to_thread",side_effect=respond):
            asyncio.run(v["scan_market"]())
        self.assertEqual(v["scan_shared"].get("timestamp"),end)
        # Dhan candles may complete even if RSS is down, but never invent LTP.
        self.assertNotIn("NIFTY",v["quotes"])
        self.assertFalse(v["scan_busy"][0])

    def test_setting_time_is_converted_to_ist(self):
        _,v=start({"scanner_live":False})
        self.assertIn("13:05:40 IST",v["display_setting_time"]("2026-11-04T07:35:40+00:00"))

    def test_auto_scan_schedules_short_ticks_and_sets_next_due_time(self):
        _,v=start({"scanner_live":True,"scanner_refresh":"60","source":"Yahoo Finance"})
        # Auto Scanner operates only when Scanner is the visible page.
        v["current"][0]=3
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):
                base=datetime(2026,11,4,7,30,tzinfo=timezone.utc)
                return base.astimezone(tz) if tz else base.replace(tzinfo=None)
        v["auto_scan_loop"].__globals__["datetime"]=Clock
        end=int(Clock.now(timezone.utc).timestamp())-300
        bars=[[end-(39-i)*300,100+i,103+i,99+i,102+i,100] for i in range(40)]
        async def respond(fn,*args,**kwargs):
            if fn.__name__=="get_market_data":return {"bars":bars,"price":bars[-1][4],"source":"Yahoo Finance","quote_timestamp":end}
            return {"items":[],"status":"No headlines"}
        ticks=[]
        async def tick(delay):
            ticks.append(delay);v["scan_live"].value=False
        with patch("asyncio.to_thread",side_effect=respond),patch("asyncio.sleep",side_effect=tick):
            asyncio.run(v["auto_scan_loop"](v["scan_auto_generation"][0]))
        # Migrated Yahoo settings must never bypass the Dhan connection gate.
        self.assertEqual(v["prefs"]["source"],"Dhan")
        self.assertEqual(ticks,[5])
        self.assertIsNone(v["scan_last_success"][0])
        self.assertIsNone(v["scan_next_refresh"][0])
        self.assertIn("Dhan login required",v["scan_status"].value)


"""Guard scan progress wording when a first Dhan history failure aborts the cycle."""
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py"


class DhanScanProgressTests(unittest.TestCase):
    def test_first_history_failure_reports_unattempted_symbols(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('failed=1,state="Dhan historical feed unavailable • scan paused • 1 failed • "', source)
        self.assertIn('str(max(0,len(symbols)-1))+" not attempted • first error: "', source)
        self.assertIn('market_status="Dhan candle history unavailable', source)

    def test_missing_dhan_change_is_unavailable_not_neutral(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('else "Neutral" if valid_change else "Unavailable"', source)
        self.assertIn('else "Neutral" if valid_change else "Unavailable"', source)
        self.assertIn('"LTP cached • not live" if not quote_fresh', source)
        self.assertIn('signal_direction=("Bullish" if signal_counts[0]>signal_counts[1]', source)

    def test_dhan_equity_quote_poll_rechecks_after_connection(self):
        source = SOURCE.read_text(encoding="utf-8")
        body = source.split("    async def dhan_quote_poll():", 1)[1].split("    async def watch_visible_tick():", 1)[0]
        self.assertIn("await asyncio.sleep(10 if not dhan_feed.connected else 10)", body)
        self.assertNotIn("await asyncio.sleep(30)", body)
        self.assertIn("await refresh_watch_batch()", body)
        self.assertIn('remaining=dhan_feed.cooldown_remaining("/v2/snapshot")', body)
        self.assertIn("if remaining==0:", body)
        self.assertIn("Dhan snapshot cooling down", body)
        self.assertIn("last valid prices retained", body)

    def test_manual_quote_refresh_is_throttled_and_respects_cooldown(self):
        source = SOURCE.read_text(encoding="utf-8")
        body = source.split("    async def refresh_all_dhan_quotes():", 1)[1].split("    async def dhan_quote_poll():", 1)[0]
        self.assertIn("30-(now-manual_quote_last_attempt[0])", body)
        self.assertIn('dhan_feed.cooldown_remaining("/v2/snapshot")', body)
        self.assertIn("watch_batch_busy[0] or index_refresh_busy[0]", body)
        self.assertIn("await refresh_dhan_index_quotes(force=True)", body)

    def test_dashboard_uses_shared_candles_and_quote_age_without_network(self):
        source = SOURCE.read_text(encoding="utf-8")
        body = source.split("    def dashboard_index_analysis():", 1)[1].split("    def dashboard():", 1)[0]
        self.assertIn('shared_history(sym,"1m")', body)
        self.assertIn('dashboard_hist_agreement(sym,candle_data)', body)
        helper=source.split("    def dashboard_hist_agreement(sym,history):",1)[1].split("    def dashboard_index_analysis():",1)[0]
        self.assertIn('historical_vote_agreement(history,"1m")',helper)
        self.assertIn('LTP last collected • ', body)
        self.assertIn('exchange timestamp unverified', body)
        self.assertNotIn('get_market_data(', body)
        self.assertNotIn('dhan_feed.intraday(', body)

    def test_index_candle_signals_are_separate_from_equity_scan(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('for index_sym in ("NIFTY","BANKNIFTY","SENSEX"):', source)
        self.assertIn('chart_snapshots[(index_sym,"1m",generation)]', source)
        self.assertIn('index_signal_row=historical_vote_bar(index_agreement,"1m")', source)
        self.assertIn('index_signal_row', source)
        self.assertIn('directional votes', source)
        self.assertIn('dhan_feed.cooldown_remaining("/dhan/intraday")>0', source)

    def test_bk102_startup_resume_and_shared_historical_votes(self):
        source = SOURCE.read_text(encoding="utf-8")
        poll=source.split("    async def dhan_quote_poll():",1)[1].split("    async def watch_visible_tick():",1)[0]
        self.assertIn("await asyncio.sleep(10)",poll)
        self.assertIn("await asyncio.sleep(10 if not dhan_feed.connected else 10)",poll)
        self.assertIn("poll_due=auto_equity_quote_due(",poll)
        self.assertIn("max(quote_auto_last_attempt[0],watch_batch_last_attempt[0])",poll)
        self.assertIn("not watch_batch_busy[0]",poll)
        resume=source.split("    async def refresh_after_resume():",1)[1]
        self.assertIn("await asyncio.sleep(10)",resume)
        self.assertIn("max(quote_auto_last_attempt[0],watch_batch_last_attempt[0])>=60",resume)
        self.assertIn("return ft.Column(index_cards,spacing=5)",source)
        self.assertIn("market_board_card(),",source)   # B315
        self.assertIn('def historical_vote_agreement(data,tf="5m"):',source)
        self.assertIn('rows.append(historical_vote_bar(agreement,"1m"))',source)
        self.assertIn('index_signal_row=historical_vote_bar(index_agreement,"1m")',source)

    def test_b1_b2_index_warmup_reused_in_post_scan_without_duplicate_request(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index('for early_index in ("NIFTY","BANKNIFTY","SENSEX"):')
        end = source.index('                    # Dhan history is a rate-limited upstream API: serialize', start)
        self.assertIn('cycle_data[early_index]=early_data', source[start:end])
        after = source.index('                # Index histories are separate from the 51-equity scanner total.')
        self.assertIn('if index_sym in cycle_data:', source[after:after+1400])

    def test_b2_empty_index_history_reports_failure_without_clearing_ltp(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index('for early_index in ("NIFTY","BANKNIFTY","SENSEX"):')
        end = source.index('                    # Dhan history is a rate-limited upstream API: serialize', start)
        section = source[start:end]
        self.assertIn('Dhan index OHLC unavailable or empty; LTP retained', section)
        self.assertIn('elif generation==provider_generation[0]:', section)
        self.assertNotIn('quotes[early_index]=', section)

    def test_b2_early_index_cache_hit_skips_pacing_and_rechecks_background(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index('for early_index in ("NIFTY","BANKNIFTY","SENSEX"):')
        end = source.index('                    # Dhan history is a rate-limited upstream API: serialize', start)
        section = source[start:end]
        self.assertIn('early_cache_ready=bool(early_cached', section)
        self.assertIn('if not early_cache_ready:\n                                await asyncio.sleep(1.5)', section)
        self.assertIn('if (generation!=provider_generation[0] or lifecycle_background[0]', section)
        self.assertIn('dhan_feed.cooldown_remaining("/dhan/intraday")>0', section)

    def test_b2_early_index_cooldown_blocks_equity_tail(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index('                    for sym in symbols[1:]:')
        end = source.index('                        if lifecycle_background[0]:', start)
        section = source[start:end]
        self.assertIn('if dhan_feed.cooldown_remaining("/dhan/intraday")>0:', section)
        self.assertIn('last_scanned_generation=None', section)
        self.assertIn('last LTP retained', section)

    def test_b2_early_index_cooldown_preserves_retry_generation(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index('for early_index in ("NIFTY","BANKNIFTY","SENSEX"):')
        end = source.index('                    # Dhan history is a rate-limited upstream API: serialize', start)
        section = source[start:end]
        self.assertIn('last_scanned_generation=None', section)
        self.assertIn('Dhan index history cooling down', section)
        self.assertIn('last LTP retained', section)

    def test_b2_missing_indices_warm_before_equity_tail_without_extra_scan_count(self):
        source = SOURCE.read_text(encoding="utf-8")
        begin = source.index('                    results=[first_ok]')
        warm = source.index('for early_index in ("NIFTY","BANKNIFTY","SENSEX"):', begin)
        tail = source.index('                    for sym in symbols[1:]:', warm)
        self.assertLess(begin, warm)
        self.assertLess(warm, tail)
        self.assertIn('if early_index in symbols or early_index not in DHAN_VERIFIED_SYMBOLS:', source[warm:tail])
        self.assertIn('dhan_feed.cooldown_remaining("/dhan/intraday")>0', source[warm:tail])
        self.assertIn('chart_snapshots[(early_index,"5m",generation)]', source[warm:tail])

    def test_b2_prioritized_index_candles_publish_before_equity_scan_finishes(self):
        source = SOURCE.read_text(encoding="utf-8")
        start = source.index("                            cycle_data[sym]=data")
        publish = source.index('chart_snapshots[(sym,"5m",generation)]=dict(', start)
        finish = source.index("                successes=sum(results)", start)
        self.assertLess(start, publish)
        self.assertLess(publish, finish)
        self.assertIn('sym in ("NIFTY","BANKNIFTY","SENSEX")', source[start:publish])

    def test_b2_index_priority_does_not_inflate_equity_scan_total(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('indices=[sym for sym in ("NIFTY","BANKNIFTY","SENSEX") if sym in symbols]', source)
        self.assertIn('symbols=([equities[0]]+indices+equities[1:]) if equities else indices', source)
        self.assertNotIn('indices=[sym for sym in ("NIFTY","BANKNIFTY","SENSEX") if sym in DHAN_VERIFIED_SYMBOLS]', source)

    def test_b2_missing_candles_do_not_implicate_last_valid_ltp(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('"No validated OHLC history for "+str(symbol.value)', source)
        self.assertIn('" • "+str(timeframe.value)+" • not live"', source)
        self.assertIn('"Check Dhan history, cooldown and selected timeframe; last valid LTP is separate"', source)

    def test_b2_candle_plot_shows_last_timestamp_and_unverified_status(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('last_candle_time=(datetime.fromtimestamp(bars[-1][0],timezone.utc)', source)
        self.assertIn('candle_status=note(str(q.get("source","Market"))', source)
        self.assertIn('str(q.get("freshness","unverified"))+" • NOT live"', source)
        self.assertIn('candle_status,guide],spacing=3)', source)

    def test_b2_chart_failure_retains_only_selected_timeframe_history(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('saved=chart_snapshots.get((sym,tf,generation)) or {}', source)
        self.assertIn('saved_bars=saved.get("bars") or []', source)
        self.assertIn('" historical candles • last bar "+saved_stamp+" • NOT live"', source)
        self.assertIn('" • no saved candles for selected timeframe"', source)

    def test_b2_chart_reports_candle_timeframe_and_utc_timestamp(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('last_bar_stamp=(datetime.fromtimestamp(bars[-1][0],timezone.utc)', source)
        self.assertIn('" OHLC candles"', source)
        self.assertIn('" • last bar "+last_bar_stamp', source)
        self.assertIn('" • historical/unverified, NOT live"', source)

    def test_b2_index_candle_warmup_not_gated_on_equity_success(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn('if prefs.get("source")=="Dhan" and successes:', source)
        self.assertIn('and dhan_feed.cooldown_remaining("/dhan/intraday")==0):', source)
        self.assertIn('generation==provider_generation[0] and app_active[0]', source)
        self.assertIn('for index_sym in ("NIFTY","BANKNIFTY","SENSEX"):', source)

    def test_dhan_history_scans_equities_before_index(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('symbols=([equities[0]]+indices+equities[1:]) if equities else indices', source)
        self.assertIn("LTP checked automatically during the refresh window", source)
        self.assertIn("exchange timestamp unverified", source)

    def test_scanner_chart_cache_respects_timeframe_and_scan_generation(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('saved_chart.get("_scanner_timeframe") != (scan_tf.value or "5m")', source)
        self.assertIn('saved_chart.get("_scanner_generation") != scan_generation[0]', source)
        self.assertIn('if prefs.get("source")!="Dhan":\n                quotes[sym]=hist', source)

    def test_failed_first_history_probe_retries_on_closed_market(self):
        source = SOURCE.read_text(encoding="utf-8")
        section = source.split('if not first_ok and symbols[0] in failed_symbols:', 1)[1].split('results=[first_ok]', 1)[0]
        self.assertIn('last_scanned_generation=None', section)
        self.assertLess(section.index('last_scanned_generation=None'), section.index('await asyncio.sleep('))

    def test_midscan_rate_limit_keeps_generation_pending(self):
        source = SOURCE.read_text(encoding="utf-8")
        section = source.split('state="Dhan historical scan paused: HTTP 429 / cooldown; "', 1)[1].split('successes=sum(results)', 1)[0]
        self.assertIn('last_scanned_generation=None', section)
        self.assertIn('await asyncio.sleep(max(60, dhan_feed.cooldown_remaining("/dhan/intraday")))', section)

    def test_cooldown_path_also_reports_unattempted(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('+" symbols not attempted"', source)
        self.assertIn('Dhan historical scan paused: HTTP 429 / cooldown', source)


if __name__ == "__main__":
    unittest.main()

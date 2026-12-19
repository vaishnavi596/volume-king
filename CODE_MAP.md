# BOT KING code map (auto-generated; one line per function: name:line - what it says - who calls it)

## backend/__init__.py (1 lines) 

## backend/app_prefs.py (97 lines) B550 (owner 12 Dec): the phone's own settings (language, paper capital/risk, watchlist edits, switches) kept on the
- def _ok_key:16 <- app_prefs.py:_value, app_prefs.py:clean
- def _scalar:24 <- app_prefs.py:_value
- def _value:32 <- app_prefs.py:clean
- def clean:57 <- app_prefs.py:read, app_prefs.py:save, app_status.py:record, arm_watch.py:status
- def load:72 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def save:81 <- clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app, filter_lab.py:Lab, filter_lab.py:resolve
- def read:93 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request

## backend/app_status.py (68 lines) B300 app status board (server only; display only): each phone app posts a tiny 'हालत की पर्ची' every few minutes
- def _clip:15 <- app_status.py:clean
- def clean:19 <- app_prefs.py:read, app_prefs.py:save, app_status.py:record, arm_watch.py:status
- def record:27 <- clone_signal_runner.py:oi_loop, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def load:46 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def summary_lines:55 <- server_report.py:build

## backend/arm_watch.py (103 lines) B552 (owner 13 Dec): one short line on whether Oracle has given the free Ampere A1 (ARM) machine yet.
- def _home:23 <- arm_watch.py:status
- def _read_json:28 <- arm_watch.py:status
- def _hm:37 <- arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line, server_report.py:_dh_line
- def _journal_last:44 - Newest matching line of the retry script from the system or user journal (empty when unreadable).
- def clean:59 - Never pass on an Oracle id (ocid1....) - keep the readable part only. <- app_prefs.py:read, app_prefs.py:save, app_status.py:record, arm_watch.py:status
- def status:67 - {"got": bool, "line": str} - the one caption line. <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def market_paused:85 - B591: same window as ops/oci_arm_retry.market_pause_left (B565): Mon-Fri 09:10-15:30 IST, unless BOTKING_ARM_MARKET_PAUSE=0. <- arm_watch.py:status
- def cached:93 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:digest_write, clone_v2_gateway.py:paper_state, server_report.py:build

## backend/assessment_filter_adapter.py (58 lines) Pure read-only adapter for five assessment filter slots.
- def option_filter_rows:11 - Map validated numeric metrics to informational filter rows. <- assessment_filter_adapter.py:read_only_assessment, server.py:create_app, server.py:dhan_option_chain
- def read_only_assessment:35 - Assemble a fail-closed shared assessment from *already cached* metrics. <- server.py:botking_read_only_assessment, server.py:create_app

## backend/audit-dhan-51-candles.py (159 lines) Read-only, sequential Oracle audit of 51 mapped Dhan equity candle feeds.
uses: scanner_engine
- def literal_roster:36
- def audit_symbols:59 <- audit-dhan-51-candles.py:main
- def bars_match_requested_day:67 - A structurally valid but cached/wrong-session response is not an audit pass. <- audit-dhan-51-candles.py:main
- def main:81 <- clone_signal_runner.py:_run_marked

## backend/audit-dhan-oauth-readonly.py (54 lines) Read-only, secret-safe Oracle diagnostic for BOT KING Dhan OAuth.
- def main:15 <- clone_signal_runner.py:_run_marked

## backend/auto_bot.py (4515 lines) B318 paper AUTO-BOT (server side, PAPER ONLY).
uses: deep_record, filter_lab, market_flow, trade_advisor, wv_engine
- def _session_rows:82 <- auto_bot.py:trend_gate, auto_bot.py:trend_ready
- def trend_ready:90 - B588: True when there are enough of today's own 1-minute bars for the 30-minute trend check. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def trend_gate:98 - B457 (owner 08 Dec): never trade against a clean trend. Pure. bars = 1-minute [ts, o, h, l, c, v]. Returns a Hindi reason string when blocked, else None. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def day_regime:118 - Pure. bars = 1-minute [ts, o, h, l, c, v]. Level 0 normal / 1 caution (no averaging, half lots, open profits locked to cost) / 2 safe zone (no new trades). <- auto_bot.py:AutoBot, auto_bot.py:_regime
- def benched:223 <- auto_bot.py:AutoBot, auto_bot.py:_night_step, auto_bot.py:_one, auto_bot.py:_pool_step
- def _hhmm:266 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:clean_rule
- def clean_rule:282 - Validate one owner rule; raises ValueError with a Hindi reason. <- auto_bot.py:AutoBot, auto_bot.py:set_config
- def box_confidence:306 - (direction +1/-1/0, average % of the leading side, boxes counted) from one box-table row. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def weighted_vote:328 - B539: (direction, weighted % of the leading side) from the boxes in `weights` only; (0, 0.0) when a box is missing. <- auto_bot.py:AutoBot, auto_bot.py:_shadow_vote, clone_v2_gateway.py:add_vote_fields, clone_v2_gateway.py:create_app
- def sector_moves:361 - {sector: {name: today's move % since the open}} from the 1m bars of each member. <- auto_bot.py:AutoBot, auto_bot.py:_tape_row, auto_bot.py:_wv_sx
- def move_ctx:379 - B585 (owner 15 Dec): where the trade stands in the market at entry (records only). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _mc_code:406 - B585: short code for the T line: d day (T trend / R range), z place in the day's range (ऊ top fifth / नी bottom fifth / बी middle), r ran/usual 15-min move. <- auto_bot.py:compact_lines
- def _mc_ran:415 - B585 idea B: the move had already run - the last 15 minutes went at least the name's usual 15-minute move in the trade's direction. <- auto_bot.py:compact_lines, auto_bot.py:tb_stats
- def shadow_extra:420 - B509 (owner 10 Dec): extra measurements that are only RECORDED on the tape (never vote): ADX (5m), strength vs NIFTY since the open, gap vs yesterday's close. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_tape_row
- def box_leans:469 - B508: the lean of every box (+1 bullish / -1 bearish / 0 equal) - stored on the tape so each box's own 15-minute hit rate can be measured (N is measured too alt <- auto_bot.py:AutoBot, auto_bot.py:_jopen, auto_bot.py:_one
- def bot_votes:483 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pool_rank, auto_bot.py:_scout_step
- def filter_confidence:487 - (direction, % of directional votes on the leading side, votes counted) from the 5m frame, counting only the <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def lot_tier:504 - B346 (owner 03 Dec): lots follow how strong the market is. Strong = 3, good = 2, otherwise 1 (shares at most 2). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def vix_rule:515 - (skip_reason or None, lots_factor, note). VIX is a risk control, never a direction vote. No data = no restriction. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def realistic_levels:529 - Clamp stop/target to realistic limits; returns (stop, target, [reasons]). <- auto_bot.py:context_levels
- def context_levels:549 - (stop, target, lots_factor, label, notes). strength = average of box and filter %, agree = the advisor's own agreement %. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def premium_strength:570 - B384 (owner 03 Dec 16:16): how strong is THIS contract itself - read from the option-chain window (volume, open-interest change, IV, time decay). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def trade_cost_pct:605 - B383: estimated round-trip cost of one option trade as % of the premium (same rates as the paper engine's estimate). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def make_pricer:614 - B383: premium of this contract after the underlying moves by a signed % and `minutes` pass (Black-Scholes at the plan's own IV). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def f:629 <- auto_bot.py:study_levels, oi_backtest.py:render
- def study_levels:637 - B382/B383: stop, target and two averaging levels from the move study (slot stats are in % of the underlying, 60-minute horizon). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _n_day:695 <- auto_bot.py:move_hist_update, auto_bot.py:night_eval, auto_bot.py:night_scores
- def _n_rank:699 - value -> 0..1 rank (ties share the mean rank). <- auto_bot.py:night_scores
- def _n_move15:716 - mean absolute 15-minute close change in percent from 1-minute bars (only pairs 15 minutes apart inside a session). <- auto_bot.py:night_scores
- def _n_trades_by_name:729 <- auto_bot.py:night_scores
- def night_scores:745 <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def move_digest:783 - one day's behaviour of one name from its 1-minute bars [t,o,h,l,c,...]: range / up / down / return in %, mean 1- and 5-minute move, <- auto_bot.py:move_hist_update
- def move_hist_update:825 - adds only the days not yet stored (minute bars first, the daily bar as a thinner fallback); keeps the last MH_KEEP days per name. <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def move_profile:859 - average behaviour over the last last_n stored days (2 / 7 / 8 ...) with the day count so thin data is visible. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:activity_lines, auto_bot.py:move_lines
- def avg:866 <- auto_bot.py:move_profile
- def move_lines:872 <- server_report.py:build
- def night_eval:884 - How did the previous A list do on the day after it was made? (range of that day and the bot's own P&L that day) <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def night_lines:931 - Report lines for the night ranking kept in the pool engine's own state (state["night"]). <- server_report.py:build
- def fmt:937 <- auto_bot.py:night_lines, main.py:app_main, main.py:chart_analysis_panel
- def activity_lines:955 - B526 (owner 11 Dec): ALL names in one table, slowest first, so sluggish names can be swapped for livelier ones. <- server_report.py:build
- class AutoBot:983 <- clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def __init__:984 - deps: signals(name)->(box_row, scan_row), spot(name)->float|None, strikes(name)->(expiry_iso, [strikes]) | None, <- clone_v2_gateway.py:QuotePriceBatch, clone_v2_gateway.py:__init__, dhan_feed.py:DhanCooldownError, dhan_feed.py:DhanLocalPacingError
- def _scout_path:1008 <- auto_bot.py:AutoBot, auto_bot.py:_scout_load, auto_bot.py:_scout_save
- def _archive_day:1011 - B379: a dated copy (one file per IST day) of everything recorded today - tape / scout - rewritten every 10 minutes and after the close, <- auto_bot.py:AutoBot, auto_bot.py:_scout_save, auto_bot.py:_tape_save
- def _scout_load:1037 <- auto_bot.py:AutoBot, auto_bot.py:__init__
- def _scout_save:1049 <- auto_bot.py:AutoBot, auto_bot.py:_scout_step
- def _scout_step:1063 - Rank every optionable name by the same dual-confidence + 4-category gate the bot uses; record the top candidates and, <- auto_bot.py:AutoBot, auto_bot.py:step
- def _name_today_bad:1094 - B475: (bad, resolved, right). Today's scout rows (lean checked 15 minutes later) for this name and direction; bad = at least 5 resolved and under 40% right. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _scout_resolve:1118 <- auto_bot.py:AutoBot, auto_bot.py:_scout_step
- def _tape_path:1141 <- auto_bot.py:AutoBot, auto_bot.py:_tape_load, auto_bot.py:_tape_save, auto_bot.py:_wv_weights
- def _tape_load:1144 <- auto_bot.py:AutoBot, auto_bot.py:__init__
- def _tape_save:1156 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _code:1171 <- auto_bot.py:AutoBot, auto_bot.py:_post_fresh, auto_bot.py:_tape_row
- def _post_fresh:1184 - B587 33f (owner 15 Dec): when a name got past the fresh-data gate, remember which gate decided next, so a later <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _tape_row:1191 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _tape_resolve:1229 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _watch_moves:1252 - A fast move (>= MOVE_PCT in 3 minutes) is recorded with what the bot knew and did at that moment. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _open_mine:1267 <- auto_bot.py:AutoBot, auto_bot.py:board, auto_bot.py:picks_payload, auto_bot.py:step
- def _pool_cfg:1274 <- auto_bot.py:AutoBot, auto_bot.py:_active_rules, auto_bot.py:_max_open, auto_bot.py:_pick_names
- def _pool_rank:1279 - (score, direction, spot) for one name or None. score = qualified confidence + consistency over the last ~30 min + day move. <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _night_step:1303 - B485: the pool engine's night mode. After the close (and before the next open) the SAME engine ranks all 54 names on the settled data <- auto_bot.py:AutoBot, auto_bot.py:step
- def pool_batches:1334 - B442: the shares outside the shortlist, alphabetical, cut into n nearly equal batches (43 -> 11/11/11/10). <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _pool_step:1342 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _pool_resolve:1451 <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _pool_review:1462 <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def pool_lines:1475
- def board:1479 - B327: the live pool board for the phone (3 fixed indices + the chosen shares): price, lean, open-trade marker, next change time. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:repair_board
- def _active_rules:1565 - Owner rules + (B322) inheritance: one saved rule drives every pool name; best-ranked first. <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _max_open:1582 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:take_pick
- def _load:1588 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:1605 <- auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_night_step, auto_bot.py:_pool_step
- def _log:1616 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def get_config:1621 <- clone_v2_gateway.py:auto_config_get, clone_v2_gateway.py:create_app
- def set_config:1625 <- clone_v2_gateway.py:auto_config_set, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def status:1643 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def _jfind:1650 <- auto_bot.py:AutoBot, auto_bot.py:_jev, auto_bot.py:_one
- def _jev:1656 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _dview:1662 - B608 (owner 17 Dec, shadow only): the D (delta) box of the name's future, or None. Never votes. <- auto_bot.py:AutoBot, auto_bot.py:_bx_with_d, auto_bot.py:_du_tick
- def _wv_weights:1674 - Each input's CE/PE weight from the last WV_DAYS dated tape archives (computed once per IST day). <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def _wv_sx:1684 - sm (sector peers' mean move) and dm (own move since the open) for the live vote. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def _wv_gate:1709 - The new decision. Returns the trade direction (+1/-1) or None (st["why"] set). Also records which old filters <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _bx_with_d:1755 - B608: the box leans plus D (measured only - box_confidence never reads this dict). <- auto_bot.py:AutoBot, auto_bot.py:_jopen, auto_bot.py:_one
- def _du_tick:1763 - B608 U-turn watch (shadow only): while a trade is open, the first time its future makes a new high (CE) / new low (PE) <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _jopen:1780 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:take_pick
- def _jtick:1803 - Every cycle: sample the price of each open journal trade (peak / trough / path) and note booked-half / stop moves; <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _deep_quote:1888 - B551: OI / IV / bid / ask of a journal trade's own contract from the stored chain window (None when not stored). <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _twin_add:1894 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_shadow_instant, auto_bot.py:_shadow_pullback
- def _shadow_instant:1904 - B519 (owner 11 Dec): the moment the boxes / filters / categories / confidence all agree (BEFORE the 3-minute stability wait and the confirmation cycles) open tw <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _shadow_vote:1932 - B539 (owner 12 Dec): own paper track (kind WV) - the weighted box vote F 0.8 / C 0.4 / T 0.2 at >= SHADOW_MIN opens a STRAIGHT shadow at once. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _shadow_trend:1965 - B522 (owner 11 Dec): TREND-DAY track. When NIFTY is >= TREND_PCT away from the open and this name's signal points the SAME way, open a STRAIGHT paper shadow <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _shadow_pullback:1999 - B558 (owner 14 Dec, "ok"): PULLBACK-THEN-ENTRY track (kind PB). Money comes after a small correction, not on the chase. When a signal exists we note the underly <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _grid_step:2054 - B527 (owner 11 Dec): every paper track is also graded under many stop/target pairs at once (stop 3/4/5%% x target 3/4/5/6%%, plain first-touch on the premium, <- auto_bot.py:AutoBot, auto_bot.py:_twin_tick
- def _twin_tick:2076 - B519: advance every open paper shadow (stop / target at +-SIMPLE_PCT, 3-minute early cut, 15:15 square-off, flat Rs25 per order). <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _post2_update:2146 - B518: sample the premium of an exited option (high / low / value at 60 minutes). Never touches an order. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _post_exit_update:2165 - B477: fill o15 / o30 / o60 = underlying move in OUR direction (CE up, PE down) since a losing exit, in %. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _pct:2181 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def _verdict:2184 - B384: one plain reason WHY the trade ended as it did, from its own path (direction / giving back / no move / never filled). <- auto_bot.py:AutoBot, auto_bot.py:_jlines
- def _jlines:2207 - Plain Hindi lines: what happened and why the bot did / did not book or exit. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def journal_lines:2251 <- sim_bot.py:summarize
- def _wait_orders:2258 - B365: pullback orders - when one fills, the hold clock restarts from the FILL; one that has not filled in WAIT_PENDING_S is cancelled. <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _publish_priority:2283 - B406: tell the data runner which names matter (open / waiting trades first, then the chosen shortlist) so their futures and chains are refreshed first. <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _wait_flow:2303 - B402 (owner 4 Dec): 'waiting for 125 -> 100, it went to 200'. When the money is strongly on our side (score 3) the waiting order is taken at the market <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _wait_ladder:2328 - B383 (owner 03 Dec 16:09): a waiting order does not sit at one price. It records the lowest premium seen; after 5 minutes it moves up to that level <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _regime:2353 - B394: today's NIFTY move level (0 normal / 1 caution / 2 safe zone), recomputed at most every 20 s; level changes are logged. <- auto_bot.py:AutoBot, auto_bot.py:_manage, auto_bot.py:_one, auto_bot.py:_shadow_pullback
- def _regime_guard:2373 - B394: on a wild day (level >= 1) an open trade gets no more lots (unfilled averaging levels dropped) and a profit is locked: stop to cost. <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _entry_gate:2389 - B484: None = ok, else the plain reason the entry is skipped (it stays in the tape/scout as data). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _fstat:2406 - B408: today's money-guard counters for the report (distinct names for the blocks, plain counts for the rest); reset with the day. <- auto_bot.py:AutoBot, auto_bot.py:_fav_fresh, auto_bot.py:_flow_step, auto_bot.py:_morning_exit
- def guard_lines:2418 - B408: report lines - every open / waiting bot trade with its money state, and today's guard counters. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines
- def _flow:2454 - B402 (owner 4 Dec): where is the money going? Futures price+OI are the master, the option window (who buys / who writes) is the map. <- auto_bot.py:AutoBot, auto_bot.py:_manage, auto_bot.py:_morning_exit, auto_bot.py:_one
- def _fav_fresh:2466 - B585 (owner 15 Dec, BAJAJ-AUTO 3 stops): 'money with us' (FAVOUR) counts for an ENTRY only when the futures reading behind it is at most <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _flow_step:2478 - True when the bot closed the trade. Money against the trade: the first sight stops averaging, the same picture on a second recorder row <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _manage:2518 - After entry: half booked -> stop to cost + trail; no movement in 25 minutes -> close (time decay). <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _advice_step:2629 - True when the bot closed the trade. EXIT advice must persist ADVICE_EXIT_S (and the trade be >= 2 minutes old); RAISE_STOP only ever raises the stop. <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _close_with:2668 - B332: the bot's own exits carry their reason (the order book used to show them all as 'MANUAL'); older 2-argument close hooks still work. <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _morning_exit:2675 - B320: morning-window trades are closed at the window's exit time, win or lose (they were taken for the first 10-15 minutes only). <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def fresh_recheck:2698 - B570: names held by "ताज़ा डेटा मँगाया" are looked at again FRESH_RECHECK_S after the ask (called every 1-3 s by the gateway), so an entry <- clone_v2_gateway.py:auto_fast_loop, clone_v2_gateway.py:create_app
- def fast_manage:2754 - B391 (owner 4 Dec): while a bot trade is open its management (advice exit, trail, add/average follow-up, waiting-order ladder, stops to cost) must not wait for  <- clone_v2_gateway.py:auto_fast_loop, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:run_day
- def _eod_exit:2785 - B388: with carry-forward OFF the bot's own trades never stay overnight - from 15:15 every open one is closed at the last price, <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _direction_stable:2817 - B320: record each direction flip; entry only when the direction has held >= need_s and flipped <= MAX_FLIPS_15M times in 15 min. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _ready_check:2831 - B346: once per day at 09:16 (or the first cycle after) log whether the three indices have boxes and 5m votes, so a data gap is visible at once. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _pick_names:2848 <- auto_bot.py:AutoBot, auto_bot.py:picks_refresh
- def _pick_row:2854 <- auto_bot.py:AutoBot, auto_bot.py:picks_refresh
- def picks_refresh:2925 - Recompute the board at most once a minute, market hours only. Never trades. Called from the bot loop after step(). <- clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def picks_payload:2946 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards
- def take_pick:2954 - One tap on the board: the bot opens this row's trade with ITS sizing / stop / target and then manages and exits it like its own trades (paper only). <- clone_v2_gateway.py:auto_take, clone_v2_gateway.py:create_app
- def step:3034 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def loss_streak:3141 - B320 (owner 02 Dec): consecutive CLOSED losing trades today, newest first (a win or a still-open trade ends the count). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _one:3160 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step, server_report.py:_up_line
- def _alt_on_now:3675 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _stale_hold:3679 - B569 (owner 14 Dec): remember an entry held by old/missing data (for the Home data-age line).
- def stale_holds:3686 - (holds in the last `window` seconds, distinct names) - entries held by old data. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line
- def tape_summary:3692 - Plain Hindi lines from the decision tape: per decision code, how often and how often the lean was right 15 minutes later; <- auto_bot.py:shadow_lines, server_report.py:build
- def _acc:3734 <- auto_bot.py:tape_summary
- def shadow_lines:3811 - B512: only the shadow-measurement lines of tape_summary (they never vote) - for the phone's 'शैडो जाँच' card. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_shadow
- def postexit_summary:3819 - B477 (owner 09 Dec): after a LOSING exit, did the underlying turn back in our direction? Plain Hindi lines for the server report. <- server_report.py:build
- def postexit_premium_lines:3837 - B518 (owner 11 Dec): for every exit, the same option's premium for 60 minutes after it: the highest / lowest point (in % of the exit price and in minutes) <- server_report.py:build
- def twin_lines:3862 - B519 (owner 11 Dec): four paper tracks side by side (after-wait = what the bot really does; instant = the moment the signal first agreed, no stability/confirm w <- server_report.py:build
- def _is_tap:3895 - B584: journal entry opened by a tap on the board (take_pick labels it 'हाथ से चुना (बोर्ड)'). <- auto_bot.py:compact_lines, auto_bot.py:tb_stats
- def _prem_vs_code:3900 - B599 (owner 16 Dec "हाँ, जोड़ो"): T-line - |pr buy premium at entry; |vs the VS shadow's stop=target %% and its result (Rs, after Rs50) or 'चल' while open. Reco <- auto_bot.py:compact_lines
- def _entry_code:3911 - B592: T-line tail - |da F12 O40 ... (age in s of each box's data at entry) |bx F+ O- ... (lean) |sl fill vs plan premium %. <- auto_bot.py:compact_lines
- def box_hits:3925 - B598: {box: [checked, right]} - each box's lean vs the underlying's 15-minute move (>= 0.03%) over decision rows (X line, 5-day HX table). <- auto_bot.py:box_hits_day, auto_bot.py:compact_lines
- def box_hits_day:3940 <- server_report.py:build
- def compact_lines:3944 - B575 (owner 15 Dec): BK2 - the day's whole picture in short codes (no words) so it reads fast and saves usage limit. <- server_report.py:build
- def shadow_flags:4067 - B603: which shadow rule (C1-C6) would have blocked this trade. Value True / False, or None when the trade has no data for it. <- auto_bot.py:loss_c_lines
- def loss_c_lines:4092 - B603 items 17 + 19 (owner 17 Dec): L = today's losing trades by reason (a trade can have several); <- auto_bot.py:compact_lines
- def delta_lines:4126 - B608: DF = decision rows that had a D (delta) lean / all decision rows, and how they leaned (+ / - / flat). <- auto_bot.py:compact_lines
- def da_line:4157 - B595 (owner 16 Dec): trades whose box data was older than 5 minutes at entry (from the T-line da ages), e.g. TITAN O1052. <- auto_bot.py:compact_lines
- def tb_stats:4171 - B595: [n, wins, total] of the bot's own trades where the move had already run at entry (the TB 'चल-निकली' group) - kept per day for the H table. <- server_report.py:build
- def q429_line:4178 - B595 (owner 16 Dec): what the Dhan 429s cost - minutes with a 429 (em = {"HH:MM": n} from dhan-count.json) matched with the bot's <- server_report.py:build
- def wv_report_lines:4199 - B617 (owner 18 Dec "15 सुधार"): WV = each input's weight today (CE/PE, accuracy-50; 0 = not used) and the score of every trade; <- server_report.py:build
- def kind_stats:4235 - B576: {kind: [n, wins, total]} for today - AS = the real (straight) trades of the journal, every other key a paper twin track. <- auto_bot.py:compact_lines, server_report.py:build
- def rules_line:4257 - B576: the rules that were live when this report was made (so days can be compared with the right rule set). <- server_report.py:build
- def compact_extra:4264 - B576: more BK2 lines - M market (NIFTY from the tape), P money check (bot net / costs / gross), N per-name funnel, G gate counters. <- server_report.py:build
- def grid_lines:4305 - B527: for each track, the stop/target pairs ranked by total after Rs50 per trade (1 lot); 5/5 shown for reference. Pair = stop%/target% on the premium. <- server_report.py:build
- def twin_market_lines:4330 - B525 (owner 11 Dec): every paper track split by the market at entry (NIFTY % since open: up >= +0.3 / down <= -0.3 / flat) and by whether the bought direction w <- server_report.py:build
- def missed_lines:4362 - B518 (owner 11 Dec): the names the bot did NOT trade (it had a lean, a reason stopped it): what the underlying did in the next 10 and 15 minutes - <- server_report.py:build
- def postexit_backfill:4396 - B478 (owner 09 Dec): the SAME question answered from the stored 1-minute candles of the past days: for every losing bot exit that lies inside the <- server_report.py:build
- def scout_summary:4440 - Plain Hindi lines: how many names qualified, how often the TOP candidate's lean was right 15 minutes later, and which names <- server_report.py:build
- def pool_summary:4473 - B322: plain Hindi lines about the 11-name pool from the saved cfg/state (used by the server report). <- auto_bot.py:AutoBot, auto_bot.py:pool_lines, server_report.py:build

## backend/box_table.py (191 lines) B261 server box table: the same T / C / M / F / N / O numbers the phone shows, computed once on the server.
uses: analysis_quality, filter_wiring_audit, five_engine, historical_session_window, scanner_engine, v3_m_forward
- def completed_session_bars:21 - 1m candles of the regular session that are fully closed; [] when nothing usable. <- box_table.py:build_row, box_table.py:wider_candle_box
- def fill_gaps:35 - B317: Dhan sends NO candle for a minute without a trade, and the filter engine rejects a series with one missing minute <- box_table.py:build_row
- def tech_box:70 - Phone rule: quality check, analyze with the filter set, canonical candle filters only, >= 1 directional vote. <- box_table.py:build_row
- def candle_box:99 <- box_table.py:build_row
- def wider_candle_box:106 - Server-only fallback (B262): quiet symbols (SENSEX) have fewer than 5 directional bodies in the last 8 candles. <- box_table.py:candle_box
- def m_box:126 <- box_table.py:build_row
- def build_row:135 - One symbol's row. Missing parts stay None (shown as WAIT with a reason by the phone). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:candles_load, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:tick_candles_use
- def assemble_table:185 <- clone_signal_runner.py:box_publish

## backend/brain_memory.py (237 lines) B286 memory bank (server only, pure Python + SQLite; no network, never places or changes an order).
- def _num:37 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def _js:41 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, brain_memory.py:record_plan
- def entry_snapshot:45 - Market context for one name at the moment a trade is first seen. `ctx` is trade_advisor.build_context output. <- clone_v2_gateway.py:brain_snapshot, clone_v2_gateway.py:create_app
- class BrainMemory:64 <- clone_v2_gateway.py:create_app
- def _w:87 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, brain_memory.py:record_plan
- def record_plan:94 - The entry plan shown to the owner before ordering (deduped per contract/premium). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_option_entry
- def record_advice:112 - One opinion on one open trade; also keeps the best/worst R the trade reached. <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app
- def sync:132 - Reconcile with the paper engine's position list: first sight of a trade stores its entry context; a closed one is finalised. <- clone_v2_gateway.py:brain_sync, clone_v2_gateway.py:create_app
- def _finalise:168 <- brain_memory.py:BrainMemory, brain_memory.py:sync
- def closed_rows:182 - B312: closed trades (newest first) with the columns the trade review needs. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def summary:193 <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def backup_daily:208 - After the close (16:00 IST+), once per day: consistent copy next to the database; keeps the last 7; trims very old advice rows. <- clone_v2_gateway.py:brain_sync, clone_v2_gateway.py:create_app

## backend/call_stats.py (50 lines) B301 gateway call counter (server only; display only). Counts every request the GATEWAY serves (path + status) for the last 10 minutes so the
- def record:14 <- clone_signal_runner.py:oi_loop, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def summary_lines:23 <- server_report.py:build

## backend/check-dhan-live.py (151 lines) Read-only local Oracle Dhan smoke test; prints no pairing key or market prices.
- class NoRedirect:16 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:17 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def reject_nonfinite:27
- def request:31 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, market_feed.py:AngelFeed
- def valid_batch_quotes:53 <- check-dhan-live.py:main
- def valid_candle_bars:64 <- audit-dhan-51-candles.py:main, check-dhan-live.py:main
- def main:82 <- clone_signal_runner.py:_run_marked

## backend/clone_replay.py (304 lines) BOT KING Clone: closed-market REPLAY on real past 1m candles (analysis only, no orders).
uses: clone_signal_runner, scanner_engine, v3_heavyweights, v3_m_forward
- def split_days:32 <- clone_replay.py:main
- def bump:43 <- clone_replay.py:replay_day
- def body_balance:51 - Same body-only balance as five_engine.historical_candle_balance (bull/bear share of the last n candles). <- clone_replay.py:replay_day
- def split_fut:66 - Group futures candles (and their aligned OI list, when present) by IST day -> (bars, oi_or_None). <- clone_replay.py:main
- def fut_bias:80 - Same F rule as the live runner (price lean + OI build-up tilt), using only futures candles up to time t. <- clone_replay.py:replay_day
- def replay_day:104 <- clone_replay.py:main
- def next_day_score:164 - Daily trend lean (close vs mean of previous `lookback` closes) scored on the NEXT day's close-to-close move. <- clone_replay.py:main
- def finish:186 <- clone_replay.py:main, main.py:app_main, main.py:check_clone_v2_connection, main.py:fetch_market_data_uncached
- def main:192 <- clone_signal_runner.py:_run_marked

## backend/clone_signal_runner.py (2611 lines) BOT KING Clone: server-side READ-ONLY signal runner (paper/analysis only).
uses: box_table, filter18, filter_lab, history_bank, market_flow, move_study, oi_lock, oi_timeline, scanner_engine, server_doctor, telegram_alerts, trade_review, v3_equity_session_calendar, v3_fut_buildup, v3_heavyweights, v3_live_candle_bridge, v3_m_forward, v3_news_cue, v3_option_oi_flow
- def stock_state_load:84 - B262: keep the share F/N leans across runner restarts (they refill only a few per cycle). <- clone_signal_runner.py:main
- def stock_state_save:97 <- clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh
- def in_session:142 <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_stall_note, clone_signal_runner.py:daily_fetch_loop
- def last_close_end:151 - Epoch of the most recent trading-day 15:45 IST that is <= now (None when no trading day in the last 10 days). <- clone_signal_runner.py:quiet_skip
- def data_quiet:163 - True outside the 09:10-15:45 refresh window of a trading day (weekends, holidays, nights). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_loop, clone_signal_runner.py:quiet_skip
- def closed_sleep:173 - B554 (owner 13 Dec audit): a closed-market wait never runs past the next 09:15 open (a 300 s wait at 09:14 used to delay the first sweep to ~09:20). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:quote_loop
- def quiet_skip:185 - True when the market is closed AND this data was fetched after the last close (it cannot change until the next open). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh
- def quote_table:198 - One compact table of every price the gateway returned. `t` = when that price last CHANGED (for `since`). <- clone_signal_runner.py:quote_once
- def quote_once:223 <- clone_signal_runner.py:quote_loop
- def stage_wait:238 - B586 S6: seconds this lane still waits after the 09:15 open (0 = go now). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:vix_loop
- def quote_loop:250 - B263: separate lane so prices stay a few seconds old while the signal cycle runs once a minute.
- def doctor_loop:273 - B318: server doctor every minute: checks, repairs through the updater's whitelist, keeps a visible log (doctor-log.json).
- def vix_loop:289 - B318: India VIX (Dhan IDX_I) every minute in the session: a risk control for the paper auto-bot, never a vote.
- def _read_vix:310 - B332: the latest India VIX reading ({"ltp","chg","at"}) for the 18-filter lock, or None. <- clone_signal_runner.py:oi_loop
- def post:340 <- clone_replay.py:main, clone_signal_runner.py:_fetch, clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:cycle
- def rate_limited:357 <- clone_signal_runner.py:doctor_loop
- def with_integrity:362 - Same transport-digest check the phone client performs. <- clone_replay.py:main, clone_signal_runner.py:_fetch, clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:cycle
- def evaluate:375 - Pure function: one symbol/timeframe -> signal row (no I/O). <- clone_signal_runner.py:cycle
- def cap_signal_size:414 - JSON text of `out` guaranteed under `limit` bytes: heaviest informational parts are dropped first. <- clone_signal_runner.py:main
- def atomic_write:426 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state, clone_dhan_token_install_20261127.py:install, clone_replay.py:main
- def index_prev_tail:440 - B590: the index future's previous-session last 30 bars, fetched once a day (a failed fetch is retried after 5 min). Never raises. <- clone_signal_runner.py:fut_snapshot
- def fut_snapshot:458 - Index-future price lean + premium (basis) trend from today's 1m futures candles. Read-only; None on any problem. <- clone_signal_runner.py:cycle
- def oi_snapshot:499 - Nearest-expiry option-chain OI-change lean for one index (read-only). None on any problem. <- clone_signal_runner.py:cycle, clone_signal_runner.py:oi_loop
- def news_refresh:548 - Every 10 min: Google News RSS headline cue for the 3 indices. Read-only, display + ledger only. <- clone_signal_runner.py:main
- def oi_morning_step:578 - Pure: record the first decisive OI lean after 09:20 IST per index, score it vs the close (>=15:20 IST). <- clone_signal_runner.py:main
- def cycle:609 <- clone_signal_runner.py:main
- def change_events:744 - Pure: bias/state changes between two cycles -> list of journal rows (B246). <- clone_signal_runner.py:main
- def append_journal:775 <- clone_signal_runner.py:main
- def prev_close:791 <- clone_signal_runner.py:cycle
- def ledger_step:811 - Pure: record M predictions every 5 min, score them after 20 min. Mutates and returns ledger. <- clone_signal_runner.py:main
- def _gate_row:869 <- clone_signal_runner.py:vote_gate
- def vote_gate:890 - Pure evidence gate per box (B252): enough INDEPENDENT scored samples, hit-rate above the bar, <- clone_signal_runner.py:main
- def agg:898 <- clone_signal_runner.py:vote_gate
- def ledger_summary:960 <- clone_signal_runner.py:main
- def summary:980 <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def fno_name:997 - Underlying of a Dhan scrip-master F&O trading symbol. A roster name that itself holds a hyphen (BAJAJ-AUTO) is matched whole. <- clone_signal_runner.py:parse_future_contracts, clone_signal_runner.py:parse_lot_sizes, clone_signal_runner.py:parse_option_contracts
- def parse_lot_sizes:1007 - Pure: Dhan scrip-master lines -> {"NIFTY": 65, ...} for index and stock options (first seen wins). <- clone_signal_runner.py:load_lot_sizes
- def parse_option_contracts:1028 - Pure: scrip-master lines -> {"NIFTY|2026-12-02|24500|CE": [segment, security_id, lot]} for <- clone_signal_runner.py:load_lot_sizes
- def parse_future_contracts:1062 - Pure: scrip-master lines -> {"NIFTY": ["NSE_FNO", security_id, lot, "2026-12-30"]} nearest index future (B260: and roster-share futures). <- clone_signal_runner.py:load_lot_sizes
- def lot_by_expiry:1086 - {"NIFTY|2026-12-02": 65, ...}: exact lot per underlying+expiry (lots can differ by expiry). <- clone_signal_runner.py:main
- def load_lot_sizes:1096 - Cached lot-size map; refreshed from Dhan's public scrip master at most every 12 h. Never raises. <- clone_signal_runner.py:main, sim_bot.py:_lots
- def with_prev:1164 - B590: (bars for the lean, how many previous-session bars were put in front). Today's bars alone once there are `need` of them. <- clone_signal_runner.py:fut_row, clone_signal_runner.py:fut_snapshot
- def fut_row:1174 - The F row (futures lean + build-up) from one day's futures bars. Same maths as before B553, shared by the candle and live paths. <- clone_signal_runner.py:fut_live_update, clone_signal_runner.py:fut_refresh_name
- def fut_refresh_name:1198 - One name's futures lean + build-up (1 Dhan call). Never raises. <- clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- def fut_live_update:1225 - B553 (owner 13 Dec): the live futures price + OI (WebSocket, seconds old) extend the last candle tail by the current minute and the <- clone_signal_runner.py:box_publish
- def load_futures:1265 <- clone_signal_runner.py:order_lane_loop
- def stock_refresh:1272 - B260: rotate through the roster shares: a few futures leans and a few headline cues per cycle (display + ledger <- clone_signal_runner.py:_run, clone_signal_runner.py:stock_refresh_bg
- def stock_refresh_bg:1333 - B437: one stock_refresh at a time in its own thread; the cycle goes on with whatever the last run left in STOCK_STATE. <- clone_signal_runner.py:main
- def _run:1340
- def share_news_row:1350 - B281: headline cue row for one share over the given look-back window ("1d"/"3d"); None when the feed fails. <- clone_signal_runner.py:stock_refresh
- def oi_names:1367 - B268: indices come back every few shares so their chains stay fresh; shares fill in between. <- clone_signal_runner.py:oi_loop
- def chains_load:1377 - B295: keep the stored option-chain summaries across a runner restart (an update restarts it; the store used to shrink to a few names). <- clone_signal_runner.py:main
- def chains_save:1389 <- clone_signal_runner.py:oi_loop
- def open_order_names:1405 - B317 order mode: the underlyings of the orders that are OPEN right now (from the server's own book), [] when none. <- clone_signal_runner.py:order_lane_loop
- def order_lane_loop:1420 - B317: with an open order, the market view for THAT name must be as fresh as Dhan allows (hold / raise stop / exit advice
- def oi_focus:1482 - B310: the symbol a phone is looking at right now (written by the gateway), or None. Keeps the viewed chain a few seconds old. <- clone_signal_runner.py:oi_loop
- def oi_why_code:1498 - B557: a 2-4 letter code for why a chain gave no O lean (shown in the short report next to the name). <- clone_signal_runner.py:oi_loop
- def session_start:1507 - B557: 09:00 IST of today - an O lean older than this is from an earlier session. <- clone_signal_runner.py:box_publish
- def tier2_names:1513 - B603 item 8 (owner 17 Dec): tier 2 = NIFTY, BANKNIFTY, SENSEX + open-trade names + shortlist, at most 11 names. <- clone_signal_runner.py:oi_loop
- def chain_stall_note:1519 - B603 items 11/16: a chain-loop stall = no chain saved for OI_STALL_S in market hours. Writes one row when it starts <- clone_signal_runner.py:chain_watchdog, clone_signal_runner.py:oi_loop
- def chain_watchdog:1543 - B603 item 11: looks every 15 s whether the chain loop still saves chains (a stuck loop cannot report itself).
- def oi_loop:1550 - B264/B268: option-chain OI leans and the full chain summaries in their own thread, one name every ~OI_CALL_GAP_S s
- def candles_save:1670 - B268: two sessions of 1m candles for every name in ONE compressed file; the phone reads it once, then only deltas. <- clone_signal_runner.py:box_fetch_loop
- def candles_load:1687 - B273: after a restart start from the stored candles, so the box table and the Scanner never go empty while the first pass runs. <- clone_signal_runner.py:main
- def ram_hist_sample:1702 - B576: one RAM sample: available / swap used (MB), the biggest gateway process, its parent-most pid, this runner's size and pid. <- clone_signal_runner.py:ram_hist_loop
- def ram_hist_loop:1763 - B576 (owner 15 Dec): every 5 minutes one line in ram-hist.jsonl (kept to ~3 days) - the report shows today's minimum free RAM, swap, process sizes and restarts.
- def daily_file_names:1780 - B563: names present in the daily file (0 when missing). <- clone_signal_runner.py:daily_fetch_loop
- def daily_collect:1788 - B563 (owner 14 Dec, report: daily candles for only 21 of 54 names -> 33 names "इतिहास कम" all day): a name that fails (429) is retried in later passes <- clone_signal_runner.py:daily_fetch_loop
- def daily_fetch_loop:1813 - B274: daily candles (last ~45 sessions) for every name, refreshed about twice a day, for the trade advisor (5/10/30-day ranges and trend).
- def _fetch:1834 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:paced_market_quotes, clone_v2_gateway.py:quote
- def move_study_loop:1855 - B305: nightly (after 16:00 IST) 1-minute bars of ~25 sessions -> pullback/swing statistics. Display/learning only.
- def fetch:1868 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, move_study.py:run, oi_backtest.py:fetch_range
- def sim_code_ver:1886 - B460: fingerprint of the code the simulator replays - a new deployed bot version makes the simulator due again at once (no waiting for tomorrow). <- clone_signal_runner.py:sim_loop
- def sim_due:1899 - B439/B460: the simulator runs outside market hours (after 16:15 or before 08:00 IST, weekends too) when the last run is 20 h+ old, <- clone_signal_runner.py:sim_loop
- def _in_market_hours:1912 <- clone_signal_runner.py:sim_loop
- def _mem_avail_mb:1917 <- clone_signal_runner.py:_run_sim, clone_signal_runner.py:sim_loop
- def _run_sim:1930 - B465/B469: run one simulator process at nice 19; kill it if free memory falls under SIM_MIN_FREE_MB. Why it ended is written to sim-stderr.log. <- clone_signal_runner.py:sim_loop
- def sim_loop:1965 - B439: nightly simulator (sim_bot.py): the last 25 days replayed minute by minute through the real auto-bot + paper engine,
- def gateway_get:2006 <- clone_signal_runner.py:open_order_names, clone_signal_runner.py:telegram_loop
- def telegram_note:2013 <- clone_signal_runner.py:telegram_loop
- def telegram_loop:2023 - B305: market line every N seconds while the market is open + an instant note when a paper trade closes. Needs the private
- def tick_candles_use:2102 - B564: when the last API fetch is under 5 minutes old and the live-tick candles reach the last closed minute, <- clone_signal_runner.py:box_fetch_loop
- def box_fetch_loop:2121 - B268: every name's 1m candles in their own thread (Dhan Data API: 5/s, we use about 3/s at most), so the table and
- def box_refresh:2190 - B261/B268: called once per minute cycle. The cycle's fresh index leans are handed to the table; candles for every <- clone_signal_runner.py:main
- def news_tone:2199 - B268: one colour word for the phone: GOOD (green), BAD (red), NEUTRAL (yellow; also when there is no direction). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:scanner_publish
- def _copy:2209 - B277: several threads write these dicts; copy with a retry so a publish never dies on 'changed size during iteration'. <- clone_signal_runner.py:box_publish
- def box_publish:2219 - Assemble the one-call table from the rows, share leans and the last cycle's index leans. <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:box_refresh, clone_signal_runner.py:order_lane_loop
- def _fut_of:2296
- def agg_bars:2325 - B269: completed N-minute candles built from 1m bars (epoch seconds); the still-forming bucket is dropped. <- clone_signal_runner.py:durability, clone_signal_runner.py:scanner_publish
- def lean_dir:2346 <- clone_signal_runner.py:durability, trade_advisor.py:agreement
- def durability:2352 - B271: how likely the lean can HOLD (60 minutes / 2 hours / 1 day): independent checks, each agrees or not. Not a probability. <- clone_signal_runner.py:scanner_publish
- def scanner_publish:2407 - B269/B271: Scanner table + Super Five on the server: the owner's 17 filters over the stored 1m candles (1m, 5m, 15m frames); <- clone_signal_runner.py:box_fetch_loop
- def main:2475 <- clone_signal_runner.py:_run_marked
- def exit_mark:2580 - B594 (owner 16 Dec): one line in exits.jsonl when the runner stops (term = systemd stop/restart, err:X = a crash), so the report's <- clone_signal_runner.py:_run_marked, clone_signal_runner.py:_term
- def _run_marked:2590
- def _term:2593

## backend/clone_v2_gateway.py (3645 lines) Separate B2 clone-only Oracle login gateway, SSK authenticated and read-only.
uses: app_prefs, app_status, arm_watch, auto_bot, brain_memory, call_stats, data_digest, device_registry, dhan_feed, dhan_option_metrics, dhan_renewal_health, dhan_ws, filter18, futures_context, history_bank, market_flow, oi_backtest, oi_lock, pin_login, re, server_cards, server_paper_positions, server_report, trade_advisor, trade_review
- def observed_trade_timestamp:36 - Dhan quote wall-clock IST; reject placeholders/future values, not old HIST. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes
- def private_ssk:61 - Load an operator-protected key without exposing bytes in logs. <- clone_v2_gateway.py:create_app
- class MarketCandles:80
- class MarketUnderlying:87
- class MarketOptionChain:91
- class MarketFuturesContext:96
- class MarketRequest:101
- def load_equity_registry:105 - Validate independently; never trust app-supplied security IDs. <- clone_v2_gateway.py:create_app
- def regular_session_now:131 - True during NSE regular hours (IST weekdays 09:15-15:35). <- clone_v2_gateway.py:_work, clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:bank_gate, clone_v2_gateway.py:create_app
- def option_levels_expiry:137 - Epoch of today's 15:30 IST: unfilled averaging levels lapse at the close. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option
- def _rss_mb:147 <- clone_v2_gateway.py:_loop, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:_start_mem_profile, clone_v2_gateway.py:_start_rss_guard
- def _exit_mark:158 - B594 (owner 16 Dec): one line in exits.jsonl before the gateway stops on its own, so the report's RS line can say WHY it restarted <- clone_v2_gateway.py:_loop, clone_v2_gateway.py:_start_rss_guard
- def _start_rss_guard:170 <- clone_v2_gateway.py:create_app
- def _loop:177
- def _start_mem_profile:191 - B458 (owner 08 Dec): find the gateway memory leak without commands - every 10 min write the 5 biggest GROWING allocation sites (file:line) next to the RSS; the  <- clone_v2_gateway.py:create_app
- def _loop:198
- def create_app:218 - Fail closed at startup if owner has not provisioned a protected key.
- def _mark_dhan_job:238
- def quota_remaining:277 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes, clone_v2_gateway.py:paper_poll_once, clone_v2_gateway.py:quota_guard
- def quota_start:287 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, clone_v2_gateway.py:market_quotes
- def quota_guard:297 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_futures_candles
- def quota_error:304 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context, clone_v2_gateway.py:market_quotes, clone_v2_gateway.py:provider_read_error
- def candle_cache_current:327 - During regular hours a cached response is reusable only while it <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles
- def market_diagnostic:351 - Fixed-enum diagnostics for mapped symbols; no payloads or credentials. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_quotes
- def clone_oauth_config:373 <- clone_v2_gateway.py:clone_dhan_callback, clone_v2_gateway.py:clone_dhan_start, clone_v2_gateway.py:create_app
- def clone_token_path:394 <- clone_v2_gateway.py:clone_dhan_callback, clone_v2_gateway.py:clone_dhan_start, clone_v2_gateway.py:create_app
- class NoBrokerRedirect:400 <- clone_v2_gateway.py:broker_json, clone_v2_gateway.py:create_app
- def redirect_request:402 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def broker_json:405 <- clone_v2_gateway.py:clone_dhan_callback, clone_v2_gateway.py:clone_dhan_start, clone_v2_gateway.py:create_app
- def clone_dhan_start:425
- def clone_dhan_callback:457
- def authorized:544 - Master key (SSK), a PIN-login session (master role) or an ENABLED per-device key passes. Returns the role. <- clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:auto_config_get
- def master_only:558 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_code, clone_v2_gateway.py:device_list, clone_v2_gateway.py:device_set
- class DeviceCodeBody:562
- class DeviceRedeemBody:566
- class DeviceSetBody:570
- def whoami:577
- class PinSetBody:581
- class PinLoginBody:586
- class PinRevokeBody:592
- def pin_set:598 - B287: master only. First time: SSK + mobile + new 6-digit PIN. Setting again resets the PIN and signs that mobile out.
- def pin_login:607 - B287: mobile + PIN -> revocable session key. Never returns the SSK.
- def pin_sessions:619
- def pin_revoke:624 - B287: master only. Sign one session out (lost phone) or remove a mobile and all its sessions.
- def device_code:639
- def device_redeem:647
- def device_list:657
- def device_set:662
- class ServerActionBody:678
- def server_action_running:682 - B289: the updater writes server-action-running.json while it runs an action or an install (a stale marker older than 30 min is ignored). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_action, clone_v2_gateway.py:server_action_result
- def server_action:695 - B279: master-only, FIXED list of server actions. Only a request file is written; the root updater runs the whitelisted command. No shell, no orders, no keys.
- def server_action_result:718
- def provider:737 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_futures_candles
- def status:755 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def renewal_health:766
- def keeper_renewal_view:780 - B544 (owner 12 Dec): the B531 token keeper asks Dhan's own profile every 10 min and writes its verdict <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:renewal_health
- def health:800 <- v3_onepass_root_cause_audit_20261124.py:main
- def market_quotes:809 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch
- def _with_ws:864 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes
- def market_verify:1040
- def provider_read_error:1049 - Classify provider throttling without exposing credentials or responses. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_futures_candles
- def market_candles:1068
- def market_daily:1189 - B255: read-only daily candles (up to ~1 year) for next-day scoring. interval is ignored.
- def market_futures_context:1242 - Mapped read-only NSE_FNO LTP. This is context, never a directional vote.
- def chain_memo_get:1294 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, clone_v2_gateway.py:market_option_expiries
- def chain_memo_put:1301 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, clone_v2_gateway.py:market_option_expiries
- def market_option_expiries:1312
- def market_option_chain:1334
- class MarketFuturesCandles:1376
- def future_contract:1385 <- clone_v2_gateway.py:_ws_wants, clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_fut_targets, clone_v2_gateway.py:market_futures_candles
- def market_futures_candles:1404
- class PaperOpen:1475
- class PaperClose:1484
- def paper_json:1489 <- clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:auto_config_get
- def paper_heartbeat:1495
- def paper_report:1500 - B271/B272: paper trade summary per day / week / month (wins, losses, stop-loss/target, net P&L); mode=PAPER or LIVE.
- def paper_book:1506 - B272: the order book for one IST day (default today) plus every open order, each with its status.
- def paper_review:1521 - B312: why each closed paper trade won or lost + which entry signals were right/wrong + a scoreboard (display only).
- def paper_cards:1541 - B304: server-built dashboard blocks (display only); the phone paints them as they are.
- def paper_study:1565 - B305: the nightly move study (swing sizes, how often a swing reached X points) for the ticket hints. Read-only file.
- def paper_events:1579 - B271: positions closed after `since` (stop-loss / target hits) for an instant alert on the phone.
- def paper_state:1585
- def data_age_line:1602 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state
- class PaperSettings:1635
- def paper_settings_get:1641
- def paper_settings_set:1646 - B298: paper-only limits (daily loss, 15:15 square-off). Cannot touch live orders (permanently OFF).
- def _count_calls:1661
- class AppBeat:1671
- def app_heartbeat:1684 - B300: a phone app posts its tiny status slip; shown in the server report. Display only.
- class AppPrefs:1697
- def _app_prefs_mod:1701 <- clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def _app_prefs_path:1708 <- clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def app_prefs_get:1712 - B550: the phone's own settings (no keys or PINs), so a clean install refills them after login.
- def app_prefs_post:1718
- def paper_open:1726
- def paper_close:1745
- class PaperLevel:1756 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- class PaperOpenOption:1761 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def option_contract:1778 <- clone_v2_gateway.py:auto_strikes, clone_v2_gateway.py:auto_universe, clone_v2_gateway.py:create_app, clone_v2_gateway.py:opt_window_refresh
- def opt_px_recent:1800 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def bank_px:1810 - B603: (price, age s) from the live bank (WS tick, else the last REST price) no older than max_age; None if the bank has none. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one
- def quote_one:1826 - B603 (owner 17 Dec, one pipe): the entry/plan price comes from the server's live bank (<= 60 s old). A plan never asks Dhan: <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option, clone_v2_gateway.py:paper_option_entry
- class PaperPreviewOption:1875
- def paper_preview_option:1890 - Rupee view from the SAME server maths the engine uses; no quote, no order.
- class PaperEdit:1900
- def paper_edit:1911 - B255: edit stop/target/averaging of an OPEN paper position; the trade itself is never editable. <- main.py:app_main, main.py:apply_edit, main.py:paper_edit_dialog, main.py:save_edit
- class PaperCarry:1929
- def paper_carry:1937 - B397: this trade stays overnight (carry true) or is cut at 15:15 (carry false); null = follow the global setting. <- main.py:_toggle_carry, main.py:app_main, main.py:desk_positions_build
- def paper_open_option:1947 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def read_private_text:1982 <- clone_v2_gateway.py:auto_chain_rows, clone_v2_gateway.py:auto_last_price, clone_v2_gateway.py:auto_vix, clone_v2_gateway.py:create_app
- def signals_latest:1991
- def snapshot_boxes:2004 - B261: the server box table (T/C/M/F/N/O for the indices and roster shares) in ONE read-only call.
- def add_vote_fields:2022 - B541 (owner 12 Dec): each row carries the bot's OWN numbers, so the phone shows exactly what the bot votes with. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_boxes
- def snapshot_quotes:2047 - B263/B268: all 54 prices from the server quote lane (about every 3 s in regular hours) in ONE read-only call.
- def snapshot_chains:2068 - B268: option-chain summaries (PCR, max pain, OI totals, 7 listed strikes) for the indices and shares, kept on the
- def snapshot_filter18:2096 - B299: today's 9:20 18-filter lock for NIFTY/BANKNIFTY/SENSEX. Display only - not a vote.
- def snapshot_digest:2112 - B553: the compact coded digest (last line + the day's half-hourly lines + the code key) for the phone's copy button.
- def snapshot_shadow:2124 - B512: today's shadow-measurement lines (ADX, time, strength vs NIFTY, gap, sector, VIX, OI, rank) for the phone card. Display only - never a vote.
- def snapshot_oi_lock:2139 - B294: today's OI lock (9:15 / 9:20 / 9:25) for the 3 indices + 51 shares, and a compact week score. Display only - not a vote.
- def snapshot_history_bank:2164 - B297: the history bank. No day -> the list of days kept; ?day=YYYY-MM-DD -> that day's snapshots (&candles=true -> its 1m candles).
- def snapshot_scanner:2180 - B269: the Scanner table (17 owner filters on 1m and 5m candles for every name) and the Super Five ranking, read-only.
- def snapshot_candles:2194 - B268: two sessions of 1m candles for every name, gzip-compressed JSON, in ONE read-only call.
- def signals_journal:2209
- def _ws_creds:2243
- def _ws_wants:2251
- def _ws_opt_wants:2282
- def dhan_count:2308 - B586 S5: count a request answered from live ticks (the report's DH line); never raises. <- clone_v2_gateway.py:chain_memo_get, clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context, clone_v2_gateway.py:market_quotes
- def ws_px:2319 <- clone_v2_gateway.py:auto_post_px, clone_v2_gateway.py:auto_px_raw, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants
- def advice_file:2340 <- clone_v2_gateway.py:add_vote_fields, clone_v2_gateway.py:advice_context, clone_v2_gateway.py:auto_age, clone_v2_gateway.py:auto_fresh
- def advice_context:2355 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:brain_snapshot, clone_v2_gateway.py:create_app
- def advise_all:2364 <- clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_advice
- def paper_advice:2452 - B274: a live opinion on every open order (HOLD / RAISE_STOP / EXTEND_TARGET / AVERAGE_OK / AVERAGE_NO / REVIEW / EXIT).
- def paper_suggest:2458 - B274: suggested stop-loss and target before the order, with the reasons and a plain verdict.
- def paper_option_entry:2469 - B275: for BUYING one option contract: buy now (and the most worth paying), wait for a dip (with the premium to wait for) or avoid. <- clone_v2_gateway.py:auto_plan, clone_v2_gateway.py:create_app
- def server_report:2515 - B276: a plain-text server report (versions, ages, counts, token hours, paper engine, auto checks) for the phone's copy button.
- def _work:2544
- def guard_report_lines:2577 - B408: for the server report - recorder health, the bot's trades, and every hand-placed option trade with its warning count. <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def brain_snapshot:2612
- def brain_sync:2621 - Every 10 s (also outside market hours): first sight of a trade -> entry context; closed -> outcome; daily backup after 16:00 IST. <- clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:create_app
- def advice_loop:2633
- def oi_backtest_loop:2643 - B293: once a day after the close (or on a weekend) read last week's rolling-option OI and compare 9:20 OI change with the day and the next day.
- def carried_old:2664 - B587 (33c, owner 15 Dec): a row the runner CARRIED over (the name had no price this turn) is as old as its "c" time, not the file's. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes, clone_v2_gateway.py:server_quote_price
- def server_quote_price:2669 - B270: (price, table time) from the server quote lane when the market is open and the table is fresh, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_open, clone_v2_gateway.py:paper_option_entry
- def paper_fast_once:2690 - B270: stop-loss / target check from the server quote lane (about every 3 s), no extra Dhan call. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def tick_bars_feed:2733 - B564: 1-minute candles from the live ticks for the indices + the names the runner fetches every sweep <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once
- def ws_status_write:2754 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def opt_window_refresh:2791 - B572: every 30 s - which names get a live O window (indices + open trades + shortlist, at most 24) and their 7 ATM strikes <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def chain_prev_oi:2836 - B581: previous-day OI of one option leg from the stored chain (it does not change in the day), cached per day. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def live_oi_write:2857 - B572: every ~5 s in the session - one entry per window with every leg's OI / previous OI / premium (the runner makes the O lean), <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def ws_preopen_check:2902 - B572: 09:10-09:14 - is each connection open with contracts subscribed and packets coming? If not, re-open it once <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def ok:2914 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_preopen_check
- def digest_write:2931 - B553: the compact coded digest (digest.json) every ~10 minutes; never raises. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop, clone_v2_gateway.py:snapshot_digest
- def paper_fast_loop:2967
- def _ws_alive:2989 <- clone_v2_gateway.py:bank_gate, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:live_oi_write
- def bank_gate:2998 - B603 items 4/13 (owner 17 Dec): '' when a new bot entry may go, else why not: the live feed is down (open trades still <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def ws_px_live:3020 - B596: a tick <= base s old, or - while that connection is live (a packet in the last 5 s) - a tick <= OPT_QUIET_S old. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def fut_rest_wants:3037 - The futures (name -> pair) that still need a REST price: not live from ticks, and not fetched by REST in the last WS_MISS_EVERY_S. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def merge_wants:3048 - B596: the open-trade option prices and live futures the paper poll would fetch in its OWN call next ride in this call instead.
- def merge_take:3068 - Keep the merged extras' prices where the paper poll looks first (never raises).
- def live_fut_targets:3088 - B414: name -> (segment, security id) of the futures of every name with an open/waiting option trade plus the bot's shortlist. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:paper_fast_once
- def live_fut_take:3108 - Read price + OI of those futures out of the quote answer and publish their build-up state (never raises, never touches option prices). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_take, clone_v2_gateway.py:paper_poll_once
- def paper_poll_once:3127 - Quote only the symbols of OPEN paper positions, inside the shared <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_poll_loop
- def paper_poll_loop:3194
- def auto_signals:3218
- def auto_age:3224 - Seconds since the boxes / scanner table were last written (the older of the two).
- def auto_universe:3236 - Names that have option contracts AND a row in both the boxes and scanner tables (refreshed every 10 minutes).
- def auto_strikes:3260 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:opt_window_refresh
- def auto_plan:3280
- def auto_open:3290
- def auto_position:3308
- def auto_post_watch:3313
- def auto_post_px:3320
- def auto_watch_raw:3324
- def auto_px_raw:3327
- def auto_flow:3330 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines
- def auto_fresh:3333 - B553: (age of F, age of O) in seconds from the boxes table row of this name; None for a box that has no time. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line
- def _age:3338 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- def auto_want:3343
- def auto_px_src:3346 - B553: where the open trade's price came from: ("tick" | "rest", seconds ago) or None.
- def auto_priority:3353
- def auto_advice:3356 - B346: the SAME live opinion the order book shows (advisor.assess) - the bot acts on it too.
- def auto_tag:3368
- def auto_edit_stop:3371
- def auto_drop_levels:3374
- def auto_study:3379
- def auto_chain_rows:3392 <- clone_v2_gateway.py:chain_prev_oi, clone_v2_gateway.py:create_app
- def auto_pending:3415
- def auto_reprice:3420
- def auto_close:3423
- def auto_vix:3426
- def auto_result:3435 - Net P&L of a CLOSED paper position; None while it is still open/pending or unknown.
- def auto_night_inputs:3444 - B485: the stored daily and 1-minute bars the report and the advisor already read (cached by file time) - for the pool engine's night mode.
- def auto_closed_info:3450
- def auto_open_ids:3458
- def auto_last_price:3462 - B328: last known price for the pool board when the quote lane is quiet (market closed): the quote table row (any age), else the last 1-minute close.
- def auto_delta:3482 - B608 (shadow only): the D box - {"lean", "d5", "v5", "cum", "px"} of the name's future from the live feed, or None.
- class AutoRuleIn:3500
- class AutoConfigIn:3509
- def auto_config_get:3518
- def auto_config_set:3523
- class AutoTakeIn:3530
- def auto_take:3536
- def snapshot_move_history:3546 - B492: the nightly per-share move history for the watchlist card (read-only; every stored day + the night ranking row). B545: was the last 10 days.
- def auto_status:3569
- def auto_loop:3573
- def auto_fast_loop:3585 - B391: the bot's management of its OPEN trades runs every 3 s (the full cycle with entry search stays at 20 s).
- def _mem_census:3616 - B579: cheap size census (counts, never a heap walk) of the gateway's long-lived dicts, every 5 min, for the report - finds what grows toward the 380 MB RSS guar
- def _n:3621 <- clone_v2_gateway.py:_bars, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app, ticket_study.py:auto_levels
- def _bars:3627 <- clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app

## backend/data_digest.py (227 lines) B553 (owner 13 Dec): data freshness line for the server report + a compact coded digest ("BK1 ...").
- def _json:30 <- data_digest.py:ages, data_digest.py:feed_line, data_digest.py:read, data_digest.py:write
- def _pct:37 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def ages:45 - Median / p90 ages (s) of F, O and candles over the boxes table, plus quote age, WS state, live count, sweep. <- data_digest.py:age_line, data_digest.py:line
- def _fmt:77 <- data_digest.py:age_line, data_digest.py:feed_line, data_digest.py:line, data_digest.py:mp
- def feed_stats:81 - B572: drops today, options connection, 09:10/09:14 check, live O use + match with the chain, volume surges. <- data_digest.py:ages, data_digest.py:feed_line
- def _pre_code:96 <- data_digest.py:feed_line, data_digest.py:line
- def one:97 <- data_digest.py:_pre_code, server_report.py:_ws2_line
- def feed_line:104 - B572: one Hindi line for the server report (feed drops, options connection, 09:10 check, live O). <- server_report.py:build
- def age_line:127 - One Hindi line for the server report. <- server_report.py:build
- def part:131 <- data_digest.py:age_line
- def _mem:141 <- data_digest.py:line
- def line:160 <- data_digest.py:write, v3_inline_advice.py:avg_lines, v3_inline_advice.py:cash_lines, v3_inline_advice.py:closed_lines
- def mp:165 <- data_digest.py:line
- def key_line:195 <- data_digest.py:read
- def write:202 - Write digest.json: {"at","line","day":[one line per half hour of today]}. Never raises; returns the line or None. <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:_one, auto_bot.py:_twin_tick
- def read:224 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request

## backend/deep_record.py (170 lines) B551 (owner 12 Dec "जोड़ दें"): the deep record - RECORDS ONLY, never votes, never places or changes an order.
- def _clean:27 - JSON-safe copy: finite numbers, short strings, small lists / dicts (never a secret: callers pass market data only). <- deep_record.py:DeepRecord, deep_record.py:_clean, deep_record.py:write, dhan_totp_keeper.py:check_profile
- def leg_quote:44 - (ltp, oi, iv, bid, ask) of one contract from the stored ATM window, or None. Missing fields stay None (never invented). <- auto_bot.py:AutoBot, auto_bot.py:_deep_quote, auto_bot.py:_one
- def votes_by_filter:59 - Each filter's own 5m vote: {"VWAP": 1, "RSI 14": -1, ...}. <- auto_bot.py:AutoBot, auto_bot.py:_one
- class DeepRecord:68 <- auto_bot.py:AutoBot, auto_bot.py:__init__, server_report.py:build
- def _path:79 <- deep_record.py:DeepRecord, deep_record.py:status_line, deep_record.py:write
- def write:82 <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:_one, auto_bot.py:_twin_tick
- def minute:104 - At most one k=p row per trade per minute. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _tidy:114 <- deep_record.py:DeepRecord, deep_record.py:write
- def status_line:144 <- main.py:app_main, main.py:update_body, server_report.py:build

## backend/device_auth_226.py (117 lines) BOT KING 226 device-auth primitives; not yet exposed as API routes.
- class DeviceAuthError:12 <- device_auth_226.py:PinAttemptLimiter, device_auth_226.py:__init__, device_auth_226.py:hash_pin, device_auth_226.py:record_failure
- def validate_pin:16 <- device_auth_226.py:hash_pin, device_auth_226.py:verify_pin
- def hash_pin:22 - Return salted PBKDF2 verifier; caller must store with access controls.
- def verify_pin:35 - Constant-time verifier comparison; retry limits belong to the caller.
- def new_session_token:54 - Random opaque session secret; persist only a digest on Oracle. <- device_registry_226.py:DeviceRegistry, device_registry_226.py:issue_session
- def session_token_digest:59 <- device_registry_226.py:DeviceRegistry, device_registry_226.py:issue_session, device_registry_226.py:revoke_session, device_registry_226.py:validate_bearer_session
- class PinAttemptLimiter:69 - In-memory fail-closed throttle for offline tests and future integration.
- def allowed:89 <- device_auth_226.py:PinAttemptLimiter, device_auth_226.py:clear_after_success, main.py:app_main, main.py:doctor_fix_run
- def record_failure:99
- def clear_after_success:112

## backend/device_auth_api_226.py (72 lines) Optional BOT KING 226 device authentication API router.
uses: device_login_226, device_registry_226, re
- class ChallengeRequest:16
- class ProofRequest:20
- def authorize_readonly_device_session:25 - Validate an opaque Bearer token; never trust a client-supplied device ID.
- def build_device_auth_router:33 - Routes intentionally exclude enrollment; owner must approve it out-of-band.
- def no_store_error:37 <- device_auth_api_226.py:build_device_auth_router, device_auth_api_226.py:challenge, device_auth_api_226.py:session, device_auth_api_226.py:validate
- def challenge:44
- def session:53
- def validate:62 <- shared_quote_lane.py:SharedQuoteLane, shared_quote_lane.py:run

## backend/device_login_226.py (58 lines) BOT KING 226 offline device login coordinator.
uses: device_proof_226, device_registry_226, re
- class DeviceLoginError:11 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:begin, device_login_226.py:complete
- class DeviceLoginCoordinator:15
- def begin:20 <- device_auth_api_226.py:build_device_auth_router, device_auth_api_226.py:challenge, main.py:app_main, main.py:fetch_market_data_uncached
- def complete:33 <- device_auth_api_226.py:build_device_auth_router, device_auth_api_226.py:session

## backend/device_proof_226.py (108 lines) BOT KING 226 Ed25519 device challenge verification.
- class DeviceProofError:23 <- device_proof_226.py:ChallengeStore, device_proof_226.py:__init__, device_proof_226.py:_decode, device_proof_226.py:issue
- def _decode:27 <- device_proof_226.py:verify_android_p256_signature, device_proof_226.py:verify_device_signature
- def new_challenge:39 <- device_proof_226.py:ChallengeStore, device_proof_226.py:issue
- def verify_device_signature:43 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:complete
- def verify_android_p256_signature:58 - Android Keystore-compatible EC P-256 SHA256withECDSA proof. <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:complete
- class ChallengeStore:88 - One-use challenges. Production needs durable/shared atomic storage. <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:__init__
- def issue:98
- def consume:105

## backend/device_registry.py (148 lines) B256 device registry: per-phone keys under one master key. Pure logic + one JSON file, no network.
- class DeviceDisabled:26 <- device_registry.py:DeviceRegistry, device_registry.py:check
- class RedeemLocked:30 <- device_registry.py:DeviceRegistry, device_registry.py:redeem
- def _hash:34 <- device_registry.py:DeviceRegistry, device_registry.py:check, device_registry.py:create_code, device_registry.py:redeem
- def clean_name:38 <- device_registry.py:DeviceRegistry, device_registry.py:create_code
- class DeviceRegistry:43 <- clone_v2_gateway.py:create_app
- def _load:54 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:64 <- auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_night_step, auto_bot.py:_pool_step
- def create_code:78 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_code
- def redeem:90 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_redeem
- def check:111 - Return the device record for a valid enabled key; raise DeviceDisabled for a disabled one. <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def listing:129 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_list, clone_v2_gateway.py:device_set, clone_v2_gateway.py:pin_revoke
- def set_enabled:135 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set
- def delete:142 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore

## backend/device_registry_226.py (226 lines) BOT KING 226 persistent, owner-enrolled device registry (offline component).
uses: device_auth_226, re
- class DeviceRegistryError:24 <- device_registry_226.py:DeviceRegistry, device_registry_226.py:__init__, device_registry_226.py:enroll_approved_device, device_registry_226.py:issue_challenge
- class DeviceRegistry:28 <- clone_v2_gateway.py:create_app
- def _connect:63 <- device_registry_226.py:DeviceRegistry, device_registry_226.py:__init__, device_registry_226.py:active_public_key, device_registry_226.py:clear_login_failures
- def enroll_approved_device:73
- def issue_challenge:84 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:begin
- def consume_challenge:106 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:complete
- def login_allowed:123 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:begin, device_login_226.py:complete, device_registry_226.py:DeviceRegistry
- def record_login_failure:131 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:complete
- def clear_login_failures:151 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:complete
- def active_public_key:158 - Read only an active enrolled device's public key. <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:begin, device_login_226.py:complete, device_registry_226.py:DeviceRegistry
- def issue_session:169 <- device_login_226.py:DeviceLoginCoordinator, device_login_226.py:complete
- def validate_session:186 <- device_auth_api_226.py:build_device_auth_router, device_auth_api_226.py:validate
- def validate_bearer_session:200 - Authenticate a session without trusting a client-supplied device ID. <- device_auth_api_226.py:authorize_readonly_device_session
- def revoke_device:213
- def revoke_session:221

## backend/dhan_expiry_store.py (85 lines) Atomic owner-private persistence for verified Dhan expiry metadata.
- def save_expiry_metadata:15 <- dhan_totp_keeper.py:run_once, dhan_web_token_renew.py:_renew_unlocked
- def load_expiry_metadata:53 - Read only trusted, owner-private metadata; never infer provenance. <- dhan_renewal_health.py:renewal_health_report, dhan_renewal_scheduler.py:main, dhan_web_token_renew.py:_renew_unlocked

## backend/dhan_feed.py (475 lines) DhanHQ read-only adapter. Never submits trading orders or logs credentials.
uses: re
- def set_job:32 - Mark the current request/thread; returns a token for reset_job. <- clone_v2_gateway.py:_mark_dhan_job, clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one
- def reset_job:37 <- clone_v2_gateway.py:_mark_dhan_job, clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one
- def job:44
- def market_hours_ist:48 - 09:15-15:30 IST on a weekday (holidays are not checked: then nothing asks Dhan anyway). <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def _count_path:54 <- dhan_feed.py:_count_seed, dhan_feed.py:count
- def _count_seed:63 - B592 (owner 16 Dec, DH reset to 0 after the 10:17 update): today's counts from the saved file, so a restart keeps the day total. <- dhan_feed.py:count
- def count:84 - Add one call (or one 429) to today's count; never raises. <- auto_bot.py:delta_lines, botking-clone-web-renew.py:looks_like_token, clone_dhan_token_install_20261127.py:token_from_recovery, clone_v2_gateway.py:create_app
- class RejectDhanRedirect:127 - Never forward the Dhan access-token/client-id headers to a redirect. <- dhan_feed.py:direct_dhan_https_opener, test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def redirect_request:129 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def direct_dhan_https_opener:133 - TLS-verified, direct Dhan API transport; ignore proxy variables. <- dhan_feed.py:DhanFeed, dhan_feed.py:__init__, test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- class DhanFeedError:139 <- dhan_feed.py:DhanFeed, dhan_feed.py:__init__, dhan_feed.py:_batch_market_quote, dhan_feed.py:_post
- class DhanRateLimitError:143 - Provider throttled requests; callers must not retry immediately. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanLocalPacingError:147 - Local option pacing, not an upstream quota rejection. <- dhan_feed.py:DhanFeed, dhan_feed.py:_option_slot
- class DhanCooldownError:154 - An already-active quota cooldown; do not extend it on each caller. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanPhoneBlocked:161 - B603: in market hours a phone request is answered from the server's bank, never by a new Dhan call. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanUpstreamError:166 - Allowlisted upstream classification; never store raw HTTP/body/token. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def safe_detail:182 - Short diagnostic for the owner: keeps codes and words, drops anything that looks like a token or a long id. <- dhan_feed.py:DhanUpstreamError, dhan_feed.py:__init__
- def _error_fields:191 - errorCode/errorMessage/errorType from a Dhan error body; '' when it is not JSON. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanFeed:202 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:provider, server.py:create_app, server.py:dhan_index_ltp_batch
- def urgent_quote:240 - B352: same read-only quote call, but it is not refused by the shared 30 s cooldown and a 429 on it does not extend that cooldown.
- def _post:252 <- dhan_feed.py:DhanFeed, dhan_feed.py:_batch_market_quote, dhan_feed.py:historical, dhan_feed.py:intraday
- def batch_ltp:348 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one, dhan_feed.py:DhanFeed, dhan_feed.py:ltp
- def batch_quote:351 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_poll_once, dhan_feed.py:DhanFeed, dhan_feed.py:urgent_quote
- def _batch_market_quote:354 - Fetch multiple instruments in one read-only request. <- dhan_feed.py:DhanFeed, dhan_feed.py:batch_ltp, dhan_feed.py:batch_quote
- def ltp:394 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context, server.py:create_app, server.py:dhan_ltp
- def intraday:397 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def historical:402 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_daily
- def _option_slot:409 - B553: reserve the next 1-per-3 s option slot and wait for it (outside the lock) when it is <= 3.5 s away. <- dhan_feed.py:DhanFeed, dhan_feed.py:option_chain, dhan_feed.py:option_expiries
- def option_expiries:421 - Read-only broker-listed expiry dates, not guessed calendar expiries. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_expiries, server.py:create_app, server.py:dhan_option_expiries
- def option_chain:446 - Read-only Dhan option-chain request; no broker fallback or order routing. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, server.py:create_app, server.py:dhan_option_chain

## backend/dhan_futures_master.py (81 lines) Parse official Dhan DETAILED instrument CSV into unverified FUT candidates.
- def futures_candidates_from_dhan_detailed:16
- def futures_master_readiness:73 - Static diagnostics. Never set master_verified or signal_eligible.

## backend/dhan_option_metrics.py (131 lines) Fail-closed Dhan CE/PE open-interest metrics; never infer missing data.
- class OptionMetricsUnavailable:5 <- dhan_option_metrics.py:_oi, dhan_option_metrics.py:calculate_option_metrics, dhan_option_metrics.py:listed_atm_window
- def _oi:9 <- dhan_option_metrics.py:calculate_option_metrics, dhan_option_metrics.py:listed_atm_window
- def calculate_option_metrics:18 - Require a complete strike-by-strike Dhan chain before computing metrics. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, server.py:create_app, server.py:dhan_option_chain
- def listed_atm_window:60 - Return the listed strikes around spot (ATM plus `wings` each side; B303: up to 10), or fail closed. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, server.py:create_app, server.py:dhan_option_chain

## backend/dhan_registry.py (53 lines) Strict read-only Dhan Equity Registry loader.
uses: re
- def load_dynamic_instruments:16

## backend/dhan_renewal_health.py (24 lines) Read-only, secret-free renewal eligibility for the Clone gateway.
uses: dhan_expiry_store, dhan_renewal_policy
- def renewal_health_report:11 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:renewal_health

## backend/dhan_renewal_inspect.py (37 lines) Read-only Dhan renewal scheduler inspection; no secrets or network requests.
- def inspect:14 - Produce a non-sensitive decision for operator monitoring. <- dhan_renewal_inspect.py:main
- def main:25 <- clone_signal_runner.py:_run_marked

## backend/dhan_renewal_policy.py (42 lines) Safe, offline Dhan renewal eligibility checks.
- def renewal_decision:13 - Return a conservative renewal plan without attempting authentication. <- dhan_renewal_health.py:renewal_health_report, dhan_renewal_inspect.py:inspect, dhan_renewal_scheduler.py:scheduled_decision, dhan_web_token_renew.py:_renew_unlocked

## backend/dhan_renewal_scheduler.py (94 lines) Fail-closed expiry scheduler for Dhan Web token rotation.
uses: re
- def scheduled_decision:20 <- dhan_renewal_scheduler.py:main
- def main:30 <- clone_signal_runner.py:_run_marked
- def _http_detail:79 - B467: HTTP status + Dhan's short error text (long token-like strings removed) so a refused renewal can be diagnosed. <- dhan_renewal_scheduler.py:main

## backend/dhan_token_expiry.py (26 lines) Strict, offline parsing of Dhan profile token validity timestamps.
- def parse_profile_expiry:12 <- dhan_totp_keeper.py:check_profile, dhan_web_token_renew.py:_renew_unlocked

## backend/dhan_totp_keeper.py (353 lines) B531 (owner 11 Dec): Dhan token keeper - the server makes its own fresh Dhan token every day.
uses: dhan_expiry_store, dhan_token_expiry, re
- def totp_code:55 - RFC 6238 (SHA1, 30 s, 6 digits) from a base32 secret; spaces/lowercase tolerated. <- dhan_totp_keeper.py:generate_token
- def _clean:68 - Short, secret-free error text: long token-like strings and the given secrets removed. <- deep_record.py:DeepRecord, deep_record.py:_clean, deep_record.py:write, dhan_totp_keeper.py:check_profile
- def _opener:78 <- dhan_feed.py:DhanFeed, dhan_feed.py:_post, dhan_totp_keeper.py:check_profile, dhan_totp_keeper.py:generate_token
- def check_profile:82 - Dhan's own answer for this token. kind: ok | invalid | wrong_account | unreachable. <- dhan_totp_keeper.py:run_once
- def generate_token:111 - Dhan's PIN + TOTP token call. Returns (token or None, info dict without secrets). <- dhan_totp_keeper.py:run_once
- def _atomic_write:142 <- dhan_totp_keeper.py:main, dhan_totp_keeper.py:run_once
- def _read:159 <- dhan_totp_keeper.py:run_once, dhan_ws.py:WS, dhan_ws.py:recv, history_bank.py:HistoryBank
- def _load_json:167 <- dhan_totp_keeper.py:run_once
- def _hours_left:176 <- dhan_totp_keeper.py:run_once
- def ends_in_market:188 - B610: True when it is Mon-Fri 08:00-09:00 IST and the token ends today between now and 15:45 IST, so the fresh token is made <- dhan_totp_keeper.py:run_once
- def totp_only_refusal:203 - B616: True when Dhan's refusal names the TOTP code and not the PIN (a bad code, not wrong secrets). <- dhan_totp_keeper.py:run_once
- def secrets_fingerprint:209 - Changes whenever the owner re-runs the installer; reveals nothing about the secrets. <- dhan_totp_keeper.py:run_once
- def run_once:218 - One keeper pass. Returns (exit_code, health dict). Never returns or prints a secret. <- dhan_totp_keeper.py:main
- def _owner:304 <- dhan_totp_keeper.py:main
- def main:312 <- clone_signal_runner.py:_run_marked

## backend/dhan_web_token_renew.py (173 lines) Renew an active Dhan Web token, then atomically replace the provisioned token.
- class RejectRenewalRedirect:21 <- dhan_web_token_renew.py:direct_renewal_open
- def redirect_request:22 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def direct_renewal_open:25
- def request_json:34 <- dhan_web_token_renew.py:_renew_unlocked
- def _renew_unlocked:43 <- dhan_web_token_renew.py:renew_web_token
- def renew_web_token:133 - Serialize all cooperating renewal processes before touching Dhan. <- dhan_renewal_scheduler.py:main, dhan_web_token_renew.py:main
- def main:152 <- clone_signal_runner.py:_run_marked

## backend/dhan_ws.py (509 lines) B440: Dhan Live Market Feed (WebSocket v2) - tick prices pushed by Dhan, no polling, no 429.
- def parse_packets:42 - Parse one binary WebSocket message (one or more Dhan packets) into `store`; returns the number of packets read. <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def delta_tick:104 - B608 (owner 17 Dec, shadow only): classify the volume traded since the last full packet as buy (price at/above the previous ask) <- dhan_ws.py:parse_packets
- def delta_view:146 - B608: {"lean": +1/-1/0, "d5": delta of the last `mins` minutes (whole ones + the current), "v5": their volume, "cum": day delta} <- clone_v2_gateway.py:auto_delta, clone_v2_gateway.py:create_app
- def _set_px:164 <- dhan_ws.py:parse_packets
- class FeedDisconnect:170 <- dhan_ws.py:LiveFeed, dhan_ws.py:WS, dhan_ws.py:__init__, dhan_ws.py:_read
- class WS:175 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _read:197 <- dhan_totp_keeper.py:run_once, dhan_ws.py:WS, dhan_ws.py:recv, history_bank.py:HistoryBank
- def send:206 <- clone_signal_runner.py:telegram_loop, dhan_ws.py:LiveFeed, dhan_ws.py:WS, dhan_ws.py:_prune
- def recv:222 - Next data message (bytes or str). Answers pings itself; raises FeedDisconnect on close. <- dhan_ws.py:LiveFeed, dhan_ws.py:WS, dhan_ws.py:__init__, dhan_ws.py:_read
- def close:251 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def market_hours:263 <- dhan_ws.py:LiveFeed, dhan_ws.py:_note_down, dhan_ws.py:_run
- def core_hours:269 - 09:15-15:30 IST on a weekday: the part of the day when a 10 s silence means the feed is broken. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line, dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def silence_limit:276 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def stale_subs:280 - B572: subscribed contracts with no tick for `age` s (or none since they were subscribed `age` s ago), oldest first, at most `cap`. <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- class LiveFeed:293 - wants() -> iterable of (seg, sid) to keep subscribed; creds() -> (client_id, token). <- clone_v2_gateway.py:create_app
- def reconnect:308 - B572: ask the loop to drop and re-open the connection (the 09:10-09:14 check uses it); never blocks. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_preopen_check
- def fresh:313 - Last price of one instrument if it arrived within max_age seconds, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_px, clone_v2_gateway.py:ws_px_live, v3_server_desk.py:super_five_rows
- def row:320 <- clone_v2_gateway.py:bank_px, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:live_oi_write
- def status:324 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def start:335 <- clone_signal_runner.py:main, clone_signal_runner.py:stock_refresh_bg, clone_v2_gateway.py:_loop, clone_v2_gateway.py:_start_mem_profile
- def _off:340 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _subscribe:343 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _prune:356 - B603 (owner 17 Dec): an instrument no longer wanted for UNSUB_HOLD_S (5 min) is unsubscribed and its row dropped, so the <- dhan_ws.py:LiveFeed, dhan_ws.py:_run, history_bank.py:HistoryBank, history_bank.py:tick
- def _resubscribe:390 - B572: unsubscribe + subscribe again the given (already subscribed) contracts so Dhan sends them afresh. <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _note_down:404 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _note_up:409 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _run:418
- def snapshot:501 - Small JSON for the runner / report: status + every fresh row. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build

## backend/filter18.py (193 lines) B299 '18 फ़िल्टर' lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five/scanner code).
uses: oi_lock
- def _num:30 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def _sign:34 <- filter18.py:compute
- def sessions:38 - -> (today_bars_up_to_now, prev_session_bars) from [t,o,h,l,c,v] 1m bars (t = epoch seconds). <- filter18.py:compute
- def levels:50 <- filter18.py:compute, main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot
- def compute:58 - -> dict of indicator votes + totals. Every vote is +1 / -1 / 0 or None (no data). <- filter18.py:Filter18Lock, filter18.py:update
- class Filter18Lock:117 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, server_report.py:build
- def _blank:126 <- filter18.py:Filter18Lock, filter18.py:update, oi_lock.py:OiLock, oi_lock.py:update
- def _load:129 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _write:139 <- filter18.py:Filter18Lock, filter18.py:update, oi_lock.py:OiLock, oi_lock.py:_archive
- def update:149 - Call after each chain reading. Returns True when `name` was locked now. <- analysis_reports.py:presentation_result, auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_one
- def snapshot:178 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build
- def score:183 - -> (hits, total): locks with a lean whose close moved the same way as the lock price. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, oi_lock.py:summary_lines

## backend/filter_lab.py (219 lines) B318 filter lab (shadow mode, never trades, never changes the phone's 17 filters).
- def category_agreement:26 - votes = [[name, vote], ...]. Returns (direction +1/-1/0, categories agreeing, {category: +1/-1/0}). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def _day:48 <- filter_lab.py:Lab, filter_lab.py:orb_vote, filter_lab.py:pdhl_vote, filter_lab.py:step
- def orb_vote:52 - +1 / -1 when price is beyond the first 15-minute range of today, 0 inside it, None before 09:30 or without data. <- filter_lab.py:Lab, filter_lab.py:step
- def pdhl_vote:65 - +1 above the previous trading day's high, -1 below its low, 0 between; None without a previous day. <- filter_lab.py:Lab, filter_lab.py:step
- def resample5:80 <- filter_lab.py:Lab, filter_lab.py:step
- def adx:95 - Wilder ADX on 5m bars; None with fewer than 2n+1 bars. <- filter_lab.py:Lab, filter_lab.py:step
- def wilder:107 <- filter_lab.py:adx
- class Lab:131 <- server_report.py:build
- def save:144 <- clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app, filter_lab.py:Lab, filter_lab.py:resolve
- def step:155 - Record one sample (at most one per name per 5 minutes) and resolve old ones. votes5 = [[filter, vote], ...]. <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def resolve:171 <- filter_lab.py:Lab, filter_lab.py:step, main.py:app_main, main.py:dashboard_hist_agreement
- def summary:185 - Per filter: directional votes, hits, hit-rate; plus the 4-category gate and an ADX split. Plain Hindi lines. <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report

## backend/futures_context.py (59 lines) Strict, no-network Futures contract + Dhan LTP context adapter.
- def select_verified_future:11 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context
- def normalize_futures_ltp:40 - Return only source LTP context; no invented OI, volume, direction. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context

## backend/history_bank.py (199 lines) B297 history bank (server only; pure Python + gzip files; reads the runner's own private files, never calls Dhan, never places an order).
- def _read:27 <- dhan_totp_keeper.py:run_once, dhan_ws.py:WS, dhan_ws.py:recv, history_bank.py:HistoryBank
- def _atomic:35 <- history_bank.py:HistoryBank, history_bank.py:_save_candles, history_bank.py:tick, oi_timeline.py:OiTimeline
- def _compact_boxes:51 <- history_bank.py:HistoryBank, history_bank.py:tick
- def _compact_chains:70 <- history_bank.py:HistoryBank, history_bank.py:tick
- def _compact_scanner:87 <- history_bank.py:HistoryBank, history_bank.py:tick
- class HistoryBank:96 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_history_bank, server_report.py:build
- def day_path:103 <- history_bank.py:HistoryBank, history_bank.py:_prune, history_bank.py:get, history_bank.py:tick
- def candle_path:106 <- history_bank.py:HistoryBank, history_bank.py:_prune, history_bank.py:_save_candles, history_bank.py:get
- def tick:109 - Write every slot that is due and not yet written today. Returns the list of slot keys written. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:main, clone_signal_runner.py:oi_loop
- def _save_candles:146 <- history_bank.py:HistoryBank, history_bank.py:tick
- def _prune:160 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run, history_bank.py:HistoryBank, history_bank.py:tick
- def days:172 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_history_bank, history_bank.py:HistoryBank, history_bank.py:stats
- def get:178 <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:agreement_detail, analysis_quality.py:candle_provenance_diagnostic, analysis_reports.py:AnalysisAudit
- def stats:184 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_history_bank, history_bank.py:summary_lines
- def summary_lines:194 <- server_report.py:build

## backend/journal_stats.py (85 lines) B484: time-of-day / hold-time / premium / early-move / verdict statistics from the auto-bot journal (read-only; uses the journal the report already loaded).
- def _trades:9 <- journal_stats.py:lines
- def _row:29 <- journal_stats.py:lines
- def lines:33 <- main.py:app_main, main.py:build, main.py:doctor_card_host, server_report.py:build

## backend/market_flow.py (864 lines) B401: "पैसा कहाँ लगा" recorder (shadow only, read-only; never trades).
- def _num:19 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def window_money:23 - (call_money, put_money, call_oi, put_oi) over the centre seven strikes; None when the window is missing. <- market_flow.py:make_row
- def make_row:49 <- market_flow.py:Recorder, market_flow.py:tick
- def strike_window:67 - Compact per-strike copy of the centre (2*half+1) strikes: [strike, call OI, call price, put OI, put price]. The window slides with the price, <- market_flow.py:make_row
- def _common:86 - Call/put OI and money summed over the strikes present in BOTH rows (None when fewer than 3 are shared); falls back to the stored sums for rows without a window. <- market_flow.py:flow
- def append:108 - Append rows; trim the file to the last KEEP_LINES lines about once an hour. <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:quality_check, analysis_reports.py:complete_filter_rows, app_prefs.py:_value
- def archive_days:129 - Copy the recorder rows of every FINISHED day (before today, or today after 15:31 IST) into arch_dir/YYYY-MM-DD.jsonl.gz, once. Old files beyond ARCHIVE_KEEP_DAY <- clone_signal_runner.py:box_publish
- def load_archive:178 - {day 'YYYY-MM-DD': {name: [rows oldest first]}} from the archive files (empty when there are none). <- sim_bot.py:World, sim_bot.py:__init__
- def load:202 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def _at:217 - Latest row at or before t. <- market_flow.py:flow, market_flow.py:outcomes
- def side_state:236 - One option side over the span -> score for 'money goes UP' (+) or DOWN (-), and a plain label. <- market_flow.py:flow
- def flow:259 - The money verdict for one name. Futures are the master (price + open interest), the option window is the map. <- auto_bot.py:AutoBot, auto_bot.py:_flow, clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app
- def trade_view:287 - Verdict seen from a trade of direction d (+1 CE / long, -1 PE): FAVOUR (>=2), ADVERSE (<=-2), else NEUTRAL; s = signed score. <- auto_bot.py:AutoBot, auto_bot.py:_flow, clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app
- def _rc_match:304 <- market_flow.py:recent
- def _rc_add:311 <- market_flow.py:recent
- def recent:324 - Rows of one name (last ~30 min) from the recorder file. <- clone_v2_gateway.py:auto_flow, clone_v2_gateway.py:create_app
- def outcomes:373 - Hit rate of the verdict: share of BULL/BEAR calls where price went that way over the next `horizon` seconds. <- market_flow.py:report_lines
- def report_lines:397 <- server_report.py:build
- class Recorder:420
- def tick:425 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:main, clone_signal_runner.py:oi_loop
- def due:442 - Names whose last refresh is older than `age` seconds (oldest first, at most `limit`). `last` maps name -> last refresh time (missing = never). <- clone_signal_runner.py:move_study_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- def write_priority:449 - The bot tells the data runner which names matter right now: names with an open / waiting trade ('open') and the chosen shortlist ('pool'). <- clone_v2_gateway.py:auto_priority, clone_v2_gateway.py:create_app
- def read_batch:458 - B442: the batch of other shares the bot compares next ([] when none / old file). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh, clone_v2_gateway.py:create_app
- def read_priority:469 <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh, clone_v2_gateway.py:create_app
- def write_want:484 - Add one name to the want list (older wants are dropped). Never raises. <- clone_v2_gateway.py:auto_want, clone_v2_gateway.py:create_app
- def read_want:502 - name -> asked-at, only wants younger than max_age (newest first order not guaranteed). <- clone_signal_runner.py:oi_loop, clone_signal_runner.py:order_lane_loop
- def live_state:518 - samples = [(t, price, oi)...] oldest first. -> {"t","px","oi"} plus "buildup","fo" when a baseline 6-20 min old exists and both moved enough. <- market_flow.py:LiveFut, market_flow.py:flush
- class LiveFut:538 - Keeps a short ring of (time, futures price, OI) per name and publishes the current state of every name to fut-live.json (at most every 5 s). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_fut_take, clone_v2_gateway.py:paper_fast_once
- def add:546 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:main
- def flush:561 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def read_live:579 - name -> live state, only for names whose last sample is younger than max_age seconds. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- class TickBars:593 - Per name: the bar of the running minute from tick prices and the day's running volume; closed minutes kept (last 20). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:tick_bars_feed
- def add:605 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:main
- def _close:631 <- main.py:_yes, main.py:app_main, main.py:ask_remove_stock, market_flow.py:TickBars
- def roll:645 - Close the bars of names that had no tick since their minute ended. <- market_flow.py:TickBars, market_flow.py:flush
- def flush:653 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def read_tick_bars:667 - name -> closed tick bars, only when the file itself is fresh (the feed is running). <- clone_signal_runner.py:box_fetch_loop
- def merge_tick_bars:678 - API bars up to the first tick bar, then the tick bars. None when the tick bars do not reach the last closed minute <- clone_signal_runner.py:tick_candles_use
- def atm_window_pairs:703 - 2*half+1 (default 7) listed strikes centred on the one nearest `spot`: (atm, [(strike, (seg, sid) CE, (seg, sid) PE), ...]) or None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:opt_window_refresh
- def live_oi_entry:720 - window = (atm, pairs) from atm_window_pairs; row(seg, sid) -> feed row. Every leg needs OI, previous-day OI and a premium, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def live_o_metrics:750 - The chain-shaped metrics window_oi_change reads. <- clone_signal_runner.py:box_publish
- def live_o_on:755 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_loop
- def write_live_oi:759 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def read_live_oi:766 - name -> entry (with its "exp"), only for entries younger than max_age seconds. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_loop
- class SurgeRec:775 - ATM option volume per minute per name; a minute whose volume is >= SURGE_MULT x the average of the earlier minutes <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def add:786 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:main
- class LiveOCompare:825 - Runner side: each new chain O lean is compared with the live O lean of the same name at that moment (same side?). <- clone_signal_runner.py:box_publish
- def add:831 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:main
- def tick_bar_compare:844 - B603 item 12 (shadow check of the B564 tick candles): closed tick bars vs REST candles of the same minute (rows [epoch, o, h, l, c, ...]). <- server_report.py:_kc_line

## backend/move_study.py (224 lines) B305: move study. How far does price pull back before the main move, and how big are the swings?
- def _ts:14 <- move_study.py:by_day
- def by_day:24 <- move_study.py:study
- def samples:40 - One sample per STEP_MIN: entry = close of that minute; look HORIZON_MIN ahead. Returns dicts in % of entry. <- move_study.py:study
- def pct:66 <- move_study.py:study, move_study.py:swing_stats
- def zigzag:79 - Swings of one session: list of (direction, size_pct) where each swing ends when price turns back by thr_pct from its extreme. <- move_study.py:swing_stats
- def swing_stats:103 - Across sessions: how many swings per day, their sizes (% and points), and the share of swings of each size band. <- move_study.py:study
- def study:129 <- move_study.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def reach_share:153 - Share (0..1) of swings that reached at least `points` (linear between table rows; None when unknown). <- ticket_study.py:hint_lines, ticket_study.py:share
- def suggest:169 - SL just beyond the usual pullback (75th pct); target = typical swing (median). % of underlying. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_suggest, trade_advisor.py:option_entry
- def report_lines:176 <- server_report.py:build
- def load:193 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def due:201 <- clone_signal_runner.py:move_study_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- def run:206 - fetch(from_iso, to_iso, symbol) -> bars. Walks back in 5-day chunks (gateway limit). Returns the document. <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator

## backend/oi_backtest.py (461 lines) B293 OI-at-9:20 backtest (server only, read-only: Dhan expired/rolling options data + index spot; no orders, nothing feeds advice).
- def _num:28 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def _leg:32 <- oi_backtest.py:fetch_range, oi_backtest.py:probe_window
- def series:44 - -> {date: [(minute_of_day, oi, spot, strike)]} in time order (IST). <- oi_backtest.py:run
- def at_or_after:60 <- oi_backtest.py:analyse
- def analyse:67 - per_strike = {side:{label: series}} -> list of per-day dicts (sorted by date). <- oi_backtest.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def read_side:113
- def judge:117 - Hit counts. CE reading: more call OI = bearish (writers cap the market), less = bullish. PE reading: more put OI = bullish. <- oi_backtest.py:run
- def sign:119 <- oi_backtest.py:judge
- def _by_minute:153 <- oi_backtest.py:intraday
- def _near:157 <- oi_backtest.py:intraday, oi_backtest.py:oi_map, oi_backtest.py:spot_at
- def intraday:167 - B328 (owner, 2 Dec): does the OI change over the last 10/20/30 minutes lead the index over the next 10/20/30 minutes? <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def oi_map:177 <- oi_backtest.py:intraday
- def spot_at:185 <- oi_backtest.py:intraday
- def intraday_edges:242 - -> {(reading, w, h): (hit%, edge points, n)}. Edge = hit rate minus what a reading with NO information would score <- oi_backtest.py:intraday_lines
- def intraday_lines:260 <- oi_backtest.py:maybe_run
- def _arrow:289 <- oi_backtest.py:render
- def render:293 <- oi_backtest.py:maybe_run
- def f:303 <- auto_bot.py:study_levels, oi_backtest.py:render
- def hit:315 <- oi_backtest.py:render
- def fetch:327 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, move_study.py:run, oi_backtest.py:fetch_range
- def merge_legs:333 - Concatenate two leg dicts (lists per field); None-safe. <- oi_backtest.py:fetch_range
- def probe_window:346 - Largest window (days) that Dhan answers with OI for one ATM call; returns (window, why). <- oi_backtest.py:run
- def fetch_range:366 <- oi_backtest.py:run
- def run:385 - post(endpoint, payload) -> parsed JSON. Returns the result dict (also fine when Dhan refuses: the reason is kept). <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def maybe_run:430 - Once a day (after the close): fetch, analyse, write json + text. Returns the text lines or None when not due. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:oi_backtest_loop

## backend/oi_lock.py (189 lines) B294 OI lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five code).
- def _num:22 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def side_change:26 - -> {'ce': pct|None, 'pe': pct|None} OI change in % of the previous OI, over the listed ATM window (same rows the O box uses). <- clone_signal_runner.py:oi_loop, filter18.py:compute, main.py:app_main, main.py:option_chain_preview
- def lean_word:47 <- oi_lock.py:OiLock, oi_lock.py:update
- def minute_of:53
- class OiLock:58 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build
- def _blank:67 <- filter18.py:Filter18Lock, filter18.py:update, oi_lock.py:OiLock, oi_lock.py:update
- def _load:70 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _write:79 <- filter18.py:Filter18Lock, filter18.py:update, oi_lock.py:OiLock, oi_lock.py:_archive
- def _archive:92 <- oi_lock.py:OiLock, oi_lock.py:update
- def update:104 - Call after every chain reading. Returns the slot keys newly locked for `name`. <- analysis_reports.py:presentation_result, auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_one
- def snapshot:137 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build
- def history:141 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_oi_lock, server_feed.py:ServerAngelFeed, server_feed.py:history
- def score:150 - For one day and slot: per name, did the lean match the move from the lock price to the close? -> (hits, total, no_lean) <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, oi_lock.py:summary_lines
- def summary_lines:168 - Lines for the server report. <- server_report.py:build

## backend/oi_timeline.py (301 lines) B308 OI timeline (server only; display/study only - NEVER a vote, never read by advice code).
- def _num:28 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def _atomic:32 <- history_bank.py:HistoryBank, history_bank.py:_save_candles, history_bank.py:tick, oi_timeline.py:OiTimeline
- def _read:46 <- dhan_totp_keeper.py:run_once, dhan_ws.py:WS, dhan_ws.py:recv, history_bank.py:HistoryBank
- def lean_of:54 - Put OI building faster than call OI = bullish lean (support), the other way = bearish. <- oi_timeline.py:analyse
- def analyse:62 - rows: [[min, px, ce, pe], ...] of ONE name for one day -> dict or None. <- oi_backtest.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def calibration:93 - Rows of ONE name with a bullish % (5th value): for each reading, did the price go up 20 minutes later? -> {bucket: [n, up]}. <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def summarise:114 - {name: analyse(...)} -> compact day summary used for the 25-day table. <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- class OiTimeline:149
- def path:161 <- oi_timeline.py:OiTimeline, oi_timeline.py:_flush, oi_timeline.py:_load_day, oi_timeline.py:analyse_day
- def study_path:164 <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day, oi_timeline.py:study
- def _load_day:167 <- oi_timeline.py:OiTimeline, oi_timeline.py:record
- def _flush:174 <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day, oi_timeline.py:flush, oi_timeline.py:record
- def record:184 - Call after every chain reading of `name`. Returns True when a row was stored. <- clone_signal_runner.py:oi_loop, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def flush:210 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def _prune:214 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run, history_bank.py:HistoryBank, history_bank.py:tick
- def study:222 <- move_study.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def analyse_day:226 - Analyse one finished day once and append it to the study file. -> summary or None. <- oi_timeline.py:OiTimeline, oi_timeline.py:tick
- def tick:254 - Housekeeping: flush; after 15:45 IST on a weekday analyse today (once). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:main, clone_signal_runner.py:oi_loop
- def report_lines:265 - Lines for the server report: today's coverage + the 25-day table of how the 9:20 lean did. <- server_report.py:build

## backend/option_evidence_cache.py (83 lines) Bounded, in-process, read-only handoff of validated option metrics.
- class OptionEvidenceCache:12 <- server.py:create_app
- def put:24 <- main.py:app_main, main.py:fetch_market_data_uncached, main.py:fetch_news, server.py:create_app
- def latest:55 - Return exact requested expiry when provided; legacy latest otherwise. <- server.py:botking_read_only_assessment, server.py:create_app
- def _prune:79 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run, history_bank.py:HistoryBank, history_bank.py:tick

## backend/option_underlying_status.py (44 lines) Fail-closed, request-free PCR underlying diagnostics for BOT KING.
uses: re
- def option_underlying_status:11 - Return only instrument mapping information, not a market availability claim. <- option_underlying_status.py:summarize_underlyings, server.py:botking_option_underlying_status, server.py:create_app
- def summarize_underlyings:33 - Bounded summary of a set of names, never an implicit chain scan.

## backend/pin_login.py (195 lines) B287 mobile + 6-digit PIN login (server only; pure Python + one JSON file; no network, no orders).
- class PinLocked:28 <- pin_login.py:PinVault, pin_login.py:login
- class PinInvalid:34 <- pin_login.py:PinVault, pin_login.py:set_pin
- def clean_mobile:38 <- pin_login.py:PinVault, pin_login.py:login, pin_login.py:remove_mobile, pin_login.py:set_pin
- def clean_pin:47 <- pin_login.py:PinVault, pin_login.py:login, pin_login.py:set_pin
- def _skey:52 <- pin_login.py:PinVault, pin_login.py:check, pin_login.py:login
- def _mid:56 <- pin_login.py:PinVault, pin_login.py:login, pin_login.py:remove_mobile, pin_login.py:set_pin
- def _kdf:60 <- pin_login.py:PinVault, pin_login.py:login, pin_login.py:set_pin
- class PinVault:64 <- clone_v2_gateway.py:create_app
- def _load:76 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:86 <- auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_night_step, auto_bot.py:_pool_step
- def set_pin:100 - Master action: create or reset a PIN. A reset signs that mobile's sessions out. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_set
- def login:117 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_login
- def check:156 - Valid enabled session key -> its record, else None. <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def listing:173 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_list, clone_v2_gateway.py:device_set, clone_v2_gateway.py:pin_revoke
- def revoke:179 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_revoke
- def remove_mobile:186 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_revoke

## backend/provider_gateway.py (52 lines) Offline-only provider state gateway, separate from legacy Angel One routes.
- class SourceState:13
- class SourceRequest:20
- def create_provider_app:27
- def require_owner:32
- def select:37 <- main.py:add_option_symbol, main.py:app_main, main.py:change_language, main.py:change_watch
- def capabilities:47

## backend/provider_router.py (55 lines) Provider-neutral, credential-free market data routing decisions.
- class ProviderState:17 <- provider_gateway.py:create_provider_app, provider_gateway.py:select
- def choose_source:30 - Select a fresh, verified source or return an explicit unavailable result. <- provider_gateway.py:create_provider_app, provider_gateway.py:select

## backend/server.py (1186 lines) Single-file monolithic BOT KING gateway v2.3.0
uses: assessment_filter_adapter, dhan_feed, dhan_option_metrics, dhan_registry, market_feed, option_evidence_cache, option_underlying_status, re, shared_quote_lane
- class Login:72
- class Symbol:79
- class History:83
- class DhanIntradayRequest:130
- class SelectedEquityBatchRequest:137
- class Options:141
- class DhanOptionChainRequest:146
- class OptionHistory:150
- def create_app:156
- def valid_dhan_expiry:168 <- server.py:create_app, server.py:dhan_status
- def persist_dhan_session:177 - Optional owner-only storage; fail closed if durable storage fails. <- server.py:create_app, server.py:dhan_callback
- def lifespan:214
- def expire_idle:215 <- server.py:create_app, server.py:lifespan
- def ingest_quotes:233 <- server.py:create_app, server.py:lifespan
- def invalid_request:269
- def body_limit:273
- def clear:288 <- analysis_reports.py:AnalysisAudit, analysis_reports.py:reset, auto_bot.py:AutoBot, auto_bot.py:_fstat
- def authorized:294 <- clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:auto_config_get
- def run:303 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def dhan_credentials:328 <- server.py:create_app, server.py:dhan_callback, server.py:dhan_start
- def dhan_start:336
- def dhan_callback:362
- def dhan_market_token:423 - Use a non-expired consent token, otherwise a provisioned read-only token. <- server.py:create_app, server.py:dhan_index_ltp_batch, server.py:dhan_intraday, server.py:dhan_ltp
- def dhan_status:451
- def dhan_instrument_search:482 - Search staged Dhan NSE equity mappings without requesting market data.
- def botking_option_underlying_status:496 - Mapping-only diagnostic. NO option-chain request or entitlement claim.
- def dhan_option_expiries:508 - Authenticated, read-only broker-listed option expiries.
- def dhan_option_chain:536 - Dhan-only read-only option metrics; never certify live trading signals.
- def dhan_index_ltp_batch:587 - One read-only provider request for three verified index instruments.
- def dhan_ltp:633 - Read-only paired quotes for Dhan instrument-master-verified IDs.
- def dhan_selected_ltp_batch:675 - One request for ONLY selected staged NSE equities (1..70, never the full registry).
- def botking_read_only_assessment:730 - Fail-closed four-factor evidence until an actual Oracle producer exists.
- def botking_server_readiness:776 - Authenticated, sanitized Oracle collector readiness; orders remain OFF.
- def botking_snapshot:813
- def dhan_ltp_batch:830 - One read-only Dhan request for the verified equity watchlist.
- def history_singleflight:907
- def guarded:909
- def persist_candle_cache:968 <- server.py:create_app, server.py:dhan_intraday
- def cached_candles:996
- def dhan_intraday:1016 - Read-only historical candles; reject unverifiable and malformed responses.
- def health:1115 <- v3_onepass_root_cause_audit_20261124.py:main
- def login:1127 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_login
- def ping:1157
- def logout:1163
- def history:1170 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_oi_lock, server_feed.py:ServerAngelFeed, server_feed.py:history
- def expiries:1174 <- server_feed.py:ServerAngelFeed, server_feed.py:expiries
- def options:1178
- def option_history:1182 <- server_feed.py:ServerAngelFeed, server_feed.py:option_history

## backend/server_cards.py (73 lines) B304 server-driven cards (display only). The SERVER builds ready-made blocks (title, coloured lines, a few whitelisted buttons) from
- def _money:9 <- server_cards.py:build
- def _col:13 <- main.py:app_main, main.py:pick_dialog, server_cards.py:build
- def build:17 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def _hm:35 <- arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line, server_report.py:_dh_line
- def _lk:38 <- server_cards.py:build

## backend/server_doctor.py (355 lines) B318 server doctor: checks the server every minute in market hours, repairs what it safely can by itself and keeps a visible log.
- def _read:28 <- dhan_totp_keeper.py:run_once, dhan_ws.py:WS, dhan_ws.py:recv, history_bank.py:HistoryBank
- def ram_info:36 - B322: server memory / disk / biggest processes from /proc (read-only; empty dict when /proc is not available). <- server_doctor.py:Doctor, server_doctor.py:ram_lines, server_doctor.py:step, server_report.py:build
- def ram_lines:95 <- server_report.py:build
- def cpu_net_raw:109 - B326: (cpu_idle_ticks, cpu_total_ticks, net_bytes_rx_tx) from /proc; None parts when unreadable. <- server_doctor.py:Doctor, server_doctor.py:step
- def _p95:132 <- server_doctor.py:Doctor, server_doctor.py:load_lines
- def daily_backup:142 - B326: once a day after the close, copy the learning data (*.json / *.json.gz of the private + runtime folders; never anything that looks <- server_doctor.py:Doctor, server_doctor.py:step
- def _stamp:175 <- server_doctor.py:Doctor, server_doctor.py:_log
- def _age:179 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- class Doctor:189 <- clone_signal_runner.py:doctor_loop, server_report.py:build
- def _log:199 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _save:202 <- auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_night_step, auto_bot.py:_pool_step
- def _request:211 <- server_doctor.py:Doctor, server_doctor.py:step
- def step:223 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def lines:332 - Plain Hindi lines for the server report. <- main.py:app_main, main.py:build, main.py:doctor_card_host, server_report.py:build
- def load_lines:343 <- server_doctor.py:Doctor, server_doctor.py:lines

## backend/server_paper_positions.py (857 lines) B244 server-side PAPER position manager (hold / sell / stop-loss / target).
- def estimate_costs:28 - Estimated total cost (brokerage + STT + exchange + SEBI + stamp + GST + slippage guess) of a CLOSED paper position. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_close
- def entry_window:62 - IST time-window label for an epoch timestamp (general market-hours table; same table as the phone). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:open_option
- class PaperEngine:73 <- clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def _load:88 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:101 <- auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_night_step, auto_bot.py:_pool_step
- def _num:114 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def _fin:118 - B583: a P&L figure may be negative (_num is for prices/times and rejected every losing net_pnl, so a losing trade counted GROSS). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_today_net, server_paper_positions.py:report
- def open_positions:122 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:auto_position, clone_v2_gateway.py:auto_px_src
- def _invested:126 - Rupees held in one open position: bought fills minus what was sold back (partial profit). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:invested_now, server_paper_positions.py:orders
- def invested_now:135 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_track_peak, server_paper_positions.py:capital_view
- def _track_peak:138 - B326 (owner 02 Dec): remember the highest capital in open trades at one moment, today and overall. Called on every price tick and open. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:capital_view, server_paper_positions.py:observe, server_paper_positions.py:open_option
- def capital_view:155 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:orders
- def _today_net:162 - Closed paper P&L (net of estimated costs) of the current IST day. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:digest_write, server_paper_positions.py:PaperEngine, server_paper_positions.py:_check_daily_loss
- def _settings_file:171 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:get_settings, server_paper_positions.py:set_settings
- def get_settings:174 - B298: owner settings saved from the app (file wins; else the old environment variables). daily_loss 0 = no limit. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_settings_get, server_paper_positions.py:PaperEngine, server_paper_positions.py:_square_off_due
- def set_settings:196 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_settings_set
- def daily_loss_limit:211 - B295/B298: rupees per day (app setting, else BOTKING_PAPER_DAILY_LOSS). None = no limit. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_check_daily_loss, server_paper_positions.py:heartbeat
- def _check_daily_loss:216 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:open, server_paper_positions.py:open_option
- def open:221 <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def open_option:253 - B249: paper BUY of ONE option contract with optional averaging levels. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option, sim_bot.py:World, sim_bot.py:open
- def pending_positions:345 <- clone_v2_gateway.py:auto_pending, clone_v2_gateway.py:create_app, server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending
- def _day_end:348 - B303: a waiting entry lapses at 15:30 IST of the day it was placed. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:open_option
- def open_instruments:355 <- clone_v2_gateway.py:_ws_wants, clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_fast_once
- def cancel_pending:360 - B365: lapse ONE waiting entry (the auto-bot drops a pullback order that did not fill in time). False when it is not pending any more.
- def set_limit:371 - B383: move the waiting price of ONE pending entry (the auto-bot follows a dip that stopped short of its first price). Stop / levels / target must stay on their  <- clone_v2_gateway.py:auto_reprice, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def _cancel:390 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:cancel_pending, server_paper_positions.py:close
- def _trigger_pending:395 - B303: fill waiting entries whose premium reached the owner's price (fill at the better of price/limit); lapse old ones. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def _close:421 <- main.py:_yes, main.py:app_main, main.py:ask_remove_stock, market_flow.py:TickBars
- def set_tag:440 - B498: a short label on a position (the bot marks straight / inverted trades); display only. <- clone_v2_gateway.py:auto_tag, clone_v2_gateway.py:create_app
- def edit_levels:448 - B255: edit the PROTECTION of an open position (stop, target, averaged stop/target, averaging levels). <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_drop_levels, clone_v2_gateway.py:auto_edit_stop, clone_v2_gateway.py:create_app
- def close:507 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def observe:524 - Feed last prices; closes positions that crossed stop or target. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_poll_once, main.py:app_main
- def _review_target:577 - B474 (owner 09 Dec, from the exit research): reaching the target does not sell. The stop is raised to lock 70% of the gain, the target moves one more <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def _square_off_due:596
- def set_carry:599 - B397: per-trade overnight choice. True = keep to the next day, False = square off at 15:15, None = follow the global setting. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_carry
- def set_guard:611 - B402: per-trade switch of the money guard (manual trades: warnings then exit). False = off for this trade; True / None = on. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_carry
- def _square_off_window:623 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_square_off_due, server_paper_positions.py:observe
- def _book_partial:628 - B304: once price has covered `partial_pct` of the way from the entry to the target, sell the smaller half of the lots <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def _work_levels:651 - Fill averaging levels the premium has reached (at the level price); drop expired ones. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def price_age:674 - B305: seconds since the OLDEST last price among open/waiting symbols (None when none open). A big number = SL/target are blind. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, server_paper_positions.py:PaperEngine, server_paper_positions.py:heartbeat
- def heartbeat:683 <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_heartbeat
- def window_stats:703 - Measured outcomes of CLOSED paper trades by entry time-window (informational, owner's own data). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:state
- def state:718 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state
- def _bucket:725 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_today_net, server_paper_positions.py:_track_peak, server_paper_positions.py:report
- def report:735 - Per IST day / ISO week / month: trades, wins, losses, stop-loss/target counts, net P&L, best and worst trade. <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report
- def orders:765 - B272: every order of one IST day (default today) plus all still-open ones, newest first, each with a plain status: <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_book, clone_v2_gateway.py:paper_cards
- def events:809 - Positions closed after `since` (stop-loss / target / manual), oldest first, so the phone can show them at once. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_events
- def scenarios:819 - B250 single source of truth for the rupee view of an option BUY with averaging.
- def row:845 <- clone_v2_gateway.py:bank_px, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:live_oi_write

## backend/server_report.py (1514 lines) B276: one-call plain-text server report for the phone's "सर्वर रिपोर्ट" button (read-only; never contains a token or key).
uses: app_status, arm_watch, auto_bot, call_stats, data_digest, deep_record, filter18, filter_lab, history_bank, journal_stats, market_flow, move_study, oi_lock, oi_timeline, re, server_doctor, trade_advisor, v3_equity_session_calendar
- def _json:16 <- data_digest.py:ages, data_digest.py:feed_line, data_digest.py:read, data_digest.py:write
- def _age:24 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- def _hm:31 <- arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line, server_report.py:_dh_line
- def _sys_hist:35 - B576: RAM / swap / process-size history (ram-hist.jsonl, one sample per 5 min written by the runner) -> today's min / max / restarts. <- server_report.py:build
- def _days_update:88 - B576: bk2-days.json keeps one summary per day (tracks + RAM/bank) so the report can print the last 5 days side by side. <- server_report.py:build
- def build:121 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def check:135 <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def safe_line:730 - B582: nothing that looks like a key, token, PIN, password or cloud id leaves the server in the copied report. <- server_report.py:code_text
- def _sv_line:738 - B582: the Settings server slip, read directly (no GitHub round trip): services, uptime, load, free RAM, swap, disk. <- server_report.py:code_text
- def _today0:784 <- server_report.py:_cs_line, server_report.py:_ep_line
- def _jsonl_today:788 <- server_report.py:_cs_line, server_report.py:_ep_line
- def _ws2_line:803 - B603 item 18: both live-feed connections - connected, subscriptions, reconnects, down time, dropped (unsubscribed) strikes,
- def one:814 <- data_digest.py:_pre_code, server_report.py:_ws2_line
- def _tr_line:823 - B603 item 15: freshness of each data tier - T1 open trades (tick age), T2 indices + open + shortlist (chain age, every ~40 s),
- def _cs_line:845 - B603 item 16: chain-loop stalls today (no chain saved for 90 s+ in market hours): when and how long.
- def _ep_line:855 - B603 item 14: every entry today - time, name, price age at entry (s) and tier (t2 = index / open / shortlist, t3 = the rest).
- def _kc_line:866 - B603 item 12 (shadow): the B564 1-minute candles made from live ticks vs Dhan's REST candles of the same minutes -
- def _pc_line:890 - B603 item 10: live PCR (put OI / call OI) over each index's +-10 strikes from the live feed - for reading, not a vote. <- server_report.py:_b603_lines
- def _b603_lines:899 <- server_report.py:code_text
- def _dh_line:913 - B586 S5: today's real Dhan REST calls per lane (q quote, c candles, ch chain) /their 429s, requests answered from live ticks (ws), <- server_report.py:code_text
- def _up_rows:938 - B592: today's installs from the updater's history (how = force: phone/doctor update_now, live-ok: urgent commit, timer: normal). <- server_report.py:_rs_line, server_report.py:_up_line
- def _who:954 <- server_report.py:_one, server_report.py:_up_line
- def _up_line:963 <- server_report.py:code_text
- def _one:967 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step, server_report.py:_up_line
- def _rs_line:976 - B592: WHEN the gateway / runner restarted today (pid changed between two 5-min samples) and why: upd = an install in that gap, <- server_report.py:_sys_hist
- def _ch_line:1016 - B592: age of the index option chains the server holds (NIFTY / BANKNIFTY / SENSEX) - the phone's own chain is a different copy. <- server_report.py:code_text
- def _tk_line:1044 - B592: the Dhan token as the B531 keeper last saw it (no token in the file or the line). <- server_report.py:code_text
- def _er_line:1060 - B592: server-side error kinds right now / today: data-lane errors (cy minute cycle, sr futures refresh), Dhan 429 per lane, doctor warnings. <- server_report.py:code_text
- def _dl_line:1092 - B587 33e (owner 15 Dec): the paper engine's daily loss limit (app setting, else BOTKING_PAPER_DAILY_LOSS) and today's <- server_report.py:code_text
- def _hm_min:1119 <- server_report.py:_bk1_pick
- def _bk1_pick:1123 - B595 (owner 16 Dec): BK1 = 5 lines, not 16 - the half-hour lines nearest 09:40, 11:00, 13:00, 15:00, plus the last market line (close). <- server_report.py:code_text
- def _nt_line:1146 - B595 (owner 16 Dec): the night checks - simulator (25 days through the real bot) and replay (past candles) - when they last ran and what they found. <- server_report.py:code_text
- def _bg_line:1169 - B595 (owner 16 Dec): the nightly GitHub backup (botking-journal-backup) - last run, its result, files sent (from its own log, when readable). <- server_report.py:code_text
- def _ac_line:1209 - B595 (owner 16 Dec): today's server-action slips (restart / update_now / logs ...) from action-history.jsonl (the updater writes one line per action). <- server_report.py:code_text
- def _rp_record:1230 - B595: one line per report build (time, kind, free RAM while it builds) - the RP line counts them. <- server_report.py:build
- def _rp_line:1250 <- server_report.py:code_text
- def _keys_once:1277 - B595 (owner 16 Dec): the key lines (कुंजी / कुंजी2 / कोड:) only when a code changed - otherwise one short line with the key's version. <- server_report.py:code_text
- def code_text:1294 - B582 (owner 15 Dec): ONE coded report for the one copy button - BK1 day lines, BK2, server state, day totals, open orders, <- server_report.py:build
- def build_isolated:1357 - B523: one report child at a time. Two reports pressed back to back (market + orders) forked two ~200-330 MB children at once (13:57: swap 627 MB, RAM 7% free);  <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def _child_prep:1371 - B594: first thing in the new report process - if RAM runs out the kernel stops it first, and it runs at lower priority. <- server_report.py:_child_main
- def _build_spawned:1381 - B594 (owner 16 Dec, 14:19 PAPER_UNAVAILABLE): a forked child started as a copy of the ~400 MB gateway and, as Python touched the <- server_report.py:_build_isolated
- def _child_main:1423 - B594: the fresh report process - read the values from stdin, build, write the result for the gateway.
- def _build_isolated:1438 - B484: the report reads many big files and the 945 MB server's gateway grew ~50 MB per report until the RSS guard restarted it (B452 malloc_trim did not stop it) <- server_report.py:build_isolated
- def _child:1457

## backend/shared_quote_lane.py (56 lines) Oracle-side shared read-only quote requests across multiple BOT KING devices.
- class SharedQuoteLane:13 <- server.py:create_app
- def run:24 - Coalesce equal requests and serialize other upstream market calls. <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator

## backend/sim_bot.py (703 lines) B439: closed-market SIMULATOR (paper only, never a real order).
uses: auto_bot, box_table, clone_signal_runner, market_flow, scanner_engine, server_paper_positions, trade_advisor, v3_fut_buildup, v3_m_forward
- def half_spread:65 <- sim_bot.py:World, sim_bot.py:_mark, sim_bot.py:open
- def _ncdf:71 <- sim_bot.py:bs_delta, sim_bot.py:bs_premium
- def bs_premium:75 - Black-Scholes premium (rate 0). Never below 0.05 (the exchange tick). <- sim_bot.py:World, sim_bot.py:plan, sim_bot.py:premium
- def bs_delta:87 <- sim_bot.py:World, sim_bot.py:plan
- def _last_weekday:95 <- sim_bot.py:expiry_for
- def expiry_for:102 - Nearest expiry on/after `day`: NIFTY weekly Tuesday, SENSEX weekly Thursday, BANKNIFTY and shares monthly last Tuesday. <- sim_bot.py:World, sim_bot.py:strikes
- def strike_step:117 <- sim_bot.py:World, sim_bot.py:strikes
- def _post:129 <- dhan_feed.py:DhanFeed, dhan_feed.py:_batch_market_quote, dhan_feed.py:historical, dhan_feed.py:intraday
- def fetch:134 - 1m candles + 1m futures (with OI) for the last `days` trading days (+ warm-up), in 5-day chunks. One json.gz per name. <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, move_study.py:run, oi_backtest.py:fetch_range
- def load:176 - B471: keep_days trims each series to the recent window (lean memory: the 1 GB server was killing the sim). <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def _day_of:196 <- sim_bot.py:World, sim_bot.py:_arch_rows, sim_bot.py:_daily, sim_bot.py:main
- def _lots:200 <- sim_bot.py:main
- def _agg:209 <- sim_bot.py:World, sim_bot.py:signals
- class World:226 <- sim_bot.py:main
- def _upto:274 - index of the first bar that is NOT complete at time t (bars complete at ts+60). <- sim_bot.py:World, sim_bot.py:ctx, sim_bot.py:day_bars, sim_bot.py:signals
- def spot:278
- def day_bars:281
- def signals:289 <- sim_bot.py:World, sim_bot.py:ctx
- def _fut_upto:319 <- sim_bot.py:World, sim_bot.py:flow, sim_bot.py:fut_lean
- def fut_lean:330 <- sim_bot.py:World, sim_bot.py:signals
- def _arch_rows:347 <- sim_bot.py:World, sim_bot.py:flow, sim_bot.py:real_premium, sim_bot.py:recorded_obox
- def flow:355 - Recorder-style money rows. With a recorded live day: the REAL rows (futures build-up + call/put option money); else futures only. <- auto_bot.py:AutoBot, auto_bot.py:_flow, clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app
- def recorded_obox:372 - B463: the option-chain (O) box as the live bot saw it (recorded, <= 10 minutes old) or None. <- sim_bot.py:World, sim_bot.py:signals
- def real_premium:385 - The recorded live option price (ATM+-5 window, <= 3 minutes old) or None. <- sim_bot.py:World, sim_bot.py:plan, sim_bot.py:premium
- def _years:400 <- sim_bot.py:World, sim_bot.py:plan, sim_bot.py:premium
- def premium:404 <- sim_bot.py:World, sim_bot.py:_mark, sim_bot.py:open
- def strikes:415
- def _daily:423 - Completed daily candles of the name from its 1-minute history (what the live advisor reads from daily-latest.json). <- sim_bot.py:World, sim_bot.py:ctx
- def ctx:443 - The advisor's context of one name, built exactly like the live gateway (candles + daily + the real box row + scanner row). <- sim_bot.py:World, sim_bot.py:advice, sim_bot.py:plan
- def advice:457 - The same live opinion (advisor.assess) the order book shows - the bot acts on it too.
- def plan:466
- def open:490 <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def open_ids:504 <- sim_bot.py:summarize
- def position:507
- def pending:511
- def result:515 <- main.py:app_main, main.py:selected_combined, refresh_coordinator.py:LaneCoordinator, refresh_coordinator.py:run
- def closed_info:522
- def _mark:530 <- sim_bot.py:World, sim_bot.py:run_day
- def run_day:538 <- sim_bot.py:main
- class StopSim:575 - B448: the market is about to open (or is open): the simulator stops at once so the server is free for the live data. <- sim_bot.py:World, sim_bot.py:run_day
- def market_window:579 - B448: weekdays 08:45-16:15 IST - the simulator never runs inside it. <- sim_bot.py:World, sim_bot.py:run_day
- def summarize:586 <- sim_bot.py:main
- def report_lines:624 - Lines for the server report (Reports page -> 'मार्केट'). <- server_report.py:build
- def main:645 <- clone_signal_runner.py:_run_marked

## backend/telegram_alerts.py (170 lines) B305: Telegram updates from the server (display only; never touches orders).
- def load_cfg:15 <- clone_signal_runner.py:telegram_loop, telegram_alerts.py:handle_text, telegram_alerts.py:summary_line
- def _num:32 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def market_line:36 - 'NIFTY 25,812 (+0.4%) • BANKNIFTY ... • सौदे: ...' from quotes-latest.json; None when nothing to say.
- def trades_text:54 - One short phrase about running trades from the server-built dashboard cards.
- def open_trades_lines:69 - B310: one line per RUNNING paper trade with price and profit/loss, from /paper/book. [] when nothing is running. <- clone_signal_runner.py:telegram_loop
- def event_text:85 - Message for one closed paper trade (dict from the paper engine events). <- clone_signal_runner.py:telegram_loop
- def send:95 - Plain text message. Returns (ok, reason). Never raises. <- clone_signal_runner.py:telegram_loop, dhan_ws.py:LiveFeed, dhan_ws.py:WS, dhan_ws.py:_prune
- def summary_line:109
- def _save_cfg:124 <- telegram_alerts.py:handle_text
- def handle_text:132 - Commands typed to the bot: /stop /start /20 /30 /60 /120 /300 /status. Returns the reply or None (other text is ignored). <- clone_signal_runner.py:telegram_loop
- def poll_commands:155 - One getUpdates call (no waiting). Returns (next_offset, [texts from the owner's chat only]). Never raises. <- clone_signal_runner.py:telegram_loop

## backend/test_dhan_feed.py (101 lines) Offline tests for the read-only Dhan quote adapter.
uses: dhan_feed
- class Response:9 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_candles, test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:opener
- def read:16 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- class DhanFeedTests:19
- def test_ltp_payload:20
- def opener:21 <- dhan_web_token_renew.py:request_json
- def test_quote_one_per_second_across_multiple_adapter_instances:29
- def now:34 <- analysis_quality.py:quality_check, audit-dhan-51-candles.py:main, botking-clone-web-renew.py:main, botking-clone-web-renew.py:report
- def sleep:36 <- audit-dhan-51-candles.py:main, clone_replay.py:main, clone_signal_runner.py:_copy, clone_signal_runner.py:_fetch
- def opener:40 <- dhan_web_token_renew.py:request_json
- def test_cooldown_after_quote_wait_does_not_send_upstream:54
- def now:58 <- analysis_quality.py:quality_check, audit-dhan-51-candles.py:main, botking-clone-web-renew.py:main, botking-clone-web-renew.py:report
- def sleep:59 <- audit-dhan-51-candles.py:main, clone_replay.py:main, clone_signal_runner.py:_copy, clone_signal_runner.py:_fetch
- def opener:61 <- dhan_web_token_renew.py:request_json
- def test_default_dhan_transport_blocks_redirect_and_environment_proxy:72
- def test_invalid_security_id:88
- def test_auth_failure_has_no_secret:92
- def opener:93 <- dhan_web_token_renew.py:request_json

## backend/trade_advisor.py (332 lines) B274 trade advisor (pure functions, no network, no orders): suggested stop-loss / target before an order, and a continuous
- def _day:12 <- filter_lab.py:Lab, filter_lab.py:orb_vote, filter_lab.py:pdhl_vote, filter_lab.py:step
- def resample:16 <- trade_advisor.py:build_context
- def atr:32 <- trade_advisor.py:build_context, trade_advisor.py:daily_profile
- def lean_dir:39 <- clone_signal_runner.py:durability, trade_advisor.py:agreement
- def daily_profile:45 - 5/10/30-day behaviour from completed daily candles (today's partial candle is ignored). <- trade_advisor.py:build_context
- def build_context:58 - Everything the advisor needs about ONE name; None when the candles are too thin. <- clone_v2_gateway.py:advice_context, clone_v2_gateway.py:create_app, server_report.py:build, sim_bot.py:World
- def agreement:86 - Independent checks for direction d (+1 up / -1 down): True = supports, False = against, None = no evidence. <- trade_advisor.py:assess, trade_advisor.py:suggest
- def suggest:114 - Before the order: stop-loss and target from candle structure and the daily range, with a plain verdict. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_suggest, trade_advisor.py:option_entry
- def assess:155 - After the order: one opinion on one OPEN position. `pos` is the paper position dict. <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:create_app, sim_bot.py:World
- def done:180 <- main.py:app_main, main.py:selected_combined, trade_advisor.py:assess, v3_local_analysis_pool.py:LocalAnalysisPool
- def _cdf:232 <- ticket_study.py:bs_price, trade_advisor.py:bs_price
- def bs_price:236 - Black-Scholes premium (zero rate); used only to translate underlying levels into premium levels. <- auto_bot.py:f, auto_bot.py:make_pricer, ticket_study.py:levels, ticket_study.py:solve_spot
- def implied_vol:247 <- trade_advisor.py:option_entry
- def option_entry:261 - Entry plan for BUYING one option contract. `ctx` is the underlying's context. Not a prediction: an arithmetic plan. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_option_entry, sim_bot.py:World, sim_bot.py:plan
- def auto_protect_changes:316 - B387: edits (for paper.edit_levels) that the advisor's opinion allows to apply BY ITSELF to an open position: <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app

## backend/trade_review.py (112 lines) B312 trade review (server, pure; no I/O, no network, never touches orders or advice).
- def _num:14 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def _list:18 <- trade_review.py:review_row
- def _ctx:27 <- trade_review.py:review_row
- def review_row:37 - One closed trade -> {'id','symbol','won','why':[...Hindi lines], 'right':[names], 'wrong':[names], 'agree_pct'}. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def scoreboard:87 - Per signal: times right / times it spoke. Sorted by sample size. 'enough' only from MIN_SAMPLE trades. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def text_line:107 - One short Hindi line for Telegram: why this trade ended the way it did. <- clone_signal_runner.py:telegram_loop

## backend/wv_engine.py (181 lines) B617 (owner 18 Dec 2026, "15 सुधार"): the accuracy-weighted vote that decides a trade's direction from 21 Dec.
- def on:36 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:board, auto_bot.py:wv_report_lines
- def _sgn:45 <- wv_engine.py:row_votes, wv_engine.py:trend_label
- def row_votes:51 - Votes of every input from what a tape row (or a live decision) holds. None = no data for that input. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate, wv_engine.py:tally
- def tally:70 - counts[input][CE|PE] = [right, judged] from tape decision rows that have o15. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def weights_from:90 - {input: {"CE": w, "PE": w, "aCE": acc%, "aPE": acc%, "nCE": n, "nPE": n}} <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def flat_if_empty:105 - No judged history at all (new server / archives missing): every input weighs 1, so the bot never stops on a data gap. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, wv_engine.py:wv_line
- def decide:112 - (direction +1/-1/0, share % of the leading side, inputs with data, up mass, down mass). <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def archive_rows:127 - Decision rows of the last `days` dated tape archives before today (files <tape>-YYYYMMDD.json). <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def gates:149 - New hard gates (besides data freshness / disagree which stay in auto_bot). Returns a Hindi reason or None. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def trend_label:168 <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def wv_line:173 - WV|input:CEw/PEw ... - today's weights (accuracy - 50; 0 = not used). <- auto_bot.py:wv_report_lines

## src/active_symbol_budget.py (139 lines) Pure, read-only BOT KING active-symbol budget planning.
- def _valid_symbol:12 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, active_symbol_budget.py:plan_due_history_symbols
- def _add:18 <- active_symbol_budget.py:plan_active_symbols
- class ActiveSymbolBudget:25 <- active_symbol_budget.py:plan_active_symbols
- def unused_equity_slots:33
- def plan_active_symbols:37 - Plan data consumers, not Dhan API calls or exchange-data frequency.
- def plan_due_history_symbols:81 - Pure bounded 1m history worklist; this function NEVER calls Dhan.

## src/analysis_quality.py (69 lines) Deterministic input validation; never a probability or trained AI model.
- def quality_check:5 <- box_table.py:build_row, box_table.py:tech_box, box_table.py:wider_candle_box, main.py:analyze_current
- def agreement_detail:35 <- main.py:analyze_current, main.py:app_main
- def candle_provenance_diagnostic:45 - Distinguish a normalized transport digest from raw Dhan proof. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect

## src/analysis_reports.py (85 lines) Presentation and coverage accounting; never creates a directional vote.
- def presentation_result:7 - Gate cached evidence at display time; refreshing UI never refreshes evidence. <- main.py:app_main, main.py:selected_presentation
- def complete_filter_rows:34 - Every selected rule remains visible when data cannot be analyzed. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- class AnalysisAudit:52 - Current-provider, current-settings technical audit, not Five Engine proof. <- main.py:app_main
- def reset:58 <- dhan_feed.py:reset_job, main.py:app_main, main.py:audit_context
- def record:63 <- clone_signal_runner.py:oi_loop, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def coverage:77 <- main.py:app_main, main.py:current_filter_coverage, main.py:filter_coverage_panel

## src/android_device_auth_226.py (94 lines) Fail-closed Flet/native Android Keystore bridge contract for BOT KING 226.
uses: inspect
- class AndroidAuthUnavailable:16 <- android_device_auth_226.py:AndroidDeviceAuthBridge, android_device_auth_226.py:__init__, android_device_auth_226.py:register_key, android_device_auth_226.py:sign_login_challenge
- class DeviceKeyRegistration:21 <- android_device_auth_226.py:AndroidDeviceAuthBridge, android_device_auth_226.py:register_key
- class AndroidDeviceAuthBridge:26 - Native service must provide AndroidKeyStore + OS BiometricPrompt.
- def register_key:37
- def sign_login_challenge:63 <- oracle_device_login_226.py:OracleDeviceLogin226, oracle_device_login_226.py:login

## src/candle_retention.py (168 lines) Preserve last valid Dhan candles across missing/partial historical refreshes.
- def _valid_bars:8 <- candle_retention.py:retain_candle_history, candle_retention.py:valid_candle_history
- def valid_candle_history:32 - Enough ordered OHLCV bars to support completed-candle filter analysis. <- main.py:_prep, main.py:app_main, main.py:capture, main.py:chart_filter_evidence
- def retain_candle_history:57 - Keep a valid previous history if a same-provider new history is unusable. <- main.py:app_main, main.py:dhan_index_candle_poll, main.py:load_chart, main.py:load_one
- def retain_last_filter_votes:126 - Keep historical directional votes when a refresh has no usable analysis. <- main.py:app_main, main.py:historical_or_wait, main.py:refresh_shared_analysis, main.py:super_five_minute_refresh

## src/chain_tint.py (86 lines) B309: display-only colour helpers for the option chain. No I/O, never a vote or advice.
- def side_change:20 - (ce%, pe%) of OI change over the shown window, or (None, None). <- clone_signal_runner.py:oi_loop, filter18.py:compute, main.py:app_main, main.py:option_chain_preview
- def raw_lean:35 <- chain_tint.py:LeanState, chain_tint.py:update
- class LeanState:42 - Per (symbol, expiry) debounced lean. <- main.py:app_main
- def update:48 <- analysis_reports.py:presentation_result, auto_bot.py:AutoBot, auto_bot.py:_load, auto_bot.py:_one
- def is_itm:64 <- chain_tint.py:cell_colour
- def cell_colour:70 - Background for one CE (call=True) or PE cell, or None. <- main.py:app_main, main.py:option_chain_preview
- def lean_text:82 <- main.py:app_main, main.py:option_chain_preview

## src/chart_indicators.py (54 lines) Validated chart levels and indicator summaries; no trade execution.
- def chart_indicators:5 <- main.py:app_main, main.py:chart_analysis_panel, main.py:charts, v3_live_capacity_probe.py:benchmark_cached_capacity
- def ema:26 <- chart_indicators.py:chart_indicators, main.py:app_main, main.py:scan_market, scanner_engine.py:analyze

## src/clone_day2_apply_queue.py (173 lines) Isolated Day-2 bounded apply-queue prototype. NO broker, UI, or server access.
- class Update:25
- class ApplyReport:37 <- clone_day2_apply_queue.py:SmartApplyQueue, clone_day2_apply_queue.py:apply_tick, clone_day2_apply_queue.py:ingest_burst
- class SmartApplyQueue:44 - Bounded, coalescing, no-network fake mobile update queue.
- def key:63 <- clone_day2_apply_queue.py:SmartApplyQueue, clone_day2_apply_queue.py:ingest_burst, clone_day2_apply_queue.py:receive, snapshot_store.py:SnapshotStore
- def receive:67 <- clone_day2_apply_queue.py:SmartApplyQueue, clone_day2_apply_queue.py:ingest_burst
- def apply_tick:94 - Apply no more than max_items. The caller sets count from real UI timing. <- clone_day2_apply_queue.py:SmartApplyQueue, clone_day2_apply_queue.py:ingest_burst
- def ingest_burst:128 - Stream a finite burst through the bounded queue without capacity drops.
- def health:164 <- v3_onepass_root_cause_audit_20261124.py:main
- def _problem:169 <- clone_day2_apply_queue.py:SmartApplyQueue, clone_day2_apply_queue.py:apply_tick, clone_day2_apply_queue.py:receive

## src/clone_smart_refresh_priority.py (113 lines) Clone B2 focus roster: never poll every inactive page's assessment.
- def focused_contexts:8 <- main.py:app_main, main.py:oracle_assessment_poll
- def priority_equity_batch:34 - One deduplicated <=70 equity roster; open paper positions first. <- main.py:app_main, main.py:refresh_watch_batch
- def auto_equity_quote_due:54 - True only when a shared equity request can begin; not a UI render clock. <- main.py:app_main, main.py:dhan_quote_poll
- def active_quote_view:72 - Return only the mounted quote-consuming page; never refresh hidden pages. <- main.py:app_main, main.py:refresh_watch_batch
- def accept_newer_dhan_quote:77 - Do not overwrite a source-stamped Dhan quote with older/unstamped data. <- clone_smart_refresh_priority.py:safe_quote_batch_for_cache, main.py:app_main, main.py:check_clone_v2_connection, main.py:closed_session_index_snapshot
- def safe_quote_batch_for_cache:98 - Cache only genuinely accepted Dhan quote revisions for this request. <- main.py:app_main, main.py:refresh_market, main.py:refresh_watch_batch

## src/clone_v2_gateway.py (963 lines) Clone-only B2: fail-closed, key-authenticated Oracle gateway connection probe.
uses: re, server_feed, v3_server_candles
- class CloneV2Gateway:26 - One validated read-only handshake; key stays in memory, not preferences. <- main.py:app_main
- def connected:35
- def disconnect:38 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def renewal_health:44 - Authenticated metadata-only read; old deployments remain unverified.
- def paper_heartbeat:80 - B244: read-only server paper-engine heartbeat (no orders, no Dhan call).
- def _paper_call:109 - B244/B245/B278: read/write the server PAPER engine only; never an order route. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_save
- def _device_call:152 - Allowlisted device-registry routes only. Returns {"ok":..} and never raises. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:device_list, clone_v2_gateway.py:device_new_code, clone_v2_gateway.py:device_set
- def whoami:182
- def device_list:185
- def device_new_code:188
- def device_set:191
- def redeem_device_code:197 - Clone first login: one-time code -> this phone's own device key (never the master key).
- def pin_sessions:202 - B298 (master): phones signed in with mobile + PIN.
- def pin_revoke:206
- def pin_login:209 - B290: mobile + 6-digit PIN -> a revocable session key (master role). The server never returns the SSK.
- def pin_set:214 - B290: MASTER only. First time: SSK + mobile + new PIN (setting again resets the PIN).
- def server_signals:219 - B246: what the server saw while the phone was away (read-only files).
- def server_boxes:227 - B265: the server box table (T/C/M/F/N/O for 3 indices + 51 shares) in one read-only call.
- def server_oi_lock:233 - B295: today's OI lock (9:15/9:20/9:25) for 54 names; display only, never a vote.
- def server_shadow:238 - B512: today's shadow-measurement lines (display only, never a vote).
- def server_digest:243 - B553: the compact coded digest (BK1 ... line + the day's half-hourly lines); never a key or token.
- def app_heartbeat:248 - B300: tiny status slip for the server report (no keys, PINs or URLs).
- def app_prefs_get:252 - B550: the phone settings the server keeps for a clean install (never keys or PINs).
- def app_prefs_save:257
- def server_filter18:260 - B299: today's 9:20 18-filter lock (3 indices); display only, never a vote.
- def server_quotes:265 - B265: all 54 server prices (refreshed about every 3 s in regular hours); display fallback only. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_for_watchlist
- def server_scanner:272 - Scanner table (17 filters, 1m/5m/15m) + Super Five with durability.
- def server_movehist:277 - B492: nightly move history per share (watchlist card).
- def server_chains:282
- def server_quotes_since:286 - Only the prices that changed after `since` (the server's own change time).
- def paper_advice:291
- def paper_suggest:295
- def paper_option_entry:298 <- clone_v2_gateway.py:auto_plan, clone_v2_gateway.py:create_app
- def paper_settings:301 - B298: read (no args) or save the paper-only daily loss limit and 15:15 square-off.
- def auto_config:307 - B318: read (no args) or save the PAPER auto-bot rules (server side; paper only, never a live order).
- def auto_take:313 - B346: one tap on the pick board - the server bot opens that row's PAPER trade with its own lots / stop / target and manages the exit.
- def auto_status:317 - B318: today's auto-bot trades, per-name reason it is waiting, and its short log.
- def paper_cards:321 - B304: server-built dashboard blocks (display only).
- def paper_study:325 - B305: nightly move study (swing sizes) for the ticket hints (read-only).
- def paper_book:329
- def paper_report:332
- def server_review:335
- def paper_events:338
- def server_candles:341 - B279: ALL names' recent 1m candles in one gzip call (read-only). Returns the decoded dict or None.
- def server_action:357 - B279: ask the server to run ONE whitelisted action (master key only; the server refuses a clone key).
- def server_action_result:363
- def server_report:366 - Plain-text server report for the copy button (never contains a key or token).
- def paper_open_option:377 - B249: server paper BUY of one option contract; the server uses its OWN live premium as entry. <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def paper_preview_option:388 - B250: rupee view computed by the server's own engine maths (no quote, no order).
- def paper_state:397
- def paper_open:400
- def paper_edit:404 - B255: edit protection levels of an OPEN paper position (never the trade itself). <- main.py:app_main, main.py:apply_edit, main.py:paper_edit_dialog, main.py:save_edit
- def paper_carry:412 - B397: True = this trade stays overnight, False = cut at 15:15, None = follow the server's global setting. <- main.py:_toggle_carry, main.py:app_main, main.py:desk_positions_build
- def paper_guard:416 - B402: per-trade switch of the money guard on a hand-placed trade (False = no warnings / no automatic exit for this trade). <- main.py:_toggle_guard, main.py:app_main, main.py:desk_positions_build
- def paper_close:420
- def start_dhan_browser_login:425 - Request Clone-only browser consent; return trusted official Dhan URL.
- def post_market:470 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:futures_context, clone_v2_gateway.py:intraday, clone_v2_gateway.py:option_chain_metrics
- def market_quotes:512 - Phone→Clone→Dhan read-only request; never accepts fake broker quotes. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch
- def connect:603 - Fail closed unless the NEW gateway proves its authenticated contract. <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:backup_daily, device_registry_226.py:DeviceRegistry
- class QuotePriceBatch:658 - Keep the established symbol→float contract with per-response metadata. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:market_quotes
- def observed_quote_fields:666 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:quote, clone_v2_gateway.py:selected_equity_quotes
- class ServerOnlyError:680 - B310: the phone must not call Dhan (through the gateway) while the server's own tables are fresh; the server owns that lane. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_guard_server_only
- class CloneDhanReadOnly:684 - B3 market-data bridge. No legacy /dhan or /v2 endpoint ever contacted. <- main.py:app_main
- def _guard_server_only:700 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch, clone_v2_gateway.py:futures_context, clone_v2_gateway.py:intraday
- def connected:710
- def historical_only:714
- def disconnect:717 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def activate_with_quote:721 <- main.py:app_main, main.py:check_clone_v2_connection
- def cooldown_remaining:730 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch, main.py:app_main, main.py:dhan_index_candle_poll
- def paced_market_quotes:734 - One Dhan-only phone quote lane, including initial SSK login proof.
- def _fetch:744 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:paced_market_quotes, clone_v2_gateway.py:quote
- def quote:773 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:doctor_search_titles
- def index_batch_quotes:780
- def selected_equity_quotes:787 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:batch_quotes, clone_v2_gateway.py:equity_quotes_for_watchlist, server_feed.py:ServerDhanReadOnly
- def equity_quotes_for_watchlist:797
- def verified_equity_symbol:821 <- server_feed.py:ServerDhanReadOnly, server_feed.py:intraday
- def batch_quotes:833 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_with_bootstrap
- def equity_quotes_with_bootstrap:837 <- server_feed.py:ServerDhanReadOnly, server_feed.py:equity_quotes_for_watchlist
- def _call:840 <- server_feed.py:ServerAngelFeed, server_feed.py:ServerDhanReadOnly, server_feed.py:assessment, server_feed.py:batch_quotes
- def intraday:844 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def assessment:872
- def option_expiries:896 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_expiries, server.py:create_app, server.py:dhan_option_expiries
- def option_chain_metrics:907
- def futures_context:921 - Read mapped Dhan NSE_FNO context; never certify a directional vote.
- def server_readiness:959

## src/dhan_multi_timeframe.py (81 lines) Session-aligned, completed Dhan candle aggregation for 10m and 30m.
- def completed_derived_bars:12 <- dhan_multi_timeframe.py:completed_derived_bars_cached, main.py:app_main, main.py:fetch_market_data_uncached, main.py:shared_history
- def completed_derived_bars_cached:63 - B617 (owner 18 Dec, fix 10): the phone rebuilt the same derived candles on every screen refresh (FZ freezes).

## src/dhan_three_minute.py (84 lines) Build exact, completed 3-minute candles from Dhan one-minute history.
- def completed_three_minute_bars:17 - B344: memoised per (series identity, size, first/last row, 3-minute slot). The watchlist tick rebuilt 51 names x 3 calls <- main.py:app_main, main.py:fetch_market_data_uncached, main.py:shared_history, v3_live_capacity_probe.py:benchmark_cached_capacity
- def _build:38 <- dhan_three_minute.py:completed_three_minute_bars

## src/dhan_two_minute.py (53 lines) Derive verified completed 2m candles from consecutive Dhan 1m candles.
- def completed_two_minute_bars:12 <- main.py:app_main, main.py:fetch_market_data_uncached

## src/error_doctor.py (21 lines) Local, read-only BOT KING error triage. No secrets or remote AI calls.
- def diagnose:3 - Return stable code, likely cause and safe next action from a visible error. <- main.py:app_main, main.py:data_overview

## src/feed_health.py (131 lines) Per-component request status; stores no credentials or server response bodies.
uses: re
- class FeedHealth:6 <- main.py:app_main
- def begin:9 <- device_auth_api_226.py:build_device_auth_router, device_auth_api_226.py:challenge, main.py:app_main, main.py:fetch_market_data_uncached
- def finish:15 <- clone_replay.py:main, main.py:app_main, main.py:check_clone_v2_connection, main.py:fetch_market_data_uncached
- def get:23 <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:agreement_detail, analysis_quality.py:candle_provenance_diagnostic, analysis_reports.py:AnalysisAudit
- def safe_error:26 <- main.py:app_main, main.py:doctor_run_safe_repairs, main.py:enrich, main.py:fetch_market_data_uncached
- def http_status_from_exception:114 - Return only a numeric HTTP 4xx/5xx status, never raw exception text. <- main.py:app_main, main.py:remember_candle_failure
- def retry_delay:129

## src/filter_wiring_audit.py (206 lines) Read-only per-filter capability trace; never creates a trading vote.
uses: scanner_engine
- def filter_wiring_matrix:12 - Explain what actually ran for a symbol with no network/side effects. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- def diagnostic_candle_readiness:55 - Read-only source/timeframe/closed-bar proof for the 18-filter Doctor. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- def doctor_filter_rows:90 - Keep per-filter Doctor labels consistent with authoritative wiring audit. <- filter_wiring_audit.py:normalized_vote_trace_rows, main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect
- def has_recent_news_context:121 - Check actual dated RSS headline context, not just a cached item count. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- def option_filter_context_readiness:143 - Per-filter current Dhan expiry context, never independent direction. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- def normalized_vote_trace_rows:198 - Map authoritative readiness rows to the same trace status as Scanner. <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel

## src/five_engine.py (875 lines) Pure, read-only Batch 4 five-engine evidence contract.
uses: filter_wiring_audit, historical_session_window, scanner_engine
- class EngineEvidence:15 <- five_engine.py:compose_snapshot, five_engine.py:compose_verified_adapter_snapshot, five_engine.py:empty_evidence, five_engine.py:futures_from_component
- def eligible:40 <- main.py:app_main, main.py:option_dates
- def display:45 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips, main.py:five_engine_summary
- def combine_evidence:54 - Require independent, eligible engine agreement; never treat missing as zero. <- five_engine.py:ContextualFiveEngineCache, five_engine.py:compose_snapshot, five_engine.py:publish, five_engine.py:snapshot_for_display
- def independent_agreement:88 - B252 diagnostic: how many INDEPENDENT directional sources back the leader.
- def empty_evidence:106 - Canonical five-engine placeholder; never invent missing percentages.
- def technical_from_votes:111 - Convert independent technical votes only, never daily LTP change. <- five_engine.py:scanner_snapshot
- def independent_engine_source_contract:136 - Static source-wiring coverage, not runtime evidence or an error count. <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, v3_smart_active_doctor.py:ml5_engine_observation
- def compose_snapshot:156 - Merge separately sourced engines without treating one as another. <- five_engine.py:ContextualFiveEngineCache, five_engine.py:compose_snapshot_with_option_context, five_engine.py:compose_verified_adapter_snapshot, five_engine.py:read
- def snapshot_for_display:169 - Apply a render-time freshness gate to cached five-engine evidence. <- five_engine.py:ContextualFiveEngineCache, five_engine.py:compose_verified_adapter_snapshot, five_engine.py:read, v3_smart_active_doctor.py:ml5_engine_observation
- def compose_verified_adapter_snapshot:194 - Join five independent typed adapters, then gate every vote at render time.
- def scanner_snapshot:221 - Adapt existing scanner votes without network calls or false live labels. <- five_engine.py:compose_verified_adapter_snapshot, five_engine.py:scanner_snapshot_with_candle, main.py:app_main, main.py:publish_five_engine_historical
- def historical_candle_balance:293 - Body-only historical candle direction; never eligible for live engine votes. <- box_table.py:wider_candle_box, five_engine.py:completed_timeframe_candle_balance, v3_historical_vote_replay.py:historical_vote_replay
- def completed_timeframe_candle_balance:322 - Read-only HIST context for an exact Dhan timeframe and completed bars. <- box_table.py:build_row, box_table.py:candle_box, five_engine.py:verified_candle_evidence, main.py:app_main
- def verified_candle_evidence:379 - Independent completed OHLC body direction, not technical filter votes. <- five_engine.py:scanner_snapshot_with_candle, five_engine.py:selected_verified_frame_snapshot
- def scanner_snapshot_with_candle:417 - Join same-symbol/frame independently verified raw candles and T votes. <- five_engine.py:selected_verified_frame_snapshot
- def selected_verified_frame_snapshot:452 - Selected 1m/3m publisher: no inferred identity, no HIST promotion. <- main.py:app_main, main.py:scan_market
- def measured_directional_evidence:481 - Accept only measured, authenticated Dhan directional percentages. <- five_engine.py:futures_from_component, five_engine.py:option_from_component
- def option_from_component:511 - Adapt authenticated directional option flow; OI/volume alone never votes. <- five_engine.py:compose_verified_adapter_snapshot, main.py:app_main, main.py:five_engine_summary
- def news_from_headline_cues:553 - RSS phrase matches are unverified context, not independent market evidence.
- def futures_from_component:573 - Fail-closed futures adapter: OI/price/volume are context, not traded-side proof. <- five_engine.py:compose_verified_adapter_snapshot
- def deduplicate_news_context:594 - Return bounded, instrument-tagged headline context; never a market vote. <- main.py:app_main, main.py:combine_analysis
- def futures_market_context:634 - Validate read-only Dhan futures fields; never infer cash flow or trade side.
- def resolve_verified_futures_contract:663 - Resolve exactly one broker-master futures contract; no symbol guesses.
- def option_chain_display_context:701 - Attach Dhan option-chain context to a UI snapshot, never an engine vote. <- five_engine.py:compose_snapshot_with_option_context, main.py:app_main, main.py:enrich_context_filter_rows, main.py:filter_five_diagnostic_panel
- def compose_snapshot_with_option_context:747 - Combine evidence while keeping broker option-chain rows display-only.
- class ContextualFiveEngineCache:760 - Read-only evidence store keyed by symbol, timeframe and provider generation. <- main.py:app_main
- def _key:772 <- five_engine.py:ContextualFiveEngineCache, five_engine.py:peek, five_engine.py:publish, five_engine.py:publish_directional_components
- def publish:779 <- five_engine.py:ContextualFiveEngineCache, five_engine.py:publish_directional_components, main.py:app_main, main.py:publish_five_engine_5m
- def publish_directional_components:793 - Join explicitly verified same-context components to existing T/C. <- main.py:app_main, main.py:refresh_directional_vote_components
- def peek:845 - Read cached evidence before LIVE/session gating; never certify it. <- main.py:app_main, main.py:ensure_cached_historical_engine_publish, main.py:filter_five_diagnostic_panel, main.py:inspect
- def read:849 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def clear:858 <- analysis_reports.py:AnalysisAudit, analysis_reports.py:reset, auto_bot.py:AutoBot, auto_bot.py:_fstat
- def live_gate_diagnostic:865 - Read-only explicit quorum/engine gate; no provider requests. <- main.py:app_main, main.py:live_voting_gate_report

## src/five_engine_endpoint_doctor.py (77 lines) STANDARD-2 read-only five-engine end-to-end status explanation.
- def five_engine_endpoint_diagnostic:25 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel

## src/help_content.py (71 lines) Hindi and English explanations shared by section and field help.
- def describe:34 <- main.py:app_main, main.py:show_help

## src/historical_session_window.py (75 lines) Allow display-only use of a completed regular session's candle prefix.
- def _strip_after_close_suffix:10 - Remove a validated final after-close cash-session suffix without mutating input. <- historical_session_window.py:historical_regular_session_bars
- def valid:18 <- historical_session_window.py:_strip_after_close_suffix, snapshot_store.py:SnapshotStore, snapshot_store.py:_validated_restore_record, snapshot_store.py:get
- def _stale:44 - Flat bar repeating the previous bar's volume: a frozen feed, not a trade print. <- historical_session_window.py:drop_stale_flat_tail
- def drop_stale_flat_tail:48 - Cut a frozen-feed run (>=2 flat, same-volume bars) near the end of the session. <- historical_session_window.py:historical_regular_session_bars
- def historical_regular_session_bars:72 - After-close suffix removal, then frozen-feed tail removal (HIST analysis only). <- box_table.py:completed_session_bars, five_engine.py:completed_timeframe_candle_balance, five_engine.py:verified_candle_evidence, main.py:app_main

## src/i18n.py (316 lines) Offline UI translation. Market symbols, provider keys and entered values stay unchanged.
uses: re
- def translate:250 <- i18n.py:_translate_uncached, i18n.py:localize_tree
- def _translate_uncached:260 <- i18n.py:translate
- def _loc_types:276 <- i18n.py:localize_tree
- def localize_tree:283 <- main.py:app_main, main.py:localized_update, main.py:render_page, main.py:show_help

## src/login_bootstrap.py (51 lines) Per-authenticated-session, read-only first-data bootstrap accounting.
- class LoginBootstrapState:12 <- main.py:app_main
- def begin:17 - New generation resets proofs; same generation cannot bootstrap twice. <- device_auth_api_226.py:build_device_auth_router, device_auth_api_226.py:challenge, main.py:app_main, main.py:fetch_market_data_uncached
- def finish:31 <- clone_replay.py:main, main.py:app_main, main.py:check_clone_v2_connection, main.py:fetch_market_data_uncached
- def label:46 <- main.py:app_main, main.py:data_overview, main.py:doctor_fix_run, main.py:run

## src/main.py (15869 lines) 
uses: analysis_quality, analysis_reports, calendar, candle_retention, chain_tint, chart_indicators, clone_smart_refresh_priority, clone_v2_gateway, dhan_multi_timeframe, dhan_three_minute, dhan_two_minute, error_doctor, feed_health, filter_wiring_audit, five_engine, five_engine_endpoint_doctor, help_content, historical_session_window, i18n, login_bootstrap, market_feed, option_ticket, ota_boot, paper_bot_slots, paper_engine, preference_store, re, refresh_policy, scanner_engine, server_feed, shared_assessment_ui, snapshot_store, storage_paths, ticket_study, v3_app_update, v3_breadth, v3_building_doctor, v3_candle_source_review, v3_capital, v3_compact_doctor, v3_dashboard_bar_monitor, v3_dashboard_last_good, v3_disabled_legacy_broker, v3_doctor_guard, v3_doctor_repairs, v3_doctor_summary, v3_equity_session_calendar, v3_f18_ui, v3_four_box_source_readiness, v3_hist_close_display, v3_historical_vote_replay, v3_inline_advice, v3_live_candle_bridge, v3_live_capacity_probe, v3_local_analysis_pool, v3_local_observer_recovery, v3_m_forward, v3_market_display_mode, v3_max_feature_audit, v3_native, v3_oi_filter_votes, v3_oi_lock_ui, v3_option_oi_flow, v3_option_position, v3_pin_ui, v3_platinum_registry, v3_prefs_sync, v3_report_codes, v3_server_candles, v3_server_ctl, v3_server_desk, v3_server_scan, v3_smart_active_doctor, v3_stock_diagnostics, v3_tree_patch, v3_verified_alerts, v3_vote_trace_doctor, watchlist_policy
- def app_main:308 <- main.py:main
- def localized_update:330
- def ap_note:355 <- main.py:ap_note, main.py:app_main, main.py:server_boxes_poll, main.py:server_desk_poll
- def srv_table:378 - The server box table when it is fresh enough: 5 min in market hours, 6 h otherwise. <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:srv_box_row
- def srv_box_row:386 <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:pool_box_line
- def srv_tag:389 <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:watch_vote_coverage
- def srv_price:393 <- main.py:app_main, main.py:quote_price
- def server_index_snapshots:401 - B310: NIFTY/BANKNIFTY/SENSEX from the server's price file (fresh <=20 s, market open) in the same shape as index_batch_quotes; None = not usable. <- main.py:app_main, main.py:refresh_dhan_index_quotes
- def oracle_assessment_context:446 - Keep source context tied to the rendering surface, never a global scanner. <- main.py:app_main, main.py:oracle_assessment_notes, main.py:oracle_assessment_poll
- def oracle_assessment_notes:466 <- main.py:app_main, main.py:fill_watch, main.py:paper_trading_center, main.py:super_five_card
- def log_error:515 <- main.py:_more, main.py:ab_load, main.py:ab_save, main.py:app_main
- def error_history_text:540 <- main.py:app_main, main.py:v3_live_building_panel
- def regular_hours:548 <- main.py:_phone_dhan_shut, main.py:app_main, main.py:check_again, main.py:check_clone_v2_connection
- def refresh_hours:551 <- main.py:app_main, main.py:auto_scan_loop, main.py:closed_hist_prime_poll, main.py:closed_session_index_snapshot
- def session_caption:558 <- main.py:app_main, main.py:auto_scan_loop, main.py:data_overview, main.py:refresh_watch_batch
- def active_analysis_filters:580 <- main.py:app_main, main.py:chart_filter_evidence, main.py:display_analysis, main.py:filter_five_diagnostic_panel
- def ema_on_chart:582 <- main.py:app_main, main.py:scanner_compact_chart, main.py:tradingview_widget_html
- def parse_news_rss:585 <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:fetch_news
- def fetch_news:604
- def headline_signal:640 <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:combine_analysis
- def option_component:654 <- main.py:app_main, main.py:combine_analysis, main.py:five_engine_summary
- def combine_analysis:666 <- main.py:app_main, main.py:enrich, main.py:load_combined, main.py:refresh_market
- def matches:670 <- main.py:app_main, main.py:combine_analysis
- def load_combined:700 <- main.py:app_main, main.py:enrich, main.py:refresh_market, main.py:selected_combined
- def fusion_card:706 <- main.py:app_main, main.py:scan_market, main.py:scanner_content
- def clean_bars:731 <- main.py:aggregate_3m, main.py:app_main, main.py:dashboard_mini_candles, main.py:fetch_market_data_uncached
- def aggregate_3m:741
- def get_market_data:754
- def fetch_market_data_uncached:782 <- main.py:app_main, main.py:get_market_data
- def timeframe_spec:921 <- main.py:analyze_current, main.py:app_main, main.py:combine_analysis, main.py:display_analysis
- def analyze_current:931 <- main.py:app_main, main.py:display_analysis, main.py:refresh_cached_scanner_signal
- def get_yahoo:949
- def save:954 <- clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app, filter_lab.py:Lab, filter_lab.py:resolve
- def compact_ui:965
- def text_size:968 <- main.py:app_main, main.py:txt
- def txt:972 <- main.py:_col, main.py:_home_close, main.py:_tile, main.py:_ur
- def card:975 <- main.py:app_main, main.py:build, main.py:market_board_card, main.py:picks_card_build
- def heading:977 <- main.py:app_main, main.py:charts, main.py:scanner, main.py:scanner_content
- def pill:978
- def note:980 <- main.py:ab_paint_status, main.py:add_device_dialog, main.py:app_main, main.py:auto_bot_card
- def polish_tree:981 - B601 (owner 16 Dec): dense fields, green main buttons, low fold headers and fold memory for every tree the app builds. <- main.py:app_main, main.py:desk_hosts_refresh, main.py:refresh_mounted_data_sections, main.py:render_page
- def _remember:1002
- def screen_hold:1011 - B601 (owner 16 Dec): no screen repaint while text is selected (up to 2 min) or during a scroll and 3 s after it. <- main.py:app_main, main.py:deferred_desk_repaint, main.py:desk_hosts_refresh, main.py:flush_view_refresh
- def deferred_desk_repaint:1016
- def selection_changed:1023
- def copy_selected:1035
- def remembered_fold:1041 <- main.py:app_main, main.py:dashboard, main.py:fold, main.py:reports
- def on_change:1044 <- main.py:app_main, main.py:changed, main.py:data_source_panel, main.py:undo_setting
- def unavailable:1049 <- main.py:app_main, main.py:scan_market
- def dhan_offline:1050 <- main.py:app_main, main.py:fill_watch, main.py:price_color, main.py:quote_caption
- def hist_close_for_display:1053 - B242: last completed HIST close (1m, then 3m/5m) as (price label, status) or None. <- main.py:app_main, main.py:quote_price, main.py:watch_price_and_status
- def quote_price:1066 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:option_chain_preview
- def watch_price_and_status:1078 - Keep LTP and historical close distinct across SSK-only closed sessions. <- main.py:app_main, main.py:fill_watch, main.py:watch_visible_tick
- def quote_change:1093 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:watch_visible_tick
- def price_color:1097 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:tiny_chart
- def tiny_chart:1101 <- main.py:app_main, main.py:chart_candles, main.py:charts
- def overlay_dots:1111 - Filter lines for one symbol (B252): same scanner_engine maths; shared by Chart tab and Home mini-chart. <- main.py:app_main, main.py:chart_candles, main.py:dashboard_mini_candles
- def dots:1119 <- main.py:app_main, main.py:overlay_dots
- def sma:1128 <- main.py:app_main, main.py:overlay_dots
- def dashboard_mini_candles:1139 <- main.py:app_main, main.py:paper_trading_center
- def help_status:1175 <- main.py:app_main, main.py:show_help
- def show_help:1204 <- main.py:app_main, main.py:decorate_help, main.py:section
- def close_help:1213 <- main.py:app_main, main.py:show_help, main.py:show_signal_bell
- def show_signal_bell:1216 - B254: the bell lists the newest server-recorded signal changes (no push service needed). <- main.py:app_main
- def section:1232 <- main.py:app_main, main.py:auto_bot_card, main.py:build, main.py:capital_card
- def decorate_help:1235 <- main.py:app_main, main.py:render_page
- def publish_five_engine_5m:1287 - Mirror the existing verified/WAIT 5m publisher without provider I/O. <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:refresh_shared_analysis
- def publish_five_engine_historical:1296 - Store exact-frame completed Dhan votes as HIST, never LIVE. <- main.py:app_main, main.py:ensure_cached_historical_engine_publish, main.py:prepare_watch_three_minute_signal, main.py:scan_market
- def read_five_engine_context:1319 - Never reuse another timeframe, symbol or provider generation. <- main.py:app_main, main.py:canonical_live_final_note, main.py:ensure_cached_historical_engine_publish, main.py:filter_five_diagnostic_panel
- def refresh_directional_vote_components:1329 <- main.py:app_main, main.py:publish_five_engine_5m, main.py:refresh_selected_options, main.py:roster_load_option_chain
- def live_voting_gate_report:1364 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def signal_percentages:1369 <- main.py:app_main, main.py:compact_five_engine_watch, main.py:compact_watch_signal, main.py:ensure_cached_historical_engine_publish
- def vote_display:1390 <- main.py:app_main, main.py:compact_watch_signal, main.py:historical_vote_bar, main.py:scan_market
- def strength_widget:1413 <- main.py:app_main, main.py:super_five_card
- def mark_ranking_historical:1429 <- main.py:app_main, main.py:filter_mode_changed, main.py:import_backup, main.py:store_filters
- def dashboard_index_set:1433
- def dashboard_tool_open:1436
- def open_candidate_chart:1442 <- main.py:app_main, main.py:super_five_card
- def risk_overview:1447
- def component_status:1455 <- main.py:app_main, main.py:data_overview, main.py:help_status
- def stamp:1466 <- main.py:app_main, main.py:component_status
- def retry_selected_data:1469
- def data_overview:1474 <- main.py:app_main, main.py:v3_live_building_panel
- def news_event_overview:1562
- def audit_context:1589 <- main.py:app_main, main.py:current_filter_coverage, main.py:filter_coverage_panel, main.py:record_analysis
- def record_analysis:1593 <- main.py:app_main, main.py:display_analysis, main.py:rank_one, main.py:refresh_market
- def filter_coverage_panel:1601 <- main.py:app_main, main.py:central_filter_settings
- def copy_audit:1614
- def display_analysis:1629 <- main.py:app_main, main.py:trigger_scan
- def historical_indicator_result:1671 <- main.py:app_main, main.py:ensure_cached_historical_engine_publish, main.py:historical_vote_agreement
- def prewarm_index_historical_indicator:1703 - Prepare the same completed 1m HIST result before index UI refresh. <- main.py:app_main, main.py:dhan_index_candle_poll
- def compute:1720 <- filter18.py:Filter18Lock, filter18.py:update
- def prewarm_equity_historical_indicator:1781 <- main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:rank_one, main.py:refresh_market
- def compute:1820 <- filter18.py:Filter18Lock, filter18.py:update
- def historical_vote_agreement:1888 - Completed exact-timeframe Dhan votes; historical never equals live. <- main.py:app_main, main.py:dashboard_hist_agreement, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def historical_vote_bar:1920
- def publish_partial_ranking:1925 <- main.py:app_main, main.py:provider_changed, main.py:rank_one, main.py:refresh_market
- def refresh_superfive_news:1973 <- main.py:app_main, main.py:doctor_run_action
- def super_five_minute_refresh:2006
- def roster:2045 <- main.py:app_main, main.py:capture, main.py:policy, main.py:super_five_minute_refresh
- def policy:2047 <- main.py:app_main, main.py:super_five_minute_refresh
- def capture:2051 <- main.py:app_main, main.py:super_five_minute_refresh
- def revision:2059 <- main.py:app_main, main.py:super_five_minute_refresh, preference_store.py:load_preferences
- def historical_five_minute_technical:2117 - Only saved exact-5m Dhan votes; historical display, never LIVE. <- main.py:app_main, main.py:five_engine_chips, main.py:five_engine_summary
- def historical_option_summary:2131 <- main.py:app_main, main.py:enrich_context_filter_rows, main.py:five_engine_summary, main.py:scanner_historical_final_vote
- def five_engine_summary:2139 <- main.py:app_main, main.py:scanner_content, main.py:super_five_card
- def ensure_cached_historical_engine_publish:2282 - Publish a validated exact-frame HIST snapshot from existing cache. <- main.py:app_main, main.py:five_engine_chips
- def cached_historical_final_replay:2344 <- main.py:app_main, main.py:scanner_historical_final_vote
- def canonical_live_final_note:2381 - One LIVE final-result contract for all V3 screens, never HIST replay. <- main.py:app_main, main.py:fill_watch, main.py:scanner_content, main.py:super_five_card
- def scanner_historical_final_vote:2404 - Display one read-only HIST policy across all four V3 surfaces. <- main.py:app_main, main.py:fill_watch, main.py:scanner_content, main.py:super_five_card
- def bot_box_chips:2441 - B547 (owner 12 Dec): the boxes exactly as the BOT votes with them - all from the server box table (V box vote, FV filter vote, S shadow). <- main.py:app_main, main.py:five_engine_chips
- def chip:2445 <- main.py:app_main, main.py:bot_box_chips, v3_inline_advice.py:avg_lines, v3_inline_advice.py:lots_lines
- def five_engine_chips:2489 - Five independent evidence slots; percentages only when justified. <- main.py:app_main, main.py:fill_watch, main.py:paper_trading_center, main.py:refresh_scan_boxes
- def super_five_card:2701
- def persist_current_ranking:2771 <- main.py:app_main, main.py:refresh_market, main.py:retry_failed_symbol
- def historical_row:2779 <- main.py:app_main, main.py:persist_current_ranking
- def retry_failed_symbol:2793
- def retry_owner_current:2797 <- main.py:app_main, main.py:retry_failed_symbol
- def dashboard_hist_agreement:2825
- def doctor_flag_cells:2855 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_run_action
- def doctor_missing_hist_symbols:2863 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest
- def doctor_collect_findings:2878 <- main.py:app_main, main.py:doctor_auto_repair_poll, main.py:doctor_run_safe_repairs
- def doctor_news_ok:2923 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest
- def doctor_retest:2933 <- main.py:app_main, main.py:approve_pending, main.py:doctor_run_safe_repairs, main.py:repair_board
- def doctor_run_action:2952 <- main.py:app_main, main.py:approve_pending, main.py:doctor_run_safe_repairs, main.py:repair_board
- def doctor_scrub:2979 <- main.py:app_main, main.py:doctor_research_errors
- def doctor_search_titles:2985
- def doctor_research_errors:2992 - Unknown recorded errors -> public web search of the scrubbed error TYPE only. Suggestions are <- main.py:app_main, main.py:doctor_run_safe_repairs
- def srv_table_summary:3011 - B265: what the phone received from the server box table and price lane (for the Doctor report). <- main.py:app_main, main.py:doctor_server_overview
- def doctor_server_overview:3024 - B256: server-side box facts inside EVERY Doctor (Master too), so one report is enough. <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_extra_report:3044 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_run_safe_repairs:3054 <- main.py:app_main, main.py:doctor_auto_repair_poll, main.py:doctor_fix_run, main.py:go
- def doctor_auto_repair_poll:3095
- def repair_board:3110
- def show_logs:3115
- def repair_now:3122
- def safe_repair_all:3143
- def run:3144 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def toggle_auto_repair:3152
- def toggle_ask_major:3158
- def approve_pending:3160
- def run:3161 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def update_repair_board:3181 <- main.py:app_main, main.py:approve_pending, main.py:repair_board, main.py:repair_now
- def server_away_section:3199 - B246: what the Oracle server saw/did while the phone was away (read-only). <- main.py:app_main, main.py:reports
- def dashboard:3234
- def _watch_scrolled:3285
- def store_watch:3293 <- main.py:app_main, main.py:remove_stock, main.py:restore_default_watch, main.py:validate_and_add
- def all_watch_symbols:3296 <- main.py:add_watch, main.py:app_main, main.py:check_clone_v2_connection, main.py:configured_scan_symbols
- def watch_symbol_owner:3298 <- main.py:add_watch, main.py:app_main, main.py:validate_and_add
- def configured_scan_symbols:3301 <- main.py:app_main, main.py:current_filter_coverage, main.py:refresh_market
- def selection_symbols:3306 <- main.py:app_main, main.py:fetch_futures_context, main.py:search_symbols, main.py:symbol_search
- def sync_symbol_choices:3308 <- main.py:add_option_symbol, main.py:app_main, main.py:validate_and_add
- def symbol_search:3313 <- main.py:app_main, main.py:options, main.py:scanner_controls
- def search_symbols:3315
- def change_watch:3322 <- main.py:app_main, main.py:watchlist
- def validate_and_add:3328
- def add_watch:3378
- def set_filter:3395 <- main.py:app_main, main.py:watchlist
- def open_stock:3398 <- main.py:app_main, main.py:fill_watch, main.py:pick_open_ticket, main.py:pool_board_view
- def restore_default_watch:3415
- def ask_remove_stock:3425 <- main.py:app_main, main.py:fill_watch
- def _close:3426 <- main.py:_yes, main.py:app_main, main.py:ask_remove_stock, market_flow.py:TickBars
- def _yes:3428
- def remove_stock:3434 <- main.py:_yes, main.py:app_main, main.py:ask_remove_stock
- def compact_watch_signal:3441 <- main.py:app_main, main.py:fill_watch, main.py:watch_visible_tick
- def compact_five_engine_watch:3447
- def format_pass_seconds:3461 <- main.py:app_main, main.py:super_five_card, main.py:watch_candle_fresh_label
- def watch_candle_fresh_label:3467 - Separate from the LTP counter: how many selected shares hold a recent completed 1m candle. <- main.py:app_main, main.py:watch_visible_tick
- def server_lean:3506 - B316: (bias, percent) for a share from the server: scanner table 5m row first, else the average of the server boxes T/C/M/O that carry B/S numbers; None when th <- main.py:app_main, main.py:fill_watch, main.py:scanner_verdict_card, main.py:server_badge
- def server_badge:3535 <- main.py:app_main, main.py:fill_watch
- def server_bar:3544 <- main.py:app_main, main.py:fill_watch, main.py:scanner_verdict_card
- def move_hist_block:3554 - B492: compact move history in the watchlist card: per day the biggest rise / fall inside any 30 minutes (the journal's winning window is 5-30 min), when it star <- main.py:app_main, main.py:fill_watch
- def tile:3564
- def tile2:3569 <- main.py:app_main, main.py:move_hist_block
- def _more:3589
- def watch_agree_key:3605
- def watch_chip_counts:3610 <- main.py:app_main, main.py:watchlist
- def watch_pool_board:3617 - B442: the server pool board (3 indices + chosen shares + the other shares in batches); {} until the first server cards arrive. <- main.py:app_main, main.py:watch_batch_card, main.py:watch_pool_names
- def watch_pool_names:3624 <- main.py:app_main, main.py:fill_watch, main.py:watch_batch_card
- def watch_batch_card:3627 - B442 (owner 07 Dec): the chosen shares are on Home; the Watchlist shows the other shares in their batches and which batch is checked next. <- main.py:app_main, main.py:watchlist
- def watch_vote_coverage:3643 - B547 (owner 12 Dec): are all 54 names (3 indices + the watchlist shares) joined to their OWN server row, and which cannot get a bot vote and why. <- main.py:app_main, main.py:fill_watch
- def watch_fold_tile:3666 <- main.py:app_main, main.py:fill_watch
- def toggle:3669
- def fill_watch:3685 <- main.py:_more, main.py:app_main, main.py:clear_watch_search, main.py:move_hist_block
- def watch_open_all:3800
- def clear_watch_search:3803
- def refresh_watch_batch:3819 <- main.py:app_main, main.py:dhan_quote_poll, main.py:refresh_after_resume, main.py:refresh_all_dhan_quotes
- def refresh_dhan_index_quotes:3970 - One serialized three-index cycle, independently throttled from equity snapshots. <- main.py:app_main, main.py:dhan_index_candle_poll, main.py:dhan_index_poll, main.py:refresh_after_resume
- def watch_hist_budget_wait_seconds:4158 <- main.py:app_main, main.py:continue_closed_watch_history, main.py:inspect, main.py:master_diagnostic_panel
- def resume_interrupted_closed_watch_history:4173 <- main.py:app_main, main.py:closed_hist_prime_poll
- def continue_closed_watch_history:4194
- def refresh_all_dhan_quotes:4300 <- main.py:app_main, main.py:check_again, main.py:dhan_quote_poll, main.py:doctor_run_action
- def dhan_quote_poll:4377
- def watch_cell_age_flags:4444 <- main.py:app_main, main.py:watch_visible_tick
- def watch_assessment_expired:4464 <- main.py:app_main, main.py:watch_visible_tick
- def watch_visible_tick:4474
- def tick_owner_current:4508 <- main.py:app_main, main.py:watch_visible_tick
- def filtered_member:4575 <- main.py:app_main, main.py:watch_visible_tick
- def watchlist:4696
- def persist_chart_settings:4737 <- main.py:app_main, main.py:chart_selection_changed, main.py:chart_style_apply, main.py:charts
- def choose_chart_tab:4747 <- main.py:app_main, main.py:charts
- def chart_selection_changed:4752
- def chart_style_apply:4759
- def chart_snapshot:4765 <- main.py:app_main, main.py:chart_analysis_panel, main.py:chart_candles, main.py:chart_filter_evidence
- def chart_sym_filters:4767 - Per-symbol chart filter memory (owner 28 Nov): NIFTY keeps its own, HDFCBANK its own, etc. <- main.py:app_main, main.py:chart_candles, main.py:chart_filter_panel_at, main.py:chart_toggle_filter
- def chart_toggle_filter:4773 <- main.py:app_main, main.py:chart_filter_panel_at
- def chart_filter_panel:4779 <- main.py:app_main, main.py:charts
- def chart_filter_panel_at:4781 - All 18 filters as chips for THIS symbol + engine verdict badges (same scanner_engine calculation). <- main.py:app_main, main.py:chart_filter_panel
- def chart_show_ohlc:4804 <- main.py:app_main, main.py:chart_candles
- def chart_set_bars:4811 <- main.py:app_main, main.py:chart_candles
- def chart_candles:4813 <- main.py:app_main, main.py:charts
- def drawing_action:4875 <- main.py:app_main, main.py:charts
- def open_positions:4888 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:auto_position, clone_v2_gateway.py:auto_px_src
- def trade_history:4890 <- main.py:app_main, main.py:chart_paper_trade, main.py:dashboard_positions, main.py:exit_paper
- def position_pnl:4892 <- main.py:app_main, main.py:chart_position_text, main.py:dashboard_positions
- def exit_paper:4903 <- main.py:app_main, main.py:chart_paper_trade, main.py:dashboard_positions
- def chart_paper_trade:4924
- def chart_position_text:4974
- def dashboard_positions:4979
- def chart_analysis_panel:4994 <- main.py:app_main, main.py:charts
- def fmt:4999 <- auto_bot.py:night_lines, main.py:app_main, main.py:chart_analysis_panel
- def chart_filter_evidence:5005 <- main.py:app_main, main.py:charts
- def charts:5038
- def resample_bars:5105 - B316: build N-minute candles from the server's 1m candles (phone never asks Dhan for a chart). Bars are [ts,o,h,l,c,v]. <- main.py:app_main, main.py:load_chart
- def load_chart:5118 <- main.py:app_main, main.py:visible_chart_poll
- def visible_chart_poll:5180
- def load_comparison:5189
- def monthly_expiry:5219 <- main.py:app_main, main.py:option_dates
- def option_dates:5224 <- main.py:app_main, main.py:preview_expiries
- def eligible:5227 <- main.py:app_main, main.py:option_dates
- def refresh_option_expiry:5245 <- main.py:add_option_symbol, main.py:app_main, main.py:import_backup, main.py:open_matching_scanner_options
- def add_option_symbol:5263
- def choose_option_tab:5282
- def choose_strategy:5286
- def tk_editing:5295 <- main.py:app_main, main.py:handler, main.py:option_pair_changed, main.py:tk_changed
- def option_pair_changed:5297
- def option_paper_action:5305
- def tk_ref:5333 - B303: with a waiting price every maths (SL %, target, averaging) is worked from THAT price, else from the live premium. <- main.py:app_main, main.py:ticket_server_open, main.py:tk_autofill, main.py:tk_recalc
- def tk_recalc:5341 <- main.py:app_main, main.py:handler, main.py:pick_open_ticket, main.py:run
- def tk_srv_preview:5412 - B250: the server's own engine maths is the source of truth; the phone's is an estimate.
- def tk_autofill:5450 - B308: fills waiting price, avg 1/2 (price+lots), SL and target by itself; every box stays editable. <- main.py:app_main, main.py:handler, main.py:run, main.py:ticket_pick
- def _fv:5454 <- main.py:app_main, main.py:tk_autofill, main.py:tk_rewait
- def untouched:5461 <- main.py:app_main, main.py:tk_autofill
- def tk_rewait:5516 - B356 (owner 03 Dec): when the owner types his OWN waiting price, the averaging levels, SL, target and lots are re-worked around THAT price <- main.py:app_main, main.py:handler, main.py:tk_changed
- def _fv:5519 <- main.py:app_main, main.py:tk_autofill, main.py:tk_rewait
- def _f_is_sl_user:5555 <- main.py:app_main, main.py:handler, main.py:tk_changed
- def tk_changed:5558 <- main.py:app_main
- def handler:5559 <- server.py:create_app, server.py:guarded, server.py:history_singleflight
- def ticket_pick:5578 - Row tap: fill strike/contract/premium; SL default 4%, target left for the owner. <- main.py:_go, main.py:_tap, main.py:app_main, main.py:option_chain_preview
- def ticket_expiry:5599 <- main.py:app_main, main.py:ticket_card
- def ticket_expiry_date:5602 <- main.py:_chip, main.py:app_main, main.py:option_chain_preview
- def tk_rebase_from_server:5607 - B368 (owner 03 Dec): the ticket's premium comes from the chain, which can be minutes old; the server fills at its LIVE premium and refuses levels that no longer <- main.py:app_main, main.py:ticket_server_open
- def ticket_server_open:5625
- def ticket_place:5685
- def ticket_card:5687
- def sidebtn:5689
- def option_chart_context:5726 <- main.py:app_main, main.py:load_option_history
- def load_option_history:5728
- def option_chart_panel:5736
- def quote_caption:5746 <- main.py:app_main, main.py:charts, main.py:component_status, main.py:data_source_panel
- def data_source_panel:5762
- def changed:5765
- def server_chain_apply:5781 - B310: for the nearest expiry the phone reads the chain the SERVER already holds (the runner refreshes the viewed chain every <- main.py:app_main, main.py:refresh_selected_options
- def refresh_selected_options:5812 <- main.py:app_main, main.py:option_poll, main.py:refresh_after_resume, main.py:replay_latest_option_selection
- def server_chain_retry:5836
- def replay_latest_option_selection:5959
- def option_poll:5964
- def top5_option_poll:5993 - Paced, read-only option-chain refresh for Super Five candidates (J3).
- def chain_age:6024 <- main.py:app_main, main.py:top5_option_poll
- def roster_chain_age:6066 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest, main.py:doctor_timers
- def roster_load_option_chain:6073 - One paced read-only chain load for any verified underlying; True when cached. <- main.py:app_main, main.py:doctor_run_action, main.py:roster_option_poll
- def roster_option_candidates:6136 <- main.py:app_main, main.py:doctor_timers, main.py:roster_option_poll
- def add:6138 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:main
- def roster_option_poll:6147
- def selected_option_rows:6192 <- main.py:app_main, main.py:component_status, main.py:help_status, main.py:option_chain_preview
- def option_metrics:6201
- def cnum:6222 - Compact Indian units for a crowded chain: 1.09Cr / 29.2L / 5.4K. <- main.py:app_main, main.py:oi_change, main.py:option_chain_preview, main.py:value
- def option_chain_preview:6231 <- main.py:app_main, main.py:options
- def _fl:6278 <- main.py:_go, main.py:_tap, main.py:app_main, main.py:option_chain_preview
- def _cell:6292 <- main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def _t:6294 <- main.py:_chip, main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def value:6296 <- main.py:app_main, main.py:option_chain_preview
- def oi_change:6300 <- main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def oi_cell:6308 <- main.py:app_main, main.py:option_chain_preview
- def _tap:6323 <- main.py:app_main, main.py:option_chain_preview
- def _go:6326
- def _chip:6360 <- main.py:app_main, main.py:option_chain_preview
- def cell_value:6396 <- main.py:app_main, main.py:option_chain_preview
- def market_state_chip:6423
- def pick_chain_index:6431 <- main.py:app_main, main.py:open_stock
- def options:6438
- def set_opt_mode:6443 <- main.py:app_main, main.py:mode_btn, main.py:options
- def run:6444 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def mode_btn:6448 <- main.py:app_main, main.py:options
- def ssk_store_read_async:6490 <- main.py:app_main, main.py:ssk_auto_login
- def ssk_store_write_async:6501 <- main.py:app_main, main.py:check_clone_v2_connection
- def pin_connect:6515 - mobile + PIN -> server gives a revocable session key (the SSK never comes to the phone); then the normal connect runs with it. <- main.py:app_main, main.py:pin_create_run, main.py:pin_login_run
- def pin_login_run:6526
- def pin_create_run:6535 - First time (or reset): needs the SSK typed above + mobile + a new PIN; then signs in with the PIN so the SSK is not kept.
- def update_broker_info:6561 <- main.py:app_main
- def revoke_and_clear:6579
- def clear_broker_credentials:6595
- def pairing_diagnostic:6597 <- main.py:app_main, main.py:start_dhan_authorization
- def connect_angel:6602
- def start_dhan_authorization:6608
- def check_existing_token:6626
- def request_consent:6642
- def open_dhan_authorization:6679
- def start_clone_dhan_browser_login:6681
- def open_clone_dhan_browser_login:6712
- def redeem_clone_code:6718
- def fmt_seen:6734 <- main.py:app_main, main.py:devices_refresh, main.py:pin_sessions_refresh
- def devices_refresh:6738 <- main.py:app_main, main.py:remove, main.py:toggle
- def toggle:6745
- def remove:6747 <- brain_memory.py:BrainMemory, brain_memory.py:backup_daily, deep_record.py:DeepRecord, deep_record.py:_tidy
- def add_device_dialog:6756
- def make:6759
- def pin_sessions_refresh:6769 <- main.py:app_main, main.py:out
- def out:6777
- def pset_load:6794
- def pset_save:6801
- def paper_settings_card:6809 <- main.py:app_main, main.py:settings
- def ab_mark_dirty:6823
- def ab_paint_status:6831 <- main.py:ab_load, main.py:ab_save, main.py:app_main
- def _tog:6848
- def ab_load:6854
- def ab_fill:6865 <- main.py:ab_load, main.py:ab_name_changed, main.py:ab_save, main.py:app_main
- def ab_name_changed:6870
- def ab_save:6874
- def ab_refresh_due:6892 <- main.py:app_main, main.py:auto_bot_card, main.py:options
- def auto_bot_card:6895 <- main.py:app_main, main.py:options
- def device_control_section:6902 <- main.py:app_main, main.py:settings
- def check_clone_v2_connection:6911 <- main.py:app_main, main.py:pin_connect, main.py:redeem_clone_code, main.py:ssk_auto_login
- def check_clone_v2_gateway:7036
- def disconnect_clone_v2_gateway:7039
- def closed_session_index_snapshot:7052 <- main.py:app_main, main.py:dhan_quote_poll, main.py:doctor_run_action
- def check_clone_v2_market_quotes:7087
- def check_clone_v2_market:7119
- def matching_futures_context_for_symbol:7127 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:inspect_active
- def fetch_futures_context:7135
- def fetch_futures_context_tap:7180
- def explain_broker_connection:7183
- def preview_expiries:7221 <- main.py:app_main, main.py:update_expiry
- def update_expiry:7226 <- main.py:app_main, main.py:import_backup
- def bot_values:7285 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot, main.py:paper_run
- def check_trade_risk:7305 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot, main.py:chart_paper_trade
- def calculate_bot:7307
- def paper_day:7316 <- main.py:app_main, main.py:paper_risk_ledger
- def paper_risk_ledger:7318 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:chart_paper_trade, main.py:exit_paper
- def bot_paper_action:7341 <- main.py:app_main, main.py:check_paper_protection, main.py:paper_run, main.py:paper_tick
- def bot_paper_action_locked:7346 <- main.py:app_main, main.py:bot_paper_action
- def paper_trade:7431
- def validate_field:7473 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:chart_paper_trade, main.py:check_paper_protection
- def save_control:7489 <- main.py:app_main, main.py:bind_saved, main.py:changed, main.py:legacy_save_settings
- def save_page:7502 <- main.py:app_main, main.py:save_footer, main.py:save_settings
- def belongs:7503 <- main.py:app_main, main.py:save_page
- def save_footer:7514
- def save_settings:7516
- def legacy_save_settings:7518
- def choose_settings_tab:7527
- def help_box:7530 <- main.py:app_main, main.py:scanner_content
- def check_paper_protection:7532
- def protection_clock:7553
- def paper_run:7567 <- main.py:app_main, main.py:paper_control_card
- def paper_tick:7580 <- main.py:app_main, main.py:timed_paper_tick
- def timed_paper_action:7635 <- main.py:app_main, main.py:paper_trading_center
- def timed_paper_tick:7642
- def paper_control_card:7649 <- main.py:app_main, main.py:paper_trading_center
- def paper_journal_card:7651 <- main.py:app_main, main.py:paper_trading_center
- def paper_bot_config_controls:7656 <- main.py:app_main, main.py:save_active_paper_slot, main.py:switch_paper_bot
- def save_active_paper_slot:7672 <- main.py:_save_profile_change, main.py:app_main, main.py:bot_paper_action_locked, main.py:paper_profit_preset
- def switch_paper_bot:7676
- def paper_profit_preset:7704 <- main.py:app_main, main.py:paper_trading_center
- def paper_dhan_reference:7713 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, main.py:paper_trading_center
- def paper_mark_pnl_preview:7727 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, main.py:paper_trading_center
- def paper_trading_center:7744
- def undo_setting:7816
- def backup_payload:7832 <- main.py:app_main, main.py:export_backup
- def export_backup:7848 <- main.py:app_main, main.py:copy_backup
- def copy_backup:7852
- def import_backup:7857
- def display_setting_time:7921
- def filter_five_diagnostic_panel:7927 - Read-only error inspector for selected Scanner filters and T/C/N/F/O. <- main.py:app_main, main.py:v3_live_building_panel
- def inspect:7935 <- dhan_renewal_inspect.py:main
- def master_diagnostic_panel:8426 - One-cache-capture master report across independent feature segments. <- main.py:app_main, main.py:doctor_collect_reports, main.py:v3_live_building_panel
- def inspect:8441 <- dhan_renewal_inspect.py:main
- def quote_ok:8450 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel
- def adapter_row:8800 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel
- def inspect_active:9048
- def cached_price:9056 <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def v3_live_building_panel:9253
- def check_again:9263
- def run_cached_test:9323
- def diagnostic_owner_current:9337 <- main.py:app_main, main.py:input_current, main.py:run_cached_test, main.py:v3_live_building_panel
- def input_current:9354 <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:run_cached_test
- def settings:9544
- def store_filters:9648 <- main.py:add_filter_slot, main.py:app_main, main.py:remove_added_filter, main.py:reset_default_filters
- def filter_availability:9660 <- main.py:add_filter_slot, main.py:app_main
- def remove_added_filter:9669 <- main.py:app_main, main.py:central_filter_settings, main.py:filter_checkbox_changed, main.py:filter_edit
- def add_filter_slot:9680 <- main.py:app_main, main.py:central_filter_settings, main.py:filter_checkbox_changed, main.py:filter_edit
- def tradingview_url:9713 <- main.py:app_main, main.py:scanner_compact_chart
- def lightweight_payload:9725 <- main.py:app_main, main.py:push_chart_data, main.py:scan_market, main.py:tradingview_widget_html
- def tradingview_widget_html:9736 <- main.py:app_main, main.py:sync_visible_chart, main.py:tv_load_widget
- def tv_set_status:9796 <- main.py:app_main, main.py:chart_console, main.py:push_chart_data, main.py:scan_market
- def tv_load_widget:9803 <- main.py:app_main, main.py:sync_visible_chart
- def push_chart_data:9860 <- main.py:app_main, main.py:chart_console, main.py:sync_visible_chart, main.py:tv_load_widget
- def tv_started:9879
- def tv_ended:9883
- def chart_console:9890
- def tv_error:9909
- def tv_retry:9916
- def chart_provider_change:9925
- def reset_default_filters:9933
- def filter_checkbox_changed:9939
- def filter_edit:9945 <- main.py:app_main, main.py:central_filter_settings
- def refresh_scan_age:9957 <- main.py:app_main, main.py:auto_scan_changed, main.py:auto_scan_loop, main.py:publish_selected_result
- def scan_age_clock:9975
- def auto_scan_changed:9982
- def refresh_cached_scanner_signal:9993
- def shared_history:10022 - Newest verified-source *matching timeframe* candle series, never LTP age. <- main.py:app_main, main.py:capture, main.py:continue_closed_watch_history, main.py:dhan_index_candle_poll
- def revision_order:10173
- def server_watch_signal:10186 - B386 (owner 03 Dec 17:04): while an order is running the phone must not redo 51 names of analysis. When the server's scanner table is fresh the <- main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:watch_three_minute_signal
- def watch_three_minute_signal:10196 - Use matching 1m Dhan history; retain prior HIST votes on transient gaps. <- main.py:app_main, main.py:compact_five_engine_watch, main.py:fill_watch, main.py:five_engine_chips
- def historical_or_wait:10205 <- main.py:app_main, main.py:watch_three_minute_signal
- def watch_three_minute_worker_input:10237 <- main.py:app_main, main.py:prepare_watch_three_minute_signal
- def compute_watch_three_minute_worker:10250
- def prepare_watch_three_minute_signal:10256 <- main.py:app_main, main.py:watch_all_local_analysis, main.py:watch_visible_tick
- def watch_all_local_analysis:10292
- def remember_candle_failure:10311 <- main.py:app_main, main.py:dhan_index_candle_poll, main.py:load_one, main.py:refresh_market
- def current_filter_coverage:10326 <- main.py:app_main, main.py:data_overview
- def clear_scan_failure:10329 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:scan_market
- def selected_presentation:10343 <- main.py:app_main, main.py:publish_selected_result, main.py:shared_filter_report
- def publish_selected_result:10357 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:trigger_scan
- def refresh_shared_analysis:10368 <- main.py:app_main, main.py:load_one, main.py:refresh_market, main.py:scan_market
- def shared_owner_current:10389 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:shared_symbol_current
- def shared_symbol_current:10393 <- main.py:app_main, main.py:refresh_shared_analysis
- def matching_option_context_for_symbol:10469 - Use exact-generation and underlying option evidence, never another symbol. <- main.py:app_main, main.py:enrich_context_filter_rows, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def enrich_context_filter_rows:10524 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- def shared_filter_report:10567 <- main.py:app_main, main.py:publish_selected_result
- def sync_visible_chart:10585 <- main.py:app_main, main.py:scanner_fast_signal_loop
- def _table_fresh_safe:10644 <- main.py:app_main, main.py:scanner_fast_signal_loop
- def scanner_fast_signal_loop:10647
- def auto_scan_loop:10663
- def scan_closed_auto_hist:10717
- def trigger_scan:10738 <- main.py:add_filter_slot, main.py:app_main, main.py:choose_timeframe, main.py:filter_mode_changed
- def refresh_scan_boxes:10787 <- main.py:app_main, main.py:scan_market, main.py:scanner_content, main.py:shared_filter_report
- def scan_num:10799 <- main.py:app_main, main.py:scan_market
- def scanner_chart_toggle:10804
- def filter_mode_changed:10809
- def filter_mode_control:10820 <- main.py:app_main, main.py:central_filter_settings
- def scanner_chart_filter:10825
- def scanner_chart_style_change:10833
- def choose_timeframe:10838 <- main.py:app_main, main.py:scanner_compact_chart
- def scanner_compact_chart:10842
- def ema_series:10923 <- main.py:app_main, main.py:scanner_compact_chart
- def open_matching_scanner_options:10938
- def scanner_option_context:10947 - Display cached Dhan option metrics without treating them as scanner votes.
- def scanner:10990
- def safe_scanner_widget:11001 <- main.py:app_main, main.py:scan_market, main.py:scanner_content
- def central_filter_settings:11008 <- main.py:app_main, main.py:scanner_controls
- def _tile:11012 <- main.py:app_main, main.py:central_filter_settings
- def filter_panel_changed:11051
- def open_filter_settings:11058
- def scanner_controls:11060 <- main.py:app_main, main.py:scanner_content
- def scanner_verdict_card:11083 - B316: Scanner top strip: chosen share, big green/red verdict with percentage and the green/red bar (server lean). <- main.py:app_main, main.py:scanner_content
- def scanner_content:11096 <- main.py:app_main, main.py:scanner
- def run_scan:11108
- def restart_latest_scan:11140
- def selected_fusion_owner:11148 <- main.py:app_main, main.py:owner, main.py:scan_market, main.py:selected_combined
- def selected_combined:11155 <- main.py:app_main, main.py:scan_market
- def owner:11163 <- main.py:app_main, main.py:selected_combined
- def scan_market:11176 <- main.py:app_main, main.py:auto_scan_loop, main.py:restart_latest_scan, main.py:retry_selected_data
- def ema:11300 <- chart_indicators.py:chart_indicators, main.py:app_main, main.py:scan_market, scanner_engine.py:analyze
- def normal_cdf:11449 <- main.py:app_main, main.py:model, main.py:scan_market
- def model:11450 <- main.py:app_main, main.py:scan_market
- def bind_saved:11607 <- main.py:app_main
- def changed:11612
- def _save_profile_change:11641
- def provider_changed:11647 <- main.py:app_main, main.py:broker_changed, main.py:check_clone_v2_connection, main.py:disconnect_clone_v2_gateway
- def broker_changed:11684
- def source_change:11689
- def trade_title:11698 - B473 (owner 09 Dec): the deal's NAME is big and bold, with a green CE / red PE chip, so which deal it is shows at one glance. <- main.py:app_main, main.py:desk_positions_build, main.py:desk_trade_row, main.py:server_cards_view
- def rest_of:11709 <- main.py:app_main, main.py:desk_positions_build, main.py:desk_trade_row, main.py:waiting_block
- def desk_trade_row:11712 - B473: one deal = bold name + CE/PE chip, then the old detail line in its profit/loss colour. <- main.py:app_main, main.py:desk_orders_body
- def desk_text:11717 <- main.py:app_main, main.py:desk_alert_card
- def desk_old:11720 - B607 (owner 17 Dec): too old to show - except the copy saved on the phone, shown at app open with its time until fresh data comes. <- main.py:app_main, main.py:pool_board_rows, main.py:server_cards_view
- def disk_age_note:11725 <- main.py:app_main, main.py:desk_orders_body
- def desk_now_ok:11731 <- main.py:app_main, main.py:server_candles_preload_poll, main.py:server_desk_poll, main.py:server_scanner_poll
- def picks_data:11733 - B346: the server's 11-name pick board (ITM-1/2 premium worth watching / taking). None while absent or older than 4 minutes. <- main.py:app_main, main.py:picks_card
- def pick_open_ticket:11742 - Board row -> Options ticket, filled with the board's strike, premium, lots, stop and target (all still editable). <- main.py:app_main, main.py:pick_dialog, main.py:to_ticket, main.py:to_ticket_wait
- def pick_take_run:11762
- def pick_dialog:11770 <- main.py:app_main, main.py:picks_card_build
- def close:11771 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def to_ticket:11774
- def to_ticket_wait:11776
- def to_bot:11778
- def _paint:11788 <- main.py:_h, main.py:_pick, main.py:app_main, main.py:pick_dialog
- def _pick:11795 <- main.py:_col, main.py:app_main, main.py:pick_dialog
- def _h:11796
- def _col:11799 <- main.py:app_main, main.py:pick_dialog, server_cards.py:build
- def picks_card:11833 - B359: the 11-row board is rebuilt only when the server's board changed (it is ~100 controls; rebuilding it on every Home paint caused 1-3 s stalls).
- def picks_card_build:11843 <- main.py:app_main, main.py:picks_card
- def pool_board_rows:11876 - B327: the pool board the SERVER built (3 indices + chosen shares). None when absent/old -> the old server-table board is used. <- main.py:app_main, main.py:build, main.py:market_board_card
- def pool_box_line:11883 - B620 (owner 18 Dec): one small line per pool name - every voting box's CE-side (▲) and PE-side (▼) share, straight from the server box table. <- main.py:app_main, main.py:pool_board_view
- def pool_board_view:11893 <- main.py:app_main, main.py:build, main.py:market_board_card
- def market_board_card:11935 <- main.py:app_main, main.py:dashboard
- def build:11938 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def ota_resume_apply:11954 - B550: staged OTA code + the app comes back to the front -> reopen itself once (2.4.0+ only, never in the first minute). <- main.py:app_main, main.py:lifecycle_changed
- def prefs_sync_loop:11964 - B550: first connected run on a fresh install restores the settings from the server; after that every change is kept there.
- def ota_next_staged:12001 - B345: newer OTA code is downloaded and waits for the next start. <- main.py:app_main, main.py:build, main.py:copy_full_report, main.py:ota_resume_apply
- def app_restart:12008 - B345: safe close so the next (manual) start applies the staged code. A started bad-start counter is cleared first. <- main.py:app_main, main.py:ota_resume_apply, main.py:prefs_sync_loop
- def update_run_check:12030 <- main.py:app_main, main.py:update_bar
- def work:12033
- def update_open:12044 <- main.py:app_main, main.py:update_install
- def update_install:12047 - B345: download inside the app (progress bar), check the file, then hand it to the Android installer. Falls back to the browser.
- def paint:12054 <- main.py:app_main, main.py:prog, main.py:update_install, main.py:work
- def work:12057
- def prog:12063
- def update_body:12086 <- main.py:app_main, main.py:update_tile
- def update_tile:12112 <- main.py:app_main, main.py:settings
- def update_bar:12114 <- main.py:app_main, main.py:dashboard
- def build:12115 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def shadow_card:12137 - B512: the shadow measurements (no vote): how often each candidate filter's lean was right 15 minutes later, today. Display only. <- main.py:app_main, main.py:dashboard
- def build:12139 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def f18_card:12152 - B299: 9:20 lock of up to 18 filters for NIFTY/BANKNIFTY/SENSEX. Display only - never a vote.
- def build:12154 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def oi_lock_card:12171 - B295: OI lock strip at the very top of Home. Display only - never counted as a vote.
- def build:12173 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def pick_slot:12177 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def run:12178 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def pick_preset:12198 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def run:12199 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def set_names:12203
- def desk_set_msg:12214
- def desk_fetch:12216 <- main.py:app_main, main.py:copy_full_report, main.py:desk_report_run, main.py:doctor_scan
- def closed_tile:12222 - B366 (owner 03 Dec): settled (closed/cancelled) trades are folded away by default - only live / waiting trades fill the page. One tap opens the list; the choice <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build, main.py:server_cards_view
- def keep:12224
- def server_cards_view:12229 - B304: paint the blocks the SERVER built (title/lines/whitelisted buttons). None when absent or old -> the local layout below is used. <- main.py:app_main, main.py:desk_orders_body
- def desk_orders_body:12259
- def pick_period:12264 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body
- def run:12265 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def pick_mode:12268 <- main.py:app_main, main.py:desk_orders_body
- def run:12269 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def end_btn:12284 <- main.py:app_main, main.py:desk_orders_body
- def desk_advice_body:12304
- def desk_report_run:12320
- def desk_copy:12325
- def desk_report_body:12330
- def desk_alert_card:12337
- def desk_host:12343 <- main.py:app_main, main.py:dashboard, main.py:desk_positions_card, main.py:desk_tile
- def desk_data_unchanged:12346 - B366: the periodic repaint (every 15 s) rebuilt every Home/Options tile even when nothing had changed - the page then stalled 1-3 s for no reason. <- main.py:app_main, main.py:request_desk_refresh, main.py:run
- def desk_hosts_refresh:12358 <- main.py:app_main, main.py:build, main.py:capital_changed, main.py:changed
- def desk_tile:12375 <- main.py:app_main, main.py:desk_options_tiles, main.py:desk_report_tile, main.py:reports
- def build:12376 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def changed:12379
- def desk_orders_sub:12392
- def desk_advice_sub:12395
- def desk_review_sub:12399
- def desk_review_body:12402
- def desk_options_tiles:12419 <- main.py:app_main, main.py:options
- def desk_report_tile:12425
- def freeze_save:12430 <- main.py:app_main, main.py:freeze_heartbeat, main.py:freeze_watchdog
- def doctor_market_open:12438 <- main.py:app_main, main.py:doctor_auto_apply, main.py:doctor_auto_scan_poll, main.py:doctor_fix_run
- def doctor_collect_reports:12441 - Run the two existing read-only phone reports and return (master, active) as dicts.
- def doctor_scan:12452 <- main.py:app_main, main.py:doctor_auto_scan_poll, main.py:doctor_fix_run, main.py:go
- def doctor_copy:12498 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_button_row
- def run:12499 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def sc_refresh_buttons:12508 <- main.py:app_main, main.py:sc_sync_on_open, main.py:sc_watch, main.py:server_action_run
- def sc_watch:12517 - B290: wait for ONE job (queued -> running -> result). No 2-minute give-up; the server's own pending/running flags decide. <- main.py:app_main, main.py:server_action_run
- def server_action_run:12535 <- main.py:app_main, main.py:doctor_auto_apply, main.py:server_update_restart_run
- def sc_sync_on_open:12561 - Settings opened: show the job that is still running, or the last result.
- def server_action_ask:12572 <- main.py:app_main, main.py:sc_make_buttons
- def run:12573 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def go:12576
- def server_update_restart_run:12583
- def sc_make_buttons:12593 <- main.py:app_main, main.py:server_control_card
- def _ur:12598
- def go:12600
- def server_control_card:12611 <- main.py:app_main, main.py:settings
- def copy_out:12612
- def doctor_status_text:12619 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:doctor_home_strip
- def doctor_home_strip:12630 <- main.py:app_main, main.py:dashboard
- def build:12631 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def doctor_fix_run:12647 <- main.py:app_main, main.py:build, main.py:doctor_card_host
- def run:12648 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def go:12650
- def yes:12666
- def doctor_card_host:12673 <- main.py:app_main, main.py:reports
- def build:12674 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def send_whatsapp:12698
- def doctor_auto_apply:12714 - B310 (owner's standing yes, 01 Dec): after each scan the Doctor itself runs ONE whitelisted, guarded server action for a <- main.py:app_main, main.py:doctor_auto_scan_poll
- def doctor_auto_scan_poll:12739
- def capital_values:12751 <- main.py:app_main, main.py:capital_card, main.py:capital_summary, main.py:desk_positions_build
- def num:12752 <- auto_bot.py:premium_strength, main.py:app_main, main.py:capital_values, main.py:paper_edit_dialog
- def capital_changed:12758 <- main.py:app_main, main.py:capital_card
- def handler:12759 <- server.py:create_app, server.py:guarded, server.py:history_singleflight
- def capital_card:12766 <- main.py:app_main, main.py:settings
- def capital_summary:12773 <- main.py:app_main, main.py:desk_positions_build, main.py:tk_autofill, main.py:tk_caps_render
- def home_age_text:12777 - B359: '9 मि' / '1 घं 12 मि' since the trade opened (server clock seconds). <- main.py:app_main, main.py:home_trade_detail
- def home_trade_detail:12784 - B359 (owner 03 Dec): entry and current price side by side, how long the trade has run, and where the price sits between SL and target. <- main.py:app_main, main.py:desk_positions_build
- def desk_positions_build:12813
- def waiting_block:12823 - B374 (owner 03 Dec): waiting (pullback) orders are listed on Home with a cancel button; a cancelled one stays visible in the folded tile. <- main.py:app_main, main.py:desk_positions_build
- def _wc:12834
- def yes:12835
- def day_rows:12842 - B320 (owner 02 Dec): today's result stays on Home after the trades close - total, wins/losses, each closed trade, auto-bot line. <- main.py:app_main, main.py:desk_positions_build
- def _grp:12884 <- main.py:app_main, main.py:desk_positions_build
- def _home_close:12926
- def yes:12927
- def _home_edit:12932
- def _toggle_carry:12937
- def _toggle_guard:12942
- def desk_positions_card:12955 <- main.py:app_main, main.py:dashboard
- def apply_edit:12958
- def position_live_col:12963 - The SAME fields as the ticket (SL, target, average), now with live captions; closed orders show the result. <- main.py:app_main, main.py:position_live_host
- def on_chip:12975 <- main.py:adv_controls, main.py:app_main
- def val:12979 <- main.py:app_main, main.py:paper_edit_dialog, main.py:position_live_col
- def position_live_host:12990 <- main.py:app_main, main.py:server_paper_section
- def tk_cols:13002 <- main.py:app_main, main.py:tk_advice_run, main.py:tk_caps_render
- def tk_adv_key:13004 <- main.py:app_main, main.py:tk_advice_run, main.py:tk_caps_render
- def tk_adv_schedule:13006 <- main.py:app_main, main.py:tk_recalc
- def tk_why_none:13012 - Why no market-based advice can even be asked for (shown under the fields, never silent). <- main.py:app_main, main.py:tk_caps_render
- def tk_chip_apply:13020
- def run:13021 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def adv_controls:13040 - Spec lines (v3_inline_advice) -> small captions; a chip becomes a tap button (nothing fills by itself). <- main.py:app_main, main.py:position_live_col, main.py:tk_caps_render
- def tk_caps_render:13049 - Rebuild every caption from the cached advice + what is typed right now (no network; runs on each keystroke). <- main.py:app_main, main.py:tk_adv_schedule, main.py:tk_advice_run, main.py:tk_recalc
- def fnum:13077 <- main.py:app_main, main.py:tk_caps_render
- def tk_advice_run:13117
- def request_desk_refresh:13143 <- main.py:_home_close, main.py:_toggle_carry, main.py:_toggle_guard, main.py:_wc
- def run:13147 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def report_kind_box:13189 <- main.py:app_main, main.py:report_kind_body, main.py:report_kind_run
- def report_kind_run:13193
- def report_kind_body:13200 <- main.py:app_main, main.py:reports
- def desk_period_lines:13203 <- main.py:app_main, main.py:copy_full_report, main.py:desk_period_body
- def desk_period_body:13210 <- main.py:app_main, main.py:reports
- def pick_period:13212 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body
- def run:13213 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def report_track_body:13225 <- main.py:app_main, main.py:reports
- def copy_full_report:13230
- def report_button_row:13304 <- main.py:app_main, main.py:dashboard
- def reports:13313
- def fold:13315 <- main.py:app_main, main.py:reports
- def remember_scroll:13333
- def restore_scroll:13342
- def language_panel:13347 <- main.py:app_main, main.py:render_page
- def change_language:13350
- def drain_navigation:13363 <- main.py:app_main, main.py:navigate_to
- def navigate_to:13379 <- main.py:app_main, main.py:drain_navigation
- def wrap_delta_section:13411 <- main.py:app_main, main.py:options, main.py:scanner_content
- def refresh_mounted_data_sections:13418 <- main.py:app_main, main.py:flush_view_refresh
- def flush_view_refresh:13453
- def request_view_refresh:13483 <- main.py:add_filter_slot, main.py:app_main, main.py:closed_session_index_snapshot, main.py:continue_closed_watch_history
- def select:13489 <- main.py:add_option_symbol, main.py:app_main, main.py:change_language, main.py:change_watch
- def render_kept:13500 - B618 fix 2 (owner 18 Dec): re-show a page that was built before - no rebuild, no re-translation; only its numbers are refreshed in place. <- main.py:app_main, main.py:render_page
- def render_page:13529 <- main.py:app_main, main.py:select
- def desk_disk_restore_now:13655 - B617 fix 14: the last saved copy of every page's server data goes back into the caches BEFORE the first paint. <- main.py:app_main
- def record_watch_skip:13688 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def record_watch_outcome:13693 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_login_candle_bootstrap, main.py:watch_three_minute_warmup
- def watch_candle_recent:13703 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def watch_refresh_priority:13710 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def priority:13714
- def warm_selected_watch_three_minute_early:13726 <- main.py:app_main, main.py:continue_closed_watch_history, main.py:refresh_all_dhan_quotes, main.py:refresh_market
- def warm_index_one_minute_early:13846 <- main.py:app_main, main.py:refresh_market
- def refresh_market:13923 <- main.py:app_main, main.py:supervised_market_refresh
- def load_one:14076 <- main.py:app_main, main.py:refresh_market
- def rank_one:14397 <- main.py:app_main, main.py:refresh_market
- def owner_current:14402 <- main.py:app_main, main.py:input_current, main.py:persist_current_ranking, main.py:rank_one
- def input_current:14406 <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:run_cached_test
- def ranking_owner_current:14486 <- main.py:app_main, main.py:refresh_market
- def enrich:14497 <- main.py:app_main, main.py:refresh_market
- def supervised_market_refresh:14556
- def dhan_index_poll:14578
- def dhan_index_candle_poll:14617
- def server_table_fresh:14721 - B300: the server already scanned every name and keeps its own Dhan quota; the phone must not also pull candles from Dhan. <- main.py:_phone_dhan_shut, main.py:_table_fresh_safe, main.py:app_main, main.py:auto_scan_loop
- def _phone_dhan_shut:14727 - B617 (owner 18 Dec, fix 11): in market hours the phone never calls Dhan while the server is reachable (one account, 429s); B310 fresh-table rule kept. <- main.py:app_main
- def watch_three_minute_warmup:14733
- def watch_bootstrap_stop_requested:14837 <- main.py:app_main, main.py:watch_login_candle_bootstrap
- def watch_login_candle_bootstrap:14844
- def verified_foreground_alert_poll:14967
- def renewal_metadata_poll:14994
- def server_boxes_poll:15019 - B265: server box table every 15 s (one small read-only call); saved on the phone so a fresh open is filled at once.
- def server_quotes_poll:15049 - B265: server price table every 4 s in market hours (60 s otherwise); display fallback only.
- def paper_heartbeat_poll:15079
- def desk_disk_keeper:15088 - B607 (owner 17 Dec): Home trades, pool board, order book, move history and server prices are kept on the phone, so a reopened app
- def desk_save_now:15100 <- main.py:app_main, main.py:desk_disk_keeper
- def phone_stats_keeper:15116 - B600: today's error tally (DR|top) and AP counts saved on the phone once a minute when changed, restored at start (same day only).
- def server_desk_poll:15136 - B278: every 10 s in market hours (60 s otherwise) refresh the desk data; on ANY page watch for closed orders and
- def live_orders_fast_poll:15164 - B310 (owner 11:25): while a paper trade is OPEN the Home/Options P&L must move faster than every 10 s: only the order book and
- def server_scan_apply:15182 - B295: fill Watchlist/Scanner rows from the server table at once (HIST-tagged, never LIVE); newer local rows win. <- main.py:app_main, main.py:refresh_market, main.py:scan_market, main.py:server_scanner_poll
- def server_scanner_poll:15215 - B278: the server Scanner/Super Five table (about 40 KB) every 20 s in market hours, 5 min otherwise.
- def server_candles_preload_poll:15238 - B279: ONE bulk call fills the 1m history of every name whose own history is empty (fill-only: the phone's own candles always win).
- def _prep:15247
- def paper_server_refresh:15264 - Fetch server paper state (heartbeat + positions); read-only. <- main.py:_toggle_carry, main.py:_toggle_guard, main.py:app_main, main.py:apply_edit
- def paper_server_open:15292
- def paper_server_close:15308
- def paper_edit_dialog:15316 - B255: the trade (side, qty, entry) is fixed; only protection levels are editable, and only for OPEN positions. <- main.py:_home_edit, main.py:app_main, main.py:desk_positions_build, main.py:server_paper_section
- def val:15319 <- main.py:app_main, main.py:paper_edit_dialog, main.py:position_live_col
- def save_edit:15328
- def num:15329 <- auto_bot.py:premium_strength, main.py:app_main, main.py:capital_values, main.py:paper_edit_dialog
- def server_paper_section:15349 <- main.py:app_main, main.py:options, main.py:paper_trading_center
- def paper_heartbeat_snapshot:15384 <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_settings_watch:15389 - B243: report-only drift check of settings that matter; never changes anything. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_restore_settings:15401 - One-tap restore of the few safety defaults; the owner presses it, Doctor never does. <- main.py:app_main, main.py:repair_board
- def doctor_timers:15409 - B243: cycle times and ages the owner asked to see. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def renewal_doctor_snapshot:15428 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def ssk_auto_login:15434 <- main.py:app_main, main.py:doctor_run_action
- def closed_hist_prime_poll:15450 - B256: after a login while the market is closed, start the Watchlist HIST load by itself
- def freeze_heartbeat:15487
- def freeze_watchdog:15500
- def watch_pulse_poll:15528 - B492: the 'alive' effect - the side bar of a live bullish (green) / bearish (red) share breathes (strong ones every second, others every two); nothing moves whe
- def oracle_assessment_poll:15554 - Reuse a 180s read-only Oracle cache; never request from a widget.
- def refresh_after_resume:15673
- def lifecycle_changed:15767
- def ota_background:15831 - B326: stage newer gate-verified code for the next start; mark this start good after it stayed up. <- main.py:main
- def mark:15834
- def loop:15836
- def main:15846 <- clone_signal_runner.py:_run_marked

## src/market_feed.py (199 lines) Read-only Angel One adapter. Never sends orders or logs credentials.
- class FeedError:12 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:_call, clone_v2_gateway.py:_fetch
- class SessionExpired:13 <- market_feed.py:AngelFeed, market_feed.py:request, server_feed.py:ServerAngelFeed, server_feed.py:_call
- class AngelFeed:15 <- server.py:create_app
- def connected:29
- def disconnect:30 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def request:32 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, market_feed.py:AngelFeed
- def connect:60 <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:backup_daily, device_registry_226.py:DeviceRegistry
- def master:77 <- market_feed.py:AngelFeed, market_feed.py:expiries, market_feed.py:option_chain, market_feed.py:option_history
- def resolve:85 <- filter_lab.py:Lab, filter_lab.py:step, main.py:app_main, main.py:dashboard_hist_agreement
- def expiries:97 <- server_feed.py:ServerAngelFeed, server_feed.py:expiries
- def number:106 <- market_feed.py:AngelFeed, market_feed.py:history, market_feed.py:nonnegative, market_feed.py:option_chain
- def nonnegative:111 <- market_feed.py:AngelFeed, market_feed.py:option_chain
- def timestamp:116 <- analysis_quality.py:quality_check, auto_bot.py:AutoBot, auto_bot.py:_archive_day, auto_bot.py:make_pricer
- def quotes:124 <- market_feed.py:AngelFeed, market_feed.py:history, market_feed.py:option_chain
- def history:127 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_oi_lock, server_feed.py:ServerAngelFeed, server_feed.py:history
- def option_chain:149 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, server.py:create_app, server.py:dhan_option_chain
- def option_history:179 <- server_feed.py:ServerAngelFeed, server_feed.py:option_history

## src/market_memory.py (138 lines) BOT KING read-only historical market-memory analytics (no feeds, file I/O or trades).
- class MarketSession:15
- def remember_session:45 - Return a new bounded immutable history; reject conflicting history revisions.
- def analyze_memory:71 - Describe past observations and *conditional scenarios*, never trade signals.

## src/market_research_planner.py (92 lines) Read-only BOT KING Smart Engine data-discovery planner.
- class ResearchRequest:16
- def plan_research:37 - Report source choices without executing any external request.

## src/option_ticket.py (121 lines) B248: pure maths for the friendly option order ticket (no I/O, no orders).
- def time_hint:15 - (window, level, hindi text) for an epoch time. General market-hours table, NOT measured on this account. <- main.py:app_main, main.py:ticket_card
- def _num:26 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def price_from_pct:33 - kind 'sl' or 'tg'. Returns price or None. <- main.py:app_main, main.py:tk_recalc
- def pct_from_price:43 - Percent distance in the correct direction; None if price is on the wrong side. <- main.py:app_main, main.py:tk_autofill, main.py:tk_recalc, main.py:tk_rewait
- def ticket_summary:53 - Rupee view. Every field None when inputs are invalid. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel, main.py:ticket_server_open
- def averaging_scenarios:79 - Rupee view for 'no averaging' and after each owner-typed level (BUY only, same contract). <- main.py:app_main, main.py:tk_caps_render, main.py:tk_recalc, main.py:tk_srv_preview
- def row:108 <- clone_v2_gateway.py:bank_px, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:live_oi_write

## src/oracle_226_client.py (92 lines) Read-only BOT KING 226 Oracle cache transport.
uses: re, server_feed
- class OracleCacheError:16 <- oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__, oracle_226_client.py:_read, oracle_226_client.py:candles
- class Oracle226Client:20
- def _read:35 <- dhan_totp_keeper.py:run_once, dhan_ws.py:WS, dhan_ws.py:recv, history_bank.py:HistoryBank
- def snapshot:61 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build
- def candles:70

## src/oracle_device_login_226.py (91 lines) BOT KING 226 optional device login transport; not wired into the app.
uses: re, server_feed
- class OracleDeviceLoginError:15 <- oracle_device_login_226.py:OracleDeviceLogin226, oracle_device_login_226.py:_post, oracle_device_login_226.py:login
- class OracleDeviceLogin226:19
- def _post:26 <- dhan_feed.py:DhanFeed, dhan_feed.py:_batch_market_quote, dhan_feed.py:historical, dhan_feed.py:intraday
- def login:52 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_login

## src/ota_boot.py (240 lines) B326: code updates without a new APK (stdlib only, never imported by anything that can fail).
- def data_dir:25 <- main.py:app_main, main.py:ota_next_staged, ota_boot.py:check_and_stage, ota_boot.py:fail
- def _vt:31 <- ota_boot.py:check_and_stage, ota_boot.py:prepare, v3_native.py:native_ok, v3_native.py:restart_ok
- def _read:38 <- dhan_totp_keeper.py:run_once, dhan_ws.py:WS, dhan_ws.py:recv, history_bank.py:HistoryBank
- def _write:46 <- filter18.py:Filter18Lock, filter18.py:update, oi_lock.py:OiLock, oi_lock.py:_archive
- def _sha:53 <- ota_boot.py:_bundle_ok, ota_boot.py:check_and_stage
- def _bundle_ok:57 <- ota_boot.py:_promote, ota_boot.py:check_and_stage, ota_boot.py:prepare
- def installed_version:72 <- ota_boot.py:check_and_stage, ota_boot.py:prepare
- def _promote:80 - A staged bundle (downloaded last run) becomes the active one. <- ota_boot.py:prepare
- def _quarantine:100 <- ota_boot.py:fail, ota_boot.py:prepare
- def prepare:116 - Call first thing at start. Returns True when a bundle is active (its modules are first on sys.path).
- def patched_main_source:149
- def fail:157 - Patched code broke while starting: switch it off, bundled code is used from now on.
- def mark_ok:170 - Called once the app has stayed up and drawn its page. <- main.py:app_main, main.py:app_restart, main.py:mark, main.py:ota_background
- def label:178 <- main.py:app_main, main.py:data_overview, main.py:doctor_fix_run, main.py:run
- def status:184 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def check_and_stage:197 - Background step: fetch manifest, download + verify + stage a newer bundle. Never raises. -> short state text. <- main.py:loop, main.py:ota_background
- def get:204 <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:agreement_detail, analysis_quality.py:candle_provenance_diagnostic, analysis_reports.py:AnalysisAudit

## src/paper_bot_slots.py (94 lines) Independent paper-bot slots and an offline-only portfolio ledger.
- def bootstrap:19 - Migrate a legacy single paper position once; never lose existing slots. <- paper_bot_slots.py:load_slot, paper_bot_slots.py:positions_summary, paper_bot_slots.py:save_slot
- def save_slot:34
- def load_slot:45
- def record:52 - Append a bounded, tagged paper record. Never describe it as broker fill. <- clone_signal_runner.py:oi_loop, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def positions_summary:76

## src/paper_engine.py (79 lines) Deterministic manual-mark PAPER execution only. No network/order API.
- def finite:5 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:bot_values, main.py:chart_paper_trade
- def levels:9 <- filter18.py:compute, main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot
- def pnl:14
- def validate_expiry:20 <- main.py:app_main, main.py:bot_values
- def risk_check:24 <- main.py:app_main, main.py:check_trade_risk
- def evaluate_mark:34 <- main.py:app_main, main.py:paper_tick

## src/preference_store.py (102 lines) Serialize preference writes without blocking Flet's event loop on native RPC.
- def load_preferences:9 <- main.py:app_main
- def revision:19 <- main.py:app_main, main.py:super_five_minute_refresh, preference_store.py:load_preferences
- class PreferenceWriter:26 <- main.py:app_main
- def save:33 <- clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app, filter_lab.py:Lab, filter_lab.py:resolve
- def flush:70 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def _log_error:96 <- preference_store.py:PreferenceWriter, preference_store.py:flush

## src/refresh_coordinator.py (102 lines) Read-only request coalescing for BOT KING logical refresh lanes.
- class LaneCoordinator:16 - Single-flight same-source requests, bounded recent-result reuse. <- server_feed.py:ServerDhanReadOnly, server_feed.py:__init__, server_feed.py:disconnect
- def run:36 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def invalidate:90
- def cache_size:99

## src/refresh_policy.py (53 lines) BOT KING read-only four-lane refresh planning constants.
- class DataLane:12
- def data_changed:35 - Only a real, distinct source revision warrants a data-driven repaint.
- def completed_bar_revision:40 - Stable revision from the latest completed OHLCV bar, not a quote clock.

## src/scanner_engine.py (316 lines) Transparent, candle-only screening. No broker quotes or probability claims.
- def server_filters:14 - Filter set the SERVER uses so its numbers match the phone: the owner's saved selection when a <- box_table.py:build_row, box_table.py:tech_box, clone_signal_runner.py:evaluate, clone_signal_runner.py:scanner_publish
- def canonical_filter_selection:31 - One-way legacy migration: keep Dhan Max Pain, never a second Max Pain. <- main.py:app_main, main.py:backup_payload, main.py:import_backup, scanner_engine.py:server_filters
- def ema:49 <- chart_indicators.py:chart_indicators, main.py:app_main, main.py:scan_market, scanner_engine.py:analyze
- def supertrend_series:56 - Per-bar Supertrend (ATR14 x3), the SAME recurrence analyze() uses. Returns [(line_value, trend)] per bar. <- main.py:app_main, main.py:overlay_dots
- def pivot_value:78 - Previous-bar pivot, the SAME value analyze() votes on (None when fewer than 2 bars). <- main.py:app_main, main.py:overlay_dots
- def analyze:85 <- audit-dhan-51-candles.py:main, box_table.py:build_row, box_table.py:tech_box, clone_replay.py:replay_day
- def regular_cash_bar:131 <- scanner_engine.py:analyze
- def add:154 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:main
- def rank_candidates:265 <- clone_signal_runner.py:scanner_publish, main.py:app_main, main.py:publish_partial_ranking

## src/secure_credentials.py (124 lines) Fail-closed credential persistence contract for BOT KING.
uses: server_feed
- class SecureStorageUnavailable:11 - Native OS-backed credential storage is not installed. <- secure_credentials.py:UnavailableCredentialStore, secure_credentials.py:VerifiedNativeCredentialStore, secure_credentials.py:__init__, secure_credentials.py:delete
- class SecureCredentialStore:15
- def read:16 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:17 <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:_one, auto_bot.py:_twin_tick
- def delete:18 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore
- class DhanSessionRecord:22 - Non-secret metadata; do not serialize the server access key here.
- def origin_scoped_pairing_key:29 - Non-secret Keystore alias scoped to one validated HTTPS server origin. <- secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:__init__
- class UnavailableCredentialStore:48 - Safe fallback: never persist or silently pretend a secret was saved.
- def read:51 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:54 <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:_one, auto_bot.py:_twin_tick
- def delete:59 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore
- class VerifiedNativeCredentialStore:63 - Adapter for an already-verified native Keystore service.
- def read:79 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:88 <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:_one, auto_bot.py:_twin_tick
- def delete:98 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore
- class OriginScopedPairingStore:107 - Bind a pairing secret to an HTTPS origin, never to a global alias.
- def read:114 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:117 <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:_one, auto_bot.py:_twin_tick
- def delete:120 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore

## src/server_feed.py (862 lines) Optional owner-operated HTTPS transport for the read-only Angel adapter.
uses: market_feed, re, refresh_coordinator
- def direct_https_opener:13 - Do not route BOT KING credentials through environment-configured proxies. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:_device_call, clone_v2_gateway.py:_paper_call, clone_v2_gateway.py:connect
- def checked_pairing_key:23 - Reject malformed HTTP-header keys before urllib raises UnicodeEncodeError. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:start_dhan_browser_login, main.py:app_main
- class NoRedirect:36 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:37 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def server_origin:41 <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:pin_login, clone_v2_gateway.py:pin_set
- class ServerAngelFeed:55
- def connected:61
- def _call:64 <- server_feed.py:ServerAngelFeed, server_feed.py:ServerDhanReadOnly, server_feed.py:assessment, server_feed.py:batch_quotes
- def connect:101 <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:backup_daily, device_registry_226.py:DeviceRegistry
- def revoke:125 - Use from a worker thread; local disconnect always completes. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_revoke
- def history:133 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_oi_lock, server_feed.py:ServerAngelFeed, server_feed.py:history
- def expiries:138 <- server_feed.py:ServerAngelFeed, server_feed.py:expiries
- def option_chain:143 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, server.py:create_app, server.py:dhan_option_chain
- def option_history:148 <- server_feed.py:ServerAngelFeed, server_feed.py:option_history
- def validated_login_index_batch:166 - Validate a read-only, last-known three-index Dhan response for login.
- class ServerDhanReadOnly:202 - Ephemeral, HTTPS-only Dhan gateway session; never persists pairing keys.
- def connected:225
- def historical_only:229
- def disconnect:232 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def _call:245 <- server_feed.py:ServerAngelFeed, server_feed.py:ServerDhanReadOnly, server_feed.py:assessment, server_feed.py:batch_quotes
- def _call_serialized:249 <- server_feed.py:ServerDhanReadOnly, server_feed.py:_call
- def connect:350 <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:backup_daily, device_registry_226.py:DeviceRegistry
- def activate_verified:368 - Activate only after Settings has verified status and LTP over HTTPS.
- def activate_historical_verified:387 - Allow historical-only read access after an actual Dhan candle response.
- def index_batch_quotes:417 - Fetch three index prices with one serialized, authenticated request.
- def verified_equity_symbol:450 - Authenticate a custom stock against the Oracle registry, without broker LTP. <- server_feed.py:ServerDhanReadOnly, server_feed.py:intraday
- def selected_equity_quotes:472 - One bounded read-only Dhan batch for user-selected dynamic equities. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:batch_quotes, clone_v2_gateway.py:equity_quotes_for_watchlist, server_feed.py:ServerDhanReadOnly
- def quote:506 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:doctor_search_titles
- def cooldown_remaining:520 - Seconds left before a rate-limited read-only endpoint may be retried. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch, main.py:app_main, main.py:dhan_index_candle_poll
- def batch_quotes:527 - Read the Oracle-owned 51-equity snapshot without a new Dhan API call. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_with_bootstrap
- def equity_quotes_for_watchlist:574 - Quote only user-selected equities; safely recover if old Oracle lacks route.
- def equity_quotes_with_bootstrap:603 - Use cached Oracle quotes first; bounded read-only recovery if no valid snapshot. <- server_feed.py:ServerDhanReadOnly, server_feed.py:equity_quotes_for_watchlist
- def still_within_source_age:618
- def intraday:670 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def assessment:685 - Read matching Oracle evidence; never fetch new Dhan market data.
- def server_readiness:764 - Share a validated, read-only Oracle readiness result for 10 seconds.
- def fetch_and_validate:773
- def option_expiries:788 - Broker-listed expiries from the Oracle Dhan read-only route. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_expiries, server.py:create_app, server.py:dhan_option_expiries
- def option_chain_metrics:807 - Unverified OI metrics only; never a live trading signal.

## src/shared_assessment_ui.py (123 lines) Strict presentation of Oracle shared assessment: unverified != bullish signal.
- def assessment_lines:7 - Display cached per-symbol values without interpreting stale metrics as votes. <- main.py:app_main, main.py:oracle_assessment_notes
- def compact_assessment_summary:101 - One readable line for Watchlist/Dashboard, from the same validated five rows. <- main.py:app_main, main.py:oracle_assessment_notes

## src/snapshot_store.py (406 lines) Bounded, atomic local storage for last successful PUBLIC market snapshots.
- def public_copy:17 <- snapshot_store.py:SnapshotStore, snapshot_store.py:_validated_restore_record, snapshot_store.py:put
- class SnapshotStore:29 <- main.py:app_main, snapshot_store.py:__init__, snapshot_store.py:_restore_incremental
- def _validated_restore_record:70 - Validate each disk record independently for either backend. <- snapshot_store.py:SnapshotStore, snapshot_store.py:__init__, snapshot_store.py:_restore_incremental
- def _connect_incremental:86 <- snapshot_store.py:SnapshotStore, snapshot_store.py:_restore_incremental, snapshot_store.py:_save_incremental
- def _encode_record:98 <- snapshot_store.py:SnapshotStore, snapshot_store.py:_restore_incremental, snapshot_store.py:_save_incremental
- def _restore_incremental:100 <- snapshot_store.py:SnapshotStore, snapshot_store.py:__init__
- def _save_incremental:137 <- snapshot_store.py:SnapshotStore, snapshot_store.py:put
- def key:166 <- clone_day2_apply_queue.py:SmartApplyQueue, clone_day2_apply_queue.py:ingest_burst, clone_day2_apply_queue.py:receive, snapshot_store.py:SnapshotStore
- def valid:168 <- historical_session_window.py:_strip_after_close_suffix, snapshot_store.py:SnapshotStore, snapshot_store.py:_validated_restore_record, snapshot_store.py:get
- def identity_valid:245 <- snapshot_store.py:SnapshotStore, snapshot_store.py:_validated_restore_record, snapshot_store.py:get, snapshot_store.py:put
- def _physical_bytes:257 <- snapshot_store.py:SnapshotStore, snapshot_store.py:diagnostics
- def diagnostics:264 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def get:287 <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:agreement_detail, analysis_quality.py:candle_provenance_diagnostic, analysis_reports.py:AnalysisAudit
- def put:307 <- main.py:app_main, main.py:fetch_market_data_uncached, main.py:fetch_news, server.py:create_app
- def latest_markets:382 <- main.py:app_main, main.py:provider_changed
- def age_label:395 <- main.py:app_main, main.py:fetch_news, main.py:fusion_card, main.py:quote_caption

## src/storage_paths.py (17 lines) Use Flet's durable, app-private directory on packaged phones.
- def data_directory:6 <- storage_paths.py:storage_paths
- def storage_paths:14

## src/ticket_study.py (204 lines) B305: ticket hints from the nightly move study (how often a swing reached X points). Pure; display only, never fills a field by itself.
- def reach_share:5 - Share (0..1) of swings that reached at least `points` (linear between rows of the [[pts, share], ...] table). <- ticket_study.py:hint_lines, ticket_study.py:share
- def _n:24 <- clone_v2_gateway.py:_bars, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app, ticket_study.py:auto_levels
- def swings_of:32 <- ticket_study.py:auto_levels, ticket_study.py:hint_lines, ticket_study.py:levels
- def hint_lines:40 - -> {"wait": [...], "sl": [...], "tg": [...]} spec lines {"text","tone"} (tone: good / warn / bad / muted). <- main.py:app_main, main.py:tk_caps_render
- def share:54 <- ticket_study.py:hint_lines
- def lot_cap_lines:79 - Soft warnings (never a block) when typed lots pass the owner's 6/6/4 limit. <- main.py:app_main, main.py:tk_recalc
- def scenario_rows:89 - The three situations: only first buy / first + avg1 / first + avg1 + avg2. <- main.py:app_main, main.py:tk_recalc
- def _cdf:112 <- ticket_study.py:bs_price, trade_advisor.py:bs_price
- def bs_price:116 - Black-Scholes premium (zero rate) - same arithmetic the server advice uses; only turns underlying levels into premium levels. <- auto_bot.py:f, auto_bot.py:make_pricer, ticket_study.py:levels, ticket_study.py:solve_spot
- def solve_spot:127 - Underlying that gives `premium` at this vol (the server derived the vol from that same underlying, so this recovers it). <- ticket_study.py:levels
- def levels:140 - Premium levels from arithmetic only (no risk-limit input): the 25-day swing sizes (median / 75th / 90th percentile, in underlying points) <- filter18.py:compute, main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot
- def auto_levels:178 - Suggested boxes for a ticket (the owner edits them afterwards). <- main.py:app_main, main.py:tk_autofill, main.py:tk_rewait

## src/v3_app_update.py (68 lines) B298: in-app update check against public GitHub Releases. Pure logic (no flet); display + download link only.
- def parse_version:11 - 'v2.3.271' / '2.3.271' -> (2, 3, 271); anything unreadable -> None. <- v3_app_update.py:pick_release
- def pick_release:20 - Newest release for this app role that is newer than `current` and has an APK; else None. <- v3_app_update.py:check
- def check:47 - -> {'state': 'new'|'latest'|'error', ...}. Never raises. <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def status_text:59 <- main.py:app_main, main.py:server_scan_apply, main.py:update_body

## src/v3_brain_staging_api.py (136 lines) Box Six independent HTTP staging service; NEVER mount on Oracle Dhan gateway.
uses: v3_brain_staging_memory
- class EventInput:19
- def create_staging_app:27 - Construct isolated app with no brokerage or Oracle gateway dependencies. <- v3_brain_staging_api.py:run_loopback
- def close_ledger:35
- def authorized:39 <- clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:auto_config_get
- def health:48 <- v3_onepass_root_cause_audit_20261124.py:main
- def events:57 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_events
- def sync:72 <- clone_v2_gateway.py:brain_sync, clone_v2_gateway.py:create_app
- def backup:84 <- brain_memory.py:BrainMemory, brain_memory.py:backup_daily, v3_brain_staging_memory.py:StagingBrainLedger, v3_brain_staging_memory.py:restore_to_new
- def restore_status:100
- def run_loopback:110 - Explicit local-only launch; no module-import side effects or prod routes.

## src/v3_brain_staging_memory.py (187 lines) Standalone V3 M Brain staging ledger and encrypted backup (no gateway wiring).
- def _canonical:21 <- v3_brain_staging_memory.py:StagingBrainLedger, v3_brain_staging_memory.py:append
- class StagingBrainLedger:45 - Caller passes Master-authorized device credentials, held in memory only. <- v3_brain_staging_api.py:create_staging_app
- def close:76 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def _authorize:79 <- v3_brain_staging_api.py:authorized, v3_brain_staging_api.py:create_staging_app, v3_brain_staging_memory.py:StagingBrainLedger, v3_brain_staging_memory.py:append
- def append:85 <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:quality_check, analysis_reports.py:complete_filter_rows, app_prefs.py:_value
- def since:113 <- v3_brain_staging_api.py:create_staging_app, v3_brain_staging_api.py:sync
- def encrypted_backup:126 - Encrypt serialized SQLite bytes in RAM; never create plaintext backup. <- v3_brain_staging_api.py:backup, v3_brain_staging_api.py:create_staging_app
- def restore_to_new:139 - Staging restore only, never overwrite a nonempty/existing database.
- def audit:180 <- v3_brain_staging_api.py:create_staging_app, v3_brain_staging_api.py:health

## src/v3_breadth.py (29 lines) B248 Breadth: share of the watchlist moving up vs down (display only, never a vote).
- def breadth:5 - changes: iterable of day-change % (None/invalid ignored). Returns dict or None. <- main.py:app_main, main.py:watch_visible_tick
- def breadth_text:24 <- main.py:app_main, main.py:watch_visible_tick

## src/v3_building_doctor.py (76 lines) BOT KING V3 read-only live Building Doctor and adaptive UI pacing.
- class BuildingDoctor:15 <- main.py:app_main
- def start_login:24 <- main.py:app_main, main.py:check_clone_v2_connection
- def milestone:29 <- main.py:app_main, main.py:check_clone_v2_connection, main.py:run_cached_test, main.py:v3_live_building_panel
- def observe:33 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_poll_once, main.py:app_main
- def error:37 <- audit-dhan-51-candles.py:main, main.py:app_main, main.py:log_error
- def adaptive_gap:40 - Only pace UI; never modify broker refresh or candle timeframes. <- main.py:app_main, main.py:flush_view_refresh, v3_building_doctor.py:BuildingDoctor, v3_building_doctor.py:report
- def valid_quote:49 <- main.py:app_main, main.py:run_cached_test, main.py:v3_live_building_panel, v3_building_doctor.py:BuildingDoctor
- def valid_history:54 <- v3_building_doctor.py:BuildingDoctor, v3_building_doctor.py:report
- def report:59 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report

## src/v3_candle_source_review.py (73 lines) Read-only evidence-quality review for suspicious repeated cached candles.
- def inspect_candle_tail:13 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect

## src/v3_capital.py (113 lines) B282 capital, risk and sizing maths (pure, no Flet, no network, no orders). All numbers are the owner's paper capital: it starts at the
- def _n:5 <- clone_v2_gateway.py:_bars, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app, ticket_study.py:auto_levels
- def day_summary:9 - capital: owner's chosen amount. orders: server book rows (open ones + today's closed). Returns a dict for the Home/Risk cards. <- main.py:app_main, main.py:capital_summary
- def size_for_risk:55 - Most lots/units the owner's risk % allows when the stop is hit; also capped by free money. Returns dict or None. <- main.py:app_main, main.py:tk_caps_render
- def cash_vs_option:75 - Same lot, same idea: put the money in the share (cash) or in the option (premium). Plain numbers + a one-line leaning (not a guarantee). <- main.py:app_main, main.py:tk_caps_render
- def averaging_plan:99 - Average levels from the advisor's pull-back list. After averaging the stop stays at the same invalidation level; shows the new average.

## src/v3_compact_doctor.py (76 lines) V3 concise error-first diagnostics with complete selected-filter inventory.
uses: scanner_engine
- def compact_doctor:8 <- main.py:app_main, main.py:run_cached_test, main.py:v3_live_building_panel

## src/v3_dashboard_bar_monitor.py (89 lines) Cache-only error-only monitor for dashboard HIST agreement bars.
- class DashboardBarMonitor:12 <- main.py:app_main
- def observe:19 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_poll_once, main.py:app_main
- def report:54 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report

## src/v3_dashboard_last_good.py (45 lines) Exact-identity, in-process last-good historical agreement for dashboard UI.
- class LastGoodHistoricalAgreement:9 <- main.py:app_main
- def resolve:16 <- filter_lab.py:Lab, filter_lab.py:step, main.py:app_main, main.py:dashboard_hist_agreement

## src/v3_disabled_legacy_broker.py (34 lines) V3-only quarantine for retired Angel One/Yahoo adapter paths.
- class V3DisabledLegacyBroker:7 <- main.py:app_main
- def connected:16
- def disconnect:19 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def revoke:23 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:pin_revoke
- def blocked:30

## src/v3_doctor_guard.py (85 lines) B309 Doctor server-action guard + audit trail (pure; no I/O, no network, never touches keys, orders or code).
- class DoctorGuard:17 <- main.py:app_main
- def allowed:23 <- device_auth_226.py:PinAttemptLimiter, device_auth_226.py:clear_after_success, main.py:app_main, main.py:doctor_fix_run
- def auto_allowed:33 - B310: may the Doctor run this action without asking? (False, reason) otherwise. <- main.py:app_main, main.py:doctor_auto_apply
- def skipped:48 - B310: write 'did NOT do it, because …' to the log, at most once per SKIP_LOG_SECONDS per action+reason. <- main.py:app_main, main.py:doctor_auto_apply
- def approved:55 - Owner tapped yes. Remember the findings that existed before. <- main.py:app_main, main.py:doctor_auto_apply, main.py:doctor_fix_run, main.py:run
- def finished:62 - Called after the action ended and a fresh scan ran. Returns one Hindi line, or '' when nothing was pending. <- main.py:app_main, main.py:server_action_run
- def lines:83 <- main.py:app_main, main.py:build, main.py:doctor_card_host, server_report.py:build

## src/v3_doctor_repairs.py (116 lines) Safe on-phone Doctor repair ledger (J5). Pure logic, no I/O, no requests.
- def _valid_time:25 <- v3_doctor_repairs.py:RepairLedger, v3_doctor_repairs.py:StuckFlagWatch, v3_doctor_repairs.py:note_run, v3_doctor_repairs.py:propose
- class StuckFlagWatch:29 - Remembers since when each busy flag has been continuously True. <- main.py:app_main
- def sample:35 <- main.py:app_main, main.py:doctor_collect_findings
- def stuck:46 - Names busy for at least their own limit (``limits`` overrides ``limit`` per name). <- main.py:app_main, main.py:doctor_collect_findings
- def forget:54 <- main.py:app_main, main.py:doctor_run_action
- class RepairLedger:58 <- main.py:app_main
- def note_run:68 - Record every run, even when nothing was needed, so the log is never silently empty. <- main.py:app_main, main.py:doctor_run_safe_repairs
- def propose:76 - Return only findings that are allowlisted, under the cap, and cooled down. <- main.py:app_main, main.py:doctor_run_safe_repairs
- def record:97 <- clone_signal_runner.py:oi_loop, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def report:109 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report

## src/v3_doctor_summary.py (249 lines) B279 smart Doctor summary (pure, no Flet, no network, no orders).
- def _f:30 <- v3_doctor_summary.py:phone_findings, v3_doctor_summary.py:server_findings
- def _g:34 <- v3_doctor_summary.py:phone_findings
- def phone_findings:42 - Findings from the phone's two reports. ctx: market_open (bool), server_connected (bool). <- v3_doctor_summary.py:build
- def server_findings:184 - Findings from the server-report checks ([{name, ok, detail}]). <- v3_doctor_summary.py:build
- def build:200 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def _line:222 <- main.py:app_main, main.py:option_chain_preview, v3_doctor_summary.py:short_text
- def short_text:231 <- v3_doctor_summary.py:build, v3_doctor_summary.py:full_text
- def full_text:240 <- v3_doctor_summary.py:build

## src/v3_equity_session_calendar.py (71 lines) NSE/BSE equity regular-session holiday gate for BOT KING V3 (offline).
- def ist_clock:23 <- v3_equity_session_calendar.py:equity_refresh_window, v3_equity_session_calendar.py:equity_session_closed_detail, v3_equity_session_calendar.py:regular_equity_day, v3_equity_session_calendar.py:regular_equity_hours
- def regular_equity_day:33 <- clone_signal_runner.py:closed_sleep, clone_signal_runner.py:last_close_end, v3_equity_session_calendar.py:equity_refresh_window, v3_equity_session_calendar.py:regular_equity_hours
- def equity_session_closed_detail:47 - User-facing OFF reason, never a claim that live quotes are verified. <- main.py:app_main, main.py:check_clone_v2_connection
- def regular_equity_hours:64 <- clone_signal_runner.py:cycle, main.py:app_main, main.py:get_market_data, main.py:regular_hours
- def equity_refresh_window:68 <- clone_signal_runner.py:data_quiet, main.py:app_main, main.py:refresh_hours

## src/v3_f18_ui.py (29 lines) B299: pure text for the Home '12 फ़िल्टर • 9:20' card (no flet). Display only - nothing here is a vote.
- def head_line:7 <- main.py:app_main, main.py:build, main.py:f18_card
- def mark_line:16 - 'OI↑ PCR↓ Pivot↑ …' for the indicators that have data, then the ones without. <- main.py:app_main, main.py:build, main.py:f18_card
- def week_line:26 <- main.py:app_main, main.py:build, main.py:f18_card, main.py:oi_lock_card

## src/v3_four_box_source_readiness.py (164 lines) Read-only exact-frame C/N/F/O source endpoint audit.
uses: five_engine, v3_option_oi_flow, v3_option_position
- def _positive_stamp:11 <- v3_four_box_source_readiness.py:four_box_source_readiness, v3_four_box_source_readiness.py:valid_news_context_count
- def valid_news_context_count:15 - One safe, deduplicated source-shaped RSS count for UI and both Doctors. <- main.py:app_main, main.py:doctor_news_ok, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def four_box_source_readiness:45 - Describe what real cache data can prove; never synthesize a vote. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel

## src/v3_fut_buildup.py (35 lines) B253: index-futures build-up classification from price AND open interest (pure, read-only, never a vote by itself).
- def futures_buildup:14 - bars: [(t,o,h,l,c,v)...]; oi: same-length list of open interest. None unless both moved enough. <- clone_replay.py:fut_bias, clone_signal_runner.py:fut_row, clone_signal_runner.py:fut_snapshot, sim_bot.py:World

## src/v3_heavyweights.py (61 lines) B253: heavy-weight constituents lean for an index (pure, read-only, never a vote until the gate passes).
- def constituents:18 <- clone_replay.py:main, clone_signal_runner.py:cycle
- def _move:22 - (change, decisive) for one constituent over the last LOOKBACK bars; decisive = move beats half the typical 30-bar range. <- v3_heavyweights.py:heavy_lean
- def heavy_lean:37 - {"bullish","bearish","lean","coverage","decisive"} or None when coverage is thin. <- clone_replay.py:replay_day, clone_signal_runner.py:cycle

## src/v3_hist_close_display.py (36 lines) Read-only historical close label. Never promotes OHLC into Dhan LTP.
- def historical_close_display:7 - Return (price label, status) for a completed exact-frame (1m/3m/5m) Dhan candle, else None. <- main.py:app_main, main.py:hist_close_for_display

## src/v3_historical_vote_replay.py (268 lines) Offline HIST voting replay, separate from validated LIVE five-engine votes.
uses: filter_wiring_audit, five_engine, historical_session_window, scanner_engine
- def _historical_measured:27 - Only explicit attested HIST directional samples; never imply LIVE proof. <- v3_historical_vote_replay.py:historical_vote_replay
- def historical_vote_replay:68 <- main.py:app_main, main.py:cached_historical_final_replay, main.py:filter_five_diagnostic_panel, main.py:inspect
- def simulated_conflict_policy_matrix:254 - Synthetic POLICY SELF-TEST ONLY: never represent as historical Dhan votes. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect

## src/v3_inline_advice.py (347 lines) B283 inline advice (pure: no Flet, no network, no orders).
- def _n:11 <- clone_v2_gateway.py:_bars, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app, ticket_study.py:auto_levels
- def _m:19 <- v3_inline_advice.py:avg_lines, v3_inline_advice.py:cash_lines, v3_inline_advice.py:closed_lines, v3_inline_advice.py:facts_lines
- def _p:23 <- v3_inline_advice.py:avg_lines, v3_inline_advice.py:entry_lines, v3_inline_advice.py:order_lines, v3_inline_advice.py:sl_lines
- def line:27 <- data_digest.py:write, v3_inline_advice.py:avg_lines, v3_inline_advice.py:cash_lines, v3_inline_advice.py:closed_lines
- def chip:31 <- main.py:app_main, main.py:bot_box_chips, v3_inline_advice.py:avg_lines, v3_inline_advice.py:lots_lines
- def usable:35 - The gateway wrapper forces ok=True on any 200 answer, so a failed advisor answer ({'ok':False,'reason':..}) looks fine. <- main.py:app_main, main.py:tk_caps_render, v3_inline_advice.py:avg_lines, v3_inline_advice.py:entry_lines
- def why_not:41 <- v3_inline_advice.py:entry_lines
- def factors_hi:55 - B305: plain Hindi names for the checks (was a raw English list like ['vwap', 'T']). <- v3_inline_advice.py:entry_lines
- def entry_lines:61 - Under the premium/entry box. <- main.py:app_main, main.py:tk_caps_render
- def sl_lines:101 - Under the SL box. <- main.py:app_main, main.py:tk_caps_render
- def tg_lines:141 - Under the target box. <- main.py:app_main, main.py:tk_caps_render
- def avg_lines:175 - Under the average boxes. `rows` = option_ticket.averaging_scenarios output (first row is 'no averaging'). <- main.py:app_main, main.py:tk_caps_render
- def lots_lines:208 - Under the lots box. `sz` = v3_capital.size_for_risk output. <- main.py:app_main, main.py:tk_caps_render, v3_inline_advice.py:facts_lines
- def cash_lines:226 - One line: same idea in the share vs the option. <- main.py:app_main, main.py:tk_caps_render
- def progress:236 - How far the price has walked from entry toward target (0..1+) and toward the stop (0..1+). BUY and SELL. <- v3_inline_advice.py:order_lines, v3_inline_advice.py:status, v3_native.py:download_apk
- def status:247 - ('headline', tone, key). key: no_price|no_stop|stop_near|ok|profit|target_near|act. <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def order_lines:267 - {'head':[...], 'sl':[...], 'tg':[...], 'avg':[...]} for an OPEN order; same fields as the ticket. <- main.py:app_main, main.py:position_live_col
- def closed_lines:311 - Result caption for a CLOSED order, same card. <- main.py:app_main, main.py:server_paper_section
- def facts_lines:324 - Returns {'sl': [...], 'tg': [...], 'lots': [...]}; no suggested levels, no chips. <- main.py:app_main, main.py:tk_caps_render

## src/v3_live_candle_bridge.py (58 lines) Conservative current-session Dhan candle qualification; no extra requests.
uses: v3_equity_session_calendar
- def completed_live_history:6 <- clone_signal_runner.py:evaluate, main.py:app_main, main.py:fetch_market_data_uncached

## src/v3_live_capacity_probe.py (157 lines) Read-only benchmark of actual already cached BOT KING data on the phone.
uses: chart_indicators, dhan_multi_timeframe, dhan_three_minute, scanner_engine, v3_stock_diagnostics
- def benchmark_cached_capacity:17
- def ms:114 <- v3_live_capacity_probe.py:benchmark_cached_capacity

## src/v3_local_analysis_pool.py (134 lines) Local-only CPU worker budget and measured execution; never schedules broker requests.
- def worker_budget:8 <- v3_local_analysis_pool.py:LocalAnalysisPool, v3_local_analysis_pool.py:__init__
- class LocalAnalysisPool:24
- def run:45 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def execute:48 <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:_finalise, brain_memory.py:_w
- def done:80 <- main.py:app_main, main.py:selected_combined, trade_advisor.py:assess, v3_local_analysis_pool.py:LocalAnalysisPool
- def diagnostics:104 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def close:129 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write

## src/v3_local_observer_recovery.py (260 lines) Bounded local recovery for the Super Five observer only.
- class LocalObserverRecovery:16 <- main.py:app_main
- def _valid_context:38 <- v3_local_observer_recovery.py:LocalObserverRecovery, v3_local_observer_recovery.py:advance, v3_local_observer_recovery.py:failed, v3_local_observer_recovery.py:ready
- def _event:41 <- v3_local_observer_recovery.py:LocalObserverRecovery, v3_local_observer_recovery.py:_scope, v3_local_observer_recovery.py:failed, v3_local_observer_recovery.py:request_retry
- def _scope:47 <- v3_local_observer_recovery.py:LocalObserverRecovery, v3_local_observer_recovery.py:failed, v3_local_observer_recovery.py:ready, v3_local_observer_recovery.py:succeeded
- def ready:59 <- main.py:app_main, main.py:super_five_minute_refresh
- def failed:68 <- main.py:app_main, main.py:refresh_dhan_index_quotes, main.py:refresh_watch_batch, main.py:super_five_minute_refresh
- def succeeded:101 <- main.py:app_main, main.py:super_five_minute_refresh
- def advance:124 <- main.py:app_main, main.py:super_five_minute_refresh
- def request_retry:130 <- main.py:app_main, main.py:repair_board, main.py:repair_now
- def board:150 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:repair_board
- def load_audit:163 - Read previous evidence only; never restore cooldown or authorize repair.
- def audit_snapshot:215 - Capture immutable audit data on the observer lane before worker I/O. <- main.py:app_main, main.py:super_five_minute_refresh
- def write_audit:221 - Atomic bounded app-private write; never touch market cache or settings.
- def audit_written:243 <- main.py:app_main, main.py:super_five_minute_refresh
- def report:250 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report

## src/v3_m_forward.py (253 lines) B248 box M: short-horizon forward lean (display + ledger only, never a vote).
- def m_lean:19 - Return {"bullish","bearish","lean","strength"} or None when evidence is thin. <- box_table.py:m_box, clone_replay.py:fut_bias, clone_signal_runner.py:cycle, clone_signal_runner.py:fut_row
- def _last_epoch:65 <- v3_m_forward.py:_past_close
- def _past_close:75 - True when last bar time + horizon is beyond the 15:30 IST close. <- v3_m_forward.py:m_lean
- def min_move:91 - Smallest price move (points) that counts as a real move at this horizon; smaller moves are noise. <- clone_replay.py:replay_day, clone_signal_runner.py:cycle
- def resolve_prediction:109 - Ledger rule: NEUTRAL is not scored; a move smaller than min_move is noise (not scored); <- clone_replay.py:replay_day, clone_signal_runner.py:ledger_step
- def wilson_low:119 - Lower confidence bound (%) of a hit-rate; z=1.28 is ~90% one-sided. None when n is 0. <- clone_signal_runner.py:_gate_row
- def strength_band:130 <- clone_signal_runner.py:ledger_step
- def m_leans:138 - All horizons at once: {"20":lean|None,"30":...,"60":...}. <- clone_replay.py:replay_day, clone_signal_runner.py:cycle, v3_smart_active_doctor.py:_m_lean_for_doctor
- def confidence_label:143 - Plain-language confidence from lean strength (NOT a measured probability). <- v3_m_forward.py:m_context
- def window_of:158 - IST time-window label for an epoch timestamp (general table; the ledger measures it). <- clone_signal_runner.py:ledger_step, v3_m_forward.py:m_context
- def _vwap_and_volume:169 <- v3_m_forward.py:m_context
- def orb_levels:188 - Opening-range high/low (first `minutes` after 9:15 IST) of the bars' own day, and the last close. <- v3_m_forward.py:m_context
- def m_context:216 - Confluence around one lean. Returns {"checks":[...], "agree","total","window","adj_strength","confidence"}. <- clone_replay.py:replay_day, clone_signal_runner.py:cycle, main.py:app_main, main.py:five_engine_chips

## src/v3_market_display_mode.py (46 lines) Evidence-driven two-state data display.
- def normalized_mode:9 - Migrate old phone preferences to automatic source selection. <- main.py:app_main
- def resolve_mode:13 - Select source by evidence only, not weekday, calendar or manual setting. <- main.py:app_main, main.py:scan_market
- def restored_quote_rows:27 - Restore prices as cached observations, never as current-session LIVE. <- main.py:app_main, main.py:provider_changed

## src/v3_max_feature_audit.py (119 lines) Read-only V3 whole-app feature readiness diagnosis.
- def _number:12 <- v3_max_feature_audit.py:audit_features, v3_option_oi_flow.py:oi_change_component, v3_option_oi_flow.py:underlying_quote_live, v3_option_oi_flow.py:window_oi_change
- def audit_features:15 <- main.py:app_main, main.py:run_cached_test, main.py:v3_live_building_panel
- def emit:22 <- v3_max_feature_audit.py:audit_features, v3_onepass_root_cause_audit_20261124.py:main, v3_onepass_root_cause_audit_20261124.py:quote_audit, v3_v1_clone_channel_parity_readonly_20261124.py:main

## src/v3_native.py (107 lines) B345: in-app APK download (progress + size/zip check) and the tiny native helper bridge (install + clean exit).
- def _vt:14 <- ota_boot.py:check_and_stage, ota_boot.py:prepare, v3_native.py:native_ok, v3_native.py:restart_ok
- def native_ok:21 <- main.py:app_main
- def restart_ok:26 <- main.py:app_main, main.py:app_restart, main.py:ota_resume_apply, main.py:prefs_sync_loop
- def storage_dir:31 <- v3_native.py:download_apk
- def check_apk:38 - Raise when the file cannot be a complete APK. <- v3_native.py:download_apk
- def download_apk:51 - -> (path, sha256). Streams to a .part file, checks it, then renames. Raises on any problem. <- main.py:app_main, main.py:update_install, main.py:work
- def bridge_class:86 - The Python half of the native helper (a non-visual control added to page.overlay). <- main.py:app_main
- class BotKingInstaller:91
- def _get_control_name:92
- def install:95 <- clone_dhan_token_install_20261127.py:main, main.py:app_main, main.py:update_install, main.py:work
- def exit_app:98 <- main.py:app_main, main.py:app_restart
- def restart_app:101 - B550: close and reopen the app (a fresh start applies staged OTA code). -> 'ok' or a reason. <- main.py:app_main, main.py:app_restart

## src/v3_news_cue.py (72 lines) Pure headline-cue helpers shared by the phone and the server runner (display context only, never a vote).
uses: re
- def parse_news_rss:33 <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:fetch_news
- def headline_signal:53 - Cautious phrase cues; rumour/uncertainty words skip a headline. Not verified market impact. <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:combine_analysis

## src/v3_oi_filter_votes.py (70 lines) Measured per-filter votes for the four OI filters (J4). No requests.
uses: five_engine
- def _num:22 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, filter18.py:Filter18Lock
- def oi_filter_vote:26 - Return ``(vote, detail)``; vote is -1, 0, 1 or None when not measurable. <- main.py:app_main, main.py:enrich_context_filter_rows

## src/v3_oi_lock_ui.py (105 lines) B295: pure text for the Home OI-lock card (no flet). Display only - nothing here is a vote and nothing in advice reads it.
- def _pct:8 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def slot_label:12 <- v3_oi_lock_ui.py:counts_line
- def pick_names:16 - 'sbin, tcs' -> ['SBIN','TCS'] (only names the lock has); empty -> the 3 indices. <- v3_oi_lock_ui.py:choose
- def choose:27 - Names to list: typed names win; else the preset. 'top N' = the N names whose lock leaned strongest (|bullish-50|). <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def move_since:43 <- main.py:app_main, main.py:build, main.py:oi_lock_card, v3_oi_lock_ui.py:row_text
- def expect_line:50 - Hedged: what the lock leaned, what the market did since, and whether the two agree. Never a promise. <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def row_text:65 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def counts_line:73 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def close_line:80 - The day's result once 15:20+ prices are in: how many locks matched the move to the close. <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def week_line:92 <- main.py:app_main, main.py:build, main.py:f18_card, main.py:oi_lock_card
- def noise_note:102 - B298: caution caption under the slot buttons (display only; expiry day is not auto-detected). <- main.py:app_main, main.py:build, main.py:oi_lock_card

## src/v3_option_oi_flow.py (136 lines) Measured option-chain OI-change positioning component (J2). No requests.
- def _number:27 <- v3_max_feature_audit.py:audit_features, v3_option_oi_flow.py:oi_change_component, v3_option_oi_flow.py:underlying_quote_live, v3_option_oi_flow.py:window_oi_change
- def underlying_quote_live:32 - True only for an uncached Dhan quote with a fresh last-trade timestamp. <- v3_option_oi_flow.py:oi_change_component
- def window_oi_change:45 - Direction share from previous-session OI change over the seven strikes. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_snapshot, main.py:app_main, main.py:five_engine_chips
- def oi_change_component:101 - Return ``(component, reason)``; component is None whenever evidence fails. <- main.py:app_main, main.py:refresh_directional_vote_components

## src/v3_option_position.py (39 lines) Read-only option positioning context; never an authenticated directional vote.
uses: five_engine
- def historical_option_position:6 <- main.py:app_main, main.py:five_engine_chips, main.py:historical_option_summary, v3_four_box_source_readiness.py:four_box_source_readiness
- def option_position_label:33 - One explicit non-voting label for historical option context. <- main.py:app_main, main.py:historical_option_summary, v3_four_box_source_readiness.py:four_box_source_readiness

## src/v3_pin_ui.py (47 lines) B290 mobile + PIN login helpers for the MASTER screen (pure text/validation; no UI, no network).
- def digits:4 <- v3_pin_ui.py:mobile_ok
- def mobile_ok:8 <- v3_pin_ui.py:check_inputs
- def check_inputs:17 - None when fine, else the Hindi reason shown under the login fields. <- main.py:app_main, main.py:pin_create_run, main.py:pin_login_run
- def why:27 <- main.py:app_main, main.py:pin_connect, main.py:pin_create_run

## src/v3_platinum_registry.py (117 lines) Fixed Platinum acceptance scope; evidence is not inferred from a global CI pass.
- def registry_report:85 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel

## src/v3_prefs_sync.py (63 lines) B550 (owner 12 Dec): keep the phone's own settings on the server too, so a clean install refills them after the
- def key_ok:12 <- v3_prefs_sync.py:payload
- def _plain:20 <- v3_prefs_sync.py:payload
- def payload:32 - The part of prefs that may go to the server. <- main.py:app_main, main.py:prefs_sync_loop, v3_prefs_sync.py:restore_updates
- def digest:41 <- dhan_totp_keeper.py:totp_code, main.py:app_main, main.py:prefs_sync_loop, server.py:create_app
- def needs_restore_check:45 <- main.py:app_main, main.py:prefs_sync_loop
- def restore_updates:49 - Settings from the server to put into a fresh install (filtered again). <- main.py:app_main, main.py:prefs_sync_loop
- def status_line:54 <- main.py:app_main, main.py:update_body, server_report.py:build

## src/v3_report_codes.py (179 lines) B595 (owner 16 Dec): the phone's own lines of the one-button coded report.
uses: re
- def _hm:20 <- arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line, server_report.py:_dh_line
- def _day0:24 <- v3_report_codes.py:af_line, v3_report_codes.py:pu_line
- def err_key:28 - '16 Dec 14:19:02 IST dhan_options: FeedError [429]' -> 'dhan_options:FeedError'; '14:19:02 SLOW page.update 2.1s ...' -> 'SLOW page.update'. <- v3_report_codes.py:dr_lines
- def dr_lines:41 - DR|at|n, DR|top|key xN (3), then one DR line per finding. <- main.py:app_main, main.py:copy_full_report
- def pu_line:60 - events: [(ts, path, why)] from clone_v2_gateway.PU_LOG. <- main.py:app_main, main.py:copy_full_report
- def af_line:73 - log: DoctorGuard.log entries {at, action, approved, auto, skip, result, why}. <- main.py:app_main, main.py:copy_full_report
- def ot_line:83 <- main.py:app_main, main.py:copy_full_report
- def sh_codes:97 - 12 shadow word lines -> 2-3 code lines: SH|band groups (mv/vx/adx/tm) and SH|single checks (sec/oi/top3/rest/rs/gap). %/n = right%/samples. <- main.py:app_main, main.py:copy_full_report
- def _mkt:136 <- v3_report_codes.py:ap_note
- def ap_note:141 - B600: one read of a server lane by the phone. Counted only in market hours. age = seconds old of the data held after this read <- main.py:ap_note, main.py:app_main, main.py:server_boxes_poll, main.py:server_desk_poll
- def ap_line:158 - B600: AP|q ok/fail max Ns@hh:mm|b ...|d ... for today, or a plain note when the app was not open in market hours today. <- main.py:app_main, main.py:copy_full_report
- def restore_today:174 - B600: a saved {'_day': ..., ...} dict back only if it is today's, else {}. <- main.py:app_main, main.py:phone_stats_keeper

## src/v3_server_candles.py (64 lines) B279: bulk candle preload from the server (pure, no Flet/network). The server keeps two sessions of 1m candles for every name in one
- def decode:9 - gzip (or plain) JSON bytes -> dict, or None. Bounded so a bad reply can never exhaust memory. <- android_device_auth_226.py:AndroidDeviceAuthBridge, android_device_auth_226.py:register_key, android_device_auth_226.py:sign_login_challenge, botking-clone-web-renew.py:main
- def _bar:26 <- v3_server_candles.py:seed_rows
- def seed_rows:41 - {name: [[ts,o,h,l,c,v],...]} of clean ascending 1m bars. Empty when the file is missing, malformed, or (market open) older than 10 min. <- main.py:_prep, main.py:app_main, main.py:server_candles_preload_poll

## src/v3_server_ctl.py (125 lines) B290 server-control helper: pure text/state maths for the MASTER server buttons (no UI, no network).
- def label:16 <- main.py:app_main, main.py:data_overview, main.py:doctor_fix_run, main.py:run
- def clock_text:20 <- v3_server_ctl.py:waiting_text
- def ist_hm:25 <- v3_server_ctl.py:last_text
- def phase:32 - 'done' | 'queued' | 'running' | 'unknown' for the request we sent (got = result route answer). <- main.py:app_main, main.py:sc_watch
- def waiting_text:43 <- main.py:app_main, main.py:sc_watch
- def hindi_text:74 <- v3_server_ctl.py:done_text
- def done_text:79 <- main.py:app_main, main.py:sc_watch, v3_server_ctl.py:last_text
- def refusal_text:83 - Text for a request the server did not accept; (text, server_is_busy). <- main.py:app_main, main.py:server_action_run
- def last_text:97 - What to show when the Settings page is opened and nothing is running: the last result with its time. <- main.py:app_main, main.py:sc_sync_on_open
- def busy_now:109 - True if the server says a request waits or a job runs. <- main.py:app_main, main.py:sc_sync_on_open, main.py:sc_watch
- def idle_since:114
- def paper_refusal:121 - B295: plain Hindi for a server paper-order refusal; other details pass through unchanged. <- main.py:app_main, main.py:paper_server_open, main.py:ticket_server_open

## src/v3_server_desk.py (181 lines) B278 phone-side helpers for the server desk (pure, no Flet): turn the server's Super Five, order book, report and advice into
- def fresh:11 - A server table is usable only while it is recent. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_px, clone_v2_gateway.py:ws_px_live, v3_server_desk.py:super_five_rows
- def super_five_rows:18 - [(symbol, bias arrow, text, colour, reasons_text)] for the server Super Five; [] when the table is old or empty.
- def order_line:32 - One order -> (text, colour). Colour: green profit, red loss, yellow near the stop-loss / waiting. <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build, main.py:desk_trade_row
- def order_status:54 - B301: open order -> (big profit/loss text, colour, plain status line) saying whether stop and target are set / not yet hit. <- main.py:app_main, main.py:desk_positions_build, main.py:server_paper_section
- def order_tag:79 - B301: 'सौदा 1/2 • एंट्री ₹94.10 • 10:21 बजे • मात्रा 585' so two orders on the same contract can be told apart. <- main.py:app_main, main.py:desk_positions_build
- def report_line:97 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_lines
- def advice_line:102 - (title, reasons text, colour) for one open order. <- main.py:app_main, main.py:desk_advice_body, main.py:desk_positions_build, main.py:position_live_col
- def suggest_lines:114 - Pre-order advice from /paper/suggest -> list of (text, colour).
- def option_entry_lines:125
- def new_alerts:138 - Alerts not shown yet. `seen` is a dict {"close":ts, "advice":ts} that this function advances. Returns [(text, colour)]. <- main.py:app_main, main.py:server_desk_poll
- def dashboard_split:155 - B303: split the order book into the three dashboard captions. <- main.py:app_main, main.py:desk_orders_body, main.py:desk_positions_build
- def pnl_head:174 - (big total text, colour, detail line) for dashboard caption 1. <- main.py:app_main, main.py:day_rows, main.py:desk_orders_body, main.py:desk_positions_build

## src/v3_server_scan.py (41 lines) B295: turn the server Scanner table (17 owner filters on 1m/5m/15m for 54 names) into the phone's per-name scan results.
- def table_ready:11 <- main.py:app_main, main.py:refresh_market, main.py:refresh_shared_analysis, main.py:server_scan_apply
- def rows_for:20 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:server_lean, main.py:server_scan_apply
- def status_text:37 <- main.py:app_main, main.py:server_scan_apply, main.py:update_body

## src/v3_smart_active_doctor.py (388 lines) 
uses: clone_v2_gateway, filter_wiring_audit, five_engine, v3_four_box_source_readiness, v3_m_forward
- def active_report:3 - Compact cache-only observation; never certify unmeasured functionality. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def check:10 <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def valid_monotonic_stamp:32 <- v3_smart_active_doctor.py:active_report
- def read_problem:79 <- v3_smart_active_doctor.py:active_report, v3_smart_active_doctor.py:symbol_problems
- def symbol_problems:82 <- v3_smart_active_doctor.py:active_report
- def area_watch_issues:228 - B247 cache-only area watchers. Returns error_report rows ({point,status,code,reason,next}). <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def add:236 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:main
- def _m_lean_for_doctor:264 - B248: M forward lean (HIST, display only, not a vote) for the Doctor report. <- v3_smart_active_doctor.py:ml5_engine_observation
- def ml5_engine_observation:278 - Cache-only exact identity audit. No new signal or authorization. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def final_vote_frame_observation:327 - Selected-frame policy observation only; never certify screen parity. <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- class QuoteContractObservation:341 - Bounded two-lane runtime observation; no I/O, raw errors or LIVE proof. <- main.py:app_main
- def failed:346 <- main.py:app_main, main.py:refresh_dhan_index_quotes, main.py:refresh_watch_batch, main.py:super_five_minute_refresh
- def recovered:360 <- main.py:app_main, main.py:refresh_dhan_index_quotes, main.py:refresh_watch_batch
- def active:366 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def quote_timestamp_observation:371 - Read-only cached timestamp evidence; not independent exchange proof. <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel

## src/v3_stock_diagnostics.py (99 lines) Safe per-stock V3 diagnostic classification and recovery registry.
- def _candle_fault:12 <- v3_stock_diagnostics.py:classify_stock
- def classify_stock:34 - Diagnose required 1m/3m; report optional 5/10/15/30 separately. <- v3_live_capacity_probe.py:benchmark_cached_capacity
- class DiagnosticRegistry:65 - Active + bounded resolved events, isolated by provider generation. <- main.py:app_main
- def reconcile:72 <- main.py:app_main, main.py:run_cached_test, main.py:v3_live_building_panel
- def summary:96 <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report

## src/v3_tree_patch.py (77 lines) B615 (owner 18 Dec): repaint a card in place instead of throwing it away.
- def _is_ctl:14 <- v3_tree_patch.py:_apply, v3_tree_patch.py:_same_shape
- def _same_shape:18 <- v3_tree_patch.py:patch
- def _apply:40 <- v3_tree_patch.py:patch
- def patch:68 - Returns (done, changed_count). done=False -> shape differs, replace the card instead. <- main.py:app_main, main.py:desk_hosts_refresh

## src/v3_verified_alerts.py (68 lines) Foreground, cache-only alerts; no native delivery or trade authority.
uses: five_engine
- class VerifiedAlertGate:6 <- main.py:app_main
- def candidate:18 <- main.py:app_main, main.py:verified_foreground_alert_poll
- def acknowledge:46 <- main.py:app_main, main.py:verified_foreground_alert_poll
- def report:62 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report

## src/v3_vote_conflict_doctor.py (66 lines) Pure voting-disagreement Doctor: distinguish valid minority votes from bugs.
uses: five_engine
- def conflict_doctor:9 <- v3_vote_trace_doctor.py:audit_vote_trace

## src/v3_vote_trace_doctor.py (156 lines) Read-only three-stage filter→independent-engine→combined-vote trace.
uses: filter_wiring_audit, five_engine, scanner_engine, v3_vote_conflict_doctor
- def audit_vote_trace:12 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel

## src/watchlist_policy.py (41 lines) Five-watchlist ownership and 70-equity capacity, without broker calls.
- def normalize_watchlists:10 <- main.py:app_main
- def missing_defaults:36 - B524 (owner 11 Dec): default names that are in NO list right now (removed by mistake), limited by the global capacity. <- main.py:app_main, main.py:restore_default_watch, main.py:watchlist

## ops/botking-clone-web-renew.py (418 lines) 
- class NoRedirect:30 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:31 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def report:42 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report
- def secure_read:51 <- botking-clone-web-renew.py:main
- def sync_directory:69 <- botking-clone-web-renew.py:atomic_write, botking-clone-web-renew.py:main
- def atomic_write:76 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state, clone_dhan_token_install_20261127.py:install, clone_replay.py:main
- def fingerprint:101 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state
- def fetch_raw:106 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:request
- def request:131 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, market_feed.py:AngelFeed
- def looks_like_token:139 <- botking-clone-web-renew.py:extract_token
- def extract_token:147 - Find the replacement token in a RenewToken response. <- botking-clone-web-renew.py:main
- def verify:175 <- botking-clone-web-renew.py:main, clone_dhan_token_install_20261127.py:install, device_proof_226.py:verify_android_p256_signature, device_proof_226.py:verify_device_signature
- def save_state:198 <- botking-clone-web-renew.py:main
- def main:209 <- clone_signal_runner.py:_run_marked

## ops/clone_dhan_token_install_20261127.py (208 lines) BOT KING Clone: install a freshly generated Dhan Web token (operator tool).
uses: re
- class NoRedirect:31 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:32 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def read_client_id:36 <- clone_dhan_token_install_20261127.py:main
- def profile:45
- def verify:64 <- botking-clone-web-renew.py:main, clone_dhan_token_install_20261127.py:install, device_proof_226.py:verify_android_p256_signature, device_proof_226.py:verify_device_signature
- def atomic_write:75 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state, clone_dhan_token_install_20261127.py:install, clone_replay.py:main
- def token_from_recovery:100 - Return the replacement token saved by the renewal engine (never printed). <- clone_dhan_token_install_20261127.py:main
- def install:129 <- clone_dhan_token_install_20261127.py:main, main.py:app_main, main.py:update_install, main.py:work
- def main:178 <- clone_signal_runner.py:_run_marked

## ops/clone_gateway_timestamp_probe_20261127.py (42 lines) READ-ONLY: does the LOCAL Clone gateway return exchange_trade_timestamp?
- def main:16 <- clone_signal_runner.py:_run_marked

## ops/clone_quote_timestamp_probe_20261127.py (64 lines) READ-ONLY probe: what does Dhan /marketfeed/quote return for last_trade_time?
uses: re
- class NoRedirect:19 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:20 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def client_id:24 <- clone_quote_timestamp_probe_20261127.py:main
- def main:31 <- clone_signal_runner.py:_run_marked

## ops/make_code_map.py (105 lines) B470: build a map of the BOT KING code (every module, function, class, what it says it does, what it calls, who calls it).
- def first_line:13 <- make_code_map.py:scan
- def calls_of:19 <- make_code_map.py:scan
- def scan:31 <- make_code_map.py:main
- def callers:58 <- make_code_map.py:markdown
- def markdown:72 <- make_code_map.py:main
- def main:90 <- clone_signal_runner.py:_run_marked

## ops/oci_arm_retry.py (134 lines) B464: keeps asking Oracle for a free Ampere A1 machine until one is created (the free pool is often full: "Out of capacity").
- def market_pause_left:20 - B565 (owner 14 Dec): seconds left in the market-hours pause (Mon-Fri 09:10-15:30 IST), else 0. <- oci_arm_retry.py:main
- def log:48 <- main.py:app_main, main.py:model, main.py:scan_market, oci_arm_retry.py:main
- def main:59 <- clone_signal_runner.py:_run_marked

## ops/v3_clone_dhan_data_plan_proof_20261124.py (128 lines) Clone Dhan profile entitlement check: one read-only request, no credential output.
uses: dhan_feed
- def show:18 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def service_settings:21 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:38 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:62 <- clone_signal_runner.py:_run_marked

## ops/v3_clone_index_ohlc_fallback_evidence_20261124.py (117 lines) Clone index OHLC fallback evidence. Explicit one Dhan read-only request; never output secrets.
uses: dhan_feed
- def show:16 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def service_settings:19 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:36 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:55 <- clone_signal_runner.py:_run_marked

## ops/v3_clone_index_provider_shape_one_shot_20261124.py (108 lines) Clone index provider-shape audit. Explicit one Dhan read-only request; never output secrets.
uses: dhan_feed
- def show:13 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def service_settings:16 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:33 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:52 <- clone_signal_runner.py:_run_marked

## ops/v3_clone_ltp_envelope_classifier_20261124.py (155 lines) Clone Dhan quote response structure audit: one read-only request, no sensitive data output.
uses: dhan_feed
- def show:18 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def service_settings:21 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:38 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:62 <- clone_signal_runner.py:_run_marked

## ops/v3_clone_mixed_quote_evidence_20261124.py (127 lines) Clone mixed equity+index LTP proof: one read-only Dhan request, no credential output.
uses: dhan_feed
- def show:18 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def service_settings:21 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:38 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:62 <- clone_signal_runner.py:_run_marked

## ops/v3_onepass_root_cause_audit_20261124.py (164 lines) BOT KING V3 single-pass root-cause audit. Read-only, ONE Dhan quote request.
uses: dhan_feed, re
- def emit:23 <- v3_max_feature_audit.py:audit_features, v3_onepass_root_cause_audit_20261124.py:main, v3_onepass_root_cause_audit_20261124.py:quote_audit, v3_v1_clone_channel_parity_readonly_20261124.py:main
- def command:25 <- v3_onepass_root_cause_audit_20261124.py:health, v3_onepass_root_cause_audit_20261124.py:main, v3_onepass_root_cause_audit_20261124.py:proc_env
- def health:32 <- v3_onepass_root_cause_audit_20261124.py:main
- def blob:36 <- v3_onepass_root_cause_audit_20261124.py:main
- def proc_env:39 <- v3_onepass_root_cause_audit_20261124.py:quote_audit
- def quote_audit:51 <- v3_onepass_root_cause_audit_20261124.py:main
- def main:114 <- clone_signal_runner.py:_run_marked

## ops/v3_phone_index_acceptance_20261122.py (50 lines) Classify an existing V3 phone Doctor JSON report without any network requests.
- def assess:15 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:create_app, sim_bot.py:World
- def main:38 <- clone_signal_runner.py:_run_marked

## ops/v3_v1_clone_channel_parity_readonly_20261124.py (80 lines) Read-only V1 vs Clone channel comparison. No HTTP broker calls or credential output.
- def emit:9 <- v3_max_feature_audit.py:audit_features, v3_onepass_root_cause_audit_20261124.py:main, v3_onepass_root_cause_audit_20261124.py:quote_audit, v3_v1_clone_channel_parity_readonly_20261124.py:main
- def run:10 <- clone_signal_runner.py:move_study_loop, main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:prewarm_equity_historical_indicator
- def unit:15 <- v3_v1_clone_channel_parity_readonly_20261124.py:main
- def token:18 <- v3_v1_clone_channel_parity_readonly_20261124.py:main
- def safe_stamp:28 <- v3_v1_clone_channel_parity_readonly_20261124.py:main
- def main:31 <- clone_signal_runner.py:_run_marked

## ops/v3_v1_clone_renewal_decision_readonly_20261124.py (77 lines) V1/Clone overnight auth-channel cause classifier. No network, token content, or writes.
uses: re
- def output:12 <- v3_v1_clone_renewal_decision_readonly_20261124.py:log_classification, v3_v1_clone_renewal_decision_readonly_20261124.py:main, v3_v1_clone_renewal_decision_readonly_20261124.py:read_expiry, v3_v1_clone_renewal_decision_readonly_20261124.py:unit_info
- def cmd:13 <- v3_v1_clone_renewal_decision_readonly_20261124.py:log_classification, v3_v1_clone_renewal_decision_readonly_20261124.py:main, v3_v1_clone_renewal_decision_readonly_20261124.py:unit_info
- def unit_info:19 <- v3_v1_clone_renewal_decision_readonly_20261124.py:main
- def read_expiry:30 <- v3_v1_clone_renewal_decision_readonly_20261124.py:main
- def log_classification:53 <- v3_v1_clone_renewal_decision_readonly_20261124.py:main
- def main:64 <- clone_signal_runner.py:_run_marked

## ops/v3_v1_profile_token_truth_20261124.py (75 lines) V1 token profile truth test: ONE read-only Dhan GET. No credential output or changes.
- def show:14 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- class NoRedirect:15 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:16 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def main:18 <- clone_signal_runner.py:_run_marked

# BOT KING code map (auto-generated; one line per function: name:line - what it says - who calls it)

## backend/__init__.py (1 lines) 

## backend/app_prefs.py (97 lines) B550 (owner 12 Dec): the phone's own settings (language, paper capital/risk, watchlist edits, switches) kept on the
- def _ok_key:16 <- app_prefs.py:_value, app_prefs.py:clean
- def _scalar:24 <- app_prefs.py:_value
- def _value:32 <- app_prefs.py:clean
- def clean:57 <- app_prefs.py:read, app_prefs.py:save, app_status.py:record, arm_watch.py:status
- def load:72 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def save:81 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def read:93 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request

## backend/app_status.py (68 lines) B300 app status board (server only; display only): each phone app posts a tiny 'हालत की पर्ची' every few minutes
- def _clip:15 <- app_status.py:clean
- def clean:19 <- app_prefs.py:read, app_prefs.py:save, app_status.py:record, arm_watch.py:status
- def record:27 <- clone_signal_runner.py:chain_turn, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def load:46 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def summary_lines:55 <- server_report.py:build

## backend/arm_watch.py (221 lines) B552 (owner 13 Dec): one short line on whether Oracle has given the free Ampere A1 (ARM) machine yet.
uses: v3_equity_session_calendar
- def nse_day_off:18 <- arm_watch.py:_active_from, arm_watch.py:market_paused, auto_bot.py:AutoBot, auto_bot.py:fast_manage
- def _home:29 <- arm_watch.py:cached, arm_watch.py:status
- def _read_json:34 <- arm_watch.py:caption, arm_watch.py:counts, arm_watch.py:status, arm_watch.py:today_count
- def _hm:43 <- arm_watch.py:caption, arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line
- def _journal_last:50 - Newest matching line of the retry script from the system or user journal (empty when unreadable).
- def clean:65 - Never pass on an Oracle id (ocid1....) - keep the readable part only. <- app_prefs.py:read, app_prefs.py:save, app_status.py:record, arm_watch.py:status
- def kind_of:73 - What the latest answer was: the script's own word (B671), or read from an older script's text. <- arm_watch.py:caption, arm_watch.py:status
- def counts:90 - Tries of the last `hours` by answer from ~/arm-stats.json, or {} when the script has not written it yet. <- arm_watch.py:status
- def counts_text:107 <- arm_watch.py:status
- def today_count:113 - B680: tries since IST midnight - the script's own day count, else the hour rows that began today (a script from before B680). <- arm_watch.py:caption
- def caption:133 - B680 (owner 24 Dec "दिख नहीं रहा, ट्राई कर रहा है कि नहीं"): one short line that is always on Home. Made / stopped / fault keep their own words. <- arm_watch.py:cached
- def _active_from:154 - Start of the present stretch in which tries are expected: today 15:30 after a market day's pause, else long ago. <- arm_watch.py:status
- def status:162 - {"got", "line", "state", "home"} - line = report caption; home = the Home line, only for: machine made, asking stopped, or a fault. <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def market_paused:202 - B591: same window as ops/oci_arm_retry.market_pause_left (B565): Mon-Fri 09:10-15:30 IST, unless BOTKING_ARM_MARKET_PAUSE=0. <- arm_watch.py:status
- def cached:210 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:digest_write, clone_v2_gateway.py:paper_state, server_report.py:build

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

## backend/auto_bot.py (5301 lines) B318 paper AUTO-BOT (server side, PAPER ONLY).
uses: deep_record, filter_lab, market_flow, trade_advisor, v3_equity_session_calendar, wv_engine
- def stock_ok:27 <- auto_bot.py:AutoBot, auto_bot.py:_active_rules, auto_bot.py:_pick_names, auto_bot.py:_pool_step
- def nse_day_off:37 <- arm_watch.py:_active_from, arm_watch.py:market_paused, auto_bot.py:AutoBot, auto_bot.py:fast_manage
- def _session_rows:103 <- auto_bot.py:trend_gate, auto_bot.py:trend_ready
- def trend_ready:111 - B588: True when there are enough of today's own 1-minute bars for the 30-minute trend check. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def trend_gate:119 - B457 (owner 08 Dec): never trade against a clean trend. Pure. bars = 1-minute [ts, o, h, l, c, v]. Returns a Hindi reason string when blocked, else None. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def day_regime:139 - Pure. bars = 1-minute [ts, o, h, l, c, v]. Level 0 normal / 1 caution (no averaging, half lots, open profits locked to cost) / 2 safe zone (no new trades). <- auto_bot.py:AutoBot, auto_bot.py:_regime
- def benched:244 <- auto_bot.py:AutoBot, auto_bot.py:_night_step, auto_bot.py:_one, auto_bot.py:_pool_step
- def keep_rows:278 - B676 (owner 24 Dec "रिपोर्ट रहे, पीछे से हटे नहीं"): rows cut from a capped list go first to an append-only month file beside it <- auto_bot.py:AutoBot, auto_bot.py:_jopen
- def _hhmm:327 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:clean_rule
- def clean_rule:343 - Validate one owner rule; raises ValueError with a Hindi reason. <- auto_bot.py:AutoBot, auto_bot.py:set_config
- def box_confidence:367 - (direction +1/-1/0, average % of the leading side, boxes counted) from one box-table row. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def weighted_vote:389 - B539: (direction, weighted % of the leading side) from the boxes in `weights` only; (0, 0.0) when a box is missing. <- auto_bot.py:AutoBot, auto_bot.py:_shadow_vote, clone_v2_gateway.py:add_vote_fields, clone_v2_gateway.py:create_app
- def sector_moves:422 - {sector: {name: today's move % since the open}} from the 1m bars of each member. <- auto_bot.py:AutoBot, auto_bot.py:_tape_row, auto_bot.py:_wv_sx
- def move_ctx:440 - B585 (owner 15 Dec): where the trade stands in the market at entry (records only). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _mc_code:468 - B585: short code for the T line: d day (T trend / R range), z place in the day's range (ऊ top fifth / नी bottom fifth / बी middle), r ran/usual 15-min move. <- auto_bot.py:compact_lines
- def _mc_ran:477 - B585 idea B: the move had already run - the last 15 minutes went at least the name's usual 15-minute move in the trade's direction. <- auto_bot.py:compact_lines, auto_bot.py:tb_stats
- def shadow_extra:482 - B509 (owner 10 Dec): extra measurements that are only RECORDED on the tape (never vote): ADX (5m), strength vs NIFTY since the open, gap vs yesterday's close. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_tape_row
- def strongest_box:531 - B647: (box, +1 CE / -1 PE, %) of the single voting box with the highest leading-side %; None when no box leans. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def box_leans:543 - B508: the lean of every box (+1 bullish / -1 bearish / 0 equal) - stored on the tape so each box's own 15-minute hit rate can be measured (N is measured too alt <- auto_bot.py:AutoBot, auto_bot.py:_jopen, auto_bot.py:_one
- def bot_votes:557 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pool_rank, auto_bot.py:_scout_step
- def filter_confidence:561 - (direction, % of directional votes on the leading side, votes counted) from the 5m frame, counting only the <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def lot_tier:578 - B346 (owner 03 Dec): lots follow how strong the market is. Strong = 3, good = 2, otherwise 1 (shares at most 2). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def vix_rule:589 - (skip_reason or None, lots_factor, note). VIX is a risk control, never a direction vote. No data = no restriction. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def realistic_levels:603 - Clamp stop/target to realistic limits; returns (stop, target, [reasons]). <- auto_bot.py:context_levels
- def context_levels:623 - (stop, target, lots_factor, label, notes). strength = average of box and filter %, agree = the advisor's own agreement %. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def premium_strength:644 - B384 (owner 03 Dec 16:16): how strong is THIS contract itself - read from the option-chain window (volume, open-interest change, IV, time decay). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def trade_cost_pct:679 - B383: estimated round-trip cost of one option trade as % of the premium (same rates as the paper engine's estimate). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def make_pricer:688 - B383: premium of this contract after the underlying moves by a signed % and `minutes` pass (Black-Scholes at the plan's own IV). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def f:703 <- auto_bot.py:study_levels, delta_demo_page.py:DemoPanel, delta_demo_page.py:total_line, oi_backtest.py:render
- def study_levels:711 - B382/B383: stop, target and two averaging levels from the move study (slot stats are in % of the underlying, 60-minute horizon). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _n_day:769 <- auto_bot.py:move_hist_update, auto_bot.py:night_eval, auto_bot.py:night_scores
- def _n_rank:773 - value -> 0..1 rank (ties share the mean rank). <- auto_bot.py:night_scores
- def _n_move15:790 - mean absolute 15-minute close change in percent from 1-minute bars (only pairs 15 minutes apart inside a session). <- auto_bot.py:night_scores
- def _n_trades_by_name:803 <- auto_bot.py:night_scores
- def night_scores:819 <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def move_digest:857 - one day's behaviour of one name from its 1-minute bars [t,o,h,l,c,...]: range / up / down / return in %, mean 1- and 5-minute move, <- auto_bot.py:move_hist_update
- def move_hist_update:899 - adds only the days not yet stored (minute bars first, the daily bar as a thinner fallback); keeps the last MH_KEEP days per name. <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def move_profile:933 - average behaviour over the last last_n stored days (2 / 7 / 8 ...) with the day count so thin data is visible. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:activity_lines, auto_bot.py:move_lines
- def avg:940 <- auto_bot.py:move_profile
- def move_lines:946 <- server_report.py:build
- def _n_open:958 - 09:15 IST of that bar's day. <- auto_bot.py:night_eval
- def night_eval:964 - How did the previous A list do on the day after it was made? (range of that day and the bot's own P&L that day) <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def night_lines:1012 - Report lines for the night ranking kept in the pool engine's own state (state["night"]). <- server_report.py:build
- def fmt:1018 <- auto_bot.py:night_lines, main.py:app_main, main.py:chart_analysis_panel
- def activity_lines:1036 - B526 (owner 11 Dec): ALL names in one table, slowest first, so sluggish names can be swapped for livelier ones. <- server_report.py:build
- class AutoBot:1064 <- clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def __init__:1065 - deps: signals(name)->(box_row, scan_row), spot(name)->float|None, strikes(name)->(expiry_iso, [strikes]) | None, <- clone_v2_gateway.py:QuotePriceBatch, clone_v2_gateway.py:__init__, dhan_feed.py:DhanCooldownError, dhan_feed.py:DhanLocalPacingError
- def _scout_path:1090 <- auto_bot.py:AutoBot, auto_bot.py:_scout_load, auto_bot.py:_scout_save
- def _archive_day:1093 - B379: a dated copy (one file per IST day) of everything recorded today - tape / scout - rewritten every 10 minutes and after the close, <- auto_bot.py:AutoBot, auto_bot.py:_scout_save, auto_bot.py:_tape_save
- def _scout_load:1119 <- auto_bot.py:AutoBot, auto_bot.py:__init__
- def _scout_save:1131 <- auto_bot.py:AutoBot, auto_bot.py:_scout_step
- def _scout_step:1145 - Rank every optionable name by the same dual-confidence + 4-category gate the bot uses; record the top candidates and, <- auto_bot.py:AutoBot, auto_bot.py:step
- def _name_today_bad:1176 - B475: (bad, resolved, right). Today's scout rows (lean checked 15 minutes later) for this name and direction; bad = at least 5 resolved and under 40% right. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _scout_resolve:1200 <- auto_bot.py:AutoBot, auto_bot.py:_scout_step
- def _tape_path:1223 <- auto_bot.py:AutoBot, auto_bot.py:_tape_load, auto_bot.py:_tape_save, auto_bot.py:_wv_weights
- def _tape_load:1226 <- auto_bot.py:AutoBot, auto_bot.py:__init__
- def _tape_save:1238 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _code:1253 <- auto_bot.py:AutoBot, auto_bot.py:_post_fresh, auto_bot.py:_tape_row
- def _post_fresh:1266 - B587 33f (owner 15 Dec): when a name got past the fresh-data gate, remember which gate decided next, so a later <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _tape_row:1273 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _blocked_prem:1313 - B680 (data-gaps item 4): a signal with a direction that a rule stopped - the ATM option of that side from the chain window already <- auto_bot.py:AutoBot, auto_bot.py:_tape_row
- def _bp_resolve:1336 - B680: fills the 15 / 30 minute prices of the stopped signals, writes each finished one to the deep record once. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _tape_resolve:1361 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _watch_moves:1384 - A fast move (>= MOVE_PCT in 3 minutes) is recorded with what the bot knew and did at that moment. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _open_mine:1399 <- auto_bot.py:AutoBot, auto_bot.py:board, auto_bot.py:picks_payload, auto_bot.py:step
- def _pool_cfg:1406 <- auto_bot.py:AutoBot, auto_bot.py:_active_rules, auto_bot.py:_max_open, auto_bot.py:_pick_names
- def _pool_rank:1411 - (score, direction, spot) for one name or None. score = qualified confidence + consistency over the last ~30 min + day move. <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _night_step:1435 - B485: the pool engine's night mode. After the close (and before the next open) the SAME engine ranks all 54 names on the settled data <- auto_bot.py:AutoBot, auto_bot.py:step
- def pool_batches:1469 - B442: the shares outside the shortlist, alphabetical, cut into n nearly equal batches (43 -> 11/11/11/10). <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _pool_step:1477 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _pool_resolve:1592 <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _pool_review:1603 <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def pool_lines:1616
- def board:1620 - B327: the live pool board for the phone (3 fixed indices + the chosen shares): price, lean, open-trade marker, next change time. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:repair_board
- def _active_rules:1714 - Owner rules + (B322) inheritance: one saved rule drives every pool name; best-ranked first. <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _max_open:1731 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:take_pick
- def _load:1737 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:1754 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
- def _log:1765 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def get_config:1770 <- clone_v2_gateway.py:auto_config_get, clone_v2_gateway.py:create_app
- def set_config:1778 <- clone_v2_gateway.py:auto_config_set, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def status:1796 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def taken_ids:1810 - B644: ids of the bot's trades for the phone's book/cards (marks bot vs hand); the last list while step() holds the lock. <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines, clone_v2_gateway.py:paper_book
- def _jfind:1823 <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick, auto_bot.py:_jev, auto_bot.py:_one
- def _jev:1829 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _dview:1835 - B608 (owner 17 Dec, shadow only): the D (delta) box of the name's future, or None. Never votes. <- auto_bot.py:AutoBot, auto_bot.py:_bx_with_d, auto_bot.py:_du_tick
- def _wv_weights:1847 - Each input's CE/PE weight from the last WV_DAYS dated tape archives (computed once per IST day). <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def _wv_sx:1857 - sm (sector peers' mean move) and dm (own move since the open) for the live vote. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def _wv_gate:1882 - The new decision. Returns the trade direction (+1/-1) or None (st["why"] set). Also records which old filters <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _bx_with_d:1928 - B608: the box leans plus D (measured only - box_confidence never reads this dict). <- auto_bot.py:AutoBot, auto_bot.py:_jopen, auto_bot.py:_one
- def _du_tick:1936 - B608 U-turn watch (shadow only): while a trade is open, the first time its future makes a new high (CE) / new low (PE) <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _jopen:1953 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:take_pick
- def _jtick:1977 - Every cycle: sample the price of each open journal trade (peak / trough / path) and note booked-half / stop moves; <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _duel_day:2065 - Today's page of the comparison: {"o": {trade id: net after costs or None while open}, "r": the same for the other side, "b": trades only the <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick, auto_bot.py:_one
- def _day_stop:2089 - B683: today's four record lines from today's own trades (du["o"]) - record only, the bot itself trades on all day. They count from DAY_LINES_FROM. <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick
- def running:2101 <- auto_bot.py:AutoBot, auto_bot.py:_day_stop
- def _duel_tick:2119 - Fills in the results and publishes the two lines for the phone (read without the bot's lock). <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:fast_manage
- def _keep_record:2193 - B667: the twin list holds 400 and a busy day fills it by noon, so each finished record of ours goes to a file of its own at once (duel-days.jsonl, nightly <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick
- def _dir_record:2205 - B667 (owner 23 Dec 13:28 "नियम रोक लगा के हम लोग बैठे रहें और मार्केट निकल जाएगा"): a trade the two-in-one-direction rule stopped is written down as if it had b <- auto_bot.py:AutoBot, auto_bot.py:_one
- def duel:2231 - The comparison for the phone, without waiting for the bot's lock; before today's first trade the day counts are zero and the totals stay.
- def _deep_quote:2242 - B551: OI / IV / bid / ask of a journal trade's own contract from the stored chain window (None when not stored). <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _twin_add:2248 <- auto_bot.py:AutoBot, auto_bot.py:_dir_record, auto_bot.py:_ms_twin, auto_bot.py:_one
- def _odr_tick:2268 - B654 (owner 22 Dec "रोज़ कितने का मूवमेंट रहता है"): for every traded name, the ATM CE and PE contract fixed at the first look of the day (from 09:15) <- auto_bot.py:AutoBot, auto_bot.py:step
- def _odr_put:2307 <- auto_bot.py:AutoBot, auto_bot.py:_odr_tick
- def _ms_add:2318 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:take_pick
- def _ms_twin:2326 - B651: the MISSED twin of a signal order - the same contract bought at the signal moment (first live tick), same +-SIMPLE_PCT levels and costs. <- auto_bot.py:AutoBot, auto_bot.py:_ms_add
- def _ms_drop:2340 <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _shadow_instant:2344 - B519 (owner 11 Dec): the moment the boxes / filters / categories / confidence all agree (BEFORE the 3-minute stability wait and the confirmation cycles) open tw <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _shadow_vote:2372 - B539 (owner 12 Dec): own paper track (kind WV) - the weighted box vote F 0.8 / C 0.4 / T 0.2 at >= SHADOW_MIN opens a STRAIGHT shadow at once. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _shadow_trend:2405 - B522 (owner 11 Dec): TREND-DAY track. When NIFTY is >= TREND_PCT away from the open and this name's signal points the SAME way, open a STRAIGHT paper shadow <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _shadow_pullback:2439 - B558 (owner 14 Dec, "ok"): PULLBACK-THEN-ENTRY track (kind PB). Money comes after a small correction, not on the chase. When a signal exists we note the underly <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _grid_step:2494 - B527 (owner 11 Dec): every paper track is also graded under many stop/target pairs at once (stop 3/4/5%% x target 3/4/5/6%%, plain first-touch on the premium, <- auto_bot.py:AutoBot, auto_bot.py:_twin_tick
- def _fresh_bid:2516 - B673: (buyer's price, last traded price) of a record's contract from a quote not older than FIVE_FRESH_S, or (None, None). <- auto_bot.py:AutoBot, auto_bot.py:_five_out, auto_bot.py:_twin_tick
- def _five_out:2529 - B673: (price, "bid" | "ltp", last traded price) the X5 record is sold at once its 5 minutes are over, or None while there is no fresh price - the next <- auto_bot.py:AutoBot, auto_bot.py:_twin_tick
- def _twin_tick:2539 - B519: advance every open paper shadow (stop / target at +-SIMPLE_PCT, 3-minute early cut, 15:15 square-off, flat Rs25 per order). <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:fast_manage
- def _post2_update:2634 - B518: sample the premium of an exited option (high / low / value at 60 minutes). Never touches an order. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _post_exit_update:2656 - B477: fill o15 / o30 / o60 = underlying move in OUR direction (CE up, PE down) since a losing exit, in %. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _pct:2672 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def _verdict:2675 - B384: one plain reason WHY the trade ended as it did, from its own path (direction / giving back / no move / never filled). <- auto_bot.py:AutoBot, auto_bot.py:_jlines
- def _jlines:2698 - Plain Hindi lines: what happened and why the bot did / did not book or exit. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def journal_lines:2742 <- sim_bot.py:summarize
- def _wait_orders:2749 - B365: pullback orders - when one fills, the hold clock restarts from the FILL; one that has not filled in WAIT_PENDING_S is cancelled. <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _publish_priority:2781 - B406: tell the data runner which names matter (open / waiting trades first, then the chosen shortlist) so their futures and chains are refreshed first. <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _wait_flow:2801 - B402 (owner 4 Dec): 'waiting for 125 -> 100, it went to 200'. When the money is strongly on our side (score 3) the waiting order is taken at the market <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _wait_ladder:2828 - B383 (owner 03 Dec 16:09): a waiting order does not sit at one price. It records the lowest premium seen; after 5 minutes it moves up to that level <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _regime:2853 - B394: today's NIFTY move level (0 normal / 1 caution / 2 safe zone), recomputed at most every 20 s; level changes are logged. <- auto_bot.py:AutoBot, auto_bot.py:_manage, auto_bot.py:_one, auto_bot.py:_shadow_pullback
- def _regime_guard:2873 - B394: on a wild day (level >= 1) an open trade gets no more lots (unfilled averaging levels dropped) and a profit is locked: stop to cost. <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _entry_gate:2889 - B484: None = ok, else the plain reason the entry is skipped (it stays in the tape/scout as data). <- auto_bot.py:AutoBot, auto_bot.py:_dir_record, auto_bot.py:_one
- def _fstat:2906 - B408: today's money-guard counters for the report (distinct names for the blocks, plain counts for the rest); reset with the day. <- auto_bot.py:AutoBot, auto_bot.py:_fav_fresh, auto_bot.py:_flow_step, auto_bot.py:_morning_exit
- def guard_lines:2918 - B408: report lines - every open / waiting bot trade with its money state, and today's guard counters. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines
- def _flow:2954 - B402 (owner 4 Dec): where is the money going? Futures price+OI are the master, the option window (who buys / who writes) is the map. <- auto_bot.py:AutoBot, auto_bot.py:_dir_record, auto_bot.py:_manage, auto_bot.py:_morning_exit
- def _fav_fresh:2966 - B585 (owner 15 Dec, BAJAJ-AUTO 3 stops): 'money with us' (FAVOUR) counts for an ENTRY only when the futures reading behind it is at most <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _flow_step:2978 - True when the bot closed the trade. Money against the trade: the first sight stops averaging, the same picture on a second recorder row <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _manage:3018 - After entry: half booked -> stop to cost + trail; no movement in 25 minutes -> close (time decay). <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _advice_step:3135 - True when the bot closed the trade. EXIT advice must persist ADVICE_EXIT_S (and the trade be >= 2 minutes old); RAISE_STOP only ever raises the stop. <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _close_with:3174 - B332: the bot's own exits carry their reason (the order book used to show them all as 'MANUAL'); older 2-argument close hooks still work. <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _morning_exit:3181 - B320: morning-window trades are closed at the window's exit time, win or lose (they were taken for the first 10-15 minutes only). <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def fresh_recheck:3206 - B570: names held by "ताज़ा डेटा मँगाया" are looked at again FRESH_RECHECK_S after the ask (called every 1-3 s by the gateway), so an entry <- clone_v2_gateway.py:auto_fast_loop, clone_v2_gateway.py:create_app
- def fast_manage:3262 - B391 (owner 4 Dec): while a bot trade is open its management (advice exit, trail, add/average follow-up, waiting-order ladder, stops to cost) must not wait for  <- clone_v2_gateway.py:auto_fast_loop, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:run_day
- def _eod_when_off:3296 - B679: switching the bot off stops NEW trades only. A trade it had already opened still ends at 15:15 by the same rules as with the <- auto_bot.py:AutoBot, auto_bot.py:step
- def _eod_exit:3310 - B388: with carry-forward OFF the bot's own trades never stay overnight - from 15:15 every open one is closed at the last price, <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:fast_manage, auto_bot.py:step
- def _direction_stable:3342 - B320: record each direction flip; entry only when the direction has held >= need_s and flipped <= MAX_FLIPS_15M times in 15 min. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _ready_check:3356 - B346: once per day at 09:16 (or the first cycle after) log whether the three indices have boxes and 5m votes, so a data gap is visible at once. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _pick_names:3373 <- auto_bot.py:AutoBot, auto_bot.py:picks_refresh
- def _pick_row:3379 <- auto_bot.py:AutoBot, auto_bot.py:picks_refresh
- def picks_refresh:3452 - Recompute the board at most once a minute, market hours only. Never trades. Called from the bot loop after step(). <- clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def picks_payload:3473 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards
- def take_pick:3487 - One tap on the board: the bot opens this row's trade with ITS sizing / stop / target and then manages and exits it like its own trades (paper only). <- clone_v2_gateway.py:auto_take, clone_v2_gateway.py:create_app
- def step:3580 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def loss_streak:3692 - B320 (owner 02 Dec): consecutive CLOSED losing trades today, newest first (a win or a still-open trade ends the count). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _one:3711 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step, server_report.py:_up_line
- def _alt_on_now:4361 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _stale_hold:4365 - B569 (owner 14 Dec): remember an entry held by old/missing data (for the Home data-age line).
- def stale_holds:4372 - (holds in the last `window` seconds, distinct names) - entries held by old data. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line
- def tape_summary:4378 - Plain Hindi lines from the decision tape: per decision code, how often and how often the lean was right 15 minutes later; <- auto_bot.py:shadow_lines, server_report.py:build
- def _acc:4420 <- auto_bot.py:tape_summary
- def shadow_lines:4497 - B512: only the shadow-measurement lines of tape_summary (they never vote) - for the phone's 'शैडो जाँच' card. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_shadow
- def postexit_summary:4505 - B477 (owner 09 Dec): after a LOSING exit, did the underlying turn back in our direction? Plain Hindi lines for the server report. <- server_report.py:build
- def postexit_premium_lines:4523 - B518 (owner 11 Dec): for every exit, the same option's premium for 60 minutes after it: the highest / lowest point (in % of the exit price and in minutes) <- server_report.py:build
- def twin_lines:4548 - B519 (owner 11 Dec): four paper tracks side by side (after-wait = what the bot really does; instant = the moment the signal first agreed, no stability/confirm w <- server_report.py:build
- def _is_tap:4581 - B584: journal entry opened by a tap on the board (take_pick labels it 'हाथ से चुना (बोर्ड)'). <- auto_bot.py:compact_lines, auto_bot.py:tb_stats
- def _prem_vs_code:4586 - B599 (owner 16 Dec "हाँ, जोड़ो"): T-line - |pr buy premium at entry; |vs the VS shadow's stop=target %% and its result (Rs, after Rs50) or 'चल' while open. Reco <- auto_bot.py:compact_lines
- def _entry_code:4597 - B592: T-line tail - |da F12 O40 ... (age in s of each box's data at entry) |bx F+ O- ... (lean) |sl fill vs plan premium %. <- auto_bot.py:compact_lines
- def box_hits:4611 - B598: {box: [checked, right]} - each box's lean vs the underlying's 15-minute move (>= 0.03%) over decision rows (X line, 5-day HX table). <- auto_bot.py:box_hits_day, auto_bot.py:compact_lines
- def box_hits_day:4626 <- server_report.py:build
- def compact_lines:4630 - B575 (owner 15 Dec): BK2 - the day's whole picture in short codes (no words) so it reads fast and saves usage limit. <- server_report.py:build
- def shadow_flags:4791 - B603: which shadow rule (C1-C6) would have blocked this trade. Value True / False, or None when the trade has no data for it. <- auto_bot.py:loss_c_lines
- def loss_c_lines:4820 - B603 items 17 + 19 (owner 17 Dec): L = today's losing trades by reason (a trade can have several); <- auto_bot.py:compact_lines
- def delta_lines:4858 - B608: DF = decision rows that had a D (delta) lean / all decision rows, and how they leaned (+ / - / flat). <- auto_bot.py:compact_lines
- def da_line:4889 - B595 (owner 16 Dec): trades whose box data was older than 5 minutes at entry (from the T-line da ages), e.g. TITAN O1052. <- auto_bot.py:compact_lines
- def tb_stats:4903 - B595: [n, wins, total] of the bot's own trades where the move had already run at entry (the TB 'चल-निकली' group) - kept per day for the H table. <- server_report.py:build
- def q429_line:4910 - B595 (owner 16 Dec): what the Dhan 429s cost - minutes with a 429 (em = {"HH:MM": n} from dhan-count.json) matched with the bot's <- server_report.py:build
- def wv_report_lines:4931 - B617 (owner 18 Dec "15 सुधार"): WV = each input's weight today (CE/PE, accuracy-50; 0 = not used) and the score of every trade; <- server_report.py:build
- def day_stop_pick:4968 - B683: the bot's trades of one day as (opened, closed or None, net or None, ...) -> (the ones a bot that took no NEW trade once the day's closed net <- auto_bot.py:AutoBot, auto_bot.py:_day_stop
- def day_lots_pick:4981 - B683: "1-2-4 लॉट" - trades in the order they were opened; each one's lots come only from the trades already closed when it opened: 1, after a loss 2, <- auto_bot.py:AutoBot, auto_bot.py:_day_stop
- def duel_view:4998 - B667: {"since", "d", "o": the old bot, "r": every trade the other way round, "b": what the direction rule stopped, "w": stop 15% / target 5%, "x": sold after 5  <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick, auto_bot.py:duel
- def kind_stats:5021 - B576: {kind: [n, wins, total]} for today - AS = the real (straight) trades of the journal, every other key a paper twin track. <- auto_bot.py:compact_lines, server_report.py:build
- def rules_line:5043 - B576: the rules that were live when this report was made (so days can be compared with the right rule set). <- server_report.py:build
- def compact_extra:5050 - B576: more BK2 lines - M market (NIFTY from the tape), P money check (bot net / costs / gross), N per-name funnel, G gate counters. <- server_report.py:build
- def grid_lines:5091 - B527: for each track, the stop/target pairs ranked by total after Rs50 per trade (1 lot); 5/5 shown for reference. Pair = stop%/target% on the premium. <- server_report.py:build
- def twin_market_lines:5116 - B525 (owner 11 Dec): every paper track split by the market at entry (NIFTY % since open: up >= +0.3 / down <= -0.3 / flat) and by whether the bought direction w <- server_report.py:build
- def missed_lines:5148 - B518 (owner 11 Dec): the names the bot did NOT trade (it had a lean, a reason stopped it): what the underlying did in the next 10 and 15 minutes - <- server_report.py:build
- def postexit_backfill:5182 - B478 (owner 09 Dec): the SAME question answered from the stored 1-minute candles of the past days: for every losing bot exit that lies inside the <- server_report.py:build
- def scout_summary:5226 - Plain Hindi lines: how many names qualified, how often the TOP candidate's lean was right 15 minutes later, and which names <- server_report.py:build
- def pool_summary:5259 - B322: plain Hindi lines about the 11-name pool from the saved cfg/state (used by the server report). <- auto_bot.py:AutoBot, auto_bot.py:pool_lines, server_report.py:build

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
- def _num:37 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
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
- def record:14 <- clone_signal_runner.py:chain_turn, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def summary_lines:23 <- server_report.py:build

## backend/check-dhan-live.py (151 lines) Read-only local Oracle Dhan smoke test; prints no pairing key or market prices.
- class NoRedirect:16 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:17 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def reject_nonfinite:27
- def request:31 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, delta_demo.py:Client
- def valid_batch_quotes:53 <- check-dhan-live.py:main
- def valid_candle_bars:64 <- audit-dhan-51-candles.py:main, check-dhan-live.py:main
- def main:82 <- clone_signal_runner.py:_run_marked

## backend/clone_replay.py (367 lines) BOT KING Clone: closed-market REPLAY on real past 1m candles (analysis only, no orders).
uses: clone_signal_runner, scanner_engine, v3_heavyweights, v3_m_forward
- def candle_bank_merge:37 - B659 (owner 22 Dec "ओके"): keep the 1-minute candles of the traded names day by day (newest keep_days trading days per name), <- clone_replay.py:candle_bank_save
- def candle_bank_save:55 - B659: merge into candles-idx.json (the nightly backup copies it). Never raises. <- clone_replay.py:main
- def bank_fetch:70 - B668: 1-minute candles of the bank names, newest ~4 weeks in 5-day windows -> {name: (sorted unique bars, first error or None)}. <- clone_replay.py:main
- def split_days:92 <- clone_replay.py:main
- def bump:103 <- clone_replay.py:replay_day
- def body_balance:111 - Same body-only balance as five_engine.historical_candle_balance (bull/bear share of the last n candles). <- clone_replay.py:replay_day
- def split_fut:126 - Group futures candles (and their aligned OI list, when present) by IST day -> (bars, oi_or_None). <- clone_replay.py:main
- def fut_bias:140 - Same F rule as the live runner (price lean + OI build-up tilt), using only futures candles up to time t. <- clone_replay.py:replay_day
- def replay_day:164 <- clone_replay.py:main
- def next_day_score:224 - Daily trend lean (close vs mean of previous `lookback` closes) scored on the NEXT day's close-to-close move. <- clone_replay.py:main
- def finish:246 <- clone_replay.py:main, delta_demo.py:range_choices, main.py:app_main, main.py:check_clone_v2_connection
- def main:252 <- clone_signal_runner.py:_run_marked

## backend/clone_signal_runner.py (3195 lines) BOT KING Clone: server-side READ-ONLY signal runner (paper/analysis only).
uses: box_table, filter18, filter_lab, history_bank, market_flow, momentum_paper, morning_pick, move_study, oi_lock, oi_timeline, scanner_engine, server_doctor, telegram_alerts, trade_review, v3_equity_session_calendar, v3_fut_buildup, v3_heavyweights, v3_live_candle_bridge, v3_m_forward, v3_news_cue, v3_option_oi_flow
- def stock_state_load:90 - B262: keep the share F/N leans across runner restarts (they refill only a few per cycle). <- clone_signal_runner.py:main
- def stock_state_save:103 <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh
- def in_session:158 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_stall_note
- def candle_from:169 - B700: first day of a 1-minute candle download: 4 days back as always, 5 when a holiday beside a weekend leaves fewer than two trading days <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:order_lane_loop
- def last_close_end:179 - Epoch of the most recent trading-day 15:45 IST that is <= now (None when no trading day in the last 10 days). <- clone_signal_runner.py:quiet_skip, clone_signal_runner.py:slow_pass_turn
- def data_quiet:191 - True outside the 09:10-15:45 refresh window of a trading day (weekends, holidays, nights). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:fast_chain_time, clone_signal_runner.py:oi_loop, clone_signal_runner.py:quiet_skip
- def closed_sleep:201 - B554 (owner 13 Dec audit): a closed-market wait never runs past the next 09:15 open (a 300 s wait at 09:14 used to delay the first sweep to ~09:20). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:quote_loop
- def quiet_skip:213 - True when the market is closed AND this data was fetched after the last close (it cannot change until the next open). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh
- def quote_table:226 - One compact table of every price the gateway returned. `t` = when that price last CHANGED (for `since`). <- clone_signal_runner.py:quote_once
- def quote_once:251 <- clone_signal_runner.py:quote_loop
- def stage_wait:266 - B586 S6: seconds this lane still waits after the 09:15 open (0 = go now). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:vix_loop
- def quote_loop:278 - B263: separate lane so prices stay a few seconds old while the signal cycle runs once a minute.
- def doctor_loop:301 - B318: server doctor every minute: checks, repairs through the updater's whitelist, keeps a visible log (doctor-log.json).
- def vix_loop:317 - B318: India VIX (Dhan IDX_I) every minute in the session: a risk control for the paper auto-bot, never a vote.
- def _read_vix:338 - B332: the latest India VIX reading ({"ltp","chg","at"}) for the 18-filter lock, or None. <- clone_signal_runner.py:chain_turn
- def post:368 <- clone_replay.py:bank_fetch, clone_replay.py:main, clone_signal_runner.py:MomentumIO, clone_signal_runner.py:_fetch
- def rate_limited:385 <- clone_signal_runner.py:doctor_loop
- def with_integrity:390 - Same transport-digest check the phone client performs. <- clone_replay.py:bank_fetch, clone_replay.py:main, clone_signal_runner.py:_fetch, clone_signal_runner.py:box_fetch_loop
- def evaluate:403 - Pure function: one symbol/timeframe -> signal row (no I/O). <- clone_signal_runner.py:cycle
- def cap_signal_size:442 - JSON text of `out` guaranteed under `limit` bytes: heaviest informational parts are dropped first. <- clone_signal_runner.py:main
- def atomic_write:454 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state, clone_dhan_token_install_20261127.py:install, clone_replay.py:candle_bank_save
- def index_prev_tail:468 - B590: the index future's previous-session last 30 bars, fetched once a day (a failed fetch is retried after 5 min). Never raises. <- clone_signal_runner.py:fut_snapshot
- def fut_snapshot:486 - Index-future price lean + premium (basis) trend from today's 1m futures candles. Read-only; None on any problem. <- clone_signal_runner.py:cycle
- def basis_step:519 - The index F's last step (B252), in its own function since B662 so that the live F of an index uses the same maths: when the futures <- clone_signal_runner.py:fut_row, clone_signal_runner.py:fut_snapshot
- def oi_snapshot:537 - Nearest-expiry option-chain OI-change lean for one index (read-only). None on any problem. <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:cycle, clone_signal_runner.py:slow_pass_turn
- def news_refresh:588 - Every 10 min: Google News RSS headline cue for the 3 indices. Read-only, display + ledger only. <- clone_signal_runner.py:main
- def oi_morning_step:618 - Pure: record the first decisive OI lean after 09:20 IST per index, score it vs the close (>=15:20 IST). <- clone_signal_runner.py:main
- def cycle:649 <- clone_signal_runner.py:main
- def change_events:793 - Pure: bias/state changes between two cycles -> list of journal rows (B246). <- clone_signal_runner.py:main
- def append_journal:824 <- clone_signal_runner.py:main
- def prev_close:840 <- clone_signal_runner.py:cycle
- def ledger_step:860 - Pure: record M predictions every 5 min, score them after 20 min. Mutates and returns ledger. <- clone_signal_runner.py:main
- def _gate_row:918 <- clone_signal_runner.py:vote_gate
- def vote_gate:939 - Pure evidence gate per box (B252): enough INDEPENDENT scored samples, hit-rate above the bar, <- clone_signal_runner.py:main
- def agg:947 <- clone_signal_runner.py:vote_gate
- def ledger_summary:1009 <- clone_signal_runner.py:main
- def summary:1029 <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def fno_name:1056 - Underlying of a Dhan scrip-master F&O trading symbol. A roster name that itself holds a hyphen (BAJAJ-AUTO) is matched whole. <- clone_signal_runner.py:parse_future_contracts, clone_signal_runner.py:parse_lot_sizes, clone_signal_runner.py:parse_option_contracts
- def parse_lot_sizes:1066 - Pure: Dhan scrip-master lines -> {"NIFTY": 65, ...} for index and stock options (first seen wins). <- clone_signal_runner.py:load_lot_sizes
- def parse_option_contracts:1090 - Pure: scrip-master lines -> {"NIFTY|2026-12-02|24500|CE": [segment, security_id, lot]} for <- clone_signal_runner.py:load_lot_sizes
- def parse_future_contracts:1125 - Pure: scrip-master lines -> {"NIFTY": ["NSE_FNO", security_id, lot, "2026-12-30"]} nearest index future (B260: and roster-share futures). <- clone_signal_runner.py:load_lot_sizes
- def lot_by_expiry:1149 - {"NIFTY|2026-12-02": 65, ...}: exact lot per underlying+expiry (lots can differ by expiry). <- clone_signal_runner.py:main
- def contracts_expired:1165 - B664: True when a stored nearest future has already expired (the list is from before the expiry day), so the list must be read again. <- clone_signal_runner.py:load_lot_sizes
- def master_due:1170 - B664: read Dhan's contract list (31 MB) now? No usable list or an expired one: at once, also in the market. Otherwise never on a weekday <- clone_signal_runner.py:load_lot_sizes
- def master_download:1183 - B664: the list goes to a file in small pieces. A cut-off download raises, so half a list is never used. <- clone_signal_runner.py:MomentumIO, clone_signal_runner.py:load_lot_sizes, clone_signal_runner.py:shares
- def load_lot_sizes:1200 - Cached lot-size map from Dhan's public scrip master (when it is read again: master_due). Never raises. <- clone_signal_runner.py:main, sim_bot.py:_lots
- def rows:1232 <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def with_prev:1294 - B590: (bars for the lean, how many previous-session bars were put in front). Today's bars alone once there are `need` of them. <- clone_signal_runner.py:fut_row, clone_signal_runner.py:fut_snapshot
- def fut_row:1304 - The F row (futures lean + build-up) from one day's futures bars. Same maths as before B553, shared by the candle and live paths. <- clone_signal_runner.py:fut_live_update, clone_signal_runner.py:fut_refresh_name
- def fut_refresh_name:1332 - One name's futures lean + build-up (1 Dhan call). Never raises. <- clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- def fut_live_update:1359 - B553 (owner 13 Dec): the live futures price + OI (WebSocket, seconds old) extend the last candle tail by the current minute and the <- clone_signal_runner.py:box_publish
- def load_futures:1399 <- clone_signal_runner.py:order_lane_loop
- def stock_refresh:1406 - B260: rotate through the roster shares: a few futures leans and a few headline cues per cycle (display + ledger <- clone_signal_runner.py:_run, clone_signal_runner.py:stock_refresh_bg
- def stock_refresh_bg:1467 - B437: one stock_refresh at a time in its own thread; the cycle goes on with whatever the last run left in STOCK_STATE. <- clone_signal_runner.py:main
- def _run:1474 <- morning_pick.py:MorningBot, morning_pick.py:_after
- def share_news_row:1484 - B281: headline cue row for one share over the given look-back window ("1d"/"3d"); None when the feed fails. <- clone_signal_runner.py:stock_refresh
- def oi_names:1501 - B268: indices come back every few shares so their chains stay fresh; shares fill in between. <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop, clone_signal_runner.py:slow_pass_job
- def chains_load:1513 - B295: keep the stored option-chain summaries across a runner restart (an update restarts it; the store used to shrink to a few names). <- clone_signal_runner.py:main
- def chains_save:1525 <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop, clone_signal_runner.py:slow_pass_turn
- def open_order_names:1541 - B317 order mode: the underlyings of the orders that are OPEN right now (from the server's own book), [] when none. <- clone_signal_runner.py:order_lane_loop
- def order_lane_loop:1556 - B317: with an open order, the market view for THAT name must be as fresh as Dhan allows (hold / raise stop / exit advice
- def oi_focus:1619 - B310: the symbol a phone is looking at right now (written by the gateway), or None. Keeps the viewed chain a few seconds old. <- clone_signal_runner.py:oi_loop
- def oi_result_apply:1635 - B656 (owner 22 Dec "कारण ख़त्म करना था"): store one chain turn's O lean. A fresh chain that shows NO measurable direction (OI change too small / <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:slow_pass_turn
- def oi_why_code:1651 - B557: a 2-4 letter code for why a chain gave no O lean (shown in the short report next to the name). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn
- def session_start:1660 - B557: 09:00 IST of today - an O lean older than this is from an earlier session. <- clone_signal_runner.py:box_age, clone_signal_runner.py:box_publish, clone_signal_runner.py:group_ages
- def tier2_names:1666 - B603 item 8 (owner 17 Dec): tier 2 = NIFTY, BANKNIFTY, SENSEX + open-trade names + shortlist, at most 11 names. <- clone_signal_runner.py:oi_loop
- def chain_stall_note:1672 - B603 items 11/16: a chain-loop stall = no chain saved for OI_STALL_S in market hours. Writes one row when it starts <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:chain_watchdog
- def chain_watchdog:1696 - B603 item 11: looks every 15 s whether the chain loop still saves chains (a stuck loop cannot report itself).
- def chain_turn:1703 - One chain call for one name: stores the chain, its O lean and the small study files. Returns "ok" / "none" (no direction) / "429" (Dhan's own <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop
- def chain_refused:1752 <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:slow_pass_turn
- class ChainPace:1785 - The fast names' spacing + today's counts; kept in chain-pace.json so a restart or an update carries the day on.
- def clean_day:1801 - A full market day (first call by 09:20, last after 15:25, at least 85% of the planned calls) without a single 429. <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:roll
- def roll:1808 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:gap, market_flow.py:TickBars, market_flow.py:flush
- def gap:1820 <- clone_signal_runner.py:fast_chain_lap
- def pick:1829 <- clone_signal_runner.py:fast_chain_lap, crypto_page.py:CryptoPanel, crypto_page.py:paint, v3_morning_page.py:Page
- def note:1832 <- clone_signal_runner.py:fast_chain_lap, crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:apply_cmd
- def got:1848 - Real seconds between two answers of Dhan for the same name today: [count, sum, longest]. <- clone_signal_runner.py:chain_turn
- def save:1856 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def fast_chain_time:1867 - 09:10-15:45 of a trading day (and the 09:14-15:32 session itself): the paced lane; every other hour is the quiet one. <- clone_signal_runner.py:oi_loop, clone_signal_runner.py:slow_pass_job
- def next_trading_day:1872 <- clone_signal_runner.py:slow_pass_job
- def prev_oi_load:1881 <- clone_signal_runner.py:prev_oi_verify, clone_signal_runner.py:slow_pass_job, clone_signal_runner.py:slow_pass_turn
- def slow_pass_job:1892 - (which, for_day, name) of the next closing-OI read, or None. which: "e" = 18:30 to midnight of a trading day (for the next trading day), <- clone_signal_runner.py:oi_loop
- def slow_pass_turn:1920 - One share's full chain while the market is closed: its closing OI goes to prev-oi.json (tomorrow's "yesterday"), the chain itself to the store <- clone_signal_runner.py:oi_loop
- def prev_oi_verify:1956 - Once a day per fast name: our saved closing OI against Dhan's previous_oi in today's first chain (report line PV). Never raises. <- clone_signal_runner.py:chain_turn
- def fast_chain_lap:1976 - One paced call for the fast name that has waited longest; returns how many seconds to sleep before the next one. <- clone_signal_runner.py:oi_loop
- def oi_loop:1994 - B264/B268: option-chain OI leans and the full chain summaries in their own thread, one name every ~OI_CALL_GAP_S s
- def candles_save:2083 - B268: two sessions of 1m candles for every name in ONE compressed file; the phone reads it once, then only deltas. <- clone_signal_runner.py:box_fetch_loop
- def candles_load:2100 - B273: after a restart start from the stored candles, so the box table and the Scanner never go empty while the first pass runs. <- clone_signal_runner.py:main
- def ram_hist_sample:2115 - B576: one RAM sample: available / swap used (MB), the biggest gateway process, its parent-most pid, this runner's size and pid. <- clone_signal_runner.py:ram_hist_loop
- def ram_hist_loop:2176 - B576 (owner 15 Dec): every 5 minutes one line in ram-hist.jsonl (kept to ~3 days) - the report shows today's minimum free RAM, swap, process sizes and restarts.
- def daily_file_names:2193 - B563: names present in the daily file (0 when missing). <- clone_signal_runner.py:daily_fetch_loop
- def daily_collect:2201 - B563 (owner 14 Dec, report: daily candles for only 21 of 54 names -> 33 names "इतिहास कम" all day): a name that fails (429) is retried in later passes <- clone_signal_runner.py:daily_fetch_loop
- def daily_evening_due:2226 - B667: one more read of the daily candles after 19:00 on a trading day (the file's 12-hour clock left it a day behind every evening). <- clone_signal_runner.py:daily_fetch_loop
- def daily_fetch_loop:2234 - B274: daily candles (last ~45 sessions) for every name, refreshed about twice a day, for the trade advisor (5/10/30-day ranges and trend).
- def _fetch:2260 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:paced_market_quotes, clone_v2_gateway.py:quote
- def morning_ready_loop:2278 - B667 (owner 23 Dec): from 19:10 the frozen list for the next morning's 09:31 version (morning_pick.EveningJob). No Dhan call in market hours;
- def fetch:2281 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:load_history
- def contracts:2284 <- delta_demo.py:Demo, delta_demo.py:avg_count, delta_demo.py:manage, delta_demo.py:manage_pol
- def daily:2287 <- momentum_paper.py:ask, momentum_paper.py:day_job
- def move_study_loop:2303 - B305: nightly (after 16:00 IST) 1-minute bars of ~25 sessions -> pullback/swing statistics. Display/learning only.
- def fetch:2316 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:load_history
- def sim_code_ver:2334 - B460: fingerprint of the code the simulator replays - a new deployed bot version makes the simulator due again at once (no waiting for tomorrow). <- clone_signal_runner.py:sim_loop
- def sim_due:2347 - B439/B460: the simulator runs outside market hours (after 16:15 or before 08:00 IST, weekends too) when the last run is 20 h+ old, <- clone_signal_runner.py:sim_loop
- def _in_market_hours:2360 <- clone_signal_runner.py:sim_loop
- def _mem_avail_mb:2365 <- clone_signal_runner.py:_run_sim, clone_signal_runner.py:sim_loop
- def _run_sim:2378 - B465/B469: run one simulator process at nice 19; kill it if free memory falls under SIM_MIN_FREE_MB. Why it ended is written to sim-stderr.log. <- clone_signal_runner.py:sim_loop
- def sim_loop:2413 - B439: nightly simulator (sim_bot.py): the last 25 days replayed minute by minute through the real auto-bot + paper engine,
- def gateway_get:2454 <- clone_signal_runner.py:open_order_names, clone_signal_runner.py:telegram_loop
- def telegram_note:2461 <- clone_signal_runner.py:telegram_loop
- def telegram_loop:2471 - B305: market line every N seconds while the market is open + an instant note when a paper trade closes. Needs the private
- def tick_candles_use:2550 - B564: when the last API fetch is under 5 minutes old and the live-tick candles reach the last closed minute, <- clone_signal_runner.py:box_fetch_loop
- def box_fetch_loop:2569 - B268: every name's 1m candles in their own thread (Dhan Data API: 5/s, we use about 3/s at most), so the table and
- def box_refresh:2638 - B261/B268: called once per minute cycle. The cycle's fresh index leans are handed to the table; candles for every <- clone_signal_runner.py:main
- def news_tone:2647 - B268: one colour word for the phone: GOOD (green), BAD (red), NEUTRAL (yellow; also when there is no direction). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:scanner_publish
- def _copy:2657 - B277: several threads write these dicts; copy with a retry so a publish never dies on 'changed size during iteration'. <- clone_signal_runner.py:box_publish
- def chain_for_record:2667 - B662: the money recorder gets a chain only while it is current; before, a share's chain of an earlier hour or day was written as this minute's. <- clone_signal_runner.py:box_publish
- def group_ages:2676 - B662: once a minute in the session, the real age (s) of the data of both groups: [HH:MM, oldest chain / O / F of the 4, middle O age + names with O, <- clone_signal_runner.py:box_publish
- def box_age:2695 <- clone_signal_runner.py:group_ages
- def worst:2699 <- clone_signal_runner.py:group_ages
- def mid:2702 <- clone_signal_runner.py:group_ages
- def box_publish:2715 - Assemble the one-call table from the rows, share leans and the last cycle's index leans. <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:box_refresh, clone_signal_runner.py:order_lane_loop
- def _fut_of:2806
- def agg_bars:2836 - B269: completed N-minute candles built from 1m bars (epoch seconds); the still-forming bucket is dropped. <- clone_signal_runner.py:durability, clone_signal_runner.py:scanner_publish
- def lean_dir:2857 <- clone_signal_runner.py:durability, trade_advisor.py:agreement
- def durability:2863 - B271: how likely the lean can HOLD (60 minutes / 2 hours / 1 day): independent checks, each agrees or not. Not a probability. <- clone_signal_runner.py:scanner_publish
- def scanner_publish:2918 - B269/B271: Scanner table + Super Five on the server: the owner's 17 filters over the stored 1m candles (1m, 5m, 15m frames); <- clone_signal_runner.py:box_fetch_loop
- class MomentumIO:2986 - What backend/momentum_paper.py needs from outside: prices through the gateway, the share list from Dhan's contract file. <- clone_signal_runner.py:momentum_loop
- def nifty:2992 <- momentum_paper.py:day_job
- def next_day:3006 <- momentum_paper.py:day_job
- def shares:3014 <- momentum_paper.py:day_job
- def quotes:3027 <- market_feed.py:AngelFeed, market_feed.py:history, market_feed.py:option_chain, momentum_paper.py:day_job
- def daily:3030 <- momentum_paper.py:ask, momentum_paper.py:day_job
- def momentum_loop:3034 - Momentum shares, PAPER ONLY (owner 23 Dec): one short step every 10 minutes on trading evenings (16:20-23:00); on the last
- def main:3056 <- clone_signal_runner.py:_run_marked
- def exit_mark:3164 - B594 (owner 16 Dec): one line in exits.jsonl when the runner stops (term = systemd stop/restart, err:X = a crash), so the report's <- clone_signal_runner.py:_run_marked, clone_signal_runner.py:_term
- def _run_marked:3174
- def _term:3177

## backend/clone_v2_gateway.py (4538 lines) Separate B2 clone-only Oracle login gateway, SSK authenticated and read-only.
uses: app_prefs, app_status, arm_watch, auto_bot, brain_memory, call_stats, crypto_engine, data_digest, delta_demo, delta_rules, device_registry, dhan_feed, dhan_option_metrics, dhan_renewal_health, dhan_ws, filter18, futures_context, history_bank, market_flow, momentum_paper, morning_pick, oi_backtest, oi_lock, pin_login, re, server_cards, server_paper_positions, server_report, trade_advisor, trade_review, v3_equity_session_calendar
- def observed_trade_timestamp:36 - Dhan quote wall-clock IST; reject placeholders/future values, not old HIST. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes
- def private_ssk:61 - Load an operator-protected key without exposing bytes in logs. <- clone_v2_gateway.py:create_app
- class MarketCandles:80
- class MarketUnderlying:87
- class MarketOptionChain:91
- class MarketFuturesContext:96
- class MarketRequest:101
- def load_equity_registry:105 - Validate independently; never trust app-supplied security IDs. <- clone_v2_gateway.py:create_app
- def morning_price_warning:137 - B702 (26 Dec): one line for Home from 08:30 to 15:45 of a trading day when the server's share prices are old (closed cadence is 5 minutes, <- clone_v2_gateway.py:conn_status, clone_v2_gateway.py:create_app
- def quotes_at:155 - The time written in quotes-latest.json; the file is read again only when it changed. <- clone_v2_gateway.py:conn_status, clone_v2_gateway.py:create_app
- def regular_session_now:168 - True during NSE regular hours (IST weekdays 09:15-15:35, never on a listed NSE holiday). <- clone_v2_gateway.py:_work, clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:bank_gate, clone_v2_gateway.py:create_app
- def option_levels_expiry:179 - Epoch of today's 15:30 IST: unfilled averaging levels lapse at the close. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option
- def _rss_mb:189 <- clone_v2_gateway.py:_loop, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:_start_mem_profile, clone_v2_gateway.py:_start_rss_guard
- def _exit_mark:200 - B594 (owner 16 Dec): one line in exits.jsonl before the gateway stops on its own, so the report's RS line can say WHY it restarted <- clone_v2_gateway.py:_loop, clone_v2_gateway.py:_start_rss_guard
- def _start_rss_guard:212 <- clone_v2_gateway.py:create_app
- def _loop:219
- def _start_mem_profile:233 - B458 (owner 08 Dec): find the gateway memory leak without commands - every 10 min write the 5 biggest GROWING allocation sites (file:line) next to the RSS; the  <- clone_v2_gateway.py:create_app
- def _loop:240
- def create_app:260 - Fail closed at startup if owner has not provisioned a protected key.
- def _mark_dhan_job:280
- def quota_remaining:319 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes, clone_v2_gateway.py:paper_poll_once, clone_v2_gateway.py:quota_guard
- def quota_start:329 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, clone_v2_gateway.py:market_quotes
- def quota_guard:339 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_eq_daily
- def quota_error:346 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context, clone_v2_gateway.py:market_quotes, clone_v2_gateway.py:provider_read_error
- def candle_cache_current:369 - During regular hours a cached response is reusable only while it <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles
- def market_diagnostic:393 - Fixed-enum diagnostics for mapped symbols; no payloads or credentials. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_quotes
- def clone_oauth_config:415 <- clone_v2_gateway.py:clone_dhan_callback, clone_v2_gateway.py:clone_dhan_start, clone_v2_gateway.py:create_app
- def clone_token_path:436 <- clone_v2_gateway.py:clone_dhan_callback, clone_v2_gateway.py:clone_dhan_start, clone_v2_gateway.py:create_app
- class NoBrokerRedirect:442 <- clone_v2_gateway.py:broker_json, clone_v2_gateway.py:create_app
- def redirect_request:444 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def broker_json:447 <- clone_v2_gateway.py:clone_dhan_callback, clone_v2_gateway.py:clone_dhan_start, clone_v2_gateway.py:create_app
- def clone_dhan_start:467
- def clone_dhan_callback:499
- def authorized:586 - Master key (SSK), a PIN-login session (master role) or an ENABLED per-device key passes. Returns the role. <- clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:auto_config_get
- def master_only:600 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_code, clone_v2_gateway.py:device_list, clone_v2_gateway.py:device_set
- class DeviceCodeBody:604
- class DeviceRedeemBody:608
- class DeviceSetBody:612
- def whoami:619
- class PinSetBody:623
- class PinLoginBody:628
- class PinRevokeBody:634
- def pin_set:640 - B287: master only. First time: SSK + mobile + new 6-digit PIN. Setting again resets the PIN and signs that mobile out.
- def pin_login:649 - B287: mobile + PIN -> revocable session key. Never returns the SSK.
- def pin_sessions:661
- def pin_revoke:666 - B287: master only. Sign one session out (lost phone) or remove a mobile and all its sessions.
- def device_code:681
- def device_redeem:689
- def device_list:699
- def device_set:704
- class ServerActionBody:720
- def server_action_running:724 - B289: the updater writes server-action-running.json while it runs an action or an install (a stale marker older than 30 min is ignored). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_action, clone_v2_gateway.py:server_action_result
- def server_action:737 - B279: master-only, FIXED list of server actions. Only a request file is written; the root updater runs the whitelisted command. No shell, no orders, no keys.
- def server_action_result:760
- def provider:779 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_eq_daily
- def status:797 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def renewal_health:808
- def keeper_renewal_view:822 - B544 (owner 12 Dec): the B531 token keeper asks Dhan's own profile every 10 min and writes its verdict <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:renewal_health
- def health:842 <- v3_onepass_root_cause_audit_20261124.py:main
- def market_quotes:851 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch
- def _with_ws:906 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes
- def market_verify:1082
- def provider_read_error:1091 - Classify provider throttling without exposing credentials or responses. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_eq_daily
- def market_candles:1110
- def market_daily:1231 - B255: read-only daily candles (up to ~1 year) for next-day scoring. interval is ignored.
- class EqIds:1284
- def _eq_evening:1288 - Security ids of NSE shares, and never on a weekday 08:45-15:45: the four traded names own the Dhan budget then. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_eq_daily, clone_v2_gateway.py:market_eq_quotes
- def market_eq_quotes:1299 - Up to 1000 NSE shares in one quote call -> {id: [price, volume, open, high, low]}.
- def market_eq_daily:1330 - About one year of daily bars of one NSE share by security id (Dhan's daily list is adjusted for splits and bonuses). Not cached.
- def market_futures_context:1360 - Mapped read-only NSE_FNO LTP. This is context, never a directional vote.
- def chain_memo_get:1412 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, clone_v2_gateway.py:market_option_expiries
- def chain_memo_put:1419 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, clone_v2_gateway.py:market_option_expiries
- def chain_label:1429 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, clone_v2_gateway.py:market_option_expiries
- def market_option_expiries:1440
- def market_option_chain:1463
- class MarketFuturesCandles:1508
- def future_contract:1517 <- clone_v2_gateway.py:_ws_wants, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_names, clone_v2_gateway.py:live_fut_targets
- def market_futures_candles:1536
- def m9_base:1615 <- clone_v2_gateway.py:create_app
- class PaperOpen:1618
- class PaperClose:1627
- def paper_json:1632 <- clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:auto_config_get
- def paper_heartbeat:1638
- def paper_report:1643 - B271/B272: paper trade summary per day / week / month (wins, losses, stop-loss/target, net P&L); mode=PAPER or LIVE.
- def paper_book:1649 - B272: the order book for one IST day (default today) plus every open order, each with its status.
- def paper_review:1663 - B312: why each closed paper trade won or lost + which entry signals were right/wrong + a scoreboard (display only).
- def paper_cards:1683 - B304: server-built dashboard blocks (display only); the phone paints them as they are.
- class MorningSkipIn:1710
- def morning_status:1716
- def morning_skip:1721 - B667: the owner takes one name off (or back on) the ready list of the coming morning.
- def paper_study:1732 - B305: the nightly move study (swing sizes, how often a swing reached X points) for the ticket hints. Read-only file.
- def paper_events:1746 - B271: positions closed after `since` (stop-loss / target hits) for an instant alert on the phone.
- def paper_state:1752
- def conn_status:1773 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state
- def data_age_line:1831 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state
- class PaperSettings:1864
- def paper_settings_get:1870
- def paper_settings_set:1875 - B298: paper-only limits (daily loss, 15:15 square-off). Cannot touch live orders (permanently OFF).
- def _count_calls:1890
- class AppBeat:1900
- def app_heartbeat:1913 - B300: a phone app posts its tiny status slip; shown in the server report. Display only.
- class AppPrefs:1926
- def _app_prefs_mod:1930 <- clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def _app_prefs_path:1937 <- clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def app_prefs_get:1941 - B550: the phone's own settings (no keys or PINs), so a clean install refills them after login.
- def app_prefs_post:1947
- def _crypto_mod:1956 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch
- def _crypto_dir:1963 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch
- class CryptoSettings:1968
- class CryptoCmd:1972
- class CryptoPatch:1979
- def _settings_log:1984 - B681 (owner 24 Dec: paper range changed, no record of when): every settings save adds one line - time, what changed, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def flat:1987 <- clone_v2_gateway.py:_settings_log, clone_v2_gateway.py:create_app
- def crypto_state:2007
- def crypto_settings:2019
- def crypto_cmd:2028
- def crypto_settings_patch:2039 - B704: one changed setting from the phone, merged into the settings saved on the server
- def _demo_mod:2056 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def _demo_dir:2063 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:demo_keys, clone_v2_gateway.py:demo_keys_remove
- class DemoSettings:2068
- class DemoCmd:2072
- class DemoKeys:2076
- def demo_state:2087
- def demo_settings:2105
- def demo_cmd:2114
- def demo_keys:2125
- def demo_keys_remove:2146 - B685 (owner 24 Dec "दोनों की डिलीट कर दी है, तब भी दोनों की दिखा रहा है"): remove one side's saved key from the server
- def _rules_dir:2174 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_keys_remove, clone_v2_gateway.py:rules_cmd, clone_v2_gateway.py:rules_state
- def _rules_mod:2179 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_cmd
- def rules_state:2187
- def rules_cmd:2199
- def paper_open:2209
- def paper_close:2228
- class PaperLevel:2239 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- class PaperOpenOption:2244 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def option_contract:2261 <- clone_v2_gateway.py:auto_strikes, clone_v2_gateway.py:auto_universe, clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_chain
- def opt_px_recent:2283 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def bank_px:2293 - B603: (price, age s) from the live bank (WS tick, else the last REST price) no older than max_age; None if the bank has none. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one
- def quote_one:2309 - B603 (owner 17 Dec, one pipe): the entry/plan price comes from the server's live bank (<= 60 s old). A plan never asks Dhan: <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option, clone_v2_gateway.py:paper_option_entry, clone_v2_gateway.py:strike_refusal
- class PaperPreviewOption:2358
- def paper_preview_option:2373 - Rupee view from the SAME server maths the engine uses; no quote, no order.
- class PaperEdit:2383
- def paper_edit:2394 - B255: edit stop/target/averaging of an OPEN paper position; the trade itself is never editable. <- main.py:app_main, main.py:apply_edit, main.py:paper_edit_dialog, main.py:save_edit
- class PaperCarry:2412
- def paper_carry:2420 - B397: this trade stays overnight (carry true) or is cut at 15:15 (carry false); null = follow the global setting. <- main.py:_toggle_carry, main.py:app_main, main.py:desk_positions_build
- def strike_refusal:2431 - B684 (owner 24 Dec "हाँ, जोड़ दो"): Hindi reason when a hand / board order's strike is more than STRIKE_MAX_PCT from the name's price, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option
- def paper_open_option:2459 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def read_private_text:2497 <- clone_v2_gateway.py:auto_chain_rows, clone_v2_gateway.py:auto_last_price, clone_v2_gateway.py:auto_vix, clone_v2_gateway.py:create_app
- def signals_latest:2506
- def snapshot_boxes:2519 - B261: the server box table (T/C/M/F/N/O for the indices and roster shares) in ONE read-only call.
- def add_vote_fields:2537 - B541 (owner 12 Dec): each row carries the bot's OWN numbers, so the phone shows exactly what the bot votes with. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_boxes
- def snapshot_quotes:2562 - B263/B268: all 54 prices from the server quote lane (about every 3 s in regular hours) in ONE read-only call.
- def snapshot_chains:2583 - B268: option-chain summaries (PCR, max pain, OI totals, 7 listed strikes) for the indices and shares, kept on the
- def snapshot_filter18:2616 - B299: today's 9:20 18-filter lock for NIFTY/BANKNIFTY/SENSEX. Display only - not a vote.
- def snapshot_digest:2632 - B553: the compact coded digest (last line + the day's half-hourly lines + the code key) for the phone's copy button.
- def snapshot_momentum:2644 - The momentum card: holdings, value against NIFTY, how the list was made. Display only.
- def snapshot_shadow:2658 - B512: today's shadow-measurement lines (ADX, time, strength vs NIFTY, gap, sector, VIX, OI, rank) for the phone card. Display only - never a vote.
- def snapshot_oi_lock:2673 - B294: today's OI lock (9:15 / 9:20 / 9:25) for the 3 indices + 51 shares, and a compact week score. Display only - not a vote.
- def snapshot_history_bank:2698 - B297: the history bank. No day -> the list of days kept; ?day=YYYY-MM-DD -> that day's snapshots (&candles=true -> its 1m candles).
- def snapshot_scanner:2714 - B269: the Scanner table (17 owner filters on 1m and 5m candles for every name) and the Super Five ranking, read-only.
- def snapshot_candles:2728 - B268: two sessions of 1m candles for every name, gzip-compressed JSON, in ONE read-only call.
- def signals_journal:2743
- def _ws_creds:2785
- def _ws_wants:2793
- def _ws_opt_wants:2824
- def _ws_opt35_wants:2836
- def dhan_count:2858 - B586 S5: count a request answered from live ticks (the report's DH line); never raises. <- clone_v2_gateway.py:chain_memo_get, clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_eq_quotes, clone_v2_gateway.py:market_futures_context
- def ws_px:2869 <- clone_v2_gateway.py:auto_post_px, clone_v2_gateway.py:auto_px_raw, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants
- def advice_file:2890 <- clone_v2_gateway.py:add_vote_fields, clone_v2_gateway.py:advice_context, clone_v2_gateway.py:auto_age, clone_v2_gateway.py:auto_fresh
- def advice_context:2905 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:brain_snapshot, clone_v2_gateway.py:create_app
- def advise_all:2914 <- clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_advice
- def paper_advice:3006 - B274: a live opinion on every open order (HOLD / RAISE_STOP / EXTEND_TARGET / AVERAGE_OK / AVERAGE_NO / REVIEW / EXIT).
- def paper_suggest:3012 - B274: suggested stop-loss and target before the order, with the reasons and a plain verdict.
- def paper_option_entry:3023 - B275: for BUYING one option contract: buy now (and the most worth paying), wait for a dip (with the premium to wait for) or avoid. <- clone_v2_gateway.py:auto_plan, clone_v2_gateway.py:create_app
- def server_report:3069 - B276: a plain-text server report (versions, ages, counts, token hours, paper engine, auto checks) for the phone's copy button.
- def _work:3098
- def guard_report_lines:3131 - B408: for the server report - recorder health, the bot's trades, and every hand-placed option trade with its warning count. <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def brain_snapshot:3165
- def brain_sync:3174 - Every 10 s (also outside market hours): first sight of a trade -> entry context; closed -> outcome; daily backup after 16:00 IST. <- clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:create_app
- def advice_loop:3186
- def oi_backtest_loop:3196 - B293: once a day after the close (or on a weekend) read last week's rolling-option OI and compare 9:20 OI change with the day and the next day.
- def carried_old:3217 - B587 (33c, owner 15 Dec): a row the runner CARRIED over (the name had no price this turn) is as old as its "c" time, not the file's. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes, clone_v2_gateway.py:server_quote_price
- def server_quote_price:3222 - B270: (price, table time) from the server quote lane when the market is open and the table is fresh, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_open, clone_v2_gateway.py:paper_option_entry
- def paper_fast_once:3243 - B270: stop-loss / target check from the server quote lane (about every 3 s), no extra Dhan call. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def pending_lows:3290 - B651 (owner 21 Dec): the lowest live tick of each WAITING option since the previous 1 s check, only ticks after the order was placed, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once
- def tick_bars_feed:3311 - B564: 1-minute candles from the live ticks for the indices + the names the runner fetches every sweep <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once
- def ws_status_write:3332 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def opt_window_refresh:3374 - B572: every 30 s - which names get a live O window (indices + open trades + shortlist, at most 24) and their 7 ATM strikes <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def chain_prev_oi:3422 - B581: previous-day OI of one option leg from the stored chain (it does not change in the day), cached per day. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def live_oi_write:3443 - B572: every ~5 s in the session - one entry per window with every leg's OI / previous OI / premium (the runner makes the O lean), <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def leg_age:3491 - B662: (newest, median) seconds since the last packet of a window's contracts - the true age of its OI; (None, None) without any. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def live_chain_row:3496 - B662: the stored chain row of a FAST name with the live OI, premium and day volume of its +-10 strikes put in, where the live packet is <- clone_v2_gateway.py:auto_chain_rows, clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_chains
- def slow_roster:3530 - The table's shares that are not fast (from the runner's own table file, looked at every 5 minutes). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_names, clone_v2_gateway.py:opt_window_refresh, clone_v2_gateway.py:slow_oi_write
- def slow_strikes:3543 - name -> (nearest listed expiry, its strikes), read from the contract file once a day in ONE pass (it has every strike of every name). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_window_refresh
- def slow_window_refresh:3559 - Each slow share's 7 strikes around its live price (main connection). No fresh price: the last window stays. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def slow_oi_write:3582 - One pass over the slow shares: every leg's live OI and premium against yesterday's OI saved by the evening chain pass (prev-oi.json). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def mem_avail_mb:3621 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop, crypto_engine.py:Engine, crypto_engine.py:once
- def slow_guard:3627 - Low memory six looks in a row: only the slow connection is switched off for the rest of the day (ws35-auto-off). The file is dated, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def slow_oi_loop:3655
- def ws_preopen_check:3678 - B572: 09:10-09:14 - is each connection open with contracts subscribed and packets coming? If not, re-open it once <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def ok:3690 <- auto_bot.py:AutoBot, auto_bot.py:_fresh_bid, clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_keys
- def digest_write:3707 - B553: the compact coded digest (digest.json) every ~10 minutes; never raises. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop, clone_v2_gateway.py:snapshot_digest
- def paper_fast_loop:3743
- def _ws_alive:3765 <- clone_v2_gateway.py:bank_gate, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:live_chain_row
- def bank_gate:3774 - B603 items 4/13 (owner 17 Dec): '' when a new bot entry may go, else why not: the live feed is down (open trades still <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def ws_px_live:3796 - B596: a tick <= base s old, or - while that connection is live (a packet in the last 5 s) - a tick <= OPT_QUIET_S old. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def fut_rest_wants:3813 - The futures (name -> pair) that still need a REST price: not live from ticks, and not fetched by REST in the last WS_MISS_EVERY_S. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def merge_wants:3825 - B596: the open-trade option prices and live futures the paper poll would fetch in its OWN call next ride in this call instead.
- def merge_take:3845 - Keep the merged extras' prices where the paper poll looks first (never raises).
- def fut_names:3869 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_fut_targets
- def fut_slow:3875 - B662: a table share the bot does not trade and nobody holds - its futures come only from the live feed, about once a minute. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:paper_fast_once
- def live_fut_targets:3879 - B414: name -> (segment, security id) of the futures of every name with an open/waiting option trade plus the bot's shortlist. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:paper_fast_once
- def live_fut_take:3901 - Read price + OI of those futures out of the quote answer and publish their build-up state (never raises, never touches option prices). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_take, clone_v2_gateway.py:paper_poll_once
- def paper_poll_once:3920 - Quote only the symbols of OPEN paper positions, inside the shared <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_poll_loop
- def paper_poll_loop:3987
- def auto_signals:4015
- def auto_age:4021 - Seconds since the boxes / scanner table were last written (the older of the two).
- def auto_universe:4033 - Names that have option contracts AND a row in both the boxes and scanner tables (refreshed every 10 minutes).
- def auto_strikes:4058 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:opt_window_refresh
- def auto_plan:4078
- def auto_open:4088
- def auto_position:4106
- def auto_post_watch:4111
- def auto_post_px:4118
- def auto_watch_raw:4122
- def auto_px_raw:4125
- def auto_flow:4128 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines
- def auto_fresh:4131 - B553: (age of F, age of O) in seconds from the boxes table row of this name; None for a box that has no time. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line
- def _age:4136 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- def auto_want:4141
- def auto_px_src:4144 - B553: where the open trade's price came from: ("tick" | "rest", seconds ago) or None.
- def auto_priority:4151
- def auto_advice:4154 - B346: the SAME live opinion the order book shows (advisor.assess) - the bot acts on it too.
- def auto_tag:4166
- def auto_edit_stop:4169
- def auto_drop_levels:4172
- def auto_study:4177
- def auto_chain_rows:4190 <- clone_v2_gateway.py:chain_prev_oi, clone_v2_gateway.py:create_app
- def auto_pending:4217
- def auto_reprice:4222
- def auto_close:4225
- def auto_vix:4228
- def auto_result:4237 - Net P&L of a CLOSED paper position; None while it is still open/pending or unknown.
- def auto_night_inputs:4246 - B485: the stored daily and 1-minute bars the report and the advisor already read (cached by file time) - for the pool engine's night mode.
- def auto_closed_info:4254
- def auto_open_ids:4262
- def auto_last_price:4266 - B328: last known price for the pool board when the quote lane is quiet (market closed): the quote table row (any age), else the last 1-minute close.
- def auto_delta:4286 - B608 (shadow only): the D box - {"lean", "d5", "v5", "cum", "px"} of the name's future from the live feed, or None.
- class AutoRuleIn:4304
- class AutoConfigIn:4313
- def auto_config_get:4322
- def auto_config_set:4327
- class AutoTakeIn:4334
- def auto_take:4340
- def m9_row:4353 - The freshest full packet of one contract over the three connections. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_stock
- def m9_stock:4362
- def m9_chain:4369
- def m9_book:4377 - The three functions a morning version trades its own paper book with. <- clone_v2_gateway.py:create_app
- def open_:4379
- def position:4386 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def m9_index:4391
- def m9_trading_day:4402
- def m9_want:4406
- def m9_loop:4419
- def snapshot_move_history:4431 - B492: the nightly per-share move history for the watchlist card (read-only; every stored day + the night ranking row). B545: was the last 10 days.
- def auto_status:4454
- def auto_loop:4458
- def auto_fast_loop:4470 - B391: the bot's management of its OPEN trades runs every 3 s (the full cycle with entry search stays at 20 s).
- def _mem_census:4509 - B579: cheap size census (counts, never a heap walk) of the gateway's long-lived dicts, every 5 min, for the report - finds what grows toward the 380 MB RSS guar
- def _n:4514 <- clone_v2_gateway.py:_bars, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app, ticket_study.py:auto_levels
- def _bars:4520 <- clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app

## backend/crypto_engine.py (1880 lines) B623 (owner 19 Dec "ओके ... बिल्ड करें"): BOT KING crypto segment - Delta Exchange India, PAPER ONLY.
- def priv_dir:56 <- crypto_engine.py:Engine, crypto_engine.py:__init__
- def _append_lines:60 - B690: append-only records (never rewritten, never cut) <- crypto_engine.py:Engine, crypto_engine.py:rec_signals, crypto_engine.py:rec_write, crypto_engine.py:shadow_add
- def _read:67 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def _write:75 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def _num:82 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def clean_preset:92 <- crypto_engine.py:clean_coin_cfg, crypto_engine.py:clean_settings
- def clean_settings:112 - The phone may change everything here; anything odd falls back to the default (never raises). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def patch_settings:140 - B704: change ONE setting and keep every other one as saved on the server (two quick saves from the phone can no longer wipe each <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings_patch
- def clean_coin_cfg:162 - B637: one coin's own hedge bot = a method (which of the 5 ladders is 'yours') + its own numbers + on/off. <- crypto_engine.py:clean_settings
- def clean_coin_fb:189 - B637: one coin's own auto (filter) bot numbers + on/off. <- crypto_engine.py:clean_settings
- def clean_cmd:197 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def push_cmd:211 - one file per press: cmd.json when it is free (as before), else a file of its own beside it; q = the order they were pressed in <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def pop_cmds:225 - every waiting press, oldest first; each file is taken off before it is carried out, so a press never runs twice <- crypto_engine.py:Engine, crypto_engine.py:apply_cmd, delta_demo.py:Demo, delta_demo.py:take_cmd
- def answer:244 - what became of a press, for the page: the last six <- crypto_engine.py:Engine, crypto_engine.py:apply_cmd, delta_demo.py:Demo, delta_demo.py:take_cmd
- def ema:250 <- chart_indicators.py:chart_indicators, crypto_engine.py:votes, main.py:app_main, main.py:scan_market
- def rsi:260 <- crypto_engine.py:votes
- def adx:273 - bars: [t,o,h,l,c]; returns (adx, +di, -di) or (None, None, None). <- crypto_engine.py:votes, filter_lab.py:Lab, filter_lab.py:step
- def wild:284 <- crypto_engine.py:adx
- def atr_pct:306 <- crypto_engine.py:votes
- def group:313 - 1m (or 1h) bars -> bigger bars of `sec` seconds; [t,o,h,l,c]. <- backup_b686_patch.py:patch, crypto_engine.py:votes, delta_demo.py:Demo, delta_demo.py:take_plan
- def votes:328 - Per-filter vote (+1 up, -1 down, 0 none) and the regime numbers. h1/m1 bars [t,o,h,l,c]. <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def weights:365 - B625: like the NSE weighted vote - a filter that was right more often counts more (after 20 checked samples), 0.5x .. 1.5x. <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def lean:375 <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def group_votes:385 - B630: the 8 filters folded into 4 groups like the NIFTY bot's T / C / F / O; each group +1 / -1 / 0. Signal = 3 of 4 the same way. <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def step_filter:396 - B630: one paper trade per coin. sides = {"L": sd, "S": sd}. sig = (signal, up, down). <- crypto_engine.py:Engine, crypto_engine.py:work
- def new_side:443 <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:apply_one, delta_demo.py:Demo
- def side_avg:449 <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:_close, crypto_engine.py:liq_price
- def side_upnl:453 <- crypto_engine.py:Engine, crypto_engine.py:pol_view, crypto_engine.py:side_net, crypto_engine.py:state
- def _slipped:459 - B627: paper fills pay half Delta's live spread - a buy fills a little higher, a sell a little lower. <- crypto_engine.py:_close, crypto_engine.py:_fill
- def _fill:467 <- crypto_engine.py:step_filter, crypto_engine.py:step_policy, crypto_engine.py:step_side
- def _close:483 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:pol_press, crypto_engine.py:step_filter
- def step_side:506 - Advance one side at price px. cfg = preset + stop + fee; ctx = {may_open, may_avg_deep, double_base, no_new_avg}. <- crypto_engine.py:Engine, crypto_engine.py:work, delta_demo.py:Demo, delta_demo.py:paper_line
- def step_policy:577 - B704: advance one side under the one hedge policy (paper). Averages sit at fixed % from the first entry; the target is a step <- crypto_engine.py:Engine, crypto_engine.py:work_policy
- def pol_press:637 - B704: the owner's press on one side: hold / end_hold / cut / resume. Returns "" or why it was refused. <- crypto_engine.py:Engine, crypto_engine.py:apply_one
- def pol_view:668 - B704: what the phone shows for one side of the new rule <- crypto_engine.py:Engine, crypto_engine.py:state
- def track_cfg:698 <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:state, crypto_engine.py:work
- def side_margin:721 - B638: isolated margin of the open position; positions from before B638 get avg x qty / leverage. <- crypto_engine.py:Engine, crypto_engine.py:liq_price, crypto_engine.py:state, crypto_engine.py:step_policy
- def liq_price:729 - B638: price where this position's own (isolated) margin + running P&L falls to maintenance - like Delta isolated margin. <- crypto_engine.py:Engine, crypto_engine.py:pol_view, crypto_engine.py:state
- def roll_h1:738 - B700: the hours carried on from the 1-minute bars since the last download, so the running hour is always the real running hour and the one <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def h4_bars:761 - B693: 4-hour bars [t, o, h, l, c] from 1-hour bars; only bars that have closed and hold all four hours <- crypto_engine.py:Engine, crypto_engine.py:write_h4
- def side_net:779 - B627: true net of one side = wallet + running P&L - money put in; every fee, funding and slippage is already inside. <- crypto_engine.py:Engine, crypto_engine.py:pol_view, crypto_engine.py:state, delta_demo.py:Demo
- def ladder_need:784 - B625: wallet one side needs so a straight move of `move` % from the first entry, with every average that fits filled, does not <- crypto_engine.py:Engine, crypto_engine.py:state
- def ladder_levels:801 - Prices where each average triggers (if price walks straight there), plus the +-25 / +-35 % marks from the first entry. <- crypto_engine.py:Engine, crypto_engine.py:state
- def ctx_for:812 - What this side may do now. ln = (lean, conf, strong). <- crypto_engine.py:Engine, crypto_engine.py:work
- def pol_defaults:855 <- crypto_engine.py:pol_clean_side
- def pol_clean_side:862 - one side's numbers; anything odd falls back to the default (never raises). The switch starts OFF. <- crypto_engine.py:clean_policy, delta_demo.py:Demo, delta_demo.py:pol
- def clean_policy:884 <- crypto_engine.py:clean_settings
- def pol_levels:889 - % against (from the first entry) where each average sits, inside the stop band <- crypto_engine.py:pol_full_need, crypto_engine.py:pol_view, crypto_engine.py:step_policy, crypto_page.py:CryptoPanel
- def pol_tstep:895 <- crypto_engine.py:pol_target_pct
- def pol_target_pct:902 <- crypto_engine.py:pol_view, crypto_engine.py:step_policy, delta_demo.py:Demo, delta_demo.py:manage_pol
- def pol_at:906 <- crypto_engine.py:pol_full_need, crypto_engine.py:pol_hold_need, crypto_engine.py:pol_view, crypto_engine.py:step_policy
- def pol_against:910 <- crypto_engine.py:pol_view, crypto_engine.py:pol_warn_now, crypto_engine.py:step_policy, delta_demo.py:Demo
- def pol_target_price:914 <- crypto_engine.py:pol_view
- def pol_loss_at:918 - money lost if the whole position closes at px (positive = loss) <- crypto_engine.py:pol_full_need, crypto_engine.py:pol_hold_need, crypto_engine.py:pol_view, crypto_engine.py:step_policy
- def pol_hold_need:923 - money one side needs so a 65 % move from the first entry, with no more averages, does not liquidate (loss + maintenance) <- crypto_engine.py:pol_press, crypto_engine.py:pol_view, delta_demo.py:Demo, delta_demo.py:pol_cmd
- def pol_full_need:929 - money one side needs with every average of the band filled and the stop hit: margin + loss (what resting orders and a Cross account take) <- crypto_engine.py:pol_view
- def pol_week_lohi:941 - 7-day low and high from finished hourly bars before the running hour (None while fewer than 7 days are known) <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work_policy
- def pol_warn_now:950 <- crypto_engine.py:step_policy
- def pol_next_line:958 - one plain line: what happens next on this side <- crypto_engine.py:pol_view
- def _pol_p:971 <- crypto_engine.py:pol_next_line
- def _pol_f:977 <- crypto_engine.py:pol_next_line
- def walk:982 <- crypto_engine.py:Engine, crypto_engine.py:replay_gap, delta_demo_page.py:DemoPanel, delta_demo_page.py:page_text
- def http_json:990
- def mem_avail_mb:997 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop, crypto_engine.py:Engine, crypto_engine.py:once
- def rss_mb:1008 <- crypto_engine.py:Engine, crypto_engine.py:state
- def nse_hours:1019 <- crypto_engine.py:Engine, crypto_engine.py:once
- class Engine:1023 <- crypto_engine.py:main
- def note:1106 <- clone_signal_runner.py:fast_chain_lap, crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:apply_cmd
- def load_history:1110 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def poll_tickers:1132 <- crypto_engine.py:Engine, crypto_engine.py:once
- def write_h4:1169 - B700: only from hours that had ended when they were downloaded, never from a part of an hour <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def run_votes:1178 <- crypto_engine.py:Engine, crypto_engine.py:once
- def score_shadow:1210 - Each vote is judged 60 minutes later: right when the price moved >= 0.2 % its way. <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def shadow_add:1234 - B690: the shadow count per IST day and coin; a finished day goes whole to shadow-days.jsonl <- crypto_engine.py:Engine, crypto_engine.py:score_shadow
- def work:1247 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def pol_on:1289 <- crypto_engine.py:Engine, crypto_engine.py:work
- def work_policy:1292 - B704: the one hedge policy, per side. Opens only when the switch is ON, the coin's old-rule trade on that side is closed, <- crypto_engine.py:Engine, crypto_engine.py:work
- def gold_switch:1315 - B681 (owner 24 Dec "हाँ, दोनों कर दो"): gold moves ~1/3 of SOL; its own paper setting 5x / range 30 % / TP 1 % - applied once <- crypto_engine.py:Engine, crypto_engine.py:work
- def day_key:1337 <- crypto_engine.py:Engine, crypto_engine.py:day_pnl
- def day_pnl:1340 - B660: today's (IST) closed profit/loss of one coin's hedge bot ("mine") or auto bot ("auto"). <- crypto_engine.py:Engine, crypto_engine.py:day_hit, crypto_engine.py:log_closed, crypto_engine.py:state
- def day_hit:1346 <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work, crypto_engine.py:work_policy
- def rec_before:1353 <- crypto_engine.py:Engine, crypto_engine.py:work
- def rec_after:1356 - B690: every auto-bot-style trade gets a record: the votes and groups at entry, ADX/ATR, stop and target, best and worst price, <- crypto_engine.py:Engine, crypto_engine.py:work
- def rec_write:1374 <- crypto_engine.py:Engine, crypto_engine.py:log_closed
- def rec_signals:1387 - B690: a row each time a coin's 3-of-4 signal changes (votes, groups, ADX, ATR, price), and the price 1 h and 4 h later <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def log_closed:1418 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:work
- def funding:1435 - Funding at 05:30 / 13:30 / 21:30 IST (8-hourly): longs pay a positive rate, shorts receive it. <- crypto_engine.py:Engine, crypto_engine.py:once, delta_rules.py:Rules, delta_rules.py:paper_step
- def replay_gap:1451 - After a RAM pause: walk the missed 1-minute candles through the ladders (marked gap). <- crypto_engine.py:Engine, crypto_engine.py:once
- def apply_cmd:1474 <- crypto_engine.py:Engine, crypto_engine.py:once
- def apply_one:1486 <- crypto_engine.py:Engine, crypto_engine.py:apply_cmd
- def state:1527 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def save:1678 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def once:1691 <- crypto_engine.py:main
- def recent_group:1763 - B684: one method's list; gold and silver apart, because they have their own page (B681). <- crypto_engine.py:keep_recent, crypto_engine.py:seed_recent
- def keep_recent:1768 - B684 (owner's page of 24 Dec: the auto bot had 104 closed trades and an empty list): the newest `total` rows of all methods together plus <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:log_closed, crypto_engine.py:state
- def seed_recent:1780 - B684: once at start - a method with fewer than `per` rows in the short list gets its older ones from the end of the ledger (read only, line by line). <- crypto_engine.py:Engine, crypto_engine.py:__init__
- def trim_state:1807 - B636 (owner 20 Dec): keep one track's per-coin ladders (the one on the phone's screen); every track's totals, report lines and settings stay. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_state
- def report_lines:1832 - Coded lines for the one-button full report (CR / CX / CT / CF / CE). <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- def main:1858 <- clone_signal_runner.py:_run_marked
- def watchdog:1862

## backend/data_digest.py (239 lines) B553 (owner 13 Dec): data freshness line for the server report + a compact coded digest ("BK1 ...").
- def _json:30 <- data_digest.py:ages, data_digest.py:feed_line, data_digest.py:read, data_digest.py:write
- def _pct:37 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def ages:45 - Median / p90 ages (s) of F, O and candles over the boxes table, plus quote age, WS state, live count, sweep. <- data_digest.py:age_line, data_digest.py:line
- def _fmt:78 <- data_digest.py:age_line, data_digest.py:feed_line, data_digest.py:line, data_digest.py:mp
- def feed_stats:82 - B572: drops today, options connection, 09:10/09:14 check, live O use + match with the chain, volume surges. <- data_digest.py:ages, data_digest.py:feed_line
- def _pre_code:97 <- data_digest.py:feed_line, data_digest.py:line
- def one:98 <- data_digest.py:_pre_code, morning_pick.py:five_lines, morning_pick.py:report_lines, server_report.py:_ws2_line
- def feed_line:105 - B572: one Hindi line for the server report (feed drops, options connection, 09:10 check, live O). <- server_report.py:build
- def age_line:128 - One Hindi line for the server report. <- server_report.py:build
- def part:132 <- data_digest.py:age_line
- def _mem:142 <- data_digest.py:line
- def line:161 <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, data_digest.py:write, v3_inline_advice.py:avg_lines
- def mp:166 <- data_digest.py:line
- def key_line:206 <- data_digest.py:read
- def write:214 - Write digest.json: {"at","line","day":[one line per half hour of today]}. Never raises; returns the line or None. <- auto_bot.py:AutoBot, auto_bot.py:_bp_resolve, auto_bot.py:_jtick, auto_bot.py:_keep_record
- def read:236 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request

## backend/deep_record.py (170 lines) B551 (owner 12 Dec "जोड़ दें"): the deep record - RECORDS ONLY, never votes, never places or changes an order.
- def _clean:27 - JSON-safe copy: finite numbers, short strings, small lists / dicts (never a secret: callers pass market data only). <- deep_record.py:DeepRecord, deep_record.py:_clean, deep_record.py:write, dhan_totp_keeper.py:check_profile
- def leg_quote:44 - (ltp, oi, iv, bid, ask) of one contract from the stored ATM window, or None. Missing fields stay None (never invented). <- auto_bot.py:AutoBot, auto_bot.py:_blocked_prem, auto_bot.py:_bp_resolve, auto_bot.py:_deep_quote
- def votes_by_filter:59 - Each filter's own 5m vote: {"VWAP": 1, "RSI 14": -1, ...}. <- auto_bot.py:AutoBot, auto_bot.py:_one
- class DeepRecord:68 <- auto_bot.py:AutoBot, auto_bot.py:__init__, server_report.py:build
- def _path:79 <- deep_record.py:DeepRecord, deep_record.py:status_line, deep_record.py:write
- def write:82 <- auto_bot.py:AutoBot, auto_bot.py:_bp_resolve, auto_bot.py:_jtick, auto_bot.py:_keep_record
- def minute:104 - At most one k=p row per trade per minute. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _tidy:114 <- deep_record.py:DeepRecord, deep_record.py:write
- def status_line:144 <- main.py:app_main, main.py:update_body, server_report.py:build

## backend/delta_demo.py (1703 lines) B677 (owner 24 Dec "10x, 15%"): the SOL hedge on Delta Exchange India's TESTNET (the Demo account, play money). NOT real money.
uses: crypto_engine, re
- def key_problem:57 - B677: a Delta error about the key put in plain Hindi for the page; None when it is not about the key <- delta_demo.py:Demo, delta_demo.py:tick, delta_rules.py:Rules, delta_rules.py:demo
- def _fill_time:79 - B697: a fill's time in seconds from Delta's created_at (ISO text or microseconds); None when it cannot be read <- delta_demo.py:Demo, delta_demo.py:fix_old
- def trade_net:91 - B697: profit of one finished trade from that coin's own fills: sells - buys - commission (funding is not in fills and is left <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:manage
- def fills_fees:108 - B697: commission paid on the fills so far <- delta_demo.py:Demo, delta_demo.py:read_fees
- def mode_refusal:122 - B696: a refusal whose own words are about the margin mode (only such a refusal of the leverage call may be passed over) <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:open
- def lev_unsupported:128 - B698: Delta's bare code "unsupported" (seen on the leverage call in a portfolio account, 25 Dec); used only for that call <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:open
- def close_reason:136 - B697: why a trade closed, from which order did it - never from the sign of the profit. A fill that names our stop or TP order <- delta_demo.py:Demo, delta_demo.py:manage, main.py:app_main, main.py:server_away_section
- def est_net:162 - B697: a closed trade's profit when its fills cannot be read: from the last position and the price of the order that closed it, <- delta_demo.py:Demo, delta_demo.py:manage
- def _b36:180 <- delta_demo.py:Demo, delta_demo.py:coid
- class DeltaError:189 <- delta_demo.py:Client, delta_demo.py:__init__, delta_demo.py:request
- def _num:193 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def _pick:201 <- delta_demo.py:clean_settings, delta_demo.py:clean_side, main.py:_col, main.py:app_main
- def clean_side:209 <- delta_demo.py:clean_settings
- def clean_settings:217 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def clean_cmd:233 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def range_choices:240 - B682 (owner 24 Dec 15:09-15:10): a wider range on a running side, four ways, each with the money it needs. <- delta_demo.py:Demo, delta_demo.py:choices_for
- def finish:252 <- clone_replay.py:main, delta_demo.py:range_choices, main.py:app_main, main.py:check_clone_v2_connection
- def ladder:265 - the remaining averages n+1..n+count, spread evenly from the last level to the new stop (never past the price) <- delta_demo.py:range_choices
- def ladder_cap:324 - money one side locks when every average is filled (start + all averages), $ <- crypto_page.py:CryptoPanel, crypto_page.py:capital, crypto_page.py:coin_bot_box, crypto_page.py:side_line
- def step_pct:330 <- delta_demo.py:Demo, delta_demo.py:ladder_loss, delta_demo.py:level_price, delta_demo.py:paper_line
- def level_price:334 - price of average i (1..max) - each one step below (LONG) / above (SHORT) the one before, from the first entry <- delta_demo.py:Demo, delta_demo.py:avg_count, delta_demo.py:manage, delta_rules.py:PaperHedge
- def stop_price:340 <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:state, delta_rules.py:PaperHedge
- def plan_check:344 - the owner's numbers before a change: money for all averages, loss at the stop, liquidation distance, safe or not. <- delta_demo.py:Demo, delta_demo.py:state
- def ladder_loss:368 - B681: loss at the stop with the first entry and n averages filled (all when n is None), fees in - liquidation ignored, <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:may_open, delta_demo.py:need_total
- def plan_check_lev:386 <- delta_demo.py:plan_check
- def contracts:400 <- delta_demo.py:Demo, delta_demo.py:avg_count, delta_demo.py:manage, delta_demo.py:manage_pol
- def _round_tick:406 <- delta_demo.py:Demo, delta_demo.py:guard_orders, delta_demo.py:manage, delta_demo.py:manage_pol
- class Client:412 <- delta_demo.py:clients_from_env, delta_rules.py:Rules, delta_rules.py:__init__
- def ok:424 <- auto_bot.py:AutoBot, auto_bot.py:_fresh_bid, clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_keys
- def request:427 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, delta_demo.py:Client
- def product:460 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:tick, delta_rules.py:Rules
- def ticker:463 <- delta_demo.py:Demo, delta_demo.py:tick, delta_rules.py:Rules, delta_rules.py:demo
- def change_margin:466 - B681: add (or remove, negative) margin on the open isolated position - moves its liquidation price away. <- delta_demo.py:Demo, delta_demo.py:guard_orders
- def position:471 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def orders:478 <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_book, clone_v2_gateway.py:paper_cards
- def balance:482 <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:tick, delta_rules.py:Rules
- def fills:495 - B697: this coin's own fills since a time (seconds) - a trade's profit from them never moves when money is put in or taken out <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:trade_fills, delta_rules.py:Rules
- def margin_mode:500 - B696: the account's margin mode (isolated / cross / portfolio) if Delta's trading preferences tell it; None when they don't <- delta_demo.py:Demo, delta_demo.py:read_mode, delta_rules.py:Rules, delta_rules.py:demo
- def set_leverage:511 <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:open
- def place:514 <- delta_demo.py:Demo, delta_demo.py:send, delta_rules.py:Rules, delta_rules.py:adopt
- def cancel:526 <- auto_bot.py:AutoBot, auto_bot.py:_wait_flow, auto_bot.py:_wait_orders, delta_demo.py:Demo
- def cancel_all:529 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def _read:533 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def _write:541 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def _append:548 - B677: every closed trade is also added to an append-only day book (never trimmed, never overwritten) for the nightly backup <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:manage, delta_demo.py:paper_line
- def new_side_state:557 <- delta_demo.py:Demo, delta_demo.py:__init__
- class Demo:563 <- delta_demo.py:main, delta_rules.py:Rules, delta_rules.py:__init__
- def __init__:564 - B693: coin / staged / records let the rules service run its own ETH hedge with this same, tested order code; the SOL service <- clone_v2_gateway.py:QuotePriceBatch, clone_v2_gateway.py:__init__, dhan_feed.py:DhanCooldownError, dhan_feed.py:DhanLocalPacingError
- def note:611 <- clone_signal_runner.py:fast_chain_lap, crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:apply_cmd
- def cf:615 <- delta_demo.py:Demo, delta_demo.py:choices_for, delta_demo.py:cmp_step, delta_demo.py:manage
- def pol:618 - B704: the one hedge policy's numbers for this coin and side - the same ones the paper hedge page edits (one place to change <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:manage_pol, delta_demo.py:may_open
- def pol_plan:626 - money for the whole band and the loss at the stop, from a first entry, in Delta's whole contracts (B704: SOL's contract is one <- delta_demo.py:Demo, delta_demo.py:may_open, delta_demo.py:need_total, delta_demo.py:shared_short
- def pol_count:645 - how many averages the position holds under the new rule (first order + each level's placed contracts, in order) <- delta_demo.py:Demo, delta_demo.py:manage_pol
- def day_reset:660 <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:manage, delta_demo.py:tick
- def day_hit:665 <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work, crypto_engine.py:work_policy
- def total_hit:668 <- delta_demo.py:Demo, delta_demo.py:may_open, delta_demo.py:safety
- def need_total:671 <- delta_demo.py:Demo, delta_demo.py:may_open, delta_demo.py:state
- def real_row:674 - the real SOL row (price, funding, spread) from the paper engine's state file (shared feed) - for the record-only lines <- delta_demo.py:Demo, delta_demo.py:cmp_step, delta_demo.py:manage_pol, delta_demo.py:pol
- def real_px:692
- def take_cmd:697 <- delta_demo.py:Demo, delta_demo.py:tick, delta_rules.py:Rules, delta_rules.py:tick
- def do_cmd:707 <- delta_demo.py:Demo, delta_demo.py:take_cmd, delta_rules.py:Rules, delta_rules.py:take_cmd
- def pol_cmd:735 - B704: the owner's press on the new rule. "" = done, else why not (the page shows it). <- delta_demo.py:Demo, delta_demo.py:do_cmd
- def take_plan:773 - B682: the owner picked one way to widen a running side. D reduces FIRST (if that fails nothing else changes, the old stop <- delta_demo.py:Demo, delta_demo.py:do_cmd
- def choices_for:820 - B682: for an open side, every wider range with its four ways and their money (shown on the page) <- delta_demo.py:Demo, delta_demo.py:state, delta_demo.py:take_plan
- def close_side:834 - a manual close answers with the reason when it did not go through ("" = done) <- delta_demo.py:Demo, delta_demo.py:do_cmd, delta_demo.py:guard_orders, delta_demo.py:manage
- def warning:858 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_diagnostic, delta_demo.py:Demo, delta_demo.py:manage
- def coid:875 - B685 (24 Dec: Delta refused the second average with duplicate_client_order_id - every order had the same id per kind): <- delta_demo.py:Demo, delta_demo.py:send
- def send:882 - place one order with its own id; a reply 'duplicate id' means Delta may already have this very order (a retry): if an <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def drop:897 - B689: cancel one order; Delta saying it no longer has it (filled, or removed by Delta itself when a newer reduce-only <- delta_demo.py:Demo, delta_demo.py:guard_orders, delta_demo.py:manage, delta_demo.py:manage_pol
- def same_key:909 <- delta_demo.py:Demo, delta_demo.py:tick
- def manage:914 <- delta_demo.py:Demo, delta_demo.py:tick
- def manage_pol:1091 - B704: a side whose trade opened under the one hedge policy. Averages rest at fixed % from the first entry (equal size), the <- delta_demo.py:Demo, delta_demo.py:manage
- def guard_orders:1171 - the stop (whole position, before liquidation), the margin behind it and the take-profit - for both rules. False = stop here. <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:manage_pol
- def tp_check:1239 - B689: after a TP change read Delta's orders again: exactly one TP for the whole position - none left: place it once more <- delta_demo.py:Demo, delta_demo.py:guard_orders
- def stage_cf:1261 - B693: the running ladder with its added pairs: 2 more averages and the stop 2 steps further out per pair, same step <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:stage_up, delta_demo.py:state
- def stage_up:1269 - B693: the last average has filled - add the next pair, unless the day's loss limit is reached (then no pair, the stop stays <- delta_demo.py:Demo, delta_demo.py:manage
- def avg_count:1290 - how many averages the position size holds: the first order's contracts + each level's contracts, in order <- delta_demo.py:Demo, delta_demo.py:manage
- def trade_fills:1307 - B697: this trade's own fills since it opened; None when they cannot be read <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:read_fees
- def read_fees:1316 - B697: commission paid so far on the open trade, read from its fills at most once a minute <- delta_demo.py:Demo, delta_demo.py:tick
- def fix_old:1328 - B697, once per side: a trade booked from the wallet after money was moved in (from FIX_FROM) gets a correction record beside <- delta_demo.py:Demo, delta_demo.py:manage
- def shared_short:1370 - B696: in a cross or portfolio account a loss is paid from the whole account (no liquidation price of its own), so the account <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:may_open, delta_demo.py:stage_up
- def read_mode:1389 - B696: the account's margin mode, read at most every 10 minutes; a failed read leaves it as it was <- delta_demo.py:Demo, delta_demo.py:tick
- def may_open:1399 <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:demo_btc
- def paper_line:1439 - advance one record-only paper line on the real price: fees, half the live spread, and 8-hourly funding all counted <- delta_demo.py:Demo, delta_demo.py:cmp_step
- def cmp_step:1470 <- delta_demo.py:Demo, delta_demo.py:tick
- def tick:1486 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn, clone_signal_runner.py:main, delta_demo.py:main
- def state:1557 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def key_state:1629 - B685: none = no key saved; ok = Delta answered this key in the last 2 minutes; refused = Delta says no; wait = saved, no answer yet <- delta_demo.py:Demo, delta_demo.py:state
- def safety:1638 - B681: one line at the top - empty list = safe; else what is wrong, most urgent first <- delta_demo.py:Demo, delta_demo.py:state
- def p5_state:1661 <- delta_demo.py:Demo, delta_demo.py:state
- def save:1672 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def clients_from_env:1681 <- delta_demo.py:main
- def main:1690 <- clone_signal_runner.py:_run_marked

## backend/delta_rules.py (901 lines) B693 (owner 25 Dec "हाँ, बनाओ"): one rule per coin on the Delta TESTNET (the Demo account, play money), side by side. NOT real money.
uses: delta_demo
- def clean_settings:55 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def clean_cmd:64 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def trend_bar:72 - one completed 4-hour bar (the last of `bars`, oldest first, each [t, o, h, l, c]). Same steps as the study's rule3: first the <- delta_rules.py:PaperTrend, delta_rules.py:Rules, delta_rules.py:bars, delta_rules.py:demo_btc
- def h4_from_rows:104 - completed 4-hour bars from Delta candle rows (any order, dicts with time/open/high/low/close); the running bar is left out <- delta_rules.py:Rules, delta_rules.py:demo_btc
- def f3_signal:118 <- delta_rules.py:Rules, delta_rules.py:demo_gold
- def f3_dist:124 <- delta_rules.py:Rules, delta_rules.py:demo_gold
- def px_fresh:129 - B695: a price is fresh when its own age (crypto_engine writes 0 for a price seen this second) plus the age of the crypto <- delta_rules.py:Rules, delta_rules.py:demo_gold, delta_rules.py:paper_step
- class PaperHedge:143 - one coin, both sides always on, the Demo's own ladder maths (dd.level_price / stop_price): 10x, 10 %, TP 1.6 %, $10 first, <- delta_rules.py:Rules, delta_rules.py:paper_step, delta_rules.py:table
- def cf:154 <- delta_demo.py:Demo, delta_demo.py:choices_for, delta_demo.py:cmp_step, delta_demo.py:manage
- def net:163 <- delta_rules.py:Rules, delta_rules.py:table
- def step:172 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def funding:217 <- crypto_engine.py:Engine, crypto_engine.py:once, delta_rules.py:Rules, delta_rules.py:paper_step
- class PaperTrend:226 - the 4-hour rule on real 4-hour bars (paper engine's h4.json), $500 stake, fills at the next price seen, taker fees, funding <- delta_rules.py:Rules, delta_rules.py:paper_step, delta_rules.py:table
- def net:238 <- delta_rules.py:Rules, delta_rules.py:table
- def bars:241 <- delta_rules.py:Rules, delta_rules.py:paper_step
- def fill:248 <- delta_rules.py:Rules, delta_rules.py:paper_step, momentum_paper.py:day_job
- def funding:268 <- crypto_engine.py:Engine, crypto_engine.py:once, delta_rules.py:Rules, delta_rules.py:paper_step
- class Client:276 <- delta_demo.py:clients_from_env, delta_rules.py:Rules, delta_rules.py:__init__
- def fills:277 <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:trade_fills, delta_rules.py:Rules
- def candles4h:281 <- delta_rules.py:Rules, delta_rules.py:demo_btc
- def fills_net:287 - profit of a finished trade from Delta's own fills of that coin: sells - buys - commission (funding is not in fills) <- delta_rules.py:Rules, delta_rules.py:book
- def refused:301 - Delta said no to this order; its being down (5xx) or busy (429) is not a no <- delta_rules.py:Rules, delta_rules.py:close, delta_rules.py:set_stop
- class Rules:306 <- delta_rules.py:main
- def note:335 <- clone_signal_runner.py:fast_chain_lap, crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:apply_cmd
- def day:339 <- delta_rules.py:Rules, delta_rules.py:book, delta_rules.py:day_hit, delta_rules.py:tick
- def day_hit:346 <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work, crypto_engine.py:work_policy
- def rows:349 <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def h4:354 <- delta_rules.py:Rules, delta_rules.py:paper_step
- def take_cmd:365 <- delta_demo.py:Demo, delta_demo.py:tick, delta_rules.py:Rules, delta_rules.py:tick
- def do_cmd:375 <- delta_demo.py:Demo, delta_demo.py:take_cmd, delta_rules.py:Rules, delta_rules.py:take_cmd
- def pos:398
- def book:402 - the position is flat on Delta: count the trade from Delta's own fills of this coin since it opened <- delta_rules.py:Rules, delta_rules.py:close, delta_rules.py:settle
- def close:433 - B700: close FIRST (reduce only, so neither this order nor a stop that fires meanwhile can open the opposite side), read the position <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def target_off:464 - takes only the target (the reduce-only limit order) off Delta, never the stop; True when one was there. The page then says it is off <- delta_rules.py:Rules, delta_rules.py:close
- def guard:475 - B700: every loop, for an open trade: which stop does Delta really hold? The page shows that one; a missing stop goes back on at once <- delta_rules.py:Rules, delta_rules.py:settle
- def settle:508 - B700: what comes before any new decision in a loop. True = the loop goes on, False = nothing else this time <- delta_rules.py:Rules, delta_rules.py:demo_btc, delta_rules.py:demo_gold
- def open:534 - market in, then the stop at once (and the target for gold); a stop Delta refuses twice closes the position again <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def adopt:568 - a filled opening order becomes the open trade: the stop at once, then the target for gold <- delta_rules.py:Rules, delta_rules.py:open, delta_rules.py:settle
- def set_stop:587 - the new stop goes on first; only then the old one comes off - never a moment without a stop <- delta_rules.py:Rules, delta_rules.py:adopt, delta_rules.py:demo_btc, delta_rules.py:guard
- def f3cfg:614 <- delta_rules.py:Rules, delta_rules.py:demo_gold, delta_rules.py:open
- def may_open:621 <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:demo_btc
- def demo_btc:637
- def demo_gold:685
- def demo:721 <- delta_rules.py:Rules, delta_rules.py:tick
- def paper_step:749 <- delta_rules.py:Rules, delta_rules.py:tick
- def table:791 <- delta_rules.py:Rules, delta_rules.py:state, delta_rules_page.py:rows
- def tick:810 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn, clone_signal_runner.py:main, delta_demo.py:main
- def state:836 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def key_state_c:863 - B696: key C as the A/B keys show it: none, refused, ok (a signed call worked in the last 2 minutes) or wait <- delta_rules.py:Rules, delta_rules.py:state
- def save:872 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def keys_from_env:878 <- delta_rules.py:main
- def main:888 <- clone_signal_runner.py:_run_marked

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
- def _save:64 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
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

## backend/dhan_feed.py (688 lines) DhanHQ read-only adapter. Never submits trading orders or logs credentials.
uses: re
- def set_job:33 - Mark the current request/thread; returns a token for reset_job. <- clone_v2_gateway.py:_mark_dhan_job, clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one
- def reset_job:38 <- clone_v2_gateway.py:_mark_dhan_job, clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one
- def job:45
- def market_hours_ist:49 - 09:15-15:30 IST on a weekday (holidays are not checked: then nothing asks Dhan anyway). <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def _count_path:55 <- dhan_feed.py:_count_seed, dhan_feed.py:_state_path, dhan_feed.py:count
- def _count_seed:64 - B592 (owner 16 Dec, DH reset to 0 after the 10:17 update): today's counts from the saved file, so a restart keeps the day total. <- dhan_feed.py:count
- def note_chain_429:92 - B662: every chain 429 keeps its time, name, expiry and the exact gap to the previous chain send (last 12 of the day); never raises. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def count:105 - Add one call (or one 429) to today's count; never raises. why = (Dhan error code, gap bucket, candle-burst bucket) for a 429 (B648). <- auto_bot.py:delta_lines, backup_b676_patch.py:patch, backup_b677_patch.py:patch, backup_b681_patch.py:patch
- def lane_of:163 <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def error_code:167 - 'HTTP 502 DH-905': the status and Dhan's own code only; a body may hold anything, so just the known code shapes are taken. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def _state_path:182 <- dhan_feed.py:note_answer
- def note_answer:187 - One finished Dhan call: kind '' = a good answer, down = Dhan's side (5xx, no connection, broken answer), refused = Dhan says no (4xx), <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def state_verdict:234 - None = Dhan answers (or nothing was asked lately), else {"kind","code","since","ok"}: the price lane fails, or both candles and chains do. <- clone_v2_gateway.py:conn_status, clone_v2_gateway.py:create_app, server_report.py:_dhan_verdict
- def state_read:248 <- clone_v2_gateway.py:conn_status, clone_v2_gateway.py:create_app, server_report.py:_dhan_verdict
- def verdict_words:257 - Hindi, one short sentence for Home, the report and the Doctor. <- clone_v2_gateway.py:conn_status, clone_v2_gateway.py:create_app, server_report.py:_dhan_verdict
- class RejectDhanRedirect:268 - Never forward the Dhan access-token/client-id headers to a redirect. <- dhan_feed.py:direct_dhan_https_opener, test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def redirect_request:270 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def direct_dhan_https_opener:274 - TLS-verified, direct Dhan API transport; ignore proxy variables. <- dhan_feed.py:DhanFeed, dhan_feed.py:__init__, test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- class DhanFeedError:280 <- dhan_feed.py:DhanFeed, dhan_feed.py:__init__, dhan_feed.py:_batch_market_quote, dhan_feed.py:_post
- class DhanRateLimitError:284 - Provider throttled requests; callers must not retry immediately. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanLocalPacingError:288 - Local option pacing, not an upstream quota rejection. <- dhan_feed.py:DhanFeed, dhan_feed.py:_option_slot
- class DhanCooldownError:295 - An already-active quota cooldown; do not extend it on each caller. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanPhoneBlocked:302 - B603: in market hours a phone request is answered from the server's bank, never by a new Dhan call. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanUpstreamError:307 - Allowlisted upstream classification; never store raw HTTP/body/token. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- def safe_detail:323 - Short diagnostic for the owner: keeps codes and words, drops anything that looks like a token or a long id. <- dhan_feed.py:DhanUpstreamError, dhan_feed.py:__init__
- def _error_fields:332 - errorCode/errorMessage/errorType from a Dhan error body; '' when it is not JSON. <- dhan_feed.py:DhanFeed, dhan_feed.py:_post
- class DhanFeed:343 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:provider, server.py:create_app, server.py:dhan_index_ltp_batch
- def urgent_quote:381 - B352: same read-only quote call, but it is not refused by the shared 30 s cooldown and a 429 on it does not extend that cooldown.
- def _post:393 <- dhan_feed.py:DhanFeed, dhan_feed.py:_batch_market_quote, dhan_feed.py:historical, dhan_feed.py:intraday
- def batch_ltp:528 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one, dhan_feed.py:DhanFeed, dhan_feed.py:ltp
- def batch_quote:531 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_eq_quotes, clone_v2_gateway.py:paper_poll_once, dhan_feed.py:DhanFeed
- def _batch_market_quote:534 - Fetch multiple instruments in one read-only request. <- dhan_feed.py:DhanFeed, dhan_feed.py:batch_ltp, dhan_feed.py:batch_quote
- def ltp:574 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context, server.py:create_app, server.py:dhan_ltp
- def intraday:577 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def historical:582 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_daily, clone_v2_gateway.py:market_eq_daily
- def _option_slot:593 - B553: reserve the next 1-per-3 s option slot and wait for it (outside the lock) when it is <= 3.5 s away. <- dhan_feed.py:DhanFeed, dhan_feed.py:option_chain, dhan_feed.py:option_expiries
- def _option_done:623 <- dhan_feed.py:DhanFeed, dhan_feed.py:option_chain, dhan_feed.py:option_expiries
- def option_expiries:628 - Read-only broker-listed expiry dates, not guessed calendar expiries. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_expiries, server.py:create_app, server.py:dhan_option_expiries
- def option_chain:656 - Read-only Dhan option-chain request; no broker fallback or order routing. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_chain, server.py:create_app, server.py:dhan_option_chain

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
- def _read:159 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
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

## backend/dhan_ws.py (562 lines) B440: Dhan Live Market Feed (WebSocket v2) - tick prices pushed by Dhan, no polling, no 429.
uses: v3_equity_session_calendar
- def conn_slot:47 - True (and counted) when one more connect attempt fits the shared per-minute budget. <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def parse_packets:59 - Parse one binary WebSocket message (one or more Dhan packets) into `store`; returns the number of packets read. <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def delta_tick:121 - B608 (owner 17 Dec, shadow only): classify the volume traded since the last full packet as buy (price at/above the previous ask) <- dhan_ws.py:parse_packets
- def delta_view:163 - B608: {"lean": +1/-1/0, "d5": delta of the last `mins` minutes (whole ones + the current), "v5": their volume, "cum": day delta} <- clone_v2_gateway.py:auto_delta, clone_v2_gateway.py:create_app
- def _set_px:181 <- dhan_ws.py:parse_packets
- class FeedDisconnect:191 <- dhan_ws.py:LiveFeed, dhan_ws.py:WS, dhan_ws.py:__init__, dhan_ws.py:_read
- class WS:196 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _read:218 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def send:227 <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def recv:243 - Next data message (bytes or str). Answers pings itself; raises FeedDisconnect on close. <- dhan_ws.py:LiveFeed, dhan_ws.py:WS, dhan_ws.py:__init__, dhan_ws.py:_read
- def close:272 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def _holiday:290 <- dhan_ws.py:core_hours, dhan_ws.py:market_hours
- def market_hours:294 <- dhan_ws.py:LiveFeed, dhan_ws.py:_note_down, dhan_ws.py:_run
- def core_hours:300 - 09:15-15:30 IST on a weekday: the part of the day when a 10 s silence means the feed is broken. <- clone_v2_gateway.py:conn_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line, dhan_ws.py:LiveFeed
- def silence_limit:307 <- dhan_ws.py:LiveFeed, dhan_ws.py:_silence
- def stale_subs:311 - B572: subscribed contracts with no tick for `age` s (or none since they were subscribed `age` s ago), oldest first, at most `cap`. <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- class LiveFeed:324 - wants() -> iterable of (seg, sid) to keep subscribed; creds() -> (client_id, token). <- clone_v2_gateway.py:create_app
- def reconnect:343 - B572: ask the loop to drop and re-open the connection (the 09:10-09:14 check uses it); never blocks. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_preopen_check
- def fresh:348 - Last price of one instrument if it arrived within max_age seconds, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_px, clone_v2_gateway.py:ws_px_live, v3_server_desk.py:super_five_rows
- def row:355 <- clone_v2_gateway.py:bank_px, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:leg_age
- def take_low:359 - B651: (lowest tick, since when) of one instrument since the previous call; the window restarts at the last price.
- def status:368 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def start:379 <- backup_b676_patch.py:patch, clone_signal_runner.py:main, clone_signal_runner.py:stock_refresh_bg, clone_v2_gateway.py:_loop
- def _off:384 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _silence:387 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _subscribe:390 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _prune:403 - B603 (owner 17 Dec): an instrument no longer wanted for UNSUB_HOLD_S (5 min) is unsubscribed and its row dropped, so the <- dhan_ws.py:LiveFeed, dhan_ws.py:_run, history_bank.py:HistoryBank, history_bank.py:tick
- def _resubscribe:437 - B572: unsubscribe + subscribe again the given (already subscribed) contracts so Dhan sends them afresh. <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _note_down:451 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _note_up:456 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run
- def _run:465 <- morning_pick.py:MorningBot, morning_pick.py:_after
- def snapshot:554 - Small JSON for the runner / report: status + every fresh row. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build

## backend/filter18.py (193 lines) B299 '18 फ़िल्टर' lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five/scanner code).
uses: oi_lock
- def _num:30 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def _sign:34 <- filter18.py:compute
- def sessions:38 - -> (today_bars_up_to_now, prev_session_bars) from [t,o,h,l,c,v] 1m bars (t = epoch seconds). <- filter18.py:compute
- def levels:50 <- filter18.py:compute, main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot
- def compute:58 - -> dict of indicator votes + totals. Every vote is +1 / -1 / 0 or None (no data). <- filter18.py:Filter18Lock, filter18.py:update
- class Filter18Lock:117 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, server_report.py:build
- def _blank:126 <- filter18.py:Filter18Lock, filter18.py:update, oi_lock.py:OiLock, oi_lock.py:update
- def _load:129 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _write:139 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def update:149 - Call after each chain reading. Returns True when `name` was locked now. <- analysis_reports.py:presentation_result, auto_bot.py:AutoBot, auto_bot.py:_day_stop, auto_bot.py:_keep_record
- def snapshot:178 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build
- def score:183 - -> (hits, total): locks with a lean whose close moved the same way as the lock price. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, oi_lock.py:summary_lines

## backend/filter_lab.py (229 lines) B318 filter lab (shadow mode, never trades, never changes the phone's 17 filters).
- def category_agreement:26 - votes = [[name, vote], ...]. Returns (direction +1/-1/0, categories agreeing, {category: +1/-1/0}). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def _day:48 <- filter_lab.py:Lab, filter_lab.py:orb_vote, filter_lab.py:pdhl_vote, filter_lab.py:step
- def orb_vote:52 - +1 / -1 when price is beyond the first 15-minute range of today, 0 inside it, None before 09:30 or without data. <- filter_lab.py:Lab, filter_lab.py:step
- def pdhl_vote:65 - +1 above the previous trading day's high, -1 below its low, 0 between; None without a previous day. <- filter_lab.py:Lab, filter_lab.py:step
- def resample5:80 <- filter_lab.py:Lab, filter_lab.py:step
- def adx:95 - Wilder ADX on 5m bars; None with fewer than 2n+1 bars. <- crypto_engine.py:votes, filter_lab.py:Lab, filter_lab.py:step
- def wilder:107 <- filter_lab.py:adx
- class Lab:131 <- server_report.py:build
- def save:144 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def step:155 - Record one sample (at most one per name per 5 minutes) and resolve old ones. votes5 = [[filter, vote], ...]. <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def resolve:181 <- filter_lab.py:Lab, filter_lab.py:step, main.py:app_main, main.py:dashboard_hist_agreement
- def summary:195 - Per filter: directional votes, hits, hit-rate; plus the 4-category gate and an ADX split. Plain Hindi lines. <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report

## backend/futures_context.py (59 lines) Strict, no-network Futures contract + Dhan LTP context adapter.
- def select_verified_future:11 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context
- def normalize_futures_ltp:40 - Return only source LTP context; no invented OI, volume, direction. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_futures_context

## backend/history_bank.py (199 lines) B297 history bank (server only; pure Python + gzip files; reads the runner's own private files, never calls Dhan, never places an order).
- def _read:27 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def _atomic:35 <- history_bank.py:HistoryBank, history_bank.py:_save_candles, history_bank.py:tick, oi_timeline.py:OiTimeline
- def _compact_boxes:51 <- history_bank.py:HistoryBank, history_bank.py:tick
- def _compact_chains:70 <- history_bank.py:HistoryBank, history_bank.py:tick
- def _compact_scanner:87 <- history_bank.py:HistoryBank, history_bank.py:tick
- class HistoryBank:96 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_history_bank, server_report.py:build
- def day_path:103 <- history_bank.py:HistoryBank, history_bank.py:_prune, history_bank.py:get, history_bank.py:tick
- def candle_path:106 <- history_bank.py:HistoryBank, history_bank.py:_prune, history_bank.py:_save_candles, history_bank.py:get
- def tick:109 - Write every slot that is due and not yet written today. Returns the list of slot keys written. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn, clone_signal_runner.py:main, delta_demo.py:main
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

## backend/market_flow.py (982 lines) B401: "पैसा कहाँ लगा" recorder (shadow only, read-only; never trades).
uses: re
- def _num:21 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def window_money:25 - (call_money, put_money, call_oi, put_oi) over the centre seven strikes; None when the window is missing. <- market_flow.py:make_row
- def make_row:51 <- market_flow.py:Recorder, market_flow.py:tick
- def strike_window:69 - Compact per-strike copy of the centre (2*half+1) strikes: [strike, call OI, call price, put OI, put price]. The window slides with the price, <- market_flow.py:make_row
- def _common:88 - Call/put OI and money summed over the strikes present in BOTH rows (None when fewer than 3 are shared); falls back to the stored sums for rows without a window. <- market_flow.py:flow
- def append:110 - Append rows; trim the file to the last KEEP_LINES lines about once an hour. <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:quality_check, analysis_reports.py:complete_filter_rows, app_prefs.py:_value
- def archive_days:138 - Copy the recorder rows of every FINISHED day (before today, or today after 15:31 IST) into arch_dir/YYYY-MM-DD.jsonl.gz, once. Old files beyond ARCHIVE_KEEP_DAY <- clone_signal_runner.py:box_publish
- def load_archive:187 - {day 'YYYY-MM-DD': {name: [rows oldest first]}} from the archive files (empty when there are none). <- sim_bot.py:World, sim_bot.py:__init__
- def load:211 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def _at:226 - Latest row at or before t. <- market_flow.py:flow, market_flow.py:outcomes
- def side_state:245 - One option side over the span -> score for 'money goes UP' (+) or DOWN (-), and a plain label. <- market_flow.py:flow
- def flow:268 - The money verdict for one name. Futures are the master (price + open interest), the option window is the map. <- auto_bot.py:AutoBot, auto_bot.py:_flow, clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app
- def trade_view:296 - Verdict seen from a trade of direction d (+1 CE / long, -1 PE): FAVOUR (>=2), ADVERSE (<=-2), else NEUTRAL; s = signed score. <- auto_bot.py:AutoBot, auto_bot.py:_flow, clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app
- def _rc_match:313 <- market_flow.py:recent
- def _rc_add:320 <- market_flow.py:recent
- def recent:333 - Rows of one name (last ~30 min) from the recorder file. <- clone_v2_gateway.py:auto_flow, clone_v2_gateway.py:create_app
- def outcomes:382 - Hit rate of the verdict: share of BULL/BEAR calls where price went that way over the next `horizon` seconds. <- market_flow.py:report_lines
- def by_name:409 - B661: (name, rows) one name at a time. The whole 24 MB recorder file as dicts took +200 MB on the 945 MB server each time a report was built; <- market_flow.py:report_lines
- def report_lines:437 <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- class Recorder:466
- def tick:471 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn, clone_signal_runner.py:main, delta_demo.py:main
- def due:488 - Names whose last refresh is older than `age` seconds (oldest first, at most `limit`). `last` maps name -> last refresh time (missing = never). <- clone_signal_runner.py:move_study_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- def write_priority:495 - The bot tells the data runner which names matter right now: names with an open / waiting trade ('open') and the chosen shortlist ('pool'). <- clone_v2_gateway.py:auto_priority, clone_v2_gateway.py:create_app
- def read_batch:504 - B442: the batch of other shares the bot compares next ([] when none / old file). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh, clone_v2_gateway.py:create_app
- def read_priority:515 <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh, clone_v2_gateway.py:create_app
- def write_want:530 - Add one name to the want list (older wants are dropped). Never raises. <- clone_v2_gateway.py:auto_want, clone_v2_gateway.py:create_app
- def read_want:548 - name -> asked-at, only wants younger than max_age (newest first order not guaranteed). <- clone_signal_runner.py:oi_loop, clone_signal_runner.py:order_lane_loop
- def live_state:564 - samples = [(t, price, oi)...] oldest first. -> {"t","px","oi"} plus "buildup","fo" when a baseline 6-20 min old exists and both moved enough. <- market_flow.py:LiveFut, market_flow.py:flush
- class LiveFut:584 - Keeps a short ring of (time, futures price, OI) per name and publishes the current state of every name to fut-live.json (at most every 5 s). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_fut_take, clone_v2_gateway.py:paper_fast_once
- def add:592 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:bank_fetch
- def flush:607 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def read_live:625 - name -> live state, only for names whose last sample is younger than max_age seconds. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- class TickBars:639 - Per name: the bar of the running minute from tick prices and the day's running volume; closed minutes kept (last 20). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:tick_bars_feed
- def add:651 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:bank_fetch
- def _close:677 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:pol_press, crypto_engine.py:step_filter
- def roll:691 - Close the bars of names that had no tick since their minute ended. <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:gap, market_flow.py:TickBars, market_flow.py:flush
- def flush:699 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def read_tick_bars:713 - name -> closed tick bars, only when the file itself is fresh (the feed is running). <- clone_signal_runner.py:box_fetch_loop
- def merge_tick_bars:724 - API bars up to the first tick bar, then the tick bars. None when the tick bars do not reach the last closed minute <- clone_signal_runner.py:tick_candles_use
- def atm_window_pairs:752 - 2*half+1 (default 7) listed strikes centred on the one nearest `spot`: (atm, [(strike, (seg, sid) CE, (seg, sid) PE), ...]) or None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:opt_window_refresh, clone_v2_gateway.py:slow_window_refresh
- def live_oi_entry:769 - window = (atm, pairs) from atm_window_pairs; row(seg, sid) -> feed row. Every leg needs OI, previous-day OI and a premium, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def live_o_metrics:799 - The chain-shaped metrics window_oi_change reads. <- clone_signal_runner.py:box_publish
- def live_o_on:804 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_loop
- def write_live_oi:808 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def read_json:815 <- clone_signal_runner.py:box_publish, market_flow.py:read_live_oi, morning_pick.py:EveningJob, morning_pick.py:MorningBot
- def live_oi_rows:823 <- clone_signal_runner.py:box_publish, market_flow.py:read_live_oi
- def read_live_oi:830 - name -> entry (with its "exp"), only for entries younger than max_age seconds. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_loop
- def prev_oi_read:835 - B662: name -> entry, only the ones saved FOR this day (the closing OI of the trading day before it). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_write
- def prev_oi_of:844 - B662: a prev_oi(strike, side) reader for live_oi_entry; it answers None for another expiry or a strike that was not saved. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_write
- def get:848 <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:agreement_detail, analysis_quality.py:candle_provenance_diagnostic, analysis_reports.py:AnalysisAudit
- def closing_oi:855 - B662: {strike: [CE OI, PE OI]} of a chain fetched while the market is closed. The chain's own "oi" is the closing OI; when Dhan has already <- clone_signal_runner.py:slow_pass_turn
- def prev_oi_check:873 - B662: how the OI we saved in the evening compares with Dhan's own previous_oi of the next day: (legs compared, legs within 1%, largest gap %). <- clone_signal_runner.py:prev_oi_verify
- class SurgeRec:893 - ATM option volume per minute per name; a minute whose volume is >= SURGE_MULT x the average of the earlier minutes <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def add:904 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:bank_fetch
- class LiveOCompare:943 - Runner side: each new chain O lean is compared with the live O lean of the same name at that moment (same side?). <- clone_signal_runner.py:box_publish
- def add:949 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:bank_fetch
- def tick_bar_compare:962 - B603 item 12 (shadow check of the B564 tick candles): closed tick bars vs REST candles of the same minute (rows [epoch, o, h, l, c, ...]). <- server_report.py:_kc_line

## backend/momentum_paper.py (455 lines) Momentum shares, PAPER ONLY (owner 23 Dec "कैश में शेयर खरीद के और वेट करके"): the 20 strongest of the 500 most traded NSE shares, equal money each, changed fou
- def ist_day:58 <- clone_signal_runner.py:MomentumIO, clone_signal_runner.py:nifty, momentum_paper.py:day_job, momentum_paper.py:with_today
- def shares_from_master:62 - Dhan's contract list, line by line -> (all share rows on NSE, {security id: symbol} of the EQ series without funds). <- clone_signal_runner.py:MomentumIO, clone_signal_runner.py:shares
- def preselect:82 - {sid: [price, volume, ...]} -> the n security ids with the most money traded today. <- momentum_paper.py:day_job
- def metrics:89 - One share's daily bars [[ts,o,h,l,c,v],...] + the index's session dates -> {"m6","m12","vol","med","px"} or {"no": reason}. <- momentum_paper.py:ask, momentum_paper.py:day_job
- def _z:125 <- momentum_paper.py:rank
- def rank:131 - [{"sid","sym","m6","m12","vol","med","px"}] -> the `top` most traded, strongest first, with "score". <- momentum_paper.py:day_job
- def choose:142 - Held shares still within the first `keep` stay (best first); free places go to the strongest shares that one slot can pay for. <- main.py:app_main, main.py:build, main.py:oi_lock_card, momentum_paper.py:day_job
- def new_state:150 <- momentum_paper.py:day_job
- def value:155 <- main.py:app_main, main.py:option_chain_preview, momentum_paper.py:day_job, momentum_paper.py:fill
- def fill:159 - Carry out the waiting list at today's close: sell what left the list, then buy whole shares, then use what is left for one more share where <- delta_rules.py:Rules, delta_rules.py:paper_step, momentum_paper.py:day_job
- def buy:180 <- momentum_paper.py:fill
- def mark:207 - New closes into the holdings and one point on the value line. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, momentum_paper.py:day_job
- def scan_due:236 - First list at once; then on the last trading evening of March, June, September and December (or the first evening after it when that one was missed). <- momentum_paper.py:day_job
- def next_change:253 - Month of the next look at the list, "2027-03". <- momentum_paper.py:view
- def look_due:263 - The other month ends: the list is read again only to show which shares have dropped out of the first KEEP; nothing is bought or sold. <- momentum_paper.py:day_job
- def view:274 - What the phone card needs, small (~5 KB). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip, clone_v2_gateway.py:morning_status, clone_v2_gateway.py:paper_cards
- def path:299 <- momentum_paper.py:load, momentum_paper.py:save, morning_pick.py:MorningBot, morning_pick.py:_finish
- def load:303 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def save:312 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def quiet:323 - Work only on weekdays 16:20-23:00 IST. <- clone_signal_runner.py:momentum_loop, momentum_paper.py:day_job
- def split_factor:329 - Dhan's daily list is adjusted for splits and bonuses: the close we stored on `day` against the same day's close read now gives the factor. <- momentum_paper.py:day_job
- def with_today:338 - Dhan's daily list can lack today's bar in the evening: today's quote [price, volume, open, high, low] stands in for it. <- clone_signal_runner.py:MomentumIO, clone_signal_runner.py:nifty, momentum_paper.py:ask, momentum_paper.py:day_job
- def day_job:349 - One evening step. io: nifty() -> [[ts,o,h,l,c,v]], next_day(day) -> iso, shares() -> (seen, {sid: sym}), quotes([sid]) -> {sid: [price, volume, open, high, low] <- clone_signal_runner.py:momentum_loop
- def ask:401 - One share's history into the scan; False when it did not come. <- crypto_page.py:CryptoPanel, crypto_page.py:paint, momentum_paper.py:day_job

## backend/morning_pick.py (1081 lines) B667 (owner 23 Dec 2026 "पहले दो बनाओ"): the 09:31 morning version (PAPER ONLY) and the hedge RECORD.
- def _env:24
- def ist:64 <- auto_bot.py:AutoBot, auto_bot.py:board, clone_signal_runner.py:durability, morning_pick.py:EveningJob
- def day_of:68 <- clone_v2_gateway.py:auto_night_inputs, clone_v2_gateway.py:create_app, morning_pick.py:EveningJob, morning_pick.py:FiveBot
- def minute_of:72 <- morning_pick.py:EveningJob, morning_pick.py:MorningBot, morning_pick.py:daily_with_today, morning_pick.py:days_for
- def at_minute:77 <- morning_pick.py:MorningBot, morning_pick.py:_measure, morning_pick.py:_run, morning_pick.py:daily_with_today
- def num:82 <- auto_bot.py:premium_strength, main.py:app_main, main.py:capital_values, main.py:paper_edit_dialog
- def read_json:86 <- clone_signal_runner.py:box_publish, market_flow.py:read_live_oi, morning_pick.py:EveningJob, morning_pick.py:MorningBot
- def write_json:95 <- morning_pick.py:EveningJob, morning_pick.py:MorningBot, morning_pick.py:freeze_ready, morning_pick.py:note_spread
- def first16:103 - (volume, open, close, bars) of 09:15-09:30 of `day` from 1-minute bars [t,o,h,l,c,v]; None when fewer than 12 of the 16 bars are there. <- morning_pick.py:EveningJob, morning_pick.py:build_ready, morning_pick.py:volumes
- def vol_add:116 - One day's first-16-minute volume into the book {name: {day: volume}}; the newest 40 days stay. <- morning_pick.py:EveningJob, morning_pick.py:volumes
- def vol_base:127 - (average of the last 20 days before `before`, how many days) - (None, n) with fewer than 10 days. <- morning_pick.py:build_ready
- def daily_with_today:134 - The daily bars with `day` added from its own 1-minute bars when Dhan's daily answer does not have it yet (seen every evening 9-22 Dec: the <- clone_v2_gateway.py:auto_night_inputs, clone_v2_gateway.py:create_app, morning_pick.py:build_ready, morning_pick.py:score_day
- def move15:146 <- morning_pick.py:build_ready
- def pick_expiry:156 - The nearest expiry with more than ROLL_DAYS calendar days left; the last listed one if none has (then the caller sees the few days left). <- morning_pick.py:MorningBot, morning_pick.py:_legs, morning_pick.py:build_ready
- def contracts_of:166 - {"BSE|2026-12-29|2500|CE": [seg, sid, lot]} -> {name: {expiry: {strike: lot}}} in one pass. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_chain, morning_pick.py:build_ready
- def workdays:179 - Mondays to Fridays after `a`, up to and including `b` (iso dates). <- morning_pick.py:lot_cost
- def lot_cost:185 - (rupees of one ATM lot, estimated?) from the evening chain. The chain is of the nearest expiry; for another one the premium grows with the <- morning_pick.py:build_ready
- def build_ready:217 - The evening list for `for_day` from data up to `data_day` only. Every name gets a row; ok = False carries the reasons. <- morning_pick.py:EveningJob, morning_pick.py:turn
- def freeze_ready:260 - Writes the list once. A list for a day that has already opened is never written or changed; an incomplete one may be made again before 08:58. <- morning_pick.py:EveningJob, morning_pick.py:turn
- def score_day:285 - Report card of the list made BEFORE `day`: how far its five moved that day against the other ready names. Reads only the frozen file of that <- morning_pick.py:EveningJob, morning_pick.py:turn
- class EveningJob:313 - The runner's evening work, one look a minute. deps: bars() | daily() | chains() | contracts() | fetch(name, lo, hi) | history (HistoryBank or None) <- clone_signal_runner.py:morning_ready_loop
- def days_for:322 - (data day, day of the list) or None while the list is not due: 19:10 of a trading day to 08:58 of the next one, all day on holidays. <- morning_pick.py:EveningJob, morning_pick.py:turn
- def volumes:339 - The book of first-16-minute volumes: today from the live bars, older days from the saved day files, a name that still has fewer than 20 days <- morning_pick.py:EveningJob, morning_pick.py:turn
- def turn:386 <- clone_signal_runner.py:morning_ready_loop
- def quote_ok:415 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, morning_pick.py:MorningBot
- def spread_pct:419 <- morning_pick.py:MorningBot, morning_pick.py:_try
- def sell_px:423 - What a sale gets now: the bid; the last price when there is no believable bid. <- morning_pick.py:MorningBot, morning_pick.py:_marks
- def buy_px:433 <- morning_pick.py:MorningBot, morning_pick.py:_marks
- def choose:442 - [(name, side, None or why it is only recorded)] - the biggest move first, at most MAX_PICKS trades, at most SIDE_MAX on one side. <- main.py:app_main, main.py:build, main.py:oi_lock_card, momentum_paper.py:day_job
- class MorningBot:467 - deps (functions): stock(name) -> {"ltp","vol","open","t"} | chain(name) -> {expiry: [strikes]} | contract(name, exp, strike, side) -> {"seg","sid","lot"} <- clone_v2_gateway.py:create_app
- def path:493 <- momentum_paper.py:load, momentum_paper.py:save, morning_pick.py:MorningBot, morning_pick.py:_finish
- def _keep:496 - B676: append-only lines (one JSON a line) - what is written here is never cut or rewritten. <- morning_pick.py:MorningBot, morning_pick.py:_run, morning_pick.py:note_spread
- def save:507 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def load_ready:512 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:load_ready, morning_pick.py:set_skip
- def set_skip:525 - The owner takes one name off the list of the coming morning (or puts it back). No effect once that morning's picks are made. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip
- def note_spread:540 - The usual gap between bid and ask of a name's ATM options during the day (from the live windows the gateway has anyway). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def step:558 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def _names:576 <- morning_pick.py:MorningBot, morning_pick.py:_before
- def _before:579 <- morning_pick.py:MorningBot, morning_pick.py:step
- def _vols:624 <- morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:_before
- def _measure:632 - name -> {"x": volume against its own average, "mv": % since the day's open, "px"}; "no" says what was missing. <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_before
- def _legs:655 - Fills the option to buy (ATM) and the one the hedge record sells (two strikes further out) and asks for both on the live feed. <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_before, morning_pick.py:_try
- def _try:675 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:_try
- def _second:710 - The stopped name once more, as a record: no paper position, not in the bot's result. <- morning_pick.py:MorningBot, morning_pick.py:_after
- def _after:725 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:step
- def _hedge_in:750 <- morning_pick.py:MorningBot, morning_pick.py:_run
- def _marks:761 - (sale price, net if sold now, buy-back price of the sold leg, net of the hedged pair) - after costs. <- morning_pick.py:MorningBot, morning_pick.py:_hold, morning_pick.py:_run
- def _run:775 <- morning_pick.py:MorningBot, morning_pick.py:_after
- def _hold:828 <- morning_pick.py:MorningBot, morning_pick.py:_after
- def _finish:835 - The day's record: every ready name at 09:31 and where it stood at 15:14, picked or not - so the rule can be checked on days nobody had seen. <- morning_pick.py:MorningBot, morning_pick.py:_after
- def check:854 - The first check the owner was promised: after 60 real paper trades an average worse than -8% of the money stops new ones (records go on). <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def _stat:861 <- morning_pick.py:MorningBot, morning_pick.py:today, morning_pick.py:totals
- def totals:870 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:block, morning_pick.py:view
- def today:881 - The 09:31 version's own trades of the day (running ones at their price now) and since the start, for the table beside the old bot. <- dhan_feed.py:DhanFeed, dhan_feed.py:option_chain, dhan_feed.py:option_expiries, morning_pick.py:FiveBot
- def both:888 - {"m": the 09:31 version, "o": the old bot, "r": the old bot's trades the other way round, "b": trades its direction rule stopped, "w": its trades with a 15% sto <- morning_pick.py:MorningBot, morning_pick.py:view, v3_morning_page.py:Page, v3_morning_page.py:home
- def _show:896 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:block, morning_pick.py:view
- def view:905 - Everything the phone shows (rides along with the cards it already fetches). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip, clone_v2_gateway.py:morning_status, clone_v2_gateway.py:paper_cards
- class FiveBot:932 - B675 (owner 24 Dec "5 शेयर चुनेंगे जिसमें सबसे ज़्यादा हो और उसी में अपना वो ट्रेड करे"): five shares EVERY day, PAPER ONLY - at 09:31 the five with the most <- clone_v2_gateway.py:create_app
- def load_ready:949 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:load_ready, morning_pick.py:set_skip
- def check:952 <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def _rank:955 - ([[name, x, % since the open]] most volume first, every share with clean data; [[name, x, why]] the ones left out). <- morning_pick.py:FiveBot, morning_pick.py:_before
- def _before:968 <- morning_pick.py:MorningBot, morning_pick.py:step
- def _add:995 <- active_symbol_budget.py:plan_active_symbols, morning_pick.py:FiveBot, morning_pick.py:_after, morning_pick.py:_before
- def _try:1004 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:_try
- def _after:1009 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:step
- def block:1018 - Its part of the phone's page. <- morning_pick.py:MorningBot, morning_pick.py:view
- def report_lines:1035 - M9 = the 09:31 version: mode and list, M9T = one line per trade or record of the last day, M9S = totals since the start. <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- def five_lines:1061 - B675: M5 = the five of every day: today, M5T = one line per trade, M5S = totals, split by volume and by side. <- server_report.py:_m9_lines

## backend/move_study.py (224 lines) B305: move study. How far does price pull back before the main move, and how big are the swings?
- def _ts:14 <- move_study.py:by_day
- def by_day:24 <- move_study.py:study
- def samples:40 - One sample per STEP_MIN: entry = close of that minute; look HORIZON_MIN ahead. Returns dicts in % of entry. <- move_study.py:study
- def pct:66 <- momentum_card.py:build, momentum_card.py:share, momentum_card.py:side, momentum_card.py:summary
- def zigzag:79 - Swings of one session: list of (direction, size_pct) where each swing ends when price turns back by thr_pct from its extreme. <- move_study.py:swing_stats
- def swing_stats:103 - Across sessions: how many swings per day, their sizes (% and points), and the share of swings of each size band. <- move_study.py:study
- def study:129 <- move_study.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def reach_share:153 - Share (0..1) of swings that reached at least `points` (linear between table rows; None when unknown). <- ticket_study.py:hint_lines, ticket_study.py:share
- def suggest:169 - SL just beyond the usual pullback (75th pct); target = typical swing (median). % of underlying. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_suggest, trade_advisor.py:option_entry
- def report_lines:176 <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- def load:193 <- app_prefs.py:load, app_prefs.py:read, app_status.py:load, app_status.py:record
- def due:201 <- clone_signal_runner.py:move_study_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- def run:206 - fetch(from_iso, to_iso, symbol) -> bars. Walks back in 5-day chunks (gateway limit). Returns the document. <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal

## backend/oi_backtest.py (461 lines) B293 OI-at-9:20 backtest (server only, read-only: Dhan expired/rolling options data + index spot; no orders, nothing feeds advice).
- def _num:28 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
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
- def f:303 <- auto_bot.py:study_levels, delta_demo_page.py:DemoPanel, delta_demo_page.py:total_line, oi_backtest.py:render
- def hit:315 <- oi_backtest.py:render
- def fetch:327 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:load_history
- def merge_legs:333 - Concatenate two leg dicts (lists per field); None-safe. <- oi_backtest.py:fetch_range
- def probe_window:346 - Largest window (days) that Dhan answers with OI for one ATM call; returns (window, why). <- oi_backtest.py:run
- def fetch_range:366 <- oi_backtest.py:run
- def run:385 - post(endpoint, payload) -> parsed JSON. Returns the result dict (also fine when Dhan refuses: the reason is kept). <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def maybe_run:430 - Once a day (after the close): fetch, analyse, write json + text. Returns the text lines or None when not due. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:oi_backtest_loop

## backend/oi_lock.py (189 lines) B294 OI lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five code).
- def _num:22 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def side_change:26 - -> {'ce': pct|None, 'pe': pct|None} OI change in % of the previous OI, over the listed ATM window (same rows the O box uses). <- clone_signal_runner.py:chain_turn, filter18.py:compute, main.py:app_main, main.py:option_chain_preview
- def lean_word:47 <- oi_lock.py:OiLock, oi_lock.py:update
- def minute_of:53 <- morning_pick.py:EveningJob, morning_pick.py:MorningBot, morning_pick.py:daily_with_today, morning_pick.py:days_for
- class OiLock:58 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build
- def _blank:67 <- filter18.py:Filter18Lock, filter18.py:update, oi_lock.py:OiLock, oi_lock.py:update
- def _load:70 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _write:79 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def _archive:92 <- oi_lock.py:OiLock, oi_lock.py:update
- def update:104 - Call after every chain reading. Returns the slot keys newly locked for `name`. <- analysis_reports.py:presentation_result, auto_bot.py:AutoBot, auto_bot.py:_day_stop, auto_bot.py:_keep_record
- def snapshot:137 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build
- def history:141 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_oi_lock, server_feed.py:ServerAngelFeed, server_feed.py:history
- def score:150 - For one day and slot: per name, did the lean match the move from the lock price to the close? -> (hits, total, no_lean) <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, oi_lock.py:summary_lines
- def summary_lines:168 - Lines for the server report. <- server_report.py:build

## backend/oi_timeline.py (301 lines) B308 OI timeline (server only; display/study only - NEVER a vote, never read by advice code).
- def _num:28 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def _atomic:32 <- history_bank.py:HistoryBank, history_bank.py:_save_candles, history_bank.py:tick, oi_timeline.py:OiTimeline
- def _read:46 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def lean_of:54 - Put OI building faster than call OI = bullish lean (support), the other way = bearish. <- oi_timeline.py:analyse
- def analyse:62 - rows: [[min, px, ce, pe], ...] of ONE name for one day -> dict or None. <- oi_backtest.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def calibration:93 - Rows of ONE name with a bullish % (5th value): for each reading, did the price go up 20 minutes later? -> {bucket: [n, up]}. <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def summarise:114 - {name: analyse(...)} -> compact day summary used for the 25-day table. <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- class OiTimeline:149
- def path:161 <- momentum_paper.py:load, momentum_paper.py:save, morning_pick.py:MorningBot, morning_pick.py:_finish
- def study_path:164 <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day, oi_timeline.py:study
- def _load_day:167 <- oi_timeline.py:OiTimeline, oi_timeline.py:record
- def _flush:174 <- oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day, oi_timeline.py:flush, oi_timeline.py:record
- def record:184 - Call after every chain reading of `name`. Returns True when a row was stored. <- clone_signal_runner.py:chain_turn, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def flush:210 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def _prune:214 <- dhan_ws.py:LiveFeed, dhan_ws.py:_run, history_bank.py:HistoryBank, history_bank.py:tick
- def study:222 <- move_study.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def analyse_day:226 - Analyse one finished day once and append it to the study file. -> summary or None. <- oi_timeline.py:OiTimeline, oi_timeline.py:tick
- def tick:254 - Housekeeping: flush; after 15:45 IST on a weekday analyse today (once). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn, clone_signal_runner.py:main, delta_demo.py:main
- def report_lines:265 - Lines for the server report: today's coverage + the 25-day table of how the 9:20 lean did. <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build

## backend/option_evidence_cache.py (83 lines) Bounded, in-process, read-only handoff of validated option metrics.
- class OptionEvidenceCache:12 <- server.py:create_app
- def put:24 <- main.py:_work, main.py:app_main, main.py:desk_save_now, main.py:fetch_market_data_uncached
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
- def _save:86 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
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
- def select:37 <- main.py:_set_scale, main.py:add_option_symbol, main.py:app_main, main.py:change_language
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
- def run:303 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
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
- def _hm:35 <- arm_watch.py:caption, arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line
- def _lk:38 <- server_cards.py:build

## backend/server_doctor.py (355 lines) B318 server doctor: checks the server every minute in market hours, repairs what it safely can by itself and keeps a visible log.
- def _read:28 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def ram_info:36 - B322: server memory / disk / biggest processes from /proc (read-only; empty dict when /proc is not available). <- server_doctor.py:Doctor, server_doctor.py:ram_lines, server_doctor.py:step, server_report.py:build
- def ram_lines:95 <- server_report.py:build
- def cpu_net_raw:109 - B326: (cpu_idle_ticks, cpu_total_ticks, net_bytes_rx_tx) from /proc; None parts when unreadable. <- server_doctor.py:Doctor, server_doctor.py:step
- def _p95:132 <- server_doctor.py:Doctor, server_doctor.py:load_lines
- def daily_backup:142 - B326: once a day after the close, copy the learning data (*.json / *.json.gz of the private + runtime folders; never anything that looks <- server_doctor.py:Doctor, server_doctor.py:step
- def _stamp:175 <- server_doctor.py:Doctor, server_doctor.py:_log
- def _age:179 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- class Doctor:189 <- clone_signal_runner.py:doctor_loop, server_report.py:build
- def _log:199 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _save:202 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
- def _request:211 <- server_doctor.py:Doctor, server_doctor.py:step
- def step:223 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def lines:332 - Plain Hindi lines for the server report. <- main.py:app_main, main.py:build, main.py:doctor_card_host, server_report.py:build
- def load_lines:343 <- server_doctor.py:Doctor, server_doctor.py:lines

## backend/server_paper_positions.py (1012 lines) B244 server-side PAPER position manager (hold / sell / stop-loss / target).
- def estimate_costs:28 - Estimated total cost (brokerage + STT + exchange + SEBI + stamp + GST + slippage guess) of a CLOSED paper position. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_close
- def entry_window:62 - IST time-window label for an epoch timestamp (general market-hours table; same table as the phone). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:open_option
- class PaperEngine:73 - One paper book. <- clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def _load:90 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:103 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
- def _num:119 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def _fin:123 - B583: a P&L figure may be negative (_num is for prices/times and rejected every losing net_pnl, so a losing trade counted GROSS). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_today_net, server_paper_positions.py:report
- def open_positions:127 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:auto_position, clone_v2_gateway.py:auto_px_src
- def _invested:131 - Rupees held in one open position: bought fills minus what was sold back (partial profit). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:invested_now, server_paper_positions.py:orders
- def invested_now:140 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_track_peak, server_paper_positions.py:capital_view
- def _track_peak:143 - B326 (owner 02 Dec): remember the highest capital in open trades at one moment, today and overall. Called on every price tick and open. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:capital_view, server_paper_positions.py:observe, server_paper_positions.py:open_option
- def capital_view:160 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:orders
- def _ba:168 - B667: [bid, ask] of a position's option right now (at most a minute old), or None. A record of the real buy / sell gap; never raises. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_close, server_paper_positions.py:_trigger_pending, server_paper_positions.py:observe
- def mark:181 - B667: extra marks on an open position (who opened it, sold at the bid or not). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, momentum_paper.py:day_job
- def _today_net:191 - Closed paper P&L (net of estimated costs) of the current IST day. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:digest_write, server_paper_positions.py:PaperEngine, server_paper_positions.py:_check_daily_loss
- def _settings_file:200 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:get_settings, server_paper_positions.py:set_settings
- def get_settings:203 - B298: owner settings saved from the app (file wins; else the old environment variables). daily_loss 0 = no limit. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_settings_get, server_paper_positions.py:PaperEngine, server_paper_positions.py:_square_off_due
- def set_settings:225 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_settings_set
- def daily_loss_limit:240 - B295/B298: rupees per day (app setting, else BOTKING_PAPER_DAILY_LOSS). None = no limit. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_check_daily_loss, server_paper_positions.py:heartbeat
- def _check_daily_loss:245 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:open, server_paper_positions.py:open_option
- def open:250 <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def open_option:282 - B249: paper BUY of ONE option contract with optional averaging levels. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, clone_v2_gateway.py:paper_open_option
- def pending_positions:377 <- clone_v2_gateway.py:auto_pending, clone_v2_gateway.py:create_app, clone_v2_gateway.py:pending_lows, server_paper_positions.py:PaperBooks
- def _day_end:380 - B303: a waiting entry lapses at 15:30 IST of the day it was placed. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:open_option
- def open_instruments:387 <- clone_v2_gateway.py:_ws_wants, clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_fast_once
- def cancel_pending:392 - B365: lapse ONE waiting entry (the auto-bot drops a pullback order that did not fill in time). False when it is not pending any more.
- def set_limit:403 - B383: move the waiting price of ONE pending entry (the auto-bot follows a dip that stopped short of its first price). Stop / levels / target must stay on their  <- clone_v2_gateway.py:auto_reprice, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def _cancel:422 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:cancel_pending, server_paper_positions.py:close
- def _trigger_pending:427 - B303: fill waiting entries whose premium reached the owner's price (fill at the better of price/limit); lapse old ones. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def _close:461 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:pol_press, crypto_engine.py:step_filter
- def set_tag:485 - B498: a short label on a position (the bot marks straight / inverted trades); display only. <- clone_v2_gateway.py:auto_tag, clone_v2_gateway.py:create_app
- def set_sig:493 - B651: the signal premium of a waiting order placed SIG_OFF_RS under it; display only (Home: "₹98 पर ऑर्डर (संकेत ₹100)").
- def edit_levels:501 - B255: edit the PROTECTION of an open position (stop, target, averaged stop/target, averaging levels). <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_drop_levels, clone_v2_gateway.py:auto_edit_stop, clone_v2_gateway.py:create_app
- def close:560 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def observe:577 - Feed last prices; closes positions that crossed stop or target. B651: lows = lowest ticks since the last check, for waiting orders only. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_poll_once, main.py:app_main
- def _expiry_of:639 - The contract's expiry date from its label ("SENSEX 83300 PE 24Dec26"); None for a share or an unreadable label. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:expire_due
- def expire_due:649 - B661: an option trade ends on its expiry day at 15:16 IST at the last price (carrying to other days stays as it is). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_poll_loop, server_paper_positions.py:PaperBooks, server_paper_positions.py:expire_due
- def _review_target:682 - B474 (owner 09 Dec, from the exit research): reaching the target does not sell. The stop is raised to lock 70% of the gain, the target moves one more <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def _square_off_due:701
- def set_carry:704 - B397: per-trade overnight choice. True = keep to the next day, False = square off at 15:15, None = follow the global setting. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, clone_v2_gateway.py:paper_carry
- def set_guard:716 - B402: per-trade switch of the money guard (manual trades: warnings then exit). False = off for this trade; True / None = on. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_carry
- def _square_off_window:728 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_square_off_due, server_paper_positions.py:observe
- def _book_partial:733 - B304: once price has covered `partial_pct` of the way from the entry to the target, sell the smaller half of the lots <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def _work_levels:756 - Fill averaging levels the premium has reached (at the level price); drop expired ones. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:observe
- def price_age:779 - B305: seconds since the OLDEST last price among open/waiting symbols (None when none open). A big number = SL/target are blind. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def heartbeat:788 <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_heartbeat, clone_v2_gateway.py:server_report
- def window_stats:808 - Measured outcomes of CLOSED paper trades by entry time-window (informational, owner's own data). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:state
- def state:823 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def _bucket:830 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_today_net, server_paper_positions.py:_track_peak, server_paper_positions.py:report
- def report:840 - Per IST day / ISO week / month: trades, wins, losses, stop-loss/target counts, net P&L, best and worst trade. <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report
- def orders:871 - B272: every order of one IST day (default today) plus all still-open ones, newest first, each with a plain status: <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_book, clone_v2_gateway.py:paper_cards
- def events:916 - Positions closed after `since` (stop-loss / target / manual), oldest first, so the phone can show them at once. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_events
- def scenarios:926 - B250 single source of truth for the rupee view of an option BUY with averaging.
- def row:952 <- clone_v2_gateway.py:bank_px, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:leg_age
- class PaperBooks:966 - B667: the paper book (old bot, hand trades) and the 09:31 version's own paper book, seen as one by the price loops only. Money, limits and order <- clone_v2_gateway.py:create_app
- def all:976 <- active_symbol_budget.py:_valid_symbol, analysis_quality.py:quality_check, android_device_auth_226.py:AndroidDeviceAuthBridge, android_device_auth_226.py:__init__
- def of:979 - The book that holds this position (the paper book when nobody knows it). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_close
- def open_instruments:987 <- clone_v2_gateway.py:_ws_wants, clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_fast_once
- def open_symbols:993 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_poll_once
- def pending_positions:996 <- clone_v2_gateway.py:auto_pending, clone_v2_gateway.py:create_app, clone_v2_gateway.py:pending_lows, server_paper_positions.py:PaperBooks
- def observe:999 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_poll_once, main.py:app_main
- def expire_due:1010 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_poll_loop, server_paper_positions.py:PaperBooks, server_paper_positions.py:expire_due

## backend/server_report.py (1704 lines) B276: one-call plain-text server report for the phone's "सर्वर रिपोर्ट" button (read-only; never contains a token or key).
uses: app_status, arm_watch, auto_bot, call_stats, data_digest, deep_record, dhan_feed, filter18, filter_lab, history_bank, journal_stats, market_flow, morning_pick, move_study, oi_lock, oi_timeline, re, server_doctor, trade_advisor, v3_equity_session_calendar
- def _json:16 <- data_digest.py:ages, data_digest.py:feed_line, data_digest.py:read, data_digest.py:write
- def _age:24 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- def _hm:31 <- arm_watch.py:caption, arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line
- def _sys_hist:35 - B576: RAM / swap / process-size history (ram-hist.jsonl, one sample per 5 min written by the runner) -> today's min / max / restarts. <- server_report.py:build
- def _days_update:88 - B576: bk2-days.json keeps one summary per day (tracks + RAM/bank) so the report can print the last 5 days side by side. <- server_report.py:build
- def build:125 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def check:139 <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def safe_line:748 - B582: nothing that looks like a key, token, PIN, password or cloud id leaves the server in the copied report. <- server_report.py:code_text
- def _sv_line:756 - B582: the Settings server slip, read directly (no GitHub round trip): services, uptime, load, free RAM, swap, disk. <- server_report.py:code_text
- def _today0:802 <- server_report.py:_cs_line, server_report.py:_ep_line
- def _jsonl_today:806 <- server_report.py:_cs_line, server_report.py:_ep_line
- def _ws2_line:821 - B603 item 18: both live-feed connections - connected, subscriptions, reconnects, down time, dropped (unsubscribed) strikes,
- def one:832 <- data_digest.py:_pre_code, morning_pick.py:five_lines, morning_pick.py:report_lines, server_report.py:_ws2_line
- def _tr_line:841 - B603 item 15: freshness of each data tier - T1 open trades (tick age), T2 indices + open + shortlist (chain age, every ~40 s),
- def _cs_line:863 - B603 item 16: chain-loop stalls today (no chain saved for 90 s+ in market hours): when and how long.
- def _ep_line:873 - B603 item 14: every entry today - time, name, price age at entry (s) and tier (t2 = index / open / shortlist, t3 = the rest).
- def _kc_line:884 - B603 item 12 (shadow): the B564 1-minute candles made from live ticks vs Dhan's REST candles of the same minutes -
- def _pc_line:908 - B603 item 10: live PCR (put OI / call OI) over each index's +-10 strikes from the live feed - for reading, not a vote. <- server_report.py:_b603_lines
- def _grp_stat:917 - (usual, worst, at) of one column of grp-ages.json. <- server_report.py:_gp_line
- def _gp_line:927 - B662: the real age of the data of both groups today - usual and worst, sampled once a minute. 4: the OLDEST of the four names;
- def _cv_line:939 - B662: the chain lane of the 4 names - pace, calls, 429s (time, name, gap to the call before), and the real gap between two answers per name.
- def _w3_line:953 - B662: the 35 shares' own connection - state, contracts, reconnects, packets, live O, what is missing, free memory, switched off or not.
- def _pv_line:968 - B662: yesterday's closing OI we saved - for how many names today, evening / morning, and our numbers against Dhan's previous_oi on the 4.
- def _b603_lines:989 <- server_report.py:code_text
- def _m9_lines:1003 - B667: the 09:31 version (M9, M9T, M9S) the two paper books with the measured buy / sell gap (M9R), the old bot beside "every trade reversed" (M9D). <- server_report.py:code_text
- def _dhan_verdict:1031 <- server_report.py:_dh_line, server_report.py:build
- def _lock_days:1043 - B702: the lock record line (3% up, out 0.5 points back from the best) day by day, from duel-days.jsonl (one line per finished record, append-only). <- server_report.py:_m9_lines
- def _dh_line:1074 - B586 S5: today's real Dhan REST calls per lane (q quote, c candles, ch chain) /their 429s, requests answered from live ticks (ws), <- server_report.py:code_text
- def _up_rows:1101 - B592: today's installs from the updater's history (how = force: phone/doctor update_now, live-ok: urgent commit, timer: normal). <- server_report.py:_rs_line, server_report.py:_up_line
- def _who:1117 <- server_report.py:_one, server_report.py:_up_line
- def _up_line:1126 <- server_report.py:code_text
- def _one:1130 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step, server_report.py:_up_line
- def _rs_line:1139 - B592: WHEN the gateway / runner restarted today (pid changed between two 5-min samples) and why: upd = an install in that gap, <- server_report.py:_sys_hist
- def _ch_line:1179 - B592: age of the index option chains the server holds (NIFTY / BANKNIFTY / SENSEX) - the phone's own chain is a different copy. <- server_report.py:code_text
- def _tk_line:1207 - B592: the Dhan token as the B531 keeper last saw it (no token in the file or the line). <- server_report.py:code_text
- def _er_line:1223 - B592: server-side error kinds right now / today: data-lane errors (cy minute cycle, sr futures refresh), Dhan 429 per lane, doctor warnings. <- server_report.py:code_text
- def _dl_line:1255 - B587 33e (owner 15 Dec): the paper engine's daily loss limit (app setting, else BOTKING_PAPER_DAILY_LOSS) and today's <- server_report.py:code_text
- def _hm_min:1282 <- server_report.py:_bk1_pick
- def _bk1_pick:1286 - B595 (owner 16 Dec): BK1 = 5 lines, not 16 - the half-hour lines nearest 09:40, 11:00, 13:00, 15:00, plus the last market line (close). <- server_report.py:code_text
- def _nt_line:1309 - B595 (owner 16 Dec): the night checks - simulator (25 days through the real bot) and replay (past candles) - when they last ran and what they found. <- server_report.py:code_text
- def _bg_line:1336 - B595 (owner 16 Dec): the nightly GitHub backup (botking-journal-backup) - last run, its result, files sent (from its own log, when readable). <- server_report.py:code_text
- def _ac_line:1389 - B595 (owner 16 Dec): today's server-action slips (restart / update_now / logs ...) from action-history.jsonl (the updater writes one line per action). <- server_report.py:code_text
- def _rp_record:1410 - B595: one line per report build (time, kind, free RAM while it builds) - the RP line counts them. <- server_report.py:build
- def _rp_line:1430 <- server_report.py:code_text
- def _keys_once:1457 - B595 (owner 16 Dec): the key lines (कुंजी / कुंजी2 / कोड:) only when a code changed - otherwise one short line with the key's version. <- server_report.py:code_text
- def code_text:1474 - B582 (owner 15 Dec): ONE coded report for the one copy button - BK1 day lines, BK2, server state, day totals, open orders, <- server_report.py:build
- def build_isolated:1547 - B523: one report child at a time. Two reports pressed back to back (market + orders) forked two ~200-330 MB children at once (13:57: swap 627 MB, RAM 7% free);  <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def _child_prep:1561 - B594: first thing in the new report process - if RAM runs out the kernel stops it first, and it runs at lower priority. <- server_report.py:_child_main
- def _build_spawned:1571 - B594 (owner 16 Dec, 14:19 PAPER_UNAVAILABLE): a forked child started as a copy of the ~400 MB gateway and, as Python touched the <- server_report.py:_build_isolated
- def _child_main:1613 - B594: the fresh report process - read the values from stdin, build, write the result for the gateway.
- def _build_isolated:1628 - B484: the report reads many big files and the 945 MB server's gateway grew ~50 MB per report until the RSS guard restarted it (B452 malloc_trim did not stop it) <- server_report.py:build_isolated
- def _child:1647

## backend/shared_quote_lane.py (56 lines) Oracle-side shared read-only quote requests across multiple BOT KING devices.
- class SharedQuoteLane:13 <- server.py:create_app
- def run:24 - Coalesce equal requests and serialize other upstream market calls. <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal

## backend/sim_bot.py (704 lines) B439: closed-market SIMULATOR (paper only, never a real order).
uses: auto_bot, box_table, clone_signal_runner, market_flow, scanner_engine, server_paper_positions, trade_advisor, v3_fut_buildup, v3_m_forward
- def half_spread:65 <- sim_bot.py:World, sim_bot.py:_mark, sim_bot.py:open
- def _ncdf:71 <- sim_bot.py:bs_delta, sim_bot.py:bs_premium
- def bs_premium:75 - Black-Scholes premium (rate 0). Never below 0.05 (the exchange tick). <- sim_bot.py:World, sim_bot.py:plan, sim_bot.py:premium
- def bs_delta:87 <- sim_bot.py:World, sim_bot.py:plan
- def _last_weekday:95 <- sim_bot.py:expiry_for
- def expiry_for:102 - Nearest expiry on/after `day`: NIFTY weekly Tuesday, SENSEX weekly Thursday, BANKNIFTY and shares monthly last Tuesday. <- sim_bot.py:World, sim_bot.py:strikes
- def strike_step:117 <- sim_bot.py:World, sim_bot.py:strikes
- def _post:129 <- dhan_feed.py:DhanFeed, dhan_feed.py:_batch_market_quote, dhan_feed.py:historical, dhan_feed.py:intraday
- def fetch:134 - 1m candles + 1m futures (with OI) for the last `days` trading days (+ warm-up), in 5-day chunks. One json.gz per name. <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:load_history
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
- def plan:466 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def open:490 <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def open_ids:504 <- sim_bot.py:summarize
- def position:507 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def pending:511
- def result:515 <- main.py:app_main, main.py:selected_combined, refresh_coordinator.py:LaneCoordinator, refresh_coordinator.py:run
- def closed_info:522
- def _mark:530 <- sim_bot.py:World, sim_bot.py:run_day
- def run_day:539 <- sim_bot.py:main
- class StopSim:576 - B448: the market is about to open (or is open): the simulator stops at once so the server is free for the live data. <- sim_bot.py:World, sim_bot.py:run_day
- def market_window:580 - B448: weekdays 08:45-16:15 IST - the simulator never runs inside it. <- sim_bot.py:World, sim_bot.py:run_day
- def summarize:587 <- sim_bot.py:main
- def report_lines:625 - Lines for the server report (Reports page -> 'मार्केट'). <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- def main:646 <- clone_signal_runner.py:_run_marked

## backend/telegram_alerts.py (170 lines) B305: Telegram updates from the server (display only; never touches orders).
- def load_cfg:15 <- clone_signal_runner.py:telegram_loop, telegram_alerts.py:handle_text, telegram_alerts.py:summary_line
- def _num:32 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def market_line:36 - 'NIFTY 25,812 (+0.4%) • BANKNIFTY ... • सौदे: ...' from quotes-latest.json; None when nothing to say.
- def trades_text:54 - One short phrase about running trades from the server-built dashboard cards.
- def open_trades_lines:69 - B310: one line per RUNNING paper trade with price and profit/loss, from /paper/book. [] when nothing is running. <- clone_signal_runner.py:telegram_loop
- def event_text:85 - Message for one closed paper trade (dict from the paper engine events). <- clone_signal_runner.py:telegram_loop
- def send:95 - Plain text message. Returns (ok, reason). Never raises. <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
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
- def opener:21 <- delta_demo.py:Client, delta_demo.py:request, dhan_web_token_renew.py:request_json
- def test_quote_one_per_second_across_multiple_adapter_instances:29
- def now:34 <- analysis_quality.py:quality_check, audit-dhan-51-candles.py:main, botking-clone-web-renew.py:main, botking-clone-web-renew.py:report
- def sleep:36 <- audit-dhan-51-candles.py:main, clone_replay.py:bank_fetch, clone_replay.py:main, clone_signal_runner.py:_copy
- def opener:40 <- delta_demo.py:Client, delta_demo.py:request, dhan_web_token_renew.py:request_json
- def test_cooldown_after_quote_wait_does_not_send_upstream:54
- def now:58 <- analysis_quality.py:quality_check, audit-dhan-51-candles.py:main, botking-clone-web-renew.py:main, botking-clone-web-renew.py:report
- def sleep:59 <- audit-dhan-51-candles.py:main, clone_replay.py:bank_fetch, clone_replay.py:main, clone_signal_runner.py:_copy
- def opener:61 <- delta_demo.py:Client, delta_demo.py:request, dhan_web_token_renew.py:request_json
- def test_default_dhan_transport_blocks_redirect_and_environment_proxy:72
- def test_invalid_security_id:88
- def test_auth_failure_has_no_secret:92
- def opener:93 <- delta_demo.py:Client, delta_demo.py:request, dhan_web_token_renew.py:request_json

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
- def _num:14 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def _list:18 <- trade_review.py:review_row
- def _ctx:27 <- trade_review.py:review_row
- def review_row:37 - One closed trade -> {'id','symbol','won','why':[...Hindi lines], 'right':[names], 'wrong':[names], 'agree_pct'}. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def scoreboard:87 - Per signal: times right / times it spoke. Sorted by sample size. 'enough' only from MIN_SAMPLE trades. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def text_line:107 - One short Hindi line for Telegram: why this trade ended the way it did. <- clone_signal_runner.py:telegram_loop

## backend/wv_engine.py (197 lines) B617 (owner 18 Dec 2026, "15 सुधार"): the accuracy-weighted vote that decides a trade's direction from 21 Dec.
- def on:37 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:board, auto_bot.py:wv_report_lines
- def _sgn:46 <- wv_engine.py:row_votes, wv_engine.py:trend_label
- def row_votes:52 - Votes of every input from what a tape row (or a live decision) holds. None = no data for that input. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate, wv_engine.py:tally
- def tally:71 - counts[input][CE|PE] = [right, judged] from tape decision rows that have o15. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def weights_from:91 - {input: {"CE": w, "PE": w, "aCE": acc%, "aPE": acc%, "nCE": n, "nPE": n}} <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def apply_holds:110 - CE/PE weight 0 for every held input before its date; the entry is marked hold=<date> for the WV report line. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def flat_if_empty:121 - No judged history at all (new server / archives missing): every input weighs 1, so the bot never stops on a data gap. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, wv_engine.py:wv_line
- def decide:128 - (direction +1/-1/0, share % of the leading side, inputs with data, up mass, down mass). <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def archive_rows:143 - Decision rows of the last `days` dated tape archives before today (files <tape>-YYYYMMDD.json). <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def gates:165 - New hard gates (besides data freshness / disagree which stay in auto_bot). Returns a Hindi reason or None. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def trend_label:184 <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def wv_line:189 - WV|input:CEw/PEw ... - today's weights (accuracy - 50; 0 = not used). <- auto_bot.py:wv_report_lines

## src/active_symbol_budget.py (139 lines) Pure, read-only BOT KING active-symbol budget planning.
- def _valid_symbol:12 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, active_symbol_budget.py:plan_due_history_symbols
- def _add:18 <- active_symbol_budget.py:plan_active_symbols, morning_pick.py:FiveBot, morning_pick.py:_after, morning_pick.py:_before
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
- def record:63 <- clone_signal_runner.py:chain_turn, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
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
- def side_change:20 - (ce%, pe%) of OI change over the shown window, or (None, None). <- clone_signal_runner.py:chain_turn, filter18.py:compute, main.py:app_main, main.py:option_chain_preview
- def raw_lean:35 <- chain_tint.py:LeanState, chain_tint.py:update
- class LeanState:42 - Per (symbol, expiry) debounced lean. <- main.py:app_main
- def update:48 <- analysis_reports.py:presentation_result, auto_bot.py:AutoBot, auto_bot.py:_day_stop, auto_bot.py:_keep_record
- def is_itm:64 <- chain_tint.py:cell_colour
- def cell_colour:70 - Background for one CE (call=True) or PE cell, or None. <- main.py:app_main, main.py:option_chain_preview
- def lean_text:82 <- main.py:app_main, main.py:option_chain_preview

## src/chart_indicators.py (54 lines) Validated chart levels and indicator summaries; no trade execution.
- def chart_indicators:5 <- main.py:app_main, main.py:chart_analysis_panel, main.py:charts, v3_live_capacity_probe.py:benchmark_cached_capacity
- def ema:26 <- chart_indicators.py:chart_indicators, crypto_engine.py:votes, main.py:app_main, main.py:scan_market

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

## src/clone_v2_gateway.py (1040 lines) Clone-only B2: fail-closed, key-authenticated Oracle gateway connection probe.
uses: re, server_feed, v3_server_candles
- def net_reason:20 - B636 (owner 20 Dec): a short cause for a failed phone->server call - TIMEOUT / REFUSED / DNS / RESET / SSL / NO_NET or the error name. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:_paper_call
- class CloneV2Gateway:40 - One validated read-only handshake; key stays in memory, not preferences. <- main.py:app_main
- def connected:49
- def disconnect:52 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def renewal_health:58 - Authenticated metadata-only read; old deployments remain unverified.
- def paper_heartbeat:94 - B244: read-only server paper-engine heartbeat (no orders, no Dhan call).
- def _paper_call:123 - B244/B245/B278: read/write the server PAPER engine only; never an order route. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_save
- def _device_call:170 - Allowlisted device-registry routes only. Returns {"ok":..} and never raises. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:device_list, clone_v2_gateway.py:device_new_code, clone_v2_gateway.py:device_set
- def whoami:200
- def device_list:203
- def device_new_code:206
- def device_set:209
- def redeem_device_code:215 - Clone first login: one-time code -> this phone's own device key (never the master key).
- def pin_sessions:220 - B298 (master): phones signed in with mobile + PIN.
- def pin_revoke:224
- def pin_login:227 - B290: mobile + 6-digit PIN -> a revocable session key (master role). The server never returns the SSK.
- def pin_set:232 - B290: MASTER only. First time: SSK + mobile + new PIN (setting again resets the PIN).
- def server_signals:237 - B246: what the server saw while the phone was away (read-only files).
- def server_boxes:245 - B265: the server box table (T/C/M/F/N/O for 3 indices + 51 shares) in one read-only call.
- def server_oi_lock:251 - B295: today's OI lock (9:15/9:20/9:25) for 54 names; display only, never a vote.
- def server_shadow:256 - B512: today's shadow-measurement lines (display only, never a vote).
- def server_momentum:261 - Momentum shares card (paper only, read only): one small answer per evening; a server without it answers NOT_INSTALLED / 404.
- def server_digest:267 - B553: the compact coded digest (BK1 ... line + the day's half-hourly lines); never a key or token.
- def app_heartbeat:272 - B300: tiny status slip for the server report (no keys, PINs or URLs).
- def app_prefs_get:276 - B550: the phone settings the server keeps for a clean install (never keys or PINs).
- def app_prefs_save:281
- def crypto_state:284 - B623: crypto segment state (Delta public data, paper ladders) - read only. B636: track= trims to the track on screen.
- def crypto_settings_save:288
- def crypto_cmd:291 - B623: start / stop / close_all / reset of the PAPER crypto bot only (never an order).
- def crypto_pol_cmd:295 - B704: hold / end_hold / cut / resume on one side of the new hedge rule (PAPER only).
- def crypto_settings_patch:299 - B704: one changed setting; the server merges it into what it has (two quick saves no longer wipe each other).
- def demo_state:303 - B677: the Delta TESTNET demo (SOL hedge, play money) - read only.
- def demo_settings_save:307
- def demo_cmd:310 - B677: Demo on/off, close a side, close all, manual/auto - testnet only, the owner's own press.
- def demo_keys:314 - B677: send one testnet sub-account key once over the HTTPS link (origin checked https, TLS verified, no proxy, no redirect).
- def rules_state:321 - B693: the Demo rules (ETH 3 + 2 hedge, BTC 4-hour trend, gold 2x line, record table) - read only.
- def rules_cmd:325 - B693: one rule's switch or close - testnet only, the owner's own press.
- def demo_keys_remove:329 - B685: remove one side's saved Demo key from the server (refused there while that side has a trade or order).
- def server_filter18:333 - B299: today's 9:20 18-filter lock (3 indices); display only, never a vote.
- def server_quotes:338 - B265: all 54 server prices (refreshed about every 3 s in regular hours); display fallback only. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_for_watchlist
- def server_scanner:345 - Scanner table (17 filters, 1m/5m/15m) + Super Five with durability.
- def server_movehist:350 - B492: nightly move history per share (watchlist card).
- def server_chains:355
- def server_quotes_since:359 - Only the prices that changed after `since` (the server's own change time).
- def paper_advice:364
- def paper_suggest:368
- def paper_option_entry:371 <- clone_v2_gateway.py:auto_plan, clone_v2_gateway.py:create_app
- def paper_settings:374 - B298: read (no args) or save the paper-only daily loss limit and 15:15 square-off.
- def auto_config:380 - B318: read (no args) or save the PAPER auto-bot rules (server side; paper only, never a live order).
- def auto_take:386 - B346: one tap on the pick board - the server bot opens that row's PAPER trade with its own lots / stop / target and manages the exit.
- def morning_skip:390 - B667: take one name off (or back on) the ready list of the coming morning.
- def auto_status:394 - B318: today's auto-bot trades, per-name reason it is waiting, and its short log.
- def paper_cards:398 - B304: server-built dashboard blocks (display only).
- def paper_study:402 - B305: nightly move study (swing sizes) for the ticket hints (read-only).
- def paper_book:406
- def paper_report:409
- def server_review:412
- def paper_events:415
- def server_candles:418 - B279: ALL names' recent 1m candles in one gzip call (read-only). Returns the decoded dict or None.
- def server_action:434 - B279: ask the server to run ONE whitelisted action (master key only; the server refuses a clone key).
- def server_action_result:440
- def server_report:443 - Plain-text server report for the copy button (never contains a key or token).
- def paper_open_option:454 - B249: server paper BUY of one option contract; the server uses its OWN live premium as entry. <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def paper_preview_option:465 - B250: rupee view computed by the server's own engine maths (no quote, no order).
- def paper_state:474
- def paper_open:477
- def paper_edit:481 - B255: edit protection levels of an OPEN paper position (never the trade itself). <- main.py:app_main, main.py:apply_edit, main.py:paper_edit_dialog, main.py:save_edit
- def paper_carry:489 - B397: True = this trade stays overnight, False = cut at 15:15, None = follow the server's global setting. <- main.py:_toggle_carry, main.py:app_main, main.py:desk_positions_build
- def paper_guard:493 - B402: per-trade switch of the money guard on a hand-placed trade (False = no warnings / no automatic exit for this trade). <- main.py:_toggle_guard, main.py:app_main, main.py:desk_positions_build
- def paper_close:497
- def start_dhan_browser_login:502 - Request Clone-only browser consent; return trusted official Dhan URL.
- def post_market:547 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:futures_context, clone_v2_gateway.py:intraday, clone_v2_gateway.py:option_chain_metrics
- def market_quotes:589 - Phone→Clone→Dhan read-only request; never accepts fake broker quotes. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch
- def connect:680 - Fail closed unless the NEW gateway proves its authenticated contract. <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:backup_daily, device_registry_226.py:DeviceRegistry
- class QuotePriceBatch:735 - Keep the established symbol→float contract with per-response metadata. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:market_quotes
- def observed_quote_fields:743 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:quote, clone_v2_gateway.py:selected_equity_quotes
- class ServerOnlyError:757 - B310: the phone must not call Dhan (through the gateway) while the server's own tables are fresh; the server owns that lane. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_guard_server_only
- class CloneDhanReadOnly:761 - B3 market-data bridge. No legacy /dhan or /v2 endpoint ever contacted. <- main.py:app_main
- def _guard_server_only:777 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch, clone_v2_gateway.py:futures_context, clone_v2_gateway.py:intraday
- def connected:787
- def historical_only:791
- def disconnect:794 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def activate_with_quote:798 <- main.py:app_main, main.py:check_clone_v2_connection
- def cooldown_remaining:807 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch, main.py:app_main, main.py:dhan_index_candle_poll
- def paced_market_quotes:811 - One Dhan-only phone quote lane, including initial SSK login proof.
- def _fetch:821 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:paced_market_quotes, clone_v2_gateway.py:quote
- def quote:850 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:doctor_search_titles
- def index_batch_quotes:857
- def selected_equity_quotes:864 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:batch_quotes, clone_v2_gateway.py:equity_quotes_for_watchlist, server_feed.py:ServerDhanReadOnly
- def equity_quotes_for_watchlist:874
- def verified_equity_symbol:898 <- server_feed.py:ServerDhanReadOnly, server_feed.py:intraday
- def batch_quotes:910 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_with_bootstrap
- def equity_quotes_with_bootstrap:914 <- server_feed.py:ServerDhanReadOnly, server_feed.py:equity_quotes_for_watchlist
- def _call:917 <- server_feed.py:ServerAngelFeed, server_feed.py:ServerDhanReadOnly, server_feed.py:assessment, server_feed.py:batch_quotes
- def intraday:921 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def assessment:949
- def option_expiries:973 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_expiries, server.py:create_app, server.py:dhan_option_expiries
- def option_chain_metrics:984
- def futures_context:998 - Read mapped Dhan NSE_FNO context; never certify a directional vote.
- def server_readiness:1036

## src/crypto_page.py (1459 lines) B623 (owner 19 Dec): the crypto segment page on Home ("NSE | क्रिप्टो" switch). Delta public data, PAPER ONLY.
uses: v3_tree_patch
- def pol_levels:29 - B704: % against the first entry where each average sits (the server's rule) <- crypto_engine.py:pol_full_need, crypto_engine.py:pol_view, crypto_engine.py:step_policy, crypto_page.py:CryptoPanel
- def pol_tgt:38 <- crypto_page.py:CryptoPanel, crypto_page.py:pol_form
- def ladder_cap:44 - B660: money one side locks when every average is filled (start + all averages), in $. <- crypto_page.py:CryptoPanel, crypto_page.py:capital, crypto_page.py:coin_bot_box, crypto_page.py:side_line
- def range_safe:53 - B660: with isolated margin (like Delta), do all averages fill and does the stop at -x % come before liquidation? <- crypto_page.py:CryptoPanel, crypto_page.py:ask_range, crypto_page.py:coin_bot_box, crypto_page.py:coin_detail
- def _f:73 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol, crypto_page.py:avg_boxes, crypto_page.py:best_worst
- def _m:80 - B663: signed money, one form on every page: +$1.20 / -$1.20 / $0.00. <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def _num_s:89 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol_save, crypto_page.py:save_coin
- def _px:96 <- crypto_page.py:CryptoPanel, crypto_page.py:avg_boxes, crypto_page.py:coin_detail, crypto_page.py:ladder_lines
- class CryptoPanel:104 <- main.py:app_main, main.py:crypto_section
- def fold:129 - B629 (owner 20 Dec "खुलते ही बंद"): the page repaints every 5 s; a fold is made ONCE and only its title/contents change, <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, crypto_page.py:paint, crypto_page.py:policy_box
- def remember:135
- def price_text:145 - B629 (owner 20 Dec): live price = bold light blue, flashes green (up) / red (down) ~1 s on change; old price = grey. <- crypto_page.py:CryptoPanel, crypto_page.py:coin_row
- def flash_soon:163 <- crypto_page.py:CryptoPanel, crypto_page.py:price_text
- def unflash:168
- def t:182 <- crypto_page.py:CryptoPanel, crypto_page.py:avg_boxes, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def box:186 <- crypto_page.py:CryptoPanel, crypto_page.py:avg_boxes, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def snack:190 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol_save, crypto_page.py:copy, crypto_page.py:patch_many
- def set_live:196 - B636 (owner 20 Dec page 11 freeze 2.2 s): same shape -> copy only the changed numbers onto the shown controls, <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- class _W:202 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live
- def cur_view:214 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, crypto_page.py:refresh
- def sides_of:223 <- crypto_page.py:CryptoPanel, crypto_page.py:bot_rows, crypto_page.py:coin_detail, crypto_page.py:coin_facts
- def ccfg:228 - B637: the settings that drive this coin on this page (its own hedge bot, its own auto bot, or a compared preset). <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_run, crypto_page.py:ask_coin_save, crypto_page.py:ask_range
- def start:242 <- backup_b676_patch.py:patch, clone_signal_runner.py:main, clone_signal_runner.py:stock_refresh_bg, clone_v2_gateway.py:_loop
- def revive:252 - B685: the loop had stopped while this page is on screen: start it again <- main.py:app_main, main.py:crypto_watch
- def loop:261
- def refresh:280 <- crypto_page.py:CryptoPanel, crypto_page.py:loop, crypto_page.py:send_cmd, delta_demo_page.py:DemoPanel
- def page_state:331 - B681: the hedge page shows BTC, ETH, SOL and the metal page GOLD, SILVER - same data, every trade kept; the dashboard counts all <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def paint:341 - B628 (owner 20 Dec): bigger text, one row per coin; a tap on a coin opens its full detail (live price, direction, votes, <- crypto_page.py:CryptoPanel, crypto_page.py:flash_soon, crypto_page.py:patch_many, crypto_page.py:pick_view
- def price_age:445 - Seconds since the server last got a price: the engine's own feed age + how old the state file was when the phone read it. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def coin_row:455 <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def side_box:487 - B663: LONG and SHORT next to each other - badge and running profit / loss, under it the averages done and how far the next one is. <- crypto_page.py:CryptoPanel, crypto_page.py:coin_row
- def warn_lines:511 - B660 (owner 22 Dec): a warning when a small range (5-10 %) meets a big move, when the range is unsafe at this leverage, and the <- crypto_page.py:CryptoPanel, crypto_page.py:coin_facts, crypto_page.py:coin_row, crypto_page.py:warn_box
- def warn_box:545 - B663: one box for the whole page instead of the same two red lines under every coin. <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def coin_facts:567 - B663: what left the coin row - the method with each side's leverage, and the day's result against the daily limit. <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def coin_detail:577 <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def avg_boxes:633 - B634 (owner 20 Dec): one box per average (as many as "अधिकतम औसत"): its price, $ amount, the new average price, the <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def dash_tiles:679 - B670 (owner 23 Dec, picture v2 "ऐसा ही"): two big numbers - fund and total P&L; the capital account follows. <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def capital:699 - B670: money in the trades now, money if every ladder fills to max averages, what stays free after that, and the same at <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box
- def capital_box:726 <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def bot_rows:757 - B634: running bots. B670 (owner 23 Dec "ऊपर लाभ, नीचे घाटा" / "ओवरऑल प्रॉफिट है तो प्रॉफिट ही दिखे"): outside, ONE big line per <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def side_line:797 - B670: one side inside an opened coin - its own total and its running P&L, then money and ladder facts. <- crypto_page.py:CryptoPanel, crypto_page.py:bot_rows
- def toggle_dash:821 - B670: open/close one coin on the dashboard; several may be open; kept in the cache so a repaint keeps it open. <- crypto_page.py:CryptoPanel, crypto_page.py:bot_rows
- def pnl_parts:834 - B670: the top total split into closed (booked, costs paid) and running (open trades now). closed + running = total. <- crypto_page.py:CryptoPanel, crypto_page.py:dash_tiles
- def best_worst:846 <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def liq_line:859 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def trade_line:869 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail, crypto_page.py:paint
- def toggle_coin:876 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_row
- def split_pnl:884 - B631 (owner 20 Dec "अलग अलग दिखना चाहिए"): hedge bots, the filter bot and the crypto total each in their own box. <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def f3_line:917 - B681: the auto bot's record-only twin that opens when 3 of 4 groups agree (own book; not in any total) <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def lines_box:930 - B690 (owner 25 Dec "दोनों शुरू करो"): two paper lines beside the auto bot - 3 of 4, no early trail, target 2x / 3x the stop; <- crypto_page.py:CryptoPanel, crypto_page.py:f3_line
- def hedge_pnl:947 - B638 (owner 20 Dec): the hedge page's own net P&L box on top, like the auto bot page. <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def pnl_box:976 - B626: total profit/loss of the chosen track on top (closed + running). B628: bigger, track picker inside, per-coin lines moved to the coin rows.
- def ladder_lines:995 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def pick_view:1014 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, crypto_page.py:split_pnl
- def ask:1026 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, momentum_paper.py:day_job
- def go:1032 <- main.py:app_main, main.py:page_menu
- def send_cmd:1038
- def copy:1048 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, server.py:create_app, server.py:dhan_callback
- def coin_bot_box:1056 - B637: one coin's own bot. B638 (owner 20 Dec): the hedge bot has LONG and SHORT settings and run/stop of their own. <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def policy_box:1128 - B704 (owner 26 Dec "पूरे क्रिप्टो का एक ही पॉलिसी"): the new hedge rule for this coin - each side's switch (starts OFF), the <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def pol_form:1173 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box
- def ask_pol_switch:1202 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box
- def ask_pol:1208 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box, delta_demo_page.py:DemoPanel, delta_demo_page.py:pol_rows
- def send_pol:1228
- def ask_pol_save:1236 <- crypto_page.py:CryptoPanel, crypto_page.py:pol_form
- def patch_many:1261 - B704: send only what changed, one setting at a time; the server merges it into its own copy (no more lost saves). <- crypto_page.py:CryptoPanel, crypto_page.py:save_coin
- def confirm:1287 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_run, crypto_page.py:ask_coin_save, crypto_page.py:ask_pol
- def go:1291 <- main.py:app_main, main.py:page_menu
- def ask_coin_run:1297 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_bot_box
- def ask_range:1309 - B660: one tap - stop at -x % from the first entry, the averages spread evenly inside it (running trade too). <- crypto_page.py:CryptoPanel, crypto_page.py:coin_bot_box
- def ask_coin_save:1333 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_bot_box
- def read:1337 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def save_coin:1359
- def settings_fold:1407 <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def save_async:1428
- def ask_save:1448
- def go:1451 <- main.py:app_main, main.py:page_menu

## src/delta_demo_page.py (918 lines) B677 (owner 24 Dec "10x, 15%"): the Demo page - SOL hedge on the Delta TESTNET (play money), its own swipe page.
uses: delta_rules_page
- def _m:26 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def _p:34 - B704 (Doc list): a price rounded for the eye (the SOL LONG average showed every digit) <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, v3_inline_advice.py:avg_lines, v3_inline_advice.py:entry_lines
- def _n0:43 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_pol, delta_demo_page.py:pol_rows
- def _r:50 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:money_box, delta_demo_page.py:settings_box
- def ladder_cap:57 <- crypto_page.py:CryptoPanel, crypto_page.py:capital, crypto_page.py:coin_bot_box, crypto_page.py:side_line
- def plan:62 - same walk as the server (delta_demo.plan_check): money for all averages, loss at the stop, liquidation distance, safe? <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def walk:67 <- crypto_engine.py:Engine, crypto_engine.py:replay_gap, delta_demo_page.py:DemoPanel, delta_demo_page.py:page_text
- def ladder_loss:84 - B681: same as the server (delta_demo.ladder_loss): loss at the stop with every average filled, the margin the position must <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:may_open, delta_demo.py:need_total
- class DemoPanel:100 <- main.py:app_main, main.py:demo_section
- def t:128 <- crypto_page.py:CryptoPanel, crypto_page.py:avg_boxes, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def fold:132 - one ExpansionTile per name, made ONCE: a repaint only changes its contents, and its open state is kept in the cache, <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, crypto_page.py:paint, crypto_page.py:policy_box
- def remember:142
- def sig:156 - B704: what the screen shows from the server - the same signature means a repaint would draw the same page (a full repaint <- delta_demo_page.py:DemoPanel, delta_demo_page.py:refresh
- def page_text:164 - B685: every text line on the page, top to bottom - never what is typed in the key or secret boxes (those are TextFields) <- delta_demo_page.py:DemoPanel, delta_demo_page.py:copy_page
- def walk:168 <- crypto_engine.py:Engine, crypto_engine.py:replay_gap, delta_demo_page.py:DemoPanel, delta_demo_page.py:page_text
- def copy_page:180
- def keys_editing:187 - a key field has focus or holds text: that part of the page is not rebuilt <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def safe:191 - B677 hotfix: one card that cannot be built never takes the page with it - a small fixed-height line instead <- delta_demo_page.py:DemoPanel, delta_demo_page.py:paint, delta_demo_page.py:safe_list
- def safe_list:198 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:paint
- def box:204 <- crypto_page.py:CryptoPanel, crypto_page.py:avg_boxes, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def btn:208 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, crypto_page.py:policy_box, delta_demo_page.py:DemoPanel
- def chip:214 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row, delta_demo_page.py:settings_box, main.py:app_main
- def snack:221 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol_save, crypto_page.py:copy, crypto_page.py:patch_many
- def confirm:227 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_run, crypto_page.py:ask_coin_save, crypto_page.py:ask_pol
- def go:231 <- main.py:app_main, main.py:page_menu
- def start:238 <- backup_b676_patch.py:patch, clone_signal_runner.py:main, clone_signal_runner.py:stock_refresh_bg, clone_v2_gateway.py:_loop
- def revive:248 - B685: the 5-s loop had stopped while this page is on screen (slow page build, app back from the background): start it again <- main.py:app_main, main.py:crypto_watch
- def loop:257
- def refresh:279 <- crypto_page.py:CryptoPanel, crypto_page.py:loop, crypto_page.py:send_cmd, delta_demo_page.py:DemoPanel
- def paint:334 <- crypto_page.py:CryptoPanel, crypto_page.py:flash_soon, crypto_page.py:patch_many, crypto_page.py:pick_view
- def pressed_rows:391
- def rules_rows:397
- def key_name:401 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_keys, delta_demo_page.py:ask_remove_key, delta_demo_page.py:keys_box
- def money_box:407
- def tile:415 <- crypto_page.py:CryptoPanel, crypto_page.py:dash_tiles, delta_demo_page.py:DemoPanel, delta_demo_page.py:money_box
- def mode_row:431
- def total_line:440 - B687: one tile with both sides added - total = booked (closed trades, fees and funding taken off) + open now (fees paid so far and the fee to close taken off) <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_lines
- def side_card:458
- def pol_rows:510 - B704: the one hedge policy on this side - its own switch (OFF at start, only your press), 3 main numbers, and Hold / end / <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, delta_rules_page.py:rows
- def ask_pol:538 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box, delta_demo_page.py:DemoPanel, delta_demo_page.py:pol_rows
- def compare_line:566
- def p5_line:577 - B677: record-only paper line 5x / 30 % / 10 averages, both sides (fees, spread, funding counted)
- def settings_box:588
- def plan_rows:633 - B682 (owner 24 Dec 15:09-15:10): a wider range on a RUNNING side - four ways, each with its money; a way the money cannot <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def ask_plan:659 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:plan_rows
- def pending_lines:673 - B685: a chip that differs from what is applied says so beside the button, per side, so it is not missed <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def changes:687 - what the change does: now (running trade) and from the next trade <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:settings_box
- def set_draft:715 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def set_top:720 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def reset_draft:725
- def _update:730 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:reset_draft, delta_demo_page.py:send_keys
- def money:736 - B681: money in that side's Delta account (what a range must fit in) <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:settings_box
- def ask_apply:743
- def second:758
- def save_settings:769
- def send:788 <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def ask_onoff:793
- def ask_close_all:802
- def ask_close:806 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, delta_rules_page.py:card, v3_morning_page.py:Page
- def ask_mode:811 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row
- def keys_box:820 - B681: built once (fields, buttons, the fold); a repaint only changes the status lines, and not even those while a key field
- def rule_key_word:856 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def key_word:863 - B685: the real state of one side's key - from the Demo service when it reports it, else from the saved-key flag <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box, delta_demo_page.py:rule_key_word
- def ask_remove_key:877 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def remove_key:890
- def ask_keys:900 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def send_keys:909

## src/delta_rules_page.py (228 lines) B693 (owner 25 Dec "हाँ, बनाओ"): the Demo page's "one rule per coin" part, shown under the SOL hedge. Four rows - SOL hedge (as now),
- def _m:9 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def rows:17 - p = the DemoPanel (its helpers and colours), rs = the rules service's state, sol = the SOL Demo's state <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def card:102 <- delta_rules_page.py:rows, main.py:app_main, main.py:build, main.py:market_board_card
- def table:117 <- delta_rules.py:Rules, delta_rules.py:state, delta_rules_page.py:rows
- def ask_switch:133 <- delta_rules_page.py:card
- def ask_close:142 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, delta_rules_page.py:card, v3_morning_page.py:Page
- def old_word:148 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:paint, delta_rules_page.py:rows
- def pressed:165 - B700: what became of each press of the last 10 minutes - every one, in the order it was pressed <- delta_demo_page.py:DemoPanel, delta_demo_page.py:pressed_rows, delta_rules_page.py:rows
- def send:175 <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def refusal_word:187 - B696: Delta's refusal of an ETH order in plain Hindi (the code stays at the end, so it can be looked up) <- delta_rules_page.py:rows
- def _refusal:200 <- delta_rules_page.py:refusal_word
- def key_word:213 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box, delta_demo_page.py:rule_key_word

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
- def finish:15 <- clone_replay.py:main, delta_demo.py:range_choices, main.py:app_main, main.py:check_clone_v2_connection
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
- def finish:31 <- clone_replay.py:main, delta_demo.py:range_choices, main.py:app_main, main.py:check_clone_v2_connection
- def label:46 <- main.py:app_main, main.py:data_overview, main.py:doctor_fix_run, main.py:run

## src/main.py (16405 lines) 
uses: analysis_quality, analysis_reports, calendar, candle_retention, chain_tint, chart_indicators, clone_smart_refresh_priority, clone_v2_gateway, crypto_page, delta_demo_page, dhan_multi_timeframe, dhan_three_minute, dhan_two_minute, error_doctor, feed_health, filter_wiring_audit, five_engine, five_engine_endpoint_doctor, help_content, historical_session_window, i18n, login_bootstrap, market_feed, momentum_card, option_ticket, ota_boot, paper_bot_slots, paper_engine, preference_store, re, refresh_policy, scanner_engine, server_feed, shared_assessment_ui, snapshot_store, storage_paths, ticket_study, v3_app_update, v3_breadth, v3_building_doctor, v3_candle_source_review, v3_capital, v3_compact_doctor, v3_dashboard_bar_monitor, v3_dashboard_last_good, v3_disabled_legacy_broker, v3_doctor_guard, v3_doctor_repairs, v3_doctor_summary, v3_equity_session_calendar, v3_f18_ui, v3_four_box_source_readiness, v3_freeze_watch, v3_hist_close_display, v3_historical_vote_replay, v3_inline_advice, v3_live_candle_bridge, v3_live_capacity_probe, v3_local_analysis_pool, v3_local_observer_recovery, v3_m_forward, v3_market_display_mode, v3_max_feature_audit, v3_morning_page, v3_native, v3_oi_filter_votes, v3_oi_lock_ui, v3_option_oi_flow, v3_option_position, v3_pin_ui, v3_platinum_registry, v3_prefs_sync, v3_report_codes, v3_server_candles, v3_server_ctl, v3_server_desk, v3_server_scan, v3_smart_active_doctor, v3_stock_diagnostics, v3_tree_patch, v3_verified_alerts, v3_vote_trace_doctor, watchlist_policy
- def app_main:310 <- main.py:main
- def localized_update:332
- def ap_note:357 <- main.py:ap_note, main.py:app_main, main.py:server_boxes_poll, main.py:server_desk_poll
- def srv_table:380 - The server box table when it is fresh enough: 5 min in market hours, 6 h otherwise. <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:srv_box_row
- def srv_box_row:388 <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:roster_option_poll
- def srv_tag:391 <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:watch_vote_coverage
- def srv_last_price:395 - B671: (price, when the server read it, live now?, when it last changed) for one name, however old - the caller compares the time. None when the server has no pr <- main.py:app_main, main.py:watch_price_and_status
- def srv_price:404 <- main.py:app_main, main.py:quote_price
- def server_index_snapshots:412 - B310: NIFTY/BANKNIFTY/SENSEX from the server's price file (fresh <=20 s, market open) in the same shape as index_batch_quotes; None = not usable. <- main.py:app_main, main.py:refresh_dhan_index_quotes
- def oracle_assessment_context:457 - Keep source context tied to the rendering surface, never a global scanner. <- main.py:app_main, main.py:oracle_assessment_notes, main.py:oracle_assessment_poll
- def oracle_assessment_notes:477 <- main.py:app_main, main.py:fill_watch, main.py:paper_trading_center, main.py:super_five_card
- def log_error:526 <- crypto_page.py:CryptoPanel, crypto_page.py:loop, crypto_page.py:patch_many, crypto_page.py:refresh
- def error_history_text:551 <- main.py:app_main, main.py:v3_live_building_panel
- def regular_hours:559 <- main.py:_phone_dhan_shut, main.py:app_main, main.py:check_again, main.py:check_clone_v2_connection
- def refresh_hours:562 <- main.py:app_main, main.py:auto_scan_loop, main.py:closed_hist_prime_poll, main.py:closed_session_index_snapshot
- def session_caption:569 <- main.py:app_main, main.py:auto_scan_loop, main.py:data_overview, main.py:refresh_watch_batch
- def active_analysis_filters:591 <- main.py:app_main, main.py:chart_filter_evidence, main.py:display_analysis, main.py:filter_five_diagnostic_panel
- def ema_on_chart:593 <- main.py:app_main, main.py:scanner_compact_chart, main.py:tradingview_widget_html
- def parse_news_rss:596 <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:fetch_news
- def fetch_news:615
- def headline_signal:651 <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:combine_analysis
- def option_component:665 <- main.py:app_main, main.py:combine_analysis, main.py:five_engine_summary
- def combine_analysis:677 <- main.py:app_main, main.py:enrich, main.py:load_combined, main.py:refresh_market
- def matches:681 <- main.py:app_main, main.py:combine_analysis
- def load_combined:711 <- main.py:app_main, main.py:enrich, main.py:refresh_market, main.py:selected_combined
- def fusion_card:717 <- main.py:app_main, main.py:scan_market, main.py:scanner_content
- def clean_bars:742 <- main.py:aggregate_3m, main.py:app_main, main.py:dashboard_mini_candles, main.py:fetch_market_data_uncached
- def aggregate_3m:752
- def get_market_data:765
- def fetch_market_data_uncached:793 <- main.py:app_main, main.py:get_market_data
- def timeframe_spec:932 <- main.py:analyze_current, main.py:app_main, main.py:combine_analysis, main.py:display_analysis
- def analyze_current:942 <- main.py:app_main, main.py:display_analysis, main.py:refresh_cached_scanner_signal
- def get_yahoo:960
- def save:965 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def compact_ui:976
- def text_size:980 <- main.py:app_main, main.py:closed_row, main.py:ctxt, main.py:desk_positions_build
- def txt:984 <- main.py:_col, main.py:_home_close, main.py:_tile, main.py:_ur
- def card:987 <- delta_rules_page.py:rows, main.py:app_main, main.py:build, main.py:market_board_card
- def heading:989 <- main.py:app_main, main.py:charts, main.py:scanner, main.py:scanner_content
- def pill:990
- def note:992 <- clone_signal_runner.py:fast_chain_lap, crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:apply_cmd
- def ctxt:993 - B641 (owner 21 Dec "वाइट कहीं नहीं"): one line in several colours - each part [text, colour]; .plain keeps the whole text. <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build, main.py:home_trade_detail
- def sgn_col:999 <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build, main.py:home_trade_detail
- def live_px:1002 - Price text: live = bold light-blue, a change flashes green (up) / red (down) for ~1 s; not live = grey with 'पुराना'. <- main.py:app_main, main.py:pool_board_view
- def px_color:1013 - B636: the live colour alone (light blue, ~1 s green/red flash on a change) - also for the Options page price and open deals. <- main.py:app_main, main.py:desk_trade_row, main.py:live_px, main.py:option_chain_preview
- def _unflash:1021
- def polish_tree:1030 - B601 (owner 16 Dec): dense fields, green main buttons, low fold headers and fold memory for every tree the app builds. <- main.py:app_main, main.py:desk_hosts_refresh, main.py:refresh_mounted_data_sections, main.py:render_page
- def _remember:1055
- def screen_hold:1064 - B601 (owner 16 Dec): no screen repaint while text is selected (up to 2 min) or during a scroll and 3 s after it. <- main.py:app_main, main.py:conn_tick, main.py:deferred_desk_repaint, main.py:desk_hosts_refresh
- def deferred_desk_repaint:1069
- def selection_changed:1076
- def copy_selected:1088
- def remembered_fold:1094 <- main.py:app_main, main.py:build, main.py:dashboard, main.py:fold
- def on_change:1097 <- main.py:app_main, main.py:changed, main.py:data_source_panel, main.py:undo_setting
- def unavailable:1102 <- main.py:app_main, main.py:scan_market
- def dhan_offline:1103 <- main.py:app_main, main.py:fill_watch, main.py:price_color, main.py:quote_caption
- def hist_close_for_display:1107 - B242: last completed HIST close (1m, then 3m/5m) as (price label, status) or None. <- main.py:app_main, main.py:quote_price, main.py:watch_price_and_status
- def quote_price:1121 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:option_chain_preview
- def watch_price_and_status:1133 - Keep LTP and historical close distinct across SSK-only closed sessions. <- main.py:app_main, main.py:fill_watch, main.py:watch_visible_tick
- def quote_change:1158 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:watch_visible_tick
- def price_color:1162 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:tiny_chart
- def tiny_chart:1166 <- main.py:app_main, main.py:chart_candles, main.py:charts
- def overlay_dots:1176 - Filter lines for one symbol (B252): same scanner_engine maths; shared by Chart tab and Home mini-chart. <- main.py:app_main, main.py:chart_candles, main.py:dashboard_mini_candles
- def dots:1184 <- main.py:app_main, main.py:overlay_dots
- def sma:1193 <- main.py:app_main, main.py:overlay_dots
- def dashboard_mini_candles:1204 <- main.py:app_main, main.py:paper_trading_center
- def help_status:1240 <- main.py:app_main, main.py:show_help
- def show_help:1269 <- main.py:app_main, main.py:decorate_help, main.py:section
- def close_help:1281 <- main.py:app_main, main.py:show_help
- def help_fields:1284 - B663: (label, field) of every input inside a card, for the heading's ⓘ. <- main.py:app_main, main.py:section
- def section:1299 <- main.py:app_main, main.py:auto_bot_card, main.py:build, main.py:capital_card
- def decorate_help:1302 <- main.py:app_main, main.py:render_page
- def publish_five_engine_5m:1354 - Mirror the existing verified/WAIT 5m publisher without provider I/O. <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:refresh_shared_analysis
- def publish_five_engine_historical:1363 - Store exact-frame completed Dhan votes as HIST, never LIVE. <- main.py:app_main, main.py:ensure_cached_historical_engine_publish, main.py:prepare_watch_three_minute_signal, main.py:scan_market
- def read_five_engine_context:1386 - Never reuse another timeframe, symbol or provider generation. <- main.py:app_main, main.py:canonical_live_final_note, main.py:ensure_cached_historical_engine_publish, main.py:filter_five_diagnostic_panel
- def refresh_directional_vote_components:1396 <- main.py:app_main, main.py:publish_five_engine_5m, main.py:refresh_selected_options, main.py:roster_load_option_chain
- def live_voting_gate_report:1431 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def signal_percentages:1436 <- main.py:app_main, main.py:compact_five_engine_watch, main.py:compact_watch_signal, main.py:ensure_cached_historical_engine_publish
- def vote_display:1457 <- main.py:app_main, main.py:compact_watch_signal, main.py:historical_vote_bar, main.py:scan_market
- def strength_widget:1480 <- main.py:app_main, main.py:super_five_card
- def mark_ranking_historical:1496 <- main.py:app_main, main.py:filter_mode_changed, main.py:import_backup, main.py:store_filters
- def dashboard_index_set:1500
- def dashboard_tool_open:1503
- def open_candidate_chart:1509 <- main.py:app_main, main.py:super_five_card
- def risk_overview:1514
- def component_status:1522 <- main.py:app_main, main.py:data_overview, main.py:help_status
- def stamp:1533 <- main.py:app_main, main.py:component_status
- def retry_selected_data:1536
- def data_overview:1541 <- main.py:app_main, main.py:v3_live_building_panel
- def news_event_overview:1629
- def audit_context:1656 <- main.py:app_main, main.py:current_filter_coverage, main.py:filter_coverage_panel, main.py:record_analysis
- def record_analysis:1660 <- main.py:app_main, main.py:display_analysis, main.py:rank_one, main.py:refresh_market
- def filter_coverage_panel:1668 <- main.py:app_main, main.py:central_filter_settings
- def copy_audit:1681
- def display_analysis:1696 <- main.py:app_main, main.py:trigger_scan
- def historical_indicator_result:1738 <- main.py:app_main, main.py:ensure_cached_historical_engine_publish, main.py:historical_vote_agreement
- def prewarm_index_historical_indicator:1770 - Prepare the same completed 1m HIST result before index UI refresh. <- main.py:app_main, main.py:dhan_index_candle_poll
- def compute:1787 <- filter18.py:Filter18Lock, filter18.py:update
- def prewarm_equity_historical_indicator:1848 <- main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:rank_one, main.py:refresh_market
- def compute:1887 <- filter18.py:Filter18Lock, filter18.py:update
- def historical_vote_agreement:1955 - Completed exact-timeframe Dhan votes; historical never equals live. <- main.py:app_main, main.py:dashboard_hist_agreement, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def historical_vote_bar:1987
- def publish_partial_ranking:1992 <- main.py:app_main, main.py:provider_changed, main.py:rank_one, main.py:refresh_market
- def refresh_superfive_news:2040 <- main.py:app_main, main.py:doctor_run_action
- def super_five_minute_refresh:2073
- def roster:2112 <- main.py:app_main, main.py:capture, main.py:policy, main.py:super_five_minute_refresh
- def policy:2114 <- main.py:app_main, main.py:super_five_minute_refresh
- def capture:2118 <- main.py:app_main, main.py:super_five_minute_refresh
- def revision:2126 <- main.py:app_main, main.py:super_five_minute_refresh, preference_store.py:load_preferences
- def historical_five_minute_technical:2184 - Only saved exact-5m Dhan votes; historical display, never LIVE. <- main.py:app_main, main.py:five_engine_chips, main.py:five_engine_summary
- def historical_option_summary:2198 <- main.py:app_main, main.py:enrich_context_filter_rows, main.py:five_engine_summary, main.py:scanner_historical_final_vote
- def five_engine_summary:2206 <- main.py:app_main, main.py:scanner_content, main.py:super_five_card
- def ensure_cached_historical_engine_publish:2349 - Publish a validated exact-frame HIST snapshot from existing cache. <- main.py:app_main, main.py:five_engine_chips
- def cached_historical_final_replay:2411 <- main.py:app_main, main.py:scanner_historical_final_vote
- def canonical_live_final_note:2448 - One LIVE final-result contract for all V3 screens, never HIST replay. <- main.py:app_main, main.py:fill_watch, main.py:scanner_content, main.py:super_five_card
- def scanner_historical_final_vote:2471 - Display one read-only HIST policy across all four V3 surfaces. <- main.py:app_main, main.py:fill_watch, main.py:scanner_content, main.py:super_five_card
- def bot_box_chips:2508 - B547 (owner 12 Dec): the boxes exactly as the BOT votes with them - all from the server box table (V box vote, FV filter vote, S shadow). <- main.py:app_main, main.py:five_engine_chips
- def chip:2512 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row, delta_demo_page.py:settings_box, main.py:app_main
- def five_engine_chips:2556 - Five independent evidence slots; percentages only when justified. <- main.py:app_main, main.py:board_details, main.py:fill_watch, main.py:paper_trading_center
- def super_five_card:2768
- def persist_current_ranking:2838 <- main.py:app_main, main.py:refresh_market, main.py:retry_failed_symbol
- def historical_row:2846 <- main.py:app_main, main.py:persist_current_ranking
- def retry_failed_symbol:2860
- def retry_owner_current:2864 <- main.py:app_main, main.py:retry_failed_symbol
- def dashboard_hist_agreement:2892
- def doctor_flag_cells:2922 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_run_action
- def doctor_missing_hist_symbols:2930 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest
- def doctor_collect_findings:2945 <- main.py:app_main, main.py:doctor_auto_repair_poll, main.py:doctor_run_safe_repairs
- def doctor_news_ok:2990 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest
- def doctor_retest:3000 <- main.py:app_main, main.py:approve_pending, main.py:doctor_run_safe_repairs, main.py:repair_board
- def doctor_run_action:3019 <- main.py:app_main, main.py:approve_pending, main.py:doctor_run_safe_repairs, main.py:repair_board
- def doctor_scrub:3046 <- main.py:app_main, main.py:doctor_research_errors
- def doctor_search_titles:3052
- def doctor_research_errors:3059 - Unknown recorded errors -> public web search of the scrubbed error TYPE only. Suggestions are <- main.py:app_main, main.py:doctor_run_safe_repairs
- def srv_table_summary:3078 - B265: what the phone received from the server box table and price lane (for the Doctor report). <- main.py:app_main, main.py:doctor_server_overview
- def doctor_server_overview:3091 - B256: server-side box facts inside EVERY Doctor (Master too), so one report is enough. <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_extra_report:3111 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_run_safe_repairs:3121 <- main.py:app_main, main.py:doctor_auto_repair_poll, main.py:doctor_fix_run, main.py:go
- def doctor_auto_repair_poll:3162
- def repair_board:3177
- def show_logs:3182
- def repair_now:3189
- def safe_repair_all:3210
- def run:3211 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def toggle_auto_repair:3219
- def toggle_ask_major:3225
- def approve_pending:3227
- def run:3228 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def update_repair_board:3248 <- main.py:app_main, main.py:approve_pending, main.py:repair_board, main.py:repair_now
- def server_away_section:3266 - B246: what the Oracle server saw/did while the phone was away (read-only). <- main.py:app_main, main.py:reports
- def crypto_section:3306 <- main.py:app_main, main.py:crypto_tab
- def demo_section:3319 - B677 (owner 24 Dec "10x, 15%"): the SOL hedge on the Delta TESTNET (Demo, play money) - its own page, apart from paper. <- main.py:app_main
- def dashboard:3331
- def _watch_scrolled:3383
- def store_watch:3391 <- main.py:app_main, main.py:remove_stock, main.py:restore_default_watch, main.py:validate_and_add
- def all_watch_symbols:3394 <- main.py:add_watch, main.py:app_main, main.py:check_clone_v2_connection, main.py:configured_scan_symbols
- def watch_symbol_owner:3396 <- main.py:add_watch, main.py:app_main, main.py:validate_and_add
- def configured_scan_symbols:3399 <- main.py:app_main, main.py:current_filter_coverage, main.py:refresh_market
- def selection_symbols:3404 <- main.py:app_main, main.py:fetch_futures_context, main.py:search_symbols, main.py:symbol_search
- def sync_symbol_choices:3406 <- main.py:add_option_symbol, main.py:app_main, main.py:validate_and_add
- def symbol_search:3411 <- main.py:app_main, main.py:options, main.py:scanner_controls
- def search_symbols:3413
- def change_watch:3420 <- main.py:app_main, main.py:watchlist
- def validate_and_add:3426
- def add_watch:3476
- def set_filter:3493 <- main.py:app_main, main.py:watchlist
- def open_stock:3496 <- main.py:app_main, main.py:fill_watch, main.py:pick_open_ticket, main.py:pool_board_view
- def restore_default_watch:3513
- def ask_remove_stock:3523 <- main.py:app_main, main.py:fill_watch
- def _close:3524 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:pol_press, crypto_engine.py:step_filter
- def _yes:3526
- def remove_stock:3532 <- main.py:_yes, main.py:app_main, main.py:ask_remove_stock
- def compact_watch_signal:3539 <- main.py:app_main, main.py:fill_watch, main.py:watch_visible_tick
- def compact_five_engine_watch:3545
- def format_pass_seconds:3559 <- main.py:app_main, main.py:super_five_card, main.py:watch_candle_fresh_label
- def watch_candle_fresh_label:3565 - Separate from the LTP counter: how many selected shares hold a recent completed 1m candle. <- main.py:app_main, main.py:watch_visible_tick
- def server_lean:3604 - B316: (bias, percent) for a share from the server: scanner table 5m row first, else the average of the server boxes T/C/M/O that carry B/S numbers; None when th <- main.py:app_main, main.py:fill_watch, main.py:scanner_verdict_card, main.py:server_badge
- def undecided_text:3634 - B672: what an undecided share says - "• बराबर 50%" on a tie, "• 3/4 डेटा" while a box is empty. <- main.py:app_main, main.py:scanner_verdict_card, main.py:server_badge
- def side_pill:3640 - B665: the one direction badge of the watchlist cards and the Home pool board: ▲ तेज़ी 76% teal, ▼ मंदी 80% violet, anything undecided plain. <- main.py:app_main, main.py:pool_board_view, main.py:server_badge
- def server_badge:3646 <- main.py:app_main, main.py:fill_watch
- def server_bar:3652 <- main.py:app_main, main.py:fill_watch, main.py:scanner_verdict_card
- def move_hist_block:3663 - B492: compact move history in the watchlist card: per day the biggest rise / fall inside any 30 minutes (the journal's winning window is 5-30 min), when it star <- main.py:app_main, main.py:board_details, main.py:fill_watch, main.py:watch_body
- def tile:3673 <- crypto_page.py:CryptoPanel, crypto_page.py:dash_tiles, delta_demo_page.py:DemoPanel, delta_demo_page.py:money_box
- def tile2:3677 <- main.py:app_main, main.py:move_hist_block
- def _more:3695
- def watch_moves:3712 - B663: the closed card's history - the newest 5 days, each with the day's high and low in % of the open. <- main.py:app_main, main.py:board_details, main.py:watch_body
- def cell:3718 <- delta_rules_page.py:table, main.py:app_main, main.py:watch_moves, momentum_card.py:summary
- def watch_box_line:3726 - B663: the four counted boxes on one line - only the stronger side of each - and how many are filled. <- main.py:app_main, main.py:pool_board_view, main.py:watch_boxes
- def board_flip:3740
- def board_details:3743 - B671: a share in the board keeps what its card in the list had: 5 days of moves, its trades, and "पूरा" with the rest. <- main.py:app_main, main.py:pool_board_view
- def watch_trades_line:3747 <- main.py:app_main, main.py:board_details, main.py:watch_body
- def watch_boxes:3754 <- main.py:app_main, main.py:fill_watch, main.py:watch_flip, main.py:watch_visible_tick
- def watch_body:3756 - The part of a card under its name line: 3 short lines, or everything the card had before (closing row, 30-minute counts, M / S boxes, A / B, reasons, price age) <- main.py:app_main, main.py:fill_watch, main.py:watch_flip
- def watch_flip:3761
- def watch_agree_key:3772
- def share_count:3777 <- main.py:app_main, main.py:super_five_card, main.py:update_broker_info
- def watch_chip_counts:3780 <- main.py:app_main, main.py:watchlist
- def watch_pool_board:3789 - B442: the server pool board (3 indices + chosen shares + the other shares in batches); {} until the first server cards arrive. <- main.py:app_main, main.py:watch_pool_names
- def watch_pool_names:3796 <- main.py:app_main, main.py:fill_watch
- def watch_board_data:3801 - B671: the board on top of the Watchlist - the server's, or the last one that came (its prices then read old / closed), so no name jumps between <- main.py:app_main, main.py:build, main.py:watch_board_names, main.py:watch_index_board
- def watch_board_names:3812 - B671 (owner 23 Dec "BSE डबल हो गया"): the names the board really shows; the list below leaves them out. <- main.py:app_main, main.py:build, main.py:fill_watch, main.py:watch_chip_counts
- def watch_home_text:3818 - The line on Home that opens the Watchlist, with the same split as the page itself. <- main.py:app_main, main.py:morning_home
- def watch_vote_coverage:3823 - B547 (owner 12 Dec): are all 54 names (3 indices + the watchlist shares) joined to their OWN server row, and which cannot get a bot vote and why. <- main.py:app_main, main.py:fill_watch
- def flip:3843
- def watch_fold_tile:3854 <- main.py:app_main, main.py:fill_watch
- def toggle:3860
- def fill_watch:3876 <- main.py:_more, main.py:app_main, main.py:clear_watch_search, main.py:flip
- def watch_open_all:3991
- def clear_watch_search:3994
- def refresh_watch_batch:4010 <- main.py:app_main, main.py:dhan_quote_poll, main.py:refresh_after_resume, main.py:refresh_all_dhan_quotes
- def refresh_dhan_index_quotes:4161 - One serialized three-index cycle, independently throttled from equity snapshots. <- main.py:app_main, main.py:dhan_index_candle_poll, main.py:dhan_index_poll, main.py:refresh_after_resume
- def watch_hist_budget_wait_seconds:4349 <- main.py:app_main, main.py:continue_closed_watch_history, main.py:inspect, main.py:master_diagnostic_panel
- def resume_interrupted_closed_watch_history:4364 <- main.py:app_main, main.py:closed_hist_prime_poll
- def continue_closed_watch_history:4385
- def refresh_all_dhan_quotes:4491 <- main.py:app_main, main.py:check_again, main.py:dhan_quote_poll, main.py:doctor_run_action
- def dhan_quote_poll:4568
- def watch_cell_age_flags:4635 <- main.py:app_main, main.py:watch_visible_tick
- def watch_assessment_expired:4655 <- main.py:app_main, main.py:watch_visible_tick
- def watch_visible_tick:4665
- def tick_owner_current:4699 <- main.py:app_main, main.py:watch_visible_tick
- def filtered_member:4766 <- main.py:app_main, main.py:watch_visible_tick
- def watchlist:4889
- def persist_chart_settings:4930 <- main.py:app_main, main.py:chart_selection_changed, main.py:chart_style_apply, main.py:charts
- def choose_chart_tab:4940 <- main.py:app_main, main.py:charts
- def chart_selection_changed:4945
- def chart_style_apply:4952
- def chart_snapshot:4958 <- main.py:app_main, main.py:chart_analysis_panel, main.py:chart_candles, main.py:chart_filter_evidence
- def chart_sym_filters:4960 - Per-symbol chart filter memory (owner 28 Nov): NIFTY keeps its own, HDFCBANK its own, etc. <- main.py:app_main, main.py:chart_candles, main.py:chart_filter_panel_at, main.py:chart_toggle_filter
- def chart_toggle_filter:4966 <- main.py:app_main, main.py:chart_filter_panel_at
- def chart_filter_panel:4972 <- main.py:app_main, main.py:charts
- def chart_filter_panel_at:4974 - All 18 filters as chips for THIS symbol + engine verdict badges (same scanner_engine calculation). <- main.py:app_main, main.py:chart_filter_panel
- def chart_show_ohlc:4997 <- main.py:app_main, main.py:chart_candles
- def chart_set_bars:5004 <- main.py:app_main, main.py:chart_candles
- def chart_candles:5006 <- main.py:app_main, main.py:charts
- def drawing_action:5068 <- main.py:app_main, main.py:charts
- def open_positions:5081 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:auto_position, clone_v2_gateway.py:auto_px_src
- def trade_history:5083 <- main.py:app_main, main.py:chart_paper_trade, main.py:dashboard_positions, main.py:exit_paper
- def position_pnl:5085 <- main.py:app_main, main.py:chart_position_text, main.py:dashboard_positions
- def exit_paper:5096 <- main.py:app_main, main.py:chart_paper_trade, main.py:dashboard_positions
- def chart_paper_trade:5117
- def chart_position_text:5167
- def dashboard_positions:5172
- def chart_analysis_panel:5187 <- main.py:app_main, main.py:charts
- def fmt:5192 <- auto_bot.py:night_lines, main.py:app_main, main.py:chart_analysis_panel
- def chart_filter_evidence:5198 <- main.py:app_main, main.py:charts
- def charts:5231
- def resample_bars:5298 - B316: build N-minute candles from the server's 1m candles (phone never asks Dhan for a chart). Bars are [ts,o,h,l,c,v]. <- main.py:app_main, main.py:load_chart
- def load_chart:5311 <- main.py:app_main, main.py:visible_chart_poll
- def visible_chart_poll:5373
- def load_comparison:5382
- def monthly_expiry:5412 <- main.py:app_main, main.py:option_dates
- def option_dates:5417 <- main.py:app_main, main.py:preview_expiries
- def eligible:5420 <- main.py:app_main, main.py:option_dates
- def refresh_option_expiry:5439 <- main.py:add_option_symbol, main.py:app_main, main.py:import_backup, main.py:open_matching_scanner_options
- def add_option_symbol:5458
- def choose_option_tab:5477
- def choose_strategy:5481
- def tk_editing:5493 <- main.py:app_main, main.py:handler, main.py:option_pair_changed, main.py:tk_changed
- def strike_who:5495 <- main.py:app_main, main.py:option_pair_changed, main.py:ticket_pick
- def option_pair_changed:5497
- def option_paper_action:5505
- def tk_ref:5534 - B303: with a waiting price every maths (SL %, target, averaging) is worked from THAT price, else from the live premium. <- main.py:app_main, main.py:ticket_server_open, main.py:tk_autofill, main.py:tk_recalc
- def tk_recalc:5542 <- main.py:app_main, main.py:handler, main.py:pick_open_ticket, main.py:run
- def tk_srv_preview:5613 - B250: the server's own engine maths is the source of truth; the phone's is an estimate.
- def tk_autofill:5651 - B308: fills waiting price, avg 1/2 (price+lots), SL and target by itself; every box stays editable. <- main.py:app_main, main.py:handler, main.py:run, main.py:ticket_pick
- def _fv:5655 <- main.py:app_main, main.py:tk_autofill, main.py:tk_rewait
- def untouched:5662 <- main.py:app_main, main.py:tk_autofill
- def tk_rewait:5719 - B356 (owner 03 Dec): when the owner types his OWN waiting price, the averaging levels, SL, target and lots are re-worked around THAT price <- main.py:app_main, main.py:handler, main.py:tk_changed
- def _fv:5722 <- main.py:app_main, main.py:tk_autofill, main.py:tk_rewait
- def _f_is_sl_user:5758 <- main.py:app_main, main.py:handler, main.py:tk_changed
- def tk_changed:5761 <- main.py:app_main
- def handler:5762 <- server.py:create_app, server.py:guarded, server.py:history_singleflight
- def ticket_pick:5781 - Row tap: fill strike/contract/premium; SL default 4%, target left for the owner. <- main.py:_go, main.py:_tap, main.py:app_main, main.py:option_chain_preview
- def strike_follow_now:5804 - B684 (the BSE ticket kept another name's strike, 24 Dec): when the name or the expiry changes, the strike, its price and the levels made
- def ticket_expiry:5819 <- main.py:app_main, main.py:ticket_card
- def ticket_expiry_date:5822 <- main.py:_chip, main.py:app_main, main.py:option_chain_preview
- def tk_rebase_from_server:5827 - B368 (owner 03 Dec): the ticket's premium comes from the chain, which can be minutes old; the server fills at its LIVE premium and refuses levels that no longer <- main.py:app_main, main.py:ticket_server_open
- def ticket_server_open:5845
- def ticket_place:5905
- def ticket_card:5907
- def sidebtn:5909
- def option_chart_context:5945 <- main.py:app_main, main.py:load_option_history
- def load_option_history:5947
- def option_chart_panel:5955
- def quote_caption:5965 <- main.py:app_main, main.py:charts, main.py:component_status, main.py:data_source_panel
- def data_source_panel:5981
- def changed:5984
- def server_chain_apply:6000 - B310: for the nearest expiry the phone reads the chain the SERVER already holds (the runner refreshes the viewed chain every <- main.py:app_main, main.py:refresh_selected_options
- def refresh_selected_options:6040 <- main.py:app_main, main.py:option_poll, main.py:refresh_after_resume, main.py:replay_latest_option_selection
- def server_chain_retry:6064
- def replay_latest_option_selection:6187
- def option_poll:6192
- def top5_option_poll:6221 - Paced, read-only option-chain refresh for Super Five candidates (J3).
- def chain_age:6252 <- main.py:app_main, main.py:top5_option_poll
- def roster_chain_age:6294 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest, main.py:doctor_timers
- def roster_load_option_chain:6301 - One paced read-only chain load for any verified underlying; True when cached. <- main.py:app_main, main.py:doctor_run_action, main.py:roster_option_poll
- def roster_option_candidates:6364 <- main.py:app_main, main.py:doctor_timers, main.py:roster_option_poll
- def add:6366 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:bank_fetch
- def roster_option_poll:6375
- def selected_option_rows:6420 <- main.py:app_main, main.py:component_status, main.py:help_status, main.py:option_chain_preview
- def option_metrics:6429
- def cnum:6450 - Compact Indian units for a crowded chain: 1.09Cr / 29.2L / 5.4K. <- main.py:app_main, main.py:oi_change, main.py:option_chain_preview, main.py:value
- def option_chain_preview:6459 <- main.py:app_main, main.py:options
- def _fl:6506 <- main.py:_go, main.py:_tap, main.py:app_main, main.py:option_chain_preview
- def _cell:6520 <- main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def _t:6523 - B663 (12 सुधार): 12.5 for figures, 11+ for the %, one step up / down with the app's S/M/L/XL choice; a figure too wide for its column shrinks just enough to fit <- main.py:_chip, main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def value:6530 <- main.py:app_main, main.py:option_chain_preview, momentum_paper.py:day_job, momentum_paper.py:fill
- def oi_change:6535 <- main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def oi_cell:6543 <- main.py:app_main, main.py:option_chain_preview
- def _tap:6558 <- main.py:app_main, main.py:option_chain_preview
- def _go:6561
- def _chip:6595 <- main.py:app_main, main.py:option_chain_preview
- def cell_value:6631 <- main.py:app_main, main.py:option_chain_preview
- def market_state_chip:6658
- def pick_chain_index:6666 <- main.py:app_main, main.py:open_stock
- def options:6673
- def set_opt_mode:6678 <- main.py:app_main, main.py:mode_btn, main.py:options
- def run:6679 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def mode_btn:6683 <- main.py:app_main, main.py:options
- def ssk_store_read_async:6725 <- main.py:app_main, main.py:ssk_auto_login
- def ssk_store_write_async:6736 <- main.py:app_main, main.py:check_clone_v2_connection
- def pin_connect:6750 - mobile + PIN -> server gives a revocable session key (the SSK never comes to the phone); then the normal connect runs with it. <- main.py:app_main, main.py:pin_create_run, main.py:pin_login_run
- def pin_login_run:6761
- def pin_create_run:6770 - First time (or reset): needs the SSK typed above + mobile + a new PIN; then signs in with the PIN so the SSK is not kept.
- def update_broker_info:6796 <- main.py:app_main
- def revoke_and_clear:6814
- def clear_broker_credentials:6830
- def pairing_diagnostic:6832 <- main.py:app_main, main.py:start_dhan_authorization
- def connect_angel:6837
- def start_dhan_authorization:6843
- def check_existing_token:6861
- def request_consent:6877
- def open_dhan_authorization:6914
- def start_clone_dhan_browser_login:6916
- def open_clone_dhan_browser_login:6947
- def redeem_clone_code:6953
- def fmt_seen:6969 <- main.py:app_main, main.py:devices_refresh, main.py:pin_sessions_refresh
- def devices_refresh:6973 <- main.py:app_main, main.py:remove, main.py:toggle
- def toggle:6980
- def remove:6982 <- brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_guard
- def add_device_dialog:6991
- def make:6994
- def pin_sessions_refresh:7004 <- main.py:app_main, main.py:out
- def out:7012 <- delta_rules.py:Rules, delta_rules.py:close
- def pset_load:7029
- def pset_save:7036
- def paper_settings_card:7044 <- main.py:app_main, main.py:settings
- def ab_mark_dirty:7058
- def ab_paint_status:7067 <- main.py:ab_load, main.py:ab_save, main.py:app_main
- def _tog:7084
- def ab_load:7090
- def ab_fill:7101 <- main.py:ab_load, main.py:ab_name_changed, main.py:ab_save, main.py:app_main
- def ab_name_changed:7106
- def ab_save:7110
- def ab_refresh_due:7128 <- main.py:app_main, main.py:auto_bot_card, main.py:options
- def auto_bot_card:7131 <- main.py:app_main, main.py:options
- def device_control_section:7140 <- main.py:app_main, main.py:settings
- def check_clone_v2_connection:7149 <- main.py:app_main, main.py:pin_connect, main.py:redeem_clone_code, main.py:ssk_auto_login
- def check_clone_v2_gateway:7274
- def disconnect_clone_v2_gateway:7277
- def closed_session_index_snapshot:7290 <- main.py:app_main, main.py:dhan_quote_poll, main.py:doctor_run_action
- def check_clone_v2_market_quotes:7325
- def check_clone_v2_market:7357
- def matching_futures_context_for_symbol:7365 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:inspect_active
- def fetch_futures_context:7373
- def fetch_futures_context_tap:7418
- def explain_broker_connection:7421
- def preview_expiries:7459 <- main.py:app_main, main.py:update_expiry
- def update_expiry:7464 <- main.py:app_main, main.py:import_backup
- def bot_values:7523 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot, main.py:paper_run
- def check_trade_risk:7543 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot, main.py:chart_paper_trade
- def calculate_bot:7545
- def paper_day:7554 <- main.py:app_main, main.py:paper_risk_ledger
- def paper_risk_ledger:7556 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:chart_paper_trade, main.py:exit_paper
- def bot_paper_action:7579 <- main.py:app_main, main.py:check_paper_protection, main.py:paper_run, main.py:paper_tick
- def bot_paper_action_locked:7584 <- main.py:app_main, main.py:bot_paper_action
- def paper_trade:7669
- def validate_field:7711 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:chart_paper_trade, main.py:check_paper_protection
- def save_control:7727 <- main.py:app_main, main.py:bind_saved, main.py:changed, main.py:legacy_save_settings
- def save_page:7740 <- main.py:app_main, main.py:save_footer, main.py:save_settings
- def belongs:7741 <- main.py:app_main, main.py:save_page
- def save_footer:7752
- def save_settings:7754
- def legacy_save_settings:7756
- def choose_settings_tab:7765
- def help_box:7768 <- main.py:app_main, main.py:scanner_content
- def check_paper_protection:7770
- def protection_clock:7791
- def paper_run:7805 <- main.py:app_main, main.py:paper_control_card
- def paper_tick:7818 <- main.py:app_main, main.py:timed_paper_tick
- def timed_paper_action:7873 <- main.py:app_main, main.py:paper_trading_center
- def timed_paper_tick:7880
- def paper_control_card:7887 <- main.py:app_main, main.py:paper_trading_center
- def paper_journal_card:7889 <- main.py:app_main, main.py:paper_trading_center
- def paper_bot_config_controls:7894 <- main.py:app_main, main.py:save_active_paper_slot, main.py:switch_paper_bot
- def save_active_paper_slot:7910 <- main.py:_save_profile_change, main.py:app_main, main.py:bot_paper_action_locked, main.py:paper_profit_preset
- def switch_paper_bot:7914
- def paper_profit_preset:7942 <- main.py:app_main, main.py:paper_trading_center
- def paper_dhan_reference:7951 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, main.py:paper_trading_center
- def paper_mark_pnl_preview:7965 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, main.py:paper_trading_center
- def paper_trading_center:7982
- def undo_setting:8054
- def backup_payload:8070 <- main.py:app_main, main.py:export_backup
- def export_backup:8086 <- main.py:app_main, main.py:copy_backup
- def copy_backup:8090
- def import_backup:8095
- def display_setting_time:8159
- def filter_five_diagnostic_panel:8165 - Read-only error inspector for selected Scanner filters and T/C/N/F/O. <- main.py:app_main, main.py:v3_live_building_panel
- def inspect:8173 <- dhan_renewal_inspect.py:main
- def master_diagnostic_panel:8664 - One-cache-capture master report across independent feature segments. <- main.py:app_main, main.py:doctor_collect_reports, main.py:v3_live_building_panel
- def inspect:8679 <- dhan_renewal_inspect.py:main
- def quote_ok:8688 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, morning_pick.py:MorningBot
- def adapter_row:9038 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel
- def inspect_active:9286
- def cached_price:9294 <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def v3_live_building_panel:9491
- def check_again:9501
- def run_cached_test:9561
- def diagnostic_owner_current:9575 <- main.py:app_main, main.py:input_current, main.py:run_cached_test, main.py:v3_live_building_panel
- def input_current:9592 <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:run_cached_test
- def settings:9782
- def _set_scale:9786 <- main.py:app_main, main.py:settings
- def store_filters:9894 <- main.py:add_filter_slot, main.py:app_main, main.py:remove_added_filter, main.py:reset_default_filters
- def filter_availability:9906 <- main.py:add_filter_slot, main.py:app_main
- def remove_added_filter:9915 <- main.py:app_main, main.py:central_filter_settings, main.py:filter_checkbox_changed, main.py:filter_edit
- def add_filter_slot:9926 <- main.py:app_main, main.py:central_filter_settings, main.py:filter_checkbox_changed, main.py:filter_edit
- def tradingview_url:9959 <- main.py:app_main, main.py:scanner_compact_chart
- def lightweight_payload:9971 <- main.py:app_main, main.py:push_chart_data, main.py:scan_market, main.py:tradingview_widget_html
- def tradingview_widget_html:9982 <- main.py:app_main, main.py:sync_visible_chart, main.py:tv_load_widget
- def tv_set_status:10042 <- main.py:app_main, main.py:chart_console, main.py:push_chart_data, main.py:scan_market
- def tv_load_widget:10049 <- main.py:app_main, main.py:sync_visible_chart
- def push_chart_data:10106 <- main.py:app_main, main.py:chart_console, main.py:sync_visible_chart, main.py:tv_load_widget
- def tv_started:10125
- def tv_ended:10129
- def chart_console:10136
- def tv_error:10155
- def tv_retry:10162
- def chart_provider_change:10171
- def reset_default_filters:10179
- def filter_checkbox_changed:10185
- def filter_edit:10191 <- main.py:app_main, main.py:central_filter_settings
- def refresh_scan_age:10203 <- main.py:app_main, main.py:auto_scan_changed, main.py:auto_scan_loop, main.py:publish_selected_result
- def scan_age_clock:10221
- def auto_scan_changed:10228
- def refresh_cached_scanner_signal:10239
- def shared_history:10268 - Newest verified-source *matching timeframe* candle series, never LTP age. <- main.py:app_main, main.py:capture, main.py:continue_closed_watch_history, main.py:dhan_index_candle_poll
- def revision_order:10419
- def server_watch_signal:10432 - B386 (owner 03 Dec 17:04): while an order is running the phone must not redo 51 names of analysis. When the server's scanner table is fresh the <- main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:watch_three_minute_signal
- def watch_three_minute_signal:10442 - Use matching 1m Dhan history; retain prior HIST votes on transient gaps. <- main.py:app_main, main.py:compact_five_engine_watch, main.py:fill_watch, main.py:five_engine_chips
- def historical_or_wait:10451 <- main.py:app_main, main.py:watch_three_minute_signal
- def watch_three_minute_worker_input:10483 <- main.py:app_main, main.py:prepare_watch_three_minute_signal
- def compute_watch_three_minute_worker:10496
- def prepare_watch_three_minute_signal:10502 <- main.py:app_main, main.py:watch_all_local_analysis, main.py:watch_visible_tick
- def watch_all_local_analysis:10538
- def remember_candle_failure:10557 <- main.py:app_main, main.py:dhan_index_candle_poll, main.py:load_one, main.py:refresh_market
- def current_filter_coverage:10572 <- main.py:app_main, main.py:data_overview
- def clear_scan_failure:10575 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:scan_market
- def selected_presentation:10589 <- main.py:app_main, main.py:publish_selected_result, main.py:shared_filter_report
- def publish_selected_result:10603 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:trigger_scan
- def refresh_shared_analysis:10614 <- main.py:app_main, main.py:load_one, main.py:refresh_market, main.py:scan_market
- def shared_owner_current:10635 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:shared_symbol_current
- def shared_symbol_current:10639 <- main.py:app_main, main.py:refresh_shared_analysis
- def matching_option_context_for_symbol:10715 - Use exact-generation and underlying option evidence, never another symbol. <- main.py:app_main, main.py:enrich_context_filter_rows, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def enrich_context_filter_rows:10770 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- def shared_filter_report:10813 <- main.py:app_main, main.py:publish_selected_result
- def sync_visible_chart:10831 <- main.py:app_main, main.py:scanner_fast_signal_loop
- def _table_fresh_safe:10890 <- main.py:app_main, main.py:scanner_fast_signal_loop
- def scanner_fast_signal_loop:10893
- def auto_scan_loop:10909
- def scan_closed_auto_hist:10963
- def trigger_scan:10984 <- main.py:add_filter_slot, main.py:app_main, main.py:choose_timeframe, main.py:filter_mode_changed
- def refresh_scan_boxes:11033 <- main.py:app_main, main.py:scan_market, main.py:scanner_content, main.py:shared_filter_report
- def scan_num:11045 <- main.py:app_main, main.py:scan_market
- def scanner_chart_toggle:11050
- def filter_mode_changed:11055
- def filter_mode_control:11066 <- main.py:app_main, main.py:central_filter_settings
- def scanner_chart_filter:11071
- def scanner_chart_style_change:11079
- def choose_timeframe:11084 <- main.py:app_main, main.py:scanner_compact_chart
- def scanner_compact_chart:11088
- def ema_series:11169 <- main.py:app_main, main.py:scanner_compact_chart
- def open_matching_scanner_options:11184
- def scanner_option_context:11193 - Display cached Dhan option metrics without treating them as scanner votes.
- def scanner:11236
- def safe_scanner_widget:11247 <- main.py:app_main, main.py:scan_market, main.py:scanner_content
- def central_filter_settings:11254 <- main.py:app_main, main.py:scanner_controls
- def _tile:11258 <- main.py:app_main, main.py:central_filter_settings
- def filter_panel_changed:11297
- def open_filter_settings:11304
- def scanner_controls:11306 <- main.py:app_main, main.py:scanner_content
- def scanner_verdict_card:11329 - B316: Scanner top strip: chosen share, big green/red verdict with percentage and the green/red bar (server lean). <- main.py:app_main, main.py:scanner_content
- def scanner_content:11342 <- main.py:app_main, main.py:scanner
- def run_scan:11354
- def restart_latest_scan:11386
- def selected_fusion_owner:11394 <- main.py:app_main, main.py:owner, main.py:scan_market, main.py:selected_combined
- def selected_combined:11401 <- main.py:app_main, main.py:scan_market
- def owner:11409 <- main.py:app_main, main.py:selected_combined
- def scan_market:11422 <- main.py:app_main, main.py:auto_scan_loop, main.py:restart_latest_scan, main.py:retry_selected_data
- def ema:11546 <- chart_indicators.py:chart_indicators, crypto_engine.py:votes, main.py:app_main, main.py:scan_market
- def normal_cdf:11695 <- main.py:app_main, main.py:model, main.py:scan_market
- def model:11696 <- main.py:app_main, main.py:scan_market
- def bind_saved:11853 <- main.py:app_main
- def changed:11858
- def _save_profile_change:11887
- def provider_changed:11893 <- main.py:app_main, main.py:broker_changed, main.py:check_clone_v2_connection, main.py:disconnect_clone_v2_gateway
- def broker_changed:11930
- def source_change:11935
- def trade_title:11944 - B473 (owner 09 Dec): the deal's NAME is big and bold, with a green CE / red PE chip, so which deal it is shows at one glance. <- main.py:app_main, main.py:desk_positions_build, main.py:desk_trade_row, main.py:server_cards_view
- def rest_of:11955 <- main.py:app_main, main.py:desk_positions_build, main.py:desk_trade_row, main.py:waiting_block
- def desk_trade_row:11958 - B473: one deal = bold name + CE/PE chip, then the old detail line in its profit/loss colour. <- main.py:app_main, main.py:desk_orders_body
- def desk_text:11971 <- main.py:app_main, main.py:desk_alert_card
- def desk_old:11974 - B607 (owner 17 Dec): too old to show - except the copy saved on the phone, shown at app open with its time until fresh data comes. <- main.py:app_main, main.py:pool_board_rows, main.py:server_cards_view
- def disk_age_note:11979 <- main.py:app_main, main.py:desk_orders_body
- def desk_now_ok:11985 <- main.py:app_main, main.py:server_candles_preload_poll, main.py:server_desk_poll, main.py:server_scanner_poll
- def picks_data:11987 - B346: the server's 11-name pick board (ITM-1/2 premium worth watching / taking). None while absent or older than 4 minutes. <- main.py:app_main, main.py:picks_card
- def pick_open_ticket:11996 - Board row -> Options ticket, filled with the board's strike, premium, lots, stop and target (all still editable). <- main.py:app_main, main.py:pick_dialog, main.py:to_ticket, main.py:to_ticket_wait
- def pick_take_run:12016
- def pick_dialog:12024 <- main.py:app_main, main.py:picks_card_build
- def close:12025 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def to_ticket:12028
- def to_ticket_wait:12030
- def to_bot:12032
- def _paint:12042 <- main.py:_h, main.py:_pick, main.py:app_main, main.py:pick_dialog
- def _pick:12049 <- delta_demo.py:clean_settings, delta_demo.py:clean_side, main.py:_col, main.py:app_main
- def _h:12050
- def _col:12053 <- main.py:app_main, main.py:pick_dialog, server_cards.py:build
- def morning_ui:12088 <- main.py:app_main, main.py:morning_home
- def morning_on:12091 <- main.py:app_main, main.py:build, main.py:market_board_card, main.py:picks_card
- def morning_send:12093
- def morning_ask:12099 <- main.py:app_main, main.py:morning_ask_skip
- def yes:12100
- def morning_ask_skip:12104
- def morning_ask_close:12106
- def yes:12107
- def morning_home:12112
- def watch_index_board:12118 - B667: the 3 indices and BSE live at the top of the Watchlist while Home shows the morning's names. <- main.py:app_main, main.py:watchlist
- def build:12120 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def picks_card:12127 - B359: the 11-row board is rebuilt only when the server's board changed (it is ~100 controls; rebuilding it on every Home paint caused 1-3 s stalls).
- def picks_card_build:12138 <- main.py:app_main, main.py:picks_card
- def pool_board_rows:12173 - B327: the pool board the SERVER built (3 indices + chosen shares). None when absent/old -> the old server-table board is used. <- main.py:app_main, main.py:build, main.py:market_board_card, main.py:watch_board_data
- def pool_board_view:12180 <- main.py:app_main, main.py:build, main.py:market_board_card, main.py:watch_index_board
- def market_board_card:12220 <- main.py:app_main, main.py:dashboard
- def build:12223 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def ota_resume_apply:12240 - B550: staged OTA code + the app comes back to the front -> reopen itself once (2.4.0+ only, never in the first minute). <- main.py:app_main, main.py:lifecycle_changed
- def prefs_sync_loop:12252 - B550: first connected run on a fresh install restores the settings from the server; after that every change is kept there.
- def ota_next_staged:12289 - B345: newer OTA code is downloaded and waits for the next start. <- main.py:app_main, main.py:build, main.py:copy_full_report, main.py:ota_resume_apply
- def app_restart:12296 - B345: safe close so the next (manual) start applies the staged code. A started bad-start counter is cleared first. <- main.py:app_main, main.py:ota_resume_apply, main.py:prefs_sync_loop
- def update_run_check:12318 <- main.py:app_main, main.py:update_bar
- def work:12321 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def update_open:12332 <- main.py:app_main, main.py:update_install
- def update_install:12335 - B345: download inside the app (progress bar), check the file, then hand it to the Android installer. Falls back to the browser.
- def paint:12342 <- crypto_page.py:CryptoPanel, crypto_page.py:flash_soon, crypto_page.py:patch_many, crypto_page.py:pick_view
- def work:12345 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def prog:12351
- def update_body:12374 <- main.py:app_main, main.py:update_tile
- def update_tile:12400 <- main.py:app_main, main.py:settings
- def update_bar:12402 <- main.py:app_main, main.py:dashboard
- def build:12403 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def momentum_card:12425 - Owner 23 Dec "कैश में शेयर खरीद के और वेट करके", 24 Dec "डैशबोर्ड पर दिखता": momentum shares, paper only - money, profit beside NIFTY and the best and
- def tap:12432
- def shadow_card:12438 - B512: the shadow measurements (no vote): how often each candidate filter's lean was right 15 minutes later, today. Display only. <- main.py:app_main, main.py:dashboard
- def build:12440 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def f18_card:12453 - B299: 9:20 lock of up to 18 filters for NIFTY/BANKNIFTY/SENSEX. Display only - never a vote.
- def build:12455 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def oi_lock_card:12472 - B295: OI lock strip at the very top of Home. Display only - never counted as a vote.
- def build:12474 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def pick_slot:12478 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def run:12479 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def pick_preset:12499 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def run:12500 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def set_names:12504
- def desk_set_msg:12515
- def desk_fetch:12517 <- main.py:app_main, main.py:copy_full_report, main.py:desk_keep, main.py:desk_report_run
- def desk_keep:12523 - B642 (owner 21 Dec "पूरा पेज आ रहा है और जा रहा है"): a failed read (timeout / HTTP error) comes back as {"ok":False}, which is <- main.py:app_main, main.py:copy_full_report, main.py:live_orders_fast_poll, main.py:request_desk_refresh
- def closed_tile:12529 - B366 (owner 03 Dec): settled (closed/cancelled) trades are folded away by default - only live / waiting trades fill the page. One tap opens the list; the choice <- main.py:app_main, main.py:day_rows, main.py:desk_orders_body, main.py:desk_positions_build
- def keep:12531 <- crypto_page.py:CryptoPanel, crypto_page.py:page_state
- def manual_open_ids:12536 - B663: ids of open hand-placed trades (an old server that sends no bot mark: every open trade counts, so none loses its edit button). <- main.py:app_main, main.py:desk_orders_body, main.py:server_paper_section
- def server_cards_view:12542 - B304: paint the blocks the SERVER built (title/lines/whitelisted buttons). None when absent or old -> the local layout below is used. <- main.py:app_main, main.py:desk_orders_body
- def desk_orders_body:12573
- def pick_period:12578 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body
- def run:12579 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def pick_mode:12582 <- main.py:app_main, main.py:desk_orders_body
- def run:12583 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def end_btn:12597 <- main.py:app_main, main.py:desk_orders_body
- def desk_advice_body:12619
- def desk_report_run:12635
- def desk_copy:12640
- def desk_report_body:12645
- def desk_alert_card:12652
- def desk_host:12658 <- main.py:app_main, main.py:dashboard, main.py:desk_positions_card, main.py:desk_tile
- def desk_data_unchanged:12661 - B366: the periodic repaint (every 15 s) rebuilt every Home/Options tile even when nothing had changed - the page then stalled 1-3 s for no reason. <- main.py:app_main, main.py:request_desk_refresh, main.py:run
- def desk_hosts_refresh:12673 <- main.py:_flip, main.py:_more, main.py:_unflash, main.py:app_main
- def desk_tile:12690 <- main.py:app_main, main.py:desk_options_tiles, main.py:desk_report_tile, main.py:reports
- def build:12691 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def changed:12694
- def desk_orders_sub:12707
- def desk_advice_sub:12710
- def desk_review_sub:12714
- def desk_review_body:12717
- def desk_options_tiles:12735 <- main.py:app_main, main.py:options
- def desk_report_tile:12741
- def freeze_save:12747 <- main.py:app_main, main.py:freeze_heartbeat, main.py:freeze_watchdog
- def doctor_market_open:12755 <- main.py:app_main, main.py:doctor_auto_apply, main.py:doctor_auto_scan_poll, main.py:doctor_fix_run
- def doctor_collect_reports:12758 - Run the two existing read-only phone reports and return (master, active) as dicts.
- def doctor_scan:12769 <- main.py:app_main, main.py:doctor_auto_scan_poll, main.py:doctor_fix_run, main.py:go
- def doctor_copy:12815 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_button_row
- def run:12816 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def sc_refresh_buttons:12826 <- main.py:app_main, main.py:sc_sync_on_open, main.py:sc_watch, main.py:server_action_run
- def sc_watch:12835 - B290: wait for ONE job (queued -> running -> result). No 2-minute give-up; the server's own pending/running flags decide. <- main.py:app_main, main.py:server_action_run
- def server_action_run:12853 <- main.py:app_main, main.py:doctor_auto_apply, main.py:server_update_restart_run
- def sc_sync_on_open:12879 - Settings opened: show the job that is still running, or the last result.
- def server_action_ask:12890 <- main.py:app_main, main.py:sc_make_buttons
- def run:12891 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def go:12894 <- main.py:app_main, main.py:page_menu
- def server_update_restart_run:12901
- def sc_make_buttons:12911 <- main.py:app_main, main.py:server_control_card
- def _ur:12916
- def go:12918 <- main.py:app_main, main.py:page_menu
- def server_control_card:12929 <- main.py:app_main, main.py:settings
- def copy_out:12930
- def doctor_status_text:12937 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:doctor_home_strip
- def conn_strip:12948 - B629 (owner 20 Dec): one small line on top of Home - phone<->server and server<->Dhan, live whether the market is open or not.
- def flip:12970
- def doctor_home_strip:12976 <- main.py:app_main, main.py:dashboard
- def build:12977 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def tapped:12999
- def doctor_fix_run:13007 <- main.py:app_main, main.py:build, main.py:doctor_card_host
- def run:13008 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def go:13010 <- main.py:app_main, main.py:page_menu
- def yes:13026
- def doctor_card_host:13033 <- main.py:app_main, main.py:reports
- def build:13034 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def send_whatsapp:13059
- def doctor_auto_apply:13075 - B310 (owner's standing yes, 01 Dec): after each scan the Doctor itself runs ONE whitelisted, guarded server action for a <- main.py:app_main, main.py:doctor_auto_scan_poll
- def doctor_auto_scan_poll:13100
- def capital_values:13112 <- main.py:app_main, main.py:capital_card, main.py:capital_summary, main.py:desk_positions_build
- def num:13113 <- auto_bot.py:premium_strength, main.py:app_main, main.py:capital_values, main.py:paper_edit_dialog
- def capital_changed:13119 <- main.py:app_main, main.py:capital_card
- def handler:13120 <- server.py:create_app, server.py:guarded, server.py:history_singleflight
- def capital_card:13127 <- main.py:app_main, main.py:settings
- def capital_summary:13134 <- main.py:app_main, main.py:desk_positions_build, main.py:tk_autofill, main.py:tk_caps_render
- def home_age_text:13138 - B359: '9 मि' / '1 घं 12 मि' since the trade opened (server clock seconds). <- main.py:app_main, main.py:home_trade_detail
- def home_trade_detail:13145 - B359 (owner 03 Dec), B663: entry -> now, quantity and time; stop - bar - target; what each would pay. The rest (age advice, average, <- main.py:app_main, main.py:desk_positions_build
- def pl_txt:13177 - B663: one money format everywhere: +₹364 / -₹822, green or red only for profit / loss. <- main.py:app_main, main.py:closed_row, main.py:desk_trade_row, main.py:watch_trades_line
- def order_net:13181 <- main.py:app_main, main.py:closed_row
- def closed_row:13183 - B663: a settled deal = one line (side chip, name, how it ended, net profit / loss after costs); a tap shows the old full line. <- main.py:app_main, main.py:day_rows, main.py:desk_orders_body, main.py:desk_positions_build
- def flip:13195
- def pos_more_on:13202 <- main.py:app_main, main.py:bot_lines, main.py:desk_positions_build
- def pos_more_flip:13203
- def pos_tile:13205 <- main.py:app_main, main.py:desk_positions_build
- def bot_lines:13208 - The auto-bot's one status line; its per-name lines open with the rest of the details (the board already says each name's reason). <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build
- def desk_positions_build:13215
- def waiting_block:13225 - B374 (owner 03 Dec): waiting (pullback) orders are listed on Home with a cancel button; a cancelled one stays visible in the folded tile. <- main.py:app_main, main.py:desk_positions_build
- def _wc:13237
- def yes:13238
- def day_rows:13245 - B320 (owner 02 Dec): today's result stays on Home after the trades close - total, wins/losses, each closed trade, auto-bot line. <- main.py:app_main, main.py:desk_positions_build
- def _grp:13287 <- main.py:app_main, main.py:desk_positions_build
- def _flip:13323
- def _home_close:13344
- def yes:13345
- def _home_edit:13350
- def _toggle_carry:13355
- def _toggle_guard:13360
- def desk_positions_card:13374 <- main.py:app_main, main.py:dashboard
- def apply_edit:13377
- def position_live_col:13382 - The SAME fields as the ticket (SL, target, average), now with live captions; closed orders show the result. <- main.py:app_main, main.py:position_live_host
- def on_chip:13394 <- main.py:adv_controls, main.py:app_main
- def val:13398 <- main.py:app_main, main.py:paper_edit_dialog, main.py:position_live_col
- def position_live_host:13409 <- main.py:app_main, main.py:server_paper_section
- def tk_cols:13421 <- main.py:app_main, main.py:tk_advice_run, main.py:tk_caps_render
- def tk_adv_key:13423 <- main.py:app_main, main.py:tk_advice_run, main.py:tk_caps_render
- def tk_adv_schedule:13425 <- main.py:app_main, main.py:tk_recalc
- def tk_why_none:13431 - Why no market-based advice can even be asked for (shown under the fields, never silent). <- main.py:app_main, main.py:tk_caps_render
- def tk_chip_apply:13439
- def run:13440 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def adv_controls:13459 - Spec lines (v3_inline_advice) -> small captions; a chip becomes a tap button (nothing fills by itself). <- main.py:app_main, main.py:position_live_col, main.py:tk_caps_render
- def tk_caps_render:13468 - Rebuild every caption from the cached advice + what is typed right now (no network; runs on each keystroke). <- main.py:app_main, main.py:tk_adv_schedule, main.py:tk_advice_run, main.py:tk_recalc
- def fnum:13496 <- main.py:app_main, main.py:tk_caps_render
- def tk_advice_run:13536
- def request_desk_refresh:13562 <- main.py:_home_close, main.py:_toggle_carry, main.py:_toggle_guard, main.py:_wc
- def run:13566 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def report_kind_box:13617 <- main.py:app_main, main.py:report_kind_body, main.py:report_kind_run
- def report_kind_run:13621
- def report_kind_body:13628 <- main.py:app_main, main.py:reports
- def desk_period_lines:13631 <- main.py:app_main, main.py:copy_full_report, main.py:desk_period_body
- def desk_period_body:13638 <- main.py:app_main, main.py:reports
- def pick_period:13640 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body
- def run:13641 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def report_track_body:13653 <- main.py:app_main, main.py:reports
- def copy_full_report:13658
- def report_button_row:13738 <- main.py:app_main, main.py:dashboard
- def reports:13747
- def fold:13749 <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, crypto_page.py:paint, crypto_page.py:policy_box
- def crypto_tab:13766
- def remember_scroll:13773
- def restore_scroll:13782
- def language_panel:13787 <- main.py:app_main, main.py:render_page
- def change_language:13790
- def drain_navigation:13803 <- main.py:app_main, main.py:navigate_to
- def navigate_to:13819 <- main.py:app_main, main.py:drain_navigation, main.py:go, main.py:morning_home
- def wrap_delta_section:13851 <- main.py:app_main, main.py:options, main.py:scanner_content
- def refresh_mounted_data_sections:13858 <- main.py:app_main, main.py:flush_view_refresh
- def flush_view_refresh:13893
- def request_view_refresh:13924 <- main.py:add_filter_slot, main.py:app_main, main.py:build, main.py:closed_session_index_snapshot
- def select:13930 <- main.py:_set_scale, main.py:add_option_symbol, main.py:app_main, main.py:change_language
- def render_kept:13941 - B618 fix 2 (owner 18 Dec): re-show a page that was built before - no rebuild, no re-translation; only its numbers are refreshed in place. <- main.py:app_main, main.py:render_page
- def render_page:13972 <- main.py:app_main, main.py:select
- def nav_step:14092 <- main.py:app_main, main.py:swipe_end
- def strip_paint:14097 <- main.py:app_main, main.py:render_kept, main.py:render_page
- def page_menu:14100
- def go:14101 <- main.py:app_main, main.py:page_menu
- def swipe_update:14106
- def swipe_end:14109
- def desk_disk_restore_now:14129 - B617 fix 14: the last saved copy of every page's server data goes back into the caches BEFORE the first paint. <- main.py:app_main
- def record_watch_skip:14162 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def record_watch_outcome:14167 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_login_candle_bootstrap, main.py:watch_three_minute_warmup
- def watch_candle_recent:14177 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def watch_refresh_priority:14184 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def priority:14188
- def warm_selected_watch_three_minute_early:14200 <- main.py:app_main, main.py:continue_closed_watch_history, main.py:refresh_all_dhan_quotes, main.py:refresh_market
- def warm_index_one_minute_early:14320 <- main.py:app_main, main.py:refresh_market
- def refresh_market:14397 <- main.py:app_main, main.py:supervised_market_refresh
- def load_one:14550 <- main.py:app_main, main.py:refresh_market
- def rank_one:14871 <- main.py:app_main, main.py:refresh_market
- def owner_current:14876 <- main.py:app_main, main.py:input_current, main.py:persist_current_ranking, main.py:rank_one
- def input_current:14880 <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:run_cached_test
- def ranking_owner_current:14960 <- main.py:app_main, main.py:refresh_market
- def enrich:14971 <- main.py:app_main, main.py:refresh_market
- def supervised_market_refresh:15030
- def dhan_index_poll:15052
- def dhan_index_candle_poll:15091
- def server_table_fresh:15195 - B300: the server already scanned every name and keeps its own Dhan quota; the phone must not also pull candles from Dhan. <- main.py:_phone_dhan_shut, main.py:_table_fresh_safe, main.py:app_main, main.py:auto_scan_loop
- def _phone_dhan_shut:15201 - B617 (owner 18 Dec, fix 11): in market hours the phone never calls Dhan while the server is reachable (one account, 429s); B310 fresh-table rule kept. <- main.py:app_main
- def watch_three_minute_warmup:15207
- def watch_bootstrap_stop_requested:15311 <- main.py:app_main, main.py:watch_login_candle_bootstrap
- def watch_login_candle_bootstrap:15318
- def verified_foreground_alert_poll:15441
- def renewal_metadata_poll:15468
- def server_boxes_poll:15502 - B265: server box table every 15 s (one small read-only call); saved on the phone so a fresh open is filled at once.
- def server_quotes_poll:15532 - B265: server price table every 4 s in market hours (60 s otherwise); display fallback only.
- def paper_heartbeat_poll:15562
- def desk_disk_keeper:15571 - B607 (owner 17 Dec): Home trades, pool board, order book, move history and server prices are kept on the phone, so a reopened app
- def desk_save_now:15583 <- main.py:app_main, main.py:desk_disk_keeper
- def _work:15589
- def phone_stats_keeper:15603 - B600: today's error tally (DR|top) and AP counts saved on the phone once a minute when changed, restored at start (same day only).
- def server_desk_poll:15623 - B278: every 10 s in market hours (60 s otherwise) refresh the desk data; on ANY page watch for closed orders and
- def live_orders_fast_poll:15651 - B310 (owner 11:25): while a paper trade is OPEN the Home/Options P&L must move faster than every 10 s: only the order book and
- def server_scan_apply:15669 - B295: fill Watchlist/Scanner rows from the server table at once (HIST-tagged, never LIVE); newer local rows win. <- main.py:app_main, main.py:refresh_market, main.py:scan_market, main.py:server_scanner_poll
- def server_scanner_poll:15702 - B278: the server Scanner/Super Five table (about 40 KB) every 20 s in market hours, 5 min otherwise.
- def server_candles_preload_poll:15725 - B279: ONE bulk call fills the 1m history of every name whose own history is empty (fill-only: the phone's own candles always win).
- def _prep:15734
- def paper_server_refresh:15751 - Fetch server paper state (heartbeat + positions); read-only. <- main.py:_toggle_carry, main.py:_toggle_guard, main.py:app_main, main.py:apply_edit
- def paper_server_open:15784
- def paper_server_close:15800
- def paper_edit_dialog:15808 - B255: the trade (side, qty, entry) is fixed; only protection levels are editable, and only for OPEN positions. <- main.py:_home_edit, main.py:app_main, main.py:desk_positions_build, main.py:server_paper_section
- def val:15811 <- main.py:app_main, main.py:paper_edit_dialog, main.py:position_live_col
- def save_edit:15820
- def num:15821 <- auto_bot.py:premium_strength, main.py:app_main, main.py:capital_values, main.py:paper_edit_dialog
- def server_paper_section:15841 <- main.py:app_main, main.py:options, main.py:paper_trading_center
- def paper_heartbeat_snapshot:15882 <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_settings_watch:15887 - B243: report-only drift check of settings that matter; never changes anything. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_restore_settings:15899 - One-tap restore of the few safety defaults; the owner presses it, Doctor never does. <- main.py:app_main, main.py:repair_board
- def doctor_timers:15907 - B243: cycle times and ages the owner asked to see. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def renewal_doctor_snapshot:15926 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def ssk_auto_login:15932 <- main.py:app_main, main.py:doctor_run_action
- def closed_hist_prime_poll:15948 - B256: after a login while the market is closed, start the Watchlist HIST load by itself
- def freeze_heartbeat:15985
- def freeze_watchdog:15999
- def watch_pulse_poll:16040 - B492: the 'alive' effect - the side bar of a live bullish (green) / bearish (red) share breathes (strong ones every second, others every two); nothing moves whe
- def oracle_assessment_poll:16066 - Reuse a 180s read-only Oracle cache; never request from a widget.
- def refresh_after_resume:16185
- def lifecycle_changed:16279
- def crypto_watch:16332 - B685 (owner 24 Dec "पेज अप टू डेट नहीं हो रहा ... नेक्स्ट पेज खोल के फिर वापस आने पर"): if the 5-s loop of the crypto or Demo page <- main.py:app_main, main.py:crypto_watch_loop, main.py:lifecycle_changed
- def crypto_watch_loop:16341
- def conn_tick:16346 - B631: the Home connection strip's "N s पहले" moves every 5 s by itself (only that small strip is repainted).
- def ota_background:16367 - B326: stage newer gate-verified code for the next start; mark this start good after it stayed up. <- main.py:main
- def mark:16370 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, momentum_paper.py:day_job
- def loop:16372
- def main:16382 <- clone_signal_runner.py:_run_marked

## src/market_feed.py (199 lines) Read-only Angel One adapter. Never sends orders or logs credentials.
- class FeedError:12 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:_call, clone_v2_gateway.py:_fetch
- class SessionExpired:13 <- market_feed.py:AngelFeed, market_feed.py:request, server_feed.py:ServerAngelFeed, server_feed.py:_call
- class AngelFeed:15 <- server.py:create_app
- def connected:29
- def disconnect:30 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def request:32 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, delta_demo.py:Client
- def connect:60 <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:backup_daily, device_registry_226.py:DeviceRegistry
- def master:77 <- market_feed.py:AngelFeed, market_feed.py:expiries, market_feed.py:option_chain, market_feed.py:option_history
- def resolve:85 <- filter_lab.py:Lab, filter_lab.py:step, main.py:app_main, main.py:dashboard_hist_agreement
- def expiries:97 <- server_feed.py:ServerAngelFeed, server_feed.py:expiries
- def number:106 <- market_feed.py:AngelFeed, market_feed.py:history, market_feed.py:nonnegative, market_feed.py:option_chain
- def nonnegative:111 <- market_feed.py:AngelFeed, market_feed.py:option_chain
- def timestamp:116 <- analysis_quality.py:quality_check, arm_watch.py:_active_from, arm_watch.py:today_count, auto_bot.py:AutoBot
- def quotes:124 <- market_feed.py:AngelFeed, market_feed.py:history, market_feed.py:option_chain, momentum_paper.py:day_job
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

## src/momentum_card.py (197 lines) The "शेयर रखो" card on Home (owner 23 Dec): momentum shares, PAPER ONLY. Words and colours only; the numbers come ready from the server
- def inr:16 - 1234567.8 -> "₹12,34,568". <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, momentum_card.py:build, momentum_card.py:plan_text
- def pct:33 <- momentum_card.py:build, momentum_card.py:share, momentum_card.py:side, momentum_card.py:summary
- def tone:37 <- momentum_card.py:build, momentum_card.py:share, momentum_card.py:side, momentum_card.py:summary
- def day_hi:41 <- momentum_card.py:build, momentum_card.py:buy_day, momentum_card.py:evening
- def ready:48 <- main.py:app_main, main.py:momentum_card, main.py:super_five_minute_refresh, momentum_card.py:build
- def signed:52 <- momentum_card.py:summary
- def evening:56 - Server time stamp -> the evening its prices are from, "24 दिसंबर". <- momentum_card.py:summary
- def buy_day:64 - The buy's own date, so the line cannot go stale over a night or a holiday (24 Dec: "कल ख़रीद" was still there on the day itself). <- momentum_card.py:plan_text
- def ends:72 - (best, worst) shares by gain; fewer than 6 shares never show one name twice; empty while every share still stands where it was bought. <- momentum_card.py:summary
- def plan_text:81 - What the app will do next and that the owner need not do anything (owner 24 Dec: "मैनुअल बाय करना है कि वो खुद से बाय करेंगे"). <- momentum_card.py:summary
- def status:92 - What is going on, in one line, or "" when nothing needs saying. <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def next_text:106 <- momentum_card.py:build
- def summary:114 - The part that is always on Home: money put in, value, profit or loss beside NIFTY, best 3 and worst 3. A tap opens or shuts the full list. <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def cell:121 <- delta_rules_page.py:table, main.py:app_main, main.py:watch_moves, momentum_card.py:summary
- def side:125 <- momentum_card.py:summary
- def build:153 - What a tap opens, under the summary. c = colour names, txt = the app's text helper, fold(key, title, controls) = the app's remembered fold. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def share:163 <- momentum_card.py:build, ticket_study.py:hint_lines

## src/option_ticket.py (135 lines) B248: pure maths for the friendly option order ticket (no I/O, no orders).
- def time_hint:15 - (window, level, hindi text) for an epoch time. General market-hours table, NOT measured on this account. <- main.py:app_main, main.py:ticket_card
- def _num:26 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def price_from_pct:33 - kind 'sl' or 'tg'. Returns price or None. <- main.py:app_main, main.py:tk_recalc
- def pct_from_price:43 - Percent distance in the correct direction; None if price is on the wrong side. <- main.py:app_main, main.py:tk_autofill, main.py:tk_recalc, main.py:tk_rewait
- def ticket_summary:53 - Rupee view. Every field None when inputs are invalid. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel, main.py:ticket_server_open
- def averaging_scenarios:79 - Rupee view for 'no averaging' and after each owner-typed level (BUY only, same contract). <- main.py:app_main, main.py:tk_caps_render, main.py:tk_recalc, main.py:tk_srv_preview
- def row:108 <- clone_v2_gateway.py:bank_px, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:leg_age
- def strike_owner:123 - B684: does the strike in the ticket still belong to this name and expiry? -> (keep, new owner to store). <- main.py:app_main, main.py:strike_follow_now

## src/oracle_226_client.py (92 lines) Read-only BOT KING 226 Oracle cache transport.
uses: re, server_feed
- class OracleCacheError:16 <- oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__, oracle_226_client.py:_read, oracle_226_client.py:candles
- class Oracle226Client:20
- def _read:35 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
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
- def _read:38 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def _write:46 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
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
- def record:52 - Append a bounded, tagged paper record. Never describe it as broker fill. <- clone_signal_runner.py:chain_turn, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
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
- def save:33 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def flush:70 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def _log_error:96 <- preference_store.py:PreferenceWriter, preference_store.py:flush

## src/refresh_coordinator.py (102 lines) Read-only request coalescing for BOT KING logical refresh lanes.
- class LaneCoordinator:16 - Single-flight same-source requests, bounded recent-result reuse. <- server_feed.py:ServerDhanReadOnly, server_feed.py:__init__, server_feed.py:disconnect
- def run:36 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def invalidate:90
- def cache_size:99

## src/refresh_policy.py (53 lines) BOT KING read-only four-lane refresh planning constants.
- class DataLane:12
- def data_changed:35 - Only a real, distinct source revision warrants a data-driven repaint.
- def completed_bar_revision:40 - Stable revision from the latest completed OHLCV bar, not a quote clock.

## src/scanner_engine.py (316 lines) Transparent, candle-only screening. No broker quotes or probability claims.
- def server_filters:14 - Filter set the SERVER uses so its numbers match the phone: the owner's saved selection when a <- box_table.py:build_row, box_table.py:tech_box, clone_signal_runner.py:evaluate, clone_signal_runner.py:scanner_publish
- def canonical_filter_selection:31 - One-way legacy migration: keep Dhan Max Pain, never a second Max Pain. <- main.py:app_main, main.py:backup_payload, main.py:import_backup, scanner_engine.py:server_filters
- def ema:49 <- chart_indicators.py:chart_indicators, crypto_engine.py:votes, main.py:app_main, main.py:scan_market
- def supertrend_series:56 - Per-bar Supertrend (ATR14 x3), the SAME recurrence analyze() uses. Returns [(line_value, trend)] per bar. <- main.py:app_main, main.py:overlay_dots
- def pivot_value:78 - Previous-bar pivot, the SAME value analyze() votes on (None when fewer than 2 bars). <- main.py:app_main, main.py:overlay_dots
- def analyze:85 <- audit-dhan-51-candles.py:main, box_table.py:build_row, box_table.py:tech_box, clone_replay.py:replay_day
- def regular_cash_bar:131 <- scanner_engine.py:analyze
- def add:154 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:bank_fetch
- def rank_candidates:265 <- clone_signal_runner.py:scanner_publish, main.py:app_main, main.py:publish_partial_ranking

## src/secure_credentials.py (124 lines) Fail-closed credential persistence contract for BOT KING.
uses: server_feed
- class SecureStorageUnavailable:11 - Native OS-backed credential storage is not installed. <- secure_credentials.py:UnavailableCredentialStore, secure_credentials.py:VerifiedNativeCredentialStore, secure_credentials.py:__init__, secure_credentials.py:delete
- class SecureCredentialStore:15
- def read:16 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:17 <- auto_bot.py:AutoBot, auto_bot.py:_bp_resolve, auto_bot.py:_jtick, auto_bot.py:_keep_record
- def delete:18 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore
- class DhanSessionRecord:22 - Non-secret metadata; do not serialize the server access key here.
- def origin_scoped_pairing_key:29 - Non-secret Keystore alias scoped to one validated HTTPS server origin. <- secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:__init__
- class UnavailableCredentialStore:48 - Safe fallback: never persist or silently pretend a secret was saved.
- def read:51 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:54 <- auto_bot.py:AutoBot, auto_bot.py:_bp_resolve, auto_bot.py:_jtick, auto_bot.py:_keep_record
- def delete:59 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore
- class VerifiedNativeCredentialStore:63 - Adapter for an already-verified native Keystore service.
- def read:79 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:88 <- auto_bot.py:AutoBot, auto_bot.py:_bp_resolve, auto_bot.py:_jtick, auto_bot.py:_keep_record
- def delete:98 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:device_set, secure_credentials.py:OriginScopedPairingStore, secure_credentials.py:VerifiedNativeCredentialStore
- class OriginScopedPairingStore:107 - Bind a pairing secret to an HTTPS origin, never to a global alias.
- def read:114 <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def write:117 <- auto_bot.py:AutoBot, auto_bot.py:_bp_resolve, auto_bot.py:_jtick, auto_bot.py:_keep_record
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
- def put:307 <- main.py:_work, main.py:app_main, main.py:desk_save_now, main.py:fetch_market_data_uncached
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
- def share:54 <- momentum_card.py:build, ticket_study.py:hint_lines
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
- def sample:35 <- main.py:app_main, main.py:doctor_collect_findings, main.py:freeze_watchdog
- def stuck:46 - Names busy for at least their own limit (``limits`` overrides ``limit`` per name). <- main.py:app_main, main.py:doctor_collect_findings
- def forget:54 <- main.py:app_main, main.py:doctor_run_action
- class RepairLedger:58 <- main.py:app_main
- def note_run:68 - Record every run, even when nothing was needed, so the log is never silently empty. <- main.py:app_main, main.py:doctor_run_safe_repairs
- def propose:76 - Return only findings that are allowlisted, under the cap, and cooled down. <- main.py:app_main, main.py:doctor_run_safe_repairs
- def record:97 <- clone_signal_runner.py:chain_turn, clone_v2_gateway.py:_count_calls, clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:create_app
- def report:109 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report

## src/v3_doctor_summary.py (320 lines) B279 smart Doctor summary (pure, no Flet, no network, no orders).
- def _f:43 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol, crypto_page.py:avg_boxes, crypto_page.py:best_worst
- def _g:47 <- v3_doctor_summary.py:phone_findings
- def phone_findings:55 - Findings from the phone's two reports. ctx: market_open (bool), server_connected (bool). <- v3_doctor_summary.py:build
- def dhan_state:209 - B702: the server's own word on Dhan ({"kind","code","since","text"}), None while Dhan answers. <- v3_doctor_summary.py:build
- def dhan_advice:217 - A fault that only follows from Dhan's outage: name Dhan, say wait, and offer (and later run) no restart - that cannot cure it. <- v3_doctor_summary.py:build
- def real_errors:228 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def server_findings:232 - Findings from the server-report checks ([{name, ok, detail}]). <- v3_doctor_summary.py:build
- def build:248 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def names:271 - B678: every error / warning by name for the Home line's tap: [[level, "area: what", "why"]]; the ones over the limit are counted, never hidden. <- main.py:app_main, main.py:build, main.py:doctor_home_strip, main.py:doctor_scan
- def _line:286 <- main.py:app_main, main.py:option_chain_preview, v3_doctor_summary.py:short_text
- def short_text:295 <- v3_doctor_summary.py:build, v3_doctor_summary.py:main_text
- def main_text:304 - B660 (owner 22 Dec "ओके"): what the copy button gives - the summary, errors / cautions, the healthy list and recent app errors, no raw JSON <- v3_doctor_summary.py:build, v3_doctor_summary.py:full_text
- def full_text:313 <- v3_doctor_summary.py:build

## src/v3_equity_session_calendar.py (101 lines) NSE/BSE equity regular-session holiday gate for BOT KING V3 (offline).
- def ist_clock:34 <- v3_equity_session_calendar.py:equity_refresh_window, v3_equity_session_calendar.py:equity_session_closed_detail, v3_equity_session_calendar.py:fno_tail, v3_equity_session_calendar.py:known_trading_holiday
- def regular_equity_day:44 <- clone_signal_runner.py:MomentumIO, clone_signal_runner.py:candle_from, clone_signal_runner.py:closed_sleep, clone_signal_runner.py:daily_evening_due
- def known_trading_holiday:58 - True only for a weekday that a verified list names as closed. Unlike regular_equity_day <- clone_signal_runner.py:in_session, clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_trading_day, clone_v2_gateway.py:regular_session_now
- def nse_day_off:64 - B702: ONE answer for the server's updater, the free-ARM ask and the paper bot: True on Saturday, Sunday and a listed NSE holiday. <- arm_watch.py:_active_from, arm_watch.py:market_paused, auto_bot.py:AutoBot, auto_bot.py:fast_manage
- def fno_tail:70 - B702: 15:30-15:45 IST of a trading day: shares are closed, F&O still trades (since 7 Dec 2026; an index option on its expiry day ends 15:30). For words only. <- clone_v2_gateway.py:conn_status, clone_v2_gateway.py:create_app, v3_equity_session_calendar.py:equity_session_closed_detail
- def equity_session_closed_detail:75 - User-facing OFF reason, never a claim that live quotes are verified. <- main.py:app_main, main.py:check_clone_v2_connection
- def regular_equity_hours:94 <- clone_signal_runner.py:cycle, main.py:app_main, main.py:get_market_data, main.py:regular_hours
- def equity_refresh_window:98 <- clone_signal_runner.py:data_quiet, main.py:app_main, main.py:refresh_hours

## src/v3_f18_ui.py (29 lines) B299: pure text for the Home '12 फ़िल्टर • 9:20' card (no flet). Display only - nothing here is a vote.
- def head_line:7 <- main.py:app_main, main.py:build, main.py:f18_card
- def mark_line:16 - 'OI↑ PCR↓ Pivot↑ …' for the indicators that have data, then the ones without. <- main.py:app_main, main.py:build, main.py:f18_card
- def week_line:26 <- main.py:app_main, main.py:build, main.py:f18_card, main.py:oi_lock_card

## src/v3_four_box_source_readiness.py (164 lines) Read-only exact-frame C/N/F/O source endpoint audit.
uses: five_engine, v3_option_oi_flow, v3_option_position
- def _positive_stamp:11 <- v3_four_box_source_readiness.py:four_box_source_readiness, v3_four_box_source_readiness.py:valid_news_context_count
- def valid_news_context_count:15 - One safe, deduplicated source-shaped RSS count for UI and both Doctors. <- main.py:app_main, main.py:doctor_news_ok, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def four_box_source_readiness:45 - Describe what real cache data can prove; never synthesize a vote. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel

## src/v3_freeze_watch.py (57 lines) B666 (owner 23 Dec 10:28 "जोड़ दो"): where the app's loop stalls.
- class FreezeBook:16 <- main.py:app_main
- def life:25 - A lifecycle event (hide / pause / resume). Its event can reach the loop just after the gap it caused: take that gap back. <- main.py:app_main, main.py:lifecycle_changed
- def sample:34 - Watchdog thread: what the loop (or the thread holding it up) was doing at this moment of the stall. <- main.py:app_main, main.py:doctor_collect_findings, main.py:freeze_watchdog
- def beat:39 - Loop: the time since the last beat. Returns (seconds, place) for a real stall, else None. <- main.py:app_main, main.py:freeze_heartbeat
- def tail:53 - The part of the FZ line after the count: gaps off screen, then the places by how often they stalled. <- main.py:app_main, main.py:copy_full_report

## src/v3_fut_buildup.py (35 lines) B253: index-futures build-up classification from price AND open interest (pure, read-only, never a vote by itself).
- def futures_buildup:14 - bars: [(t,o,h,l,c,v)...]; oi: same-length list of open interest. None unless both moved enough. <- clone_replay.py:fut_bias, clone_signal_runner.py:fut_row, clone_signal_runner.py:fut_snapshot, sim_bot.py:World

## src/v3_heavyweights.py (61 lines) B253: heavy-weight constituents lean for an index (pure, read-only, never a vote until the gate passes).
- def constituents:18 <- clone_replay.py:main, clone_signal_runner.py:cycle
- def _move:22 - (change, decisive) for one constituent over the last LOOKBACK bars; decisive = move beats half the typical 30-bar range. <- v3_heavyweights.py:heavy_lean
- def heavy_lean:37 - {"bullish","bearish","lean","coverage","decisive"} or None when coverage is thin. <- clone_replay.py:replay_day, clone_signal_runner.py:cycle

## src/v3_hist_close_display.py (46 lines) Read-only historical close label. Never promotes OHLC into Dhan LTP.
- def _latest:7 - (start time, close) of the newest completed exact-frame candle, else None. <- v3_hist_close_display.py:historical_close_display, v3_hist_close_display.py:historical_close_stamp
- def historical_close_stamp:30 - B671: the start time of the candle historical_close_display shows, else None. <- main.py:app_main, main.py:hist_close_for_display
- def historical_close_display:35 - Return (price label, status) for a completed exact-frame (1m/3m/5m) Dhan candle, else None. <- main.py:app_main, main.py:hist_close_for_display

## src/v3_historical_vote_replay.py (268 lines) Offline HIST voting replay, separate from validated LIVE five-engine votes.
uses: filter_wiring_audit, five_engine, historical_session_window, scanner_engine
- def _historical_measured:27 - Only explicit attested HIST directional samples; never imply LIVE proof. <- v3_historical_vote_replay.py:historical_vote_replay
- def historical_vote_replay:68 <- main.py:app_main, main.py:cached_historical_final_replay, main.py:filter_five_diagnostic_panel, main.py:inspect
- def simulated_conflict_policy_matrix:254 - Synthetic POLICY SELF-TEST ONLY: never represent as historical Dhan votes. <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect

## src/v3_inline_advice.py (347 lines) B283 inline advice (pure: no Flet, no network, no orders).
- def _n:11 <- clone_v2_gateway.py:_bars, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app, ticket_study.py:auto_levels
- def _m:19 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_pol, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def _p:23 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, v3_inline_advice.py:avg_lines, v3_inline_advice.py:entry_lines
- def line:27 <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, data_digest.py:write, v3_inline_advice.py:avg_lines
- def chip:31 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row, delta_demo_page.py:settings_box, main.py:app_main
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
- def run:45 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def execute:48 <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:_finalise, brain_memory.py:_w
- def done:80 <- main.py:app_main, main.py:selected_combined, trade_advisor.py:assess, v3_local_analysis_pool.py:LocalAnalysisPool
- def diagnostics:104 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def close:129 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write

## src/v3_local_observer_recovery.py (260 lines) Bounded local recovery for the Super Five observer only.
- class LocalObserverRecovery:16 <- main.py:app_main
- def _valid_context:38 <- v3_local_observer_recovery.py:LocalObserverRecovery, v3_local_observer_recovery.py:advance, v3_local_observer_recovery.py:failed, v3_local_observer_recovery.py:ready
- def _event:41 <- v3_local_observer_recovery.py:LocalObserverRecovery, v3_local_observer_recovery.py:_scope, v3_local_observer_recovery.py:failed, v3_local_observer_recovery.py:request_retry
- def _scope:47 <- v3_local_observer_recovery.py:LocalObserverRecovery, v3_local_observer_recovery.py:failed, v3_local_observer_recovery.py:ready, v3_local_observer_recovery.py:succeeded
- def ready:59 <- main.py:app_main, main.py:momentum_card, main.py:super_five_minute_refresh, momentum_card.py:build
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

## src/v3_morning_page.py (392 lines) B667 (owner 23 Dec 2026, both pictures approved: "पहले दो बनाओ", "ऐसा ही बनाओ"): the 09:31 morning version on the phone's Home.
- def data:21 - The server's morning block, or None (old server, or nothing yet). <- main.py:app_main, main.py:morning_home, v3_morning_page.py:on
- def on:27 - True when the server has the 09:31 version: Home shows the morning's names, the four fixed names sit on top of the Watchlist. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:board, auto_bot.py:wv_report_lines
- def num:32 <- auto_bot.py:premium_strength, main.py:app_main, main.py:capital_values, main.py:paper_edit_dialog
- def rs:36 <- v3_morning_page.py:Page, v3_morning_page.py:both, v3_morning_page.py:hedge, v3_morning_page.py:hedge_title
- def px:42 <- ticket_study.py:levels, v3_morning_page.py:Page, v3_morning_page.py:hedge, v3_morning_page.py:pick
- def day_words:46 - "2026-12-24" -> "24 दिसंबर" (with "आज" when it is today). <- v3_morning_page.py:Page, v3_morning_page.py:ready
- def first:56 - The names chosen at 09:31 (without the second tries after a stop, which are only written down). <- v3_morning_page.py:Page, v3_morning_page.py:chosen, v3_morning_page.py:fives, v3_morning_page.py:rest_line
- def five:61 - The block of the five shares bought every day (B675), or None (old server, or switched off). <- v3_morning_page.py:Page, v3_morning_page.py:both, v3_morning_page.py:fives, v3_morning_page.py:home
- def rest_line:67 - The one line under the chosen names: what happened to the others. <- v3_morning_page.py:Page, v3_morning_page.py:chosen
- class Page:83 - ui: ft, txt, ctxt, sgn_col, fold (remembered_fold), colours (WHITE GOLD GREEN RED MUTED BORDER PANEL PANEL2 BG CALL PUT NAME ORANGE). <- main.py:app_main, main.py:morning_ui
- def box:96 <- crypto_page.py:CryptoPanel, crypto_page.py:avg_boxes, crypto_page.py:best_worst, crypto_page.py:bot_rows
- def badge:100 <- v3_morning_page.py:Page, v3_morning_page.py:hedge, v3_morning_page.py:pick
- def pair:105 - Left text fills, right text stays whole. <- v3_morning_page.py:Page, v3_morning_page.py:head, v3_morning_page.py:home, v3_morning_page.py:market
- def head:110 <- v3_morning_page.py:Page, v3_morning_page.py:both, v3_morning_page.py:chosen, v3_morning_page.py:fives
- def cells:113 - One table row: the first column fills, the others are right-aligned in fixed widths. <- v3_morning_page.py:Page, v3_morning_page.py:both, v3_morning_page.py:hedge, v3_morning_page.py:paper_check
- def market:122 <- v3_morning_page.py:Page, v3_morning_page.py:home
- def pick:130 <- clone_signal_runner.py:fast_chain_lap, crypto_page.py:CryptoPanel, crypto_page.py:paint, v3_morning_page.py:Page
- def chosen:150 <- v3_morning_page.py:Page, v3_morning_page.py:fives, v3_morning_page.py:home
- def fives:162 - B675 (owner 24 Dec): the five shares with the most volume, every day; the 3-times rule beside it, folded, with its own count. <- v3_morning_page.py:Page, v3_morning_page.py:home
- def paper_check:199 <- v3_morning_page.py:Page, v3_morning_page.py:home
- def both:224 - One table under the day's account: the old bot, the same trades the other way round, the ones its direction rule stopped, its trades with a 15% or 10% stop and  <- morning_pick.py:MorningBot, morning_pick.py:view, v3_morning_page.py:Page, v3_morning_page.py:home
- def past:270 - B691: the past of the same lines (11-24 Dec), a separate small table under the live one - never mixed into its totals. <- v3_morning_page.py:Page, v3_morning_page.py:both
- def hedge_title:284 <- v3_morning_page.py:Page, v3_morning_page.py:home
- def hedge:290 <- v3_morning_page.py:Page, v3_morning_page.py:home
- def ready:325 <- main.py:app_main, main.py:momentum_card, main.py:super_five_minute_refresh, momentum_card.py:build
- def home:376 - act: go_watch(e), ask_skip(name, on), ask_close(id, name). <- main.py:app_main, main.py:morning_home, ota_boot.py:data_dir, storage_paths.py:data_directory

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
- def _num:22 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, crypto_engine.py:clean_coin_cfg
- def oi_filter_vote:26 - Return ``(vote, detail)``; vote is -1, 0, 1 or None when not measurable. <- main.py:app_main, main.py:enrich_context_filter_rows

## src/v3_oi_lock_ui.py (105 lines) B295: pure text for the Home OI-lock card (no flet). Display only - nothing here is a vote and nothing in advice reads it.
- def _pct:8 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def slot_label:12 <- v3_oi_lock_ui.py:counts_line
- def pick_names:16 - 'sbin, tcs' -> ['SBIN','TCS'] (only names the lock has); empty -> the 3 indices. <- v3_oi_lock_ui.py:choose
- def choose:27 - Names to list: typed names win; else the preset. 'top N' = the N names whose lock leaned strongest (|bullish-50|). <- main.py:app_main, main.py:build, main.py:oi_lock_card, momentum_paper.py:day_job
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

## src/v3_report_codes.py (198 lines) B595 (owner 16 Dec): the phone's own lines of the one-button coded report.
uses: re
- def _hm:20 <- arm_watch.py:caption, arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line
- def _day0:24 <- v3_report_codes.py:af_line, v3_report_codes.py:pu_line
- def err_key:28 - '16 Dec 14:19:02 IST dhan_options: FeedError [429]' -> 'dhan_options:FeedError'; '14:19:02 SLOW page.update 2.1s ...' -> 'SLOW page.update'. <- v3_report_codes.py:dr_lines
- def dr_lines:41 - DR|at|n, DR|top|key xN (3), then one DR line per finding. <- main.py:app_main, main.py:copy_full_report
- def pu_line:60 - events: [(ts, path, why)] from clone_v2_gateway.PU_LOG. <- main.py:app_main, main.py:copy_full_report
- def af_line:78 - log: DoctorGuard.log entries {at, action, approved, auto, skip, result, why}. <- main.py:app_main, main.py:copy_full_report
- def ot_line:88 <- main.py:app_main, main.py:copy_full_report
- def sh_codes:102 - 12 shadow word lines -> 2-3 code lines: SH|band groups (mv/vx/adx/tm) and SH|single checks (sec/oi/top3/rest/rs/gap). %/n = right%/samples. <- main.py:app_main, main.py:copy_full_report
- def _mkt:141 <- v3_report_codes.py:ap_note
- def ap_note:146 - B600: one read of a server lane by the phone. Counted only in market hours. age = seconds old of the data held after this read <- main.py:ap_note, main.py:app_main, main.py:server_boxes_poll, main.py:server_desk_poll
- def old_line:163 - B666 (owner 23 Dec 10:45 "दोनों जारी करो"): the server answers with its last report when RAM is low or a new one is still being built, and says so in <- main.py:app_main, main.py:copy_full_report
- def ap_line:177 - B600: AP|q ok/fail max Ns@hh:mm|b ...|d ... for today, or a plain note when the app was not open in market hours today. <- main.py:app_main, main.py:copy_full_report
- def restore_today:193 - B600: a saved {'_day': ..., ...} dict back only if it is today's, else {}. <- main.py:app_main, main.py:phone_stats_keeper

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

## src/v3_server_desk.py (205 lines) B278 phone-side helpers for the server desk (pure, no Flet): turn the server's Super Five, order book, report and advice into
- def fresh:11 - A server table is usable only while it is recent. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_px, clone_v2_gateway.py:ws_px_live, v3_server_desk.py:super_five_rows
- def super_five_rows:18 - [(symbol, bias arrow, text, colour, reasons_text)] for the server Super Five; [] when the table is old or empty.
- def close_reason:32 <- delta_demo.py:Demo, delta_demo.py:manage, main.py:app_main, main.py:server_away_section
- def order_line:37 - One order -> (text, colour). Colour: green profit, red loss, yellow near the stop-loss / waiting. <- main.py:app_main, main.py:closed_row, main.py:desk_positions_build, main.py:desk_trade_row
- def order_status:59 - B301: open order -> (big profit/loss text, colour, plain status line) saying whether stop and target are set / not yet hit. <- main.py:app_main, main.py:desk_positions_build, main.py:server_paper_section
- def order_tag:84 - B301: 'सौदा 1/2 • एंट्री ₹94.10 • 10:21 बजे • मात्रा 585' so two orders on the same contract can be told apart. <- main.py:app_main, main.py:desk_positions_build
- def report_line:102 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_lines
- def day_net:109 - B661: one day / week / month row after costs; an older server without the net figure falls back to the gross one. <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body, v3_server_desk.py:report_line
- def total_line:115 - B661: the total of the days the server sent, after costs. <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_lines
- def advice_line:124 - (title, reasons text, colour) for one open order. <- main.py:app_main, main.py:desk_advice_body, main.py:desk_positions_build, main.py:position_live_col
- def suggest_lines:136 - Pre-order advice from /paper/suggest -> list of (text, colour).
- def option_entry_lines:147
- def new_alerts:160 - Alerts not shown yet. `seen` is a dict {"close":ts, "advice":ts} that this function advances. Returns [(text, colour)]. <- main.py:app_main, main.py:server_desk_poll
- def dashboard_split:177 - B303: split the order book into the three dashboard captions. <- main.py:app_main, main.py:desk_orders_body, main.py:desk_positions_build
- def _net:190 <- v3_server_desk.py:dashboard_split
- def pnl_head:198 - (big total text, colour, detail line) for dashboard caption 1. <- main.py:app_main, main.py:day_rows, main.py:desk_orders_body, main.py:desk_positions_build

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
- def add:236 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, box_table.py:tech_box, clone_replay.py:bank_fetch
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

## src/v3_tree_patch.py (96 lines) B615 (owner 18 Dec): repaint a card in place instead of throwing it away.
- def _is_ctl:15 <- v3_tree_patch.py:_apply, v3_tree_patch.py:_same_shape
- def _same_shape:19 <- v3_tree_patch.py:patch
- def _span_sig:41 - B663: the parts of a many-coloured line (text + colour); such a line has no .value, so its numbers never moved in place. <- v3_tree_patch.py:_apply
- def _apply:50 <- v3_tree_patch.py:patch
- def patch:87 - Returns (done, changed_count). done=False -> shape differs, replace the card instead. <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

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

## ops/backup_b676_patch.py (137 lines) B676 (owner 24 Dec: "रिपोर्ट रहे ... ओवर राइट होके ओवर डिलीट होके वो रिपोर्ट हटता भी जाए पीछे से" - every record stays, and has a backup).
uses: re
- def patch:110 - The patched script text, or None when it already holds B676 or its shape is not the known one (then nothing changes). <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b677_patch.py (32 lines) B677: add the Delta Demo record files to the nightly backup (records only; never keys.env or the key inbox files).
- def patch:12 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b681_patch.py (32 lines) B681: add the settings change logs (paper crypto and Demo) and the paper crypto settings to the nightly backup (records only, never keys).
- def patch:12 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b686_patch.py (50 lines) B686 (owner 24 Dec "हाँ, तीनों भेज दो"): repair the nightly backup's count.
uses: re
- def patch:21 - The repaired text, or None when there is nothing to do or the shape is unknown. <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b690_patch.py (32 lines) B690: add the crypto auto-bot line records (lines.jsonl, signals.jsonl, shadow-days.jsonl) to the nightly backup (records only).
- def patch:12 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b693_patch.py (36 lines) B693: add the Demo rules' records (ETH 3+2 hedge, BTC 4-hour trend, gold 2x line and the record table) to the nightly backup.
- def patch:16 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/botking-clone-web-renew.py (418 lines) 
- class NoRedirect:30 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:31 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def report:42 <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report
- def secure_read:51 <- botking-clone-web-renew.py:main
- def sync_directory:69 <- botking-clone-web-renew.py:atomic_write, botking-clone-web-renew.py:main
- def atomic_write:76 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state, clone_dhan_token_install_20261127.py:install, clone_replay.py:candle_bank_save
- def fingerprint:101 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state
- def fetch_raw:106 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:request
- def request:131 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, delta_demo.py:Client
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
- def atomic_write:75 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state, clone_dhan_token_install_20261127.py:install, clone_replay.py:candle_bank_save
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

## ops/delta_demo_keymove.py (87 lines) B677 (owner 24 Dec): runs as root (systemd path unit) the moment the phone has sent a Delta TESTNET key.
uses: re
- def env_name:21 <- delta_demo_keymove.py:main
- def main:25 <- clone_signal_runner.py:_run_marked

## ops/make_code_map.py (105 lines) B470: build a map of the BOT KING code (every module, function, class, what it says it does, what it calls, who calls it).
- def first_line:13 <- make_code_map.py:scan
- def calls_of:19 <- make_code_map.py:scan
- def scan:31 <- make_code_map.py:main
- def callers:58 <- make_code_map.py:markdown
- def markdown:72 <- make_code_map.py:main
- def main:90 <- clone_signal_runner.py:_run_marked

## ops/oci_arm_retry.py (213 lines) B464: keeps asking Oracle for a free Ampere A1 machine until one is created (the free pool is often full: "Out of capacity").
uses: v3_equity_session_calendar
- def day_off:23 - B702: weekend or a listed NSE holiday, from the server's one list (v3_equity_session_calendar); without the list only weekends. <- oci_arm_retry.py:market_pause_left
- def market_pause_left:40 - B565 (owner 14 Dec): seconds left in the market-hours pause (Mon-Fri 09:10-15:30 IST), else 0. <- oci_arm_retry.py:run
- def _save:75 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
- def count:84 - B671: tries per hour by answer (cap = no capacity, busy = 429, auth = 400/401/403/404, err = other, net = no connection, made), last 8 days. <- auto_bot.py:delta_lines, backup_b676_patch.py:patch, backup_b677_patch.py:patch, backup_b681_patch.py:patch
- def log:104 <- main.py:app_main, main.py:model, main.py:scan_market, momentum_paper.py:metrics
- def fail_kind:114 <- oci_arm_retry.py:main, oci_arm_retry.py:run
- def made:118 <- oci_arm_retry.py:run
- def main:123 - One run; anything that breaks before the ask (keys, network, image list) is written down too - before B671 it only left a traceback. <- clone_signal_runner.py:_run_marked
- def run:135 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal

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
- def run:10 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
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

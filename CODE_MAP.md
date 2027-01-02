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
- def main:81 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## backend/audit-dhan-oauth-readonly.py (54 lines) Read-only, secret-safe Oracle diagnostic for BOT KING Dhan OAuth.
- def main:15 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## backend/auto_bot.py (5955 lines) B318 paper AUTO-BOT (server side, PAPER ONLY).
uses: deep_record, filter_lab, market_flow, night_five, trade_advisor, v3_equity_session_calendar, wv_engine
- def stock_ok:33 <- auto_bot.py:AutoBot, auto_bot.py:_active_rules, auto_bot.py:_pick_names, auto_bot.py:_pool_step
- def nse_day_off:43 <- arm_watch.py:_active_from, arm_watch.py:market_paused, auto_bot.py:AutoBot, auto_bot.py:fast_manage
- def _session_rows:109 <- auto_bot.py:trend_gate, auto_bot.py:trend_ready
- def trend_ready:117 - B588: True when there are enough of today's own 1-minute bars for the 30-minute trend check. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def trend_gate:125 - B457 (owner 08 Dec): never trade against a clean trend. Pure. bars = 1-minute [ts, o, h, l, c, v]. Returns a Hindi reason string when blocked, else None. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_shadow_balanced
- def day_regime:145 - Pure. bars = 1-minute [ts, o, h, l, c, v]. Level 0 normal / 1 caution (no averaging, half lots, open profits locked to cost) / 2 safe zone (no new trades). <- auto_bot.py:AutoBot, auto_bot.py:_regime, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ow_regime
- def benched:254 <- auto_bot.py:AutoBot, auto_bot.py:_night_step, auto_bot.py:_one, auto_bot.py:_pool_step
- def keep_rows:294 - B676 (owner 24 Dec "रिपोर्ट रहे, पीछे से हटे नहीं"): rows cut from a capped list go first to an append-only month file beside it <- auto_bot.py:AutoBot, auto_bot.py:_jopen
- def _hhmm:343 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:clean_rule
- def clean_rule:359 - Validate one owner rule; raises ValueError with a Hindi reason. <- auto_bot.py:AutoBot, auto_bot.py:set_config
- def box_confidence:383 - (direction +1/-1/0, average % of the leading side, boxes counted) from one box-table row. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def weighted_vote:405 - B539: (direction, weighted % of the leading side) from the boxes in `weights` only; (0, 0.0) when a box is missing. <- auto_bot.py:AutoBot, auto_bot.py:_shadow_vote, clone_v2_gateway.py:add_vote_fields, clone_v2_gateway.py:create_app
- def sector_moves:438 - {sector: {name: today's move % since the open}} from the 1m bars of each member. <- auto_bot.py:AutoBot, auto_bot.py:_tape_row, auto_bot.py:_wv_sx
- def move_ctx:456 - B585 (owner 15 Dec): where the trade stands in the market at entry (records only). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_shadow_balanced, auto_bot.py:_wv_gate
- def _mc_code:484 - B585: short code for the T line: d day (T trend / R range), z place in the day's range (ऊ top fifth / नी bottom fifth / बी middle), r ran/usual 15-min move. <- auto_bot.py:compact_lines
- def _mc_ran:493 - B585 idea B: the move had already run - the last 15 minutes went at least the name's usual 15-minute move in the trade's direction. <- auto_bot.py:compact_lines, auto_bot.py:tb_stats
- def shadow_extra:498 - B509 (owner 10 Dec): extra measurements that are only RECORDED on the tape (never vote): ADX (5m), strength vs NIFTY since the open, gap vs yesterday's close. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_tape_row
- def strongest_box:547 - B647: (box, +1 CE / -1 PE, %) of the single voting box with the highest leading-side %; None when no box leans. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def box_leans:559 - B508: the lean of every box (+1 bullish / -1 bearish / 0 equal) - stored on the tape so each box's own 15-minute hit rate can be measured (N is measured too alt <- auto_bot.py:AutoBot, auto_bot.py:_jopen, auto_bot.py:_one, auto_bot.py:votes_now
- def bot_votes:573 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pool_rank, auto_bot.py:_scout_step
- def filter_confidence:577 - (direction, % of directional votes on the leading side, votes counted) from the 5m frame, counting only the <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row, auto_bot.py:_pool_rank
- def lot_tier:594 - B346 (owner 03 Dec): lots follow how strong the market is. Strong = 3, good = 2, otherwise 1 (shares at most 2). <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def vix_rule:605 - (skip_reason or None, lots_factor, note). VIX is a risk control, never a direction vote. No data = no restriction. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def realistic_levels:619 - Clamp stop/target to realistic limits; returns (stop, target, [reasons]). <- auto_bot.py:context_levels
- def context_levels:639 - (stop, target, lots_factor, label, notes). strength = average of box and filter %, agree = the advisor's own agreement %. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_pick_row
- def premium_strength:660 - B384 (owner 03 Dec 16:16): how strong is THIS contract itself - read from the option-chain window (volume, open-interest change, IV, time decay). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def trade_cost_pct:695 - B383: estimated round-trip cost of one option trade as % of the premium (same rates as the paper engine's estimate). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def make_pricer:704 - B383: premium of this contract after the underlying moves by a signed % and `minutes` pass (Black-Scholes at the plan's own IV). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def f:719 <- auto_bot.py:study_levels, brief_report.py:market_lines, brief_report.py:rec_lines, brief_report.py:rule_line
- def study_levels:727 - B382/B383: stop, target and two averaging levels from the move study (slot stats are in % of the underlying, 60-minute horizon). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _n_day:785 <- auto_bot.py:move_hist_update, auto_bot.py:night_eval, auto_bot.py:night_scores
- def _n_rank:789 - value -> 0..1 rank (ties share the mean rank). <- auto_bot.py:night_scores
- def _n_move15:806 - mean absolute 15-minute close change in percent from 1-minute bars (only pairs 15 minutes apart inside a session). <- auto_bot.py:night_scores
- def _n_trades_by_name:819 <- auto_bot.py:night_scores
- def night_scores:835 <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def move_digest:873 - one day's behaviour of one name from its 1-minute bars [t,o,h,l,c,...]: range / up / down / return in %, mean 1- and 5-minute move, <- auto_bot.py:move_hist_update
- def move_hist_update:915 - adds only the days not yet stored (minute bars first, the daily bar as a thinner fallback); keeps the last MH_KEEP days per name. <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def move_profile:949 - average behaviour over the last last_n stored days (2 / 7 / 8 ...) with the day count so thin data is visible. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:activity_lines, auto_bot.py:move_lines
- def avg:956 <- auto_bot.py:move_profile
- def move_lines:962 <- server_report.py:build
- def _n_open:974 - 09:15 IST of that bar's day. <- auto_bot.py:night_eval
- def night_eval:980 - How did the previous A list do on the day after it was made? (range of that day and the bot's own P&L that day) <- auto_bot.py:AutoBot, auto_bot.py:_night_step
- def night_lines:1028 - Report lines for the night ranking kept in the pool engine's own state (state["night"]). <- server_report.py:build
- def fmt:1034 <- auto_bot.py:night_lines, main.py:app_main, main.py:chart_analysis_panel
- def activity_lines:1052 - B526 (owner 11 Dec): ALL names in one table, slowest first, so sluggish names can be swapped for livelier ones. <- server_report.py:build
- class AutoBot:1080 <- clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def __init__:1081 - deps: signals(name)->(box_row, scan_row), spot(name)->float|None, strikes(name)->(expiry_iso, [strikes]) | None, <- clone_v2_gateway.py:QuotePriceBatch, clone_v2_gateway.py:__init__, crypto_one.py:DemoPart, crypto_one.py:OnePanel
- def _scout_path:1107 <- auto_bot.py:AutoBot, auto_bot.py:_scout_load, auto_bot.py:_scout_save
- def _archive_day:1110 - B379: a dated copy (one file per IST day) of everything recorded today - tape / scout - rewritten every 10 minutes and after the close, <- auto_bot.py:AutoBot, auto_bot.py:_scout_save, auto_bot.py:_tape_save
- def _scout_load:1136 <- auto_bot.py:AutoBot, auto_bot.py:__init__
- def _scout_save:1148 <- auto_bot.py:AutoBot, auto_bot.py:_scout_step
- def _scout_step:1162 - Rank every optionable name by the same dual-confidence + 4-category gate the bot uses; record the top candidates and, <- auto_bot.py:AutoBot, auto_bot.py:step
- def _name_today_bad:1193 - B475: (bad, resolved, right). Today's scout rows (lean checked 15 minutes later) for this name and direction; bad = at least 5 resolved and under 40% right. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _scout_resolve:1217 <- auto_bot.py:AutoBot, auto_bot.py:_scout_step
- def _tape_path:1240 <- auto_bot.py:AutoBot, auto_bot.py:_tape_load, auto_bot.py:_tape_save, auto_bot.py:_wv_weights
- def _tape_load:1243 <- auto_bot.py:AutoBot, auto_bot.py:__init__
- def _tape_save:1255 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _code:1270 <- auto_bot.py:AutoBot, auto_bot.py:_post_fresh, auto_bot.py:_tape_row
- def _post_fresh:1283 - B587 33f (owner 15 Dec): when a name got past the fresh-data gate, remember which gate decided next, so a later <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _tape_row:1290 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def _blocked_prem:1332 - B680 (data-gaps item 4): a signal with a direction that a rule stopped - the ATM option of that side from the chain window already <- auto_bot.py:AutoBot, auto_bot.py:_tape_row
- def _bp_resolve:1355 - B680: fills the 15 / 30 minute prices of the stopped signals, writes each finished one to the deep record once. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _tape_resolve:1380 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _watch_moves:1403 - A fast move (>= MOVE_PCT in 3 minutes) is recorded with what the bot knew and did at that moment. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _open_mine:1418 <- auto_bot.py:AutoBot, auto_bot.py:board, auto_bot.py:picks_payload, auto_bot.py:step
- def _pool_cfg:1425 <- auto_bot.py:AutoBot, auto_bot.py:_active_rules, auto_bot.py:_max_open, auto_bot.py:_pick_names
- def _pool_rank:1430 - (score, direction, spot) for one name or None. score = qualified confidence + consistency over the last ~30 min + day move. <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _night_step:1454 - B485: the pool engine's night mode. After the close (and before the next open) the SAME engine ranks all 54 names on the settled data <- auto_bot.py:AutoBot, auto_bot.py:step
- def pool_batches:1488 - B442: the shares outside the shortlist, alphabetical, cut into n nearly equal batches (43 -> 11/11/11/10). <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _pool_step:1496 <- auto_bot.py:AutoBot, auto_bot.py:step
- def _pool_resolve:1611 <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def _pool_review:1622 <- auto_bot.py:AutoBot, auto_bot.py:_pool_step
- def pool_lines:1635
- def board:1639 - B327: the live pool board for the phone (3 fixed indices + the chosen shares): price, lean, open-trade marker, next change time. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:repair_board
- def _active_rules:1737 - Owner rules + (B322) inheritance: one saved rule drives every pool name; best-ranked first. <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step
- def night_step:1760 - Today's names, read before the open and then kept for the whole day (state["n5"]), whatever happens to the file. Called every cycle, under the lock. <- auto_bot.py:AutoBot, auto_bot.py:step
- def five_names:1780 - The names the bot trades today when the rule is on and the list is there, else () = the old four. <- auto_bot.py:AutoBot, auto_bot.py:_active_rules, auto_bot.py:_duel_tick, auto_bot.py:_odr_tick
- def live_names:1787 - Whose live data is needed: today's five, the old four, and every name with an open trade. Read without the lock. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fast_follow
- def night_view:1797 - For the phone, without the lock: which names the bot trades today and why, how each of them did, and the list for the next day. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, clone_v2_gateway.py:rules_payload, clone_v2_gateway.py:tm_names
- def loss_run:1824 - B738 (owner 1 Jan 12:02), for the eye only: the days in a row, up to now, on which this bot's closed trades came to a loss after costs: {"n", "net", "days": [[d <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def _old4_open:1855 - What the old four-name bot would hold now: its record trades that still run and the real trades in its names. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _old4_record:1861 - The trade the old four-name bot would have taken in a name that is not among today's five: 1 lot, market price, the real stop / target, Rs 50. Never an order. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _max_open:1873 <- auto_bot.py:AutoBot, auto_bot.py:_hold_record, auto_bot.py:_one, auto_bot.py:take_pick
- def _load:1879 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:1896 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
- def _log:1907 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def get_config:1912 <- clone_v2_gateway.py:auto_config_get, clone_v2_gateway.py:create_app
- def set_config:1920 <- clone_v2_gateway.py:auto_config_set, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def status:1954 <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def taken_ids:1968 - B644: ids of the bot's trades for the phone's book/cards (marks bot vs hand); the last list while step() holds the lock. <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines, clone_v2_gateway.py:paper_book
- def step_ids:1980 - B710: {trade id: 2 or 3} of the raised 1-3-6 trades (2 = after one loss, 3 = after two) for the card's badge; the last answer while step() holds the lock. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_book
- def switches:1991 - B724: rule 1's own switches for the report. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def tap_ids:1995 - B724: the trades the owner's own tap on the board opened (rule 1's "हाथ" part); a plain read, no lock, never raises. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def _jfind:2003 <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick, auto_bot.py:_jev, auto_bot.py:_one
- def _jev:2009 <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _dview:2015 - B608 (owner 17 Dec, shadow only): the D (delta) box of the name's future, or None. Never votes. <- auto_bot.py:AutoBot, auto_bot.py:_bx_with_d, auto_bot.py:_du_tick
- def _wv_weights:2027 - Each input's CE/PE weight from the last WV_DAYS dated tape archives (computed once per IST day). <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def side_shut:2038 - B729 (owner 31 Dec 09:19), for the eye only: "CE" / "PE" when every vote of that side weighs nothing today, so that decide() can never come out on it and this b <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def votes_now:2046 - B729: the nine votes of a name from its rows, exactly as the bot reads them, for the paper line that counts them with equal weight. Changes nothing. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ss_votes
- def _wv_sx:2050 - sm (sector peers' mean move) and dm (own move since the open) for the live vote. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate, auto_bot.py:votes_now
- def _wv_gate:2075 - The new decision. Returns the trade direction (+1/-1) or None (st["why"] set). Also records which old filters <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _bx_with_d:2128 - B608: the box leans plus D (measured only - box_confidence never reads this dict). <- auto_bot.py:AutoBot, auto_bot.py:_jopen, auto_bot.py:_one, auto_bot.py:votes_now
- def _du_tick:2136 - B608 U-turn watch (shadow only): while a trade is open, the first time its future makes a new high (CE) / new low (PE) <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _jopen:2153 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:take_pick
- def _jtick:2179 - Every cycle: sample the price of each open journal trade (peak / trough / path) and note booked-half / stop moves; <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _duel_day:2269 - Today's page of the comparison: {"o": {trade id: net after costs or None while open}, "r": the same for the other side, "b": trades only the <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick, auto_bot.py:_one
- def _day_stop:2295 - B683: today's four record lines from today's own trades (du["o"]) - record only, the bot itself trades on all day. They count from DAY_LINES_FROM. <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick
- def running:2307 <- auto_bot.py:AutoBot, auto_bot.py:_day_stop
- def _duel_tick:2329 - Fills in the results and publishes the two lines for the phone (read without the bot's lock). <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:fast_manage
- def _era_tick:2430 - Home's totals: every line counts from ONE day - DAY_LINES_FROM - and starts again, all together, on the day the bot's rule changes. Nothing is thrown away: du[" <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick
- def _before:2447 - {line: [trades, won, net] before `day`} of what du["tot"] holds, worked out once from the journal and duel-days.jsonl. A line that cannot be worked out is left  <- auto_bot.py:AutoBot, auto_bot.py:_era_tick, morning_pick.py:MorningBot, morning_pick.py:StrictBot
- def put:2454 <- auto_bot.py:AutoBot, auto_bot.py:_before, main.py:_work, main.py:app_main
- def _keep_record:2484 - B667: the twin list holds 400 and a busy day fills it by noon, so each finished record of ours goes to a file of its own at once (duel-days.jsonl, nightly <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick
- def _dir_record:2496 - B667 (owner 23 Dec 13:28 "नियम रोक लगा के हम लोग बैठे रहें और मार्केट निकल जाएगा"): a trade the two-in-one-direction rule stopped is written down as if it had b <- auto_bot.py:AutoBot, auto_bot.py:_one
- def duel:2522 - The comparison for the phone, without waiting for the bot's lock; before today's first trade the day counts are zero and the totals stay. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def _deep_quote:2533 - B551: OI / IV / bid / ask of a journal trade's own contract from the stored chain window (None when not stored). <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _twin_add:2539 <- auto_bot.py:AutoBot, auto_bot.py:_dir_record, auto_bot.py:_hold_record, auto_bot.py:_ms_twin
- def _odr_tick:2559 - B654 (owner 22 Dec "रोज़ कितने का मूवमेंट रहता है"): for every traded name, the ATM CE and PE contract fixed at the first look of the day (from 09:15) <- auto_bot.py:AutoBot, auto_bot.py:step
- def _odr_put:2598 <- auto_bot.py:AutoBot, auto_bot.py:_odr_tick
- def _ms_add:2609 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:take_pick
- def _ms_twin:2617 - B651: the MISSED twin of a signal order - the same contract bought at the signal moment (first live tick), same +-SIMPLE_PCT levels and costs. <- auto_bot.py:AutoBot, auto_bot.py:_ms_add
- def _ms_drop:2631 <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _shadow_instant:2635 - B519 (owner 11 Dec): the moment the boxes / filters / categories / confidence all agree (BEFORE the 3-minute stability wait and the confirmation cycles) open tw <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _shadow_vote:2663 - B539 (owner 12 Dec): own paper track (kind WV) - the weighted box vote F 0.8 / C 0.4 / T 0.2 at >= SHADOW_MIN opens a STRAIGHT shadow at once. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _shadow_balanced:2696 - B706: two paper tracks under the same rules while the vote weights are lopsided - BO = today's weights, BW = equal weights. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def _shadow_trend:2731 - B522 (owner 11 Dec): TREND-DAY track. When NIFTY is >= TREND_PCT away from the open and this name's signal points the SAME way, open a STRAIGHT paper shadow <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _shadow_pullback:2765 - B558 (owner 14 Dec, "ok"): PULLBACK-THEN-ENTRY track (kind PB). Money comes after a small correction, not on the chase. When a signal exists we note the underly <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _grid_step:2820 - B527 (owner 11 Dec): every paper track is also graded under many stop/target pairs at once (stop 3/4/5%% x target 3/4/5/6%%, plain first-touch on the premium, <- auto_bot.py:AutoBot, auto_bot.py:_twin_tick
- def _fresh_bid:2842 - B673: (buyer's price, last traded price) of a record's contract from a quote not older than FIVE_FRESH_S, or (None, None). <- auto_bot.py:AutoBot, auto_bot.py:_five_out, auto_bot.py:_twin_tick
- def _five_out:2855 - B673: (price, "bid" | "ltp", last traded price) the X5 record is sold at once its 5 minutes are over, or None while there is no fresh price - the next <- auto_bot.py:AutoBot, auto_bot.py:_twin_tick
- def _twin_tick:2865 - B519: advance every open paper shadow (stop / target at +-SIMPLE_PCT, 3-minute early cut, 15:15 square-off, flat Rs25 per order). <- auto_bot.py:AutoBot, auto_bot.py:_jtick, auto_bot.py:fast_manage
- def _post2_update:2960 - B518: sample the premium of an exited option (high / low / value at 60 minutes). Never touches an order. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _post_exit_update:2982 - B477: fill o15 / o30 / o60 = underlying move in OUR direction (CE up, PE down) since a losing exit, in %. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def _pct:2998 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def _verdict:3001 - B384: one plain reason WHY the trade ended as it did, from its own path (direction / giving back / no move / never filled). <- auto_bot.py:AutoBot, auto_bot.py:_jlines
- def _jlines:3024 - Plain Hindi lines: what happened and why the bot did / did not book or exit. <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def journal_lines:3071 <- sim_bot.py:summarize
- def _wait_orders:3078 - B365: pullback orders - when one fills, the hold clock restarts from the FILL; one that has not filled in WAIT_PENDING_S is cancelled. <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _publish_priority:3110 - B406: tell the data runner which names matter (open / waiting trades first, then the chosen shortlist) so their futures and chains are refreshed first. <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _wait_flow:3130 - B402 (owner 4 Dec): 'waiting for 125 -> 100, it went to 200'. When the money is strongly on our side (score 3) the waiting order is taken at the market <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _wait_ladder:3157 - B383 (owner 03 Dec 16:09): a waiting order does not sit at one price. It records the lowest premium seen; after 5 minutes it moves up to that level <- auto_bot.py:AutoBot, auto_bot.py:_wait_orders
- def _regime:3182 - B394: today's NIFTY move level (0 normal / 1 caution / 2 safe zone), recomputed at most every 20 s; level changes are logged. <- auto_bot.py:AutoBot, auto_bot.py:_manage, auto_bot.py:_one, auto_bot.py:_shadow_pullback
- def _regime_guard:3202 - B394: on a wild day (level >= 1) an open trade gets no more lots (unfilled averaging levels dropped) and a profit is locked: stop to cost. <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _entry_gate:3218 - B484: None = ok, else the plain reason the entry is skipped (it stays in the tape/scout as data). <- auto_bot.py:AutoBot, auto_bot.py:_dir_record, auto_bot.py:_one
- def _fstat:3235 - B408: today's money-guard counters for the report (distinct names for the blocks, plain counts for the rest); reset with the day. <- auto_bot.py:AutoBot, auto_bot.py:_fav_fresh, auto_bot.py:_flow_step, auto_bot.py:_morning_exit
- def guard_lines:3247 - B408: report lines - every open / waiting bot trade with its money state, and today's guard counters. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines
- def _flow:3283 - B402 (owner 4 Dec): where is the money going? Futures price+OI are the master, the option window (who buys / who writes) is the map. <- auto_bot.py:AutoBot, auto_bot.py:_dir_record, auto_bot.py:_manage, auto_bot.py:_morning_exit
- def _fav_fresh:3295 - B585 (owner 15 Dec, BAJAJ-AUTO 3 stops): 'money with us' (FAVOUR) counts for an ENTRY only when the futures reading behind it is at most <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _flow_step:3307 - True when the bot closed the trade. Money against the trade: the first sight stops averaging, the same picture on a second recorder row <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _manage:3347 - After entry: half booked -> stop to cost + trail; no movement in 25 minutes -> close (time decay). <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def _advice_step:3464 - True when the bot closed the trade. EXIT advice must persist ADVICE_EXIT_S (and the trade be >= 2 minutes old); RAISE_STOP only ever raises the stop. <- auto_bot.py:AutoBot, auto_bot.py:_manage
- def _close_with:3503 - B332: the bot's own exits carry their reason (the order book used to show them all as 'MANUAL'); older 2-argument close hooks still work. <- auto_bot.py:AutoBot, auto_bot.py:_advice_step, auto_bot.py:_eod_exit, auto_bot.py:_flow_step
- def _morning_exit:3510 - B320: morning-window trades are closed at the window's exit time, win or lose (they were taken for the first 10-15 minutes only). <- auto_bot.py:AutoBot, auto_bot.py:fast_manage, auto_bot.py:step
- def fresh_recheck:3535 - B570: names held by "ताज़ा डेटा मँगाया" are looked at again FRESH_RECHECK_S after the ask (called every 1-3 s by the gateway), so an entry <- clone_v2_gateway.py:auto_fast_loop, clone_v2_gateway.py:create_app
- def fast_manage:3591 - B391 (owner 4 Dec): while a bot trade is open its management (advice exit, trail, add/average follow-up, waiting-order ladder, stops to cost) must not wait for  <- clone_v2_gateway.py:auto_fast_loop, clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:run_day
- def _eod_when_off:3625 - B679: switching the bot off stops NEW trades only. A trade it had already opened still ends at 15:15 by the same rules as with the <- auto_bot.py:AutoBot, auto_bot.py:step
- def _eod_exit:3639 - B388: with carry-forward OFF the bot's own trades never stay overnight - from 15:15 every open one is closed at the last price, <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:fast_manage, auto_bot.py:step
- def _direction_stable:3671 - B320: record each direction flip; entry only when the direction has held >= need_s and flipped <= MAX_FLIPS_15M times in 15 min. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _ready_check:3685 - B346: once per day at 09:16 (or the first cycle after) log whether the three indices have boxes and 5m votes, so a data gap is visible at once. <- auto_bot.py:AutoBot, auto_bot.py:step
- def _pick_names:3702 <- auto_bot.py:AutoBot, auto_bot.py:picks_refresh
- def _pick_row:3708 <- auto_bot.py:AutoBot, auto_bot.py:picks_refresh
- def picks_refresh:3781 - Recompute the board at most once a minute, market hours only. Never trades. Called from the bot loop after step(). <- clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def picks_payload:3802 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards
- def take_pick:3816 - One tap on the board: the bot opens this row's trade with ITS sizing / stop / target and then manages and exits it like its own trades (paper only). <- clone_v2_gateway.py:auto_take, clone_v2_gateway.py:create_app
- def step:3909 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def held:4029 - Today's stop ({"d", "t", "net"}) or None. It is bound to the date, so it ends by itself with the day. <- auto_bot.py:AutoBot, auto_bot.py:_chain_stop, auto_bot.py:_free, auto_bot.py:_old4_record
- def _stop_day:4042 - Under the lock: today's stop, by the owner's press or (why "3L") by the third loss of a 1-3-6 chain. <- auto_bot.py:AutoBot, auto_bot.py:_chain_stop, auto_bot.py:set_hold
- def drop_waiting:4056 - B726: the one button over every rule was pressed. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_hold
- def _drop_waiting:4062 <- auto_bot.py:AutoBot, auto_bot.py:_stop_day, auto_bot.py:drop_waiting
- def _free:4072 - Under the lock: takes trades again. A chain that was lost before this moment never stops the day a second time; after a "3L" stop the count begins anew at 1 lot <- auto_bot.py:AutoBot, auto_bot.py:set_config, auto_bot.py:set_hold
- def _chain_stop:4081 - B711 (owner 29 Dec 11:36 "हाँ, बनवा दो", 21:23 "बाकी भी सुधार लगा दें"): three losses in a row = no new trade today. A loss is what the count itself calls one ( <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:step
- def set_hold:4097 - B710 (owner 29 Dec 11:08 "आदमी उसको स्टॉप कर दे कि दूसरा कोई सौदा नहीं ले"): no NEW trade of the bot's own today. Open trades keep their stop, target and <- clone_v2_gateway.py:auto_hold, clone_v2_gateway.py:create_app
- def hold_view:4114 - For Home, without the lock: is the bot on, does it still take trades at this hour, today's stop, and what it would have done after it (record only). <- auto_bot.py:AutoBot, auto_bot.py:set_hold, auto_bot.py:status, clone_v2_gateway.py:create_app
- def _hold_record:4126 - The trade the bot would have taken after the owner's stop: 1 lot, the market price, the real stop / target, Rs 50. At most what the bot itself could hold. Recor <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _step_ok:4144 - The bigger lots exist on paper only: without the gateway's own word that its order engine is the paper one there is no chain at all. <- auto_bot.py:AutoBot, auto_bot.py:_chain_stop, auto_bot.py:_step_plan
- def _step_rows:4152 - The bot's own trades of the day out of the journal (board taps left out); a raised trade that is still open counts whatever its day. <- auto_bot.py:AutoBot, auto_bot.py:_chain_stop, auto_bot.py:_step_plan
- def _step_plan:4170 - {"k": step 1-3 of the next trade, "c": chain id, "from": the loss that starts it, "busy": the chain whose raised trade is open}, or None (switched off / not pap <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_step_view
- def _step_view:4183 - For the phone and the report: is it on, and what the next trade takes. Never raises. <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick, auto_bot.py:status, clone_v2_gateway.py:create_app
- def loss_streak:4191 - B320 (owner 02 Dec): consecutive CLOSED losing trades today, newest first (a win or a still-open trade ends the count). <- auto_bot.py:AutoBot, auto_bot.py:_one
- def _one:4210 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step, server_report.py:_up_line
- def _alt_on_now:4891 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:_wv_gate
- def _stale_hold:4895 - B569 (owner 14 Dec): remember an entry held by old/missing data (for the Home data-age line).
- def stale_holds:4902 - (holds in the last `window` seconds, distinct names) - entries held by old data. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line
- def tape_summary:4908 - Plain Hindi lines from the decision tape: per decision code, how often and how often the lean was right 15 minutes later; <- auto_bot.py:shadow_lines, server_report.py:build
- def _acc:4950 <- auto_bot.py:tape_summary
- def shadow_lines:5027 - B512: only the shadow-measurement lines of tape_summary (they never vote) - for the phone's 'शैडो जाँच' card. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_shadow
- def postexit_summary:5035 - B477 (owner 09 Dec): after a LOSING exit, did the underlying turn back in our direction? Plain Hindi lines for the server report. <- server_report.py:build
- def postexit_premium_lines:5053 - B518 (owner 11 Dec): for every exit, the same option's premium for 60 minutes after it: the highest / lowest point (in % of the exit price and in minutes) <- server_report.py:build
- def twin_lines:5078 - B519 (owner 11 Dec): four paper tracks side by side (after-wait = what the bot really does; instant = the moment the signal first agreed, no stability/confirm w <- server_report.py:build
- def pnl_one_lot:5111 - B709: a trade's net at 1 lot out of its net at `lots` lots (the paper book takes Rs 50 a trade, whatever its size). <- auto_bot.py:AutoBot, auto_bot.py:_jtick
- def real_pnl:5116 - B709: the money a closed trade really made (journal exit["pnl"] is the 1-lot net, "all" the net with the lots taken). <- auto_bot.py:AutoBot, auto_bot.py:_before, auto_bot.py:_duel_tick, auto_bot.py:_jlines
- def step_state:5121 - B709, pure. rows = [{"id", "t", "k": step the trade was opened at, "c": chain, "x": None while open or (closed at, net or None = never filled)}] of the bot's ow <- auto_bot.py:AutoBot, auto_bot.py:_step_plan
- def step_count:5143 - B712 (owner 29 Dec 12:15 "136 वाला गलत तरीके से लगा था", his rule of 09:49), pure: EVERY closed trade of the bot moves the count, in the order they closed after <- auto_bot.py:AutoBot, auto_bot.py:_step_plan, auto_bot.py:day_lots_count
- def _count_order:5153 <- auto_bot.py:step_count, auto_bot.py:step_thirds
- def step_thirds:5157 - B711, pure: when each third loss in a row closed, by the very count of step_count. <- auto_bot.py:AutoBot, auto_bot.py:_chain_stop
- def step_lots:5168 - B709, pure: (lots, rupees) of a raised trade - 3 or 6 lots, cut down to what fits in STEP_CAP. <- auto_bot.py:AutoBot, auto_bot.py:_one
- def step_line:5177 - B709: the day's report line - the bot's own closed trades with their real lots against the same trades at 1 lot, and how the chains went. <- auto_bot.py:compact_lines
- def _is_tap:5207 - B584: journal entry opened by a tap on the board (take_pick labels it 'हाथ से चुना (बोर्ड)'). <- auto_bot.py:AutoBot, auto_bot.py:_step_rows, auto_bot.py:compact_lines, auto_bot.py:loss_run
- def _prem_vs_code:5212 - B599 (owner 16 Dec "हाँ, जोड़ो"): T-line - |pr buy premium at entry; |vs the VS shadow's stop=target %% and its result (Rs, after Rs50) or 'चल' while open. Reco <- auto_bot.py:compact_lines
- def _entry_code:5223 - B592: T-line tail - |da F12 O40 ... (age in s of each box's data at entry) |bx F+ O- ... (lean) |sl fill vs plan premium %. <- auto_bot.py:compact_lines
- def box_hits:5237 - B598: {box: [checked, right]} - each box's lean vs the underlying's 15-minute move (>= 0.03%) over decision rows (X line, 5-day HX table). <- auto_bot.py:box_hits_day, auto_bot.py:compact_lines
- def box_hits_day:5252 <- server_report.py:build
- def compact_lines:5256 - B575 (owner 15 Dec): BK2 - the day's whole picture in short codes (no words) so it reads fast and saves usage limit. <- server_report.py:build
- def shadow_flags:5428 - B603: which shadow rule (C1-C6) would have blocked this trade. Value True / False, or None when the trade has no data for it. <- auto_bot.py:loss_c_lines
- def loss_c_lines:5457 - B603 items 17 + 19 (owner 17 Dec): L = today's losing trades by reason (a trade can have several); <- auto_bot.py:compact_lines, clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def delta_lines:5495 - B608: DF = decision rows that had a D (delta) lean / all decision rows, and how they leaned (+ / - / flat). <- auto_bot.py:compact_lines
- def da_line:5526 - B595 (owner 16 Dec): trades whose box data was older than 5 minutes at entry (from the T-line da ages), e.g. TITAN O1052. <- auto_bot.py:compact_lines
- def tb_stats:5540 - B595: [n, wins, total] of the bot's own trades where the move had already run at entry (the TB 'चल-निकली' group) - kept per day for the H table. <- server_report.py:build
- def q429_line:5547 - B595 (owner 16 Dec): what the Dhan 429s cost - minutes with a 429 (em = {"HH:MM": n} from dhan-count.json) matched with the bot's <- server_report.py:build
- def wv_report_lines:5568 - B617 (owner 18 Dec "15 सुधार"): WV = each input's weight today (CE/PE, accuracy-50; 0 = not used) and the score of every trade; <- server_report.py:build
- def day_stop_pick:5605 - B683: the bot's trades of one day as (opened, closed or None, net or None, ...) -> (the ones a bot that took no NEW trade once the day's closed net <- auto_bot.py:AutoBot, auto_bot.py:_day_stop
- def day_lots_pick:5618 - B683: "1-2-4 लॉट" - trades in the order they were opened; each one's lots come only from the trades already closed when it opened: 1, after a loss 2, <- auto_bot.py:AutoBot, auto_bot.py:_day_stop
- def day_lots_count:5636 - B712: the lots of every trade of a day when each closed loss moves the count (step_count): 1, after a loss the 2nd, after two the 3rd; a win or the third loss p <- auto_bot.py:AutoBot, auto_bot.py:_day_stop
- def duel_view:5644 - B667: {"since", "d", "a": the bot with its real lots, "o": the same trades at 1 lot, "r": every trade the other way round, "b": what the direction rule stopped, <- auto_bot.py:AutoBot, auto_bot.py:_duel_tick, auto_bot.py:duel, clone_v2_gateway.py:create_app
- def kind_stats:5675 - B576: {kind: [n, wins, total]} for today - AS = the real (straight) trades of the journal, every other key a paper twin track. <- auto_bot.py:compact_lines, clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload, server_report.py:build
- def rules_line:5697 - B576: the rules that were live when this report was made (so days can be compared with the right rule set). <- server_report.py:build
- def compact_extra:5704 - B576: more BK2 lines - M market (NIFTY from the tape), P money check (bot net / costs / gross), N per-name funnel, G gate counters. <- server_report.py:build
- def grid_lines:5745 - B527: for each track, the stop/target pairs ranked by total after Rs50 per trade (1 lot); 5/5 shown for reference. Pair = stop%/target% on the premium. <- server_report.py:build
- def twin_market_lines:5770 - B525 (owner 11 Dec): every paper track split by the market at entry (NIFTY % since open: up >= +0.3 / down <= -0.3 / flat) and by whether the bought direction w <- server_report.py:build
- def missed_lines:5802 - B518 (owner 11 Dec): the names the bot did NOT trade (it had a lean, a reason stopped it): what the underlying did in the next 10 and 15 minutes - <- server_report.py:build
- def postexit_backfill:5836 - B478 (owner 09 Dec): the SAME question answered from the stored 1-minute candles of the past days: for every losing bot exit that lies inside the <- server_report.py:build
- def scout_summary:5880 - Plain Hindi lines: how many names qualified, how often the TOP candidate's lean was right 15 minutes later, and which names <- server_report.py:build
- def pool_summary:5913 - B322: plain Hindi lines about the 11-name pool from the saved cfg/state (used by the server report). <- auto_bot.py:AutoBot, auto_bot.py:pool_lines, server_report.py:build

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

## backend/brain_memory.py (243 lines) B286 memory bank (server only, pure Python + SQLite; no network, never places or changes an order).
- def _num:37 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
- def _js:41 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, brain_memory.py:record_plan
- def entry_snapshot:45 - Market context for one name at the moment a trade is first seen. `ctx` is trade_advisor.build_context output. <- clone_v2_gateway.py:brain_snapshot, clone_v2_gateway.py:create_app
- class BrainMemory:64 <- clone_v2_gateway.py:create_app
- def _w:87 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:record_advice, brain_memory.py:record_plan
- def record_plan:94 - The entry plan shown to the owner before ordering (deduped per contract/premium). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_option_entry
- def record_advice:112 - One opinion on one open trade; also keeps the best/worst R the trade reached. <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app
- def sync:132 - Reconcile with the paper engine's position list: first sight of a trade stores its entry context; a closed one is finalised. <- clone_v2_gateway.py:brain_sync, clone_v2_gateway.py:create_app
- def _finalise:168 <- brain_memory.py:BrainMemory, brain_memory.py:sync
- def closed_rows:182 - B312: closed trades (newest first) with the columns the trade review needs. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def summary:199 <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def backup_daily:214 - After the close (16:00 IST+), once per day: consistent copy next to the database; keeps the last 7; trims very old advice rows. <- clone_v2_gateway.py:brain_sync, clone_v2_gateway.py:create_app

## backend/brief_report.py (335 lines) B724 (owner 30 Dec 20:20 "रिपोर्ट जो आए सब कोड में आए ... एक ही बटन से टोटल रिपोर्ट ... सर्वर से लेकर सब कुछ, क्रिप्टो का सारा रिपोर्ट"): the ONE report in shor
uses: re, rules_book
- def f:28 - +12.3 / -5 / +0 : a signed figure without trailing zeros. <- auto_bot.py:study_levels, brief_report.py:market_lines, brief_report.py:rec_lines, brief_report.py:rule_line
- def p:36 <- brief_report.py:fund_lines, brief_report.py:market_lines, brief_report.py:trade
- def dm:40 <- brief_report.py:rule_line, brief_report.py:text
- def trade:45 - .BSE 4150P 1007-1036 130.7>137.23 T +1256 <- brief_report.py:text, v3_one_way.py:Card, v3_one_way.py:build
- def rule_line:57 <- brief_report.py:text
- def _marks:95 - Best and worst point of each main-bot trade from the long report's T lines: {(name, hhmm): "pk4.6/-3.7"}. <- brief_report.py:text, morning_pick.py:MorningBot, morning_pick.py:_hold, morning_pick.py:_run
- def rec_lines:105 - R1 3/3 +3032 t+2176 78/50 ... ; lines with nothing today and nothing in total are only named. <- brief_report.py:text
- def _find:136 <- brief_report.py:bk, brief_report.py:data, brief_report.py:dh, brief_report.py:market_lines
- def _g:143 <- brief_report.py:bk, brief_report.py:crs, brief_report.py:data, brief_report.py:dh
- def server_lines:150 - #4 out of the long report's own lines; a line that does not have the expected shape comes through as it is. <- brief_report.py:text
- def add:154 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
- def sv:168
- def ram:174
- def dh:181
- def data:188 <- liq_card.py:Card, liq_card.py:build, liq_card.py:sig, main.py:app_main
- def ws:194
- def crs:199
- def bk:208
- def upd:214
- def ck:218
- def market_lines:233 <- brief_report.py:text
- def fund_lines:277 - B732: LQ = the crypto accounts against liquidation. D Demo / P paper; have/need $, +what to add, how far the price is against it > how far the money lasts / its <- brief_report.py:text
- def text:286 - The server's part. The phone adds its own lines (PH to DR) and END. <- server_report.py:build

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
- def main:82 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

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
- def main:252 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## backend/clone_signal_runner.py (3245 lines) BOT KING Clone: server-side READ-ONLY signal runner (paper/analysis only).
uses: box_table, filter18, filter_lab, history_bank, market_flow, momentum_paper, morning_pick, move_study, night_five, oi_lock, oi_timeline, scanner_engine, server_doctor, telegram_alerts, trade_review, v3_equity_session_calendar, v3_fut_buildup, v3_heavyweights, v3_live_candle_bridge, v3_m_forward, v3_news_cue, v3_option_oi_flow
- def stock_state_load:91 - B262: keep the share F/N leans across runner restarts (they refill only a few per cycle). <- clone_signal_runner.py:main
- def stock_state_save:104 <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh
- def in_session:163 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_stall_note
- def candle_from:174 - B700: first day of a 1-minute candle download: 4 days back as always, 5 when a holiday beside a weekend leaves fewer than two trading days <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:order_lane_loop
- def last_close_end:184 - Epoch of the most recent trading-day 15:45 IST that is <= now (None when no trading day in the last 10 days). <- clone_signal_runner.py:quiet_skip, clone_signal_runner.py:slow_pass_turn
- def data_quiet:196 - True outside the 09:10-15:45 refresh window of a trading day (weekends, holidays, nights). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:fast_chain_time, clone_signal_runner.py:oi_loop, clone_signal_runner.py:quiet_skip
- def closed_sleep:206 - B554 (owner 13 Dec audit): a closed-market wait never runs past the next 09:15 open (a 300 s wait at 09:14 used to delay the first sweep to ~09:20). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:quote_loop
- def quiet_skip:218 - True when the market is closed AND this data was fetched after the last close (it cannot change until the next open). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:stock_refresh
- def quote_table:231 - One compact table of every price the gateway returned. `t` = when that price last CHANGED (for `since`). <- clone_signal_runner.py:quote_once
- def quote_once:256 <- clone_signal_runner.py:quote_loop
- def stage_wait:271 - B586 S6: seconds this lane still waits after the 09:15 open (0 = go now). <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:oi_loop, clone_signal_runner.py:vix_loop
- def quote_loop:283 - B263: separate lane so prices stay a few seconds old while the signal cycle runs once a minute.
- def doctor_loop:306 - B318: server doctor every minute: checks, repairs through the updater's whitelist, keeps a visible log (doctor-log.json).
- def vix_loop:322 - B318: India VIX (Dhan IDX_I) every minute in the session: a risk control for the paper auto-bot, never a vote.
- def _read_vix:343 - B332: the latest India VIX reading ({"ltp","chg","at"}) for the 18-filter lock, or None. <- clone_signal_runner.py:chain_turn
- def post:373 <- clone_replay.py:bank_fetch, clone_replay.py:main, clone_signal_runner.py:MomentumIO, clone_signal_runner.py:_fetch
- def rate_limited:390 <- clone_signal_runner.py:doctor_loop
- def with_integrity:395 - Same transport-digest check the phone client performs. <- clone_replay.py:bank_fetch, clone_replay.py:main, clone_signal_runner.py:_fetch, clone_signal_runner.py:box_fetch_loop
- def evaluate:408 - Pure function: one symbol/timeframe -> signal row (no I/O). <- clone_signal_runner.py:cycle
- def cap_signal_size:447 - JSON text of `out` guaranteed under `limit` bytes: heaviest informational parts are dropped first. <- clone_signal_runner.py:main
- def atomic_write:459 <- botking-clone-web-renew.py:main, botking-clone-web-renew.py:save_state, clone_dhan_token_install_20261127.py:install, clone_replay.py:candle_bank_save
- def index_prev_tail:473 - B590: the index future's previous-session last 30 bars, fetched once a day (a failed fetch is retried after 5 min). Never raises. <- clone_signal_runner.py:fut_snapshot
- def fut_snapshot:491 - Index-future price lean + premium (basis) trend from today's 1m futures candles. Read-only; None on any problem. <- clone_signal_runner.py:cycle
- def basis_step:524 - The index F's last step (B252), in its own function since B662 so that the live F of an index uses the same maths: when the futures <- clone_signal_runner.py:fut_row, clone_signal_runner.py:fut_snapshot
- def oi_snapshot:542 - Nearest-expiry option-chain OI-change lean for one index (read-only). None on any problem. <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:cycle, clone_signal_runner.py:slow_pass_turn
- def news_refresh:593 - Every 10 min: Google News RSS headline cue for the 3 indices. Read-only, display + ledger only. <- clone_signal_runner.py:main
- def oi_morning_step:623 - Pure: record the first decisive OI lean after 09:20 IST per index, score it vs the close (>=15:20 IST). <- clone_signal_runner.py:main
- def closed_lean:654 - B728 (owner's copy of 31 Dec 08:24: BANKNIFTY "O —"): a reading of the closed hours without a direction no longer wipes the last good one from the <- clone_signal_runner.py:cycle
- def open_lean:663 <- clone_signal_runner.py:cycle
- def cycle:667 <- clone_signal_runner.py:main
- def change_events:813 - Pure: bias/state changes between two cycles -> list of journal rows (B246). <- clone_signal_runner.py:main
- def append_journal:844 <- clone_signal_runner.py:main
- def prev_close:860 <- clone_signal_runner.py:cycle
- def ledger_step:880 - Pure: record M predictions every 5 min, score them after 20 min. Mutates and returns ledger. <- clone_signal_runner.py:main
- def _gate_row:938 <- clone_signal_runner.py:vote_gate
- def vote_gate:959 - Pure evidence gate per box (B252): enough INDEPENDENT scored samples, hit-rate above the bar, <- clone_signal_runner.py:main
- def agg:967 <- clone_signal_runner.py:vote_gate
- def ledger_summary:1029 <- clone_signal_runner.py:main
- def summary:1049 <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def fno_name:1076 - Underlying of a Dhan scrip-master F&O trading symbol. A roster name that itself holds a hyphen (BAJAJ-AUTO) is matched whole. <- clone_signal_runner.py:parse_future_contracts, clone_signal_runner.py:parse_lot_sizes, clone_signal_runner.py:parse_option_contracts
- def parse_lot_sizes:1086 - Pure: Dhan scrip-master lines -> {"NIFTY": 65, ...} for index and stock options (first seen wins). <- clone_signal_runner.py:load_lot_sizes
- def parse_option_contracts:1110 - Pure: scrip-master lines -> {"NIFTY|2026-12-02|24500|CE": [segment, security_id, lot]} for <- clone_signal_runner.py:load_lot_sizes
- def parse_future_contracts:1145 - Pure: scrip-master lines -> {"NIFTY": ["NSE_FNO", security_id, lot, "2026-12-30"]} nearest index future (B260: and roster-share futures). <- clone_signal_runner.py:load_lot_sizes
- def lot_by_expiry:1169 - {"NIFTY|2026-12-02": 65, ...}: exact lot per underlying+expiry (lots can differ by expiry). <- clone_signal_runner.py:main
- def contracts_expired:1185 - B664: True when a stored nearest future has already expired (the list is from before the expiry day), so the list must be read again. <- clone_signal_runner.py:load_lot_sizes
- def master_due:1190 - B664: read Dhan's contract list (31 MB) now? No usable list or an expired one: at once, also in the market. Otherwise never on a weekday <- clone_signal_runner.py:load_lot_sizes
- def master_download:1203 - B664: the list goes to a file in small pieces. A cut-off download raises, so half a list is never used. <- clone_signal_runner.py:MomentumIO, clone_signal_runner.py:load_lot_sizes, clone_signal_runner.py:shares
- def load_lot_sizes:1220 - Cached lot-size map from Dhan's public scrip master (when it is read again: master_due). Never raises. <- clone_signal_runner.py:main, sim_bot.py:_lots
- def rows:1252 <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def with_prev:1314 - B590: (bars for the lean, how many previous-session bars were put in front). Today's bars alone once there are `need` of them. <- clone_signal_runner.py:fut_row, clone_signal_runner.py:fut_snapshot
- def fut_row:1324 - The F row (futures lean + build-up) from one day's futures bars. Same maths as before B553, shared by the candle and live paths. <- clone_signal_runner.py:fut_live_update, clone_signal_runner.py:fut_refresh_name
- def fut_refresh_name:1352 - One name's futures lean + build-up (1 Dhan call). Never raises. <- clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- def fut_live_update:1379 - B553 (owner 13 Dec): the live futures price + OI (WebSocket, seconds old) extend the last candle tail by the current minute and the <- clone_signal_runner.py:box_publish
- def load_futures:1419 <- clone_signal_runner.py:order_lane_loop
- def stock_refresh:1426 - B260: rotate through the roster shares: a few futures leans and a few headline cues per cycle (display + ledger <- clone_signal_runner.py:_run, clone_signal_runner.py:stock_refresh_bg
- def stock_refresh_bg:1487 - B437: one stock_refresh at a time in its own thread; the cycle goes on with whatever the last run left in STOCK_STATE. <- clone_signal_runner.py:main
- def _run:1494 <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:_after, morning_pick.py:_run
- def share_news_row:1504 - B281: headline cue row for one share over the given look-back window ("1d"/"3d"); None when the feed fails. <- clone_signal_runner.py:stock_refresh
- def oi_names:1521 - B268: indices come back every few shares so their chains stay fresh; shares fill in between. <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop, clone_signal_runner.py:slow_pass_job
- def chains_load:1533 - B295: keep the stored option-chain summaries across a runner restart (an update restarts it; the store used to shrink to a few names). <- clone_signal_runner.py:main
- def chains_save:1545 <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop, clone_signal_runner.py:slow_pass_turn
- def open_order_names:1561 - B317 order mode: the underlyings of the orders that are OPEN right now (from the server's own book), [] when none. <- clone_signal_runner.py:order_lane_loop
- def order_lane_loop:1576 - B317: with an open order, the market view for THAT name must be as fresh as Dhan allows (hold / raise stop / exit advice
- def oi_focus:1639 - B310: the symbol a phone is looking at right now (written by the gateway), or None. Keeps the viewed chain a few seconds old. <- clone_signal_runner.py:oi_loop
- def oi_result_apply:1655 - B656 (owner 22 Dec "कारण ख़त्म करना था"): store one chain turn's O lean. A fresh chain that shows NO measurable direction (OI change too small / <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:slow_pass_turn
- def o_flat:1671 - B728: True when the last reading did come but had no direction (equal, or a change too small). <- clone_signal_runner.py:box_publish
- def oi_why_code:1677 - B557: a 2-4 letter code for why a chain gave no O lean (shown in the short report next to the name). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn
- def session_start:1686 - B557: 09:00 IST of today - an O lean older than this is from an earlier session. <- clone_signal_runner.py:box_age, clone_signal_runner.py:box_publish, clone_signal_runner.py:group_ages
- def tier2_names:1692 - B603 item 8 (owner 17 Dec): tier 2 = NIFTY, BANKNIFTY, SENSEX + open-trade names + shortlist, at most 11 names. <- clone_signal_runner.py:oi_loop
- def chain_stall_note:1698 - B603 items 11/16: a chain-loop stall = no chain saved for OI_STALL_S in market hours. Writes one row when it starts <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:chain_watchdog
- def chain_watchdog:1722 - B603 item 11: looks every 15 s whether the chain loop still saves chains (a stuck loop cannot report itself).
- def chain_turn:1729 - One chain call for one name: stores the chain, its O lean and the small study files. Returns "ok" / "none" (no direction) / "429" (Dhan's own <- clone_signal_runner.py:fast_chain_lap, clone_signal_runner.py:oi_loop
- def chain_refused:1778 <- clone_signal_runner.py:chain_turn, clone_signal_runner.py:slow_pass_turn
- def active_refresh:1811 - B712: the shares whose chains are read in market hours follow the gateway's word for the day (BSE and the shares among the evening's five). Without a word for t <- clone_signal_runner.py:oi_loop
- class ChainPace:1827 - The fast names' spacing + today's counts; kept in chain-pace.json so a restart or an update carries the day on.
- def clean_day:1843 - A full market day (first call by 09:20, last after 15:25, at least 85% of the planned calls) without a single 429. <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:roll
- def roll:1850 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:gap, market_flow.py:TickBars, market_flow.py:flush
- def gap:1862 <- clone_signal_runner.py:fast_chain_lap
- def pick:1871 <- clone_signal_runner.py:fast_chain_lap, crypto_one.py:OnePanel, crypto_one.py:__init__, crypto_one.py:all_coins
- def note:1874 <- clone_signal_runner.py:fast_chain_lap, clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, crypto_engine.py:Engine
- def got:1890 - Real seconds between two answers of Dhan for the same name today: [count, sum, longest]. <- clone_signal_runner.py:chain_turn
- def save:1898 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def fast_chain_time:1909 - 09:10-15:45 of a trading day (and the 09:14-15:32 session itself): the paced lane; every other hour is the quiet one. <- clone_signal_runner.py:oi_loop, clone_signal_runner.py:slow_pass_job
- def next_trading_day:1914 <- clone_signal_runner.py:slow_pass_job
- def prev_oi_load:1923 <- clone_signal_runner.py:prev_oi_verify, clone_signal_runner.py:slow_pass_job, clone_signal_runner.py:slow_pass_turn
- def slow_pass_job:1934 - (which, for_day, name) of the next closing-OI read, or None. which: "e" = 18:30 to midnight of a trading day (for the next trading day), <- clone_signal_runner.py:oi_loop
- def slow_pass_turn:1962 - One share's full chain while the market is closed: its closing OI goes to prev-oi.json (tomorrow's "yesterday"), the chain itself to the store <- clone_signal_runner.py:oi_loop
- def prev_oi_verify:1998 - Once a day per fast name: our saved closing OI against Dhan's previous_oi in today's first chain (report line PV). Never raises. <- clone_signal_runner.py:chain_turn
- def fast_chain_lap:2018 - One paced call for the fast name that has waited longest; returns how many seconds to sleep before the next one. <- clone_signal_runner.py:oi_loop
- def oi_loop:2036 - B264/B268: option-chain OI leans and the full chain summaries in their own thread, one name every ~OI_CALL_GAP_S s
- def candles_save:2126 - B268: two sessions of 1m candles for every name in ONE compressed file; the phone reads it once, then only deltas. <- clone_signal_runner.py:box_fetch_loop
- def candles_load:2143 - B273: after a restart start from the stored candles, so the box table and the Scanner never go empty while the first pass runs. <- clone_signal_runner.py:main
- def ram_hist_sample:2158 - B576: one RAM sample: available / swap used (MB), the biggest gateway process, its parent-most pid, this runner's size and pid. <- clone_signal_runner.py:ram_hist_loop
- def ram_hist_loop:2219 - B576 (owner 15 Dec): every 5 minutes one line in ram-hist.jsonl (kept to ~3 days) - the report shows today's minimum free RAM, swap, process sizes and restarts.
- def daily_file_names:2236 - B563: names present in the daily file (0 when missing). <- clone_signal_runner.py:daily_fetch_loop
- def daily_collect:2244 - B563 (owner 14 Dec, report: daily candles for only 21 of 54 names -> 33 names "इतिहास कम" all day): a name that fails (429) is retried in later passes <- clone_signal_runner.py:daily_fetch_loop
- def daily_evening_due:2269 - B667: one more read of the daily candles after 19:00 on a trading day (the file's 12-hour clock left it a day behind every evening). <- clone_signal_runner.py:daily_fetch_loop
- def daily_fetch_loop:2277 - B274: daily candles (last ~45 sessions) for every name, refreshed about twice a day, for the trade advisor (5/10/30-day ranges and trend).
- def _fetch:2303 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:paced_market_quotes, clone_v2_gateway.py:quote
- def morning_ready_loop:2321 - B667 (owner 23 Dec): from 19:10 the frozen list for the next morning's 09:31 version (morning_pick.EveningJob). No Dhan call in market hours;
- def fetch:2324 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:gold_step
- def contracts:2327 <- delta_demo.py:Demo, delta_demo.py:avg_count, delta_demo.py:fund, delta_demo.py:manage
- def daily:2330 <- momentum_paper.py:ask, momentum_paper.py:day_job
- def move_study_loop:2351 - B305: nightly (after 16:00 IST) 1-minute bars of ~25 sessions -> pullback/swing statistics. Display/learning only.
- def fetch:2364 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:gold_step
- def sim_code_ver:2382 - B460: fingerprint of the code the simulator replays - a new deployed bot version makes the simulator due again at once (no waiting for tomorrow). <- clone_signal_runner.py:sim_loop
- def sim_due:2395 - B439/B460: the simulator runs outside market hours (after 16:15 or before 08:00 IST, weekends too) when the last run is 20 h+ old, <- clone_signal_runner.py:sim_loop
- def _in_market_hours:2408 <- clone_signal_runner.py:sim_loop
- def _mem_avail_mb:2413 <- clone_signal_runner.py:_run_sim, clone_signal_runner.py:sim_loop
- def _run_sim:2426 - B465/B469: run one simulator process at nice 19; kill it if free memory falls under SIM_MIN_FREE_MB. Why it ended is written to sim-stderr.log. <- clone_signal_runner.py:sim_loop
- def sim_loop:2461 - B439: nightly simulator (sim_bot.py): the last 25 days replayed minute by minute through the real auto-bot + paper engine,
- def gateway_get:2502 <- clone_signal_runner.py:open_order_names, clone_signal_runner.py:telegram_loop
- def telegram_note:2509 <- clone_signal_runner.py:telegram_loop
- def telegram_loop:2519 - B305: market line every N seconds while the market is open + an instant note when a paper trade closes. Needs the private
- def tick_candles_use:2598 - B564: when the last API fetch is under 5 minutes old and the live-tick candles reach the last closed minute, <- clone_signal_runner.py:box_fetch_loop
- def box_fetch_loop:2617 - B268: every name's 1m candles in their own thread (Dhan Data API: 5/s, we use about 3/s at most), so the table and
- def box_refresh:2686 - B261/B268: called once per minute cycle. The cycle's fresh index leans are handed to the table; candles for every <- clone_signal_runner.py:main
- def news_tone:2695 - B268: one colour word for the phone: GOOD (green), BAD (red), NEUTRAL (yellow; also when there is no direction). <- clone_signal_runner.py:box_publish, clone_signal_runner.py:scanner_publish
- def _copy:2705 - B277: several threads write these dicts; copy with a retry so a publish never dies on 'changed size during iteration'. <- clone_signal_runner.py:box_publish
- def chain_for_record:2715 - B662: the money recorder gets a chain only while it is current; before, a share's chain of an earlier hour or day was written as this minute's. <- clone_signal_runner.py:box_publish
- def group_ages:2724 - B662: once a minute in the session, the real age (s) of the data of both groups: [HH:MM, oldest chain / O / F of the 4, middle O age + names with O, <- clone_signal_runner.py:box_publish
- def box_age:2743 <- clone_signal_runner.py:group_ages
- def worst:2747 <- clone_signal_runner.py:group_ages
- def mid:2750 <- clone_signal_runner.py:group_ages
- def box_publish:2763 - Assemble the one-call table from the rows, share leans and the last cycle's index leans. <- clone_signal_runner.py:box_fetch_loop, clone_signal_runner.py:box_refresh, clone_signal_runner.py:order_lane_loop
- def _fut_of:2856
- def agg_bars:2886 - B269: completed N-minute candles built from 1m bars (epoch seconds); the still-forming bucket is dropped. <- clone_signal_runner.py:durability, clone_signal_runner.py:scanner_publish
- def lean_dir:2907 <- clone_signal_runner.py:durability, trade_advisor.py:agreement
- def durability:2913 - B271: how likely the lean can HOLD (60 minutes / 2 hours / 1 day): independent checks, each agrees or not. Not a probability. <- clone_signal_runner.py:scanner_publish
- def scanner_publish:2968 - B269/B271: Scanner table + Super Five on the server: the owner's 17 filters over the stored 1m candles (1m, 5m, 15m frames); <- clone_signal_runner.py:box_fetch_loop
- class MomentumIO:3036 - What backend/momentum_paper.py needs from outside: prices through the gateway, the share list from Dhan's contract file. <- clone_signal_runner.py:momentum_loop
- def nifty:3042 <- momentum_paper.py:day_job
- def next_day:3056 <- momentum_paper.py:day_job
- def shares:3064 <- main.py:app_main, main.py:rules_home_page, momentum_paper.py:day_job
- def quotes:3077 <- market_feed.py:AngelFeed, market_feed.py:history, market_feed.py:option_chain, momentum_paper.py:day_job
- def daily:3080 <- momentum_paper.py:ask, momentum_paper.py:day_job
- def momentum_loop:3084 - Momentum shares, PAPER ONLY (owner 23 Dec): one short step every 10 minutes on trading evenings (16:20-23:00); on the last
- def main:3106 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account
- def exit_mark:3214 - B594 (owner 16 Dec): one line in exits.jsonl when the runner stops (term = systemd stop/restart, err:X = a crash), so the report's <- clone_signal_runner.py:_run_marked, clone_signal_runner.py:_term
- def _run_marked:3224
- def _term:3227

## backend/clone_v2_gateway.py (4881 lines) Separate B2 clone-only Oracle login gateway, SSK authenticated and read-only.
uses: app_prefs, app_status, arm_watch, auto_bot, brain_memory, call_stats, crypto_engine, data_digest, delta_demo, delta_rules, device_registry, dhan_feed, dhan_option_metrics, dhan_renewal_health, dhan_ws, filter18, futures_context, history_bank, hold_all, market_flow, momentum_paper, morning_pick, night_five, oi_backtest, oi_lock, one_way_day, pin_login, re, rules_book, server_cards, server_paper_positions, server_report, side_share, today_move, trade_advisor, trade_review, v3_equity_session_calendar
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
- def m9_base:1628 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- class PaperOpen:1631
- class PaperClose:1640
- def paper_json:1645 <- clone_v2_gateway.py:app_heartbeat, clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:auto_config_get
- def paper_heartbeat:1651
- def paper_report:1656 - B271/B272: paper trade summary per day / week / month (wins, losses, stop-loss/target, net P&L); mode=PAPER or LIVE.
- def paper_book:1662 - B272: the order book for one IST day (default today) plus every open order, each with its status.
- def paper_review:1679 - B312: why each closed paper trade won or lost + which entry signals were right/wrong + a scoreboard (display only).
- def paper_cards:1699 - B304: server-built dashboard blocks (display only); the phone paints them as they are.
- class HoldAllIn:1753
- def rules_hold:1758 - B726: no new paper trade of any rule / let them trade again. Open trades, records, Demo, the shares held and trades by hand are not touched.
- def rules_payload:1775 - B724: rules_book.collect with what this process already holds; the crypto / Demo services and the shares-held book come from their own state files. Read only. <- clone_v2_gateway.py:_rules_try, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, clone_v2_gateway.py:rules_all
- def rules_all:1809 - B724: the same list as in the cards, whole: today's closed trades and every record-only line (asked only when the owner opens that list).
- class MorningSkipIn:1814
- def morning_status:1820
- def morning_skip:1825 - B667: the owner takes one name off (or back on) the ready list of the coming morning.
- def paper_study:1836 - B305: the nightly move study (swing sizes, how often a swing reached X points) for the ticket hints. Read-only file.
- def paper_events:1850 - B271: positions closed after `since` (stop-loss / target hits) for an instant alert on the phone.
- def paper_state:1856
- def conn_status:1877 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state
- def data_age_line:1935 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state
- class PaperSettings:1968
- def paper_settings_get:1974
- def paper_settings_set:1979 - B298: paper-only limits (daily loss, 15:15 square-off). Cannot touch live orders (permanently OFF).
- def _count_calls:1994
- class AppBeat:2004
- def app_heartbeat:2017 - B300: a phone app posts its tiny status slip; shown in the server report. Display only.
- class AppPrefs:2030
- def _app_prefs_mod:2034 <- clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def _app_prefs_path:2041 <- clone_v2_gateway.py:app_prefs_get, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def app_prefs_get:2045 - B550: the phone's own settings (no keys or PINs), so a clean install refills them after login.
- def app_prefs_post:2051
- def _crypto_mod:2060 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch
- def _crypto_dir:2067 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch
- class CryptoSettings:2072
- class CryptoCmd:2076
- class CryptoPatch:2083
- def _settings_log:2088 - B681 (owner 24 Dec: paper range changed, no record of when): every settings save adds one line - time, what changed, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def flat:2091 <- clone_v2_gateway.py:_settings_log, clone_v2_gateway.py:create_app
- def crypto_state:2111
- def crypto_settings:2123
- def crypto_cmd:2132
- def crypto_settings_patch:2143 - B704: one changed setting from the phone, merged into the settings saved on the server
- def _demo_mod:2160 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def _demo_dir:2167 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:demo_keys, clone_v2_gateway.py:demo_keys_remove
- class DemoSettings:2172
- class DemoCmd:2176
- class DemoKeys:2180
- def demo_state:2191
- def demo_settings:2209 <- page_copy.py:panel_of
- def demo_cmd:2218
- def demo_keys:2229
- def demo_keys_remove:2250 - B685 (owner 24 Dec "दोनों की डिलीट कर दी है, तब भी दोनों की दिखा रहा है"): remove one side's saved key from the server
- def _rules_dir:2278 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_keys_remove, clone_v2_gateway.py:rules_cmd, clone_v2_gateway.py:rules_state
- def _rules_mod:2283 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_cmd
- def rules_state:2291
- def rules_cmd:2303
- def paper_open:2313
- def paper_close:2332
- class PaperLevel:2343 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- class PaperOpenOption:2348 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def option_contract:2365 <- clone_v2_gateway.py:auto_strikes, clone_v2_gateway.py:auto_universe, clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick
- def opt_px_recent:2387 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def bank_px:2397 - B603: (price, age s) from the live bank (WS tick, else the last REST price) no older than max_age; None if the bank has none. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:quote_one
- def quote_one:2413 - B603 (owner 17 Dec, one pipe): the entry/plan price comes from the server's live bank (<= 60 s old). A plan never asks Dhan: <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option, clone_v2_gateway.py:paper_option_entry, clone_v2_gateway.py:strike_refusal
- class PaperPreviewOption:2462
- def paper_preview_option:2477 - Rupee view from the SAME server maths the engine uses; no quote, no order.
- class PaperEdit:2487
- def paper_edit:2498 - B255: edit stop/target/averaging of an OPEN paper position; the trade itself is never editable. <- main.py:app_main, main.py:apply_edit, main.py:paper_edit_dialog, main.py:save_edit
- class PaperCarry:2516
- def paper_carry:2524 - B397: this trade stays overnight (carry true) or is cut at 15:15 (carry false); null = follow the global setting. <- main.py:_toggle_carry, main.py:app_main, main.py:desk_positions_build
- def strike_refusal:2535 - B684 (owner 24 Dec "हाँ, जोड़ दो"): Hindi reason when a hand / board order's strike is more than STRIKE_MAX_PCT from the name's price, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_open_option
- def paper_open_option:2563 <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def read_private_text:2601 <- clone_v2_gateway.py:auto_chain_rows, clone_v2_gateway.py:auto_last_price, clone_v2_gateway.py:auto_vix, clone_v2_gateway.py:create_app
- def signals_latest:2610
- def snapshot_boxes:2623 - B261: the server box table (T/C/M/F/N/O for the indices and roster shares) in ONE read-only call.
- def add_vote_fields:2641 - B541 (owner 12 Dec): each row carries the bot's OWN numbers, so the phone shows exactly what the bot votes with. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_boxes
- def snapshot_quotes:2666 - B263/B268: all 54 prices from the server quote lane (about every 3 s in regular hours) in ONE read-only call.
- def snapshot_chains:2687 - B268: option-chain summaries (PCR, max pain, OI totals, 7 listed strikes) for the indices and shares, kept on the
- def snapshot_filter18:2720 - B299: today's 9:20 18-filter lock for NIFTY/BANKNIFTY/SENSEX. Display only - not a vote.
- def snapshot_digest:2736 - B553: the compact coded digest (last line + the day's half-hourly lines + the code key) for the phone's copy button.
- def snapshot_momentum:2748 - The momentum card: holdings, value against NIFTY, how the list was made. Display only.
- def snapshot_shadow:2762 - B512: today's shadow-measurement lines (ADX, time, strength vs NIFTY, gap, sector, VIX, OI, rank) for the phone card. Display only - never a vote.
- def snapshot_oi_lock:2777 - B294: today's OI lock (9:15 / 9:20 / 9:25) for the 3 indices + 51 shares, and a compact week score. Display only - not a vote.
- def snapshot_history_bank:2802 - B297: the history bank. No day -> the list of days kept; ?day=YYYY-MM-DD -> that day's snapshots (&candles=true -> its 1m candles).
- def snapshot_scanner:2818 - B269: the Scanner table (17 owner filters on 1m and 5m candles for every name) and the Super Five ranking, read-only.
- def snapshot_candles:2832 - B268: two sessions of 1m candles for every name, gzip-compressed JSON, in ONE read-only call.
- def signals_journal:2847
- def _ws_creds:2891
- def _ws_wants:2899
- def _ws_opt_wants:2930
- def _ws_opt35_wants:2942
- def dhan_count:2964 - B586 S5: count a request answered from live ticks (the report's DH line); never raises. <- clone_v2_gateway.py:chain_memo_get, clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_eq_quotes, clone_v2_gateway.py:market_futures_context
- def ws_px:2975 <- clone_v2_gateway.py:auto_post_px, clone_v2_gateway.py:auto_px_raw, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants
- def advice_file:2996 <- clone_v2_gateway.py:add_vote_fields, clone_v2_gateway.py:advice_context, clone_v2_gateway.py:auto_age, clone_v2_gateway.py:auto_fresh
- def advice_context:3011 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:brain_snapshot, clone_v2_gateway.py:create_app
- def advise_all:3020 <- clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_advice
- def paper_advice:3112 - B274: a live opinion on every open order (HOLD / RAISE_STOP / EXTEND_TARGET / AVERAGE_OK / AVERAGE_NO / REVIEW / EXIT).
- def paper_suggest:3118 - B274: suggested stop-loss and target before the order, with the reasons and a plain verdict.
- def paper_option_entry:3129 - B275: for BUYING one option contract: buy now (and the most worth paying), wait for a dip (with the premium to wait for) or avoid. <- clone_v2_gateway.py:auto_plan, clone_v2_gateway.py:create_app
- def _rules_try:3174 <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def server_report:3181 - B276: a plain-text server report (versions, ages, counts, token hours, paper engine, auto checks) for the phone's copy button.
- def _work:3221
- def guard_report_lines:3255 - B408: for the server report - recorder health, the bot's trades, and every hand-placed option trade with its warning count. <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def brain_snapshot:3289
- def brain_sync:3298 - Every 10 s (also outside market hours): first sight of a trade -> entry context; closed -> outcome; daily backup after 16:00 IST. <- clone_v2_gateway.py:advice_loop, clone_v2_gateway.py:create_app
- def advice_loop:3310
- def oi_backtest_loop:3320 - B293: once a day after the close (or on a weekend) read last week's rolling-option OI and compare 9:20 OI change with the day and the next day.
- def carried_old:3341 - B587 (33c, owner 15 Dec): a row the runner CARRIED over (the name had no price this turn) is as old as its "c" time, not the file's. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_quotes, clone_v2_gateway.py:server_quote_price
- def server_quote_price:3346 - B270: (price, table time) from the server quote lane when the market is open and the table is fresh, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once, clone_v2_gateway.py:paper_open, clone_v2_gateway.py:paper_option_entry
- def paper_fast_once:3367 - B270: stop-loss / target check from the server quote lane (about every 3 s), no extra Dhan call. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def pending_lows:3414 - B651 (owner 21 Dec): the lowest live tick of each WAITING option since the previous 1 s check, only ticks after the order was placed, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once
- def tick_bars_feed:3435 - B564: 1-minute candles from the live ticks for the indices + the names the runner fetches every sweep <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_once
- def ws_status_write:3456 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def opt_window_refresh:3498 - B572: every 30 s - which names get a live O window (indices + open trades + shortlist, at most 24) and their 7 ATM strikes <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def chain_prev_oi:3546 - B581: previous-day OI of one option leg from the stored chain (it does not change in the day), cached per day. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def live_oi_write:3567 - B572: every ~5 s in the session - one entry per window with every leg's OI / previous OI / premium (the runner makes the O lean), <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def leg_age:3615 - B662: (newest, median) seconds since the last packet of a window's contracts - the true age of its OI; (None, None) without any. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def live_chain_row:3620 - B662: the stored chain row of a FAST name with the live OI, premium and day volume of its +-10 strikes put in, where the live packet is <- clone_v2_gateway.py:auto_chain_rows, clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_chains
- def slow_roster:3654 - The table's shares that are not fast (from the runner's own table file, looked at every 5 minutes). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_names, clone_v2_gateway.py:legs_tick, clone_v2_gateway.py:opt_window_refresh
- def slow_strikes:3667 - name -> (nearest listed expiry, its strikes), read from the contract file once a day in ONE pass (it has every strike of every name). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_window_refresh
- def slow_window_refresh:3683 - Each slow share's 7 strikes around its live price (main connection). No fresh price: the last window stays. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def slow_oi_write:3706 - One pass over the slow shares: every leg's live OI and premium against yesterday's OI saved by the evening chain pass (prev-oi.json). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def fast_follow:3746 - The shares with fast live data today: the owner's (BSE) and the shares among today's five. Changed in place - every reader sees it at the next look - and writte <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def gap_expiry:3759 - Is this the option the 09:31 version buys tomorrow? In a month's last days it is the next month's, and the gap of the old one says nothing about it. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def legs_tick:3764 - Every minute of the session: each name's option of TOMORROW - where that is not the nearest month, three strikes of it join the slow connection - and one look a <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def mem_avail_mb:3810 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop, crypto_engine.py:Engine, crypto_engine.py:once
- def slow_guard:3816 - Low memory six looks in a row: only the slow connection is switched off for the rest of the day (ws35-auto-off). The file is dated, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop
- def slow_oi_loop:3844
- def ws_preopen_check:3875 - B572: 09:10-09:14 - is each connection open with contracts subscribed and packets coming? If not, re-open it once <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop
- def ok:3887 <- auto_bot.py:AutoBot, auto_bot.py:_fresh_bid, clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_keys
- def digest_write:3904 - B553: the compact coded digest (digest.json) every ~10 minutes; never raises. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_fast_loop, clone_v2_gateway.py:snapshot_digest
- def paper_fast_loop:3940
- def _ws_alive:3962 <- clone_v2_gateway.py:bank_gate, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:live_chain_row
- def bank_gate:3971 - B603 items 4/13 (owner 17 Dec): '' when a new bot entry may go, else why not: the live feed is down (open trades still <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def ws_px_live:3993 - B596: a tick <= base s old, or - while that connection is live (a packet in the last 5 s) - a tick <= OPT_QUIET_S old. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def fut_rest_wants:4010 - The futures (name -> pair) that still need a REST price: not live from ticks, and not fetched by REST in the last WS_MISS_EVERY_S. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_wants, clone_v2_gateway.py:paper_poll_once
- def merge_wants:4022 - B596: the open-trade option prices and live futures the paper poll would fetch in its OWN call next ride in this call instead.
- def merge_take:4042 - Keep the merged extras' prices where the paper poll looks first (never raises).
- def fut_names:4066 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_fut_targets
- def fut_slow:4072 - B662: a table share the bot does not trade and nobody holds - its futures come only from the live feed, about once a minute. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:paper_fast_once
- def live_fut_targets:4076 - B414: name -> (segment, security id) of the futures of every name with an open/waiting option trade plus the bot's shortlist. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:paper_fast_once
- def live_fut_take:4098 - Read price + OI of those futures out of the quote answer and publish their build-up state (never raises, never touches option prices). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:merge_take, clone_v2_gateway.py:paper_poll_once
- def paper_poll_once:4117 - Quote only the symbols of OPEN paper positions, inside the shared <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_poll_loop
- def paper_poll_loop:4184
- def auto_signals:4212 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ss_votes
- def auto_age:4218 - Seconds since the boxes / scanner table were last written (the older of the two). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ss_votes
- def auto_universe:4230 - Names that have option contracts AND a row in both the boxes and scanner tables (refreshed every 10 minutes).
- def auto_strikes:4255 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:opt_window_refresh
- def auto_plan:4275
- def auto_paper_only:4285 - B709: True only while the bot's orders go to the paper engine and live orders are off in the code - the 1-3-6 lots need this word on every trade. <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def auto_open:4289
- def auto_position:4309
- def auto_post_watch:4314
- def auto_post_px:4321
- def auto_watch_raw:4325
- def auto_px_raw:4328
- def auto_flow:4331 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:create_app, clone_v2_gateway.py:guard_report_lines
- def auto_fresh:4334 - B553: (age of F, age of O) in seconds from the boxes table row of this name; None for a box that has no time. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:data_age_line
- def _age:4339 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- def auto_want:4344
- def auto_px_src:4347 - B553: where the open trade's price came from: ("tick" | "rest", seconds ago) or None.
- def auto_priority:4354
- def auto_advice:4357 - B346: the SAME live opinion the order book shows (advisor.assess) - the bot acts on it too.
- def auto_tag:4369
- def auto_edit_stop:4372
- def auto_drop_levels:4375
- def auto_study:4380
- def auto_chain_rows:4393 <- clone_v2_gateway.py:chain_prev_oi, clone_v2_gateway.py:create_app
- def auto_pending:4420
- def auto_reprice:4425
- def auto_close:4428
- def auto_vix:4431
- def auto_result:4440 - Net P&L of a CLOSED paper position; None while it is still open/pending or unknown.
- def auto_night_inputs:4449 - B485: the stored daily and 1-minute bars the report and the advisor already read (cached by file time) - for the pool engine's night mode.
- def auto_closed_info:4457
- def auto_open_ids:4465
- def auto_last_price:4469 - B328: last known price for the pool board when the quote lane is quiet (market closed): the quote table row (any age), else the last 1-minute close.
- def auto_delta:4489 - B608 (shadow only): the D box - {"lean", "d5", "v5", "cum", "px"} of the name's future from the live feed, or None.
- def auto_night5:4499 - B712: the evening's list of five names, read again only when the file changes. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def auto_day_total:4503 - B710: the day's result counted as on Home: closed trades after costs + the running ones.
- class AutoRuleIn:4516
- class AutoConfigIn:4525
- def with_oneway:4540 <- clone_v2_gateway.py:auto_config_get, clone_v2_gateway.py:auto_config_set, clone_v2_gateway.py:create_app
- def auto_config_get:4546
- def auto_config_set:4551
- class AutoHoldIn:4565
- def auto_hold:4570 - B710: no new automatic trade today / take trades again. Paper bot only; the open trades and the permanent switch are not touched.
- class AutoTakeIn:4578
- def auto_take:4584
- def m9_row:4597 - The freshest full packet of one contract over the three connections. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, clone_v2_gateway.py:m9_stock
- def m9_stock:4606 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ss_spot
- def m9_chain:4613
- def m9_book:4621 - The three functions a morning version trades its own paper book with. <- clone_v2_gateway.py:create_app
- def open_:4623
- def position:4630 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def m9_index:4635
- def m9_trading_day:4658 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick
- def m9_want:4662
- def ow_chain:4679 - NIFTY's strikes of the expiries of the next 16 days, from the contract file the gateway has open anyway.
- def ow_bars:4688 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ow_regime
- def ow_regime:4691
- def ss_chain:4704 - The strikes of rule 18's four names, from the contract file the gateway has open anyway: one pass a day, only the expiries that can be bought.
- def ss_spot:4714
- def ss_votes:4718 - The bot's own nine votes of a name as they stand now, read and nothing else; None while the tables or the newest candle are old (the limits of the bot's own loo
- def tm_names:4735 - The names the main bot has today (the evening's five, or the old four on a day without a list).
- def tm_chain:4739 - The strikes of rule 19's names, from the contract file the gateway has open anyway: one pass when the day or the names change, only the expiries that can be bou
- def tm_bars:4748
- def tm_daily:4751
- def m9_loop:4758
- def snapshot_move_history:4770 - B492: the nightly per-share move history for the watchlist card (read-only; every stored day + the night ranking row). B545: was the last 10 days.
- def auto_status:4793
- def auto_loop:4797
- def auto_fast_loop:4809 - B391: the bot's management of its OPEN trades runs every 3 s (the full cycle with entry search stays at 20 s).
- def _mem_census:4852 - B579: cheap size census (counts, never a heap walk) of the gateway's long-lived dicts, every 5 min, for the report - finds what grows toward the 380 MB RSS guar
- def _n:4857 <- clone_v2_gateway.py:_bars, clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app, ticket_study.py:auto_levels
- def _bars:4863 <- clone_v2_gateway.py:_mem_census, clone_v2_gateway.py:create_app

## backend/crypto_engine.py (2544 lines) B623 (owner 19 Dec "ओके ... बिल्ड करें"): BOT KING crypto segment - Delta Exchange India, PAPER ONLY.
- def priv_dir:57 <- crypto_engine.py:Engine, crypto_engine.py:__init__
- def _append_lines:61 - B690: append-only records (never rewritten, never cut) <- crypto_engine.py:Engine, crypto_engine.py:gold_step, crypto_engine.py:rec_signals, crypto_engine.py:rec_write
- def _read:68 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def _write:76 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def _num:83 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
- def clean_preset:93 <- crypto_engine.py:clean_coin_cfg, crypto_engine.py:clean_settings
- def clean_settings:113 - The phone may change everything here; anything odd falls back to the default (never raises). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def patch_settings:143 - B704: change ONE setting and keep every other one as saved on the server (two quick saves from the phone can no longer wipe each <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings_patch
- def clean_coin_cfg:165 - B637: one coin's own hedge bot = a method (which of the 5 ladders is 'yours') + its own numbers + on/off. <- crypto_engine.py:clean_settings
- def clean_coin_fb:192 - B637: one coin's own auto (filter) bot numbers + on/off. <- crypto_engine.py:clean_settings
- def clean_cmd:200 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def push_cmd:218 - one file per press: cmd.json when it is free (as before), else a file of its own beside it; q = the order they were pressed in <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def pop_cmds:232 - every waiting press, oldest first; each file is taken off before it is carried out, so a press never runs twice <- crypto_engine.py:Engine, crypto_engine.py:apply_cmd, delta_demo.py:Demo, delta_demo.py:take_cmd
- def answer:251 - what became of a press, for the page: the last six <- crypto_engine.py:Engine, crypto_engine.py:apply_cmd, delta_demo.py:Demo, delta_demo.py:take_cmd
- def ema:257 <- chart_indicators.py:chart_indicators, crypto_engine.py:votes, main.py:app_main, main.py:scan_market
- def rsi:267 <- crypto_engine.py:votes
- def adx:280 - bars: [t,o,h,l,c]; returns (adx, +di, -di) or (None, None, None). <- crypto_engine.py:votes, filter_lab.py:Lab, filter_lab.py:step
- def wild:291 <- crypto_engine.py:adx
- def atr_pct:313 <- crypto_engine.py:votes
- def group:320 - 1m (or 1h) bars -> bigger bars of `sec` seconds; [t,o,h,l,c]. <- backup_b686_patch.py:patch, brief_report.py:_g, brief_report.py:_marks, brief_report.py:market_lines
- def oi_vote:335 - New money (open interest up by more than 0.2 %) goes the way the price went (more than 0.1 %); no new money = no vote. <- crypto_engine.py:Engine, crypto_engine.py:auto_votes, crypto_engine.py:votes
- def oi_hour:341 - B714: the point (t, oi, price) of an hour ago - the newest one that is at least 60 minutes old, None when the feed was out then (older than 75). <- crypto_engine.py:Engine, crypto_engine.py:auto_votes
- def votes:347 - Per-filter vote (+1 up, -1 down, 0 none) and the regime numbers. h1/m1 bars [t,o,h,l,c]. <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def weights:383 - B625: like the NSE weighted vote - a filter that was right more often counts more (after 20 checked samples), 0.5x .. 1.5x. <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def lean:393 <- crypto_engine.py:Engine, crypto_engine.py:run_votes, v3_side_share.py:Card, v3_side_share.py:name
- def group_votes:403 - B630: the 8 filters folded into 4 groups like the NIFTY bot's T / C / F / O; each group +1 / -1 / 0. Signal = 3 of 4 the same way. <- crypto_engine.py:Engine, crypto_engine.py:auto_votes, crypto_engine.py:run_votes
- def step_filter:414 - B630: one paper trade per coin. sides = {"L": sd, "S": sd}. sig = (signal, up, down). <- crypto_engine.py:Engine, crypto_engine.py:work
- def new_side:461 <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:apply_one, delta_demo.py:Demo
- def side_avg:467 <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:_close, crypto_engine.py:liq_price
- def side_upnl:471 <- crypto_engine.py:Engine, crypto_engine.py:pol_view, crypto_engine.py:side_net, crypto_engine.py:state
- def _slipped:477 - B627: paper fills pay half Delta's live spread - a buy fills a little higher, a sell a little lower. <- crypto_engine.py:_close, crypto_engine.py:_fill
- def _fill:485 <- crypto_engine.py:step_filter, crypto_engine.py:step_policy, crypto_engine.py:step_side
- def _close:501 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:pol_press, crypto_engine.py:step_filter
- def step_side:524 - Advance one side at price px. cfg = preset + stop + fee; ctx = {may_open, may_avg_deep, double_base, no_new_avg}. <- crypto_engine.py:Engine, crypto_engine.py:work, delta_demo.py:Demo, delta_demo.py:paper_line
- def step_policy:601 - B704: advance one side under the one hedge policy (paper). Averages sit at fixed % from the first entry; the target is a step <- crypto_engine.py:Engine, crypto_engine.py:work_policy
- def pol_press:670 - B704: the owner's press on one side: hold / end_hold / cut / resume. Returns "" or why it was refused. <- crypto_engine.py:Engine, crypto_engine.py:apply_one
- def pol_view:701 - B704: what the phone shows for one side of the new rule <- crypto_engine.py:Engine, crypto_engine.py:state
- def track_cfg:735 <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:paper_funds, crypto_engine.py:state
- def side_margin:758 - B638: isolated margin of the open position; positions from before B638 get avg x qty / leverage. <- crypto_engine.py:Engine, crypto_engine.py:liq_price, crypto_engine.py:paper_funds, crypto_engine.py:pol_view
- def liq_price:766 - B638: price where this position's own (isolated) margin + running P&L falls to maintenance - like Delta isolated margin. <- crypto_engine.py:Engine, crypto_engine.py:pol_view, crypto_engine.py:state
- def roll_h1:775 - B700: the hours carried on from the 1-minute bars since the last download, so the running hour is always the real running hour and the one <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def h4_bars:798 - B693: 4-hour bars [t, o, h, l, c] from 1-hour bars; only bars that have closed and hold all four hours <- crypto_engine.py:Engine, crypto_engine.py:write_h4
- def side_net:816 - B627: true net of one side = wallet + running P&L - money put in; every fee, funding and slippage is already inside. <- crypto_engine.py:Engine, crypto_engine.py:pol_view, crypto_engine.py:state, delta_demo.py:Demo
- def ladder_need:821 - B625: wallet one side needs so a straight move of `move` % from the first entry, with every average that fits filled, does not <- crypto_engine.py:Engine, crypto_engine.py:state
- def ladder_levels:838 - Prices where each average triggers (if price walks straight there), plus the +-25 / +-35 % marks from the first entry. <- crypto_engine.py:Engine, crypto_engine.py:state
- def ctx_for:849 - What this side may do now. ln = (lean, conf, strong). <- crypto_engine.py:Engine, crypto_engine.py:work
- def pol_defaults:892 <- crypto_engine.py:pol_clean_side
- def pol_clean_side:899 - one side's numbers; anything odd falls back to the default (never raises). The switch starts OFF. <- crypto_engine.py:clean_policy, delta_demo.py:Demo, delta_demo.py:pol
- def clean_policy:921 <- crypto_engine.py:clean_settings
- def pol_levels:926 - % against (from the first entry) where each average sits, inside the stop band <- crypto_engine.py:fund_levels, crypto_engine.py:fund_need, crypto_engine.py:fund_table, crypto_engine.py:pol_full_need
- def pol_tstep:932 <- crypto_engine.py:pol_target_pct
- def pol_target_pct:939 <- crypto_engine.py:pol_view, crypto_engine.py:step_policy, delta_demo.py:Demo, delta_demo.py:manage_pol
- def pol_at:943 <- crypto_engine.py:Engine, crypto_engine.py:fund_cover, crypto_engine.py:fund_levels, crypto_engine.py:fund_need
- def pol_against:947 <- crypto_engine.py:fund_cover, crypto_engine.py:paper_funds, crypto_engine.py:pol_view, crypto_engine.py:pol_warn_now
- def pol_target_price:951 <- crypto_engine.py:pol_view
- def pol_loss_at:955 - money lost if the whole position closes at px (positive = loss) <- crypto_engine.py:fund_need, crypto_engine.py:money_at, crypto_engine.py:pol_full_need, crypto_engine.py:pol_hold_need
- def pol_hold_need:960 - money one side needs so a 65 % move from the first entry, with no more averages, does not liquidate (loss + maintenance) <- crypto_engine.py:pol_press, crypto_engine.py:pol_view, delta_demo.py:Demo, delta_demo.py:pol_cmd
- def pol_full_need:966 - money one side needs with every average of the band filled and the stop hit: margin + loss (what resting orders and a Cross account take) <- crypto_engine.py:pol_view
- def pol_week_lohi:978 - 7-day low and high from finished hourly bars before the running hour (None while fewer than 7 days are known) <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work_policy
- def pol_warn_now:987 <- crypto_engine.py:step_policy
- def pol_next_line:995 - one plain line: what happens next on this side <- crypto_engine.py:pol_view
- def _pol_p:1008 <- crypto_engine.py:pol_next_line
- def _pol_f:1014 <- crypto_engine.py:pol_next_line
- def money_at:1031 - money the position must hold so that it still stands at px: the loss there, maintenance and the fee to close <- crypto_engine.py:fund_cover, crypto_engine.py:liq_stop, crypto_engine.py:paper_funds, delta_demo.py:Demo
- def money_ends:1036 - the price where `money` is used up but for maintenance, the closing fee and `room` (a share of the position's value); None = never <- crypto_engine.py:fund_cover, crypto_engine.py:liq_stop, crypto_engine.py:paper_funds, delta_demo.py:Demo
- def liq_stop:1043 - None while the money reaches the wanted stop; else the nearer stop, a little before liquidation <- crypto_engine.py:Engine, crypto_engine.py:paper_funds, crypto_engine.py:pol_view, crypto_engine.py:state
- def past:1051 <- crypto_engine.py:step_policy, crypto_engine.py:step_side, v3_morning_page.py:Page, v3_morning_page.py:both
- def fund_cover:1055 - how many % against the first entry the money lasts (at most the stop), averages filling on the way as long as the bot would place them: <- crypto_engine.py:paper_funds, delta_demo.py:Demo, delta_demo.py:fund
- def fund_need:1070 - money one side needs with every average of its range filled and the price at the stop (the Demo page's "चाहिए": Delta's whole contracts, fees in) <- crypto_engine.py:fund_table, crypto_engine.py:paper_funds
- def fund_row:1081 - one side for the warning. lv: 0 = the money is there, 1 = short, 2 = liquidation within 10 % of move, 3 = within 5 % <- crypto_engine.py:paper_funds, delta_demo.py:Demo, delta_demo.py:fund
- def fund_levels:1099 <- crypto_engine.py:paper_funds
- def paper_funds:1103 - the paper sides for the warning: the coin's own old ladder (only the money inside the trade counts, like Delta's isolated margin) and the new rule (its whole wa <- crypto_engine.py:Engine, crypto_engine.py:state
- def fund_table:1132 - for the page behind the warning: money per coin and side at 5 to 35 % against, on that coin's own settings of the new rule; worked out again only when a price m <- crypto_engine.py:Engine, crypto_engine.py:state
- def walk:1153 <- crypto_engine.py:Engine, crypto_engine.py:replay_gap, delta_demo_page.py:DemoPanel, delta_demo_page.py:page_text
- def gr_clean:1175 <- crypto_engine.py:clean_settings
- def gr_seed:1182 - a fresh start: the average from the finished hours before the first 15-minute candle, then nothing yet for RSI <- crypto_engine.py:Engine, crypto_engine.py:gold_step
- def gr_bar:1193 - one finished 15-minute candle [t,o,h,l,c] -> list of events ("close" / "open"); g is changed in place <- crypto_engine.py:Engine, crypto_engine.py:gold_step
- def gr_rows:1244 - the record file read once at start: closed trades and every id already written (the file is the truth, it is never rewritten) <- crypto_engine.py:Engine, crypto_engine.py:__init__
- def gr_view:1262 - what the phone's gold part shows <- crypto_engine.py:Engine, crypto_engine.py:state
- def wk_clean:1298 <- crypto_engine.py:clean_settings
- def wk_bounds:1303 - (Sat 00:00, Sun 23:55, Mon 00:00) IST of the weekend t is in, else of the next one <- crypto_engine.py:Engine, crypto_engine.py:wk_press, crypto_engine.py:wk_step, crypto_engine.py:wk_view
- def wk_ma:1312 - the 200-hour average of closes, finished hours only (as in the study); None while fewer are known <- crypto_engine.py:Engine, crypto_engine.py:wk_step, crypto_engine.py:wk_view
- def wk_money:1318 - win at the target and loss at the stop after fees ($), and how often the target must come to break even (%) <- crypto_page.py:CryptoPanel, crypto_page.py:ask_wk_open, crypto_page.py:wk_card
- def wk_parse:1324 - the phone's press: side H/L/S + "open:<tgt>:<stop>:<size>:<key>", or side L/S/A + "cut" <- crypto_engine.py:clean_cmd
- def wk_new:1342 <- crypto_engine.py:Engine, crypto_engine.py:wk_press, crypto_engine.py:wk_step
- def wk_pnl:1349 - net % and $ if it closed at px now (fees of that exit, funding paid so far) <- crypto_engine.py:Engine, crypto_engine.py:wk_close, crypto_engine.py:wk_view
- def wk_check:1356 - None, or (exit price, why) for one price: past the stop = closed at that price in full (a jump counts whole); the target = at the target <- crypto_engine.py:Engine, crypto_engine.py:wk_step
- def wk_close:1370 <- crypto_engine.py:Engine, crypto_engine.py:wk_press, crypto_engine.py:wk_step
- def wk_rows:1380 - the record file read once at start (the file is the truth, never rewritten): closed trades and every id written <- crypto_engine.py:Engine, crypto_engine.py:__init__
- def wk_sum:1398 <- crypto_engine.py:Engine, crypto_engine.py:wk_view
- def http_json:1405
- def mem_avail_mb:1412 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_loop, crypto_engine.py:Engine, crypto_engine.py:once
- def rss_mb:1423 <- crypto_engine.py:Engine, crypto_engine.py:state
- def nse_hours:1434 <- crypto_engine.py:Engine, crypto_engine.py:once
- class Engine:1438 <- crypto_engine.py:main
- def read_hold:1534 - B726: Home's one button over every rule (hold_all.py, one folder up). It stops new trades of the hedge and auto bots only; open trades and all record lines go o <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:once
- def note:1539 <- clone_signal_runner.py:fast_chain_lap, clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, crypto_engine.py:Engine
- def load_history:1543 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def poll_tickers:1565 <- crypto_engine.py:Engine, crypto_engine.py:once
- def write_h4:1604 - B700: only from hours that had ended when they were downloaded, never from a part of an hour <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def run_votes:1613 <- crypto_engine.py:Engine, crypto_engine.py:once
- def auto_votes:1646 - B714: the auto bot (paper) needs all 4 groups, and its O group waits for an hour-old open interest. That vote goes to the auto bot ALONE: <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def score_shadow:1658 - Each vote is judged 60 minutes later: right when the price moved >= 0.2 % its way. <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def shadow_add:1682 - B690: the shadow count per IST day and coin; a finished day goes whole to shadow-days.jsonl <- crypto_engine.py:Engine, crypto_engine.py:score_shadow
- def work:1695 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def pol_on:1740 <- crypto_engine.py:Engine, crypto_engine.py:work
- def work_policy:1743 - B704: the one hedge policy, per side. Opens only when the switch is ON, the coin's old-rule trade on that side is closed, <- crypto_engine.py:Engine, crypto_engine.py:work
- def gold_switch:1766 - B681 (owner 24 Dec "हाँ, दोनों कर दो"): gold moves ~1/3 of SOL; its own paper setting 5x / range 30 % / TP 1 % - applied once <- crypto_engine.py:Engine, crypto_engine.py:work
- def day_key:1788 <- crypto_engine.py:Engine, crypto_engine.py:day_pnl
- def day_pnl:1791 - B660: today's (IST) closed profit/loss of one coin's hedge bot ("mine") or auto bot ("auto"). <- crypto_engine.py:Engine, crypto_engine.py:day_hit, crypto_engine.py:log_closed, crypto_engine.py:state
- def day_hit:1797 <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work, crypto_engine.py:work_policy
- def rec_before:1804 <- crypto_engine.py:Engine, crypto_engine.py:work
- def rec_after:1807 - B690: every auto-bot-style trade gets a record: the votes and groups at entry, ADX/ATR, stop and target, best and worst price, <- crypto_engine.py:Engine, crypto_engine.py:work
- def rec_write:1826 <- crypto_engine.py:Engine, crypto_engine.py:log_closed
- def rec_signals:1839 - B690: a row each time a coin's 3-of-4 signal changes (votes, groups, ADX, ATR, price), and the price 1 h and 4 h later <- crypto_engine.py:Engine, crypto_engine.py:run_votes
- def log_closed:1870 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:work
- def funding:1887 - Funding at 05:30 / 13:30 / 21:30 IST (8-hourly): longs pay a positive rate, shorts receive it. <- crypto_engine.py:Engine, crypto_engine.py:once, delta_rules.py:Rules, delta_rules.py:paper_step
- def replay_gap:1903 - After a RAM pause: walk the missed 1-minute candles through the ladders (marked gap). <- crypto_engine.py:Engine, crypto_engine.py:once
- def apply_cmd:1926 <- crypto_engine.py:Engine, crypto_engine.py:once
- def apply_one:1938 <- crypto_engine.py:Engine, crypto_engine.py:apply_cmd
- def state:1990 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def save:2155 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def wk_px:2168 <- crypto_engine.py:Engine, crypto_engine.py:wk_press, crypto_engine.py:wk_step, crypto_engine.py:wk_view
- def wk_save:2172 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:wk_step, crypto_engine.py:wk_write
- def wk_write:2175 - record first (append only), then the state; a row already in the file is never written twice (a restart between the two) <- crypto_engine.py:Engine, crypto_engine.py:wk_press, crypto_engine.py:wk_step
- def wk_press:2186 <- crypto_engine.py:Engine, crypto_engine.py:apply_one
- def wk_step:2224 - every pass, no request of its own: funding, stop / target / Sunday 23:55 on fresh prices, and the Sat 09:00 rule line <- crypto_engine.py:Engine, crypto_engine.py:once
- def wk_view:2262 - what the phone's weekend part shows <- crypto_engine.py:Engine, crypto_engine.py:state
- def gold_step:2283 - B707: once per finished 15-minute candle one small request (normally 1 candle, 400 at the very first start; after an outage the <- crypto_engine.py:Engine, crypto_engine.py:once
- def once:2320 <- crypto_engine.py:main
- def recent_group:2401 - B684: one method's list; gold and silver apart, because they have their own page (B681). <- crypto_engine.py:keep_recent, crypto_engine.py:seed_recent
- def keep_recent:2406 - B684 (owner's page of 24 Dec: the auto bot had 104 closed trades and an empty list): the newest `total` rows of all methods together plus <- crypto_engine.py:Engine, crypto_engine.py:__init__, crypto_engine.py:log_closed, crypto_engine.py:state
- def seed_recent:2418 - B684: once at start - a method with fewer than `per` rows in the short list gets its older ones from the end of the ledger (read only, line by line). <- crypto_engine.py:Engine, crypto_engine.py:__init__
- def trim_state:2445 - B636 (owner 20 Dec): keep one track's per-coin ladders (the one on the phone's screen); every track's totals, report lines and settings stay. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_state
- def report_lines:2470 - Coded lines for the one-button full report (CR / CX / CT / CF / CE). <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- def _r6:2518 <- crypto_engine.py:report_lines
- def main:2522 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account
- def watchdog:2526

## backend/data_digest.py (239 lines) B553 (owner 13 Dec): data freshness line for the server report + a compact coded digest ("BK1 ...").
- def _json:30 <- data_digest.py:ages, data_digest.py:feed_line, data_digest.py:read, data_digest.py:write
- def _pct:37 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:_verdict, data_digest.py:ages
- def ages:45 - Median / p90 ages (s) of F, O and candles over the boxes table, plus quote age, WS state, live count, sweep. <- data_digest.py:age_line, data_digest.py:line
- def _fmt:78 <- data_digest.py:age_line, data_digest.py:feed_line, data_digest.py:line, data_digest.py:mp
- def feed_stats:82 - B572: drops today, options connection, 09:10/09:14 check, live O use + match with the chain, volume surges. <- data_digest.py:ages, data_digest.py:feed_line
- def _pre_code:97 <- data_digest.py:feed_line, data_digest.py:line
- def one:98 <- data_digest.py:_pre_code, morning_pick.py:five_lines, morning_pick.py:report_lines, morning_pick.py:strict_lines
- def feed_line:105 - B572: one Hindi line for the server report (feed drops, options connection, 09:10 check, live O). <- server_report.py:build
- def age_line:128 - One Hindi line for the server report. <- server_report.py:build
- def part:132 <- data_digest.py:age_line, delta_rules_page.py:rows, liq_card.py:Card, liq_card.py:bar
- def _mem:142 <- data_digest.py:line
- def line:161 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:capital_box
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

## backend/delta_demo.py (1792 lines) B677 (owner 24 Dec "10x, 15%"): the SOL hedge on Delta Exchange India's TESTNET (the Demo account, play money). NOT real money.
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
- class DeltaError:189 <- delta_demo.py:Client, delta_demo.py:__init__, delta_demo.py:request, delta_rules.py:Rules
- def _num:193 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
- def _pick:201 <- delta_demo.py:clean_settings, delta_demo.py:clean_side, main.py:_col, main.py:app_main
- def clean_side:209 <- delta_demo.py:clean_settings
- def clean_settings:217 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def clean_cmd:233 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def range_choices:240 - B682 (owner 24 Dec 15:09-15:10): a wider range on a running side, four ways, each with the money it needs. <- delta_demo.py:Demo, delta_demo.py:choices_for
- def finish:252 <- clone_replay.py:main, delta_demo.py:range_choices, main.py:app_main, main.py:check_clone_v2_connection
- def ladder:265 - the remaining averages n+1..n+count, spread evenly from the last level to the new stop (never past the price) <- delta_demo.py:range_choices, report_screens.py:coin
- def ladder_cap:324 - money one side locks when every average is filled (start + all averages), $ <- crypto_page.py:CryptoPanel, crypto_page.py:capital, crypto_page.py:coin_bot_box, crypto_page.py:side_line
- def step_pct:330 <- delta_demo.py:Demo, delta_demo.py:ladder_loss, delta_demo.py:level_price, delta_demo.py:paper_line
- def level_price:334 - price of average i (1..max) - each one step below (LONG) / above (SHORT) the one before, from the first entry <- delta_demo.py:Demo, delta_demo.py:avg_count, delta_demo.py:fund, delta_demo.py:manage
- def stop_price:340 <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:state, delta_rules.py:PaperHedge
- def plan_check:344 - the owner's numbers before a change: money for all averages, loss at the stop, liquidation distance, safe or not. <- delta_demo.py:Demo, delta_demo.py:state
- def ladder_loss:368 - B681: loss at the stop with the first entry and n averages filled (all when n is None), fees in - liquidation ignored, <- delta_demo.py:Demo, delta_demo.py:fund, delta_demo.py:manage, delta_demo.py:may_open
- def plan_check_lev:386 <- delta_demo.py:plan_check
- def contracts:400 <- delta_demo.py:Demo, delta_demo.py:avg_count, delta_demo.py:fund, delta_demo.py:manage
- def _round_tick:406 <- delta_demo.py:Demo, delta_demo.py:guard_orders, delta_demo.py:liq_guard, delta_demo.py:manage
- class Client:412 <- delta_demo.py:clients_from_env, delta_rules.py:Rules, delta_rules.py:__init__
- def ok:424 <- auto_bot.py:AutoBot, auto_bot.py:_fresh_bid, clone_v2_gateway.py:create_app, clone_v2_gateway.py:demo_keys
- def request:427 <- audit-dhan-51-candles.py:main, botking-clone-web-renew.py:verify, check-dhan-live.py:main, delta_demo.py:Client
- def product:460 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:tick, delta_rules.py:Rules
- def ticker:463 <- delta_demo.py:Demo, delta_demo.py:tick, delta_rules.py:Rules, delta_rules.py:demo
- def change_margin:466 - B681: add (or remove, negative) margin on the open isolated position - moves its liquidation price away. <- delta_demo.py:Demo, delta_demo.py:guard_orders
- def position:471 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def orders:478 <- clone_v2_gateway.py:_work, clone_v2_gateway.py:auto_day_total, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_book
- def balance:482 <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:tick, delta_rules.py:Rules
- def fills:495 - B697: this coin's own fills since a time (seconds) - a trade's profit from them never moves when money is put in or taken out <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:trade_fills, delta_rules.py:Rules
- def margin_mode:500 - B696: the account's margin mode (isolated / cross / portfolio) if Delta's trading preferences tell it; None when they don't <- delta_demo.py:Demo, delta_demo.py:read_mode, delta_rules.py:Rules, delta_rules.py:demo
- def set_margin_mode:511 - B705: change this Demo account's margin mode (Delta: PUT /v2/users/margin_mode) <- delta_rules.py:Rules, delta_rules.py:fix_mode
- def set_leverage:515 <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:open
- def place:518 <- delta_demo.py:Demo, delta_demo.py:send, delta_rules.py:Rules, delta_rules.py:adopt
- def cancel:530 <- auto_bot.py:AutoBot, auto_bot.py:_wait_flow, auto_bot.py:_wait_orders, delta_demo.py:Demo
- def cancel_all:533 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def _read:537 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:crypto_state
- def _write:545 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:crypto_settings_patch, clone_v2_gateway.py:demo_settings
- def _append:552 - B677: every closed trade is also added to an append-only day book (never trimmed, never overwritten) for the nightly backup <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:manage, delta_demo.py:paper_line
- def new_side_state:561 <- delta_demo.py:Demo, delta_demo.py:__init__
- class Demo:567 <- delta_demo.py:main, delta_rules.py:Rules, delta_rules.py:__init__
- def __init__:568 - B693: coin / staged / records let the rules service run its own ETH hedge with this same, tested order code; the SOL service <- clone_v2_gateway.py:QuotePriceBatch, clone_v2_gateway.py:__init__, crypto_one.py:DemoPart, crypto_one.py:OnePanel
- def note:615 <- clone_signal_runner.py:fast_chain_lap, clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, crypto_engine.py:Engine
- def cf:619 <- delta_demo.py:Demo, delta_demo.py:choices_for, delta_demo.py:cmp_step, delta_demo.py:fund
- def pol:622 - B704: the one hedge policy's numbers for this coin and side - the same ones the paper hedge page edits (one place to change <- delta_demo.py:Demo, delta_demo.py:fund, delta_demo.py:manage, delta_demo.py:manage_pol
- def pol_plan:630 - money for the whole band and the loss at the stop, from a first entry, in Delta's whole contracts (B704: SOL's contract is one <- delta_demo.py:Demo, delta_demo.py:fund, delta_demo.py:may_open, delta_demo.py:need_total
- def side_money:650 - what this side may lose before Delta liquidates it: the whole account behind it (its own sub-account; a coin's share of a shared one). When margin could <- delta_demo.py:Demo, delta_demo.py:fund, delta_demo.py:liq_guard
- def liq_guard:665 - The stop to stand on Delta: the rule's own while the money reaches it, else a nearer one a little before liquidation. It moves only when two reads in a <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:manage_pol
- def fund:691 - this side's row for the warning on Home (crypto_engine.fund_row) <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:pnl_detail, crypto_page.py:CryptoPanel
- def pol_count:721 - how many averages the position holds under the new rule (first order + each level's placed contracts, in order) <- delta_demo.py:Demo, delta_demo.py:manage_pol
- def day_reset:736 <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:manage, delta_demo.py:tick
- def day_hit:741 <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work, crypto_engine.py:work_policy
- def total_hit:744 <- delta_demo.py:Demo, delta_demo.py:may_open, delta_demo.py:safety
- def need_total:747 <- delta_demo.py:Demo, delta_demo.py:may_open, delta_demo.py:state
- def real_row:750 - the real SOL row (price, funding, spread) from the paper engine's state file (shared feed) - for the record-only lines <- delta_demo.py:Demo, delta_demo.py:cmp_step, delta_demo.py:manage_pol, delta_demo.py:pol
- def real_px:768
- def take_cmd:773 <- delta_demo.py:Demo, delta_demo.py:tick, delta_rules.py:Rules, delta_rules.py:tick
- def do_cmd:783 <- delta_demo.py:Demo, delta_demo.py:take_cmd, delta_rules.py:Rules, delta_rules.py:take_cmd
- def pol_cmd:811 - B704: the owner's press on the new rule. "" = done, else why not (the page shows it). <- delta_demo.py:Demo, delta_demo.py:do_cmd
- def take_plan:849 - B682: the owner picked one way to widen a running side. D reduces FIRST (if that fails nothing else changes, the old stop <- delta_demo.py:Demo, delta_demo.py:do_cmd
- def choices_for:896 - B682: for an open side, every wider range with its four ways and their money (shown on the page) <- delta_demo.py:Demo, delta_demo.py:state, delta_demo.py:take_plan
- def close_side:910 - a manual close answers with the reason when it did not go through ("" = done) <- delta_demo.py:Demo, delta_demo.py:do_cmd, delta_demo.py:guard_orders, delta_demo.py:manage
- def warning:934 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_diagnostic, delta_demo.py:Demo, delta_demo.py:manage
- def coid:951 - B685 (24 Dec: Delta refused the second average with duplicate_client_order_id - every order had the same id per kind): <- delta_demo.py:Demo, delta_demo.py:send
- def send:958 - place one order with its own id; a reply 'duplicate id' means Delta may already have this very order (a retry): if an <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def drop:973 - B689: cancel one order; Delta saying it no longer has it (filled, or removed by Delta itself when a newer reduce-only <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin, delta_demo.py:Demo
- def same_key:985 <- delta_demo.py:Demo, delta_demo.py:tick
- def manage:990 <- delta_demo.py:Demo, delta_demo.py:tick
- def manage_pol:1168 - B704: a side whose trade opened under the one hedge policy. Averages rest at fixed % from the first entry (equal size), the <- delta_demo.py:Demo, delta_demo.py:manage
- def guard_orders:1251 - the stop (whole position, before liquidation), the margin behind it and the take-profit - for both rules. False = stop here. <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:manage_pol
- def tp_check:1320 - B689: after a TP change read Delta's orders again: exactly one TP for the whole position - none left: place it once more <- delta_demo.py:Demo, delta_demo.py:guard_orders
- def stage_cf:1342 - B693: the running ladder with its added pairs: 2 more averages and the stop 2 steps further out per pair, same step <- delta_demo.py:Demo, delta_demo.py:fund, delta_demo.py:manage, delta_demo.py:stage_up
- def stage_up:1350 - B693: the last average has filled - add the next pair, unless the day's loss limit is reached (then no pair, the stop stays <- delta_demo.py:Demo, delta_demo.py:manage
- def avg_count:1371 - how many averages the position size holds: the first order's contracts + each level's contracts, in order <- delta_demo.py:Demo, delta_demo.py:manage
- def trade_fills:1388 - B697: this trade's own fills since it opened; None when they cannot be read <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:read_fees
- def read_fees:1397 - B697: commission paid so far on the open trade, read from its fills at most once a minute <- delta_demo.py:Demo, delta_demo.py:tick
- def fix_old:1409 - B697, once per side: a trade booked from the wallet after money was moved in (from FIX_FROM) gets a correction record beside <- delta_demo.py:Demo, delta_demo.py:manage
- def shared_short:1451 - B696: in a cross or portfolio account a loss is paid from the whole account (no liquidation price of its own), so the account <- delta_demo.py:Demo, delta_demo.py:manage, delta_demo.py:may_open, delta_demo.py:stage_up
- def read_mode:1470 - B696: the account's margin mode, read at most every 10 minutes; a failed read leaves it as it was <- delta_demo.py:Demo, delta_demo.py:tick
- def may_open:1480 <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:demo_btc
- def paper_line:1520 - advance one record-only paper line on the real price: fees, half the live spread, and 8-hourly funding all counted <- delta_demo.py:Demo, delta_demo.py:cmp_step
- def cmp_step:1551 <- delta_demo.py:Demo, delta_demo.py:tick
- def tick:1567 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn, clone_signal_runner.py:main, delta_demo.py:main
- def state:1638 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def key_state:1718 - B685: none = no key saved; ok = Delta answered this key in the last 2 minutes; refused = Delta says no; wait = saved, no answer yet <- delta_demo.py:Demo, delta_demo.py:state
- def safety:1727 - B681: one line at the top - empty list = safe; else what is wrong, most urgent first <- delta_demo.py:Demo, delta_demo.py:state
- def p5_state:1750 <- delta_demo.py:Demo, delta_demo.py:state
- def save:1761 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def clients_from_env:1770 <- delta_demo.py:main
- def main:1779 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## backend/delta_rules.py (922 lines) B693 (owner 25 Dec "हाँ, बनाओ"): one rule per coin on the Delta TESTNET (the Demo account, play money), side by side. NOT real money.
uses: delta_demo
- def clean_settings:55 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_settings, clone_v2_gateway.py:demo_settings, clone_v2_gateway.py:demo_state
- def clean_cmd:64 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:crypto_cmd, clone_v2_gateway.py:demo_cmd, clone_v2_gateway.py:rules_cmd
- def trend_bar:72 - one completed 4-hour bar (the last of `bars`, oldest first, each [t, o, h, l, c]). Same steps as the study's rule3: first the <- delta_rules.py:PaperTrend, delta_rules.py:Rules, delta_rules.py:bars, delta_rules.py:demo_btc
- def h4_from_rows:104 - completed 4-hour bars from Delta candle rows (any order, dicts with time/open/high/low/close); the running bar is left out <- delta_rules.py:Rules, delta_rules.py:demo_btc
- def f3_signal:118 <- delta_rules.py:Rules, delta_rules.py:demo_gold
- def f3_dist:124 <- delta_rules.py:Rules, delta_rules.py:demo_gold
- def px_fresh:129 - B695: a price is fresh when its own age (crypto_engine writes 0 for a price seen this second) plus the age of the crypto <- delta_rules.py:Rules, delta_rules.py:demo_gold, delta_rules.py:paper_step
- class PaperHedge:143 - one coin, both sides always on, the Demo's own ladder maths (dd.level_price / stop_price): 10x, 10 %, TP 1.6 %, $10 first, <- delta_rules.py:Rules, delta_rules.py:paper_step, delta_rules.py:table
- def cf:154 <- delta_demo.py:Demo, delta_demo.py:choices_for, delta_demo.py:cmp_step, delta_demo.py:fund
- def net:163 <- delta_rules.py:Rules, delta_rules.py:table
- def step:172 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def funding:217 <- crypto_engine.py:Engine, crypto_engine.py:once, delta_rules.py:Rules, delta_rules.py:paper_step
- class PaperTrend:226 - the 4-hour rule on real 4-hour bars (paper engine's h4.json), $500 stake, fills at the next price seen, taker fees, funding <- delta_rules.py:Rules, delta_rules.py:paper_step, delta_rules.py:table
- def net:238 <- delta_rules.py:Rules, delta_rules.py:table
- def bars:241 <- delta_rules.py:Rules, delta_rules.py:paper_step
- def fill:248 <- delta_rules.py:Rules, delta_rules.py:paper_step, momentum_paper.py:day_job, one_way_day.py:OneWayBot
- def funding:268 <- crypto_engine.py:Engine, crypto_engine.py:once, delta_rules.py:Rules, delta_rules.py:paper_step
- class Client:276 <- delta_demo.py:clients_from_env, delta_rules.py:Rules, delta_rules.py:__init__
- def fills:277 <- delta_demo.py:Demo, delta_demo.py:fix_old, delta_demo.py:trade_fills, delta_rules.py:Rules
- def candles4h:281 <- delta_rules.py:Rules, delta_rules.py:demo_btc
- def fills_net:287 - profit of a finished trade from Delta's own fills of that coin: sells - buys - commission (funding is not in fills) <- delta_rules.py:Rules, delta_rules.py:book
- def refused:301 - Delta said no to this order; its being down (5xx) or busy (429) is not a no <- delta_rules.py:Rules, delta_rules.py:close, delta_rules.py:set_stop
- class Rules:306 <- delta_rules.py:main, main.py:app_main, main.py:rules_ui
- def note:336 <- clone_signal_runner.py:fast_chain_lap, clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, crypto_engine.py:Engine
- def day:340 <- delta_rules.py:Rules, delta_rules.py:book, delta_rules.py:day_hit, delta_rules.py:tick
- def day_hit:347 <- crypto_engine.py:Engine, crypto_engine.py:state, crypto_engine.py:work, crypto_engine.py:work_policy
- def rows:350 <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def h4:355 <- delta_rules.py:Rules, delta_rules.py:paper_step
- def take_cmd:366 <- delta_demo.py:Demo, delta_demo.py:tick, delta_rules.py:Rules, delta_rules.py:tick
- def do_cmd:376 <- delta_demo.py:Demo, delta_demo.py:take_cmd, delta_rules.py:Rules, delta_rules.py:take_cmd
- def pos:399
- def book:403 - the position is flat on Delta: count the trade from Delta's own fills of this coin since it opened <- delta_rules.py:Rules, delta_rules.py:close, delta_rules.py:settle
- def close:434 - B700: close FIRST (reduce only, so neither this order nor a stop that fires meanwhile can open the opposite side), read the position <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def target_off:465 - takes only the target (the reduce-only limit order) off Delta, never the stop; True when one was there. The page then says it is off <- delta_rules.py:Rules, delta_rules.py:close
- def guard:476 - B700: every loop, for an open trade: which stop does Delta really hold? The page shows that one; a missing stop goes back on at once <- delta_rules.py:Rules, delta_rules.py:settle
- def settle:509 - B700: what comes before any new decision in a loop. True = the loop goes on, False = nothing else this time <- delta_rules.py:Rules, delta_rules.py:demo_btc, delta_rules.py:demo_gold
- def fix_mode:535 - B705 (owner 26 Dec "Auto karo"): Demo account C to isolated margin, at most once an hour; both results are written down <- delta_rules.py:Rules, delta_rules.py:open
- def open:550 - market in, then the stop at once (and the target for gold); a stop Delta refuses twice closes the position again <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def adopt:589 - a filled opening order becomes the open trade: the stop at once, then the target for gold <- delta_rules.py:Rules, delta_rules.py:open, delta_rules.py:settle
- def set_stop:608 - the new stop goes on first; only then the old one comes off - never a moment without a stop <- delta_rules.py:Rules, delta_rules.py:adopt, delta_rules.py:demo_btc, delta_rules.py:guard
- def f3cfg:635 <- delta_rules.py:Rules, delta_rules.py:demo_gold, delta_rules.py:open
- def may_open:642 <- delta_demo.py:Demo, delta_demo.py:manage, delta_rules.py:Rules, delta_rules.py:demo_btc
- def demo_btc:658
- def demo_gold:706
- def demo:742 <- delta_rules.py:Rules, delta_rules.py:tick, page_copy.py:crypto, page_copy.py:one
- def paper_step:770 <- delta_rules.py:Rules, delta_rules.py:tick
- def table:812 <- delta_rules.py:Rules, delta_rules.py:state, delta_rules_page.py:rows, liq_card.py:Card
- def tick:831 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:chain_turn, clone_signal_runner.py:main, delta_demo.py:main
- def state:857 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def key_state_c:884 - B696: key C as the A/B keys show it: none, refused, ok (a signed call worked in the last 2 minutes) or wait <- delta_rules.py:Rules, delta_rules.py:state
- def save:893 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def keys_from_env:899 <- delta_rules.py:main
- def main:909 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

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
- def count:105 - Add one call (or one 429) to today's count; never raises. why = (Dhan error code, gap bucket, candle-burst bucket) for a 429 (B648). <- auto_bot.py:compact_lines, auto_bot.py:delta_lines, backup_b676_patch.py:patch, backup_b677_patch.py:patch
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
- def main:25 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## backend/dhan_renewal_policy.py (42 lines) Safe, offline Dhan renewal eligibility checks.
- def renewal_decision:13 - Return a conservative renewal plan without attempting authentication. <- dhan_renewal_health.py:renewal_health_report, dhan_renewal_inspect.py:inspect, dhan_renewal_scheduler.py:scheduled_decision, dhan_web_token_renew.py:_renew_unlocked

## backend/dhan_renewal_scheduler.py (94 lines) Fail-closed expiry scheduler for Dhan Web token rotation.
uses: re
- def scheduled_decision:20 <- dhan_renewal_scheduler.py:main
- def main:30 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account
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
- def main:312 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## backend/dhan_web_token_renew.py (173 lines) Renew an active Dhan Web token, then atomically replace the provisioned token.
- class RejectRenewalRedirect:21 <- dhan_web_token_renew.py:direct_renewal_open
- def redirect_request:22 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def direct_renewal_open:25
- def request_json:34 <- dhan_web_token_renew.py:_renew_unlocked
- def _renew_unlocked:43 <- dhan_web_token_renew.py:renew_web_token
- def renew_web_token:133 - Serialize all cooperating renewal processes before touching Dhan. <- dhan_renewal_scheduler.py:main, dhan_web_token_renew.py:main
- def main:152 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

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
- def fresh:348 - Last price of one instrument if it arrived within max_age seconds, else None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_px, clone_v2_gateway.py:ws_px_live, main.py:app_main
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
- def _run:465 <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:_after, morning_pick.py:_run
- def snapshot:554 - Small JSON for the runner / report: status + every fresh row. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:snapshot_filter18, clone_v2_gateway.py:snapshot_oi_lock, server_report.py:build

## backend/filter18.py (193 lines) B299 '18 फ़िल्टर' lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five/scanner code).
uses: oi_lock
- def _num:30 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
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

## backend/hold_all.py (65 lines) B726 (owner 30 Dec: in the picture of Home, "सब नए सौदे रोकें"): ONE press stops every NEW paper trade (rules 1, 2, 3, 5, 6, 7, 8, 10 to 13), a second press let
- class HoldAll:13 <- clone_v2_gateway.py:create_app
- def _load:18 - Looks at the file at most once a second and reads it only when it changed. A file that cannot be read leaves the last known word. <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def on:39 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:board, auto_bot.py:side_shut
- def view:43 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip, clone_v2_gateway.py:morning_status, clone_v2_gateway.py:paper_cards
- def set:47 <- active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before, auto_bot.py:_eod_when_off

## backend/journal_stats.py (85 lines) B484: time-of-day / hold-time / premium / early-move / verdict statistics from the auto-bot journal (read-only; uses the journal the report already loaded).
- def _trades:9 <- journal_stats.py:lines
- def _row:29 <- journal_stats.py:lines, rules_book.py:_safe, rules_book.py:crypto_rows, rules_book.py:demo_rows
- def lines:33 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_screen_lines

## backend/market_flow.py (993 lines) B401: "पैसा कहाँ लगा" recorder (shadow only, read-only; never trades).
uses: re
- def _num:21 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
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
- def add:592 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
- def flush:607 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def read_live:625 - name -> live state, only for names whose last sample is younger than max_age seconds. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:order_lane_loop, clone_signal_runner.py:stock_refresh
- class TickBars:639 - Per name: the bar of the running minute from tick prices and the day's running volume; closed minutes kept (last 20). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:tick_bars_feed
- def add:651 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
- def _close:677 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:pol_press, crypto_engine.py:step_filter
- def roll:691 - Close the bars of names that had no tick since their minute ended. <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:gap, market_flow.py:TickBars, market_flow.py:flush
- def flush:699 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def read_tick_bars:713 - name -> closed tick bars, only when the file itself is fresh (the feed is running). <- clone_signal_runner.py:box_fetch_loop
- def merge_tick_bars:724 - API bars up to the first tick bar, then the tick bars. None when the tick bars do not reach the last closed minute <- clone_signal_runner.py:tick_candles_use
- def atm_window_pairs:752 - 2*half+1 (default 7) listed strikes centred on the one nearest `spot`: (atm, [(strike, (seg, sid) CE, (seg, sid) PE), ...]) or None. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, clone_v2_gateway.py:opt_window_refresh, clone_v2_gateway.py:slow_window_refresh
- def live_oi_entry:780 - window = (atm, pairs) from atm_window_pairs; row(seg, sid) -> feed row. Every leg needs OI, previous-day OI and a premium, <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def live_o_metrics:810 - The chain-shaped metrics window_oi_change reads. <- clone_signal_runner.py:box_publish
- def live_o_on:815 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_loop
- def write_live_oi:819 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def read_json:826 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:morning_ready_loop, clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def live_oi_rows:834 <- clone_signal_runner.py:box_publish, market_flow.py:read_live_oi
- def read_live_oi:841 - name -> entry (with its "exp"), only for entries younger than max_age seconds. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_loop
- def prev_oi_read:846 - B662: name -> entry, only the ones saved FOR this day (the closing OI of the trading day before it). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_write
- def prev_oi_of:855 - B662: a prev_oi(strike, side) reader for live_oi_entry; it answers None for another expiry or a strike that was not saved. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_oi_write
- def get:859 <- active_symbol_budget.py:plan_due_history_symbols, analysis_quality.py:agreement_detail, analysis_quality.py:candle_provenance_diagnostic, analysis_reports.py:AnalysisAudit
- def closing_oi:866 - B662: {strike: [CE OI, PE OI]} of a chain fetched while the market is closed. The chain's own "oi" is the closing OI; when Dhan has already <- clone_signal_runner.py:slow_pass_turn
- def prev_oi_check:884 - B662: how the OI we saved in the evening compares with Dhan's own previous_oi of the next day: (legs compared, legs within 1%, largest gap %). <- clone_signal_runner.py:prev_oi_verify
- class SurgeRec:904 - ATM option volume per minute per name; a minute whose volume is >= SURGE_MULT x the average of the earlier minutes <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:live_oi_write
- def add:915 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
- class LiveOCompare:954 - Runner side: each new chain O lean is compared with the live O lean of the same name at that moment (same side?). <- clone_signal_runner.py:box_publish
- def add:960 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
- def tick_bar_compare:973 - B603 item 12 (shadow check of the B564 tick candles): closed tick bars vs REST candles of the same minute (rows [epoch, o, h, l, c, ...]). <- server_report.py:_kc_line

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
- def fill:159 - Carry out the waiting list at today's close: sell what left the list, then buy whole shares, then use what is left for one more share where <- delta_rules.py:Rules, delta_rules.py:paper_step, momentum_paper.py:day_job, one_way_day.py:OneWayBot
- def buy:180 <- momentum_paper.py:fill
- def mark:207 - New closes into the holdings and one point on the value line. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, crypto_page.py:CryptoPanel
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
- def ask:401 - One share's history into the scan; False when it did not come. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint

## backend/morning_pick.py (1200 lines) B667 (owner 23 Dec 2026 "पहले दो बनाओ"): the 09:31 morning version (PAPER ONLY) and the hedge RECORD.
- def _env:24
- def ist:67 <- auto_bot.py:AutoBot, auto_bot.py:board, clone_signal_runner.py:durability, morning_pick.py:EveningJob
- def day_of:71 <- brief_report.py:rule_line, clone_v2_gateway.py:auto_night_inputs, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ow_chain
- def minute_of:75 <- morning_pick.py:EveningJob, morning_pick.py:MorningBot, morning_pick.py:daily_with_today, morning_pick.py:days_for
- def at_minute:80 <- morning_pick.py:MorningBot, morning_pick.py:_measure, morning_pick.py:_run, morning_pick.py:daily_with_today
- def num:85 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def read_json:89 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:morning_ready_loop, clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def write_json:98 <- morning_pick.py:EveningJob, morning_pick.py:MorningBot, morning_pick.py:freeze_ready, morning_pick.py:note_spread
- def first16:106 - (volume, open, close, bars) of 09:15-09:30 of `day` from 1-minute bars [t,o,h,l,c,v]; None when fewer than 12 of the 16 bars are there. <- morning_pick.py:EveningJob, morning_pick.py:build_ready, morning_pick.py:volumes
- def vol_add:119 - One day's first-16-minute volume into the book {name: {day: volume}}; the newest 40 days stay. <- morning_pick.py:EveningJob, morning_pick.py:volumes
- def vol_base:130 - (average of the last 20 days before `before`, how many days) - (None, n) with fewer than 10 days. <- morning_pick.py:build_ready
- def daily_with_today:137 - The daily bars with `day` added from its own 1-minute bars when Dhan's daily answer does not have it yet (seen every evening 9-22 Dec: the <- clone_v2_gateway.py:auto_night_inputs, clone_v2_gateway.py:create_app, morning_pick.py:build_ready, morning_pick.py:score_day
- def last_session:149 - The session whose prices are the newest ones at `now`: today from 09:15 of a trading day, else the trading day before. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_index
- def closed_change:159 - B714: the change % of session `day` once it is over, from the daily closes. Dhan's quote gives no change for an index after the close, and Home said 0.0% on a <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_index
- def move15:171 <- morning_pick.py:build_ready
- def pick_expiry:181 - The nearest expiry with more than ROLL_DAYS calendar days left; the last listed one if none has (then the caller sees the few days left). <- morning_pick.py:MorningBot, morning_pick.py:_legs, morning_pick.py:build_ready
- def contracts_of:191 - {"BSE|2026-12-29|2500|CE": [seg, sid, lot]} -> {name: {expiry: {strike: lot}}} in one pass. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_chain, clone_v2_gateway.py:ow_chain, clone_v2_gateway.py:ss_chain
- def workdays:204 - Mondays to Fridays after `a`, up to and including `b` (iso dates). <- morning_pick.py:lot_cost
- def lot_cost:210 - (rupees of one ATM lot, estimated?) from the evening chain. The chain is of the nearest expiry; for another one the premium grows with the <- morning_pick.py:build_ready
- def build_ready:242 - The evening list for `for_day` from data up to `data_day` only. Every name gets a row; ok = False carries the reasons. <- morning_pick.py:EveningJob, morning_pick.py:turn
- def freeze_ready:285 - Writes the list once. A list for a day that has already opened is never written or changed; an incomplete one may be made again before 08:58. <- morning_pick.py:EveningJob, morning_pick.py:turn
- def score_day:310 - Report card of the list made BEFORE `day`: how far its five moved that day against the other ready names. Reads only the frozen file of that <- morning_pick.py:EveningJob, morning_pick.py:turn
- class EveningJob:338 - The runner's evening work, one look a minute. deps: bars() | daily() | chains() | contracts() | fetch(name, lo, hi) | history (HistoryBank or None) <- clone_signal_runner.py:morning_ready_loop
- def days_for:347 - (data day, day of the list) or None while the list is not due: 19:10 of a trading day to 08:58 of the next one, all day on holidays. <- clone_signal_runner.py:morning_ready_loop, morning_pick.py:EveningJob, morning_pick.py:turn
- def volumes:364 - The book of first-16-minute volumes: today from the live bars, older days from the saved day files, a name that still has fewer than 20 days <- morning_pick.py:EveningJob, morning_pick.py:turn
- def turn:411 <- clone_signal_runner.py:morning_ready_loop
- def quote_ok:440 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, morning_pick.py:MorningBot
- def spread_pct:444 <- morning_pick.py:MorningBot, morning_pick.py:_try
- def sell_px:448 - What a sale gets now: the bid; the last price when there is no believable bid. <- morning_pick.py:MorningBot, morning_pick.py:_marks, one_way_day.py:OneWayBot, one_way_day.py:_old
- def buy_px:458 <- morning_pick.py:MorningBot, morning_pick.py:_marks
- def choose:467 - [(name, side, None or why it is only recorded)] - the biggest move first, at most MAX_PICKS trades, at most SIDE_MAX on one side. <- main.py:app_main, main.py:build, main.py:oi_lock_card, momentum_paper.py:day_job
- def equal_money:492 - The net result of a trade had EQUAL_RS gone into it instead of one lot (a part of a lot counts: this is only a record). <- morning_pick.py:StrictBot, morning_pick.py:_run, morning_pick.py:_show, morning_pick.py:strict_lines
- class MorningBot:499 - deps (functions): stock(name) -> {"ltp","vol","open","t"} | chain(name) -> {expiry: [strikes]} | contract(name, exp, strike, side) -> {"seg","sid","lot"} <- clone_v2_gateway.py:create_app
- def path:526 <- momentum_paper.py:load, momentum_paper.py:save, morning_pick.py:MorningBot, morning_pick.py:_finish
- def _keep:529 - B676: append-only lines (one JSON a line) - what is written here is never cut or rewritten. <- morning_pick.py:MorningBot, morning_pick.py:_run, morning_pick.py:note_spread, one_way_day.py:OneWayBot
- def save:540 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def load_ready:545 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:load_ready, morning_pick.py:set_skip
- def set_skip:558 - The owner takes one name off the list of the coming morning (or puts it back). No effect once that morning's picks are made. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip
- def note_spread:573 - The usual gap between bid and ask of a name's ATM options during the day (from the live windows the gateway has anyway). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, clone_v2_gateway.py:live_oi_write, clone_v2_gateway.py:slow_oi_write
- def step:591 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def _names:609 <- morning_pick.py:MorningBot, morning_pick.py:_before, today_move.py:TodayMoveBot, today_move.py:_minute
- def _before:612 <- auto_bot.py:AutoBot, auto_bot.py:_era_tick, morning_pick.py:MorningBot, morning_pick.py:StrictBot
- def _vols:657 <- morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:_before
- def _measure:665 - name -> {"x": volume against its own average, "mv": % since the day's open, "px"}; "no" says what was missing. <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_before
- def _legs:688 - Fills the option to buy (ATM) and the one the hedge record sells (two strikes further out) and asks for both on the live feed. <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_before, morning_pick.py:_try
- def _try:708 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:_try
- def _second:747 - The stopped name once more, as a record: no paper position, not in the bot's result. <- morning_pick.py:MorningBot, morning_pick.py:_after
- def _after:762 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:step
- def _hedge_in:787 <- morning_pick.py:MorningBot, morning_pick.py:_run
- def _marks:798 - (sale price, net if sold now, buy-back price of the sold leg, net of the hedged pair) - after costs. <- brief_report.py:text, morning_pick.py:MorningBot, morning_pick.py:_hold, morning_pick.py:_run
- def _run:812 <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:_after, morning_pick.py:_run
- def _hold:865 <- morning_pick.py:MorningBot, morning_pick.py:_after
- def _finish:872 - The day's record: every ready name at 09:31 and where it stood at 15:14, picked or not - so the rule can be checked on days nobody had seen. <- morning_pick.py:MorningBot, morning_pick.py:_after
- def check:891 - The first check the owner was promised: after 60 real paper trades an average worse than -8% of the money stops new ones (records go on). <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def _stat:898 <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:block, morning_pick.py:today
- def totals:907 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:block
- def today:918 - The 09:31 version's own trades of the day (running ones at their price now) and since the start, for the table beside the old bot. <- dhan_feed.py:DhanFeed, dhan_feed.py:option_chain, dhan_feed.py:option_expiries, morning_pick.py:FiveBot
- def both:925 - {"m": the 09:31 version, "a": the old bot with the lots it took (1-3-6), "l136": the chain now, "o": the same at 1 lot, "r": the old bot's trades the other way  <- morning_pick.py:MorningBot, morning_pick.py:view, v3_morning_page.py:Page, v3_morning_page.py:records
- def _show:933 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:_show
- def view:942 - Everything the phone shows (rides along with the cards it already fetches). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip, clone_v2_gateway.py:morning_status, clone_v2_gateway.py:paper_cards
- class FiveBot:971 - B675 (owner 24 Dec "5 शेयर चुनेंगे जिसमें सबसे ज़्यादा हो और उसी में अपना वो ट्रेड करे"): five shares EVERY day, PAPER ONLY - at 09:31 the five with the most <- clone_v2_gateway.py:create_app
- def load_ready:988 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:load_ready, morning_pick.py:set_skip
- def check:991 <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def _rank:994 - ([[name, x, % since the open]] most volume first, every share with clean data; [[name, x, why]] the ones left out). <- morning_pick.py:FiveBot, morning_pick.py:StrictBot, morning_pick.py:_before, morning_pick.py:_rank
- def _before:1007 <- auto_bot.py:AutoBot, auto_bot.py:_era_tick, morning_pick.py:MorningBot, morning_pick.py:StrictBot
- def _add:1034 <- active_symbol_budget.py:plan_active_symbols, morning_pick.py:FiveBot, morning_pick.py:_after, morning_pick.py:_before
- def _try:1043 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:_try
- def _after:1048 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:_after, morning_pick.py:step
- def block:1057 - Its part of the phone's page. <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:block, morning_pick.py:view
- class StrictBot:1073 - B723 (owner 30 Dec 16:51 "ज़रूरी नहीं कि हम लोग 5 ही शेयर रखें, 3 भी रख सकते हैं, 2 भी ... जैसा मार्केट हो"): the 09:31 shares, as many as the market gives - 0  <- clone_v2_gateway.py:create_app
- def _rank:1083 <- morning_pick.py:FiveBot, morning_pick.py:StrictBot, morning_pick.py:_before, morning_pick.py:_rank
- def _before:1087 <- auto_bot.py:AutoBot, auto_bot.py:_era_tick, morning_pick.py:MorningBot, morning_pick.py:StrictBot
- def _run:1094 <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:_after, morning_pick.py:_run
- def _show:1100 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:_show
- def totals:1103 <- morning_pick.py:FiveBot, morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:block
- def over:1106 - [[name, volume times, None when bought or why not, price of its option]] - every share of today above VOL_X times, most volume first. <- morning_pick.py:StrictBot, morning_pick.py:block
- def block:1115 <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:block, morning_pick.py:view
- def report_lines:1131 - M9 = the 09:31 version: mode and list, M9T = one line per trade or record of the last day, M9S = totals since the start. <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- def five_lines:1157 - B675: M5 = the five of every day: today, M5T = one line per trade, M5S = totals, split by volume and by side. <- server_report.py:_m9_lines
- def strict_lines:1179 - B723: K5 = the 09:31 shares that pass both conditions: today, K5T = one line per trade, K5S = totals beside the hedge pair, equal money and the old way (M5) ove <- server_report.py:_m9_lines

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

## backend/night_five.py (267 lines) B712 (owner 29 Dec 2026 12:15 "रोज़ का रोज़ 5 ये रात में छाँट ले, नेक्स्ट डे हम लोग को 5 में ही ट्रेड करना है", 12:28 "तीनों बनाओ"): every evening the five name
- def ist:31 <- auto_bot.py:AutoBot, auto_bot.py:board, clone_signal_runner.py:durability, morning_pick.py:EveningJob
- def day_of:35 <- brief_report.py:rule_line, clone_v2_gateway.py:auto_night_inputs, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ow_chain
- def minute_of:39 <- morning_pick.py:EveningJob, morning_pick.py:MorningBot, morning_pick.py:daily_with_today, morning_pick.py:days_for
- def num:44 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def read_json:48 <- clone_signal_runner.py:box_publish, clone_signal_runner.py:morning_ready_loop, clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def write_json:57 <- morning_pick.py:EveningJob, morning_pick.py:MorningBot, morning_pick.py:freeze_ready, morning_pick.py:note_spread
- def days_left:64 <- night_five.py:expiry_on
- def expiry_on:68 - The expiry bought on `day`: the nearest one, or the next when it has `last` calendar days or fewer left (the bot: 1, B568; the 09:31 version: 3). <- night_five.py:plan
- def plan:75 - One pass over the contract file -> {name: {"near": nearest expiry today, "buy": the bot's expiry on `next_day`, "morn": the 09:31 version's, "ks": {expiry: stri <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- class Legs:92 - The day's measurements of every name's option: {name: {expiry: {"g": gaps %, "p": premium, "lot", "turn": rupees traded, "k", "t"}}}. Kept in buy-legs.json, so  <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick
- def missed:102 - B729: why this minute could not measure the name ("price", "hole", "quote"); each cause is counted for the day, the evening list names the commonest one. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick
- def note:111 - legs = [(strike, CE row, PE row)] of the strikes around the price (feed rows: ltp, bid, ask, vol, t). One look every five minutes counts. <- clone_signal_runner.py:fast_chain_lap, clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, crypto_engine.py:Engine
- def save:143 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def median:155 <- market_memory.py:analyze_memory, night_five.py:make
- def make:160 - The list for `for_day`. legs = buy-legs.json of `data_day`; bad = names whose own candles or prices are not whole that day. <- night_five.py:evening, page_copy.py:crypto, page_copy.py:part
- def evening:196 - Writes the next day's list once; a list without names may be made again until 08:58. due = (data day, day of the list) from the morning version's own evening jo <- clone_signal_runner.py:morning_ready_loop, momentum_card.py:summary
- def unmeasured:226 - B729 (owner 31 Dec 09:19), for Home: the names of the newest list whose evening measurement did not finish, with the cause where it is known; None when there ar <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload
- def names_for:237 - (names of the list for `day`, why there are none). <- auto_bot.py:AutoBot, auto_bot.py:night_step
- def write_active:247 - The gateway's word to the runner: whose live data is needed today (the five and the old four). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:fast_follow
- def active_shares:257 - The shares with live chains today: the active file's when it is of `day`, else `default`. <- clone_signal_runner.py:active_refresh

## backend/oi_backtest.py (461 lines) B293 OI-at-9:20 backtest (server only, read-only: Dhan expired/rolling options data + index spot; no orders, nothing feeds advice).
- def _num:28 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
- def _leg:32 <- oi_backtest.py:fetch_range, oi_backtest.py:probe_window
- def series:44 - -> {date: [(minute_of_day, oi, spot, strike)]} in time order (IST). <- oi_backtest.py:run
- def at_or_after:60 <- oi_backtest.py:analyse
- def analyse:67 - per_strike = {side:{label: series}} -> list of per-day dicts (sorted by date). <- oi_backtest.py:run, oi_timeline.py:OiTimeline, oi_timeline.py:analyse_day
- def read_side:113
- def judge:117 - Hit counts. CE reading: more call OI = bearish (writers cap the market), less = bullish. PE reading: more put OI = bullish. <- oi_backtest.py:run
- def sign:119 <- delta_rules_page.py:card, oi_backtest.py:judge
- def _by_minute:153 <- oi_backtest.py:intraday
- def _near:157 <- oi_backtest.py:intraday, oi_backtest.py:oi_map, oi_backtest.py:spot_at
- def intraday:167 - B328 (owner, 2 Dec): does the OI change over the last 10/20/30 minutes lead the index over the next 10/20/30 minutes? <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def oi_map:177 <- oi_backtest.py:intraday
- def spot_at:185 <- oi_backtest.py:intraday
- def intraday_edges:242 - -> {(reading, w, h): (hit%, edge points, n)}. Edge = hit rate minus what a reading with NO information would score <- oi_backtest.py:intraday_lines
- def intraday_lines:260 <- oi_backtest.py:maybe_run
- def _arrow:289 <- oi_backtest.py:render
- def render:293 <- oi_backtest.py:maybe_run
- def f:303 <- auto_bot.py:study_levels, brief_report.py:market_lines, brief_report.py:rec_lines, brief_report.py:rule_line
- def hit:315 <- oi_backtest.py:render
- def fetch:327 <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:gold_step
- def merge_legs:333 - Concatenate two leg dicts (lists per field); None-safe. <- oi_backtest.py:fetch_range
- def probe_window:346 - Largest window (days) that Dhan answers with OI for one ATM call; returns (window, why). <- oi_backtest.py:run
- def fetch_range:366 <- oi_backtest.py:run
- def run:385 - post(endpoint, payload) -> parsed JSON. Returns the result dict (also fine when Dhan refuses: the reason is kept). <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def maybe_run:430 - Once a day (after the close): fetch, analyse, write json + text. Returns the text lines or None when not due. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:oi_backtest_loop

## backend/oi_lock.py (189 lines) B294 OI lock (server only; display only - NEVER a vote, never read by advice/agreement/Super Five code).
- def _num:22 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
- def side_change:26 - -> {'ce': pct|None, 'pe': pct|None} OI change in % of the previous OI, over the listed ATM window (same rows the O box uses). <- clone_signal_runner.py:chain_turn, filter18.py:compute, main.py:app_main, main.py:chain_line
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
- def _num:28 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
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

## backend/one_way_day.py (357 lines) B721 (owner 30 Dec 13:20 "हाँ, बनवाओ"): the separate PAPER line "एक तरफ़ा दिन". NIFTY only, 1 lot, at most one trade a day.
uses: morning_pick
- def fill:36 - [[o,h,l,c] or None] of n minutes -> the same with a missing minute carrying the last price on; None before the first bar. <- delta_rules.py:Rules, delta_rules.py:paper_step, momentum_paper.py:day_job, one_way_day.py:OneWayBot
- def look:48 - What bar i says: {"mv","pos","m15","m60","need":[what is missing],"s":+1/-1,...}; None without enough bars. rows = fill(...). <- one_way_day.py:OneWayBot, one_way_day.py:_minute, today_move.py:TodayMoveBot, today_move.py:_minute
- def expiry_for:64 - The nearest expiry 2 or more calendar days after `day` (today not counted). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ss_chain, clone_v2_gateway.py:tm_chain, one_way_day.py:OneWayBot
- def hhmm:71 <- one_way_day.py:report_lines, side_share.py:SideShareBot, side_share.py:_minute, side_share.py:report_lines
- class OneWayBot:76 - deps: stock(name) -> {"ltp","open","t"} | bars() -> [[ts,o,h,l,c,v]] of NIFTY the server has anyway | chain(name) -> {expiry: [strikes]} | <- clone_v2_gateway.py:create_app
- def path:93 <- momentum_paper.py:load, momentum_paper.py:save, morning_pick.py:MorningBot, morning_pick.py:_finish
- def save:96 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def _keep:100 - Append-only: a line written here is never cut or changed. <- morning_pick.py:MorningBot, morning_pick.py:_run, morning_pick.py:note_spread, one_way_day.py:OneWayBot
- def set_on:106 - The owner's switch. Off = no new trade; a running one goes on to its own exit. <- clone_v2_gateway.py:auto_config_set, clone_v2_gateway.py:create_app
- def _tick:118 <- one_way_day.py:OneWayBot, one_way_day.py:step, today_move.py:TodayMoveBot, today_move.py:step
- def rows:130 - (bars 0..n-1, how many are real). The server's own candles first; its newest one may be half a minute, there the live price's bar stands. <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def step:144 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def _minute:175 <- one_way_day.py:OneWayBot, one_way_day.py:step, side_share.py:SideShareBot, side_share.py:step
- def _contract:207 <- one_way_day.py:OneWayBot, one_way_day.py:_minute, one_way_day.py:_signal, side_share.py:SideShareBot
- def _signal:216 <- one_way_day.py:OneWayBot, one_way_day.py:_minute
- def _enter:237 <- one_way_day.py:OneWayBot, one_way_day.py:step, side_share.py:SideShareBot, side_share.py:step
- def _net:257 <- one_way_day.py:OneWayBot, one_way_day.py:_mark, one_way_day.py:_out, side_share.py:SideShareBot
- def _mark:260 <- one_way_day.py:OneWayBot, one_way_day.py:_enter, one_way_day.py:_run, sim_bot.py:World
- def _run:266 - i = the minute that is running. The trail looks once a minute, at the last price of each finished one. <- morning_pick.py:MorningBot, morning_pick.py:StrictBot, morning_pick.py:_after, morning_pick.py:_run
- def _old:289 - A trade left open because the server was off at 15:14 ends at the first price after that; one without any price for 4 days at its last. <- one_way_day.py:OneWayBot, one_way_day.py:step
- def _out:299 <- one_way_day.py:OneWayBot, one_way_day.py:_old, one_way_day.py:_run, side_share.py:SideShareBot
- def _day_end:315 <- one_way_day.py:OneWayBot, one_way_day.py:step, server_paper_positions.py:PaperEngine, server_paper_positions.py:open_option
- def view:322 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip, clone_v2_gateway.py:morning_status, clone_v2_gateway.py:paper_cards
- def report_lines:341 - OW = switch, today, what is missing; OWT = today's trade or the missed signal; OWS = the total since the start. <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build

## backend/option_evidence_cache.py (83 lines) Bounded, in-process, read-only handoff of validated option metrics.
uses: copy
- class OptionEvidenceCache:12 <- server.py:create_app
- def put:24 <- auto_bot.py:AutoBot, auto_bot.py:_before, main.py:_work, main.py:app_main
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

## backend/rules_book.py (492 lines) B724 (owner 30 Dec 20:11 / 20:20 / 20:56): the ONE list of every rule that buys and sells, each with its fixed number, and every record-only line.
uses: re
- def num:68 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def day_of:72 <- brief_report.py:rule_line, clone_v2_gateway.py:auto_night_inputs, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ow_chain
- def hm:76 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:compact_lines, auto_bot.py:q429_line
- def _row:80 <- journal_stats.py:lines, rules_book.py:_safe, rules_book.py:crypto_rows, rules_book.py:demo_rows
- def _why:92 <- rules_book.py:_mb_trade, rules_book.py:_order, rules_book.py:oneway_row, rules_book.py:side70_row
- def _order:97 - One trade of the main book: [name, side + strike, from, to, bought at, sold / now, why, net, lots, 'हाथ']. <- rules_book.py:main_row
- def main_row:103 - Rule 1. Its total comes from the bot's own count (since 24 Dec, real lots), today's trades from the order book; hand trades are kept apart inside it.
- def _mb_trade:138 <- rules_book.py:morning_row
- def morning_row:143 - Rules 2, 5 and 6: the raw state of a 09:31 bot (morning_pick). Only trades of its paper book count (they have an id).
- def oneway_row:159
- def side70_row:173 - Rules 18 and 19 (B739, the same shape of state): several trades at a time, one in a name.
- def hold_row:187 - Rule 4, shares bought and kept (momentum_paper's file).
- def _ladder:203 <- rules_book.py:crypto_rows
- def _today_rows:207 <- rules_book.py:crypto_rows
- def crypto_rows:212 - Rules 7, 8, 10-13 out of the crypto service's state file: the hedge of a coin = its own ladder + the new rule's book, the auto bot = filter_bot. <- rules_book.py:service_rows
- def weekend_row:260
- def demo_rows:275 <- rules_book.py:service_rows
- def today:279 <- dhan_feed.py:DhanFeed, dhan_feed.py:option_chain, dhan_feed.py:option_expiries, morning_pick.py:FiveBot
- def hedge:283 <- rules_book.py:demo_rows, v3_morning_page.py:Page, v3_morning_page.py:records
- def _safe:321 - One broken state never takes the others off Home: that rule alone says so. <- rules_book.py:collect, rules_book.py:service_rows
- def service_rows:329 - The rules that live in files of their own (4 and 7 to 17). The gateway keeps this answer for some seconds, never the parsed files. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload, rules_book.py:collect
- def fund_block:344 - B732 (owner 31 Dec 12:26): the crypto sides against liquidation for the warning on Home: Demo's accounts first (there money can really be moved), then paper. <- rules_book.py:_fund_safe
- def collect:368 - inp: main {on, ids, taps, orders, duel, held, l136, names, old4, next, sw, since}, strict / five / m931 / oneway / side70 / today / hold = raw states, crypto /  <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload, clone_v2_gateway.py:server_report
- def _fund_safe:405 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload, rules_book.py:collect
- def records:415 - Every record-only line: [number, name, cur, today n, today won, today sum, total n, total won, total sum, note]. None = that figure is not kept. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload, main.py:app_main, main.py:bot_records
- def rows9:424 <- rules_book.py:one, rules_book.py:records
- def one:429 <- data_digest.py:_pre_code, morning_pick.py:five_lines, morning_pick.py:report_lines, morning_pick.py:strict_lines
- def missing:488 - Every number of RULES that is not in the payload (the report's COV line and the test use this same check). <- brief_report.py:text, v3_one_way.py:state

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
- def lines:332 - Plain Hindi lines for the server report. <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_screen_lines
- def load_lines:343 <- server_doctor.py:Doctor, server_doctor.py:lines

## backend/server_paper_positions.py (1012 lines) B244 server-side PAPER position manager (hold / sell / stop-loss / target).
- def estimate_costs:28 - Estimated total cost (brokerage + STT + exchange + SEBI + stamp + GST + slippage guess) of a CLOSED paper position. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_close
- def entry_window:62 - IST time-window label for an epoch timestamp (general market-hours table; same table as the phone). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:open_option
- class PaperEngine:73 - One paper book. <- clone_v2_gateway.py:create_app, sim_bot.py:World, sim_bot.py:__init__
- def _load:90 <- auto_bot.py:AutoBot, auto_bot.py:__init__, device_registry.py:DeviceRegistry, device_registry.py:__init__
- def _save:103 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
- def _num:119 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
- def _fin:123 - B583: a P&L figure may be negative (_num is for prices/times and rejected every losing net_pnl, so a losing trade counted GROSS). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_today_net, server_paper_positions.py:report
- def open_positions:127 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:auto_position, clone_v2_gateway.py:auto_px_src
- def _invested:131 - Rupees held in one open position: bought fills minus what was sold back (partial profit). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:invested_now, server_paper_positions.py:orders
- def invested_now:140 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_track_peak, server_paper_positions.py:capital_view
- def _track_peak:143 - B326 (owner 02 Dec): remember the highest capital in open trades at one moment, today and overall. Called on every price tick and open. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:capital_view, server_paper_positions.py:observe, server_paper_positions.py:open_option
- def capital_view:160 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:orders
- def _ba:168 - B667: [bid, ask] of a position's option right now (at most a minute old), or None. A record of the real buy / sell gap; never raises. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_close, server_paper_positions.py:_trigger_pending, server_paper_positions.py:observe
- def mark:181 - B667: extra marks on an open position (who opened it, sold at the bid or not). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, crypto_page.py:CryptoPanel
- def _today_net:191 - Closed paper P&L (net of estimated costs) of the current IST day. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:digest_write, server_paper_positions.py:PaperEngine, server_paper_positions.py:_check_daily_loss
- def _settings_file:200 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:get_settings, server_paper_positions.py:set_settings
- def get_settings:203 - B298: owner settings saved from the app (file wins; else the old environment variables). daily_loss 0 = no limit. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_settings_get, server_paper_positions.py:PaperEngine, server_paper_positions.py:_square_off_due
- def set_settings:225 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_settings_set
- def daily_loss_limit:240 - B295/B298: rupees per day (app setting, else BOTKING_PAPER_DAILY_LOSS). None = no limit. <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_check_daily_loss, server_paper_positions.py:heartbeat
- def _check_daily_loss:245 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_trigger_pending, server_paper_positions.py:open, server_paper_positions.py:open_option
- def open:250 <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def open_option:282 - B249: paper BUY of ONE option contract with optional averaging levels. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, clone_v2_gateway.py:paper_open_option
- def pending_positions:377 <- clone_v2_gateway.py:auto_pending, clone_v2_gateway.py:create_app, clone_v2_gateway.py:pending_lows, server_paper_positions.py:PaperBooks
- def _day_end:380 - B303: a waiting entry lapses at 15:30 IST of the day it was placed. <- one_way_day.py:OneWayBot, one_way_day.py:step, server_paper_positions.py:PaperEngine, server_paper_positions.py:open_option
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
- def price_age:779 - B305: seconds since the OLDEST last price among open/waiting symbols (None when none open). A big number = SL/target are blind. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, crypto_one.py:OnePanel, crypto_one.py:all_coins
- def heartbeat:788 <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_heartbeat, clone_v2_gateway.py:server_report
- def window_stats:808 - Measured outcomes of CLOSED paper trades by entry time-window (informational, owner's own data). <- server_paper_positions.py:PaperEngine, server_paper_positions.py:state
- def state:823 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- def _bucket:830 <- server_paper_positions.py:PaperEngine, server_paper_positions.py:_today_net, server_paper_positions.py:_track_peak, server_paper_positions.py:report
- def report:840 - Per IST day / ISO week / month: trades, wins, losses, stop-loss/target counts, net P&L, best and worst trade. <- botking-clone-web-renew.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_report
- def orders:871 - B272: every order of one IST day (default today) plus all still-open ones, newest first, each with a plain status: <- clone_v2_gateway.py:_work, clone_v2_gateway.py:auto_day_total, clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_book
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

## backend/server_report.py (1783 lines) B276: one-call plain-text server report for the phone's "सर्वर रिपोर्ट" button (read-only; never contains a token or key).
uses: app_status, arm_watch, auto_bot, brief_report, call_stats, data_digest, deep_record, dhan_feed, filter18, filter_lab, history_bank, journal_stats, market_flow, morning_pick, move_study, oi_lock, oi_timeline, one_way_day, re, server_doctor, side_share, today_move, trade_advisor, v3_equity_session_calendar
- def _json:16 <- data_digest.py:ages, data_digest.py:feed_line, data_digest.py:read, data_digest.py:write
- def _rows_since:24 - B736: the rows of a big JSON list that are not older than t0, read piece by piece. The bot's decision tape holds 40,000 rows of three weeks (11 MB, 55 MB once <- server_report.py:build
- def _age:60 <- clone_v2_gateway.py:auto_fresh, clone_v2_gateway.py:create_app, server_doctor.py:Doctor, server_doctor.py:step
- def _hm:67 <- arm_watch.py:caption, arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line
- def _sys_hist:71 - B576: RAM / swap / process-size history (ram-hist.jsonl, one sample per 5 min written by the runner) -> today's min / max / restarts. <- server_report.py:build
- def _days_update:124 - B576: bk2-days.json keeps one summary per day (tracks + RAM/bank) so the report can print the last 5 days side by side. <- server_report.py:build
- def build:165 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def check:180 <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def safe_line:799 - B582: nothing that looks like a key, token, PIN, password or cloud id leaves the server in the copied report. <- server_report.py:build, server_report.py:code_text
- def _sv_line:807 - B582: the Settings server slip, read directly (no GitHub round trip): services, uptime, load, free RAM, swap, disk. <- server_report.py:code_text
- def _today0:853 <- server_report.py:_cs_line, server_report.py:_ep_line
- def _jsonl_today:857 <- server_report.py:_cs_line, server_report.py:_ep_line
- def _ws2_line:872 - B603 item 18: both live-feed connections - connected, subscriptions, reconnects, down time, dropped (unsubscribed) strikes,
- def one:883 <- data_digest.py:_pre_code, morning_pick.py:five_lines, morning_pick.py:report_lines, morning_pick.py:strict_lines
- def _tr_line:892 - B603 item 15: freshness of each data tier - T1 open trades (tick age), T2 indices + open + shortlist (chain age, every ~40 s),
- def _cs_line:914 - B603 item 16: chain-loop stalls today (no chain saved for 90 s+ in market hours): when and how long.
- def _ep_line:924 - B603 item 14: every entry today - time, name, price age at entry (s) and tier (t2 = index / open / shortlist, t3 = the rest).
- def _kc_line:935 - B603 item 12 (shadow): the B564 1-minute candles made from live ticks vs Dhan's REST candles of the same minutes -
- def _pc_line:959 - B603 item 10: live PCR (put OI / call OI) over each index's +-10 strikes from the live feed - for reading, not a vote. <- server_report.py:_b603_lines
- def _grp_stat:968 - (usual, worst, at) of one column of grp-ages.json. <- server_report.py:_gp_line
- def _gp_line:978 - B662: the real age of the data of both groups today - usual and worst, sampled once a minute. 4: the OLDEST of the four names;
- def _cv_line:990 - B662: the chain lane of the 4 names - pace, calls, 429s (time, name, gap to the call before), and the real gap between two answers per name.
- def _w3_line:1004 - B662: the 35 shares' own connection - state, contracts, reconnects, packets, live O, what is missing, free memory, switched off or not.
- def _pv_line:1019 - B662: yesterday's closing OI we saved - for how many names today, evening / morning, and our numbers against Dhan's previous_oi on the 4.
- def _b603_lines:1040 <- server_report.py:code_text
- def _m9_lines:1054 - B667: the 09:31 version (M9, M9T, M9S) the two paper books with the measured buy / sell gap (M9R), the old bot beside "every trade reversed" (M9D). <- server_report.py:code_text
- def _dhan_verdict:1083 <- server_report.py:_dh_line, server_report.py:build
- def _lock_days:1095 - B702: the lock record line (3% up, out 0.5 points back from the best) day by day, from duel-days.jsonl (one line per finished record, append-only). <- server_report.py:_m9_lines
- def _dh_line:1126 - B586 S5: today's real Dhan REST calls per lane (q quote, c candles, ch chain) /their 429s, requests answered from live ticks (ws), <- server_report.py:code_text
- def _up_rows:1153 - B592: today's installs from the updater's history (how = force: phone/doctor update_now, live-ok: urgent commit, timer: normal). <- server_report.py:_rs_line, server_report.py:_up_line
- def _who:1169 <- server_report.py:_one, server_report.py:_up_line
- def _up_line:1178 <- server_report.py:code_text
- def _one:1182 <- auto_bot.py:AutoBot, auto_bot.py:fresh_recheck, auto_bot.py:step, server_report.py:_up_line
- def _rs_line:1191 - B592: WHEN the gateway / runner restarted today (pid changed between two 5-min samples) and why: upd = an install in that gap, <- server_report.py:_sys_hist
- def _ch_line:1231 - B592: age of the index option chains the server holds (NIFTY / BANKNIFTY / SENSEX) - the phone's own chain is a different copy. <- server_report.py:code_text
- def _tk_line:1259 - B592: the Dhan token as the B531 keeper last saw it (no token in the file or the line). <- server_report.py:code_text
- def _er_line:1275 - B592: server-side error kinds right now / today: data-lane errors (cy minute cycle, sr futures refresh), Dhan 429 per lane, doctor warnings. <- server_report.py:code_text
- def _dl_line:1307 - B587 33e (owner 15 Dec): the paper engine's daily loss limit (app setting, else BOTKING_PAPER_DAILY_LOSS) and today's <- server_report.py:code_text
- def _hm_min:1334 <- server_report.py:_bk1_pick
- def _bk1_pick:1338 - B595 (owner 16 Dec): BK1 = 5 lines, not 16 - the half-hour lines nearest 09:40, 11:00, 13:00, 15:00, plus the last market line (close). <- server_report.py:code_text
- def _nt_line:1361 - B595 (owner 16 Dec): the night checks - simulator (25 days through the real bot) and replay (past candles) - when they last ran and what they found. <- server_report.py:code_text
- def _bg_line:1388 - B595 (owner 16 Dec): the nightly GitHub backup (botking-journal-backup) - last run, its result, files sent (from its own log, when readable). <- server_report.py:code_text
- def _ac_line:1441 - B595 (owner 16 Dec): today's server-action slips (restart / update_now / logs ...) from action-history.jsonl (the updater writes one line per action). <- server_report.py:code_text
- def _rp_record:1462 - B595: one line per report build (time, kind, free RAM while it builds) - the RP line counts them. <- server_report.py:build
- def _rp_line:1482 <- server_report.py:code_text
- def _keys_once:1509 - B595 (owner 16 Dec): the key lines (कुंजी / कुंजी2 / कोड:) only when a code changed - otherwise one short line with the key's version. <- server_report.py:code_text
- def code_text:1526 - B582 (owner 15 Dec): ONE coded report for the one copy button - BK1 day lines, BK2, server state, day totals, open orders, <- server_report.py:build
- def build_isolated:1626 - B523: one report child at a time. Two reports pressed back to back (market + orders) forked two ~200-330 MB children at once (13:57: swap 627 MB, RAM 7% free);  <- clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def _child_prep:1640 - B594: first thing in the new report process - if RAM runs out the kernel stops it first, and it runs at lower priority. <- server_report.py:_child_main
- def _build_spawned:1650 - B594 (owner 16 Dec, 14:19 PAPER_UNAVAILABLE): a forked child started as a copy of the ~400 MB gateway and, as Python touched the <- server_report.py:_build_isolated
- def _child_main:1692 - B594: the fresh report process - read the values from stdin, build, write the result for the gateway.
- def _build_isolated:1707 - B484: the report reads many big files and the 945 MB server's gateway grew ~50 MB per report until the RSS guard restarted it (B452 malloc_trim did not stop it) <- server_report.py:build_isolated
- def _child:1726

## backend/shared_quote_lane.py (56 lines) Oracle-side shared read-only quote requests across multiple BOT KING devices.
- class SharedQuoteLane:13 <- server.py:create_app
- def run:24 - Coalesce equal requests and serialize other upstream market calls. <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal

## backend/side_share.py (317 lines) B729 (owner 30 Dec 18:22, 31 Dec 09:19 "हाँ, तीनों बनाओ"): rule 18, the separate PAPER line "60-70% जिस तरफ़". CALL when 70% or more of the votes point up, PUT 
uses: morning_pick, one_way_day
- def share:37 - (% of the votes with a side that point up, how many have a side); None as the share with fewer than 3. <- momentum_card.py:build, side_share.py:SideShareBot, side_share.py:_minute, ticket_study.py:hint_lines
- def word:44 - The nine votes as nine characters: + up, - down, 0 equal, . no data. <- side_share.py:SideShareBot, side_share.py:_minute
- class SideShareBot:50 - deps: votes(name, now) -> {input: +1/-1/0} or None when the data is old | spot(name) -> price | chain(name) -> {expiry: [strikes]} | contract(name, exp, strike, <- clone_v2_gateway.py:create_app
- def path:65 <- momentum_paper.py:load, momentum_paper.py:save, morning_pick.py:MorningBot, morning_pick.py:_finish
- def save:68 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def _keep:72 - Append-only: a line written here is never cut or changed. <- morning_pick.py:MorningBot, morning_pick.py:_run, morning_pick.py:note_spread, one_way_day.py:OneWayBot
- def set_on:78 - The owner's switch. Off = no new trade; running ones go on to their own exit, the shares are still recorded. <- clone_v2_gateway.py:auto_config_set, clone_v2_gateway.py:create_app
- def step:90 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def _minute:118 <- one_way_day.py:OneWayBot, one_way_day.py:step, side_share.py:SideShareBot, side_share.py:step
- def _cross:164 <- side_share.py:SideShareBot, side_share.py:_minute
- def _held:181 <- side_share.py:SideShareBot, side_share.py:_cross, side_share.py:_enter, today_move.py:TodayMoveBot
- def _contract:184 <- one_way_day.py:OneWayBot, one_way_day.py:_minute, one_way_day.py:_signal, side_share.py:SideShareBot
- def _missed:196 <- side_share.py:SideShareBot, side_share.py:_cross, side_share.py:_enter, today_move.py:TodayMoveBot
- def _enter:204 <- one_way_day.py:OneWayBot, one_way_day.py:step, side_share.py:SideShareBot, side_share.py:step
- def _net:225 <- one_way_day.py:OneWayBot, one_way_day.py:_mark, one_way_day.py:_out, side_share.py:SideShareBot
- def _price:228 - The newest price; a trade that has its word to go leaves at the first price it gets. <- side_share.py:SideShareBot, side_share.py:_minute, side_share.py:step, today_move.py:TodayMoveBot
- def _out:251 <- one_way_day.py:OneWayBot, one_way_day.py:_old, one_way_day.py:_run, side_share.py:SideShareBot
- def _day_end:276 <- one_way_day.py:OneWayBot, one_way_day.py:step, server_paper_positions.py:PaperEngine, server_paper_positions.py:open_option
- def view:285 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip, clone_v2_gateway.py:morning_status, clone_v2_gateway.py:paper_cards
- def report_lines:304 - SS = switch, the last reading of each name (share up, the nine votes); SST = the total since the start, by name, and the chances missed today. <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build

## backend/sim_bot.py (704 lines) B439: closed-market SIMULATOR (paper only, never a real order).
uses: auto_bot, box_table, clone_signal_runner, market_flow, scanner_engine, server_paper_positions, trade_advisor, v3_fut_buildup, v3_m_forward
- def half_spread:65 <- sim_bot.py:World, sim_bot.py:_mark, sim_bot.py:open
- def _ncdf:71 <- sim_bot.py:bs_delta, sim_bot.py:bs_premium
- def bs_premium:75 - Black-Scholes premium (rate 0). Never below 0.05 (the exchange tick). <- sim_bot.py:World, sim_bot.py:plan, sim_bot.py:premium
- def bs_delta:87 <- sim_bot.py:World, sim_bot.py:plan
- def _last_weekday:95 <- sim_bot.py:expiry_for
- def expiry_for:102 - Nearest expiry on/after `day`: NIFTY weekly Tuesday, SENSEX weekly Thursday, BANKNIFTY and shares monthly last Tuesday. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ss_chain, clone_v2_gateway.py:tm_chain, one_way_day.py:OneWayBot
- def strike_step:117 <- sim_bot.py:World, sim_bot.py:strikes
- def _post:129 <- dhan_feed.py:DhanFeed, dhan_feed.py:_batch_market_quote, dhan_feed.py:historical, dhan_feed.py:intraday
- def fetch:134 - 1m candles + 1m futures (with OI) for the last `days` trading days (+ warm-up), in 5-day chunks. One json.gz per name. <- clone_dhan_token_install_20261127.py:verify, clone_signal_runner.py:daily_collect, crypto_engine.py:Engine, crypto_engine.py:gold_step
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
- def plan:466 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def open:490 <- app_prefs.py:load, app_status.py:load, arm_watch.py:_read_json, auto_bot.py:AutoBot
- def open_ids:504 <- sim_bot.py:summarize
- def position:507 <- delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:manage, delta_rules.py:Rules
- def pending:511
- def result:515 <- main.py:app_main, main.py:selected_combined, refresh_coordinator.py:LaneCoordinator, refresh_coordinator.py:run
- def closed_info:522
- def _mark:530 <- one_way_day.py:OneWayBot, one_way_day.py:_enter, one_way_day.py:_run, sim_bot.py:World
- def run_day:539 <- sim_bot.py:main
- class StopSim:576 - B448: the market is about to open (or is open): the simulator stops at once so the server is free for the live data. <- sim_bot.py:World, sim_bot.py:run_day
- def market_window:580 - B448: weekdays 08:45-16:15 IST - the simulator never runs inside it. <- sim_bot.py:World, sim_bot.py:run_day
- def summarize:587 <- sim_bot.py:main
- def report_lines:625 - Lines for the server report (Reports page -> 'मार्केट'). <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build
- def main:646 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## backend/telegram_alerts.py (170 lines) B305: Telegram updates from the server (display only; never touches orders).
- def load_cfg:15 <- clone_signal_runner.py:telegram_loop, telegram_alerts.py:handle_text, telegram_alerts.py:summary_line
- def _num:32 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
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

## backend/today_move.py (371 lines) B739 (owner 1 Jan 2027 12:29, 14:13 "हाँ, नियम 19 बनाओ"): rule 19, the separate PAPER line "आज की चाल". Its side comes from today's own move and from nothing ol
uses: morning_pick, one_way_day, side_share
- def usual:41 - The name's usual day as a part of its open, from the last 10 sessions before today; None with fewer than 5. <- today_move.py:TodayMoveBot, today_move.py:_minute
- def sides:47 - The side after each bar, +1 / -1 / 0. rows = [[o,h,l,c], ..] without a hole, r = the usual day in points. <- today_move.py:look
- def look:62 - What the newest bar says: {"s": side, "mv": move, "rg": range (both in usual days), "ef": how clean the last hour was or None}. <- one_way_day.py:OneWayBot, one_way_day.py:_minute, today_move.py:TodayMoveBot, today_move.py:_minute
- def waits:70 - Why no purchase at bar i, or None when all is there. arm = {side: may it be bought}. <- today_move.py:TodayMoveBot, today_move.py:_minute
- class TodayMoveBot:80 - Rule 18's switch, option choice and rupees; everything else is its own. deps: names() -> the day's names | bars(name) -> [[ts,o,h,l,c,v]] the server has anyway  <- clone_v2_gateway.py:create_app
- def save:95 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def _tick:100 <- one_way_day.py:OneWayBot, one_way_day.py:step, today_move.py:TodayMoveBot, today_move.py:step
- def rows:115 - Bars 0..count-1 of today, or None when too much is missing. The server's own candles first; its newest one may be half a minute, there the live price's bar stan <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def step:135 <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def _names:165 - The day's names; fixed from the first bar that can be bought on. <- morning_pick.py:MorningBot, morning_pick.py:_before, today_move.py:TodayMoveBot, today_move.py:_minute
- def _minute:177 <- one_way_day.py:OneWayBot, one_way_day.py:step, side_share.py:SideShareBot, side_share.py:step
- def _leave:219 <- today_move.py:TodayMoveBot, today_move.py:_minute
- def _buy:234 <- today_move.py:TodayMoveBot, today_move.py:_minute
- def _missed:248 <- side_share.py:SideShareBot, side_share.py:_cross, side_share.py:_enter, today_move.py:TodayMoveBot
- def _enter:255 <- one_way_day.py:OneWayBot, one_way_day.py:step, side_share.py:SideShareBot, side_share.py:step
- def _price:275 - The newest price; a trade that has its word to go leaves at the first price it gets. <- side_share.py:SideShareBot, side_share.py:_minute, side_share.py:step, today_move.py:TodayMoveBot
- def _out:299 <- one_way_day.py:OneWayBot, one_way_day.py:_old, one_way_day.py:_run, side_share.py:SideShareBot
- def _day_end:321 <- one_way_day.py:OneWayBot, one_way_day.py:step, server_paper_positions.py:PaperEngine, server_paper_positions.py:open_option
- def view:335 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:morning_skip, clone_v2_gateway.py:morning_status, clone_v2_gateway.py:paper_cards
- def report_lines:356 - TM = switch, then each name's side, move / range / cleanness (in usual days) and why it waits; TMT = the total since the start, by name, and the chances missed  <- crypto_engine.py:Engine, crypto_engine.py:state, server_report.py:_m9_lines, server_report.py:build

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

## backend/trade_review.py (117 lines) B312 trade review (server, pure; no I/O, no network, never touches orders or advice).
- def _num:14 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
- def _list:18 <- trade_review.py:review_row
- def _ctx:27 <- trade_review.py:review_row
- def review_row:37 - One closed trade -> {'id','symbol','won','why':[...Hindi lines], 'right':[names], 'wrong':[names], 'agree_pct'}. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def scoreboard:92 - Per signal: times right / times it spoke. Sorted by sample size. 'enough' only from MIN_SAMPLE trades. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_review
- def text_line:112 - One short Hindi line for Telegram: why this trade ended the way it did. <- clone_signal_runner.py:telegram_loop

## backend/wv_engine.py (217 lines) B617 (owner 18 Dec 2026, "15 सुधार"): the accuracy-weighted vote that decides a trade's direction from 21 Dec.
- def on:37 <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:board, auto_bot.py:side_shut
- def _sgn:46 <- wv_engine.py:row_votes, wv_engine.py:trend_label
- def row_votes:52 - Votes of every input from what a tape row (or a live decision) holds. None = no data for that input. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate, auto_bot.py:votes_now, wv_engine.py:tally
- def tally:71 - counts[input][CE|PE] = [right, judged] from tape decision rows that have o15. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def weights_from:91 - {input: {"CE": w, "PE": w, "aCE": acc%, "aPE": acc%, "nCE": n, "nPE": n}} <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def apply_holds:110 - CE/PE weight 0 for every held input before its date; the entry is marked hold=<date> for the WV report line. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def flat_if_empty:121 - No judged history at all (new server / archives missing): every input weighs 1, so the bot never stops on a data gap. <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, wv_engine.py:wv_line
- def decide:128 - (direction +1/-1/0, share % of the leading side, inputs with data, up mass, down mass). <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def tell:143 - B720, for the eye only: {"c": votes that carried weight, "n": votes with a side, "x": votes against d, "k": names of the counted ones}. decide() never reads it. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate, server_report.py:_lock_days
- def lopsided:153 - B706: True when the CE side or the PE side has fewer than BAL_MIN_SIDE inputs with any weight. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def balanced:158 - B706: every input weighs 1 on both sides. <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def archive_rows:163 - Decision rows of the last `days` dated tape archives before today (files <tape>-YYYYMMDD.json). <- auto_bot.py:AutoBot, auto_bot.py:_wv_weights, auto_bot.py:wv_report_lines
- def gates:185 - New hard gates (besides data freshness / disagree which stay in auto_bot). Returns a Hindi reason or None. <- auto_bot.py:AutoBot, auto_bot.py:_shadow_balanced, auto_bot.py:_wv_gate
- def trend_label:204 <- auto_bot.py:AutoBot, auto_bot.py:_wv_gate
- def wv_line:209 - WV|input:CEw/PEw ... - today's weights (accuracy - 50; 0 = not used). <- auto_bot.py:wv_report_lines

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
uses: copy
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
- def side_change:20 - (ce%, pe%) of OI change over the shown window, or (None, None). <- clone_signal_runner.py:chain_turn, filter18.py:compute, main.py:app_main, main.py:chain_line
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

## src/clone_v2_gateway.py (1066 lines) Clone-only B2: fail-closed, key-authenticated Oracle gateway connection probe.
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
- def server_rules:267 - B725: every rule whole and the record-only lines; asked only when the owner opens that list on Home.
- def server_digest:271 - B553: the compact coded digest (BK1 ... line + the day's half-hourly lines); never a key or token.
- def app_heartbeat:276 - B300: tiny status slip for the server report (no keys, PINs or URLs).
- def app_prefs_get:280 - B550: the phone settings the server keeps for a clean install (never keys or PINs).
- def app_prefs_save:285
- def crypto_state:288 - B623: crypto segment state (Delta public data, paper ladders) - read only. B636: track= trims to the track on screen.
- def crypto_settings_save:292
- def crypto_cmd:295 - B623: start / stop / close_all / reset of the PAPER crypto bot only (never an order).
- def crypto_pol_cmd:299 - B704: hold / end_hold / cut / resume on one side of the new hedge rule (PAPER only).
- def crypto_wk_cmd:303 - B708: open / cut in the weekend tool (PAPER only, its own book).
- def crypto_settings_patch:307 - B704: one changed setting; the server merges it into what it has (two quick saves no longer wipe each other).
- def demo_state:311 - B677: the Delta TESTNET demo (SOL hedge, play money) - read only.
- def demo_settings_save:315
- def demo_cmd:318 - B677: Demo on/off, close a side, close all, manual/auto - testnet only, the owner's own press.
- def demo_keys:322 - B677: send one testnet sub-account key once over the HTTPS link (origin checked https, TLS verified, no proxy, no redirect).
- def rules_state:329 - B693: the Demo rules (ETH 3 + 2 hedge, BTC 4-hour trend, gold 2x line, record table) - read only.
- def rules_cmd:333 - B693: one rule's switch or close - testnet only, the owner's own press.
- def demo_keys_remove:337 - B685: remove one side's saved Demo key from the server (refused there while that side has a trade or order).
- def server_filter18:341 - B299: today's 9:20 18-filter lock (3 indices); display only, never a vote.
- def server_quotes:346 - B265: all 54 server prices (refreshed about every 3 s in regular hours); display fallback only. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_for_watchlist
- def server_scanner:353 - Scanner table (17 filters, 1m/5m/15m) + Super Five with durability.
- def server_movehist:358 - B492: nightly move history per share (watchlist card).
- def server_chains:363
- def server_quotes_since:367 - Only the prices that changed after `since` (the server's own change time).
- def paper_advice:372
- def paper_suggest:376
- def paper_option_entry:379 <- clone_v2_gateway.py:auto_plan, clone_v2_gateway.py:create_app
- def paper_settings:382 - B298: read (no args) or save the paper-only daily loss limit and 15:15 square-off.
- def auto_config:388 - B318: read (no args) or save the PAPER auto-bot rules (server side; paper only, never a live order).
- def auto_take:394 - B346: one tap on the pick board - the server bot opens that row's PAPER trade with its own lots / stop / target and manages the exit.
- def auto_hold:398 - B710: stop the bot's new PAPER trades for today, or let it take them again.
- def rules_hold:402 - B726: Home's one button: no new PAPER trade of any rule, or let them trade again.
- def morning_skip:406 - B667: take one name off (or back on) the ready list of the coming morning.
- def auto_status:410 - B318: today's auto-bot trades, per-name reason it is waiting, and its short log.
- def paper_cards:414 - B304: server-built dashboard blocks (display only).
- def paper_study:418 - B305: nightly move study (swing sizes) for the ticket hints (read-only).
- def paper_book:422
- def paper_report:425
- def server_review:428
- def paper_events:431
- def server_candles:434 - B279: ALL names' recent 1m candles in one gzip call (read-only). Returns the decoded dict or None.
- def server_action:450 - B279: ask the server to run ONE whitelisted action (master key only; the server refuses a clone key).
- def server_action_result:456
- def server_report:459 - Plain-text server report for the copy button (never contains a key or token).
- def paper_open_option:470 - B249: server paper BUY of one option contract; the server uses its OWN live premium as entry. <- clone_v2_gateway.py:auto_open, clone_v2_gateway.py:create_app
- def paper_preview_option:481 - B250: rupee view computed by the server's own engine maths (no quote, no order).
- def paper_state:490
- def paper_open:493
- def paper_edit:497 - B255: edit protection levels of an OPEN paper position (never the trade itself). <- main.py:app_main, main.py:apply_edit, main.py:paper_edit_dialog, main.py:save_edit
- def paper_carry:505 - B397: True = this trade stays overnight, False = cut at 15:15, None = follow the server's global setting. <- main.py:_toggle_carry, main.py:app_main, main.py:desk_positions_build
- def paper_guard:509 - B402: per-trade switch of the money guard on a hand-placed trade (False = no warnings / no automatic exit for this trade). <- main.py:_toggle_guard, main.py:app_main, main.py:desk_positions_build
- def paper_close:513
- def start_dhan_browser_login:518 - Request Clone-only browser consent; return trusted official Dhan URL.
- def post_market:563 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:futures_context, clone_v2_gateway.py:intraday, clone_v2_gateway.py:option_chain_metrics
- def market_quotes:605 - Phone→Clone→Dhan read-only request; never accepts fake broker quotes. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch
- def connect:696 - Fail closed unless the NEW gateway proves its authenticated contract. <- brain_memory.py:BrainMemory, brain_memory.py:__init__, brain_memory.py:backup_daily, device_registry_226.py:DeviceRegistry
- class QuotePriceBatch:751 - Keep the established symbol→float contract with per-response metadata. <- clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:market_quotes
- def observed_quote_fields:759 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:quote, clone_v2_gateway.py:selected_equity_quotes
- def server_row_stamp:773 - B713: the trade time the server's price file carries for this name, in the shape of observed_quote_fields. Without it the phone's <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_for_watchlist, main.py:app_main, main.py:server_index_snapshots
- class ServerOnlyError:783 - B310: the phone must not call Dhan (through the gateway) while the server's own tables are fresh; the server owns that lane. <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_guard_server_only
- class CloneDhanReadOnly:787 - B3 market-data bridge. No legacy /dhan or /v2 endpoint ever contacted. <- main.py:app_main
- def _guard_server_only:803 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch, clone_v2_gateway.py:futures_context, clone_v2_gateway.py:intraday
- def connected:813
- def historical_only:817
- def disconnect:820 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:CloneV2Gateway, clone_v2_gateway.py:connect, clone_v2_gateway.py:disconnect
- def activate_with_quote:824 <- main.py:app_main, main.py:check_clone_v2_connection
- def cooldown_remaining:833 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:_fetch, main.py:app_main, main.py:dhan_index_candle_poll
- def paced_market_quotes:837 - One Dhan-only phone quote lane, including initial SSK login proof.
- def _fetch:847 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:index_batch_quotes, clone_v2_gateway.py:paced_market_quotes, clone_v2_gateway.py:quote
- def quote:876 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:doctor_search_titles
- def index_batch_quotes:883
- def selected_equity_quotes:890 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:batch_quotes, clone_v2_gateway.py:equity_quotes_for_watchlist, server_feed.py:ServerDhanReadOnly
- def equity_quotes_for_watchlist:900
- def verified_equity_symbol:924 <- server_feed.py:ServerDhanReadOnly, server_feed.py:intraday
- def batch_quotes:936 <- clone_v2_gateway.py:CloneDhanReadOnly, clone_v2_gateway.py:equity_quotes_with_bootstrap
- def equity_quotes_with_bootstrap:940 <- server_feed.py:ServerDhanReadOnly, server_feed.py:equity_quotes_for_watchlist
- def _call:943 <- server_feed.py:ServerAngelFeed, server_feed.py:ServerDhanReadOnly, server_feed.py:assessment, server_feed.py:batch_quotes
- def intraday:947 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_candles, clone_v2_gateway.py:market_futures_candles, main.py:app_main
- def assessment:975
- def option_expiries:999 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:market_option_expiries, server.py:create_app, server.py:dhan_option_expiries
- def option_chain_metrics:1010
- def futures_context:1024 - Read mapped Dhan NSE_FNO context; never certify a directional vote.
- def server_readiness:1062

## src/crypto_one.py (439 lines) B727 (owner 30 Dec 20:23 "क्रिप्टो पेज को भी व्यवस्थित करने का ज़रूरत था", yes 20:55; picture crypto-one-page-wireframe-2026-12-30): ONE crypto page beside the 
uses: crypto_page, delta_demo_page, delta_rules_page, fold_mark, rule_list
- def num:24 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def demo_now:31 - (known?, on?, booked, running, [(side, its words, running)]) of a coin's Demo rule. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:open_demo, crypto_one.py:paint_demo
- class DemoPart:47 - The Demo page cut to one coin (or to its accounts and keys); its loop, questions and forms are the Demo page's own. <- crypto_one.py:OnePanel, crypto_one.py:__init__
- def show:55 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick, page_copy.py:crypto
- def paint:58 <- crypto_one.py:OnePanel, crypto_one.py:demo_came, crypto_one.py:paint, crypto_one.py:redraw
- def body:64 <- crypto_one.py:DemoPart, crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:paint
- class OnePanel:82 <- main.py:app_main, main.py:crypto_one_section
- def demo_came:93 - New Demo figures: the running trades on top and the table of all coins show them too.
- def coin:101 <- crypto_one.py:OnePanel, crypto_one.py:__init__, crypto_one.py:flip, crypto_one.py:paint
- def is_open:105 <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:flip, crypto_one.py:paint_demo
- def pick:108 - Another coin: everything that was open shuts. <- clone_signal_runner.py:fast_chain_lap, crypto_one.py:OnePanel, crypto_one.py:__init__, crypto_one.py:all_coins
- def pick_open:117 - A running trade pressed in the list of all: its coin, with the Demo's part open when the trade is the Demo's. <- crypto_one.py:OnePanel, crypto_one.py:run_box
- def flip:123 <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:paint_demo, crypto_one.py:pick_open
- def redraw:132 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick
- def set_live:145 <- crypto_one.py:OnePanel, crypto_one.py:paint, crypto_one.py:set_live, crypto_page.py:CryptoPanel
- def start:152 <- backup_b676_patch.py:patch, clone_signal_runner.py:main, clone_signal_runner.py:stock_refresh_bg, clone_v2_gateway.py:_loop
- def revive:157 <- crypto_one.py:OnePanel, crypto_one.py:revive, main.py:app_main, main.py:crypto_watch
- def tag:162 <- crypto_one.py:OnePanel, crypto_one.py:one_coin, crypto_one.py:paint_demo, server_cards.py:build
- def row:166 <- clone_v2_gateway.py:bank_px, clone_v2_gateway.py:create_app, clone_v2_gateway.py:fut_rest_wants, clone_v2_gateway.py:leg_age
- def drop:170 - A folded part, built only while it is open. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin, delta_demo.py:Demo
- def col:185 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:cell, crypto_one.py:one_coin
- def figures:188 - (hedge net, auto net, money in, open sides, booked today) of a coin: closed and running together, fees off. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin, names_now.py:rows
- def open_trades:196 - Every paper trade that runs now, once: [(coin, rule number, {"L": [(P&L, word)], "S": [...]}, money in)]. <- crypto_one.py:OnePanel, crypto_one.py:on_top, report_screens.py:lines
- def open_demo:215 - The same for the Demo (play money, in no paper sum). <- crypto_one.py:OnePanel, crypto_one.py:on_top
- def run_box:225 - B735: the running trades, one line per coin and rule: LONG and SHORT with the profit or loss large and coloured, nothing about how. <- crypto_one.py:OnePanel, crypto_one.py:on_top
- def cell:233 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:run_box, delta_rules_page.py:table
- def on_top:246 - The running trades (paper, then Demo) and every warning right under them. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin
- def limit_lines:257 - A coin whose daily loss limit is full takes no new trade today: said with the warnings. <- crypto_one.py:OnePanel, crypto_one.py:on_top
- def demo_warnings:262 - What the Demo itself warns of: a side better cut, money short, no stop on Delta, the service standing still. <- crypto_one.py:OnePanel, crypto_one.py:on_top
- def pick_view:291 - The sums' boxes were switches on the old dashboard; here they only show. <- crypto_page.py:CryptoPanel, crypto_page.py:paint, crypto_page.py:split_pnl
- def closed:294 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin, report_screens.py:lines
- def paint:302 <- crypto_one.py:OnePanel, crypto_one.py:demo_came, crypto_one.py:paint, crypto_one.py:redraw
- def all_coins:318 <- crypto_one.py:OnePanel, crypto_one.py:paint, page_copy.py:crypto
- def pnl_detail:353 - B735: what stood only on the old dashboard, hedge and metal pages: where the fund comes from, targets, stops and fees of both bots, and the hedge apart for the  <- crypto_one.py:OnePanel, crypto_one.py:all_coins
- def general_box:361 - The settings of all coins together; made once while the part is open, so a repaint never touches what is being typed. <- crypto_one.py:OnePanel, crypto_one.py:all_coins
- def votes_box:369 <- crypto_one.py:OnePanel, crypto_one.py:all_coins
- def one_coin:377 <- crypto_one.py:OnePanel, crypto_one.py:paint, page_copy.py:crypto, page_copy.py:one
- def hedge_detail:400 - B735: how the hedge stands: averages, prices, each side's own total, then direction, votes and every average. <- crypto_one.py:OnePanel, crypto_one.py:one_coin
- def auto_detail:414 <- crypto_one.py:OnePanel, crypto_one.py:one_coin
- def paint_demo:422 - The Demo's own line at the bottom: always there, in no paper sum; its buttons only when it is opened. <- crypto_one.py:OnePanel, crypto_one.py:demo_came, crypto_one.py:paint, page_copy.py:crypto

## src/crypto_page.py (1913 lines) B623 (owner 19 Dec): the crypto segment page on Home ("NSE | क्रिप्टो" switch). Delta public data, PAPER ONLY.
uses: fold_mark, v3_tree_patch
- def wk_money:39 - B708: the server's sums (fees as in the study): win at the target, loss at the stop, % of targets needed to break even <- crypto_page.py:CryptoPanel, crypto_page.py:ask_wk_open, crypto_page.py:wk_card
- def _when:45 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_wk_open, crypto_page.py:gold_box, crypto_page.py:weekend_box
- def pol_levels:49 - B704: % against the first entry where each average sits (the server's rule) <- crypto_engine.py:fund_levels, crypto_engine.py:fund_need, crypto_engine.py:fund_table, crypto_engine.py:pol_full_need
- def pol_tgt:58 <- crypto_page.py:CryptoPanel, crypto_page.py:pol_form, page_copy.py:Whole, page_copy.py:panel_of
- def ladder_cap:64 - B660: money one side locks when every average is filled (start + all averages), in $. <- crypto_page.py:CryptoPanel, crypto_page.py:capital, crypto_page.py:coin_bot_box, crypto_page.py:side_line
- def range_safe:73 - B660: with isolated margin (like Delta), do all averages fill and does the stop at -x % come before liquidation?
- def liq_kind:92 - B728 (31 Dec 06:30: ETH and BTC SHORT were cut by liq at 15x, the page had warned of silver only): (kind, liq % from the first price). <- crypto_page.py:CryptoPanel, crypto_page.py:ask_range, crypto_page.py:coin_bot_box, crypto_page.py:coin_detail
- def _f:119 <- crypto_one.py:OnePanel, crypto_one.py:auto_detail, crypto_one.py:one_coin, crypto_one.py:pnl_detail
- def _m:126 - B663: signed money, one form on every page: +$1.20 / -$1.20 / $0.00. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:cell, crypto_one.py:one_coin
- def _num_s:135 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_save, crypto_page.py:ask_pol_save, crypto_page.py:read
- def _px:142 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:demo_warnings, crypto_one.py:hedge_detail
- class CryptoPanel:150
- def fold:175 - B629 (owner 20 Dec "खुलते ही बंद"): the page repaints every 5 s; a fold is made ONCE and only its title/contents change, <- crypto_one.py:DemoPart, crypto_one.py:body, crypto_page.py:CryptoPanel, crypto_page.py:capital_box
- def remember:181
- def price_text:191 - B629 (owner 20 Dec): live price = bold light blue, flashes green (up) / red (down) ~1 s on change; old price = grey. <- crypto_one.py:OnePanel, crypto_one.py:one_coin, crypto_page.py:CryptoPanel, crypto_page.py:coin_row
- def flash_soon:209 <- crypto_page.py:CryptoPanel, crypto_page.py:price_text
- def unflash:214
- def t:228 <- crypto_one.py:DemoPart, crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:auto_detail
- def box:232 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:auto_detail, crypto_one.py:closed
- def snack:236 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_save, crypto_page.py:ask_gold_save, crypto_page.py:ask_pol_save
- def set_live:242 - B636 (owner 20 Dec page 11 freeze 2.2 s): same shape -> copy only the changed numbers onto the shown controls, <- crypto_one.py:OnePanel, crypto_one.py:paint, crypto_one.py:set_live, crypto_page.py:CryptoPanel
- class _W:248 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live
- def cur_view:262 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, crypto_page.py:refresh
- def sides_of:271 <- crypto_one.py:OnePanel, crypto_one.py:figures, crypto_one.py:one_coin, crypto_one.py:open_trades
- def pol_side:276 - B713: one side of the new rule as the other boxes read it (its money in the trade and its leverage included) <- crypto_one.py:OnePanel, crypto_one.py:figures, crypto_one.py:one_coin, crypto_one.py:open_trades
- def pol_cfg:295 <- crypto_one.py:OnePanel, crypto_one.py:one_coin, crypto_page.py:CryptoPanel, crypto_page.py:capital
- def pol_net:298 - B713: the new rule's trades on this page's coins (they were in no total) <- crypto_page.py:CryptoPanel, crypto_page.py:dash_tiles, crypto_page.py:fund, crypto_page.py:hedge_pnl
- def stop_words:302 - B713: the coin's real stop, not the comparison line's 35 % <- crypto_page.py:CryptoPanel, crypto_page.py:track_words
- def ccfg:308 - B637: the settings that drive this coin on this page (its own hedge bot, its own auto bot, or a compared preset). <- crypto_one.py:OnePanel, crypto_one.py:hedge_detail, crypto_one.py:one_coin, crypto_page.py:CryptoPanel
- def start:322 <- backup_b676_patch.py:patch, clone_signal_runner.py:main, clone_signal_runner.py:stock_refresh_bg, clone_v2_gateway.py:_loop
- def revive:332 - B685: the loop had stopped while this page is on screen: start it again <- crypto_one.py:OnePanel, crypto_one.py:revive, main.py:app_main, main.py:crypto_watch
- def loop:341
- def refresh:360 <- crypto_page.py:CryptoPanel, crypto_page.py:loop, crypto_page.py:send_cmd, delta_demo_page.py:DemoPanel
- def page_state:411 - B681: the hedge page shows BTC, ETH, SOL and the metal page GOLD, SILVER - same data, every trade kept; the dashboard counts all <- crypto_one.py:OnePanel, crypto_one.py:pnl_detail, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def paint:422 - B628 (owner 20 Dec): bigger text, one row per coin; a tap on a coin opens its full detail (live price, direction, votes, <- crypto_one.py:OnePanel, crypto_one.py:demo_came, crypto_one.py:paint, crypto_one.py:redraw
- def mode_name:516 <- crypto_one.py:OnePanel, crypto_one.py:votes_box, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def track_rows:522 - The compared methods, one row each (B727: its own function, the one crypto page shows it too). <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def price_age:540 - Seconds since the server last got a price: the engine's own feed age + how old the state file was when the phone read it. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, crypto_one.py:OnePanel, crypto_one.py:all_coins
- def coin_row:550 <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def side_box:584 - B663: LONG and SHORT next to each other - badge and running profit / loss, under it the averages done and how far the next one is. <- crypto_one.py:OnePanel, crypto_one.py:auto_detail, crypto_one.py:hedge_detail, crypto_page.py:CryptoPanel
- def warn_lines:611 - B660 (owner 22 Dec): a warning when a small range (5-10 %) meets a big move, when the range is unsafe at this leverage, and the <- crypto_one.py:OnePanel, crypto_one.py:limit_lines, crypto_page.py:CryptoPanel, crypto_page.py:coin_facts
- def warn_box:648 - B663: one box for the whole page instead of the same two red lines under every coin. <- crypto_one.py:OnePanel, crypto_one.py:on_top, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def liq_now:678 - B728: [(coin, side, liq, stop, % away)] of the open sides whose liq, as they stand now, comes before their stop. <- crypto_page.py:CryptoPanel, crypto_page.py:warn_box, report_screens.py:warnings
- def track_words:692 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_bot_box, crypto_page.py:coin_facts, page_copy.py:Whole
- def coin_facts:696 - B663: what left the coin row - the method with each side's leverage, and the day's result against the daily limit. <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def coin_detail:706 <- crypto_one.py:OnePanel, crypto_one.py:auto_detail, crypto_one.py:hedge_detail, crypto_page.py:CryptoPanel
- def avg_boxes:780 - B634 (owner 20 Dec): one box per average (as many as "अधिकतम औसत"): its price, $ amount, the new average price, the <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def dash_tiles:835 - B670 (owner 23 Dec, picture v2 "ऐसा ही"): two big numbers - fund and total P&L; the capital account follows. <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def fund:858 - B713: (fund, start, refill). Fund = the start + every bot's net, so the two big numbers always agree; money the paper book put back <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:pnl_detail, crypto_page.py:CryptoPanel
- def capital:868 - B670: money in the trades now, money if every ladder fills to max averages, what stays free after that, and the same at <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, report_screens.py:money
- def capital_box:903 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def bot_rows:934 - B634: running bots. B670 (owner 23 Dec "ऊपर लाभ, नीचे घाटा" / "ओवरऑल प्रॉफिट है तो प्रॉफिट ही दिखे"): outside, ONE big line per <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def side_line:976 - B670: one side inside an opened coin - its own total and its running P&L, then money and ladder facts. <- crypto_one.py:OnePanel, crypto_one.py:auto_detail, crypto_one.py:hedge_detail, crypto_page.py:CryptoPanel
- def toggle_dash:1000 - B670: open/close one coin on the dashboard; several may be open; kept in the cache so a repaint keeps it open. <- crypto_page.py:CryptoPanel, crypto_page.py:bot_rows
- def pnl_parts:1013 - B670: the top total split into closed (booked, costs paid) and running (open trades now). closed + running = total. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:pnl_detail, crypto_page.py:CryptoPanel
- def best_worst:1029 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def liq_line:1040 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def trade_line:1050 <- crypto_one.py:OnePanel, crypto_one.py:closed, crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def toggle_coin:1057 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_row
- def split_pnl:1065 - B631 (owner 20 Dec "अलग अलग दिखना चाहिए"): hedge bots, the filter bot and the crypto total each in their own box. <- crypto_one.py:OnePanel, crypto_one.py:pnl_detail, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def no_oi_line:1098 - B713: the auto bot needs all 4 groups; while the OI vote never comes it cannot trade, so the page says that instead of only "waiting". <- crypto_one.py:OnePanel, crypto_one.py:auto_detail, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def f3_line:1110 - B681: the auto bot's record-only twin that opens when 3 of 4 groups agree (own book; not in any total) <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def lines_box:1123 - B690 (owner 25 Dec "दोनों शुरू करो"): two paper lines beside the auto bot - 3 of 4, no early trail, target 2x / 3x the stop; <- crypto_page.py:CryptoPanel, crypto_page.py:f3_line
- def hedge_pnl:1140 - B638 (owner 20 Dec): the hedge page's own net P&L box on top, like the auto bot page. <- crypto_one.py:OnePanel, crypto_one.py:pnl_detail, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def pnl_box:1179 - B626: total profit/loss of the chosen track on top (closed + running). B628: bigger, track picker inside, per-coin lines moved to the coin rows.
- def ladder_lines:1198 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def pick_view:1217 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, crypto_page.py:split_pnl
- def ask:1229 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def go:1235 <- main.py:app_main, main.py:page_menu
- def send_cmd:1241
- def copy:1251 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def coin_bot_box:1259 - B637: one coin's own bot. B638 (owner 20 Dec): the hedge bot has LONG and SHORT settings and run/stop of their own. <- crypto_one.py:OnePanel, crypto_one.py:one_coin, crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def gold_box:1333 - price, direction (200 hours), RSI (15 minutes), what it waits for, the open record trade, totals; closed trades and settings folded. <- crypto_one.py:OnePanel, crypto_one.py:one_coin, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def gold_way:1391 - 0 = at the stop, 1 = at the target <- crypto_page.py:CryptoPanel, crypto_page.py:gold_box
- def gold_form:1398 <- crypto_page.py:CryptoPanel, crypto_page.py:gold_box
- def ask_gold_switch:1415 <- crypto_page.py:CryptoPanel, crypto_page.py:gold_form
- def ask_gold_save:1419 <- crypto_page.py:CryptoPanel, crypto_page.py:gold_form
- def wk_chip:1439 <- crypto_page.py:CryptoPanel, crypto_page.py:wk_card
- def wk_pick:1444 <- crypto_page.py:CryptoPanel, crypto_page.py:wk_card
- def wk_set:1448 <- crypto_page.py:CryptoPanel, crypto_page.py:wk_card
- def weekend_box:1456 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def wk_card:1509 <- crypto_page.py:CryptoPanel, crypto_page.py:weekend_box
- def ask_wk_switch:1530 <- crypto_page.py:CryptoPanel, crypto_page.py:weekend_box
- def ask_wk_open:1535 <- crypto_page.py:CryptoPanel, crypto_page.py:wk_card
- def ask_wk_cut:1551 <- crypto_page.py:CryptoPanel, crypto_page.py:weekend_box
- def send_wk:1555
- def policy_box:1563 - B704 (owner 26 Dec "पूरे क्रिप्टो का एक ही पॉलिसी"): the new hedge rule for this coin - each side's switch (starts OFF), the <- crypto_one.py:OnePanel, crypto_one.py:one_coin, crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def pol_form:1611 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box
- def ask_pol_switch:1640 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box
- def ask_pol:1646 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box, delta_demo_page.py:DemoPanel, delta_demo_page.py:pol_rows
- def send_pol:1666
- def ask_pol_save:1674 <- crypto_page.py:CryptoPanel, crypto_page.py:pol_form
- def patch_many:1699 - B704: send only what changed, one setting at a time; the server merges it into its own copy (no more lost saves). <- crypto_page.py:CryptoPanel, crypto_page.py:save_coin
- def confirm:1725 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_run, crypto_page.py:ask_coin_save, crypto_page.py:ask_gold_save
- def go:1729 <- main.py:app_main, main.py:page_menu
- def ask_coin_run:1735 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_bot_box
- def ask_range:1747 - B660: one tap - stop at -x % from the first entry, the averages spread evenly inside it (running trade too). <- crypto_page.py:CryptoPanel, crypto_page.py:coin_bot_box
- def ask_coin_save:1772 <- crypto_page.py:CryptoPanel, crypto_page.py:coin_bot_box
- def read:1778 - B713: only the boxes changed by hand; an untouched box can never bring an old number back <- arm_watch.py:_read_json, botking-clone-web-renew.py:fetch_raw, botking-clone-web-renew.py:secure_read, check-dhan-live.py:request
- def save_coin:1810
- def settings_fold:1859 <- crypto_page.py:CryptoPanel, crypto_page.py:paint
- def settings_parts:1862 <- crypto_one.py:OnePanel, crypto_one.py:general_box, crypto_page.py:CryptoPanel, crypto_page.py:settings_fold
- def save_async:1883
- def ask_save:1903
- def go:1906 <- main.py:app_main, main.py:page_menu

## src/delta_demo_page.py (959 lines) B677 (owner 24 Dec "10x, 15%"): the Demo page - SOL hedge on the Delta TESTNET (play money), its own swipe page.
uses: delta_rules_page
- def _m:26 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:cell, crypto_one.py:one_coin
- def _p:34 - B704 (Doc list): a price rounded for the eye (the SOL LONG average showed every digit) <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, v3_inline_advice.py:avg_lines, v3_inline_advice.py:entry_lines
- def _n0:43 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_pol, delta_demo_page.py:pol_rows, delta_demo_page.py:side_card
- def _r:50 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:money_box, delta_demo_page.py:settings_box
- def ladder_cap:57 <- crypto_page.py:CryptoPanel, crypto_page.py:capital, crypto_page.py:coin_bot_box, crypto_page.py:side_line
- def plan:62 - same walk as the server (delta_demo.plan_check): money for all averages, loss at the stop, liquidation distance, safe? <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def walk:67 <- crypto_engine.py:Engine, crypto_engine.py:replay_gap, delta_demo_page.py:DemoPanel, delta_demo_page.py:page_text
- def ladder_loss:84 - B681: same as the server (delta_demo.ladder_loss): loss at the stop with every average filled, the margin the position must <- delta_demo.py:Demo, delta_demo.py:fund, delta_demo.py:manage, delta_demo.py:may_open
- class DemoPanel:100
- def t:128 <- crypto_one.py:DemoPart, crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:auto_detail
- def fold:132 - one ExpansionTile per name, made ONCE: a repaint only changes its contents, and its open state is kept in the cache, <- crypto_one.py:DemoPart, crypto_one.py:body, crypto_page.py:CryptoPanel, crypto_page.py:capital_box
- def remember:142
- def sig:157 - B704: what the screen shows from the server - the same signature means a repaint would draw the same page (a full repaint <- delta_demo_page.py:DemoPanel, delta_demo_page.py:refresh, main.py:ab_paint_status, main.py:app_main
- def page_text:165 - B685: every text line on the page, top to bottom - never what is typed in the key or secret boxes (those are TextFields) <- delta_demo_page.py:DemoPanel, delta_demo_page.py:copy_page
- def walk:169 <- crypto_engine.py:Engine, crypto_engine.py:replay_gap, delta_demo_page.py:DemoPanel, delta_demo_page.py:page_text
- def copy_page:181
- def keys_editing:188 - a key field has focus or holds text: that part of the page is not rebuilt <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def safe:192 - B677 hotfix: one card that cannot be built never takes the page with it - a small fixed-height line instead <- delta_demo_page.py:DemoPanel, delta_demo_page.py:paint, delta_demo_page.py:safe_list, delta_demo_page.py:sol_rows
- def safe_list:199 <- crypto_one.py:DemoPart, crypto_one.py:body, delta_demo_page.py:DemoPanel, delta_demo_page.py:paint
- def box:205 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:auto_detail, crypto_one.py:closed
- def btn:209 <- crypto_page.py:CryptoPanel, crypto_page.py:paint, crypto_page.py:policy_box, delta_demo_page.py:DemoPanel
- def chip:215 <- crypto_one.py:OnePanel, crypto_one.py:paint, delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row
- def snack:222 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_save, crypto_page.py:ask_gold_save, crypto_page.py:ask_pol_save
- def confirm:228 <- crypto_page.py:CryptoPanel, crypto_page.py:ask_coin_run, crypto_page.py:ask_coin_save, crypto_page.py:ask_gold_save
- def go:232 <- main.py:app_main, main.py:page_menu
- def start:239 <- backup_b676_patch.py:patch, clone_signal_runner.py:main, clone_signal_runner.py:stock_refresh_bg, clone_v2_gateway.py:_loop
- def revive:249 - B685: the 5-s loop had stopped while this page is on screen (slow page build, app back from the background): start it again <- crypto_one.py:OnePanel, crypto_one.py:revive, main.py:app_main, main.py:crypto_watch
- def loop:258
- def refresh:280 <- crypto_page.py:CryptoPanel, crypto_page.py:loop, crypto_page.py:send_cmd, delta_demo_page.py:DemoPanel
- def paint:335 <- crypto_one.py:OnePanel, crypto_one.py:demo_came, crypto_one.py:paint, crypto_one.py:redraw
- def pressed_rows:392
- def rules_rows:398
- def key_name:402 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_keys, delta_demo_page.py:ask_remove_key, delta_demo_page.py:keys_box
- def rule_now:409 - B713: the rule this side stands on: the running trade's own, else the next trade's. Returns (new rule?, its numbers, money it needs) <- crypto_one.py:OnePanel, crypto_one.py:demo_warnings, delta_demo_page.py:DemoPanel, delta_demo_page.py:compare_line
- def money_box:415
- def tile:425 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:dash_tiles
- def mode_row:442
- def total_line:451 - B687: one tile with both sides added - total = booked (closed trades, fees and funding taken off) + open now (fees paid so far and the fee to close taken off) <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_lines
- def side_card:469
- def sol_rows:525 - B735: the SOL Demo on the one crypto page: both sides' profit or loss first, then what is wrong, then the buttons; money, limits, comparison and settings folded <- crypto_one.py:DemoPart, crypto_one.py:body
- def pol_rows:546 - B704: the one hedge policy on this side - its own switch (OFF at start, only your press), 3 main numbers, and Hold / end / <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, delta_rules_page.py:rows
- def ask_pol:574 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box, delta_demo_page.py:DemoPanel, delta_demo_page.py:pol_rows
- def compare_line:602
- def p5_line:615 - B677: record-only paper line 5x / 30 % / 10 averages, both sides (fees, spread, funding counted)
- def settings_box:626
- def plan_rows:674 - B682 (owner 24 Dec 15:09-15:10): a wider range on a RUNNING side - four ways, each with its money; a way the money cannot <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def ask_plan:700 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:plan_rows
- def pending_lines:714 - B685: a chip that differs from what is applied says so beside the button, per side, so it is not missed <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def changes:728 - what the change does: now (running trade) and from the next trade <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:settings_box
- def set_draft:756 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def set_top:761 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:settings_box
- def reset_draft:766
- def _update:771 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:reset_draft, delta_demo_page.py:send_keys
- def money:777 - B681: money in that side's Delta account (what a range must fit in) <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:settings_box, report_screens.py:lines
- def ask_apply:784
- def second:799
- def save_settings:810
- def send:829 <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def ask_onoff:834
- def ask_close_all:843
- def ask_close:847 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, delta_rules_page.py:card, v3_morning_page.py:Page
- def ask_mode:852 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row
- def keys_box:861 - B681: built once (fields, buttons, the fold); a repaint only changes the status lines, and not even those while a key field
- def rule_key_word:897 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def key_word:904 - B685: the real state of one side's key - from the Demo service when it reports it, else from the saved-key flag <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box, delta_demo_page.py:rule_key_word
- def ask_remove_key:918 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def remove_key:931
- def ask_keys:941 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box
- def send_keys:950

## src/delta_rules_page.py (247 lines) B693 (owner 25 Dec "हाँ, बनाओ"): the Demo page's "one rule per coin" part, shown under the SOL hedge. Four rows - SOL hedge (as now),
- def _m:9 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:cell, crypto_one.py:one_coin
- def rows:17 - p = the DemoPanel (its helpers and colours), rs = the rules service's state, sol = the SOL Demo's state. <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def card:114 - B735 (owner 31 Dec 21:25): each running trade's profit or loss large on top, what is wrong in red, the day's sum and the buttons; the rule's words in the folded <- delta_rules_page.py:rows, main.py:app_main, main.py:build, main.py:fund_part
- def table:136 <- delta_rules.py:Rules, delta_rules.py:state, delta_rules_page.py:rows, liq_card.py:Card
- def ask_switch:152 <- delta_rules_page.py:card
- def ask_close:161 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, delta_rules_page.py:card, v3_morning_page.py:Page
- def old_word:167 <- crypto_one.py:OnePanel, crypto_one.py:demo_warnings, delta_demo_page.py:DemoPanel, delta_demo_page.py:paint
- def pressed:184 - B700: what became of each press of the last 10 minutes - every one, in the order it was pressed <- delta_demo_page.py:DemoPanel, delta_demo_page.py:pressed_rows, delta_rules_page.py:rows
- def send:194 <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def refusal_word:206 - B696: Delta's refusal of an ETH order in plain Hindi (the code stays at the end, so it can be looked up) <- delta_rules_page.py:rows
- def _refusal:219 <- delta_rules_page.py:refusal_word
- def key_word:232 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:keys_box, delta_demo_page.py:rule_key_word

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
uses: copy, re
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
- def option_chain_display_context:701 - Attach Dhan option-chain context to a UI snapshot, never an engine vote. <- five_engine.py:compose_snapshot_with_option_context, main.py:app_main, main.py:chain_line, main.py:enrich_context_filter_rows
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

## src/fold_mark.py (14 lines) B728 (owner 31 Dec 09:10 "बड़ा करने वाला जो बटन है वो बहुत छोटा है"): one arrow for everything that opens and shuts, big enough to see and to press.
- def mark:6 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, crypto_page.py:CryptoPanel
- def button:11 - The arrow in its own little frame, for a bar that opens a part of the page; small = for the rows of Home. <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:paint_demo, liq_card.py:Card

## src/help_content.py (71 lines) Hindi and English explanations shared by section and field help.
- def describe:34 <- main.py:app_main, main.py:show_help

## src/historical_session_window.py (75 lines) Allow display-only use of a completed regular session's candle prefix.
- def _strip_after_close_suffix:10 - Remove a validated final after-close cash-session suffix without mutating input. <- historical_session_window.py:historical_regular_session_bars
- def valid:18 <- historical_session_window.py:_strip_after_close_suffix, snapshot_store.py:SnapshotStore, snapshot_store.py:_validated_restore_record, snapshot_store.py:get
- def _stale:44 - Flat bar repeating the previous bar's volume: a frozen feed, not a trade print. <- historical_session_window.py:drop_stale_flat_tail
- def drop_stale_flat_tail:48 - Cut a frozen-feed run (>=2 flat, same-volume bars) near the end of the session. <- historical_session_window.py:historical_regular_session_bars
- def historical_regular_session_bars:72 - After-close suffix removal, then frozen-feed tail removal (HIST analysis only). <- box_table.py:completed_session_bars, five_engine.py:completed_timeframe_candle_balance, five_engine.py:verified_candle_evidence, main.py:app_main

## src/i18n.py (321 lines) Offline UI translation. Market symbols, provider keys and entered values stay unchanged.
uses: re
- def translate:251 <- i18n.py:_translate_uncached, i18n.py:localize_tree
- def _translate_uncached:261 <- i18n.py:translate
- def _loc_types:281 <- i18n.py:localize_tree
- def localize_tree:288 <- main.py:app_main, main.py:localized_update, main.py:render_page, main.py:show_help

## src/liq_card.py (153 lines) B732 (owner 31 Dec 12:26 "डैशबोर्ड पर वार्निंग ... इस अकाउंट में इतना पैसा ट्रांसफ़र करें", 12:35 "ये कैप्शन थोड़ा नीचे रहेगा और जो सौदा खुला हुआ है वो सबसे ऊपर
uses: fold_mark
- def data:12 <- liq_card.py:Card, liq_card.py:build, liq_card.py:sig, main.py:app_main
- def name:17 <- liq_card.py:Card, liq_card.py:box, liq_card.py:build, liq_card.py:line
- def px:21 <- liq_card.py:Card, liq_card.py:box, liq_card.py:paper, names_now.py:draw
- def pick:27 - (Demo accounts, Demo accounts that are short, paper sides worth a line on Home). An old paper ladder runs close to liquidation by its own leverage, so it speaks <- clone_signal_runner.py:fast_chain_lap, crypto_one.py:OnePanel, crypto_one.py:__init__, crypto_one.py:all_coins
- def title:33 - B740: the top line counts every account that is short, paper too. Before, it looked at the Demo accounts alone and said "सब में पैसा पूरा" over a paper side tha <- liq_card.py:Card, liq_card.py:build
- def sig:42 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:refresh, main.py:ab_paint_status, main.py:app_main
- class Card:52 - p: v3_morning_page.Page. act: opened() , flip(), coin() , choose(coin). <- main.py:app_main, main.py:fund_part, main.py:make, main.py:one
- def cell:58 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:run_box, delta_rules_page.py:table
- def bar:62 - How far the price is against the trade, how far the money lasts, and the stop at the right end. <- liq_card.py:Card, liq_card.py:box, v3_side_share.py:Card, v3_side_share.py:name
- def box:71 - One account that is short of money. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:auto_detail, crypto_one.py:closed
- def paper:92 - A paper side: there is no money to send, so it only says what would happen. <- liq_card.py:Card, liq_card.py:build, report_screens.py:lines
- def line:100 - One side in the opened part. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:capital_box
- def table:109 - Money per side at 5 to 35 % against, for one coin (its own settings of the new rule). <- delta_rules.py:Rules, delta_rules.py:state, delta_rules_page.py:rows, liq_card.py:Card
- def build:129 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile

## src/login_bootstrap.py (51 lines) Per-authenticated-session, read-only first-data bootstrap accounting.
- class LoginBootstrapState:12 <- main.py:app_main
- def begin:17 - New generation resets proofs; same generation cannot bootstrap twice. <- device_auth_api_226.py:build_device_auth_router, device_auth_api_226.py:challenge, main.py:app_main, main.py:fetch_market_data_uncached
- def finish:31 <- clone_replay.py:main, delta_demo.py:range_choices, main.py:app_main, main.py:check_clone_v2_connection
- def label:46 <- main.py:app_main, main.py:data_overview, main.py:doctor_fix_run, main.py:run

## src/main.py (16809 lines) 
uses: analysis_quality, analysis_reports, calendar, candle_retention, chain_tint, chart_indicators, clone_smart_refresh_priority, clone_v2_gateway, copy, crypto_one, dhan_multi_timeframe, dhan_three_minute, dhan_two_minute, error_doctor, feed_health, filter_wiring_audit, five_engine, five_engine_endpoint_doctor, fold_mark, help_content, historical_session_window, i18n, liq_card, login_bootstrap, market_feed, momentum_card, names_now, option_ticket, ota_boot, page_copy, paper_bot_slots, paper_engine, preference_store, re, refresh_policy, report_screens, rules_home, scanner_engine, server_feed, shared_assessment_ui, snapshot_store, storage_paths, ticket_study, v3_app_update, v3_breadth, v3_building_doctor, v3_candle_source_review, v3_capital, v3_compact_doctor, v3_dashboard_bar_monitor, v3_dashboard_last_good, v3_disabled_legacy_broker, v3_doctor_guard, v3_doctor_repairs, v3_doctor_summary, v3_equity_session_calendar, v3_f18_ui, v3_four_box_source_readiness, v3_freeze_watch, v3_hist_close_display, v3_historical_vote_replay, v3_inline_advice, v3_link_words, v3_live_candle_bridge, v3_live_capacity_probe, v3_local_analysis_pool, v3_local_observer_recovery, v3_m_forward, v3_market_display_mode, v3_max_feature_audit, v3_morning_page, v3_native, v3_oi_filter_votes, v3_oi_lock_ui, v3_one_way, v3_option_oi_flow, v3_option_position, v3_page_nav, v3_pin_ui, v3_platinum_registry, v3_prefs_sync, v3_report_codes, v3_server_candles, v3_server_ctl, v3_server_desk, v3_server_scan, v3_side_share, v3_smart_active_doctor, v3_stock_diagnostics, v3_today_move, v3_tree_patch, v3_verified_alerts, v3_vote_trace_doctor, v3_vote_words, watchlist_policy
- def app_main:323 <- main.py:main
- def localized_update:345
- def ap_note:370 <- main.py:ap_note, main.py:app_main, main.py:server_boxes_poll, main.py:server_desk_poll
- def srv_table:393 - The server box table when it is fresh enough: 5 min in market hours, 6 h otherwise. <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:srv_box_row
- def srv_box_row:401 <- main.py:app_main, main.py:bot_box_chips, main.py:build, main.py:five_engine_chips
- def srv_tag:404 <- main.py:app_main, main.py:bot_box_chips, main.py:five_engine_chips, main.py:watch_vote_coverage
- def srv_last_price:408 - B671: (price, when the server read it, live now?, when it last changed) for one name, however old - the caller compares the time. None when the server has no pr <- main.py:app_main, main.py:watch_price_and_status
- def srv_price:417 <- main.py:app_main, main.py:quote_price
- def server_index_snapshots:425 - B310: NIFTY/BANKNIFTY/SENSEX from the server's price file (fresh <=20 s, market open) in the same shape as index_batch_quotes; None = not usable. <- main.py:app_main, main.py:refresh_dhan_index_quotes
- def server_prices_store:436 - B713: every new server price goes into the phone's price store at once (it was read once a minute for the index, so the price over the <- main.py:app_main, main.py:server_quotes_poll
- def oracle_assessment_context:484 - Keep source context tied to the rendering surface, never a global scanner. <- main.py:app_main, main.py:oracle_assessment_notes, main.py:oracle_assessment_poll
- def oracle_assessment_notes:504 <- main.py:app_main, main.py:fill_watch, main.py:paper_trading_center, main.py:super_five_card
- def log_error:553 <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:redraw, crypto_page.py:CryptoPanel
- def error_history_text:578 <- main.py:app_main, main.py:v3_live_building_panel
- def regular_hours:586 <- main.py:_phone_dhan_shut, main.py:app_main, main.py:check_again, main.py:check_clone_v2_connection
- def refresh_hours:589 <- main.py:app_main, main.py:auto_scan_loop, main.py:closed_hist_prime_poll, main.py:closed_session_index_snapshot
- def session_caption:596 <- main.py:app_main, main.py:auto_scan_loop, main.py:data_overview, main.py:scanner_compact_chart
- def active_analysis_filters:618 <- main.py:app_main, main.py:chart_filter_evidence, main.py:display_analysis, main.py:filter_five_diagnostic_panel
- def ema_on_chart:620 <- main.py:app_main, main.py:scanner_compact_chart, main.py:tradingview_widget_html
- def parse_news_rss:623 <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:fetch_news
- def fetch_news:642
- def headline_signal:678 <- clone_signal_runner.py:news_refresh, clone_signal_runner.py:share_news_row, main.py:app_main, main.py:combine_analysis
- def option_component:692 <- main.py:app_main, main.py:combine_analysis, main.py:five_engine_summary
- def combine_analysis:704 <- main.py:app_main, main.py:enrich, main.py:load_combined, main.py:refresh_market
- def matches:708 <- main.py:app_main, main.py:combine_analysis
- def load_combined:738 <- main.py:app_main, main.py:enrich, main.py:refresh_market, main.py:selected_combined
- def fusion_card:744 <- main.py:app_main, main.py:scan_market, main.py:scanner_content
- def clean_bars:769 <- main.py:aggregate_3m, main.py:app_main, main.py:dashboard_mini_candles, main.py:fetch_market_data_uncached
- def aggregate_3m:779
- def get_market_data:792
- def fetch_market_data_uncached:820 <- main.py:app_main, main.py:get_market_data
- def timeframe_spec:959 <- main.py:analyze_current, main.py:app_main, main.py:combine_analysis, main.py:display_analysis
- def analyze_current:969 <- main.py:app_main, main.py:display_analysis, main.py:refresh_cached_scanner_signal
- def get_yahoo:987
- def save:992 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def compact_ui:1003
- def text_size:1007 <- main.py:app_main, main.py:closed_row, main.py:ctxt, main.py:desk_positions_build
- def txt:1011 <- liq_card.py:Card, liq_card.py:bar, liq_card.py:box, liq_card.py:build
- def card:1014 <- delta_rules_page.py:rows, main.py:app_main, main.py:build, main.py:fund_part
- def heading:1016 <- main.py:app_main, main.py:charts, main.py:scanner, main.py:scanner_content
- def pill:1017
- def note:1019 <- clone_signal_runner.py:fast_chain_lap, clone_v2_gateway.py:create_app, clone_v2_gateway.py:legs_tick, crypto_engine.py:Engine
- def ctxt:1020 - B641 (owner 21 Dec "वाइट कहीं नहीं"): one line in several colours - each part [text, colour]; .plain keeps the whole text. <- liq_card.py:Card, liq_card.py:line, main.py:app_main, main.py:day_rows
- def sgn_col:1026 <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build, main.py:home_trade_detail
- def live_px:1029 - Price text: live = bold light-blue, a change flashes green (up) / red (down) for ~1 s; not live = grey with 'पुराना'. <- main.py:app_main, main.py:pool_board_view
- def px_color:1040 - B636: the live colour alone (light blue, ~1 s green/red flash on a change) - also for the Options page price and open deals. <- main.py:app_main, main.py:desk_trade_row, main.py:live_px, main.py:option_chain_preview
- def _unflash:1049
- def polish_tree:1058 - B601 (owner 16 Dec): dense fields, green main buttons, low fold headers and fold memory for every tree the app builds. <- main.py:app_main, main.py:desk_hosts_refresh, main.py:refresh_mounted_data_sections, main.py:render_page
- def _remember:1083
- def screen_hold:1092 - B601 (owner 16 Dec): no screen repaint while text is selected (up to 2 min) or during a scroll and 3 s after it. <- main.py:app_main, main.py:conn_tick, main.py:deferred_desk_repaint, main.py:desk_hosts_refresh
- def deferred_desk_repaint:1097
- def copying:1104 <- main.py:app_main, main.py:build, main.py:closed_row, main.py:conn_strip
- def selection_changed:1106
- def copy_selected:1119
- def copy_colors:1128 <- main.py:app_main, main.py:build, main.py:page_copy_text, main.py:report_screen_lines
- def page_copy_text:1129 - B731: the whole of page i as text, every folded part too, from what the phone holds; runs on a worker thread and asks the server nothing.
- def copy_whole_page:1138
- def remembered_fold:1148 <- main.py:app_main, main.py:build, main.py:fold, main.py:reports
- def on_change:1151 <- main.py:app_main, main.py:changed, main.py:data_source_panel, main.py:undo_setting
- def unavailable:1156 <- main.py:app_main, main.py:scan_market
- def dhan_offline:1157 <- main.py:app_main, main.py:fill_watch, main.py:price_color, main.py:quote_caption
- def hist_close_for_display:1161 - B242: last completed HIST close (1m, then 3m/5m) as (price label, status) or None. <- main.py:app_main, main.py:quote_price, main.py:watch_price_and_status
- def quote_price:1175 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:option_chain_preview
- def watch_price_and_status:1187 - Keep LTP and historical close distinct across SSK-only closed sessions. <- main.py:app_main, main.py:build, main.py:fill_watch, main.py:report_screen_lines
- def quote_change:1212 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:watch_visible_tick
- def price_color:1216 <- main.py:app_main, main.py:charts, main.py:fill_watch, main.py:tiny_chart
- def tiny_chart:1220 <- main.py:app_main, main.py:chart_candles, main.py:charts
- def overlay_dots:1230 - Filter lines for one symbol (B252): same scanner_engine maths; shared by Chart tab and Home mini-chart. <- main.py:app_main, main.py:chart_candles, main.py:dashboard_mini_candles
- def dots:1238 <- main.py:app_main, main.py:overlay_dots
- def sma:1247 <- main.py:app_main, main.py:overlay_dots
- def dashboard_mini_candles:1258 <- main.py:app_main, main.py:paper_trading_center
- def help_status:1294 <- main.py:app_main, main.py:show_help
- def show_help:1323 <- main.py:app_main, main.py:decorate_help, main.py:section
- def close_help:1335 <- main.py:app_main, main.py:show_help
- def help_fields:1338 - B663: (label, field) of every input inside a card, for the heading's ⓘ. <- main.py:app_main, main.py:section
- def section:1353 <- main.py:app_main, main.py:auto_bot_card, main.py:build, main.py:capital_card
- def decorate_help:1356 <- main.py:app_main, main.py:render_page
- def publish_five_engine_5m:1408 - Mirror the existing verified/WAIT 5m publisher without provider I/O. <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:refresh_shared_analysis
- def publish_five_engine_historical:1417 - Store exact-frame completed Dhan votes as HIST, never LIVE. <- main.py:app_main, main.py:ensure_cached_historical_engine_publish, main.py:prepare_watch_three_minute_signal, main.py:scan_market
- def read_five_engine_context:1440 - Never reuse another timeframe, symbol or provider generation. <- main.py:app_main, main.py:canonical_live_final_note, main.py:ensure_cached_historical_engine_publish, main.py:filter_five_diagnostic_panel
- def refresh_directional_vote_components:1450 <- main.py:app_main, main.py:publish_five_engine_5m, main.py:refresh_selected_options, main.py:roster_load_option_chain
- def live_voting_gate_report:1485 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def signal_percentages:1490 <- main.py:app_main, main.py:compact_five_engine_watch, main.py:compact_watch_signal, main.py:ensure_cached_historical_engine_publish
- def vote_display:1511 <- main.py:app_main, main.py:compact_watch_signal, main.py:historical_vote_bar, main.py:scan_market
- def strength_widget:1534 <- main.py:app_main, main.py:super_five_card
- def mark_ranking_historical:1550 <- main.py:app_main, main.py:filter_mode_changed, main.py:import_backup, main.py:store_filters
- def dashboard_index_set:1554
- def dashboard_tool_open:1557
- def open_candidate_chart:1563 <- main.py:app_main, main.py:super_five_card
- def risk_overview:1568
- def component_status:1576 <- main.py:app_main, main.py:data_overview, main.py:help_status
- def stamp:1587 <- main.py:app_main, main.py:component_status
- def retry_selected_data:1590
- def data_overview:1595 <- main.py:app_main, main.py:v3_live_building_panel
- def news_event_overview:1683
- def audit_context:1710 <- main.py:app_main, main.py:current_filter_coverage, main.py:filter_coverage_panel, main.py:record_analysis
- def record_analysis:1714 <- main.py:app_main, main.py:display_analysis, main.py:rank_one, main.py:refresh_market
- def filter_coverage_panel:1722 <- main.py:app_main, main.py:central_filter_settings
- def copy_audit:1735
- def display_analysis:1750 <- main.py:app_main, main.py:trigger_scan
- def historical_indicator_result:1792 <- main.py:app_main, main.py:ensure_cached_historical_engine_publish, main.py:historical_vote_agreement
- def prewarm_index_historical_indicator:1824 - Prepare the same completed 1m HIST result before index UI refresh. <- main.py:app_main, main.py:dhan_index_candle_poll
- def compute:1841 <- filter18.py:Filter18Lock, filter18.py:update
- def prewarm_equity_historical_indicator:1902 <- main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:rank_one, main.py:refresh_market
- def compute:1941 <- filter18.py:Filter18Lock, filter18.py:update
- def historical_vote_agreement:2009 - Completed exact-timeframe Dhan votes; historical never equals live. <- main.py:app_main, main.py:dashboard_hist_agreement, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def historical_vote_bar:2041
- def publish_partial_ranking:2046 <- main.py:app_main, main.py:provider_changed, main.py:rank_one, main.py:refresh_market
- def refresh_superfive_news:2094 <- main.py:app_main, main.py:doctor_run_action
- def super_five_minute_refresh:2127
- def roster:2166 <- main.py:app_main, main.py:capture, main.py:policy, main.py:super_five_minute_refresh
- def policy:2168 <- main.py:app_main, main.py:super_five_minute_refresh, report_screens.py:lines
- def capture:2172 <- main.py:app_main, main.py:super_five_minute_refresh
- def revision:2180 <- main.py:app_main, main.py:super_five_minute_refresh, preference_store.py:load_preferences
- def historical_five_minute_technical:2238 - Only saved exact-5m Dhan votes; historical display, never LIVE. <- main.py:app_main, main.py:five_engine_chips, main.py:five_engine_summary
- def historical_option_summary:2252 <- main.py:app_main, main.py:enrich_context_filter_rows, main.py:five_engine_summary, main.py:scanner_historical_final_vote
- def five_engine_summary:2260 <- main.py:app_main, main.py:scanner_content, main.py:super_five_card
- def ensure_cached_historical_engine_publish:2403 - Publish a validated exact-frame HIST snapshot from existing cache. <- main.py:app_main, main.py:five_engine_chips
- def cached_historical_final_replay:2465 <- main.py:app_main, main.py:scanner_historical_final_vote
- def canonical_live_final_note:2502 - One LIVE final-result contract for all V3 screens, never HIST replay. <- main.py:app_main, main.py:fill_watch, main.py:scanner_content, main.py:super_five_card
- def scanner_historical_final_vote:2525 - Display one read-only HIST policy across all four V3 surfaces. <- main.py:app_main, main.py:fill_watch, main.py:scanner_content, main.py:super_five_card
- def bot_box_chips:2562 - B547 (owner 12 Dec): the boxes exactly as the BOT votes with them - all from the server box table (V box vote, FV filter vote, S shadow). <- main.py:app_main, main.py:five_engine_chips
- def chip:2566 <- crypto_one.py:OnePanel, crypto_one.py:paint, delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row
- def five_engine_chips:2612 - Five independent evidence slots; percentages only when justified. <- main.py:app_main, main.py:board_details, main.py:fill_watch, main.py:paper_trading_center
- def super_five_card:2824
- def persist_current_ranking:2894 <- main.py:app_main, main.py:refresh_market, main.py:retry_failed_symbol
- def historical_row:2902 <- main.py:app_main, main.py:persist_current_ranking
- def retry_failed_symbol:2916
- def retry_owner_current:2920 <- main.py:app_main, main.py:retry_failed_symbol
- def dashboard_hist_agreement:2948
- def doctor_flag_cells:2978 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_run_action
- def doctor_missing_hist_symbols:2986 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest
- def doctor_collect_findings:3001 <- main.py:app_main, main.py:doctor_auto_repair_poll, main.py:doctor_run_safe_repairs
- def doctor_news_ok:3046 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest
- def doctor_retest:3056 <- main.py:app_main, main.py:approve_pending, main.py:doctor_run_safe_repairs, main.py:repair_board
- def doctor_run_action:3075 <- main.py:app_main, main.py:approve_pending, main.py:doctor_run_safe_repairs, main.py:repair_board
- def doctor_scrub:3102 <- main.py:app_main, main.py:doctor_research_errors
- def doctor_search_titles:3108
- def doctor_research_errors:3115 - Unknown recorded errors -> public web search of the scrubbed error TYPE only. Suggestions are <- main.py:app_main, main.py:doctor_run_safe_repairs
- def srv_table_summary:3134 - B265: what the phone received from the server box table and price lane (for the Doctor report). <- main.py:app_main, main.py:doctor_server_overview
- def doctor_server_overview:3147 - B256: server-side box facts inside EVERY Doctor (Master too), so one report is enough. <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_extra_report:3167 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_run_safe_repairs:3177 <- main.py:app_main, main.py:doctor_auto_repair_poll, main.py:doctor_fix_run, main.py:go
- def doctor_auto_repair_poll:3218
- def repair_board:3233
- def show_logs:3238
- def repair_now:3245
- def safe_repair_all:3266
- def run:3267 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def toggle_auto_repair:3275
- def toggle_ask_major:3281
- def approve_pending:3283
- def run:3284 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def update_repair_board:3304 <- main.py:app_main, main.py:approve_pending, main.py:repair_board, main.py:repair_now
- def server_away_section:3322 - B246: what the Oracle server saw/did while the phone was away (read-only). <- main.py:app_main, main.py:reports
- def crypto_one_section:3362 - B727 (owner 30 Dec 20:23): the one crypto page (paper and Demo). <- main.py:app_main
- def dashboard:3377
- def _watch_scrolled:3435
- def store_watch:3443 <- main.py:app_main, main.py:remove_stock, main.py:restore_default_watch, main.py:validate_and_add
- def all_watch_symbols:3446 <- main.py:add_watch, main.py:app_main, main.py:build, main.py:check_clone_v2_connection
- def watch_symbol_owner:3448 <- main.py:add_watch, main.py:app_main, main.py:validate_and_add
- def configured_scan_symbols:3451 <- main.py:app_main, main.py:current_filter_coverage, main.py:refresh_market
- def selection_symbols:3456 <- main.py:app_main, main.py:fetch_futures_context, main.py:search_symbols, main.py:symbol_search
- def sync_symbol_choices:3458 <- main.py:add_option_symbol, main.py:app_main, main.py:validate_and_add
- def symbol_search:3463 <- main.py:app_main, main.py:options, main.py:scanner_controls
- def search_symbols:3465
- def change_watch:3472 <- main.py:app_main, main.py:watchlist
- def validate_and_add:3478
- def add_watch:3528
- def set_filter:3545 <- main.py:app_main, main.py:watchlist
- def open_stock:3548 <- main.py:app_main, main.py:fill_watch, main.py:pick_open_ticket, main.py:pool_board_view
- def restore_default_watch:3565
- def ask_remove_stock:3575 <- main.py:app_main, main.py:fill_watch
- def _close:3576 <- crypto_engine.py:Engine, crypto_engine.py:apply_one, crypto_engine.py:pol_press, crypto_engine.py:step_filter
- def _yes:3578
- def remove_stock:3584 <- main.py:_yes, main.py:app_main, main.py:ask_remove_stock
- def compact_watch_signal:3591 <- main.py:app_main, main.py:fill_watch, main.py:watch_visible_tick
- def compact_five_engine_watch:3597
- def format_pass_seconds:3611 <- main.py:app_main, main.py:super_five_card, main.py:watch_candle_fresh_label
- def watch_candle_fresh_label:3617 - Separate from the LTP counter: how many selected shares hold a recent completed 1m candle. <- main.py:app_main, main.py:watch_visible_tick
- def server_lean:3656 - B316: (bias, percent) for a share from the server: scanner table 5m row first, else the average of the server boxes T/C/M/O that carry B/S numbers; None when th <- main.py:app_main, main.py:fill_watch, main.py:scanner_verdict_card, main.py:server_badge
- def undecided_text:3686 - B672: what an undecided share says - "• बराबर 50%" on a tie, "• 3/4 डेटा" while a box is empty. <- main.py:app_main, main.py:scanner_verdict_card, main.py:server_badge, main.py:watch_box_line
- def side_pill:3692 - B665: the one direction badge of the watchlist cards and the Home pool board: ▲ तेज़ी 76% teal, ▼ मंदी 80% violet, anything undecided plain. <- main.py:app_main, main.py:pool_board_view, main.py:server_badge
- def server_badge:3702 <- main.py:app_main, main.py:fill_watch
- def server_bar:3708 <- main.py:app_main, main.py:fill_watch, main.py:scanner_verdict_card
- def move_hist_block:3719 - B492: compact move history in the watchlist card: per day the biggest rise / fall inside any 30 minutes (the journal's winning window is 5-30 min), when it star <- main.py:app_main, main.py:board_details, main.py:fill_watch, main.py:watch_body
- def tile:3729 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:dash_tiles
- def tile2:3733 <- main.py:app_main, main.py:move_hist_block
- def _more:3751
- def watch_moves:3768 - B663: the closed card's history - the newest 5 days, each with the day's high and low in % of the open. <- main.py:app_main, main.py:board_details, main.py:watch_body
- def cell:3774 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:run_box, delta_rules_page.py:table
- def watch_box_line:3782 - B663: the four counted boxes on one line - only the stronger side of each - and how many are filled. <- main.py:app_main, main.py:pool_board_view, main.py:watch_boxes
- def board_flip:3798
- def board_details:3801 - B671: a share in the board keeps what its card in the list had: 5 days of moves, its trades, and "पूरा" with the rest. <- main.py:app_main, main.py:pool_board_view
- def watch_trades_line:3805 <- main.py:app_main, main.py:board_details, main.py:watch_body
- def watch_boxes:3812 <- main.py:app_main, main.py:fill_watch, main.py:watch_flip, main.py:watch_visible_tick
- def watch_body:3814 - The part of a card under its name line: 3 short lines, or everything the card had before (closing row, 30-minute counts, M / S boxes, A / B, reasons, price age) <- main.py:app_main, main.py:fill_watch, main.py:watch_flip
- def watch_flip:3819
- def watch_agree_key:3830
- def share_count:3835 <- main.py:app_main, main.py:super_five_card, main.py:update_broker_info
- def watch_chip_counts:3838 <- main.py:app_main, main.py:watchlist
- def watch_pool_board:3847 - B442: the server pool board (3 indices + chosen shares + the other shares in batches); {} until the first server cards arrive. <- main.py:app_main, main.py:watch_pool_names
- def watch_pool_names:3854 <- main.py:app_main, main.py:fill_watch
- def watch_board_data:3859 - B671: the board on top of the Watchlist - the server's, or the last one that came (its prices then read old / closed), so no name jumps between <- main.py:app_main, main.py:build, main.py:watch_board_names, main.py:watch_index_board
- def watch_board_names:3870 - B671 (owner 23 Dec "BSE डबल हो गया"): the names the board really shows; the list below leaves them out. <- main.py:app_main, main.py:build, main.py:fill_watch, main.py:watch_chip_counts
- def watch_home_text:3876 - The line on Home that opens the Watchlist, with the same split as the page itself.
- def watch_vote_coverage:3881 - B547 (owner 12 Dec): are all 54 names (3 indices + the watchlist shares) joined to their OWN server row, and which cannot get a bot vote and why. <- main.py:app_main, main.py:fill_watch
- def flip:3901 <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:paint_demo, crypto_one.py:pick_open
- def watch_fold_tile:3913 <- main.py:app_main, main.py:fill_watch
- def toggle:3919
- def fill_watch:3935 <- main.py:_more, main.py:app_main, main.py:clear_watch_search, main.py:flip
- def watch_open_all:4050
- def clear_watch_search:4053
- def refresh_watch_batch:4069 <- main.py:app_main, main.py:dhan_quote_poll, main.py:refresh_after_resume, main.py:refresh_all_dhan_quotes
- def refresh_dhan_index_quotes:4220 - One serialized three-index cycle, independently throttled from equity snapshots. <- main.py:app_main, main.py:dhan_index_candle_poll, main.py:dhan_index_poll, main.py:refresh_after_resume
- def watch_hist_budget_wait_seconds:4408 <- main.py:app_main, main.py:continue_closed_watch_history, main.py:inspect, main.py:master_diagnostic_panel
- def resume_interrupted_closed_watch_history:4423 <- main.py:app_main, main.py:closed_hist_prime_poll
- def continue_closed_watch_history:4444
- def refresh_all_dhan_quotes:4550 <- main.py:app_main, main.py:check_again, main.py:dhan_quote_poll, main.py:doctor_run_action
- def dhan_quote_poll:4627
- def watch_cell_age_flags:4694 <- main.py:app_main, main.py:watch_visible_tick
- def watch_assessment_expired:4714 <- main.py:app_main, main.py:watch_visible_tick
- def watch_visible_tick:4724
- def tick_owner_current:4758 <- main.py:app_main, main.py:watch_visible_tick
- def filtered_member:4825 <- main.py:app_main, main.py:watch_visible_tick
- def watchlist:4948
- def persist_chart_settings:4989 <- main.py:app_main, main.py:chart_selection_changed, main.py:chart_style_apply, main.py:charts
- def choose_chart_tab:4999 <- main.py:app_main, main.py:charts
- def chart_selection_changed:5004
- def chart_style_apply:5011
- def chart_snapshot:5017 <- main.py:app_main, main.py:chart_analysis_panel, main.py:chart_candles, main.py:chart_filter_evidence
- def chart_sym_filters:5019 - Per-symbol chart filter memory (owner 28 Nov): NIFTY keeps its own, HDFCBANK its own, etc. <- main.py:app_main, main.py:chart_candles, main.py:chart_filter_panel_at, main.py:chart_toggle_filter
- def chart_toggle_filter:5025 <- main.py:app_main, main.py:chart_filter_panel_at
- def chart_filter_panel:5031 <- main.py:app_main, main.py:charts
- def chart_filter_panel_at:5033 - All 18 filters as chips for THIS symbol + engine verdict badges (same scanner_engine calculation). <- main.py:app_main, main.py:chart_filter_panel
- def chart_show_ohlc:5056 <- main.py:app_main, main.py:chart_candles
- def chart_set_bars:5063 <- main.py:app_main, main.py:chart_candles
- def chart_candles:5065 <- main.py:app_main, main.py:charts
- def drawing_action:5127 <- main.py:app_main, main.py:charts
- def open_positions:5140 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:auto_position, clone_v2_gateway.py:auto_px_src
- def trade_history:5142 <- main.py:app_main, main.py:chart_paper_trade, main.py:dashboard_positions, main.py:exit_paper
- def position_pnl:5144 <- main.py:app_main, main.py:chart_position_text, main.py:dashboard_positions
- def exit_paper:5155 <- main.py:app_main, main.py:chart_paper_trade, main.py:dashboard_positions
- def chart_paper_trade:5176
- def chart_position_text:5226
- def dashboard_positions:5231
- def chart_analysis_panel:5246 <- main.py:app_main, main.py:charts
- def fmt:5251 <- auto_bot.py:night_lines, main.py:app_main, main.py:chart_analysis_panel
- def chart_filter_evidence:5257 <- main.py:app_main, main.py:charts
- def charts:5290
- def resample_bars:5357 - B316: build N-minute candles from the server's 1m candles (phone never asks Dhan for a chart). Bars are [ts,o,h,l,c,v]. <- main.py:app_main, main.py:load_chart
- def load_chart:5370 <- main.py:app_main, main.py:visible_chart_poll
- def visible_chart_poll:5432
- def load_comparison:5441
- def monthly_expiry:5471 <- main.py:app_main, main.py:option_dates
- def option_dates:5476 <- main.py:app_main, main.py:preview_expiries
- def eligible:5479 <- main.py:app_main, main.py:option_dates
- def refresh_option_expiry:5498 <- main.py:add_option_symbol, main.py:app_main, main.py:import_backup, main.py:open_matching_scanner_options
- def add_option_symbol:5517
- def choose_option_tab:5536
- def choose_strategy:5540
- def tk_editing:5552 <- main.py:app_main, main.py:handler, main.py:option_pair_changed, main.py:tk_changed
- def strike_who:5554 <- main.py:app_main, main.py:option_pair_changed, main.py:ticket_pick
- def option_pair_changed:5556
- def option_paper_action:5564
- def tk_ref:5593 - B303: with a waiting price every maths (SL %, target, averaging) is worked from THAT price, else from the live premium. <- main.py:app_main, main.py:ticket_server_open, main.py:tk_autofill, main.py:tk_recalc
- def tk_recalc:5601 <- main.py:app_main, main.py:handler, main.py:pick_open_ticket, main.py:run
- def tk_srv_preview:5673 - B250: the server's own engine maths is the source of truth; the phone's is an estimate.
- def tk_autofill:5711 - B308: fills waiting price, avg 1/2 (price+lots), SL and target by itself; every box stays editable. <- main.py:app_main, main.py:handler, main.py:run, main.py:ticket_pick
- def _fv:5715 <- main.py:app_main, main.py:tk_autofill, main.py:tk_rewait
- def untouched:5722 <- main.py:app_main, main.py:tk_autofill
- def tk_rewait:5779 - B356 (owner 03 Dec): when the owner types his OWN waiting price, the averaging levels, SL, target and lots are re-worked around THAT price <- main.py:app_main, main.py:handler, main.py:tk_changed
- def _fv:5782 <- main.py:app_main, main.py:tk_autofill, main.py:tk_rewait
- def _f_is_sl_user:5818 <- main.py:app_main, main.py:handler, main.py:tk_changed
- def tk_changed:5821 <- main.py:app_main
- def handler:5822 <- server.py:create_app, server.py:guarded, server.py:history_singleflight
- def ticket_pick:5841 - Row tap: fill strike/contract/premium; SL default 4%, target left for the owner. <- main.py:_go, main.py:_tap, main.py:app_main, main.py:option_chain_preview
- def strike_follow_now:5864 - B684 (the BSE ticket kept another name's strike, 24 Dec): when the name or the expiry changes, the strike, its price and the levels made
- def ticket_expiry:5879 <- main.py:app_main, main.py:ticket_card
- def ticket_expiry_date:5882 <- main.py:_chip, main.py:app_main, main.py:option_chain_preview
- def tk_rebase_from_server:5887 - B368 (owner 03 Dec): the ticket's premium comes from the chain, which can be minutes old; the server fills at its LIVE premium and refuses levels that no longer <- main.py:app_main, main.py:ticket_server_open
- def ticket_server_open:5905
- def ticket_place:5965
- def ticket_card:5967
- def sidebtn:5969
- def option_chart_context:6005 <- main.py:app_main, main.py:load_option_history
- def load_option_history:6007
- def option_chart_panel:6015
- def quote_caption:6025 <- main.py:app_main, main.py:charts, main.py:component_status, main.py:data_source_panel
- def data_source_panel:6041
- def changed:6044
- def server_chain_apply:6060 - B310: for the nearest expiry the phone reads the chain the SERVER already holds (the runner refreshes the viewed chain every <- main.py:app_main, main.py:refresh_selected_options
- def refresh_selected_options:6100 <- main.py:app_main, main.py:option_poll, main.py:refresh_after_resume, main.py:replay_latest_option_selection
- def server_chain_retry:6129
- def replay_latest_option_selection:6252
- def option_poll:6257
- def top5_option_poll:6286 - Paced, read-only option-chain refresh for Super Five candidates (J3).
- def chain_age:6317 <- main.py:app_main, main.py:top5_option_poll
- def roster_chain_age:6359 <- main.py:app_main, main.py:doctor_collect_findings, main.py:doctor_retest, main.py:doctor_timers
- def roster_load_option_chain:6366 - One paced read-only chain load for any verified underlying; True when cached. <- main.py:app_main, main.py:doctor_run_action, main.py:roster_option_poll
- def roster_option_candidates:6429 <- main.py:app_main, main.py:doctor_timers, main.py:roster_option_poll
- def add:6431 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
- def roster_option_poll:6440
- def selected_option_rows:6485 <- main.py:app_main, main.py:component_status, main.py:help_status, main.py:option_chain_preview
- def option_metrics:6494
- def cnum:6515 - Compact Indian units for a crowded chain: 1.09Cr / 29.2L / 5.4K. <- main.py:app_main, main.py:oi_change, main.py:option_chain_preview, main.py:value
- def option_chain_preview:6524 <- main.py:app_main, main.py:options
- def _fl:6571 <- main.py:_go, main.py:_tap, main.py:app_main, main.py:option_chain_preview
- def _cell:6585 <- main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def _t:6588 - B663 (12 सुधार): 12.5 for figures, 11+ for the %, one step up / down with the app's S/M/L/XL choice; a figure too wide for its column shrinks just enough to fit <- main.py:_chip, main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def value:6595 <- main.py:app_main, main.py:option_chain_preview, momentum_paper.py:day_job, momentum_paper.py:fill
- def oi_change:6600 <- main.py:app_main, main.py:oi_cell, main.py:option_chain_preview
- def oi_cell:6608 <- main.py:app_main, main.py:option_chain_preview
- def _tap:6623 <- main.py:app_main, main.py:option_chain_preview
- def _go:6626
- def _chip:6660 <- main.py:app_main, main.py:option_chain_preview
- def cell_value:6696 <- main.py:app_main, main.py:option_chain_preview
- def market_state_chip:6723
- def pick_chain_index:6731 <- main.py:app_main, main.py:open_stock
- def ab_strip_set:6739 - B713: one line kept for good: it went on saying "on" after the bot was switched off, until the page was opened again <- main.py:ab_paint_status, main.py:app_main, main.py:options
- def options:6744
- def set_opt_mode:6749 <- main.py:app_main, main.py:mode_btn, main.py:options
- def run:6750 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def mode_btn:6754 <- main.py:app_main, main.py:options
- def ssk_store_read_async:6795 <- main.py:app_main, main.py:ssk_auto_login
- def ssk_store_write_async:6806 <- main.py:app_main, main.py:check_clone_v2_connection
- def pin_connect:6820 - mobile + PIN -> server gives a revocable session key (the SSK never comes to the phone); then the normal connect runs with it. <- main.py:app_main, main.py:pin_create_run, main.py:pin_login_run
- def pin_login_run:6831
- def pin_create_run:6840 - First time (or reset): needs the SSK typed above + mobile + a new PIN; then signs in with the PIN so the SSK is not kept.
- def update_broker_info:6866 <- main.py:app_main
- def revoke_and_clear:6884
- def clear_broker_credentials:6900
- def pairing_diagnostic:6902 <- main.py:app_main, main.py:start_dhan_authorization
- def connect_angel:6907
- def start_dhan_authorization:6913
- def check_existing_token:6931
- def request_consent:6947
- def open_dhan_authorization:6984
- def start_clone_dhan_browser_login:6986
- def open_clone_dhan_browser_login:7017
- def redeem_clone_code:7023
- def fmt_seen:7039 <- main.py:app_main, main.py:devices_refresh, main.py:pin_sessions_refresh
- def devices_refresh:7043 <- main.py:app_main, main.py:remove, main.py:toggle
- def toggle:7050
- def remove:7052 <- brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_v2_gateway.py:create_app, clone_v2_gateway.py:slow_guard
- def add_device_dialog:7061
- def make:7064 <- night_five.py:evening, page_copy.py:crypto, page_copy.py:part
- def pin_sessions_refresh:7074 <- main.py:app_main, main.py:out
- def out:7082 <- delta_rules.py:Rules, delta_rules.py:close
- def pset_load:7099
- def pset_save:7106
- def paper_settings_card:7114 <- main.py:app_main, main.py:settings
- def ab_mark_dirty:7135
- def ab_mark_switch:7138
- def ab_paint_status:7149 <- main.py:ab_load, main.py:ab_save, main.py:app_main
- def _tog:7168
- def ab_load:7174
- def ab_fill:7192 <- main.py:ab_load, main.py:ab_name_changed, main.py:ab_save, main.py:app_main
- def ab_name_changed:7197
- def ab_save:7202
- def ab_refresh_due:7223 <- main.py:app_main, main.py:auto_bot_card, main.py:names_rows, main.py:options
- def auto_bot_card:7226 <- main.py:app_main, main.py:options
- def device_control_section:7235 <- main.py:app_main, main.py:settings
- def check_clone_v2_connection:7244 <- main.py:app_main, main.py:pin_connect, main.py:redeem_clone_code, main.py:ssk_auto_login
- def check_clone_v2_gateway:7369
- def disconnect_clone_v2_gateway:7372
- def closed_session_index_snapshot:7385 <- main.py:app_main, main.py:dhan_quote_poll, main.py:doctor_run_action
- def check_clone_v2_market_quotes:7420
- def check_clone_v2_market:7452
- def matching_futures_context_for_symbol:7460 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:inspect_active
- def fetch_futures_context:7468
- def fetch_futures_context_tap:7513
- def explain_broker_connection:7516
- def preview_expiries:7554 <- main.py:app_main, main.py:update_expiry
- def update_expiry:7559 <- main.py:app_main, main.py:import_backup
- def bot_values:7618 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot, main.py:paper_run
- def check_trade_risk:7638 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:calculate_bot, main.py:chart_paper_trade
- def calculate_bot:7640
- def paper_day:7649 <- main.py:app_main, main.py:paper_risk_ledger
- def paper_risk_ledger:7651 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:chart_paper_trade, main.py:exit_paper
- def bot_paper_action:7674 <- main.py:app_main, main.py:check_paper_protection, main.py:paper_run, main.py:paper_tick
- def bot_paper_action_locked:7679 <- main.py:app_main, main.py:bot_paper_action
- def paper_trade:7764
- def validate_field:7806 <- main.py:app_main, main.py:bot_paper_action_locked, main.py:chart_paper_trade, main.py:check_paper_protection
- def save_control:7822 <- main.py:app_main, main.py:bind_saved, main.py:changed, main.py:legacy_save_settings
- def save_page:7835 <- main.py:app_main, main.py:save_footer, main.py:save_settings
- def belongs:7836 <- main.py:app_main, main.py:save_page
- def save_footer:7847
- def save_settings:7849
- def legacy_save_settings:7851
- def choose_settings_tab:7860
- def help_box:7863 <- main.py:app_main, main.py:scanner_content
- def check_paper_protection:7865
- def protection_clock:7886
- def paper_run:7900 <- main.py:app_main, main.py:paper_control_card
- def paper_tick:7913 <- main.py:app_main, main.py:timed_paper_tick
- def timed_paper_action:7968 <- main.py:app_main, main.py:paper_trading_center
- def timed_paper_tick:7975
- def paper_control_card:7982 <- main.py:app_main, main.py:paper_trading_center
- def paper_journal_card:7984 <- main.py:app_main, main.py:paper_trading_center
- def paper_bot_config_controls:7989 <- main.py:app_main, main.py:save_active_paper_slot, main.py:switch_paper_bot
- def save_active_paper_slot:8005 <- main.py:_save_profile_change, main.py:app_main, main.py:bot_paper_action_locked, main.py:paper_profit_preset
- def switch_paper_bot:8009
- def paper_profit_preset:8037 <- main.py:app_main, main.py:paper_trading_center
- def paper_dhan_reference:8046 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, main.py:paper_trading_center
- def paper_mark_pnl_preview:8060 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, main.py:paper_trading_center
- def paper_trading_center:8077
- def undo_setting:8149
- def backup_payload:8165 <- main.py:app_main, main.py:export_backup
- def export_backup:8181 <- main.py:app_main, main.py:copy_backup
- def copy_backup:8185
- def import_backup:8190
- def display_setting_time:8254
- def filter_five_diagnostic_panel:8260 - Read-only error inspector for selected Scanner filters and T/C/N/F/O. <- main.py:app_main, main.py:v3_live_building_panel
- def inspect:8268 <- dhan_renewal_inspect.py:main
- def master_diagnostic_panel:8759 - One-cache-capture master report across independent feature segments. <- main.py:app_main, main.py:doctor_collect_reports, main.py:v3_live_building_panel
- def inspect:8774 <- dhan_renewal_inspect.py:main
- def quote_ok:8783 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel, morning_pick.py:MorningBot
- def adapter_row:9133 <- main.py:app_main, main.py:inspect, main.py:master_diagnostic_panel
- def inspect_active:9381
- def cached_price:9389 <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def v3_live_building_panel:9586
- def check_again:9596
- def run_cached_test:9656
- def diagnostic_owner_current:9670 <- main.py:app_main, main.py:input_current, main.py:run_cached_test, main.py:v3_live_building_panel
- def input_current:9687 <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:run_cached_test
- def settings:9877
- def _set_scale:9881 <- main.py:app_main, main.py:settings
- def store_filters:9990 <- main.py:add_filter_slot, main.py:app_main, main.py:remove_added_filter, main.py:reset_default_filters
- def filter_availability:10002 <- main.py:add_filter_slot, main.py:app_main
- def remove_added_filter:10011 <- main.py:app_main, main.py:central_filter_settings, main.py:filter_checkbox_changed, main.py:filter_edit
- def add_filter_slot:10022 <- main.py:app_main, main.py:central_filter_settings, main.py:filter_checkbox_changed, main.py:filter_edit
- def tradingview_url:10055 <- main.py:app_main, main.py:scanner_compact_chart
- def lightweight_payload:10067 <- main.py:app_main, main.py:push_chart_data, main.py:scan_market, main.py:tradingview_widget_html
- def tradingview_widget_html:10078 <- main.py:app_main, main.py:sync_visible_chart, main.py:tv_load_widget
- def tv_set_status:10138 <- main.py:app_main, main.py:chart_console, main.py:push_chart_data, main.py:scan_market
- def tv_load_widget:10145 <- main.py:app_main, main.py:sync_visible_chart
- def push_chart_data:10202 <- main.py:app_main, main.py:chart_console, main.py:sync_visible_chart, main.py:tv_load_widget
- def tv_started:10221
- def tv_ended:10225
- def chart_console:10232
- def tv_error:10251
- def tv_retry:10258
- def chart_provider_change:10267
- def reset_default_filters:10275
- def filter_checkbox_changed:10281
- def filter_edit:10287 <- main.py:app_main, main.py:central_filter_settings
- def refresh_scan_age:10299 <- main.py:app_main, main.py:auto_scan_changed, main.py:auto_scan_loop, main.py:publish_selected_result
- def scan_age_clock:10317
- def auto_scan_changed:10324
- def refresh_cached_scanner_signal:10335
- def shared_history:10364 - Newest verified-source *matching timeframe* candle series, never LTP age. <- main.py:app_main, main.py:capture, main.py:continue_closed_watch_history, main.py:dhan_index_candle_poll
- def revision_order:10515
- def server_watch_signal:10528 - B386 (owner 03 Dec 17:04): while an order is running the phone must not redo 51 names of analysis. When the server's scanner table is fresh the <- main.py:app_main, main.py:prepare_watch_three_minute_signal, main.py:watch_three_minute_signal
- def watch_three_minute_signal:10538 - Use matching 1m Dhan history; retain prior HIST votes on transient gaps. <- main.py:app_main, main.py:compact_five_engine_watch, main.py:fill_watch, main.py:five_engine_chips
- def historical_or_wait:10547 <- main.py:app_main, main.py:watch_three_minute_signal
- def watch_three_minute_worker_input:10579 <- main.py:app_main, main.py:prepare_watch_three_minute_signal
- def compute_watch_three_minute_worker:10592
- def prepare_watch_three_minute_signal:10598 <- main.py:app_main, main.py:watch_all_local_analysis, main.py:watch_visible_tick
- def watch_all_local_analysis:10634
- def remember_candle_failure:10653 <- main.py:app_main, main.py:dhan_index_candle_poll, main.py:load_one, main.py:refresh_market
- def current_filter_coverage:10668 <- main.py:app_main, main.py:data_overview
- def clear_scan_failure:10671 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:scan_market
- def selected_presentation:10685 <- main.py:app_main, main.py:publish_selected_result, main.py:shared_filter_report
- def publish_selected_result:10699 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:trigger_scan
- def refresh_shared_analysis:10710 <- main.py:app_main, main.py:load_one, main.py:refresh_market, main.py:scan_market
- def shared_owner_current:10731 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:shared_symbol_current
- def shared_symbol_current:10735 <- main.py:app_main, main.py:refresh_shared_analysis
- def matching_option_context_for_symbol:10811 - Use exact-generation and underlying option evidence, never another symbol. <- main.py:app_main, main.py:enrich_context_filter_rows, main.py:filter_five_diagnostic_panel, main.py:five_engine_chips
- def enrich_context_filter_rows:10866 <- main.py:app_main, main.py:filter_five_diagnostic_panel, main.py:inspect, main.py:master_diagnostic_panel
- def shared_filter_report:10909 <- main.py:app_main, main.py:publish_selected_result
- def sync_visible_chart:10927 <- main.py:app_main, main.py:scanner_fast_signal_loop
- def _table_fresh_safe:10986 <- main.py:app_main, main.py:scanner_fast_signal_loop
- def scanner_fast_signal_loop:10989
- def auto_scan_loop:11005
- def scan_closed_auto_hist:11059
- def trigger_scan:11080 <- main.py:add_filter_slot, main.py:app_main, main.py:choose_timeframe, main.py:filter_mode_changed
- def refresh_scan_boxes:11129 <- main.py:app_main, main.py:scan_market, main.py:scanner_content, main.py:shared_filter_report
- def scan_num:11141 <- main.py:app_main, main.py:scan_market
- def scanner_chart_toggle:11146
- def filter_mode_changed:11151
- def filter_mode_control:11162 <- main.py:app_main, main.py:central_filter_settings
- def scanner_chart_filter:11167
- def scanner_chart_style_change:11175
- def choose_timeframe:11180 <- main.py:app_main, main.py:scanner_compact_chart
- def scanner_compact_chart:11184
- def ema_series:11265 <- main.py:app_main, main.py:scanner_compact_chart
- def open_matching_scanner_options:11280
- def scanner_option_context:11289 - Display cached Dhan option metrics without treating them as scanner votes.
- def scanner:11332
- def safe_scanner_widget:11343 <- main.py:app_main, main.py:scan_market, main.py:scanner_content
- def central_filter_settings:11350 <- main.py:app_main, main.py:scanner_controls
- def _tile:11354 <- main.py:app_main, main.py:central_filter_settings
- def filter_panel_changed:11393
- def open_filter_settings:11400
- def scanner_controls:11402 <- main.py:app_main, main.py:scanner_content
- def scanner_verdict_card:11425 - B316: Scanner top strip: chosen share, big green/red verdict with percentage and the green/red bar (server lean). <- main.py:app_main, main.py:scanner_content
- def scanner_content:11438 <- main.py:app_main, main.py:scanner
- def run_scan:11450
- def restart_latest_scan:11482
- def selected_fusion_owner:11490 <- main.py:app_main, main.py:owner, main.py:scan_market, main.py:selected_combined
- def selected_combined:11497 <- main.py:app_main, main.py:scan_market
- def owner:11505 <- main.py:app_main, main.py:selected_combined
- def scan_market:11518 <- main.py:app_main, main.py:auto_scan_loop, main.py:restart_latest_scan, main.py:retry_selected_data
- def ema:11642 <- chart_indicators.py:chart_indicators, crypto_engine.py:votes, main.py:app_main, main.py:scan_market
- def normal_cdf:11791 <- main.py:app_main, main.py:model, main.py:scan_market
- def model:11792 <- main.py:app_main, main.py:scan_market
- def bind_saved:11949 <- main.py:app_main
- def changed:11954
- def _save_profile_change:11983
- def provider_changed:11989 <- main.py:app_main, main.py:broker_changed, main.py:check_clone_v2_connection, main.py:disconnect_clone_v2_gateway
- def broker_changed:12026
- def source_change:12031
- def trade_title:12040 - B473 (owner 09 Dec): the deal's NAME is big and bold, with a green CE / red PE chip, so which deal it is shows at one glance. <- main.py:app_main, main.py:desk_positions_build, main.py:desk_trade_row, main.py:server_cards_view
- def lot_mark:12051 - B710: the 1-3-6 trade's lots and the losses before it, or None for every ordinary 1-lot trade. <- main.py:app_main, main.py:closed_row, main.py:lot_line
- def lot_chip:12055 - B710: "3 लॉट" = orange frame, "6 लॉट" = filled orange - never green / red (profit / loss) nor the CE / PE colours. <- main.py:app_main, main.py:closed_row, main.py:lot_line
- def lot_line:12060 - B710: one thin line under the name, only on a 3 / 6 lot trade. <- main.py:app_main, main.py:closed_row, main.py:desk_positions_build, main.py:desk_trade_row
- def rest_of:12064 <- main.py:app_main, main.py:desk_positions_build, main.py:desk_trade_row, main.py:waiting_block
- def desk_trade_row:12067 - B473: one deal = bold name + CE/PE chip, then the old detail line in its profit/loss colour. <- main.py:app_main, main.py:desk_orders_body
- def desk_text:12080 <- main.py:app_main, main.py:desk_alert_card
- def desk_old:12083 - B607 (owner 17 Dec): too old to show - except the copy saved on the phone, shown at app open with its time until fresh data comes. <- main.py:app_main, main.py:pool_board_rows, main.py:server_cards_view
- def disk_age_note:12088 <- main.py:app_main, main.py:desk_orders_body
- def desk_now_ok:12094 <- main.py:app_main, main.py:server_candles_preload_poll, main.py:server_desk_poll, main.py:server_scanner_poll
- def picks_data:12096 - B346: the server's 11-name pick board (ITM-1/2 premium worth watching / taking). None while absent or older than 4 minutes. <- main.py:app_main, main.py:picks_card
- def pick_open_ticket:12105 - Board row -> Options ticket, filled with the board's strike, premium, lots, stop and target (all still editable). <- main.py:app_main, main.py:pick_dialog, main.py:to_ticket, main.py:to_ticket_wait
- def pick_take_run:12125
- def pick_dialog:12133 <- main.py:app_main, main.py:picks_card_build
- def close:12134 <- botking-clone-web-renew.py:sync_directory, brain_memory.py:BrainMemory, brain_memory.py:backup_daily, clone_dhan_token_install_20261127.py:atomic_write
- def to_ticket:12137
- def to_ticket_wait:12139
- def to_bot:12141
- def _paint:12151 <- main.py:_h, main.py:_pick, main.py:app_main, main.py:pick_dialog
- def _pick:12158 <- delta_demo.py:clean_settings, delta_demo.py:clean_side, main.py:_col, main.py:app_main
- def _h:12159
- def _col:12162 <- main.py:app_main, main.py:pick_dialog, server_cards.py:build
- def morning_ui:12197 <- main.py:app_main, main.py:bot_records, main.py:build, main.py:doctor_home_strip
- def morning_on:12200 <- main.py:app_main, main.py:build, main.py:market_board_card, main.py:momentum_card
- def morning_send:12202
- def morning_ask:12208 <- main.py:app_main, main.py:morning_ask_skip
- def yes:12209
- def morning_ask_skip:12213
- def morning_ask_close:12215
- def yes:12216
- def ist_today:12221 <- main.py:app_main, main.py:bot_records, main.py:build, main.py:day_rows
- def home_open:12222 <- main.py:app_main, main.py:fund_part, main.py:make, main.py:one_way_card
- def home_flip:12223 <- main.py:app_main, main.py:fund_part, main.py:make, main.py:momentum_card
- def market_line:12225
- def bot_records:12231 - B712: the Reports page's part with every record line that left Home; the server goes on writing all of them. <- main.py:app_main, main.py:reports
- def build:12233 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def morning_home:12240
- def rules_data:12249 <- main.py:app_main, main.py:build, main.py:day_names, main.py:day_rows
- def rules_on:12250 <- main.py:app_main, main.py:build, main.py:dashboard, main.py:desk_positions_build
- def rule_flip:12251 <- main.py:app_main, main.py:one, main.py:rule_hold_body, main.py:rules_ui
- def rules_recs_load:12254
- def rule_hold_body:12261
- def rules_ui:12267 <- main.py:app_main, main.py:home_account, main.py:make, main.py:rules_part
- def one:12270 <- data_digest.py:_pre_code, morning_pick.py:five_lines, morning_pick.py:report_lines, morning_pick.py:strict_lines
- def side70:12273
- def today_move:12276
- def go_crypto:12282
- def rules_halt_ask:12287 - B726: asks once, then stops (or lets go on) every new paper trade.
- def send:12289 <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def yes:12298
- def rules_part:12304 - One card of Home by rules on its own host; a fault takes only that card. <- main.py:app_main, main.py:rules_home_page
- def make:12306 <- night_five.py:evening, page_copy.py:crypto, page_copy.py:part
- def fund_part:12314 - B732: the crypto accounts against liquidation; nothing on an older server. <- main.py:app_main, main.py:rules_home_page
- def choose:12317 <- main.py:app_main, main.py:build, main.py:oi_lock_card, momentum_paper.py:day_job
- def make:12318 <- night_five.py:evening, page_copy.py:crypto, page_copy.py:part
- def rules_home_page:12326 <- main.py:app_main, main.py:dashboard, main.py:page_copy_text
- def one_way_on:12334 <- main.py:app_main, main.py:build, main.py:doctor_home_strip, main.py:market_line
- def one_way_card:12335 - B721: the separate paper line, on its own card; nothing on an older server.
- def watch_index_board:12342 - B667: the 3 indices and BSE live at the top of the Watchlist while Home shows the morning's names. <- main.py:app_main, main.py:watchlist
- def build:12344 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def picks_card:12351 - B359: the 11-row board is rebuilt only when the server's board changed (it is ~100 controls; rebuilding it on every Home paint caused 1-3 s stalls).
- def picks_card_build:12362 <- main.py:app_main, main.py:picks_card
- def pool_board_rows:12397 - B327: the pool board the SERVER built (3 indices + chosen shares). None when absent/old -> the old server-table board is used. <- main.py:app_main, main.py:build, main.py:market_board_card, main.py:watch_board_data
- def pool_board_view:12404 <- main.py:app_main, main.py:build, main.py:market_board_card, main.py:watch_index_board
- def market_board_card:12445 <- main.py:app_main, main.py:dashboard
- def build:12448 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def ota_resume_apply:12465 - B550: staged OTA code + the app comes back to the front -> reopen itself once (2.4.0+ only, never in the first minute). <- main.py:app_main, main.py:lifecycle_changed
- def prefs_sync_loop:12477 - B550: first connected run on a fresh install restores the settings from the server; after that every change is kept there.
- def ota_next_staged:12514 - B345: newer OTA code is downloaded and waits for the next start. <- main.py:app_main, main.py:build, main.py:copy_brief_report, main.py:copy_full_report
- def app_restart:12521 - B345: safe close so the next (manual) start applies the staged code. A started bad-start counter is cleared first. <- main.py:app_main, main.py:ota_resume_apply, main.py:prefs_sync_loop
- def update_run_check:12543 <- main.py:app_main, main.py:update_bar
- def work:12546 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def update_open:12557 <- main.py:app_main, main.py:update_install
- def update_install:12560 - B345: download inside the app (progress bar), check the file, then hand it to the Android installer. Falls back to the browser.
- def paint:12567 <- crypto_one.py:OnePanel, crypto_one.py:demo_came, crypto_one.py:paint, crypto_one.py:redraw
- def work:12570 <- crypto_engine.py:Engine, crypto_engine.py:once, crypto_engine.py:replay_gap
- def prog:12576
- def update_body:12599 <- main.py:app_main, main.py:update_tile
- def update_tile:12625 <- main.py:app_main, main.py:settings
- def update_bar:12627 <- main.py:app_main, main.py:dashboard, main.py:rules_home_page
- def build:12628 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def momentum_card:12650 - Owner 23 Dec "कैश में शेयर खरीद के और वेट करके", 24 Dec "डैशबोर्ड पर दिखता": momentum shares, paper only - money, profit beside NIFTY and the best and
- def tap:12660
- def shadow_card:12666 - B512: the shadow measurements (no vote): how often each candidate filter's lean was right 15 minutes later, today. Display only. <- main.py:app_main, main.py:reports
- def build:12668 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def f18_card:12681 - B299: 9:20 lock of up to 18 filters for NIFTY/BANKNIFTY/SENSEX. Display only - never a vote.
- def build:12683 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def oi_lock_card:12700 - B295: OI lock strip at the very top of Home. Display only - never counted as a vote.
- def build:12702 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def pick_slot:12706 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def run:12707 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def pick_preset:12727 <- main.py:app_main, main.py:build, main.py:oi_lock_card
- def run:12728 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def set_names:12732
- def desk_set_msg:12743
- def desk_fetch:12745 <- main.py:app_main, main.py:copy_brief_report, main.py:copy_full_report, main.py:desk_keep
- def desk_keep:12751 - B642 (owner 21 Dec "पूरा पेज आ रहा है और जा रहा है"): a failed read (timeout / HTTP error) comes back as {"ok":False}, which is <- main.py:app_main, main.py:copy_full_report, main.py:live_orders_fast_poll, main.py:mine_now
- def closed_tile:12757 - B366 (owner 03 Dec): settled (closed/cancelled) trades are folded away by default - only live / waiting trades fill the page. One tap opens the list; the choice <- main.py:app_main, main.py:day_rows, main.py:desk_orders_body, main.py:desk_positions_build
- def keep:12759 <- crypto_page.py:CryptoPanel, crypto_page.py:page_state
- def mine_open_host:12764 - B713: your own open trades sit in a host that the 3 s / 10 s lanes repaint. They were built once with the page: a trade bought there <- main.py:app_main, main.py:options
- def mine_now:12768 - B713: after your own buy, close or edit: order book and trade details read again, then the card repaints <- main.py:app_main, main.py:paper_edit_dialog, main.py:paper_server_close, main.py:save_edit
- def mine_sync:12776 - B713: the card needs stop / target / levels from the paper state; read it when the order book knows another set of open trades. <- main.py:app_main, main.py:live_orders_fast_poll, main.py:request_desk_refresh, main.py:run
- def manual_open_ids:12782 - B663: ids of open hand-placed trades (an old server that sends no bot mark: every open trade counts, so none loses its edit button). <- main.py:app_main, main.py:desk_orders_body, main.py:mine_sync, main.py:server_paper_section
- def server_cards_view:12789 - B304: paint the blocks the SERVER built (title/lines/whitelisted buttons). None when absent or old -> the local layout below is used. <- main.py:app_main, main.py:desk_orders_body
- def desk_orders_body:12820
- def pick_period:12825 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body
- def run:12826 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def end_btn:12839 <- main.py:app_main, main.py:desk_orders_body
- def desk_advice_body:12861
- def desk_report_run:12877
- def desk_copy:12882
- def desk_report_body:12887
- def desk_alert_card:12894
- def desk_host:12900 <- main.py:app_main, main.py:bot_records, main.py:dashboard, main.py:desk_positions_card
- def desk_data_unchanged:12904 - B366: the periodic repaint (every 15 s) rebuilt every Home/Options tile even when nothing had changed - the page then stalled 1-3 s for no reason. <- main.py:app_main, main.py:request_desk_refresh, main.py:run
- def desk_hosts_refresh:12916 <- main.py:_flip, main.py:_more, main.py:_unflash, main.py:ab_paint_status
- def desk_tile:12938 <- main.py:app_main, main.py:desk_options_tiles, main.py:desk_report_tile, main.py:reports
- def build:12939 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def changed:12942
- def desk_orders_sub:12955
- def desk_advice_sub:12958
- def desk_review_sub:12962
- def desk_review_body:12965
- def desk_options_tiles:12983 <- main.py:app_main, main.py:options
- def desk_report_tile:12989
- def freeze_save:12995 <- main.py:app_main, main.py:freeze_heartbeat, main.py:freeze_watchdog
- def doctor_market_open:13003 <- main.py:app_main, main.py:doctor_auto_apply, main.py:doctor_auto_scan_poll, main.py:doctor_fix_run
- def doctor_collect_reports:13006 - Run the two existing read-only phone reports and return (master, active) as dicts.
- def doctor_scan:13017 <- main.py:app_main, main.py:doctor_auto_scan_poll, main.py:doctor_fix_run, main.py:go
- def doctor_copy:13063 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_button_row
- def run:13064 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def sc_refresh_buttons:13074 <- main.py:app_main, main.py:sc_sync_on_open, main.py:sc_watch, main.py:server_action_run
- def sc_watch:13083 - B290: wait for ONE job (queued -> running -> result). No 2-minute give-up; the server's own pending/running flags decide. <- main.py:app_main, main.py:server_action_run
- def server_action_run:13101 <- main.py:app_main, main.py:doctor_auto_apply, main.py:server_update_restart_run
- def sc_sync_on_open:13127 - Settings opened: show the job that is still running, or the last result.
- def server_action_ask:13138 <- main.py:app_main, main.py:sc_make_buttons
- def run:13139 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def go:13142 <- main.py:app_main, main.py:page_menu
- def server_update_restart_run:13149
- def sc_make_buttons:13159 <- main.py:app_main, main.py:server_control_card
- def _ur:13164
- def go:13166 <- main.py:app_main, main.py:page_menu
- def server_control_card:13177 <- main.py:app_main, main.py:settings
- def copy_out:13178
- def doctor_status_text:13185 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:doctor_home_strip
- def conn_strip:13196 - B629 (owner 20 Dec): one small line on top of Home - phone<->server and server<->Dhan, live whether the market is open or not.
- def flip:13218 <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:paint_demo, crypto_one.py:pick_open
- def doctor_home_strip:13224 <- main.py:app_main, main.py:dashboard, main.py:rules_home_page
- def build:13225 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def tapped:13251
- def full:13259 <- names_now.py:rows
- def doctor_fix_run:13265 <- main.py:app_main, main.py:build, main.py:doctor_card_host
- def run:13266 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def go:13268 <- main.py:app_main, main.py:page_menu
- def yes:13284
- def doctor_card_host:13291 <- main.py:app_main, main.py:build, main.py:doctor_home_strip, main.py:reports
- def build:13292 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def send_whatsapp:13317
- def doctor_auto_apply:13333 - B310 (owner's standing yes, 01 Dec): after each scan the Doctor itself runs ONE whitelisted, guarded server action for a <- main.py:app_main, main.py:doctor_auto_scan_poll
- def doctor_auto_scan_poll:13358
- def capital_values:13370 <- main.py:app_main, main.py:capital_card, main.py:capital_summary, main.py:desk_positions_build
- def num:13371 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def capital_changed:13377 <- main.py:app_main, main.py:capital_card
- def handler:13378 <- server.py:create_app, server.py:guarded, server.py:history_singleflight
- def capital_card:13385 <- main.py:app_main, main.py:settings
- def capital_summary:13392 <- main.py:app_main, main.py:build, main.py:desk_positions_build, main.py:report_screen_lines
- def home_age_text:13396 - B359: '9 मि' / '1 घं 12 मि' since the trade opened (server clock seconds). <- main.py:app_main, main.py:home_trade_detail
- def home_trade_detail:13403 - B359 (owner 03 Dec), B663: entry -> now, quantity and time; stop - bar - target; what each would pay. The rest (age advice, average, <- main.py:app_main, main.py:desk_positions_build
- def pl_txt:13435 - B663: one money format everywhere: +₹364 / -₹822, green or red only for profit / loss. <- main.py:app_main, main.py:closed_row, main.py:desk_trade_row, main.py:watch_trades_line
- def order_net:13439 <- main.py:app_main, main.py:closed_row
- def closed_row:13441 - B663: a settled deal = one line (side chip, name, how it ended, net profit / loss after costs); a tap shows the old full line. <- main.py:app_main, main.py:day_rows, main.py:desk_orders_body, main.py:desk_positions_build
- def flip:13453 <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:paint_demo, crypto_one.py:pick_open
- def pos_more_on:13461 <- main.py:app_main, main.py:bot_lines, main.py:desk_positions_build, main.py:names_rows
- def pos_more_flip:13462
- def pos_tile:13464 <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build
- def bot_lines:13467 - The auto-bot's one status line; its per-name lines open with the rest of the details (the board already says each name's reason). <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build
- def day_names:13475 - B737: the main bot's list of the day, or None (an older server, or no list): then Home says it the old way. <- main.py:app_main, main.py:bot_lines, main.py:home_account
- def names_rows:13479 - B737: one row a name right under the open trades, with its switch. <- main.py:app_main, main.py:home_account
- def bot_hold_row:13485 - B710 (owner 29 Dec 11:08): the bot's stop for the rest of the day, right under the day's profit; both ways ask once. <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build
- def send:13490 <- clone_signal_runner.py:telegram_loop, delta_demo.py:Demo, delta_demo.py:close_side, delta_demo.py:guard_orders
- def ask:13498 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:paint
- def yes:13499
- def home_account:13508 <- main.py:app_main, main.py:desk_positions_build
- def desk_positions_build:13516
- def waiting_block:13526 - B374 (owner 03 Dec): waiting (pullback) orders are listed on Home with a cancel button; a cancelled one stays visible in the folded tile. <- main.py:app_main, main.py:desk_positions_build
- def _wc:13538
- def yes:13539
- def day_rows:13546 - B320 (owner 02 Dec): today's result stays on Home after the trades close - total, wins/losses, each closed trade, auto-bot line. <- main.py:app_main, main.py:desk_positions_build
- def _grp:13594 <- main.py:app_main, main.py:desk_positions_build
- def _flip:13631
- def _home_close:13653
- def yes:13654
- def _home_edit:13659
- def _toggle_carry:13664
- def _toggle_guard:13669
- def desk_positions_card:13683 <- main.py:app_main, main.py:dashboard, main.py:rules_home_page
- def apply_edit:13686
- def position_live_col:13691 - The SAME fields as the ticket (SL, target, average), now with live captions; closed orders show the result. <- main.py:app_main, main.py:position_live_host
- def on_chip:13703 <- main.py:adv_controls, main.py:app_main
- def val:13707 <- main.py:app_main, main.py:paper_edit_dialog, main.py:position_live_col, page_copy.py:sets
- def position_live_host:13718 <- main.py:app_main, main.py:server_paper_section
- def tk_cols:13730 <- main.py:app_main, main.py:tk_advice_run, main.py:tk_caps_render
- def tk_adv_key:13732 <- main.py:app_main, main.py:tk_advice_run, main.py:tk_caps_render
- def tk_adv_schedule:13734 <- main.py:app_main, main.py:tk_recalc
- def tk_why_none:13740 - Why no market-based advice can even be asked for (shown under the fields, never silent). <- main.py:app_main, main.py:tk_caps_render
- def tk_chip_apply:13748
- def run:13749 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def adv_controls:13768 - Spec lines (v3_inline_advice) -> small captions; a chip becomes a tap button (nothing fills by itself). <- main.py:app_main, main.py:position_live_col, main.py:tk_caps_render
- def tk_caps_render:13777 - Rebuild every caption from the cached advice + what is typed right now (no network; runs on each keystroke). <- main.py:app_main, main.py:tk_adv_schedule, main.py:tk_advice_run, main.py:tk_recalc
- def fnum:13805 <- main.py:app_main, main.py:tk_caps_render
- def tk_advice_run:13845
- def request_desk_refresh:13871 <- main.py:_home_close, main.py:_toggle_carry, main.py:_toggle_guard, main.py:_wc
- def run:13876 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def report_kind_box:13930 <- main.py:app_main, main.py:report_kind_body, main.py:report_kind_run
- def report_kind_run:13934
- def report_kind_body:13941 <- main.py:app_main, main.py:reports
- def desk_period_lines:13944 <- main.py:app_main, main.py:copy_full_report, main.py:desk_period_body
- def desk_period_body:13951 <- main.py:app_main, main.py:reports
- def pick_period:13953 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body
- def run:13954 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def report_track_body:13966 <- main.py:app_main, main.py:reports
- def v3_brief_put:13971 <- main.py:app_main, main.py:copy_brief_report
- def report_screen_lines:13974 - B733: the small answers behind the crypto and Demo pages are asked again only when the phone's copy is older than a minute; the rest is what the phone holds. <- main.py:app_main, main.py:copy_brief_report
- def fresh:13976 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_px, clone_v2_gateway.py:ws_px_live, main.py:app_main
- def chain_line:13989 <- main.py:app_main, main.py:build, main.py:report_screen_lines
- def build:13995 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def copy_brief_report:14006 - B725 (owner 30 Dec 20:20): ONE report in short codes, server to crypto, with the doctor's what / why / what to do. False = this server cannot make it yet. <- main.py:app_main, main.py:copy_full_report
- def copy_full_report:14034 - long=True (Settings, उन्नत): the old long coded report, for a deep look.
- def report_button_row:14123 <- main.py:app_main, main.py:dashboard, main.py:rules_home_page
- def reports:14132 <- main.py:app_main, main.py:page_copy_text
- def fold:14134 <- crypto_one.py:DemoPart, crypto_one.py:body, crypto_page.py:CryptoPanel, crypto_page.py:capital_box
- def remember_scroll:14156
- def restore_scroll:14166
- def language_panel:14171 <- main.py:app_main, main.py:render_page
- def change_language:14174
- def drain_navigation:14187 <- main.py:app_main, main.py:navigate_to
- def navigate_to:14203 <- main.py:app_main, main.py:drain_navigation, main.py:go, main.py:go_crypto
- def wrap_delta_section:14235 <- main.py:app_main, main.py:options, main.py:scanner_content
- def refresh_mounted_data_sections:14242 <- main.py:app_main, main.py:flush_view_refresh
- def flush_view_refresh:14277
- def request_view_refresh:14309 <- main.py:add_filter_slot, main.py:app_main, main.py:build, main.py:closed_session_index_snapshot
- def select:14315 <- main.py:_set_scale, main.py:add_option_symbol, main.py:app_main, main.py:change_language
- def render_kept:14326 - B618 fix 2 (owner 18 Dec): re-show a page that was built before - no rebuild, no re-translation; only its numbers are refreshed in place. <- main.py:app_main, main.py:render_page
- def render_page:14357 <- main.py:app_main, main.py:select
- def nav_step:14478 <- main.py:app_main, main.py:swipe_end
- def strip_paint:14482 <- main.py:app_main, main.py:render_kept, main.py:render_page
- def phone_back:14490 - B718: the phone's back button on any page but Home = Home; on Home the app closes as before (Android does that itself).
- def page_menu:14494
- def go:14495 <- main.py:app_main, main.py:page_menu
- def swipe_update:14500
- def swipe_end:14503
- def desk_disk_restore_now:14530 - B617 fix 14: the last saved copy of every page's server data goes back into the caches BEFORE the first paint. <- main.py:app_main
- def record_watch_skip:14563 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def record_watch_outcome:14568 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_login_candle_bootstrap, main.py:watch_three_minute_warmup
- def watch_candle_recent:14578 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def watch_refresh_priority:14585 <- main.py:app_main, main.py:warm_selected_watch_three_minute_early, main.py:watch_three_minute_warmup
- def priority:14589
- def warm_selected_watch_three_minute_early:14601 <- main.py:app_main, main.py:continue_closed_watch_history, main.py:refresh_all_dhan_quotes, main.py:refresh_market
- def warm_index_one_minute_early:14721 <- main.py:app_main, main.py:refresh_market
- def refresh_market:14798 <- main.py:app_main, main.py:supervised_market_refresh
- def load_one:14951 <- main.py:app_main, main.py:refresh_market
- def rank_one:15272 <- main.py:app_main, main.py:refresh_market
- def owner_current:15277 <- main.py:app_main, main.py:input_current, main.py:persist_current_ranking, main.py:rank_one
- def input_current:15281 <- main.py:app_main, main.py:rank_one, main.py:refresh_market, main.py:run_cached_test
- def ranking_owner_current:15361 <- main.py:app_main, main.py:refresh_market
- def enrich:15372 <- main.py:app_main, main.py:refresh_market
- def supervised_market_refresh:15431
- def dhan_index_poll:15453
- def dhan_index_candle_poll:15492
- def server_table_fresh:15596 - B300: the server already scanned every name and keeps its own Dhan quota; the phone must not also pull candles from Dhan. <- main.py:_phone_dhan_shut, main.py:_table_fresh_safe, main.py:app_main, main.py:auto_scan_loop
- def _phone_dhan_shut:15602 - B617 (owner 18 Dec, fix 11): in market hours the phone never calls Dhan while the server is reachable (one account, 429s); B310 fresh-table rule kept. <- main.py:app_main
- def watch_three_minute_warmup:15608
- def watch_bootstrap_stop_requested:15712 <- main.py:app_main, main.py:watch_login_candle_bootstrap
- def watch_login_candle_bootstrap:15719
- def verified_foreground_alert_poll:15842
- def renewal_metadata_poll:15869
- def server_boxes_poll:15903 - B265: server box table every 15 s (one small read-only call); saved on the phone so a fresh open is filled at once.
- def server_quotes_poll:15933 - B265: server price table every 4 s in market hours (60 s otherwise); display fallback only.
- def paper_heartbeat_poll:15964
- def desk_disk_keeper:15973 - B607 (owner 17 Dec): Home trades, pool board, order book, move history and server prices are kept on the phone, so a reopened app
- def desk_save_now:15985 <- main.py:app_main, main.py:desk_disk_keeper
- def _work:15992
- def phone_stats_keeper:16006 - B600: today's error tally (DR|top) and AP counts saved on the phone once a minute when changed, restored at start (same day only).
- def server_desk_poll:16026 - B278: every 10 s in market hours (60 s otherwise) refresh the desk data; on ANY page watch for closed orders and
- def live_orders_fast_poll:16053 - B310 (owner 11:25): while a paper trade is OPEN the Home/Options P&L must move faster than every 10 s: only the order book and
- def server_scan_apply:16072 - B295: fill Watchlist/Scanner rows from the server table at once (HIST-tagged, never LIVE); newer local rows win. <- main.py:app_main, main.py:refresh_market, main.py:scan_market, main.py:server_scanner_poll
- def server_scanner_poll:16105 - B278: the server Scanner/Super Five table (about 40 KB) every 20 s in market hours, 5 min otherwise.
- def server_candles_preload_poll:16128 - B279: ONE bulk call fills the 1m history of every name whose own history is empty (fill-only: the phone's own candles always win).
- def _prep:16137
- def paper_server_refresh:16154 - Fetch server paper state (heartbeat + positions); read-only. <- main.py:_toggle_carry, main.py:_toggle_guard, main.py:app_main, main.py:apply_edit
- def paper_server_open:16187
- def paper_server_close:16203
- def paper_edit_dialog:16211 - B255: the trade (side, qty, entry) is fixed; only protection levels are editable, and only for OPEN positions. <- main.py:_home_edit, main.py:app_main, main.py:desk_positions_build, main.py:server_paper_section
- def val:16214 <- main.py:app_main, main.py:paper_edit_dialog, main.py:position_live_col, page_copy.py:sets
- def save_edit:16223
- def num:16224 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def server_paper_section:16244 <- main.py:app_main, main.py:mine_open_host, main.py:paper_trading_center
- def paper_heartbeat_snapshot:16285 <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_settings_watch:16290 - B243: report-only drift check of settings that matter; never changes anything. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def doctor_restore_settings:16302 - One-tap restore of the few safety defaults; the owner presses it, Doctor never does. <- main.py:app_main, main.py:repair_board
- def doctor_timers:16310 - B243: cycle times and ages the owner asked to see. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def renewal_doctor_snapshot:16329 <- main.py:app_main, main.py:inspect, main.py:inspect_active, main.py:master_diagnostic_panel
- def ssk_auto_login:16335 <- main.py:app_main, main.py:doctor_run_action
- def closed_hist_prime_poll:16351 - B256: after a login while the market is closed, start the Watchlist HIST load by itself
- def freeze_heartbeat:16388
- def freeze_watchdog:16402
- def watch_pulse_poll:16444 - B492: the 'alive' effect - the side bar of a live bullish (green) / bearish (red) share breathes (strong ones every second, others every two); nothing moves whe
- def oracle_assessment_poll:16470 - Reuse a 180s read-only Oracle cache; never request from a widget.
- def refresh_after_resume:16589
- def lifecycle_changed:16683
- def crypto_watch:16736 - B685 (owner 24 Dec "पेज अप टू डेट नहीं हो रहा ... नेक्स्ट पेज खोल के फिर वापस आने पर"): if the 5-s loop of the crypto or Demo page <- main.py:app_main, main.py:crypto_watch_loop, main.py:lifecycle_changed
- def crypto_watch_loop:16745
- def conn_tick:16750 - B631: the Home connection strip's "N s पहले" moves every 5 s by itself (only that small strip is repainted).
- def ota_background:16771 - B326: stage newer gate-verified code for the next start; mark this start good after it stayed up. <- main.py:main
- def mark:16774 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:m9_book, clone_v2_gateway.py:open_, crypto_page.py:CryptoPanel
- def loop:16776
- def main:16786 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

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
- def inr:16 - 1234567.8 -> "₹12,34,568". <- crypto_page.py:CryptoPanel, crypto_page.py:capital_box, main.py:app_main, main.py:momentum_card
- def pct:33 <- momentum_card.py:build, momentum_card.py:share, momentum_card.py:side, momentum_card.py:summary
- def tone:37 <- momentum_card.py:build, momentum_card.py:share, momentum_card.py:side, momentum_card.py:summary
- def day_hi:41 <- momentum_card.py:build, momentum_card.py:buy_day, momentum_card.py:evening
- def ready:48 <- main.py:app_main, main.py:momentum_card, main.py:rule_hold_body, main.py:super_five_minute_refresh
- def signed:52 <- main.py:app_main, main.py:momentum_card, momentum_card.py:summary
- def evening:56 - Server time stamp -> the evening its prices are from, "24 दिसंबर". <- clone_signal_runner.py:morning_ready_loop, momentum_card.py:summary
- def buy_day:64 - The buy's own date, so the line cannot go stale over a night or a holiday (24 Dec: "कल ख़रीद" was still there on the day itself). <- momentum_card.py:plan_text
- def ends:72 - (best, worst) shares by gain; fewer than 6 shares never show one name twice; empty while every share still stands where it was bought. <- momentum_card.py:summary
- def plan_text:81 - What the app will do next and that the owner need not do anything (owner 24 Dec: "मैनुअल बाय करना है कि वो खुद से बाय करेंगे"). <- momentum_card.py:summary
- def status:92 - What is going on, in one line, or "" when nothing needs saying. <- arm_watch.py:cached, clone_v2_gateway.py:auto_status, clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_status_write
- def next_text:106 <- momentum_card.py:build
- def summary:114 - The part that is always on Home: money put in, value, profit or loss beside NIFTY, best 3 and worst 3. A tap opens or shuts the full list. <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def cell:121 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:run_box, delta_rules_page.py:table
- def side:125 <- momentum_card.py:summary
- def build:153 - What a tap opens, under the summary. c = colour names, txt = the app's text helper, fold(key, title, controls) = the app's remembered fold. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile
- def share:163 <- momentum_card.py:build, side_share.py:SideShareBot, side_share.py:_minute, ticket_study.py:hint_lines

## src/names_now.py (133 lines) B737 (owner 1 Jan 10:48 "ये 5 शेयर तो डैशबोर्ड पर तो दिखना चाहिए ना कि 5 शेयर का पोजीशन क्या है", 10:49): today's names of the main bot on Home, one row each, r
uses: re
- def num:10 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def side_word:14
- def reason:18 - The bot's own last reason for a name, in one short line. Of a longer one only what stands in brackets or after a dash goes, and full() has it whole. <- names_now.py:full, names_now.py:rows, names_now.py:sig
- def full:36 - The reason to show when the figures are asked for, and in the copy: word for word where reason() only cut it. <- names_now.py:rows
- def plain:42 <- names_now.py:full, names_now.py:reason
- def figures:46 - What the reason was reckoned from; stands under a name only when it is asked for, and always in the copy of the page. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin, names_now.py:rows
- def of_name:55 <- names_now.py:rows
- def count_words:59 - "2 सौदे, 1 जीत, 1 हार"; the wins and losses only when they account for every closed trade. <- names_now.py:rows
- def rows:70 - One dict a name, the running ones first, then those that traded, then the rest in the evening's order. <- clone_signal_runner.py:load_lot_sizes, delta_demo_page.py:DemoPanel, delta_demo_page.py:rules_rows, delta_rules.py:Rules
- def summary:90 <- clone_signal_runner.py:main, clone_v2_gateway.py:_work, clone_v2_gateway.py:create_app, clone_v2_gateway.py:server_report
- def sig:95 - The reasons as one text: when it changes the rows are drawn again; the figures alone wait for the usual repaint. <- delta_demo_page.py:DemoPanel, delta_demo_page.py:refresh, main.py:ab_paint_status, main.py:app_main
- def leg:101 <- names_now.py:draw
- def draw:106 - p: v3_morning_page.Page. hidden: the switch is off. more: the figures under each reason. <- main.py:app_main, main.py:names_rows
- def p_money:131 <- names_now.py:draw

## src/option_ticket.py (135 lines) B248: pure maths for the friendly option order ticket (no I/O, no orders).
- def time_hint:15 - (window, level, hindi text) for an epoch time. General market-hours table, NOT measured on this account. <- main.py:app_main, main.py:ticket_card
- def _num:26 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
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

## src/page_copy.py (238 lines) B731 (owner 31 Dec 12:24 "सिलेक्ट ऑल मार के कॉपी करे तो अंदर जितना चीज़ है जो कि ऑलरेडी हिडन है वो सब भी कॉपी हो जाना चाहिए"): a whole page as plain text, folde
uses: crypto_one, crypto_page, re
- def kind:17 <- page_copy.py:lines, page_copy.py:tap_word
- def words:25 <- page_copy.py:lines, page_copy.py:tap_word
- def tap_word:32 - A chip or link: one short word that only does something when it is pressed. <- page_copy.py:lines
- def short:38 - One cell of a row as one piece, or None when it is a whole block. <- main.py:app_main, main.py:side_pill, page_copy.py:lines
- def lines:45 - The words of a control and all it holds, top to bottom, folded or not. <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_screen_lines
- def clean:67 - Account ids, long numbers and anything shaped like a key or an address never leave the app. <- app_prefs.py:read, app_prefs.py:save, app_status.py:record, arm_watch.py:status
- def whole:75 - Is this selection the result of "Select all"? It runs from the app's name in the header to this app's own copy button at the bottom, which stands on the page <- main.py:app_main, main.py:selection_changed, one_way_day.py:OneWayBot, one_way_day.py:_minute
- def join:82 - The finished text: which page, when, and its lines. <- app_status.py:summary_lines, arm_watch.py:caption, arm_watch.py:clean, arm_watch.py:counts
- def page:88 <- main.py:app_main, main.py:page_copy_text
- def sets:97 <- page_copy.py:Whole, page_copy.py:coin_bot_box, page_copy.py:demo_settings, page_copy.py:general_box
- def demo_settings:107 - The Demo's settings in force, in place of the page's chips and buttons. <- page_copy.py:panel_of
- def panel_of:118 <- main.py:app_main, main.py:build, main.py:report_screen_lines, page_copy.py:crypto
- class Whole:122 - OnePanel with everything open and the settings as words; it is never on the screen, so the page the owner sees is not touched. <- page_copy.py:panel_of
- def is_open:126 <- crypto_one.py:OnePanel, crypto_one.py:drop, crypto_one.py:flip, crypto_one.py:paint_demo
- def drop:129 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin, delta_demo.py:Demo
- def coin_detail:139 - The coin's price, direction and votes stand in the hedge's part; the auto bot's part says only what is its own. <- crypto_one.py:OnePanel, crypto_one.py:auto_detail, crypto_one.py:hedge_detail, crypto_page.py:CryptoPanel
- def coin_bot_box:149 <- crypto_one.py:OnePanel, crypto_one.py:one_coin, crypto_page.py:CryptoPanel, crypto_page.py:coin_detail
- def pol_form:162 <- crypto_page.py:CryptoPanel, crypto_page.py:policy_box
- def wk_chip:171 <- crypto_page.py:CryptoPanel, crypto_page.py:wk_card
- def gold_form:174 <- crypto_page.py:CryptoPanel, crypto_page.py:gold_box
- def general_box:177 - B735: the general settings as words, in place of the boxes and the save button. <- crypto_one.py:OnePanel, crypto_one.py:all_coins
- def crypto:193 - All five coins (only = some of them): sums, hedge, new rule, averages, target, stop, liq, auto bot, closed trades and Demo. <- main.py:app_main, main.py:page_copy_text
- def demo:205 <- delta_rules.py:Rules, delta_rules.py:tick, page_copy.py:crypto, page_copy.py:one
- def part:212 <- data_digest.py:age_line, delta_rules_page.py:rows, liq_card.py:Card, liq_card.py:bar
- def one:233 <- data_digest.py:_pre_code, morning_pick.py:five_lines, morning_pick.py:report_lines, morning_pick.py:strict_lines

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
uses: copy
- def load_preferences:9 <- main.py:app_main
- def revision:19 <- main.py:app_main, main.py:super_five_minute_refresh, preference_store.py:load_preferences
- class PreferenceWriter:26 <- main.py:app_main
- def save:33 <- clone_signal_runner.py:ChainPace, clone_signal_runner.py:note, clone_v2_gateway.py:app_prefs_post, clone_v2_gateway.py:create_app
- def flush:70 <- botking-clone-web-renew.py:atomic_write, clone_dhan_token_install_20261127.py:atomic_write, clone_signal_runner.py:atomic_write, clone_v2_gateway.py:clone_dhan_callback
- def _log_error:96 <- preference_store.py:PreferenceWriter, preference_store.py:flush

## src/refresh_coordinator.py (102 lines) Read-only request coalescing for BOT KING logical refresh lanes.
uses: copy
- class LaneCoordinator:16 - Single-flight same-source requests, bounded recent-result reuse. <- server_feed.py:ServerDhanReadOnly, server_feed.py:__init__, server_feed.py:disconnect
- def run:36 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def invalidate:90
- def cache_size:99

## src/refresh_policy.py (53 lines) BOT KING read-only four-lane refresh planning constants.
- class DataLane:12
- def data_changed:35 - Only a real, distinct source revision warrants a data-driven repaint.
- def completed_bar_revision:40 - Stable revision from the latest completed OHLCV bar, not a quote clock.

## src/report_screens.py (467 lines) B733 (owner 31 Dec 12:36 "पूरी रिपोर्ट आवे, कोई कैप्शन नहीं छूटे, कोई रिपोर्ट नहीं छूटे"): what the app's pages show and the one report did not carry.
uses: crypto_one, crypto_page, delta_demo_page, page_copy, re, v3_morning_page
- def num:17 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def g:21 - A figure without trailing zeros; five digits are enough for a price. <- brief_report.py:crs, brief_report.py:server_lines, crypto_page.py:CryptoPanel, crypto_page.py:bot_rows
- def sg:31 <- brief_report.py:server_lines, brief_report.py:sv, main.py:app_main, main.py:chain_line
- def hm:35 <- auto_bot.py:AutoBot, auto_bot.py:_jlines, auto_bot.py:compact_lines, auto_bot.py:q429_line
- def vote:39 <- report_screens.py:coin
- def ladder:44 <- delta_demo.py:range_choices, report_screens.py:coin
- def warnings:50 - LW: every liq / big move warning of the pages, with the sides it names and the nearest open one. <- report_screens.py:lines
- def c_side:66 <- report_screens.py:coin
- def coin:84 <- crypto_one.py:OnePanel, crypto_one.py:__init__, crypto_one.py:flip, crypto_one.py:paint
- def policy:112 - POL: the new rule's average steps (% against / target %), each different set once with the coins and sides that use it. <- main.py:app_main, main.py:super_five_minute_refresh, report_screens.py:lines
- def money_need:125 - FT: the crypto money card's table (B732): $ one side needs when the price goes 5 to 35 % against it. The accounts themselves are LQ in the server's part. <- report_screens.py:lines
- def closed:133 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:one_coin, report_screens.py:lines
- def money:141 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:settings_box, report_screens.py:lines
- def compare:147 <- report_screens.py:lines
- def gold:153 <- report_screens.py:lines
- def weekend:165 <- report_screens.py:lines
- def d_side:177 <- report_screens.py:demo
- def demo:206 <- delta_rules.py:Rules, delta_rules.py:tick, page_copy.py:crypto, page_copy.py:one
- def bot:250 - The main bot's own status lines: "NIFTY: बॉक्स 51.2% • फ़िल्टर 75.0% • वर्ग 2/4 • why" -> NF b51.2 f75 2/4 why; every other line as it is. <- report_screens.py:lines, rules_book.py:main_row
- def open_trades:266 <- crypto_one.py:OnePanel, crypto_one.py:on_top, report_screens.py:lines
- def home:279 <- main.py:app_main, main.py:morning_home, ota_boot.py:data_dir, report_screens.py:lines
- def held:297 <- auto_bot.py:AutoBot, auto_bot.py:_chain_stop, auto_bot.py:_free, auto_bot.py:_old4_record
- def picks:305 <- report_screens.py:lines
- def review:327 - RT: every checked trade: result, T/S/H, minutes, how it went, signals for-against, which were right (ok) and wrong (bad). <- report_screens.py:lines
- def shadow:351 - SHD: how often each measured lean was right 15 minutes later: box C58%/614 ... <- report_screens.py:lines
- def paper:363 - PC: the "पेपर जाँच" and hedge tables of the Reports page; PST: the fixed past table (11-24 Dec); ERA: the main bot's finished stretches. <- liq_card.py:Card, liq_card.py:build, report_screens.py:lines
- def watch:384 - rows: [(name, price words, V {"d", "p"}, box row, history {"n", "w", "net"})] of every name on the watch list. <- report_screens.py:lines
- def lines:405 - ctx: panel (a never shown OnePanel over the crypto state), crypto, demo, rules, book, cap, advice, cards, momentum, review, watch, bot, shadow, chain, settings, <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_screen_lines
- def add:410 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before

## src/rule_list.py (7 lines) B724 (owner 30 Dec 20:56): the fixed numbers of every buy-sell rule, for the phone. The server's list is backend/rules_book.py; tests/test_v3_b725_rules_home.py

## src/rules_home.py (237 lines) B725 (owner 30 Dec 20:11 "कार्ड के रूप में", 20:55, 20:56; picture home-rules-wireframe-2026-12-30): Home by rules. Every rule that buys and sells has its own r
uses: fold_mark
- def data:17 - The server's rules block, or None (an older server). <- liq_card.py:Card, liq_card.py:build, liq_card.py:sig, main.py:app_main
- def row_of:23 <- main.py:app_main, main.py:day_names, main.py:day_rows, main.py:desk_positions_build
- def num:27 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def money:31 - +₹3,032 / -$1.66 / +$209; dollars keep the cents only under 100. <- delta_demo_page.py:DemoPanel, delta_demo_page.py:ask_apply, delta_demo_page.py:settings_box, report_screens.py:lines
- def day2:42 <- rules_home.py:Rules, rules_home.py:losing, rules_home.py:notes, rules_home.py:under
- def when:50 - Epoch seconds -> "2 जन 00:00", Indian time. <- rules_home.py:Rules, rules_home.py:total, rules_home.py:under
- def sig:57 - What a card of Home shows, as one text: the same text = the card on screen is right and is not built again (every ~15 s, phone stalls). <- delta_demo_page.py:DemoPanel, delta_demo_page.py:refresh, main.py:ab_paint_status, main.py:app_main
- class Rules:76 - p: v3_morning_page.Page (texts and colours). act: opened(key), flip(key), go(rule key), pages {rule key: ...}, bodies {rule key: function -> controls}. <- delta_rules.py:main, main.py:app_main, main.py:rules_ui
- def chip:83 <- crypto_one.py:OnePanel, crypto_one.py:paint, delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row
- def cols:89 - A card's heading with its column names over the figures. <- rules_home.py:Rules, rules_home.py:group, rules_home.py:main, rules_home.py:shares
- def fig:94 <- rules_home.py:Rules, rules_home.py:head, rules_home.py:total
- def head:98 - number, name, on / off, today, total. Today is a dash until the rule has closed something today; total until it has ever traded. <- rules_home.py:Rules, rules_home.py:main, rules_home.py:rule, v3_morning_page.py:Page
- def under:107 - What the rule does, and what it has open now, each open trade with its own figure. <- rules_home.py:Rules, rules_home.py:main, rules_home.py:rule
- def rule:139 - One rule: a tap opens its own part under it (shares) or its page (crypto, Demo). <- rules_home.py:Rules, rules_home.py:group, rules_home.py:shares
- def total:155 - What every part has open, the money in it, today's closed result and the whole. <- main.py:app_main, main.py:rules_home_page
- def losing:176 - B738 (owner 1 Jan 12:02 "ऐप चेतावनी दिखाए, ये ठीक है"): the main bot closed RUN_WARN trading days in a row at a loss. Only tells; gone after a day in profit. <- rules_home.py:Rules, rules_home.py:main
- def notes:185 - B729 (owner 31 Dec 09:19): the side this bot can't take today, and the names the evening could not measure. Both only tell; neither changes a trade. <- rules_home.py:Rules, rules_home.py:main
- def main:201 - Rule 1: its own row, then what is open right now (first, B732), then the captions, the day's trades, names and the stop button. <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account
- def shares:211 - Rules 2 to 6, each opening its own old part. <- main.py:app_main, main.py:rules_home_page, momentum_paper.py:day_job
- def group:216 <- backup_b686_patch.py:patch, brief_report.py:_g, brief_report.py:_marks, brief_report.py:market_lines
- def records:219 - The record-only lines, one closed line on Home; the list is asked from the server only when it is opened. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload, main.py:app_main, main.py:bot_records

## src/scanner_engine.py (316 lines) Transparent, candle-only screening. No broker quotes or probability claims.
- def server_filters:14 - Filter set the SERVER uses so its numbers match the phone: the owner's saved selection when a <- box_table.py:build_row, box_table.py:tech_box, clone_signal_runner.py:evaluate, clone_signal_runner.py:scanner_publish
- def canonical_filter_selection:31 - One-way legacy migration: keep Dhan Max Pain, never a second Max Pain. <- main.py:app_main, main.py:backup_payload, main.py:import_backup, scanner_engine.py:server_filters
- def ema:49 <- chart_indicators.py:chart_indicators, crypto_engine.py:votes, main.py:app_main, main.py:scan_market
- def supertrend_series:56 - Per-bar Supertrend (ATR14 x3), the SAME recurrence analyze() uses. Returns [(line_value, trend)] per bar. <- main.py:app_main, main.py:overlay_dots
- def pivot_value:78 - Previous-bar pivot, the SAME value analyze() votes on (None when fewer than 2 bars). <- main.py:app_main, main.py:overlay_dots
- def analyze:85 <- audit-dhan-51-candles.py:main, box_table.py:build_row, box_table.py:tech_box, clone_replay.py:replay_day
- def regular_cash_bar:131 <- scanner_engine.py:analyze
- def add:154 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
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
uses: copy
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
- def put:307 <- auto_bot.py:AutoBot, auto_bot.py:_before, main.py:_work, main.py:app_main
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
- def share:54 <- momentum_card.py:build, side_share.py:SideShareBot, side_share.py:_minute, ticket_study.py:hint_lines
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
- def lines:83 <- main.py:app_main, main.py:build, main.py:doctor_card_host, main.py:report_screen_lines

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
- def _f:43 <- crypto_one.py:OnePanel, crypto_one.py:auto_detail, crypto_one.py:one_coin, crypto_one.py:pnl_detail
- def _g:47 <- brief_report.py:bk, brief_report.py:crs, brief_report.py:data, brief_report.py:dh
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
- def _m:19 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:cell, crypto_one.py:one_coin
- def _p:23 <- delta_demo_page.py:DemoPanel, delta_demo_page.py:side_card, v3_inline_advice.py:avg_lines, v3_inline_advice.py:entry_lines
- def line:27 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:capital_box
- def chip:31 <- crypto_one.py:OnePanel, crypto_one.py:paint, delta_demo_page.py:DemoPanel, delta_demo_page.py:mode_row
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

## src/v3_link_words.py (38 lines) B717 (owner 30 Dec 09:18, Home said "सर्वर जवाब नहीं • 62s" while the server was answering). Pure words, no Flet.
- def link_ok:12 <- main.py:app_main, main.py:conn_strip
- def link_trouble:16 <- main.py:app_main, main.py:conn_strip
- def stall_frames:26 - The innermost frames of a stall. Python's copy.py calls itself for every level of the data, so a long copy filled all six places and the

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
- def ready:59 <- main.py:app_main, main.py:momentum_card, main.py:rule_hold_body, main.py:super_five_minute_refresh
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

## src/v3_morning_page.py (646 lines) B667 (owner 23 Dec 2026, both pictures approved: "पहले दो बनाओ", "ऐसा ही बनाओ"): the 09:31 morning version on the phone's Home.
uses: fold_mark
- def data:23 - The server's morning block, or None (old server, or nothing yet). <- liq_card.py:Card, liq_card.py:build, liq_card.py:sig, main.py:app_main
- def on:29 - True when the server has the 09:31 version: Home shows the morning's names, the four fixed names sit on top of the Watchlist. <- auto_bot.py:AutoBot, auto_bot.py:_one, auto_bot.py:board, auto_bot.py:side_shut
- def num:34 <- auto_bot.py:premium_strength, brief_report.py:f, brief_report.py:p, brief_report.py:rule_line
- def rs:38 <- v3_morning_page.py:Page, v3_morning_page.py:both, v3_morning_page.py:bots, v3_morning_page.py:eras
- def px:44 <- liq_card.py:Card, liq_card.py:box, liq_card.py:paper, names_now.py:draw
- def day_words:48 - "2026-12-24" -> "24 दिसंबर" (with "आज" when it is today). <- v3_morning_page.py:Page, v3_morning_page.py:names5_notes, v3_morning_page.py:ready
- def short_day:58 - "2026-12-28" -> "28 दिसं". <- v3_morning_page.py:Page, v3_morning_page.py:bots, v3_morning_page.py:eras, v3_morning_page.py:stricts
- def step_words:67 - B709: "1-3-6: अगला 3 लॉट" from the server's word about the lot chain. <- v3_morning_page.py:Page, v3_morning_page.py:both, v3_morning_page.py:bots
- def first:77 - The names chosen at 09:31 (without the second tries after a stop, which are only written down). <- brief_report.py:bk, brief_report.py:crs, brief_report.py:server_lines, brief_report.py:upd
- def five:82 - The block of the five shares bought every day (B675), or None (old server, or switched off). <- main.py:app_main, main.py:rules_ui, v3_morning_page.py:Page, v3_morning_page.py:both
- def strict:88 - B723: the block of the 09:31 shares that pass both conditions (0 to 5 a day), or None (old server, or switched off). <- main.py:app_main, main.py:rules_ui, v3_morning_page.py:Page, v3_morning_page.py:both
- def times:94 - 3.91 -> "3.9"; never rounded up to the limit it stayed under (2.98 -> "2.9"). <- v3_morning_page.py:strict_words
- def strict_words:99 - (the one sentence of the day, the line under it, [why each share above the volume limit was not bought]). <- v3_morning_page.py:Page, v3_morning_page.py:stricts
- def money_used:120 - B719 (owner 30 Dec 10:46 "आज की पीक पूंजी ... दिख नहीं रहा है"): (rupees in the open trades now, the most at one time today, when). Real paper trades only: <- v3_morning_page.py:money_line
- def money_line:142 <- v3_morning_page.py:Page, v3_morning_page.py:fives, v3_morning_page.py:stricts
- def clock:147 - Epoch seconds -> "09:33" in India, whatever the phone's zone. <- auto_bot.py:AutoBot, auto_bot.py:__init__, auto_bot.py:_jev, auto_bot.py:_log
- def clock_i:153 - The minute after bar i of the day (0 = 09:15), "10:16" for the bar that ended then. <- v3_one_way.py:state
- def strike:158 <- v3_one_way.py:Card, v3_one_way.py:build, v3_one_way.py:trade, v3_side_share.py:Card
- def rest_line:162 - The one line under the chosen names: what happened to the others. <- v3_morning_page.py:Page, v3_morning_page.py:chosen
- class Page:178 - ui: ft, txt, ctxt, sgn_col, fold (remembered_fold), colours (WHITE GOLD GREEN RED MUTED BORDER PANEL PANEL2 BG CALL PUT NAME ORANGE). <- main.py:app_main, main.py:morning_ui
- def box:191 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_one.py:auto_detail, crypto_one.py:closed
- def badge:195 <- v3_morning_page.py:Page, v3_morning_page.py:hedge, v3_morning_page.py:pick, v3_one_way.py:Card
- def pair:200 - Left text fills, right text stays whole. <- liq_card.py:Card, liq_card.py:bar, liq_card.py:build, rules_home.py:Rules
- def head:205 <- rules_home.py:Rules, rules_home.py:main, rules_home.py:rule, v3_morning_page.py:Page
- def cells:208 - One table row: the first column fills, the others are right-aligned in fixed widths. <- liq_card.py:Card, liq_card.py:build, liq_card.py:line, liq_card.py:table
- def pick:217 <- clone_signal_runner.py:fast_chain_lap, crypto_one.py:OnePanel, crypto_one.py:__init__, crypto_one.py:all_coins
- def chosen:237 <- main.py:app_main, main.py:rules_ui, v3_morning_page.py:Page, v3_morning_page.py:fives
- def fives:249 - B675 (owner 24 Dec): the five shares with the most volume, every day; the 3-times rule beside it, folded, with its own count. <- main.py:app_main, main.py:rules_ui, v3_morning_page.py:Page, v3_morning_page.py:home
- def stricts:287 - B723 (owner 30 Dec "जैसा मार्केट हो"): the 09:31 shares that pass both conditions, 0 to 5; its count beside the comparisons; the old way (always five, a paper b <- main.py:app_main, main.py:rules_ui, v3_morning_page.py:Page, v3_morning_page.py:home
- def paper_check:319 <- v3_morning_page.py:Page, v3_morning_page.py:records
- def both:346 - One table under the day's account: the old bot, the same trades the other way round, the ones its direction rule stopped, its trades with a 15% or 10% stop and  <- morning_pick.py:MorningBot, morning_pick.py:view, v3_morning_page.py:Page, v3_morning_page.py:records
- def eras:400 - B712: the finished stretches of the main bot, each under one rule - when a rule changes, Home's totals start again and the old ones stay here. <- v3_morning_page.py:Page, v3_morning_page.py:both
- def past:412 - B691: the past of the same lines (11-24 Dec), a separate small table under the live one - never mixed into its totals. <- crypto_engine.py:step_policy, crypto_engine.py:step_side, v3_morning_page.py:Page, v3_morning_page.py:both
- def hedge_title:426 <- v3_morning_page.py:Page, v3_morning_page.py:records
- def hedge:432 <- rules_book.py:demo_rows, v3_morning_page.py:Page, v3_morning_page.py:records
- def ready:467 <- main.py:app_main, main.py:momentum_card, main.py:rule_hold_body, main.py:super_five_minute_refresh
- def no:523 <- main.py:app_main, main.py:build, main.py:doctor_home_strip, main.py:momentum_card
- def numbered:527 <- main.py:app_main, main.py:home_account, v3_morning_page.py:Page, v3_morning_page.py:bots
- def line:532 - One thing of Home in one line; a tap opens it. <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:capital_box
- def names5:540 - The names the main bot trades today, chosen last evening; without a list the old four, and why. In the evening the next day's names under them. <- v3_morning_page.py:Page, v3_morning_page.py:home
- def names5_notes:554 - B737: what the day's list still has to say beside the names: why it is the old four or short, trades in other names, the next day's names. <- main.py:app_main, main.py:home_account, v3_morning_page.py:Page, v3_morning_page.py:names5
- def bots:569 - The main bot and the few lines the owner still decides on, all counted from the same day and only over closed trades. <- v3_morning_page.py:Page, v3_morning_page.py:home
- def home:596 - 2 today's names, 3 the bot's account, 4 the 09:31 record in one line. act: go_report(e), ask_close(id, name), n5 (the server's block of the five names), opened( <- main.py:app_main, main.py:morning_home, ota_boot.py:data_dir, report_screens.py:lines
- def watch_line:615 - 6 (7 with the one-way card): the market in one line; a tap opens the Watchlist. <- main.py:app_main, main.py:market_line
- def records:624 - Reports page: every line that left Home, still counted by the server as before. act: ask_skip(name, on), ask_close(id, name). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:rules_payload, main.py:app_main, main.py:bot_records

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
- def _num:22 <- brain_memory.py:BrainMemory, brain_memory.py:_finalise, brain_memory.py:closed_rows, brain_memory.py:record_advice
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

## src/v3_one_way.py (102 lines) B721 (owner 30 Dec 13:20 "हाँ, बनवाओ"): the Home card of the separate paper line "एक तरफ़ा दिन". Words and layout only; the server decides and sends everything.
uses: v3_morning_page
- def data:10 <- liq_card.py:Card, liq_card.py:build, liq_card.py:sig, main.py:app_main
- def missing:15 - The conditions that are not met, in words. <- brief_report.py:text, v3_one_way.py:state
- def state:32 - (short word for the head line, colour key, the line under it). <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_state, crypto_engine.py:Engine, crypto_engine.py:save
- class Card:55 <- main.py:app_main, main.py:fund_part, main.py:make, main.py:one
- def tile:59 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:dash_tiles
- def trade:64 <- brief_report.py:text, v3_one_way.py:Card, v3_one_way.py:build
- def build:80 - head=False (B725): inside Home's row of rule 3, which has the name and the total already. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile

## src/v3_option_oi_flow.py (136 lines) Measured option-chain OI-change positioning component (J2). No requests.
- def _number:27 <- v3_max_feature_audit.py:audit_features, v3_option_oi_flow.py:oi_change_component, v3_option_oi_flow.py:underlying_quote_live, v3_option_oi_flow.py:window_oi_change
- def underlying_quote_live:32 - True only for an uncached Dhan quote with a fresh last-trade timestamp. <- v3_option_oi_flow.py:oi_change_component
- def window_oi_change:45 - Direction share from previous-session OI change over the seven strikes. <- clone_signal_runner.py:box_publish, clone_signal_runner.py:oi_snapshot, main.py:app_main, main.py:five_engine_chips
- def oi_change_component:101 - Return ``(component, reason)``; component is None whenever evidence fails. <- main.py:app_main, main.py:refresh_directional_vote_components

## src/v3_option_position.py (39 lines) Read-only option positioning context; never an authenticated directional vote.
uses: five_engine
- def historical_option_position:6 <- main.py:app_main, main.py:five_engine_chips, main.py:historical_option_summary, v3_four_box_source_readiness.py:four_box_source_readiness
- def option_position_label:33 - One explicit non-voting label for historical option context. <- main.py:app_main, main.py:historical_option_summary, v3_four_box_source_readiness.py:four_box_source_readiness

## src/v3_page_nav.py (37 lines) B718 (owner 30 Dec 10:14 "यहाँ से वापस आने का बटन नहीं है", on the report page). No Flet import, so it can be tested alone.
- def linked:11 - True for a page that is opened by a link only. <- main.py:app_main, main.py:strip_paint, v3_page_nav.py:step
- def step:16 - The page that an arrow or a swipe leads to. <- clone_signal_runner.py:doctor_loop, clone_signal_runner.py:scanner_publish, clone_v2_gateway.py:auto_loop, clone_v2_gateway.py:create_app
- def back_sync:23 - Android asks the app only while something lies under the open page; with a single view the system closes the app. So an empty view is put UNDER the app <- main.py:app_main, main.py:strip_paint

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

## src/v3_report_codes.py (270 lines) B595 (owner 16 Dec): the phone's own lines of the one-button coded report.
uses: re
- def _hm:20 <- arm_watch.py:caption, arm_watch.py:status, server_cards.py:build, server_report.py:_ac_line
- def _day0:24 <- v3_report_codes.py:af_line, v3_report_codes.py:pu_line
- def err_key:28 - '16 Dec 14:19:02 IST dhan_options: FeedError [429]' -> 'dhan_options:FeedError'; '14:19:02 SLOW page.update 2.1s ...' -> 'SLOW page.update'. <- v3_report_codes.py:dr_lines
- def dr_lines:41 - DR|at|n, DR|top|key xN (3), then one DR line per finding. <- main.py:app_main, main.py:copy_full_report
- def pu_line:60 - events: [(ts, path, why)] from clone_v2_gateway.PU_LOG. <- main.py:app_main, main.py:copy_full_report, v3_report_codes.py:brief_lines
- def af_line:78 - log: DoctorGuard.log entries {at, action, approved, auto, skip, result, why}. <- main.py:app_main, main.py:copy_full_report, v3_report_codes.py:brief_lines
- def ot_line:88 <- main.py:app_main, main.py:copy_full_report
- def sh_codes:102 - 12 shadow word lines -> 2-3 code lines: SH|band groups (mv/vx/adx/tm) and SH|single checks (sec/oi/top3/rest/rs/gap). %/n = right%/samples. <- main.py:app_main, main.py:copy_full_report
- def _mkt:141 <- v3_report_codes.py:ap_note
- def ap_note:146 - B600: one read of a server lane by the phone. Counted only in market hours. age = seconds old of the data held after this read <- main.py:ap_note, main.py:app_main, main.py:server_boxes_poll, main.py:server_desk_poll
- def old_line:163 - B666 (owner 23 Dec 10:45 "दोनों जारी करो"): the server answers with its last report when RAM is low or a new one is still being built, and says so in <- main.py:app_main, main.py:copy_brief_report, main.py:copy_full_report
- def ap_line:177 - B600: AP|q ok/fail max Ns@hh:mm|b ...|d ... for today, or a plain note when the app was not open in market hours today. <- main.py:app_main, main.py:copy_full_report, v3_report_codes.py:brief_lines
- def restore_today:193 - B600: a saved {'_day': ..., ...} dict back only if it is today's, else {}. <- main.py:app_main, main.py:phone_stats_keeper
- def _d1:200 - 2026-12-30 -> 30-12.
- def brief_lines:206 - B725: the phone's own part of the ONE short report, after the server's #4 and before END. ctx: ver, ota (OTA state), next, doctor_at, findings (level, area, wha <- main.py:app_main, main.py:copy_brief_report
- def add:211 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
- def ph:221
- def hp:226
- def dr:233
- def brief_join:256 - The whole copy: the server's part, the phone's part inside #4 (COV stays near the end), END with the number of lines, so a cut paste shows. <- main.py:app_main, main.py:copy_brief_report
- def brief_add:264 - B733: the phone's #5-#7 go in before COV, and END counts the lines again, so a cut paste still shows. <- main.py:app_main, main.py:v3_brief_put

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

## src/v3_server_desk.py (283 lines) B278 phone-side helpers for the server desk (pure, no Flet): turn the server's Super Five, order book, report and advice into
- def fresh:11 - A server table is usable only while it is recent. <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:ws_px, clone_v2_gateway.py:ws_px_live, main.py:app_main
- def super_five_rows:18 - [(symbol, bias arrow, text, colour, reasons_text)] for the server Super Five; [] when the table is old or empty.
- def close_reason:32 <- delta_demo.py:Demo, delta_demo.py:manage, main.py:app_main, main.py:server_away_section
- def order_line:37 - One order -> (text, colour). Colour: green profit, red loss, yellow near the stop-loss / waiting. <- main.py:app_main, main.py:closed_row, main.py:desk_positions_build, main.py:desk_trade_row
- def order_status:59 - B301: open order -> (big profit/loss text, colour, plain status line) saying whether stop and target are set / not yet hit. <- main.py:app_main, main.py:desk_positions_build, main.py:server_paper_section
- def order_tag:84 - B301: 'सौदा 1/2 • एंट्री ₹94.10 • 10:21 बजे • मात्रा 585' so two orders on the same contract can be told apart. <- main.py:app_main, main.py:desk_positions_build
- def bot_day_lines:102 - B710: Home's stop row from the book's "bot_day": (state text, stopped?, button label, small line) or None (old server, market over, bot off on the Options page) <- main.py:app_main, main.py:bot_hold_row
- def step_mark:118 - B710 (owner 29 Dec 11:07): (lots, losses before it) of a trade the 1-3-6 rule took with 3 or 6 lots, else None. `lots` = what the phone knows of it from <- main.py:app_main, main.py:lot_mark
- def report_line:130 <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_lines
- def day_net:137 - B661: one day / week / month row after costs; an older server without the net figure falls back to the gross one. <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_body, v3_server_desk.py:report_line
- def total_line:143 - B661: the total of the days the server sent, after costs. <- main.py:app_main, main.py:desk_orders_body, main.py:desk_period_lines
- def advice_line:152 - (title, reasons text, colour) for one open order. <- main.py:app_main, main.py:desk_advice_body, main.py:desk_positions_build, main.py:position_live_col
- def suggest_lines:164 - Pre-order advice from /paper/suggest -> list of (text, colour).
- def option_entry_lines:175
- def new_alerts:188 - Alerts not shown yet. `seen` is a dict {"close":ts, "advice":ts} that this function advances. Returns [(text, colour)]. <- main.py:app_main, main.py:server_desk_poll
- def own_alerts:205 - B712 (owner 29 Dec, "सूचनाएँ" showed a closed trade's advice three times and the bot's trades): only what the owner's OWN hand trades need. An event stays when  <- main.py:app_main, main.py:server_desk_poll
- def add_alerts:215 - The kept alerts with their time in front; the same words are not written a second time, only their time moves on. <- main.py:app_main, main.py:server_desk_poll
- def live_alerts:223 - What the card shows: an advice goes away once no hand trade of that name is open any more; the note that a trade closed stays. <- main.py:app_main, main.py:build, main.py:desk_alert_card, main.py:report_screen_lines
- def dashboard_split:232 - B303: split the order book into the three dashboard captions. <- main.py:app_main, main.py:desk_orders_body, main.py:desk_positions_build
- def _net:245 <- one_way_day.py:OneWayBot, one_way_day.py:_mark, one_way_day.py:_out, side_share.py:SideShareBot
- def copy_stamp:256 - B719: when the report was last copied. "2026-12-29 13:47" -> "13:47" on that day, "29 दिसं 13:47" after it (yesterday's time stood there as if it were today's). <- main.py:app_main, main.py:report_button_row
- def day_peak:268 - B719: the most money in open trades at one time today, from the server's order book. None when it did not say, or when the kept book is another day's. <- main.py:app_main, main.py:day_rows, main.py:desk_positions_build
- def pnl_head:276 - (big total text, colour, detail line) for dashboard caption 1. <- main.py:app_main, main.py:day_rows, main.py:desk_orders_body, main.py:desk_positions_build

## src/v3_server_scan.py (41 lines) B295: turn the server Scanner table (17 owner filters on 1m/5m/15m for 54 names) into the phone's per-name scan results.
- def table_ready:11 <- main.py:app_main, main.py:refresh_market, main.py:refresh_shared_analysis, main.py:server_scan_apply
- def rows_for:20 <- main.py:app_main, main.py:refresh_shared_analysis, main.py:server_lean, main.py:server_scan_apply
- def status_text:37 <- main.py:app_main, main.py:server_scan_apply, main.py:update_body

## src/v3_side_share.py (74 lines) B729 (owner 31 Dec 09:19 "हाँ, तीनों बनाओ"): the inside of rule 18's row on Home, the paper line "60-70% जिस तरफ़". Words and layout only; the server decides an
uses: v3_morning_page
- def data:10 <- liq_card.py:Card, liq_card.py:build, liq_card.py:sig, main.py:app_main
- def lean:15 - (the word, the side) of a share that counts the votes pointing up. <- crypto_engine.py:Engine, crypto_engine.py:run_votes, v3_side_share.py:Card, v3_side_share.py:name
- class Card:23 <- main.py:app_main, main.py:fund_part, main.py:make, main.py:one
- def side_col:27 <- v3_side_share.py:Card, v3_side_share.py:bar, v3_side_share.py:name
- def bar:31 - How many of the votes point up (left, CALL) and down (right, PUT). <- liq_card.py:Card, liq_card.py:box, v3_side_share.py:Card, v3_side_share.py:name
- def name:40 <- liq_card.py:Card, liq_card.py:box, liq_card.py:build, liq_card.py:line
- def build:57 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile

## src/v3_smart_active_doctor.py (388 lines) 
uses: clone_v2_gateway, filter_wiring_audit, five_engine, v3_four_box_source_readiness, v3_m_forward
- def active_report:3 - Compact cache-only observation; never certify unmeasured functionality. <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def check:10 <- clone_v2_gateway.py:authorized, clone_v2_gateway.py:create_app, main.py:app_main, main.py:update_run_check
- def valid_monotonic_stamp:32 <- v3_smart_active_doctor.py:active_report
- def read_problem:79 <- v3_smart_active_doctor.py:active_report, v3_smart_active_doctor.py:symbol_problems
- def symbol_problems:82 <- v3_smart_active_doctor.py:active_report
- def area_watch_issues:228 - B247 cache-only area watchers. Returns error_report rows ({point,status,code,reason,next}). <- main.py:app_main, main.py:inspect_active, main.py:master_diagnostic_panel
- def add:236 <- active_symbol_budget.py:_add, active_symbol_budget.py:plan_active_symbols, auto_bot.py:AutoBot, auto_bot.py:_before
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

## src/v3_today_move.py (54 lines) B739 (owner 1 Jan 2027 14:13 "हाँ, नियम 19 बनाओ"): the inside of rule 19's row on Home, the paper line "आज की चाल". Words and layout only; the server decides an
uses: v3_morning_page
- def data:10 <- liq_card.py:Card, liq_card.py:build, liq_card.py:sig, main.py:app_main
- def pct:15 <- momentum_card.py:build, momentum_card.py:share, momentum_card.py:side, momentum_card.py:summary
- class Card:19 <- main.py:app_main, main.py:fund_part, main.py:make, main.py:one
- def name:23 <- liq_card.py:Card, liq_card.py:box, liq_card.py:build, liq_card.py:line
- def build:37 <- clone_v2_gateway.py:create_app, clone_v2_gateway.py:paper_cards, main.py:app_main, main.py:desk_tile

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

## src/v3_vote_words.py (33 lines) B720 (owner 30 Dec 13:22 "वोट का परसेंटेज में विरोधाभास है, ऐसा क्यों?"): the words of the bot's weighted vote. "मंदी 100%" stood on two counted votes of seven;
- def good:5 - The server's {"c": counted, "n": votes with a side, "x": against, "k": [names]} or None (an older server). <- main.py:app_main, main.py:side_pill, v3_vote_words.py:line
- def short:15 <- main.py:app_main, main.py:side_pill, page_copy.py:lines
- def thin:19 - Not a strong side: fewer than half of the votes were counted, or as many votes point the other way. <- main.py:app_main, main.py:side_pill
- def line:24 <- crypto_one.py:OnePanel, crypto_one.py:all_coins, crypto_page.py:CryptoPanel, crypto_page.py:capital_box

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

## ops/backup_b707_patch.py (32 lines) B707: add gold's own record rule (gold-trades.jsonl, gold-rule.json) to the nightly backup (records only). Applied once by the away
- def patch:12 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b708_patch.py (32 lines) B708: add the weekend tool's own book (weekend-trades.jsonl, weekend.json) to the nightly backup (records only). Applied once by the away
- def patch:12 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b721_patch.py (32 lines) B721: add the separate paper line "one-way day" (its state, every trade, every day) to the nightly backup (records only). Applied once by the away
- def patch:12 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b723_patch.py (32 lines) B723: add the 09:31 shares that pass both conditions (state, every day, their paper book) to the nightly backup (records only). Applied once by the away
- def patch:12 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b729_patch.py (34 lines) B729: add rule 18 (state, every trade, every day, the votes of every minute: one file a month) and the owner's "stop all new trades" file to the nightly backup 
- def patch:14 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

## ops/backup_b739_patch.py (34 lines) B739: add rule 19 (state, every trade, every day, what it saw every minute: one file a month) to the nightly backup (records only).
- def patch:14 <- crypto_page.py:CryptoPanel, crypto_page.py:set_live, main.py:app_main, main.py:desk_hosts_refresh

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
- def main:209 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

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
- def main:178 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/clone_gateway_timestamp_probe_20261127.py (42 lines) READ-ONLY: does the LOCAL Clone gateway return exchange_trade_timestamp?
- def main:16 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/clone_quote_timestamp_probe_20261127.py (64 lines) READ-ONLY probe: what does Dhan /marketfeed/quote return for last_trade_time?
uses: re
- class NoRedirect:19 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:20 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def client_id:24 <- clone_quote_timestamp_probe_20261127.py:main
- def main:31 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/delta_demo_keymove.py (87 lines) B677 (owner 24 Dec): runs as root (systemd path unit) the moment the phone has sent a Delta TESTNET key.
uses: re
- def env_name:21 <- delta_demo_keymove.py:main
- def main:25 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/make_code_map.py (105 lines) B470: build a map of the BOT KING code (every module, function, class, what it says it does, what it calls, who calls it).
- def first_line:13 <- make_code_map.py:scan
- def calls_of:19 <- make_code_map.py:scan
- def scan:31 <- make_code_map.py:main
- def callers:58 <- make_code_map.py:markdown
- def markdown:72 <- make_code_map.py:main
- def main:90 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/oci_arm_retry.py (213 lines) B464: keeps asking Oracle for a free Ampere A1 machine until one is created (the free pool is often full: "Out of capacity").
uses: v3_equity_session_calendar
- def day_off:23 - B702: weekend or a listed NSE holiday, from the server's one list (v3_equity_session_calendar); without the list only weekends. <- oci_arm_retry.py:market_pause_left
- def market_pause_left:40 - B565 (owner 14 Dec): seconds left in the market-hours pause (Mon-Fri 09:10-15:30 IST), else 0. <- oci_arm_retry.py:run
- def _save:75 <- auto_bot.py:AutoBot, auto_bot.py:_eod_when_off, auto_bot.py:_load, auto_bot.py:_night_step
- def count:84 - B671: tries per hour by answer (cap = no capacity, busy = 429, auth = 400/401/403/404, err = other, net = no connection, made), last 8 days. <- auto_bot.py:compact_lines, auto_bot.py:delta_lines, backup_b676_patch.py:patch, backup_b677_patch.py:patch
- def log:104 <- main.py:app_main, main.py:model, main.py:scan_market, momentum_paper.py:metrics
- def fail_kind:114 <- oci_arm_retry.py:main, oci_arm_retry.py:run
- def made:118 <- oci_arm_retry.py:run
- def main:123 - One run; anything that breaks before the ask (keys, network, image list) is written down too - before B671 it only left a traceback. <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account
- def run:135 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal

## ops/v3_clone_dhan_data_plan_proof_20261124.py (128 lines) Clone Dhan profile entitlement check: one read-only request, no credential output.
uses: dhan_feed
- def show:18 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick, page_copy.py:crypto
- def service_settings:21 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:38 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:62 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_clone_index_ohlc_fallback_evidence_20261124.py (117 lines) Clone index OHLC fallback evidence. Explicit one Dhan read-only request; never output secrets.
uses: dhan_feed
- def show:16 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick, page_copy.py:crypto
- def service_settings:19 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:36 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:55 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_clone_index_provider_shape_one_shot_20261124.py (108 lines) Clone index provider-shape audit. Explicit one Dhan read-only request; never output secrets.
uses: dhan_feed
- def show:13 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick, page_copy.py:crypto
- def service_settings:16 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:33 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:52 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_clone_ltp_envelope_classifier_20261124.py (155 lines) Clone Dhan quote response structure audit: one read-only request, no sensitive data output.
uses: dhan_feed
- def show:18 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick, page_copy.py:crypto
- def service_settings:21 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:38 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:62 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_clone_mixed_quote_evidence_20261124.py (127 lines) Clone mixed equity+index LTP proof: one read-only Dhan request, no credential output.
uses: dhan_feed
- def show:18 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick, page_copy.py:crypto
- def service_settings:21 <- v3_clone_dhan_data_plan_proof_20261124.py:main, v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main
- def classify:38 <- v3_clone_index_ohlc_fallback_evidence_20261124.py:main, v3_clone_index_provider_shape_one_shot_20261124.py:main, v3_clone_ltp_envelope_classifier_20261124.py:main, v3_clone_mixed_quote_evidence_20261124.py:main
- def main:62 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_onepass_root_cause_audit_20261124.py (164 lines) BOT KING V3 single-pass root-cause audit. Read-only, ONE Dhan quote request.
uses: dhan_feed, re
- def emit:23 <- v3_max_feature_audit.py:audit_features, v3_onepass_root_cause_audit_20261124.py:main, v3_onepass_root_cause_audit_20261124.py:quote_audit, v3_v1_clone_channel_parity_readonly_20261124.py:main
- def command:25 <- v3_onepass_root_cause_audit_20261124.py:health, v3_onepass_root_cause_audit_20261124.py:main, v3_onepass_root_cause_audit_20261124.py:proc_env
- def health:32 <- v3_onepass_root_cause_audit_20261124.py:main
- def blob:36 <- v3_onepass_root_cause_audit_20261124.py:main
- def proc_env:39 <- v3_onepass_root_cause_audit_20261124.py:quote_audit
- def quote_audit:51 <- v3_onepass_root_cause_audit_20261124.py:main
- def main:114 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_phone_index_acceptance_20261122.py (50 lines) Classify an existing V3 phone Doctor JSON report without any network requests.
- def assess:15 <- clone_v2_gateway.py:advise_all, clone_v2_gateway.py:auto_advice, clone_v2_gateway.py:create_app, sim_bot.py:World
- def main:38 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_v1_clone_channel_parity_readonly_20261124.py (80 lines) Read-only V1 vs Clone channel comparison. No HTTP broker calls or credential output.
- def emit:9 <- v3_max_feature_audit.py:audit_features, v3_onepass_root_cause_audit_20261124.py:main, v3_onepass_root_cause_audit_20261124.py:quote_audit, v3_v1_clone_channel_parity_readonly_20261124.py:main
- def run:10 <- clone_signal_runner.py:move_study_loop, delta_demo_keymove.py:main, main.py:app_main, main.py:prepare_watch_three_minute_signal
- def unit:15 <- v3_v1_clone_channel_parity_readonly_20261124.py:main
- def token:18 <- v3_v1_clone_channel_parity_readonly_20261124.py:main
- def safe_stamp:28 <- v3_v1_clone_channel_parity_readonly_20261124.py:main
- def main:31 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_v1_clone_renewal_decision_readonly_20261124.py (77 lines) V1/Clone overnight auth-channel cause classifier. No network, token content, or writes.
uses: re
- def output:12 <- v3_v1_clone_renewal_decision_readonly_20261124.py:log_classification, v3_v1_clone_renewal_decision_readonly_20261124.py:main, v3_v1_clone_renewal_decision_readonly_20261124.py:read_expiry, v3_v1_clone_renewal_decision_readonly_20261124.py:unit_info
- def cmd:13 <- v3_v1_clone_renewal_decision_readonly_20261124.py:log_classification, v3_v1_clone_renewal_decision_readonly_20261124.py:main, v3_v1_clone_renewal_decision_readonly_20261124.py:unit_info
- def unit_info:19 <- v3_v1_clone_renewal_decision_readonly_20261124.py:main
- def read_expiry:30 <- v3_v1_clone_renewal_decision_readonly_20261124.py:main
- def log_classification:53 <- v3_v1_clone_renewal_decision_readonly_20261124.py:main
- def main:64 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

## ops/v3_v1_profile_token_truth_20261124.py (75 lines) V1 token profile truth test: ONE read-only Dhan GET. No credential output or changes.
- def show:14 <- crypto_one.py:OnePanel, crypto_one.py:flip, crypto_one.py:pick, page_copy.py:crypto
- class NoRedirect:15 <- clone_dhan_token_install_20261127.py:profile, clone_quote_timestamp_probe_20261127.py:main, oracle_226_client.py:Oracle226Client, oracle_226_client.py:__init__
- def redirect_request:16 <- test_dhan_feed.py:DhanFeedTests, test_dhan_feed.py:test_default_dhan_transport_blocks_redirect_and_environment_proxy
- def main:18 <- clone_signal_runner.py:_run_marked, main.py:app_main, main.py:home_account

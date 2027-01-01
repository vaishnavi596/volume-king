#!/usr/bin/env bash
# B246: server signal runner journal + gateway read-only /signals routes. Analysis only, no orders.
# Run as opc:  bash install_server_away_20261127.sh <commit-sha>
set -Eeuo pipefail
umask 077
SRC="${1:?commit sha}"
BASE="https://raw.githubusercontent.com/vaishnavi596/volume-king"
ROOT="/home/opc/botking-clone-v2-runtime"
SIG="$ROOT/signals"
SERVICE="botking-clone-v2.service"
RUNNER="botking-clone-signal-runner.service"
test "$(id -un)" = "opc" || { echo "BLOCKED: run as opc"; exit 1; }
# B703 (26 Dec): an update that stops half-way (memory, restart of the machine, full disk) must never leave new and old files mixed.
# Before the first runtime file is changed ALL runtime .py files are copied aside in one go (.prev, put in place by one rename) with the mark
# OPEN. The mark goes only when the new version is healthy or everything is back. A run that finds the mark first puts the old files back.
PREV="$ROOT/.prev"
prev_take(){ rm -rf "$PREV.tmp" && mkdir -p "$PREV.tmp/signals" && cp -p "$ROOT"/*.py "$PREV.tmp/" && { ! ls "$SIG"/*.py >/dev/null 2>&1 || cp -p "$SIG"/*.py "$PREV.tmp/signals/"; } \
  && echo "$SRC" > "$PREV.tmp/OPEN" && rm -rf "$PREV" && mv "$PREV.tmp" "$PREV" && { sync -f "$PREV" 2>/dev/null || true; }; }
prev_back(){ local _f _n=0; for _f in "$PREV"/*.py "$PREV"/signals/*.py; do   # one rename per file: never a half-written module
    [ -f "$_f" ] || continue; cp -p "$_f" "$ROOT/${_f#"$PREV"/}.back" && mv -f "$ROOT/${_f#"$PREV"/}.back" "$ROOT/${_f#"$PREV"/}" || return 1; _n=$((_n+1)); done
  rm -f "$PREV/OPEN"; echo "OLD_VERSION_BACK files=$_n"; }
prev_serve(){ sudo systemctl try-restart botking-crypto.service botking-delta-demo.service botking-delta-rules.service 2>/dev/null || true; sudo systemctl restart "$SERVICE" "$RUNNER" || true; }   # the services may have started on new files
if [ -f "$PREV/OPEN" ]; then echo "NOTE: the update to $(head -c 7 "$PREV/OPEN") stopped half-way"; prev_back || { echo "BLOCKED: old files could not be put back"; exit 1; }; prev_serve; fi
sudo systemctl cat "$SERVICE" >/dev/null 2>&1 || { echo "BLOCKED: gateway unit missing or unreadable"; exit 1; }
# B428: this installer may be invoked by an older updater; enforce the B3 gate here too.
GATE_JSON="$(curl -fsSL -m 25 "https://api.github.com/repos/vaishnavi596/volume-king/actions/runs?head_sha=$SRC&event=push&per_page=100" 2>/dev/null)" || GATE_JSON='{"workflow_runs":[]}'   # B428: a failed/limited API call falls through to the ci-green feed below
GATE_STATE="$(python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); rs=[r for r in d.get("workflow_runs",[]) if r.get("name")=="BOT KING CLONE B3 Full Regression Gate (No APK)"]; r=max(rs,key=lambda x:x.get("created_at","")) if rs else None; print("WAITING_FOR_CI" if not r or r.get("status")!="completed" else ("CI_PASS" if r.get("conclusion")=="success" else "CI_FAILED"))' <<< "$GATE_JSON" 2>/dev/null)"
if [ "$GATE_STATE" != "CI_PASS" ]; then   # B428: ci-green is moved by the B3 workflow only after the whole gate passed; its Atom feed (recent commits of that branch) has no rate limit
  # B701: the feed is read whole first and searched after; "curl | grep -q" under pipefail called a hit a miss, because grep stops at the hit and curl then fails
  GREEN_FEED="$(curl -fsSL -m 25 "https://github.com/vaishnavi596/volume-king/commits/ci-green.atom" 2>/dev/null)" || GREEN_FEED=""
  if [[ "$GREEN_FEED" == *"Commit/$SRC"* ]]; then GATE_STATE="CI_PASS"; fi
fi
[ "$GATE_STATE" = "CI_PASS" ] || { echo "BLOCKED: B3 regression gate state=$GATE_STATE"; exit 1; }
TS="$(date +%Y%m%d%H%M%S)"
# B621 (owner 18 Dec "हाँ, जोड़ें"): a check that fails AFTER files were copied (runtime import smoke test) puts every file of this run
# back before it stops, so the runtime never keeps new modules beside the old running gateway (B617 left auto_bot.py without wv_engine.py).
undo_run(){ _rbn=0; while IFS= read -r -d '' _rb; do { cp -p "$_rb" "${_rb%.rollback-$TS}" && _rbn=$((_rbn+1)); } || true; done < <(find /home/opc -maxdepth 3 -name "*.rollback-$TS" -print0 2>/dev/null); echo "UNDONE files=$_rbn"; }
WORK="$(mktemp -d "$ROOT/.upd.XXXXXXXX")"; trap 'if [ -f "$PREV/OPEN" ]; then { prev_back && { [ ! -f "$PREV/LIVE" ] || prev_serve; }; } || echo "FAILED: old files not back yet, the next run tries again"; fi; rm -rf "$WORK"' EXIT
mkdir -p "$SIG"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/clone_v2_gateway.py" -o "$WORK/clone_v2_gateway.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/clone_signal_runner.py" -o "$WORK/clone_signal_runner.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/device_registry.py" -o "$WORK/device_registry.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/dhan_option_metrics.py" -o "$WORK/dhan_option_metrics.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/dhan_feed.py" -o "$WORK/dhan_feed.py"
python3 -m py_compile "$WORK/dhan_feed.py"
grep -Eq "HISTORY_MIN_INTERVAL_SECONDS = [0-9.]+" "$WORK/dhan_feed.py" && grep -q 'QUOTE_MIN_INTERVAL_SECONDS = float(os.environ.get("BOTKING_QUOTE_GAP_S", "1.25"))' "$WORK/dhan_feed.py" && grep -q 'OPTION_CHAIN_INTERVAL_SECONDS = float(os.environ.get("BOTKING_CHAIN_GAP_S", "3.5"))' "$WORK/dhan_feed.py" || { echo "BLOCKED: wrong dhan_feed candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/server_paper_positions.py" -o "$WORK/server_paper_positions.py"
python3 -m py_compile "$WORK/server_paper_positions.py"
grep -q 'def open_option' "$WORK/server_paper_positions.py" || { echo "BLOCKED: wrong paper engine candidate"; exit 1; }
python3 -m py_compile "$WORK/dhan_option_metrics.py"
grep -q 'both CE and PE' "$WORK/dhan_option_metrics.py" || { echo "BLOCKED: wrong option-metrics candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/clone_replay.py" -o "$WORK/clone_replay.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/trade_advisor.py" -o "$WORK/trade_advisor.py"
python3 -m py_compile "$WORK/trade_advisor.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/server_report.py" -o "$WORK/server_report.py"
python3 -m py_compile "$WORK/server_report.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/oi_lock.py" -o "$WORK/oi_lock.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/server_cards.py" -o "$WORK/server_cards.py"
python3 -m py_compile "$WORK/server_cards.py"
grep -q "def build" "$WORK/server_cards.py" || { echo "BLOCKED: wrong server-cards candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/move_study.py" -o "$WORK/move_study.py"
python3 -m py_compile "$WORK/move_study.py"
grep -q "def study" "$WORK/move_study.py" || { echo "BLOCKED: wrong move-study candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/telegram_alerts.py" -o "$WORK/telegram_alerts.py"
python3 -m py_compile "$WORK/telegram_alerts.py"
grep -q "def market_line" "$WORK/telegram_alerts.py" || { echo "BLOCKED: wrong telegram candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/oi_timeline.py" -o "$WORK/oi_timeline.py"
python3 -m py_compile "$WORK/oi_timeline.py"
grep -q "class OiTimeline" "$WORK/oi_timeline.py" || { echo "BLOCKED: wrong oi timeline candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/call_stats.py" -o "$WORK/call_stats.py"
python3 -m py_compile "$WORK/call_stats.py"
grep -q "def summary_lines" "$WORK/call_stats.py" || { echo "BLOCKED: wrong call-stats candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/app_status.py" -o "$WORK/app_status.py"
python3 -m py_compile "$WORK/app_status.py"
grep -q "def summary_lines" "$WORK/app_status.py" || { echo "BLOCKED: wrong app-status candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/app_prefs.py" -o "$WORK/app_prefs.py" && python3 -m py_compile "$WORK/app_prefs.py" && grep -q "def clean" "$WORK/app_prefs.py" || { echo "BLOCKED: app_prefs.py download/compile failed"; exit 1; }   # B550 phone settings on the server
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/deep_record.py" -o "$WORK/deep_record.py" && python3 -m py_compile "$WORK/deep_record.py" && grep -q "class DeepRecord" "$WORK/deep_record.py" || { echo "BLOCKED: deep_record.py download/compile failed"; exit 1; }   # B551 deep record (record only)
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/arm_watch.py" -o "$WORK/arm_watch.py" && python3 -m py_compile "$WORK/arm_watch.py" && grep -q "def cached" "$WORK/arm_watch.py" || { echo "BLOCKED: arm_watch.py download/compile failed"; exit 1; }   # B552 ARM machine caption
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/data_digest.py" -o "$WORK/data_digest.py" && python3 -m py_compile "$WORK/data_digest.py" && grep -q "def age_line" "$WORK/data_digest.py" || { echo "BLOCKED: data_digest.py download/compile failed"; exit 1; }   # B553 coded digest + data ages
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/filter18.py" -o "$WORK/filter18.py"
python3 -m py_compile "$WORK/filter18.py"
grep -q "class Filter18Lock" "$WORK/filter18.py" || { echo "BLOCKED: wrong filter18 candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/history_bank.py" -o "$WORK/history_bank.py"
python3 -m py_compile "$WORK/history_bank.py"
grep -q "class HistoryBank" "$WORK/history_bank.py" || { echo "BLOCKED: wrong history-bank candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/trade_review.py" -o "$WORK/trade_review.py"
python3 -m py_compile "$WORK/trade_review.py"
grep -q "def review_row" "$WORK/trade_review.py" || { echo "BLOCKED: wrong trade-review candidate"; exit 1; }
python3 -m py_compile "$WORK/oi_lock.py"
grep -q "class OiLock" "$WORK/oi_lock.py" || { echo "BLOCKED: wrong OI-lock candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/oi_backtest.py" -o "$WORK/oi_backtest.py"
python3 -m py_compile "$WORK/oi_backtest.py"
grep -q "def maybe_run" "$WORK/oi_backtest.py" || { echo "BLOCKED: wrong OI-backtest candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/pin_login.py" -o "$WORK/pin_login.py"
python3 -m py_compile "$WORK/pin_login.py"
grep -q "class PinVault" "$WORK/pin_login.py" || { echo "BLOCKED: wrong PIN-login candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/brain_memory.py" -o "$WORK/brain_memory.py"
python3 -m py_compile "$WORK/brain_memory.py"
grep -q "class BrainMemory" "$WORK/brain_memory.py" || { echo "BLOCKED: wrong memory-bank candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/box_table.py" -o "$WORK/box_table.py"
python3 -m py_compile "$WORK/box_table.py"
for f in auto_bot.py filter_lab.py server_doctor.py journal_stats.py; do   # B318: paper auto-bot + shadow filter lab
  curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/$f" -o "$WORK/$f" && python3 -m py_compile "$WORK/$f" || { echo "BLOCKED: $f download/compile failed"; exit 1; }
done
grep -q "class AutoBot" "$WORK/auto_bot.py" && grep -q "class Lab" "$WORK/filter_lab.py" && grep -q "class Doctor" "$WORK/server_doctor.py" || { echo "BLOCKED: wrong auto-bot candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/market_flow.py" -o "$WORK/market_flow.py"
python3 -m py_compile "$WORK/market_flow.py"
grep -q "def flow(" "$WORK/market_flow.py" && grep -q "def trade_view(" "$WORK/market_flow.py" || { echo "BLOCKED: wrong market-flow candidate"; exit 1; }
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/wv_engine.py" -o "$WORK/wv_engine.py" && python3 -m py_compile "$WORK/wv_engine.py" && grep -q "def decide" "$WORK/wv_engine.py" || { echo "BLOCKED: wv_engine.py download/compile failed"; exit 1; }   # B621: B617 weighted vote (auto_bot imports it)
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/morning_pick.py" -o "$WORK/morning_pick.py" && python3 -m py_compile "$WORK/morning_pick.py" && grep -q "class MorningBot" "$WORK/morning_pick.py" || { echo "BLOCKED: morning_pick.py download/compile failed"; exit 1; }   # B667: the 09:31 version (gateway + runner import it)
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/night_five.py" -o "$WORK/night_five.py" && python3 -m py_compile "$WORK/night_five.py" && grep -q "^def evening" "$WORK/night_five.py" || { echo "BLOCKED: night_five.py download/compile failed"; exit 1; }   # B712: the evening list of five names (auto_bot, gateway and runner import it)
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/one_way_day.py" -o "$WORK/one_way_day.py" && python3 -m py_compile "$WORK/one_way_day.py" && grep -q "^PAPER_ONLY = True" "$WORK/one_way_day.py" && grep -q "class OneWayBot" "$WORK/one_way_day.py" || { echo "BLOCKED: one_way_day.py download/compile failed"; exit 1; }   # B721: the separate paper line (gateway and report import it)
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/side_share.py" -o "$WORK/side_share.py" && python3 -m py_compile "$WORK/side_share.py" && grep -q "^PAPER_ONLY = True" "$WORK/side_share.py" && grep -q "class SideShareBot" "$WORK/side_share.py" || { echo "BLOCKED: side_share.py download/compile failed"; exit 1; }   # B729: rule 18, a paper line of its own (gateway and report import it)
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/today_move.py" -o "$WORK/today_move.py" && python3 -m py_compile "$WORK/today_move.py" && grep -q "^PAPER_ONLY = True" "$WORK/today_move.py" && grep -q "class TodayMoveBot" "$WORK/today_move.py" || { echo "BLOCKED: today_move.py download/compile failed"; exit 1; }   # B739: rule 19, a paper line of its own (gateway and report import it)
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/rules_book.py" -o "$WORK/rules_book.py" && python3 -m py_compile "$WORK/rules_book.py" && grep -q "^RULES = (" "$WORK/rules_book.py" || { echo "BLOCKED: rules_book.py download/compile failed"; exit 1; }   # B724
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/hold_all.py" -o "$WORK/hold_all.py" && python3 -m py_compile "$WORK/hold_all.py" && grep -q "^class HoldAll" "$WORK/hold_all.py" || { echo "BLOCKED: hold_all.py download/compile failed"; exit 1; }   # B726
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/brief_report.py" -o "$WORK/brief_report.py" && python3 -m py_compile "$WORK/brief_report.py" && grep -q "^PLACED = {" "$WORK/brief_report.py" || { echo "BLOCKED: brief_report.py download/compile failed"; exit 1; }   # B724
# B623 (owner 19 Dec): crypto segment (Delta, paper only). Never blocks the NSE install: a failed crypto download only skips the crypto part.
CRYPTO_OK=0; curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/crypto_engine.py" -o "$WORK/crypto_engine.py" && python3 -m py_compile "$WORK/crypto_engine.py" && grep -q "^LIVE_ORDERS_ENABLED = False" "$WORK/crypto_engine.py" && grep -q "class Engine" "$WORK/crypto_engine.py" && CRYPTO_OK=1 || echo "NOTE: crypto_engine.py skipped"
# B677 (owner 24 Dec "10x, 15%"): SOL hedge on the Delta TESTNET (Demo, play money). Like crypto, a failed download only skips this part.
# The file must keep its testnet-only guard (DEMO_ONLY + the testnet address); otherwise it is not installed.
DEMO_OK=0; curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/delta_demo.py" -o "$WORK/delta_demo.py" && python3 -m py_compile "$WORK/delta_demo.py" && grep -q "^DEMO_ONLY = True" "$WORK/delta_demo.py" && grep -q '^TESTNET = "https://cdn-ind.testnet.deltaex.org"' "$WORK/delta_demo.py" && ! grep -q "api.india.delta.exchange" "$WORK/delta_demo.py" && curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/delta_demo_keymove.py" -o "$WORK/delta_demo_keymove.py" && python3 -m py_compile "$WORK/delta_demo_keymove.py" && DEMO_OK=1 || echo "NOTE: delta_demo.py skipped"
RULES_OK=0; [ "$DEMO_OK" = 1 ] && curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/delta_rules.py" -o "$WORK/delta_rules.py" && python3 -m py_compile "$WORK/delta_rules.py" && grep -q "^DEMO_ONLY = True" "$WORK/delta_rules.py" && grep -q "^TESTNET = dd.TESTNET" "$WORK/delta_rules.py" && ! grep -q "api.india.delta.exchange" "$WORK/delta_rules.py" && RULES_OK=1 || echo "NOTE: delta_rules.py skipped"   # B693 (owner 25 Dec "हाँ, बनाओ"): ETH / BTC / gold rules on the Demo, testnet only like delta_demo.py
# momentum shares (owner 23 Dec, paper only): like crypto, a failed download only skips this part
MOM_OK=0; curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/momentum_paper.py" -o "$WORK/momentum_paper.py" && python3 -m py_compile "$WORK/momentum_paper.py" && grep -q "^LIVE_ORDERS_ENABLED = False" "$WORK/momentum_paper.py" && grep -q "def day_job" "$WORK/momentum_paper.py" && MOM_OK=1 || echo "NOTE: momentum_paper.py skipped"
python3 -m py_compile "$WORK/clone_replay.py"
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/dhan_ws.py" -o "$WORK/dhan_ws.py" && python3 -m py_compile "$WORK/dhan_ws.py" && grep -q "class LiveFeed" "$WORK/dhan_ws.py" || { echo "BLOCKED: dhan_ws.py download/compile failed"; exit 1; }   # B440 live tick feed
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/sim_bot.py" -o "$WORK/sim_bot.py" && python3 -m py_compile "$WORK/sim_bot.py" && grep -q "class World" "$WORK/sim_bot.py" || { echo "BLOCKED: sim_bot.py download/compile failed"; exit 1; }   # B439 nightly simulator
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/botking_autoupdate.sh" -o "$WORK/botking_autoupdate.sh" && bash -n "$WORK/botking_autoupdate.sh" && grep -q "^LIVE_ORDERS_ENABLED\|LIVE_ORDERS_ENABLED = False" "$WORK/botking_autoupdate.sh" && sudo install -m 755 "$WORK/botking_autoupdate.sh" /usr/local/bin/botking-autoupdate.sh || echo "NOTE: updater self-refresh skipped"
# B610 (owner 18 Dec): the Dhan token keeper runs from /opt/bot-king-renewal (B531 installer); refresh its one file here so keeper fixes
# reach the server with the normal update (the timer picks it up on its next 10-minute run; no restart, secrets untouched)
if sudo test -f /opt/bot-king-renewal/backend/dhan_totp_keeper.py; then
  curl -fsSL -m 40 --retry 3 "$BASE/$SRC/backend/dhan_totp_keeper.py" -o "$WORK/dhan_totp_keeper.py" && python3 -m py_compile "$WORK/dhan_totp_keeper.py" \
    && grep -q "def ends_in_market" "$WORK/dhan_totp_keeper.py" && sudo install -m 644 "$WORK/dhan_totp_keeper.py" /opt/bot-king-renewal/backend/dhan_totp_keeper.py \
    && echo "KEEPER_REFRESHED" || echo "NOTE: token keeper refresh skipped"
fi
# B254: check GitHub every 30 minutes (the updater itself decides: apply only while the market is closed)
if sudo systemctl cat botking-autoupdate.timer >/dev/null 2>&1; then
  sudo tee /etc/systemd/system/botking-autoupdate.timer >/dev/null <<'TIMER_U'
[Unit]
Description=BOT KING updater timer (every minute, B273)
[Timer]
OnCalendar=*:*:00
Persistent=false
[Install]
WantedBy=timers.target
TIMER_U
  sudo systemctl daemon-reload && sudo systemctl restart botking-autoupdate.timer || echo "NOTE: timer refresh skipped"
fi
for f in scanner_engine.py v3_live_candle_bridge.py v3_equity_session_calendar.py v3_m_forward.py v3_option_oi_flow.py v3_news_cue.py v3_fut_buildup.py v3_heavyweights.py analysis_quality.py historical_session_window.py five_engine.py filter_wiring_audit.py; do
  curl -fsSL -m 40 --retry 3 "$BASE/$SRC/src/$f" -o "$WORK/$f"
done
for f in oi_timeline.py telegram_alerts.py move_study.py server_cards.py call_stats.py app_status.py filter18.py clone_v2_gateway.py device_registry.py clone_signal_runner.py scanner_engine.py v3_live_candle_bridge.py v3_equity_session_calendar.py v3_m_forward.py v3_option_oi_flow.py v3_news_cue.py v3_fut_buildup.py v3_heavyweights.py analysis_quality.py historical_session_window.py five_engine.py filter_wiring_audit.py; do python3 -m py_compile "$WORK/$f"; done
grep -q '/clone-v2/signals/latest' "$WORK/clone_v2_gateway.py" || { echo "BLOCKED: wrong gateway candidate"; exit 1; }
grep -q 'preview-option' "$WORK/clone_v2_gateway.py" && grep -q 'lot_by_expiry' "$WORK/clone_signal_runner.py" && grep -q 'parse_option_contracts' "$WORK/clone_signal_runner.py" && grep -q 'open-option' "$WORK/clone_v2_gateway.py" && grep -q 'def change_events' "$WORK/clone_signal_runner.py" || { echo "BLOCKED: wrong runner candidate"; exit 1; }
grep -q "futures/candles" "$WORK/clone_v2_gateway.py" && grep -q "parse_future_contracts" "$WORK/clone_signal_runner.py" || { echo "BLOCKED: wrong futures candidate"; exit 1; }
grep -q "snapshot/quotes" "$WORK/clone_v2_gateway.py" && grep -q "def quote_loop" "$WORK/clone_signal_runner.py" || { echo "BLOCKED: wrong quote-lane candidate"; exit 1; }
grep -q "snapshot/chains" "$WORK/clone_v2_gateway.py" && grep -q "snapshot/candles" "$WORK/clone_v2_gateway.py" && grep -q "def box_fetch_loop" "$WORK/clone_signal_runner.py" && grep -q "snapshot/scanner" "$WORK/clone_v2_gateway.py" && grep -q "def scanner_publish" "$WORK/clone_signal_runner.py" && grep -q "def server_quote_price" "$WORK/clone_v2_gateway.py" && grep -q "entry_source" "$WORK/server_paper_positions.py" && grep -q "def report" "$WORK/server_paper_positions.py" && grep -q "def orders" "$WORK/server_paper_positions.py" && grep -q "def durability" "$WORK/clone_signal_runner.py" && grep -q "def build" "$WORK/server_report.py" && grep -q "server-report" "$WORK/clone_v2_gateway.py" && grep -q "def option_entry" "$WORK/trade_advisor.py" && grep -q "paper/option-entry" "$WORK/clone_v2_gateway.py" && grep -q "def assess" "$WORK/trade_advisor.py" && grep -q "paper/advice" "$WORK/clone_v2_gateway.py" && grep -q "def daily_fetch_loop" "$WORK/clone_signal_runner.py" || { echo "BLOCKED: wrong data-store candidate"; exit 1; }
grep -q "snapshot/boxes" "$WORK/clone_v2_gateway.py" && grep -q "def box_refresh" "$WORK/clone_signal_runner.py" && grep -q "def build_row" "$WORK/box_table.py" || { echo "BLOCKED: wrong box-table candidate"; exit 1; }
prev_take || { rm -rf "$PREV.tmp"; echo "BLOCKED: no room for a copy of the running version"; exit 1; }   # B703: from here on every way out either ends healthy or puts this copy back
for f in oi_timeline.py telegram_alerts.py move_study.py server_cards.py call_stats.py app_status.py filter18.py clone_v2_gateway.py device_registry.py dhan_option_metrics.py dhan_feed.py server_paper_positions.py trade_advisor.py server_report.py brain_memory.py pin_login.py oi_backtest.py oi_lock.py history_bank.py; do [ -f "$ROOT/$f" ] && cp -p "$ROOT/$f" "$ROOT/$f.rollback-$TS"; install -m 640 "$WORK/$f" "$ROOT/$f"; done
for f in auto_bot.py filter_lab.py server_doctor.py journal_stats.py; do [ -f "$ROOT/$f" ] && cp -p "$ROOT/$f" "$ROOT/$f.rollback-$TS"; install -m 640 "$WORK/$f" "$ROOT/$f"; done   # B318
[ -f "$ROOT/v3_equity_session_calendar.py" ] && cp -p "$ROOT/v3_equity_session_calendar.py" "$ROOT/v3_equity_session_calendar.py.rollback-$TS"; install -m 640 "$WORK/v3_equity_session_calendar.py" "$ROOT/v3_equity_session_calendar.py"   # B661: the gateway knows the NSE holidays too
[ -f "$ROOT/wv_engine.py" ] && cp -p "$ROOT/wv_engine.py" "$ROOT/wv_engine.py.rollback-$TS"; install -m 640 "$WORK/wv_engine.py" "$ROOT/wv_engine.py"   # B621
[ -f "$ROOT/morning_pick.py" ] && cp -p "$ROOT/morning_pick.py" "$ROOT/morning_pick.py.rollback-$TS"; install -m 640 "$WORK/morning_pick.py" "$ROOT/morning_pick.py"   # B667
[ -f "$SIG/morning_pick.py" ] && cp -p "$SIG/morning_pick.py" "$SIG/morning_pick.py.rollback-$TS"; install -m 600 "$WORK/morning_pick.py" "$SIG/morning_pick.py"   # B667
for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/night_five.py" ] && cp -p "${_d%%:*}/night_five.py" "${_d%%:*}/night_five.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/night_five.py" "${_d%%:*}/night_five.py"; done   # B712
for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/one_way_day.py" ] && cp -p "${_d%%:*}/one_way_day.py" "${_d%%:*}/one_way_day.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/one_way_day.py" "${_d%%:*}/one_way_day.py"; done   # B721
for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/side_share.py" ] && cp -p "${_d%%:*}/side_share.py" "${_d%%:*}/side_share.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/side_share.py" "${_d%%:*}/side_share.py"; done   # B729
for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/today_move.py" ] && cp -p "${_d%%:*}/today_move.py" "${_d%%:*}/today_move.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/today_move.py" "${_d%%:*}/today_move.py"; done   # B739
for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/rules_book.py" ] && cp -p "${_d%%:*}/rules_book.py" "${_d%%:*}/rules_book.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/rules_book.py" "${_d%%:*}/rules_book.py"; done   # B724
for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/hold_all.py" ] && cp -p "${_d%%:*}/hold_all.py" "${_d%%:*}/hold_all.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/hold_all.py" "${_d%%:*}/hold_all.py"; done   # B726
for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/brief_report.py" ] && cp -p "${_d%%:*}/brief_report.py" "${_d%%:*}/brief_report.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/brief_report.py" "${_d%%:*}/brief_report.py"; done   # B724
if [ "$CRYPTO_OK" = 1 ]; then [ -f "$ROOT/crypto_engine.py" ] && cp -p "$ROOT/crypto_engine.py" "$ROOT/crypto_engine.py.rollback-$TS"; install -m 640 "$WORK/crypto_engine.py" "$ROOT/crypto_engine.py"; fi   # B623 (gateway + crypto unit import it)
if [ "$DEMO_OK" = 1 ]; then [ -f "$ROOT/delta_demo.py" ] && cp -p "$ROOT/delta_demo.py" "$ROOT/delta_demo.py.rollback-$TS"; install -m 640 "$WORK/delta_demo.py" "$ROOT/delta_demo.py"; fi   # B677 (gateway + Demo unit import it)
if [ "$RULES_OK" = 1 ]; then [ -f "$ROOT/delta_rules.py" ] && cp -p "$ROOT/delta_rules.py" "$ROOT/delta_rules.py.rollback-$TS"; install -m 640 "$WORK/delta_rules.py" "$ROOT/delta_rules.py"; fi   # B693
if [ "$MOM_OK" = 1 ]; then for _d in "$ROOT:640" "$SIG:600"; do [ -f "${_d%%:*}/momentum_paper.py" ] && cp -p "${_d%%:*}/momentum_paper.py" "${_d%%:*}/momentum_paper.py.rollback-$TS"; install -m "${_d##*:}" "$WORK/momentum_paper.py" "${_d%%:*}/momentum_paper.py"; done; fi   # gateway (card) + runner (evening job)
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && ! grep -q '"momentum-paper.json"' "$_bk"; then sudo -n sed -i 's/("digest.json", PRIV)/("digest.json", PRIV), ("momentum-paper.json", PRIV)/' "$_bk" || true; fi   # nightly backup keeps the holdings
[ -f "$ROOT/app_prefs.py" ] && cp -p "$ROOT/app_prefs.py" "$ROOT/app_prefs.py.rollback-$TS"; install -m 640 "$WORK/app_prefs.py" "$ROOT/app_prefs.py"   # B550
[ -f "$ROOT/deep_record.py" ] && cp -p "$ROOT/deep_record.py" "$ROOT/deep_record.py.rollback-$TS"; install -m 640 "$WORK/deep_record.py" "$ROOT/deep_record.py"   # B551
[ -f "$ROOT/arm_watch.py" ] && cp -p "$ROOT/arm_watch.py" "$ROOT/arm_watch.py.rollback-$TS"; install -m 640 "$WORK/arm_watch.py" "$ROOT/arm_watch.py"   # B552
[ -f "$ROOT/data_digest.py" ] && cp -p "$ROOT/data_digest.py" "$ROOT/data_digest.py.rollback-$TS"; install -m 640 "$WORK/data_digest.py" "$ROOT/data_digest.py"   # B553
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && ! grep -q '"digest.json"' "$_bk"; then sudo -n sed -i 's/("market-flow.jsonl", PRIV)\]/("market-flow.jsonl", PRIV), ("digest.json", PRIV)]/' "$_bk" || true; fi   # B553: the nightly backup keeps the coded digest too
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && ! grep -q '"candles-idx.json"' "$_bk"; then sudo -n sed -i 's/("digest.json", PRIV)\]/("digest.json", PRIV), ("candles-idx.json", PRIV)]/' "$_bk" || true; fi   # B659: the nightly backup keeps the 4 names' 1-minute candle bank
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && ! grep -q '"morning-state.json"' "$_bk"; then sudo -n sed -i '/^FILES = /s/)\]$/), ("morning-state.json", PRIV), ("morning-days.jsonl", PRIV), ("morning-card.json", PRIV), ("morning-vol16.json", PRIV), ("paper_state.json.m931.json", RUNTIME), ("duel-days.jsonl", RUNTIME)]/' "$_bk" || true; fi   # B667: the 09:31 version's record and its paper book
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && ! grep -q 'B668' "$_bk"; then sudo -n /usr/bin/python3.9 - "$_bk" <<'PYB' && echo "BACKUP_LIST_B668 ok" || echo "NOTE: backup list B668 not changed"
import re, sys
p = sys.argv[1]; s = open(p).read()
m = re.search(r"^FILES = \[(.*)\]$", s, re.M)
have = re.findall(r'\("([^"]+)", (PRIV|RUNTIME)\)', m.group(1)) if m else []
want = [("candles-idx.json", "PRIV"), ("paper_state.json.auto.json.tape.json", "RUNTIME"), ("ram-hist.jsonl", "PRIV"), ("chain-stalls.jsonl", "PRIV")]
for w in want:
    if w not in have:
        have.append(w)
line = "FILES = [" + ", ".join('("%s", %s)' % w for w in have) + "]"
s = s[:m.start()] + line + s[m.end():] if m else s
s = s.replace("for f, d in FILES:", "import glob as _g  # B668: today's and yesterday's deep record (every entry, exit and shadow of the day)\nFILES += [(os.path.basename(_p), RUNTIME) for _p in sorted(_g.glob(os.path.join(RUNTIME, 'deep-*.jsonl')))[-2:]]\nfor f, d in FILES:", 1)
assert "B668" in s and line in s
open(p, "w").write(s)
PYB
fi   # B668 (owner 23 Dec "हाँ, इसको लगा दे"): decision tape, RAM / chain-stall logs and the deep record go to the nightly backup too
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && ! grep -q 'B675' "$_bk" && ! grep -q 'B676' "$_bk"; then sudo -n /usr/bin/python3.9 - "$_bk" <<'PYC' && echo "BACKUP_LIST_B675 ok" || echo "NOTE: backup list B675 not changed"
import re, sys
p = sys.argv[1]; s = open(p).read()
m = re.search(r"^FILES = \[(.*)\]$", s, re.M)
add = "".join(', ("%s", %s)' % w for w in (("top5-state.json", "PRIV"), ("top5-days.jsonl", "PRIV"), ("paper_state.json.top5.json", "RUNTIME")) if '"%s"' % w[0] not in m.group(1))
s = s[:m.end(1)] + add + s[m.end(1):]
put = '    c, _ = api("PUT", path, body)\n'
again = '    if c == 409:   # B675: another file was saved in the same second\n        time.sleep(4); g, j = api("GET", path); body.update({"sha": j["sha"]} if g == 200 else {}); c, _ = api("PUT", path, body)\n'
s = s.replace(put, put + again, 1) if s.count(put) == 1 else s + "\n# B675\n"
compile(s, p, "exec")
assert "B675" in s
open(p, "w").write(s)
PYC
fi   # B675: the five-a-day version's record and paper book are backed up too; a save refused because another one came in the same second is tried once more (a backup by hand lost paper_state.json on 24 Dec)
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && ! grep -q 'B676' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b676_patch.py" -o "$WORK/backup_b676_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b676_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback-$TS" ] && sudo -n cp -p "$_bk.rollback-$TS" "$_bk"; echo "NOTE: backup B676 not changed"; }; fi   # B676 (owner 24 Dec): retry, shrink guard (held/), filter votes / bid-ask / cut rows / day files in the backup, backup-last.json
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B676' "$_bk" && ! grep -q 'B677 demo records' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b677_patch.py" -o "$WORK/backup_b677_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback77-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b677_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback77-$TS" ] && sudo -n cp -p "$_bk.rollback77-$TS" "$_bk"; echo "NOTE: backup B677 not changed"; }; fi   # B677: Delta Demo records (demo.json, trades.jsonl, settings.json) in the nightly backup; never keys
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B677 demo records' "$_bk" && ! grep -q 'B681 settings logs' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b681_patch.py" -o "$WORK/backup_b681_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback81-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b681_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback81-$TS" ] && sudo -n cp -p "$_bk.rollback81-$TS" "$_bk"; echo "NOTE: backup B681 not changed"; }; fi   # B681: settings change logs (paper crypto, Demo) + paper crypto settings in the nightly backup
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B676' "$_bk" && ! grep -q 'B686 count repair' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b686_patch.py" -o "$WORK/backup_b686_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback86-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b686_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback86-$TS" ] && sudo -n cp -p "$_bk.rollback86-$TS" "$_bk"; echo "NOTE: backup B686 not changed"; }; fi   # B686 (owner 24 Dec "हाँ, तीनों भेज दो"): the B675 step ran again inside B676's put() and broke the count (files arrived, ok 0 / fail 20+); its lines come out, and the B675 step never runs where B676 is in
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B681 settings logs' "$_bk" && ! grep -q 'B690 crypto lines' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b690_patch.py" -o "$WORK/backup_b690_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback90-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b690_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback90-$TS" ] && sudo -n cp -p "$_bk.rollback90-$TS" "$_bk"; echo "NOTE: backup B690 not changed"; }; fi   # B690 (owner 25 Dec "दोनों शुरू करो"): crypto auto-bot line records (every trade with its votes and price path, signal changes, filter counts per day and coin) in the nightly backup
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B690 crypto lines' "$_bk" && ! grep -q 'B693 demo rules' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b693_patch.py" -o "$WORK/backup_b693_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback93-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b693_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback93-$TS" ] && sudo -n cp -p "$_bk.rollback93-$TS" "$_bk"; echo "NOTE: backup B693 not changed"; }; fi   # B693: the Demo rules' records (every Demo trade, every 4-hour signal, the record table's trades, settings and their log), never the key files
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B693 demo rules' "$_bk" && ! grep -q 'B707 gold rule' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b707_patch.py" -o "$WORK/backup_b707_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback107-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b707_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback107-$TS" ] && sudo -n cp -p "$_bk.rollback107-$TS" "$_bk"; echo "NOTE: backup B707 not changed"; }; fi   # B707 (owner 26 Dec): gold's own record rule (every record trade, its state) in the nightly backup
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B707 gold rule' "$_bk" && ! grep -q 'B708 weekend tool' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b708_patch.py" -o "$WORK/backup_b708_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback108-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b708_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback108-$TS" ] && sudo -n cp -p "$_bk.rollback108-$TS" "$_bk"; echo "NOTE: backup B708 not changed"; }; fi   # B708 (owner 26 Dec "हाँ, पेपर पर बनाओ"): the weekend tool's own book (every paper trade and the Sat 09:00 record line, its state) in the nightly backup
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B676' "$_bk" && ! grep -q 'B721 one-way day' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b721_patch.py" -o "$WORK/backup_b721_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback121-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b721_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback121-$TS" ] && sudo -n cp -p "$_bk.rollback121-$TS" "$_bk"; echo "NOTE: backup B721 not changed"; }; fi   # B721 (owner 30 Dec "हाँ, बनवाओ"): the paper line "एक तरफ़ा दिन", its state, every trade and every day, in the nightly backup
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B676' "$_bk" && ! grep -q 'B723 strict five' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b723_patch.py" -o "$WORK/backup_b723_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback123-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b723_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback123-$TS" ] && sudo -n cp -p "$_bk.rollback123-$TS" "$_bk"; echo "NOTE: backup B723 not changed"; }; fi   # B723 (owner 30 Dec): the 09:31 shares that pass both conditions, their state, day file and paper book, in the nightly backup
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B676' "$_bk" && ! grep -q 'B729 rule 18' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b729_patch.py" -o "$WORK/backup_b729_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback129-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b729_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback129-$TS" ] && sudo -n cp -p "$_bk.rollback129-$TS" "$_bk"; echo "NOTE: backup B729 not changed"; }; fi   # B729: rule 18 (state, every trade, every day, every minute's votes) and the "stop all new trades" file in the nightly backup
_bk=/usr/local/bin/botking-journal-backup.py; if [ -f "$_bk" ] && grep -q 'B676' "$_bk" && ! grep -q 'B739 rule 19' "$_bk"; then curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/backup_b739_patch.py" -o "$WORK/backup_b739_patch.py" && sudo -n cp -p "$_bk" "$_bk.rollback139-$TS" && sudo -n /usr/bin/python3.9 "$WORK/backup_b739_patch.py" "$_bk" && sudo -n /usr/bin/python3.9 -m py_compile "$_bk" || { [ -f "$_bk.rollback139-$TS" ] && sudo -n cp -p "$_bk.rollback139-$TS" "$_bk"; echo "NOTE: backup B729 not changed"; }; fi   # B729: rule 18 (state, every trade, every day, every minute's votes) and the "stop all new trades" file in the nightly backup
curl -fsSL -m 40 --retry 3 "$BASE/$SRC/ops/oci_arm_retry.py" -o "$WORK/oci_arm_retry.py" && python3 -m py_compile "$WORK/oci_arm_retry.py" && for _arm in /home/opc/oci_arm_retry.py /home/opc/ops/oci_arm_retry.py /home/opc/botking-clone-v2-runtime/oci_arm_retry.py; do [ -f "$_arm" ] && cp -p "$_arm" "$_arm.rollback-$TS" && install -m 750 "$WORK/oci_arm_retry.py" "$_arm"; done; true   # B552: the retry script (where a copy already runs) also writes its latest result
for f in filter_lab.py server_doctor.py; do [ -f "$SIG/$f" ] && cp -p "$SIG/$f" "$SIG/$f.rollback-$TS"; install -m 600 "$WORK/$f" "$SIG/$f"; done   # B318 (runner imports)
[ -f "$ROOT/trade_review.py" ] && cp -p "$ROOT/trade_review.py" "$ROOT/trade_review.py.rollback-$TS"; install -m 640 "$WORK/trade_review.py" "$ROOT/trade_review.py"
for f in oi_timeline.py telegram_alerts.py move_study.py server_cards.py call_stats.py app_status.py filter18.py clone_replay.py clone_signal_runner.py box_table.py oi_lock.py history_bank.py trade_review.py scanner_engine.py v3_live_candle_bridge.py v3_equity_session_calendar.py v3_m_forward.py v3_option_oi_flow.py v3_news_cue.py v3_fut_buildup.py v3_heavyweights.py analysis_quality.py historical_session_window.py five_engine.py filter_wiring_audit.py; do
  [ -f "$SIG/$f" ] && cp -p "$SIG/$f" "$SIG/$f.rollback-$TS"; install -m 600 "$WORK/$f" "$SIG/$f"
done
# Install market_flow as an explicit additive module; preserve legacy installer file-list contracts.
[ -f "$ROOT/market_flow.py" ] && cp -p "$ROOT/market_flow.py" "$ROOT/market_flow.py.rollback-$TS"
install -m 640 "$WORK/market_flow.py" "$ROOT/market_flow.py"
[ -f "$SIG/market_flow.py" ] && cp -p "$SIG/market_flow.py" "$SIG/market_flow.py.rollback-$TS"
install -m 600 "$WORK/market_flow.py" "$SIG/market_flow.py"
[ -f "$ROOT/dhan_ws.py" ] && cp -p "$ROOT/dhan_ws.py" "$ROOT/dhan_ws.py.rollback-$TS"; install -m 640 "$WORK/dhan_ws.py" "$ROOT/dhan_ws.py"   # B440 (gateway imports it)
[ -f "$SIG/sim_bot.py" ] && cp -p "$SIG/sim_bot.py" "$SIG/sim_bot.py.rollback-$TS"; install -m 600 "$WORK/sim_bot.py" "$SIG/sim_bot.py"   # B439
python3 -m py_compile "$ROOT/market_flow.py"
# B427: prove the exact module used by AutoBot exists in the runtime and imports before restarting the gateway.
test -s "$ROOT/market_flow.py" || { echo "BLOCKED: market_flow.py missing after runtime install"; undo_run; exit 1; }
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import market_flow, wv_engine; from auto_bot import AutoBot; assert callable(market_flow.flow) and callable(market_flow.trade_view) and callable(wv_engine.decide) and AutoBot' || { echo "BLOCKED: runtime market_flow/AutoBot import smoke test failed"; undo_run; exit 1; }
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import morning_pick; from server_paper_positions import PaperBooks, PaperEngine; assert morning_pick.MorningBot and morning_pick.FiveBot and morning_pick.StrictBot and morning_pick.EveningJob and PaperBooks(PaperEngine(), PaperEngine())' || { echo "BLOCKED: runtime morning_pick import smoke test failed"; undo_run; exit 1; }   # B667
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import one_way_day; assert one_way_day.PAPER_ONLY and one_way_day.OneWayBot' || { echo "BLOCKED: runtime one_way_day import smoke test failed"; undo_run; exit 1; }   # B721
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import side_share; assert side_share.PAPER_ONLY and side_share.SideShareBot' || { echo "BLOCKED: runtime side_share import smoke test failed"; undo_run; exit 1; }   # B729
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import today_move; assert today_move.PAPER_ONLY and today_move.TodayMoveBot' || { echo "BLOCKED: runtime today_move import smoke test failed"; undo_run; exit 1; }   # B739
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import rules_book; assert len(rules_book.RULES) >= 17 and not rules_book.missing(rules_book.collect({}, 1.8e9))' || { echo "BLOCKED: runtime rules_book import smoke test failed"; undo_run; exit 1; }   # B724
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import hold_all; assert hold_all.HoldAll("/nonexistent").on() is False' || { echo "BLOCKED: runtime hold_all import smoke test failed"; undo_run; exit 1; }   # B726
PYTHONPATH="$ROOT" /usr/bin/python3.9 -c 'import brief_report; assert brief_report.PLACED and brief_report.text' || { echo "BLOCKED: runtime brief_report import smoke test failed"; undo_run; exit 1; }   # B724
if ! sudo systemctl cat "$RUNNER" >/dev/null 2>&1; then
  sudo tee /etc/systemd/system/$RUNNER >/dev/null <<'U'
[Unit]
Description=BOT KING Clone read-only signal runner (analysis only, no orders)
After=botking-clone-v2.service
Wants=botking-clone-v2.service

[Service]
Type=simple
User=opc
WorkingDirectory=/home/opc/botking-clone-v2-runtime/signals
ExecStart=/usr/bin/python3.9 /home/opc/botking-clone-v2-runtime/signals/clone_signal_runner.py
Restart=on-failure
RestartSec=30
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
U
  sudo systemctl daemon-reload
fi
# B288: replay as its own service (never inside the updater run)
sudo tee /etc/systemd/system/botking-replay.service >/dev/null <<'RU' || echo "NOTE: replay unit not created"
[Unit]
Description=BOT KING history replay (read-only analysis, no orders)
[Service]
Type=oneshot
User=opc
WorkingDirectory=/home/opc/botking-clone-v2-runtime/signals
ExecStart=/usr/bin/timeout 900 /usr/bin/python3.9 /home/opc/botking-clone-v2-runtime/signals/clone_replay.py
Nice=10
OOMScoreAdjust=500
MemoryAccounting=yes
MemoryMax=300M
RU
# B586 S8 (owner 15 Dec): RAM order on the 945 MB server - if memory runs out the kernel stops the report child (+1000, set by the report
# itself) and the replay (+500) first, the runner next and the gateway (paper engine) last. Drop-ins only; the units stay as they are.
# B594 (owner 16 Dec): per-service RAM limits, soft (MemoryHigh only slows/reclaims that one service, never kills it) - gateway 600 MB incl.
# its report child, runner 260 MB; MALLOC_ARENA_MAX=2 stops glibc keeping one memory arena per thread (the many-thread gateway grew to
# 380-440 MB and its RAM guard restarted it); MemoryAccounting so the report can show each service's real RAM. Same file as B586, so a
# half-done install leaves either the old or the new file, never two.
for _u in botking-clone-v2.service:-300:600M botking-clone-signal-runner.service:-200:260M; do
  _n="${_u%%:*}"; _r="${_u#*:}"
  sudo mkdir -p "/etc/systemd/system/$_n.d" && printf '[Service]\nOOMScoreAdjust=%s\nMemoryAccounting=yes\nMemoryHigh=%s\nEnvironment=MALLOC_ARENA_MAX=2\n' "${_r%%:*}" "${_r#*:}" | sudo tee "/etc/systemd/system/$_n.d/b586-ram.conf.tmp" >/dev/null && sudo mv -f "/etc/systemd/system/$_n.d/b586-ram.conf.tmp" "/etc/systemd/system/$_n.d/b586-ram.conf" || echo "NOTE: $_n RAM order skipped"
done
sudo systemctl daemon-reload || echo "NOTE: daemon-reload skipped"
sudo systemctl enable "$RUNNER" >/dev/null 2>&1 || true
# B440: 1 GB RAM - make sure there is a 2 GB swap file (once; never fails the install)
if [ "$(awk '/SwapTotal/ {print $2}' /proc/meminfo)" -lt 1500000 ] && [ ! -f /swapfile-botking ] && [ "$(df -Pk / | awk 'NR==2 {print $4}')" -gt 6000000 ]; then
  { sudo fallocate -l 2G /swapfile-botking || sudo dd if=/dev/zero of=/swapfile-botking bs=1M count=2048 status=none; } && sudo chmod 600 /swapfile-botking && sudo mkswap /swapfile-botking >/dev/null && sudo swapon /swapfile-botking && { grep -q swapfile-botking /etc/fstab || echo "/swapfile-botking none swap sw 0 0" | sudo tee -a /etc/fstab >/dev/null; } && echo "NOTE: 2 GB swap added" || echo "NOTE: swap add skipped"
fi
# B623 (owner 19 Dec): crypto paper service - its own unit, hard RAM cap 60 MB, killed FIRST if memory runs out (OOMScoreAdjust 900),
# low CPU/priority, so BOT KING NSE (gateway -300, runner -200) is never disturbed. The engine itself goes light in NSE hours and pauses
# below the free-RAM floor. Every step here is "|| NOTE" - the NSE install never fails because of crypto.
if [ "$CRYPTO_OK" = 1 ] || [ -f "$ROOT/crypto_engine.py" ]; then
  _CPRIV="$(systemctl show "$SERVICE" -p Environment --value 2>/dev/null | tr ' ' '\n' | sed -n 's/^BOTKING_PRIVATE_DIR=//p' | head -1)"; _CPRIV="${_CPRIV:-/home/opc/botking-clone-v2-private}"
  printf '[Unit]\nDescription=BOT KING crypto paper engine (Delta public data, PAPER ONLY, no orders)\nAfter=network-online.target\n\n[Service]\nType=simple\nUser=opc\nWorkingDirectory=%s\nEnvironment=BOTKING_PRIVATE_DIR=%s\nEnvironment=MALLOC_ARENA_MAX=2\nExecStart=/usr/bin/python3.9 -u %s/crypto_engine.py\nRestart=always\nRestartSec=30\nNice=15\nCPUQuota=20%%\nMemoryAccounting=yes\nMemoryHigh=50M\nMemoryMax=60M\nOOMScoreAdjust=900\nNoNewPrivileges=true\n\n[Install]\nWantedBy=multi-user.target\n' "$ROOT" "$_CPRIV" "$ROOT" | sudo tee /etc/systemd/system/botking-crypto.service.tmp >/dev/null && sudo mv -f /etc/systemd/system/botking-crypto.service.tmp /etc/systemd/system/botking-crypto.service && sudo systemctl daemon-reload && sudo systemctl enable botking-crypto.service >/dev/null 2>&1 && echo "NOTE: crypto unit ready" || echo "NOTE: crypto unit skipped"
  # nightly GitHub backup also keeps the crypto ledger and ladders (adds two rows to the existing list once)
  [ -f /usr/local/bin/botking-journal-backup.py ] && ! grep -q 'crypto/ledger.jsonl' /usr/local/bin/botking-journal-backup.py && sudo cp -p /usr/local/bin/botking-journal-backup.py /usr/local/bin/botking-journal-backup.py.rollback-$TS && sudo sed -i 's|("digest.json", PRIV)\]|("digest.json", PRIV), ("crypto/ledger.jsonl", PRIV), ("crypto/engine.json", PRIV)]|' /usr/local/bin/botking-journal-backup.py && sudo python3 -m py_compile /usr/local/bin/botking-journal-backup.py && echo "NOTE: crypto backup rows added" || true
fi
# B677 (owner 24 Dec): Demo service - own unit, RAM cap 40 MB, killed first if memory runs out, low priority. Keys come from a
# root-only file (EnvironmentFile is read by systemd as root; the service itself runs as opc). A root path unit moves a key the
# phone sent into that file at once. Every step is "|| NOTE": the NSE install never fails because of the Demo.
if [ "$DEMO_OK" = 1 ] || [ -f "$ROOT/delta_demo.py" ]; then
  _DPRIV="$(systemctl show "$SERVICE" -p Environment --value 2>/dev/null | tr ' ' '\n' | sed -n 's/^BOTKING_PRIVATE_DIR=//p' | head -1)"; _DPRIV="${_DPRIV:-/home/opc/botking-clone-v2-private}"
  { sudo mkdir -p /etc/botking-delta-demo /usr/local/lib/botking && sudo chmod 700 /etc/botking-delta-demo && mkdir -p "$_DPRIV/delta-demo" && chmod 700 "$_DPRIV/delta-demo"; } || echo "NOTE: demo dirs skipped"
  [ "$DEMO_OK" = 1 ] && { sudo install -m 700 -o root -g root "$WORK/delta_demo_keymove.py" /usr/local/lib/botking/delta_demo_keymove.py || echo "NOTE: demo key helper skipped"; }
  printf '[Unit]\nDescription=BOT KING Delta TESTNET demo (SOL hedge, play money, no real-money path)\nAfter=network-online.target\n\n[Service]\nType=simple\nUser=opc\nWorkingDirectory=%s\nEnvironment=BOTKING_PRIVATE_DIR=%s\nEnvironment=MALLOC_ARENA_MAX=2\nEnvironmentFile=-/etc/botking-delta-demo/keys.env\nExecStart=/usr/bin/python3.9 -u %s/delta_demo.py\nRestart=always\nRestartSec=30\nNice=15\nCPUQuota=10%%\nMemoryAccounting=yes\nMemoryHigh=32M\nMemoryMax=40M\nOOMScoreAdjust=950\nNoNewPrivileges=true\n\n[Install]\nWantedBy=multi-user.target\n' "$ROOT" "$_DPRIV" "$ROOT" | sudo tee /etc/systemd/system/botking-delta-demo.service >/dev/null || echo "NOTE: demo unit skipped"
  printf '[Unit]\nDescription=BOT KING demo key moved into the root-only file\n\n[Service]\nType=oneshot\nExecStart=/usr/bin/python3 /usr/local/lib/botking/delta_demo_keymove.py %s\n' "$_DPRIV" | sudo tee /etc/systemd/system/botking-delta-key.service >/dev/null || true
  printf '[Unit]\nDescription=BOT KING demo key inbox watch\n\n[Path]\nPathExists=%s/delta-demo/inbox-L.json\nPathExists=%s/delta-demo/inbox-S.json\nPathExists=%s/delta-demo/inbox-A.json\nPathExists=%s/delta-demo/inbox-B.json\nPathExists=%s/delta-demo/inbox-C.json\nUnit=botking-delta-key.service\n\n[Install]\nWantedBy=multi-user.target\n' "$_DPRIV" "$_DPRIV" "$_DPRIV" "$_DPRIV" "$_DPRIV" | sudo tee /etc/systemd/system/botking-delta-key.path >/dev/null || true
  if [ -f "$ROOT/delta_rules.py" ]; then   # B693: the rules service - own unit, same caps as the SOL Demo, same root-only key file, own folder
    mkdir -p "$_DPRIV/delta-rules" && chmod 700 "$_DPRIV/delta-rules" || true
    printf '[Unit]\nDescription=BOT KING Delta TESTNET demo rules (ETH 3+2 hedge, BTC 4-hour trend, gold 2x line; play money, no real-money path)\nAfter=network-online.target\n\n[Service]\nType=simple\nUser=opc\nWorkingDirectory=%s\nEnvironment=BOTKING_PRIVATE_DIR=%s\nEnvironment=MALLOC_ARENA_MAX=2\nEnvironmentFile=-/etc/botking-delta-demo/keys.env\nExecStart=/usr/bin/python3.9 -u %s/delta_rules.py\nRestart=always\nRestartSec=30\nNice=15\nCPUQuota=10%%\nMemoryAccounting=yes\nMemoryHigh=32M\nMemoryMax=40M\nOOMScoreAdjust=950\nNoNewPrivileges=true\n\n[Install]\nWantedBy=multi-user.target\n' "$ROOT" "$_DPRIV" "$ROOT" | sudo tee /etc/systemd/system/botking-delta-rules.service >/dev/null || echo "NOTE: rules unit skipped"
  fi
  { sudo systemctl daemon-reload && sudo systemctl enable --now botking-delta-key.path >/dev/null 2>&1 && sudo systemctl enable botking-delta-demo.service >/dev/null 2>&1; { [ ! -f /etc/systemd/system/botking-delta-rules.service ] || sudo systemctl enable botking-delta-rules.service >/dev/null 2>&1; }; } || echo "NOTE: demo enable skipped"
fi
touch "$PREV/LIVE"   # B703: from here on "back" also means starting the services again
sudo systemctl restart "$SERVICE" "$RUNNER"
# B429: the gateway needs more than 5 s to come up on this small server (big state files); wait up to 90 s for health instead of rolling back at once
HEALTH_OK=0
for _i in $(seq 1 45); do
  sleep 2
  if test "$(systemctl is-active "$SERVICE")" = active && curl -fsS -m 5 -o /dev/null http://127.0.0.1:8002/clone-v2/health; then HEALTH_OK=1; break; fi
done
if [ "$HEALTH_OK" = 1 ]; then
  rm -f "$PREV/OPEN"   # B703
  echo "SERVER_AWAY_INSTALL_OK gateway=$(systemctl is-active "$SERVICE") runner=$(systemctl is-active "$RUNNER")"
  [ -f /etc/systemd/system/botking-crypto.service ] && { sudo systemctl restart botking-crypto.service && echo "CRYPTO $(systemctl is-active botking-crypto.service)" || echo "NOTE: crypto start skipped"; }   # B623
  [ -f /etc/systemd/system/botking-delta-demo.service ] && { sudo systemctl restart botking-delta-demo.service && echo "DEMO $(systemctl is-active botking-delta-demo.service)" || echo "NOTE: demo start skipped"; }   # B677
  [ -f /etc/systemd/system/botking-delta-rules.service ] && { sudo systemctl restart botking-delta-rules.service && echo "RULES $(systemctl is-active botking-delta-rules.service)" || echo "NOTE: rules start skipped"; }   # B693
  if [ "$(TZ=Asia/Kolkata date +%H)" -ge 16 ] || [ "$(TZ=Asia/Kolkata date +%u)" -ge 6 ] || [ "$(TZ=Asia/Kolkata date +%H)" -lt 9 ]; then
    sudo systemctl start --no-block botking-replay.service || echo "REPLAY_SKIPPED"
  fi
else
  # B597 (16 Dec): say WHY first (service state, health HTTP code, free RAM), keep the gateway's last log lines in the private install log,
  # then roll back EVERY file this run replaced (ROOT, signals, ARM retry copies) - not only the gateway - and restart both services,
  # so a failed install never leaves new modules beside the old gateway.
  echo "FAIL_WHY gw=$(systemctl is-active "$SERVICE") rn=$(systemctl is-active "$RUNNER") http=$(curl -s -o /dev/null -m 5 -w '%{http_code}' http://127.0.0.1:8002/clone-v2/health) avMB=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"
  { sudo journalctl -u "$SERVICE" -n 8 --no-pager -o cat 2>/dev/null | cut -c1-160 | sed 's/^/GWLOG /'; } || true
  echo "FAILED: rolling back all files of this run"
  _rbn=0
  while IFS= read -r -d '' _rb; do { cp -p "$_rb" "${_rb%.rollback-$TS}" && _rbn=$((_rbn+1)); } || true; done < <(find /home/opc -maxdepth 3 -name "*.rollback-$TS" -print0 2>/dev/null)
  prev_back || true   # B703: the whole copy, before the services start again
  sudo systemctl try-restart botking-crypto.service 2>/dev/null || true   # B623: the crypto service goes back to its old file too
  sudo systemctl try-restart botking-delta-demo.service 2>/dev/null || true   # B677
  sudo systemctl try-restart botking-delta-rules.service 2>/dev/null || true   # B693
  sudo systemctl restart "$SERVICE" "$RUNNER" || true; sleep 3
  echo "ROLLED_BACK files=$_rbn gateway=$(systemctl is-active "$SERVICE") runner=$(systemctl is-active "$RUNNER")"; exit 1
fi

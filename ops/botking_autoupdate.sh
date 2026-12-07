#!/usr/bin/env bash
# Server auto-updater. Runs as opc via a systemd timer EVERY MINUTE (B273). The check is a conditional GitHub request (ETag: an unchanged
# branch costs nothing). New code is applied AT ONCE while the market is closed (Mon-Fri before 09:00 or from 15:45 IST, all weekend);
# during market hours only a commit whose message contains [live-ok] is applied at once, others wait for the close. Never touches live orders.
set -uo pipefail
ARG="${1:-}"
REPO="vaishnavi596/volume-king"
BRANCH="pilot/v1-pure-original-clone-phone-20261120"
PRIV="/home/opc/botking-clone-v2-private"
STATE="$PRIV/autoupdate-applied.sha"
APPLIED_AT="$PRIV/autoupdate-applied.at"
STATUS="$PRIV/autoupdate-status.json"
mkdir -p "$PRIV"
exec 9>"$PRIV/autoupdate.lock"; flock -n 9 || exit 0
RP="$PRIV/replay-latest.json"
replay(){ [ -f /home/opc/botking-clone-v2-runtime/signals/clone_replay.py ] || return 0
  # only when missing or older than 20 hours (a check every 30 min must not re-run a 5-minute replay)
  if [ ! -f "$RP" ] || [ -n "$(find "$RP" -mmin +1200 2>/dev/null)" ] || [ "${1:-}" = "now" ]; then
    # B288: the replay (5-25 min) runs as its OWN service, so the updater is free again at once and phone buttons (server control) are answered within a minute.
    if systemctl cat botking-replay.service >/dev/null 2>&1; then sudo systemctl start --no-block botking-replay.service >/dev/null 2>&1 || true
    else (cd /home/opc/botking-clone-v2-runtime/signals && timeout 900 python3.9 clone_replay.py >/dev/null 2>&1) || true; fi
  fi; }
status(){ printf '{"at":"%s","applied_at":"%s","sha":"%s","result":"%s"}\n' "$(TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST')" "$(cat "$APPLIED_AT" 2>/dev/null)" "$1" "$2" > "$STATUS.tmp" && mv "$STATUS.tmp" "$STATUS"; }
HM="$(TZ=Asia/Kolkata date +%H%M)"; HM=$((10#$HM)); DOW="$(TZ=Asia/Kolkata date +%u)"
MARKET=0; [ "$DOW" -le 5 ] && [ "$HM" -ge 900 ] && [ "$HM" -lt 1545 ] && MARKET=1
ETAGF="$PRIV/autoupdate.etag"; SEENF="$PRIV/autoupdate-seen.sha"; LIVEOKF="$PRIV/autoupdate-liveok.sha"; FAILF="$PRIV/autoupdate-failed"
# B279: whitelisted remote actions asked from the phone (master only). The gateway only writes a request file; this root-owned script runs a FIXED list - never a free shell.
REQ="$PRIV/server-action-request.json"; RES="$PRIV/server-action-result.json"
ACT=""
if [ -f "$REQ" ]; then
  ACT="$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(d.get("action","") if isinstance(d.get("action"),str) else "")' "$REQ" 2>/dev/null | tr -cd 'a-z_')"
  RID="$(python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));print(str(d.get("id",""))[:40])' "$REQ" 2>/dev/null | tr -cd 'A-Za-z0-9_-')"
  rm -f "$REQ"
fi
# B289: a marker while an action or an install runs, so the phone shows "running" and refuses a second press; removed on every exit
RUNF="$PRIV/server-action-running.json"
mark_running(){ printf '{"action":"%s","since":%s}\n' "$1" "$(date +%s)" > "$RUNF.tmp" && mv "$RUNF.tmp" "$RUNF"; }
trap 'rm -f "$RUNF"' EXIT
[ -n "$ACT" ] && mark_running "$ACT"
act_result(){ python3 - "$RES" "$RID" "$ACT" "$1" "$2" <<'PYR'
import json, sys, time
path, rid, act, ok, text = sys.argv[1:6]
json.dump({"id": rid, "action": act, "ok": ok == "1", "at": time.time(), "text": text[-3000:]}, open(path + ".tmp", "w"), ensure_ascii=False)
import os; os.replace(path + ".tmp", path)
PYR
}
RUNNER=botking-clone-signal-runner.service; GATE=botking-clone-v2.service
case "$ACT" in
  "") ;;
  status) act_result 1 "$(for u in $GATE $RUNNER botking-autoupdate.timer; do echo "$u: $(systemctl is-active $u 2>&1)"; done; uptime 2>&1; df -h /home 2>&1 | tail -1; free -m 2>&1 | sed -n 2p; echo "updater: $(cat "$STATUS" 2>/dev/null)")" ;;
  restart_runner) sudo systemctl restart $RUNNER >/dev/null 2>&1; sleep 3; act_result 1 "runner: $(systemctl is-active $RUNNER 2>&1)" ;;
  restart_gateway) act_result 1 "gateway restart started (back in ~10 s)"; sudo systemctl restart $GATE >/dev/null 2>&1 ;;
  restart_all) act_result 1 "restarting runner and gateway (~15 s)"; sudo systemctl restart $RUNNER $GATE >/dev/null 2>&1 ;;
  log_runner) act_result 1 "$(sudo journalctl -u $RUNNER -n 40 --no-pager 2>&1 | cut -c1-220)" ;;
  log_gateway) act_result 1 "$(sudo journalctl -u $GATE -n 40 --no-pager 2>&1 | cut -c1-220)" ;;
  log_updater) act_result 1 "$(sudo journalctl -u botking-autoupdate.service -n 30 --no-pager 2>&1 | cut -c1-220)" ;;
  replay_now) act_result 1 "replay started (takes ~5 min)"; replay now ;;
  update_now) ARG="--force"; rm -f "$ETAGF" "$FAILF"; act_result 1 "update check started - see updater status" ;;
  *) act_result 0 "unknown action" ;;
esac
HT="$(mktemp)"; BT="$(mktemp)"
CODE="$(curl -sS -m 20 -o "$BT" -D "$HT" -w '%{http_code}' -H 'Accept: application/vnd.github.sha' $( [ -s "$ETAGF" ] && echo -H "If-None-Match: $(cat "$ETAGF")" ) "https://api.github.com/repos/$REPO/commits/$BRANCH" 2>/dev/null)"
if [ "$CODE" = "200" ]; then
  SHA="$(tr -d '[:space:]' < "$BT")"
  echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' || { rm -f "$HT" "$BT"; status "-" "CHECK_FAILED_NO_SHA"; exit 0; }
  echo "$SHA" > "$SEENF"; grep -i '^etag:' "$HT" | head -1 | sed 's/^[Ee][Tt][Aa][Gg]: *//' | tr -d '\r\n' > "$ETAGF"
  MSG="$(curl -fsSL -m 20 "https://api.github.com/repos/$REPO/commits/$SHA" 2>/dev/null | grep -m1 '"message"')"
  case "$MSG" in *"[live-ok]"*) echo "$SHA" > "$LIVEOKF";; esac
elif [ "$CODE" = "304" ]; then SHA="$(cat "$SEENF" 2>/dev/null)"
else
  # B280: the unauthenticated GitHub API has an hourly limit (403); the public Atom feed has none, so use it as the fallback
  SHA="$(curl -fsSL -m 25 "https://github.com/$REPO/commits/$BRANCH.atom" 2>/dev/null | grep -o 'Commit/[0-9a-f]\{40\}' | head -1 | cut -d/ -f2)"
  echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' && echo "$SHA" > "$SEENF" || SHA=""
fi
rm -f "$HT" "$BT"
echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' || { status "-" "CHECK_FAILED_NO_SHA"; exit 0; }
[ "$SHA" = "$(cat "$STATE" 2>/dev/null)" ] && { status "$SHA" "UP_TO_DATE"; [ "$MARKET" = 0 ] && replay; exit 0; }
# (old status NEW_CODE_WAITING_FOR_MARKET_CLOSE is no longer written.)
# B305: paper mode - during market hours new code is applied too, but ONLY when no paper trade is OPEN or waiting (PENDING); otherwise it waits and retries every minute.
busy(){ python3 - "$PRIV/../botking-clone-v2-runtime/paper_state.json" <<'PYB' 2>/dev/null
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    rows = d.get("positions", d) if isinstance(d, dict) else d
    sys.exit(0 if any(isinstance(p, dict) and p.get("status") in ("OPEN", "PENDING") for p in rows) else 1)
except FileNotFoundError:
    sys.exit(1)
except Exception:
    sys.exit(0)   # unreadable state: be careful, treat as busy
PYB
}
# B351 (owner 03 Dec): paper only - fixes are FIRST priority. New code is applied at once, with or without an open/waiting paper trade
# (positions live in paper_state.json and survive the ~10 s restart). Re-enable the busy() wait below before any live mode.
# if [ "$ARG" != "--force" ] && [ "$MARKET" = 1 ] && [ "$(cat "$LIVEOKF" 2>/dev/null)" != "$SHA" ]; then
#   if busy; then status "$SHA" "NEW_CODE_WAITING_OPEN_TRADE"; exit 0; fi
# fi
# B427: never deploy a server commit until its B3 regression gate has completed successfully.
# B418: the CI question is asked at most once per 120 s per commit (it used the whole 60/hour unauthenticated GitHub limit and then stuck on WAITING_FOR_CI_STATUS)
GATEF="$PRIV/autoupdate-gate-last"
if [ "$ARG" != "--force" ] && [ -f "$GATEF" ] && [ "$(cut -d' ' -f1 "$GATEF")" = "$SHA" ] && [ $(( $(date +%s) - $(cut -d' ' -f2 "$GATEF") )) -lt 120 ]; then status "$SHA" "WAITING_FOR_CI_STATUS"; exit 0; fi
echo "$SHA $(date +%s)" > "$GATEF"
GATE_JSON="$(curl -fsSL -m 25 "https://api.github.com/repos/$REPO/actions/runs?head_sha=$SHA&event=push&per_page=100" 2>/dev/null)" || GATE_JSON=""   # B425: a failed/limited GitHub API call no longer ends here - the ci-green branch below is the limit-free second source
GATE_STATE="$(python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); rs=[r for r in d.get("workflow_runs",[]) if r.get("name")=="BOT KING CLONE B3 Full Regression Gate (No APK)"]; r=max(rs,key=lambda x:x.get("created_at","")) if rs else None; print("WAITING_FOR_CI" if not r or r.get("status")!="completed" else ("CI_PASS" if r.get("conclusion")=="success" else "CI_FAILED"))' <<< "$GATE_JSON" 2>/dev/null)"
if [ "$GATE_STATE" != "CI_PASS" ]; then   # B425: the B3 workflow moves branch ci-green to a commit only after the whole gate passed; the Atom feed has no rate limit
  GREEN="$(curl -fsSL -m 25 "https://github.com/$REPO/commits/ci-green.atom" 2>/dev/null | grep -o 'Commit/[0-9a-f]\{40\}' | head -1 | cut -d/ -f2)"
  [ "$GREEN" = "$SHA" ] && GATE_STATE="CI_PASS"
fi
[ "$GATE_STATE" = "CI_PASS" ] || { status "$SHA" "${GATE_STATE:-WAITING_FOR_CI_STATUS}"; exit 0; }
if [ "$ARG" != "--force" ] && [ -f "$FAILF" ] && [ "$(cut -d' ' -f1 "$FAILF")" = "$SHA" ] && [ $(( $(date +%s) - $(cut -d' ' -f2 "$FAILF") )) -lt 600 ]; then status "$SHA" "FAILED_RETRY_IN_10_MIN"; exit 0; fi
mark_running update
W="$(mktemp -d)"; trap 'rm -rf "$W"; rm -f "$RUNF"' EXIT
RAW="https://raw.githubusercontent.com/$REPO/$SHA"
curl -fsSL -m 40 --retry 3 "$RAW/ops/install_server_away_20261127.sh" -o "$W/i.sh" || { status "$SHA" "BLOCKED_NO_INSTALLER"; exit 0; }
curl -fsSL -m 40 --retry 3 "$RAW/backend/server_paper_positions.py" -o "$W/p.py" || { status "$SHA" "BLOCKED_DOWNLOAD"; exit 0; }
grep -q '^LIVE_ORDERS_ENABLED = False' "$W/p.py" || { status "$SHA" "BLOCKED_LIVE_ORDERS_GUARD"; exit 0; }
OUT="$(bash "$W/i.sh" "$SHA" 2>&1)"
printf "%s\\n" "$OUT" > "$PRIV/autoupdate-install-$SHA.log"
chmod 600 "$PRIV/autoupdate-install-$SHA.log"
if echo "$OUT" | grep -q SERVER_AWAY_INSTALL_OK; then rm -f "$FAILF"; echo "$SHA" > "$STATE"; TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST' > "$APPLIED_AT"; status "$SHA" "UPDATED_OK"; replay now
else echo "$SHA $(date +%s)" > "$FAILF"; status "$SHA" "FAILED_ROLLED_BACK"; echo "$OUT" | tail -5; fi

#!/usr/bin/env bash
# Server auto-updater. Runs as opc via a systemd timer EVERY MINUTE (B273). The check is a conditional GitHub request (ETag: an unchanged
# branch costs nothing). New code is applied AT ONCE while the market is closed (Mon-Fri before 09:00 or from 15:45 IST, all weekend);
# during market hours only a commit whose message contains [live-ok] is applied at once, others wait for the close. Never touches live orders.
set -uo pipefail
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
    (cd /home/opc/botking-clone-v2-runtime/signals && timeout 900 python3.9 clone_replay.py >/dev/null 2>&1) || true
  fi; }
status(){ printf '{"at":"%s","applied_at":"%s","sha":"%s","result":"%s"}\n' "$(TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST')" "$(cat "$APPLIED_AT" 2>/dev/null)" "$1" "$2" > "$STATUS.tmp" && mv "$STATUS.tmp" "$STATUS"; }
HM="$(TZ=Asia/Kolkata date +%H%M)"; HM=$((10#$HM)); DOW="$(TZ=Asia/Kolkata date +%u)"
MARKET=0; [ "$DOW" -le 5 ] && [ "$HM" -ge 900 ] && [ "$HM" -lt 1545 ] && MARKET=1
ETAGF="$PRIV/autoupdate.etag"; SEENF="$PRIV/autoupdate-seen.sha"; LIVEOKF="$PRIV/autoupdate-liveok.sha"; FAILF="$PRIV/autoupdate-failed"
HT="$(mktemp)"; BT="$(mktemp)"
CODE="$(curl -sS -m 20 -o "$BT" -D "$HT" -w '%{http_code}' -H 'Accept: application/vnd.github.sha' $( [ -s "$ETAGF" ] && echo -H "If-None-Match: $(cat "$ETAGF")" ) "https://api.github.com/repos/$REPO/commits/$BRANCH" 2>/dev/null)"
if [ "$CODE" = "200" ]; then
  SHA="$(tr -d '[:space:]' < "$BT")"
  echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' || { rm -f "$HT" "$BT"; status "-" "CHECK_FAILED_NO_SHA"; exit 0; }
  echo "$SHA" > "$SEENF"; grep -i '^etag:' "$HT" | head -1 | sed 's/^[Ee][Tt][Aa][Gg]: *//' | tr -d '\r\n' > "$ETAGF"
  MSG="$(curl -fsSL -m 20 "https://api.github.com/repos/$REPO/commits/$SHA" 2>/dev/null | grep -m1 '"message"')"
  case "$MSG" in *"[live-ok]"*) echo "$SHA" > "$LIVEOKF";; esac
elif [ "$CODE" = "304" ]; then SHA="$(cat "$SEENF" 2>/dev/null)"
else SHA=""; fi
rm -f "$HT" "$BT"
echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' || { status "-" "CHECK_FAILED_NO_SHA"; exit 0; }
[ "$SHA" = "$(cat "$STATE" 2>/dev/null)" ] && { status "$SHA" "UP_TO_DATE"; [ "$MARKET" = 0 ] && replay; exit 0; }
if [ "${1:-}" != "--force" ] && [ "$MARKET" = 1 ] && [ "$(cat "$LIVEOKF" 2>/dev/null)" != "$SHA" ]; then status "$SHA" "NEW_CODE_WAITING_FOR_MARKET_CLOSE"; exit 0; fi
if [ "${1:-}" != "--force" ] && [ -f "$FAILF" ] && [ "$(cut -d' ' -f1 "$FAILF")" = "$SHA" ] && [ $(( $(date +%s) - $(cut -d' ' -f2 "$FAILF") )) -lt 600 ]; then status "$SHA" "FAILED_RETRY_IN_10_MIN"; exit 0; fi
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
RAW="https://raw.githubusercontent.com/$REPO/$SHA"
curl -fsSL -m 40 --retry 3 "$RAW/ops/install_server_away_20261127.sh" -o "$W/i.sh" || { status "$SHA" "BLOCKED_NO_INSTALLER"; exit 0; }
curl -fsSL -m 40 --retry 3 "$RAW/backend/server_paper_positions.py" -o "$W/p.py" || { status "$SHA" "BLOCKED_DOWNLOAD"; exit 0; }
grep -q '^LIVE_ORDERS_ENABLED = False' "$W/p.py" || { status "$SHA" "BLOCKED_LIVE_ORDERS_GUARD"; exit 0; }
OUT="$(bash "$W/i.sh" "$SHA" 2>&1)"
if echo "$OUT" | grep -q SERVER_AWAY_INSTALL_OK; then rm -f "$FAILF"; echo "$SHA" > "$STATE"; TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST' > "$APPLIED_AT"; status "$SHA" "UPDATED_OK"; replay now
else echo "$SHA $(date +%s)" > "$FAILF"; status "$SHA" "FAILED_ROLLED_BACK"; echo "$OUT" | tail -5; fi

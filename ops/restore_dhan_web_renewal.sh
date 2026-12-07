#!/usr/bin/env bash
# B445 (owner 07 Dec): bring back the server-side daily Dhan token renewal (the old V1 way).
#   Dhan Web token (generated once on web.dhan.co -> Access Token) -> /etc/bot-king/dhan-token
#   botking-dhan-renewal.timer (every 15 min) renews it with Dhan's RenewToken ~90 min before expiry, every day
#   botking-clone-v2-dhan-sync.timer (every 60 s) mirrors the renewed token + its expiry to BOT KING V3
# Run:  curl -fsSL https://raw.githubusercontent.com/vaishnavi596/volume-king/pilot/v1-pure-original-clone-phone-20261120/ops/restore_dhan_web_renewal.sh -o /tmp/r.sh && sudo bash /tmp/r.sh
# The token is typed/pasted at a hidden prompt: it is never shown, never logged, never sent anywhere except Dhan's own profile check.
set -euo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo "BLOCKED: run with sudo"; exit 1; }
PY=/usr/bin/python3.9
[ -x "$PY" ] || PY=$(command -v python3)
REF=pilot/v1-pure-original-clone-phone-20261120
BASE="https://raw.githubusercontent.com/vaishnavi596/volume-king/$REF"
APP=/opt/bot-king-renewal
ETC=/etc/bot-king
CLONE_PRIV=/home/opc/botking-clone-v2-private
CLONE_ENV=$ETC/clone-v2-dhan-client.env
mkdir -p "$ETC" "$APP/backend"
chmod 700 "$ETC"

# 1. client id (already on the server for BOT KING V3)
CID=""
for f in "$CLONE_ENV" "$ETC/server.env"; do
  [ -f "$f" ] && CID=$(grep -E '^DHAN_CLIENT_ID=' "$f" | head -1 | cut -d= -f2- | tr -d '"'"'"' ') && [ -n "$CID" ] && break
done
[ -n "$CID" ] || { read -rp "Dhan Client ID: " CID; }
[[ $CID =~ ^[0-9]{5,15}$ ]] || { echo "BLOCKED: Dhan Client ID looks wrong"; exit 1; }
printf 'DHAN_CLIENT_ID=%s\n' "$CID" > "$ETC/renewal.env"; chmod 600 "$ETC/renewal.env"

# 2. renewal code (stdlib only) from GitHub
for name in __init__.py dhan_renewal_policy.py dhan_token_expiry.py dhan_expiry_store.py dhan_web_token_renew.py dhan_renewal_scheduler.py; do
  curl -fsSL --max-time 60 "$BASE/backend/$name" -o "$APP/backend/$name.new" || { echo "BLOCKED: download $name failed"; exit 1; }
done
for name in "$APP"/backend/*.new; do mv -f "$name" "${name%.new}"; done
chmod 755 "$APP" "$APP/backend"; chmod 644 "$APP"/backend/*.py
"$PY" -m py_compile "$APP"/backend/*.py || { echo "BLOCKED: renewal code does not compile"; exit 1; }

# 3. the Dhan Web token (hidden prompt) -> verified against Dhan's profile before anything is replaced
echo "web.dhan.co -> Trading & Data APIs -> Access Token -> Generate new Access Token -> copy, then paste here (nothing will show):"
read -rs TOKEN; echo
[ ${#TOKEN} -ge 40 ] || { echo "BLOCKED: token too short"; exit 1; }
EXP=$(TOKEN="$TOKEN" CID="$CID" "$PY" - <<'PYEOF'
import json, os, sys, urllib.request
sys.path.insert(0, "/opt/bot-king-renewal")
from backend.dhan_token_expiry import parse_profile_expiry
req = urllib.request.Request("https://api.dhan.co/v2/profile", headers={"access-token": os.environ["TOKEN"], "Accept": "application/json"})
try:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=20) as r:
        p = json.loads(r.read(100000))
except Exception as e:
    print("ERR profile check failed: %s" % type(e).__name__); sys.exit(1)
if str(p.get("dhanClientId")) != os.environ["CID"]:
    print("ERR token belongs to another Dhan account"); sys.exit(1)
if str(p.get("dataPlan", "")).lower() != "active":
    print("ERR Dhan Data API subscription not active"); sys.exit(1)
print(parse_profile_expiry(p.get("tokenValidity")))
PYEOF
) || { echo "BLOCKED: $EXP"; exit 1; }
case "$EXP" in ERR*) echo "BLOCKED: $EXP"; exit 1;; esac

# 4. store: V1 token file + trusted expiry (source dhan_web) + V3 mirror + V3 expiry view
[ -f "$ETC/dhan-token" ] && cp -p "$ETC/dhan-token" "$ETC/dhan-token.before-b445"
[ -e "$ETC/dhan-token.recovery" ] && mv -f "$ETC/dhan-token.recovery" "$ETC/dhan-token.recovery.old-$(date +%s)"   # a stale recovery file would block every renewal
printf '%s\n' "$TOKEN" > "$ETC/dhan-token.tmp"; chmod 600 "$ETC/dhan-token.tmp"; mv -f "$ETC/dhan-token.tmp" "$ETC/dhan-token"
unset TOKEN
EXP="$EXP" "$PY" -c 'import os,sys; sys.path.insert(0,"/opt/bot-king-renewal"); from backend.dhan_expiry_store import save_expiry_metadata as s; s("/etc/bot-king/dhan-expiry.json", os.environ["EXP"])'

cat > /usr/local/libexec/botking-clone-v2-dhan-sync <<'EOS'
#!/usr/bin/env bash
# B445: the server-renewed Dhan Web token is authoritative; mirror it (and its expiry) to BOT KING V3 whenever it changes.
set -euo pipefail
src=/etc/bot-king/dhan-token
dst=/home/opc/botking-clone-v2-private/dhan-token
test -s "$src"
if ! cmp -s "$src" "$dst" 2>/dev/null; then
  install -o opc -g opc -m 0600 "$src" "$dst.tmp" && mv -f "$dst.tmp" "$dst"
fi
if [ -s /etc/bot-king/dhan-expiry.json ]; then
  install -o opc -g opc -m 0600 /etc/bot-king/dhan-expiry.json /home/opc/botking-clone-v2-private/dhan-expiry-view.json.tmp
  mv -f /home/opc/botking-clone-v2-private/dhan-expiry-view.json.tmp /home/opc/botking-clone-v2-private/dhan-expiry-view.json
fi
EOS
chmod 0700 /usr/local/libexec/botking-clone-v2-dhan-sync
cat > /etc/systemd/system/botking-clone-v2-dhan-sync.service <<'EOS'
[Unit]
Description=Mirror the server-renewed Dhan token to BOT KING V3 (B445)
[Service]
Type=oneshot
User=root
ExecStart=/usr/local/libexec/botking-clone-v2-dhan-sync
NoNewPrivileges=true
EOS
cat > /etc/systemd/system/botking-clone-v2-dhan-sync.timer <<'EOS'
[Unit]
Description=Mirror the Dhan token to BOT KING V3 every minute (B445)
[Timer]
OnBootSec=45s
OnUnitActiveSec=60s
AccuracySec=15s
Unit=botking-clone-v2-dhan-sync.service
[Install]
WantedBy=timers.target
EOS

# 5. the renewal service (system python, stdlib only) + 15-minute timer
cat > /etc/systemd/system/botking-dhan-renewal.service <<EOS
[Unit]
Description=BOT KING Dhan Web token renewal (B445, RenewToken ~90 min before expiry)
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
User=root
WorkingDirectory=$APP
EnvironmentFile=$ETC/renewal.env
ExecStart=$PY -m backend.dhan_renewal_scheduler --expiry-file $ETC/dhan-expiry.json --token-file $ETC/dhan-token --execute
ExecStartPost=/usr/local/libexec/botking-clone-v2-dhan-sync
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
TimeoutStartSec=90
EOS
cat > /etc/systemd/system/botking-dhan-renewal.timer <<'EOS'
[Unit]
Description=Check BOT KING Dhan Web token renewal every 15 minutes (B445)
[Timer]
OnCalendar=*:0/15
Persistent=true
RandomizedDelaySec=30
Unit=botking-dhan-renewal.service
[Install]
WantedBy=timers.target
EOS
systemctl daemon-reload
/usr/local/libexec/botking-clone-v2-dhan-sync
systemctl enable --now botking-clone-v2-dhan-sync.timer botking-dhan-renewal.timer >/dev/null 2>&1
systemctl start botking-dhan-renewal.service || true
echo "RESTORE_OK • token valid till (UTC) $EXP"
echo "renewal check: $(journalctl -u botking-dhan-renewal.service -n 3 --no-pager -o cat | tail -1)"
systemctl list-timers --all | grep -E "dhan-renewal|dhan-sync" || true

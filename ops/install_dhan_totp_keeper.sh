#!/usr/bin/env bash
# B531 (owner 11 Dec): the server makes its own fresh Dhan token every day (Client ID + PIN + TOTP), checks it with Dhan's
# own profile every 10 minutes, and BOT KING V3 picks it up through the existing 60 s sync. No more daily token pasting.
# Run once:  curl -fsSL https://raw.githubusercontent.com/vaishnavi596/volume-king/pilot/v1-pure-original-clone-phone-20261120/ops/install_dhan_totp_keeper.sh -o /tmp/k.sh && sudo bash /tmp/k.sh
# PIN and TOTP secret are typed at hidden prompts: never shown, never logged, kept only in a root-only file (600),
# sent only to Dhan (auth.dhan.co). Paper only - nothing here touches orders or trading rules.
set -euo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo "BLOCKED: run with sudo"; exit 1; }
PY=/usr/bin/python3.9
[ -x "$PY" ] || PY=$(command -v python3)
REF=pilot/v1-pure-original-clone-phone-20261120
BASE="https://raw.githubusercontent.com/vaishnavi596/volume-king/$REF"
APP=/opt/bot-king-renewal
ETC=/etc/bot-king
SECRETS=$ETC/dhan-totp-keeper.env
mkdir -p "$ETC" "$APP/backend"
chmod 700 "$ETC"

# 1. client id (already on the server)
CID=""
for f in "$ETC/renewal.env" "$ETC/clone-v2-dhan-client.env" "$ETC/server.env"; do
  [ -f "$f" ] && CID=$(grep -E '^DHAN_CLIENT_ID=' "$f" | head -1 | cut -d= -f2- | tr -d '"'"'"' ') && [ -n "$CID" ] && break
done
[ -n "$CID" ] || { read -rp "Dhan Client ID: " CID; }
[[ $CID =~ ^[0-9]{5,15}$ ]] || { echo "BLOCKED: Dhan Client ID looks wrong"; exit 1; }

# 2. keeper code (stdlib only) from GitHub
for name in __init__.py dhan_renewal_policy.py dhan_token_expiry.py dhan_expiry_store.py dhan_web_token_renew.py dhan_renewal_scheduler.py dhan_totp_keeper.py; do
  curl -fsSL --max-time 60 "$BASE/backend/$name" -o "$APP/backend/$name.new" || { echo "BLOCKED: download $name failed"; exit 1; }
done
for name in "$APP"/backend/*.new; do mv -f "$name" "${name%.new}"; done
chmod 755 "$APP" "$APP/backend"; chmod 644 "$APP"/backend/*.py
"$PY" -m py_compile "$APP"/backend/*.py || { echo "BLOCKED: keeper code does not compile"; exit 1; }

# 3. PIN + TOTP secret at hidden prompts (nothing shows while typing)
echo "Dhan login PIN (6 digits; nothing will show):"
read -rs PIN; echo
[[ $PIN =~ ^[0-9]{4,8}$ ]] || { echo "BLOCKED: PIN should be digits only"; exit 1; }
echo "Dhan TOTP secret key (the long letters+numbers code shown when you set up TOTP; nothing will show):"
read -rs SEC; echo
SEC=$(printf '%s' "$SEC" | tr -d ' -' | tr 'a-z' 'A-Z')
[[ $SEC =~ ^[A-Z2-7]{16,}=*$ ]] || { echo "BLOCKED: that does not look like a TOTP secret key (letters A-Z and digits 2-7)"; unset PIN SEC; exit 1; }
printf 'DHAN_CLIENT_ID=%s\nDHAN_PIN=%s\nDHAN_TOTP_SECRET=%s\n' "$CID" "$PIN" "$SEC" > "$SECRETS.tmp"
chmod 600 "$SECRETS.tmp"; chown root:root "$SECRETS.tmp"; mv -f "$SECRETS.tmp" "$SECRETS"
unset PIN SEC

# 4. keeper service + 10-minute timer (old RenewToken timer stopped: it never worked for this account, B467)
cat > /etc/systemd/system/botking-dhan-token-keeper.service <<EOS
[Unit]
Description=BOT KING Dhan token keeper (B531: Dhan profile check, fresh token with PIN+TOTP when needed)
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
User=root
WorkingDirectory=$APP
EnvironmentFile=$SECRETS
ExecStart=$PY -m backend.dhan_totp_keeper
ExecStartPost=-/usr/local/libexec/botking-clone-v2-dhan-sync
SuccessExitStatus=3 4
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
TimeoutStartSec=120
EOS
cat > /etc/systemd/system/botking-dhan-token-keeper.timer <<'EOS'
[Unit]
Description=BOT KING Dhan token keeper every 10 minutes (B531)
[Timer]
OnBootSec=2min
OnCalendar=*:0/10
Persistent=true
RandomizedDelaySec=20
Unit=botking-dhan-token-keeper.service
[Install]
WantedBy=timers.target
EOS
systemctl daemon-reload
systemctl disable --now botking-dhan-renewal.timer >/dev/null 2>&1 || true
systemctl reset-failed botking-dhan-renewal.service botking-clone-web-renew.service >/dev/null 2>&1 || true
[ -e "$ETC/dhan-token.recovery" ] && mv -f "$ETC/dhan-token.recovery" "$ETC/dhan-token.recovery.old-$(date +%s)"
[ -f "$ETC/dhan-token" ] && cp -p "$ETC/dhan-token" "$ETC/dhan-token.before-b531"

# TOTP codes depend on the server clock: say if it is not synced
echo "server clock (UTC): $(date -u '+%Y-%m-%d %H:%M:%S') • NTP synced: $(timedatectl show -p NTPSynchronized --value 2>/dev/null || echo ?)"
echo "Dhan client id used: ****${CID: -4}"

# 5. first fresh token now (prints only OK/HTTP code/validity - never the token, PIN or secret)
cd "$APP"
set +e
OUT=$( set -a; . "$SECRETS"; set +a; "$PY" -m backend.dhan_totp_keeper --force-generate 2>&1 )   # secrets via environment only, never on a command line
RC=$?
set -e
echo "$OUT"
[ -x /usr/local/libexec/botking-clone-v2-dhan-sync ] && /usr/local/libexec/botking-clone-v2-dhan-sync || true
systemctl enable --now botking-dhan-token-keeper.timer >/dev/null 2>&1
if [ $RC -eq 0 ]; then
  echo "KEEPER_INSTALL_OK • server now makes and checks the Dhan token itself"
else
  echo "KEEPER_INSTALLED_BUT_FIRST_TOKEN_FAILED (code $RC) • send this output (it has no secrets)"
fi
systemctl list-timers --all | grep -E "token-keeper|dhan-sync" || true

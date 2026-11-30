#!/usr/bin/env bash
# One-time Telegram setup. Run as opc:  bash install_telegram_20261130.sh
# Asks for the bot token (typed here, never in chat or git), finds your chat id from the message you sent to the bot, saves a private file.
set -Eeuo pipefail
test "$(id -un)" = "opc" || { echo "BLOCKED: run as opc"; exit 1; }
PRIV="/home/opc/botking-clone-v2-private"; CFG="$PRIV/telegram.json"
read -rsp "BotFather token (typing is hidden): " TOKEN; echo
case "$TOKEN" in [0-9]*:*) ;; *) echo "BLOCKED: that does not look like a token"; exit 1;; esac
read -rp "Every how many seconds? (30 / 60 / 120) [60]: " IV; IV="${IV:-60}"
case "$IV" in 20|30|60|120|300) ;; *) echo "BLOCKED: use 30, 60 or 120"; exit 1;; esac
export TOKEN IV CFG
python3 - <<'PY'
import json, os, sys, urllib.request
tok, iv, cfg = os.environ["TOKEN"], int(os.environ["IV"]), os.environ["CFG"]
def call(m, data=None):
    req = urllib.request.Request("https://api.telegram.org/bot%s/%s" % (tok, m), data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=20).read())
me = call("getMe")
if not me.get("ok"):
    sys.exit("BLOCKED: token rejected")
chat = None
try:
    call("deleteWebhook")   # a leftover webhook would hide messages from getUpdates
except Exception:
    pass
for u in call("getUpdates").get("result", []):
    m = u.get("message") or {}
    if m.get("chat", {}).get("type") == "private":
        chat = m["chat"]["id"]
if chat is None:
    sys.stdout.write("Chat id not found automatically. Type your chat id (numbers; from @userinfobot) or press Enter to stop: "); sys.stdout.flush()
    try:
        typed = open("/dev/tty").readline().strip()   # stdin of this script body is the heredoc, so read the keyboard directly
    except OSError:
        typed = ""
    if not typed.lstrip("-").isdigit():
        sys.exit("BLOCKED: send 'hi' to @%s in Telegram first, then run this again" % me["result"]["username"])
    chat = int(typed)
tmp = cfg + ".tmp"
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as fh:
    json.dump({"token": tok, "chat_id": chat, "interval_s": iv, "on": True}, fh)
os.replace(tmp, cfg)
call("sendMessage", {"chat_id": chat, "text": "BOT KING: टेलीग्राम जुड़ गया ✅ हर %d सेकंड में बाज़ार की लाइन आएगी।" % iv})
print("TELEGRAM_SETUP_OK for @%s" % me["result"]["username"])
PY
chmod 600 "$CFG"
